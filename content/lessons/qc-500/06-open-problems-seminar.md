---
title: "Open problems seminar"
minutes: 180
objectives:
  - "Read theory and experimental quantum computing papers efficiently, and label every claim as proved, conditional, demonstrated, numerical, conjectured, open or refuted"
  - "Work through a recent theorem (classical shadows) and verify its key bound numerically"
  - "Use exhaustive computation as a research instrument, for example to find the smallest quantum code of a given distance"
  - "Map the module's open problems, with their status and a concrete first step for each"
  - "Turn an open problem into a project plan with a reproduction milestone, baselines and a write-up"
---

In 2013 Freedman and Hastings asked whether there are local Hamiltonians all of whose low-energy states
are hard to prepare: no constant-depth circuit gets close to the ground-state energy. This **NLTS
conjecture** ("no low-energy trivial states") was a necessary step towards the quantum PCP conjecture,
one of the central open questions of quantum complexity. It resisted attack for nine years. Then in
2022 Anshu, Breuckmann and Nirkhe ("NLTS Hamiltonians from good quantum codes", 2023) proved it, using
the asymptotically good quantum LDPC codes that had themselves been constructed only months earlier.
In the other direction, the exponential speedup of quantum recommendation systems was dequantised in
2018 (lesson 5), and several "beyond-classical" experiments were simulated classically within weeks
(lesson 2). This final lesson is a seminar: how to read the literature, how to label what you read,
one complete modern result checked by computer, computation as a discovery tool, a map of open problems
across the module, and a method for turning one of them into your own project.

## Reading quantum computing papers

Theory appears first on the **arXiv** (the quant-ph section) and at the conferences **QIP** (Quantum
Information Processing), **TQC** (Theory of Quantum Computation, Communication and Cryptography),
**QEC** (on error correction) and, for complexity, **STOC**, **FOCS** and **CCC**. Journals include
*Quantum*, *PRX Quantum*, *Physical Review Letters* and *Physical Review X*; major experiments usually
appear in *Nature* or *Science*, often with a long supplement where the real details live. S. Keshav's
three-pass method ("How to read a paper", 2007) adapts well:

1. **First pass (15 minutes).** Abstract, introduction, figures, the main theorem or the headline
   number. Write one sentence: *what was done, compared with what, under which assumptions?*
2. **Second pass (2 hours).** For theory: the proof overview and the key lemma. For experiments:
   the methods and supplement. Find the **one new idea** and the **one number** that everything rests
   on.
3. **Third pass (days).** Reproduce something: a lemma on a small case, a figure from the data, a
   simulation at small size.

For **experimental papers** ask, every time: Was any data **post-selected** (discarded when a check
failed)? What fraction? Are error bars statistical only, or do they include drift between runs? What
classical method was compared, at which size, and was it run or only estimated? Is there leakage or
other error outside the model? Which numbers were measured directly, and which were extrapolated from
smaller instances?

:::definition The status vocabulary
* **Proved:** a published theorem accepted by experts (state its assumptions: "for 2-designs",
  "relative to an oracle", "asymptotically").
* **Proved conditionally:** a theorem assuming an unproved hypothesis (the polynomial hierarchy does
  not collapse, a cryptographic assumption, the Unique Games Conjecture).
* **Demonstrated experimentally:** reported by an experiment, with the experiment's caveats; strongest
  when reproduced by independent groups or platforms.
* **Numerical evidence:** simulations at accessible sizes, extrapolated; never a proof.
* **Conjectured:** a precise statement believed by experts and stated as such.
* **Open:** a precise question with no consensus on the answer.
* **Refuted, dequantised or simulated classically:** a claim overturned by a proof, a counterexample, a
  classical algorithm or a classical simulation of the experiment.
:::

Two habits make your own writing trustworthy. Put the status in the sentence ("for 2-design
circuits, it is proved that...", "a 2024 experiment reported..."), and give the parameters. "A
polynomial speedup" without the exponent, or "below threshold" without the noise model and the range
of distances, hides exactly what a reader needs to judge it.

## Case study: classical shadows

How many measurements do you need to learn a quantum state? Full tomography of $n$ qubits needs
exponentially many. Aaronson ("Shadow tomography of quantum states", 2018) showed that predicting $M$
*given* observables needs only polylogarithmically many copies in $M$, but with a complicated
procedure. Huang, Kueng and Preskill ("Predicting many properties of a quantum system from very few
measurements", 2020) found a simple, practical version: **classical shadows**.

**The protocol.** Repeat $T$ times: pick an independent random Pauli basis ($X$, $Y$ or $Z$) for each
qubit, measure, and record the bases and outcomes. That is all the experiment does.

**The estimator.** For one snapshot, with basis $b_q$ and outcome $s_q = \pm1$ on qubit $q$, the
unbiased estimate of a Pauli string $P$ with support $S$ (weight $k = |S|$) is
$$
\hat o = \prod_{q\in S} 3\,s_q\,[\,b_q = P_q\,],
$$
that is, $3^k$ times the product of outcomes if every basis matches $P$ on its support, and $0$
otherwise.

:::theorem Classical shadows with random Pauli measurements (Huang, Kueng and Preskill, 2020)
For a Pauli string of weight $k$, $\mathbb{E}[\hat o] = \mathrm{tr}(P\rho)$ and
$\mathrm{Var}[\hat o] \le 3^k$. Consequently, with median-of-means estimation,
$$
T = O\!\left(\frac{3^k\log(M/\delta)}{\varepsilon^2}\right)
$$
snapshots predict all of $M$ weight-$\le k$ Pauli expectation values to additive error $\varepsilon$
with probability at least $1-\delta$. (For general $k$-local observables of operator norm at most 1 the
factor $3^k$ becomes at most $4^k$.)
:::

:::proof
**Unbiased.** The bases match $P$ on its support with probability $3^{-k}$. Given that they match, the
product $\prod_{q\in S}s_q$ is the outcome of measuring $P$ itself, whose mean is $\mathrm{tr}(P\rho)$.
So $\mathbb{E}[\hat o] = 3^k\cdot3^{-k}\cdot\mathrm{tr}(P\rho) = \mathrm{tr}(P\rho)$.

**Variance.** $\hat o^2$ equals $9^k$ when the bases match and $0$ otherwise, so
$\mathbb{E}[\hat o^2] = 9^k\cdot3^{-k} = 3^k$ and $\mathrm{Var}[\hat o] = 3^k - \mathrm{tr}(P\rho)^2 \le 3^k$.

**Many observables.** Split the $T$ snapshots into $K$ groups, average within each group, and take
the median of the $K$ averages. By Chebyshev's inequality each group average is within $\varepsilon$
with probability at least $3/4$ when the group has $4\cdot3^k/\varepsilon^2$ snapshots; the median fails
only if half the groups fail, which by a Chernoff bound has probability $e^{-\Omega(K)}$. A union bound
over $M$ observables gives $K = O(\log(M/\delta))$.
:::

The crucial feature is that **the measurement does not depend on the observables**: you can decide
later what to predict, and the cost grows only logarithmically with how many things you predict. Let us
check the theorem on the ground state of a 6-qubit transverse-field Ising chain, comparing errors with
the predicted standard error $\sqrt{3^k/T}$.

```python run
import numpy as np
from itertools import product
from functools import reduce

n = 6
P1 = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]), "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
pauli = lambda s: reduce(np.kron, [P1[c] for c in s])
H = -sum(pauli("I" * i + "ZZ" + "I" * (n - i - 2)) for i in range(n - 1)) \
    - sum(pauli("I" * i + "X" + "I" * (n - i - 1)) for i in range(n))
psi = np.linalg.eigh(H)[1][:, 0]               # ground state at h = 1

# measuring X, Y or Z = rotating by H, H S^dagger or I and then measuring Z
Hd = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
ROT = {"X": Hd, "Y": Hd @ np.diag([1, -1j]), "Z": np.eye(2)}
settings = ["".join(b) for b in product("XYZ", repeat=n)]
dist = np.array([np.abs(reduce(np.kron, [ROT[b] for b in s]) @ psi) ** 2 for s in settings])

def take_snapshots(T, rng):
    k = rng.integers(len(settings), size=T)
    outcomes = np.array([rng.choice(2 ** n, p=dist[i] / dist[i].sum()) for i in k])
    bases = np.array([list(settings[i]) for i in k])
    bits = (outcomes[:, None] >> (n - 1 - np.arange(n))) & 1
    return bases, bits

def shadow_estimate(bases, bits, P):
    S = [q for q, c in enumerate(P) if c != "I"]
    match = np.all(bases[:, S] == np.array([P[q] for q in S]), axis=1)
    vals = 3 ** len(S) * np.prod(1 - 2 * bits[:, S], axis=1) * match
    return vals.mean()

rng = np.random.default_rng(0)
bases, bits = take_snapshots(20000, rng)
print(f"{'observable':10s} {'k':>2s} {'exact':>7s} {'shadow':>7s} {'error':>6s} {'sqrt(3^k/T)':>12s}")
for P in ["XIIIII", "ZZIIII", "IIXXII", "ZIZIII", "XXXIII", "ZZZZII", "XXXXXX"]:
    k = sum(c != "I" for c in P)
    exact = float(np.real(psi @ pauli(P) @ psi))
    est = shadow_estimate(bases, bits, P)
    print(f"{P:10s} {k:2d} {exact:+7.3f} {est:+7.3f} {abs(est - exact):6.3f} {np.sqrt(3 ** k / len(bits)):12.3f}")
```

Errors are of the order of the predicted standard error, and that error grows as $3^{k/2}$: a weight-6
string costs $27$ times more snapshots than a weight-3 one for the same precision. Every estimate came
from the *same* 20,000 snapshots. (One or two errors near twice the standard error are expected among
seven draws.)

**What it opened.** Classical shadows became a standard tool for estimating energies, fidelities and
entanglement in experiments, a data format for classical machine learning of quantum phases (lesson 5),
and a theory topic in its own right. Variants exist for fermions (Zhao, Rubin and Miyake, "Fermionic
partial tomography via classical shadows", 2021) and for derandomised measurements. Open directions
include optimal shadows under noise, shadows for continuous-variable systems, and lower bounds that
match the upper bounds for particular observable families.

## Computation as a research instrument

Small exhaustive computations do three jobs: they check theorems on small cases, they find
counterexamples, and they discover objects (codes, circuits, Hamiltonians) that suggest general
patterns. Here are two examples from quantum error correction.

:::example The smallest code that corrects any single error
**Problem.** Lesson 7 of the previous module used the 7-qubit Steane code. Is there a smaller code
encoding one qubit with distance 3? Find a lower bound and check a candidate by computer.

**Plan.** (1) Use the **quantum Singleton bound** (Knill and Laflamme, 1997), $n - k \ge 2(d - 1)$:
with $k = 1$, $d = 3$ it gives $n \ge 5$. (2) Check the **five-qubit code** of Laflamme, Miquel, Paz and
Zurek ("Perfect quantum error correcting code", 1996), generated by the cyclic shifts of $XZZXI$, by
computing its distance exhaustively over all $4^5$ Pauli strings.

**Solution.** Represent a Pauli string by bit vectors $(x|z)$; two strings anticommute exactly when the
symplectic product $x\cdot z' + z\cdot x'$ is odd. The distance is the smallest weight of a string that
commutes with all generators but is not in the stabiliser group.

```python run
import numpy as np

def to_bits(s):
    return np.array([c in "XY" for c in s] + [c in "ZY" for c in s], dtype=np.int64)

def distance(gens):
    n = len(gens[0])
    G = np.array([to_bits(g) for g in gens])
    P = (np.arange(4 ** n)[:, None] >> np.arange(2 * n)) & 1            # all 4^n strings as (x|z)
    anti = (P[:, :n] @ G[:, n:].T + P[:, n:] @ G[:, :n].T) % 2
    commuting = P[anti.sum(axis=1) == 0]
    group = {tuple(np.zeros(2 * n, dtype=np.int64))}
    for g in G:                                                       # all products of generators
        group |= {tuple((np.array(v) + g) % 2) for v in group}
    weights = [int(((p[:n] | p[n:]) != 0).sum()) for p in commuting if tuple(p) not in group]
    return min(weights)

five = ["XZZXI", "IXZZX", "XIXZZ", "ZXIXZ"]
steane = ["IIIXXXX", "IXXIIXX", "XIXIXIX", "IIIZZZZ", "IZZIIZZ", "ZIZIZIZ"]
print("five-qubit code distance:", distance(five))
print("Steane code distance:    ", distance(steane))
print("bit-flip code distance:  ", distance(["ZZI", "IZZ"]), " (a single Z is a logical error)")
# quantum Hamming bound for a non-degenerate code correcting t = 1 error: 2^k (1 + 3n) <= 2^n
for n in (5, 7):
    print(f"n = {n}: 2 * (1 + 3n) = {2 * (1 + 3 * n)} vs 2^n = {2 ** n}")
```

**Check.** The five-qubit code has distance 3 and meets the Singleton bound, so 5 is optimal. It also
meets the quantum Hamming bound with equality ($2(1 + 15) = 32 = 2^5$): every syndrome is used by
exactly one single-qubit error, which is why it is called **perfect**. Exhaustive search over cyclic
codes (exercise 6) finds it again without being told.
:::

:::example Testing a conjecture numerically: overlap decay
**Problem.** Lesson 3 suggested that the overlap of the Hartree-Fock state with the Hubbard ground state
decays exponentially in system size. What would count as evidence, and what would not?

**Plan.** Separate what the computation can show from what it cannot.

**Solution.**

1. **Evidence:** a straight line of $\ln\gamma$ against $L$ over the accessible sizes ($L = 2$ to 8, or 10
   with more patience), stable under changes of $U$, boundary conditions and filling.
2. **Not evidence:** a fit through four points cannot distinguish $e^{-aL}$ from $e^{-aL^{0.9}}$ or a
   power law with a large exponent. Small sizes have strong finite-size effects (the $L = 2$ point is
   special).
3. **Better evidence:** an analytic argument (for weakly coupled fragments the overlap is a product, hence
   exponential) plus numerics with a method that reaches larger sizes, such as DMRG overlaps up to
   $L = 50$ or more.

**Check.** This is the standard of Lee and colleagues (2023): they combined a product-of-fragments
argument with numerics, and stated the result as evidence about a conjecture, not as a theorem.
:::

## A map of open problems

The table collects open problems from this module and the theory around it. Each lead is a first
computation or reading that a strong student could start this week.

| Area | Problem | Status | First step |
|---|---|---|---|
| Complexity | Is BQP strictly larger than BPP? | **open**; a proof would separate P from PSPACE. Separated relative to an oracle from the whole polynomial hierarchy (Raz and Tal, "Oracle separation of BQP and PH", 2019) | Read Raz and Tal's overview; reproduce the forrelation statistic for $n = 8$ by computer |
| Complexity | Aaronson-Ambainis conjecture: does every bounded low-degree polynomial have an influential variable? (Implies no exponential speedups for total-like problems without structure) | **conjectured** (2009) | Compute maximal influences of random bounded polynomials of degree 2 and 3 on 8 to 12 variables |
| Complexity | Quantum PCP conjecture | **open**; NLTS **proved** (2022) | Read Aharonov, Arad and Vidick, "The quantum PCP conjecture" (2013), then the NLTS overview |
| Error correction | Constant-overhead fault tolerance with fast gates and real-time decoding | constant overhead **proved** asymptotically; practical stack **open** | Lesson 1's leads: BP+OSD decoding of a bivariate bicycle code with Stim |
| Error correction | Decoders that are both near-optimal and real-time under correlated noise | **open** | Compare matching and a small neural decoder on a $d = 5$ Stim memory with correlated errors |
| Advantage | Hardness of noisy random circuit sampling at fixed noise and size; verifiable near-term advantage | **conjectured** / **open** | Lesson 2's leads: add local noise to the $3\times4$ simulator and track XEB against fidelity |
| Algorithms | Factoring with fewer resources: Regev's algorithm ("An efficient quantum factoring algorithm", 2023, $\tilde O(n^{3/2})$ gates per run but many runs), and its space-efficient variants (Ragavan and Vaikuntanathan, "Space-efficient and noise-robust quantum factoring", 2024) | **proved** asymptotic gate counts; concrete costs **open** | Estimate Regev's algorithm at $n = 2048$ with lesson 4's model and compare with Shor |
| Algorithms | Super-quadratic speedups for optimisation; for example decoded quantum interferometry (Jordan and colleagues, "Optimization by decoded quantum interferometry", 2024) | **claimed** for structured problems; classical competition under study | Implement the classical baselines the paper compares against for one small instance |
| Simulation | Exponential advantage for ground states of natural chemistry problems | **open**; evidence against generic advantage (2023) | Lesson 3's leads: overlap decay with matrix-product-state initial states |
| Simulation | Beyond-classical dynamics of a material | **conjectured**; contested experimental claims | Find where matrix-product-state bond dimension saturates for a $2\times L$ Hubbard quench |
| Learning | Natural classical-data tasks with provable quantum advantage | **open** | Lesson 5's leads: geometric difference against tuned classical kernels |
| Learning | Do trainable variational models always have classical surrogates? | **conjectured** (2023) | Build the classical surrogate of a shallow local-cost model explicitly |

## From open problem to project

A method that works for most students:

1. **Choose a question with a small, checkable core.** "Is the NLTS property robust to..." is too big;
   "for the $[[144, 12, 12]]$ code, what logical error rate does BP+OSD reach at $p = 10^{-3}$ under a
   given circuit noise model, and how does it compare with matching on a surface code of equal qubit
   count?" is a project.
2. **Reproduce first.** Pick one published number (a threshold, a $\Lambda$, a resource count, a
   kernel accuracy) and reproduce it. You learn the conventions, and you get a test for your code.
3. **Fix the baselines in advance.** Write down which classical method (or which code, decoder or
   algorithm) you will compare against, and with what tuning budget, *before* you see your results.
4. **Report status honestly.** Use the vocabulary above in your write-up. Numerical evidence at small
   sizes is valuable when it is labelled as such.
5. **Write the open problems section first.** It tells you what would count as progress, and it is
   what readers use to build on your work.

:::warning Common mistakes
1. **Citing a claim without its status.** "Quantum computers can simulate chemistry exponentially faster"
   is not a statement anyone has proved; say what is known and under which assumptions.
2. **Reading only the abstract of an experimental paper.** Post-selection rates, calibration drift and
   extrapolations are in the methods and supplement.
3. **Treating small-size numerics as asymptotics.** Four or five sizes rarely pin down an exponent.
4. **Moving the baseline.** Choosing the classical comparison after seeing your quantum result inflates
   any advantage; fix it in advance.
5. **Picking a problem with no small instance.** If you cannot check anything on a laptop in a day, you
   cannot debug it; find the smallest non-trivial case first.
6. **Ignoring the newest preprints.** In this field a result can be overturned within weeks; search
   for responses before you build on a claim.
:::

:::quiz Quick check
- q: 'A paper shows a quantum algorithm is faster than every classical algorithm relative to a specific oracle. Which label fits?'
  options: ['Proved, relative to an oracle', 'Proved unconditionally for real computers', 'Demonstrated experimentally', 'Refuted']
  answer: A
  solution: |
    1. An oracle separation is a theorem, but about a model where both sides query a black box.
    2. It does not imply a separation for explicit problems: **A**.
    3. B overstates it; C requires an experiment; D is unrelated.
- q: 'Classical shadows with random Pauli measurements estimate a weight-4 Pauli string. By what factor must the number of snapshots grow, relative to a weight-2 string, for the same precision?'
  options: ['9', '4', '2', '81']
  answer: A
  solution: |
    1. The variance bound is $3^k$, so the snapshots needed scale as $3^k/\varepsilon^2$.
    2. $3^4/3^2 = 9$: **A**. D squares it; B and C use the wrong base.
- q: 'Which statements about the five-qubit code are correct? Select all that apply.'
  type: multi
  options: ['It has distance 3', 'It meets the quantum Singleton bound $n - k \ge 2(d-1)$ with equality', 'It meets the quantum Hamming bound with equality', 'It is a CSS code with separate $X$-type and $Z$-type generators']
  answer: [A, B, C]
  solution: |
    1. A: the exhaustive search in the lesson returns 3.
    2. B: $5 - 1 = 4 = 2(3 - 1)$.
    3. C: $2(1 + 3\times5) = 32 = 2^5$.
    4. D is false: its generators mix $X$ and $Z$ (for example $XZZXI$); the smallest CSS code with $d = 3$ is the Steane code.
- q: 'Which of these would count as a good first milestone for a research project? Select all that apply.'
  type: multi
  options: ['Reproducing a published threshold or resource count with your own code', 'Fixing the classical baseline and its tuning budget before running the quantum method', 'Claiming an asymptotic speedup from simulations up to 10 qubits', 'Finding the smallest instance on which your question is non-trivial']
  answer: [A, B, D]
  solution: |
    1. A, B and D are the method of this lesson.
    2. C confuses numerical evidence at small sizes with a proof of asymptotic behaviour.
:::

## Exercises

:::exercise [easy] Label the claims
Give each statement a status from the vocabulary, with one sentence of justification.

1. Exact sampling from IQP circuits is classically hard unless the polynomial hierarchy collapses.
2. A 2024-2025 surface-code experiment reported $\Lambda \approx 2.1$ from distance 3 to 7.
3. Random-circuit sampling at constant noise per gate becomes classically easy as $n \to \infty$ (for anticoncentrating circuits).
4. Quantum recommendation systems give an exponential speedup over all classical algorithms with the same input access.
5. Every bounded low-degree polynomial on the Boolean cube has a variable of influence at least polynomial in its variance and degree.
6. Hartree-Fock overlap with the Hubbard ground state decays exponentially in system size.

:::solution
1. **Proved conditionally** (Bremner, Jozsa and Shepherd, 2011): assumes the polynomial hierarchy does not collapse.
2. **Demonstrated experimentally**, single group, memory only, over a small range of distances.
3. **Proved** (Aharonov, Gao, Landau, Liu and Vazirani, 2023), asymptotically and under stated assumptions.
4. **Refuted / dequantised** (Tang, 2019): a classical algorithm with the same sampling access is only polynomially slower.
5. **Conjectured**: the Aaronson-Ambainis conjecture.
6. **Numerical evidence** at small sizes, supported by a product-of-fragments argument; not proved for the Hubbard model.
:::
:::

:::exercise [easy] One shadow snapshot
Write `snapshot_estimate(bases, bits, P)` for **one** snapshot: `bases` is a string such as `"XZY"`,
`bits` a list of 0/1 outcomes, `P` a Pauli string. Return $3^k\prod_{q\in S}(1 - 2\,\text{bits}_q)$ if
`bases[q] == P[q]` for every non-identity position $q$ of $P$, and $0$ otherwise.

```python starter
def snapshot_estimate(bases, bits, P):
    pass
```

```python tests
assert snapshot_estimate("XZY", [0, 1, 0], "XII") == 3
assert snapshot_estimate("XZY", [0, 1, 0], "XZI") == -9
assert snapshot_estimate("XZY", [0, 1, 0], "ZII") == 0, "basis mismatch gives 0"
assert snapshot_estimate("XZY", [1, 1, 1], "XZY") == -27
assert snapshot_estimate("XZY", [1, 1, 1], "III") == 1, "the identity is always 1"
```

:::solution
```python
def snapshot_estimate(bases, bits, P):
    value = 1
    for q, c in enumerate(P):
        if c == "I":
            continue
        if bases[q] != c:
            return 0
        value *= 3 * (1 - 2 * bits[q])
    return value
```
The factor 3 per qubit undoes the probability $1/3$ that a random basis matches. Most snapshots return
0 for a high-weight string, and the few that match return a huge $\pm3^k$: this is where the $3^k$
variance comes from.
:::
:::

:::exercise [medium] Quantum bounds
Write `singleton_ok(n, k, d)` returning whether $n - k \ge 2(d-1)$, and `hamming_ok(n, k, d)` returning
whether $2^k\sum_{j=0}^{t}\binom{n}{j}3^j \le 2^n$ with $t = \lfloor(d-1)/2\rfloor$ (the bound for
non-degenerate codes). Then write `smallest_n(k, d)` returning the smallest $n \ge k$ satisfying both.

```python starter
import math

def singleton_ok(n, k, d):
    pass

def hamming_ok(n, k, d):
    pass

def smallest_n(k, d):
    pass
```

```python tests
assert singleton_ok(5, 1, 3) and hamming_ok(5, 1, 3)
assert not singleton_ok(4, 1, 3)
assert hamming_ok(7, 1, 3) and singleton_ok(7, 1, 3)
assert smallest_n(1, 3) == 5
assert smallest_n(1, 5) == 10, "the bounds allow n = 10 for d = 5"
assert smallest_n(2, 3) == 7
```

:::hint
$t = (d-1)//2$; `math.comb(n, j)` gives binomial coefficients. Loop $n = k, k+1, \dots$ until both
bounds hold.
:::

:::solution
```python
import math

def singleton_ok(n, k, d):
    return n - k >= 2 * (d - 1)

def hamming_ok(n, k, d):
    t = (d - 1) // 2
    return 2 ** k * sum(math.comb(n, j) * 3 ** j for j in range(t + 1)) <= 2 ** n

def smallest_n(k, d):
    n = k
    while not (singleton_ok(n, k, d) and hamming_ok(n, k, d)):
        n += 1
    return n
```
Bounds give necessary conditions only: an $n$ passing both still needs a construction. For $k = 1$,
$d = 3$ the bounds and the five-qubit code agree. For $k = 1$, $d = 5$ the bounds allow $n = 10$, but
the smallest code known is $[[11, 1, 5]]$, and sharper linear-programming bounds rule out $n = 10$: simple
bounds are a starting point, not the end of the story.
The Hamming bound strictly applies to non-degenerate codes; degenerate codes can in principle beat it,
which is one of the genuinely quantum features of error correction.
:::
:::

:::exercise [medium] Median of means
Write `median_of_means(values, K)` that splits `values` into `K` nearly equal consecutive groups
(`np.array_split`), averages each, and returns the median of the averages. The tests show that it
resists rare huge outliers that ruin the plain mean.

```python starter
import numpy as np

def median_of_means(values, K):
    pass
```

```python tests
import numpy as np
assert median_of_means([1, 2, 3, 4, 5, 6], 3) == 3.5
rng = np.random.default_rng(0)
v = rng.normal(0.3, 1.0, 9000)
v[:3] = 1e6                                            # three corrupted snapshots
assert abs(np.mean(v) - 0.3) > 100, "the plain mean is destroyed"
assert abs(median_of_means(v, 9) - 0.3) < 0.1, "median of means survives"
```

:::solution
```python
import numpy as np

def median_of_means(values, K):
    groups = np.array_split(np.asarray(values, float), K)
    return float(np.median([g.mean() for g in groups]))
```
With $K$ groups, a few extreme values can spoil at most a few group averages, and the median ignores
them. In the shadows theorem the same construction turns a bound on the variance (Chebyshev, weak) into
an exponentially small failure probability (Chernoff on the groups), which is where the $\log(M/\delta)$
comes from.
:::
:::

:::exercise [hard] The distance of a stabiliser code
Write `code_distance(gens)` returning the distance of the stabiliser code generated by the Pauli strings
`gens` (all of length $n \le 7$, commuting and independent): the minimum weight of a Pauli string that
commutes with every generator but is not, up to phase, a product of generators.

```python starter
import numpy as np

def code_distance(gens):
    pass
```

```python tests
assert code_distance(["XZZXI", "IXZZX", "XIXZZ", "ZXIXZ"]) == 3
assert code_distance(["ZZI", "IZZ"]) == 1
assert code_distance(["IIIXXXX", "IXXIIXX", "XIXIXIX", "IIIZZZZ", "IZZIIZZ", "ZIZIZIZ"]) == 3
assert code_distance(["XXXX", "ZZZZ"]) == 2, "the [[4,2,2]] code detects but cannot correct"
```

:::hint
Use the $(x|z)$ bit representation and the symplectic product from the lesson's example. Enumerate the
$4^n$ strings as integers, build the set of all $2^{n-k}$ products of generators (sums modulo 2), and
take the minimum weight over commuting strings outside that set.
:::

:::solution
```python
import numpy as np

def code_distance(gens):
    n = len(gens[0])
    bits = lambda s: np.array([c in "XY" for c in s] + [c in "ZY" for c in s], dtype=np.int64)
    G = np.array([bits(g) for g in gens])
    P = (np.arange(4 ** n)[:, None] >> np.arange(2 * n)) & 1
    anti = (P[:, :n] @ G[:, n:].T + P[:, n:] @ G[:, :n].T) % 2
    commuting = P[anti.sum(axis=1) == 0]
    group = {tuple(np.zeros(2 * n, dtype=np.int64))}
    for g in G:
        group |= {tuple((np.array(v) + g) % 2) for v in group}
    return min(int(((p[:n] | p[n:]) != 0).sum()) for p in commuting if tuple(p) not in group)
```
Phases do not matter for distance, so the binary $(x|z)$ form, which forgets them, is exactly right.
The cost is $4^n$, fine for $n \le 10$ or so; for larger codes the distance problem is hard in general
(it is NP-hard for classical linear codes), and researchers use randomised searches or integer
programming to bound it.
:::
:::

:::exercise [hard] Discovering the five-qubit code
Search all **cyclic** stabiliser codes on $n$ qubits with $k = 1$: for each Pauli string $s$ of length
$n$, take the $n-1$ generators $s$ and its cyclic shifts by $1, \dots, n-2$ positions to the right,
keep them only if they pairwise commute and are independent (rank $n-1$ over GF(2) in the $(x|z)$
form), and compute the distance. Write `best_cyclic(n)` returning the largest distance found. Confirm
that $n = 4$ gives at most 2 and $n = 5$ gives 3.

```python starter
import numpy as np
from itertools import product

def best_cyclic(n):
    pass
```

```python tests
assert best_cyclic(4) == 2
assert best_cyclic(5) == 3
```

:::hint
You need three helpers: the $(x|z)$ bits of a string, a GF(2) rank by Gaussian elimination, and the
distance function of the previous exercise. A right cyclic shift by $k$ is `s[-k:] + s[:-k]`. Skip seeds
whose generators anticommute before computing anything expensive.
:::

:::solution
```python
import numpy as np
from itertools import product

def to_bits(s):
    return np.array([c in "XY" for c in s] + [c in "ZY" for c in s], dtype=np.int64)

def gf2_rank(M):
    M = M.copy() % 2
    r = 0
    for c in range(M.shape[1]):
        piv = [i for i in range(r, M.shape[0]) if M[i, c]]
        if not piv:
            continue
        M[[r, piv[0]]] = M[[piv[0], r]]
        for i in range(M.shape[0]):
            if i != r and M[i, c]:
                M[i] ^= M[r]
        r += 1
    return r

def code_distance(gens):
    n = len(gens[0])
    G = np.array([to_bits(g) for g in gens])
    P = (np.arange(4 ** n)[:, None] >> np.arange(2 * n)) & 1
    anti = (P[:, :n] @ G[:, n:].T + P[:, n:] @ G[:, :n].T) % 2
    commuting = P[anti.sum(axis=1) == 0]
    group = {tuple(np.zeros(2 * n, dtype=np.int64))}
    for g in G:
        group |= {tuple((np.array(v) + g) % 2) for v in group}
    return min(int(((p[:n] | p[n:]) != 0).sum()) for p in commuting if tuple(p) not in group)

def best_cyclic(n):
    best = 0
    for seed in product("IXYZ", repeat=n):
        s = "".join(seed)
        gens = [s[-k:] + s[:-k] if k else s for k in range(n - 1)]
        G = np.array([to_bits(g) for g in gens])
        if ((G[:, :n] @ G[:, n:].T + G[:, n:] @ G[:, :n].T) % 2).any():
            continue
        if gf2_rank(G) != n - 1:
            continue
        best = max(best, code_distance(gens))
    return best
```
For $n = 5$ the search finds distance 3 (the first hit is a relabelled five-qubit code, equivalent to
$XZZXI$ up to local Clifford changes), and for $n = 4$ nothing beats 2, as the Singleton bound demands.
This is the pattern of many discoveries in coding theory: restrict to a symmetric family small enough to
search, then look for structure in what the search finds. The same approach, with heuristics instead of
brute force, found the bivariate bicycle codes of lesson 1.
:::
:::

:::summary
- Read papers in three passes; for experiments, check post-selection, error bars, extrapolations and the classical comparison in the supplement.
- Label every claim: proved (with assumptions), proved conditionally, demonstrated experimentally, numerical evidence, conjectured, open, or refuted, dequantised or simulated classically.
- Classical shadows (2020): random Pauli snapshots give unbiased estimates with variance at most $3^k$ for weight-$k$ Paulis, and $O(3^k\log M/\varepsilon^2)$ snapshots predict $M$ observables; checked here on a 6-qubit Ising ground state.
- Exhaustive computation checks bounds and discovers objects: the five-qubit code meets the quantum Singleton and Hamming bounds and is found by a cyclic search.
- Open problems span complexity (BQP vs BPP, Aaronson-Ambainis, quantum PCP), fault tolerance (qLDPC stacks, real-time decoding), advantage (noisy sampling, verifiability), simulation (chemistry overlaps, dynamics) and learning (natural tasks, classical surrogates).
- Turn a problem into a project: smallest checkable core, reproduce first, fix baselines in advance, label status honestly, write the open-problems section first.
:::
