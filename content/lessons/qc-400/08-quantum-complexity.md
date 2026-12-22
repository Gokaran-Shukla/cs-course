---
title: "Quantum complexity"
minutes: 105
objectives:
  - "Define BQP precisely and show that its error bound can be amplified to any constant"
  - "Place BQP among classical classes: $\\mathrm{BPP}\\subseteq\\mathrm{BQP}\\subseteq\\mathrm{PP}\\subseteq\\mathrm{PSPACE}$, with the path-sum proof of the last containment"
  - "Use query complexity to prove separations (Simon) and lower bounds (Grover is optimal)"
  - "Explain QMA and why finding ground-state energies is hard even for quantum computers"
  - "Explain the complexity arguments behind quantum advantage experiments and dequantisation"
---

Newspaper articles often say that a quantum computer "tries every answer at once" and so will solve
any hard problem, from scheduling airlines to cracking every code. If that were true, a quantum
computer would solve NP-complete problems such as the travelling salesman problem in polynomial time.
Almost every expert believes it cannot. Yet it can factor, a problem believed to be outside classical
polynomial time. Where exactly is the boundary? Complexity theory gives precise answers to some of
these questions, provable separations in restricted models, and well-founded conjectures for the
rest. This last lesson pulls together the module: you will see why Grover cannot be improved, why
Simon's and Shor's speedups are exponential while Grover's is not, why ground-state energies are hard
even for quantum computers, and what "quantum advantage" experiments actually demonstrate.

## BQP: what a quantum computer can do efficiently

A decision problem is a set $L$ of yes-instances (bit strings). A single circuit has a fixed input size, so quantum algorithms are **uniform families of circuits**
$\{C_m\}$, one for each input length $m$, with a classical polynomial-time algorithm that writes down $C_m$ (otherwise you could hide an uncomputable answer in the
circuit's design).

:::definition BQP
$L \in \mathrm{BQP}$ (bounded-error quantum polynomial time) if there is a uniform family of circuits of size $\mathrm{poly}(m)$, from a fixed universal gate set, such that on
input $x$ (starting from $|x\rangle|0\cdots0\rangle$) measuring the first qubit gives
$$
P(1) \ge \tfrac23 \text{ if } x\in L, \qquad P(1) \le \tfrac13 \text{ if } x\notin L .
$$
:::

The constants $2/3$ and $1/3$ are arbitrary. **Amplification**: run the circuit $k$ times and take the majority vote. Each run is right with probability at least $2/3$,
independently, so by the Chernoff-Hoeffding bound the majority is wrong with probability at most $e^{-2k(1/6)^2} = e^{-k/18}$. Any error $\epsilon$ costs only $k = O(\log(1/\epsilon))$
repetitions. Even an advantage of $1/\mathrm{poly}(m)$ over $1/2$ can be amplified with polynomially many repetitions.

The classical analogues are **P** (deterministic polynomial time), **BPP** (randomised polynomial time with bounded error), **NP** (yes-instances have a polynomial-size
certificate that a polynomial-time verifier accepts), **PP** (randomised, accepting with probability merely above $1/2$, with no gap) and **PSPACE** (polynomial memory, any
time). Factoring, as a decision problem ("does $N$ have a factor below $k$?"), is in BQP by Shor's algorithm, and in NP ∩ coNP, but is not believed to be in BPP.

```python run
from math import comb, exp

def majority_error(k, p_correct=2/3):
    """Exact probability that the majority of k (odd) independent runs is wrong."""
    return sum(comb(k, j) * p_correct ** j * (1 - p_correct) ** (k - j) for j in range(0, k // 2 + 1))

print("  k   exact error   Hoeffding bound e^(-k/18)")
for k in (1, 5, 11, 21, 51, 101, 201):
    print(f"{k:4d}   {majority_error(k):.2e}     {exp(-k / 18):.2e}")
```

The bound is loose, but both fall exponentially: about 100 repetitions push the error below $10^{-3}$, and about 200 below $10^{-6}$.

## Where BQP sits among classical classes

$$
\mathrm{P}\ \subseteq\ \mathrm{BPP}\ \subseteq\ \mathrm{BQP}\ \subseteq\ \mathrm{PP}\ \subseteq\ \mathrm{PSPACE}.
$$

**$\mathrm{BPP}\subseteq\mathrm{BQP}$.** A quantum computer can produce random coins (measure $H|0\rangle$), and any classical circuit can be made reversible with Toffoli gates (keeping
garbage bits), so it can run any randomised algorithm.

**$\mathrm{BQP}\subseteq\mathrm{PSPACE}$: the path-sum argument.** A circuit $U = U_T\cdots U_1$ of gates acting on $n$ qubits gives the amplitude
$$
\langle y|U|x\rangle = \sum_{z_1, \dots, z_{T-1}\in\{0,1\}^n}\langle y|U_T|z_{T-1}\rangle\,\langle z_{T-1}|U_{T-1}|z_{T-2}\rangle\cdots\langle z_1|U_1|x\rangle ,
$$
inserting a complete set of basis states between consecutive gates (Feynman's **sum over paths**). Each factor is an entry of a small gate matrix, easy to compute. The sum has
up to $2^{n(T-1)}$ terms, but you can evaluate it depth-first, keeping only the current path in memory: $O(nT)$ bits. Exponential time, polynomial space. The acceptance
probability $\sum_y|\langle y|U|x\rangle|^2$ over outputs whose first bit is 1 is a further sum, also computable in polynomial space. So $\mathrm{BQP}\subseteq\mathrm{PSPACE}$. A refinement
(Adleman, DeMarrais and Huang, 1997) writes the amplitudes as differences of two counting problems and gives $\mathrm{BQP}\subseteq\mathrm{PP}$.

The path sum is the opposite trade-off to your state-vector simulators: those use $2^n$ memory and $O(T2^n)$ time; the path sum uses $O(nT)$ memory and up to $2^{nT}$ time.
Real simulators interpolate (tensor-network contraction is a clever path sum).

```python run
import numpy as np

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
T = np.diag([1, np.exp(1j * np.pi / 4)])
CNOT = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]])

def gate_entry(G, qubits, out, inp, n):
    """<out| G on `qubits` |inp> for basis states given as integers."""
    for q in range(n):                       # untouched qubits must agree
        if q not in qubits and ((out >> (n - 1 - q)) & 1) != ((inp >> (n - 1 - q)) & 1):
            return 0
    o = int("".join(str((out >> (n - 1 - q)) & 1) for q in qubits), 2)
    i = int("".join(str((inp >> (n - 1 - q)) & 1) for q in qubits), 2)
    return G[o, i]

calls = 0
def path_sum(circuit, n, y, x):
    """<y|U|x> by recursion over the last gate: memory O(depth), time exponential."""
    global calls
    calls += 1
    if not circuit:
        return 1.0 if x == y else 0.0
    G, qubits = circuit[-1]
    total = 0
    for z in range(2 ** n):
        e = gate_entry(G, qubits, y, z, n)
        if e != 0:
            total += e * path_sum(circuit[:-1], n, z, x)
    return total

def statevector(circuit, n, x):
    psi = np.zeros(2 ** n, dtype=complex); psi[x] = 1
    for G, qubits in circuit:
        T_ = psi.reshape([2] * n)
        m = len(qubits)
        T_ = np.tensordot(G.reshape([2] * (2 * m)), T_, axes=(list(range(m, 2 * m)), list(qubits)))
        psi = np.moveaxis(T_, list(range(m)), list(qubits)).reshape(-1)
    return psi

circ = [(H, (0,)), (CNOT, (0, 1)), (T, (1,)), (H, (2,)), (CNOT, (2, 1)), (H, (1,)), (T, (0,)), (CNOT, (1, 2)), (H, (0,))]
n = 3
psi = statevector(circ, n, 0)
for y in (0, 3, 5):
    calls = 0
    a = path_sum(circ, n, y, 0)
    print(f"<{y:03b}|U|000>: path sum {a:.4f}, state vector {psi[y]:.4f}, recursive calls {calls}")
```

**What is believed.** $\mathrm{BPP}\subsetneq\mathrm{BQP}$ (factoring is the main evidence) and $\mathrm{NP}\not\subseteq\mathrm{BQP}$. None of the containments is proved strict: proving
$\mathrm{BPP}\ne\mathrm{BQP}$ would imply $\mathrm{P}\ne\mathrm{PSPACE}$, a famous open problem. So unconditional separations come from restricted models, where you *can* prove things.

| Problem | What is known | What is believed |
|---|---|---|
| Factoring, discrete logarithm | in BQP (Shor) and in NP ∩ coNP | not in BPP; not NP-complete |
| SAT, travelling salesman (decision) | NP-complete; quadratic speedup by Grover | not in BQP |
| Simon's problem (oracle) | $O(n)$ quantum vs $\Omega(2^{n/2})$ classical queries | (a theorem, relative to the oracle) |
| Sampling random circuits | easy for a quantum computer | hard classically, under complexity conjectures |
| Local Hamiltonian ground energy | QMA-complete (next section) | hard even for quantum computers |

## Query complexity: where separations can be proved

In the **query model** (qc-300 lesson 6) the input is a black-box function $f$ and you count only queries. Here both separations and lower bounds are theorems.

**Simon's problem.** You are promised $f:\{0,1\}^n\to\{0,1\}^n$ satisfies $f(x) = f(x')$ if and only if $x' \in\{x, x\oplus s\}$ for a hidden $s\ne0$. Find $s$. Classically you must find a
**collision** $f(x) = f(x')$, and by the birthday paradox that needs $\Omega(2^{n/2})$ queries even with randomness. Quantumly:

1. Prepare $\frac{1}{\sqrt{2^n}}\sum_x|x\rangle|0\rangle$ and query: $\frac{1}{\sqrt{2^n}}\sum_x|x\rangle|f(x)\rangle$.
2. Measure (or ignore) the second register: the first collapses to $\frac{1}{\sqrt2}(|x_0\rangle + |x_0\oplus s\rangle)$ for random $x_0$.
3. Apply $H^{\otimes n}$: the amplitude of $|y\rangle$ is $\frac{1}{\sqrt{2^{n+1}}}\big((-1)^{x_0\cdot y} + (-1)^{(x_0\oplus s)\cdot y}\big)$, which is $0$ unless $y\cdot s = 0 \pmod 2$.
4. Each run gives a uniformly random $y$ with $y\cdot s = 0$. After about $n$ runs the $y$'s span the $(n-1)$-dimensional space orthogonal to $s$, and Gaussian elimination over GF(2)
   gives $s$.

That is $O(n)$ queries against $\Omega(2^{n/2})$: an **exponential separation** relative to an oracle, $\mathrm{BQP}^{O}\not\subseteq\mathrm{BPP}^{O}$. Simon's algorithm (1994) directly inspired
Shor's: replace XOR by addition modulo $r$ and $H^{\otimes n}$ by the QFT, and you have period finding. Both are hidden subgroup problems (lesson 3).

**Grover is optimal.** For unstructured search with one marked item among $N$, every quantum algorithm needs $\Omega(\sqrt N)$ queries (Bennett, Bernstein, Brassard and Vazirani, 1997).
The idea of the **hybrid argument**: run any $T$-query algorithm with *no* marked item and let $|\psi_t\rangle$ be its states. A query can only change the state where it puts amplitude on
the marked item $w$; since the total squared amplitude on all items is 1 per query, summing over $t$ and averaging over $w$ shows that for some $w$, marking it moves the final state
by at most $O(T/\sqrt N)$. To distinguish "marked" from "unmarked" reliably the final states must differ by a constant, so $T = \Omega(\sqrt N)$.

This has a famous consequence. Relative to an oracle, $\mathrm{NP}\not\subseteq\mathrm{BQP}$: an algorithm that treats an NP problem as a black-box search gains at most a square root.
Any exponential speedup for NP-complete problems would have to exploit structure, and none is known. Other tools give matching bounds for many problems: the **polynomial
method** (an algorithm making $T$ queries has acceptance probability that is a polynomial of degree at most $2T$ in the input bits) shows, for instance, that computing the parity of
$N$ bits needs $N/2$ queries, so for total functions quantum speedups in query complexity are at most polynomial (Beals and colleagues, 2001).

**The strongest oracle separation.** Raz and Tal (2018) showed, using the **Forrelation** problem (decide whether one Boolean function is correlated with the Fourier transform of
another), that relative to an oracle BQP is not contained even in the **polynomial hierarchy** PH, a vast generalisation of NP. Quantum computers can, in this black-box sense, do
things far outside the classical world of certificates and alternations.

:::example Simon's algorithm for $n = 3$
**Problem.** The hidden string is $s = 101$. Which outcomes $y$ can occur, and how do three of them determine $s$?

**Plan.** List the $y$ with $y\cdot s = y_0 + y_2 \equiv 0 \pmod 2$, then solve the linear system.

**Solution.**

1. Allowed outcomes: $000, 010, 101, 111$, each with probability $\frac14$.
2. Suppose the runs give $010$ and $111$ (the outcome $000$ carries no information).
3. They give the equations $s_1 = 0$ and $s_0 + s_1 + s_2 = 0$, so $s_1 = 0$ and $s_0 = s_2$.
4. The non-zero solution is $s = 101$.

**Check.** $101\cdot101 = 1 + 0 + 1 = 0$, consistent. Two independent equations in three unknowns leave exactly one non-zero solution, as needed. A classical algorithm would have to
query until it saw two inputs with equal outputs.
:::

## QMA and the local Hamiltonian problem

The quantum analogue of NP is **QMA** (Quantum Merlin-Arthur): yes-instances have a polynomial-size **quantum** certificate $|\xi\rangle$ that a BQP verifier accepts with probability
at least $2/3$, while for no-instances every certificate is accepted with probability at most $1/3$. Just as SAT is NP-complete, QMA has a natural complete problem, and it is physics:

:::definition The $k$-local Hamiltonian problem
Given $H = \sum_jH_j$ on $n$ qubits, each $H_j$ acting on at most $k$ qubits with $\|H_j\|\le\mathrm{poly}(n)$, and numbers $a < b$ with $b - a \ge 1/\mathrm{poly}(n)$: decide whether the
ground-state energy is at most $a$ or at least $b$ (promised one is true).
:::

Kitaev (1999) proved that 5-local Hamiltonian is QMA-complete, adapting the Cook-Levin proof: the certificate is the ground state of a "history" Hamiltonian that checks a whole
computation step by step (Feynman's clock construction). Later work brought it down to 2-local, and even to physically natural 2D lattice models.

The consequence is sobering for lessons 2 and 5. Phase estimation measures an energy efficiently **if** you can prepare a state with non-negligible overlap with the ground state;
QMA-hardness says that in the worst case, no efficient algorithm (quantum or classical) finds such a state. Quantum chemistry on quantum computers therefore rests on the hope that
*physically relevant* molecules are not worst-case instances, and that classical methods (Hartree-Fock, coupled cluster) can supply good initial states.

## Sampling, quantum advantage and dequantisation

Proving that a quantum computer beats every classical algorithm for a *decision* problem would separate BPP from BQP, beyond current techniques. **Sampling** problems give a way
round: produce samples from a distribution, rather than decide a yes/no question.

* **BosonSampling** (Aaronson and Arkhipov, 2011): sample photon patterns from a random linear-optical network; output probabilities are permanents of matrices, which are #P-hard.
* **IQP sampling** (Bremner, Jozsa and Shepherd): circuits of commuting gates, $H^{\otimes n}D H^{\otimes n}$ with $D$ diagonal.
* **Random circuit sampling**: run a random circuit of one- and two-qubit gates and sample its output.

The argument: if a classical algorithm could sample *exactly* from these distributions in polynomial time, then by Stockmeyer's approximate counting the polynomial hierarchy would
collapse to its third level, which is considered very unlikely. Hardness of *approximate* sampling rests on further conjectures (for example, that average-case permanents are hard).

Random circuit outputs have a signature: their probabilities $p(x)$ follow the **Porter-Thomas** (exponential) distribution, with some strings much likelier than others. An experiment
estimates how well its samples $x_1, \dots, x_k$ track the ideal probabilities with the **linear cross-entropy benchmark**
$$
F_{\text{XEB}} = 2^n\,\overline{p(x_i)} - 1 ,
$$
which is about 1 for ideal samples, 0 for uniform noise, and approximately the circuit fidelity in between. In 2019 a 53-qubit superconducting processor sampled random circuits with
$F_{\text{XEB}}\approx0.002$, claiming a task that would take a supercomputer 10,000 years; improved tensor-network algorithms later did it in hours on classical hardware, and larger
experiments since have moved the frontier again. Quantum advantage claims are a moving target, contested between experimental scale and classical cleverness.

```python run
import numpy as np

rng = np.random.default_rng(1)
n, depth = 10, 12
N = 2 ** n

def random_su2(rng):
    A = rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2))
    return np.linalg.qr(A)[0]

psi = np.zeros(N, dtype=complex); psi[0] = 1
for layer in range(depth):
    T = psi.reshape([2] * n)
    for q in range(n):
        T = np.moveaxis(np.tensordot(random_su2(rng), T, axes=([1], [q])), 0, q)
    for q in range(layer % 2, n - 1, 2):                 # CZ on alternating pairs (brick wall)
        T = T.copy(); idx = [slice(None)] * n; idx[q] = 1; idx[q + 1] = 1
        T[tuple(idx)] *= -1
    psi = T.reshape(-1)
p = np.abs(psi) ** 2

# Porter-Thomas: N p should be exponentially distributed, so P(N p > t) = e^-t
for t in (1, 2, 4):
    print(f"fraction of strings with N*p > {t}: {np.mean(N * p > t):.3f}   (Porter-Thomas: {np.exp(-t):.3f})")

def xeb(samples):
    return N * p[samples].mean() - 1

k = 20000
ideal = rng.choice(N, size=k, p=p)
uniform = rng.integers(0, N, size=k)
for F in (1.0, 0.5, 0.1):
    noisy = np.where(rng.random(k) < F, rng.choice(N, size=k, p=p), rng.integers(0, N, size=k))
    print(f"samples with fidelity {F}: XEB = {xeb(noisy):.3f}")
print(f"ideal samples: {xeb(ideal):.3f},  uniform samples: {xeb(uniform):.3f}")
```

For a Porter-Thomas distribution $\mathbb E_{x\sim p}[Np(x)] = 2$, so ideal samples give $F_{\text{XEB}}\approx1$; for a mixture of the ideal distribution (weight $F$) and uniform noise it is
about $F$. Computing $F_{\text{XEB}}$ needs the ideal $p(x)$, which is exactly what is classically hard at scale: experiments verify smaller or simplified versions of their circuits
and extrapolate.

**Dequantisation.** Speedups can also disappear on closer inspection. In 2018 Ewin Tang gave a classical algorithm for recommendation systems matching, up to polynomial factors,
a quantum algorithm that had been believed exponentially faster. The quantum algorithm assumed its input was loaded into a special data structure; Tang showed that the same
structure lets a classical algorithm sample just as cleverly. Similar caveats apply to quantum linear-system solvers (HHL): they output a *quantum state* $|x\rangle$, need efficient
state preparation and a well-conditioned sparse matrix, and are only useful if you need a few expectation values of $|x\rangle$, not the vector itself. The lesson is to read the
fine print: input model, output model, and the best classical competitor under the same assumptions.

:::aside Going deeper: what is classically easy
The **Gottesman-Knill theorem**: circuits of Clifford gates ($H$, $S$, CNOT), Pauli measurements and computational-basis inputs can be simulated in polynomial time by tracking
stabiliser generators (lesson 7's $(x|z)$ tableaux). Entanglement alone is therefore not enough for a speedup. Likewise **matchgate** circuits (free fermions) and circuits with
low entanglement (efficiently represented by **matrix product states**) are classically simulable. A useful quantum algorithm must escape all of these at once, which is part of why
good ones are rare.
:::

:::warning Common mistakes
1. **"Quantum computers try all answers in parallel."** Measurement returns one outcome; speedups come from interference, which works only for problems with exploitable structure.
2. **"Shor shows quantum computers solve NP-complete problems."** Factoring is in NP ∩ coNP and is not believed NP-complete.
3. **Confusing oracle separations with real ones.** Simon's problem separates BQP from BPP *relative to an oracle*; it says nothing unconditional about real problems.
4. **Treating quantum advantage demonstrations as useful computations.** Random circuit sampling was designed to be hard, not useful.
5. **Ignoring input and output costs.** Loading $N$ numbers into amplitudes generally costs $\Omega(N)$, and reading out a state costs exponentially many measurements.
:::

:::quiz Quick check
- q: 'Which containment is proved by evaluating Feynman''s sum over paths depth-first?'
  options: ['$\mathrm{BQP}\subseteq\mathrm{PSPACE}$', '$\mathrm{BPP}\subseteq\mathrm{BQP}$', '$\mathrm{NP}\subseteq\mathrm{BQP}$', '$\mathrm{BQP}\subseteq\mathrm{NP}$']
  answer: A
  solution: |
    1. The path sum computes amplitudes with memory proportional to the number of qubits times the depth, in exponential time: **A**.
    2. B is proved by simulating coins and reversible classical circuits; C and D are not known (C is believed false).
- q: 'Simon''s algorithm finds the hidden string with $O(n)$ queries. What does any classical randomised algorithm need?'
  options: ['$\Omega(2^{n/2})$ queries', '$O(n)$ queries', '$O(n^2)$ queries', '$\Omega(2^{n})$ queries for certain']
  answer: A
  solution: |
    1. Classically you must find a collision $f(x) = f(x\oplus s)$; by the birthday bound that takes $\Omega(2^{n/2})$ queries: **A**.
    2. $2^{n/2}$ queries already give a constant collision probability, so D overstates it.
- q: 'Which statements are proved theorems (not conjectures)? Select all that apply.'
  type: multi
  options: ['Unstructured search needs $\Omega(\sqrt N)$ quantum queries', '$\mathrm{BPP}\neq\mathrm{BQP}$', '$\mathrm{BQP}\subseteq\mathrm{PP}$', 'The 2-local Hamiltonian problem is QMA-complete', 'Factoring is not in BPP']
  answer: [A, C, D]
  solution: |
    1. A: the BBBV lower bound.
    2. B: not proved; it would imply $\mathrm{P}\neq\mathrm{PSPACE}$.
    3. C: Adleman, DeMarrais and Huang.
    4. D: Kitaev's theorem, improved from 5-local to 2-local by later work.
    5. E: not proved; it is believed, but no classical lower bound for factoring is known.
- q: 'A device''s samples give $F_{\text{XEB}} \approx 0.05$ on a random circuit. What is the best interpretation?'
  options: ['The samples carry about 5% of the ideal signal, roughly the circuit fidelity', 'The device is 5% faster than a classical computer', 'Only 5% of the qubits work', 'The circuit is classically easy']
  answer: A
  solution: |
    1. For a mixture of ideal output (weight $F$) and uniform noise, $F_{\text{XEB}}\approx F$: **A**.
    2. XEB says nothing directly about speed (B) or which qubits failed (C); classical hardness depends on the circuit's size and structure, not on the XEB value (D).
:::

## Exercises

:::exercise [easy] Amplifying by majority vote
Write `repetitions_needed(eps, p=2/3)` returning the smallest **odd** $k$ such that the majority of $k$ independent runs, each correct with probability $p$, is wrong with probability
at most `eps` (compute the binomial tail exactly).

```python starter
from math import comb

def repetitions_needed(eps, p=2/3):
    # your code here
    pass
```

```python tests
from math import comb
def err(k, p): return sum(comb(k, j) * p**j * (1 - p)**(k - j) for j in range(k // 2 + 1))
assert repetitions_needed(0.4) == 1
for eps in (0.1, 1e-3, 1e-6):
    k = repetitions_needed(eps)
    assert k % 2 == 1 and err(k, 2/3) <= eps and (k == 1 or err(k - 2, 2/3) > eps)
assert repetitions_needed(1e-3, p=0.9) < repetitions_needed(1e-3, p=0.6), "a bigger margin needs fewer runs"
print("All tests passed!")
```

:::solution
```python
from math import comb

def repetitions_needed(eps, p=2/3):
    k = 1
    while True:
        wrong = sum(comb(k, j) * p ** j * (1 - p) ** (k - j) for j in range(k // 2 + 1))
        if wrong <= eps:
            return k
        k += 2
```
The majority is wrong when at most $\lfloor k/2\rfloor$ runs are right. Odd $k$ avoids ties. The answer grows like $\log(1/\epsilon)/\delta^2$ with $\delta = p - \frac12$, which is why the
constants in the definition of BQP do not matter.
:::
:::

:::exercise [easy] True, false or open?
Classify each statement as **proved**, **disproved**, or **open (with the believed answer)**: (a) $\mathrm{P}\subseteq\mathrm{BQP}$; (b) Grover's algorithm can be improved to $O(N^{1/3})$
queries; (c) $\mathrm{NP}\subseteq\mathrm{BQP}$; (d) there is an oracle relative to which BQP is not in BPP; (e) a classical computer can simulate any quantum circuit given exponential time;
(f) Clifford circuits give exponential speedups.

:::solution
(a) **Proved**: $\mathrm{P}\subseteq\mathrm{BPP}\subseteq\mathrm{BQP}$, since reversible classical computation runs on a quantum computer.
(b) **Disproved**: the BBBV lower bound says $\Omega(\sqrt N)$ queries are necessary.
(c) **Open**, believed false: relative to an oracle it fails (BBBV), and no structure in NP-complete problems is known that quantum algorithms could exploit.
(d) **Proved**: Simon's problem (and Bernstein-Vazirani's recursive problem before it).
(e) **Proved**: state-vector simulation in exponential time, or path sums in polynomial space. Quantum computers do not compute anything uncomputable.
(f) **Disproved**: by the Gottesman-Knill theorem they are efficiently classically simulable.
:::
:::

:::exercise [medium] Amplitudes by path sums
Write `path_amplitude(circuit, n, y, x)` returning $\langle y|U|x\rangle$ for `circuit`, a list of `(G, qubits)` with `G` a $2^m\times2^m$ matrix on the listed qubits (qubit 0 most significant),
using recursion over gates and **no** $2^n$-element arrays.

```python starter
import numpy as np

def path_amplitude(circuit, n, y, x):
    # your code here
    pass
```

```python tests
import numpy as np
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2); T = np.diag([1, np.exp(1j * np.pi / 4)])
CX = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]])
def sv(circuit, n, x):
    psi = np.zeros(2 ** n, dtype=complex); psi[x] = 1
    for G, qs in circuit:
        m = len(qs); Tn = psi.reshape([2] * n)
        Tn = np.tensordot(G.reshape([2] * (2 * m)), Tn, axes=(list(range(m, 2 * m)), list(qs)))
        psi = np.moveaxis(Tn, list(range(m)), list(qs)).reshape(-1)
    return psi
bell = [(H, (0,)), (CX, (0, 1))]
assert np.isclose(path_amplitude(bell, 2, 3, 0), 1 / np.sqrt(2)) and np.isclose(path_amplitude(bell, 2, 1, 0), 0)
rng = np.random.default_rng(0)
gates = [(H, 1), (T, 1), (CX, 2)]
for trial in range(5):
    circ = []
    for _ in range(8):
        G, m = gates[rng.integers(3)]
        qs = tuple(rng.choice(3, size=m, replace=False).tolist())
        circ.append((G, qs))
    x = int(rng.integers(8)); psi = sv(circ, 3, x)
    for y in range(8):
        assert np.isclose(path_amplitude(circ, 3, y, x), psi[y]), "must match the state vector"
print("All tests passed!")
```

:::hint
Base case: an empty circuit gives 1 if $x = y$ else 0. Otherwise peel off the last gate $G$, writing the circuit as $GV$: $\langle y|GV|x\rangle = \sum_z\langle y|G|z\rangle\langle z|V|x\rangle$. The entry
$\langle y|G|z\rangle$ is zero unless $y$ and $z$ agree outside the gate's qubits, so only $2^m$ values of $z$ contribute.
:::

:::solution
```python
import numpy as np

def path_amplitude(circuit, n, y, x):
    if not circuit:
        return 1.0 + 0j if x == y else 0j
    G, qs = circuit[-1]
    m = len(qs)
    bit = lambda v, q: (v >> (n - 1 - q)) & 1
    out_local = int("".join(str(bit(y, q)) for q in qs), 2)
    total = 0j
    for local in range(2 ** m):                  # only z that agree with y outside qs
        z = y
        for j, q in enumerate(qs):
            b = (local >> (m - 1 - j)) & 1
            z = (z & ~(1 << (n - 1 - q))) | (b << (n - 1 - q))
        g = G[out_local, local]
        if g != 0:
            total += g * path_amplitude(circuit[:-1], n, z, x)
    return total
```
The recursion depth equals the number of gates and each level stores a few integers, so memory is $O(T)$ words; time is up to $\prod_t2^{m_t}$, exponential in the number of gates. Skipping
zero entries is the start of real path-sum optimisations: for circuits of $H$, $T$ and CNOT the sum can be written as a sum over only the Hadamard "branch" bits, $2^{\#H}$ terms.
:::
:::

:::exercise [medium] Solving Simon's equations
Write `solve_simon(ys, n)` that returns the unique non-zero $s$ (as an integer) with $y\cdot s \equiv 0 \pmod 2$ for every $y$ in `ys` (integers), assuming the $y$'s span an $(n-1)$-dimensional
space. Use Gaussian elimination over GF(2), not brute force over all $s$.

```python starter
def solve_simon(ys, n):
    # your code here
    pass
```

```python tests
assert solve_simon([0b010, 0b111], 3) == 0b101
import random
random.seed(4)
for n in range(2, 13):
    for _ in range(5):
        s = random.randrange(1, 2 ** n)
        ys = []
        while True:
            y = random.randrange(2 ** n)
            if bin(y & s).count("1") % 2 == 0:
                ys.append(y)
            # stop once the solution is unique
            sols = [t for t in range(1, 2 ** n) if all(bin(t & v).count("1") % 2 == 0 for v in ys)] if n <= 8 else None
            if (sols is not None and len(sols) == 1) or (sols is None and len(ys) >= 3 * n):
                break
        assert solve_simon(ys, n) == s, f"n={n}"
print("All tests passed!")
```

:::hint
Row-reduce the $y$'s (as bit rows) to reduced echelon form. The column without a pivot is a free variable; set it to 1 and read off each pivot variable as the parity of the free
column's entries in its row.
:::

:::solution
```python
def solve_simon(ys, n):
    rows = []
    pivots = []                          # pivot column (bit position, 0 = most significant) for each row
    for y in ys:
        v = y
        for r, p in zip(rows, pivots):   # reduce by existing rows
            if (v >> (n - 1 - p)) & 1:
                v ^= r
        if v:
            p = next(c for c in range(n) if (v >> (n - 1 - c)) & 1)
            for i in range(len(rows)):   # keep the echelon form reduced
                if (rows[i] >> (n - 1 - p)) & 1:
                    rows[i] ^= v
            rows.append(v); pivots.append(p)
    free = [c for c in range(n) if c not in pivots]
    f = free[0]                          # rank n - 1: exactly one free column
    s = 1 << (n - 1 - f)
    for r, p in zip(rows, pivots):
        if (r >> (n - 1 - f)) & 1:
            s |= 1 << (n - 1 - p)
    return s
```
In reduced echelon form each row reads $s_p + \sum_{\text{free }c}r_c s_c = 0$, so with the single free variable $s_f = 1$ every pivot variable equals the row's entry in column $f$. This costs
$O(n^2)$ word operations per $y$, so Simon's whole algorithm is polynomial: $O(n)$ quantum queries plus $O(n^3)$ classical post-processing.
:::
:::

:::exercise [hard] Simon's algorithm, simulated
Write `simon_sample(f, n, rng)` that simulates one run of Simon's circuit for a function `f` (a list of length $2^n$) and returns the measured $y$, and `simon(f, n, rng)` that repeats
runs, collects equations until the solution is unique, and returns $s$. Simulate the quantum state honestly: group the first register by the value of $f$, pick the second-register
outcome with the right probability, apply $H^{\otimes n}$ to the collapsed first register, and sample.

```python starter
import numpy as np

def simon_sample(f, n, rng):
    # your code here
    pass

def simon(f, n, rng):
    # your code here
    pass
```

```python tests
import numpy as np
def make_f(n, s, rng):
    N = 2 ** n; labels = rng.permutation(N); f = [None] * N; k = 0
    for x in range(N):
        if f[x] is None:
            f[x] = f[x ^ s] = int(labels[k]); k += 1
    return f
rng = np.random.default_rng(8)
for n in (2, 3, 5, 7, 9):
    s = int(rng.integers(1, 2 ** n))
    f = make_f(n, s, rng)
    ys = [simon_sample(f, n, rng) for _ in range(40)]
    assert all(bin(y & s).count("1") % 2 == 0 for y in ys), "every outcome must satisfy y.s = 0"
    assert len(set(ys)) > 1 or n == 1
    assert simon(f, n, rng) == s, f"wrong s for n={n}"
print("All tests passed!")
```

:::hint
After measuring the second register with value $v$, the first register is the uniform superposition over $\{x : f(x) = v\}$ (here two strings). A fast Walsh-Hadamard transform, or
`np.kron` of $H$'s for small $n$, gives the amplitudes of $y$. Stop collecting when the rank of your equations reaches $n - 1$, then solve over GF(2) (reuse the previous exercise).
:::

:::solution
```python
import numpy as np

def _hadamard_transform(v):
    v = v.astype(float).copy(); h = 1
    while h < len(v):
        for i in range(0, len(v), 2 * h):
            a, b = v[i:i + h].copy(), v[i + h:i + 2 * h].copy()
            v[i:i + h], v[i + h:i + 2 * h] = a + b, a - b
        h *= 2
    return v / np.sqrt(len(v))

def simon_sample(f, n, rng):
    N = 2 ** n
    f = np.asarray(f)
    v = f[rng.integers(N)]                  # second-register outcome: P(v) = |{x: f(x)=v}| / N
    first = (f == v).astype(float)
    first /= np.linalg.norm(first)
    amps = _hadamard_transform(first)
    p = amps ** 2
    return int(rng.choice(N, p=p / p.sum()))

def _rank_and_rows(ys, n):
    rows, piv = [], []
    for y in ys:
        v = y
        for r, p in zip(rows, piv):
            if (v >> (n - 1 - p)) & 1:
                v ^= r
        if v:
            p = next(c for c in range(n) if (v >> (n - 1 - c)) & 1)
            for i in range(len(rows)):
                if (rows[i] >> (n - 1 - p)) & 1:
                    rows[i] ^= v
            rows.append(v); piv.append(p)
    return rows, piv

def simon(f, n, rng):
    ys = []
    while True:
        ys.append(simon_sample(f, n, rng))
        rows, piv = _rank_and_rows(ys, n)
        if len(rows) == n - 1:
            fcol = next(c for c in range(n) if c not in piv)
            s = 1 << (n - 1 - fcol)
            for r, p in zip(rows, piv):
                if (r >> (n - 1 - fcol)) & 1:
                    s |= 1 << (n - 1 - p)
            return s
```
Choosing a uniformly random $x$ and taking $v = f(x)$ samples the second-register outcome with exactly the Born probabilities (each value has two preimages). The collapsed first register is
$(|x_0\rangle + |x_0\oplus s\rangle)/\sqrt2$, and the Walsh-Hadamard transform puts zero amplitude on every $y$ with $y\cdot s = 1$. On average about $n + 1$ runs reach rank $n - 1$: each new $y$ is
independent of the previous ones with probability at least $1/2$.
:::
:::

:::exercise [hard] Cross-entropy benchmarking
Write `xeb(samples, p)` returning $F_{\text{XEB}} = 2^n\,\overline{p(x_i)} - 1$ for sample indices and the ideal probability vector `p`, and `noisy_samples(p, F, k, rng)` that draws `k` samples
from the mixture $F\,p + (1-F)\,\text{uniform}$. Then show that for a Porter-Thomas distribution, $\mathbb E[F_{\text{XEB}}] = F\,(2^n\sum_xp(x)^2 - 1) \approx F$.

```python starter
import numpy as np

def xeb(samples, p):
    # your code here
    pass

def noisy_samples(p, F, k, rng):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(12)
N = 2 ** 12
p = rng.exponential(size=N); p /= p.sum()               # Porter-Thomas-like probabilities
assert np.isclose(xeb(np.arange(N), np.ones(N) / N), 0), "uniform p gives 0"
expected_ideal = N * np.sum(p ** 2) - 1
for F in (1.0, 0.6, 0.2, 0.0):
    s = noisy_samples(p, F, 200000, rng)
    assert s.shape == (200000,) and s.min() >= 0 and s.max() < N
    assert abs(xeb(s, p) - F * expected_ideal) < 0.03, f"F={F}: XEB {xeb(s, p)} vs {F * expected_ideal}"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def xeb(samples, p):
    p = np.asarray(p)
    return len(p) * float(np.mean(p[np.asarray(samples)])) - 1

def noisy_samples(p, F, k, rng):
    N = len(p)
    good = rng.random(k) < F
    out = rng.integers(0, N, size=k)
    out[good] = rng.choice(N, size=int(good.sum()), p=p)
    return out
```
**Derivation.** For samples from $q = Fp + (1-F)/N$, $\mathbb E[p(x)] = \sum_xq(x)p(x) = F\sum_xp(x)^2 + (1-F)/N$. Multiplying by $N$ and subtracting 1 gives $F(N\sum_xp^2 - 1)$. For Porter-Thomas
probabilities $Np(x)$ is exponentially distributed with mean 1 and second moment 2, so $N\sum_xp^2 = \mathbb E[(Np)^2] \approx 2$, and $F_{\text{XEB}}\approx F$. The same calculation explains why
XEB fails as a certificate if an adversary can find the *heavy* outputs classically: sampling only strings with large $p(x)$ inflates the score, which is why the hardness of identifying
heavy outputs is part of the complexity argument.
:::
:::

:::summary
- BQP is decision problems solved by uniform polynomial-size quantum circuits with bounded error; majority votes amplify the error to $\epsilon$ with $O(\log1/\epsilon)$ repetitions.
- $\mathrm{P}\subseteq\mathrm{BPP}\subseteq\mathrm{BQP}\subseteq\mathrm{PP}\subseteq\mathrm{PSPACE}$; the path sum shows the polynomial-space bound. No containment is known to be strict.
- In the query model separations are theorems: Simon's problem needs $O(n)$ quantum versus $\Omega(2^{n/2})$ classical queries; Grover is optimal at $\Theta(\sqrt N)$, so black-box NP search gains only a square root.
- Factoring is in BQP and NP ∩ coNP; NP-complete problems are believed not to be in BQP.
- QMA is quantum NP, and the local Hamiltonian problem is QMA-complete: ground-state energies are hard in the worst case even for quantum computers.
- Sampling problems (BosonSampling, IQP, random circuits) give the strongest complexity evidence for near-term advantage; XEB measures how well samples track the ideal distribution.
- Claimed speedups must be read with their input and output models; dequantisation has removed some, and Clifford, matchgate and low-entanglement circuits are classically easy.
:::
