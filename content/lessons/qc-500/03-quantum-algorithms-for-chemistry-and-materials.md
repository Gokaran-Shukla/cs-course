---
title: "Quantum algorithms for chemistry and materials"
minutes: 150
objectives:
  - "Write electronic-structure and lattice Hamiltonians in second quantisation and map them to qubits with the Jordan-Wigner transformation"
  - "Explain why ground-state energy estimation by phase estimation depends on the overlap of the initial state, and measure that overlap for Hubbard chains"
  - "Compare Trotter, qubitization and factorised-Hamiltonian algorithms by what their costs depend on"
  - "Assess where quantum advantage in chemistry and materials is plausible (dynamics, strongly correlated ground states) and where it is doubtful"
  - "Start a research question in quantum simulation of materials with a concrete first computation"
---

The nitrogenase enzyme makes ammonia from air at room temperature; industry needs hundreds of degrees
and high pressure, and the Haber-Bosch process uses around one percent of the world's energy. At the
heart of the enzyme sits FeMoco, a cluster of seven iron atoms, one molybdenum and nine sulphurs,
whose electrons are so strongly correlated that no classical method can compute its energies with
confidence. In 2017 Reiher, Wiebe, Svore, Wecker and Troyer ("Elucidating reaction mechanisms on
quantum computers") made FeMoco the poster child of quantum chemistry on quantum computers. Since then
the estimated cost has fallen by orders of magnitude, while classical chemists have pushed back that
the hardest part, preparing a good starting state, may not be easier for a quantum computer. This
lesson explains both sides, and you will measure the key quantity, the overlap of a simple
starting state with the true ground state, for Hubbard chains of growing length.

## The Hamiltonians

In a basis of $M$ **spin orbitals** (single-electron states $\phi_p$), the electronic Hamiltonian
in **second quantisation** is
$$
H = \sum_{pq} h_{pq}\, a_p^\dagger a_q + \frac12\sum_{pqrs} h_{pqrs}\, a_p^\dagger a_q^\dagger a_r a_s ,
$$
where $a_p^\dagger$ creates an electron in orbital $p$, $a_p$ removes one, and the numbers $h_{pq}$
(kinetic energy and attraction to nuclei) and $h_{pqrs}$ (electron-electron repulsion) are integrals
that a classical code such as PySCF computes. The operators obey the **canonical anticommutation
relations** $\{a_p, a_q^\dagger\} = \delta_{pq}$, $\{a_p, a_q\} = 0$: swapping two fermions flips a
sign. There are $O(M^4)$ two-electron terms, which is the root of most costs below.

For materials, physicists often replace the full Hamiltonian by a **model**. The **Fermi-Hubbard
model** keeps one orbital per site, hopping $t$ between neighbours and an on-site repulsion $U$:
$$
H = -t\sum_{\langle ij\rangle,\sigma}\big(c_{i\sigma}^\dagger c_{j\sigma} + c_{j\sigma}^\dagger c_{i\sigma}\big) + U\sum_i n_{i\uparrow}n_{i\downarrow}.
$$
It is the simplest model of a correlated metal or Mott insulator, and in two dimensions near half
filling its phase diagram (stripes, $d$-wave superconductivity or neither) is still debated after
decades of work; LeBlanc and colleagues ("Solutions of the two-dimensional Hubbard model: benchmarks
and results from a wide range of numerical algorithms", 2015) compared many classical methods on it.

Classical methods are good, and any quantum claim must beat the best one for the problem at hand:
**density functional theory** (fast, approximate, uncontrolled for strong correlation), **coupled
cluster** such as CCSD(T) (the "gold standard" for weakly correlated molecules), the **density matrix
renormalisation group** (DMRG, excellent in one dimension and for active spaces of up to roughly a
hundred orbitals), **quantum Monte Carlo** (exact for some models, limited by the sign problem in
others) and **dynamical mean-field theory**. The target accuracy in chemistry is usually **chemical
accuracy**, 1 kcal/mol $\approx 1.6$ millihartree.

## Fermions on qubits

Qubit operators on different qubits commute; fermion operators anticommute. The **Jordan-Wigner
transformation** fixes this by attaching a string of $Z$s. With modes ordered $0, \dots, M-1$, and
$|1\rangle$ meaning "occupied",
$$
a_m = Z_0 Z_1\cdots Z_{m-1}\;\sigma^-_m, \qquad \sigma^- = |0\rangle\langle1| .
$$
The $Z$ string counts (modulo 2) the electrons in earlier modes and supplies exactly the sign that
anticommutation needs. A hopping term between modes $p < q$ becomes
$\tfrac12(X_pX_q + Y_pY_q)Z_{p+1}\cdots Z_{q-1}$ and a density $n_p = (1 - Z_p)/2$. Neighbouring modes
need no string, but in two dimensions a snake ordering makes some neighbours far apart, so strings of
length $O(\sqrt N)$ appear. The **Bravyi-Kitaev** encoding (Bravyi and Kitaev, "Fermionic quantum
computation", 2002) reduces string weight to $O(\log M)$, and local encodings with extra qubits make it
constant; which is best depends on the algorithm.

The code below builds the two-site Hubbard model both ways, with Jordan-Wigner qubit matrices and
directly in an occupation-number basis, and checks they agree. We order modes as all spin-up sites,
then all spin-down sites, and use the course convention that mode (qubit) 0 is the leftmost bit.

```python run
import numpy as np
from functools import reduce
from itertools import combinations

I2, Z = np.eye(2), np.diag([1.0, -1.0])
lower = np.array([[0.0, 1.0], [0.0, 0.0]])                # |0><1| removes an electron

def jw_annihilation(m, M):
    """Jordan-Wigner a_m on M modes: Z on modes 0..m-1, |0><1| on mode m, identity after."""
    return reduce(np.kron, [Z] * m + [lower] + [I2] * (M - m - 1))

L, U, t = 2, 4.0, 1.0
M = 2 * L                                                 # modes 0,1: up on sites 0,1; modes 2,3: down
a = [jw_annihilation(m, M) for m in range(M)]
n = [am.T @ am for am in a]
H = sum(U * n[j] @ n[j + L] for j in range(L))
for spin in (0, L):
    for j in range(L - 1):
        p, q = spin + j, spin + j + 1
        H = H - t * (a[p].T @ a[q] + a[q].T @ a[p])

print("{a_0, a_1^dag} = 0:", np.allclose(a[0] @ a[1].T + a[1].T @ a[0], 0))
print("{a_2, a_2^dag} = 1:", np.allclose(a[2] @ a[2].T + a[2].T @ a[2], np.eye(2 ** M)))
print("lowest eigenvalue over ALL particle numbers:", round(np.linalg.eigvalsh(H)[0], 6))

# restrict to one up and one down electron (half filling, S_z = 0)
sector = [sum(1 << (M - 1 - m) for m in up + dn)
          for up in combinations(range(L), 1) for dn in combinations(range(L, M), 1)]
E = np.linalg.eigvalsh(H[np.ix_(sector, sector)])
print("basis states in the sector:", [format(s, "04b") for s in sector])
print("ground energy at half filling:", round(E[0], 6), "  exact U/2 - sqrt(U^2/4 + 4t^2) =", round(U / 2 - np.sqrt(U ** 2 / 4 + 4 * t ** 2), 6))
```

The first eigenvalue, $-1$, belongs to a state with one electron, not two: the qubit Hamiltonian acts
on all particle numbers at once, and you must fix the sector (by the initial state, or by penalty
terms) to get the answer you want. This is a frequent source of wrong numbers.

## Ground states by phase estimation, and the overlap problem

The fault-tolerant route to a ground-state energy is **quantum phase estimation** (lesson 2 of the
previous module): prepare a state $|\Phi\rangle$, apply controlled powers of $U = e^{-iH\tau}$, and read
out a phase. If $|\Phi\rangle = \sum_k c_k|E_k\rangle$, each run returns (approximately) $E_k$ with
probability $|c_k|^2$. So the cost to obtain $E_0$ to precision $\varepsilon$ is about
$$
\underbrace{\frac{1}{|c_0|^2}}_{\text{repetitions}}\;\times\;\underbrace{O\!\Big(\frac{1}{\varepsilon}\Big)}_{\text{evolution time per run}} .
$$
The second factor is the **Heisenberg limit**, and it is the great strength of the method: VQE-style
averaging needs $O(1/\varepsilon^2)$ samples. The first factor is the catch. If the overlap
$\gamma = |c_0|^2$ of every efficiently preparable state with the true ground state shrank
exponentially with system size, phase estimation would be exponentially slow, and there would be no
exponential advantage.

Lee and colleagues ("Evaluating the evidence for exponential quantum advantage in ground-state quantum
chemistry", 2023) examined this carefully. For a product of $N$ roughly independent fragments, each
with overlap $\gamma_1 < 1$, the overlap is $\gamma_1^N$, exponentially small: the **orthogonality
catastrophe**. They found that in many chemically relevant systems, either simple states (Hartree-Fock
or better) have decent overlap, in which case classical heuristics also tend to work, or they do not,
and then good state preparation is itself hard. Their conclusion, a careful **evidence-based
assessment rather than a theorem**, is that exponential speedups for generic ground-state chemistry are
not established, while polynomial speedups and large constant-factor gains remain plausible. Let us
measure the effect on Hubbard chains with $U = 4t$, using the $U = 0$ ground state (a single Slater
determinant, here equal to restricted Hartree-Fock) as the starting state.

```python run
import numpy as np
from itertools import combinations
import scipy.sparse as sp
from scipy.sparse.linalg import eigsh

def hubbard_sector(L, U, t=1.0):
    """Open Hubbard chain at half filling with S_z = 0, as a sparse matrix.
    Modes 0..L-1 are spin up, L..2L-1 spin down; mode m is bit (2L-1-m) of the basis integer."""
    M = 2 * L
    occ = lambda s, m: (s >> (M - 1 - m)) & 1
    states = [sum(1 << (M - 1 - m) for m in up + dn)
              for up in combinations(range(L), L // 2) for dn in combinations(range(L, M), L // 2)]
    index = {s: i for i, s in enumerate(states)}
    rows, cols, vals = [], [], []
    for i, s in enumerate(states):
        rows.append(i); cols.append(i); vals.append(U * sum(occ(s, j) & occ(s, j + L) for j in range(L)))
        for spin in (0, L):
            for j in range(L - 1):
                for src, dst in ((spin + j, spin + j + 1), (spin + j + 1, spin + j)):
                    if occ(s, src) and not occ(s, dst):     # adjacent modes: Jordan-Wigner sign is +1
                        s2 = s ^ (1 << (M - 1 - src)) ^ (1 << (M - 1 - dst))
                        rows.append(index[s2]); cols.append(i); vals.append(-t)
    return sp.csr_matrix((vals, (rows, cols)), shape=(len(states), len(states)))

print(" L    dim      E0        E0/L    overlap |<HF|ground>|^2")
for L in (2, 4, 6, 8):
    H0, H = hubbard_sector(L, 0.0), hubbard_sector(L, 4.0)
    if H.shape[0] < 500:
        _, v0 = np.linalg.eigh(H0.toarray()); e, v = np.linalg.eigh(H.toarray())
    else:
        _, v0 = eigsh(H0, k=1, which="SA"); e, v = eigsh(H, k=1, which="SA")
    print(f"{L:2d}  {H.shape[0]:5d}  {e[0]:9.5f}  {e[0] / L:7.4f}   {abs(v0[:, 0] @ v[:, 0]) ** 2:.4f}")
```

The overlap falls steadily, about $0.85, 0.72, 0.59, 0.49$: roughly a constant factor per two sites,
the signature of exponential decay. For 100 sites this extrapolates to something like $10^{-4}$ to
$10^{-5}$ (exercise 4). That is still usable, since $10^{5}$ repetitions is not absurd, but it shows
why serious proposals invest in better initial states (multi-determinant, matrix product states loaded
onto the quantum computer, adiabatic preparation).

:::example How many phase-estimation runs?
**Problem.** Phase estimation from a state with ground-state overlap $\gamma = 0.49$ (the $L = 8$
chain) returns $E_0$ with probability $\gamma$ per run (assume perfect resolution). How many runs are
needed to see $E_0$ at least once with probability $99\%$? What if $\gamma = 10^{-4}$?

**Plan.** The probability of missing $E_0$ in $R$ independent runs is $(1-\gamma)^R$. Solve
$(1-\gamma)^R \le 0.01$.

**Solution.**

1. $R \ge \ln 0.01/\ln(1-\gamma)$.
2. $\gamma = 0.49$: $R \ge -4.605/-0.673 = 6.8$, so $R = 7$.
3. $\gamma = 10^{-4}$: $\ln(1 - 10^{-4}) \approx -10^{-4}$, so $R \approx 46{,}050$.

```python run
import math
for gamma in (0.85, 0.49, 1e-2, 1e-4, 1e-8):
    R = math.ceil(math.log(0.01) / math.log1p(-gamma))
    print(f"overlap {gamma:8.2g}: {R:>12,d} runs for 99% success")
```

**Check.** For small $\gamma$, $R \approx 4.6/\gamma$: the cost is inversely proportional to the
overlap. You also need to *recognise* $E_0$ among the outcomes; since outcomes are energies, the lowest
peak that appears repeatedly is the estimate. Amplitude amplification can reduce $1/\gamma$ to
$1/\sqrt\gamma$ at the cost of coherent repetitions.
:::

Here is that recognition step in miniature: a 10-bit textbook phase estimation of
$e^{-iH\tau}$ for the $L = 6$ chain, starting from the Hartree-Fock state. We compute the exact
outcome distribution (each eigenvalue contributes the **Fejér kernel**, a sharp peak with slowly
decaying tails) and sample 100 runs.

```python run
import numpy as np
from itertools import combinations

def hubbard_dense(L, U, t=1.0):
    M = 2 * L
    occ = lambda s, m: (s >> (M - 1 - m)) & 1
    states = [sum(1 << (M - 1 - m) for m in up + dn)
              for up in combinations(range(L), L // 2) for dn in combinations(range(L, M), L // 2)]
    index = {s: i for i, s in enumerate(states)}
    H = np.zeros((len(states), len(states)))
    for i, s in enumerate(states):
        H[i, i] = U * sum(occ(s, j) & occ(s, j + L) for j in range(L))
        for spin in (0, L):
            for j in range(L - 1):
                for src, dst in ((spin + j, spin + j + 1), (spin + j + 1, spin + j)):
                    if occ(s, src) and not occ(s, dst):
                        H[index[s ^ (1 << (M - 1 - src)) ^ (1 << (M - 1 - dst))], i] -= t
    return H

L, U, m = 6, 4.0, 10
E, V = np.linalg.eigh(hubbard_dense(L, U))
hf = np.linalg.eigh(hubbard_dense(L, 0.0))[1][:, 0]
w = np.abs(V.T @ hf) ** 2
lam = 2 * (L - 1) + L * U              # sum of |Pauli coefficients| after Jordan-Wigner: |E| <= lam
theta = (E + lam) / (2 * lam)          # map [-lam, lam] onto phases in [0, 1)
j = np.arange(2 ** m)

def fejer(delta):
    """Probability that m-bit phase estimation reports a phase delta away from the true one."""
    s = np.sin(np.pi * delta)
    out = np.ones_like(delta)
    ok = np.abs(s) > 1e-12
    out[ok] = (np.sin(np.pi * 2 ** m * delta[ok]) / (2 ** m * s[ok])) ** 2
    return out

P = sum(w[k] * fejer(theta[k] - j / 2 ** m) for k in range(len(E)) if w[k] > 1e-12)
energies = -lam + 2 * lam * j / 2 ** m
print(f"overlap with ground state {w[0]:.3f};  energy resolution (one bin) {2 * lam / 2 ** m:.4f}")
runs = energies[np.random.default_rng(0).choice(2 ** m, 100, p=P / P.sum())]
vals, counts = np.unique(np.round(runs, 3), return_counts=True)
top = np.argsort(-counts)[:4]
print("most frequent outcomes (energy, count):", [(float(vals[i]), int(counts[i])) for i in top])
print(f"lowest single outcome {runs.min():.3f}   exact E0 {E[0]:.4f}")
```

The two most frequent low outcomes bracket $E_0 = -3.0926$ to within one bin. The single lowest
outcome is *below* $E_0$: a stray sample from the Fejér tails. Taking the minimum is therefore not a
safe estimator; practical schemes use more ancilla bits, tapered windows, or the robust
single-ancilla methods designed for early fault-tolerant machines (Lin and Tong, "Heisenberg-limited
ground-state energy estimation for early fault-tolerant quantum computers", 2022, which needs only
$\gamma$ bounded below and one ancilla).

## The algorithms and what they cost

All fault-tolerant chemistry algorithms implement $e^{-iH\tau}$ (or a function of $H$) for phase
estimation. Their costs differ in what they depend on.

| Method | Cost of one evolution of time $T$ | Depends on |
|---|---|---|
| Trotter-Suzuki (previous module, lesson 4) | $O(T^{1+1/2k}\dots)$ gates for order $2k$ | commutators of terms; Childs, Su, Tran, Wiebe and Zhu, "Theory of Trotter error with commutator scaling" (2021), proved bounds that are much tighter than norm bounds |
| Qubitization (Low and Chuang, "Hamiltonian simulation by qubitization", 2019) | $O(\lambda T)$ queries to a block encoding | the 1-norm $\lambda$ of the coefficients, and the cost of PREPARE and SELECT circuits |
| Qubitization with factorised Hamiltonians | as above with smaller $\lambda$ and cheaper circuits | low-rank structure of $h_{pqrs}$: double factorisation (von Burg and colleagues, "Quantum computing enhanced computational catalysis", 2021) or tensor hypercontraction (Lee and colleagues, "Even more efficient quantum computations of chemistry through tensor hypercontraction", 2021) |

Qubitization makes phase estimation especially clean: the walk operator has eigenphases
$\pm\arccos(E_k/\lambda)$ (you will verify this in lesson 4), so the number of steps needed for
precision $\varepsilon$ is about $\pi\lambda/(2\varepsilon)$. Reducing $\lambda$ is therefore the main
lever, and the history of FeMoco estimates is largely a history of better factorisations: published
Toffoli counts fell from the order of $10^{14}$-$10^{15}$ (with Trotter, in 2017) to the order of
$10^{9}$-$10^{10}$ (with tensor hypercontraction, in 2021), and the physical-qubit estimates to a few
million at $0.1\%$ physical error. Treat any single number as dependent on the active space, the
target precision and the error-correction assumptions; lesson 4 shows how such numbers are assembled.

For materials, periodic systems change the bookkeeping. Plane-wave bases make the Hamiltonian
diagonal in a dual basis, so terms are simple and $\lambda$ is predictable (Babbush, Wiebe, McClean,
McClain, Neven and Chan, "Low-depth quantum simulation of materials", 2018), but many basis functions
are needed; Bloch orbitals from a periodic Hartree-Fock calculation are compact but have dense
integrals (Rubin and colleagues, "Fault-tolerant quantum simulation of materials using Bloch
orbitals", 2023). For lattice models such as Hubbard, Trotter formulas with commutator bounds are very
competitive (Kivlichan and colleagues, "Improved fault-tolerant quantum simulation of condensed-phase
correlated electrons via Trotterization", 2020; Campbell, "Early fault-tolerant simulations of the
Hubbard model", 2022), and Hubbard lattices of tens to a hundred sites are among the earliest
proposed beyond-classical targets.

:::example Precision, $\lambda$ and walk steps
**Problem.** A $10\times10$ periodic Hubbard lattice at $U = 4t$ has, after Jordan-Wigner, a
coefficient 1-norm of about $\lambda \approx (4 + 3U/4t)Nt = 700t$ for $N = 100$ sites (lesson 4
derives this). How many qubitized walk steps does phase estimation need for precision
$\varepsilon = 0.01t$ in the total energy? For $\varepsilon = 0.01t$ *per site*?

**Plan.** Steps $\approx \pi\lambda/(2\varepsilon)$.

**Solution.**

1. Total precision $0.01t$: $\pi\times700/(2\times0.01) \approx 1.1\times10^{5}$ steps.
2. Per-site precision $0.01t$ means $\varepsilon = 1t$ in total: $1.1\times10^{3}$ steps.

**Check.** The two answers differ by $N$. Which one is right depends on the science question: energy
differences between competing phases per site are often around $0.01t$, so intensive precision is the
natural target, but it must be stated. Resource estimates that leave the precision vague cannot be
compared.
:::

## Where is the advantage?

A fair reading of the literature in 2025:

* **Dynamics** is the most robust target. Simulating $e^{-iHt}|\psi\rangle$ for a lattice model is
  BQP-complete, the initial state is often simple (no overlap problem), and classical tensor-network
  methods hit an entanglement wall in time. Childs, Maslov, Nam, Ross and Su ("Toward the first quantum
  simulation with quantum speedup", 2018) estimated the cost of spin-chain dynamics beyond classical
  reach. Spectral functions and response functions, which experiments measure, come from dynamics.
* **Strongly correlated ground states** (transition-metal clusters, frustrated magnets, doped Hubbard
  models) are plausible targets for **polynomial or large constant-factor** advantage, if good initial
  states exist. Exponential advantage is **not established** for generic chemistry.
* **Weakly correlated molecules** are unlikely targets: coupled cluster and DMRG already work.
* **Noisy intermediate-scale methods** (VQE and relatives) have not produced chemistry beyond classical
  reach; their measurement cost scales as $1/\varepsilon^2$ and their ansatz optimisation is hard
  (previous module, lesson 5). Hybrid methods that use quantum samples to pick a subspace and then
  diagonalise classically, such as quantum-selected configuration interaction (Kanno and colleagues,
  2023) and sample-based quantum diagonalisation (Robledo-Moreno and colleagues, "Chemistry beyond the
  scale of exact diagonalization on a quantum-centric supercomputer", 2025), have reached large qubit
  counts; whether they beat purely classical selected-CI methods is **debated**.

:::warning Common mistakes
1. **Forgetting the particle-number sector.** A Jordan-Wigner Hamiltonian contains all particle
   numbers; its lowest eigenvalue may belong to the wrong one.
2. **Ignoring the initial-state overlap.** Phase estimation costs scale as $1/\gamma$. A resource
   estimate that assumes $\gamma \approx 1$ for a large correlated system needs a justification.
3. **Comparing with the wrong classical method.** "Exact diagonalisation is exponential" is not the
   baseline; DMRG, coupled cluster, auxiliary-field QMC and selected CI are.
4. **Vague precision.** Total versus per-site, absolute versus relative energies, and chemical accuracy
   for which quantity: each changes cost by orders of magnitude.
5. **Reading the minimum of phase-estimation outcomes as $E_0$.** Spectral leakage puts stray outcomes
   below $E_0$; use the lowest *repeated* peak or a robust estimator.
6. **Mixing orbital counts and qubit counts.** $M$ spin orbitals need $M$ qubits under Jordan-Wigner, so
   $N$ spatial orbitals need $2N$, plus ancillas for the algorithm.
:::

## Open problems and leads

| Problem | Status | Lead |
|---|---|---|
| Is there exponential advantage for any natural ground-state chemistry problem? | **open**; evidence assessed in Lee and colleagues (2023) | Extend this lesson's overlap table to $L = 10$ (63,504 states) and to the 2D $2\times L$ ladder; fit the decay rate and compare with a matrix-product-state initial state of small bond dimension |
| Initial-state preparation with provable overlap guarantees | **open** | Prepare the DMRG ground state at bond dimension $\chi$ for a 10-site chain (quimb or TeNPy) and measure its overlap with the exact state as $\chi$ grows |
| Cheapest block encodings for materials (periodic, multi-band) | active; costs keep falling | Compute $\lambda$ for a three-band Hubbard (Emery) model of the cuprates in Jordan-Wigner form and compare with the one-band model |
| Early fault-tolerant energy estimation (few ancillas, short circuits) | algorithms **proved** in idealised settings; robustness to noise **open** | Implement Lin and Tong's cumulative-distribution method on the $L = 6$ chain with simulated shot noise, then add depolarising noise to the Hadamard tests |
| Dynamics beyond classical reach for a material of interest | **conjectured** for 2D lattices at modest sizes | Simulate a quench in a $2\times6$ Hubbard ladder with a matrix product state and record when bond dimension saturates; that time is a quantum target |

:::quiz Quick check
- q: 'Under Jordan-Wigner with modes ordered $0, 1, \dots$, what is $a_3$ on 5 modes?'
  options: ['$Z_0Z_1Z_2\,\sigma^-_3$', '$\sigma^-_3$', '$Z_4\,\sigma^-_3$', '$X_0X_1X_2\,\sigma^-_3$']
  answer: A
  solution: |
    1. Jordan-Wigner attaches $Z$ to every mode *before* $m$: modes 0, 1, 2.
    2. So $a_3 = Z_0Z_1Z_2\sigma^-_3$: **A**.
    3. B lacks the string, so it would commute with $a_0$; C puts the string after the mode; D uses the wrong Pauli.
- q: 'Phase estimation from a state with ground-state overlap $\gamma = 10^{-6}$ needs roughly how many runs to see $E_0$ with high probability?'
  options: ['About $5\times10^{6}$', 'About $10^{3}$', 'About $10^{12}$', 'About $10^{6}$ squared']
  answer: A
  solution: |
    1. Each run succeeds with probability $\gamma$, so about $\ln(100)/\gamma \approx 4.6/\gamma$ runs give 99% confidence.
    2. $4.6\times10^{6}$: **A**. C and D square the cost, which would apply to estimating $\gamma$ itself to relative precision, not to finding $E_0$.
- q: 'Which statements about quantum advantage in chemistry are well supported? Select all that apply.'
  type: multi
  options: ['Phase estimation achieves Heisenberg-limited $O(1/\varepsilon)$ evolution time per run', 'Exponential speedup for generic ground-state chemistry has been proved', 'Simulating dynamics of lattice models is BQP-complete', 'The initial-state overlap can shrink exponentially with system size for simple states']
  answer: [A, C, D]
  solution: |
    1. A is a property of phase estimation.
    2. B is false; Lee and colleagues (2023) argue the evidence is lacking.
    3. C: local-Hamiltonian dynamics is BQP-complete.
    4. D is the orthogonality catastrophe, visible already in the Hubbard chains of this lesson.
- q: 'Why did FeMoco cost estimates fall by several orders of magnitude between 2017 and 2021?'
  options: ['Better factorisations reduced $\lambda$ and the cost of block encodings', 'The molecule was found to be weakly correlated', 'Classical computers got faster', 'Error rates of physical qubits fell']
  answer: A
  solution: |
    1. Qubitized phase estimation costs about $\lambda/\varepsilon$ walk steps times the cost per step.
    2. Double factorisation and tensor hypercontraction cut both: **A**.
    3. B is false; C and D do not change a logical-gate count.
:::

## Exercises

:::exercise [easy] The two-site Hubbard model
Write `two_site_energy(U, t)` returning the exact half-filled ground energy $U/2 - \sqrt{U^2/4 + 4t^2}$,
and `double_occupancy(U, t)`, the probability that a site is doubly occupied in that ground state,
$\frac12\big(1 - \frac{U/2}{\sqrt{U^2/4+4t^2}}\big)\cdot\frac12$. (Hint for the second: by the
Hellmann-Feynman theorem, $\partial E_0/\partial U = \sum_i\langle n_{i\uparrow}n_{i\downarrow}\rangle$.)

```python starter
import math

def two_site_energy(U, t):
    pass

def double_occupancy(U, t):
    pass
```

```python tests
import math
assert abs(two_site_energy(0, 1) + 2) < 1e-12, "U = 0: both electrons in the bonding orbital, E = -2t"
assert abs(two_site_energy(4, 1) + 0.8284271247461903) < 1e-12
assert abs(double_occupancy(0, 1) - 0.25) < 1e-12, "uncorrelated: each spin independently on a site"
assert double_occupancy(100, 1) < 1e-3, "large U suppresses double occupancy"
dU = 1e-6
assert abs((two_site_energy(4 + dU, 1) - two_site_energy(4 - dU, 1)) / (2 * dU) / 2 - double_occupancy(4, 1)) < 1e-6
```

:::solution
```python
import math

def two_site_energy(U, t):
    return U / 2 - math.sqrt(U ** 2 / 4 + 4 * t ** 2)

def double_occupancy(U, t):
    # dE0/dU = sum over 2 sites of <n_up n_dn>; per site divide by 2
    return 0.5 * (1 - (U / 2) / math.sqrt(U ** 2 / 4 + 4 * t ** 2)) / 2
```
At $U = 0$ each electron is independently on either site, so a given site has both with probability
$1/4$. As $U$ grows the electrons avoid each other: the first sign of Mott physics, and the reason a
single Slater determinant (which keeps $1/4$) loses overlap with the true state.
:::
:::

:::exercise [easy] Runs for a given overlap
Write `runs_needed(gamma, confidence=0.99)` returning the smallest integer $R$ with
$1 - (1-\gamma)^R \ge \text{confidence}$.

```python starter
import math

def runs_needed(gamma, confidence=0.99):
    pass
```

```python tests
assert runs_needed(0.49) == 7
assert runs_needed(0.5, 0.75) == 2
assert runs_needed(1.0) == 1
assert 46000 < runs_needed(1e-4) < 46100
```

:::solution
```python
import math

def runs_needed(gamma, confidence=0.99):
    if gamma >= 1:
        return 1
    return math.ceil(math.log(1 - confidence) / math.log1p(-gamma))
```
`math.log1p(-gamma)` computes $\ln(1-\gamma)$ accurately for tiny $\gamma$, where
`math.log(1 - gamma)` loses digits. For $\gamma = 0.5$ and confidence $0.75$, two runs miss with
probability $1/4$, exactly the limit.
:::
:::

:::exercise [medium] The Jordan-Wigner sign
In the occupation basis used in the lesson (mode $m$ is bit $M-1-m$ of an integer), the operator
$a_{\text{dst}}^\dagger a_{\text{src}}$ maps a basis state with `src` occupied and `dst` empty to
another basis state times a sign $(-1)^k$, where $k$ is the number of occupied modes strictly between
`src` and `dst`. Write `hop(s, src, dst, M)` returning `(new_state, sign)`, or `None` if the move is
impossible.

```python starter
def hop(s, src, dst, M):
    pass
```

```python tests
assert hop(0b1000, 0, 3, 4) == (0b0001, 1), "nothing in between"
assert hop(0b1100, 0, 3, 4) == (0b0101, -1), "mode 1 is occupied in between"
assert hop(0b1110, 0, 3, 4) == (0b0111, 1), "two occupied modes in between"
assert hop(0b0001, 3, 0, 4) == (0b1000, 1)
assert hop(0b0100, 0, 3, 4) is None, "src is empty"
assert hop(0b1001, 0, 3, 4) is None, "dst is occupied"
```

:::hint
Read occupations with `(s >> (M - 1 - m)) & 1`, count occupations for `m` in
`range(min(src, dst) + 1, max(src, dst))`, then flip both bits with XOR.
:::

:::solution
```python
def hop(s, src, dst, M):
    occ = lambda m: (s >> (M - 1 - m)) & 1
    if not occ(src) or occ(dst):
        return None
    lo, hi = min(src, dst), max(src, dst)
    k = sum(occ(m) for m in range(lo + 1, hi))
    new = s ^ (1 << (M - 1 - src)) ^ (1 << (M - 1 - dst))
    return new, (-1) ** k
```
Applying $a_{\text{src}}$ picks up the $Z$ string over modes before `src`, and $a^\dagger_{\text{dst}}$
the string over modes before `dst`; the two strings cancel except between the modes. With the
lesson's ordering, nearest-neighbour hops in a chain never have anything in between, so the sign is
always $+1$; in a 2D lattice or with periodic boundaries it is not.
:::
:::

:::exercise [medium] Extrapolating the overlap
Given the overlaps measured in the lesson, $\gamma(L) = 0.8536, 0.7160, 0.5940, 0.4886$ for
$L = 2, 4, 6, 8$, write `fit_decay(Ls, gammas)` returning $(a, b)$ from a least-squares fit
$\ln\gamma = a + bL$, and `predict(a, b, L)`. Use it to estimate $\gamma$ at $L = 100$.

```python starter
import numpy as np

def fit_decay(Ls, gammas):
    pass

def predict(a, b, L):
    pass
```

```python tests
import numpy as np
a, b = fit_decay([2, 4, 6, 8], [0.8536, 0.7160, 0.5940, 0.4886])
assert -0.1 < b < -0.08, f"decay rate per site should be about -0.093, got {b}"
g100 = predict(a, b, 100)
assert 5e-5 < g100 < 2e-4, f"gamma(100) should be about 1e-4, got {g100}"
assert abs(predict(a, b, 0) - np.exp(a)) < 1e-12
```

:::hint
`np.polyfit(Ls, np.log(gammas), 1)` returns `[b, a]` (slope first).
:::

:::solution
```python
import numpy as np

def fit_decay(Ls, gammas):
    b, a = np.polyfit(np.asarray(Ls, float), np.log(gammas), 1)
    return a, b

def predict(a, b, L):
    return float(np.exp(a + b * L))
```
The fit gives $b \approx -0.093$ per site, so $\gamma(100) \approx 10^{-4}$. Two cautions: four small
sizes do not pin down the asymptotic rate (finite-size effects are large at $L = 2$), and an open
chain is gentler than a 2D lattice. Still, the exponential trend is unmistakable, and it is exactly
the issue raised by Lee and colleagues.
:::
:::

:::exercise [hard] Building Jordan-Wigner operators
Write `jw_ops(M)` returning the list of $M$ Jordan-Wigner annihilation matrices
($2^M\times2^M$, qubit 0 leftmost, $|1\rangle$ occupied). Then write `check_car(ops)` returning `True`
when $\{a_p, a_q^\dagger\} = \delta_{pq}I$ and $\{a_p, a_q\} = 0$ for all $p, q$.

```python starter
import numpy as np
from functools import reduce

def jw_ops(M):
    pass

def check_car(ops):
    pass
```

```python tests
import numpy as np
ops = jw_ops(3)
assert len(ops) == 3 and ops[0].shape == (8, 8)
assert check_car(ops)
lower = np.array([[0.0, 1.0], [0.0, 0.0]])
bad = [np.kron(lower, np.eye(4)), np.kron(np.kron(np.eye(2), lower), np.eye(2))]
assert not check_car(bad), "operators without Z strings commute and must fail"
n_total = sum(a.T @ a for a in ops)
assert np.allclose(np.diag(n_total), [bin(x).count("1") for x in range(8)]), "number operator counts set bits"
```

:::hint
Mode $m$ gets `[Z]*m + [lower] + [I]*(M-m-1)` combined with `np.kron`. For the check, loop over all
pairs and compare with `np.allclose`. The matrices are real, so the dagger is the transpose.
:::

:::solution
```python
import numpy as np
from functools import reduce

def jw_ops(M):
    I2, Z = np.eye(2), np.diag([1.0, -1.0])
    lower = np.array([[0.0, 1.0], [0.0, 0.0]])
    return [reduce(np.kron, [Z] * m + [lower] + [I2] * (M - m - 1)) for m in range(M)]

def check_car(ops):
    D = ops[0].shape[0]
    for p, ap in enumerate(ops):
        for q, aq in enumerate(ops):
            if not np.allclose(ap @ aq.conj().T + aq.conj().T @ ap, np.eye(D) * (p == q)):
                return False
            if not np.allclose(ap @ aq + aq @ ap, 0):
                return False
    return True
```
Without the $Z$ strings, operators on different modes commute, and $\{a_0, a_1^\dagger\} = 2a_0a_1^\dagger \ne 0$:
the test's `bad` operators fail. The strings make Jordan-Wigner exact but non-local, which is the cost
that other encodings trade against extra qubits.
:::
:::

:::exercise [hard] Trotter steps for Hubbard dynamics
Split the $L = 4$ chain as $H = H_{\text{hop}} + H_U$ (use `hubbard_sector(4, 0.0)` for $H_{\text{hop}}$
and the difference for $H_U$). Starting from the $U = 0$ ground state, compare exact evolution to time
$T = 2$ (with $U = 4$, $t = 1$) with first-order Trotter $\big(e^{-iH_{\text{hop}}T/r}e^{-iH_UT/r}\big)^r$.
Write `trotter_error(r)` returning $\lVert\psi_{\text{exact}} - \psi_{\text{Trotter}}\rVert$ and
`min_steps(tol)` returning the smallest $r$ with error at most `tol`.

```python starter
import numpy as np
from itertools import combinations

def hubbard_dense(L, U, t=1.0):
    M = 2 * L
    occ = lambda s, m: (s >> (M - 1 - m)) & 1
    states = [sum(1 << (M - 1 - m) for m in up + dn)
              for up in combinations(range(L), L // 2) for dn in combinations(range(L, M), L // 2)]
    index = {s: i for i, s in enumerate(states)}
    H = np.zeros((len(states), len(states)))
    for i, s in enumerate(states):
        H[i, i] = U * sum(occ(s, j) & occ(s, j + L) for j in range(L))
        for spin in (0, L):
            for j in range(L - 1):
                for src, dst in ((spin + j, spin + j + 1), (spin + j + 1, spin + j)):
                    if occ(s, src) and not occ(s, dst):
                        H[index[s ^ (1 << (M - 1 - src)) ^ (1 << (M - 1 - dst))], i] -= t
    return H

def trotter_error(r):
    pass

def min_steps(tol):
    pass
```

```python tests
e40, e80 = trotter_error(40), trotter_error(80)
assert 1.8 < e40 / e80 < 2.2, "first-order Trotter error should halve when r doubles"
assert trotter_error(4000) < 1e-3
r = min_steps(1e-2)
assert trotter_error(r) <= 1e-2 and trotter_error(r - 1) > 1e-2
```

:::hint
Exponentiate a Hermitian matrix with `w, V = np.linalg.eigh(A)` and `V @ np.diag(np.exp(-1j * w * dt)) @ V.conj().T`.
$H_U$ is diagonal, so its exponential is just `np.exp(-1j * np.diag(H_U) * dt)`. For `min_steps`,
double $r$ until the error is below `tol`, then bisect.
:::

:::solution
```python
import numpy as np
from itertools import combinations

def hubbard_dense(L, U, t=1.0):
    M = 2 * L
    occ = lambda s, m: (s >> (M - 1 - m)) & 1
    states = [sum(1 << (M - 1 - m) for m in up + dn)
              for up in combinations(range(L), L // 2) for dn in combinations(range(L, M), L // 2)]
    index = {s: i for i, s in enumerate(states)}
    H = np.zeros((len(states), len(states)))
    for i, s in enumerate(states):
        H[i, i] = U * sum(occ(s, j) & occ(s, j + L) for j in range(L))
        for spin in (0, L):
            for j in range(L - 1):
                for src, dst in ((spin + j, spin + j + 1), (spin + j + 1, spin + j)):
                    if occ(s, src) and not occ(s, dst):
                        H[index[s ^ (1 << (M - 1 - src)) ^ (1 << (M - 1 - dst))], i] -= t
    return H

H_hop = hubbard_dense(4, 0.0)
H_U = hubbard_dense(4, 4.0) - H_hop
psi0 = np.linalg.eigh(H_hop)[1][:, 0].astype(complex)
T = 2.0

def expm_h(A, dt):
    w, V = np.linalg.eigh(A)
    return V @ np.diag(np.exp(-1j * w * dt)) @ V.conj().T

exact = expm_h(H_hop + H_U, T) @ psi0

def trotter_error(r):
    step = expm_h(H_hop, T / r) @ np.diag(np.exp(-1j * np.diag(H_U) * T / r))
    psi = psi0.copy()
    for _ in range(r):
        psi = step @ psi
    return float(np.linalg.norm(exact - psi))

def min_steps(tol):
    hi = 1
    while trotter_error(hi) > tol:
        hi *= 2
    lo = hi // 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if trotter_error(mid) <= tol:
            hi = mid
        else:
            lo = mid
    return hi
```
The error of first-order Trotter is $O(T^2\lVert[H_{\text{hop}}, H_U]\rVert/r)$, so it halves when $r$
doubles once $r$ is large enough (here from about $r = 40$; at small $r$ the error is not yet in
this asymptotic regime). About 270 steps reach an error of $10^{-2}$. The commutator involves only the hopping between sites, which is why the commutator bounds
of Childs and colleagues are far tighter than bounds using $\lVert H_{\text{hop}}\rVert\lVert H_U\rVert$.
Repeating this with second-order (symmetric) splitting gives $O(1/r^2)$ and far fewer steps for the
same tolerance.
:::
:::

:::summary
- Electronic and lattice Hamiltonians are written in second quantisation; the Hubbard model is the minimal model of correlated materials and still unsolved in 2D.
- Jordan-Wigner maps $a_m = Z_0\cdots Z_{m-1}\sigma^-_m$; the strings enforce anticommutation, and a qubit Hamiltonian mixes all particle numbers, so the sector must be fixed.
- Phase estimation costs about $1/\gamma$ repetitions times $O(1/\varepsilon)$ evolution; the overlap $\gamma$ of simple states decays exponentially with size (0.85 to 0.49 from 2 to 8 Hubbard sites here).
- Qubitization costs about $\pi\lambda/(2\varepsilon)$ walk steps; factorisations that shrink $\lambda$ cut FeMoco estimates by orders of magnitude.
- Dynamics is the most robust advantage target; exponential advantage for generic ground-state chemistry is not established; NISQ chemistry has not yet beaten classical methods.
- Always state the precision target, the classical baseline and the initial-state assumption.
:::
