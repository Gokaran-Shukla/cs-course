---
title: "Resource estimation"
minutes: 150
objectives:
  - "Decompose a fault-tolerant resource estimate into algorithm, compilation, error-correction and hardware layers, and say what each layer assumes"
  - "Build and verify a qubitization block encoding, and turn a 1-norm $\\lambda$ and a precision into a count of walk steps"
  - "Implement a transparent surface-code cost model that outputs code distance, physical qubits and run time, and test it against a published factoring estimate"
  - "Do sensitivity analysis and explain why quadratic speedups struggle to pay for error-correction overhead"
  - "Write a resource estimate whose every number can be traced to a stated assumption"
---

How many qubits does it take to break 2048-bit RSA? Around 2012, surface-code estimates were of the
order of a billion physical qubits. In 2019 Gidney and Ekerå ("How to factor 2048 bit RSA integers in
8 hours using 20 million noisy qubits") brought it to twenty million qubits and eight hours, and in
2025 Gidney ("How to factor 2048 bit RSA integers with less than a million noisy qubits") to under a
million qubits and under a week, all assuming the same physical error rate of $10^{-3}$ and a
microsecond code cycle. Shor's algorithm did not change. What changed was arithmetic circuits,
magic-state production, code layouts and careful accounting. Resource estimation is the discipline of
that accounting, and it is how the field decides which applications are worth building machines for.
In this lesson you will build a small, honest estimator and test it against a published number.

## The layers of an estimate

A fault-tolerant resource estimate is a stack of models. Each layer takes the output of the one above
and adds assumptions.

| Layer | Output | Typical assumptions |
|---|---|---|
| Algorithm | logical qubits $Q$, non-Clifford gate count ($T$ or Toffoli) $N_{\text{T}}$, success probability | precision $\varepsilon$, initial-state overlap $\gamma$, norm $\lambda$ |
| Compilation | the same, optimised; parallelism; routing | gate set, ancilla budget, layout |
| Error correction | code distance $d$, number of patches, cycles | code family, decoder, logical error model $A(p/p_{\text{th}})^{(d+1)/2}$ |
| Magic states | factories, their footprint and output rate | distillation or cultivation protocol |
| Hardware | physical qubits and wall-clock time | physical error $p$, cycle time, decoder reaction time |

Two habits separate good estimates from bad ones. First, count **non-Clifford** gates: Cliffords are
cheap in the surface code (lesson 1), while each $T$ or Toffoli needs a magic state and sets the pace
of the computation. Second, keep the **failure budget** explicit: the probability that anything goes
wrong (logical memory errors, bad magic states, algorithmic failure) must be small overall, and each
part gets a share of it.

Useful tools: Qualtran (a Python library for writing fault-tolerant algorithms as composable "bloqs"
with automatic cost counting), OpenFermion (Hamiltonians and chemistry circuits), Stim (fast
simulation of the error-correction layer) and the cost tables in Beverland and colleagues ("Assessing
requirements to scale to practical quantum advantage", 2022).

## The algorithm layer: block encodings and walk steps

Most simulation estimates use **qubitization** (Low and Chuang, "Hamiltonian simulation by
qubitization", 2019). Write $H = \sum_{j=0}^{L-1}\alpha_jP_j$ with Pauli strings $P_j$ and $\alpha_j > 0$
(signs go into the $P_j$), and let $\lambda = \sum_j\alpha_j$. Two circuits define a **block encoding**:

* $\mathrm{PREPARE}|0\rangle = \sum_j\sqrt{\alpha_j/\lambda}\,|j\rangle$ on $\lceil\log_2L\rceil$ ancilla qubits;
* $\mathrm{SELECT} = \sum_j|j\rangle\langle j|\otimes P_j$.

Then $U = \mathrm{PREPARE}^\dagger\,\mathrm{SELECT}\,\mathrm{PREPARE}$ has $H/\lambda$ in its top-left
block: $(\langle0|\otimes I)\,U\,(|0\rangle\otimes I) = H/\lambda$. Since SELECT is self-inverse,
the **walk operator** $W = (2|0\rangle\langle0|\otimes I - I)\,U$ acts on two-dimensional subspaces,
one per eigenvector $|E_k\rangle$, as a rotation with eigenvalues $e^{\pm i\arccos(E_k/\lambda)}$. Phase
estimation on $W$ therefore reads out $\arccos(E_k/\lambda)$, and since an error $\delta\theta$ in the
angle gives an energy error of at most $\lambda\,\delta\theta$, precision $\varepsilon$ needs about
$$
N_{\text{steps}} \approx \frac{\pi\lambda}{2\varepsilon}
$$
applications of $W$. This number, times the Toffoli cost of one PREPARE plus SELECT, is the algorithm's
non-Clifford count. Let us verify the eigenphase claim on a two-qubit Hamiltonian, as dense matrices.

```python run
import numpy as np
from functools import reduce

P = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
     "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
pauli = lambda s: reduce(np.kron, [P[c] for c in s])

terms = [(-1.0, "ZZ"), (-0.5, "XI"), (-0.5, "IX"), (0.3, "XX")]      # a transverse-field pair
H = sum(c * pauli(s) for c, s in terms)
lam = sum(abs(c) for c, _ in terms)
L, n_sys = len(terms), 2

def unitary_with_first_column(v):
    """Any unitary whose first column is v (via QR): this is PREPARE."""
    M = np.eye(len(v)); M[:, 0] = v
    Q, R = np.linalg.qr(M)
    return Q * np.sign(R[0, 0])

PREP = np.kron(unitary_with_first_column(np.sqrt([abs(c) / lam for c, _ in terms])), np.eye(2 ** n_sys))
SEL = sum(np.kron(np.outer(np.eye(L)[j], np.eye(L)[j]), np.sign(c) * pauli(s)) for j, (c, s) in enumerate(terms))
U = PREP.conj().T @ SEL @ PREP
print("top-left block times lambda equals H:", np.allclose(lam * U[:2 ** n_sys, :2 ** n_sys], H))

R = np.eye(L * 2 ** n_sys); R[2 ** n_sys:, 2 ** n_sys:] *= -1       # 2|0><0| (x) I - I on the ancilla
W = R @ U
E = np.linalg.eigvalsh(H)
phases = np.sort(np.abs(np.angle(np.linalg.eigvals(W))))
print("lambda =", lam)
print("energies          :", np.round(E, 4))
print("arccos(E / lambda):", np.round(np.arccos(E / lam), 4))
print("walk eigenphases  :", np.round(phases, 4))
print("walk steps for eps = 1e-3:", int(np.ceil(np.pi * lam / (2 * 1e-3))))
```

Each $\arccos(E_k/\lambda)$ appears twice (as $\pm$), and the remaining eigenphases are $0$ and $\pi$
from subspaces that never touch the ancilla's $|0\rangle$. The lesson for estimates: **$\lambda$ is
the cost driver**. Grouping terms, factorising the two-electron tensor (lesson 3) or choosing a
better basis all aim to shrink it.

:::example $\lambda$ for the Hubbard model
**Problem.** Compute $\lambda$ after Jordan-Wigner for the periodic 2D Hubbard model on $N$ sites with
hopping $t$ and repulsion $U$, ignoring the identity term.

**Plan.** Expand each term into Pauli strings and add the absolute coefficients.

**Solution.**

1. A hopping term $c_p^\dagger c_q + c_q^\dagger c_p$ becomes $\tfrac12(X_pX_q + Y_pY_q)\times(\text{string})$:
   two Pauli strings of coefficient $t/2$ each, contributing $t$ per bond and spin.
2. A periodic square lattice has $2N$ bonds, and there are 2 spins: hopping contributes $4Nt$.
3. $n_\uparrow n_\downarrow = \tfrac14(1 - Z_\uparrow)(1 - Z_\downarrow) = \tfrac14(1 - Z_\uparrow - Z_\downarrow + Z_\uparrow Z_\downarrow)$: three non-identity strings of weight $U/4$, so $3U/4$ per site.
4. $\lambda = 4Nt + \tfrac34UN = N(4t + 0.75U)$. For $N = 100$, $U = 4t$: $\lambda = 700t$.

**Check.** $\lambda$ grows linearly with $N$, so an *extensive* precision target ($\varepsilon \propto N$,
say $0.005t$ per site) needs a number of walk steps independent of $N$:
$\pi\times700/(2\times0.5) \approx 2{,}200$. Interaction-picture and factorised methods can reduce
the $U$ contribution further; the papers by Kivlichan and colleagues (2020) and Campbell (2022) give
detailed Hubbard counts.
:::

## From logical to physical: a transparent cost model

Now the error-correction layer. We use the simplest model that captures the main effects, with
every assumption visible:

1. Each logical qubit is a rotated surface-code patch of $2d^2$ physical qubits (lesson 1). Routing
   space for lattice surgery doubles the number of patches (`routing = 2`).
2. Toffolis are applied one at a time, each taking $d$ code cycles (one lattice-surgery operation).
   So the run takes $N_{\text{T}}\cdot d$ cycles.
3. Each patch fails per cycle with probability $A(p/p_{\text{th}})^{(d+1)/2}$, with $A = 0.1$ and
   $p_{\text{th}} = 1\%$. The distance is the smallest odd $d$ for which
   $(\text{patches})\times(\text{cycles})\times(\text{error per patch-cycle}) \le$ budget.
4. Magic-state **factories** each occupy 50 patch-sized tiles and produce one Toffoli state every
   $5d$ cycles, so 5 factories keep up with one Toffoli every $d$ cycles. (These two numbers are
   illustrative, of the order of published CCZ factory designs such as Gidney and Fowler's "Efficient
   magic state factories with a catalyzed $|CCZ\rangle \to 2|T\rangle$ transformation", 2019.)

```python run
import math

def surface_code_estimate(n_logical, n_toffoli, p=1e-3, cycle_s=1e-6, A=0.1, p_th=0.01,
                          budget=0.01, routing=2.0, factory_tiles=50, factory_period=5):
    """A deliberately simple fault-tolerance cost model; every parameter is an assumption."""
    patches = math.ceil(routing * n_logical)
    d = 3
    while True:
        cycles = n_toffoli * d                      # Toffolis in sequence, d cycles each
        fail = patches * cycles * A * (p / p_th) ** ((d + 1) / 2)
        if fail <= budget:
            break
        d += 2
    factories = math.ceil(factory_period)           # one Toffoli state every d cycles
    tiles = patches + factories * factory_tiles
    return {"distance": d, "factories": factories, "physical_qubits": tiles * 2 * d * d,
            "hours": cycles * cycle_s / 3600, "memory_failure": fail}

# Shor for n = 2048 with the logical counts given in the abstract of Gidney and Ekera (2019):
n = 2048
Q = 3 * n + 0.002 * n * math.log2(n)                          # logical qubits
NT = 0.3 * n ** 3 + 0.0005 * n ** 3 * math.log2(n)            # Toffoli count
print(f"RSA-2048: {Q:.0f} logical qubits, {NT:.2e} Toffolis")
r = surface_code_estimate(Q, NT)
print(f"  our model: d = {r['distance']}, {r['physical_qubits'] / 1e6:.1f} million physical qubits, {r['hours']:.0f} hours")
print("  published (2019): 20 million physical qubits, 8 hours")
print()
print("sensitivity to the physical error rate p:")
for p in (2e-3, 1e-3, 5e-4, 1e-4):
    r = surface_code_estimate(Q, NT, p=p)
    print(f"  p = {p:.0e}: d = {r['distance']:2d}, {r['physical_qubits'] / 1e6:5.1f} M qubits, {r['hours']:5.1f} h")
```

Our crude model lands within a factor of about three of the published estimate: 27 million qubits and
a day, against 20 million and eight hours. The differences are instructive. The published design
overlaps many Toffolis in time (using "windowed" arithmetic and a schedule limited by the decoder's
**reaction time** rather than by one lattice-surgery step per Toffoli), packs patches more tightly,
and splits the failure budget more cleverly. The 2025 estimate cut the qubit count by a further factor
of about twenty mainly by storing idle logical qubits in denser encodings, by using magic-state
cultivation instead of distillation, and by changing the arithmetic, at the price of a longer run.

The sensitivity table shows the main lever: a ten times lower physical error rate halves the distance
and cuts the qubit count about five-fold. Doubling the error rate to $2\times10^{-3}$, close to
threshold, doubles it.

:::example A Hubbard model estimate, and what dominates
**Problem.** Estimate the cost of measuring the ground-state energy of the $10\times10$ Hubbard model
at $U = 4t$ to $0.005t$ per site. Assume 250 logical qubits (200 for the spin orbitals plus ancillas),
$10N = 1000$ Toffolis per walk step (an assumed round number of the right order), and a Hartree-Fock
initial state with overlap $\gamma = 10^{-4}$ (the extrapolation of lesson 3, exercise 4).

**Plan.** Walk steps from $\pi\lambda/(2\varepsilon)$; Toffolis per run; physical cost per run from
the model; then multiply the time by the number of runs needed for $99\%$ success, about $4.6/\gamma$.

**Solution.**

```python run
import math

def surface_code_estimate(n_logical, n_toffoli, p=1e-3, cycle_s=1e-6, A=0.1, p_th=0.01,
                          budget=0.01, routing=2.0, factory_tiles=50, factory_period=5):
    patches = math.ceil(routing * n_logical)
    d = 3
    while True:
        cycles = n_toffoli * d
        fail = patches * cycles * A * (p / p_th) ** ((d + 1) / 2)
        if fail <= budget:
            break
        d += 2
    factories = math.ceil(factory_period)
    tiles = patches + factories * factory_tiles
    return {"distance": d, "physical_qubits": tiles * 2 * d * d, "hours": cycles * cycle_s / 3600}

N, t, U = 100, 1.0, 4.0
lam = N * (4 * t + 0.75 * U)
eps = 0.005 * t * N
steps = math.ceil(math.pi * lam / (2 * eps))
tof = steps * 10 * N
r = surface_code_estimate(250, tof)
for gamma in (1.0, 1e-2, 1e-4):
    runs = math.ceil(math.log(0.01) / math.log1p(-gamma)) if gamma < 1 else 1
    print(f"gamma = {gamma:6.0e}: {steps} walk steps, {tof:.1e} Toffolis per run, d = {r['distance']}, "
          f"{r['physical_qubits'] / 1e3:.0f}k qubits, {runs:6d} runs, total {runs * r['hours'] * 60:9.1f} minutes")
```

1. $\lambda = 700t$, $\varepsilon = 0.5t$ in total, so about $2{,}200$ walk steps and $2.2\times10^{6}$ Toffolis per run.
2. The model gives $d = 23$ and under a million physical qubits, with each run lasting under a minute.
3. With $\gamma = 10^{-4}$, about $46{,}000$ runs are needed: roughly a month of machine time.

**Check.** The error-correction overhead is modest here; the **initial-state overlap** dominates the
total time by four orders of magnitude. An estimate that silently assumes $\gamma \approx 1$ would be
too optimistic by exactly that factor. (The run count is computed for each run being independent; the
error budget should also be re-checked when runs are repeated, since each run's failure adds up.)
:::

## Speedups that do not survive the overhead

Error correction makes each logical operation slow: a Toffoli costs microseconds to tens of
microseconds and a large patch of qubits, while a classical processor does billions of operations per
second on each of millions of cores. Babbush, McClean, Newman, Gidney, Boixo and Neven ("Focus beyond
quadratic speedups for error-corrected quantum advantage", 2021) worked through this carefully and
concluded that **quadratic** speedups, such as Grover search or amplitude-amplified Monte Carlo,
are unlikely to give practical advantage on early fault-tolerant machines, because the break-even
problem size is so large that the quantum run takes days or more. Cubic or quartic speedups, and
exponential ones, fare much better. The argument is an estimate, not a theorem, and it depends on
assumed hardware speeds, but its logic is simple enough to reproduce.

:::example Break-even for a quadratic speedup
**Problem.** A classical search tests $N$ candidates at $t_c = 10^{-8}$ s each on $P$ cores. A Grover
search needs $\approx\sqrt N$ oracle calls, each costing $t_q = 10^{-3}$ s on an error-corrected
machine (a thousand Toffolis at a microsecond each). Find the break-even $N^*$ and the quantum run time
there, for $P = 1$ and for $P = 10^{4}$ cores.

**Plan.** Set $\sqrt N\,t_q = N t_c/P$, so $\sqrt{N^*} = P t_q/t_c$.

**Solution.**

1. $P = 1$: $\sqrt{N^*} = 10^{-3}/10^{-8} = 10^{5}$, so $N^* = 10^{10}$; quantum time $10^{5}\times10^{-3} = 100$ s.
2. $P = 10^{4}$: $\sqrt{N^*} = 10^{9}$, $N^* = 10^{18}$; quantum time $10^{9}\times10^{-3} = 10^{6}$ s, about 12 days.
3. Beyond break-even the quantum advantage grows only as $\sqrt N$: to be ten times faster than the cluster you need $N = 100N^*$ and ten times longer runs (about four months).

**Check.** Classical parallelism enters squared. Grover's speedup cannot itself be parallelised
beyond the same square-root factor (running $K$ quantum machines gives only $\sqrt K$), so the
classical side wins most realistic races. This is the core of the "focus beyond quadratic" argument.
:::

:::warning Common mistakes
1. **Counting all gates instead of non-Clifford gates.** Logical Cliffords are cheap; $T$ and Toffoli
   gates set both the time and the factory footprint.
2. **No failure budget.** Choosing $d$ "large enough" without stating the target probability makes the
   estimate uncheckable.
3. **Forgetting repetitions.** Phase estimation from an overlap $\gamma$ needs about $1/\gamma$ runs;
   amplitude estimation and sampling-based methods have their own repetition factors.
4. **Comparing against a single classical core.** The fair baseline is the best classical algorithm
   on realistic parallel hardware, run for the same time.
5. **Quoting one number.** Report how the answer moves when $p$, the cycle time, $\gamma$ or the
   precision changes; a sensitivity table is more useful than a headline.
6. **Unit slips.** Mixing per-cycle and per-operation error rates, Toffoli and $T$ counts (a Toffoli
   is roughly four $T$ gates, or one CCZ state), or total and per-site precision.
:::

## Open problems and leads

| Problem | Status | Lead |
|---|---|---|
| Cheaper magic states and factories | cultivation **proposed** with simulations (2024); hardware **open** | Re-run this lesson's RSA estimate with a factory that is 10 times smaller and 2 times faster; how much of the 2019-to-2025 gain does that explain? |
| Resource estimates on qLDPC codes | early estimates exist; full stacks **open** | Replace the $2d^2$ patch by a bivariate bicycle block storing 12 logical qubits in 288 physical qubits (lesson 1), keeping surface-code patches for computation, and recompute |
| Smaller $\lambda$ for materials Hamiltonians | active; improvements continue | Compute $\lambda$ for a three-band model of a cuprate or a two-orbital model of a nickelate in Jordan-Wigner form and compare with the one-band Hubbard model |
| Honest end-to-end comparisons with classical methods | **open** for most applications | Pick one published chemistry estimate (for example Goings and colleagues, "Reliably assessing the electronic structure of cytochrome P450 on today's classical computers and tomorrow's quantum computers", 2022) and list each assumption in a table like the one at the top of this lesson |
| Speedups beyond quadratic for optimisation | **open** | Read Babbush and colleagues (2021), then pick one proposed super-quadratic algorithm and redo their break-even calculation for it |

:::quiz Quick check
- q: 'A Hamiltonian has $\lambda = 50$ (in hartree). About how many qubitized walk steps does phase estimation need for a precision of 1.6 millihartree?'
  options: ['About $4.9\times10^{4}$', 'About $3.1\times10^{4}$', 'About $10^{9}$', 'About $1.6\times10^{3}$']
  answer: A
  solution: |
    1. Steps $\approx \pi\lambda/(2\varepsilon) = \pi\times50/(2\times0.0016)$.
    2. $= 157.08/0.0032 \approx 4.9\times10^{4}$: **A**.
    3. B forgets the factor $\pi/2$; C squares the precision (the cost of sampling methods, not phase estimation); D is $\lambda/\varepsilon$ divided by 20.
- q: 'In the lesson''s model, which changes reduce the number of physical qubits? Select all that apply.'
  type: multi
  options: ['Lowering the physical error rate $p$', 'Increasing the failure budget', 'Halving the number of Toffoli gates', 'Doubling the cycle time']
  answer: [A, B, C]
  solution: |
    1. A lowers the logical error per patch-cycle, so a smaller $d$ suffices.
    2. B allows a larger failure probability, so a smaller $d$ may suffice.
    3. C halves the number of cycles, so fewer chances to fail, so possibly a smaller $d$.
    4. D only lengthens the run; in this model errors are counted per cycle, so the qubit count does not change.
- q: 'Why does the initial-state overlap $\gamma$ matter so much in the Hubbard example?'
  options: ['The number of phase-estimation runs scales as $1/\gamma$', 'It changes the code distance', 'It changes $\lambda$', 'It changes the number of logical qubits']
  answer: A
  solution: |
    1. Each run returns $E_0$ with probability about $\gamma$, so about $4.6/\gamma$ runs are needed for 99% success.
    2. With $\gamma = 10^{-4}$ that is 46,000 runs, dominating the total time: **A**.
    3. B, C and D are properties of one run.
- q: 'Classical search on $P$ cores competes with Grover search. How does the break-even problem size $N^*$ scale with $P$?'
  options: ['As $P^2$', 'As $P$', 'As $\sqrt P$', 'It does not depend on $P$']
  answer: A
  solution: |
    1. Break-even: $\sqrt N t_q = N t_c/P$, so $\sqrt{N^*} = P t_q/t_c$.
    2. Therefore $N^* \propto P^2$: **A**. Classical parallelism hurts quadratic speedups quadratically.
:::

## Exercises

:::exercise [easy] Walk steps
Write `walk_steps(lam, eps)` returning $\lceil\pi\lambda/(2\varepsilon)\rceil$.

```python starter
import math

def walk_steps(lam, eps):
    pass
```

```python tests
assert walk_steps(2.3, 1e-3) == 3613
assert walk_steps(700, 0.5) == 2200
assert walk_steps(1, 1) == 2
```

:::solution
```python
import math

def walk_steps(lam, eps):
    return math.ceil(math.pi * lam / (2 * eps))
```
The count is linear in $\lambda$ and in $1/\varepsilon$, the Heisenberg limit. Halving $\lambda$ by a
better factorisation is worth exactly as much as relaxing the precision by a factor of two.
:::
:::

:::exercise [easy] $\lambda$ for the Hubbard model
Write `hubbard_lambda(Lx, Ly, t, U, periodic=True)` returning the Jordan-Wigner 1-norm (without the
identity) of the 2D Hubbard model on an $L_x\times L_y$ lattice. With periodic boundaries (assume
$L_x, L_y \ge 3$) there are $2L_xL_y$ bonds; with open boundaries there are
$(L_x-1)L_y + L_x(L_y-1)$.

```python starter
def hubbard_lambda(Lx, Ly, t, U, periodic=True):
    pass
```

```python tests
assert abs(hubbard_lambda(10, 10, 1.0, 4.0) - 700) < 1e-9
assert abs(hubbard_lambda(4, 4, 1.0, 8.0) - (2 * 16 * 2 * 1.0 + 0.75 * 8 * 16)) < 1e-9
assert abs(hubbard_lambda(3, 3, 1.0, 0.0, periodic=False) - 2 * 12) < 1e-9
```

:::solution
```python
def hubbard_lambda(Lx, Ly, t, U, periodic=True):
    N = Lx * Ly
    bonds = 2 * N if periodic else (Lx - 1) * Ly + Lx * (Ly - 1)
    return 2 * bonds * t + 0.75 * U * N
```
Each bond carries two spins, each contributing two Pauli strings of weight $t/2$: $2t$ per bond in
total. The on-site term contributes $3U/4$ per site. Open boundaries have fewer bonds, so a slightly
smaller $\lambda$, but larger finite-size effects in the physics.
:::
:::

:::exercise [medium] Break-even with parallel classical hardware
Write `breakeven(t_q, t_c, P=1)` returning `(N_star, quantum_seconds)` for a quadratic speedup where
the quantum algorithm takes $\sqrt N\,t_q$ and the classical one $N t_c/P$.

```python starter
def breakeven(t_q, t_c, P=1):
    pass
```

```python tests
N, T = breakeven(1e-3, 1e-8)
assert abs(N - 1e10) / 1e10 < 1e-9 and abs(T - 100) < 1e-6
N, T = breakeven(1e-3, 1e-8, P=1e4)
assert abs(N - 1e18) / 1e18 < 1e-9 and abs(T - 1e6) < 1e-3
N, T = breakeven(1e-5, 1e-9, P=10)
assert abs(N - 1e10) / 1e10 < 1e-9 and abs(T - 1.0) < 1e-9
```

:::hint
Set the two times equal and solve for $\sqrt N$ first.
:::

:::solution
```python
def breakeven(t_q, t_c, P=1):
    root = P * t_q / t_c
    return root ** 2, root * t_q
```
The quantum time at break-even is $P t_q^2/t_c$: it grows with the *square* of the logical operation
time. That is why faster logical gates (shorter code cycles, faster decoders) matter so much more for
quadratic speedups than for exponential ones.
:::
:::

:::exercise [medium] Total cost with repetitions
Write `total_toffolis(lam, eps, toffolis_per_step, gamma, confidence=0.99)` returning the total
Toffoli count of phase estimation: walk steps times Toffolis per step times the number of runs $R$,
where $R$ is the smallest integer with $1 - (1-\gamma)^R \ge$ `confidence` ($R = 1$ if $\gamma = 1$).

```python starter
import math

def total_toffolis(lam, eps, toffolis_per_step, gamma, confidence=0.99):
    pass
```

```python tests
assert total_toffolis(700, 0.5, 1000, 1.0) == 2200 * 1000
assert total_toffolis(700, 0.5, 1000, 0.49) == 2200 * 1000 * 7
big = total_toffolis(700, 0.5, 1000, 1e-4)
assert 46000 * 2.2e6 < big < 46100 * 2.2e6
```

:::hint
Reuse the run-count formula from lesson 3: $R = \lceil\ln(1-\text{confidence})/\ln(1-\gamma)\rceil$,
using `math.log1p(-gamma)`.
:::

:::solution
```python
import math

def total_toffolis(lam, eps, toffolis_per_step, gamma, confidence=0.99):
    steps = math.ceil(math.pi * lam / (2 * eps))
    runs = 1 if gamma >= 1 else math.ceil(math.log(1 - confidence) / math.log1p(-gamma))
    return steps * toffolis_per_step * runs
```
The overlap enters linearly, exactly like the precision and $\lambda$. Amplitude amplification would
replace $1/\gamma$ by about $1/\sqrt\gamma$, at the cost of one long coherent run instead of many
short ones; whether that is better depends on the error budget per run.
:::
:::

:::exercise [hard] Build a qubitization walk operator
Write `walk_eigenphases(terms)` that takes a list of `(coefficient, pauli_string)` pairs on $n$
qubits, with the number of terms a power of two, builds PREPARE, SELECT and the walk operator
$W = (2|0\rangle\langle0|\otimes I - I)\,\mathrm{PREPARE}^\dagger\,\mathrm{SELECT}\,\mathrm{PREPARE}$ as dense
matrices, and returns `(lam, phases)`: the 1-norm and the sorted array of $|\arg|$ of all eigenvalues
of $W$.

```python starter
import numpy as np
from functools import reduce

def walk_eigenphases(terms):
    pass
```

```python tests
import numpy as np
terms = [(0.7, "ZI"), (-0.4, "IZ"), (0.25, "XX"), (-0.15, "YY")]
lam, ph = walk_eigenphases(terms)
assert abs(lam - 1.5) < 1e-12
P = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]), "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
H = sum(c * np.kron(P[s[0]], P[s[1]]) for c, s in terms)
for E in np.linalg.eigvalsh(H):
    assert np.min(np.abs(ph - np.arccos(E / lam))) < 1e-8, f"missing phase for E = {E}"
assert len(ph) == 16
```

:::hint
PREPARE only needs the right first column; the QR trick in the lesson builds a full unitary from it.
SELECT is block-diagonal: $\sum_j |j\rangle\langle j|\otimes\mathrm{sign}(\alpha_j)P_j$. The reflection
is $+1$ on the ancilla's $|0\rangle$ block and $-1$ elsewhere.
:::

:::solution
```python
import numpy as np
from functools import reduce

def walk_eigenphases(terms):
    P = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
         "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
    pauli = lambda s: reduce(np.kron, [P[c] for c in s])
    L, n = len(terms), len(terms[0][1])
    D = 2 ** n
    lam = sum(abs(c) for c, _ in terms)
    v = np.sqrt([abs(c) / lam for c, _ in terms])
    M = np.eye(L); M[:, 0] = v
    Qm, Rm = np.linalg.qr(M)
    prep = np.kron(Qm * np.sign(Rm[0, 0]), np.eye(D))
    sel = sum(np.kron(np.outer(np.eye(L)[j], np.eye(L)[j]), np.sign(c) * pauli(s))
              for j, (c, s) in enumerate(terms))
    U = prep.conj().T @ sel @ prep
    R = np.eye(L * D); R[D:, D:] *= -1
    W = R @ U
    return lam, np.sort(np.abs(np.angle(np.linalg.eigvals(W))))
```
The block encoding normalises $H$ by $\lambda$, so the eigenphases $\arccos(E/\lambda)$ squeeze the
spectrum into $[0, \pi]$; the smaller $\lambda$, the more spread out the phases and the fewer walk steps
phase estimation needs. The extra phases $0$ and $\pi$ come from states orthogonal to the ancilla's
$|0\rangle$ and are never reached when you start from $|0\rangle|\psi\rangle$.
:::
:::

:::exercise [hard] Reaction-limited time and a sensitivity table
Extend the lesson's model: write `estimate(n_logical, n_toffoli, p=1e-3, cycle_s=1e-6, reaction_s=1e-5, budget=0.01)`
where each Toffoli takes $\max(d\cdot\text{cycle\_s},\ \text{reaction\_s})$ seconds (the decoder must
react before the next magic-state correction), the number of cycles is the run time divided by
`cycle_s`, and everything else is as in the lesson (routing 2, $A = 0.1$, $p_{\text{th}} = 0.01$,
5 factories of 50 tiles, `patches = ceil(2 * n_logical)`). Return a dict with `distance`,
`physical_qubits` and `hours`.

```python starter
import math

def estimate(n_logical, n_toffoli, p=1e-3, cycle_s=1e-6, reaction_s=1e-5, budget=0.01):
    pass
```

```python tests
r = estimate(250, 2.2e6)
assert r["distance"] == 23, r
assert abs(r["hours"] - 2.2e6 * 23e-6 / 3600) < 1e-9, "here d * cycle (23 us) exceeds the reaction time"
r2 = estimate(250, 2.2e6, cycle_s=1e-7)
assert abs(r2["hours"] - 2.2e6 * 1e-5 / 3600) < 1e-9, "fast cycles: reaction-limited"
assert r2["distance"] >= r["distance"], "more cycles in the same time can only need a larger distance"
r3 = estimate(6189, 2.62e9)
assert r3["distance"] == 33 and 26e6 < r3["physical_qubits"] < 29e6
```

:::hint
Compute the time per Toffoli inside the loop over $d$, then `cycles = n_toffoli * t_tof / cycle_s`.
With faster cycles the run is no faster (reaction-limited), but it contains more cycles, so memory
errors accumulate more and the distance may rise.
:::

:::solution
```python
import math

def estimate(n_logical, n_toffoli, p=1e-3, cycle_s=1e-6, reaction_s=1e-5, budget=0.01):
    A, p_th, routing, factories, factory_tiles = 0.1, 0.01, 2.0, 5, 50
    patches = math.ceil(routing * n_logical)
    d = 3
    while True:
        t_tof = max(d * cycle_s, reaction_s)
        cycles = n_toffoli * t_tof / cycle_s
        fail = patches * cycles * A * (p / p_th) ** ((d + 1) / 2)
        if fail <= budget:
            break
        d += 2
    tiles = patches + factories * factory_tiles
    return {"distance": d, "physical_qubits": tiles * 2 * d * d, "hours": n_toffoli * t_tof / 3600}
```
With microsecond cycles the run is limited by lattice surgery ($d$ cycles per Toffoli); with ten times
faster cycles it becomes limited by the $10\,\mu$s reaction time, so the speed-up stalls. This is why
the published factoring estimates treat decoder latency as a first-class hardware parameter, and why
neutral-atom and trapped-ion platforms, with millisecond-scale cycles, face run times hundreds of times
longer for the same circuit unless they exploit their connectivity (for example with transversal gates
or qLDPC codes) to do more per cycle.
:::
:::

:::summary
- A resource estimate stacks models: algorithm ($Q$, non-Clifford count, precision, overlap), compilation, error correction ($d$, patches, cycles), magic-state factories, and hardware ($p$, cycle time, reaction time).
- Qubitization encodes $H/\lambda$ in a block; the walk operator has eigenphases $\pm\arccos(E_k/\lambda)$, so phase estimation needs about $\pi\lambda/(2\varepsilon)$ steps: $\lambda$ is the cost driver.
- A transparent surface-code model ($2d^2$ qubits per patch, $d$ cycles per Toffoli, error $A(p/p_{\text{th}})^{(d+1)/2}$, explicit budget) reproduces published factoring estimates to within a factor of a few.
- Sensitivity matters more than headlines: physical error rate, reaction time, precision and initial-state overlap can each move the answer by orders of magnitude.
- Quadratic speedups struggle: break-even size scales as $(P t_q/t_c)^2$, giving run times of days or more against parallel classical hardware.
- Good estimates trace every number to a stated assumption and report a sensitivity table.
:::
