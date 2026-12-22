---
title: "Density matrices and noise"
minutes: 105
objectives:
  - "Describe mixed states with density matrices and tell them apart from superpositions"
  - "Compute reduced states with the partial trace and quantify entanglement with entropy, negativity and concurrence"
  - "Write noise as quantum channels in Kraus form and describe their action on the Bloch ball"
  - "Relate amplitude damping and dephasing to the $T_1$ and $T_2$ times quoted for real hardware"
  - "Build a density-matrix simulator for noisy circuits and measure fidelity and trace distance"
---

A real qubit in a superconducting processor keeps a superposition for perhaps a hundred
microseconds. After that, something is lost, but what exactly? If you prepare $|+\rangle$, wait, and
measure in the $Z$ basis, you still get 0 and 1 half the time each, just as at the start. The
damage only shows when you measure in the $X$ basis: what used to give $+$ every time now gives
$+$ and $-$ at random. A state vector cannot describe "a qubit that is $|0\rangle$ or $|1\rangle$ with
probability one half each, and not a superposition". You need a new object, the **density
matrix**, and a new kind of operation, the **quantum channel**. Every serious discussion of real
hardware, error correction (lesson 7) and the module project uses them.

## Density matrices

Suppose a device prepares state $|\psi_k\rangle$ with probability $p_k$, and you do not know which. This **ensemble** $\{p_k, |\psi_k\rangle\}$ gives measurement
outcome $m$ (with projector $\Pi_m$) with probability $\sum_kp_k\langle\psi_k|\Pi_m|\psi_k\rangle = \mathrm{tr}\big(\Pi_m\sum_kp_k|\psi_k\rangle\langle\psi_k|\big)$. All predictions depend on
the ensemble only through one matrix.

:::definition Density matrix
The **density matrix** of the ensemble $\{p_k, |\psi_k\rangle\}$ is $\rho = \sum_kp_k|\psi_k\rangle\langle\psi_k|$. Born's rule becomes $P(m) = \mathrm{tr}(\Pi_m\rho)$, an expectation value
is $\langle O\rangle = \mathrm{tr}(O\rho)$, and a unitary acts as $\rho\mapsto U\rho U^\dagger$. A matrix is a valid density matrix if and only if it is **Hermitian**, has
**trace 1**, and is **positive semidefinite** (all eigenvalues $\ge 0$).
:::

A state with $\rho = |\psi\rangle\langle\psi|$ is **pure**; any other is **mixed**. The **purity** $\mathrm{tr}(\rho^2)$ is 1 for pure states and less for mixed ones, down to $1/d$ for the
**maximally mixed state** $I/d$. Different ensembles can give the same $\rho$ (an equal mixture of $|0\rangle, |1\rangle$ and an equal mixture of $|+\rangle, |-\rangle$ are both $I/2$);
since only $\rho$ enters any prediction, they are physically identical.

**The Bloch ball.** Every one-qubit density matrix can be written
$$
\rho = \frac{I + r_xX + r_yY + r_zZ}{2}, \qquad \vec r = (\mathrm{tr}\rho X, \mathrm{tr}\rho Y, \mathrm{tr}\rho Z), \qquad |\vec r| \le 1 .
$$
The eigenvalues are $(1\pm|\vec r|)/2$, so positivity is exactly $|\vec r|\le1$, and the purity is $(1 + |\vec r|^2)/2$. Pure states sit on the Bloch **sphere** of qc-300;
mixed states fill the inside of the **ball**, with $I/2$ at the centre.

```python run
import numpy as np

X = np.array([[0, 1], [1, 0]]); Y = np.array([[0, -1j], [1j, 0]]); Z = np.diag([1.0, -1.0])
ket0 = np.array([1, 0]); ket1 = np.array([0, 1]); plus = (ket0 + ket1) / np.sqrt(2)

def dm(v):
    v = np.asarray(v, dtype=complex)
    return np.outer(v, v.conj())

def bloch(rho):
    return np.real([np.trace(rho @ P) for P in (X, Y, Z)])

superposition = dm(plus)
mixture = 0.5 * dm(ket0) + 0.5 * dm(ket1)
for name, rho in [("|+><+|", superposition), ("50/50 mixture of |0>,|1>", mixture)]:
    pZ0 = np.trace(dm(ket0) @ rho).real
    pXp = np.trace(dm(plus) @ rho).real
    print(f"{name:26s} P(0 in Z basis) = {pZ0:.2f}  P(+ in X basis) = {pXp:.2f}"
          f"  purity = {np.trace(rho @ rho).real:.2f}  Bloch vector = {bloch(rho).round(3)}")

mix_pm = 0.5 * dm(plus) + 0.5 * dm((ket0 - ket1) / np.sqrt(2))
print("mixture of |+>,|-> equals mixture of |0>,|1>?", np.allclose(mix_pm, mixture))
```

## Subsystems, the partial trace and entanglement

For a state of two systems $A$ and $B$, what is "the state of $A$ alone"? It is the matrix that reproduces every measurement on $A$: for all $O_A$,
$\mathrm{tr}(O_A\rho_A) = \mathrm{tr}\big((O_A\otimes I_B)\rho_{AB}\big)$. The unique solution is the **partial trace**
$$
\rho_A = \mathrm{tr}_B\,\rho_{AB}, \qquad (\rho_A)_{ii'} = \sum_j(\rho_{AB})_{ij,\,i'j} .
$$
In code: reshape $\rho_{AB}$ to $(d_A, d_B, d_A, d_B)$ and sum the diagonal of the two $B$ axes (`np.einsum('ijkj->ik', ...)`).

For the Bell state $|\Phi^+\rangle = (|00\rangle + |11\rangle)/\sqrt2$, the partial trace gives $\rho_A = I/2$: the whole is pure, but each part is maximally mixed. This is the
density-matrix view of entanglement, and it is also the mechanism of **decoherence**: a qubit that becomes entangled with an environment you do not track
looks mixed to you.

:::theorem Schmidt decomposition
Every pure state of $AB$ can be written $|\psi\rangle = \sum_k\sqrt{\lambda_k}\,|a_k\rangle|b_k\rangle$ with orthonormal $\{|a_k\rangle\}$, $\{|b_k\rangle\}$ and $\lambda_k\ge0$, $\sum\lambda_k = 1$.
The $\lambda_k$ are the eigenvalues of both $\rho_A$ and $\rho_B$.
:::

*Proof.* Arrange the amplitudes $\psi_{ij}$ as a $d_A\times d_B$ matrix $M$ and take its singular value decomposition $M = U\Sigma V^\dagger$; the columns of $U$ and $V^*$ give the
bases and $\sqrt{\lambda_k} = \Sigma_{kk}$. Then $\rho_A = MM^\dagger = U\Sigma^2U^\dagger$. $\square$

**Measuring entanglement.** For pure states the right measure is the **entanglement entropy**, the von Neumann entropy of either part,
$$
S(\rho_A) = -\mathrm{tr}\,\rho_A\log_2\rho_A = -\sum_k\lambda_k\log_2\lambda_k ,
$$
which is 0 for product states and 1 ebit for a Bell state. For **mixed** states, entropy of a part no longer measures entanglement (a product of two mixed states has
entropy but no entanglement). Two computable measures for small systems:

* The **negativity**. The **partial transpose** $\rho^{T_B}$ transposes only the $B$ indices. For a separable state $\rho = \sum_kp_k\rho_A^k\otimes\rho_B^k$, $\rho^{T_B} = \sum_kp_k\rho_A^k\otimes(\rho_B^k)^T$
  is still a valid density matrix, so it has no negative eigenvalues (the **Peres-Horodecki** criterion). The negativity $\mathcal N = \sum(\text{negative eigenvalues' magnitudes})$
  therefore certifies entanglement when it is positive; for two qubits $\mathcal N > 0$ is also necessary.
* The **concurrence** of a two-qubit state (Wootters, 1998): with $\tilde\rho = (Y\otimes Y)\rho^*(Y\otimes Y)$ and $\mu_1\ge\dots\ge\mu_4$ the square roots of the eigenvalues of $\rho\tilde\rho$,
  $C = \max(0, \mu_1 - \mu_2 - \mu_3 - \mu_4)$. It is 1 for Bell states and 0 exactly for separable states.

```python run
import numpy as np

def partial_trace(rho, keep, n):
    """Trace out every qubit not in `keep` (a sorted list) from an n-qubit density matrix."""
    T = rho.reshape([2] * (2 * n))
    letters = "abcdefghijklmnopqrstuvwxyz"
    row = list(letters[:n]); col = list(letters[n:2 * n])
    for q in range(n):
        if q not in keep:
            col[q] = row[q]                          # same letter: summed (traced) by einsum
    out = "".join(row[q] for q in keep) + "".join(col[q] for q in keep)
    r = np.einsum("".join(row) + "".join(col) + "->" + out, T)
    d = 2 ** len(keep)
    return r.reshape(d, d)

def entropy(rho):
    w = np.linalg.eigvalsh(rho)
    w = w[w > 1e-12]
    return abs(float(np.sum(w * np.log2(w))))

def negativity(rho):
    T = rho.reshape(2, 2, 2, 2).transpose(0, 3, 2, 1).reshape(4, 4)   # transpose qubit B's indices
    w = np.linalg.eigvalsh(T)
    return abs(float(w[w < -1e-12].sum()))

def concurrence(rho):
    YY = np.kron([[0, -1j], [1j, 0]], [[0, -1j], [1j, 0]])
    mu = np.sqrt(np.abs(np.linalg.eigvals(rho @ YY @ rho.conj() @ YY)))
    mu = np.sort(mu)[::-1]
    return float(max(0, mu[0] - mu[1] - mu[2] - mu[3]))

bell = np.array([1, 0, 0, 1]) / np.sqrt(2)
rho = np.outer(bell, bell.conj())
print("Bell: rho_A =", partial_trace(rho, [0], 2).real.round(3).tolist(), " S(A) =", entropy(partial_trace(rho, [0], 2)))
for theta in (0.0, 0.3, 0.6, np.pi / 4):
    psi = np.array([np.cos(theta), 0, 0, np.sin(theta)])
    r = np.outer(psi, psi)
    print(f"cos(t)|00>+sin(t)|11>, t={theta:.3f}: S = {entropy(partial_trace(r, [0], 2)):.3f} ebit,"
          f" negativity = {negativity(r):.3f}, concurrence = {concurrence(r):.3f}")

print("\nWerner state p|Bell><Bell| + (1-p) I/4:")
for p in (0.2, 1/3, 0.4, 0.7, 1.0):
    w = p * rho + (1 - p) * np.eye(4) / 4
    print(f"  p={p:.3f}: negativity {negativity(w):.3f}  concurrence {concurrence(w):.3f}  S(A) = {entropy(partial_trace(w, [0], 2)):.3f}")
```

The Werner state shows why the entropy of a part fails for mixed states: $S(A) = 1$ for every $p$, yet the state is entangled only for $p > 1/3$, where negativity and
concurrence become positive.

## Quantum channels and Kraus operators

Noise is what happens when the qubit interacts with an environment. Model it as a unitary $V$ on system plus environment, starting from $\rho\otimes|e_0\rangle\langle e_0|$, followed
by tracing out the environment:
$$
\mathcal E(\rho) = \mathrm{tr}_E\big[V(\rho\otimes|e_0\rangle\langle e_0|)V^\dagger\big] = \sum_kK_k\rho K_k^\dagger, \qquad K_k = \langle e_k|V|e_0\rangle .
$$
The **Kraus operators** $K_k$ satisfy the **completeness relation** $\sum_kK_k^\dagger K_k = I$ (which is $V^\dagger V = I$ projected), and that is all a channel needs: every
**completely positive, trace-preserving** (CPTP) map has a Kraus form, and every Kraus form defines one. "Completely positive" means the map stays valid when applied to
half of an entangled state; the transpose is the classic map that is positive but not completely positive (it is exactly the partial transpose above).

The standard one-qubit channels, with what they do to the Bloch vector $(r_x, r_y, r_z)$:

| Channel | Kraus operators | Bloch vector afterwards |
|---|---|---|
| bit flip, prob. $p$ | $\sqrt{1-p}\,I,\ \sqrt p\,X$ | $(r_x,\ (1-2p)r_y,\ (1-2p)r_z)$ |
| phase flip, prob. $p$ | $\sqrt{1-p}\,I,\ \sqrt p\,Z$ | $((1-2p)r_x,\ (1-2p)r_y,\ r_z)$ |
| depolarising, $p$ | $\sqrt{1-\frac{3p}{4}}I,\ \frac{\sqrt p}{2}X,\ \frac{\sqrt p}{2}Y,\ \frac{\sqrt p}{2}Z$ | $(1-p)\vec r$ |
| amplitude damping, $\gamma$ | $\begin{pmatrix}1&0\\0&\sqrt{1-\gamma}\end{pmatrix},\ \begin{pmatrix}0&\sqrt\gamma\\0&0\end{pmatrix}$ | $(\sqrt{1-\gamma}\,r_x,\ \sqrt{1-\gamma}\,r_y,\ \gamma + (1-\gamma)r_z)$ |
| phase damping, $\lambda$ | $\begin{pmatrix}1&0\\0&\sqrt{1-\lambda}\end{pmatrix},\ \begin{pmatrix}0&0\\0&\sqrt\lambda\end{pmatrix}$ | $(\sqrt{1-\lambda}\,r_x,\ \sqrt{1-\lambda}\,r_y,\ r_z)$ |

The depolarising channel can be written $\mathcal E(\rho) = (1-p)\rho + p\,I/2$: with probability $p$ the qubit is replaced by junk. Amplitude damping models energy
relaxation ($|1\rangle$ decays to $|0\rangle$ by emitting a photon): it shrinks the ball *and* pulls it towards the north pole. Phase damping only shrinks the equator: populations
are kept but coherences decay.

```python run
import numpy as np

I2 = np.eye(2); X = np.array([[0, 1], [1, 0]]); Y = np.array([[0, -1j], [1j, 0]]); Z = np.diag([1.0, -1.0])

def apply_channel(rho, kraus):
    return sum(K @ rho @ K.conj().T for K in kraus)

def bloch(rho):
    return np.real([np.trace(rho @ P) for P in (X, Y, Z)])

def channels(p):
    return {
        "bit flip":     [np.sqrt(1 - p) * I2, np.sqrt(p) * X],
        "phase flip":   [np.sqrt(1 - p) * I2, np.sqrt(p) * Z],
        "depolarising": [np.sqrt(1 - 3 * p / 4) * I2] + [np.sqrt(p) / 2 * P for P in (X, Y, Z)],
        "amp. damping": [np.array([[1, 0], [0, np.sqrt(1 - p)]]), np.array([[0, np.sqrt(p)], [0, 0]])],
        "phase damping": [np.array([[1, 0], [0, np.sqrt(1 - p)]]), np.array([[0, 0], [0, np.sqrt(p)]])],
    }

r = np.array([0.6, 0.0, -0.8])                           # a pure state, on the sphere
rho = (I2 + r[0] * X + r[1] * Y + r[2] * Z) / 2
for name, kraus in channels(0.3).items():
    complete = np.allclose(sum(K.conj().T @ K for K in kraus), I2)
    print(f"{name:14s} complete: {complete}   Bloch {r} -> {bloch(apply_channel(rho, kraus)).round(4)}")
```

## $T_1$, $T_2$ and real hardware

Hardware data sheets quote two times. Continuous amplitude damping for a time $t$ composes to a single amplitude-damping channel with $\gamma(t) = 1 - e^{-t/T_1}$:
the excited-state population decays as $P_1(t) = P_1(0)e^{-t/T_1}$, and $T_1$ is the **relaxation time**. The coherence (the length of the Bloch vector's
equatorial part, $|\rho_{01}|$) decays as $e^{-t/T_2}$, the **dephasing time**. Amplitude damping alone already shrinks $r_x$ by $\sqrt{1-\gamma} = e^{-t/2T_1}$, so pure
relaxation gives $T_2 = 2T_1$; extra phase damping with its own rate $1/T_\phi$ adds:
$$
\frac{1}{T_2} = \frac{1}{2T_1} + \frac{1}{T_\phi}, \qquad\text{so always } T_2 \le 2T_1 .
$$
Typical values today: superconducting transmons $T_1, T_2 \sim 100$-$300\ \mu$s with two-qubit gates of $20$-$100$ ns; trapped ions have coherence times of seconds or
more but gates of tens of microseconds. What matters is the ratio of coherence time to gate time, and the gate errors themselves, typically $10^{-3}$ to $10^{-2}$ for
two-qubit gates.

**Measuring closeness.** Two standard distances between states:

* **Fidelity** $F(\rho, \sigma) = \big(\mathrm{tr}\sqrt{\sqrt\rho\,\sigma\sqrt\rho}\big)^2$, which reduces to $\langle\psi|\sigma|\psi\rangle$ when $\rho = |\psi\rangle\langle\psi|$ is pure.
* **Trace distance** $D(\rho, \sigma) = \frac12\mathrm{tr}|\rho - \sigma|$ (half the sum of the absolute eigenvalues of $\rho - \sigma$). It has an operational meaning: the
  best possible single-shot guess of which of the two states you were given succeeds with probability $\frac12(1 + D)$ (the Helstrom bound). For qubits it is half the
  Euclidean distance between Bloch vectors.

:::example Coherence after a wait
**Problem.** A qubit with $T_1 = 100\ \mu$s and $T_2 = 80\ \mu$s is prepared in $|+\rangle$ and left idle for $40\ \mu$s. Find its Bloch vector, the probability of $+$ in an $X$
measurement, and the fidelity with $|+\rangle$.

**Plan.** Populations relax with $T_1$, coherences decay with $T_2$.

**Solution.**

1. Initially $\vec r = (1, 0, 0)$.
2. The $z$ component relaxes towards $+1$ (the ground state $|0\rangle$): $r_z(t) = 1 - (1 - r_z(0))e^{-t/T_1} = 1 - e^{-0.4} = 0.330$.
3. The $x$ component decays: $r_x(t) = e^{-t/T_2} = e^{-0.5} = 0.607$.
4. $P(+) = \mathrm{tr}(\rho|+\rangle\langle+|) = (1 + r_x)/2 = 0.803$, which is also the fidelity with the pure state $|+\rangle$.

**Check.** $T_2 = 80 \le 2T_1 = 200$, so this is physical; the extra dephasing rate is $1/T_\phi = 1/80 - 1/200 = 0.0075\ \mu\text{s}^{-1}$. The Bloch vector has length
$\sqrt{0.607^2 + 0.330^2} = 0.69 < 1$: the state is mixed.
:::

## A density-matrix simulator

To simulate noisy circuits, store $\rho$ for $n$ qubits as a tensor with $2n$ axes, $\rho[i_0, \dots, i_{n-1}, j_0, \dots, j_{n-1}]$. A gate $U$ on qubit $k$ contracts $U$ with row
axis $k$ and $U^*$ with column axis $n+k$; a channel is a sum of such Kraus conjugations. Memory is $4^n$ numbers, the square of a state-vector simulator's, so about 13
qubits is a comfortable laptop limit. (Large noisy simulations instead sample **quantum trajectories**: run a state vector and apply a randomly chosen Kraus operator
at each noise location, then average over runs.)

```python run
import numpy as np

class DensitySim:
    def __init__(self, n):
        self.n = n
        self.rho = np.zeros([2] * (2 * n), dtype=complex)
        self.rho[(0,) * (2 * n)] = 1

    def _conj(self, K, qubits):
        """rho -> K rho K^dagger for a gate K on the given qubits (1 or 2)."""
        n, m = self.n, len(qubits)
        K = K.reshape([2] * (2 * m))
        rows = list(qubits); cols = [n + q for q in qubits]
        r = np.tensordot(K, self.rho, axes=(list(range(m, 2 * m)), rows))
        r = np.moveaxis(r, list(range(m)), rows)
        r = np.tensordot(K.conj(), r, axes=(list(range(m, 2 * m)), cols))
        return np.moveaxis(r, list(range(m)), cols)

    def gate(self, U, *qubits):
        self.rho = self._conj(U, qubits)

    def channel(self, kraus, *qubits):
        self.rho = sum(self._conj(K, qubits) for K in kraus)

    def matrix(self):
        d = 2 ** self.n
        return self.rho.reshape(d, d)

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
CNOT = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]])
P = [np.eye(2), np.array([[0, 1], [1, 0]]), np.array([[0, -1j], [1j, 0]]), np.diag([1, -1])]
def depol1(p):
    return [np.sqrt(1 - 3 * p / 4) * P[0]] + [np.sqrt(p) / 2 * Q for Q in P[1:]]

def noisy_ghz(n, p1, p2):
    sim = DensitySim(n)
    sim.gate(H, 0); sim.channel(depol1(p1), 0)
    for q in range(n - 1):
        sim.gate(CNOT, q, q + 1)
        sim.channel(depol1(p2), q); sim.channel(depol1(p2), q + 1)   # noise on both qubits
    return sim.matrix()

for n in (2, 3, 4, 5):
    ghz = np.zeros(2 ** n); ghz[0] = ghz[-1] = 1 / np.sqrt(2)
    for p2 in (0.0, 0.01, 0.05):
        rho = noisy_ghz(n, 0.001, p2)
        print(f"n={n} p2={p2:.2f}: fidelity with GHZ = {np.real(ghz @ rho @ ghz):.4f}, purity = {np.trace(rho @ rho).real:.4f}")
```

Fidelity falls roughly like $(1 - \text{error per gate})^{\#\text{gates}}$: noise compounds with circuit size. This is the quantitative reason why deep algorithms (phase
estimation, Shor) need error correction.

:::example Dephasing of a GHZ state
**Problem.** Each qubit of the $n$-qubit GHZ state $(|0\cdots0\rangle + |1\cdots1\rangle)/\sqrt2$ suffers an independent phase flip with probability $p$. Find the fidelity.

**Plan.** In the density matrix $\frac12(|0^n\rangle\langle0^n| + |0^n\rangle\langle1^n| + |1^n\rangle\langle0^n| + |1^n\rangle\langle1^n|)$, see what $Z_q$ does to each block.

**Solution.**

1. $Z_q$ leaves $|0^n\rangle$ alone and multiplies $|1^n\rangle$ by $-1$. So it keeps the diagonal blocks and flips the sign of the two off-diagonal blocks.
2. One phase-flip channel therefore multiplies the off-diagonal blocks by $(1-p) - p = 1 - 2p$.
3. With $n$ independent channels they are multiplied by $(1-2p)^n$.
4. $F = \langle\text{GHZ}|\rho|\text{GHZ}\rangle = \frac14(1 + 1 + 2(1-2p)^n) = \frac{1 + (1-2p)^n}{2}$.

**Check.** The *coherence* decays exponentially in $n$, $n$ times faster than one qubit's. This fragility is also what makes GHZ states useful in sensing, where the
phase they accumulate grows $n$ times faster too. You will verify the formula numerically in an exercise.
:::

:::warning Common mistakes
1. **Confusing a mixture with a superposition.** $\frac12(|0\rangle\langle0| + |1\rangle\langle1|)$ and $|+\rangle\langle+|$ give the same $Z$ statistics; only measurements in other bases tell them apart.
2. **Taking the partial trace over the wrong axes.** With qubit 0 most significant, `rho.reshape(2, 2, 2, 2)` has axes (row q0, row q1, col q0, col q1). Tracing qubit 1 sums axes 1 and 3.
3. **Forgetting $K^\dagger$ or completeness.** A channel is $\sum_kK\rho K^\dagger$; check $\sum_kK_k^\dagger K_k = I$, or the trace will drift.
4. **Using entropy of a part as an entanglement measure for mixed states.** The Werner state has $S(A) = 1$ even when it is separable. Use negativity or concurrence.
5. **Mixing up the two conventions for depolarising noise.** "$\rho\to(1-p)\rho + pI/2$" and "apply $X$, $Y$ or $Z$ each with probability $p/3$" are different $p$'s ($p_{\text{Pauli}} = 3p/4$). Check which one a paper or library uses.
:::

:::quiz Quick check
- q: 'Which of these is a valid one-qubit density matrix?'
  options: ['$\begin{pmatrix}0.7&0.2\\0.2&0.3\end{pmatrix}$', '$\begin{pmatrix}0.7&0.6\\0.6&0.3\end{pmatrix}$', '$\begin{pmatrix}0.5&0\\0&0.6\end{pmatrix}$', '$\begin{pmatrix}0.5&0.5i\\0.5i&0.5\end{pmatrix}$']
  answer: A
  solution: |
    1. A: Hermitian, trace 1, determinant $0.21 - 0.04 = 0.17 > 0$, so both eigenvalues are positive. Valid.
    2. B: determinant $0.21 - 0.36 < 0$, so one eigenvalue is negative.
    3. C: trace 1.1.
    4. D: not Hermitian (the off-diagonal entries are not complex conjugates).
- q: 'What is the reduced state of qubit 0 for $(|00\rangle + |11\rangle)/\sqrt2$?'
  options: ['$I/2$', '$|0\rangle\langle0|$', '$|+\rangle\langle+|$', 'It is undefined, because the qubits are entangled']
  answer: A
  solution: |
    1. $\rho_A = \mathrm{tr}_B\rho = \frac12(|0\rangle\langle0| + |1\rangle\langle1|) = I/2$: **A**.
    2. The cross terms $|00\rangle\langle11|$ vanish under the partial trace because $\langle1|0\rangle = 0$ on qubit B. Reduced states always exist; for entangled pure states they are mixed.
- q: 'Which channels leave the $Z$ populations of a qubit unchanged? Select all that apply.'
  type: multi
  options: ['Phase flip', 'Phase damping', 'Amplitude damping', 'Bit flip']
  answer: [A, B]
  solution: |
    1. Phase flip and phase damping only shrink $r_x, r_y$; $r_z$ (and so $P(0), P(1)$) is untouched: **A, B**.
    2. Amplitude damping moves $r_z$ towards $+1$; bit flip shrinks $r_z$ by $1-2p$.
- q: 'A qubit has $T_1 = 50\ \mu$s. Which value of $T_2$ is impossible?'
  options: ['$120\ \mu$s', '$100\ \mu$s', '$60\ \mu$s', '$20\ \mu$s']
  answer: A
  solution: |
    1. $1/T_2 = 1/(2T_1) + 1/T_\phi \ge 1/(2T_1)$, so $T_2 \le 2T_1 = 100\ \mu$s.
    2. $120\ \mu$s exceeds that: **A**. The others are allowed; $100$ is the relaxation-limited case.
:::

## Exercises

:::exercise [easy] Is it a density matrix?
Write `is_density_matrix(rho, tol=1e-9)` returning `True` exactly when `rho` is Hermitian, has trace 1 and has no eigenvalue below `-tol`.

```python starter
import numpy as np

def is_density_matrix(rho, tol=1e-9):
    # your code here
    pass
```

```python tests
import numpy as np
assert is_density_matrix(np.array([[0.7, 0.2], [0.2, 0.3]]))
assert not is_density_matrix(np.array([[0.7, 0.6], [0.6, 0.3]])), "negative eigenvalue"
assert not is_density_matrix(np.array([[0.5, 0], [0, 0.6]])), "trace 1.1"
assert not is_density_matrix(np.array([[0.5, 0.5j], [0.5j, 0.5]])), "not Hermitian"
assert is_density_matrix(np.eye(4) / 4)
v = np.array([1, 1j, 0, 1]) / np.sqrt(3)
assert is_density_matrix(np.outer(v, v.conj()))
print("All tests passed!")
```

:::solution
```python
import numpy as np

def is_density_matrix(rho, tol=1e-9):
    rho = np.asarray(rho, dtype=complex)
    if not np.allclose(rho, rho.conj().T, atol=tol):
        return False
    if not np.isclose(np.trace(rho).real, 1, atol=tol):
        return False
    return bool(np.linalg.eigvalsh(rho).min() >= -tol)
```
`eigvalsh` assumes a Hermitian input, so check Hermiticity first. A small tolerance is essential: rounding makes eigenvalues of a pure state's density matrix come out as
$-10^{-17}$ rather than 0.
:::
:::

:::exercise [easy] Bloch vector and purity
Write `bloch_and_purity(rho)` returning the Bloch vector $(r_x, r_y, r_z)$ of a one-qubit density matrix as a NumPy array and its purity $\mathrm{tr}\rho^2$, and check the identity
$\mathrm{tr}\rho^2 = (1 + |\vec r|^2)/2$.

```python starter
import numpy as np

def bloch_and_purity(rho):
    # your code here
    pass
```

```python tests
import numpy as np
r, p = bloch_and_purity(np.eye(2) / 2)
assert np.allclose(r, 0) and np.isclose(p, 0.5)
plus_i = np.array([1, 1j]) / np.sqrt(2)
r, p = bloch_and_purity(np.outer(plus_i, plus_i.conj()))
assert np.allclose(r, [0, 1, 0]) and np.isclose(p, 1), "|+i> points along +y"
rng = np.random.default_rng(1)
for _ in range(20):
    v = rng.normal(size=3); v *= rng.uniform(0, 1) / np.linalg.norm(v)
    rho = (np.eye(2) + v[0] * np.array([[0, 1], [1, 0]]) + v[1] * np.array([[0, -1j], [1j, 0]]) + v[2] * np.diag([1, -1])) / 2
    r, p = bloch_and_purity(rho)
    assert np.allclose(r, v) and np.isclose(p, (1 + v @ v) / 2)
print("All tests passed!")
```

:::solution
```python
import numpy as np

def bloch_and_purity(rho):
    X = np.array([[0, 1], [1, 0]]); Y = np.array([[0, -1j], [1j, 0]]); Z = np.diag([1, -1])
    r = np.real([np.trace(rho @ P) for P in (X, Y, Z)])
    return r, float(np.trace(rho @ rho).real)
```
Since $\mathrm{tr}(\sigma_a\sigma_b) = 2\delta_{ab}$ and Paulis are traceless, squaring $\rho = (I + \vec r\cdot\vec\sigma)/2$ and taking the trace gives $\frac14(2 + 2|\vec r|^2) = (1 + |\vec r|^2)/2$.
So purity measures the distance from the centre of the Bloch ball.
:::
:::

:::exercise [medium] The partial trace
Write `partial_trace(rho, keep, n)` returning the reduced density matrix of the qubits listed in `keep` (sorted) from an $n$-qubit density matrix, qubit 0 most
significant.

```python starter
import numpy as np

def partial_trace(rho, keep, n):
    # your code here
    pass
```

```python tests
import numpy as np
bell = np.array([1, 0, 0, 1]) / np.sqrt(2)
assert np.allclose(partial_trace(np.outer(bell, bell), [0], 2), np.eye(2) / 2)
rng = np.random.default_rng(0)
def rdm(d):
    A = rng.normal(size=(d, d)) + 1j * rng.normal(size=(d, d)); R = A @ A.conj().T; return R / np.trace(R)
a, b, c = rdm(2), rdm(2), rdm(2)
big = np.kron(np.kron(a, b), c)
assert np.allclose(partial_trace(big, [0], 3), a)
assert np.allclose(partial_trace(big, [1], 3), b)
assert np.allclose(partial_trace(big, [0, 2], 3), np.kron(a, c))
assert np.allclose(partial_trace(big, [0, 1, 2], 3), big)
R = rdm(16)
O = rng.normal(size=(4, 4)); O = O + O.T
lhs = np.trace(O @ partial_trace(R, [1, 3], 4))
full = np.zeros((16, 16), dtype=complex)
for i in range(16):
    for j in range(16):
        bi = [(i >> (3 - k)) & 1 for k in range(4)]; bj = [(j >> (3 - k)) & 1 for k in range(4)]
        if bi[0] == bj[0] and bi[2] == bj[2]:
            full[i, j] = O[2 * bi[1] + bi[3], 2 * bj[1] + bj[3]]
assert np.isclose(lhs, np.trace(full @ R)), "tr(O rho_keep) must equal tr((O on kept qubits) rho)"
print("All tests passed!")
```

:::hint
Reshape to $2n$ axes. Give every row axis and every column axis a letter for `np.einsum`; for traced qubits use the *same* letter for the row and column axis, which
makes `einsum` sum the diagonal. The output lists the kept row letters, then the kept column letters.
:::

:::solution
```python
import numpy as np

def partial_trace(rho, keep, n):
    T = np.asarray(rho).reshape([2] * (2 * n))
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    row = list(letters[:n]); col = list(letters[n:2 * n])
    for q in range(n):
        if q not in keep:
            col[q] = row[q]
    out = "".join(row[q] for q in keep) + "".join(col[q] for q in keep)
    d = 2 ** len(keep)
    return np.einsum("".join(row) + "".join(col) + "->" + out, T).reshape(d, d)
```
Repeating an index in `einsum` without listing it in the output sums over it with the two axes tied together: exactly $\sum_j\rho_{\dots j\dots,\dots j\dots}$. The last test checks
the defining property, $\mathrm{tr}(O\rho_{\text{keep}}) = \mathrm{tr}((O\otimes I)\rho)$, with $O$ acting on qubits 1 and 3 of four.
:::
:::

:::exercise [medium] Channels on the Bloch ball
Write `depolarizing(p)` and `amplitude_damping(gamma)` returning lists of Kraus operators, and `apply_channel(rho, kraus)`. The tests check completeness and the Bloch-vector
formulas in the lesson's table, and that 100 small amplitude-damping steps compose to one with $\gamma_{\text{total}} = 1 - (1-\gamma)^{100}$.

```python starter
import numpy as np

def depolarizing(p):
    # your code here
    pass

def amplitude_damping(gamma):
    # your code here
    pass

def apply_channel(rho, kraus):
    # your code here
    pass
```

```python tests
import numpy as np
X = np.array([[0, 1], [1, 0]]); Y = np.array([[0, -1j], [1j, 0]]); Z = np.diag([1.0, -1.0])
def rho_of(r): return (np.eye(2) + r[0] * X + r[1] * Y + r[2] * Z) / 2
def bl(rho): return np.real([np.trace(rho @ P) for P in (X, Y, Z)])
for p in (0.0, 0.1, 0.5, 1.0):
    for ks in (depolarizing(p), amplitude_damping(p)):
        assert np.allclose(sum(K.conj().T @ K for K in ks), np.eye(2)), "completeness"
r = np.array([0.3, -0.5, 0.6])
assert np.allclose(bl(apply_channel(rho_of(r), depolarizing(0.2))), 0.8 * r)
g = 0.36
assert np.allclose(bl(apply_channel(rho_of(r), amplitude_damping(g))), [0.8 * 0.3, 0.8 * -0.5, g + (1 - g) * 0.6])
rho = rho_of(np.array([0, 0, -1.0]))     # |1>
for _ in range(100):
    rho = apply_channel(rho, amplitude_damping(0.01))
assert np.isclose(rho[1, 1].real, 0.99 ** 100), "excited population decays exponentially"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def depolarizing(p):
    I = np.eye(2); X = np.array([[0, 1], [1, 0]])
    Y = np.array([[0, -1j], [1j, 0]]); Z = np.diag([1.0, -1.0])
    return [np.sqrt(1 - 3 * p / 4) * I] + [np.sqrt(p) / 2 * P for P in (X, Y, Z)]

def amplitude_damping(gamma):
    return [np.array([[1, 0], [0, np.sqrt(1 - gamma)]]),
            np.array([[0, np.sqrt(gamma)], [0, 0]])]

def apply_channel(rho, kraus):
    return sum(K @ rho @ K.conj().T for K in kraus)
```
For the depolarising channel, $\frac14(\rho + X\rho X + Y\rho Y + Z\rho Z) = I/2$ (the Pauli twirl), so $(1 - \frac{3p}{4})\rho + \frac p4(X\rho X + Y\rho Y + Z\rho Z) = (1-p)\rho + pI/2$.
Repeated amplitude damping multiplies the excited population by $1-\gamma$ each time, which in the continuous limit is $e^{-t/T_1}$.
:::
:::

:::exercise [hard] GHZ under dephasing
Using a density-matrix representation, write `ghz_dephased_fidelity(n, p)` that prepares the $n$-qubit GHZ density matrix, applies an independent phase-flip channel with
probability $p$ to **each** qubit (as Kraus operators acting on one qubit of the tensor at a time, not as $2^n\times2^n$ matrices built with `np.kron`), and returns the fidelity with
the ideal GHZ state. The tests compare with $\frac{1 + (1-2p)^n}{2}$.

```python starter
import numpy as np

def ghz_dephased_fidelity(n, p):
    # your code here
    pass
```

```python tests
import numpy as np
for n in (1, 2, 3, 5, 7):
    for p in (0.0, 0.05, 0.2, 0.5):
        f = ghz_dephased_fidelity(n, p)
        assert np.isclose(f, (1 + (1 - 2 * p) ** n) / 2), f"n={n}, p={p}: got {f}"
print("All tests passed!")
```

:::hint
Store $\rho$ as a tensor with $2n$ axes. The phase flip on qubit $q$ is $\rho\mapsto(1-p)\rho + pZ_q\rho Z_q$, and $Z_q\rho Z_q$ just multiplies entries by
$(-1)^{i_q + j_q}$, where $i_q$ and $j_q$ are the row and column bits of qubit $q$.
:::

:::solution
```python
import numpy as np

def ghz_dephased_fidelity(n, p):
    d = 2 ** n
    ghz = np.zeros(d); ghz[0] = ghz[-1] = 1 / np.sqrt(2)
    rho = np.outer(ghz, ghz).reshape([2] * (2 * n))
    for q in range(n):
        shape = [1] * (2 * n); shape[q] = 2; shape[n + q] = 2
        sign = np.array([[1, -1], [-1, 1]]).reshape(shape)     # (-1)^(i_q + j_q)
        rho = (1 - p) * rho + p * sign * rho                   # (1-p) rho + p Z_q rho Z_q
    rho = rho.reshape(d, d)
    return float(ghz @ rho @ ghz)
```
$Z_q\rho Z_q$ has entries $(-1)^{i_q}\rho_{ij}(-1)^{j_q}$, so broadcasting a $2\times2$ sign pattern over the two axes of qubit $q$ applies it in $O(4^n)$ with no matrix products. Each
channel scales the two off-diagonal GHZ blocks by $1-2p$ and leaves the diagonal blocks alone, which reproduces the formula from the worked example.
:::
:::

:::exercise [hard] When is a Werner state entangled?
Write `negativity(rho)` for a two-qubit density matrix (sum of the magnitudes of the negative eigenvalues of the partial transpose), and `werner_threshold()` that
finds numerically, by bisection on $p$, the smallest $p$ for which $\rho_W(p) = p|\Phi^+\rangle\langle\Phi^+| + (1-p)I/4$ has positive negativity. Then prove that the exact
threshold is $p = 1/3$.

```python starter
import numpy as np

def negativity(rho):
    # your code here
    pass

def werner_threshold():
    # your code here
    pass
```

```python tests
import numpy as np
bell = np.array([1, 0, 0, 1]) / np.sqrt(2)
B = np.outer(bell, bell)
assert np.isclose(negativity(B), 0.5), "a Bell state has negativity 1/2"
assert np.isclose(negativity(np.kron(np.diag([0.3, 0.7]), np.diag([0.6, 0.4]))), 0), "product states have none"
assert np.isclose(negativity(0.2 * B + 0.8 * np.eye(4) / 4), 0)
assert abs(werner_threshold() - 1 / 3) < 1e-6
rng = np.random.default_rng(3)
for _ in range(10):
    v = rng.normal(size=4) + 1j * rng.normal(size=4); v /= np.linalg.norm(v)
    M = v.reshape(2, 2); s = np.linalg.svd(M, compute_uv=False)
    assert np.isclose(negativity(np.outer(v, v.conj())), s[0] * s[1]), "pure states: negativity = product of Schmidt coefficients"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def negativity(rho):
    T = np.asarray(rho).reshape(2, 2, 2, 2).transpose(0, 3, 2, 1).reshape(4, 4)
    w = np.linalg.eigvalsh(T)
    return float(-w[w < 0].sum())

def werner_threshold():
    bell = np.array([1, 0, 0, 1]) / np.sqrt(2)
    B = np.outer(bell, bell)
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if negativity(mid * B + (1 - mid) * np.eye(4) / 4) > 1e-12:
            hi = mid
        else:
            lo = mid
    return hi
```
**Proof of the threshold.** The partial transpose of $|\Phi^+\rangle\langle\Phi^+|$ is $\frac12\mathrm{SWAP}$, whose eigenvalues are $\frac12$ (three times, symmetric states) and $-\frac12$ (the
singlet). The identity is unchanged by partial transposition. So $\rho_W^{T_B}$ has eigenvalues $\frac p2 + \frac{1-p}{4}$ (three times) and $-\frac p2 + \frac{1-p}{4} = \frac{1 - 3p}{4}$, which is
negative exactly when $p > 1/3$. Because the Peres-Horodecki criterion is necessary and sufficient for two qubits, the Werner state is entangled if and only if $p > 1/3$. The
transpose `(0, 3, 2, 1)` swaps the row and column axes of qubit B only, which is the partial transpose. For pure states the negativity equals $\sqrt{\lambda_1\lambda_2}$, the product of
the Schmidt coefficients, which the last test checks.
:::
:::

:::summary
- A density matrix $\rho = \sum_kp_k|\psi_k\rangle\langle\psi_k|$ is Hermitian, trace 1 and positive; $P(m) = \mathrm{tr}(\Pi_m\rho)$, and purity $\mathrm{tr}\rho^2$ separates pure from mixed states.
- One-qubit states fill the Bloch ball; mixtures and superpositions differ only in measurements outside the $Z$ basis.
- The partial trace gives the state of a subsystem; entangled pure states have mixed parts, measured by the entanglement entropy (Schmidt decomposition).
- For mixed states use negativity (partial transpose) or two-qubit concurrence; the Werner state is entangled exactly for $p > 1/3$.
- Noise is a CPTP channel $\rho\mapsto\sum_kK_k\rho K_k^\dagger$ with $\sum K_k^\dagger K_k = I$: bit and phase flips, depolarising, amplitude and phase damping.
- $T_1$ is energy relaxation, $T_2$ the decay of coherence, with $T_2 \le 2T_1$; fidelity and trace distance quantify how close two states are.
- Density-matrix simulation costs $4^n$ memory; fidelity decays roughly exponentially with the number of noisy gates, which motivates error correction.
:::
