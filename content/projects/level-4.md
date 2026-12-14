---
title: "Build your own: Graduate projects"
lead: "At graduate level a good project can become your first paper: build carefully, measure honestly, and aim for a result someone else would want to cite."
---

Level 4 gave you the depth of a master's degree or the first years of a PhD: concentration
inequalities and LP duality, approximation and streaming algorithms, complexity theory, proof
assistants, type theory, compiler internals, classic systems papers, programmable networks,
large-scale data systems, TLA+, differential privacy, transformers, probabilistic ML,
reinforcement learning, ML for science, scalable numerical methods, quantum algorithms,
computer vision, research software engineering and research method itself. The projects
below are designed so that a strong execution produces something publishable: a workshop
paper, a reproducibility report, a released tool, or a preprint.

## Why build your own

Graduate students who publish early almost always do so from a project they chose and
drove. Coursework proves you can learn; a self-directed project proves you can **contribute**.

**How to choose.** Use the questions from *Finding good problems*: Is the question
important to someone other than you? Is there a reason it is unsolved (and do you have an
angle others lacked)? Can you get a first result in a month? Read five recent papers in the
area first, and look in their "limitations" and "future work" sections; that is where
tractable open questions hide.

**How to scope it.** Write a two-page proposal with a falsifiable **claim**, the experiment or
proof that tests it, the baselines, and what you will conclude if the result is negative.
Negative results, honestly established, are publishable at many workshops.

**How to finish.** Fix a venue and a deadline (a workshop at a major conference is ideal) and
plan backwards. Freeze the experiments three weeks before the deadline and spend the rest on
writing, ablations and figures.

**How to show it.** A preprint, a released artifact with a DOI, and a talk.

:::note What "done" means at this level
Your project is done when:

1. it states a clear contribution (a new result, a careful negative result, a reproduction, or
   a tool) and supports it with proofs or experiments that a sceptical referee would accept;
2. experiments include strong baselines, ablations, multiple seeds or runs, and uncertainty
   estimates, following *Benchmarking without fooling yourself*;
3. every figure regenerates from a script, in a pinned environment, with data and code archived;
4. it is written up as a 4 to 8-page paper in a real venue's format, and at least two people
   have reviewed it using the referee checklist from *Peer review*;
5. you can name the closest prior work and say precisely what you add to it.
:::

## Project ideas

### 1. Sketches that meet their bounds (or don't)

Implement Count-Min, Count-Sketch, HyperLogLog and a heavy-hitters algorithm, run them on a
real high-volume stream, and compare their **empirical** error with the guarantees proved by
concentration inequalities. Where theory is loose, find out why.

**What you'll practise:** *Graduate algorithms* (streaming and sketching); *Advanced
mathematics for research* (concentration inequalities); *Large-scale data systems* (stream
processing); *Advanced networking* (network measurement).

**Leads**

- **First step:** derive the error bound of Count-Min with Markov's inequality, then check it
  on a synthetic Zipf stream where you know the true counts.
- **Milestones:**
    1. Tested implementations with mergeable sketches.
    2. Real streams: anonymised packet traces (CAIDA), Wikipedia page-view dumps or a large
       query log.
    3. Plots of error against memory, compared with the theoretical bound and with Apache
       DataSketches.
    4. A distributed version in Spark or Flink, merging per-partition sketches.
- **Hint for the hardest part:** the bounds assume independent hash functions; real
  implementations use cheap ones. Compare tabulation hashing, MurmurHash and a truly
  pairwise-independent family, and see whether the bound still holds.
- **Tools:** Python or Rust, Apache DataSketches, Spark or Flink.
- **Read:** Cormode and Muthukrishnan, *An improved data stream summary: the count-min sketch
  and its applications* (2005); Flajolet, Fusy, Gandouet and Meunier on HyperLogLog (2007);
  Heule, Nunkesser and Hall, *HyperLogLog in Practice* (2013); Graham Cormode and Ke Yi,
  *Small Summaries for Big Data*.

**Stretch goals:** a learning-augmented sketch that uses a predictor of heavy items, compared
honestly with the classical one.

### 2. Approximation versus exactness on real instances

Pick an NP-hard problem (vertex cover, Steiner tree, facility location, TSP), implement a
primal-dual or LP-rounding approximation, a fixed-parameter algorithm, and an integer-programming
baseline, and map where each wins on public benchmark instances.

**What you'll practise:** *Graduate algorithms* (approximation, LP rounding and primal-dual,
parameterised algorithms, algorithm engineering); *Advanced mathematics for research*
(convex duality); *Computational complexity theory*.

**Leads**

- **First step:** solve the LP relaxation of your problem with HiGHS on small instances and
  measure the integrality gap.
- **Milestones:**
    1. The approximation algorithm with its guarantee checked on every instance against the
       LP lower bound.
    2. A kernelisation plus branching FPT algorithm.
    3. An ILP baseline with a time limit.
    4. A results table on instances from the PACE challenge, TSPLIB or SteinLib, with
       performance profiles.
- **Hint for the hardest part:** worst-case guarantees are usually far from typical
  performance. Report both the ratio to the best known solution *and* to the LP bound, and
  explain cases where the approximation is unexpectedly bad.
- **Tools:** Python or C++, HiGHS or Google OR-Tools, networkx, PACE and TSPLIB instances.
- **Read:** David Williamson and David Shmoys, *The Design of Approximation Algorithms*; Marek
  Cygan and colleagues, *Parameterized Algorithms*; Catherine McGeoch, *A Guide to
  Experimental Algorithmics*.

**Stretch goals:** submit a solver to the next PACE challenge.

### 3. A verified interpreter in Lean

Define a small typed language (lambda calculus with booleans, numbers, pairs and references)
in Lean 4, prove type soundness (progress and preservation), and write an interpreter that is
proved to agree with your semantics. Then run programs with it.

**What you'll practise:** *Type systems and semantics*; *Logic and formal methods* (proof
assistants with Lean); *Programming language concepts*.

**Leads**

- **First step:** formalise the simply typed lambda calculus with booleans, using de Bruijn
  indices, and prove progress.
- **Milestones:**
    1. Preservation, with the substitution lemma.
    2. A big-step evaluator with fuel, proved sound with respect to the small-step semantics.
    3. Add references and prove soundness with a store typing.
    4. A short report on the proof: size, the lemmas that took longest, and design choices that
       made proofs easier.
- **Hint for the hardest part:** binders. Most of the effort in such proofs goes into
  substitution and variable shifting. Decide early between de Bruijn indices and a locally
  nameless representation, and prove the shifting lemmas once, carefully.
- **Tools:** Lean 4 and Mathlib.
- **Read:** Benjamin Pierce, *Types and Programming Languages*; the *Software Foundations*
  series (especially *Programming Language Foundations*); *Theorem Proving in Lean 4* and
  *Functional Programming in Lean*.

**Stretch goals:** polymorphism (System F); compile to a stack machine and prove the compiler
correct.

### 4. An optimisation pass for LLVM or MLIR

Write a real compiler optimisation as an LLVM pass (or a transformation on an MLIR dialect),
test it for correctness, and measure its effect on a benchmark suite, including where it hurts.

**What you'll practise:** *Advanced compilers* (SSA, dataflow analysis, loop optimisations,
LLVM and MLIR); *Systems research seminar* (measurement).

**Leads**

- **First step:** build LLVM from source, write a pass that counts instructions of each kind,
  and run it with `opt` through the new pass manager.
- **Milestones:**
    1. Choose an optimisation not already done well for your target, or a variant of an
       existing one (a smarter loop-invariant code motion, a domain-specific strength
       reduction, a profile-guided transformation).
    2. Correctness: run the LLVM test suite and check your transformations with Alive2.
    3. Measure on PolyBench and a larger suite: speed-up, code size, compile time.
    4. Explain each slowdown using hardware performance counters.
- **Hint for the hardest part:** noise in measurements. Pin CPU frequency, isolate cores,
  repeat runs, and report confidence intervals; many published "speed-ups" are within noise.
- **Tools:** LLVM, Alive2, PolyBench, `perf`.
- **Read:** Chris Lattner and Vikram Adve, *LLVM: A Compilation Framework for Lifelong Program
  Analysis & Transformation* (CGO 2004); Lattner and colleagues, *MLIR: Scaling Compiler
  Infrastructure for Domain Specific Computation* (CGO 2021); Fabrice Rastello and Florent
  Bouchez Tichadou (eds.), *SSA-based Compiler Design*.

**Stretch goals:** upstream your pass, or a bug fix you found along the way.

### 5. A kernel-bypass load balancer with eBPF and XDP

Build a layer-4 load balancer that runs in the Linux kernel's fast path with XDP, compare it
with a user-space proxy and with iptables, and study its behaviour under load and failures.

**What you'll practise:** *Systems research seminar* (kernel bypass, eBPF and modern I/O);
*Advanced networking* (datacenter networks, programmable data planes); *Advanced distributed
systems*.

**Leads**

- **First step:** an XDP program that counts packets per source address and exposes the
  counts through a BPF map.
- **Milestones:**
    1. Consistent hashing of flows to back-end servers, so a back-end failure moves only its
       own flows.
    2. A testbed of network namespaces or virtual machines, with a traffic generator.
    3. Throughput and tail-latency measurements against a user-space proxy and iptables.
    4. A port of the same logic to P4 running in the BMv2 software switch, and a comparison of
       the two programming models.
- **Hint for the hardest part:** the eBPF verifier rejects programs it cannot prove safe.
  Keep loops bounded, check every packet access against the packet end, and read the
  verifier's log line by line.
- **Tools:** libbpf, bpftool, iproute2, a traffic generator such as TRex or pktgen, P4 and BMv2.
- **Read:** Høiland-Jørgensen and colleagues, *The eXpress Data Path* (CoNEXT 2018); Eisenbud
  and colleagues, *Maglev: A Fast and Reliable Software Network Load Balancer* (NSDI 2016);
  Brendan Gregg, *BPF Performance Tools*.

**Stretch goals:** reproduce Maglev's consistent-hashing evaluation exactly.

### 6. From TLA+ specification to tested implementation

Specify a real protocol in TLA+ (your Raft from Level 3, a cache-coherence protocol, a
distributed lock with leases), model-check it, then connect the specification to your
implementation by checking that the implementation's execution traces are allowed by the spec.

**What you'll practise:** *Advanced distributed systems* (specifying systems with TLA+,
impossibility results); *Logic and formal methods* (model checking).

**Leads**

- **First step:** specify the protocol's safety property (for example, "at most one leader per
  term") and a deliberately buggy version; make sure TLC finds the bug.
- **Milestones:**
    1. A full spec, model-checked for small configurations with TLC and, for larger ones, with
       Apalache.
    2. Liveness properties under fairness assumptions.
    3. Trace validation: log your implementation's state changes and check each trace against
       the spec.
    4. A list of bugs found in the spec, the implementation, or the gap between them.
- **Hint for the hardest part:** state explosion. Use symmetry sets and small constants, and
  write invariants that are inductive so you can check them without exploring everything.
- **Tools:** TLA+ tools (TLC), Apalache, your Level 3 implementation.
- **Read:** Leslie Lamport, *Specifying Systems*; Hillel Wayne, *Practical TLA+*; Newcombe and
  colleagues, *How Amazon Web Services Uses Formal Methods* (CACM 2015).

**Stretch goals:** prove an invariant with the TLA+ proof system (TLAPS).

### 7. Differential privacy: release, then audit

Release useful statistics or train a model on a sensitive-looking public dataset with
differential privacy, then **audit** your own release: attack it with membership inference to
see whether the privacy you claim is the privacy you get.

**What you'll practise:** *Advanced security and privacy* (differential privacy, provable
security); *Probabilistic machine learning*; *Experimental methods and reproducibility*.

**Leads**

- **First step:** the Laplace mechanism for counts on a census-style dataset, with a plot of
  error against the privacy parameter ε.
- **Milestones:**
    1. A full release (histograms, means, a small regression) with a privacy accountant that
       tracks the total budget.
    2. DP-SGD training of a small classifier with Opacus, and the accuracy–privacy trade-off.
    3. Membership-inference attacks on the non-private and private models.
    4. An empirical lower bound on ε from the attack, compared with the proved upper bound.
- **Hint for the hardest part:** subtle implementation bugs (floating-point issues, wrong
  sensitivity, reusing randomness) break privacy silently. Use a vetted library for the
  primitives and test your sensitivity calculations on neighbouring datasets.
- **Tools:** OpenDP, Opacus, Google's differential privacy library, PyTorch.
- **Read:** Cynthia Dwork and Aaron Roth, *The Algorithmic Foundations of Differential
  Privacy*; Abadi and colleagues, *Deep Learning with Differential Privacy* (CCS 2016);
  Carlini and colleagues, *Membership Inference Attacks From First Principles* (IEEE S&P 2022);
  Jagielski, Ullman and Oprea, *Auditing Differentially Private Machine Learning* (NeurIPS 2020).

**Stretch goals:** a DP synthetic-data generator and an evaluation of what analyses it
preserves.

### 8. A small language model, evaluated honestly

Train a small GPT from scratch on a corpus you choose, fit your own scaling curve over model
size and data, fine-tune it for one task, and evaluate it with the care that most published
LLM evaluations lack.

**What you'll practise:** *Transformers and large language models* (all of it); *Experimental
methods and reproducibility*; *Probabilistic machine learning*.

**Leads**

- **First step:** reproduce a known small result, such as training on the TinyStories dataset,
  with a model under 50 million parameters.
- **Milestones:**
    1. A training run with a clean loss curve, a tokeniser you trained, and a fixed evaluation set.
    2. A scaling study: five model sizes and three data sizes, with a fitted power law.
    3. Fine-tuning (full or with LoRA) for a narrow task.
    4. An evaluation with contamination checks (n-gram overlap between training and test),
       confidence intervals, and comparison with a baseline model of similar size.
- **Hint for the hardest part:** learning-rate and batch-size choices change with model size.
  Do a small sweep at each size, or follow a published parameterisation, otherwise your scaling
  curve measures your tuning rather than the model.
- **Tools:** PyTorch, Hugging Face `datasets` and `tokenizers`, Andrej Karpathy's nanoGPT as a
  reference, EleutherAI's lm-evaluation-harness.
- **Read:** Vaswani and colleagues, *Attention Is All You Need* (2017); Kaplan and colleagues,
  *Scaling Laws for Neural Language Models* (2020); Hoffmann and colleagues, *Training
  Compute-Optimal Large Language Models* (2022); Ronen Eldan and Yuanzhi Li, *TinyStories*
  (2023).

**Stretch goals:** use your model as the subject of a mechanistic-interpretability study (see
Frontier directions).

### 9. A machine-learned interatomic potential with active learning

Train an equivariant interatomic potential for a material you care about, grow its training
set by active learning driven by uncertainty, and validate it on properties it was never trained
on: phonons, elastic constants, diffusion, or a phase transition.

**What you'll practise:** *Machine learning for science* (equivariant networks, interatomic
potentials, surrogates with uncertainty, active learning); *Probabilistic machine learning*;
*Computational science at scale*; *Research software engineering*.

**Leads**

- **First step:** generate a few hundred DFT calculations (or use an existing dataset) for a
  simple system, and train a MACE or NequIP model; check energy and force errors on held-out data.
- **Milestones:**
    1. Uncertainty from a committee of models or from the model's own estimate, and a test of
       whether uncertainty predicts error.
    2. An active-learning loop: run molecular dynamics, select high-uncertainty structures,
       compute them with DFT, retrain.
    3. Validation on phonon dispersions (with phonopy) and one dynamical property against DFT
       or experiment.
    4. A comparison with a universal pretrained potential, fine-tuned and not.
- **Hint for the hardest part:** low force error does not guarantee stable molecular
  dynamics. Always run long simulations at the highest temperature you care about and check for
  unphysical events; failures there are your best training data.
- **Tools:** ASE, Quantum ESPRESSO or VASP, MACE, NequIP, phonopy, LAMMPS, the Materials Project.
- **Read:** Jörg Behler and Michele Parrinello, *Generalized Neural-Network Representation of
  High-Dimensional Potential-Energy Surfaces* (PRL 2007); Batzner and colleagues, *E(3)-equivariant
  graph neural networks for data-efficient and accurate interatomic potentials* (Nature
  Communications 2022); Batatia and colleagues, *MACE* (NeurIPS 2022); Deringer, Caro and
  Csányi, *Machine Learning Interatomic Potentials as Emerging Tools for Materials Science*
  (Advanced Materials 2019).

**Stretch goals:** a material with magnetism or long-range electrostatics, where current
models are known to struggle.

### 10. VQE on a lattice model, from simulator to hardware

Compute the ground-state energy of a small Hubbard or Heisenberg model (or a molecule such as
H₂ or LiH) with the variational quantum eigensolver, first on a noiseless simulator, then with
noise, then on real hardware with error mitigation.

**What you'll practise:** *Quantum algorithms and information* (variational algorithms,
density matrices and noise, Hamiltonian simulation); *Probabilistic machine learning*
(optimisation under noise).

**Leads**

- **First step:** exact diagonalisation of the model with NumPy, so you know the right answer.
- **Milestones:**
    1. Map the model to qubits (Jordan–Wigner) and build two ansätze: hardware-efficient and
       physically motivated.
    2. Noiseless VQE: energy error against number of parameters and circuit depth.
    3. Noisy simulation and zero-noise extrapolation.
    4. A run on real hardware and an honest error budget: sampling error, noise, optimiser.
- **Hint for the hardest part:** optimisers stall on noisy, flat landscapes ("barren
  plateaus"). Start from a good classical initial state, use few parameters, and compare
  gradient-free optimisers such as SPSA with gradient-based ones.
- **Tools:** Qiskit or PennyLane, OpenFermion, a cloud quantum provider's free tier.
- **Read:** Peruzzo and colleagues, *A variational eigenvalue solver on a photonic quantum
  processor* (Nature Communications 2014); Kandala and colleagues, *Hardware-efficient
  variational quantum eigensolver for small molecules and quantum magnets* (Nature 2017);
  Temme, Bravyi and Gambetta, *Error mitigation for short-depth quantum circuits* (PRL 2017).

**Stretch goals:** compare VQE's total cost with that of a classical method such as DMRG for
the same accuracy, and say where (if anywhere) a quantum advantage might appear.

### 11. A 3D PDE solver that scales

Solve a 3D Poisson or heat equation with finite elements or finite differences on a cluster,
with a preconditioned Krylov method, and run a strong- and weak-scaling study to a hundred or
more cores. Then make it differentiable.

**What you'll practise:** *Computational science at scale* (sparse matrices, Krylov methods and
preconditioning, finite elements, parallel numerical algorithms, differentiable simulation with
JAX); *Research software engineering* (workflows on clusters).

**Leads**

- **First step:** a serial solver with a manufactured solution, and a convergence plot showing
  the expected order of accuracy.
- **Milestones:**
    1. Conjugate gradients with Jacobi, incomplete Cholesky and algebraic multigrid
       preconditioners; iterations against problem size.
    2. A parallel version with PETSc (through petsc4py) or with FEniCSx.
    3. Strong and weak scaling plots with parallel efficiency, and an explanation of where
       efficiency is lost.
    4. A JAX version on one GPU, used to solve a small inverse problem by gradient descent.
- **Hint for the hardest part:** separating solver cost from everything else. Time assembly,
  setup of the preconditioner and the solve separately; multigrid setup can dominate.
- **Tools:** PETSc, petsc4py, FEniCSx, hypre (BoomerAMG), JAX, SLURM.
- **Read:** Yousef Saad, *Iterative Methods for Sparse Linear Systems*; William Briggs, Van
  Emden Henson and Steve McCormick, *A Multigrid Tutorial*.

**Stretch goals:** an adjoint-based gradient computed by hand, checked against JAX.

### 12. 3D reconstruction from your own photos

Photograph an object or a room with your phone, reconstruct camera poses and a 3D model with
structure from motion, then train a neural or Gaussian-splatting representation and compare
quality, speed and failure modes.

**What you'll practise:** *Computer vision* (image formation, features, multiple-view geometry,
neural rendering); *Advanced mathematics for research* (optimisation).

**Leads**

- **First step:** two photos, matched features, and the essential matrix with RANSAC; recover
  the relative pose and triangulate points yourself.
- **Milestones:**
    1. A full reconstruction with COLMAP, and a comparison of your two-view pose with its result.
    2. Bundle adjustment for a small scene, written by you with SciPy's least squares.
    3. A neural representation (Nerfstudio) and 3D Gaussian Splatting, evaluated on held-out views
       with PSNR, SSIM and LPIPS.
    4. A study of failure cases: shiny surfaces, few views, motion blur.
- **Hint for the hardest part:** poor camera poses ruin everything downstream. Check
  reprojection errors after structure from motion before training any neural model.
- **Tools:** OpenCV, COLMAP, Nerfstudio, a 3D Gaussian Splatting implementation.
- **Read:** Richard Hartley and Andrew Zisserman, *Multiple View Geometry in Computer Vision*;
  Richard Szeliski, *Computer Vision: Algorithms and Applications*; Schönberger and Frahm,
  *Structure-from-Motion Revisited* (CVPR 2016).

**Stretch goals:** reconstruct a scene that changes over time.

## Frontier directions

These are genuinely open research problems. Each comes with a first experiment that is
realistic for a graduate student in a few weeks, which is often how real research projects
begin.

### Fine-grained complexity: are the conjectures true?

**The open question.** Hundreds of problems (edit distance, longest common subsequence,
diameter, many graph problems) have conditional lower bounds based on a few conjectures: the
**Strong Exponential Time Hypothesis** (SETH), the 3SUM conjecture and the APSP conjecture.
Are these conjectures true, and how are they related?

**Why it matters.** Backurs and Indyk showed in 2015 that edit distance cannot be computed in
strongly subquadratic time unless SETH fails, which explains decades of failure to find such an
algorithm. If a conjecture fell, a whole web of results would change.

**A realistic first experiment.** Implement the reduction from CNF-SAT to Orthogonal Vectors
and run it on random 3-SAT instances near the satisfiability threshold. Measure how the
reduction's output size grows and how fast the best practical OV algorithms solve the results.

**Leads.** Impagliazzo and Paturi's work on the exponential time hypothesis (2001); Ryan
Williams's reduction from SAT to OV (2005); Backurs and Indyk (STOC 2015); Virginia Vassilevska
Williams's survey *On some fine-grained questions in algorithms and complexity*.

### Algorithms with predictions

**The open question.** Machine-learned predictions are often good but sometimes terrible.
Can algorithms use them to beat worst-case bounds when they are accurate (**consistency**)
while never doing much worse than classical algorithms when they are wrong (**robustness**)?
What is the right way to measure prediction error?

**Why it matters.** This area, begun around 2018, offers a principled way to combine learning
with guarantees, in caching, scheduling, data structures and online decisions.

**A realistic first experiment.** Implement the ski-rental algorithm with predictions of
Purohit, Svitkina and Kumar, feed it predictions with controlled noise, and plot competitive
ratio against prediction error for several trust parameters.

**Leads.** Lykouris and Vassilvitskii, *Competitive Caching with Machine Learned Advice* (ICML
2018); Purohit, Svitkina and Kumar, *Improving Online Algorithms via ML Predictions* (NeurIPS
2018); Mitzenmacher and Vassilvitskii's chapter *Algorithms with Predictions* in Tim
Roughgarden (ed.), *Beyond the Worst-Case Analysis of Algorithms*.

### Verified systems at practical cost

**The open question.** seL4 showed that an operating-system kernel can be formally verified,
and IronFleet and others extended verification to distributed systems. But proofs cost many
times more effort than code. Can verification become cheap enough for everyday systems
engineering?

**Why it matters.** Verified components remove entire classes of bugs. New tools such as Verus
(verification for Rust) and the use of language models to write proofs are rapidly changing the
cost equation.

**A realistic first experiment.** Verify a small Rust data structure (a ring buffer or a
bitmap allocator) in Verus, record the proof-to-code ratio and time spent, then try to have a
language model produce the proof annotations and measure how much it saves.

**Leads.** Klein and colleagues, *seL4: Formal Verification of an OS Kernel* (SOSP 2009);
Hawblitzel and colleagues, *IronFleet* (SOSP 2015); Lattuada and colleagues, *Verus* (OOPSLA 2023).

### Mechanistic interpretability

**The open question.** Can we reverse-engineer the algorithms that neural networks learn, from
their weights, as precisely as we understand a hand-written program?

**Why it matters.** Understanding what models compute is central to trusting them. Researchers
have found interpretable circuits such as **induction heads**, and shown that models represent
more features than they have neurons by **superposition**. Whether these methods scale to large
models is open.

**A realistic first experiment.** Train a two-layer attention-only transformer on your Project
8 corpus, then use TransformerLens to find its induction heads by their attention patterns, and
confirm their role by ablating them and measuring the loss on repeated sequences.

**Leads.** Elhage and colleagues, *A Mathematical Framework for Transformer Circuits* (2021);
Olsson and colleagues, *In-context Learning and Induction Heads* (2022); Elhage and colleagues,
*Toy Models of Superposition* (2022); Wang and colleagues, *Interpretability in the Wild*
(ICLR 2023); Neel Nanda's TransformerLens library.

### Evaluating reasoning in language models

**The open question.** When a language model solves a mathematics problem, is it reasoning or
recalling? How do we build evaluations that are robust to training-data contamination and
measure what we claim?

**Why it matters.** Benchmarks such as GSM8K and MATH drove progress, but many are now partly
memorised. Chain-of-thought prompting, sampling many answers and verifiers that check each step
all improve scores; understanding *why* is open.

**A realistic first experiment.** Take 200 GSM8K problems, generate variants with changed names
and numbers (and, separately, with an irrelevant sentence added), and measure the accuracy drop
of an open model with confidence intervals.

**Leads.** Cobbe and colleagues, *Training Verifiers to Solve Math Word Problems* (2021,
introducing GSM8K); Wei and colleagues, *Chain-of-Thought Prompting Elicits Reasoning in Large
Language Models* (2022); Lightman and colleagues, *Let's Verify Step by Step* (2023); Mirzadeh
and colleagues, *GSM-Symbolic* (2024).

### Fault-tolerant quantum computing

**The open question.** What will it really cost to run a useful quantum algorithm? The answers
depend on codes (surface codes or the newer quantum LDPC codes), decoders fast enough to keep up
in real time, and how cheaply "magic states" for non-Clifford gates can be made.

**Why it matters.** Estimates for breaking RSA-2048 fell from about a billion physical qubits to
about 20 million (Gidney and Ekerå, 2019) and further since. IBM researchers' 2024 Nature paper on
high-threshold, low-overhead quantum memory with LDPC codes suggests large overhead reductions.

**A realistic first experiment.** With Stim and PyMatching, simulate rotated surface codes of
distance 3 to 11 under circuit-level noise, estimate the threshold, then swap in a different
decoder and compare accuracy and speed.

**Leads.** Fowler and colleagues on surface codes (2012); Gidney and Ekerå, *How to factor 2048
bit RSA integers in 8 hours using 20 million noisy qubits* (Quantum, 2021); Bravyi and colleagues,
*High-threshold and low-overhead fault-tolerant quantum memory* (Nature 2024).

### Universal interatomic potentials and materials discovery

**The open question.** "Universal" machine-learned potentials trained on huge DFT databases can
now simulate almost any inorganic material. How reliable are they away from their training data,
for defects, surfaces, magnetism and long-range interactions? And how many of the materials they
predict to be stable can actually be made?

**Why it matters.** Google DeepMind's GNoME project reported hundreds of thousands of new
predicted stable crystals (Merchant and colleagues, Nature 2023), and models such as M3GNet, CHGNet
and MACE-MP-0 are used daily. Benchmarks such as Matbench Discovery compare them, but calibrated
uncertainty and physics outside the training distribution remain open.

**A realistic first experiment.** Pick ten materials outside the common training sets (magnetic
compounds, layered materials with van der Waals gaps, or ones with large charge transfer).
Compare phonons and equations of state from two universal potentials against your own DFT
calculations, and test whether the models' uncertainties flag the failures.

**Leads.** Chen and Ong on M3GNet (2022); Deng and colleagues on CHGNet (2023); Batatia and
colleagues on MACE-MP-0; Merchant and colleagues, *Scaling deep learning for materials discovery*
(2023); the Matbench Discovery benchmark by Riebesell and colleagues.

### Differential privacy in the real world

**The open question.** The 2020 US Census used differential privacy to protect respondents,
which sparked debate about accuracy for small communities. How do we choose ε, explain it to the
public, and keep utility for the smallest groups?

**Why it matters.** Statistical agencies, technology companies and medical researchers all release
data about people. DP for training large models is an open frontier of its own.

**A realistic first experiment.** Release county-level counts from a public census-style dataset
at several values of ε, and measure the relative error as a function of population size. Find the
population below which the release becomes unusable.

**Leads.** Abowd and colleagues on the 2020 Census TopDown algorithm; Dwork and Roth's monograph.

### Energy-aware machine learning

**The open question.** How much energy does training and serving a model actually use, and which
techniques (quantisation, sparsity, better batching, smaller models) save the most energy for the
least loss in quality?

**Why it matters.** Strubell, Ganesh and McCallum (2019) and Patterson and colleagues (2021) put the
energy and carbon cost of large models on the research agenda; inference now dominates many
deployments. Careful, reproducible measurement is still rare.

**A realistic first experiment.** Measure energy per generated token for your Project 8 model at
fp32, fp16 and 8-bit precision, at several batch sizes, using NVML counters or CodeCarbon, and
report quality alongside energy.

**Leads.** Strubell, Ganesh and McCallum, *Energy and Policy Considerations for Deep Learning in
NLP* (ACL 2019); Patterson and colleagues, *Carbon Emissions and Large Neural Network Training*
(2021); Dettmers and colleagues on 8-bit inference (LLM.int8(), 2022).

### Local-first software and CRDTs

**The open question.** Can collaborative applications work offline, keep data on users' own
devices, and still merge edits correctly, at scale and with untrusted peers?

**Why it matters.** Conflict-free replicated data types (CRDTs) make this possible in principle,
but text CRDTs can interleave concurrent edits badly, and tolerating malicious peers is hard.

**A realistic first experiment.** Write a fuzzer that generates concurrent insertions at the same
position in Automerge and Yjs, and measure how often each produces interleaved text.

**Leads.** Shapiro and colleagues, *Conflict-free Replicated Data Types* (2011); Kleppmann and
colleagues, *Local-first software* (Onward! 2019); Weidner and Kleppmann's work on minimising
interleaving in collaborative text editing (the Fugue algorithm); Kleppmann, *Making CRDTs
Byzantine Fault Tolerant* (PaPoC 2022).

## Show your work

**Archive and cite.** Put code, data and environment files in a public repository with a licence
and a `CITATION.cff` file, and archive each release on Zenodo to get a DOI. For research
software, consider submitting to the *Journal of Open Source Software*.

**Write a workshop paper.** Most major conferences (NeurIPS, ICML, ICLR, SOSP, PLDI, STOC/FOCS
affiliated events, SC) host workshops with 4-page formats and short review cycles. Read three
accepted papers from last year's edition before you write. Structure: problem and
contribution on page 1, method, experiments with baselines and ablations, limitations, related
work.

**Post a preprint.** Once supervisors or co-authors agree, post the paper to arXiv in the right
category. Check the venue's policy on preprints first.

**Reproductions count.** A careful reproduction (positive or negative) can be submitted to the
ML Reproducibility Challenge or to reproducibility tracks at several venues, and artifact
evaluation committees at systems and PL conferences award badges for reusable artifacts.

**Get reviewed before the referees do.** Ask two people to review your draft using the checklist
from *Peer review*: claims, evidence, baselines, clarity. Revise, then submit.

**Talk about it.** Present at your group meeting, then at a reading group or a student workshop.
Prepare a one-slide summary; it is what people remember.

:::challenge Capstone challenge: Reproduce, extend, publish
Choose a paper published in the last three years at a top venue in your area, whose main claim
you find surprising or important. Then:

1. **Reproduce** its central result from scratch or from the authors' artifact, documenting
   every discrepancy and how you resolved it;
2. **Stress-test** it: new data, new scale, a stronger baseline, or a proof of a missing case;
3. **Extend** it with one genuinely new experiment, algorithm or theorem that the authors did not
   attempt, stated as a falsifiable claim before you run it;
4. **Write** a 4 to 6-page paper with a full artifact that regenerates every figure;
5. **Submit** it to a workshop or reproducibility track, or post it as a preprint, and email the
   original authors a polite summary of what you found.

Whether the original claim holds or not, you will have done what researchers do: taken a claim
seriously enough to test it, and added something new to what the world knows.
:::
