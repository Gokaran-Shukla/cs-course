---
title: "Quantum error correction"
minutes: 115
objectives:
  - "Explain why quantum error correction is possible despite no-cloning, measurement collapse and continuous errors"
  - "Encode, diagnose and correct errors with the three-qubit bit-flip and phase-flip codes, and compute their logical error rates"
  - "Use the stabiliser formalism: generators, syndromes, logical operators and code distance $[[n,k,d]]$"
  - "Build and simulate the seven-qubit Steane code from the classical Hamming code"
  - "State the threshold theorem and explain how fault tolerance, the surface code and magic states make large computations possible"
---

Every quantum algorithm so far assumed perfect gates. Real two-qubit gates fail about once in a
thousand applications, and Shor's algorithm for a 2048-bit number needs billions of them. Classical
computers solve this with redundancy: store each bit three times and take a majority vote. For
qubits, every part of that recipe seems forbidden. You cannot copy an unknown state (no-cloning),
you cannot look at it to check it (measurement destroys superpositions), and errors are not just
flips but continuous drifts of amplitudes and phases. For a while in the early 1990s many physicists
believed large quantum computers were therefore impossible. Then in 1995 Peter Shor found a code
that protects a qubit against any error on one of nine qubits. This lesson shows how the three
obstacles dissolve, and how they lead to the threshold theorem, the reason a fault-tolerant quantum
computer is believed to be possible at all.

## The bit-flip code

Start with a toy noise model: each qubit independently suffers an $X$ (bit flip) with probability $p$. Classically you would store $0\to000$, $1\to111$. The quantum version
**encodes** the logical state $a|0\rangle + b|1\rangle$ as
$$
|\bar\psi\rangle = a|000\rangle + b|111\rangle ,
$$
with two CNOTs from the data qubit to two fresh $|0\rangle$ qubits. This is *not* cloning: $a|000\rangle + b|111\rangle \ne (a|0\rangle + b|1\rangle)^{\otimes3}$. The information is spread out
in the correlations, and no single qubit holds it.

**Diagnosing without looking.** If qubit 0 is flipped the state becomes $a|100\rangle + b|011\rangle$. Measuring the qubits directly would destroy $a$ and $b$. Instead measure only
two **parities**: $Z_0Z_1$ (do qubits 0 and 1 agree?) and $Z_1Z_2$. Each of the four possible states ($I$, $X_0$, $X_1$, $X_2$ applied to $|\bar\psi\rangle$) is an eigenstate of both
parities with a distinctive pair of eigenvalues:

| Error | $Z_0Z_1$ | $Z_1Z_2$ | Correction |
|---|---|---|---|
| none | $+1$ | $+1$ | none |
| $X_0$ | $-1$ | $+1$ | $X_0$ |
| $X_1$ | $-1$ | $-1$ | $X_1$ |
| $X_2$ | $+1$ | $-1$ | $X_2$ |

The pair of outcomes is the **syndrome**. Because both branches $a|\dots\rangle$ and $b|\dots\rangle$ give the same parities, the measurement reveals *which error happened* and nothing
about $a, b$, so the superposition survives. In a circuit, each parity is copied onto an **ancilla** qubit with two CNOTs, and the ancilla is measured.

**Logical error rate.** The code fails when two or three qubits flip (majority vote then picks the wrong side): $p_L = 3p^2(1-p) + p^3 = 3p^2 - 2p^3$. This beats the bare
qubit ($p_L < p$) exactly when $p < 1/2$, and for small $p$ it turns an error of order $p$ into one of order $p^2$.

```python run
import numpy as np

def encode(a, b):
    psi = np.zeros(8, dtype=complex); psi[0b000] = a; psi[0b111] = b
    return psi

def x_on(psi, q, n=3):
    """Apply X to qubit q (qubit 0 = most significant bit)."""
    idx = np.arange(2 ** n) ^ (1 << (n - 1 - q))
    return psi[idx]

def parity_eigen(psi, q1, q2, n=3):
    """Eigenvalue of Z_q1 Z_q2 on a state that is an eigenstate of it."""
    x = np.arange(2 ** n)
    z = (1 - 2 * ((x >> (n - 1 - q1)) & 1)) * (1 - 2 * ((x >> (n - 1 - q2)) & 1))
    return int(round(np.sum(np.abs(psi) ** 2 * z)))

table = {(1, 1): None, (-1, 1): 0, (-1, -1): 1, (1, -1): 2}
a, b = 0.6, 0.8j
for err in [None, 0, 1, 2]:
    psi = encode(a, b) if err is None else x_on(encode(a, b), err)
    s = (parity_eigen(psi, 0, 1), parity_eigen(psi, 1, 2))
    fix = table[s]
    fixed = psi if fix is None else x_on(psi, fix)
    print(f"error on qubit {err}: syndrome {s} -> flip qubit {fix};  recovered? {np.allclose(fixed, encode(a, b))}")

# Monte Carlo logical error rate
rng = np.random.default_rng(0)
for p in (0.01, 0.05, 0.1, 0.3):
    flips = rng.random((200000, 3)) < p
    fail = flips.sum(axis=1) >= 2
    print(f"p={p:.2f}: simulated p_L = {fail.mean():.5f},  3p^2 - 2p^3 = {3*p**2 - 2*p**3:.5f}")
```

## Phase flips, and why continuous errors become discrete

The bit-flip code is blind to a $Z$ error: $Z_0(a|000\rangle + b|111\rangle) = a|000\rangle - b|111\rangle$, a perfectly valid codeword with the wrong logical state. Since $HZH = X$, the cure is to
work in the Hadamard basis: the **phase-flip code** encodes $|0\rangle\to|{+}{+}{+}\rangle$, $|1\rangle\to|{-}{-}{-}\rangle$ and measures $X_0X_1$, $X_1X_2$. **Shor's nine-qubit code**
concatenates the two: encode with the phase-flip code, then encode each of its three qubits with the bit-flip code,
$$
|\bar0\rangle = \Big(\frac{|000\rangle + |111\rangle}{\sqrt2}\Big)^{\otimes3}, \qquad |\bar1\rangle = \Big(\frac{|000\rangle - |111\rangle}{\sqrt2}\Big)^{\otimes3},
$$
and corrects an $X$, a $Z$ or both on any one qubit.

Now the deep point. A real error is not a clean $X$ or $Z$: it might be a small over-rotation $e^{-i\epsilon X}$, or any $2\times2$ matrix $E$ acting on one qubit. But every such
matrix is a combination of Paulis, $E = e_0I + e_1X + e_2Y + e_3Z$. Applied to a codeword,
$$
E_q|\bar\psi\rangle = e_0|\bar\psi\rangle + e_1X_q|\bar\psi\rangle + e_2Y_q|\bar\psi\rangle + e_3Z_q|\bar\psi\rangle ,
$$
a superposition of four states with *different syndromes*. Measuring the syndrome collapses this superposition onto **one** term, and the correction for that term
restores $|\bar\psi\rangle$ exactly. The measurement **discretises** the error. Correcting $X$ and $Z$ on a qubit automatically corrects every possible error on that qubit (since
$Y = iXZ$). This is why a finite set of Pauli errors is enough to reason about all noise, and why the Pauli noise channels of lesson 6 are the standard models.

```python run
import numpy as np
from scipy.linalg import expm

# A Shor-code demonstration would need 9 qubits; the bit-flip code shows discretisation already.
X = np.array([[0, 1], [1, 0]]); I2 = np.eye(2); Z = np.diag([1.0, -1.0])
def on(q, U):
    mats = [I2, I2, I2]; mats[q] = U
    return np.kron(np.kron(mats[0], mats[1]), mats[2])

code = np.zeros(8, dtype=complex); code[0b000] = 0.6; code[0b111] = 0.8j
E = expm(-1j * 0.3 * X)                       # a continuous over-rotation on qubit 1
psi = on(1, E) @ code
P01 = [(np.eye(8) + s * on(0, Z) @ on(1, Z)) / 2 for s in (+1, -1)]
P12 = [(np.eye(8) + s * on(1, Z) @ on(2, Z)) / 2 for s in (+1, -1)]
print("syndrome outcome probabilities:")
for i, s1 in enumerate((+1, -1)):
    for j, s2 in enumerate((+1, -1)):
        branch = P12[j] @ P01[i] @ psi
        prob = np.vdot(branch, branch).real
        if prob > 1e-12:
            post = branch / np.sqrt(prob)
            fix = {(1, 1): np.eye(8), (-1, -1): on(1, X), (-1, 1): on(0, X), (1, -1): on(2, X)}[(s1, s2)]
            fid = abs(np.vdot(code, fix @ post)) ** 2
            print(f"  ({s1:+d}, {s2:+d}): probability {prob:.4f},  fidelity after correction = {fid:.6f}")
print("cos^2(0.3) =", round(np.cos(0.3) ** 2, 4), " sin^2(0.3) =", round(np.sin(0.3) ** 2, 4))
```

## The stabiliser formalism

Writing out codewords stops being practical at nine qubits. The **stabiliser formalism** (Gottesman, 1997) describes a code by the operators that leave it alone.

:::definition Stabiliser code
The **Pauli group** on $n$ qubits is the set of Pauli strings with phases $\pm1, \pm i$. A **stabiliser group** $\mathcal S$ is an abelian subgroup of the Pauli group not
containing $-I$, specified by $n-k$ independent **generators** $g_1, \dots, g_{n-k}$. The **code space** is $\{|\psi\rangle : g|\psi\rangle = |\psi\rangle\ \forall g\in\mathcal S\}$; it has dimension $2^k$,
so it stores $k$ logical qubits.
:::

For the bit-flip code, $\mathcal S$ is generated by $Z_0Z_1$ and $Z_1Z_2$: $n = 3$, two generators, $k = 1$. The formalism makes everything about the code a statement about
commutation, which you can check with the binary rule from lesson 4 (two Pauli strings commute iff they anticommute on an even number of positions):

* **Syndromes.** An error $E$ (a Pauli string) either commutes or anticommutes with each generator. If $Eg_i = -g_iE$, then $g_iE|\bar\psi\rangle = -E|\bar\psi\rangle$: the measurement of
  $g_i$ gives $-1$. The syndrome is the bit vector of anticommutations, $s_i = [E \text{ anticommutes with } g_i]$.
* **Harmless errors.** If $E\in\mathcal S$ it does nothing to codewords at all.
* **Logical operators.** Paulis that commute with every generator but are not in $\mathcal S$ have zero syndrome yet change the encoded state: they are the **logical
  operators** $\bar X, \bar Z$, and an undetected logical operator is a logical error.
* **Distance.** The **distance** $d$ is the minimum weight (number of non-identity factors) of a logical operator. A code with distance $d$ detects any error of weight
  below $d$ and corrects any error of weight up to $t = \lfloor(d-1)/2\rfloor$. Such a code is called $[[n, k, d]]$.

:::theorem Knill-Laflamme conditions
A code with projector $P$ can correct a set of errors $\{E_a\}$ if and only if $PE_a^\dagger E_bP = c_{ab}P$ for some Hermitian matrix of numbers $c_{ab}$.
For stabiliser codes and Pauli errors this says: for every pair, $E_a^\dagger E_b$ is either in $\mathcal S$ (harmless) or anticommutes with some generator (detectable).
:::

The condition explains why distance $d$ corrects $\lfloor(d-1)/2\rfloor$ errors: if $E_a, E_b$ have weight at most $t$, then $E_a^\dagger E_b$ has weight at most $2t < d$, so it cannot be a
logical operator. Different errors either produce different syndromes or act identically on the code space (the code is then called **degenerate**).

In a computer, a Pauli string on $n$ qubits is stored as two bit vectors $(x|z)$ (an $X$ factor sets $x_q$, a $Z$ factor sets $z_q$, $Y$ sets both). Two strings $(x|z)$ and
$(x'|z')$ anticommute exactly when the **symplectic product** $x\cdot z' + z\cdot x' \bmod 2$ is 1. Syndromes are then a matrix-vector product over GF(2), which is how
real decoders work.

## The Steane code

The classical **Hamming code** $[7, 4, 3]$ protects 4 bits with 3 parity checks given by the matrix
$$
H_{\text{Ham}} = \begin{pmatrix}0&0&0&1&1&1&1\\0&1&1&0&0&1&1\\1&0&1&0&1&0&1\end{pmatrix},
$$
whose column $j$ is the binary representation of $j+1$. If bit $j$ is flipped, the syndrome $H_{\text{Ham}}e$ is column $j$: it literally spells out the position of the error in
binary. The **Steane code** (1996) uses this matrix twice: three $X$-type generators $X^{h}$ and three $Z$-type generators $Z^{h}$, one per row $h$ of $H_{\text{Ham}}$:
$$
\begin{aligned}
g_1 &= IIIXXXX, & g_2 &= IXXIIXX, & g_3 &= XIXIXIX,\\
g_4 &= IIIZZZZ, & g_5 &= IZZIIZZ, & g_6 &= ZIZIZIZ .
\end{aligned}
$$
$X$-type and $Z$-type generators commute because any two rows of $H_{\text{Ham}}$ overlap in an even number of positions (the Hamming code contains its own dual). Six generators on
seven qubits leave $k = 1$. The logical operators can be taken as $\bar X = X^{\otimes7}$ and $\bar Z = Z^{\otimes7}$ (they commute with every generator because every row has even
weight, and they anticommute with each other because 7 is odd); their minimum-weight equivalents have weight 3, so $d = 3$: a $[[7,1,3]]$ code. This construction from
two classical codes is the **CSS construction** (Calderbank, Shor and Steane).

**Decoding** splits into two classical problems. A $Z$ error on qubit $j$ anticommutes with the $X$-type generators exactly at the rows where column $j$ of $H_{\text{Ham}}$ has a 1,
so the $X$-type syndrome is the binary number $j+1$. Likewise the $Z$-type syndrome locates an $X$ error. A $Y$ error triggers both, at the same position.

The Steane code has a property the Shor code lacks: logical $H$, $S$ and CNOT are **transversal**, meaning they are applied qubit by qubit ($\bar H = H^{\otimes7}$, and a logical CNOT is
seven CNOTs between corresponding qubits of two code blocks). A transversal gate cannot spread one error to two qubits in the same block, which is the key to fault tolerance.

```python run
import numpy as np
from functools import reduce

P = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
     "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
def mat(s):
    return reduce(np.kron, [P[c] for c in s])

HAM = ["0001111", "0110011", "1010101"]
gens = ["".join("X" if b == "1" else "I" for b in row) for row in HAM] + \
       ["".join("Z" if b == "1" else "I" for b in row) for row in HAM]
G = [mat(g) for g in gens]
print("generators:", gens)
print("all commute:", all(np.allclose(A @ B, B @ A) for A in G for B in G))

proj = reduce(lambda A, B: A @ B, [(np.eye(128) + g) / 2 for g in G])
print("code space dimension:", round(np.trace(proj).real))
zero = proj[:, 0] / np.linalg.norm(proj[:, 0])          # project |0000000> onto the code
one = mat("XXXXXXX") @ zero
a, b = 0.6, 0.8 * np.exp(0.7j)
logical = a * zero + b * one

def syndrome(psi):
    return tuple(int(round(np.vdot(psi, g @ psi).real)) for g in G)

def decode(s):
    """Return the correction (a Pauli string) for a syndrome tuple of +-1 values."""
    zpos = int("".join("1" if v == -1 else "0" for v in s[:3]), 2)   # X-type checks find Z errors
    xpos = int("".join("1" if v == -1 else "0" for v in s[3:]), 2)   # Z-type checks find X errors
    corr = ["I"] * 7
    if xpos: corr[xpos - 1] = "X"
    if zpos: corr[zpos - 1] = "Z" if corr[zpos - 1] == "I" else "Y"
    return "".join(corr)

ok = 0
for q in range(7):
    for e in "XYZ":
        err = "".join(e if k == q else "I" for k in range(7))
        damaged = mat(err) @ logical
        fixed = mat(decode(syndrome(damaged))) @ damaged
        ok += np.isclose(abs(np.vdot(logical, fixed)), 1)
print(f"single-qubit Pauli errors corrected: {ok} / 21")
err = "XIIIIIX"
damaged = mat(err) @ logical
fixed = mat(decode(syndrome(damaged))) @ damaged
print("two X errors (qubits 0 and 6): syndrome says", decode(syndrome(damaged)),
      " -> fidelity", round(abs(np.vdot(logical, fixed)) ** 2, 4), "(the state now carries a logical X)")
```

:::example Decoding a Steane syndrome by hand
**Problem.** The six Steane checks return $(g_1, \dots, g_6) = (+1, -1, -1, -1, +1, -1)$. Which error occurred, and what do you apply?

**Plan.** The first three ($X$-type) checks locate a $Z$ error; the last three ($Z$-type) locate an $X$ error. Read $-1$ as bit 1.

**Solution.**

1. $X$-type syndrome $(+1, -1, -1) \to 011_2 = 3$: a $Z$ error on qubit $3 - 1 = 2$.
2. $Z$-type syndrome $(-1, +1, -1) \to 101_2 = 5$: an $X$ error on qubit $5 - 1 = 4$.
3. Apply $Z_2X_4$. (Two different qubits: this is a weight-2 error, which a distance-3 code is *not* guaranteed to handle. Here it works because the $X$ and $Z$ parts are
   corrected independently: the Steane code corrects one $X$ error *and* one $Z$ error, even on different qubits.)

**Check.** Column 2 of $H_{\text{Ham}}$ is $(0,1,1)^T$, which matches rows 2 and 3 of the $X$-type checks; column 4 is $(1,0,1)^T$, matching rows 1 and 3 of the $Z$-type checks.
:::

## Fault tolerance and the threshold theorem

Error correction itself uses noisy gates and measurements. A careless syndrome circuit can turn one fault into two errors in the same block (for example a CNOT from a
faulty ancilla spreading an $X$ to two data qubits), which a distance-3 code cannot fix. **Fault-tolerant** circuits are designed so that any single fault causes at most one
error per block: transversal gates, carefully prepared ancilla states, and repeated syndrome measurements so that a measurement error is not mistaken for a data error.

**The threshold theorem.** Suppose a fault-tolerant scheme with a distance-3 code fails only when two faults occur in one cycle, so its logical error rate is at most
$p_L = cp^2$ for some constant $c$ that counts the pairs of fault locations. Now **concatenate**: encode each physical qubit of the code in another copy of the code. One level up,
the "physical" error rate is $cp^2$, so after $k$ levels
$$
p^{(k)} = \frac{1}{c}\,(cp)^{2^k} = p_{\text{th}}\Big(\frac{p}{p_{\text{th}}}\Big)^{2^k}, \qquad p_{\text{th}} = \frac1c .
$$
If $p < p_{\text{th}}$, the logical error rate falls **doubly exponentially** with $k$, while the size grows only exponentially ($7^k$ qubits for Steane). To run $T$ gates with total failure
probability $\epsilon$ you need $p^{(k)} \le \epsilon/T$, which takes $k = O(\log\log(T/\epsilon))$ levels: an overhead **polylogarithmic** in the size of the computation.

:::theorem Threshold theorem (Aharonov and Ben-Or; Knill, Laflamme and Zurek; Kitaev; 1996-1997)
If every gate, preparation and measurement fails with probability below a constant threshold $p_{\text{th}}$, and faults are local and not too correlated, then any quantum
circuit of $T$ gates can be simulated with failure probability $\epsilon$ using $O(T\,\mathrm{polylog}(T/\epsilon))$ noisy gates.
:::

Concatenated codes have thresholds around $10^{-5}$ to $10^{-4}$. The **surface code** does far better: qubits on a 2D grid, only nearest-neighbour four-qubit checks, a threshold near
$1\%$ under circuit-level noise, and a logical error rate scaling like $p_L \approx A(p/p_{\text{th}})^{(d+1)/2}$ with code distance $d$, using about $2d^2$ physical qubits per logical
qubit. In 2024 a superconducting-qubit experiment ran surface-code memories of distance 3, 5 and 7 and observed the logical error rate falling by roughly a factor of two
each time the distance increased by two: the first clear demonstration of operating below threshold.

**Universality and magic states.** No code has a universal set of transversal gates (the **Eastin-Knill theorem**). Codes like Steane and the surface code give the Clifford gates
($H$, $S$, CNOT) cheaply, but Clifford circuits alone are efficiently simulable classically (the Gottesman-Knill theorem, lesson 8). The missing $T$ gate is supplied by **magic
state distillation**: many noisy copies of $T|+\rangle$ are purified by a Clifford circuit into fewer, better copies, then consumed by gate teleportation. Magic states are a large part
of the cost in the resource estimates for Shor's algorithm (lesson 3).

:::aside Going deeper: beyond the surface code
Quantum low-density parity-check (qLDPC) codes encode many logical qubits per block with much lower overhead than the surface code, at the cost of long-range connections;
bivariate bicycle codes are a leading family. Bosonic codes (cat qubits, GKP states) store a qubit in an oscillator and suppress some errors in hardware. Decoding the surface
code fast enough (minimum-weight perfect matching, union-find, neural decoders) is itself a serious engineering problem: syndromes arrive every microsecond.
:::

:::warning Common mistakes
1. **Thinking encoding copies the state.** $a|000\rangle + b|111\rangle$ is one entangled state, not three copies; no-cloning is not violated.
2. **Measuring the data qubits instead of the stabilisers.** Measuring $Z_0$ collapses the code; measuring $Z_0Z_1$ does not, because every codeword branch has the same parity.
3. **Forgetting that the bit-flip code is not a quantum code by itself.** It has distance 1 against general errors: a single $Z$ is a logical error.
4. **Confusing $[n,k,d]$ and $[[n,k,d]]$.** Single brackets are classical codes (Hamming $[7,4,3]$); double brackets are quantum (Steane $[[7,1,3]]$).
5. **Counting physical error rate as logical.** A code only helps below threshold. Above it, adding more qubits makes things worse.
6. **Mixing up which checks find which errors.** $X$-type stabilisers detect $Z$ errors and $Z$-type stabilisers detect $X$ errors.
:::

:::quiz Quick check
- q: 'Why does measuring $Z_0Z_1$ on $a|000\rangle + b|111\rangle$ not destroy the encoded superposition?'
  options: ['Both branches have the same eigenvalue $+1$, so the measurement learns nothing about $a$ and $b$', 'Because $Z_0Z_1$ is unitary', 'Because the measurement is done on an ancilla that is never read', 'It does destroy it; that is why ancillas are reset']
  answer: A
  solution: |
    1. $Z_0Z_1|000\rangle = |000\rangle$ and $Z_0Z_1|111\rangle = (-1)^2|111\rangle = |111\rangle$.
    2. The state is an eigenstate with eigenvalue $+1$, so the measurement leaves it unchanged and reveals only the parity: **A**.
    3. C is wrong because the ancilla *is* read; that is the syndrome.
- q: 'A stabiliser code uses $n = 9$ qubits and $8$ independent generators. How many logical qubits does it encode?'
  options: ['1', '8', '9', '0']
  answer: A
  solution: |
    1. Each independent generator halves the space: $2^9/2^8 = 2$ dimensions, so $k = n - (\#\text{generators}) = 1$: **A**.
    2. This is the Shor code.
- q: 'Which statements about the Steane code are true? Select all that apply.'
  type: multi
  options: ['It is a $[[7,1,3]]$ code', 'It corrects any single-qubit error', 'Logical $H$ is $H^{\otimes7}$', 'It corrects any two-qubit error', 'Its $Z$-type syndrome gives the position of an $X$ error in binary']
  answer: [A, B, C, E]
  solution: |
    1. A, B: distance 3 corrects $\lfloor(3-1)/2\rfloor = 1$ arbitrary error.
    2. C: the CSS structure from a self-dual-containing Hamming code makes $H$ transversal.
    3. D: false; two $X$ errors give the syndrome of a third, and "correcting" it completes a logical $\bar X$.
    4. E: true; the syndrome is the column of the Hamming matrix, which is the position plus one in binary.
- q: 'A code family has $p_{\text{th}} = 1\%$ and $p_L \approx 0.1\,(p/p_{\text{th}})^{(d+1)/2}$. With $p = 0.1\%$, roughly what distance gives $p_L \approx 10^{-12}$?'
  options: ['$d \approx 21$', '$d \approx 3$', '$d \approx 7$', '$d \approx 101$']
  answer: A
  solution: |
    1. $p/p_{\text{th}} = 0.1$, so $p_L \approx 0.1\times10^{-(d+1)/2}$.
    2. $10^{-1-(d+1)/2} = 10^{-12}$ gives $(d+1)/2 = 11$, $d = 21$: **A**.
    3. About $2d^2 \approx 900$ physical qubits per logical qubit, which is where the large qubit counts in resource estimates come from.
:::

## Exercises

:::exercise [easy] The bit-flip syndrome
Write `syndrome(flips)` taking a list of three bits (1 = that qubit was flipped) and returning the pair $(s_{01}, s_{12})$ of parity-check *bits* (1 means the check reads $-1$),
and `correct(s)` returning the index of the qubit to flip, or `None`. Then check that every single flip is corrected.

```python starter
def syndrome(flips):
    # your code here
    pass

def correct(s):
    # your code here
    pass
```

```python tests
assert syndrome([0, 0, 0]) == (0, 0)
assert syndrome([1, 0, 0]) == (1, 0) and syndrome([0, 1, 0]) == (1, 1) and syndrome([0, 0, 1]) == (0, 1)
assert correct((0, 0)) is None and correct((1, 0)) == 0 and correct((1, 1)) == 1 and correct((0, 1)) == 2
assert syndrome([1, 1, 0]) == syndrome([0, 0, 1]), "two flips look like one flip elsewhere"
assert syndrome([1, 1, 1]) == (0, 0), "three flips are invisible: a logical error"
print("All tests passed!")
```

:::solution
```python
def syndrome(flips):
    return ((flips[0] + flips[1]) % 2, (flips[1] + flips[2]) % 2)

def correct(s):
    return {(0, 0): None, (1, 0): 0, (1, 1): 1, (0, 1): 2}[s]
```
Each check is the parity of two flip bits. The last two tests show the limits: a double flip produces the syndrome of the *other* single flip, so the "correction" completes a
triple flip, $X_0X_1X_2 = \bar X$, which is a logical error; and the triple flip itself is invisible.
:::
:::

:::exercise [easy] Repetition codes of any length
Write `logical_error_rate(p, n)` for the classical repetition code of odd length $n$ with majority decoding (failure when more than $n/2$ bits flip). Check that $n = 3$ gives
$3p^2 - 2p^3$, and find the crossover $p$ above which longer codes are worse.

```python starter
from math import comb

def logical_error_rate(p, n):
    # your code here
    pass
```

```python tests
import numpy as np
for p in (0.001, 0.05, 0.2, 0.49):
    assert np.isclose(logical_error_rate(p, 3), 3 * p**2 - 2 * p**3)
    assert logical_error_rate(p, 7) < logical_error_rate(p, 5) < logical_error_rate(p, 3) < p, "below 1/2, longer is better"
assert np.isclose(logical_error_rate(0.5, 9), 0.5), "at p = 1/2 the code is useless"
assert logical_error_rate(0.6, 9) > logical_error_rate(0.6, 3) > 0.6, "above 1/2, longer is worse"
print("All tests passed!")
```

:::solution
```python
from math import comb

def logical_error_rate(p, n):
    return sum(comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n // 2 + 1, n + 1))
```
For $p < 1/2$ the binomial tail beyond $n/2$ shrinks exponentially with $n$ (Chernoff), so adding redundancy helps; for $p > 1/2$ the majority is usually *wrong* and it hurts.
This crossover is the simplest **threshold**: $p_{\text{th}} = 1/2$ for code-capacity bit-flip noise with perfect majority votes. Realistic thresholds are much lower because the checks
themselves are noisy.
:::
:::

:::exercise [medium] Syndromes from Pauli strings
Write `syndrome_bits(error, generators)` returning a tuple with 1 for each generator that anticommutes with the Pauli string `error` and 0 otherwise, using only string
comparison (no matrices). Use it to confirm that the 21 single-qubit errors of the Steane code have 21 distinct non-zero syndromes.

```python starter
def syndrome_bits(error, generators):
    # your code here
    pass
```

```python tests
HAM = ["0001111", "0110011", "1010101"]
gens = ["".join("X" if b == "1" else "I" for b in r) for r in HAM] + ["".join("Z" if b == "1" else "I" for b in r) for r in HAM]
assert syndrome_bits("IIIIIII", gens) == (0,) * 6
assert syndrome_bits("ZIIIIII", gens) == (0, 0, 1, 0, 0, 0)
assert syndrome_bits("IIIIIIX", gens) == (0, 0, 0, 1, 1, 1)
singles = [("I" * q + e + "I" * (6 - q)) for q in range(7) for e in "XYZ"]
syn = {syndrome_bits(e, gens) for e in singles}
assert len(syn) == 21 and (0,) * 6 not in syn, "every single-qubit error has its own syndrome"
assert syndrome_bits("XXXXXXX", gens) == (0,) * 6, "logical X is invisible"
five = ["XZZXI", "IXZZX", "XIXZZ", "ZXIXZ"]
assert len({syndrome_bits("I" * q + e + "I" * (4 - q), five) for q in range(5) for e in "XYZ"}) == 15, "the 5-qubit code is perfect"
print("All tests passed!")
```

:::solution
```python
def syndrome_bits(error, generators):
    out = []
    for g in generators:
        anti = sum(1 for a, b in zip(error, g) if a != "I" and b != "I" and a != b)
        out.append(anti % 2)
    return tuple(out)
```
The Steane code has $2^6 - 1 = 63$ non-zero syndromes and uses 21 of them for single errors; the remaining ones (for example one $X$ plus one $Z$ on different qubits) are still decodable
because the $X$ and $Z$ parts are independent. The five-qubit code $[[5,1,3]]$ is **perfect**: its $2^4 - 1 = 15$ non-zero syndromes are exactly the $5\times3$ single-qubit errors, the
quantum Hamming bound with equality.
:::
:::

:::exercise [medium] The Steane decoder
Write `steane_correction(syndrome)` that takes the six check outcomes as $\pm1$ values (order $g_1,\dots,g_6$ as in the lesson) and returns the correcting Pauli string. Then write
`residual(error)` that applies your decoder to the syndrome of `error` and returns the product of error and correction as a Pauli string, ignoring phases (so `"IIIIIII"`
means success, `"XXXXXXX"`-equivalent means a logical error).

```python starter
def steane_correction(syndrome):
    # your code here
    pass

def residual(error):
    # your code here
    pass
```

```python tests
HAM = ["0001111", "0110011", "1010101"]
gens = ["".join("X" if b == "1" else "I" for b in r) for r in HAM] + ["".join("Z" if b == "1" else "I" for b in r) for r in HAM]
def comm(a, b): return sum(1 for x, y in zip(a, b) if x != "I" and y != "I" and x != y) % 2 == 0
for q in range(7):
    for e in "XYZ":
        err = "I" * q + e + "I" * (6 - q)
        assert residual(err) == "IIIIIII", f"failed to correct {err}"
assert residual("ZIIXIII") == "IIIIIII", "one X and one Z on different qubits is still corrected"
r = residual("XIIIIIX")
assert r != "IIIIIII" and all(comm(r, g) for g in gens), "two X errors leave an undetectable logical error"
assert sum(c != "I" for c in r) == 3, "the residual is a weight-3 logical operator"
assert steane_correction((1, -1, -1, -1, 1, -1)) == "IIZIXII"
print("All tests passed!")
```

:::hint
The first three outcomes, read as bits ($-1\to1$), give the position (plus one) of a $Z$ error; the last three give the position of an $X$ error. Multiply single-qubit Paulis
with a small table: $XZ\to Y$, $XX\to I$, and so on, ignoring phases.
:::

:::solution
```python
def steane_correction(syndrome):
    bits = ["1" if s == -1 else "0" for s in syndrome]
    zpos = int("".join(bits[:3]), 2)
    xpos = int("".join(bits[3:]), 2)
    corr = ["I"] * 7
    if xpos:
        corr[xpos - 1] = "X"
    if zpos:
        corr[zpos - 1] = "Z" if corr[zpos - 1] == "I" else "Y"
    return "".join(corr)

def _mul(a, b):
    if a == "I": return b
    if b == "I": return a
    if a == b: return "I"
    return ({"X", "Y", "Z"} - {a, b}).pop()          # product up to a phase

def residual(error):
    HAM = ["0001111", "0110011", "1010101"]
    gens = ["".join("X" if c == "1" else "I" for c in r) for r in HAM] + \
           ["".join("Z" if c == "1" else "I" for c in r) for r in HAM]
    syn = []
    for g in gens:
        anti = sum(1 for a, b in zip(error, g) if a != "I" and b != "I" and a != b) % 2
        syn.append(-1 if anti else 1)
    corr = steane_correction(tuple(syn))
    return "".join(_mul(a, b) for a, b in zip(error, corr))
```
For two $X$ errors on qubits 0 and 6 the $Z$-type syndrome is $001 \oplus 111 = 110$, pointing at qubit 5. The "correction" adds a third $X$, and $X_0X_5X_6$ commutes with all
generators: it is a weight-3 representative of $\bar X$, since $X_0X_5X_6\cdot X^{\otimes7} = X_1X_2X_3X_4 = g_1g_2$ is a stabiliser. That is the distance-3
limit in action.
:::
:::

:::exercise [hard] The Steane code on a state vector
Write `steane_cycle(psi, rng)` that performs one round of error correction on a 7-qubit state vector (length 128): measure the six generators **projectively** in order
(sampling each outcome with its Born probability using `rng.random()` and collapsing the state), decode the syndrome, apply the correction, and return the corrected,
normalised state. The tests encode a random logical state, apply a random **non-Pauli** single-qubit unitary to a random qubit, and require perfect recovery.

```python starter
import numpy as np
from functools import reduce

def steane_cycle(psi, rng):
    # your code here
    pass
```

```python tests
import numpy as np
from functools import reduce
P = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]), "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
def mat(s): return reduce(np.kron, [P[c] for c in s])
HAM = ["0001111", "0110011", "1010101"]
gens = ["".join("X" if b == "1" else "I" for b in r) for r in HAM] + ["".join("Z" if b == "1" else "I" for b in r) for r in HAM]
proj = reduce(lambda A, B: A @ B, [(np.eye(128) + mat(g)) / 2 for g in gens])
zero = proj[:, 0] / np.linalg.norm(proj[:, 0]); one = mat("XXXXXXX") @ zero
rng = np.random.default_rng(5)
for trial in range(12):
    a, b = rng.normal(size=2) + 1j * rng.normal(size=2); nrm = np.sqrt(abs(a)**2 + abs(b)**2)
    logical = (a * zero + b * one) / nrm
    A = rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2)); U = np.linalg.qr(A)[0]
    q = int(rng.integers(7))
    E = reduce(np.kron, [U if k == q else np.eye(2) for k in range(7)])
    out = steane_cycle(E @ logical, rng)
    assert np.isclose(np.linalg.norm(out), 1), "return a normalised state"
    assert np.isclose(abs(np.vdot(logical, out)), 1), f"trial {trial}: not recovered"
assert np.isclose(abs(np.vdot(zero, steane_cycle(zero.copy(), rng))), 1), "no error: state unchanged"
print("All tests passed!")
```

:::hint
For generator $g$, the projectors are $(I \pm g)/2$. Compute $p_+ = \|(I+g)\psi/2\|^2$, pick $+1$ with that probability, and replace $\psi$ by the normalised projection. After all six,
reuse the decoder from the previous exercise.
:::

:::solution
```python
import numpy as np
from functools import reduce

def steane_cycle(psi, rng):
    P = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
         "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
    mat = lambda s: reduce(np.kron, [P[c] for c in s])
    HAM = ["0001111", "0110011", "1010101"]
    gens = ["".join("X" if b == "1" else "I" for b in r) for r in HAM] + \
           ["".join("Z" if b == "1" else "I" for b in r) for r in HAM]
    psi = np.asarray(psi, dtype=complex)
    outcomes = []
    for g in gens:
        G = mat(g)
        plus = (psi + G @ psi) / 2
        p_plus = np.vdot(plus, plus).real
        if rng.random() < p_plus:
            psi, s = plus / np.sqrt(p_plus), 1
        else:
            minus = (psi - G @ psi) / 2
            psi, s = minus / np.linalg.norm(minus), -1
        outcomes.append(s)
    bits = ["1" if s == -1 else "0" for s in outcomes]
    zpos, xpos = int("".join(bits[:3]), 2), int("".join(bits[3:]), 2)
    corr = ["I"] * 7
    if xpos:
        corr[xpos - 1] = "X"
    if zpos:
        corr[zpos - 1] = "Z" if corr[zpos - 1] == "I" else "Y"
    out = mat("".join(corr)) @ psi
    return out / np.linalg.norm(out)
```
The random unitary is a superposition $e_0I + e_1X + e_2Y + e_3Z$ on the damaged qubit. Each branch has a different syndrome, so the projective measurements select one branch at random
(with probability $|e_k|^2$), and the decoder applies the matching Pauli. Whichever branch is selected, the result is the original logical state up to a global phase, which is why
the test compares $|\langle\bar\psi|\text{out}\rangle|$ with 1. This is the discretisation of errors, done for real. (The correction for a $Y$ is $Y$ up to a phase, since $XZ = -iY$.)
:::
:::

:::exercise [hard] Code distance by brute force
Write `code_distance(generators)` returning the distance of a stabiliser code: the smallest weight of a Pauli string that commutes with every generator but is **not** in the
stabiliser group (up to phase). Test membership in the group with linear algebra over GF(2) on the $(x|z)$ representation.

```python starter
import itertools
import numpy as np

def code_distance(generators):
    # your code here
    pass
```

```python tests
HAM = ["0001111", "0110011", "1010101"]
steane = ["".join("X" if b == "1" else "I" for b in r) for r in HAM] + ["".join("Z" if b == "1" else "I" for b in r) for r in HAM]
assert code_distance(steane) == 3, "Steane is [[7,1,3]]"
assert code_distance(["XZZXI", "IXZZX", "XIXZZ", "ZXIXZ"]) == 3, "the 5-qubit code is [[5,1,3]]"
assert code_distance(["ZZI", "IZZ"]) == 1, "the bit-flip code has distance 1 (a single Z is logical)"
assert code_distance(["XXXX", "ZZZZ"]) == 2, "[[4,2,2]] detects but cannot correct one error"
shor = ["ZZIIIIIII", "IZZIIIIII", "IIIZZIIII", "IIIIZZIII", "IIIIIIZZI", "IIIIIIIZZ", "XXXXXXIII", "IIIXXXXXX"]
assert code_distance(shor) == 3, "Shor's code is [[9,1,3]]"
print("All tests passed!")
```

:::hint
Map a string to a binary vector of length $2n$ ($X\to(1|0)$, $Z\to(0|1)$, $Y\to(1|1)$). A string is in the stabiliser group (up to phase) exactly when adding its vector to the
generator matrix does not increase the GF(2) rank. Loop over weights $w = 1, 2, \dots$, over positions (`itertools.combinations`) and over the $3^w$ non-identity Paulis there.
:::

:::solution
```python
import itertools
import numpy as np

def _vec(s):
    n = len(s)
    v = np.zeros(2 * n, dtype=np.uint8)
    for q, c in enumerate(s):
        if c in "XY": v[q] = 1
        if c in "ZY": v[n + q] = 1
    return v

def _rank_gf2(M):
    M = M.copy() % 2
    rank, rows, cols = 0, M.shape[0], M.shape[1]
    for c in range(cols):
        pivot = next((r for r in range(rank, rows) if M[r, c]), None)
        if pivot is None:
            continue
        M[[rank, pivot]] = M[[pivot, rank]]
        for r in range(rows):
            if r != rank and M[r, c]:
                M[r] ^= M[rank]
        rank += 1
    return rank

def code_distance(generators):
    n = len(generators[0])
    G = np.array([_vec(g) for g in generators], dtype=np.uint8)
    base = _rank_gf2(G)
    def commutes(a, b):
        return sum(1 for x, y in zip(a, b) if x != "I" and y != "I" and x != y) % 2 == 0
    for w in range(1, n + 1):
        for pos in itertools.combinations(range(n), w):
            for paulis in itertools.product("XYZ", repeat=w):
                s = ["I"] * n
                for q, p in zip(pos, paulis):
                    s[q] = p
                s = "".join(s)
                if all(commutes(s, g) for g in generators):
                    if _rank_gf2(np.vstack([G, _vec(s)])) > base:   # not in the stabiliser group
                        return w
    return None
```
Phases are irrelevant to commutation and to group membership "up to phase", so the binary representation captures everything. The search is exponential in $n$, which is fine
for these codes but hopeless in general: computing the distance of a stabiliser code is NP-hard. The bit-flip code's distance is 1 because $Z_0$ commutes with both $ZZ$ generators
yet is not a stabiliser; that is the formal version of "it is blind to phase flips".
:::
:::

:::summary
- Encoding spreads a qubit into entangled correlations, $a|000\rangle + b|111\rangle$, without cloning it.
- Measuring stabilisers (parities like $Z_0Z_1$) reveals the error but not the encoded state; the bit-flip code turns error rate $p$ into $3p^2 - 2p^3$.
- Syndrome measurement discretises arbitrary errors: correcting $X$ and $Z$ on a qubit corrects every error on it.
- A stabiliser code $[[n,k,d]]$ is fixed by $n-k$ commuting Pauli generators; syndromes are anticommutation patterns, logical operators commute with all generators, and distance $d$ corrects $\lfloor(d-1)/2\rfloor$ errors.
- The Steane $[[7,1,3]]$ code is two copies of the Hamming code (CSS); its syndromes spell error positions in binary, and $H$, $S$, CNOT are transversal.
- The threshold theorem: below $p_{\text{th}}$, concatenation suppresses errors doubly exponentially with polylogarithmic overhead; the surface code has $p_{\text{th}}\approx1\%$ and has been run below threshold.
- Non-Clifford gates come from magic state distillation, a major part of the cost of fault-tolerant algorithms.
:::
