---
title: "Teleportation and superdense coding"
minutes: 90
objectives:
  - "Derive the superdense coding protocol and explain how one qubit plus one ebit carries two bits"
  - "Derive quantum teleportation line by line, including Bob's corrections for every outcome"
  - "Explain why teleportation neither clones nor signals faster than light"
  - "Simulate both protocols, with mid-circuit measurement and classical feed-forward"
  - "Use the deferred measurement principle to turn classical control into quantum gates"
---

Alice holds a qubit in a state $|\psi\rangle$ that nobody knows, and wants Bob, in a lab across
town, to have it. She cannot measure it and phone him the amplitudes: one copy yields one bit and
destroys the rest (lesson 3). She cannot copy it and keep a spare (lesson 4). There is no quantum
cable between the labs, only a telephone. Is the task impossible? Surprisingly, no: if Alice and
Bob shared a Bell pair beforehand, two ordinary bits over the phone are enough. And the trick runs
in reverse too: with a shared Bell pair, sending **one** qubit can deliver **two** classical bits.
These two protocols, **teleportation** and **superdense coding**, are the "hello world" of quantum
communication, and every step of them uses something you have already built.

## Resources: bits, qubits and ebits

It helps to name the three resources that the protocols trade against each other:

| resource | what it is | symbol |
|---|---|---|
| a **classical bit** (cbit) | one bit sent over an ordinary channel | $[c\to c]$ |
| a **qubit** sent | one qubit physically sent from Alice to Bob | $[q\to q]$ |
| an **ebit** | one shared Bell pair $\lvert\Phi^+\rangle$, Alice holding one half, Bob the other | $[qq]$ |

An ebit on its own cannot carry any message (each half alone looks like a fair coin, whatever
anyone does to the other half). A qubit sent on its own can carry at most **one** classical bit:
this is a special case of **Holevo's theorem** (Nielsen and Chuang, section 12.1), which says that
$n$ qubits can never convey more than $n$ classical bits. The two protocols show how an ebit
changes these numbers:

$$
\text{superdense coding:}\quad [qq] + [q\to q] \ \ge\ 2\,[c\to c], \qquad
\text{teleportation:}\quad [qq] + 2\,[c\to c] \ \ge\ [q\to q].
$$

Throughout this lesson the shared pair was prepared earlier, with the circuit of lesson 4
($H$ then CNOT on $|00\rangle$), and one qubit was given to each party.

## Superdense coding

Alice wants to send two bits $b_1b_2$ to Bob. They share $|\Phi^+\rangle = \frac{1}{\sqrt2}(|00\rangle + |11\rangle)$,
with **qubit 0 held by Alice** and **qubit 1 by Bob**.

**Encoding.** Alice applies one of four gates to her qubit only: $X$ if $b_2 = 1$, then $Z$ if
$b_1 = 1$. Using $(Z^{b_1}X^{b_2}\otimes I)$:

| message $b_1b_2$ | Alice applies | resulting two-qubit state |
|---|---|---|
| 00 | $I$ | $\frac{1}{\sqrt2}(\ket{00} + \ket{11}) = \ket{\Phi^+}$ |
| 01 | $X$ | $\frac{1}{\sqrt2}(\ket{10} + \ket{01}) = \ket{\Psi^+}$ |
| 10 | $Z$ | $\frac{1}{\sqrt2}(\ket{00} - \ket{11}) = \ket{\Phi^-}$ |
| 11 | $ZX$ | $\frac{1}{\sqrt2}(\ket{01} - \ket{10}) = \ket{\Psi^-}$ |

Check the last row: $X$ on qubit 0 gives $\frac{1}{\sqrt2}(|10\rangle + |01\rangle)$; then $Z$ on qubit 0
puts a minus sign on the term whose qubit 0 is 1: $\frac{1}{\sqrt2}(-|10\rangle + |01\rangle) = |\Psi^-\rangle$.

The remarkable thing: acting on **her half alone**, Alice can reach all four Bell states, which
are orthogonal. She then **sends her qubit** to Bob.

**Decoding.** Bob now holds both qubits in one of four orthogonal states, so he can tell them apart
perfectly (lesson 3). He undoes the Bell-state preparation: CNOT$_{0\to1}$, then $H$ on qubit 0. In
lesson 4 you showed that $H$-then-CNOT maps $|xy\rangle$ to the Bell state with label $xy$
($|00\rangle\to|\Phi^+\rangle$, $|01\rangle\to|\Psi^+\rangle$, $|10\rangle\to|\Phi^-\rangle$, $|11\rangle\to|\Psi^-\rangle$).
Running it backwards maps each Bell state to its label, which is exactly Alice's message. Measuring
gives $b_1b_2$ with certainty.

```text
            shared earlier          | Alice encodes         | Bob decodes (Bell measurement)
 q0: |0> ──[H]──●────────────────────[X^b2]──[Z^b1]──~~~~~~~──●──[H]──[M]══ b1
                │         (Alice's qubit, later sent to Bob)  │
 q1: |0> ───────⊕─────────────────────────────────────────────⊕───────[M]══ b2
                      (Bob's qubit, never moves)
```

```python run
import numpy as np

I2 = np.eye(2); X = np.array([[0, 1], [1, 0]]); Z = np.diag([1, -1])
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
CNOT = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]])

phi_plus = CNOT @ np.kron(H, I2) @ np.array([1, 0, 0, 0])      # shared ebit

def encode(b1, b2, state):
    U = np.linalg.matrix_power(Z, b1) @ np.linalg.matrix_power(X, b2)
    return np.kron(U, I2) @ state          # Alice touches qubit 0 only

def decode(state):
    out = np.kron(H, I2) @ CNOT @ state    # CNOT first, then H on qubit 0
    probs = np.abs(out) ** 2
    return format(int(np.argmax(probs)), "02b"), probs.round(6)

for b1 in (0, 1):
    for b2 in (0, 1):
        sent = encode(b1, b2, phi_plus)
        bits, probs = decode(sent)
        print(f"message {b1}{b2}: state {sent.round(3)} -> Bob reads {bits}, outcome probs {probs}")
```

:::note Where are the two bits?
It is tempting to say "the qubit carried two bits". Holevo says it can't. The honest accounting is
that the two bits were carried by the qubit **together with** the half of the ebit that Bob already
had. Neither alone holds any information about the message: an eavesdropper who intercepts only
Alice's qubit sees a qubit that, on its own, is maximally random for all four messages.
:::

## Teleportation: the derivation

Now the reverse. Alice holds an unknown $|\psi\rangle = \alpha|0\rangle + \beta|1\rangle$ on **qubit 0**.
Alice and Bob share $|\Phi^+\rangle$ on **qubits 1 (Alice) and 2 (Bob)**. The protocol:

1. Alice applies CNOT from qubit 0 to qubit 1, then $H$ to qubit 0.
2. Alice measures qubits 0 and 1, getting bits $m_1$ and $m_2$, and phones them to Bob.
3. Bob applies $X$ to qubit 2 if $m_2 = 1$, then $Z$ if $m_1 = 1$.

Afterwards Bob's qubit is in state $|\psi\rangle$. Here is the circuit (double lines carry
classical bits; Bob's gates are controlled by them):

```text
 q0: |psi> ─────────────●──[H]──[M]═══════════════════╗ m1
                        │                             ║
 q1: |0>  ──[H]──●──────⊕───────[M]═══════╗ m2        ║
                 │                        ║           ║
 q2: |0>  ───────⊕────────────────────[X^m2]────────[Z^m1]───  |psi>
          └ shared Bell pair ┘ └─ Alice ──────┘ └──────── Bob ────────┘
```

Let us follow the state through, carefully. Write $|abc\rangle$ for qubits 0, 1, 2.

**Start.**

$$
|\psi\rangle|\Phi^+\rangle = (\alpha|0\rangle + \beta|1\rangle)\tfrac{1}{\sqrt2}(|00\rangle + |11\rangle)
= \tfrac{1}{\sqrt2}\big(\alpha|000\rangle + \alpha|011\rangle + \beta|100\rangle + \beta|111\rangle\big).
$$

**After CNOT$_{0\to1}$.** Terms with qubit 0 equal to 1 have qubit 1 flipped:

$$
\tfrac{1}{\sqrt2}\big(\alpha|000\rangle + \alpha|011\rangle + \beta|110\rangle + \beta|101\rangle\big).
$$

**After $H$ on qubit 0.** Replace $|0\rangle_0 \to \frac{1}{\sqrt2}(|0\rangle + |1\rangle)$ and
$|1\rangle_0 \to \frac{1}{\sqrt2}(|0\rangle - |1\rangle)$:

$$
\tfrac12\Big[\alpha(|0\rangle + |1\rangle)(|00\rangle + |11\rangle) + \beta(|0\rangle - |1\rangle)(|10\rangle + |01\rangle)\Big].
$$

**Regroup by Alice's two qubits.** Expand and collect the four values of qubits 0 and 1:

$$
\begin{aligned}
\tfrac12\Big[\ &|00\rangle\,(\alpha|0\rangle + \beta|1\rangle)\\
+\ &|01\rangle\,(\alpha|1\rangle + \beta|0\rangle)\\
+\ &|10\rangle\,(\alpha|0\rangle - \beta|1\rangle)\\
+\ &|11\rangle\,(\alpha|1\rangle - \beta|0\rangle)\ \Big].
\end{aligned}
$$

Each bracket is a Pauli applied to $|\psi\rangle$: $|\psi\rangle$, $X|\psi\rangle$, $Z|\psi\rangle$ and
$XZ|\psi\rangle$ (check the last: $Z|\psi\rangle = \alpha|0\rangle - \beta|1\rangle$, then $X$ swaps the basis
states). Compactly:

$$
\boxed{\;\tfrac12\sum_{m_1, m_2\in\{0,1\}} |m_1m_2\rangle\otimes X^{m_2}Z^{m_1}|\psi\rangle\;}
$$

**Measurement.** Alice's measurement gives each of the four outcomes with probability
$|\tfrac12|^2\cdot\lVert X^{m_2}Z^{m_1}\psi\rVert^2 = \frac14$, **independent of $\psi$**, and leaves
Bob's qubit in $X^{m_2}Z^{m_1}|\psi\rangle$.

**Correction.** Bob applies $X^{m_2}$ and then $Z^{m_1}$:
$Z^{m_1}X^{m_2}X^{m_2}Z^{m_1}|\psi\rangle = |\psi\rangle$, because $X^2 = Z^2 = I$. Done.

| Alice measures $m_1m_2$ | Bob's qubit before correction | Bob applies |
|---|---|---|
| 00 | $\alpha\ket{0} + \beta\ket{1}$ | nothing |
| 01 | $\alpha\ket{1} + \beta\ket{0}$ | $X$ |
| 10 | $\alpha\ket{0} - \beta\ket{1}$ | $Z$ |
| 11 | $\alpha\ket{1} - \beta\ket{0}$ | $X$ then $Z$ |

:::tip A slicker view: Alice measures in the Bell basis
CNOT then $H$ then measure is a **Bell measurement** of qubits 0 and 1 (lesson 4's circuit run
backwards). The boxed identity is equivalent to
$|\psi\rangle_0|\Phi^+\rangle_{12} = \frac12\big(|\Phi^+\rangle|\psi\rangle + |\Psi^+\rangle X|\psi\rangle + |\Phi^-\rangle Z|\psi\rangle + |\Psi^-\rangle XZ|\psi\rangle\big)$,
with the Bell states on qubits 0, 1 and the Pauli-twisted copies on qubit 2. So *before anyone does
anything* the three-qubit state already contains $|\psi\rangle$ on Bob's side, scrambled by one of four
Paulis; Alice's Bell measurement only tells Bob which one.
:::

## What teleportation does not do

Teleportation sounds like science fiction, so it is worth being precise about its limits.

* **It does not clone.** After the protocol Alice's qubits are in the basis state $|m_1m_2\rangle$;
  nothing of $|\psi\rangle$ remains with her. One copy went in, one copy came out, as no-cloning
  demands.
* **It does not move matter or energy**, only the quantum state. Bob's qubit was there all along.
* **It is not faster than light.** Until Bob receives $m_1m_2$, his qubit is in one of
  $|\psi\rangle, X|\psi\rangle, Z|\psi\rangle, XZ|\psi\rangle$ with equal probability. Averaged over the four
  equally likely cases, every measurement he could make gives a fair coin (an exercise asks you to
  prove it), so he learns nothing about $|\psi\rangle$ until the classical bits arrive, at most at
  the speed of light.
* **Alice learns nothing about $|\psi\rangle$.** Her outcomes are uniformly random whatever
  $|\psi\rangle$ is. That is not a coincidence: if her outcomes carried information about $|\psi\rangle$,
  the measurement would have disturbed it and Bob could not end up with a perfect copy.
* **It works on entanglement too.** If qubit 0 is itself entangled with some other qubit R, the
  protocol transfers that entanglement to Bob, by linearity: this is **entanglement swapping**, the
  basis of quantum repeaters (final exercise).

Teleportation is real: it has been demonstrated with photons, trapped ions, superconducting
qubits, and between a ground station and a satellite more than 1,000 km away. Inside quantum
computers it is a working tool: **gate teleportation** applies hard gates such as $T$ by teleporting
through a specially prepared state, which is how many fault-tolerant architectures implement them.

## Simulating mid-circuit measurement

To simulate teleportation literally you need what your simulator already has: one- and two-qubit
gates, a measurement of one qubit that collapses the state, and ordinary Python `if` statements
for Bob's corrections (**classical feed-forward**).

```python run
import numpy as np

def apply_1q(state, U, k, n):
    psi = np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)
    idx = [slice(None)] * n; idx[c] = 1
    tt = t if t < c else t - 1
    psi[tuple(idx)] = np.moveaxis(np.tensordot(U, psi[tuple(idx)], axes=([1], [tt])), 0, tt)
    return psi.reshape(-1)

def measure_qubit(state, k, n, rng):
    psi = state.reshape([2] * n)
    p1 = float(np.sum(np.abs(np.take(psi, 1, axis=k)) ** 2))
    b = int(rng.random() < p1)
    out = psi.copy(); idx = [slice(None)] * n; idx[k] = 1 - b; out[tuple(idx)] = 0
    out = out.reshape(-1)
    return b, out / np.linalg.norm(out)

X = np.array([[0, 1], [1, 0]], dtype=complex)
Z = np.diag([1, -1]).astype(complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)

def teleport(psi, rng):
    state = np.kron(psi, [1, 0, 0, 0]).astype(complex)   # |psi>|00>
    state = apply_1q(state, H, 1, 3)                      # make the Bell pair on qubits 1, 2
    state = apply_controlled(state, X, 1, 2, 3)
    state = apply_controlled(state, X, 0, 1, 3)           # Alice: CNOT 0 -> 1
    state = apply_1q(state, H, 0, 3)                      #        H on 0
    m1, state = measure_qubit(state, 0, 3, rng)           #        measure
    m2, state = measure_qubit(state, 1, 3, rng)
    if m2: state = apply_1q(state, X, 2, 3)               # Bob: corrections
    if m1: state = apply_1q(state, Z, 2, 3)
    bob = state.reshape(2, 2, 2)[m1, m2, :]               # qubit 2's amplitudes
    return m1, m2, bob

rng = np.random.default_rng(2024)
psi = np.array([0.6, 0.8 * np.exp(0.9j)])
for _ in range(6):
    m1, m2, bob = teleport(psi, rng)
    print(f"Alice got {m1}{m2};  Bob holds {bob.round(4)};  fidelity |<psi|bob>|^2 = {abs(np.vdot(psi, bob))**2:.6f}")
```

Different runs give different outcomes $m_1m_2$, but the fidelity is always 1: Bob's qubit is
exactly $|\psi\rangle$, including its relative phase $e^{0.9i}$.

### The deferred measurement principle

Bob's "apply $X$ if $m_2 = 1$" is a gate **controlled by a classical bit**. Replace it by a gate
controlled by the **qubit** that would have been measured, and measure later (or never): the
statistics of everything are unchanged. This is the **deferred measurement principle** (Nielsen
and Chuang, section 4.4): measurements can always be moved to the end of a circuit, with classically
controlled operations replaced by quantum-controlled ones. For teleportation this gives a purely
unitary circuit:

```text
 q0: |psi> ─────────────●──[H]──────────●──       q0 ends in |+>
                        │               │
 q1: |0>  ──[H]──●──────⊕──────●────────┼──       q1 ends in |+>
                 │             │        │
 q2: |0>  ───────⊕─────────────⊕────────●──       q2 ends in |psi>   (last gate: CZ)
```

Plugging the boxed identity in: CNOT$_{1\to2}$ applies $X^{m_2}$ in each branch and CZ$_{0,2}$ applies
$Z^{m_1}$, leaving $\frac12\sum|m_1m_2\rangle|\psi\rangle = |{+}\rangle|{+}\rangle|\psi\rangle$, a product state with
$|\psi\rangle$ on qubit 2. (You will verify this in code.) The principle matters in practice: some
hardware cannot measure in the middle of a circuit, and it lets theorists assume all measurements
happen at the end.

:::example Superdense coding of the message 11
**Problem.** Follow the state through superdense coding when Alice sends $b_1b_2 = 11$, and show
Bob decodes 11 with certainty.

**Plan.** Apply $X$ then $Z$ to qubit 0 of $|\Phi^+\rangle$, then CNOT$_{0\to1}$, then $H$ on qubit 0.

**Solution.**

1. Start: $\frac{1}{\sqrt2}(|00\rangle + |11\rangle)$.
2. $X$ on qubit 0: $\frac{1}{\sqrt2}(|10\rangle + |01\rangle)$.
3. $Z$ on qubit 0 (sign $-1$ when qubit 0 is 1): $\frac{1}{\sqrt2}(-|10\rangle + |01\rangle) = |\Psi^-\rangle$.
4. Alice sends qubit 0. Bob applies CNOT$_{0\to1}$: $|10\rangle\to|11\rangle$, $|01\rangle\to|01\rangle$, giving
   $\frac{1}{\sqrt2}(|01\rangle - |11\rangle) = \frac{1}{\sqrt2}(|0\rangle - |1\rangle)|1\rangle = |{-}\rangle|1\rangle$.
5. $H$ on qubit 0: $H|{-}\rangle = |1\rangle$, so the state is $|11\rangle$.
6. Measuring gives $11$ with probability 1.

**Check.** The code above printed "message 11 ... Bob reads 11" with outcome probabilities
$(0, 0, 0, 1)$. Notice how step 4 *disentangled* the qubits; the Bell measurement is
the decoding of entanglement into bits.
:::

:::example Teleporting |+i⟩ when Alice measures 11
**Problem.** Alice teleports $|{+i}\rangle = \frac{1}{\sqrt2}(|0\rangle + i|1\rangle)$ and measures $m_1m_2 = 11$.
What state does Bob hold before correcting, what does each correction do, and what happens if he
applies the corrections in the opposite order?

**Plan.** Use the boxed identity with $\alpha = \frac{1}{\sqrt2}$, $\beta = \frac{i}{\sqrt2}$.

**Solution.**

1. Before correction Bob holds $XZ|\psi\rangle = \alpha|1\rangle - \beta|0\rangle = \frac{1}{\sqrt2}(-i|0\rangle + |1\rangle)$.
   Factor out $-i$: $= \frac{-i}{\sqrt2}(|0\rangle + i|1\rangle)$. Up to a global phase, that is $|{+i}\rangle$ again!
   (Its Bloch vector is $(0, 1, 0)$.) For this particular state, $XZ = -iY$ acts as a phase, because
   $|{+i}\rangle$ is an eigenstate of $Y$.
2. Bob applies $X$: $\frac{1}{\sqrt2}(-i|1\rangle + |0\rangle) = |{-i}\rangle$. Then $Z$:
   $\frac{1}{\sqrt2}(|0\rangle + i|1\rangle) = |{+i}\rangle$. Correct.
3. Opposite order, $Z$ then $X$: $Z$ gives $\frac{1}{\sqrt2}(-i|0\rangle - |1\rangle)$; $X$ gives
   $\frac{1}{\sqrt2}(-i|1\rangle - |0\rangle) = -\frac{1}{\sqrt2}(|0\rangle + i|1\rangle) = -|{+i}\rangle$.

**Check.** The wrong order gives $-|\psi\rangle$: since $XZ = -ZX$, swapping the corrections costs only a
**global** phase of $-1$, which is unobservable. So for one-qubit teleportation the order of Bob's
corrections genuinely does not matter. (It would matter if Bob's corrections were themselves
controlled by further quantum logic, where the sign could become relative.)
:::

:::warning Common mistakes
1. **Applying corrections from the wrong bit.** $m_2$ (from the qubit that was CNOT's *target*, qubit 1) controls $X$; $m_1$ (from the qubit that got the $H$, qubit 0) controls $Z$. Swapping them gives the wrong state for outcomes 01 and 10.
2. **Thinking Bob's qubit changes when Alice measures, so information is transmitted.** Bob's measurement statistics are identical before and after Alice acts; only the classical bits make the correlation usable.
3. **Saying superdense coding sends two bits in one qubit, "beating" Holevo.** The pre-shared ebit is part of the channel.
4. **Reading Bob's state with `state[-2:]` or similar.** After measuring qubits 0 and 1, Bob's amplitudes are the slice `state.reshape(2, 2, 2)[m1, m2, :]`, not a fixed slice of the vector.
5. **Forgetting that the outcome probabilities are 1/4 each.** If your simulation of teleportation produces outcome frequencies that depend on $|\psi\rangle$, there is a bug.
:::

:::quiz Quick check
- q: 'In superdense coding, Alice applies $Z$ to her half of $|\Phi^+\rangle$. Which state does Bob end up holding, and which bits does he decode?'
  options:
    - '$|\Phi^-\rangle$; decodes 10'
    - '$|\Psi^+\rangle$; decodes 01'
    - '$|\Phi^-\rangle$; decodes 01'
    - '$|\Phi^+\rangle$; decodes 00'
  answer: A
  solution: |
    1. $Z$ on qubit 0 puts a minus sign on $|11\rangle$: $\frac{1}{\sqrt2}(|00\rangle - |11\rangle) = |\Phi^-\rangle$.
    2. The decoding circuit maps $|\Phi^-\rangle \to |10\rangle$ (the inverse of $H$-then-CNOT on $|10\rangle$).
    3. So Bob reads $10$: **A**. $X$ would have produced $|\Psi^+\rangle$ (message 01); the identity would leave $|\Phi^+\rangle$ (00). Option C pairs the right state with the wrong bits.
- q: 'Which statements about teleportation are true? Select all that apply.'
  type: multi
  options:
    - 'Each of Alice''s four outcomes occurs with probability $\frac14$, whatever $|\psi\rangle$ is.'
    - 'After the protocol, Alice still holds a copy of $|\psi\rangle$.'
    - 'Bob cannot learn anything about $|\psi\rangle$ before Alice''s bits arrive.'
    - 'The protocol consumes one shared Bell pair.'
    - 'Alice must know $\alpha$ and $\beta$ to choose her measurement.'
  answer: [A, C, D]
  solution: |
    1. A is true: each outcome has probability $\frac14\lVert P\psi\rVert^2 = \frac14$, independent of $\psi$.
    2. B is false: Alice's qubits end in the basis state $|m_1m_2\rangle$. A copy would violate no-cloning.
    3. C is true: averaged over the four equally likely Pauli errors, Bob's qubit gives fair coins in every basis.
    4. D is true: the Bell pair is used up; afterwards the qubits are no longer entangled.
    5. E is false: Alice's operations (CNOT, $H$, measure) are the same for every $|\psi\rangle$; that is the whole point.
    6. Correct set: **A, C and D**.
- q: 'Alice measures $m_1m_2 = 01$. Before any correction, Bob''s qubit is in which state?'
  options: ['$\alpha|0\rangle + \beta|1\rangle$', '$\alpha|1\rangle + \beta|0\rangle$', '$\alpha|0\rangle - \beta|1\rangle$', '$\alpha|1\rangle - \beta|0\rangle$']
  answer: B
  solution: |
    1. From the regrouped state, the coefficient of $|01\rangle$ on qubits 0, 1 is $\alpha|1\rangle + \beta|0\rangle$ on qubit 2.
    2. That is $X|\psi\rangle$, so Bob applies $X$ to correct it. **B**.
    3. A goes with outcome 00, C with 10 ($Z|\psi\rangle$) and D with 11 ($XZ|\psi\rangle$).
- q: 'What does the deferred measurement principle let you do in teleportation?'
  options:
    - 'Replace Bob''s classically controlled $X$ and $Z$ by CNOT and CZ gates from Alice''s qubits, and measure at the end or not at all'
    - 'Skip Alice''s Hadamard gate'
    - 'Send the classical bits before Alice measures'
    - 'Teleport without a shared Bell pair'
  answer: A
  solution: |
    1. The principle says measurements can be moved to the end of a circuit if classically controlled operations become quantum-controlled ones.
    2. In teleportation, "X if $m_2$" becomes CNOT from qubit 1 to qubit 2, and "Z if $m_1$" becomes CZ between qubits 0 and 2. **A**.
    3. It changes nothing about the other ingredients: the $H$ is still needed, there are no bits to send before a measurement, and the entanglement is still required (in the unitary version the qubits interact directly, so it is no longer a protocol between distant labs).
:::

## Exercises

:::exercise [easy] Superdense coding by hand
Alice sends $b_1b_2 = 01$. Follow the two-qubit state through Alice's encoding and Bob's decoding
(CNOT$_{0\to1}$, then $H$ on qubit 0), and show Bob reads 01.

:::solution
1. Start: $\frac{1}{\sqrt2}(|00\rangle + |11\rangle)$.
2. $X$ on qubit 0 (since $b_2 = 1$; no $Z$ since $b_1 = 0$): $\frac{1}{\sqrt2}(|10\rangle + |01\rangle) = |\Psi^+\rangle$.
3. CNOT$_{0\to1}$: $|10\rangle \to |11\rangle$, $|01\rangle \to |01\rangle$: $\frac{1}{\sqrt2}(|11\rangle + |01\rangle) = \frac{1}{\sqrt2}(|0\rangle + |1\rangle)|1\rangle = |{+}\rangle|1\rangle$.
4. $H$ on qubit 0: $|0\rangle|1\rangle = |01\rangle$.
5. Bob measures 01 with certainty.

The CNOT turns the Bell state into a product state, and the $H$ converts the X-basis information on
qubit 0 into a computational-basis bit.
:::
:::

:::exercise [easy] Bell states on demand
Write `bell_state(x, y)` returning the 4-amplitude vector of $H$-then-CNOT applied to $|xy\rangle$,
using the formula $\frac{1}{\sqrt2}(|0\,y\rangle + (-1)^x|1\,\bar y\rangle)$ directly (no matrices).

```python starter
import numpy as np

def bell_state(x, y):
    # your code here
    pass
```
```python tests
import numpy as np
s = 1 / np.sqrt(2)
assert np.allclose(bell_state(0, 0), [s, 0, 0, s]), "Phi+"
assert np.allclose(bell_state(0, 1), [0, s, s, 0]), "Psi+"
assert np.allclose(bell_state(1, 0), [s, 0, 0, -s]), "Phi-"
assert np.allclose(bell_state(1, 1), [0, s, -s, 0]), "Psi-"
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
CNOT = np.array([[1,0,0,0],[0,1,0,0],[0,0,0,1],[0,0,1,0]])
for x in (0, 1):
    for y in (0, 1):
        e = np.zeros(4); e[2 * x + y] = 1
        assert np.allclose(bell_state(x, y), CNOT @ np.kron(H, np.eye(2)) @ e)
print("All tests passed!")
```

:::solution
```python
import numpy as np

def bell_state(x, y):
    v = np.zeros(4, dtype=complex)
    v[0 * 2 + y] = 1 / np.sqrt(2)                       # |0 y>
    v[1 * 2 + (1 - y)] = (-1) ** x / np.sqrt(2)         # (-1)^x |1 ybar>
    return v
```
Index $2q_0 + q_1$ is our ordering. The formula comes from $H|x\rangle = \frac{1}{\sqrt2}(|0\rangle + (-1)^x|1\rangle)$
followed by CNOT, which flips $y$ in the branch where qubit 0 is 1. Note that $|\Psi^-\rangle$ comes out
as $(0, \frac{1}{\sqrt2}, -\frac{1}{\sqrt2}, 0) = \frac{1}{\sqrt2}(|01\rangle - |10\rangle)$.
:::
:::

:::exercise [medium] Superdense coding end to end
Write `superdense(b1, b2)` that prepares $|\Phi^+\rangle$, applies Alice's encoding to qubit 0, applies
Bob's decoding, and returns the decoded bits as a tuple `(d1, d2)` (the most likely outcome; check
in your head that it is certain). Also return the outcome probability vector as a second value.

```python starter
import numpy as np

def superdense(b1, b2):
    # return (d1, d2), probs
    pass
```
```python tests
import numpy as np
for b1 in (0, 1):
    for b2 in (0, 1):
        bits, probs = superdense(b1, b2)
        assert tuple(bits) == (b1, b2), f"sent {(b1, b2)}, decoded {bits}"
        assert np.isclose(max(probs), 1.0), "decoding must be certain"
        assert np.isclose(sum(probs), 1.0)
print("All tests passed!")
```

:::solution
```python
import numpy as np

def superdense(b1, b2):
    I2 = np.eye(2); X = np.array([[0, 1], [1, 0]]); Z = np.diag([1, -1])
    H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    CNOT = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]])
    state = CNOT @ np.kron(H, I2) @ np.array([1, 0, 0, 0])           # shared |Phi+>
    U = np.linalg.matrix_power(Z, b1) @ np.linalg.matrix_power(X, b2)  # X first, then Z
    state = np.kron(U, I2) @ state                                      # Alice's half only
    state = np.kron(H, I2) @ CNOT @ state                               # Bob: CNOT, then H
    probs = np.abs(state) ** 2
    k = int(np.argmax(probs))
    return (k >> 1, k & 1), probs
```
`np.kron(U, I2)` acts on qubit 0 only. The decoding matrix $(H\otimes I)\,\mathrm{CNOT}$ is the inverse of
the Bell-preparation circuit, so it maps $(Z^{b_1}X^{b_2}\otimes I)|\Phi^+\rangle$, the Bell state labelled
$b_1b_2$, to $|b_1b_2\rangle$. Index $k$ splits into bits with `k >> 1` (qubit 0) and `k & 1` (qubit 1).
:::
:::

:::exercise [medium] Every teleportation outcome
1. For outcomes $m_1m_2 = 10$ and $11$, write Bob's state before correction in terms of $\alpha, \beta$
   and check that Bob's corrections restore $|\psi\rangle$ exactly.
2. Show that if Bob applies $Z^{m_1}$ **before** $X^{m_2}$ he gets $(-1)^{m_1m_2}|\psi\rangle$, and explain
   why that is acceptable.

:::solution
1. Outcome 10: Bob holds $\alpha|0\rangle - \beta|1\rangle = Z|\psi\rangle$; Bob applies $Z$: $Z^2|\psi\rangle = |\psi\rangle$.
   Outcome 11: Bob holds $\alpha|1\rangle - \beta|0\rangle = XZ|\psi\rangle$; Bob applies $X$ then $Z$:
   $ZX\,XZ|\psi\rangle = Z(X^2)Z|\psi\rangle = Z^2|\psi\rangle = |\psi\rangle$.
2. With the opposite order Bob computes $X^{m_2}Z^{m_1}\,X^{m_2}Z^{m_1}|\psi\rangle$. If either bit is 0 the
   two Paulis commute trivially and the result is $|\psi\rangle$. If both are 1, $XZXZ = X(ZX)Z = X(-XZ)Z = -X^2Z^2 = -I$,
   so he gets $-|\psi\rangle$. Overall $(-1)^{m_1m_2}|\psi\rangle$.
   A sign multiplying the whole state is a global phase, so $-|\psi\rangle$ is physically the same state:
   either order works. (If qubit 0 had been entangled with another system R, the minus sign would
   multiply the whole joint state, so it is still global.)
:::
:::

:::exercise [medium] No signalling
Before Bob hears from Alice, his qubit is in $|\psi\rangle$, $X|\psi\rangle$, $Z|\psi\rangle$ or $XZ|\psi\rangle$, each with
probability $\frac14$. Let $\vec r = (x, y, z)$ be the Bloch vector of $|\psi\rangle$.
1. Find the Bloch vector of each of the four states.
2. Show that if Bob measures along any axis $\hat n$, he gets $+$ with probability exactly $\frac12$.

:::hint
$X$, $Z$ and $XZ = -iY$ are rotations by $\pi$ about $x$, $z$ and $y$ (up to global phase). A rotation by
$\pi$ about an axis keeps that component and negates the other two.
:::

:::solution
1. $|\psi\rangle$: $(x, y, z)$. $X|\psi\rangle$ (rotation by $\pi$ about $x$): $(x, -y, -z)$. $Z|\psi\rangle$:
   $(-x, -y, z)$. $XZ|\psi\rangle = -iY|\psi\rangle$, rotation by $\pi$ about $y$: $(-x, y, -z)$.
2. The average Bloch vector is $\frac14\big[(x + x - x - x),\ (y - y - y + y),\ (z - z + z - z)\big] = (0, 0, 0)$.
   For each case $P(+\hat n) = \frac{1 + \vec r_k\cdot\hat n}{2}$, and averaging over the four equally likely
   cases gives $\frac{1 + \bar{\vec r}\cdot\hat n}{2} = \frac12$.

Whatever $|\psi\rangle$ is and whatever Bob measures, he sees a fair coin. Alice's actions are therefore
invisible to Bob until her classical message arrives, so teleportation cannot signal faster than light.
(In the language of the next module, Bob's **density matrix** is $\frac14\sum_P P|\psi\rangle\langle\psi|P^\dagger = I/2$.)
:::
:::

:::exercise [hard] Teleportation in the simulator
Write `teleport(psi, rng)` that simulates the full protocol on three qubits with **mid-circuit
measurement** and classical feed-forward, returning `(m1, m2, bob)` where `bob` is the
two-amplitude state of qubit 2 at the end. Helper functions are provided.

```python starter
import numpy as np

def apply_1q(state, U, k, n):
    psi = np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)
    idx = [slice(None)] * n; idx[c] = 1
    tt = t if t < c else t - 1
    psi[tuple(idx)] = np.moveaxis(np.tensordot(U, psi[tuple(idx)], axes=([1], [tt])), 0, tt)
    return psi.reshape(-1)

def measure_qubit(state, k, n, rng):
    psi = state.reshape([2] * n)
    p1 = float(np.sum(np.abs(np.take(psi, 1, axis=k)) ** 2))
    b = int(rng.random() < p1)
    out = psi.copy(); idx = [slice(None)] * n; idx[k] = 1 - b; out[tuple(idx)] = 0
    out = out.reshape(-1)
    return b, out / np.linalg.norm(out)

X = np.array([[0, 1], [1, 0]], dtype=complex)
Z = np.diag([1, -1]).astype(complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)

def teleport(psi, rng):
    # your code here: return m1, m2, bob
    pass
```
```python tests
import numpy as np
rng = np.random.default_rng(0)
from collections import Counter
outcomes = Counter()
for trial in range(400):
    v = rng.normal(size=2) + 1j * rng.normal(size=2); v /= np.linalg.norm(v)
    m1, m2, bob = teleport(v, rng)
    assert np.isclose(np.linalg.norm(bob), 1), "Bob's state must be normalised"
    assert np.isclose(abs(np.vdot(v, bob)), 1), f"teleportation failed for outcome {m1}{m2}"
    outcomes[(m1, m2)] += 1
assert len(outcomes) == 4, "all four outcomes should occur"
assert all(60 < c < 140 for c in outcomes.values()), f"outcomes should be roughly uniform: {outcomes}"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def apply_1q(state, U, k, n):
    psi = np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)
    idx = [slice(None)] * n; idx[c] = 1
    tt = t if t < c else t - 1
    psi[tuple(idx)] = np.moveaxis(np.tensordot(U, psi[tuple(idx)], axes=([1], [tt])), 0, tt)
    return psi.reshape(-1)

def measure_qubit(state, k, n, rng):
    psi = state.reshape([2] * n)
    p1 = float(np.sum(np.abs(np.take(psi, 1, axis=k)) ** 2))
    b = int(rng.random() < p1)
    out = psi.copy(); idx = [slice(None)] * n; idx[k] = 1 - b; out[tuple(idx)] = 0
    out = out.reshape(-1)
    return b, out / np.linalg.norm(out)

X = np.array([[0, 1], [1, 0]], dtype=complex)
Z = np.diag([1, -1]).astype(complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)

def teleport(psi, rng):
    n = 3
    state = np.kron(np.asarray(psi, dtype=complex), [1, 0, 0, 0])   # |psi>|0>|0>
    state = apply_1q(state, H, 1, n)                                 # Bell pair on 1, 2
    state = apply_controlled(state, X, 1, 2, n)
    state = apply_controlled(state, X, 0, 1, n)                      # Alice
    state = apply_1q(state, H, 0, n)
    m1, state = measure_qubit(state, 0, n, rng)
    m2, state = measure_qubit(state, 1, n, rng)
    if m2:
        state = apply_1q(state, X, 2, n)                             # Bob
    if m1:
        state = apply_1q(state, Z, 2, n)
    bob = state.reshape(2, 2, 2)[m1, m2, :]
    return m1, m2, bob
```
After both measurements the state is $|m_1m_2\rangle\otimes|\phi\rangle$, so the amplitudes of qubit 2 are the
slice with qubits 0 and 1 fixed at $m_1, m_2$. The test checks fidelity $|\langle\psi|\text{bob}\rangle| = 1$
(allowing a global phase) for 400 random states, and that the outcomes are roughly uniform, as the
derivation predicts.
:::
:::

:::exercise [hard] Teleportation without measurement
Use the deferred measurement principle: build the **unitary** version of teleportation (Bell pair on
qubits 1, 2; CNOT$_{0\to1}$; $H$ on 0; then CNOT$_{1\to2}$ and CZ between 0 and 2) and return the final
3-qubit state. Then check, as the tests do, that it equals $|{+}\rangle|{+}\rangle|\psi\rangle$.

```python starter
import numpy as np

def apply_1q(state, U, k, n):
    psi = np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)
    idx = [slice(None)] * n; idx[c] = 1
    tt = t if t < c else t - 1
    psi[tuple(idx)] = np.moveaxis(np.tensordot(U, psi[tuple(idx)], axes=([1], [tt])), 0, tt)
    return psi.reshape(-1)

X = np.array([[0, 1], [1, 0]], dtype=complex)
Z = np.diag([1, -1]).astype(complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)

def teleport_unitary(psi):
    # your code here: return the final 8-amplitude state
    pass
```
```python tests
import numpy as np
plus = np.array([1, 1]) / np.sqrt(2)
rng = np.random.default_rng(4)
for _ in range(50):
    v = rng.normal(size=2) + 1j * rng.normal(size=2); v /= np.linalg.norm(v)
    out = teleport_unitary(v)
    expected = np.kron(np.kron(plus, plus), v)
    assert np.allclose(out, expected), "final state should be |+>|+>|psi>"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def apply_1q(state, U, k, n):
    psi = np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)
    idx = [slice(None)] * n; idx[c] = 1
    tt = t if t < c else t - 1
    psi[tuple(idx)] = np.moveaxis(np.tensordot(U, psi[tuple(idx)], axes=([1], [tt])), 0, tt)
    return psi.reshape(-1)

X = np.array([[0, 1], [1, 0]], dtype=complex)
Z = np.diag([1, -1]).astype(complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)

def teleport_unitary(psi):
    n = 3
    s = np.kron(np.asarray(psi, dtype=complex), [1, 0, 0, 0])
    s = apply_1q(s, H, 1, n)
    s = apply_controlled(s, X, 1, 2, n)      # shared Bell pair
    s = apply_controlled(s, X, 0, 1, n)      # Alice's CNOT
    s = apply_1q(s, H, 0, n)                 # Alice's H
    s = apply_controlled(s, X, 1, 2, n)      # "X if m2"  ->  CNOT 1 -> 2
    s = apply_controlled(s, Z, 0, 2, n)      # "Z if m1"  ->  CZ 0, 2
    return s
```
Before the last two gates the state is $\frac12\sum|m_1m_2\rangle X^{m_2}Z^{m_1}|\psi\rangle$. CNOT$_{1\to2}$ applies
$X^{m_2}$ in branch $m_2$ and CZ applies $Z^{m_1}$ in branch $m_1$, giving $\frac12\sum|m_1m_2\rangle|\psi\rangle$,
which factorises as $\frac{1}{\sqrt2}(|0\rangle + |1\rangle)\otimes\frac{1}{\sqrt2}(|0\rangle + |1\rangle)\otimes|\psi\rangle$.
Measuring qubits 0 and 1 at the end now gives random bits that no longer matter: deferred measurement
in action. Note the order: the CNOT ($X$) is applied before the CZ ($Z$), mirroring Bob's corrections;
with the other order the branches pick up the relative sign $(-1)^{m_1m_2}$, so qubit 2 still holds
$|\psi\rangle$ but qubits 0 and 1 end in the entangled state $\mathrm{CZ}|{+}{+}\rangle$ (try it).
:::
:::

:::exercise [hard] Entanglement swapping
Qubits 0 and 1 share $|\Phi^+\rangle$, and so do qubits 2 and 3. A middle station holding qubits 1 and 2
performs a Bell measurement (CNOT$_{1\to2}$, $H$ on 1, measure 1 and 2, giving $m_1, m_2$) and
announces the bits. Show that after the correction $Z^{m_1}X^{m_2}$ on qubit 3 (apply $X^{m_2}$ first),
qubits 0 and 3, **which never interacted**, are in $|\Phi^+\rangle$.

:::hint
Teleportation is linear and its corrections do not depend on the input state. Write
$|\Phi^+\rangle_{01} = \frac{1}{\sqrt2}(|0\rangle_0|0\rangle_1 + |1\rangle_0|1\rangle_1)$ and teleport qubit 1 to qubit 3 in
each branch.
:::

:::solution
1. Qubits 1, 2, 3 run exactly the teleportation circuit: qubit 1 plays the role of the input, and the
   pair (2, 3) is the resource. For any input $|\chi\rangle$ on qubit 1, after the measurement with outcome
   $m_1m_2$ and Bob's correction, qubit 3 holds $|\chi\rangle$, with the correction independent of $|\chi\rangle$.
2. The input is not a lone state but half of $|\Phi^+\rangle_{01}$. By linearity, apply the protocol to each
   branch of $\frac{1}{\sqrt2}\big(|0\rangle_0\otimes|0\rangle_1 + |1\rangle_0\otimes|1\rangle_1\big)$: qubit 0 is a spectator,
   and the branch with qubit 1 in $|j\rangle$ ends with qubit 3 in $|j\rangle$.
3. The measurement outcomes have probability $\frac14$ in each branch and the correction is the same
   in both branches, so the branches keep their relative amplitude. Result:
   $\frac{1}{\sqrt2}(|0\rangle_0|0\rangle_3 + |1\rangle_0|1\rangle_3) = |\Phi^+\rangle_{03}$, with qubits 1, 2 left in $|m_1m_2\rangle$.

A simulation confirms it (qubits 0 to 3, our ordering):

```python run
import numpy as np

def apply_1q(state, U, k, n):
    return np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k).reshape(-1)

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)
    idx = [slice(None)] * n; idx[c] = 1
    tt = t if t < c else t - 1
    psi[tuple(idx)] = np.moveaxis(np.tensordot(U, psi[tuple(idx)], axes=([1], [tt])), 0, tt)
    return psi.reshape(-1)

X = np.array([[0, 1], [1, 0]], dtype=complex); Z = np.diag([1, -1]).astype(complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
bell = np.array([1, 0, 0, 1]) / np.sqrt(2)
start = np.kron(bell, bell).astype(complex)                 # Phi+_{01} (x) Phi+_{23}
s = apply_controlled(start, X, 1, 2, 4)
s = apply_1q(s, H, 1, 4)
for m1 in (0, 1):
    for m2 in (0, 1):
        branch = s.reshape(2, 2, 2, 2)[:, m1, m2, :].reshape(-1)   # amplitudes of qubits 0 and 3
        p = np.linalg.norm(branch) ** 2
        b = branch / np.linalg.norm(branch)
        b = apply_1q(b, np.linalg.matrix_power(X, m2), 1, 2)       # correct qubit 3 (now position 1)
        b = apply_1q(b, np.linalg.matrix_power(Z, m1), 1, 2)
        print(f"outcome {m1}{m2}: prob {p:.3f}, qubits 0,3 = {b.real.round(4)}  (Phi+ = [0.7071 0 0 0.7071])")
```

Entanglement swapping is how a **quantum repeater** extends entanglement over long distances: create
short Bell pairs between neighbouring stations, then swap at each station to join them end to end.
:::
:::

:::summary
- Resources: cbits, qubits and **ebits** (shared Bell pairs). Holevo: one qubit alone carries at most one classical bit.
- **Superdense coding**: Alice applies $Z^{b_1}X^{b_2}$ to her half of $|\Phi^+\rangle$, reaching one of four orthogonal Bell states, and sends her qubit; Bob's Bell measurement (CNOT, then $H$, then measure) returns $b_1b_2$. One ebit + one qubit = two bits.
- **Teleportation**: Alice does CNOT$_{0\to1}$, $H_0$ and measures $m_1m_2$; the state is $\frac12\sum|m_1m_2\rangle X^{m_2}Z^{m_1}|\psi\rangle$, so Bob applies $X^{m_2}$ then $Z^{m_1}$. One ebit + two bits = one qubit.
- Alice's outcomes are uniform and independent of $|\psi\rangle$; Bob sees fair coins until the bits arrive: **no cloning, no signalling**.
- Teleportation transfers entanglement too (**entanglement swapping**), the basis of quantum repeaters.
- Mid-circuit measurement plus `if` statements simulate feed-forward; the **deferred measurement principle** replaces classical control by CNOT/CZ and measures at the end.
:::
