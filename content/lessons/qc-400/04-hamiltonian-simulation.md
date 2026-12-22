---
title: "Hamiltonian simulation"
minutes: 100
objectives:
  - "State the Hamiltonian simulation problem and write local Hamiltonians as sums of Pauli strings"
  - "Implement $e^{-i\\theta P}$ for any Pauli string with a basis change, a CNOT ladder and one $R_z$"
  - "Derive the first- and second-order Trotter-Suzuki error bounds from commutators"
  - "Simulate the dynamics of spin chains with Trotterisation and choose the number of steps for a target accuracy"
  - "Compare Trotterisation with modern methods and connect Hamiltonian simulation to phase estimation"
---

In 1981 Richard Feynman asked a simple question: why do computers struggle to simulate quantum
physics? Describing 50 interacting spins takes $2^{50}\approx10^{15}$ complex numbers, about 16
petabytes, and each extra spin doubles it. Nature handles those spins effortlessly. Feynman's
suggestion was to build a computer out of quantum parts, so that the exponential bookkeeping comes
for free. This is **Hamiltonian simulation**, and most experts expect it, rather than factoring, to be
the first scientifically useful application of quantum computers: magnetism, superconductivity,
catalysts and drug molecules are all governed by Hamiltonians that are hard classically. This lesson
shows how to turn $e^{-iHt}$ into a circuit and how to control the error.

## The problem: local Hamiltonians and Pauli strings

The state of a closed quantum system evolves by the Schrödinger equation $i\frac{d}{dt}|\psi\rangle = H|\psi\rangle$ (units with $\hbar = 1$),
so after time $t$ it is $|\psi(t)\rangle = e^{-iHt}|\psi(0)\rangle$. The matrix $H$ is the **Hamiltonian**: Hermitian, with eigenvalues equal to the
possible energies.

:::definition Hamiltonian simulation
Given a description of $H$ on $n$ qubits, a time $t$ and an accuracy $\epsilon$, build a circuit $V$ with $\|V - e^{-iHt}\| \le \epsilon$,
using a number of gates polynomial in $n$, $t$ and $1/\epsilon$.
:::

For a general $2^n\times2^n$ Hermitian matrix this is impossible: almost all unitaries need exponentially many gates. But physical Hamiltonians are
**local**: they are sums of terms, each acting on a few particles. Every Hermitian matrix on $n$ qubits can be expanded in **Pauli strings**
$P = \sigma_1\otimes\sigma_2\otimes\cdots\otimes\sigma_n$ with $\sigma_i\in\{I, X, Y, Z\}$, which form an orthogonal basis (there are $4^n$ of them and
$\mathrm{tr}(P^\dagger Q) = 2^n\delta_{PQ}$):
$$
H = \sum_{j=1}^{m} c_j P_j, \qquad c_j = \frac{\mathrm{tr}(P_jH)}{2^n}\in\mathbb{R} .
$$
A Hamiltonian is **$k$-local** if every $P_j$ acts non-trivially on at most $k$ qubits; then $m = O(n^k)$ and the description is short. Our running
example is the **transverse-field Ising model** (TFIM) on a chain of $n$ spins,
$$
H = -J\sum_{i=0}^{n-2}Z_iZ_{i+1} - h\sum_{i=0}^{n-1}X_i ,
$$
where $Z_iZ_{i+1}$ is shorthand for the Pauli string with $Z$ on qubits $i$ and $i+1$ and $I$ elsewhere. The $ZZ$ terms want neighbouring spins aligned;
the field $h$ wants every spin in $|+\rangle$. At $h = J$ the chain has a quantum phase transition. Another standard model is the **Heisenberg chain**
$H = J\sum_i(X_iX_{i+1} + Y_iY_{i+1} + Z_iZ_{i+1})$.

```python run
import numpy as np

PAULI = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
         "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}

def pauli_string(s):
    M = np.array([[1.0 + 0j]])
    for ch in s:
        M = np.kron(M, PAULI[ch])
    return M

def tfim_terms(n, J=1.0, h=1.0):
    terms = [(-J, "I" * i + "ZZ" + "I" * (n - i - 2)) for i in range(n - 1)]
    terms += [(-h, "I" * i + "X" + "I" * (n - i - 1)) for i in range(n)]
    return terms

n = 4
terms = tfim_terms(n)
H = sum(c * pauli_string(p) for c, p in terms)
print("terms:", terms)
print("Hermitian:", np.allclose(H, H.conj().T), "  size:", H.shape)
# recover the coefficients from H by the trace formula
print("c(ZZII) =", np.trace(pauli_string("ZZII") @ H).real / 2 ** n,
      "  c(XIII) =", np.trace(pauli_string("XIII") @ H).real / 2 ** n,
      "  c(XXII) =", np.trace(pauli_string("XXII") @ H).real / 2 ** n)
E = np.linalg.eigvalsh(H)
print("ground-state energy:", E[0].round(6), "  gap:", (E[1] - E[0]).round(6))
```

## Exponentiating one Pauli string

Every Pauli string squares to the identity, $P^2 = I$, so its exponential has a closed form from the Taylor series (split into even and odd powers):
$$
e^{-i\theta P} = \cos\theta\,I - i\sin\theta\,P .
$$
To build it from gates, start with the all-$Z$ case. The string $Z_0Z_1\cdots Z_{k-1}$ is diagonal: it multiplies $|x\rangle$ by $(-1)^{x_0\oplus x_1\oplus\cdots\oplus x_{k-1}}$,
the parity of the bits. So $e^{-i\theta Z\cdots Z}$ multiplies $|x\rangle$ by $e^{-i\theta(-1)^{\text{parity}}}$. A **CNOT ladder** computes the parity into the last qubit,
an $R_z(2\theta) = \mathrm{diag}(e^{-i\theta}, e^{i\theta})$ applies the parity-dependent phase, and the reversed ladder uncomputes the parity:

```text
 q0 ──●──────────────────────●──
      │                      │
 q1 ──⊕──●────────────●──────⊕──       e^{-i θ Z0 Z1 Z2}
         │            │
 q2 ─────⊕──[Rz(2θ)]──⊕─────────
```

For $X$ or $Y$ factors, change basis first. Since $HZH = X$ and $(SH)Z(SH)^\dagger = SXS^\dagger = Y$, every Pauli string is $P = B\,(Z\cdots Z)\,B^\dagger$ with $B$ a product
of single-qubit $H$ or $SH$ gates, and then $e^{-i\theta P} = B\,e^{-i\theta Z\cdots Z}B^\dagger$. In time order: apply $B^\dagger$ ($H$ on each $X$ qubit, $HS^\dagger$ on each $Y$ qubit),
the ladder, $R_z$, the ladder back, then $B$. A weight-$k$ string costs $2(k-1)$ CNOTs and one rotation.

```python run
import numpy as np
from scipy.linalg import expm

PAULI = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
         "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
def pauli_string(s):
    M = np.array([[1.0 + 0j]])
    for ch in s:
        M = np.kron(M, PAULI[ch])
    return M

H1 = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
S = np.diag([1, 1j])
def on(q, U, n):            # one-qubit gate U on qubit q, as a full matrix (fine for small n)
    return np.kron(np.kron(np.eye(2 ** q), U), np.eye(2 ** (n - q - 1)))
def cnot(c, t, n):
    D = 2 ** n; M = np.zeros((D, D))
    for x in range(D):
        bits = [(x >> (n - 1 - k)) & 1 for k in range(n)]
        if bits[c]:
            bits[t] ^= 1
        M[int("".join(map(str, bits)), 2), x] = 1
    return M

def pauli_exp_circuit(p, theta):
    n = len(p)
    support = [q for q, ch in enumerate(p) if ch != "I"]
    V = np.eye(2 ** n, dtype=complex)
    basis = np.eye(2 ** n, dtype=complex)                 # B
    for q in support:
        if p[q] == "X": basis = on(q, H1, n) @ basis
        if p[q] == "Y": basis = on(q, S @ H1, n) @ basis
    ladder = np.eye(2 ** n)
    for a, b in zip(support, support[1:]):
        ladder = cnot(a, b, n) @ ladder
    Rz = np.diag([np.exp(-1j * theta), np.exp(1j * theta)])
    return basis @ ladder.T @ on(support[-1], Rz, n) @ ladder @ basis.conj().T

for p in ["ZZ", "XZ", "YY", "XYZ", "ZIX", "YIXZ"]:
    th = 0.37
    ok = np.allclose(pauli_exp_circuit(p, th), expm(-1j * th * pauli_string(p)))
    print(f"e^(-i theta {p}) from H/S, CNOT ladder and Rz: {ok}")
```

:::example $e^{-i\theta Z\otimes Z}$ by hand
**Problem.** Show that CNOT, then $R_z(2\theta)$ on qubit 1, then CNOT implements $e^{-i\theta Z_0Z_1}$.

**Plan.** Track a basis state $|x_0x_1\rangle$ through the three gates.

**Solution.**

1. CNOT: $|x_0x_1\rangle \mapsto |x_0, x_0\oplus x_1\rangle$. Qubit 1 now holds the parity $p = x_0\oplus x_1$.
2. $R_z(2\theta) = \mathrm{diag}(e^{-i\theta}, e^{i\theta})$ on qubit 1 multiplies by $e^{-i\theta}$ if $p = 0$ and $e^{i\theta}$ if $p = 1$, that is by $e^{-i\theta(-1)^p}$.
3. CNOT again: $|x_0, p\rangle \mapsto |x_0, p\oplus x_0\rangle = |x_0x_1\rangle$.
4. Net effect: $|x_0x_1\rangle \mapsto e^{-i\theta(-1)^{x_0\oplus x_1}}|x_0x_1\rangle$. Since $Z_0Z_1|x_0x_1\rangle = (-1)^{x_0}(-1)^{x_1}|x_0x_1\rangle = (-1)^{x_0\oplus x_1}|x_0x_1\rangle$, this is exactly $e^{-i\theta Z_0Z_1}$.

**Check.** At $\theta = \pi/2$ the result is $-iZ_0Z_1$, a phase times $Z\otimes Z$, which the code confirms for random $\theta$.
:::

## Trotterisation and its error

If all the terms of $H$ commuted, $e^{-iHt} = \prod_je^{-ic_jP_jt}$ exactly, and you would be done. They do not: in the TFIM, $Z_iZ_{i+1}$ anticommutes with
$X_i$. The idea of **Trotterisation** (after the Lie-Trotter product formula) is to split time into $r$ short steps of length $\Delta = t/r$ and alternate:
$$
e^{-iHt} \approx \Big(\prod_j e^{-ic_jP_j\Delta}\Big)^{r}.
$$

**The one-step error.** Take two terms, $H = A + B$. Expand both sides to second order in $\Delta$:
$$
e^{-i(A+B)\Delta} = I - i(A+B)\Delta - \tfrac12(A+B)^2\Delta^2 + O(\Delta^3),
$$
$$
e^{-iA\Delta}e^{-iB\Delta} = I - i(A+B)\Delta - \tfrac12(A^2 + 2AB + B^2)\Delta^2 + O(\Delta^3).
$$
Since $(A+B)^2 = A^2 + AB + BA + B^2$, the difference is $\frac{\Delta^2}{2}(AB - BA) = \frac{\Delta^2}{2}[A, B]$ plus higher order. A careful
integral-remainder argument (Childs, Su, Tran, Wiebe and Zhu, "Theory of Trotter error with commutator scaling", 2021) turns this into a rigorous bound
with no hidden higher-order terms:
$$
\big\|e^{-i(A+B)\Delta} - e^{-iA\Delta}e^{-iB\Delta}\big\| \le \frac{\Delta^2}{2}\,\big\|[A, B]\big\| .
$$

**The total error.** The $r$ steps each contribute at most this much, and errors of products of unitaries add (the telescoping argument from lesson 1).
So the **first-order Trotter** error after time $t$ is
$$
\epsilon_1 \le r\cdot\frac{(t/r)^2}{2}\|[A,B]\| = \frac{t^2}{2r}\,\|[A,B]\|, \qquad\text{so}\qquad r = \Big\lceil\frac{t^2\|[A,B]\|}{2\epsilon}\Big\rceil \text{ steps suffice.}
$$
The error falls like $1/r$: halving it doubles the circuit. With more than two groups of terms, $\|[A, B]\|$ becomes a sum of nested commutator norms, and
the key insight of the commutator-scaling theory is that for local Hamiltonians most terms commute, so the bound grows only with the number of
*non-commuting neighbours*, roughly linearly in $n$.

**Second order.** The symmetric splitting
$$
S_2(\Delta) = e^{-iA\Delta/2}\,e^{-iB\Delta}\,e^{-iA\Delta/2}
$$
is its own time reverse ($S_2(\Delta)S_2(-\Delta) = I$), which forces all even-order error terms to cancel. Its one-step error is $O(\Delta^3)$ with a prefactor
built from the double commutators $[A,[A,B]]$ and $[B,[B,A]]$, so the total error is $O(t^3/r^2)$. Consecutive half-steps $e^{-iA\Delta/2}e^{-iA\Delta/2}$ merge,
so $S_2$ costs almost nothing extra over first order. Suzuki's recursion builds order-$2k$ formulas from $S_2$ with error $O(t^{2k+1}/r^{2k})$, at a cost of
$5^{k-1}$ times more exponentials per step.

```python run
import numpy as np
from scipy.linalg import expm

PAULI = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
         "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0, -1.0])}
def pauli_string(s):
    M = np.array([[1.0 + 0j]])
    for ch in s:
        M = np.kron(M, PAULI[ch])
    return M

n, J, h, t = 6, 1.0, 1.0, 2.0
A = sum(-J * pauli_string("I" * i + "ZZ" + "I" * (n - i - 2)) for i in range(n - 1))   # all ZZ terms commute
B = sum(-h * pauli_string("I" * i + "X" + "I" * (n - i - 1)) for i in range(n))       # all X terms commute
U = expm(-1j * (A + B) * t)
comm = np.linalg.norm(A @ B - B @ A, 2)
print(f"||[A,B]|| = {comm:.3f}")
print("   r    first-order error   bound t^2||[A,B]||/2r    second-order error")
for r in (4, 8, 16, 32, 64, 128):
    d = t / r
    S1 = expm(-1j * A * d) @ expm(-1j * B * d)
    S2 = expm(-1j * A * d / 2) @ expm(-1j * B * d) @ expm(-1j * A * d / 2)
    e1 = np.linalg.norm(np.linalg.matrix_power(S1, r) - U, 2)
    e2 = np.linalg.norm(np.linalg.matrix_power(S2, r) - U, 2)
    print(f"{r:4d}    {e1:12.2e}      {t**2 * comm / (2 * r):12.2e}          {e2:12.2e}")
```

The output shows the two slopes: each doubling of $r$ halves the first-order error and quarters the second-order error. The commutator bound holds
everywhere but is pessimistic by a factor of about 5 here, which is typical: it bounds the worst input state.

:::example How many Trotter steps?
**Problem.** You need $e^{-iHt}$ for the 6-spin TFIM above ($J = h = 1$, $t = 2$) to operator-norm accuracy $\epsilon = 0.01$. How many first-order steps
does the bound demand, how many are actually needed, and what about second order?

**Plan.** Use $r = \lceil t^2\|[A,B]\|/(2\epsilon)\rceil$, then compare with the measured errors in the table.

**Solution.**

1. The code printed $\|[A,B]\| \approx 13.98$. The bound gives $r = \lceil 4\times13.98/0.02\rceil = 2796$ steps.
2. The measured first-order error is about $0.039$ at $r = 128$ and halves with each doubling, so about $0.039\times128/0.01 \approx 500$ steps really suffice.
3. Second order reaches $0.012$ at $r = 32$ and quarters per doubling, so about $32\sqrt{1.24} \approx 36$ steps suffice.
4. Gate count per step: $n - 1 = 5$ $ZZ$ exponentials (2 CNOTs and one $R_z$ each) plus $n = 6$ single-qubit $R_x$ rotations, so 10 CNOTs per step.

**Check.** First order needs about 5,000 CNOTs (rigorous bound: about 28,000); second order about 360. On noisy hardware with CNOT error near $10^{-3}$ only the
second-order circuit has a chance. Better formulas are usually worth more than better hardware.
:::

## Simulating dynamics

Here is a physical experiment you can run in the simulator: start a Heisenberg chain in the **Néel state** $|0101\cdots\rangle$ (alternating spins) and watch the
staggered magnetisation $m_s = \frac1n\sum_i(-1)^i\langle Z_i\rangle$ decay as the spins exchange. Each Trotter step uses only two-qubit gates on neighbours, so it
is exactly what a hardware experiment would run. The cheap way to simulate it applies each two-qubit exponential to the state vector, never building a
$2^n\times2^n$ matrix: $e^{-i\theta(XX+YY+ZZ)}$ on qubits $(i, i+1)$ is a $4\times4$ matrix applied by reshaping, and since $XX$, $YY$ and $ZZ$ on the same pair commute
with each other it is exact.

```python run
import numpy as np
from scipy.linalg import expm

X = np.array([[0, 1], [1, 0]]); Y = np.array([[0, -1j], [1j, 0]]); Z = np.diag([1.0, -1.0])
heis = np.kron(X, X) + np.kron(Y, Y) + np.kron(Z, Z)

def apply_2q(psi, G, i, n):
    """Apply the 4x4 gate G to neighbouring qubits (i, i+1)."""
    psi = psi.reshape([2] * n)
    psi = np.tensordot(G.reshape(2, 2, 2, 2), psi, axes=([2, 3], [i, i + 1]))
    psi = np.moveaxis(psi, [0, 1], [i, i + 1])
    return psi.reshape(-1)

def staggered(psi, n):
    p = np.abs(psi.reshape([2] * n)) ** 2
    zs = [np.sum(p.take(0, axis=i)) - np.sum(p.take(1, axis=i)) for i in range(n)]
    return np.mean([(-1) ** i * z for i, z in enumerate(zs)])

n, J, T, r = 8, 1.0, 3.0, 60
dt = T / r
gate = expm(-1j * J * dt * heis)
neel = np.zeros(2 ** n, dtype=complex); neel[int("01" * (n // 2), 2)] = 1

# exact reference by diagonalising the 256 x 256 Hamiltonian
Hfull = sum(np.kron(np.kron(np.eye(2 ** i), heis), np.eye(2 ** (n - i - 2))) for i in range(n - 1))
w, V = np.linalg.eigh(J * Hfull)
c0 = V.conj().T @ neel

psi = neel.copy()
print(" time   m_s (Trotter, even-odd)   m_s (exact)")
for step in range(1, r + 1):
    for i in list(range(0, n - 1, 2)) + list(range(1, n - 1, 2)):   # even bonds, then odd bonds
        psi = apply_2q(psi, gate, i, n)
    if step % 10 == 0:
        exact = V @ (np.exp(-1j * w * step * dt) * c0)
        print(f"{step*dt:5.1f}   {staggered(psi, n):+.4f}                   {staggered(exact, n):+.4f}")
```

Grouping the bonds into "even" and "odd" layers is the standard **brick-wall** Trotter circuit: the bonds within a layer commute, so each layer is exact, and
all the error comes from the commutator between the two layers. In the Néel state $|0101\cdots\rangle$ the even qubits have
$\langle Z\rangle = +1$ and the odd ones $-1$, so $m_s$ starts at $+1$. Within half a unit of time it has fallen through zero, and afterwards
it oscillates irregularly around zero as spin excitations bounce along the finite chain. The Trotter values (60 steps, 8 qubits, never a matrix
larger than $4\times4$) track the exact ones to within about $0.003$.

## Beyond Trotter, and why simulation matters for energies

Trotter formulas are simple, need no ancillas and have excellent constants for local lattice models, which is why near-term experiments use them. Other
methods have better asymptotics:

| Method | Gate cost for time $t$, accuracy $\epsilon$ | Idea |
|---|---|---|
| First-order Trotter | $O(t^2/\epsilon)$ | alternate exponentials |
| Order-$2k$ Suzuki | $O(5^k\,t^{1+1/2k}/\epsilon^{1/2k})$ | symmetric recursion |
| qDRIFT (Campbell, 2019) | $O(\lambda^2t^2/\epsilon)$, independent of the number of terms | apply randomly sampled terms |
| LCU / Taylor series | $O(t\log(t/\epsilon)/\log\log(t/\epsilon))$ | write $e^{-iH\Delta}$ as a linear combination of unitaries |
| Qubitisation, quantum signal processing (Low and Chuang) | $O(t + \log(1/\epsilon))$, optimal | polynomial transforms of a block encoding |

Here $\lambda = \sum_j|c_j|$. Qubitisation is the method of choice for fault-tolerant quantum chemistry.

The link to lesson 2 is direct. If $U = e^{-iH\tau}$ and the register holds an eigenstate with energy $E$, then $U$ has eigenphase $\varphi = -E\tau/2\pi \bmod 1$.
Phase estimation with controlled powers of a Hamiltonian-simulation circuit therefore **measures energies**. The Trotter error shifts the
estimated energy (by an amount that can be bounded and extrapolated away), and the choice of $\tau$ must keep $|E|\tau < \pi$ so the spectrum does not wrap around.
This combination is the textbook fault-tolerant algorithm for ground-state energies; lesson 5 describes the near-term alternative.

:::warning Common mistakes
1. **Treating non-commuting exponentials as if they commuted.** $e^{A+B} = e^Ae^B$ only when $[A, B] = 0$. Always check commutators before merging exponentials.
2. **Off-by-two angles.** $R_z(\phi) = e^{-i\phi Z/2}$, so $e^{-i\theta Z}$ is $R_z(2\theta)$. Forgetting the factor of 2 doubles the simulated time.
3. **Wrong basis change for $Y$.** You need $B$ with $BZB^\dagger = Y$: $B = SH$, so the gate before the ladder is $(SH)^\dagger = HS^\dagger$. Using $H$ alone gives $X$, and $S$ in place of $S^\dagger$ gives $-Y$.
4. **Using the loose bound as the real error.** Commutator bounds are worst-case; measure the actual error on small instances (as above) before budgeting a large circuit.
5. **Forgetting the qubit ordering** when building Pauli strings: `"ZI"` is $Z$ on qubit 0, the most significant bit.
:::

:::quiz Quick check
- q: 'What is $e^{-i\theta P}$ for a Pauli string $P$?'
  options: ['$\cos\theta\,I - i\sin\theta\,P$', '$e^{-i\theta}P$', '$\cos\theta\,P - i\sin\theta\,I$', '$I - i\theta P$ exactly']
  answer: A
  solution: |
    1. $P^2 = I$, so the Taylor series splits into even powers ($I$ times $\cos\theta$) and odd powers ($-iP$ times $\sin\theta$): **A**.
    2. B is not even unitary in general; C swaps the roles; D is only the first-order approximation.
- q: 'Doubling the number of first-order Trotter steps changes the error by roughly what factor?'
  options: ['1/2', '1/4', '1/8', 'It does not change']
  answer: A
  solution: |
    1. The total first-order error is $O(t^2/r)$, so doubling $r$ halves it: **A**.
    2. 1/4 is the second-order behaviour $O(t^3/r^2)$.
- q: 'Which pairs of Pauli strings commute? Select all that apply.'
  type: multi
  options: ['$ZZI$ and $IZZ$', '$ZZI$ and $XII$', '$XX$ and $ZZ$', '$XYZ$ and $ZYX$']
  answer: [A, C, D]
  solution: |
    1. Two Pauli strings commute exactly when they anticommute on an even number of positions.
    2. A: positions where both are non-identity and different: none. Commute.
    3. B: position 0 has $Z$ vs $X$: one anticommuting position. Anticommute.
    4. C: two positions ($X$ vs $Z$ twice): even, so they commute.
    5. D: position 0 ($X$ vs $Z$) and position 2 ($Z$ vs $X$) anticommute, position 1 ($Y$ vs $Y$) commutes: two, so they commute.
- q: 'How many CNOTs does the ladder construction use for $e^{-i\theta X_0Y_1Z_2X_3}$?'
  options: ['6', '3', '4', '8']
  answer: A
  solution: |
    1. The string has weight $k = 4$.
    2. The ladder uses $k - 1 = 3$ CNOTs to compute the parity and 3 to uncompute it: 6, **A**.
    3. The basis changes ($H$, $HS^\dagger$) are single-qubit gates and add no CNOTs.
:::

## Exercises

:::exercise [easy] Pauli strings as matrices
Write `pauli_string(s)` returning the $2^n\times2^n$ matrix of a string such as `"XIZ"` (qubit 0 leftmost).

```python starter
import numpy as np

def pauli_string(s):
    # your code here
    pass
```

```python tests
import numpy as np
X = np.array([[0, 1], [1, 0]]); Z = np.diag([1, -1]); Y = np.array([[0, -1j], [1j, 0]])
assert np.allclose(pauli_string("X"), X)
assert np.allclose(pauli_string("ZX"), np.kron(Z, X)), "qubit 0 is the left factor"
assert np.allclose(pauli_string("IYI"), np.kron(np.kron(np.eye(2), Y), np.eye(2)))
for s in ["XYZ", "ZZII", "YIXY"]:
    P = pauli_string(s)
    assert np.allclose(P @ P, np.eye(2 ** len(s))), "every Pauli string squares to I"
    assert np.allclose(P, P.conj().T)
print("All tests passed!")
```

:::solution
```python
import numpy as np

def pauli_string(s):
    table = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
             "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1, -1])}
    M = np.array([[1.0 + 0j]])
    for ch in s:
        M = np.kron(M, table[ch])
    return M
```
`np.kron` of the factors in left-to-right order makes qubit 0 the most significant, matching the course convention.
:::
:::

:::exercise [easy] Do they commute?
Write `commutes(p, q)` for two Pauli strings of equal length, **without** building matrices: two strings commute if and only if the number of positions
where both are non-identity and different is even. Explain why this rule is true.

```python starter
def commutes(p, q):
    # your code here
    pass
```

```python tests
import numpy as np, itertools
assert commutes("ZZI", "IZZ") and not commutes("ZZI", "XII") and commutes("XX", "ZZ")
table = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]), "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1, -1])}
def mat(s):
    M = np.array([[1.0 + 0j]])
    for ch in s: M = np.kron(M, table[ch])
    return M
for p in itertools.product("IXYZ", repeat=2):
    for q in itertools.product("IXYZ", repeat=2):
        P, Q = mat(p), mat(q)
        assert commutes("".join(p), "".join(q)) == np.allclose(P @ Q, Q @ P), f"{p} {q}"
print("All tests passed!")
```

:::solution
```python
def commutes(p, q):
    anti = sum(1 for a, b in zip(p, q) if a != "I" and b != "I" and a != b)
    return anti % 2 == 0
```
On a single qubit, two Paulis either commute (if one is $I$ or they are equal) or anticommute ($XZ = -ZX$, and so on). For tensor products,
$PQ = \bigotimes_i\sigma_i\tau_i = \bigotimes_i(\pm\tau_i\sigma_i) = (-1)^{\#\text{anti}}\,QP$. So they commute exactly when the number of anticommuting positions
is even. This check is how compilers decide which terms can share a Trotter layer or a measurement basis (lesson 5).
:::
:::

:::exercise [medium] First-order Trotter
Write `trotter1(terms, t, r)` that returns the $2^n\times2^n$ unitary $\big(\prod_je^{-ic_jP_j t/r}\big)^r$ for `terms`, a list of `(c, "PAULISTRING")`,
using the closed form $e^{-i\theta P} = \cos\theta I - i\sin\theta P$ (no `expm`). Apply the terms in list order within each step (the rightmost factor
acts first; either consistent order passes).

```python starter
import numpy as np

def trotter1(terms, t, r):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.linalg import expm
table = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]), "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1, -1])}
def mat(s):
    M = np.array([[1.0 + 0j]])
    for ch in s: M = np.kron(M, table[ch])
    return M
comm = [(0.5, "ZZI"), (-0.3, "IZZ"), (0.2, "ZII")]
Hc = sum(c * mat(p) for c, p in comm)
assert np.allclose(trotter1(comm, 1.3, 1), expm(-1j * Hc * 1.3)), "commuting terms: one step is exact"
terms = [(-1, "ZZI"), (-1, "IZZ"), (-0.7, "XII"), (-0.7, "IXI"), (-0.7, "IIX")]
H = sum(c * mat(p) for c, p in terms)
U = expm(-1j * H * 1.0)
errs = [np.linalg.norm(trotter1(terms, 1.0, r) - U, 2) for r in (10, 20, 40)]
assert errs[0] > errs[1] > errs[2], "error must fall with r"
assert 1.7 < errs[0] / errs[1] < 2.3 and 1.7 < errs[1] / errs[2] < 2.3, "first order: error ~ 1/r"
V = trotter1(terms, 1.0, 7)
assert np.allclose(V.conj().T @ V, np.eye(8)), "the result must be unitary"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def trotter1(terms, t, r):
    table = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
             "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1, -1])}
    def mat(s):
        M = np.array([[1.0 + 0j]])
        for ch in s:
            M = np.kron(M, table[ch])
        return M
    n = len(terms[0][1]); D = 2 ** n
    dt = t / r
    step = np.eye(D, dtype=complex)
    for c, p in terms:
        th = c * dt
        step = (np.cos(th) * np.eye(D) - 1j * np.sin(th) * mat(p)) @ step
    return np.linalg.matrix_power(step, r)
```
Building one step and raising it to the $r$-th power is fine for small $n$. The ratio test checks the defining property of a first-order formula: the error
is proportional to $t^2/r$. For commuting terms the product of exponentials is the exponential of the sum, so a single step is exact.
:::
:::

:::exercise [medium] A Pauli exponential on a state
Write `apply_pauli_exp(psi, p, theta)` that returns $e^{-i\theta P}|\psi\rangle$ for a Pauli string `p`, by **simulating gates on the state vector**:
basis changes, a CNOT ladder over the support, $R_z(2\theta)$ on the last support qubit, the ladder back, and the inverse basis change. (No $2^n\times2^n$
matrices.) If the string is all identity, return $e^{-i\theta}|\psi\rangle$.

```python starter
import numpy as np

def apply_pauli_exp(psi, p, theta):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.linalg import expm
table = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]), "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1, -1])}
def mat(s):
    M = np.array([[1.0 + 0j]])
    for ch in s: M = np.kron(M, table[ch])
    return M
rng = np.random.default_rng(4)
for p in ["Z", "X", "Y", "ZZ", "XY", "YZX", "IXIY", "ZIIZ", "YYYY", "III"]:
    n = len(p)
    psi = rng.normal(size=2**n) + 1j * rng.normal(size=2**n); psi /= np.linalg.norm(psi)
    th = rng.uniform(-2, 2)
    out = apply_pauli_exp(psi.copy(), p, th)
    assert np.allclose(out, expm(-1j * th * mat(p)) @ psi), f"wrong result for {p}"
print("All tests passed!")
```

:::hint
Write three helpers on the reshaped tensor: a one-qubit gate (`tensordot` + `moveaxis`), a CNOT (swap the two slices of the target axis where the control
axis is 1), and use $H$ for $X$, $HS^\dagger$ before and $SH$ after for $Y$.
:::

:::solution
```python
import numpy as np

def apply_pauli_exp(psi, p, theta):
    n = len(p)
    support = [q for q, ch in enumerate(p) if ch != "I"]
    if not support:
        return np.exp(-1j * theta) * psi
    H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
    S = np.diag([1, 1j])
    T = np.asarray(psi, dtype=complex).reshape([2] * n)

    def g1(T, U, q):
        return np.moveaxis(np.tensordot(U, T, axes=([1], [q])), 0, q)

    def cx(T, c, t):
        T = T.copy()
        idx1 = [slice(None)] * n; idx1[c] = 1
        sub = T[tuple(idx1)]                       # control = 1 slice (target axis shifts if t > c)
        ta = t if t < c else t - 1
        T[tuple(idx1)] = np.flip(sub, axis=ta)     # X on the target
        return T

    pre = {"X": H, "Y": H @ S.conj().T}            # B^dagger factors
    post = {"X": H, "Y": S @ H}                    # B factors
    for q in support:
        if p[q] in pre:
            T = g1(T, pre[p[q]], q)
    for a, b in zip(support, support[1:]):
        T = cx(T, a, b)
    T = g1(T, np.diag([np.exp(-1j * theta), np.exp(1j * theta)]), support[-1])
    for a, b in reversed(list(zip(support, support[1:]))):
        T = cx(T, a, b)
    for q in support:
        if p[q] in post:
            T = g1(T, post[p[q]], q)
    return T.reshape(-1)
```
Each gate costs $O(2^n)$, so the whole exponential costs $O(k\,2^n)$ for a weight-$k$ string. The CNOT implementation selects the half of the
amplitudes where the control is 1 and flips the target axis there. The tests compare with `expm` for strings containing every Pauli and identities
in the middle of the support, which catches ladders that wrongly include identity qubits.
:::
:::

:::exercise [hard] Measuring the order of a product formula
Write `trotter2(terms, t, r)` for the symmetric second-order formula $S_2(\Delta)^r$ with $S_2(\Delta) = \Big(\prod_{j=1}^{m}e^{-ic_jP_j\Delta/2}\Big)^{\text{reversed}}\Big(\prod_{j=1}^{m}e^{-ic_jP_j\Delta/2}\Big)$
(forward half-steps, then the same half-steps in reverse order), and `order_of(formula, terms, t)` that estimates the order $p$ in "error $\propto r^{-p}$" from
the errors at $r = 16$ and $r = 32$. The tests expect $p \approx 1$ for first order and $p \approx 2$ for your second-order formula.

```python starter
import numpy as np
from scipy.linalg import expm

def trotter2(terms, t, r):
    # your code here
    pass

def order_of(formula, terms, t):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.linalg import expm
table = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]), "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1, -1])}
def mat(s):
    M = np.array([[1.0 + 0j]])
    for ch in s: M = np.kron(M, table[ch])
    return M
def first(terms, t, r):
    D = mat(terms[0][1]).shape[0]; step = np.eye(D, dtype=complex)
    for c, p in terms:
        step = expm(-1j * c * (t / r) * mat(p)) @ step
    return np.linalg.matrix_power(step, r)
terms = [(1.0, "XXI"), (1.0, "YYI"), (1.0, "ZZI"), (0.8, "IXX"), (0.8, "IYY"), (0.8, "IZZ"), (0.5, "ZII")]
p1 = order_of(first, terms, 1.0)
p2 = order_of(trotter2, terms, 1.0)
assert 0.85 < p1 < 1.15, f"first order measured as {p1}"
assert 1.85 < p2 < 2.15, f"second order measured as {p2}"
H = sum(c * mat(p) for c, p in terms)
assert np.linalg.norm(trotter2(terms, 1.0, 32) - expm(-1j * H), 2) < np.linalg.norm(first(terms, 1.0, 32) - expm(-1j * H), 2)
print("All tests passed!")
```

:::hint
Collect the half-step exponentials in a list `halves`; then $S_2$ is `reversed-product @ forward-product`. For the order: $\text{err}(16)/\text{err}(32) \approx 2^p$,
so $p = \log_2(\text{err}(16)/\text{err}(32))$.
:::

:::solution
```python
import numpy as np
from scipy.linalg import expm

def _mat(s):
    table = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
             "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1, -1])}
    M = np.array([[1.0 + 0j]])
    for ch in s:
        M = np.kron(M, table[ch])
    return M

def trotter2(terms, t, r):
    dt = t / r
    halves = [expm(-1j * c * dt / 2 * _mat(p)) for c, p in terms]
    D = halves[0].shape[0]
    fwd = np.eye(D, dtype=complex)
    for E in halves:              # e^{-i c_1 dt/2 P_1} acts first
        fwd = E @ fwd
    bwd = np.eye(D, dtype=complex)
    for E in reversed(halves):    # then the same factors in reverse order
        bwd = E @ bwd
    return np.linalg.matrix_power(bwd @ fwd, r)

def order_of(formula, terms, t):
    H = sum(c * _mat(p) for c, p in terms)
    U = expm(-1j * H * t)
    e16 = np.linalg.norm(formula(terms, t, 16) - U, 2)
    e32 = np.linalg.norm(formula(terms, t, 32) - U, 2)
    return np.log2(e16 / e32)
```
The step $S_2(\Delta) = \overleftarrow{\Pi}\,\overrightarrow{\Pi}$ satisfies $S_2(-\Delta) = S_2(\Delta)^{-1}$: running it backwards in time undoes it exactly. Writing
$S_2(\Delta) = e^{-iH\Delta + E_2\Delta^2 + E_3\Delta^3 + \cdots}$, this symmetry forces the even terms $E_2, E_4, \dots$ to vanish, so the one-step error is $O(\Delta^3)$ and the
total is $O(t^3/r^2)$. The measured exponent near 2 confirms it. The two middle half-steps of the last term merge into one full step, so the cost is
barely more than first order.
:::
:::

:::exercise [hard] How many steps for a physical observable?
Operator-norm bounds are pessimistic for a specific observable. For the 6-spin Heisenberg chain $H = \sum_{i=0}^{4}(X_iX_{i+1} + Y_iY_{i+1} + Z_iZ_{i+1})$ starting
from the Néel state $|010101\rangle$, write `z0_trotter(t, r)` returning $\langle Z_0\rangle$ at time $t$ after $r$ first-order brick-wall steps (even bonds
$(0,1), (2,3), (4,5)$ then odd bonds $(1,2), (3,4)$, each bond exponentiated exactly), and `min_steps(t, eps)` returning the smallest $r \ge 1$ with
$|\langle Z_0\rangle_{\text{Trotter}} - \langle Z_0\rangle_{\text{exact}}| \le \epsilon$ at time $t$.

```python starter
import numpy as np
from scipy.linalg import expm

def z0_trotter(t, r):
    # your code here
    pass

def min_steps(t, eps):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.linalg import expm
X = np.array([[0, 1], [1, 0]]); Y = np.array([[0, -1j], [1j, 0]]); Z = np.diag([1.0, -1.0])
b = np.kron(X, X) + np.kron(Y, Y) + np.kron(Z, Z)
n = 6
H = sum(np.kron(np.kron(np.eye(2 ** i), b), np.eye(2 ** (n - i - 2))) for i in range(n - 1))
neel = np.zeros(64, dtype=complex); neel[int("010101", 2)] = 1
Z0 = np.kron(Z, np.eye(32))
def exact(t):
    psi = expm(-1j * H * t) @ neel
    return np.vdot(psi, Z0 @ psi).real
assert np.isclose(z0_trotter(0.0, 1), 1.0), "qubit 0 starts in |0>: <Z0> = +1"
assert abs(z0_trotter(1.0, 1000) - exact(1.0)) < 1e-3, "many steps must converge to the exact value"
for t, eps in [(1.0, 0.05), (2.0, 0.02), (1.5, 0.01)]:
    r = min_steps(t, eps)
    assert abs(z0_trotter(t, r) - exact(t)) <= eps, "the returned r must meet the accuracy"
    assert r == 1 or abs(z0_trotter(t, r - 1) - exact(t)) > eps, "r must be the smallest such value"
print("All tests passed!")
```

:::solution
```python
import numpy as np
from scipy.linalg import expm

_X = np.array([[0, 1], [1, 0]]); _Y = np.array([[0, -1j], [1j, 0]]); _Z = np.diag([1.0, -1.0])
_B = np.kron(_X, _X) + np.kron(_Y, _Y) + np.kron(_Z, _Z)
_N = 6

def _apply_bond(psi, G, i):
    T = psi.reshape([2] * _N)
    T = np.tensordot(G.reshape(2, 2, 2, 2), T, axes=([2, 3], [i, i + 1]))
    return np.moveaxis(T, [0, 1], [i, i + 1]).reshape(-1)

def _z0(psi):
    p = np.abs(psi) ** 2
    return p[:32].sum() - p[32:].sum()        # qubit 0 is the most significant bit

def z0_trotter(t, r):
    psi = np.zeros(2 ** _N, dtype=complex); psi[int("010101", 2)] = 1
    G = expm(-1j * _B * t / r)
    for _ in range(r):
        for i in (0, 2, 4, 1, 3):
            psi = _apply_bond(psi, G, i)
    return _z0(psi)

def _exact(t):
    H = sum(np.kron(np.kron(np.eye(2 ** i), _B), np.eye(2 ** (_N - i - 2))) for i in range(_N - 1))
    psi = np.zeros(2 ** _N, dtype=complex); psi[int("010101", 2)] = 1
    psi = expm(-1j * H * t) @ psi
    return _z0(psi)

def min_steps(t, eps):
    target = _exact(t)
    r = 1
    while abs(z0_trotter(t, r) - target) > eps:
        r += 1
    return r
```
For the three test cases the scan returns 15, 78 and 53 steps. The operator-norm bound $t^2\|[A,B]\|/(2\epsilon)$, with $A$ and $B$ the even and odd
layers ($\|[A,B]\| \approx 21.7$), would demand about 220, 2,170 and 2,440: more than ten times as many, because a single local observable is much less
sensitive than the full unitary. This is why experiments budget Trotter steps by checking convergence of the quantity they care about (or by extrapolating
in $1/r$), not from the worst-case bound. Note that the error need not be monotone in $r$, so "smallest $r$ that works" is found by a scan, not a formula.
:::
:::

:::summary
- Hamiltonian simulation builds $e^{-iHt}$ from gates; physical Hamiltonians are local sums of Pauli strings $H = \sum_jc_jP_j$ with $c_j = \mathrm{tr}(P_jH)/2^n$.
- $e^{-i\theta P} = \cos\theta I - i\sin\theta P$; in gates it is a basis change, a CNOT ladder computing the parity, $R_z(2\theta)$, and the reverse.
- First-order Trotter error after time $t$ is at most $\frac{t^2}{2r}\|[A,B]\|$, so $r = O(t^2/\epsilon)$ steps; the symmetric second-order formula gives $O(t^3/r^2)$.
- Commuting terms can share a layer exactly; brick-wall circuits put the error only in the commutators between layers.
- Commutator bounds are worst case; measured errors, especially for local observables, are usually much smaller.
- Qubitisation and related methods reach the optimal $O(t + \log1/\epsilon)$; combined with phase estimation, Hamiltonian simulation measures energies.
:::
