---
title: "Measurement"
minutes: 75
objectives:
  - "Apply the Born rule and the collapse rule to measurements in any orthonormal basis"
  - "Measure in the X and Y bases by rotating first, and relate outcome probabilities to the Bloch vector"
  - "Compute expectation values of observables and estimate them from samples, with error bars"
  - "Explain why a single copy of an unknown state cannot be read out, and reconstruct a state by tomography"
  - "Add sampling and collapse to your simulator"
---

You prepare a qubit, run your circuit, press *measure*, and the machine prints `0`. You run
it again: `1`. Then `0`, `0`, `1`. What did those measurements tell you about the state? How
many runs do you need before you trust a probability to two decimal places? And if all you
ever see are zeros and ones, how could you possibly learn a relative phase? Measurement is
where the quantum world meets your program, and it is the one place where quantum mechanics
is **not** reversible. This lesson makes it precise and adds it to your simulator.

## The Born rule and collapse

You have already used the first half of the rule. Here is the full statement for the
computational basis.

:::definition Measurement in the computational basis
Measuring the state $|\psi\rangle = \alpha|0\rangle + \beta|1\rangle$ in the computational
basis gives the outcome $k \in \{0, 1\}$ with probability

$$
P(k) = |\langle k|\psi\rangle|^2 \qquad (\text{so } P(0) = |\alpha|^2,\ P(1) = |\beta|^2),
$$

the **Born rule**. Immediately afterwards the state **is** $|k\rangle$: the measurement
**collapses** the state onto the outcome it reports.
:::

Three consequences are worth spelling out.

* **Repeating a measurement repeats its answer.** After seeing 1 the state is $|1\rangle$,
  so measuring again gives 1 with probability 1. Measurement does not "reveal" $\alpha$ and
  $\beta$; it replaces them.
* **Measurement is not unitary.** Two different states, $|0\rangle$ and $|{+}\rangle$, can both
  end up as $|0\rangle$. No unitary merges states (unitaries preserve inner products), so
  collapse cannot be undone. This is the only irreversible step in the quantum computing model.
* **One shot, one bit.** A single measurement of a qubit produces exactly one classical bit,
  whatever the amplitudes were. To learn probabilities you need many identically prepared
  copies.

In circuit diagrams a measurement is drawn as a meter box, and the wire after it is a
**classical** wire (a double line) carrying a bit:

```text
|psi> ──[H]──[M]══ c      (single line: qubit; double line: classical bit)
```

It is convenient to phrase the Born rule with **projectors**. The matrix
$\Pi_k = |k\rangle\langle k|$ projects onto $|k\rangle$, and

$$
P(k) = \langle\psi|\Pi_k|\psi\rangle, \qquad
|\psi\rangle \;\longrightarrow\; \frac{\Pi_k|\psi\rangle}{\sqrt{P(k)}} .
$$

The division renormalises the collapsed state. In this form the rule extends unchanged to
many qubits and to measuring only some of them (lesson 4).

## Measuring in other bases

Nothing is special about $\{|0\rangle, |1\rangle\}$ except that hardware usually measures in it.
Mathematically you may measure in **any** orthonormal basis $\{|b_0\rangle, |b_1\rangle\}$:

$$
P(b_k) = |\langle b_k|\psi\rangle|^2, \qquad \text{state afterwards } |b_k\rangle .
$$

In practice you **rotate, then measure**. If $U$ maps the measurement basis onto the
computational one ($U|b_k\rangle = |k\rangle$), then
$\langle k|U|\psi\rangle = \langle U^\dagger k|\psi\rangle = \langle b_k|\psi\rangle$,
so applying $U$ and then measuring in the computational basis gives exactly the probabilities of a
$\{|b_k\rangle\}$ measurement.

| measure in | basis states (outcome 0, 1) | gate(s) before a Z measurement |
|---|---|---|
| Z basis | $\ket{0}$, $\ket{1}$ | none |
| X basis | $\ket{+}$, $\ket{-}$ | $H$ |
| Y basis | $\ket{+i}$, $\ket{-i}$ | $S^\dagger$ then $H$ |

(Check the Y row: $HS^\dagger|{+i}\rangle = H\tfrac{1}{\sqrt2}(|0\rangle + (-i)(i)|1\rangle) = H|{+}\rangle = |0\rangle$.)

A measurement along any Bloch-sphere direction $\hat n$ uses the basis $\{|{+}\hat n\rangle, |{-}\hat n\rangle\}$
of the two states at $\pm\hat n$. Combining the overlap formula from lesson 1 with the fact
that $|{+}\hat n\rangle$ has Bloch vector $\hat n$:

$$
\boxed{\;P(+\hat n) = \frac{1 + \vec r\cdot\hat n}{2}, \qquad P(-\hat n) = \frac{1 - \vec r\cdot\hat n}{2}\;}
$$

where $\vec r$ is the state's Bloch vector. Measurement probes **one component** of the Bloch
vector. The state $|0\rangle$ (at $\hat z$) measured in the X basis has $\vec r\cdot\hat x = 0$:
a fair coin. The state $|{+}\rangle$ measured in the X basis gives $+$ with certainty. This is how
you finally *see* a relative phase: $|{+}\rangle$ and $|{-}\rangle$ are indistinguishable in the Z basis
and perfectly distinguishable in the X basis.

```python run
import numpy as np

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
Sdg = np.diag([1, -1j])
PRE = {"Z": np.eye(2), "X": H, "Y": H @ Sdg}      # Y: apply S-dagger first, then H

def basis_probs(psi, basis):
    phi = PRE[basis] @ psi
    return np.abs(phi) ** 2

s = 1 / np.sqrt(2)
for name, psi in [("|0>", np.array([1, 0])), ("|+>", np.array([s, s])),
                  ("|->", np.array([s, -s])), ("|+i>", np.array([s, 1j * s]))]:
    print(f"{name:5}", {b: basis_probs(psi, b).round(3).tolist() for b in "ZXY"})
```

Each row shows one state measured three ways. Every cardinal state is certain in exactly one
basis and a fair coin in the other two.

## Observables and expectation values

Physicists package a measurement together with the numbers it reports into an
**observable**: a Hermitian matrix $A$ whose eigenvectors are the measurement basis and whose
eigenvalues are the values reported. By the spectral theorem $A = \sum_k a_k\Pi_k$, and the
average value over many shots, the **expectation value**, is

$$
\langle A\rangle = \sum_k a_k P(k) = \sum_k a_k\langle\psi|\Pi_k|\psi\rangle = \langle\psi|A|\psi\rangle .
$$

The Pauli matrices are the standard observables. $Z = (+1)\Pi_0 + (-1)\Pi_1$ reports $+1$ for
outcome 0 and $-1$ for outcome 1, so

$$
\langle Z\rangle = P(0) - P(1) = z, \qquad \langle X\rangle = x, \qquad \langle Y\rangle = y .
$$

**The Bloch vector is the vector of Pauli expectation values.** Because each Pauli outcome is
$\pm1$, its variance is $\langle Z^2\rangle - \langle Z\rangle^2 = 1 - z^2$. A state at the north
pole has zero variance in $Z$ (always $+1$) and maximal variance in $X$ and $Y$.

:::warning Outcome labels versus eigenvalues
Hardware reports bits $0$ and $1$; the observable $Z$ reports $+1$ and $-1$. The map is
$0 \mapsto +1$, $1 \mapsto -1$, that is $(-1)^{\text{bit}}$. Mixing the two conventions is the
commonest sign error in quantum programming: $\langle Z\rangle = P(0) - P(1)$, not $P(1) - P(0)$,
and not the average of the bits (which is $P(1)$).
:::

## Sampling and shot noise

A real quantum computer does not hand you probabilities. You run the circuit $N$ times
(**shots**) and get **counts**. Your simulator should do the same, so that you learn to live
with statistics. Step 3 of the simulator adds two functions:

* `measure(psi, rng)` draws one outcome with the Born rule and returns it **with the collapsed
  state**;
* `sample(psi, shots, rng)` draws many outcomes from the same state **without** collapsing it
  (equivalent to preparing the state afresh for every shot, which is what hardware does).

They work for any number of qubits: the index of an amplitude, written in binary, is the
outcome bit string (lesson 4 explains the ordering).

```python run
import numpy as np
from collections import Counter

def measure(psi, rng):
    """One computational-basis measurement: returns (outcome index, collapsed state)."""
    p = np.abs(psi) ** 2
    k = rng.choice(len(psi), p=p / p.sum())
    post = np.zeros_like(psi)
    post[k] = 1
    return k, post

def sample(psi, shots, rng):
    """Counts of bit strings from `shots` fresh preparations of psi."""
    n = int(np.log2(len(psi)))
    p = np.abs(psi) ** 2
    outcomes = rng.choice(len(psi), size=shots, p=p / p.sum())
    return Counter(format(k, f"0{n}b") for k in outcomes)

rng = np.random.default_rng(seed=42)
psi = np.array([np.sqrt(0.7), np.sqrt(0.3) * 1j])
k, post = measure(psi, rng)
print("one shot:", k, " state afterwards:", post)
print("measure again:", measure(post, rng)[0], measure(post, rng)[0], measure(post, rng)[0])

for shots in [10, 100, 1000, 10000, 100000]:
    c = sample(psi, shots, rng)
    p0 = c["0"] / shots
    print(f"{shots:>6} shots: P(0) estimate = {p0:.4f}   error = {p0 - 0.7:+.4f}"
          f"   expected size ~ {np.sqrt(0.7 * 0.3 / shots):.4f}")
```

The errors shrink like $1/\sqrt N$: to get one more decimal digit you need **100 times** as many
shots. The reason is the binomial distribution. The number of zeros in $N$ shots has mean $Np$
and variance $Np(1-p)$, so the frequency $\hat p = n_0/N$ has

$$
\mathbb E[\hat p] = p, \qquad \mathrm{SE}(\hat p) = \sqrt{\frac{p(1-p)}{N}} \le \frac{1}{2\sqrt N} .
$$

The estimate $\hat z = (n_0 - n_1)/N = 2\hat p - 1$ of $\langle Z\rangle$ has twice that error,
$\sqrt{(1 - z^2)/N} \le 1/\sqrt N$. This **shot noise** is a fundamental cost of quantum
computing, separate from hardware errors, and it is why algorithms that end in "estimate an
expectation value" (like the variational algorithms of the next module) need many thousands of
shots.

:::example Three measurements of one state
**Problem.** A qubit is prepared as $|\psi\rangle = R_y(\pi/3)|0\rangle$. Find the outcome
probabilities when you measure it in the Z, X and Y bases, and the three expectation values.

**Plan.** Write the amplitudes, compute the Bloch vector, then use $P(\pm\hat n) = (1 \pm \vec r\cdot\hat n)/2$.

**Solution.**

1. $R_y(\theta)|0\rangle = \cos\frac\theta2|0\rangle + \sin\frac\theta2|1\rangle$, so
   $|\psi\rangle = \frac{\sqrt3}{2}|0\rangle + \frac12|1\rangle$.
2. Bloch vector: $\alpha^*\beta = \frac{\sqrt3}{4}$ (real), so $x = \frac{\sqrt3}{2}$, $y = 0$,
   $z = \frac34 - \frac14 = \frac12$. (It is the point at polar angle $60°$ in the $x$-$z$ plane, as
   $R_y(\pi/3)$ should give.)
3. Z basis: $P(0) = \frac{1 + 1/2}{2} = \frac34$, $P(1) = \frac14$; $\langle Z\rangle = \frac12$.
4. X basis: $P(+) = \frac{1 + \sqrt3/2}{2} \approx 0.933$, $P(-) \approx 0.067$; $\langle X\rangle = \frac{\sqrt3}{2} \approx 0.866$.
5. Y basis: $P(+i) = P(-i) = \frac12$; $\langle Y\rangle = 0$.

**Check.** Direct calculation for X: $\langle{+}|\psi\rangle = \frac{1}{\sqrt2}(\frac{\sqrt3}{2} + \frac12)$,
squared: $\frac12(\frac34 + \frac{\sqrt3}{2} + \frac14) = \frac12(1 + \frac{\sqrt3}{2})$. ✓ And
$x^2 + y^2 + z^2 = \frac34 + \frac14 = 1$.

```python run
import numpy as np
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
Sdg = np.diag([1, -1j])
psi = np.array([np.cos(np.pi / 6), np.sin(np.pi / 6)], dtype=complex)
for name, U in [("Z", np.eye(2)), ("X", H), ("Y", H @ Sdg)]:
    p = np.abs(U @ psi) ** 2
    print(f"{name} basis: P = {p.round(4)}  <{name}> = {p[0] - p[1]:+.4f}")
```
:::

:::example How many shots?
**Problem.** You want to estimate $\langle Z\rangle$ of some unknown state to within $\pm 0.01$
with about 95% confidence. How many shots do you need in the worst case? And if you only need
$\pm 0.1$?

**Plan.** Use the standard error of $\hat z$ and the normal approximation: 95% of estimates lie
within about $1.96$ standard errors.

**Solution.**

1. $\mathrm{SE}(\hat z) = \sqrt{(1 - z^2)/N}$. The worst case is $z = 0$, giving $1/\sqrt N$.
2. Require $1.96/\sqrt N \le 0.01$, so $\sqrt N \ge 196$ and $N \ge 38\,416$.
3. For $\pm0.1$: $\sqrt N \ge 19.6$, so $N \ge 385$.

**Check.** Ten times the precision costs $100$ times the shots, the $1/\sqrt N$ law again. If you
already know the state is near a pole ($z \approx \pm 1$) the variance $1 - z^2$ is small and far
fewer shots suffice, which is why good algorithms aim to finish in a near-certain state.
:::

## What you cannot learn from one copy

Suppose a friend hands you **one** qubit in a state you don't know. Can you find
$\alpha$ and $\beta$? No. Any measurement gives one bit and destroys the original. Could you at
least tell *which of two known states* you were given?

:::theorem Non-orthogonal states cannot be distinguished perfectly
If $\langle\phi|\psi\rangle \ne 0$, no projective measurement identifies with certainty which of
$|\psi\rangle$ and $|\phi\rangle$ it was given.
:::

:::proof
Suppose some measurement with projectors $\{\Pi_k\}$ did. Let $A$ be the set of outcomes on which
you answer "$\psi$", and $P_A = \sum_{k\in A}\Pi_k$, itself a projector ($P_A^2 = P_A = P_A^\dagger$).
Perfect identification means $\langle\psi|P_A|\psi\rangle = 1$ and $\langle\phi|P_A|\phi\rangle = 0$.

1. $\langle\phi|P_A|\phi\rangle = \lVert P_A\phi\rVert^2 = 0$, so $P_A|\phi\rangle = 0$.
2. $\lVert (I - P_A)\psi\rVert^2 = 1 - \langle\psi|P_A|\psi\rangle = 0$, so $P_A|\psi\rangle = |\psi\rangle$.
3. Then $\langle\phi|\psi\rangle = \langle\phi|P_A\psi\rangle = \langle P_A\phi|\psi\rangle = 0$,
   contradicting $\langle\phi|\psi\rangle \ne 0$. $\blacksquare$
:::

(The same holds for the most general measurements, called POVMs; see Nielsen and Chuang, section 2.2.4.)
Orthogonal states, by contrast, *can* be told apart: measure in a basis containing both.

So information about a state comes only from **many copies**. With many copies you can
reconstruct the state completely by **quantum state tomography**: measure $\langle X\rangle$,
$\langle Y\rangle$ and $\langle Z\rangle$ on separate batches of copies, and the three estimates are the
Bloch vector, which (lesson 1) determines the state up to global phase.

```python run
import numpy as np

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
Sdg = np.diag([1, -1j])
PRE = {"X": H, "Y": H @ Sdg, "Z": np.eye(2)}

def tomography(psi, shots, rng):
    r = []
    for b in "XYZ":
        p0 = abs((PRE[b] @ psi)[0]) ** 2
        n0 = rng.binomial(shots, min(max(p0, 0.0), 1.0))   # counts of outcome 0
        r.append((2 * n0 - shots) / shots)                   # (n0 - n1) / N
    return np.array(r)

rng = np.random.default_rng(3)
theta, phi = 1.0, 2.0
psi = np.array([np.cos(theta / 2), np.exp(1j * phi) * np.sin(theta / 2)])
true_r = [np.sin(theta) * np.cos(phi), np.sin(theta) * np.sin(phi), np.cos(theta)]
print("true Bloch vector:", np.round(true_r, 4))
for shots in [100, 10_000, 1_000_000]:
    est = tomography(psi, shots, rng)
    print(f"{shots:>9} shots per basis -> {est.round(4)}  error {np.linalg.norm(est - true_r):.4f}")
```

Tomography of $n$ qubits needs $3^n$ measurement settings and a number of shots that grows
exponentially too: it is a tool for checking small devices, not a way to read out big
computations. A quantum algorithm must instead be designed so that the answer is a **likely
outcome of one measurement**. Every algorithm in lessons 6 and 7 is built that way.

:::warning Common mistakes
1. **Thinking measurement reads the amplitudes.** It returns one outcome and collapses the state. Probabilities need many fresh copies.
2. **Rotating the wrong way for the Y basis.** Apply $S^\dagger$ then $H$ (matrix $HS^\dagger$). Using $S$ swaps $|{+i}\rangle$ and $|{-i}\rangle$, flipping the sign of every $\langle Y\rangle$ you measure.
3. **Sign of $\langle Z\rangle$.** Bit 0 means eigenvalue $+1$. $\langle Z\rangle = P(0) - P(1)$.
4. **Collapsing when you meant to sample.** Drawing 1000 shots by repeatedly calling a collapsing `measure` on the *same* state variable gives 1000 copies of the first outcome. Each shot must start from a fresh preparation.
5. **Passing unnormalised probabilities to `rng.choice`.** Floating-point rounding can make $\sum|\psi_k|^2 = 0.9999999999$, and NumPy then raises "probabilities do not sum to 1". Divide by the sum.
6. **Expecting exact frequencies.** With 1000 shots, a 50/50 state typically gives between about 470 and 530 zeros. A difference of a few percent is noise, not a bug.
:::

:::quiz Quick check
- q: 'The state $\frac{1}{\sqrt5}(|0\rangle + 2|1\rangle)$ is measured in the computational basis and gives 1. What does a second measurement in the same basis give?'
  options: ['1 with probability 1', '1 with probability $\frac45$', '0 or 1 with probability $\frac12$ each', '0 with probability $\frac15$']
  answer: A
  solution: |
    1. After the first measurement gives 1, the state collapses to $|1\rangle$.
    2. Measuring $|1\rangle$ gives 1 with probability $|\langle 1|1\rangle|^2 = 1$. **A**.
    3. Option B uses the original amplitudes, which no longer describe the qubit. C and D likewise ignore collapse.
- q: 'Which states give outcome $+$ with probability exactly $\frac12$ when measured in the X basis? Select all that apply.'
  type: multi
  options: ['$|0\rangle$', '$|{-}\rangle$', '$|{+i}\rangle$', '$\frac{1}{\sqrt2}(|0\rangle + e^{i\pi/3}|1\rangle)$']
  answer: [A, C]
  solution: |
    1. Use $P(+) = (1 + x)/2$, so we need $x = 0$.
    2. A: $|0\rangle$ has $\vec r = (0,0,1)$, $x = 0$. Yes.
    3. B: $|{-}\rangle$ has $x = -1$, so $P(+) = 0$.
    4. C: $|{+i}\rangle$ has $\vec r = (0,1,0)$, $x = 0$. Yes.
    5. D: $x = 2\,\mathrm{Re}(\tfrac12 e^{i\pi/3}) = \cos(\pi/3) = \tfrac12$, so $P(+) = \tfrac34$.
    6. Correct set: **A and C**.
- q: 'To measure in the Y basis using hardware that only measures in the Z basis, which gate(s) do you apply first, in time order?'
  options: ['$H$ then $S^\dagger$', '$S^\dagger$ then $H$', '$S$ then $H$', '$H$ only']
  answer: B
  solution: |
    1. We need $U$ with $U|{+i}\rangle = |0\rangle$.
    2. $S^\dagger|{+i}\rangle = \frac{1}{\sqrt2}(|0\rangle + (-i)\,i|1\rangle) = |{+}\rangle$, then $H|{+}\rangle = |0\rangle$. So $S^\dagger$ first, then $H$: **B**.
    3. C ($S$ first) would turn $|{+i}\rangle$ into $|{-}\rangle$ and then $|1\rangle$: the labels come out swapped. A applies the gates in the wrong order; D measures X, not Y.
- q: 'Roughly how many shots are needed to estimate a probability near $\frac12$ to a standard error of $0.005$?'
  options: ['$100$', '$2\,500$', '$10\,000$', '$40\,000$']
  answer: C
  solution: |
    1. $\mathrm{SE}(\hat p) = \sqrt{p(1-p)/N}$, which at $p = \frac12$ is $\frac{1}{2\sqrt N}$.
    2. Set $\frac{1}{2\sqrt N} = 0.005$: $\sqrt N = 100$, so $N = 10\,000$. **C**.
    3. $2\,500$ shots give $0.01$; $40\,000$ shots give $0.0025$; $100$ shots give $0.05$.
:::

## Exercises

:::exercise [easy] Collapse by hand
The state $|\psi\rangle = \frac{1}{\sqrt5}(|0\rangle + 2i|1\rangle)$ is measured in the computational
basis.
1. Give both outcome probabilities and the state after each outcome.
2. The qubit is then measured in the X basis. For each first outcome, give the probabilities of
   $+$ and $-$.

:::solution
1. $P(0) = \frac15$, state afterwards $|0\rangle$. $P(1) = \frac{|2i|^2}{5} = \frac45$, state
   afterwards $\frac{2i|1\rangle}{|2i|} = i|1\rangle$, which is $|1\rangle$ up to a global phase.
2. Whichever outcome occurred, the state is now a pole of the Bloch sphere, with $x = 0$. So the X
   measurement gives $+$ and $-$ with probability $\frac12$ each, in both cases.

Notice what was lost: the original state had $\vec r = (0, \frac45, -\frac35)$
($\alpha^*\beta = \frac{2i}{5}$), with a definite relative phase. After the Z measurement that phase
information is gone for good.
:::
:::

:::exercise [easy] Expectation values
Write `expectation(psi, A)` returning the real number $\langle\psi|A|\psi\rangle$ for a
normalised state `psi` and a Hermitian matrix `A`.

```python starter
import numpy as np

def expectation(psi, A):
    # your code here
    pass
```
```python tests
import numpy as np
X = np.array([[0, 1], [1, 0]]); Y = np.array([[0, -1j], [1j, 0]]); Z = np.diag([1, -1])
s = 1 / np.sqrt(2)
assert np.isclose(expectation(np.array([1, 0]), Z), 1.0)
assert np.isclose(expectation(np.array([s, s]), X), 1.0)
assert np.isclose(expectation(np.array([s, 1j * s]), Y), 1.0)
assert np.isclose(expectation(np.array([s, 1j * s]), X), 0.0)
psi = np.array([np.sqrt(3) / 2, 0.5])
assert np.isclose(expectation(psi, Z), 0.5) and np.isclose(expectation(psi, X), np.sqrt(3) / 2)
assert isinstance(expectation(psi, Z), float), "return a plain real float"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def expectation(psi, A):
    return float(np.real(np.vdot(psi, A @ psi)))
```
`np.vdot` conjugates the bra. For Hermitian $A$ the result is real in exact arithmetic
($\langle\psi|A|\psi\rangle^* = \langle\psi|A^\dagger|\psi\rangle = \langle\psi|A|\psi\rangle$), but
floating point leaves a tiny imaginary part such as `1e-17j`, so we take the real part explicitly.
:::
:::

:::exercise [medium] Measuring in any Pauli basis
Write `basis_probs(psi, basis)` for `basis` in `"Z"`, `"X"`, `"Y"`, returning the array
`[P(outcome 0), P(outcome 1)]`, where outcome 0 means $|0\rangle$, $|{+}\rangle$ or $|{+i}\rangle$.
Implement it the way hardware does: rotate, then take computational-basis probabilities.

```python starter
import numpy as np

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
S = np.diag([1, 1j])

def basis_probs(psi, basis):
    # your code here
    pass
```
```python tests
import numpy as np
s = 1 / np.sqrt(2)
assert np.allclose(basis_probs(np.array([1, 0]), "Z"), [1, 0])
assert np.allclose(basis_probs(np.array([1, 0]), "X"), [0.5, 0.5])
assert np.allclose(basis_probs(np.array([s, -s]), "X"), [0, 1]), "|-> is outcome 1 in X"
assert np.allclose(basis_probs(np.array([s, 1j * s]), "Y"), [1, 0]), "|+i> is outcome 0 in Y"
assert np.allclose(basis_probs(np.array([s, -1j * s]), "Y"), [0, 1])
psi = np.array([np.sqrt(3) / 2, 0.5])
assert np.allclose(basis_probs(psi, "X"), [(1 + np.sqrt(3) / 2) / 2, (1 - np.sqrt(3) / 2) / 2])
print("All tests passed!")
```

:::hint
For Y, the rotation is $S^\dagger$ first and then $H$, so the matrix is `H @ S.conj().T`.
:::

:::solution
```python
import numpy as np

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
S = np.diag([1, 1j])

def basis_probs(psi, basis):
    U = {"Z": np.eye(2), "X": H, "Y": H @ S.conj().T}[basis]
    return np.abs(U @ psi) ** 2
```
$U$ maps the chosen basis to the computational basis, so $|\langle k|U\psi\rangle|^2 = |\langle b_k|\psi\rangle|^2$.
Since $H$ maps $|{\pm}\rangle \mapsto |0\rangle, |1\rangle$ and $HS^\dagger$ maps $|{\pm i}\rangle \mapsto |0\rangle, |1\rangle$,
outcome 0 corresponds to the $+$ eigenstate in each basis.
:::
:::

:::exercise [medium] A sampler
Write `sample_counts(psi, shots, seed)` that simulates `shots` computational-basis measurements
of fresh copies of `psi` (any number of qubits) and returns a `dict` from bit strings (like
`"01"`) to counts, including only outcomes that occurred. Use `np.random.default_rng(seed)`.

```python starter
import numpy as np

def sample_counts(psi, shots, seed=None):
    # your code here
    pass
```
```python tests
import numpy as np
c = sample_counts(np.array([1, 0]), 500, seed=1)
assert c == {"0": 500}, f"|0> must always give 0, got {c}"
s = 1 / np.sqrt(2)
c = sample_counts(np.array([s, s]), 10000, seed=2)
assert sum(c.values()) == 10000
assert abs(c["0"] - 5000) < 5 * 50, f"|+> should give about 5000 zeros, got {c}"
assert sample_counts(np.array([s, s]), 100, seed=5) == sample_counts(np.array([s, s]), 100, seed=5), "same seed, same counts"
bell = np.array([s, 0, 0, s])
c = sample_counts(bell, 2000, seed=3)
assert set(c) == {"00", "11"}, f"keys must be 2-bit strings of the outcomes that occurred, got {c}"
c = sample_counts(np.array([0, 0, 0, 0, 0, 1j, 0, 0]), 10, seed=0)
assert c == {"101": 10}
print("All tests passed!")
```

:::solution
```python
import numpy as np
from collections import Counter

def sample_counts(psi, shots, seed=None):
    rng = np.random.default_rng(seed)
    psi = np.asarray(psi)
    n = int(round(np.log2(len(psi))))
    p = np.abs(psi) ** 2
    idx = rng.choice(len(psi), size=shots, p=p / p.sum())
    return dict(Counter(format(int(k), f"0{n}b") for k in idx))
```
One vectorised `rng.choice` call with the Born probabilities draws all shots at once, each from the
original state (no collapse between shots). `format(k, "03b")` writes index $k$ as a 3-bit string
with leading zeros, which is exactly the ket label in the ordering of lesson 4. The tolerance
in the test, 5 standard deviations ($5 \times 50$), makes a false failure astronomically unlikely.
:::
:::

:::exercise [medium] Measurement along any axis
Let $|{+}\hat n\rangle$ be the state with Bloch vector $\hat n$. Using the identity
$|{+}\hat n\rangle\langle{+}\hat n| = \tfrac12(I + \hat n\cdot\vec\sigma)$ (proved in lesson 1's last
exercise), show that $P(+\hat n) = \frac{1 + \vec r\cdot\hat n}{2}$ for a state with Bloch vector
$\vec r$, and that the observable $\hat n\cdot\vec\sigma$ has expectation value $\vec r\cdot\hat n$.

:::solution
1. $P(+\hat n) = \langle\psi|\Pi_{+\hat n}|\psi\rangle = \tfrac12\langle\psi|I|\psi\rangle + \tfrac12\sum_j n_j\langle\psi|\sigma_j|\psi\rangle$.
2. $\langle\psi|I|\psi\rangle = 1$ and $\langle\psi|\sigma_j|\psi\rangle = r_j$ (the Bloch components are the Pauli expectation values).
3. So $P(+\hat n) = \frac{1 + \hat n\cdot\vec r}{2}$, and $P(-\hat n) = 1 - P(+\hat n) = \frac{1 - \hat n\cdot\vec r}{2}$.
4. The observable $\hat n\cdot\vec\sigma$ has eigenvalues $\pm1$ with eigenvectors $|{\pm}\hat n\rangle$, so
   $\langle\hat n\cdot\vec\sigma\rangle = P(+\hat n) - P(-\hat n) = \vec r\cdot\hat n$, which also follows directly from linearity:
   $\sum_j n_j\langle\sigma_j\rangle = \hat n\cdot\vec r$.

Geometrically: a measurement along $\hat n$ "projects the Bloch vector onto $\hat n$" and turns
the projected length into a bias. The outcome is certain only when $\vec r = \pm\hat n$.
:::
:::

:::exercise [hard] Tomography from counts
Write `estimate_bloch(psi, shots, seed)` that **simulates** tomography: for each of the X, Y
and Z bases it rotates `psi` appropriately, draws `shots` computational-basis samples, and
estimates the corresponding Bloch component as $(n_0 - n_1)/N$. Return the estimated vector.
The test checks that your estimate is within a few standard errors of the truth for many random
states, so a sign error in any basis will be caught.

```python starter
import numpy as np

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
S = np.diag([1, 1j])

def estimate_bloch(psi, shots, seed=None):
    rng = np.random.default_rng(seed)
    # your code here
    pass
```
```python tests
import numpy as np
def true_bloch(psi):
    a, b = psi
    return np.array([2 * (np.conj(a) * b).real, 2 * (np.conj(a) * b).imag, abs(a)**2 - abs(b)**2])
rng = np.random.default_rng(11)
for trial in range(30):
    v = rng.normal(size=2) + 1j * rng.normal(size=2)
    v /= np.linalg.norm(v)
    est = estimate_bloch(v, 20000, seed=trial)
    err = np.abs(est - true_bloch(v))
    assert np.all(err < 5 / np.sqrt(20000)), f"estimate {est} vs true {true_bloch(v)}"
s = 1 / np.sqrt(2)
assert np.allclose(estimate_bloch(np.array([s, 1j * s]), 1000, seed=0), [0, 1, 0], atol=0.12)
assert np.allclose(estimate_bloch(np.array([0, 1]), 1000, seed=0), [0, 0, -1], atol=0.12)
print("All tests passed!")
```

:::hint
Per basis: `p = np.abs(U @ psi) ** 2`, then `n0 = (rng.random(shots) < p[0]).sum()` or
`rng.binomial(shots, p[0])`. The Y rotation is `H @ S.conj().T`.
:::

:::solution
```python
import numpy as np

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
S = np.diag([1, 1j])

def estimate_bloch(psi, shots, seed=None):
    rng = np.random.default_rng(seed)
    rotations = [H, H @ S.conj().T, np.eye(2)]          # X, Y, Z
    est = []
    for U in rotations:
        p0 = float(np.clip(abs((U @ psi)[0]) ** 2, 0.0, 1.0))
        n0 = rng.binomial(shots, p0)
        est.append((n0 - (shots - n0)) / shots)
    return np.array(est)
```
1. Each basis needs its own batch of copies: a measured copy has collapsed and is useless for the next basis.
2. The number of zeros in $N$ independent shots is binomial, so `rng.binomial` draws it in one step.
3. $(n_0 - n_1)/N$ estimates $P(0) - P(1)$, the expectation of the $\pm1$-valued observable.
4. With $N = 20000$ each component has standard error at most $1/\sqrt{N} \approx 0.007$. A real
   tomography code would also handle estimates with $|\hat r| > 1$ (possible from noise) by scaling
   them back onto the ball, the simplest form of maximum-likelihood correction.
:::
:::

:::exercise [hard] Best single-shot guess
You are given one qubit, equally likely to be $|0\rangle$ or $|{+}\rangle$. You may measure along any
axis $\hat n$ and then guess. Show that guessing "$|0\rangle$" on outcome $+\hat n$ succeeds with
probability $\frac12 + \frac14(\vec r - \vec s)\cdot\hat n$, where $\vec r = \hat z$ and $\vec s = \hat x$
are the two Bloch vectors. Find the best axis and the best success probability. Is it 1?

:::hint
$P(\text{correct}) = \tfrac12 P(+\hat n \mid 0) + \tfrac12 P(-\hat n \mid +)$. Use the axis formula for each.
:::

:::solution
1. $P(\text{correct}) = \tfrac12\cdot\frac{1 + \vec r\cdot\hat n}{2} + \tfrac12\cdot\frac{1 - \vec s\cdot\hat n}{2} = \frac12 + \frac14(\vec r - \vec s)\cdot\hat n$.
2. Over unit vectors $\hat n$, the dot product is largest when $\hat n$ is parallel to $\vec r - \vec s = (-1, 0, 1)$,
   giving $|\vec r - \vec s| = \sqrt2$. So the best axis is $\hat n = (-1, 0, 1)/\sqrt2$, halfway between
   "towards $|0\rangle$" and "away from $|{+}\rangle$".
3. Best success probability: $\frac12 + \frac{\sqrt2}{4} \approx 0.854$.
4. It is less than 1, as the theorem in this lesson demands for non-orthogonal states
   ($|\langle 0|{+}\rangle|^2 = \frac12$). Measuring in the Z basis would give only $\frac34$
   (always right on $|0\rangle$, right half the time on $|{+}\rangle$).

In general the optimum is $\frac12\big(1 + \sqrt{1 - |\langle\phi|\psi\rangle|^2}\big)$, the
**Helstrom bound**; here $\frac12(1 + \frac{1}{\sqrt2})$, the same number. Even allowing the most
general measurements cannot beat it. This limit is the basis of quantum key distribution: an
eavesdropper who does not know the basis cannot read the qubits without disturbing them.
:::
:::

:::summary
- **Born rule**: outcome $k$ with probability $|\langle b_k|\psi\rangle|^2$; the state then **collapses** to $|b_k\rangle$. Measurement is irreversible and yields one bit per qubit.
- Measure in another basis by **rotating first**: $H$ for X, $S^\dagger$ then $H$ for Y.
- Along a Bloch axis $\hat n$: $P(\pm\hat n) = (1 \pm \vec r\cdot\hat n)/2$. The Bloch vector is $(\langle X\rangle, \langle Y\rangle, \langle Z\rangle)$, with bit 0 meaning eigenvalue $+1$.
- An observable is a Hermitian matrix; $\langle A\rangle = \langle\psi|A|\psi\rangle$.
- Hardware gives **counts**. Estimates of probabilities have standard error $\sqrt{p(1-p)/N}$: precision improves only like $1/\sqrt N$.
- Non-orthogonal states cannot be distinguished with certainty; an unknown state is learned only from many copies (**tomography**), which is exponentially expensive in the number of qubits.
- Algorithms must therefore end in a state whose likely measurement outcome *is* the answer.
:::
