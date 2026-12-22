---
title: "Surface codes and logical qubits"
minutes: 150
objectives:
  - "Construct the rotated surface code, its stabilisers, logical operators and distance, and simulate a distance-3 logical qubit as a state vector"
  - "Treat decoding as a classical inference problem and estimate a code-capacity threshold by Monte Carlo"
  - "Use the error-suppression factor $\\Lambda$ to read and critically assess recent below-threshold experiments"
  - "Explain how logical gates are built from lattice surgery and magic states, and what they cost"
  - "Name the open problems in practical fault tolerance (decoding speed, correlated errors, qLDPC codes, magic-state cost) with a concrete lead for each"
---

In lesson 7 of the previous module you met the threshold theorem: if physical error rates are below a
constant, adding qubits makes a logical qubit better without limit. For twenty-five years this was a
theorem about an idealised machine. Then, in a paper posted in 2024 and published in 2025, a
superconducting-qubit experiment reported surface-code memories of distance 3, 5 and 7 whose logical
error per cycle fell by a factor of about 2.1 each time the distance grew by two, with the distance-7
logical qubit outliving the best physical qubit on the chip. Is that the end of the story, or the
start? To judge such a claim you need to know exactly what a surface code is, how its errors are
decoded, what "below threshold" means for a real device, and what it still costs to *compute* with
logical qubits rather than merely store them. That is this lesson.

## The rotated surface code

Kitaev's **toric code** ("Fault-tolerant quantum computation by anyons", 1997, published 2003) places
qubits on the edges of a square lattice on a torus. Bravyi and Kitaev ("Quantum codes on a lattice
with boundary", 1998) showed that the same idea works on a flat patch with boundaries, and the version
used in experiments today is the **rotated surface code**: $d \times d$ data qubits on a grid, with a
four-qubit check on every face of the grid, coloured like a chessboard, plus two-qubit checks on the
boundary.

```text
      X           X-type checks: X on each corner qubit
   o --- o --- o     Z-type checks: Z on each corner qubit
   |  X  |  Z  |     The top and bottom edges carry X-type half-checks,
   o --- o --- o     the left and right edges Z-type half-checks.
 Z |  Z  |  X  | Z
   o --- o --- o     o = data qubit (d = 3 shown)
         X
```

:::definition Rotated surface code
For odd distance $d$, the **rotated surface code** has $n = d^2$ data qubits, $(d^2-1)/2$ $X$-type
and $(d^2-1)/2$ $Z$-type stabiliser generators, and so $k = d^2 - (d^2 - 1) = 1$ logical qubit. A
**logical $\bar Z$** is $Z$ on every qubit of a row joining the two $X$-type boundaries; a **logical
$\bar X$** is $X$ on every qubit of a column joining the two $Z$-type boundaries. It is a
$[[d^2, 1, d]]$ code. With one **measure qubit** per check, a patch uses $2d^2 - 1$ physical qubits.
:::

Why is the distance $d$? A $Z$ string commutes with every $X$-type check only if it crosses each one
an even number of times. A string that starts and ends on the $X$-type boundaries (where a single $Z$
can leave the lattice through a two-qubit check without being seen) and crosses the whole patch is
undetectable and acts on the logical qubit; the shortest such string is a row of $d$ qubits. Every
shorter error has a non-empty **syndrome**, the set of checks that flip. Errors appear as pairs of
flipped checks at the ends of strings, so in the toric-code picture they are pairs of **anyons**, and
a logical error is an anyon dragged from one boundary to the other.

The code is popular for three reasons: every check involves at most four nearest neighbours on a
planar grid, which superconducting chips can wire; its threshold under realistic circuit noise is
about $1\%$, the highest of any well-studied code with local checks; and its decoding problem is a
graph problem that classical computers solve quickly.

Let us build a distance-3 patch as a state vector. We use the convention of the previous module:
qubit 0 is the leftmost (most significant) bit, and data qubit $(r, c)$ has index $rd + c$.

```python run
import numpy as np

def rotated_surface_code(d):
    """Return the X-type and Z-type checks of the distance-d rotated surface code."""
    q = lambda r, c: r * d + c
    xs, zs = [], []
    for i in range(-1, d):
        for j in range(-1, d):
            cells = [(r, c) for r in (i, i + 1) for c in (j, j + 1) if 0 <= r < d and 0 <= c < d]
            kind = "X" if (i + j) % 2 == 0 else "Z"
            if len(cells) == 4:
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
            elif len(cells) == 2 and (kind == "X") == (i in (-1, d - 1)):
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
    return xs, zs

d, n = 3, 9
xs, zs = rotated_surface_code(d)
print("X checks:", xs)
print("Z checks:", zs)
idx = np.arange(2 ** n)
def apply_x(psi, qubits):
    return psi[idx ^ sum(1 << (n - 1 - q) for q in qubits)]
def apply_z(psi, qubits):
    parity = sum((idx >> (n - 1 - q)) & 1 for q in qubits) % 2
    return psi * (1 - 2 * parity)

# |0_L>: project |000000000> onto the +1 eigenspace of every X check (it is already +1 for every Z check)
zero_L = np.zeros(2 ** n); zero_L[0] = 1
for s in xs:
    zero_L = (zero_L + apply_x(zero_L, s)) / 2
zero_L /= np.linalg.norm(zero_L)
ZL, XL = [0, 1, 2], [0, 3, 6]                    # top row and left column
one_L = apply_x(zero_L, XL)
print("basis states in |0_L>:", np.count_nonzero(zero_L))
print("all checks +1:", all(np.isclose(zero_L @ apply_x(zero_L, s), 1) for s in xs)
      and all(np.isclose(zero_L @ apply_z(zero_L, s), 1) for s in zs))
print("<Z_L> on |0_L>, |1_L>:", round(float(zero_L @ apply_z(zero_L, ZL)), 6), round(float(one_L @ apply_z(one_L, ZL)), 6))

# encode 0.6|0_L> + 0.8|1_L>, apply a random one-qubit Pauli, measure checks, correct with a lookup table
code = 0.6 * zero_L + 0.8 * one_L
fix_x = {tuple(-1 if q in s else 1 for s in zs): q for q in range(n)}   # Z checks see X errors
fix_z = {tuple(-1 if q in s else 1 for s in xs): q for q in range(n)}   # X checks see Z errors
rng = np.random.default_rng(1)
for _ in range(5):
    q, P = int(rng.integers(n)), "XYZ"[rng.integers(3)]
    bad = code
    if P in "XY": bad = apply_x(bad, [q])
    if P in "YZ": bad = apply_z(bad, [q])
    sz = tuple(int(round(bad @ apply_z(bad, s))) for s in zs)
    sx = tuple(int(round(bad @ apply_x(bad, s))) for s in xs)
    fixed = bad
    if sz in fix_x: fixed = apply_x(fixed, [fix_x[sz]])
    if sx in fix_z: fixed = apply_z(fixed, [fix_z[sx]])
    print(f"{P} on qubit {q}: Z-check syndrome {sz}, X-check syndrome {sx}, fidelity after correction {abs(code @ fixed) ** 2:.6f}")
```

Notice something in the lookup table: qubits 1 and 2 have the *same* $X$-error syndrome (both sit
only in the $Z$ check `[1, 2, 4, 5]`), so the dictionary keeps just one of them. That is not a bug:
$X_1X_2$ is the boundary stabiliser `[1, 2]`, so correcting the wrong one of the two leaves a
stabiliser behind, which does nothing to the code space. The surface code is **degenerate**, and
good decoders exploit this.

## Decoding is classical inference

Each round, the machine measures every check and hands a classical computer a bit string. The
**decoder** must guess a correction whose product with the true error is a stabiliser (success)
rather than a logical operator (failure). Since $X$ and $Z$ errors are detected by different checks,
the surface code splits into two independent problems, and for each one:

* the syndrome marks the endpoints of error strings;
* a **minimum-weight** decoder pairs the flagged checks (or a check with a boundary) using the
  fewest total edges. With measurement errors included, the pairing happens in a 3D space-time graph,
  and the standard tool is **minimum-weight perfect matching** (MWPM), solved by Edmonds' blossom
  algorithm;
* a **maximum-likelihood** decoder instead asks which *class* of corrections (corrections that differ
  by stabilisers count as one) is most probable. It is optimal but generally expensive.

Dennis, Kitaev, Landahl and Preskill ("Topological quantum memory", 2002) mapped optimal decoding
onto a random-bond Ising model. The phase transition of that model *is* the threshold, which gives a
precise meaning to the number, and they estimated about $10.3\%$ for independent bit flips with
perfect measurements decoded by matching (the optimal decoder does slightly better, close to
$11\%$). This idealised setting is called **code capacity** noise.

Let us measure a code-capacity threshold ourselves. For small codes we can afford a perfect
minimum-weight decoder: a breadth-first search over syndromes, where each step adds one flipped
qubit, finds the lightest error for every syndrome. We store only whether that correction flips the
logical $\bar Z$, which is all we need to score success.

```python run
import numpy as np

def rotated_surface_code(d):
    q = lambda r, c: r * d + c
    xs, zs = [], []
    for i in range(-1, d):
        for j in range(-1, d):
            cells = [(r, c) for r in (i, i + 1) for c in (j, j + 1) if 0 <= r < d and 0 <= c < d]
            kind = "X" if (i + j) % 2 == 0 else "Z"
            if len(cells) == 4:
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
            elif len(cells) == 2 and (kind == "X") == (i in (-1, d - 1)):
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
    return xs, zs

def lookup_decoder(d):
    """Minimum-weight decoder for X errors, built by breadth-first search over syndromes."""
    _, zs = rotated_surface_code(d)
    n, m = d * d, len(zs)
    H = np.zeros((m, n), dtype=np.int64)
    for i, s in enumerate(zs):
        H[i, s] = 1
    col = [int(sum(int(H[i, q]) << i for i in range(m))) for q in range(n)]
    zlog = np.zeros(n, dtype=np.int64); zlog[:d] = 1          # logical Z on the top row
    corr_par = -np.ones(2 ** m, dtype=np.int64); corr_par[0] = 0
    frontier = [0]
    while frontier:
        nxt = []
        for s in frontier:
            for q in range(n):
                t = s ^ col[q]
                if corr_par[t] < 0:
                    corr_par[t] = corr_par[s] ^ zlog[q]
                    nxt.append(t)
        frontier = nxt
    return H, zlog, corr_par

rng = np.random.default_rng(7)
shots = 200_000
decoders = {d: lookup_decoder(d) for d in (3, 5)}
print("   p      p_L(d=3)  p_L(d=5)")
for p in (0.03, 0.06, 0.09, 0.12, 0.15):
    row = f" {p:.2f}"
    for d in (3, 5):
        H, zlog, corr_par = decoders[d]
        err = (rng.random((shots, d * d)) < p).astype(np.int64)
        s = ((err @ H.T) % 2) @ (1 << np.arange(H.shape[0]))
        fail = ((err @ zlog) % 2) != corr_par[s]
        row += f"   {fail.mean():.5f}"
    print(row)
```

Below about $9\%$ the distance-5 code wins, above it the distance-3 code wins: the curves cross near
the threshold of this decoder for these small sizes. (Crossings of small codes drift as $d$ grows; a
careful threshold study uses several distances and a finite-size scaling fit.) The lookup table needs
$2^{(d^2-1)/2}$ entries, so it stops being possible beyond $d = 5$. Real experiments use matching
(PyMatching, described by Higgott in "PyMatching: a Python package for decoding quantum codes with
minimum-weight perfect matching", 2022, and made far faster in Higgott and Gidney's "Sparse Blossom",
2023), union-find (Delfosse and Nickerson, "Almost-linear time decoding algorithm for topological
codes", 2021), belief propagation, tensor-network decoders, or neural networks.

:::note Status check
* **Proved:** the surface code has a threshold under independent local noise; with a matching or
  union-find decoder, logical errors fall exponentially in $d$ below it.
* **Computed numerically (no closed form):** the threshold values, about $10$ to $11\%$ for code
  capacity, about $3\%$ with noisy measurements ("phenomenological" noise), and about $0.5$ to $1\%$
  for full circuit-level noise depending on the noise model and decoder.
:::

## From code capacity to real hardware: the $\Lambda$ factor

On hardware, checks are measured by circuits (four CNOT-type gates per check into a measure qubit),
and every gate, idle period, reset and measurement can fail. Syndrome measurement is therefore
repeated, typically $d$ times or more, and the decoder looks for changes of the syndrome between
rounds: **detection events**. A measurement error makes a pair of detection events in time, a data
error a pair in space, and matching runs on the 3D space-time graph. Two models of the outcome are
used everywhere.

Fowler, Mariantoni, Martinis and Cleland ("Surface codes: towards practical large-scale quantum
computation", 2012) popularised the heuristic
$$
\varepsilon_d \approx A\left(\frac{p}{p_{\text{th}}}\right)^{(d+1)/2},
$$
for the logical error per round $\varepsilon_d$ at physical error rate $p$. Experiments quote the
**error-suppression factor**
$$
\Lambda = \frac{\varepsilon_d}{\varepsilon_{d+2}} \approx \frac{p_{\text{th}}}{p},
$$
the factor gained by each step of two in distance. $\Lambda > 1$ means the device is below threshold
*for that experiment*; $\varepsilon_d \approx \varepsilon_3 / \Lambda^{(d-3)/2}$ extrapolates it.

The recent experimental history, with the caution it deserves:

* "Suppressing quantum errors by scaling a surface code logical qubit" (Nature, 2023), on a
  superconducting processor, reported a distance-5 logical error per cycle of about $2.91\%$ against
  about $3.03\%$ for distance 3: $\Lambda \approx 1.04$, just barely helping.
* Acharya and colleagues, "Quantum error correction below the surface code threshold" (posted 2024,
  Nature 2025), reported distances 3, 5 and 7 on a 105-qubit chip with $\Lambda \approx 2.1$, a
  distance-7 logical error of roughly $0.14\%$ per cycle, a logical lifetime about twice that of the
  best physical qubit, and real-time decoding at distance 5. This is the clearest **experimental
  demonstration** so far of exponential suppression with distance in a surface-code memory, but it
  is a *memory* experiment: no logical gates were performed on the protected qubit.
* Bluvstein and colleagues, "Logical quantum processor based on reconfigurable atom arrays" (Nature,
  2024), ran transversal logical gates on up to 48 logical qubits in neutral atoms, using
  surface-code and colour-code blocks among others; they reported improved logical performance with
  larger codes, though with post-selection and shallower error correction than a full memory
  experiment. Trapped-ion groups have reported smaller logical qubits with high-fidelity logical
  gates.

Treat numbers like these as reported results from single groups, not settled constants: they depend
on how errors are counted, whether data are post-selected, and which leakage and drift processes are
excluded. Read the methods section before quoting them.

:::example How far does $\Lambda$ take you?
**Problem.** A device has $\varepsilon_7 = 1.4\times10^{-3}$ per cycle and $\Lambda = 2.1$. A
computation needs $10^{6}$ logical qubit-cycles in total, and you want the whole run to fail with
probability below $1\%$. What distance do you need, and how many physical qubits per logical qubit?
What if $\Lambda$ could be raised to 4?

**Plan.** Total failure $\approx (\text{qubit-cycles})\times\varepsilon_d$, so we need
$\varepsilon_d \le 10^{-2}/10^{6} = 10^{-8}$. Extrapolate with $\varepsilon_d = \varepsilon_7/\Lambda^{(d-7)/2}$.

**Solution.**

1. We need $\Lambda^{(d-7)/2} \ge 1.4\times10^{-3}/10^{-8} = 1.4\times10^{5}$.
2. With $\Lambda = 2.1$: $(d-7)/2 \ge \ln(1.4\times10^5)/\ln 2.1 = 11.85/0.742 \approx 16.0$, so $d = 7 + 2\times16 = 39$.
3. Physical qubits per patch: $2d^2 - 1 = 3041$.
4. With $\Lambda = 4$: $(d-7)/2 \ge 11.85/1.386 = 8.55$, so 9 steps, $d = 25$, and $2d^2 - 1 = 1249$ qubits.

```python run
import math
def distance_needed(eps_ref, d_ref, Lam, target):
    steps = math.ceil(math.log(eps_ref / target) / math.log(Lam))
    return d_ref + 2 * max(steps, 0)
for Lam in (2.1, 3.0, 4.0, 10.0):
    d = distance_needed(1.4e-3, 7, Lam, 1e-8)
    print(f"Lambda = {Lam:4.1f}: d = {d:2d}, physical qubits per logical qubit = {2 * d * d - 1}")
```

**Check.** Doubling $\Lambda$ roughly halves the number of distance steps, and qubit count goes as
$d^2$, so improving physical error rates pays off quadratically in hardware. This is why the
experimental groups care more about raising $\Lambda$ than about adding qubits. The extrapolation
also assumes errors stay independent at large $d$; rare correlated events set a floor (see below).
:::

## Computing with logical qubits

A memory is not a computer. Logical gates on surface codes come in three kinds.

* **Pauli gates** are free: they are tracked in software (the **Pauli frame**) and never applied.
* **Clifford gates** (CNOT, $H$, $S$) are done by **lattice surgery** (Horsman, Fowler, Devitt and
  Van Meter, "Surface code quantum computing by lattice surgery", 2012): merging two patches by
  measuring joint checks along their boundary for $d$ rounds measures a logical $\bar Z\bar Z$ or
  $\bar X\bar X$, and two such measurements plus corrections make a CNOT. Each costs about $d$ code
  cycles. Litinski's "A Game of Surface Codes" (2019) turned layout and scheduling into a
  board-game-like accounting of tiles and time steps that resource estimates still use.
* **Non-Clifford gates** ($T$, or Toffoli) cannot be transversal in such a code (the Eastin-Knill
  theorem forbids a universal transversal set). Instead one prepares noisy **magic states** such as
  $|T\rangle = (|0\rangle + e^{i\pi/4}|1\rangle)/\sqrt2$, purifies them, and consumes one per $T$ gate by
  teleportation.

**Magic-state distillation** (Bravyi and Kitaev, "Universal quantum computation with ideal Clifford
gates and noisy ancillas", 2005) uses a quantum code to turn many noisy magic states into fewer better
ones. The workhorse **15-to-1** protocol takes 15 states with error $p$ and outputs one with error
about $35p^3$. More recently, Gidney, Shutty and Jones ("Magic state cultivation: growing T states as
cheap as CNOT gates", 2024) proposed growing a magic state inside a small code and checking it
repeatedly, which their simulations suggest could cost about as much as a lattice-surgery CNOT; this
is a **numerical proposal**, not yet demonstrated on hardware.

:::example How many rounds of distillation?
**Problem.** Raw magic states have error $p = 10^{-3}$. An algorithm uses $10^{9}$ $T$ gates and
can tolerate a total magic-state failure probability of $10^{-2}$. How many rounds of 15-to-1
distillation are needed, and how many raw states feed each output state?

**Plan.** Each round maps $p \mapsto 35p^3$. We need per-state error $\le 10^{-2}/10^{9} = 10^{-11}$.

**Solution.**

1. One round: $35\times(10^{-3})^3 = 3.5\times10^{-8}$. Not enough.
2. Two rounds: $35\times(3.5\times10^{-8})^3 \approx 1.5\times10^{-21}$. Far more than enough.
3. Raw states per output: $15^2 = 225$ for two rounds.

```python run
p, target, rounds = 1e-3, 1e-2 / 1e9, 0
while p > target:
    p = 35 * p ** 3
    rounds += 1
    print(f"after round {rounds}: output error {p:.2e}, raw states per output {15 ** rounds}")
```

**Check.** The overshoot after round two is huge, which is why practical factory designs mix levels
(for example a first level with a smaller code, or a 15-to-1 factory whose lower level uses a
smaller distance) to land just below the target. Most published resource estimates for chemistry and
factoring spend a large share of their qubits in such factories, a point we return to in lesson 4.
:::

## Beyond the surface code

The surface code's weakness is its rate: one logical qubit per $2d^2$ physical qubits.
Bravyi, Poulin and Terhal ("Tradeoffs for reliable quantum information storage in 2D systems", 2010)
**proved** that any code with local checks on a 2D grid obeys $kd^2 = O(n)$, so with only local
connections you cannot do much better. Escaping the bound needs long-range connections.

* **Quantum LDPC codes** keep each check small and each qubit in few checks, but allow
  non-local connections. Gottesman ("Fault-tolerant quantum computation with constant overhead",
  2014) proved that good enough LDPC codes give fault tolerance with constant qubit overhead; Panteleev
  and Kalachev ("Asymptotically good quantum and locally testable classical LDPC codes", 2022)
  **proved** that codes with $k$ and $d$ both proportional to $n$ exist. A practical family, the
  bivariate bicycle codes of Bravyi, Cross, Gambetta, Maslov, Rall and Yoder ("High-threshold and
  low-overhead fault-tolerant quantum memory", 2024), includes a $[[144, 12, 12]]$ code that their
  circuit-level simulations suggest protects 12 logical qubits with 288 physical qubits about as well
  as surface codes would with roughly ten times as many. The price is two layers of longer-range
  couplers and harder logical gates; hardware demonstrations are at an early stage.
* **Bosonic codes** store a qubit in an oscillator. Cat qubits make bit flips exponentially rare in
  hardware, so the outer code only fights phase flips (a repetition code can suffice), and GKP states
  (Gottesman, Kitaev and Preskill, "Encoding a qubit in an oscillator", 2001) correct small
  displacements. Several groups have reported logical memories beyond the break-even point of their
  best physical encodings; how these concatenate at scale is an active question.

Two practical issues dominate current research. **Decoding speed**: a superconducting code cycle
takes about $1\,\mu$s, so the decoder must keep up in real time, or a backlog grows without bound,
and logical $T$ gates must wait for decoded results (the **reaction time**). **Correlated errors**:
McEwen and colleagues ("Resolving catastrophic error bursts from cosmic rays in large arrays of
superconducting qubits", 2022) showed that radiation can briefly raise error rates across a whole
chip, and qubits can **leak** out of the $\{|0\rangle, |1\rangle\}$ subspace. Neither is in the
independent-noise model behind the threshold theorem, and both set floors on the logical error that
extrapolations ignore.

:::warning Common mistakes
1. **Calling a memory a computer.** "Below threshold" results so far concern storing a logical
   qubit. Logical gates, especially non-Clifford ones, have their own (higher) error budgets.
2. **Comparing per-cycle and per-operation errors.** A logical error "per cycle" multiplies by the
   number of cycles a gate takes (about $d$ for lattice surgery). Always convert to the same unit.
3. **Extrapolating $\Lambda$ forever.** $\Lambda$ is measured over a small range of $d$; leakage,
   cosmic rays and drift can bend the curve. Quote the measured range.
4. **Counting only data qubits.** A distance-$d$ rotated patch needs $2d^2 - 1$ qubits including
   measure qubits, and a computation adds routing space and magic-state factories.
5. **Forgetting degeneracy.** Two corrections that differ by a stabiliser are equally good. Scoring a
   decoder by "did it find the exact error" undercounts its success.
6. **Mixing noise models.** A $10\%$ code-capacity threshold and a $1\%$ circuit-level threshold are
   different quantities; quoting the first for a device is a serious error.
:::

## Open problems and leads

| Problem | Status | Lead |
|---|---|---|
| Real-time decoding at large distance with correlated (space-time and $Y$-type) errors | open; active engineering | Write a Stim circuit ("Stim: a fast stabilizer circuit simulator", Gidney, 2021) for a $d = 5$ memory, decode with PyMatching, then add a correlated-error correction step and measure the gain |
| Fault tolerance with qLDPC codes: logical gates, layouts, decoders | constant overhead **proved** asymptotically; practical schemes **open** | Reproduce the bivariate bicycle code's parameters from its polynomial description, then decode it with belief propagation plus ordered statistics (the BP+OSD method) |
| Cheapest magic states | cultivation **proposed** (2024) with simulations; not yet demonstrated | Re-derive the 15-to-1 error $35p^3$ by enumerating weight-3 failure patterns of the 15-qubit code, then read the cultivation paper's cost tables |
| Leakage and burst errors at scale | demonstrated as a problem; mitigation **open** | Add a leakage state to a small Monte Carlo model and test how often a leaked qubit causes a logical error with and without leakage-reduction steps |
| Threshold and $\Lambda$ under realistic, non-Pauli noise (coherent errors, drift) | partly understood; **open** in general | Simulate a distance-3 code with small coherent over-rotations as a density matrix (lesson 6 of the previous module) and compare with the Pauli-twirled model |

:::quiz Quick check
- q: 'How many physical qubits (data plus measure) does a distance-9 rotated surface-code patch use?'
  options: ['161', '81', '162', '80']
  answer: A
  solution: |
    1. Data qubits: $d^2 = 81$. Checks: $d^2 - 1 = 80$, one measure qubit each.
    2. Total $81 + 80 = 161 = 2d^2 - 1$: **A**.
    3. B counts only data qubits; C double-counts by one; D counts only measure qubits.
- q: 'An experiment reports $\varepsilon_3 = 0.6\%$ and $\varepsilon_5 = 0.3\%$ per cycle. Which statements follow? Select all that apply.'
  type: multi
  options: ['$\Lambda \approx 2$', 'The device is below threshold for this experiment', 'Assuming the trend holds, $\varepsilon_7 \approx 0.15\%$', 'Logical gates on these qubits will also have error $0.3\%$']
  answer: [A, B, C]
  solution: |
    1. $\Lambda = \varepsilon_3/\varepsilon_5 = 2$: **A**.
    2. $\Lambda > 1$ means larger codes help, which is what "below threshold" means operationally: **B**.
    3. Extrapolating one more step divides by $\Lambda$ again: $0.15\%$, **C**, with the caveat that it is an extrapolation.
    4. D is wrong: a memory error per cycle is not a gate error; lattice surgery takes about $d$ cycles and magic-state gates have their own errors.
- q: 'Why do two different minimum-weight corrections for the same syndrome sometimes give the same result?'
  options: ['They differ by a stabiliser, which acts trivially on the code space', 'Minimum-weight corrections are always unique', 'The decoder applies both', 'Because Pauli errors commute']
  answer: A
  solution: |
    1. If two corrections $C_1$, $C_2$ have the same syndrome, $C_1C_2$ commutes with every check.
    2. It is then either a stabiliser (harmless: the code is degenerate) or a logical operator (the two choices differ by a logical error).
    3. In the first case both give the same logical state: **A**. B is false (qubits 1 and 2 in the $d = 3$ code are an example), C is meaningless, and D is not the reason.
- q: 'Fifteen-to-one distillation maps error $p$ to about $35p^3$. Starting from $p = 10^{-2}$, what is the error after one round?'
  options: ['$3.5\times10^{-5}$', '$3.5\times10^{-4}$', '$10^{-6}$', '$3.5\times10^{-7}$']
  answer: A
  solution: |
    1. $p^3 = 10^{-6}$; times 35 gives $3.5\times10^{-5}$: **A**.
    2. Note the gain is only a factor of about 300 when $p$ is as high as $1\%$; distillation pays off far more at lower input error.
:::

## Exercises

:::exercise [easy] Counting qubits
Write `patch_qubits(d)` returning the number of physical qubits (data plus measure) of a distance-`d`
rotated surface-code patch, and `logical_per_million(d)` returning how many such patches fit in one
million physical qubits (rounded down), ignoring routing and factories.

```python starter
def patch_qubits(d):
    pass

def logical_per_million(d):
    pass
```

```python tests
assert patch_qubits(3) == 17, "d = 3 uses 9 data and 8 measure qubits"
assert patch_qubits(25) == 1249
assert logical_per_million(25) == 800
assert logical_per_million(3) == 58823
```

:::solution
```python
def patch_qubits(d):
    return 2 * d * d - 1

def logical_per_million(d):
    return 1_000_000 // patch_qubits(d)
```
A patch has $d^2$ data qubits and one measure qubit per check, and there are $d^2 - 1$ checks. At
$d = 25$, a million qubits hold only 800 logical qubits before any routing or magic-state factories,
which is why qLDPC codes are attractive.
:::
:::

:::exercise [easy] Reading $\Lambda$ from data
Write `suppression(eps)` that takes a list of logical errors per cycle for distances $3, 5, 7, \dots$
and returns the list of ratios $\Lambda_i = \varepsilon_{d_i}/\varepsilon_{d_{i+1}}$, and
`extrapolate(eps_last, Lam, steps)` returning the error after `steps` more distance steps of two.

```python starter
def suppression(eps):
    pass

def extrapolate(eps_last, Lam, steps):
    pass
```

```python tests
import math
r = suppression([3.0e-3, 1.4e-3, 0.65e-3])
assert len(r) == 2
assert math.isclose(r[0], 3.0 / 1.4) and math.isclose(r[1], 1.4 / 0.65)
assert math.isclose(extrapolate(1e-3, 2.0, 3), 1.25e-4)
assert extrapolate(1e-3, 2.0, 0) == 1e-3
```

:::solution
```python
def suppression(eps):
    return [eps[i] / eps[i + 1] for i in range(len(eps) - 1)]

def extrapolate(eps_last, Lam, steps):
    return eps_last / Lam ** steps
```
Each step of two in distance divides the logical error by $\Lambda$. Fitting a single $\Lambda$ to
several points (a straight line in $\log\varepsilon$ against $d$) is more robust than any one ratio.
:::
:::

:::exercise [medium] Syndromes over GF(2)
Using `rotated_surface_code(d)` from the lesson (copied into the starter), write
`x_error_syndrome(d, qubits)` returning a tuple of 0/1, one entry per $Z$-type check in the order the
function returns them, equal to 1 when the check overlaps the set `qubits` an odd number of times.

```python starter
def rotated_surface_code(d):
    q = lambda r, c: r * d + c
    xs, zs = [], []
    for i in range(-1, d):
        for j in range(-1, d):
            cells = [(r, c) for r in (i, i + 1) for c in (j, j + 1) if 0 <= r < d and 0 <= c < d]
            kind = "X" if (i + j) % 2 == 0 else "Z"
            if len(cells) == 4:
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
            elif len(cells) == 2 and (kind == "X") == (i in (-1, d - 1)):
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
    return xs, zs

def x_error_syndrome(d, qubits):
    pass
```

```python tests
assert x_error_syndrome(3, []) == (0, 0, 0, 0)
assert x_error_syndrome(3, [4]) == (0, 1, 1, 0), "the centre qubit sits in two Z checks"
assert x_error_syndrome(3, [1]) == x_error_syndrome(3, [2]), "a degenerate pair"
assert x_error_syndrome(3, [0, 3, 6]) == (0, 0, 0, 0), "logical X is invisible"
assert sum(x_error_syndrome(5, [12])) == 2
```

:::hint
For each $Z$ check, count how many of its qubits are in `qubits` and take the count modulo 2.
:::

:::solution
```python
def rotated_surface_code(d):
    q = lambda r, c: r * d + c
    xs, zs = [], []
    for i in range(-1, d):
        for j in range(-1, d):
            cells = [(r, c) for r in (i, i + 1) for c in (j, j + 1) if 0 <= r < d and 0 <= c < d]
            kind = "X" if (i + j) % 2 == 0 else "Z"
            if len(cells) == 4:
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
            elif len(cells) == 2 and (kind == "X") == (i in (-1, d - 1)):
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
    return xs, zs

def x_error_syndrome(d, qubits):
    _, zs = rotated_surface_code(d)
    errs = set(qubits)
    return tuple(sum(q in errs for q in check) % 2 for check in zs)
```
The syndrome is the product $He \bmod 2$ of the check matrix with the error vector. The left column
$\{0, 3, 6\}$ is a logical $\bar X$: it has an even overlap with every $Z$ check, so no check fires,
yet it flips the encoded qubit. That is exactly why the distance is the weight of the lightest such
operator.
:::
:::

:::exercise [medium] The distance you need
Using the heuristic $\varepsilon_d = A(p/p_{\text{th}})^{(d+1)/2}$, write
`min_distance(p, budget, qubit_cycles, A=0.1, p_th=0.01)` returning the smallest **odd** $d \ge 3$
such that `qubit_cycles * eps_d <= budget`. Return `None` if $p \ge p_{\text{th}}$.

```python starter
def min_distance(p, budget, qubit_cycles, A=0.1, p_th=0.01):
    pass
```

```python tests
assert min_distance(1e-3, 1e-2, 3e6) == 15
assert min_distance(1e-3, 1e-2, 3e12) == 27
assert min_distance(5e-4, 1e-2, 1e12) == 19
assert min_distance(2e-2, 1e-2, 1e6) is None
assert min_distance(1e-4, 0.5, 1) == 3
```

:::hint
Loop over $d = 3, 5, 7, \dots$ and stop at the first one that meets the budget. Guard against
$p \ge p_{\text{th}}$ first, or the loop never ends.
:::

:::solution
```python
def min_distance(p, budget, qubit_cycles, A=0.1, p_th=0.01):
    if p >= p_th:
        return None
    d = 3
    while qubit_cycles * A * (p / p_th) ** ((d + 1) / 2) > budget:
        d += 2
    return d
```
At $p = 10^{-3}$ each step of two in distance gains a factor $\Lambda = 10$; going from $3\times10^{6}$ to
$3\times10^{12}$ qubit-cycles costs six more steps ($d = 15 \to 27$). Halving $p$ to $5\times10^{-4}$ gives
$\Lambda = 20$: a $10^{12}$ qubit-cycle computation then needs $d = 19$ instead of about $25$, about 40 percent
fewer qubits per patch. Lower physical error is worth a lot of qubits.
:::
:::

:::exercise [hard] Exact logical failure of the $d = 3$ code
For code-capacity bit-flip noise and the breadth-first minimum-weight decoder of the lesson (given in
the starter), write `failure_counts(d)` that enumerates **every** $X$-error pattern on the $d^2$ data
qubits and returns a list `counts` where `counts[w]` is the number of weight-$w$ patterns that cause a
logical failure. Then write `exact_pL(counts, p)` returning
$\sum_w \text{counts}[w]\,p^w(1-p)^{n-w}$. Only $d = 3$ ($512$ patterns) is tested.

```python starter
import numpy as np

def rotated_surface_code(d):
    q = lambda r, c: r * d + c
    xs, zs = [], []
    for i in range(-1, d):
        for j in range(-1, d):
            cells = [(r, c) for r in (i, i + 1) for c in (j, j + 1) if 0 <= r < d and 0 <= c < d]
            kind = "X" if (i + j) % 2 == 0 else "Z"
            if len(cells) == 4:
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
            elif len(cells) == 2 and (kind == "X") == (i in (-1, d - 1)):
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
    return xs, zs

def lookup_decoder(d):
    _, zs = rotated_surface_code(d)
    n, m = d * d, len(zs)
    H = np.zeros((m, n), dtype=np.int64)
    for i, s in enumerate(zs):
        H[i, s] = 1
    col = [int(sum(int(H[i, q]) << i for i in range(m))) for q in range(n)]
    zlog = np.zeros(n, dtype=np.int64); zlog[:d] = 1
    corr_par = -np.ones(2 ** m, dtype=np.int64); corr_par[0] = 0
    frontier = [0]
    while frontier:
        nxt = []
        for s in frontier:
            for q in range(n):
                t = s ^ col[q]
                if corr_par[t] < 0:
                    corr_par[t] = corr_par[s] ^ zlog[q]
                    nxt.append(t)
        frontier = nxt
    return H, zlog, corr_par

def failure_counts(d):
    pass

def exact_pL(counts, p):
    pass
```

```python tests
c = failure_counts(3)
assert len(c) == 10
assert c[0] == 0 and c[1] == 0, "a distance-3 code corrects every single error"
assert c[2] == 18, f"expected 18 failing weight-2 patterns, got {c[2]}"
assert sum(c) == 256, "exactly half of all patterns fail (they pair up under logical X)"
assert abs(exact_pL(c, 0.01) - 0.0017310) < 1e-6
assert abs(exact_pL(c, 0.1) - 0.1196946) < 1e-6
```

:::hint
Loop over integers $e$ from $0$ to $2^9 - 1$, turn each into a 0/1 vector (qubit 0 as the most
significant bit, as in the lesson), compute its syndrome as an integer exactly as the Monte Carlo
cell does, and compare the error's logical parity with `corr_par[s]`. Why must exactly half of all
patterns fail? Pair each pattern with its product with a logical $\bar X$.
:::

:::solution
```python
import numpy as np

def rotated_surface_code(d):
    q = lambda r, c: r * d + c
    xs, zs = [], []
    for i in range(-1, d):
        for j in range(-1, d):
            cells = [(r, c) for r in (i, i + 1) for c in (j, j + 1) if 0 <= r < d and 0 <= c < d]
            kind = "X" if (i + j) % 2 == 0 else "Z"
            if len(cells) == 4:
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
            elif len(cells) == 2 and (kind == "X") == (i in (-1, d - 1)):
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
    return xs, zs

def lookup_decoder(d):
    _, zs = rotated_surface_code(d)
    n, m = d * d, len(zs)
    H = np.zeros((m, n), dtype=np.int64)
    for i, s in enumerate(zs):
        H[i, s] = 1
    col = [int(sum(int(H[i, q]) << i for i in range(m))) for q in range(n)]
    zlog = np.zeros(n, dtype=np.int64); zlog[:d] = 1
    corr_par = -np.ones(2 ** m, dtype=np.int64); corr_par[0] = 0
    frontier = [0]
    while frontier:
        nxt = []
        for s in frontier:
            for q in range(n):
                t = s ^ col[q]
                if corr_par[t] < 0:
                    corr_par[t] = corr_par[s] ^ zlog[q]
                    nxt.append(t)
        frontier = nxt
    return H, zlog, corr_par

def failure_counts(d):
    H, zlog, corr_par = lookup_decoder(d)
    n, m = d * d, H.shape[0]
    weights = 1 << np.arange(m)
    counts = [0] * (n + 1)
    for e in range(2 ** n):
        err = np.array([(e >> (n - 1 - q)) & 1 for q in range(n)])
        s = int(((H @ err) % 2) @ weights)
        if (err @ zlog) % 2 != corr_par[s]:
            counts[int(err.sum())] += 1
    return counts

def exact_pL(counts, p):
    n = len(counts) - 1
    return sum(k * p ** w * (1 - p) ** (n - w) for w, k in enumerate(counts))
```
The leading term $18p^2$ says how a distance-3 code fails: 18 of the 36 weight-2 patterns are
completed by the decoder into a weight-3 logical operator. For small $p$, $p_L \approx 18p^2$, so the
code beats a bare qubit when $18p^2 < p$, roughly $p < 5.5\%$; including higher orders, the exact
**pseudo-threshold** (where $p_L = p$) is about $7.5\%$. Exactly half of all patterns fail because
$e \mapsto e\bar X$ is a bijection that keeps the syndrome and flips the logical outcome. This exact
polynomial is how small-code results are checked against Monte Carlo.
:::
:::

:::exercise [hard] Pseudo-threshold by bisection
Using your `failure_counts` and `exact_pL` from the previous exercise (repeat the definitions, or copy
the solution), write `pseudo_threshold(counts)` returning the $p \in (0, 0.5)$ where
$p_L(p) = p$, to within $10^{-6}$, by bisection. Then explain in a comment why the pseudo-threshold of
a single small code is not the threshold of the code family.

```python starter
import numpy as np
# paste rotated_surface_code, lookup_decoder, failure_counts and exact_pL here

def pseudo_threshold(counts):
    pass
```

```python tests
c = failure_counts(3)
pt = pseudo_threshold(c)
assert 0.074 < pt < 0.077, f"pseudo-threshold should be about 0.0753, got {pt}"
assert abs(exact_pL(c, pt) - pt) < 1e-5
```

:::hint
For small $p$, $p_L(p) < p$; for $p$ near $0.5$ the code is worse than a bare qubit. Keep an interval
$[lo, hi]$ with $p_L(lo) < lo$ and $p_L(hi) \ge hi$, and halve it about 30 times.
:::

:::solution
```python
import numpy as np

def rotated_surface_code(d):
    q = lambda r, c: r * d + c
    xs, zs = [], []
    for i in range(-1, d):
        for j in range(-1, d):
            cells = [(r, c) for r in (i, i + 1) for c in (j, j + 1) if 0 <= r < d and 0 <= c < d]
            kind = "X" if (i + j) % 2 == 0 else "Z"
            if len(cells) == 4:
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
            elif len(cells) == 2 and (kind == "X") == (i in (-1, d - 1)):
                (xs if kind == "X" else zs).append([q(*rc) for rc in cells])
    return xs, zs

def lookup_decoder(d):
    _, zs = rotated_surface_code(d)
    n, m = d * d, len(zs)
    H = np.zeros((m, n), dtype=np.int64)
    for i, s in enumerate(zs):
        H[i, s] = 1
    col = [int(sum(int(H[i, q]) << i for i in range(m))) for q in range(n)]
    zlog = np.zeros(n, dtype=np.int64); zlog[:d] = 1
    corr_par = -np.ones(2 ** m, dtype=np.int64); corr_par[0] = 0
    frontier = [0]
    while frontier:
        nxt = []
        for s in frontier:
            for q in range(n):
                t = s ^ col[q]
                if corr_par[t] < 0:
                    corr_par[t] = corr_par[s] ^ zlog[q]
                    nxt.append(t)
        frontier = nxt
    return H, zlog, corr_par

def failure_counts(d):
    H, zlog, corr_par = lookup_decoder(d)
    n, m = d * d, H.shape[0]
    weights = 1 << np.arange(m)
    counts = [0] * (n + 1)
    for e in range(2 ** n):
        err = np.array([(e >> (n - 1 - q)) & 1 for q in range(n)])
        s = int(((H @ err) % 2) @ weights)
        if (err @ zlog) % 2 != corr_par[s]:
            counts[int(err.sum())] += 1
    return counts

def exact_pL(counts, p):
    n = len(counts) - 1
    return sum(k * p ** w * (1 - p) ** (n - w) for w, k in enumerate(counts))

def pseudo_threshold(counts):
    lo, hi = 1e-6, 0.5
    for _ in range(40):
        mid = (lo + hi) / 2
        if exact_pL(counts, mid) < mid:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
# The pseudo-threshold compares one code with a bare qubit. The threshold is the error rate below
# which p_L -> 0 as d -> infinity; it is where the curves of different d cross, found by
# finite-size scaling. Here the d = 3 pseudo-threshold (7.5%) is below the d = 3 / d = 5 crossing
# (about 9%) seen in the Monte Carlo, and both differ from the large-d value.
```
Bisection works because $p_L(p) - p$ changes sign exactly once on the interval. The distinction in
the comment matters when you read papers: experimental groups sometimes quote a "pseudo-threshold"
for one code, which says nothing directly about how larger codes will behave.
:::
:::

:::summary
- The rotated surface code is a $[[d^2, 1, d]]$ stabiliser code with weight-2 and weight-4 local checks, $2d^2 - 1$ physical qubits per patch, and logical operators that are strings crossing the patch.
- Decoding is classical inference on the syndrome (or, with repeated rounds, on detection events in space-time); minimum-weight matching is the standard, and degeneracy means corrections that differ by a stabiliser are equivalent.
- Thresholds are about $10\%$ for code capacity, about $3\%$ with measurement errors, and about $1\%$ for circuit noise: different numbers for different models.
- The suppression factor $\Lambda = \varepsilon_d/\varepsilon_{d+2} \approx p_{\text{th}}/p$ is the experimental figure of merit; a 2024-2025 report gives $\Lambda \approx 2.1$ up to $d = 7$ for a memory, not yet for logical computation.
- Clifford gates come from lattice surgery (about $d$ cycles each); $T$ or Toffoli gates need magic states, distilled (15-to-1: $p \to 35p^3$) or, as proposed in 2024, cultivated.
- Open fronts: real-time decoding, correlated errors and leakage, qLDPC codes that beat the 2D bound $kd^2 = O(n)$, and cheaper magic states.
:::
