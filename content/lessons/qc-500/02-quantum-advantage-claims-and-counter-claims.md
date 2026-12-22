---
title: "Quantum advantage: claims and counter-claims"
minutes: 150
objectives:
  - "State precisely what a quantum-advantage claim asserts: the task, the quantum run, the best classical cost, the complexity evidence and the verification"
  - "Compute linear cross-entropy benchmarking scores, relate them to circuit fidelity, and estimate the samples needed to certify them"
  - "Reproduce in miniature why classical simulation cost scales with the fidelity being imitated"
  - "Explain how noise, shallow depth and weak benchmarks open the door to classical counter-claims"
  - "Assess a new advantage claim with a checklist, and name open problems in verifiable advantage"
---

In October 2019 a team using a 53-qubit superconducting processor reported that it had sampled from
a random quantum circuit in about 200 seconds, a task they estimated would take a state-of-the-art
supercomputer 10,000 years. Within days a rival group posted an analysis claiming the same task
could be done in about two and a half days with better use of disk storage. By 2022 tensor-network
methods had produced comparable samples in hours on a few hundred GPUs. Was the claim wrong? Not
exactly: the experiment did what it said, and the classical estimates moved, as they are supposed
to. This lesson teaches you to read such claims the way referees do: what exactly is being claimed,
what the complexity theory does and does not prove, and where classical counter-attacks come from.
You will reproduce the central effect, that classical cost scales with the *fidelity* being
imitated, in a few lines of NumPy.

## What an advantage claim claims

John Preskill coined **quantum supremacy** ("Quantum computing and the entanglement frontier", 2012)
for the point where a quantum device does *some* well-defined task beyond any classical computer in
practice. Today people more often say **quantum advantage** or **beyond-classical**. A credible claim
has five parts, and counter-claims usually attack one of them.

| Part | Question to ask |
|---|---|
| The task | Is it precisely defined, including the allowed error (fidelity, total variation distance)? |
| The quantum run | How long did it take, how many samples, at what measured fidelity? |
| The classical baseline | Which algorithm, on which hardware, at the *same* fidelity, and was it actually run or only estimated? |
| Complexity evidence | What is proved about hardness, under which conjectures, for which error model? |
| Verification | How do we know the device did the task, when checking it may itself be classically hard? |

The complexity evidence is subtle and worth stating carefully.

* **Proved:** if a classical computer could sample *exactly* from the output distribution of
  IQP circuits (Bremner, Jozsa and Shepherd, "Classical simulation of commuting quantum computations
  implies collapse of the polynomial hierarchy", 2011) or linear-optical networks (Aaronson and
  Arkhipov, "The computational complexity of linear optics", 2011), the polynomial hierarchy would
  collapse, which complexity theorists consider very unlikely.
* **Proved:** computing output probabilities of random circuits is #P-hard on average for
  near-exact approximations (Bouland, Fefferman, Nirkhe and Vazirani, "On the complexity and
  verification of quantum random circuit sampling", 2019).
* **Conjectured:** that *approximate* sampling, at the noise levels of real devices, is
  classically hard. Every experimental claim rests on conjectures of this kind plus the best known
  classical algorithms, which is why claims can be overturned without anyone making a mistake.

## Random circuit sampling and cross-entropy benchmarking

In **random circuit sampling** (RCS), a circuit $C$ of random single-qubit gates and fixed two-qubit
gates acts on $n$ qubits, and the task is to output bit strings $x$ distributed close to
$p(x) = |\langle x|C|0^n\rangle|^2$. For deep enough random circuits the probabilities follow the
**Porter-Thomas** distribution: $Np$ (with $N = 2^n$) is approximately exponentially distributed,
so a few strings are much heavier than average. The **linear cross-entropy benchmark** (Boixo and
colleagues, "Characterizing quantum supremacy in near-term devices", 2018) rewards samples that land
on heavy strings:
$$
F_{\text{XEB}} = N\,\mathbb{E}_{x\sim q}[p(x)] - 1 ,
$$
where $q$ is the device's distribution. If $q = p$ (a perfect device), $F_{\text{XEB}} = N\sum_x p(x)^2 - 1$,
which is $1$ for Porter-Thomas, since $\mathbb{E}[(Np)^2] = 2$ for an exponential distribution. If
$q$ is uniform, $F_{\text{XEB}} = 0$. A common noise model writes the device state as
$\rho = F|\psi\rangle\langle\psi| + (1-F)I/N$ (global depolarising), and then
$$
F_{\text{XEB}} = F\Big(N\sum_x p(x)^2 - 1\Big) \approx F .
$$
So the XEB score is used as an estimate of the circuit **fidelity** $F$. In the **digital error
model** each gate and measurement either works or fails, so
$F \approx \prod_g (1 - e_g)$; with thousands of gates, $F$ is small. The 2019 experiment reported
$F_{\text{XEB}} \approx 0.2\%$, consistent with this product.

Let us run RCS on a $3\times4$ grid with the gate set of the 2019 experiment: each cycle applies a
random choice of $\sqrt{X}$, $\sqrt{Y}$, $\sqrt{W}$ (with $W = (X+Y)/\sqrt2$) to every qubit,
never repeating the previous gate on a qubit, followed by a layer of CZ gates on one of four
coupler patterns. (The real experiment used a different two-qubit gate; see the hard exercise for why
that matters.)

```python run
import numpy as np

ROWS, COLS = 3, 4
N_Q = ROWS * COLS
# label qubits so that columns 0-1 are qubits 0-5 and columns 2-3 are qubits 6-11
Q = lambda r, c: (r * 2 + c) if c < 2 else 6 + r * 2 + (c - 2)
SQ = [np.array([[1, -1j], [-1j, 1]]) / np.sqrt(2),                       # sqrt(X)
      np.array([[1, -1], [1, 1]]) / np.sqrt(2),                          # sqrt(Y)
      np.array([[1, -np.sqrt(1j)], [np.sqrt(-1j), 1]]) / np.sqrt(2)]     # sqrt(W)
LAYERS = [[(Q(r, c), Q(r, c + 1)) for r in range(ROWS) for c in (0, 2)],   # horizontal, inside halves
          [(Q(0, c), Q(1, c)) for c in range(COLS)],                        # vertical, rows 0-1
          [(Q(r, 1), Q(r, 2)) for r in range(ROWS)],                        # horizontal, across the middle
          [(Q(1, c), Q(2, c)) for c in range(COLS)]]                        # vertical, rows 1-2

def random_circuit(depth, rng):
    gates, prev = [], [-1] * N_Q
    for t in range(depth):
        choice = [int(rng.choice([g for g in range(3) if g != prev[q]])) for q in range(N_Q)]
        prev = choice
        gates.append((choice, LAYERS[t % 4]))
    return gates

def apply_1q(psi, U, q, n):
    psi = psi.reshape(2 ** q, 2, 2 ** (n - q - 1))
    return np.einsum("ab,ibj->iaj", U, psi).reshape(-1)

def simulate(gates, n=N_Q):
    psi = np.zeros(2 ** n, complex); psi[0] = 1
    x = np.arange(2 ** n)
    for choice, pairs in gates:
        for q in range(n):
            psi = apply_1q(psi, SQ[choice[q]], q, n)
        for a, b in pairs:
            psi = psi * (1 - 2 * (((x >> (n - 1 - a)) & 1) & ((x >> (n - 1 - b)) & 1)))
    return psi

def linear_xeb(samples, p):
    return len(p) * p[samples].mean() - 1

rng = np.random.default_rng(2019)
S, F = 20000, 0.3
for depth in (4, 8, 12, 16):
    p = np.abs(simulate(random_circuit(depth, rng))) ** 2
    ideal = rng.choice(len(p), S, p=p)
    noisy = np.where(rng.random(S) < F, rng.choice(len(p), S, p=p), rng.integers(0, len(p), S))
    uniform = rng.integers(0, len(p), S)
    print(f"depth {depth:2d}: N*sum(p^2) = {len(p) * np.sum(p ** 2):.2f}   XEB ideal {linear_xeb(ideal, p):+.3f}"
          f"   noisy (F = 0.3) {linear_xeb(noisy, p):+.3f}   uniform {linear_xeb(uniform, p):+.3f}")
```

The ideal sampler scores about 1, the noisy one about $F = 0.3$, the uniform one about 0, as the
formulas predict. The statistical error on $F_{\text{XEB}}$ from $S$ samples is about $1/\sqrt S$,
because $Np(x)$ has variance about 1 under Porter-Thomas. To resolve $F = 0.002$ at five standard
deviations needs $S \approx (5/0.002)^2 \approx 6\times10^6$ samples, which is why experiments
collect millions.

Two catches. First, computing $F_{\text{XEB}}$ needs the ideal $p(x)$, so for the largest circuits
the score cannot be computed at all; experiments verify on smaller or simplified ("patch" or
"elided") circuits and extrapolate. Second, XEB is a proxy: a classical algorithm may score well on
XEB without sampling the right distribution, which is the opening for spoofing.

:::example Predicting fidelity from gate errors
**Problem.** A processor runs a 53-qubit, 20-cycle circuit with roughly 1,100 single-qubit gates at
error $0.16\%$, 430 two-qubit gates at error $0.6\%$, and 53 measurements at error $3.8\%$
(illustrative numbers of the order reported in 2019). Predict $F$ and the samples needed for a
$5\sigma$ XEB result.

**Plan.** Multiply success probabilities (digital error model), then use $\sigma \approx 1/\sqrt S$.

**Solution.**

1. $(1-0.0016)^{1100} \approx e^{-1.76} = 0.172$.
2. $(1-0.006)^{430} \approx e^{-2.59} = 0.075$.
3. $(1-0.038)^{53} \approx e^{-2.05} = 0.128$.
4. $F \approx 0.172\times0.075\times0.128 \approx 1.7\times10^{-3}$.
5. $S \ge (5/F)^2 \approx 9\times10^6$ samples.

```python run
import math
F = (1 - 0.0016) ** 1100 * (1 - 0.006) ** 430 * (1 - 0.038) ** 53
print(f"predicted fidelity F = {F:.2e}")
print(f"samples for 5 sigma:  {math.ceil((5 / F) ** 2):.2e}")
print(f"fraction of failure from two-qubit gates: {-430 * math.log(1 - 0.006) / -math.log(F):.0%}")
```

**Check.** The prediction is close to the $\approx 0.2\%$ reported, which is evidence that errors
are roughly independent (the digital model works). Readout and two-qubit gates dominate, so those
are what hardware groups improve first.
:::

## Counter-claim I: classical cost scales with fidelity

The key insight of the classical side is that you do not have to simulate the circuit perfectly: you
only have to match a fidelity of $0.2\%$. Markov, Fatima, Isakov and Boixo ("Quantum supremacy is
both closer and farther than it appears", 2018) pointed out that an exact simulation can be written as
a sum of many independent **paths**, and summing only a fraction $f$ of them gives a state of
fidelity about $f$ at a fraction $f$ of the cost.

Here is the mechanism in its simplest form. A CZ gate splits as a sum of two product terms:
$$
\mathrm{CZ} = |0\rangle\langle0|\otimes I + |1\rangle\langle1|\otimes Z .
$$
Cut a circuit into two halves and split every CZ that crosses the cut. With $k$ cut gates the output
is a sum of $2^k$ terms, each a product of a left-half state and a right-half state, and each half
needs only $2^{n/2}$ amplitudes. Keep a random fraction of the terms and you have a cheap, approximate
simulator whose fidelity, and XEB score, equals the fraction kept.

```python run
import numpy as np

ROWS, COLS, N_Q = 3, 4, 12
Q = lambda r, c: (r * 2 + c) if c < 2 else 6 + r * 2 + (c - 2)
SQ = [np.array([[1, -1j], [-1j, 1]]) / np.sqrt(2),
      np.array([[1, -1], [1, 1]]) / np.sqrt(2),
      np.array([[1, -np.sqrt(1j)], [np.sqrt(-1j), 1]]) / np.sqrt(2)]
LAYERS = [[(Q(r, c), Q(r, c + 1)) for r in range(ROWS) for c in (0, 2)],
          [(Q(0, c), Q(1, c)) for c in range(COLS)],
          [(Q(r, 1), Q(r, 2)) for r in range(ROWS)],          # these CZs cross the cut
          [(Q(1, c), Q(2, c)) for c in range(COLS)]]

def random_circuit(depth, rng):
    gates, prev = [], [-1] * N_Q
    for t in range(depth):
        choice = [int(rng.choice([g for g in range(3) if g != prev[q]])) for q in range(N_Q)]
        prev = choice
        gates.append((choice, LAYERS[t % 4]))
    return gates

def apply_1q(psi, U, q, n):
    psi = psi.reshape(2 ** q, 2, 2 ** (n - q - 1))
    return np.einsum("ab,ibj->iaj", U, psi).reshape(-1)

def run(gates, n, offset, branch=None):
    """Simulate qubits offset .. offset+n-1. A CZ crossing the cut contributes |x><x| on its first
    qubit and Z^x on its second, where x = branch[k] for the k-th cut gate."""
    psi = np.zeros(2 ** n, complex); psi[0] = 1
    y = np.arange(2 ** n)
    bit = lambda q: (y >> (n - 1 - (q - offset))) & 1
    inside = lambda q: offset <= q < offset + n
    k = 0
    for choice, pairs in gates:
        for q in range(n):
            psi = apply_1q(psi, SQ[choice[q + offset]], q, n)
        for a, b in pairs:
            if inside(a) and inside(b):
                psi = psi * (1 - 2 * (bit(a) & bit(b)))
            elif inside(a) or inside(b):
                x = branch[k]; k += 1
                psi = psi * ((bit(a) == x) if inside(a) else (1 - 2 * bit(b)) ** x)
    return psi

rng = np.random.default_rng(3)
gates = random_circuit(12, rng)
p = np.abs(run(gates, N_Q, 0)) ** 2                    # exact, for scoring only
k = sum(len(pairs) for _, pairs in gates if pairs is LAYERS[2])
branches = [[(m >> i) & 1 for i in range(k)] for m in range(2 ** k)]
halves = [(run(gates, 6, 0, b), run(gates, 6, 6, b)) for b in branches]
exact = sum(np.kron(L, R) for L, R in halves)
print(f"{k} CZ gates cross the cut -> {2 ** k} paths, each two 6-qubit simulations")
print("sum of all paths equals the circuit:", np.allclose(np.abs(exact) ** 2, p))
for frac in (1 / 64, 1 / 16, 1 / 4, 1 / 2, 1):
    keep = rng.choice(len(halves), int(frac * len(halves)), replace=False)
    amp = sum(np.kron(*halves[i]) for i in keep)
    fid = abs(np.vdot(amp, exact)) ** 2 / (np.vdot(amp, amp).real * np.vdot(exact, exact).real)
    q = np.abs(amp) ** 2 / np.sum(np.abs(amp) ** 2)
    print(f"keep {len(keep):3d} paths ({frac:5.3f} of the work): fidelity {fid:.3f}, exact XEB {len(p) * np.sum(p * q) - 1:+.3f}")
```

Fidelity and XEB track the fraction of work almost exactly. Real attacks use the same principle with
far better machinery: **tensor-network contraction** with carefully chosen contraction orders and
**slicing** (fixing some indices and summing the slices independently, exactly as our branches do),
run on GPU clusters. Pan, Chen and Zhang ("Solving the sampling problem of the Sycamore quantum
circuits", 2022) reported generating a million samples matching the 2019 XEB score in about 15 hours
on 512 GPUs, using the extra trick of computing many correlated samples at once. Other groups reported
faster runs on large supercomputers. None of this shows the experiment was flawed; it shows that
"10,000 years" was an estimate of the best *known* method, and classical methods improved by many
orders of magnitude once there was a target to beat.

:::example What does it cost to imitate a noisy device?
**Problem.** Suppose an exact tensor-network simulation of a circuit would cost $C = 10^{21}$
floating-point operations, and the experiment's fidelity is $F = 2\times10^{-3}$. Estimate the cost of
a classical simulation that matches the experiment's XEB, and its time on a machine sustaining
$10^{17}$ operations per second. How does the picture change if the experiment adds 4 qubits and
the exact cost grows by a factor of 16, while $F$ falls to $10^{-3}$?

**Plan.** By the path-dropping argument, cost $\approx F\cdot C$.

**Solution.**

1. $F\cdot C = 2\times10^{-3}\times10^{21} = 2\times10^{18}$ operations: $20$ seconds.
2. Bigger experiment: $C' = 1.6\times10^{22}$, $F' = 10^{-3}$, so $F'C' = 1.6\times10^{19}$ operations: about 3 minutes.
3. The classical cost grew by $8\times$, not $16\times$, because lower fidelity is cheaper to imitate.

**Check.** Exact cost grows exponentially with $n$ and depth, but fidelity also falls exponentially
with the number of gates. Whether the quantum side stays ahead depends on which exponential wins,
which is why improving gate error matters more for advantage claims than adding qubits. (The
operation counts here are illustrative; real contraction costs depend heavily on circuit geometry and
memory limits.)
:::

## Counter-claim II: noise and weak benchmarks

Noise does not only lower $F$; it changes the computational problem.

* **Noise makes deep circuits easy.** Aharonov, Gao, Landau, Liu and Vazirani ("A polynomial-time
  classical algorithm for noisy random circuit sampling", 2023) **proved** that for a constant rate of
  depolarising noise per gate and circuits that anticoncentrate, a classical algorithm can sample to
  small total variation distance in time polynomial in $n$ (exponential in $1/\epsilon$ for noise rate
  $\epsilon$). The idea: write the circuit in the Pauli basis; noise damps every Pauli path by a factor
  per non-identity Pauli, so high-weight paths contribute almost nothing and can be dropped. The
  result is asymptotic and does not directly simulate today's experiments, whose noise per gate is
  small and whose sizes are fixed, but it says that RCS **without error correction** cannot give an
  advantage that scales forever.
* **XEB can be gamed.** Barak, Chou and Gao ("Spoofing linear cross-entropy benchmarking in shallow
  quantum circuits", 2021) showed that for shallow circuits, simulating disconnected patches gives a
  positive XEB efficiently. Gao and colleagues ("Limitations of linear cross-entropy as a measure for
  quantum advantage", 2021, published 2024) showed an algorithm that exploits the structure of noisy
  circuits to score XEB comparable to experiments of the time, at modest cost, and argued that XEB can
  overestimate fidelity when errors are not global.
* **There is a phase transition.** Morvan and colleagues ("Phase transitions in random circuit
  sampling", 2023, published 2024) reported, with experiments on up to about 70 qubits, that whether
  noisy RCS retains global correlations depends on the error per cycle times the number of qubits:
  above a critical value the output breaks into effectively independent patches (easy to spoof), and
  below it the whole system stays correlated. They argued their experiments sit in the hard phase. This
  is the current form of the debate: not "is RCS hard?" but "is *this* experiment in the hard regime?".

## Beyond sampling: boson sampling, "utility" and annealing

The same pattern, a claim followed by classical counter-work, has played out across platforms.

* **Gaussian boson sampling.** Zhong and colleagues ("Quantum computational advantage using
  photons", 2020) and Madsen and colleagues ("Quantum computational advantage with a programmable
  photonic processor", 2022) reported photonic experiments with dozens to over a hundred detected
  photons. Classical work exploiting photon loss and the structure of the output (for example
  Villalonga and colleagues, "Efficient approximation of experimental Gaussian boson sampling", 2021,
  and Oh, Liu, Alexeev, Fefferman and Jiang, "Classical algorithm for simulating experimental Gaussian
  boson sampling", 2024) argued that, at the measured loss levels, some benchmarks can be matched
  classically. The status of the largest experiments is **contested**.
* **"Utility" before fault tolerance.** Kim and colleagues ("Evidence for the utility of quantum
  computing before fault tolerance", 2023) measured expectation values of a 127-qubit kicked Ising
  circuit with zero-noise extrapolation, in regimes they argued were hard to simulate. Within weeks,
  several groups reproduced the results classically, for example with belief-propagation tensor
  networks (Tindall, Fishman, Stoudenmire and Sels, 2024) and with sparse Pauli dynamics (Begušić and
  Chan, "Fast and converged classical simulations of evidence for the utility of quantum computing
  before fault tolerance", 2024). The experiment was a useful benchmark of error mitigation; the
  beyond-classical claim did not survive.
* **Quantum annealing for dynamics.** King and colleagues ("Beyond-classical computation in quantum
  simulation", 2025) reported annealing-based simulations of spin-glass quench dynamics claimed to be
  beyond classical methods; tensor-network and neural-network groups posted classical simulations of
  some of the same tasks within weeks. At the time of writing this debate is **open**; check the latest
  replies before citing either side.

What would end the cycle? Either an **error-corrected** computation, whose cost advantage grows with
size instead of being eaten by noise, or a task whose output is **efficiently verifiable**. Factoring
is the classic verifiable task (checking a factor is easy) but needs a large fault-tolerant machine
(lesson 4). Yamakawa and Zhandry ("Verifiable quantum advantage without structure", 2022) **proved**
that verifiable advantage exists relative to a random oracle; Aaronson and Hung ("Certified randomness
from quantum supremacy", 2023) proposed using RCS to generate randomness that a classical verifier can
certify under complexity assumptions, and an experimental demonstration was reported in 2025; how
strong its guarantees are is still being analysed.

:::warning Common mistakes
1. **Comparing the quantum run with the classical estimate of an exact simulation.** The fair
   baseline matches the *experiment's* fidelity, which can be orders of magnitude cheaper.
2. **Treating XEB as fidelity.** $F_{\text{XEB}} \approx F$ only under assumptions (global
   depolarising noise, Porter-Thomas statistics, deep enough circuits). Spoofers exploit the gaps.
3. **Citing a hardness theorem for the wrong task.** Exact sampling hardness is proved; approximate
   sampling at experimental noise rests on conjectures.
4. **Forgetting that classical algorithms improve.** A claim is a statement about the best *known*
   method at a date. Always give the date and the algorithm.
5. **Equating "hard to simulate" with "useful".** RCS has no known application beyond benchmarking
   and, possibly, certified randomness. Utility claims need a useful output and a fair classical
   comparison on that output.
:::

## A referee's checklist and open problems

When a new claim appears, ask: (1) What is the exact task and error tolerance? (2) What fidelity was
measured, how, and on which circuits? (3) Which classical methods were tried: tensor networks with
slicing, Pauli-path truncation, belief propagation, neural quantum states, matrix product states,
and were they given the same tolerance? (4) Is the experiment in a regime where noise has made it
effectively local? (5) Is the output useful or verifiable? (6) Have independent groups had time to
respond?

| Open problem | Status | Lead |
|---|---|---|
| Hardness of approximate sampling at small constant noise | **conjectured** | Read Bouland, Fefferman, Nirkhe and Vazirani (2019) and Aharonov and colleagues (2023); identify which parameter regime neither covers |
| A better benchmark than XEB | **open** | Compare XEB, heavy-output generation (Aaronson and Chen, "Complexity-theoretic foundations of quantum supremacy experiments", 2017) and fidelity on the lesson's simulator with local, non-global noise |
| Location of the noise-induced phase transition for given architectures | partly **demonstrated**, theory **open** | Add per-gate depolarising noise to the $3\times4$ simulator (density matrix or trajectories) and measure correlations between the two halves as the noise grows |
| Verifiable advantage on near-term devices | **open** | Read Yamakawa and Zhandry (2022) and Aaronson and Hung (2023); list what a verifier must compute and what is assumed |
| A useful beyond-classical simulation (dynamics of a material) | **open**, contested claims | Pick one 2023-2025 claim, run a small instance with a matrix-product-state code (the ITensor or quimb libraries), and find where bond dimension blows up |

:::quiz Quick check
- q: 'A device samples from $\rho = F|\psi\rangle\langle\psi| + (1-F)I/N$ with Porter-Thomas $p$. What is its expected linear XEB?'
  options: ['About $F$', 'About $1$', 'About $F/2$', 'About $1 - F$']
  answer: A
  solution: |
    1. The device distribution is $q = Fp + (1-F)/N$.
    2. $N\sum_x q(x)p(x) - 1 = F(N\sum p^2) + (1-F) - 1 = F(N\sum p^2 - 1)$.
    3. Porter-Thomas gives $N\sum p^2 \approx 2$, so XEB $\approx F$: **A**.
    4. B is the ideal device; D confuses fidelity with error.
- q: 'Why can a classical algorithm imitate a $0.2\%$-fidelity experiment much more cheaply than an exact simulation?'
  options: ['It can sum only a small fraction of the simulation paths and still match the fidelity', 'Because noise makes the circuit Clifford', 'Because XEB cannot be computed', 'It cannot; the cost is the same']
  answer: A
  solution: |
    1. An exact simulation is a sum over many independent paths (or tensor-network slices).
    2. Keeping a fraction $f$ gives fidelity about $f$ at cost about $f$ times the full cost.
    3. To match $F = 0.002$, keep about $0.2\%$ of the work: **A**. B is false; noise does not make random gates Clifford.
- q: 'Which statements about the 2023 polynomial-time algorithm for noisy random circuit sampling are correct? Select all that apply.'
  type: multi
  options: ['It is a proved result for constant noise per gate and anticoncentrating circuits', 'It truncates high-weight Pauli paths, which noise damps', 'It shows that the 2019 experiment could be simulated in seconds', 'It implies that sampling advantage without error correction cannot grow forever with system size']
  answer: [A, B, D]
  solution: |
    1. A and B describe the theorem and its method.
    2. C is wrong: the running time is exponential in the inverse noise rate, and the result is asymptotic; it was not a practical simulation of that experiment.
    3. D is the main conceptual message: with constant noise, the problem eventually becomes classically easy, so error correction is needed for scalable advantage.
- q: 'Roughly how many samples are needed to measure an XEB of $10^{-3}$ at three standard deviations?'
  options: ['About $9\times10^{6}$', 'About $3\times10^{3}$', 'About $10^{3}$', 'About $10^{9}$']
  answer: A
  solution: |
    1. The standard error is about $1/\sqrt S$, since $Np(x)$ has variance about 1.
    2. We need $3/\sqrt S \le 10^{-3}$, so $S \ge (3\times10^{3})^2 = 9\times10^{6}$: **A**.
:::

## Exercises

:::exercise [easy] Linear XEB
Write `linear_xeb(samples, p)` that takes an integer array of sampled bit strings (as integers) and the
array of ideal probabilities `p` (length $N$), and returns $N\cdot\text{mean}(p[\text{samples}]) - 1$.

```python starter
import numpy as np

def linear_xeb(samples, p):
    pass
```

```python tests
import numpy as np
p = np.array([0.5, 0.25, 0.125, 0.125])
assert abs(linear_xeb(np.array([0, 0, 1, 2]), p) - (4 * np.mean([0.5, 0.5, 0.25, 0.125]) - 1)) < 1e-12
assert abs(linear_xeb(np.array([0, 1, 2, 3]), np.full(4, 0.25))) < 1e-12, "uniform p gives 0"
rng = np.random.default_rng(0)
q = rng.exponential(size=4096); q /= q.sum()
s = rng.choice(4096, 200000, p=q)
assert abs(linear_xeb(s, q) - 1) < 0.05, "ideal samples from Porter-Thomas score about 1"
```

:::solution
```python
import numpy as np

def linear_xeb(samples, p):
    return len(p) * np.mean(p[np.asarray(samples)]) - 1
```
Indexing `p` with the sample array picks the ideal probability of each sampled string. For
exponentially distributed $Np$, ideal samples have $\mathbb{E}[Np] = \mathbb{E}[(Np)^2]/\mathbb{E}[Np] = 2$,
so the score is about 1.
:::
:::

:::exercise [easy] How far from uniform?
Write `collision_ratio(p)` returning $N\sum_x p(x)^2$. It is 1 for the uniform distribution, $N$ for
a point mass, and about 2 for Porter-Thomas. Check all three.

```python starter
import numpy as np

def collision_ratio(p):
    pass
```

```python tests
import numpy as np
assert abs(collision_ratio(np.full(16, 1 / 16)) - 1) < 1e-12
d = np.zeros(32); d[5] = 1
assert abs(collision_ratio(d) - 32) < 1e-12
rng = np.random.default_rng(1)
q = rng.exponential(size=2 ** 14); q /= q.sum()
assert abs(collision_ratio(q) - 2) < 0.1
```

:::solution
```python
import numpy as np

def collision_ratio(p):
    p = np.asarray(p, dtype=float)
    return len(p) * np.sum(p ** 2)
```
$\sum p^2$ is the probability that two independent samples collide. A value near 2 is a quick check
that a circuit is deep enough to look random: shallow circuits on many qubits give much larger values
because their outputs are far from Porter-Thomas.
:::
:::

:::exercise [medium] XEB of a partially noisy device
Write `expected_xeb(p, F)` returning the exact expected XEB of a device whose output distribution is
$q = Fp + (1-F)/N$, and `samples_needed(F, sigmas)` returning the smallest integer $S$ with
$\text{sigmas}/\sqrt S \le F$.

```python starter
import numpy as np

def expected_xeb(p, F):
    pass

def samples_needed(F, sigmas):
    pass
```

```python tests
import numpy as np
p = np.array([0.4, 0.3, 0.2, 0.1])
assert abs(expected_xeb(p, 1.0) - (4 * np.sum(p ** 2) - 1)) < 1e-12
assert abs(expected_xeb(p, 0.0)) < 1e-12
assert abs(expected_xeb(p, 0.5) - 0.5 * (4 * np.sum(p ** 2) - 1)) < 1e-12
assert samples_needed(0.002, 5) == 6250000
assert samples_needed(0.5, 1) == 4
```

:::hint
$N\sum_x q(x)p(x) - 1$ with $q = Fp + (1-F)/N$; the uniform part contributes exactly $1-F$ before
the $-1$. For `samples_needed`, use `math.ceil` and beware floating-point rounding at exact squares.
:::

:::solution
```python
import math
import numpy as np

def expected_xeb(p, F):
    p = np.asarray(p, dtype=float)
    N = len(p)
    q = F * p + (1 - F) / N
    return N * np.sum(q * p) - 1

def samples_needed(F, sigmas):
    S = (sigmas / F) ** 2
    return math.ceil(S - 1e-9)
```
The result is $F(N\sum p^2 - 1)$, linear in $F$, which is why XEB is used to estimate fidelity. For
$F = 0.002$ and $5\sigma$ you need $6.25$ million samples; the experiments of 2019 to 2024 collected
millions of samples per circuit for exactly this reason.
:::
:::

:::exercise [medium] Paths to keep
A slicing simulation cuts $k$ two-qubit gates, each splitting into $r$ product terms, so there are
$r^k$ paths of equal cost. Write `paths_for_fidelity(k, r, F)` returning how many paths (rounded up)
must be summed to reach fidelity $F$, and `speedup(F)` returning how many times cheaper this is than
the exact simulation. For $k = 30$ CZ cuts ($r = 2$) and $F = 0.002$, how many paths is that?

```python starter
import math

def paths_for_fidelity(k, r, F):
    pass

def speedup(F):
    pass
```

```python tests
assert paths_for_fidelity(30, 2, 0.002) == 2147484
assert paths_for_fidelity(9, 2, 1.0) == 512
assert paths_for_fidelity(4, 4, 0.25) == 64
assert abs(speedup(0.002) - 500) < 1e-9
```

:::hint
Fidelity is about the fraction of paths kept. Here $2^{30}\times0.002 = 2147483.6$.
:::

:::solution
```python
import math

def paths_for_fidelity(k, r, F):
    return math.ceil(r ** k * F)

def speedup(F):
    return 1 / F
```
About two million of the billion paths suffice. The model is optimistic for the quantum side in one
way (real slicing has overheads) and pessimistic in another (tensor-network contraction finds far
cheaper decompositions than gate-by-gate cuts). The robust lesson is the factor $1/F$.
:::
:::

:::exercise [hard] Why the gate choice matters: operator Schmidt rank
A two-qubit gate $U$ can be written as $\sum_{i=1}^{r} A_i\otimes B_i$ with $r$ as small as possible;
$r$ is its **operator Schmidt rank**, and cutting the gate multiplies the number of paths by $r$.
Write `operator_schmidt_rank(U)` for a $4\times4$ matrix: reshape $U$ to indices
$(a, b, a', b')$ for $\langle ab|U|a'b'\rangle$, regroup as a $4\times4$ matrix with rows $(a, a')$ and
columns $(b, b')$, and count singular values above $10^{-10}$. Find the rank of CZ, CNOT, SWAP, iSWAP and
the identity.

```python starter
import numpy as np

def operator_schmidt_rank(U):
    pass
```

```python tests
import numpy as np
CZ = np.diag([1, 1, 1, -1]).astype(complex)
CNOT = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]], dtype=complex)
SWAP = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=complex)
ISWAP = np.array([[1, 0, 0, 0], [0, 0, 1j, 0], [0, 1j, 0, 0], [0, 0, 0, 1]])
assert operator_schmidt_rank(np.eye(4)) == 1
assert operator_schmidt_rank(CZ) == 2
assert operator_schmidt_rank(CNOT) == 2
assert operator_schmidt_rank(SWAP) == 4
assert operator_schmidt_rank(ISWAP) == 4
assert operator_schmidt_rank(np.kron([[0, 1], [1, 0]], np.diag([1, -1]))) == 1, "a product gate has rank 1"
```

:::hint
`U.reshape(2, 2, 2, 2)` gives indices `[a, b, a', b']`; `transpose(0, 2, 1, 3)` puts them in the
order `[a, a', b, b']`; reshape to `(4, 4)` and use `np.linalg.svd(..., compute_uv=False)`.
:::

:::solution
```python
import numpy as np

def operator_schmidt_rank(U):
    T = np.asarray(U).reshape(2, 2, 2, 2).transpose(0, 2, 1, 3).reshape(4, 4)
    s = np.linalg.svd(T, compute_uv=False)
    return int(np.sum(s > 1e-10))
```
CZ and CNOT have rank 2, so each cut doubles the paths, as in the lesson. SWAP-like gates such as
iSWAP have rank 4, so each cut quadruples them. The 2019 experiment used an iSWAP-like gate
partly for this reason: it makes slicing-based simulation more expensive per cut. (Tensor-network
methods can still exploit other structure, so rank is a guide, not a proof of hardness.)
:::
:::

:::exercise [hard] Heavy-output generation
Aaronson and Chen's **heavy output generation** (HOG) score is the fraction of samples whose ideal
probability exceeds the median of $p$. Write `hog(samples, p)`. Then show that for ideal samples from
a Porter-Thomas distribution the expected score is $(1+\ln 2)/2 \approx 0.847$: write
`hog_porter_thomas()` returning this exact value, derived in a comment.

```python starter
import numpy as np

def hog(samples, p):
    pass

def hog_porter_thomas():
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
N = 2 ** 14
q = rng.exponential(size=N); q /= q.sum()
ideal = rng.choice(N, 100000, p=q)
uniform = rng.integers(0, N, 100000)
assert abs(hog(ideal, q) - hog_porter_thomas()) < 0.01
assert abs(hog(uniform, q) - 0.5) < 0.01
assert abs(hog_porter_thomas() - 0.8465735902799727) < 1e-12
```

:::hint
With $u = Np$ exponentially distributed (density $e^{-u}$), the median is $u_m = \ln 2$. An ideal
sample lands on a string with value $u$ with density proportional to $u\,e^{-u}$ (heavier strings are
sampled more often). Integrate $\int_{\ln2}^{\infty} u\,e^{-u}\,du$.
:::

:::solution
```python
import math
import numpy as np

def hog(samples, p):
    med = np.median(p)
    return float(np.mean(np.asarray(p)[np.asarray(samples)] > med))

def hog_porter_thomas():
    # u = N p ~ Exp(1); median u_m = ln 2. Ideal samples weight strings by u, so
    # P(u > ln 2) = int_{ln2}^inf u e^{-u} du = [-(u + 1) e^{-u}]_{ln2}^inf = (1 + ln 2) / 2.
    return (1 + math.log(2)) / 2
```
A uniform sampler scores $1/2$ and an ideal one about $0.847$, so HOG, like XEB, is a linear-ish
measure of fidelity: a device with fidelity $F$ scores about $0.5 + 0.347F$. Aaronson and Chen used
it to state a complexity conjecture (XHOG) under which passing the test is classically hard; like the
XEB-based conjectures, it is unproved.
:::
:::

:::summary
- An advantage claim has five parts: task, quantum run, classical baseline at the same fidelity, complexity evidence, verification. Counter-claims usually attack the baseline or the benchmark.
- Exact sampling hardness is proved (assuming the polynomial hierarchy does not collapse); approximate sampling at real noise levels rests on conjectures.
- Linear XEB, $N\,\mathbb{E}_{x\sim q}[p(x)] - 1$, estimates fidelity $F$ under global-noise and Porter-Thomas assumptions; certifying $F$ needs about $(k/F)^2$ samples for $k\sigma$.
- Classical imitation cost scales roughly as $F$ times the exact cost (path dropping, slicing, tensor networks), which is why "10,000 years" fell to hours.
- Constant noise without error correction makes sampling eventually classically easy (proved, 2023); the current debate is whether specific experiments are in the hard, globally correlated regime.
- "Utility", boson-sampling and annealing claims followed the same claim-and-response pattern; verifiable or error-corrected advantage is the open goal.
:::
