---
title: "Qubits and superposition"
minutes: 75
objectives:
  - "Describe a qubit as a unit vector in $\\mathbb{C}^2$ and write it in Dirac notation"
  - "Compute inner products, norms and outcome probabilities of single-qubit states"
  - "Explain why global phase is unobservable and relative phase is not"
  - "Place any single-qubit state on the Bloch sphere and back"
  - "Store and inspect qubit states in NumPy, the first piece of your own simulator"
---

A classical bit is 0 or 1. A qubit, when you look at it, also answers 0 or 1. Yet to
store the full state of just 50 qubits on an ordinary computer you need $2^{50}$
complex numbers: at 16 bytes each, that is about 18 petabytes, more memory than most
supercomputers have. Where does all that information live, and why can't you simply read
it out? This module answers both questions. This first lesson does the groundwork: it says
exactly what a qubit *is* (a unit vector of two complex numbers), what the numbers mean,
and which of them are physically real.

## From bits to probability vectors to qubits

Start with something familiar. A **classical bit** has one of two values, 0 or 1. If you
are *uncertain* about a bit (say it records a coin toss you haven't looked at yet) you
describe it by a **probability vector**

$$
\vec p = \begin{pmatrix} p_0 \\ p_1 \end{pmatrix}, \qquad p_0, p_1 \ge 0,\quad p_0 + p_1 = 1 .
$$

A fair coin is $(\tfrac12, \tfrac12)$; a coin that certainly shows 0 is $(1, 0)$. Any random
process that maps one such vector to another is a matrix with non-negative entries whose
columns sum to 1 (a **stochastic matrix**). Keep this picture in mind, because the quantum
version changes exactly two things.

:::definition Qubit
A **qubit** is a quantum system whose state is a vector

$$
|\psi\rangle = \alpha\,|0\rangle + \beta\,|1\rangle = \begin{pmatrix} \alpha \\ \beta \end{pmatrix},
\qquad \alpha, \beta \in \mathbb{C}, \qquad |\alpha|^2 + |\beta|^2 = 1 .
$$

The numbers $\alpha$ and $\beta$ are **amplitudes**. The two vectors
$|0\rangle = (1,0)^T$ and $|1\rangle = (0,1)^T$ form the **computational basis**.
When you measure the qubit in that basis you get 0 with probability $|\alpha|^2$ and 1
with probability $|\beta|^2$.
:::

The two changes from the probabilistic bit are:

1. **Entries are complex numbers, and may be negative or imaginary.** Probabilities are
   never negative, so they can only pile up. Amplitudes can cancel. That cancellation,
   called **interference**, is the engine of every quantum algorithm.
2. **The length is measured with squares.** A probability vector has $p_0 + p_1 = 1$ (its
   1-norm is 1). A qubit has $|\alpha|^2 + |\beta|^2 = 1$ (its 2-norm, its ordinary
   Euclidean length, is 1). Geometry with lengths and angles, rotations and reflections, is
   therefore the natural language of quantum computing.

| | probabilistic bit | qubit |
|---|---|---|
| state | $(p_0, p_1)$, real, $\ge 0$ | $(\alpha, \beta)$, complex |
| constraint | $p_0 + p_1 = 1$ | $\lvert\alpha\rvert^2 + \lvert\beta\rvert^2 = 1$ |
| allowed operations | stochastic matrices | unitary matrices (lesson 2) |
| reading it | see 0 or 1 | see 0 or 1, with probability $\lvert\text{amplitude}\rvert^2$ |
| can contributions cancel? | no | yes (interference) |

A state with both $\alpha \ne 0$ and $\beta \ne 0$ is called a **superposition** of
$|0\rangle$ and $|1\rangle$. "Superposition" is just the physicist's word for "linear
combination". It does **not** mean the qubit is secretly 0 or 1 and you don't know which:
that would be a probabilistic bit, and you will see in a moment that superpositions behave
differently.

:::note How much physics do you need?
Very little. A qubit can be the spin of an electron, the polarisation of a photon, two
energy levels of an ion, or the current direction in a tiny superconducting circuit. The
mathematics in this module is the same for all of them, and it is all you need to design
and simulate quantum algorithms. Where a physical fact matters, the lesson says so.
:::

## Dirac notation: kets, bras and inner products

Quantum computing uses **Dirac notation** (also called bra-ket notation), invented by the
physicist Paul Dirac. It is only a compact way of writing vectors and their duals.

* A **ket** $|\psi\rangle$ is a column vector in $\mathbb{C}^2$ (later $\mathbb{C}^{2^n}$).
  The label inside is just a name: $|0\rangle$, $|\psi\rangle$, $|{+}\rangle$.
* A **bra** $\langle\psi|$ is the **conjugate transpose** of the ket, a row vector:
  if $|\psi\rangle = (\alpha, \beta)^T$ then $\langle\psi| = (\alpha^*, \beta^*)$.
  The star means complex conjugate.
* The **inner product** of $|\phi\rangle = (\gamma, \delta)^T$ and $|\psi\rangle$ is
  "bra times ket", a single complex number:

$$
\langle\phi|\psi\rangle = \gamma^*\alpha + \delta^*\beta .
$$

The inner product has three properties you will use constantly:
$\langle\phi|\psi\rangle = \langle\psi|\phi\rangle^*$ (swapping conjugates it);
$\langle\psi|\psi\rangle = |\alpha|^2 + |\beta|^2 \ge 0$ is the squared **norm**
$\lVert\psi\rVert^2$; and two states are **orthogonal** when $\langle\phi|\psi\rangle = 0$.
The computational basis is **orthonormal**: $\langle 0|0\rangle = \langle 1|1\rangle = 1$,
$\langle 0|1\rangle = 0$.

Swapping the order, "ket times bra", gives a matrix, the **outer product**
$|\psi\rangle\langle\phi|$. For example $|0\rangle\langle 0| = \begin{pmatrix}1&0\\0&0\end{pmatrix}$.
You will meet outer products as projectors in lesson 3.

Two superpositions appear so often that they have their own names:

$$
|{+}\rangle = \frac{|0\rangle + |1\rangle}{\sqrt2}, \qquad
|{-}\rangle = \frac{|0\rangle - |1\rangle}{\sqrt2}.
$$

They are orthogonal: $\langle {+}|{-}\rangle = \tfrac12(1\cdot 1 + 1\cdot(-1)) = 0$.
So $\{|{+}\rangle, |{-}\rangle\}$ is another orthonormal basis of $\mathbb{C}^2$, the
**Hadamard basis** or **X basis**.

In NumPy a ket is a 1-D complex array. The inner product $\langle\phi|\psi\rangle$ is
`np.vdot(phi, psi)`, which **conjugates its first argument**, exactly like the bra.

```python run
import numpy as np

ket0 = np.array([1, 0], dtype=complex)
ket1 = np.array([0, 1], dtype=complex)
plus = (ket0 + ket1) / np.sqrt(2)
minus = (ket0 - ket1) / np.sqrt(2)

print("<+|->  =", np.vdot(plus, minus))          # orthogonal: 0
print("<+|+>  =", np.vdot(plus, plus).real)      # normalised: 1
print("|0><0| =\n", np.outer(ket0, ket0.conj()).real)

psi = np.array([1, 1j]) / np.sqrt(2)
print("vdot <psi|psi> =", np.vdot(psi, psi))     # correct: 1
print("dot (no conj)  =", np.dot(psi, psi))      # wrong: 0 !
```

The last line is the classic bug: `np.dot` does not conjugate, so for a complex vector it
does not give the squared length.

## Superposition and interference

When you measure $|{+}\rangle$ in the computational basis you get 0 or 1 with probability
$|1/\sqrt2|^2 = \tfrac12$ each. So does $|{-}\rangle$. In that one experiment, both look
exactly like a fair coin. Are they then just fair coins?

No, and a one-line calculation shows why. Add the two states and renormalise:

$$
\frac{1}{\sqrt2}\big(|{+}\rangle + |{-}\rangle\big)
= \frac{1}{2}\big(|0\rangle + |1\rangle + |0\rangle - |1\rangle\big) = |0\rangle .
$$

The $|1\rangle$ amplitudes, $+\tfrac12$ and $-\tfrac12$, **cancel**. Mixing two fair
coins never produces a coin that certainly shows heads: probabilities, being non-negative,
can only add up. This cancellation of amplitudes is **destructive interference**, and the
growth of the $|0\rangle$ amplitude from $\tfrac12 + \tfrac12$ is **constructive
interference**. In lesson 2 you will see a gate, the Hadamard gate, that performs exactly
this recombination, so the "fair coin" $|{+}\rangle$ turns back into a certain $|0\rangle$,
which no classical coin flip can do.

:::important The one sentence to remember
A quantum algorithm arranges for the amplitudes of wrong answers to cancel and the
amplitudes of right answers to reinforce, so that a final measurement gives a right answer
with high probability.
:::

## Global phase and relative phase

Multiply a state by a complex number of modulus 1, $e^{i\gamma}$:
$|\psi'\rangle = e^{i\gamma}|\psi\rangle$. The amplitudes change, but every probability
$|e^{i\gamma}\alpha|^2 = |\alpha|^2$ stays the same. More strongly, for **any** state
$|\phi\rangle$ you might compare against,

$$
|\langle\phi|\psi'\rangle|^2 = |e^{i\gamma}|^2\, |\langle\phi|\psi\rangle|^2 = |\langle\phi|\psi\rangle|^2 .
$$

You will see in lesson 3 that every measurement probability has the form
$|\langle\phi|\psi\rangle|^2$, so no experiment can ever tell $|\psi\rangle$ from
$e^{i\gamma}|\psi\rangle$.

:::definition Global and relative phase
A factor $e^{i\gamma}$ multiplying the **whole** state is a **global phase**. It has no
physical effect: $|\psi\rangle$ and $e^{i\gamma}|\psi\rangle$ are the same physical
state. A phase that multiplies **one amplitude relative to another**, as $\varphi$ in
$\alpha|0\rangle + e^{i\varphi}\beta|1\rangle$, is a **relative phase**, and it *is*
physical.
:::

The states $|{+}\rangle$ and $|{-}\rangle$ differ only by the relative phase $e^{i\pi} = -1$
on $|1\rangle$. They are orthogonal, so (lesson 3) a measurement in the X basis tells them
apart with certainty. Relative phase is invisible to a computational-basis measurement but
visible to others; it is where quantum algorithms hide their information before
interference brings it out.

:::warning Global phase is global
"Phases don't matter" is only true when the *same* phase multiplies *every* amplitude.
$|0\rangle + |1\rangle$ and $|0\rangle - |1\rangle$ are different states, even though $-1$
is "just a phase". And when a qubit is later part of a larger system, a phase that was
global for the small system can become relative for the large one (you will see this as
phase kickback in lesson 6).
:::

## The Bloch sphere

How many real numbers does a qubit really need? Two complex amplitudes are four real
numbers. Normalisation removes one, and the unobservable global phase removes another,
leaving **two**. Two real parameters describe a surface, and that surface is a sphere.

Write $\alpha = r_0 e^{i\varphi_0}$ and $\beta = r_1 e^{i\varphi_1}$ with $r_0, r_1 \ge 0$.
Multiply by the global phase $e^{-i\varphi_0}$ (allowed: it changes nothing physical) so that
the first amplitude is real and non-negative:

$$
|\psi\rangle \simeq r_0|0\rangle + r_1 e^{i(\varphi_1 - \varphi_0)}|1\rangle .
$$

Since $r_0^2 + r_1^2 = 1$ with both non-negative, there is a unique angle
$\theta \in [0, \pi]$ with $r_0 = \cos(\theta/2)$ and $r_1 = \sin(\theta/2)$. Call the
relative phase $\varphi = \varphi_1 - \varphi_0$. Then

$$
\boxed{\;|\psi\rangle = \cos\frac{\theta}{2}\,|0\rangle + e^{i\varphi}\sin\frac{\theta}{2}\,|1\rangle\;}
\qquad \theta \in [0,\pi],\ \varphi \in [0, 2\pi).
$$

Read $\theta$ and $\varphi$ as the polar and azimuthal angles of a point on the unit
sphere, the **Bloch sphere**. Its Cartesian coordinates, the **Bloch vector**, are

$$
\vec r = (x, y, z) = (\sin\theta\cos\varphi,\ \sin\theta\sin\varphi,\ \cos\theta).
$$

There is an even handier formula straight from the amplitudes (you can check it by
substituting the boxed form), and it does not care about the global phase:

$$
x = 2\,\mathrm{Re}(\alpha^*\beta), \qquad y = 2\,\mathrm{Im}(\alpha^*\beta), \qquad z = |\alpha|^2 - |\beta|^2 .
$$

```text
                    +z   |0>
                     |
                     |   * psi  (polar angle theta measured from +z,
                     |  /        azimuth phi measured from +x towards +y)
                     | /
   -x  |->  ---------O---------  +x  |+>
                    /|
                   / |
           -y  |-i>  |      (+y, the state |+i>, points out of the page)
                     |
                    -z   |1>
```

The six "cardinal" states, which you will use all the time:

| state | amplitudes | $\theta$ | $\varphi$ | Bloch vector |
|---|---|---|---|---|
| $\ket{0}$ | $(1, 0)$ | $0$ | any | $(0,0,1)$ |
| $\ket{1}$ | $(0, 1)$ | $\pi$ | any | $(0,0,-1)$ |
| $\ket{+}$ | $(1, 1)/\sqrt2$ | $\pi/2$ | $0$ | $(1,0,0)$ |
| $\ket{-}$ | $(1, -1)/\sqrt2$ | $\pi/2$ | $\pi$ | $(-1,0,0)$ |
| $\ket{+i}$ | $(1, i)/\sqrt2$ | $\pi/2$ | $\pi/2$ | $(0,1,0)$ |
| $\ket{-i}$ | $(1, -i)/\sqrt2$ | $\pi/2$ | $3\pi/2$ | $(0,-1,0)$ |

Notice the **half angle** $\theta/2$. Orthogonal states such as $|0\rangle$ and $|1\rangle$
are 90° apart as vectors in $\mathbb{C}^2$ but sit at **opposite poles** of the Bloch
sphere, 180° apart. In general, for two states with Bloch vectors $\vec r$ and $\vec s$,

$$
|\langle\phi|\psi\rangle|^2 = \frac{1 + \vec r\cdot\vec s}{2},
$$

so orthogonal states are exactly the antipodal pairs. (You will prove this in an exercise.)
The poles are the computational basis, the equator holds the equal-weight superpositions,
and moving around the equator changes only the relative phase.

:::aside Going deeper: why a sphere?
The set of physical states of a qubit is the set of unit vectors in $\mathbb{C}^2$ modulo
global phase, which mathematicians call the complex projective line $\mathbb{CP}^1$. The
map $|\psi\rangle \mapsto \vec r$ above is a bijection from $\mathbb{CP}^1$ to the unit
sphere $S^2$ (it is the inverse of a stereographic projection, and is closely related to the
Hopf fibration $S^3 \to S^2$). Physicists know $\vec r$ as $\langle\vec\sigma\rangle$, the
expectation value of the Pauli matrices, which is how you will meet it again in lesson 3.
Mixed (noisy) states fill the *inside* of the ball; that is the topic of density matrices in
the next module.
:::

## Your simulator, step 1: states in NumPy

Across this module you will build a small **state-vector simulator** in NumPy, a piece
per lesson. Step 1 is storing and inspecting single-qubit states.

```python run
import numpy as np

def ket(*amps):
    """Build a normalised state from (unnormalised) amplitudes."""
    v = np.array(amps, dtype=complex)
    return v / np.linalg.norm(v)

def probabilities(psi):
    return np.abs(psi) ** 2

def bloch_vector(psi):
    a, b = psi
    return np.array([2 * (np.conj(a) * b).real,
                     2 * (np.conj(a) * b).imag,
                     abs(a) ** 2 - abs(b) ** 2])

for name, psi in [("|0>", ket(1, 0)), ("|1>", ket(0, 1)),
                  ("|+>", ket(1, 1)), ("|->", ket(1, -1)),
                  ("|+i>", ket(1, 1j)), ("|-i>", ket(1, -1j))]:
    print(f"{name:5} probs={probabilities(psi).round(3)}  bloch={bloch_vector(psi).round(3)}")

# global phase changes the amplitudes but not the Bloch vector
psi = ket(0.6, 0.8j)
print("\npsi           :", psi.round(3), bloch_vector(psi).round(3))
print("exp(i*1.234)*psi:", (np.exp(1.234j) * psi).round(3), bloch_vector(np.exp(1.234j) * psi).round(3))
```

The second part shows the point of the Bloch formula: the amplitudes of
$e^{1.234i}|\psi\rangle$ look completely different, yet the Bloch vector is identical,
because it is the same physical state.

How much memory does this way of storing states need? One qubit takes 2 complex numbers.
You will see in lesson 4 that $n$ qubits take $2^n$ of them, each 16 bytes as
`complex128`:

```python run
for n in [1, 10, 20, 30, 40, 50]:
    nbytes = 16 * 2 ** n
    print(f"{n:2d} qubits: {2**n:>20,d} amplitudes = {nbytes / 2**30:>16,.3f} GiB")
```

Thirty qubits already need 16 GiB; every extra qubit doubles it. This exponential cost is
the reason nobody can simulate a 100-qubit quantum computer by brute force, and one reason
to think quantum computers might do things classical ones can't.

:::example Normalising a state and finding it on the Bloch sphere
**Problem.** A qubit is prepared in a state proportional to $(1+i)|0\rangle + 2|1\rangle$.
Normalise it, give the measurement probabilities, and find its Bloch vector and angles.

**Plan.** Divide by the norm; probabilities are squared moduli; use the amplitude formula
for $\vec r$; then read off $\theta$ from $z$ and $\varphi$ from $x, y$.

**Solution.**

1. Squared norm: $|1+i|^2 + |2|^2 = 2 + 4 = 6$. So
   $|\psi\rangle = \frac{1+i}{\sqrt6}|0\rangle + \frac{2}{\sqrt6}|1\rangle$.
2. Probabilities: $P(0) = 2/6 = 1/3$, $P(1) = 4/6 = 2/3$.
3. $\alpha^*\beta = \frac{(1-i)}{\sqrt6}\cdot\frac{2}{\sqrt6} = \frac{2-2i}{6}$, so
   $x = 2\cdot\frac{2}{6} = \frac23$ and $y = 2\cdot\frac{-2}{6} = -\frac23$.
4. $z = \frac13 - \frac23 = -\frac13$.
5. $\cos\theta = z = -\tfrac13$, so $\theta = \arccos(-\tfrac13) \approx 1.9106$ rad
   ($109.47°$), just below the equator. $\varphi = \operatorname{atan2}(y, x) = -\pi/4$
   (equivalently $7\pi/4$).

**Check.** $|\vec r|^2 = \frac49 + \frac49 + \frac19 = 1$, as it must be for a pure state.
The relative phase is $\arg\beta - \arg\alpha = 0 - \pi/4 = -\pi/4$, matching $\varphi$.

```python run
import numpy as np
psi = np.array([1 + 1j, 2]) / np.sqrt(6)
a, b = psi
r = np.array([2 * (np.conj(a) * b).real, 2 * (np.conj(a) * b).imag, abs(a)**2 - abs(b)**2])
print("probs:", np.abs(psi)**2)
print("Bloch vector:", r, " length:", np.linalg.norm(r))
print("theta =", np.arccos(r[2]), " phi =", np.arctan2(r[1], r[0]), " (-pi/4 =", -np.pi/4, ")")
```
:::

:::example Same state or different state?
**Problem.** Decide whether each pair describes the same physical state:
(1) $\frac{1}{\sqrt2}(|0\rangle + i|1\rangle)$ and $\frac{1}{\sqrt2}(i|0\rangle - |1\rangle)$;
(2) $|{+}\rangle$ and $|{-}\rangle$.

**Plan.** Two normalised states are the same physical state exactly when one is a global
phase times the other, which happens exactly when $|\langle\phi|\psi\rangle| = 1$ (equality
in the Cauchy-Schwarz inequality).

**Solution.**

1. Pair 1: factor $i$ out of the second state:
   $\frac{1}{\sqrt2}(i|0\rangle - |1\rangle) = \frac{i}{\sqrt2}(|0\rangle + i|1\rangle)$,
   because $i \cdot i = -1$. So the second state is $e^{i\pi/2}$ times the first: **same
   state** (both are $|{+i}\rangle$).
2. Pair 2: $|\langle{+}|{-}\rangle| = 0 \ne 1$. **Different states**, in fact orthogonal
   ones, even though they give identical probabilities in the computational basis.

**Check.** Bloch vectors: pair 1 both give $(0,1,0)$; pair 2 gives $(1,0,0)$ and
$(-1,0,0)$, antipodal points, as orthogonal states must be.
:::

:::warning Common mistakes
1. **Forgetting to conjugate.** $\langle\phi|\psi\rangle = \sum_k \phi_k^*\psi_k$. In NumPy
   use `np.vdot(phi, psi)` (or `phi.conj() @ psi`), never `np.dot(phi, psi)`.
2. **Normalising with the wrong norm.** Divide by $\sqrt{|\alpha|^2 + |\beta|^2}$
   (`np.linalg.norm`), not by $|\alpha| + |\beta|$.
3. **Treating a superposition as an unknown classical bit.** $|{+}\rangle$ and a fair coin
   agree in one experiment only; interference distinguishes them.
4. **Calling every phase irrelevant.** Only a global phase is. Relative phases are physical.
5. **Doubling the Bloch angle the wrong way.** The amplitude uses $\theta/2$; the point on the
   sphere uses $\theta$. Orthogonal states are antipodal, not perpendicular, on the sphere.
6. **Comparing states with `==` or `np.allclose(a, b)`.** Two arrays can differ by a global
   phase and still be the same state. Compare $|\langle a|b\rangle|$ with 1 instead.
:::

:::quiz Quick check
- q: 'Which vector is a valid (normalised) qubit state?'
  options:
    - '$\frac12|0\rangle + \frac12|1\rangle$'
    - '$\frac{3}{5}|0\rangle - \frac{4i}{5}|1\rangle$'
    - '$|0\rangle + |1\rangle$'
    - '$\frac{1}{\sqrt3}|0\rangle + \frac{1}{\sqrt3}|1\rangle$'
  answer: B
  solution: |
    1. A state needs $|\alpha|^2 + |\beta|^2 = 1$.
    2. A: $\frac14 + \frac14 = \frac12$. Not normalised.
    3. B: $\frac{9}{25} + \left|\frac{-4i}{5}\right|^2 = \frac{9}{25} + \frac{16}{25} = 1$. Valid. The factor $-i$ is a phase and does not change the modulus.
    4. C: $1 + 1 = 2$. Not normalised.
    5. D: $\frac13 + \frac13 = \frac23$. Not normalised.
    6. So the answer is **B**.
- q: 'Which pairs describe the same physical state? Select all that apply.'
  type: multi
  options:
    - '$|0\rangle$ and $-|0\rangle$'
    - '$|{+}\rangle$ and $|{-}\rangle$'
    - '$\frac{1}{\sqrt2}(|0\rangle + |1\rangle)$ and $\frac{i}{\sqrt2}(|0\rangle + |1\rangle)$'
    - '$\frac{1}{\sqrt2}(|0\rangle + i|1\rangle)$ and $\frac{1}{\sqrt2}(|0\rangle - i|1\rangle)$'
  answer: [A, C]
  solution: |
    1. A: $-|0\rangle = e^{i\pi}|0\rangle$, a global phase. Same state.
    2. B: the minus sign multiplies only the $|1\rangle$ amplitude: a relative phase. The states are orthogonal, so different.
    3. C: the factor $i$ multiplies both amplitudes: a global phase. Same state.
    4. D: these are $|{+i}\rangle$ and $|{-i}\rangle$, at $(0,1,0)$ and $(0,-1,0)$ on the Bloch sphere, so different. The sign change is on one amplitude only.
    5. Correct set: **A and C**.
- q: 'Where on the Bloch sphere is $\frac{1}{\sqrt2}(|0\rangle - |1\rangle)$?'
  options: ['North pole $(0,0,1)$', 'On the equator at $(-1,0,0)$', 'On the equator at $(0,-1,0)$', 'South pole $(0,0,-1)$']
  answer: B
  solution: |
    1. $\alpha = \frac{1}{\sqrt2}$, $\beta = -\frac{1}{\sqrt2}$, so $\alpha^*\beta = -\frac12$.
    2. $x = 2\,\mathrm{Re}(-\tfrac12) = -1$, $y = 0$, $z = \frac12 - \frac12 = 0$.
    3. The point is $(-1, 0, 0)$: the state $|{-}\rangle$. **B**. The poles are the basis states, and $(0,-1,0)$ is $|{-i}\rangle$, which needs an imaginary relative phase.
- q: 'Two states have Bloch vectors $\vec r = (0,0,1)$ and $\vec s = (1,0,0)$. What is $|\langle\phi|\psi\rangle|^2$?'
  options: ['$0$', '$\frac12$', '$\frac{1}{\sqrt2}$', '$1$']
  answer: B
  solution: |
    1. Use $|\langle\phi|\psi\rangle|^2 = (1 + \vec r\cdot\vec s)/2$.
    2. $\vec r \cdot \vec s = 0$, so the overlap is $\frac12$. These are $|0\rangle$ and $|{+}\rangle$, and indeed $|\langle 0|{+}\rangle|^2 = (1/\sqrt2)^2 = \frac12$. **B**.
    3. $0$ would need antipodal vectors; $1/\sqrt2$ is the modulus of the inner product, not its square; $1$ would need identical vectors.
:::

## Exercises

:::exercise [easy] Which are states?
For each vector, decide whether it is a valid qubit state; if not, normalise it.
1. $\frac12|0\rangle + \frac{\sqrt3}{2}|1\rangle$
2. $|0\rangle - i|1\rangle$
3. $\frac{1+i}{2}|0\rangle + \frac{1-i}{2}|1\rangle$
4. $3|0\rangle + 4e^{i\pi/7}|1\rangle$

:::solution
1. $\frac14 + \frac34 = 1$. **Valid.**
2. $1 + |-i|^2 = 2$. Not valid; normalised: $\frac{1}{\sqrt2}(|0\rangle - i|1\rangle) = |{-i}\rangle$.
3. $|1+i|^2/4 + |1-i|^2/4 = \frac24 + \frac24 = 1$. **Valid.** (It is $\frac{1+i}{2}\big(|0\rangle - i|1\rangle\big)$, that is $|{-i}\rangle$ up to the global phase $e^{i\pi/4}$, because $\frac{1-i}{1+i} = -i$.)
4. $9 + 16 = 25$. Not valid; normalised: $\frac35|0\rangle + \frac45 e^{i\pi/7}|1\rangle$.

The test is always the sum of **squared moduli**. Phases such as $e^{i\pi/7}$ or $-i$ never
affect it.
:::
:::

:::exercise [easy] Normalise
Write `normalise(v)` that takes a list or array of complex amplitudes and returns a NumPy
array of the same direction with norm 1. If the vector is (numerically) zero, raise
`ValueError`, because the zero vector is not a state.

```python starter
import numpy as np

def normalise(v):
    # your code here
    pass
```
```python tests
import numpy as np
out = normalise([3, 4j])
assert np.allclose(out, [0.6, 0.8j]), f"normalise([3, 4j]) gave {out}"
assert np.isclose(np.linalg.norm(normalise([1 + 1j, 2, -1j])), 1.0), "result must have norm 1"
assert np.allclose(normalise([0, 5]), [0, 1])
try:
    normalise([0, 0])
    assert False, "normalise([0, 0]) should raise ValueError"
except ValueError:
    pass
print("All tests passed!")
```

:::hint
`np.linalg.norm` computes $\sqrt{\sum|v_k|^2}$ for complex arrays. Compare it to a small
tolerance such as `1e-12`.
:::

:::solution
```python
import numpy as np

def normalise(v):
    v = np.asarray(v, dtype=complex)
    n = np.linalg.norm(v)
    if n < 1e-12:
        raise ValueError("cannot normalise the zero vector")
    return v / n
```
Converting with `dtype=complex` first means integer inputs like `[3, 4j]` work. The norm is
the 2-norm, because quantum probabilities are squared moduli. We test against a tolerance
rather than `== 0` because floating-point arithmetic rarely produces exact zeros.
:::
:::

:::exercise [medium] Bloch vector
Write `bloch_vector(psi)` returning the Bloch vector $(x, y, z)$ of a normalised
single-qubit state as a NumPy array of three real numbers. It must give the same answer for
$|\psi\rangle$ and $e^{i\gamma}|\psi\rangle$.

```python starter
import numpy as np

def bloch_vector(psi):
    # your code here
    pass
```
```python tests
import numpy as np
s = 1 / np.sqrt(2)
assert np.allclose(bloch_vector(np.array([1, 0])), [0, 0, 1])
assert np.allclose(bloch_vector(np.array([s, s])), [1, 0, 0])
assert np.allclose(bloch_vector(np.array([s, 1j * s])), [0, 1, 0])
assert np.allclose(bloch_vector(np.array([s, -1j * s])), [0, -1, 0])
psi = np.array([1 + 1j, 2]) / np.sqrt(6)
assert np.allclose(bloch_vector(psi), [2/3, -2/3, -1/3])
assert np.allclose(bloch_vector(np.exp(0.7j) * psi), bloch_vector(psi)), "must ignore global phase"
r = bloch_vector(np.array([0.6, 0.8 * np.exp(2j)]))
assert np.isclose(np.linalg.norm(r), 1.0), "pure states lie on the unit sphere"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def bloch_vector(psi):
    a, b = psi[0], psi[1]
    c = np.conj(a) * b
    return np.array([2 * c.real, 2 * c.imag, abs(a) ** 2 - abs(b) ** 2])
```
Why it ignores global phase: under $\alpha \to e^{i\gamma}\alpha$, $\beta \to e^{i\gamma}\beta$
the product $\alpha^*\beta$ picks up $e^{-i\gamma}e^{i\gamma} = 1$, and the moduli do not
change. Why the length is 1: $x^2 + y^2 = 4|\alpha|^2|\beta|^2$ and
$z^2 = (|\alpha|^2 - |\beta|^2)^2$, which sum to $(|\alpha|^2 + |\beta|^2)^2 = 1$.
:::
:::

:::exercise [medium] Relative phase is observable
Let $|\psi_\varphi\rangle = \frac{1}{\sqrt2}(|0\rangle + e^{i\varphi}|1\rangle)$.
1. Show that the computational-basis probabilities do not depend on $\varphi$.
2. Compute $|\langle{+}|\psi_\varphi\rangle|^2$ and show that it does depend on $\varphi$.
   For which $\varphi$ is it 0, and for which 1?

:::solution
1. $P(0) = |1/\sqrt2|^2 = \frac12$ and $P(1) = |e^{i\varphi}/\sqrt2|^2 = \frac12$ for every $\varphi$, because $|e^{i\varphi}| = 1$.
2. $\langle{+}|\psi_\varphi\rangle = \frac{1}{\sqrt2}\cdot\frac{1}{\sqrt2}(1\cdot 1 + 1\cdot e^{i\varphi}) = \frac{1 + e^{i\varphi}}{2}$. Its squared modulus is $\displaystyle\frac{(1+e^{i\varphi})(1+e^{-i\varphi})}{4} = \frac{2 + 2\cos\varphi}{4} = \frac{1 + \cos\varphi}{2} = \cos^2\frac{\varphi}{2}$.
   It is 1 at $\varphi = 0$ (the state is $|{+}\rangle$) and 0 at $\varphi = \pi$ (the state is $|{-}\rangle$, orthogonal to $|{+}\rangle$).

So a measurement that compares against $|{+}\rangle$ (an X-basis measurement, lesson 3)
reveals the relative phase that the computational basis cannot see. On the Bloch sphere,
$\varphi$ is the azimuth, and $(1+\cos\varphi)/2 = (1 + \vec r\cdot\hat x)/2$, in agreement
with the overlap formula.
:::
:::

:::exercise [medium] Same state up to global phase
Write `same_state(a, b)` that returns `True` when the normalised states `a` and `b`
(arrays of any length) differ only by a global phase, and `False` otherwise.

```python starter
import numpy as np

def same_state(a, b, tol=1e-9):
    # your code here
    pass
```
```python tests
import numpy as np
s = 1 / np.sqrt(2)
assert same_state(np.array([s, 1j * s]), np.array([1j * s, -s])), "these differ by a factor i"
assert not same_state(np.array([s, s]), np.array([s, -s])), "|+> and |-> are different"
assert same_state(np.array([1, 0]), np.array([-1, 0]))
psi = np.array([0.6, 0.8j])
assert same_state(psi, np.exp(2.5j) * psi)
assert not same_state(np.array([1, 0]), np.array([s, s]))
four = np.array([0.5, 0.5, 0.5, 0.5])
assert same_state(four, -1j * four)
print("All tests passed!")
```

:::hint
For unit vectors, Cauchy-Schwarz says $|\langle a|b\rangle| \le 1$, with equality exactly
when $b = e^{i\gamma}a$.
:::

:::solution
```python
import numpy as np

def same_state(a, b, tol=1e-9):
    return abs(abs(np.vdot(a, b)) - 1.0) < tol
```
If $b = e^{i\gamma}a$ then $\langle a|b\rangle = e^{i\gamma}\langle a|a\rangle = e^{i\gamma}$,
of modulus 1. Conversely, equality in the Cauchy-Schwarz inequality forces $b$ to be
parallel to $a$, and since both have length 1 the proportionality constant has modulus 1. We
take the modulus of `np.vdot` so the unknown phase drops out, which is why this works where
`np.allclose(a, b)` fails.
:::
:::

:::exercise [hard] Overlaps on the Bloch sphere
Prove that for normalised single-qubit states $|\psi\rangle, |\phi\rangle$ with Bloch
vectors $\vec r, \vec s$,

$$|\langle\phi|\psi\rangle|^2 = \frac{1 + \vec r\cdot\vec s}{2}.$$

Deduce that two states are orthogonal if and only if they are antipodal on the sphere.

:::hint
Use the rotational freedom: first show the formula when $|\phi\rangle = |0\rangle$. Or work
directly with $\theta, \varphi$ and the cosine rule of spherical geometry. A slick route uses
$|\psi\rangle\langle\psi| = \tfrac12(I + xX + yY + zZ)$, which you can verify entry by entry.
:::

:::solution
**Step 1: the projector identity.** With $X = \begin{pmatrix}0&1\\1&0\end{pmatrix}$,
$Y = \begin{pmatrix}0&-i\\i&0\end{pmatrix}$, $Z = \begin{pmatrix}1&0\\0&-1\end{pmatrix}$,

$$\tfrac12(I + xX + yY + zZ) = \tfrac12\begin{pmatrix}1+z & x - iy\\ x + iy & 1 - z\end{pmatrix}.$$

Substitute $1 + z = 2|\alpha|^2$, $1 - z = 2|\beta|^2$ and $x + iy = 2\alpha^*\beta$,
$x - iy = 2\alpha\beta^*$. The matrix becomes
$\begin{pmatrix}|\alpha|^2 & \alpha\beta^* \\ \alpha^*\beta & |\beta|^2\end{pmatrix} = |\psi\rangle\langle\psi|$.

**Step 2: write the overlap as a trace.**
$|\langle\phi|\psi\rangle|^2 = \langle\phi|\psi\rangle\langle\psi|\phi\rangle = \mathrm{tr}\big(|\phi\rangle\langle\phi|\,|\psi\rangle\langle\psi|\big)$.

**Step 3: multiply out.** Using step 1 for both projectors,

$$\mathrm{tr}\Big[\tfrac14(I + \vec s\cdot\vec\sigma)(I + \vec r\cdot\vec\sigma)\Big].$$

The Pauli matrices are traceless, $\mathrm{tr}\,I = 2$, and $\mathrm{tr}(\sigma_j\sigma_k) = 2\delta_{jk}$
(check: $X^2 = Y^2 = Z^2 = I$, while products of two different Paulis are $\pm i$ times the third, which is
traceless). So the trace is $\tfrac14(2 + 2\,\vec s\cdot\vec r) = \frac{1 + \vec r\cdot\vec s}{2}$. $\blacksquare$

**Corollary.** The overlap is 0 exactly when $\vec r\cdot\vec s = -1$; for unit vectors that
happens exactly when $\vec s = -\vec r$. So orthogonal means antipodal, and the angle between
Bloch vectors is twice the "angle" $\arccos|\langle\phi|\psi\rangle|$ between the kets: the
half angle again.
:::
:::

:::exercise [hard] From Bloch angles and back
Write two functions:
* `state_from_angles(theta, phi)` returning $\cos\frac\theta2|0\rangle + e^{i\varphi}\sin\frac\theta2|1\rangle$;
* `angles_from_state(psi)` returning `(theta, phi)` with $\theta \in [0, \pi]$ and
  $\varphi \in (-\pi, \pi]$, for any normalised `psi` (which may carry an arbitrary global
  phase). At the poles, where $\varphi$ is undefined, return $\varphi = 0$.

```python starter
import numpy as np

def state_from_angles(theta, phi):
    # your code here
    pass

def angles_from_state(psi):
    # your code here
    pass
```
```python tests
import numpy as np
assert np.allclose(state_from_angles(0, 0), [1, 0])
assert np.allclose(state_from_angles(np.pi / 2, np.pi / 2), np.array([1, 1j]) / np.sqrt(2))
t, p = angles_from_state(np.array([0, 1j]))
assert np.isclose(t, np.pi) and np.isclose(p, 0), f"pole: got {(t, p)}"
t, p = angles_from_state(np.array([1 + 1j, 2]) / np.sqrt(6))
assert np.isclose(t, np.arccos(-1/3)) and np.isclose(p, -np.pi/4), f"got {(t, p)}"
rng = np.random.default_rng(1)
for _ in range(200):
    v = rng.normal(size=2) + 1j * rng.normal(size=2)
    v /= np.linalg.norm(v)
    t, p = angles_from_state(v)
    assert 0 <= t <= np.pi + 1e-12 and -np.pi < p <= np.pi + 1e-12
    w = state_from_angles(t, p)
    assert np.isclose(abs(np.vdot(w, v)), 1.0), "round trip must give the same physical state"
print("All tests passed!")
```

:::hint
$\theta = 2\arccos|\alpha|$ (clip $|\alpha|$ to $[0,1]$ to survive rounding), and
$\varphi = \arg\beta - \arg\alpha = \arg(\alpha^*\beta)$. `np.angle` returns values in
$(-\pi, \pi]$.
:::

:::solution
```python
import numpy as np

def state_from_angles(theta, phi):
    return np.array([np.cos(theta / 2), np.exp(1j * phi) * np.sin(theta / 2)])

def angles_from_state(psi, eps=1e-12):
    a, b = psi[0], psi[1]
    theta = 2 * np.arccos(np.clip(abs(a), 0.0, 1.0))
    if abs(a) < eps or abs(b) < eps:      # a pole: phi is undefined
        return theta, 0.0
    return theta, float(np.angle(np.conj(a) * b))
```
1. $|\alpha| = \cos(\theta/2)$ with $\theta/2 \in [0, \pi/2]$, so `arccos` recovers $\theta$
   uniquely. Clipping protects against $|\alpha| = 1.0000000000000002$.
2. $\arg(\alpha^*\beta)$ is the *relative* phase, so any global phase cancels, exactly as in
   the Bloch-vector formula.
3. At a pole one amplitude is zero and its phase is meaningless; returning 0 is a convention,
   and the round-trip test still passes because all values of $\varphi$ give the same state there.
:::
:::

:::summary
- A **qubit** state is a unit vector $\alpha|0\rangle + \beta|1\rangle$ in $\mathbb{C}^2$; measuring in the computational basis gives 0 with probability $|\alpha|^2$ and 1 with probability $|\beta|^2$.
- Dirac notation: kets are columns, bras are conjugate transposes, $\langle\phi|\psi\rangle$ is the inner product. In NumPy use `np.vdot`, which conjugates its first argument.
- **Superposition** means linear combination. Amplitudes can cancel (**interference**), which is what separates a qubit from a coin you haven't looked at.
- A **global phase** $e^{i\gamma}$ is unobservable; a **relative phase** between amplitudes is physical. Compare states with $|\langle a|b\rangle| = 1$, not with `==`.
- Every qubit state is $\cos\frac\theta2|0\rangle + e^{i\varphi}\sin\frac\theta2|1\rangle$: a point on the **Bloch sphere** with $\vec r = (2\mathrm{Re}\,\alpha^*\beta,\ 2\mathrm{Im}\,\alpha^*\beta,\ |\alpha|^2 - |\beta|^2)$.
- Orthogonal states are antipodal on the sphere, and $|\langle\phi|\psi\rangle|^2 = (1 + \vec r\cdot\vec s)/2$.
- Storing $n$ qubits takes $2^n$ complex amplitudes, which is why brute-force simulation stops at a few dozen qubits.
:::
