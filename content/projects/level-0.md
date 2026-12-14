---
title: "Build your own: Start here projects"
lead: "You already know enough to make something real: pick an idea that makes you smile, build it in small steps, and show it to someone."
---

You have written programs that print, calculate, ask questions and react to the answers.
You know what a bit is, what the CPU does and how a web page reaches your screen. That is
genuinely enough to build things people will use. This page is here to help you take the
step every programmer remembers: making something of your *own*, which nobody set as homework.

## Why build your own

Exercises teach you the pieces. A project of your own teaches you to put pieces together
when nobody has told you which ones you need. That is the real skill of programming, and
the only way to learn it is to do it.

**How to choose.** Pick something you would actually use, or something that would make a
friend laugh. A recipe scaler for your family's favourite dish beats a "generic calculator"
every time, because you will care whether it works. If two ideas below appeal to you, pick
the smaller one first.

**How to scope it.** Write one sentence that says what your program does: *"It asks for the
number of guests and prints the shopping list for that many people."* If your sentence needs
the word "and" three times, it is too big. Cut it down, and keep the extra ideas on a list
called **Later**.

**How to finish.** Build the smallest version that works, run it, then add one thing at a
time, running it after every change. This is exactly the method from *Decomposition:
breaking problems down*. When you get stuck for more than twenty minutes, use the method
from *Debugging as a scientific method*: say what you expected, what happened instead, and
test one guess at a time.

**How to show it.** A project nobody sees is half finished. Show it to one person, watch them
use it without helping, and fix the first thing that confuses them.

:::note What "done" means at this level
Your project is done when:

1. it runs from start to finish without an error for normal input;
2. someone else can use it with no help from you;
3. you can explain what every line does;
4. you have written a short note saying what it does and what you would add next.

That's all. It does not need to be long, clever or perfect. Ten lines that work and that
you understand completely are worth more than a hundred you copied.
:::

## Project ideas

Every idea below can be built with what you learned in Level 0: `print`, variables,
numbers, text, `input`, simple decisions, pseudocode and careful testing. Each one also has
stretch goals that reach into Level 1, so you can come back to it later and make it grow.

### 1. A story generator (Mad Libs)

Your program asks the player for a few words (a name, an animal, a place, a number, an
adjective) and then prints a short, silly story with those words dropped in. It is a
perfect first project because the "algorithm" is simple, so all your attention goes on
making the text read well.

**What you'll practise:** *Your first programs in Python* (values and variables, working
with text, input and output); *Thinking like a programmer* (decomposition).

**Leads**

- **First step:** write the story on paper first, underline the words you will ask for,
  and give each one a variable name such as `animal` or `place`.
- **Milestones:**
    1. Ask for two words and print one sentence that uses them.
    2. Write the full story, five to eight sentences long.
    3. Turn a number the player gives into a calculation inside the story ("you ate 7 cakes,
       which is 21 cakes a day for three days").
    4. Make the output tidy: blank lines between paragraphs, capital letters in the right places.
- **The hard part:** spaces and punctuation. When you join strings with `+`, Python adds no
  spaces for you. Print the story, read it aloud, and fix every place where words run
  together. The string methods `.capitalize()` and `.upper()` help.
- **Tools:** just Python in your browser, or IDLE or Thonny on a computer.
- **Read:** Al Sweigart, *Automate the Boring Stuff with Python* (the early chapters).

**Stretch goals:** ask the player to choose between two stories; once you know lists
(Level 1), pick a random story from several with the `random` module.

### 2. Your name in binary

The lesson *Representing text, images and sound* showed that every letter is stored as a
number, and every number as bits. Build a program that asks for a short word and shows each
letter, its code number and its pattern of eight bits, like a decoder ring.

**What you'll practise:** *How computers work* (bits, bytes and binary; representing text);
*Your first programs in Python* (arithmetic and expressions, working with text).

**Leads**

- **First step:** in Python, try `ord("A")` and `bin(65)`. Write down what each one gives you.
- **Milestones:**
    1. Print the code number of one letter the user types.
    2. Work out the eight bits **yourself** with integer division and remainder:
       the first bit is `n // 128 % 2`, the next `n // 64 % 2`, and so on down to `n // 1 % 2`.
    3. Check your answer against `bin(n)`.
    4. Handle a three-letter word by repeating the steps for each letter.
- **The hard part:** getting the bits in the right order. Trace your program by hand for the
  letter `A` (65): you should get `01000001`. If you get it backwards, you are printing the
  bits from the small end.
- **Tools:** Python; an ASCII table (any reference book on computing has one).
- **Read:** Charles Petzold, *Code* (the chapters on bits and on ASCII).

**Stretch goals:** go the other way, from bits back to a letter, with `chr`; try a letter
like `é` or an emoji and find out why it needs more than one byte (search for "UTF-8").

### 3. A secret-message encoder

Spies, generals and schoolchildren have all used the **Caesar cipher**: shift every letter a
fixed number of places along the alphabet, so with a shift of 3, `A` becomes `D`. Build a
program that encodes a single letter, then a short word, with a shift the user chooses.

**What you'll practise:** *How computers work* (representing text); *Your first programs in
Python* (arithmetic, text, input).

**Leads**

- **First step:** on paper, encode your initials with a shift of 3. Then decode them.
- **Milestones:**
    1. Turn a capital letter into a number from 0 to 25 with `ord(letter) - ord("A")`.
    2. Add the shift, and wrap round past `Z` with `% 26`.
    3. Turn it back into a letter with `chr`.
    4. Decode by shifting the other way, and check that encoding then decoding gives the original.
- **The hard part:** the wrap-around. Test `Z` with shift 1 (should be `A`) and `A` with shift
  −1 (should be `Z`). Python's `%` handles negatives in exactly the way you need; check it.
- **Tools:** Python.
- **Read:** Simon Singh, *The Code Book*.

**Stretch goals:** encode a whole sentence with a loop (Level 1); write a program that
*breaks* a Caesar cipher by trying all 26 shifts.

### 4. A recipe scaler

A recipe serves four, but you are cooking for eleven. Your program asks how many people the
recipe was written for and how many you are feeding, then prints the new quantities, neatly
rounded, with sensible units.

**What you'll practise:** *Your first programs in Python* (arithmetic and expressions, input
and output); *Thinking like a programmer* (decomposition, tracing code by hand).

**Leads**

- **First step:** choose a real recipe with four to six ingredients and write down the
  quantities and units.
- **Milestones:**
    1. Compute the scale factor (people wanted ÷ people in recipe) and print it.
    2. Print each scaled quantity.
    3. Round sensibly with `round(x, 1)`: nobody measures 337.14286 grams of flour.
    4. Convert where it helps: grams to kilograms above 1000, millilitres to litres.
- **The hard part:** eggs. You cannot buy 2.75 eggs. Decide on a rule (round up? round to the
  nearest?) and explain your choice in a comment.
- **Tools:** Python.
- **Read:** nothing more is needed; your family's recipe book is the dataset.

**Stretch goals:** convert between cups and grams for a few ingredients; once you know
dictionaries (Level 1), store the whole recipe in one and scale it with a loop.

### 5. How many photos fit on my phone?

*Representing text, images and sound* showed you how pictures and sound become bits.
Build a calculator that asks for an image's width, height and bits per pixel (or a song's
length, sample rate, bit depth and number of channels) and works out the size before
compression, in bytes, kilobytes, megabytes and gigabytes. Then it tells you how many fit in
the storage you have.

**What you'll practise:** *How computers work* (bits and bytes; representing images and
sound; storage); *Your first programs in Python* (arithmetic, integer division).

**Leads**

- **First step:** by hand, work out the size of one 12-megapixel photo at 24 bits per pixel.
  (Answer: 36 million bytes, about 36 MB.)
- **Milestones:**
    1. A calculator for one image.
    2. Convert bytes to KB, MB and GB, and say clearly whether you use 1000 or 1024.
    3. Add the sound calculator (CD audio: 44,100 samples per second, 16 bits, 2 channels).
    4. Compare your answer with the real file size of a photo on your phone.
- **The hard part:** your real photo will be far smaller than your calculation. Find out
  why (look up **compression**, and JPEG), and write one paragraph explaining it.
- **Tools:** Python; the file information on your own phone or computer.
- **Read:** Charles Petzold, *Code*; any short article on how JPEG and MP3 compression work.

**Stretch goals:** add video (frames per second); estimate how long it takes to send each
file over your home internet connection.

### 6. A trip planner

Planning a road trip or a train journey? Your program asks for the distance, the speed,
the fuel use or ticket price and the number of travellers, then prints the travel time in
hours and minutes, the total cost and the cost per person.

**What you'll practise:** *Your first programs in Python* (arithmetic, integer division and
remainder, input and output, errors); *Thinking like a programmer* (decomposition).

**Leads**

- **First step:** write the calculation as pseudocode before any Python.
- **Milestones:**
    1. Travel time in hours as a decimal.
    2. Convert to hours and minutes with `//` and `%`.
    3. Total cost and cost per person.
    4. Read your program's error messages when you type letters instead of numbers, and
       write down what each one means.
- **The hard part:** units. Litres per 100 km and kilometres per litre are upside down
  from each other. Write the unit next to every variable in a comment.
- **Tools:** Python; a real map to get real distances.
- **Read:** nothing more; this one is all about careful thinking.

**Stretch goals:** add a rest stop every two hours; compare the car with the train and
print which is cheaper.

### 7. A choose-your-own-adventure

You wake up in a strange room. Do you open the door or the window? Your program tells a
branching story where each choice the reader types leads somewhere different. Draw the
story as a flowchart first, exactly as in *Pseudocode and flowcharts*.

**What you'll practise:** *Thinking like a programmer* (pseudocode and flowcharts,
decomposition, tracing); *Your first programs in Python* (input, text, simple decisions).

**Leads**

- **First step:** draw the whole story as boxes and arrows on one sheet of paper. Keep it to
  about six endings.
- **Milestones:**
    1. One choice with two endings.
    2. A second level of choices.
    3. Handle a reader who types something unexpected ("I don't understand, try again").
    4. Ask three friends to play and note where they get confused.
- **The hard part:** keeping the branches straight. Number every box on your flowchart and
  put the same number in a comment in your code, so you can find each part.
- **Tools:** Python; paper for the flowchart.
- **Read:** any classic gamebook from the *Choose Your Own Adventure* series, for structure.

**Stretch goals:** an inventory (a key you must pick up before a door will open); once you
know loops, let the reader play again without restarting.

### 8. The algorithm cookbook (no computer needed)

An **algorithm** is a precise list of steps. Write precise algorithms for five everyday
tasks (making a sandwich, finding a word in a dictionary, sorting a hand of cards, tying a
shoelace, finding the tallest person in a room). Then give each one to a friend and ask
them to follow it *exactly* and literally, like a computer would.

**What you'll practise:** *Thinking like a programmer* (what is an algorithm, decomposition,
pseudocode and flowcharts, tracing).

**Leads**

- **First step:** write the sandwich algorithm and have someone follow it word for word.
  You will be surprised how much you left out.
- **Milestones:**
    1. Five algorithms in pseudocode.
    2. A flowchart for at least two of them.
    3. One "test run" of each by a friend, with every misunderstanding written down.
    4. A second, corrected version of each algorithm.
- **The hard part:** "finding a word in a dictionary". The fast way (open the middle, then
  go left or right) is called **binary search**, and you will meet it again in Level 1.
  Try to describe exactly when to stop.
- **Tools:** paper, pencil and a patient friend.
- **Read:** George Pólya, *How to Solve It*.

**Stretch goals:** count how many steps each algorithm takes for a big input (a dictionary
of 100,000 words); turn the "tallest person" algorithm into Python once you know loops.

### 9. Map the internet from your own computer

*How the internet works* explained that a web page travels across many networks.
Now see it for yourself. Use the command line tools `ping`, `traceroute` (`tracert` on
Windows) and `nslookup` to explore the route from your computer to three websites in
different countries, and draw an illustrated map of what you find.

**What you'll practise:** *How computers work* (files, folders and the command line; how
the internet works).

**Leads**

- **First step:** open a terminal and run `ping` to a well-known website. Write down the
  times in milliseconds.
- **Milestones:**
    1. Find the IP address of three websites with `nslookup`.
    2. Run `traceroute` to each and count the hops.
    3. Compare the ping time with the distance: light in fibre travels about 200,000 km
       per second, so what is the fastest possible round trip?
    4. Draw your map with every hop you could identify.
- **The hard part:** some hops show only `* * *`. That is normal: many routers ignore these
  requests. Explain in your map what that means.
- **Tools:** the terminal on your computer; `ping`, `traceroute`/`tracert`, `nslookup`.
- **Read:** Andrew Blum, *Tubes: A Journey to the Center of the Internet*.

**Stretch goals:** find out which undersea cable your traffic probably crosses; repeat at a
different time of day and see if the times change.

### 10. A bug-hunt kit for a friend

Write five short programs, each with exactly one deliberate bug: a missing quote, a
misspelt variable name, a number stored as text, a wrong operator, a logic error that gives
a wrong answer without any error message. Swap kits with a friend and race to fix each
other's bugs.

**What you'll practise:** *Your first programs in Python* (errors and how to read them);
*Thinking like a programmer* (tracing code by hand, debugging as a scientific method).

**Leads**

- **First step:** write a correct program first, then break it in one place.
- **Milestones:**
    1. Three programs with **syntax errors** (Python refuses to run them).
    2. One with a **runtime error** (it starts, then crashes).
    3. One with a **logic error** (it runs, but the answer is wrong).
    4. An answer sheet explaining each bug and how the error message points to it.
- **The hard part:** the logic error, because Python gives no help. Your answer sheet should
  show how tracing the program by hand finds it.
- **Tools:** Python.
- **Read:** the *Errors and how to read them* lesson again; it is your manual.

**Stretch goals:** a bug that only appears for some inputs (dividing by a number the user
types, which could be zero); time how long each bug takes your friend to find.

### 11. A quiz about something you love

Football, dinosaurs, K-pop, chemistry: write a ten-question quiz on your favourite subject
that keeps score and prints a message at the end that depends on how well the player did.

**What you'll practise:** *Your first programs in Python* (variables, text, input, simple
decisions); *Thinking like a programmer* (decomposition, testing).

**Leads**

- **First step:** write the questions and answers on paper. Mix "type a word" questions
  with "type a number" ones.
- **Milestones:**
    1. One question that says "Correct!" or "Not quite".
    2. A `score` variable that goes up by one for each right answer.
    3. Ten questions and a final message with three levels ("Expert!", "Good effort",
       "Time to study").
    4. Accept answers in any capitals: `answer.lower() == "paris"`.
- **The hard part:** fair marking. Should "Paris " with a space count? Look up `.strip()`.
  Decide your rules and test them.
- **Tools:** Python.
- **Read:** the *Working with text* lesson for string methods.

**Stretch goals:** a percentage score; once you know lists (Level 1), store the questions in
a list and shuffle them.

## Frontier directions

You have just taken your first steps. Here is where those steps can lead. Each of these is
a real area where people are working right now, and each one starts with the ideas you
already have: bits, algorithms, careful arithmetic and clear thinking.

### Machines that learn

**The question.** How can a computer get better at a task from examples, without anyone
writing the rules? And can we trust what it has learned?

**Why it matters.** Learning systems now translate languages, read medical scans and
help scientists. They also make mistakes in ways that are hard to predict, so the world
needs people who understand them from the bottom up.

**A first experiment.** You have pairs of numbers: 10 → 50, 20 → 68, 30 → 86. Guess the rule
`y = a * x + b` by trying values of `a` and `b` in Python and printing how far your answers
are from the real ones. You have just done, by hand, what a learning algorithm does
automatically. (These are Celsius and Fahrenheit; did you find `a = 1.8, b = 32`?)

**Leads.** Melanie Mitchell, *Artificial Intelligence: A Guide for Thinking Humans*; the
free online course *Elements of AI* from the University of Helsinki; Alan Turing's 1950
paper *Computing Machinery and Intelligence*; Google's *Teachable Machine* tool. In this
course: the AI track, starting at Level 2.

### Forecasting weather and climate

**The question.** How far ahead can we predict the weather, and how will the climate
change over the coming century in *your* region?

**Why it matters.** Forecasts save lives in storms and floods, and climate projections guide
decisions worth trillions. Weather forecasting was one of the first jobs ever given to an
electronic computer (on ENIAC, in 1950) and is still one of the biggest computing tasks on
Earth.

**A first experiment.** Earth's surface is about 510 million square kilometres. If a model
puts one point every 10 km in each direction and stacks 100 layers of atmosphere, how many
points is that? If each point needs 1,000 calculations per time step and the model takes a
step every few minutes of simulated time, how many calculations is a ten-day forecast?
Work it out in Python and you will see why weather centres own supercomputers.

**Leads.** Lewis Fry Richardson, *Weather Prediction by Numerical Process* (1922), who
imagined a hall of 64,000 human "computers"; Andrew Blum, *The Weather Machine*; the
European Centre for Medium-Range Weather Forecasts (ECMWF) and the UK Met Office; the 2023
*GraphCast* paper by Lam and colleagues at Google DeepMind on machine-learned weather
forecasting. In this course: the Scientific Computing track.

### Quantum computers

**The question.** When will quantum computers solve a useful problem that no ordinary
computer can, and what will that problem be?

**Why it matters.** For some problems, such as simulating molecules for new medicines and
materials, quantum computers could be enormously faster. Today's machines are small and
noisy, and building reliable ones is one of the great engineering challenges of the century.

**A first experiment.** Describing the state of *n* qubits on an ordinary computer takes
2ⁿ numbers. In Python, print `2 ** 10`, `2 ** 50` and `2 ** 300`. There are roughly 10⁸⁰
atoms in the observable universe. How many qubits does it take before an ordinary computer
could not even write the state down?

**Leads.** Chris Bernhardt, *Quantum Computing for Everyone*; Richard Feynman's 1982 talk
*Simulating Physics with Computers*; IBM's free *Quantum Composer*, where you can drag gates
onto real circuits. In this course: the Quantum Computing track.

### Computing for health and biology

**The question.** Can computers read the code of life well enough to design new medicines,
diagnose disease early and understand how cells work?

**Why it matters.** In 2024 the Nobel Prize in Chemistry went partly to Demis Hassabis and
John Jumper for *AlphaFold*, a program that predicts the 3D shape of proteins from their
sequence of building blocks, a problem biologists had worked on for fifty years.

**A first experiment.** The human genome is about 3.1 billion letters, each one A, C, G or T.
How many bits does each letter need? (Two: four choices.) How many megabytes is one genome
at two bits per letter, and at one byte per letter? Compare it with the photo sizes from
your storage calculator.

**Leads.** Siddhartha Mukherjee, *The Gene*; the online puzzle game *Foldit*, where players
fold proteins; the Protein Data Bank; Jumper and colleagues' 2021 paper in *Nature* on
AlphaFold. In this course: data, algorithms and machine learning for science.

### Computing that uses less energy

**The question.** Data centres and AI use a growing share of the world's electricity. How
can we keep computing more while using less energy?

**Why it matters.** Every calculation costs energy and produces heat. Making computing
efficient is good for the climate, for your phone's battery and for anyone who pays an
electricity bill.

**A first experiment.** Your phone's battery holds roughly 15 watt-hours. If you charge it
once a day, how many kilowatt-hours is that in a year? Now look up how much electricity a
large data centre uses in a year (the International Energy Agency publishes figures) and
work out how many phones that equals.

**Leads.** David MacKay, *Sustainable Energy – Without the Hot Air* (a wonderful book on
estimating with numbers); the International Energy Agency's reports on data centres and AI.
In this course: computer architecture, high-performance computing and the Level 5 module on
frontiers in systems.

### Software you can bet a life on

**The question.** How do we write software that never fails when lives depend on it, in
aircraft, pacemakers, cars and spacecraft?

**Why it matters.** During the Apollo 11 Moon landing, the guidance computer became
overloaded and raised alarms; software designed by Margaret Hamilton's team dropped
low-priority work and kept the landing on track. In 1996, the first Ariane 5 rocket
destroyed itself 37 seconds after launch because a number too big for a 16-bit integer was
converted without a check.

**A first experiment.** The largest number a signed 16-bit integer can hold is
2¹⁵ − 1. Work it out in Python. Then think: what should a program do if a value is bigger
than the space you have for it? Write your answer down; Level 2 will show you what real
machines do.

**Leads.** The story of Margaret Hamilton, who helped give "software engineering" its name;
the official inquiry report into the Ariane 5 Flight 501 failure; Petzold's *Code* for how
numbers live in hardware. In this course: Software Engineering, and Logic and formal
methods at Level 4.

### Technology for everyone

**The question.** How do we build software that works for people who cannot see the screen,
cannot use a mouse, or read a different language?

**Why it matters.** More than a billion people live with some form of disability. Good
design for them almost always makes things better for everyone.

**A first experiment.** Turn on your phone's screen reader (VoiceOver on iPhone, TalkBack on
Android) for ten minutes and try to send a message. Then run one of your own programs and
listen to how its output would sound read aloud. Is it clear?

**Leads.** The Web Content Accessibility Guidelines (WCAG) from the W3C; Don Norman, *The
Design of Everyday Things*. In this course: Human-computer interaction at Level 3.

## Show your work

The habit of showing your work, starting now, is one of the biggest differences between
people who grow quickly as programmers and people who don't.

**Keep a project diary.** One short entry each time you work: what you tried, what broke,
what you learned. When you are stuck, reading yesterday's entry often shows you the answer.

**Comment your code.** Start every program with a few comment lines: what it does, who
wrote it and when. Add a comment above any line that took you more than five minutes to get
right.

**Write a README.** A **README** is a short text file that sits next to your program and tells
a stranger what it is. Use this template:

```text
Recipe scaler
=============
What it does: scales a recipe to any number of people and rounds sensibly.
How to run it: open recipe.py in Python and press Run.
Example: a recipe for 4 people, scaled to 11 -> 2.75 times every quantity.
What I learned: integer division, rounding, and why eggs are hard.
What I'd add next: cups-to-grams conversion.
```

**Put it on GitHub.** **GitHub** is a website where programmers keep and share code. Make a
free account, create a new **repository** (a project folder) with the same name as your
project, and use *Add file → Upload files* in the browser to upload your `.py` file and your
README. You will learn the proper way to do this with Git in *Tools of the trade* in Level 1;
uploading through the browser is a fine start.

**Show a person.** Watch someone use your program without helping. Every time they hesitate,
you have found something to improve. Then write two or three sentences about what you
changed: that is your first piece of technical writing.

:::challenge Capstone challenge: The Explainer Machine
Build an interactive program that **teaches** someone one idea from *How computers work*:
binary numbers, how text becomes bytes, how big a photo is, or how a message crosses the
internet.

Your Explainer Machine should:

1. greet the learner by name and explain the idea in three or four short, clear screens of text;
2. work through one example using the learner's own input (their age in binary, their name
   as code numbers, the size of a photo with dimensions they choose);
3. ask three quiz questions, mark them fairly and give a final score with a helpful message;
4. never crash, whatever the learner types.

Before you code, write the whole design as pseudocode and draw a flowchart. Test it with
three people who have never studied computing, keep a bug log of everything that went wrong,
and publish the program, the flowchart and a README on GitHub. If a twelve-year-old can learn
binary from your program, you have done something many textbooks fail to do.
:::
