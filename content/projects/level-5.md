---
title: "Build your own: Research projects"
lead: "You have reached the frontier, where nobody knows the answers yet; the projects on this page are invitations to find some of them."
---

Level 5 took you to the edge of current knowledge in theory and algorithms, systems, AI and
quantum computing, and taught you how research itself is planned, funded, mentored and
communicated. At this level a "project" is a **research contribution**: a new theorem, a new
system, a new empirical finding, or a careful refutation of an accepted one. Each idea below
is a seed for a paper or a thesis chapter, not a recipe. The leads point you to the people
and papers to start from; the result is yours to find.

## Why build your own

Original research is the only part of computer science that cannot be taught directly. You
learn it by choosing a problem, being wrong about it many times, and narrowing in on something
true and new. A project of your own, rather than one handed to you, also builds the asset that
matters most for a research career: a **research taste** that others recognise as yours.

**How to choose.** Use the criteria from *Choosing problems*: importance (who would change what
they do if you succeed?), tractability (what is your unfair advantage: a skill, a dataset, a
piece of hardware, a cross-disciplinary angle?), and timeliness (why is now the right moment?).
Prefer problems where partial progress is still publishable. Talk to at least two people who
work in the area before committing.

**How to scope it.** Write the abstract of the paper you hope to write, before you start. Then
write the abstract of the paper you would write if the main idea fails. If the second abstract
is worthless, reduce the risk or change the problem. Plan in three-month stages, each ending in
something shareable: a note, a talk, a preprint.

**How to finish.** Research never feels finished. Set a submission deadline, and decide in
advance what result is "enough" for that paper. Keep a research log, review it weekly, and kill
lines of attack that have produced nothing for a month.

**How to show it.** Peer-reviewed publication, open artifacts, talks, and code others build on.

:::note What "done" means at this level
A research project is done, for now, when:

1. you can state its contribution in one sentence that an expert would accept as new;
2. the evidence would satisfy a demanding referee at a top venue: complete proofs, or
   experiments with strong baselines, ablations, statistical care and released artifacts;
3. it is written up and submitted (or posted as a preprint), with limitations and negative
   results reported honestly;
4. you have presented it to an audience of experts and incorporated their criticism;
5. you know what the next paper is.
:::

## Project ideas

### 1. A new fine-grained lower bound

Choose a problem with a polynomial-time algorithm that nobody has improved for years (a string
or sequence-similarity variant, a dynamic graph problem, a geometric problem, a problem from
bioinformatics or databases) and prove a conditional lower bound that explains why, or find the
faster algorithm.

**What you'll practise:** *Frontiers in theory and algorithms* (fine-grained complexity, open
problems seminar); *Computational complexity theory*; *Graduate algorithms*; *Doing research*.

**Leads**

- **First step:** list every known algorithm and lower bound for your problem and its nearest
  neighbours; draw the reductions between them as a graph.
- **Milestones:**
    1. A reduction from Orthogonal Vectors, 3SUM, APSP or a hypothesis about hitting sets to a
       *special case* of your problem.
    2. A tight bound: matching the reduction's exponent with an algorithm.
    3. Extensions to approximate, dynamic or parameterised versions.
    4. A paper-ready write-up with full proofs, checked by a colleague line by line.
- **Hint for the hardest part:** the gadgets. Successful reductions usually encode a vector
  (or a triple) as a short string or small subgraph whose "score" counts exactly the
  coordinates you need; design the gadget on paper for dimension 1 and 2 before generalising.
- **Tools:** paper and whiteboard; small brute-force programs to test gadgets exhaustively.
- **Read:** Virginia Vassilevska Williams's survey on fine-grained complexity; Abboud, Backurs
  and Vassilevska Williams, *Tight Hardness Results for LCS and other Sequence Similarity
  Measures* (FOCS 2015); Bringmann and Künnemann, *Quadratic Conditional Lower Bounds for String
  Problems and Dynamic Time Warping* (FOCS 2015).

**Stretch goals:** an equivalence (both directions) between your problem and a core problem.

### 2. Learning-augmented algorithms for a new problem

Pick an online or data-structure problem that matters in practice (cache replacement in a
specific system, job scheduling on a cluster, index maintenance, matching in a marketplace),
design an algorithm that uses predictions, prove consistency and robustness bounds, and test it
with real learned predictors on real traces.

**What you'll practise:** *Frontiers in theory and algorithms* (learning-augmented algorithms);
*Graduate algorithms* (online algorithms); *Machine learning*; *Experimental methods and
reproducibility*.

**Leads**

- **First step:** formalise the prediction you would get in practice and an error measure that
  is both natural for the predictor and useful for analysis.
- **Milestones:**
    1. A simple algorithm with provable consistency and robustness.
    2. A lower bound showing the trade-off between them is necessary (or nearly tight).
    3. Experiments on public traces with predictors of varying quality, including adversarial
       corruption of the predictions.
    4. A comparison with the best classical and the best "trust the predictor" algorithms.
- **Hint for the hardest part:** the error measure. Many papers fail because their measure is
  convenient for proofs but meaningless for real predictors. Check that your measure correlates
  with actual performance on the traces.
- **Tools:** Python, real traces (cache traces from storage workloads, public cluster traces
  such as Google's Borg traces), scikit-learn or PyTorch for predictors.
- **Read:** Mitzenmacher and Vassilvitskii's chapter in *Beyond the Worst-Case Analysis of
  Algorithms* (Roughgarden, ed.); Lykouris and Vassilvitskii (ICML 2018); Purohit, Svitkina and
  Kumar (NeurIPS 2018).

**Stretch goals:** predictions that are learned *with* the algorithm's objective rather than
separately.

### 3. Can almost-linear-time flow be made practical?

In 2022 Chen, Kyng, Liu, Peng, Probst Gutenberg and Sachdeva gave an almost-linear-time
algorithm for maximum flow and minimum-cost flow. Its components (interior-point methods,
dynamic data structures, low-stretch trees) are far from practical today. Find out which parts
can be engineered to beat existing solvers, and on which inputs.

**What you'll practise:** *Frontiers in theory and algorithms* (almost-linear-time graph
algorithms); *Graduate algorithms* (algorithm engineering); *Computational science at scale*
(Krylov methods, sparse matrices).

**Leads**

- **First step:** implement a Laplacian-system solver based on approximate Gaussian elimination
  and compare it with conjugate gradients and algebraic multigrid on graph Laplacians from real
  networks.
- **Milestones:**
    1. An interior-point method for min-cost flow using your Laplacian solver for each step.
    2. Profiling to find where theory's constants bite.
    3. Benchmarks against network-simplex and push-relabel solvers on DIMACS-style instances.
    4. A clear map of the instance classes where the new approach wins, if any.
- **Hint for the hardest part:** numerical conditioning gets worse as the interior-point method
  converges. Monitor residuals and condition estimates at every iteration, and expect to need
  preconditioning tricks the theory papers do not mention.
- **Tools:** Julia (Daniel Spielman's Laplacians.jl) or C++, LEMON or OR-Tools as baselines.
- **Read:** Chen and colleagues, *Maximum Flow and Minimum-Cost Flow in Almost-Linear Time*
  (FOCS 2022); Kyng and Sachdeva, *Approximate Gaussian Elimination for Laplacians: Fast, Sparse,
  and Simple* (FOCS 2016); Spielman and Teng's work on nearly-linear-time Laplacian solvers.

**Stretch goals:** a negative result explaining precisely why a component cannot be practical,
which is just as publishable as a positive one.

### 4. Energy-aware LLM serving

Build a serving system (or extend an open one) that schedules requests, batches and model
precision to minimise **energy per useful token** subject to latency targets, and measure it on
real hardware with real request traces.

**What you'll practise:** *Frontiers in systems* (systems for large-scale AI training and
serving, energy and sustainable computing); *Systems research seminar*; *Transformers and large
language models* (efficient training and inference).

**Leads**

- **First step:** measure energy per token for an open model in vLLM across batch sizes, prompt
  lengths and GPU power caps, using NVML counters.
- **Milestones:**
    1. An energy model that predicts measured energy from batch shape and GPU frequency.
    2. A scheduler that chooses batch composition and GPU frequency per step to meet a latency
       SLO at minimum energy.
    3. Evaluation on public conversation traces against vLLM's default scheduler.
    4. Separate the prefill and decode phases (as in disaggregated serving) and study the energy
       consequences.
- **Hint for the hardest part:** measurement. Power readings lag and average over windows;
  validate your per-request attribution with controlled micro-benchmarks before trusting
  any end-to-end numbers.
- **Tools:** vLLM, PyTorch, NVML, Zeus.
- **Read:** Kwon and colleagues, *Efficient Memory Management for Large Language Model Serving
  with PagedAttention* (SOSP 2023); Yu and colleagues, *Orca* (OSDI 2022); Zhong and colleagues,
  *DistServe* (OSDI 2024); You, Chung and Chowdhury, *Zeus* (NSDI 2023).

**Stretch goals:** carbon-aware scheduling across data centres in different grid regions.

### 5. A verified crash-safe storage component

Write a small but real storage component (a write-ahead log, a copy-on-write B-tree, or a
journaling layer) in Rust, verify its crash safety with Verus or in Dafny, and measure how close
its performance is to an unverified equivalent.

**What you'll practise:** *Frontiers in systems* (formally verified systems); *Logic and formal
methods*; *Database internals*; *Type systems and semantics*.

**Leads**

- **First step:** write the specification as an abstract state machine (what the log *means*
  after any crash) before any implementation.
- **Milestones:**
    1. A verified in-memory version.
    2. A crash model for the disk (which writes may be lost or reordered) and a proof that recovery
       restores a state the specification allows.
    3. Performance comparison with an unverified implementation.
    4. Analysis of proof effort: lines of proof per line of code, and where the effort went.
- **Hint for the hardest part:** crash reasoning. Model the disk as a set of possible states
  after each operation; prove an invariant over *every* possible crash point rather than
  reasoning about individual executions.
- **Tools:** Verus or Dafny, Rust, a crash-testing harness to cross-check the proof's assumptions.
- **Read:** Chen and colleagues, *Using Crash Hoare Logic for Certifying the FSCQ File System*
  (SOSP 2015); Chajed and colleagues, *Verifying concurrent, crash-safe systems with Perennial*
  (SOSP 2019); Lattuada and colleagues, *Verus* (OOPSLA 2023).

**Stretch goals:** concurrency, or proofs written with the help of a language model, with careful
accounting of how much help it gave.

### 6. Data structures for disaggregated memory

CXL-attached memory and memory pooling give servers access to large, slower "far" memory. Design
a data structure or a page-placement policy that adapts to this tiering, and evaluate it on
emulated or real hardware.

**What you'll practise:** *Frontiers in systems* (disaggregated and memory-centric systems);
*Advanced computer architecture*; *Database internals*.

**Leads**

- **First step:** emulate far memory with a remote NUMA node and measure the latency and
  bandwidth gap for different access patterns.
- **Milestones:**
    1. A baseline: an existing index (B+ tree, hash table) placed naively.
    2. Your design: hot/cold separation, prefetching or a layout tuned for the far tier.
    3. Evaluation on standard key-value workloads such as YCSB, with tail latencies.
    4. A cost model that explains *when* your design wins.
- **Hint for the hardest part:** emulation can mislead; NUMA nodes are faster than real CXL
  devices. Report results across a range of added latencies and say clearly which conclusions
  depend on it.
- **Tools:** Linux NUMA tools (`numactl`), Intel Memory Latency Checker, YCSB.
- **Read:** Ruan and colleagues, *AIFM: High-Performance, Application-Integrated Far Memory* (OSDI
  2020); Li and colleagues, *Pond: CXL-Based Memory Pooling Systems for Cloud Platforms* (ASPLOS
  2023); Maruf and colleagues, *TPP: Transparent Page Placement for CXL-Enabled Tiered-Memory*
  (ASPLOS 2023).

**Stretch goals:** a version for GPU memory and host memory, which face the same problem.

### 7. Reverse-engineering a learned algorithm

Train small transformers on algorithmic tasks (modular arithmetic, sorting, graph connectivity,
a formal language), fully reverse-engineer the algorithm one of them learned, then test whether
the same method finds the same mechanism in a larger pretrained model.

**What you'll practise:** *Frontiers in AI* (mechanistic interpretability, theory of deep
learning); *Transformers and large language models*; *Linear algebra for computing*.

**Leads**

- **First step:** reproduce grokking on modular addition and the Fourier-based mechanism
  described by Nanda and colleagues.
- **Milestones:**
    1. A new task where the mechanism is unknown; train to perfect generalisation.
    2. A mechanistic hypothesis, tested by causal interventions (activation patching, ablations).
    3. Sparse autoencoders on the residual stream; do their features match your circuit?
    4. A search for the same mechanism in an open pretrained model.
- **Hint for the hardest part:** confirming a hypothesis rather than telling a story. Define a
  quantitative test in advance (for example, how much loss is recovered when only your circuit is
  kept), and report it even when it is disappointing.
- **Tools:** PyTorch, TransformerLens, SAELens.
- **Read:** Power and colleagues, *Grokking: Generalization Beyond Overfitting on Small
  Algorithmic Datasets* (2022); Nanda and colleagues, *Progress measures for grokking via
  mechanistic interpretability* (ICLR 2023); Bricken and colleagues, *Towards Monosemanticity*
  (2023); Templeton and colleagues, *Scaling Monosemanticity* (2024).

**Stretch goals:** prove (not just observe) that a small network's weights implement the
algorithm, using a formal or computer-assisted argument.

### 8. What does reinforcement learning teach a reasoning model?

Recent reasoning models are trained with reinforcement learning on problems with checkable
answers. At small scale, study what this training changes: new capabilities, or a sharpening of
what the base model could already do with enough samples?

**What you'll practise:** *Frontiers in AI* (reasoning and planning in language models, scaling,
emergence and data); *Reinforcement learning* (policy gradients); *Experimental methods and
reproducibility*.

**Leads**

- **First step:** measure pass@k for k from 1 to 256 for a small open base model on a
  mathematics benchmark, so you know what it can already do with many samples.
- **Milestones:**
    1. RL training with verifiable rewards (for example GRPO) on a training set with no overlap
       with your test set.
    2. pass@k curves before and after training; find where they cross, if they do.
    3. Analysis of the solutions: new strategies, or more reliable old ones?
    4. Ablations on reward design, model size and data.
- **Hint for the hardest part:** contamination and leakage. Deduplicate against the test set
  with fuzzy matching, and build a fresh held-out set of problems generated after the model's
  training cut-off.
- **Tools:** Hugging Face TRL, vLLM for fast sampling, open base models, GSM8K and MATH style
  datasets.
- **Read:** Shao and colleagues, *DeepSeekMath* (2024, which introduced GRPO); DeepSeek-AI,
  *DeepSeek-R1* (2025); Lightman and colleagues, *Let's Verify Step by Step* (2023).

**Stretch goals:** the same study for code generation with unit tests as rewards.

### 9. A retrieval-augmented theorem prover for Lean

Build a system that proves Lean theorems by combining a language model with retrieval from
Mathlib and proof search, evaluate it on standard benchmarks with contamination controls, and
analyse the theorems it cannot prove.

**What you'll practise:** *Frontiers in AI* (reasoning, AI for scientific discovery); *Logic
and formal methods* (proof assistants with Lean); *Transformers and large language models*
(retrieval, tools and agents).

**Leads**

- **First step:** reproduce a baseline with LeanDojo on a subset of its benchmark.
- **Milestones:**
    1. A best-first proof search over tactics proposed by an open model.
    2. Premise retrieval from Mathlib and its measured effect.
    3. Evaluation on miniF2F and a new set of theorems from Mathlib additions made after the
       model's training data was collected.
    4. A taxonomy of failures.
- **Hint for the hardest part:** search budget. Report results at matched compute (number of
  model calls and wall-clock time), or comparisons with other systems are meaningless.
- **Tools:** Lean 4, Mathlib, LeanDojo, vLLM.
- **Read:** Yang and colleagues, *LeanDojo: Theorem Proving with Retrieval-Augmented Language
  Models* (NeurIPS 2023); Zheng, Han and Polu, *miniF2F* (ICLR 2022).

**Stretch goals:** autoformalisation of textbook statements, with human checking of whether the
formal statement means what the informal one does.

### 10. An interatomic potential for a hard class of materials

Universal potentials struggle with magnetism, charge transfer and long-range interactions.
Choose such a class (magnetic compounds, altermagnets, oxides with variable oxidation states,
interfaces) and build a potential that handles it, with calibrated uncertainty and validation on
properties that matter for applications.

**What you'll practise:** *Frontiers in AI* (AI for scientific discovery); *Machine learning
for science*; *Probabilistic machine learning*; *Research software engineering*.

**Leads**

- **First step:** quantify how badly two universal potentials fail for your class, on energies,
  forces, phonons and magnetic ordering energies, against your own DFT.
- **Milestones:**
    1. A model that includes the missing physics: magnetic moments as inputs or outputs, charges,
       or explicit long-range terms.
    2. On-the-fly active learning with uncertainty, and a check that uncertainty is calibrated.
    3. Validation on a property never used in training (magnon or phonon spectra, a phase
       transition temperature, interface energetics).
    4. A released model and dataset, with documented domain of validity.
- **Hint for the hardest part:** choosing the right degrees of freedom. For magnetism, decide
  whether moments are fixed by the DFT reference state or allowed to vary, and make sure your
  training data samples non-collinear and non-ground-state configurations.
- **Tools:** VASP or Quantum ESPRESSO, ASE, MACE or NequIP, FLARE, phonopy, LAMMPS.
- **Read:** Novikov and colleagues, *Magnetic Moment Tensor Potentials* (npj Computational
  Materials 2022); Vandermause and colleagues, *On-the-fly active learning of interpretable Bayesian
  force fields for atomistic rare events* (npj Computational Materials 2020); Batatia and
  colleagues on MACE.

**Stretch goals:** use the potential in a screening study and propose candidates for experiment.

### 11. Decoders for quantum LDPC codes

Quantum LDPC codes promise much lower overhead than surface codes, but need decoders that are
both accurate and fast. Design or improve a decoder, benchmark it under circuit-level noise, and
estimate whether it could run in real time.

**What you'll practise:** *Frontiers in quantum computing* (surface codes and logical qubits,
resource estimation); *Quantum algorithms and information* (quantum error correction);
*Graduate algorithms*; *High-performance computing*.

**Leads**

- **First step:** reproduce logical error rates for a surface code with Stim, sinter and
  PyMatching, then for a bivariate bicycle code with BP+OSD.
- **Milestones:**
    1. A decoder variant: improved post-processing, a learned component, or a
       hardware-friendly approximation.
    2. Accuracy against physical error rate, compared with BP+OSD and other published decoders.
    3. Latency on a CPU and a GPU or FPGA model, against the syndrome cycle time of real hardware.
    4. An assessment of the accuracy–speed trade-off.
- **Hint for the hardest part:** rare failures dominate at low error rates. Use importance
  sampling or extrapolation carefully, and report the number of samples behind every point.
- **Tools:** Stim, sinter, PyMatching, the `ldpc` package (BP+OSD).
- **Read:** Bravyi and colleagues, *High-threshold and low-overhead fault-tolerant quantum
  memory* (Nature 2024); Roffe and colleagues, *Decoding across the quantum low-density
  parity-check code landscape* (2020); Higgott and Gidney, *Sparse Blossom* (2023).

**Stretch goals:** decoding with correlated or leakage errors.

### 12. A resource estimate for a correlated-material simulation

Estimate, end to end, the qubits, gates and time needed to compute a property of a strongly
correlated material (a Hubbard-model phase, a magnetic exchange constant, a catalyst's
reaction energy) on a fault-tolerant machine, and compare it honestly with the best classical
methods.

**What you'll practise:** *Frontiers in quantum computing* (quantum algorithms for chemistry and
materials, resource estimation, quantum advantage claims); *Quantum algorithms and information*
(phase estimation, Hamiltonian simulation); *Doing research*.

**Leads**

- **First step:** reproduce a published resource estimate for the 2D Hubbard model with Qualtran
  or OpenFermion, matching its numbers.
- **Milestones:**
    1. A model Hamiltonian for your material, from DFT plus downfolding or from the literature.
    2. Algorithm choice (Trotterisation versus qubitisation) and cost in logical gates.
    3. Physical resources under surface-code assumptions, including magic-state factories.
    4. A classical baseline: what DMRG, quantum Monte Carlo or coupled cluster achieve today for the
       same quantity, and at what cost.
- **Hint for the hardest part:** the initial state. Phase estimation needs a state with good
  overlap with the ground state, and for large correlated systems that overlap may shrink
  exponentially; address it explicitly.
- **Tools:** Qualtran, OpenFermion, a resource estimator from a cloud quantum provider, PySCF,
  ITensor or block2 for classical baselines.
- **Read:** Reiher and colleagues, *Elucidating reaction mechanisms on quantum computers* (PNAS
  2017); Babbush and colleagues, *Encoding Electronic Spectra in Quantum Circuits with Linear T
  Complexity* (PRX 2018); Lee and colleagues, *Even More Efficient Quantum Computations of
  Chemistry Through Tensor Hypercontraction* (PRX Quantum 2021); Lee and colleagues, *Evaluating
  the evidence for exponential quantum advantage in ground-state quantum chemistry* (Nature
  Communications 2023).

**Stretch goals:** sensitivity analysis: which assumption, if improved tenfold, changes the
conclusion most?

## Frontier directions

These are open problems that working researchers would recognise as important today. The
"first experiment" in each is deliberately modest: a few weeks of work that tells you whether
you want to spend a year on it.

### The exponent of matrix multiplication

**The open question.** Is $\omega = 2$? The best bounds have crept down to about 2.371 through
refinements of the "laser method", which is known to have limits: Ambainis, Filmus and Le Gall
showed (STOC 2015) that these techniques alone cannot reach 2. Even small cases are open: the
number of multiplications needed for 3×3 matrices is known only to lie between 19 and 23.

**Why it matters.** $\omega$ appears in the running time of a huge range of algorithms, and new
ideas here would reshape algorithm design.

**A realistic first experiment.** Search for rank-23 decompositions of the 3×3 matrix
multiplication tensor with alternating least squares or a SAT encoding, catalogue the
inequivalent ones you find, and try for 22 over small finite fields.

**Leads.** Alman and Vassilevska Williams and their co-authors' papers on refining the laser
method; Ambainis, Filmus and Le Gall (STOC 2015); Fawzi and colleagues, *AlphaTensor* (Nature
2022); Heule, Kauers and Seidl's work on 3×3 schemes with SAT solvers.

### Time, space and catalytic computation

**The open question.** How much can memory substitute for time? In 2024 Cook and Mertz showed
that tree evaluation can be done in surprisingly little space, reusing "catalytic" memory that
must be restored afterwards. Ryan Williams then used this in 2025 to show that any multitape
Turing machine running in time $t$ can be simulated in space about $\sqrt{t \log t}$. How far can
this go, and does it say anything about P versus PSPACE?

**Why it matters.** This was the first major improvement in the time–space relationship in about
fifty years, and it came from an unexpected direction.

**A realistic first experiment.** Implement the Cook–Mertz algorithm for small instances of tree
evaluation, instrument it to count the space used, and verify the catalytic property (memory
restored) on random initial memory contents.

**Leads.** Cook and Mertz, *Tree Evaluation is in Space O(log n · log log n)* (STOC 2024);
Williams, *Simulating Time With Square-Root Space* (STOC 2025); Hopcroft, Paul and Valiant's
1977 time–space result.

### What are the real units of a neural network?

**The open question.** Sparse autoencoders find millions of interpretable "features" in large
language models. But are these the model's true computational units, or artefacts of the
dictionary size and training method? And can circuits built from them be trusted as explanations?

**Why it matters.** Interpretability aims to audit models for deception, bias and dangerous
capabilities; this requires explanations that are faithful, not just plausible. Recent work
traces whole computations through models with attribution graphs, but evaluation standards for
such explanations are still being developed.

**A realistic first experiment.** Train sparse autoencoders of several widths on one layer of a
small model, track how features split as width grows, and measure how much downstream loss is
recovered when activations are replaced by reconstructions.

**Leads.** Templeton and colleagues, *Scaling Monosemanticity* (2024); Lindsey and colleagues,
*On the Biology of a Large Language Model* (2025); Elhage and colleagues, *Toy Models of
Superposition* (2022).

### Faithful reasoning

**The open question.** When a model writes out its chain of thought, does that text reflect the
computation that produced the answer? Can training make it more faithful, and can we monitor
reasoning models through their chains of thought?

**Why it matters.** Turpin and colleagues showed (NeurIPS 2023) that models can be swayed by
biasing features of a prompt without mentioning them in their explanations. As reasoning models
trained with reinforcement learning become common, whether their stated reasoning can be trusted
is a central safety question.

**A realistic first experiment.** Add subtle biasing cues (a suggested answer, a reordered
option list) to multiple-choice problems, measure how often an open reasoning model's answer
changes, and how often its chain of thought acknowledges the cue.

**Leads.** Turpin and colleagues, *Language Models Don't Always Say What They Think* (2023);
Lanham and colleagues, *Measuring Faithfulness in Chain-of-Thought Reasoning* (2023);
DeepSeek-AI, *DeepSeek-R1* (2025).

### Data limits and synthetic data

**The open question.** High-quality human text is finite. Can models keep improving by training
on synthetic data, and under what conditions does training on model outputs cause **model
collapse**, where the tails of the distribution vanish?

**Why it matters.** Shumailov and colleagues reported in Nature (2024) that recursively training on
generated data degrades models; other work shows careful synthetic data can help. The answer
shapes the future of scaling.

**A realistic first experiment.** Train a sequence of small language models on TinyStories, each
on a mixture of real data and the previous model's output, and track diversity and rare-word
frequency across generations for several mixing ratios.

**Leads.** Shumailov and colleagues, *AI models collapse when trained on recursively generated
data* (Nature 2024); Hoffmann and colleagues on compute-optimal training (2022); Epoch AI's
analyses of data availability by Villalobos and colleagues.

### Useful quantum advantage in chemistry and materials

**The open question.** Is there an exponential quantum advantage for ground-state problems in
chemistry and materials, or only a polynomial one that large overheads could erase? Which
specific problems are the best candidates?

**Why it matters.** Simulation of chemistry and materials is the most-cited application of
fault-tolerant quantum computers. Lee and colleagues (2023) argued that evidence for generic
exponential advantage is lacking, while resource estimates keep falling thanks to better
algorithms and techniques such as magic-state cultivation (Gidney, Shutty and Jones, 2024).

**A realistic first experiment.** For a family of Hubbard-model sizes, plot both the quantum
resource estimate (from Qualtran) and the classical cost of reaching the same accuracy with DMRG,
and find where (if anywhere) the curves cross.

**Leads.** Lee and colleagues (Nature Communications 2023); Reiher and colleagues (PNAS 2017);
Gidney, Shutty and Jones, *Magic state cultivation: growing T states as cheap as CNOT gates*
(2024).

### Quantum experiments versus classical simulation

**The open question.** Each claim of quantum advantage has been followed by better classical
simulations. Where exactly is the boundary, and which experiments will stay beyond classical
reach?

**Why it matters.** Google's 2019 random-circuit-sampling experiment was later simulated
classically with tensor networks (for example by Pan, Chen and Zhang, 2022), and IBM's 2023 Nature
"utility" experiment by Kim and colleagues was quickly reproduced by tensor-network and
belief-propagation methods. Understanding this boundary is how the field will recognise a true
advantage.

**A realistic first experiment.** Simulate the kicked-Ising circuits of the IBM experiment with
matrix product states at increasing bond dimension using quimb, and map the accuracy you get for
each observable against circuit depth.

**Leads.** Arute and colleagues, *Quantum supremacy using a programmable superconducting
processor* (Nature 2019); Kim and colleagues, *Evidence for the utility of quantum computing
before fault tolerance* (Nature 2023); Tindall and colleagues' tensor-network simulation of that
experiment (PRX Quantum 2024).

### Closing the loop in materials discovery

**The open question.** Machine learning now proposes hundreds of thousands of candidate
materials. How many can be made, and can autonomous laboratories that plan, synthesise and
characterise without humans make discovery genuinely faster? What should "novel" and
"synthesised" mean?

**Why it matters.** The A-Lab (Szymanski and colleagues, Nature 2023) reported autonomous
synthesis of new inorganic materials, and subsequent critiques questioned how many were truly new
and correctly identified. Better standards for predicted stability, synthesisability and
characterisation are urgently needed.

**A realistic first experiment.** Run a retrospective benchmark: hide the stable materials in a
chemical system of the Materials Project, then compare how quickly random search, a surrogate
with uncertainty, and a universal potential rediscover them under a fixed budget of "DFT calls".

**Leads.** Merchant and colleagues (Nature 2023); Szymanski and colleagues, *An autonomous
laboratory for the accelerated synthesis of novel materials* (Nature 2023); the Matbench
Discovery benchmark.

### AI for formal mathematics and verified software

**The open question.** Can AI systems prove research-level theorems and verify real software in
proof assistants, and can informal mathematics be translated reliably into formal statements?

**Why it matters.** In 2024 systems from Google DeepMind reached silver-medal standard at the
International Mathematical Olympiad, with proofs checked in Lean. If proof automation becomes
cheap, verified software and machine-checked mathematics could become routine. Autoformalisation
of statements (getting the *question* right) remains a major bottleneck.

**A realistic first experiment.** Take 50 recent lemmas added to Mathlib, have an open model
formalise their informal statements, and check with experts how many formal statements are
correct, too weak or too strong.

**Leads.** Yang and colleagues, *LeanDojo* (2023); the Lean community's Mathlib; Terence Tao's
public projects using Lean for collaborative formalisation.

### Carbon-aware and sustainable computing

**The open question.** How should computing systems account for the carbon intensity of
electricity, which varies by hour and place, and for the **embodied** carbon of manufacturing
hardware, which often dominates for consumer devices?

**Why it matters.** Gupta and colleagues showed (HPCA 2021) that manufacturing can dominate a
device's lifetime carbon footprint; Wiesner and colleagues showed (Middleware 2021) that shifting
delay-tolerant jobs in time can cut emissions substantially. Combining these into practical
schedulers and procurement policies is open.

**A realistic first experiment.** Using historical grid carbon-intensity data for two regions,
simulate shifting a trace of delay-tolerant cluster jobs within deadlines, and quantify the
savings against the cost of extra idle hardware.

**Leads.** Gupta and colleagues, *Chasing Carbon: The Elusive Environmental Footprint of
Computing* (HPCA 2021); Wiesner and colleagues, *Let's Wait Awhile* (Middleware 2021).

## Show your work

**Publish in the right venue.** Know the top venues in your area (STOC, FOCS and SODA for
theory; SOSP, OSDI, ASPLOS and NSDI for systems; NeurIPS, ICML and ICLR for machine learning;
QIP and the major physics journals for quantum; npj Computational Materials and similar journals
for ML in materials science) and their deadlines. Aim the paper at one venue's audience.

**Preprints and open review.** Post preprints to arXiv when your co-authors agree and the venue
allows it. Many ML venues use OpenReview, where reviews and rebuttals are public; read some
before you write your first rebuttal.

**Artifacts and openness.** Release code, data, trained models and proofs with licences and
DOIs. Follow your venue's reproducibility checklist, and consider artifact evaluation. Write
model and dataset cards for ML artifacts.

**Partial progress counts.** For open problems, a clear write-up of what you proved, what you
could not, and which approaches fail (with reasons) is valuable to the community, as a preprint,
a blog post or a talk at an open-problems session.

**Talks and visibility.** Give a 20-minute conference talk and a 5-minute version. Present at
other groups' seminars. Write an accessible blog post for every paper.

**Research statement.** Keep a two-page research statement up to date: the problems you work
on, why they matter, what you have shown and where you are going. It is the backbone of every
fellowship, grant and job application.

:::challenge Capstone challenge: Launch a research programme
Design and begin a research programme of your own, as an independent researcher would.

1. **Proposal:** write a five-page proposal for a three-year programme on an open problem from
   this page or your own field: the question, why now, your unfair advantage, three work packages
   with milestones and risks, and what success and partial success look like.
2. **First study:** carry out the first work package to a publishable result: a theorem with full
   proof, a system with a rigorous evaluation, or an empirical study with released artifacts.
3. **Paper:** write it up for a named top venue, have it reviewed internally by two experts, and
   submit it (or post it as a preprint).
4. **Open science:** release code, data, models or proofs with documentation good enough that a
   new PhD student could build on them in a week.
5. **Community:** present the work at a seminar outside your own group, and write a one-page
   summary for a general audience.
6. **Mentoring:** write a project brief for a junior student that builds on your result, and
   supervise them through its first month.

When you have done all six, you are no longer learning computer science research; you are
doing it, and helping the next person in.
:::
