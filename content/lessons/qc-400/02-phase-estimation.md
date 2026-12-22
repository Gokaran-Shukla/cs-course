---
title: "Phase estimation"
minutes: 95
objectives:
  - "Explain phase kickback with controlled powers $U^{2^j}$ and why it writes an eigenphase into a register"
  - "Derive the phase estimation circuit and its exact output distribution for any phase"
  - "Prove that the nearest $t$-bit estimate is found with probability at least $4/\\pi^2$ and choose $t$ for a target accuracy and confidence"
  - "Predict what phase estimation does when the input is a superposition of eigenstates"
  - "Simulate phase estimation, including the one-ancilla iterative version, with NumPy"
---

A chemist wants the ground-state energy of a molecule to within a thousandth of a hartree. The energy
is an eigenvalue of a $2^{n}\times2^{n}$ matrix, far too large to diagonalise for a molecule of any
interest. But the time evolution $U = e^{-iHt}$ of that molecule can be run on a quantum computer (lesson 4),
and if the register holds the ground state $|u\rangle$, then $U|u\rangle = e^{-iEt}|u\rangle$. The energy is hiding in a
**phase**. Phases are invisible to measurement, so how can you read one out to ten binary digits? **Phase
estimation** does exactly this, using the quantum Fourier transform from lesson 1. It is the engine
inside Shor's algorithm, quantum chemistry algorithms, and quantum linear-algebra algorithms.

## The problem, and phase kickback

:::definition Phase estimation problem
You are given a unitary $U$ (as a circuit you can control) and a state $|u\rangle$ with $U|u\rangle = e^{2\pi i\varphi}|u\rangle$,
where $\varphi\in[0,1)$ is the unknown **eigenphase**. Output an estimate of $\varphi$ to $n$ binary digits, with
success probability at least $1-\epsilon$.
:::

Every eigenvalue of a unitary has modulus 1, so writing it as $e^{2\pi i\varphi}$ loses nothing. Applying $U$ to $|u\rangle$
alone only multiplies by a global phase: nothing observable happens. The trick, which you met in qc-300 for oracles,
is to apply $U$ **conditionally**. Put a control qubit in $|+\rangle$:
$$
CU\,\frac{|0\rangle + |1\rangle}{\sqrt2}|u\rangle = \frac{|0\rangle|u\rangle + |1\rangle U|u\rangle}{\sqrt2}
= \frac{|0\rangle + e^{2\pi i\varphi}|1\rangle}{\sqrt2}\,|u\rangle .
$$
The eigenstate is untouched, and the phase has been **kicked back** onto the control, where it is now a
*relative* phase and can be measured. This is **phase kickback**. Applying controlled-$U^{2^j}$ instead
kicks back $e^{2\pi i\,2^j\varphi}$: the phase multiplied by $2^j$, which shifts the binary expansion of $\varphi$ left by $j$ places.

```python run
import numpy as np

phi = 0.3                       # an arbitrary eigenphase
u = np.array([0, 1], dtype=complex)          # eigenvector of U below
U = np.diag([1, np.exp(2j * np.pi * phi)])  # U|1> = e^{2 pi i phi}|1>

plus = np.array([1, 1]) / np.sqrt(2)
CU = np.block([[np.eye(2), np.zeros((2, 2))], [np.zeros((2, 2)), U]])
out = CU @ np.kron(plus, u)
control = out.reshape(2, 2) @ u.conj()      # project the target onto |u>, which is unchanged
print("target still |u>? ", np.isclose(np.linalg.norm(control), 1))
print("control qubit     ", control.round(4))
print("relative phase / 2pi =", (np.angle(control[1] / control[0]) / (2 * np.pi)) % 1)
```

## The circuit and the exact case

Use a **counting register** of $t$ qubits, each starting in $|+\rangle$, and the eigenstate in a second register. Let counting
qubit $q$ (qubit 0 is the most significant, as always) control $U^{2^{t-1-q}}$. By kickback, the qubit that controls $U^{2^j}$
ends in $(|0\rangle + e^{2\pi i2^j\varphi}|1\rangle)/\sqrt2$, so the counting register becomes
$$
\frac{1}{2^{t/2}}\big(|0\rangle + e^{2\pi i2^{t-1}\varphi}|1\rangle\big)\cdots\big(|0\rangle + e^{2\pi i2\varphi}|1\rangle\big)\big(|0\rangle + e^{2\pi i\varphi}|1\rangle\big)
= \frac{1}{2^{t/2}}\sum_{k=0}^{2^t-1}e^{2\pi i\varphi k}|k\rangle .
$$
(Multiply out: basis state $|k_1\cdots k_t\rangle$ collects the phase $e^{2\pi i\varphi\sum_q k_q2^{t-1-q}} = e^{2\pi i\varphi k}$.)

Compare with lesson 1. If $\varphi = m/2^t$ exactly, this is $\frac{1}{2^{t/2}}\sum_k\omega_{2^t}^{mk}|k\rangle = F_{2^t}|m\rangle$, the QFT of a basis state
(compare its product form: the factor $e^{2\pi i\varphi}$ on the last qubit is $e^{2\pi i\,0.m_1\cdots m_t}$, and so on).
So applying the **inverse** QFT returns $|m\rangle$, and measuring gives the $t$ bits of $\varphi$ with certainty.

```text
 counting q0  |0> ─[H]──────────────────────────●────────┐
 counting q1  |0> ─[H]────────────────●─────────┼────────┤  F†   ├─ measure → m
 counting q2  |0> ─[H]──────●─────────┼─────────┼────────┘
                            │         │         │
 system      |u>  ─────────[U]──────[U^2]─────[U^4]──────────────  (stays |u>)
```

The three steps are: **prepare** (Hadamards), **kick back** (controlled powers), **unscramble** (inverse QFT). The output
$m$ is read as $\varphi \approx m/2^t$.

:::example The T gate, exactly
**Problem.** Estimate the eigenphase of $T = \mathrm{diag}(1, e^{i\pi/4})$ on its eigenstate $|1\rangle$ with $t = 3$.

**Plan.** Identify $\varphi$, check that it has an exact 3-bit expansion, and trace the three stages.

**Solution.**

1. $T|1\rangle = e^{i\pi/4}|1\rangle = e^{2\pi i\cdot\frac18}|1\rangle$, so $\varphi = 1/8 = 0.001_2$.
2. Kickback: counting qubits 0, 1, 2 control $T^4 = Z$, $T^2 = S$ and $T$. They receive phases $e^{2\pi i\cdot4/8} = -1$, $e^{2\pi i\cdot2/8} = i$ and $e^{i\pi/4}$:
   the register is $\frac{1}{2\sqrt2}(|0\rangle - |1\rangle)(|0\rangle + i|1\rangle)(|0\rangle + e^{i\pi/4}|1\rangle) = F_8|001\rangle$ by the product formula.
3. The inverse QFT gives $|001\rangle$; the measurement gives $m = 1$ with probability 1.

**Check.** $m/2^t = 1/8 = \varphi$. With $t = 2$ instead, $\varphi\cdot4 = 0.5$ is not an integer and the answer would be random, as
the next section explains.
:::

## When the phase is not a $t$-bit fraction

Usually $\varphi$ has infinitely many binary digits. Apply $F^\dagger$ to the counting state anyway. The amplitude of outcome $m$ is
$$
\alpha_m = \frac{1}{2^t}\sum_{k=0}^{2^t-1}e^{2\pi i\varphi k}e^{-2\pi imk/2^t} = \frac{1}{2^t}\sum_{k=0}^{2^t-1}e^{2\pi i\delta k},
\qquad \delta = \varphi - \frac{m}{2^t},
$$
another geometric series. Summing it and using $|1 - e^{i\alpha}| = 2|\sin(\alpha/2)|$:

:::theorem Output distribution of phase estimation
$$
P(m) = \frac{1}{2^{2t}}\,\frac{\sin^2(\pi2^t\delta)}{\sin^2(\pi\delta)}, \qquad \delta = \varphi - \frac{m}{2^t}\ \ (\text{and } P(m) = 1 \text{ when } \delta = 0).
$$
:::

This is the same Fejér-kernel shape you derived for Fourier sampling in lesson 1. It is peaked at the outcomes $m$
closest to $2^t\varphi$ and falls off like $1/(2^t\delta)^2$ away from them.

**The nearest outcome is likely.** Let $b$ be the integer nearest to $2^t\varphi$, so $|\delta| \le 2^{-(t+1)}$ and $\pi2^t|\delta| \le \pi/2$.
Using $\sin x \ge 2x/\pi$ on $[0, \pi/2]$ in the numerator and $\sin x \le x$ in the denominator,
$$
P(b) \ge \frac{1}{2^{2t}}\,\frac{(2\cdot2^t|\delta|)^2}{(\pi|\delta|)^2} = \frac{4}{\pi^2} \approx 0.405 .
$$
So one run lands on the best $t$-bit estimate with probability at least 40%, whatever $\varphi$ is.

**Far outcomes are unlikely.** Using $\sin^2(\cdot)\le1$ on top and $|\sin(\pi\delta)| \ge 2|\delta|$ underneath (for $|\delta|\le\frac12$),
$P(m) \le \frac{1}{4(2^t\delta)^2}$. If $m$ is more than $e$ steps from $2^t\varphi$, then $2^t|\delta| > e$; summing the tail on both sides gives
$$
P\big(|m - 2^t\varphi| > e\big) \le \frac{1}{2(e-1)} .
$$
To get $\varphi$ to $n$ correct bits (error below $2^{-n}$) with failure probability at most $\epsilon$, take $e = 2^{t-n}-1$ and
require $\frac{1}{2(e-1)} \le \epsilon$. This gives the standard choice (Nielsen and Chuang, section 5.2.1):
$$
t = n + \Big\lceil\log_2\Big(2 + \frac{1}{2\epsilon}\Big)\Big\rceil .
$$
For 10 bits with 99% confidence, $t = 10 + \lceil\log_2 52\rceil = 16$ counting qubits.

```python run
import numpy as np

def qpe_probs(phi, t):
    """Exact output distribution of phase estimation with t counting qubits."""
    T = 2 ** t
    counting = np.exp(2j * np.pi * phi * np.arange(T)) / np.sqrt(T)   # after kickback
    after = np.fft.fft(counting) / np.sqrt(T)                         # inverse QFT = fft / sqrt(T)
    return np.abs(after) ** 2

for phi in (1/8, 1/3, 0.7071):
    for t in (3, 6):
        p = qpe_probs(phi, t)
        m = int(np.argmax(p))
        print(f"phi={phi:.4f}  t={t}: most likely m={m:2d} (m/2^t = {m/2**t:.4f}),"
              f"  P = {p[m]:.3f},  P(two nearest) = {np.sort(p)[-2:].sum():.3f}")

# worst case of the nearest-outcome probability over phi
t = 6
worst = min(qpe_probs(phi, t).max() for phi in np.linspace(0, 1, 2001))
print(f"\nworst P(nearest) over phi, t={t}: {worst:.4f}   (4/pi^2 = {4/np.pi**2:.4f})")
```

Notice that $P(\text{two nearest})$ stays about $0.85$ for $\varphi = 1/3$ at every $t$: phase estimation does not get *more* reliable
with more qubits, it gets more *precise*. Confidence comes from the extra $\lceil\log_2(2 + 1/2\epsilon)\rceil$ qubits, or from repetition
and taking the median.

:::example A phase of one third
**Problem.** Run phase estimation with $t = 3$ on an eigenstate with $\varphi = 1/3$. What do you see?

**Plan.** $2^t\varphi = 8/3 \approx 2.67$, so the nearest outcomes are $m = 3$ and $m = 2$. Use the formula.

**Solution.**

1. For $m = 3$: $\delta = \frac13 - \frac38 = -\frac{1}{24}$. Then $P = \frac{1}{64}\frac{\sin^2(8\pi/24)}{\sin^2(\pi/24)} = \frac{1}{64}\cdot\frac{0.75}{0.01704} \approx 0.688$.
2. For $m = 2$: $\delta = \frac13 - \frac28 = \frac{1}{12}$. Then $P = \frac{1}{64}\frac{\sin^2(8\pi/12)}{\sin^2(\pi/12)} = \frac{1}{64}\cdot\frac{0.75}{0.0670} \approx 0.175$.
3. The other six outcomes share the remaining $0.137$.

**Check.** The code above prints $P = 0.688$ for the most likely outcome $m = 3$, and $0.863$ for the two nearest together. The estimate
$3/8 = 0.375$ is within $2^{-3}$ of $1/3$; to know $\varphi$ better you need more counting qubits.
:::

## Superpositions of eigenstates

You rarely have an exact eigenstate. If the system register starts in $|\psi\rangle = \sum_j c_j|u_j\rangle$, with $U|u_j\rangle = e^{2\pi i\varphi_j}|u_j\rangle$,
linearity runs phase estimation on every branch at once:
$$
|0\rangle^{\otimes t}|\psi\rangle \;\longmapsto\; \sum_j c_j\,|\tilde\varphi_j\rangle|u_j\rangle ,
$$
where $|\tilde\varphi_j\rangle$ is the counting-register state that estimates $\varphi_j$. Because the $|u_j\rangle$ are orthonormal, the branches do not interfere,
and the outcome distribution is the **mixture**
$$
P(m) = \sum_j |c_j|^2\,P_{\varphi_j}(m).
$$
So phase estimation **samples an eigenvalue** with probability $|c_j|^2$ and, after the measurement, leaves the system (approximately) in the
corresponding eigenstate. This is how quantum chemistry uses it: prepare a state with a large overlap $|c_0|^2$ with the ground state
(for example a Hartree-Fock state), run phase estimation, and read off the ground-state energy with probability about $|c_0|^2$. The quality
of that initial overlap is one of the main open problems for quantum chemistry on quantum computers.

The simulator below handles any $U$ and any input. It uses one observation: after the controlled powers, the joint state is
$\frac{1}{2^{t/2}}\sum_k|k\rangle\otimes U^k|\psi\rangle$, so you can store it as a $2^t\times d$ array whose row $k$ is $U^k|\psi\rangle/2^{t/2}$, then apply the inverse QFT
down the columns with one FFT.

```python run
import numpy as np

def qpe_run(U, psi, t):
    """Joint state after phase estimation, as a (2^t, d) array; row m = counting outcome m."""
    T = 2 ** t
    rows = [psi]
    for _ in range(T - 1):
        rows.append(U @ rows[-1])                    # U^k |psi>
    joint = np.array(rows) / np.sqrt(T)              # sum_k |k> (x) U^k|psi>
    return np.fft.fft(joint, axis=0) / np.sqrt(T)    # inverse QFT on the counting register

# A 2-qubit unitary with known eigenphases, in a random eigenbasis
rng = np.random.default_rng(5)
phis = np.array([0.125, 0.3, 0.5, 0.875])
V = np.linalg.qr(rng.normal(size=(4, 4)) + 1j * rng.normal(size=(4, 4)))[0]
U = V @ np.diag(np.exp(2j * np.pi * phis)) @ V.conj().T

psi = np.array([1, 0, 0, 0], dtype=complex)          # not an eigenstate
c2 = np.abs(V.conj().T @ psi) ** 2                   # overlaps |c_j|^2
t = 5
P = np.sum(np.abs(qpe_run(U, psi, t)) ** 2, axis=1)  # marginal on the counting register
for j, ph in enumerate(phis):
    m = round(ph * 2 ** t) % 2 ** t
    print(f"phase {ph:.3f}: |c_j|^2 = {c2[j]:.3f},  P(m={m:2d}) = {P[m]:.3f}")
print("phase 0.3 is not a 5-bit fraction, so its weight is spread over m = 9, 10:",
      P[9].round(3), P[10].round(3))

# After seeing m = 4 (phase 1/8), the system is left in the eigenstate u_0
post = qpe_run(U, psi, t)[4]
post /= np.linalg.norm(post)
print("overlap of post-measurement state with u_0:", abs(np.vdot(V[:, 0], post)).round(4),
      "(not exactly 1: the tail of the 0.3 peak also reaches m = 4)")
```

:::aside Going deeper: the cost is in the controlled powers
Phase estimation needs controlled-$U^{2^{t-1}}$. If $U$ is a black box, that is $2^{t-1}$ applications of controlled-$U$, so getting $n$ bits costs
about $2^n$ uses of $U$: precision $\epsilon$ costs $O(1/\epsilon)$ applications. This scaling, called the **Heisenberg limit**, is optimal and is a
quadratic improvement over the $O(1/\epsilon^2)$ of estimating a phase by repeated measurement (shot noise, qc-300 lesson 3). For special
$U$ you can do much better: in Shor's algorithm $U_a^{2^j}$ is just $U_{a^{2^j}\bmod N}$, multiplication by a precomputed number, so every
power costs the same. That is the whole reason Shor's algorithm is efficient.
:::

## Phase estimation with one ancilla

Real hardware dislikes wide registers and the inverse QFT. Look again at the exact case $\varphi = 0.m_1m_2\cdots m_t$. The last bit is easy:
controlled-$U^{2^{t-1}}$ kicks back $e^{2\pi i\,0.m_t}$, so an $H$ then gives $m_t$ with certainty. With $m_t$ known, the next-to-last round kicks back
$e^{2\pi i\,0.m_{t-1}m_t}$; remove the known part with a phase gate $\mathrm{diag}(1, e^{-2\pi i\,0.0m_t})$ and an $H$ yields $m_{t-1}$. Continue down to $m_1$.

This is **iterative phase estimation** (after Kitaev): one ancilla, reused $t$ times, with each round's phase correction computed classically
from the bits already measured. It needs mid-circuit measurement and fast classical feedback, which current devices provide. It is just
the inverse QFT with the controlled rotations replaced by classically controlled ones (the "semiclassical QFT" of Griffiths and Niu), so it
has exactly the same output distribution as the full circuit. You will implement it in the last exercise.

## Phase estimation in Qiskit

The code below builds the $T$-gate example by hand (shown, not run). Qiskit is little-endian, so the qubit controlling $U^{2^j}$ is qubit $j$
and the bit string prints with qubit 0 on the right.

```python
# Qiskit (not run here); typical output shown below
import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit.library import QFTGate
from qiskit.primitives import StatevectorSampler

t = 3
qc = QuantumCircuit(t + 1, t)
qc.x(t)                                   # system qubit in |1>, eigenstate of T
qc.h(range(t))
for j in range(t):
    qc.cp(2 * np.pi * (1 / 8) * 2 ** j, j, t)   # controlled T^(2^j)
qc.append(QFTGate(t).inverse(), range(t))
qc.measure(range(t), range(t))
counts = StatevectorSampler().run([qc], shots=1000).result()[0].data.c.get_counts()
print(counts)
```

```text
{'001': 1000}
```

:::warning Common mistakes
1. **Using the QFT instead of its inverse.** You get $|{-m}\bmod2^t\rangle$, that is, $1-\varphi$ instead of $\varphi$ (lesson 1 showed $F^2$ is $j\to-j$).
2. **Reversing which counting qubit gets which power.** With qubit 0 most significant, qubit 0 controls the *largest* power $U^{2^{t-1}}$.
   Swapping this order (as happens when you move between big- and little-endian software) bit-reverses the answer.
3. **Expecting more counting qubits to raise the success probability.** They raise precision; confidence needs the extra $\log_2(2+1/2\epsilon)$ qubits or repetition.
4. **Forgetting the sign of time evolution.** For $U = e^{-iHt}$, $e^{-iEt} = e^{2\pi i\varphi}$ gives $E = -2\pi\varphi/t$ modulo $2\pi/t$. Choose $t$ so the whole spectrum fits in one period, or energies alias.
5. **Assuming the input must be an eigenstate.** It need not be; you sample eigenvalues with probabilities $|c_j|^2$.
:::

:::quiz Quick check
- q: 'With $t = 4$ counting qubits and $\varphi = 0.1011_2$, what does phase estimation output?'
  options: ['$m = 11$ with certainty', '$m = 13$ with certainty', '$m = 11$ with probability about $4/\pi^2$', 'A uniformly random $m$']
  answer: A
  solution: |
    1. $\varphi = 0.1011_2 = 11/16$ has an exact 4-bit expansion.
    2. The counting register is then exactly $F_{16}|11\rangle$, and the inverse QFT returns $|11\rangle$ with probability 1: **A**.
    3. B is the bit-reversed answer ($1101_2$) you would get with the powers in the wrong order; C applies only when $\varphi$ is not a 4-bit fraction.
- q: 'Which counting qubit controls $U^{2^{t-1}}$ in this course''s convention (qubit 0 most significant)?'
  options: ['Qubit 0', 'Qubit $t-1$', 'All of them', 'None; that power is never used']
  answer: A
  solution: |
    1. The counting state must be $\sum_k e^{2\pi i\varphi k}|k\rangle$, so the most significant bit of $k$ (weight $2^{t-1}$) must carry phase $2^{t-1}\varphi$.
    2. The most significant bit is qubit 0: **A**.
- q: 'The input is $\sqrt{0.8}|u_0\rangle + \sqrt{0.2}|u_1\rangle$ with exact 5-bit phases $\varphi_0 \ne \varphi_1$. Which are true? Select all that apply.'
  type: multi
  options: ['The outcome $2^5\varphi_0$ occurs with probability $0.8$.', 'After seeing $2^5\varphi_1$, the system is in $|u_1\rangle$.', 'The outcome is always $2^5(0.8\varphi_0 + 0.2\varphi_1)$.', 'The two branches interfere, so the probabilities are not 0.8 and 0.2.']
  answer: [A, B]
  solution: |
    1. Linearity gives $\sqrt{0.8}|2^5\varphi_0\rangle|u_0\rangle + \sqrt{0.2}|2^5\varphi_1\rangle|u_1\rangle$.
    2. A: true, probability $|c_0|^2 = 0.8$.
    3. B: true; the outcome is correlated with the eigenstate, so measuring it projects the system.
    4. C: false; phase estimation samples one eigenphase, it does not average them.
    5. D: false; the $|u_j\rangle$ are orthogonal, so there is no interference between branches.
- q: 'What is the guaranteed lower bound on the probability of obtaining the nearest $t$-bit estimate, for any $\varphi$?'
  options: ['$1/2$', '$4/\pi^2 \approx 0.405$', '$1 - 2^{-t}$', '$8/\pi^2 \approx 0.81$']
  answer: B
  solution: |
    1. With $|\delta| \le 2^{-(t+1)}$, the bounds $\sin x \ge 2x/\pi$ and $\sin x \le x$ give $P \ge 4/\pi^2$: **B**.
    2. $8/\pi^2$ is the bound for landing on one of the two nearest outcomes, not the single nearest one; $1 - 2^{-t}$ is not a bound that holds.
:::

## Exercises

:::exercise [easy] The counting register
Write `counting_state(phi, t)` returning the $2^t$-vector of the counting register after the Hadamards and the controlled powers,
$\frac{1}{2^{t/2}}\sum_k e^{2\pi i\varphi k}|k\rangle$.

```python starter
import numpy as np

def counting_state(phi, t):
    # your code here
    pass
```

```python tests
import numpy as np
v = counting_state(0.25, 2)
assert np.allclose(v, np.array([1, 1j, -1, -1j]) / 2), "phi = 1/4, t = 2 should give (1, i, -1, -i)/2"
for t in range(1, 7):
    for phi in (0.0, 0.3, 0.875):
        v = counting_state(phi, t)
        assert v.shape == (2 ** t,) and np.isclose(np.linalg.norm(v), 1)
        prod = np.array([1], dtype=complex)
        for q in range(t):
            prod = np.kron(prod, np.array([1, np.exp(2j * np.pi * phi * 2 ** (t - 1 - q))]) / np.sqrt(2))
        assert np.allclose(v, prod), "should equal the product of the kicked-back qubits"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def counting_state(phi, t):
    T = 2 ** t
    return np.exp(2j * np.pi * phi * np.arange(T)) / np.sqrt(T)
```
The tests check this against the product of the individual kicked-back qubits: qubit $q$ controls $U^{2^{t-1-q}}$ and picks up
$e^{2\pi i\varphi2^{t-1-q}}$ on its $|1\rangle$. Multiplying out, basis state $|k\rangle$ collects $e^{2\pi i\varphi k}$, because $k = \sum_q k_q2^{t-1-q}$.
:::
:::

:::exercise [easy] Outcomes by hand
An eigenstate has $\varphi = 0.625$. (a) With $t = 3$, what does phase estimation output, and with what probability?
(b) With $t = 2$, which outcomes are likely and with what probabilities? (c) What would you conclude about $\varphi$ from a single run in each case?

:::hint
Write $0.625$ in binary. For (b) use $P(m) = \frac{1}{2^{2t}}\frac{\sin^2(\pi2^t\delta)}{\sin^2(\pi\delta)}$.
:::

:::solution
(a) $0.625 = 5/8 = 0.101_2$, an exact 3-bit fraction, so the output is $m = 5$ with probability 1.

(b) $2^2\varphi = 2.5$, exactly halfway between $m = 2$ and $m = 3$. For $m = 2$, $\delta = 0.625 - 0.5 = 0.125$ and
$P = \frac{1}{16}\frac{\sin^2(\pi/2)}{\sin^2(\pi/8)} = \frac{1}{16\cdot0.1464} \approx 0.427$. For $m = 3$, $\delta = -0.125$ and the same value. The other two outcomes,
$m = 0$ and $m = 1$, have $|\delta| = 0.625$ and $0.375$, and $\sin^2(\pi\delta) = 0.854$ in both cases, so $P \approx 0.073$ each. Total $2(0.427 + 0.073) = 1$.

(c) With $t = 3$ you learn $\varphi = 0.625$ exactly. With $t = 2$ you learn $\varphi \approx 0.5$ or $0.75$, each right to within $2^{-2}$, with about 85%
probability; the result is a coin toss between the two because $\varphi$ sits exactly between them. This halfway case is the worst one,
where the single nearest outcome has the lowest probability.
:::
:::

:::exercise [medium] The output distribution
Write `qpe_probs(phi, t)` returning the probability of each outcome $m = 0, \dots, 2^t-1$, by applying the inverse QFT to the counting state
(you may use NumPy's FFT; mind the sign). The tests compare with the closed-form formula.

```python starter
import numpy as np

def qpe_probs(phi, t):
    # your code here
    pass
```

```python tests
import numpy as np
def formula(phi, t):
    T = 2 ** t
    d = phi - np.arange(T) / T
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.sin(np.pi * T * d) ** 2 / (T ** 2 * np.sin(np.pi * d) ** 2)
    p[np.isclose(np.sin(np.pi * d), 0)] = 1.0
    return p
for t in (1, 3, 5, 8):
    for phi in (0.0, 0.1, 1/3, 0.5, 0.71, 0.999):
        p = qpe_probs(phi, t)
        assert np.isclose(p.sum(), 1), "probabilities must sum to 1"
        assert np.allclose(p, formula(phi, t), atol=1e-9), f"phi={phi}, t={t}"
p = qpe_probs(5/8, 3)
assert np.isclose(p[5], 1), "exact phases give a certain outcome (check you used the INVERSE QFT)"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def qpe_probs(phi, t):
    T = 2 ** t
    counting = np.exp(2j * np.pi * phi * np.arange(T)) / np.sqrt(T)
    out = np.fft.fft(counting) / np.sqrt(T)       # F^dagger has the minus sign: np.fft.fft
    return np.abs(out) ** 2
```
$F^\dagger$ has entries $e^{-2\pi ijk/T}/\sqrt T$, which is NumPy's forward `fft` divided by $\sqrt T$. Using `ifft` here would apply $F$ instead and
put the peak at $-m \bmod T$; the last test catches that.
:::
:::

:::exercise [medium] Phase estimation on any unitary
Write `qpe_distribution(U, psi, t)` returning the probabilities of the $2^t$ counting outcomes when phase estimation runs on unitary `U`
(a $d\times d$ array) with system input `psi` (any unit vector, not necessarily an eigenvector).

```python starter
import numpy as np

def qpe_distribution(U, psi, t):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
d = 4
V = np.linalg.qr(rng.normal(size=(d, d)) + 1j * rng.normal(size=(d, d)))[0]
phis = np.array([0.0, 0.25, 0.625, 0.8125])            # all exact 4-bit fractions
U = V @ np.diag(np.exp(2j * np.pi * phis)) @ V.conj().T
psi = rng.normal(size=d) + 1j * rng.normal(size=d); psi /= np.linalg.norm(psi)
c2 = np.abs(V.conj().T @ psi) ** 2
P = qpe_distribution(U, psi, 4)
assert np.isclose(P.sum(), 1)
for j, ph in enumerate(phis):
    assert np.isclose(P[int(ph * 16)], c2[j]), f"outcome {int(ph*16)} should have probability |c_j|^2"
assert np.isclose(sum(P[int(ph * 16)] for ph in phis), 1)
P1 = qpe_distribution(U, V[:, 2], 4)
assert np.isclose(P1[10], 1), "an eigenvector with phase 0.625 must give m = 10 for t = 4"
print("All tests passed!")
```

:::hint
Store the joint state as a $(2^t, d)$ array whose row $k$ is $U^k|\psi\rangle/\sqrt{2^t}$, apply the inverse QFT down axis 0, and sum $|\cdot|^2$ over the system axis.
:::

:::solution
```python
import numpy as np

def qpe_distribution(U, psi, t):
    T = 2 ** t
    rows = [np.asarray(psi, dtype=complex)]
    for _ in range(T - 1):
        rows.append(U @ rows[-1])
    joint = np.array(rows) / np.sqrt(T)
    joint = np.fft.fft(joint, axis=0) / np.sqrt(T)
    return np.sum(np.abs(joint) ** 2, axis=1)
```
The controlled powers produce $\frac{1}{\sqrt T}\sum_k|k\rangle U^k|\psi\rangle$: on branch $|k\rangle$ of the counting register, the controls apply exactly $U^k$.
The inverse QFT acts on the counting index only, which is an FFT down the columns. Summing over the system index gives the marginal
distribution, which, because the eigenvectors are orthonormal, equals $\sum_j|c_j|^2P_{\varphi_j}(m)$.
:::
:::

:::exercise [hard] The worst case
(a) Show that the probability of the nearest outcome is smallest when $\varphi$ lies exactly halfway between two $t$-bit fractions, and that
it then equals $p_t = \dfrac{1}{2^{2t}\sin^2(\pi/2^{t+1})}$. (b) Show that $p_t$ decreases to $4/\pi^2$ as $t\to\infty$.
(c) Write `worst_nearest(t)` returning $p_t$; the tests check it against a scan over $\varphi$.

```python starter
import numpy as np

def worst_nearest(t):
    # your code here
    pass
```

```python tests
import numpy as np
def nearest_prob(phi, t):
    T = 2 ** t
    c = np.exp(2j * np.pi * phi * np.arange(T)) / np.sqrt(T)
    return np.max(np.abs(np.fft.fft(c) / np.sqrt(T)) ** 2)
prev = 1.0
for t in range(1, 9):
    scan = min(nearest_prob(phi, t) for phi in np.linspace(0, 1 / 2 ** t, 201))
    w = worst_nearest(t)
    assert np.isclose(w, scan, atol=1e-6), f"t={t}: expected {scan}, got {w}"
    assert w <= prev + 1e-12 and w >= 4 / np.pi ** 2, "p_t decreases towards 4/pi^2"
    prev = w
assert abs(worst_nearest(30) - 4 / np.pi ** 2) < 1e-6
print("All tests passed!")
```

:::hint
For the nearest outcome write $x = 2^t|\delta| \in [0, \frac12]$; then $P = \frac{\sin^2(\pi x)}{2^{2t}\sin^2(\pi x/2^t)}$. Show this decreases in $x$ by comparing
$\sin(\pi x)/\sin(\pi x/2^t)$ with the Dirichlet kernel (a sum of $2^t$ unit vectors fanning out). For (b) use $\sin y \approx y$.
:::

:::solution
(a) For the nearest outcome $P = g(x) = \frac{1}{2^{2t}}\left|\sum_{k=0}^{2^t-1}e^{2\pi ixk/2^t}\right|^2$ with $x = 2^t|\delta|\in[0,\frac12]$. The sum is $2^t$ unit vectors whose
directions spread over an angle $2\pi x(2^t-1)/2^t < \pi$; as $x$ grows they fan out further and the length of their sum strictly decreases. So
$g$ is smallest at $x = \frac12$, i.e. $\delta = 2^{-(t+1)}$, where $\sin^2(\pi x) = 1$ and $P = \frac{1}{2^{2t}\sin^2(\pi/2^{t+1})}$.

(b) Write $y = \pi/2^{t+1}$. Then $2^t = \pi/(2y)$, so $2^{2t} = \pi^2/(4y^2)$ and $p_t = \frac{4y^2}{\pi^2\sin^2y} = \frac{4}{\pi^2}\left(\frac{y}{\sin y}\right)^2$.
Since $y/\sin y$ decreases to 1 as $y\downarrow0$, $p_t$ decreases to $4/\pi^2$. For $t = 1$, $p_1 = \frac{4}{\pi^2}\cdot\frac{(\pi/4)^2}{1/2} = 0.5$.

```python
import numpy as np

def worst_nearest(t):
    return 1.0 / (2 ** (2 * t) * np.sin(np.pi / 2 ** (t + 1)) ** 2)
```
So the $4/\pi^2$ bound is tight in the limit: no amount of extra counting qubits makes the single nearest outcome more than about 40% likely
in the worst case. That is why the extra-qubit or repetition strategy is needed for high confidence.
:::
:::

:::exercise [hard] Iterative phase estimation
Implement one-ancilla iterative phase estimation for a phase gate $U = \mathrm{diag}(1, e^{2\pi i\varphi})$ acting on its eigenstate $|1\rangle$.
`ipe_round(phi, power, correction)` returns the probability that the ancilla gives 1 after: $H$, controlled-$U^{\text{power}}$, the phase gate
$\mathrm{diag}(1, e^{-2\pi i\,\text{correction}})$, $H$. `ipe(phi, t, rng)` measures the bits from $m_t$ down to $m_1$, sampling each
outcome from `ipe_round` with `rng.random()`, and returns the integer $m$ with $\varphi\approx m/2^t$.

```python starter
import numpy as np

def ipe_round(phi, power, correction):
    # your code here
    pass

def ipe(phi, t, rng):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
assert np.isclose(ipe_round(0.5, 1, 0.0), 1.0), "phase 1/2 kicks back a minus sign: the ancilla gives 1"
assert np.isclose(ipe_round(0.25, 1, 0.25), 0.0), "a correct correction cancels the phase"
for t in range(1, 8):
    for m in range(2 ** t):
        assert ipe(m / 2 ** t, t, rng) == m, f"exact phase {m}/{2**t} must be recovered with certainty"
hits = sum(abs(ipe(1/3, 6, rng) / 64 - 1/3) < 1/64 for _ in range(400))
assert hits / 400 > 0.75, "for phi = 1/3 the estimate is usually one of the two nearest 6-bit fractions"
print("All tests passed!")
```

:::hint
After $H$ and the controlled power, the ancilla is $(|0\rangle + e^{2\pi i(\text{power}\cdot\varphi - \text{correction})}|1\rangle)/\sqrt2$, so $P(1) = \sin^2(\pi\theta)$ with
$\theta = \text{power}\cdot\varphi - \text{correction}$. In round $k$ (for bit $m_k$, going $k = t, t-1, \dots, 1$) use power $2^{k-1}$ and correction
$0.0m_{k+1}\cdots m_t = \sum_{j>k}m_j2^{-(j-k+1)}$.
:::

:::solution
```python
import numpy as np

def ipe_round(phi, power, correction):
    theta = power * phi - correction
    return np.sin(np.pi * theta) ** 2        # H (|0> + e^{2 pi i theta}|1>)/sqrt2 -> P(1)

def ipe(phi, t, rng):
    bits = {}                                # bits[k] = m_k, k = 1..t (m_1 most significant)
    for k in range(t, 0, -1):
        correction = sum(bits[j] / 2 ** (j - k + 1) for j in range(k + 1, t + 1))
        p1 = ipe_round(phi, 2 ** (k - 1), correction)
        bits[k] = 1 if rng.random() < p1 else 0
    return sum(bits[k] * 2 ** (t - k) for k in range(1, t + 1))
```
For $\varphi = 0.m_1\cdots m_t$, the power $2^{k-1}$ shifts the binary point so that the kicked-back phase is $0.m_km_{k+1}\cdots m_t$ (integer parts vanish).
Subtracting the known tail $0.0m_{k+1}\cdots m_t$ leaves $0.m_k$, which is $0$ or $\frac12$, and the final $H$ maps $|\pm\rangle$ to $|0\rangle$ or $|1\rangle$ with certainty. When
$\varphi$ has more digits, each round is only probably right, and the overall statistics equal those of the full circuit: this is the
semiclassical inverse QFT, where each controlled-$R_k^\dagger$ has become a classically controlled phase.
:::
:::

:::summary
- Phase kickback: controlled-$U^{2^j}$ on $|+\rangle|u\rangle$ writes $e^{2\pi i2^j\varphi}$ onto the control and leaves the eigenstate alone.
- With $t$ counting qubits the register becomes $\frac{1}{2^{t/2}}\sum_k e^{2\pi i\varphi k}|k\rangle$; the inverse QFT turns it into $|2^t\varphi\rangle$ when $\varphi$ is a $t$-bit fraction.
- In general $P(m) = \frac{\sin^2(\pi2^t\delta)}{2^{2t}\sin^2(\pi\delta)}$ with $\delta = \varphi - m/2^t$; the nearest estimate has probability at least $4/\pi^2$.
- For $n$ bits with failure probability $\epsilon$, use $t = n + \lceil\log_2(2 + 1/2\epsilon)\rceil$ counting qubits.
- On a superposition $\sum_jc_j|u_j\rangle$, phase estimation samples $\varphi_j$ with probability $|c_j|^2$ and projects onto $|u_j\rangle$: this is how it finds energies.
- Cost is dominated by the controlled powers: $O(1/\epsilon)$ uses of $U$ (the Heisenberg limit), unless $U^{2^j}$ is cheap, as in Shor's algorithm.
- Iterative phase estimation uses one ancilla and classical feedback, with the same statistics as the full circuit.
:::
