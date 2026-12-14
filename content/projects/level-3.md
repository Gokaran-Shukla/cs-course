---
title: "Build your own: Advanced projects"
lead: "With systems, theory and a specialism or two behind you, you can build software that would stand up in industry or a research lab, so aim high and finish it."
---

Level 3 covered the second half of a strong degree: Rust, compilers, operating systems,
databases, distributed systems, security, cryptography, machine learning, numerical methods,
high-performance computing, quantum computing, graphics and human-computer interaction.
Projects at this level are the kind that get people hired, admitted to PhD programmes, or
invited to contribute to famous open-source projects. They are also where you find out which
part of computer science you want to spend the next ten years on.

## Why build your own

A final-year project is usually set by someone else. A project you choose and drive
yourself shows something different: that you can find a worthwhile problem, make design
decisions under uncertainty, and evaluate your own work honestly. Those are exactly the
skills graduate study and senior engineering jobs look for.

**How to choose.** Pick a project in the area you are most curious about, but make sure it
touches a second area: a key-value store in Rust (databases and systems programming), a
fuzzer (security and software construction), a GPU simulation (HPC and numerical methods).
Read one real system's source code or design document in that area before you start; it will
show you what "good" looks like.

**How to scope it.** Write a one-page **proposal**: the problem, the core design, the
evaluation you will run, and the risks. Define a "minimum interesting result": the smallest
outcome that would still teach you something and be worth writing up. Plan for eight to
twelve weeks.

**How to finish.** Build a working skeleton in the first two weeks. Add an evaluation harness
early, so every later change is measured. Keep a lab notebook (a dated text file is enough)
of decisions and results.

**How to show it.** A repository a professional would respect, a report written like a short
paper, and, ideally, a talk or a demo.

:::note What "done" means at this level
Your project is done when:

1. it meets its proposal's minimum interesting result, and the README says honestly which
   stretch goals it did not reach;
2. there is a test suite appropriate to the domain: property-based tests, fault injection,
   differential testing against a reference, or numerical convergence tests;
3. there is a **quantitative evaluation** with baselines, repeated measurements and error bars;
4. there is a 4 to 8-page report in the style of a conference paper: introduction, design,
   implementation, evaluation, related work, limitations;
5. someone else can build and run it from a clean machine using only your instructions.
:::

## Project ideas

### 1. A compiler from your own language to WebAssembly

Design a small, statically typed language (functions, integers, arrays, structs, `while`),
and compile it to WebAssembly, so programs in your language run in any browser at near-native
speed.

**What you'll practise:** *Compilers*; *Programming language concepts* (types and type
checking); *Systems programming in Rust* (or your favourite language); *Advanced computer
architecture*.

**Leads**

- **First step:** write a WebAssembly module by hand in the text format (`.wat`) that adds two
  numbers, assemble it with `wat2wasm`, and call it from JavaScript.
- **Milestones:**
    1. A lexer and a recursive-descent parser producing an abstract syntax tree, with clear
       error messages that point to the line and column.
    2. A type checker.
    3. Code generation to WebAssembly for expressions, then control flow, then functions.
    4. Linear memory for arrays and structs, with a simple bump allocator.
    5. A benchmark suite comparing your compiled code with the same programs in JavaScript.
- **The hard part:** WebAssembly's structured control flow. There is no `goto`: only nested
  `block`, `loop` and branches to enclosing labels. Compile `while` and `break` by thinking of
  labels as a stack, and test with deeply nested loops.
- **Tools:** Rust or OCaml or Python; the WebAssembly Binary Toolkit (`wabt`); a JavaScript
  runtime such as Node.js; `wasmtime`.
- **Read:** Robert Nystrom, *Crafting Interpreters*; Keith Cooper and Linda Torczon,
  *Engineering a Compiler*; the WebAssembly core specification; Haas and colleagues,
  *Bringing the Web up to Speed with WebAssembly* (PLDI 2017).

**Stretch goals:** a register-allocation-free optimiser (constant folding, dead-code
elimination) and its measured effect; garbage collection; a language server for editor support.

### 2. A log-structured key-value store in Rust

Build a persistent key-value store that survives crashes, using the design behind LevelDB and
RocksDB: a write-ahead log, an in-memory table, and sorted files on disk merged in the
background (an **LSM tree**).

**What you'll practise:** *Database internals* (LSM trees, recovery and write-ahead logging);
*Systems programming in Rust* (ownership, error handling, concurrency); *Advanced
algorithms* (Bloom filters); *Software construction* (property-based testing).

**Leads**

- **First step:** a store that appends every write to a log file and rebuilds an in-memory
  map from the log at start-up (the Bitcask design).
- **Milestones:**
    1. A memtable that is flushed to an immutable sorted file (an SSTable) when it is full.
    2. Reads that check the memtable then each SSTable, newest first, with a Bloom filter per
       file to skip most of them.
    3. Compaction that merges files and drops overwritten and deleted keys.
    4. Crash testing: kill the process at random points thousands of times and check that
       no acknowledged write is ever lost.
    5. Benchmarks of write and read throughput against SQLite or `sled`.
- **The hard part:** durability. Data written to a file is not safe until `fsync` returns, and
  even then directory entries need syncing too. Read about how real databases got this wrong,
  and design your crash test to catch it.
- **Tools:** Rust, `proptest` or `quickcheck`, `criterion` for benchmarks.
- **Read:** Patrick O'Neil and colleagues, *The Log-Structured Merge-Tree* (1996); the
  Bitcask paper from Basho; Alex Petrov, *Database Internals*; Martin Kleppmann, *Designing
  Data-Intensive Applications*; Pillai and colleagues, *All File Systems Are Not Created
  Equal* (OSDI 2014).

**Stretch goals:** range scans with iterators; leveled versus tiered compaction and their
write amplification; multi-version concurrency for snapshot reads.

### 3. Distributed systems challenges under fault injection

Implement a series of distributed services (broadcast, a grow-only counter, a replicated log,
a transactional key-value store) and test them under network partitions and message loss
with a harness that checks their guarantees automatically.

**What you'll practise:** *Distributed systems* (replication, consensus, consistency models);
*Network programming and the web stack*; *Systems programming in Rust* or Go;
*Software construction* (testing).

**Leads**

- **First step:** install Maelstrom, the distributed-systems workbench built on the Jepsen
  testing library, and pass its echo workload.
- **Milestones:**
    1. Gossip-based broadcast that tolerates partitions, measuring messages per operation and
       latency.
    2. A grow-only counter as a **CRDT**.
    3. A replicated log with leader election (Raft).
    4. A key-value store with a stated consistency model, checked by Maelstrom's
       linearizability or serializability checker.
- **The hard part:** knowing whether a strange result is a bug or allowed behaviour. Write
  down the exact guarantee (for example, linearizability) *before* testing, and learn to read
  the checker's counterexample histories.
- **Tools:** Maelstrom, Jepsen, Go or Rust or Python.
- **Read:** the *Gossip Glomers* challenges from the company Fly, built on Maelstrom; Diego Ongaro and
  John Ousterhout, *In Search of an Understandable Consensus Algorithm* (2014); Kyle
  Kingsbury's Jepsen analyses of real databases.

**Stretch goals:** reduce message counts with batching while keeping latency low; a
partition-tolerant shopping cart in the style of Amazon's Dynamo paper.

### 4. A hobby operating system

Write a small kernel that boots on real hardware or an emulator, prints to the screen, handles
interrupts, manages memory with paging, and runs two user programs that cannot crash each
other.

**What you'll practise:** *Building an operating system*; *Advanced computer architecture*;
*Systems programming in Rust* (unsafe Rust) or C; *Computer security* (isolation).

**Leads**

- **First step:** follow Philipp Oppermann's *Writing an OS in Rust* series (or the OSDev wiki
  for C) to print a message from a freestanding binary in QEMU.
- **Milestones:**
    1. Interrupt handling: timer and keyboard.
    2. Paging and a physical frame allocator; a kernel heap.
    3. User mode and system calls.
    4. Preemptive scheduling of two user processes; show that one crashing does not stop
       the other.
    5. A tiny file system on a RAM disk.
- **The hard part:** debugging with no operating system underneath you. Set up QEMU with
  `gdb` attached from day one, and write a panic handler that prints registers and a stack
  trace.
- **Tools:** QEMU, gdb, Rust (`no_std`) or C, RISC-V or x86-64.
- **Read:** Remzi and Andrea Arpaci-Dusseau, *Operating Systems: Three Easy Pieces*; the xv6
  book by Russ Cox, Frans Kaashoek and Robert Morris; the OSDev wiki.

**Stretch goals:** copy-on-write `fork`; a network driver for QEMU's virtual network card;
run on a real RISC-V board.

### 5. A path tracer

Render photorealistic images by simulating light: Monte Carlo path tracing with physically
based materials, an acceleration structure, and careful sampling. Then make it fast.

**What you'll practise:** *Computer graphics* (ray tracing, shading); *Probability and
statistics* (Monte Carlo); *Numerical methods*; *Parallel programming*.

**Leads**

- **First step:** work through *Ray Tracing in One Weekend* by Peter Shirley, in a language
  you will want to optimise later (Rust or C++).
- **Milestones:**
    1. Diffuse, metal and glass materials; a camera with depth of field.
    2. A bounding volume hierarchy (BVH), and triangle meshes loaded from OBJ files.
    3. Importance sampling and next-event estimation; measure noise against samples per pixel.
    4. Multithreading across tiles; then a GPU version with CUDA, or with compute shaders.
- **The hard part:** knowing your image is *correct*, not just pretty. Render a scene with a
  known answer (a "furnace test": a white object in uniform white light must vanish) and
  check that the error falls like $1/\sqrt{N}$ with the number of samples $N$.
- **Tools:** Rust or C++, a BVH you write yourself, the Cornell box scene, OBJ models from
  standard repositories such as the Stanford 3D Scanning Repository.
- **Read:** the *Ray Tracing in One Weekend* series; Matt Pharr, Wenzel Jakob and Greg
  Humphreys, *Physically Based Rendering*; James Kajiya, *The Rendering Equation* (1986).

**Stretch goals:** multiple importance sampling; a denoiser; spectral rendering for dispersion
through a prism.

### 6. Reproduce a deep-learning result, honestly

Choose a classic deep-learning paper whose main result can be reproduced on one GPU (batch
normalisation, residual networks on CIFAR-10, dropout, a small sequence model) and reproduce
its key table or figure. Then run one experiment the authors did not.

**What you'll practise:** *Deep learning*; *Machine learning* (evaluation); *Probability and
statistics* (variance across seeds); *High-performance computing*.

**Leads**

- **First step:** write down the exact claim you will test (for example, "a 20-layer residual
  network reaches about 91–92% test accuracy on CIFAR-10") and the paper's training details.
- **Milestones:**
    1. A clean PyTorch training script with configuration files and fixed random seeds.
    2. Reproduce the baseline; then the paper's method; with at least three seeds each.
    3. An **ablation**: remove one component at a time and measure the effect.
    4. Your own extension: a different dataset, a smaller budget, or a robustness test.
- **The hard part:** gaps between your number and the paper's. Before blaming the paper, check
  data augmentation, learning-rate schedules, weight decay on normalisation layers and
  evaluation mode. Record every difference you find; that list is a valuable result in itself.
- **Tools:** PyTorch, torchvision, Weights & Biases or TensorBoard for tracking, one GPU
  (a free cloud notebook is often enough for CIFAR-scale work).
- **Read:** He, Zhang, Ren and Sun, *Deep Residual Learning for Image Recognition* (2016);
  Ioffe and Szegedy on batch normalisation (2015); Ian Goodfellow, Yoshua Bengio and Aaron
  Courville, *Deep Learning*; Andrej Karpathy's essay *A Recipe for Training Neural Networks*.

**Stretch goals:** submit your reproduction to a reproducibility challenge or write it up as
a blog post; train with mixed precision and measure the speed-up.

### 7. A quantum circuit simulator with noise

Build a state-vector simulator, add a density-matrix mode with realistic noise, and use it to
show *why* error correction is needed: run Grover's algorithm and the three-qubit bit-flip code
and watch noise destroy, then partly restore, the answer.

**What you'll practise:** *Quantum computing fundamentals*; *Linear algebra for computing*;
*Scientific programming with NumPy*; *High-performance computing*.

**Leads**

- **First step:** a state-vector simulator that applies one- and two-qubit gates by reshaping
  the state into a tensor, rather than building full $2^n \times 2^n$ matrices.
- **Milestones:**
    1. Grover's search and the quantum Fourier transform, checked against Qiskit or Cirq.
    2. A density-matrix simulator with depolarising and amplitude-damping noise.
    3. The three-qubit bit-flip code: plot logical error rate against physical error rate and
       find where encoding starts to help.
    4. Performance: how many qubits can you simulate in one second, and where does memory
       run out?
- **The hard part:** qubit ordering. Is qubit 0 the leftmost or rightmost bit? Qiskit and many
  textbooks disagree. Pick a convention, write it at the top of your code, and test every gate
  against an independent library.
- **Tools:** NumPy (then Numba or JAX for speed), Qiskit or Cirq as references.
- **Read:** Michael Nielsen and Isaac Chuang, *Quantum Computation and Quantum Information*;
  John Preskill's lecture notes on quantum computation.

**Stretch goals:** a stabiliser (Clifford) simulator that handles hundreds of qubits; run
your circuits on real hardware through a cloud provider and compare with your noise model.

### 8. A scientific simulation on the GPU

Choose a simulation (a lattice Boltzmann fluid, a Barnes–Hut gravity simulation, a
molecular-dynamics code with a Lennard-Jones potential) and take it from a correct, slow
Python version to a fast GPU version, measuring every step.

**What you'll practise:** *High-performance computing*; *Parallel programming* (CUDA, reduce
and scan); *Numerical methods* (integrators, stability); *Advanced computer architecture*
(GPUs).

**Leads**

- **First step:** a simple, obviously correct NumPy version, plus a test that checks a
  conserved quantity (energy, mass or momentum).
- **Milestones:**
    1. Profile it and find the hot loop.
    2. A Numba or C version on the CPU, then with OpenMP.
    3. A CUDA (or CuPy) version; optimise memory access (coalescing, shared memory).
    4. A **roofline** analysis: is your kernel limited by memory bandwidth or by arithmetic?
- **The hard part:** knowing whether a speed-up broke the physics. Keep your slow version as a
  reference and compare results after every optimisation, with a tolerance you justify from
  floating-point error.
- **Tools:** NumPy, Numba, CUDA or CuPy, Nsight Systems and Nsight Compute, `perf`.
- **Read:** Josh Barnes and Piet Hut, *A hierarchical O(N log N) force-calculation algorithm*
  (Nature, 1986); Samuel Williams, Andrew Waterman and David Patterson, *Roofline: An
  Insightful Visual Performance Model* (2009); Daan Frenkel and Berend Smit, *Understanding
  Molecular Simulation*.

**Stretch goals:** multiple GPUs with MPI; mixed precision with an error analysis.

### 9. A coverage-guided fuzzer

Write a fuzzer that mutates inputs, watches which code paths each input exercises, keeps the
inputs that reach new code, and finds crashes in real parsers, then fix one of the bugs it
finds.

**What you'll practise:** *Computer security* (memory-safety vulnerabilities); *Software
construction* (testing strategies, debugging large programs); *Compilers* (instrumentation);
*Advanced algorithms* (randomised algorithms).

**Leads**

- **First step:** a "dumb" fuzzer that flips random bytes in a seed file and runs a small
  parser you wrote, catching crashes.
- **Milestones:**
    1. Coverage feedback, using compiler instrumentation (clang's `-fsanitize-coverage`) or
       Python's `sys.settrace` for Python targets.
    2. A corpus that keeps interesting inputs, and smarter mutations (splicing, dictionary
       tokens).
    3. Crash triage: deduplicate crashes by stack trace and minimise each crashing input.
    4. Compare your fuzzer with AFL++ or libFuzzer on the same target, in coverage over time.
- **The hard part:** fair comparison. Fuzzing is random; a single run proves nothing. Run each
  fuzzer many times for the same duration and compare the distributions, as recommended in
  Klees and colleagues' paper on evaluating fuzz testing.
- **Tools:** clang with sanitizers, AFL++, libFuzzer, a small open-source parser (image, font
  or file-format library) as the target.
- **Read:** Andreas Zeller and colleagues, *The Fuzzing Book*; Klees, Ruef, Cooper, Wei and
  Hicks, *Evaluating Fuzz Testing* (CCS 2018); Michał Zalewski's notes on the design of AFL.

**Stretch goals:** grammar-based fuzzing for a structured format; report a real bug
responsibly to the maintainers.

### 10. An end-to-end encrypted messenger, with a usability study

Implement the core of a modern secure messaging protocol (authenticated key exchange and a
ratchet for forward secrecy) using well-reviewed primitives, write a threat model, and then
test whether real people can use it safely.

**What you'll practise:** *Cryptography* (authenticated encryption, public-key cryptography,
protocols); *Network programming and the web stack* (TLS, APIs); *Computer security* (threat
models); *Human-computer interaction* (usability testing).

**Leads**

- **First step:** a written threat model: who are the attackers, what can they see and change,
  and what must stay secret even if a phone is stolen later?
- **Milestones:**
    1. Key exchange in the style of X3DH and the Double Ratchet, built on libsodium primitives
       (never your own ciphers).
    2. A relay server that sees only ciphertext, and tests showing it cannot read messages.
    3. Key verification ("safety numbers") in the client.
    4. A usability study with five people: can they verify a contact's key without help?
- **The hard part:** the protocol state machine, especially out-of-order and lost messages.
  Write property-based tests that deliver messages in random orders and check every message
  decrypts exactly once.
- **Tools:** libsodium (through PyNaCl or a Rust binding), a simple WebSocket server.
- **Read:** the Signal specifications for X3DH and the Double Ratchet by Moxie Marlinspike and
  Trevor Perrin; Alma Whitten and J. D. Tygar, *Why Johnny Can't Encrypt* (1999); Ross
  Anderson, *Security Engineering*.

**Stretch goals:** group messaging; a formal model of the handshake in a protocol verifier
such as ProVerif or Tamarin. (This is a learning project: never trust it with real secrets.)

### 11. A SAT solver

Build a modern **conflict-driven clause learning** (CDCL) SAT solver, the engine behind
hardware verification and many planning and scheduling tools, and use it to solve puzzles and
reductions you write yourself.

**What you'll practise:** *Computability and complexity* (NP-completeness, reductions);
*Advanced algorithms*; *Systems programming in Rust* or C++; *Software construction*
(differential testing).

**Leads**

- **First step:** a DPLL solver with unit propagation that reads the standard DIMACS CNF
  format, tested on small instances against a known solver.
- **Milestones:**
    1. Two watched literals for fast propagation.
    2. Conflict analysis with first-UIP clause learning and non-chronological backtracking.
    3. The VSIDS decision heuristic and restarts.
    4. Benchmarks on SATLIB or SAT Competition instances, plotting solved instances against
       time and comparing with MiniSat.
- **The hard part:** subtle bugs that make the solver claim "unsatisfiable" wrongly. Check
  every "satisfiable" answer by evaluating the formula, and fuzz your solver against MiniSat
  on thousands of small random formulas.
- **Tools:** C++ or Rust, MiniSat or Kissat as references, SATLIB benchmarks.
- **Read:** Niklas Eén and Niklas Sörensson, *An Extensible SAT-solver* (MiniSat, 2003);
  the *Handbook of Satisfiability* (Biere, Heule, van Maaren and Walsh, eds.); Donald Knuth,
  *The Art of Computer Programming*, Volume 4B (satisfiability).

**Stretch goals:** produce proofs of unsatisfiability in the DRAT format and check them;
encode a scheduling problem from your own life.

### 12. A compressor that beats `gzip`

Write a general-purpose compressor that combines LZ77-style matching with an entropy coder
driven by an adaptive context model, and compare it honestly with `gzip`, `bzip2`, `xz` and
`zstd`.

**What you'll practise:** *Information theory* (entropy, arithmetic coding); *Advanced
algorithms* (hashing, suffix structures); *Systems programming in Rust*; *High-performance
computing* (measuring performance).

**Leads**

- **First step:** measure the order-0 entropy of the files in a standard corpus, which gives
  the best possible size for a coder that ignores context.
- **Milestones:**
    1. An arithmetic coder (or range coder) with an adaptive order-0 model.
    2. Higher-order context models, mixed together.
    3. LZ77 matching with a hash chain to find repeated strings.
    4. A results table: compression ratio, compression speed and decompression speed against
       the standard tools on the Canterbury and Silesia corpora.
- **The hard part:** numerical precision in the arithmetic coder. Use integer arithmetic with
  carefully handled renormalisation, and test round trips on millions of random inputs,
  including empty files and single repeated bytes.
- **Tools:** Rust or C, the Canterbury and Silesia corpora, `zstd` and `xz` for comparison.
- **Read:** David MacKay, *Information Theory, Inference, and Learning Algorithms*; Ziv and
  Lempel's 1977 paper on sequential data compression; Matt Mahoney's *Data Compression
  Explained*.

**Stretch goals:** a Burrows–Wheeler transform mode; a tiny neural network as the context
model, and the trade-off between ratio and speed.

## Frontier directions

### Memory-safe systems at scale

**The open question.** Can the world's most critical systems software, such as kernels,
browsers and network stacks, be moved to memory-safe languages without losing performance or
stability, and how do safe and unsafe code coexist?

**Why it matters.** Memory-safety bugs remain the largest class of serious vulnerabilities.
Rust is now accepted for parts of the Linux kernel and Android, which raises new research
questions about verifying `unsafe` blocks and about interoperability with C.

**A realistic first experiment.** Take a small C library (a parser or a data structure), port
one module to Rust behind the same C interface, fuzz both versions with the same harness, and
compare bugs found and performance.

**Leads.** The Rust for Linux project; RustBelt (Ralf Jung and colleagues, POPL 2018), which
formalised Rust's safety guarantees; studies of `unsafe` Rust usage in the wild.

### Compilers you can trust

**The open question.** Compilers have bugs, and an optimisation that is "obviously" correct
can silently change a program's meaning. How do we build compilers whose correctness is
proved, and how far can that scale?

**Why it matters.** CompCert, a C compiler written and proved correct in the Coq proof
assistant by Xavier Leroy and colleagues, was found to have no bugs in its verified parts by
the Csmith random-testing study (Yang, Chen, Eide and Regehr, PLDI 2011), which found hundreds
of bugs in GCC and LLVM. Extending such guarantees to optimising compilers for modern
languages is ongoing work.

**A realistic first experiment.** Write a differential tester for your own compiler: generate
random programs, run them through your compiler and an interpreter, and compare outputs.
Count and classify the bugs you find.

**Leads.** Xavier Leroy, *Formal verification of a realistic compiler* (CACM 2009); Yang et
al., *Finding and Understanding Bugs in C Compilers*; the Alive2 tool for checking LLVM
optimisations.

### Why do deep networks generalise?

**The open question.** Modern networks have far more parameters than training examples and
can memorise random labels, yet they generalise well on real data. Classical learning theory
does not explain why.

**Why it matters.** Without an explanation, we cannot predict when a model will fail. The
puzzle was sharpened by Zhang, Bengio, Hardt, Recht and Vinyals in *Understanding deep
learning requires rethinking generalization* (ICLR 2017), and phenomena such as "double
descent" (Belkin and colleagues, 2019) have kept it open.

**A realistic first experiment.** Train the same small network on CIFAR-10 with true labels and
with an increasing fraction of random labels. Plot training and test accuracy, and training
time, against the fraction. Then vary the width and look for double descent.

**Leads.** The two papers above; the *Deep Learning* textbook by Goodfellow, Bengio and
Courville; Level 5's *Frontiers in AI*.

### Language models are compressors

**The open question.** Information theory says that a good predictor is a good compressor,
and vice versa. How far does this view of language models go, and what does it tell us about
what they learn?

**Why it matters.** Delétang and colleagues at Google DeepMind showed in *Language Modeling Is
Compression* (ICLR 2024) that large language models, used with arithmetic coding, compress
text, images and audio very well. This links your Level 3 information theory directly to
questions about intelligence and generalisation.

**A realistic first experiment.** Plug a small pretrained character-level model into your
arithmetic coder as the context model. Compare compression ratio and speed with your hand-built
context models and with `zstd`.

**Leads.** Shannon's 1948 paper; MacKay's *Information Theory, Inference, and Learning
Algorithms*; the Hutter Prize for compressing Wikipedia text.

### Below threshold: the road to useful quantum computers

**The open question.** Quantum error correction only helps if physical error rates are below a
threshold. Can we build machines where adding more qubits to a code makes logical errors
*fall*, and keep that up to the millions of qubits useful algorithms need?

**Why it matters.** In 2024 Google Quantum AI reported surface-code memories whose logical
error rate fell as the code grew (*Quantum error correction below the surface code
threshold*, Nature, published 2025). The next challenges are logical gates, real-time decoding
and scale.

**A realistic first experiment.** Extend your density-matrix simulator, or use the Stim
simulator, to run small repetition codes with increasing distance, and plot logical error rate
against physical error rate to find the threshold.

**Leads.** Craig Gidney's Stim simulator; Oscar Higgott's PyMatching decoder; Fowler and
colleagues, *Surface codes: Towards practical large-scale quantum computation* (2012).

### Neural rendering

**The open question.** Can scenes be captured and rendered photorealistically from a handful of
photos, in real time, and edited like ordinary 3D models?

**Why it matters.** *NeRF* (Mildenhall and colleagues, 2020) represented a scene as a neural
network and rendered it by volume rendering; *3D Gaussian Splatting* (Kerbl and colleagues,
SIGGRAPH 2023) made similar quality fast enough for real time. Relighting, editing and
handling moving scenes are open problems.

**A realistic first experiment.** Implement a tiny NeRF for a synthetic scene rendered by your
own path tracer, where you know the ground truth exactly, and measure how quality changes with
the number of input views.

**Leads.** The two papers above; the Nerfstudio framework; *Physically Based Rendering*.

### The end of easy speed-ups

**The open question.** Moore's law has slowed and Dennard scaling (power density staying
constant as transistors shrink) ended in the mid-2000s. Where will the next thousand-fold
improvement in performance per watt come from?

**Why it matters.** John Hennessy and David Patterson argued in their 2018 Turing lecture,
*A New Golden Age for Computer Architecture*, that the answer is domain-specific hardware,
better languages and better software. Every field that computes, from AI to climate science,
depends on getting this right.

**A realistic first experiment.** Take your GPU simulation and measure energy as well as time
(using `nvidia-smi` or RAPL counters on the CPU). Compute joules per simulated step for each
version. Is the fastest version also the most energy-efficient?

**Leads.** Hennessy and Patterson's Turing lecture (CACM 2019); Leiserson and colleagues,
*There's plenty of room at the Top* (Science, 2020).

### Human factors in security

**The open question.** Most real breaches involve people: phishing, reused passwords,
misconfiguration. How do we design security that ordinary people use correctly?

**Why it matters.** Passkeys, built on the FIDO2 and WebAuthn standards, are an attempt to
replace passwords altogether; whether users understand and adopt them is an active area of
usable-security research.

**A realistic first experiment.** Run a small, ethical usability study (with informed consent)
comparing how quickly and how correctly five people set up and use a password manager versus
a passkey. Report errors and confusion, not just time.

**Leads.** Whitten and Tygar's *Why Johnny Can't Encrypt*; the Symposium on Usable Privacy and
Security (SOUPS) proceedings; Lorrie Faith Cranor's work on usable privacy.

## Show your work

**A professional repository.** Clear build instructions that work on a clean machine (test
this in a container); continuous integration that runs unit tests, property tests and a short
benchmark; a `CONTRIBUTING.md` if you want others to join; tagged releases with a changelog.

**An artifact others can rerun.** Put your evaluation in a script that regenerates every
figure in your report from raw data: `make figures`. Record the hardware, software versions
and random seeds. This is the standard expected by artifact-evaluation committees at
conferences such as OSDI, SOSP and PLDI.

**A report like a short paper.** Four to eight pages: abstract, introduction (the problem and
your contribution in three bullet points), background, design, implementation, evaluation
(with baselines and error bars), related work, limitations and future work. Write the
limitations section with as much care as the results.

**Contribute upstream.** If you found a bug in a tool you depended on (a fuzzer target, a
compiler, a library), report it with a minimal reproduction, and send a fix if you can. A
merged pull request to a well-known project is worth more on a CV than almost anything else
at this stage.

**Present it.** Give a 15-minute talk with a live demo at a student society, a local meetup or
a department seminar. Record it and link the video from your README.

:::challenge Capstone challenge: A full-stack system, from silicon to service
Build a small but complete **distributed key-value service** that exercises nearly every
Level 3 track, and evaluate it as a systems researcher would:

1. **Storage:** an LSM-tree storage engine in Rust with a write-ahead log, tested by thousands
   of random crash-and-recover cycles;
2. **Replication:** Raft-based replication across three to five nodes, checked for
   linearizability under partitions with a Jepsen-style harness;
3. **Security:** mutually authenticated TLS between nodes and a written threat model;
4. **Language:** a tiny query language for the service, with a parser and a type checker;
5. **Performance:** a load test with thousands of concurrent clients, a latency distribution
   (median, 99th and 99.9th percentiles), a profile showing where time goes, and one
   optimisation that you justify with measurements;
6. **Write-up:** an 8-page report in conference format, with an artifact that regenerates
   every figure.

Run your harness against your own system until it stops finding bugs, and record each bug it
found: how it showed up, the root cause and the fix. That bug log will teach you more about
building reliable systems than any textbook, and it makes a superb interview story.
:::
