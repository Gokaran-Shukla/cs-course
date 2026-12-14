---
title: "Build your own: Core projects"
lead: "You now hold the core of a computer science degree, from pointers to proofs to graphs, which is enough to build systems that once filled whole research labs."
---

Level 2 is where computer science stops being "programming" and becomes a discipline. You
can write C that talks to the machine, reason about algorithms with recurrences, think in
graphs and probabilities, design a database, read a packet trace and draw a finite
automaton. The projects on this page each combine several of those ideas, because that is
where the interesting work is.

## Why build your own

A core-level project is the first time you can build something *from first principles*
that real software also does: a version-control system, an emulator, an interpreter, a
search engine. Building a small version of a real tool is the fastest way to understand the
real one, and it makes your later reading of professional code far easier.

**How to choose.** Choose a project that crosses at least two tracks. An emulator is
architecture *and* C; a search engine is data structures *and* linear algebra *and*
probability. Ask yourself which module you found hardest; a project that uses it will turn
a weakness into a strength.

**How to scope it.** Find the **core loop** of the thing you are building (fetch-decode-execute
for an emulator, read-eval-print for an interpreter, crawl-index-rank for a search engine)
and build only that first, end to end, badly. Then improve one stage at a time. Write your
Must/Should/Could lists, and plan in weekly milestones: four to eight weeks is right for most
ideas below.

**How to finish.** Keep a test suite growing alongside the code. For anything numerical,
compare against a trusted implementation (NumPy, SQLite, a reference emulator). For anything
performance-related, write down your hypothesis before you measure.

**How to show it.** A repository with continuous integration, a design document explaining
your main decisions, and a write-up with at least one measurement.

:::note What "done" means at this level
Your project is done when:

1. the core loop works end to end, and the Must list is complete;
2. there is a short **design document** (one to three pages): the main data structures and
   algorithms, the alternatives you rejected, and why;
3. tests run automatically on every push, and cover edge cases you can name;
4. you have **measured** something (speed, memory, accuracy) and explained the result in
   terms of what you learned: Big-O, caches, probability, whichever applies;
5. C code runs cleanly under valgrind or AddressSanitizer, and Python code passes a type
   checker such as mypy.
:::

## Project ideas

### 1. Write your own Git

Git is a small, beautiful idea: a **content-addressed** store of files, directory trees and
commits, each named by the hash of its contents, linked into a directed acyclic graph.
Build a minimal Git clone that can `init`, `add`, `commit`, `log` and `checkout`, and that
real Git can read.

**What you'll practise:** *Python in depth*; *Core data structures* (hash tables, trees);
*Graph algorithms* (DAGs and traversal); *Discrete mathematics* (relations and partial
orders).

**Leads**

- **First step:** in a real Git repository, run `git cat-file -p HEAD` and follow the hashes
  from commit to tree to file. Draw what you find.
- **Milestones:**
    1. `hash-object` and `cat-file`: store a file as a zlib-compressed object named by its SHA-1.
    2. `write-tree` and `commit-tree`.
    3. `log` (walking parent links) and `checkout`.
    4. A `merge-base` command that finds the lowest common ancestor of two commits.
- **The hard part:** byte-exact formats. If your object differs from Git's by one byte, the
  hash differs completely. Compare your output with `git hash-object` on the same file, and
  read the binary format of tree entries very carefully.
- **Tools:** Python, `hashlib`, `zlib`, real Git as your reference implementation.
- **Read:** Thibault Polge, *Write Yourself a Git*; Scott Chacon and Ben Straub, *Pro Git*
  (the chapter on Git internals).

**Stretch goals:** a three-way merge using your edit-distance code; `status` with an
index file; packfiles.

### 2. A CHIP-8 emulator

CHIP-8 is a tiny virtual machine from the 1970s with 35 instructions, 4 KB of memory and a
64×32 screen. Writing an emulator for it is the classic first step into emulation, and it
makes the fetch-decode-execute cycle completely concrete.

**What you'll practise:** *C and the machine*; *Computer architecture* (instruction sets,
the datapath); *Digital logic and data representation* (bit manipulation, two's complement).

**Leads**

- **First step:** read a CHIP-8 technical reference and write a disassembler that prints
  the instructions in a program file. No execution yet.
- **Milestones:**
    1. The CPU state (registers, program counter, stack, timers) and the fetch-decode loop.
    2. Arithmetic and jump instructions, tested one by one.
    3. Drawing sprites with XOR, using SDL2 for the window and keyboard.
    4. Pass the standard CHIP-8 test ROMs, then play a public-domain game.
- **The hard part:** ambiguous instructions. Several instructions behaved differently on
  different historical interpreters (shifts and memory loads, for example). Make each
  behaviour a configurable "quirk", and say in your README which you chose and why.
- **Tools:** C (or Python first, then C), SDL2, the community CHIP-8 test ROMs.
- **Read:** Cowgod's *Chip-8 Technical Reference*; Noam Nisan and Shimon Schocken, *The
  Elements of Computing Systems*.

**Stretch goals:** the SUPER-CHIP extensions; a debugger with breakpoints and a register
view; then a Game Boy emulator, a much bigger but well-documented next step.

### 3. A Lisp interpreter

A Lisp interpreter fits in a few hundred lines, and writing one teaches you parsing,
environments, closures and recursion all at once. Build one, then write programs in your own
language.

**What you'll practise:** *Functional programming*; *Python in depth* (closures,
first-class functions); *Automata and formal languages* (tokenising, grammars); *Core data
structures* (dictionaries for environments).

**Leads**

- **First step:** a tokeniser and a parser that turn `(+ 1 (* 2 3))` into a nested Python list.
- **Milestones:**
    1. Evaluate numbers, symbols and arithmetic.
    2. `define`, `if`, `lambda` with lexical scoping, using a chain of environments.
    3. A read-eval-print loop (REPL) with helpful error messages.
    4. Recursion deep enough to compute `(fib 25)`, and a test suite of small programs.
- **The hard part:** closures. A `lambda` must remember the environment where it was
  *created*, not where it is *called*. Write a test with a counter-maker function: if two
  counters share state, your scoping is wrong.
- **Tools:** Python (or Haskell, to practise the functional track), pytest.
- **Read:** Peter Norvig's essay *(How to Write a (Lisp) Interpreter (in Python))*; Harold
  Abelson and Gerald Jay Sussman, *Structure and Interpretation of Computer Programs*,
  chapter 4.

**Stretch goals:** tail-call optimisation; macros; rewrite the core in Haskell with an
algebraic data type for expressions.

### 4. A pathfinding visualiser in the browser

Click to draw walls on a grid, choose an algorithm, and watch breadth-first search,
Dijkstra and A* explore. Make the difference between an uninformed and an informed search
visible to anyone.

**What you'll practise:** *JavaScript and the web platform*; *Graph algorithms* (BFS,
Dijkstra); *Introduction to artificial intelligence* (informed search and A*); *Core data
structures* (heaps).

**Leads**

- **First step:** draw a clickable grid with HTML and CSS, and store walls in a JavaScript
  array.
- **Milestones:**
    1. BFS, animated one step per animation frame.
    2. A binary heap priority queue in JavaScript, tested on its own.
    3. Dijkstra with weighted cells ("mud" costs 5), and A* with Manhattan distance.
    4. Show counts of nodes expanded and path cost, so users can compare algorithms.
- **The hard part:** animating a search without freezing the page. Write each algorithm as a
  JavaScript **generator** that `yield`s after expanding a node, and drive it from
  `requestAnimationFrame`.
- **Tools:** plain JavaScript, HTML canvas or CSS grid; deploy as a static site with GitHub
  Pages.
- **Read:** Stuart Russell and Peter Norvig, *Artificial Intelligence: A Modern Approach*
  (the chapters on search); Amit Patel's *Red Blob Games* articles on A*.

**Stretch goals:** maze generation built in; bidirectional search; an admissible versus an
inadmissible heuristic, side by side, showing when A* stops finding the shortest path.

### 5. A puzzle solver with constraint propagation

Sudoku, KenKen, nonograms, Kakuro: each is a **constraint satisfaction problem**. Build a
general solver that combines backtracking with constraint propagation, then plug in three
different puzzles.

**What you'll practise:** *Introduction to artificial intelligence* (constraint
satisfaction); *Algorithm design techniques* (backtracking and branch and bound);
*Discrete mathematics* (counting).

**Leads**

- **First step:** a plain backtracking Sudoku solver, and a count of how many nodes it
  explores on an easy and a hard puzzle.
- **Milestones:**
    1. A general `CSP` class: variables, domains and constraints.
    2. Forward checking and the minimum-remaining-values heuristic; compare node counts.
    3. Arc consistency (AC-3).
    4. Two more puzzle types expressed as CSPs with no change to the solver.
- **The hard part:** undoing propagation when you backtrack. Copying all domains at every
  step is simple but slow; keeping a "trail" of changes to undo is fast but fiddly. Do the
  simple version first and measure before optimising.
- **Tools:** Python, pytest, public collections of hard Sudoku puzzles.
- **Read:** Peter Norvig's essay *Solving Every Sudoku Puzzle*; Russell and Norvig, *AI: A
  Modern Approach*, the CSP chapter.

**Stretch goals:** encode Sudoku as a SAT problem and hand it to a SAT solver such as the one
in the `pycosat` or `python-sat` packages; generate puzzles with a unique solution.

### 6. A search engine for a small corner of the web

Crawl or download a few thousand documents (Wikipedia articles on one topic, a mailing-list
archive, your university's course pages), build an **inverted index**, rank results with
TF-IDF, and combine it with **PageRank** computed from the links.

**What you'll practise:** *Core data structures* (hash tables, heaps for top-k); *Linear
algebra for computing* (eigenvectors); *Probability and statistics* (random walks); *Graph
algorithms*; *Databases*.

**Leads**

- **First step:** use an existing dump rather than crawling live: a Wikipedia subset or a
  dataset from the Stanford SNAP collection with documents and links.
- **Milestones:**
    1. Tokenise and build an inverted index from each word to the documents containing it.
    2. TF-IDF ranking and a command-line search with the top 10 results.
    3. PageRank by power iteration; check it against `networkx.pagerank`.
    4. Evaluate: write 20 queries with the documents you think should come first, and measure
       precision at 10 for TF-IDF alone and with PageRank.
- **The hard part:** dangling pages (with no outgoing links) and convergence. Read how the
  damping factor fixes both, and test that your PageRank values sum to 1.
- **Tools:** Python, NumPy, SciPy sparse matrices, networkx (as a checker only), SQLite for
  storage.
- **Read:** Sergey Brin and Lawrence Page, *The Anatomy of a Large-Scale Hypertextual Web
  Search Engine* (1998); Christopher Manning, Prabhakar Raghavan and Hinrich Schütze,
  *Introduction to Information Retrieval*.

**Stretch goals:** phrase queries using positions in the index; BM25 ranking; spelling
correction with edit distance.

### 7. Epidemics on networks

The simple SIR model treats a population as perfectly mixed. Real people live on networks.
Simulate an epidemic spreading on random, small-world and scale-free networks and discover
how the network's shape changes everything.

**What you'll practise:** *Scientific programming with NumPy*; *Probability and statistics*;
*Graph algorithms*; *Calculus and optimisation for CS* (differential equations, informally).

**Leads**

- **First step:** solve the classic SIR differential equations with `scipy.integrate.solve_ivp`
  and plot the epidemic curve.
- **Milestones:**
    1. A stochastic simulation on a network: each step, each infected node infects each
       neighbour with probability β and recovers with probability γ.
    2. Compare Erdős–Rényi, Watts–Strogatz and Barabási–Albert networks with the same average
       degree.
    3. Run hundreds of simulations per setting and plot the mean and spread of outbreak size.
    4. Test vaccination strategies: random people versus the most connected.
- **The hard part:** speed and statistics. Vectorise the infection step with NumPy (or use
  adjacency matrices), and always report the spread across runs, not one lucky simulation.
- **Tools:** NumPy, SciPy, networkx, matplotlib.
- **Read:** Duncan Watts and Steven Strogatz, *Collective dynamics of 'small-world' networks*
  (1998); Romualdo Pastor-Satorras and Alessandro Vespignani, *Epidemic spreading in
  scale-free networks* (2001); Mark Newman, *Networks*.

**Stretch goals:** use a real contact network from the SNAP collection; estimate β and γ from
a simulated outbreak by fitting.

### 8. Your own `malloc`

Every C program you have written asked `malloc` for memory. Now write it. Build an
allocator that manages a big block of memory with a free list, then make it faster and less
wasteful.

**What you'll practise:** *C and the machine* (pointers, dynamic memory, undefined
behaviour); *Operating systems* (memory virtualisation); *Core data structures* (linked
lists); *Computer architecture* (alignment).

**Leads**

- **First step:** a "bump" allocator that never frees, to get the pointer arithmetic and
  alignment right.
- **Milestones:**
    1. An implicit free list with headers storing block size and an allocated bit.
    2. Coalescing of neighbouring free blocks (boundary tags).
    3. An explicit, segregated free list for speed.
    4. A benchmark of traces of random `malloc`/`free` calls, measuring throughput and
       **utilisation** (how much of the heap holds live data).
- **The hard part:** corrupting your own data structures. Write a heap checker that walks
  every block and asserts your invariants (no two free blocks adjacent, sizes add up,
  alignment correct), and call it after every operation while debugging.
- **Tools:** C, gcc or clang with `-fsanitize=address`, gdb, valgrind.
- **Read:** Randal Bryant and David O'Hallaron, *Computer Systems: A Programmer's Perspective*,
  the dynamic memory allocation chapter; Paul Wilson and colleagues' survey *Dynamic Storage
  Allocation: A Survey and Critical Review* (1995).

**Stretch goals:** a `realloc` that grows in place when it can; thread safety; compare with
your system's `malloc` on the same traces.

### 9. A chat system with a protocol you design

Design a small text protocol for chat (log in, join a room, send, leave), write it down as a
specification, then implement a server and a client with sockets. Anyone who reads your
specification should be able to write a compatible client.

**What you'll practise:** *Computer networks* (sockets, TCP, the application layer);
*Operating systems* (threads and concurrency); *Automata and formal languages* (protocol
state machines).

**Leads**

- **First step:** an echo server and client with Python's `socket` module.
- **Milestones:**
    1. A written specification: message formats, the state machine for a connection, and
       error codes.
    2. A threaded server that handles many clients and many rooms.
    3. **Framing**: TCP is a byte stream, so decide how a receiver knows where a message ends
       (a length prefix or a delimiter), and test with messages split across reads.
    4. A test client that floods the server and checks every message arrives once, in order.
- **The hard part:** shared state between threads. Two clients joining the same room at once
  can corrupt your room list. Protect it with a lock, and write a test that tries hard to
  trigger the race.
- **Tools:** Python `socket` and `threading` (or C), Wireshark to look at your own packets.
- **Read:** James Kurose and Keith Ross, *Computer Networking: A Top-Down Approach*; the IRC
  protocol specification (RFC 1459), as a historical model.

**Stretch goals:** rewrite the server with `asyncio`; a browser client using WebSockets;
end-to-end encryption, after *Cryptography* in Level 3.

### 10. A database-backed app for a real group

A club's equipment, a lab's chemicals, a family recipe archive: find a real group with a
real data problem, design the database properly, and build a small web front end.

**What you'll practise:** *Databases* (schema design, normalisation, joins, indexes,
transactions); *JavaScript and the web platform*; *Python in depth*.

**Leads**

- **First step:** interview your users. Write down what they need to look up, how often, and
  what goes wrong today.
- **Milestones:**
    1. An entity-relationship diagram and a schema in third normal form.
    2. The ten queries your users need, written and tested in SQL against sample data.
    3. A small web front end (Flask or FastAPI with plain JavaScript) for the common tasks.
    4. Indexes chosen by looking at `EXPLAIN QUERY PLAN`, with before and after timings on a
       large generated dataset.
- **The hard part:** transactions. "Borrow an item" must check it is available *and* record
  the loan as one atomic step. Test what happens when two people borrow the last item at once.
- **Tools:** SQLite, Python with Flask or FastAPI, JavaScript, pytest.
- **Read:** Abraham Silberschatz, Henry Korth and S. Sudarshan, *Database System Concepts*;
  the SQLite documentation on query planning.

**Stretch goals:** user accounts with properly hashed passwords; a full-text search
feature; deploy it for your group to use.

### 11. An image lab with linear algebra

Build a small image-processing toolkit with NumPy only: convolution filters, edge detection,
resizing, and compression with the SVD. Then use the same linear algebra to recognise faces
with **eigenfaces**.

**What you'll practise:** *Linear algebra for computing* (the SVD, projections, eigenvalues);
*Scientific programming with NumPy* (vectorisation, broadcasting); *Probability and
statistics*.

**Leads**

- **First step:** load an image as a NumPy array and write a 3×3 blur by hand with loops,
  then vectorised; compare the speed.
- **Milestones:**
    1. Sobel edge detection and a Gaussian blur.
    2. SVD compression: keep the top *k* singular values and plot quality (error) against
       storage for *k* from 1 to 200.
    3. Eigenfaces: on a public face dataset, project faces onto the top principal components
       and recognise them by nearest neighbour.
    4. Measure recognition accuracy against the number of components.
- **The hard part:** the face recognition is easy to get *too* good by accident. Keep the test
  people's photos out of the data used to compute the components, or your accuracy is a lie.
- **Tools:** NumPy, matplotlib, scikit-learn only for loading datasets such as the Olivetti
  faces.
- **Read:** Gilbert Strang, *Introduction to Linear Algebra*; Matthew Turk and Alex Pentland,
  *Eigenfaces for Recognition* (1991).

**Stretch goals:** seam carving (content-aware resizing) with dynamic programming; compare
SVD compression with JPEG at the same file size.

### 12. A game-playing AI that beats you

Choose a two-player game you know well (Othello, Checkers, Nine Men's Morris, or a game of
your own design), write the rules engine, and build an AI with minimax, alpha-beta pruning
and an evaluation function you tune. Then play it until it wins.

**What you'll practise:** *Introduction to artificial intelligence* (adversarial search);
*Algorithm design techniques*; *Core data structures* (hash tables for a transposition
table); *Probability and statistics* (measuring win rates).

**Leads**

- **First step:** the rules engine with a function that lists legal moves, tested on positions
  you set up by hand.
- **Milestones:**
    1. Plain minimax to depth 3.
    2. Alpha-beta pruning with good move ordering; count nodes searched with and without.
    3. Iterative deepening with a time limit, and a transposition table using Zobrist hashing.
    4. Tune the evaluation function by self-play: two versions play 200 games and you keep
       the winner.
- **The hard part:** deciding whether version B is *really* better than version A. Two hundred
  games can still be luck. Compute a confidence interval for the win rate (*Probability and
  statistics*) before you declare a winner.
- **Tools:** Python (then C or Rust for speed), pytest.
- **Read:** Russell and Norvig, *AI: A Modern Approach* (adversarial search); Claude Shannon,
  *Programming a Computer for Playing Chess* (1950).

**Stretch goals:** Monte Carlo tree search, and a comparison with alpha-beta; an opening book.

## Frontier directions

The ideas in Level 2 are not old and settled. Several of them sit right at the edge of
current research, and some recent results would have surprised the authors of your
textbooks.

### Is Dijkstra still the best?

**The question.** How fast can we find shortest paths? For decades, Dijkstra's algorithm with
a good heap seemed to be the end of the story for directed graphs with non-negative
weights.

**Why it matters.** Shortest paths run inside maps, networks and countless other algorithms.
Recent work has changed the picture: in 2022 Aaron Bernstein, Danupon Nanongkai and Christian
Wulff-Nilsen gave a near-linear-time algorithm for graphs with negative weights; in 2024
Haeupler, Hladík, Rozhoň, Tarjan and Tětek showed that Dijkstra with a suitable heap is
"universally optimal" for ordering vertices by distance; and in 2025 Duan, Mao, Mao, Shu and
Yin broke the "sorting barrier" for directed single-source shortest paths. How practical
these new ideas are is an open, active question.

**A first experiment.** Implement Dijkstra with a binary heap and with a simple array, run
both on road networks of increasing size (the DIMACS shortest-path challenge provides some),
and plot time against $n \log n$. Where does your implementation spend its time?

**Leads.** The three papers above; Robert Tarjan's work on heaps. In this course: *Graduate
algorithms* and *Frontiers in theory and algorithms*.

### How fast can we multiply matrices?

**The question.** Multiplying two $n \times n$ matrices the schoolbook way takes about $n^3$
operations. Strassen showed in 1969 it can be done faster. The best exponent $\omega$ known
today is a little below 2.372. Is $\omega = 2$?

**Why it matters.** Matrix multiplication sits under graphics, scientific computing and
almost all of machine learning. In 2022 Fawzi and colleagues at DeepMind used reinforcement
learning (*AlphaTensor*) to discover new fast algorithms for small matrix sizes, a
striking example of AI helping to design algorithms.

**A first experiment.** Implement Strassen's algorithm in NumPy, switching to ordinary
multiplication below a cutoff size. Find the cutoff where it starts to beat your naive
version, and compare both with `numpy.matmul`. Why is the library so much faster than either?

**Leads.** Volker Strassen, *Gaussian Elimination is not Optimal* (1969); Fawzi et al.,
*Discovering faster matrix multiplication algorithms with reinforcement learning* (Nature,
2022); surveys of the exponent of matrix multiplication by Virginia Vassilevska Williams and
colleagues.

### Learned data structures

**The question.** A B-tree or a hash table is designed for *any* data. Could a data structure
that learns the shape of *your* data do better?

**Why it matters.** In 2018 Tim Kraska and colleagues proposed *learned index structures*,
replacing parts of a B-tree with small models that predict where a key lives. This opened a
research area mixing data structures, databases and machine learning, with ongoing debate
about when it pays off.

**A first experiment.** Take a sorted array of a million keys from a real distribution (for
example, timestamps or city populations). Fit a straight line from key to position, then
search only near the predicted position. Compare the number of steps with binary search.
Try it on uniform random keys too. When does the "learned" version win?

**Leads.** Kraska, Beutel, Chi, Dean and Polyzotis, *The Case for Learned Index Structures*
(SIGMOD 2018); later benchmark studies of learned indexes.

### Memory safety without the cost

**The question.** Bugs like buffer overflows and use-after-free, which C makes so easy, are
behind a large share of serious security vulnerabilities. Can we have C-level performance
with guaranteed memory safety?

**Why it matters.** Both Microsoft and the Chromium project have reported that around 70% of
their serious security bugs are memory-safety bugs. Answers being pursued include safe
languages such as Rust, hardware support such as the CHERI capability architecture from the
University of Cambridge, and tools that find bugs automatically.

**A first experiment.** Take your `malloc` or your C hash map, deliberately introduce a
use-after-free and an off-by-one write, and see which tools catch them: compiler warnings,
AddressSanitizer, valgrind. Then read how Rust's borrow checker would reject the same code.

**Leads.** The CHERI project's technical reports; *The Rust Programming Language* by Steve
Klabnik and Carol Nichols. In this course: *Systems programming in Rust* and *Computer
security* at Level 3.

### Networks, epidemics and information

**The question.** How do the structure of a network and the behaviour of the people on it
combine to decide whether a disease, a rumour or a piece of misinformation spreads?

**Why it matters.** Network models informed decisions during the COVID-19 pandemic, and the
same mathematics describes how false stories move across social media. Calibrating such
models with real, messy data is an open problem.

**A first experiment.** Extend your epidemic simulator so that nodes change their behaviour
(reduce contacts) when many neighbours are infected. Does the epidemic curve flatten,
oscillate or split into waves?

**Leads.** Mark Newman, *Networks*; Albert-László Barabási, *Network Science*; the work of
Vespignani's group on computational epidemiology.

### Cryptography after quantum computers

**The question.** RSA, which you can build from *Discrete mathematics*, would be broken by a
large enough quantum computer running Shor's algorithm. What replaces it?

**Why it matters.** In 2024 the US standards body NIST published its first post-quantum
cryptography standards (FIPS 203, 204 and 205), based on lattices and hash functions, and the
world's software is beginning a migration that will take years. Making the new schemes fast,
small and safe against side channels is active work.

**A first experiment.** Implement textbook RSA, then a toy version of **Learning With Errors**
encryption over small numbers in Python. Compare key sizes and speeds. (Never use either for
real secrets.)

**Leads.** Oded Regev's 2005 paper introducing Learning With Errors; Dan Boneh and Victor
Shoup, *A Graduate Course in Applied Cryptography*. In this course: *Cryptography* and
*Advanced security and privacy*.

### The physics of computing

**The question.** What is the minimum energy needed to compute? Rolf Landauer argued in 1961
that erasing one bit must dissipate at least $kT \ln 2$ of energy. Today's chips use many
thousands of times more than this.

**Why it matters.** Computing's share of world energy use is growing quickly. The gap between
Landauer's limit and real hardware means there is, in principle, enormous room to improve, and
ideas such as reversible and adiabatic computing try to close it.

**A first experiment.** Compute $kT \ln 2$ at room temperature in joules. Look up the energy
per operation of a modern processor (from its power and operation rate) and compute the
ratio. Then estimate the Landauer cost of one pass of your SVD over a megapixel image.

**Leads.** Rolf Landauer, *Irreversibility and Heat Generation in the Computing Process*
(1961); Charles Bennett's work on reversible computation. In this course: *Advanced computer
architecture* and *Frontiers in systems*.

### Can AI write correct programs?

**The question.** Language models now write code. How often is it correct, how do we know,
and can we make them prove it?

**Why it matters.** Program synthesis is one of the oldest dreams of computer science.
Benchmarks such as HumanEval (introduced with OpenAI's Codex in 2021) showed rapid progress,
but measuring correctness honestly, including security and edge cases, remains hard.

**A first experiment.** Ask a coding assistant to write five functions you have already
written and tested in Level 2 (your heap, edit distance, a parser). Run your own tests on its
code. Record which bugs it makes, and whether they are the ones you made.

**Leads.** Chen et al., *Evaluating Large Language Models Trained on Code* (2021). In this
course: *Logic and formal methods* and *Frontiers in AI*.

## Show your work

**Repository hygiene.** A README with a one-paragraph summary, a quick start, and a short
demo (a GIF or a screenshot); a `docs/design.md` design document; a licence; tests in CI
with GitHub Actions; a `Makefile` or `pyproject.toml` so the project builds with one command.

**Measure and show.** Every project above has a natural experiment: nodes expanded, cache
behaviour, precision at 10, utilisation. Put one clear plot in your README, with the
setup written down (machine, input sizes, number of repetitions), so someone else could
repeat it.

**Write it up.** Write a 1,500 to 2,500-word technical blog post or report, structured like
this: the problem, why it is interesting, how your design works (with a diagram), one hard
bug and how you found it, results, and what you would do differently. Good write-ups of
student projects are read by recruiters and admissions tutors, and sometimes by the authors
of the tools you used.

**Deploy it.** Browser projects go on GitHub Pages. Command-line tools get an install
command. A database app gets used by the group you built it for. Real users find real bugs.

**Explain it aloud.** Give a ten-minute talk to a study group or a club. If you can explain
your design to someone who has not built it, you understand it.

:::challenge Capstone challenge: Build a computer, then a language for it
In the spirit of *The Elements of Computing Systems*, build a complete, tiny computer stack
from the bottom up:

1. **Hardware:** design a 16-bit CPU in a logic simulator, from gates (or a hardware
   description language), with an ALU, registers and a program counter;
2. **Emulator:** write a cycle-accurate emulator for your CPU in C that agrees with the
   simulator on a test suite of programs;
3. **Assembler:** write an assembler for its instruction set;
4. **Language:** write a compiler from a small language of your own (variables, arithmetic,
   `if`, `while`, functions) to your assembly, using a grammar you specify formally;
5. **Program:** write a real program in your language, such as a game of Life or a sorting
   demonstration, and run it on your emulator.

Document each layer with its specification and tests, and finish with an essay explaining
exactly what happens, layer by layer, when your program adds two numbers. Very few people
ever understand a computer from transistors to programs. You can be one of them.
:::
