---
title: "Quantum gates"
minutes: 80
objectives:
  - "Explain why every quantum gate is a unitary matrix, and check unitarity in code"
  - "Use the Pauli, Hadamard, S, T and rotation gates, and know their algebraic identities"
  - "Interpret single-qubit gates as rotations of the Bloch sphere"
  - "Read and write circuits in ASCII and turn them into matrix products in the right order"
  - "Extend your simulator with a gate library and a circuit runner"
---

On a classical computer the AND gate takes two bits and returns one: given the output 0,
you cannot tell whether the inputs were 00, 01 or 10. Information is destroyed, and most
of classical logic works this way. A quantum computer is not allowed to do that. Between
preparing a qubit and measuring it, every operation must be perfectly reversible, and in
fact must be a **rotation** of the Bloch sphere. Why must it be so, and how can a handful
of named gates (X, H, S, T) get a qubit anywhere it needs to go? This lesson answers both,
and gives your simulator its gate library.

## Gates are unitary matrices

A **quantum gate** on one qubit is an operation that turns any state $|\psi\rangle$ into a
new state $U|\psi\rangle$. Two physical requirements pin down what $U$ can be.

1. **Linearity.** Quantum mechanics is linear: if a gate maps $|0\rangle \mapsto |a\rangle$
   and $|1\rangle \mapsto |b\rangle$, it must map $\alpha|0\rangle + \beta|1\rangle \mapsto
   \alpha|a\rangle + \beta|b\rangle$. So a gate is a $2\times 2$ complex matrix, and its
   columns are the images of $|0\rangle$ and $|1\rangle$.
2. **States must stay states.** The output must be normalised for *every* normalised input,
   or the probabilities would no longer add up to 1.

:::definition Unitary matrix
A square complex matrix $U$ is **unitary** if $U^\dagger U = I$, where
$U^\dagger = (U^*)^T$ is the **conjugate transpose** (also called the adjoint, read
"U dagger"). Equivalently, $U^{-1} = U^\dagger$, and then also $UU^\dagger = I$.
:::

:::theorem Norm-preserving linear maps are unitary
For a square matrix $U$ the following are equivalent:
(i) $\lVert U\psi\rVert = \lVert\psi\rVert$ for all vectors $\psi$;
(ii) $\langle U\phi|U\psi\rangle = \langle\phi|\psi\rangle$ for all $\phi, \psi$;
(iii) $U^\dagger U = I$.
:::

:::proof
(iii) ⇒ (ii): $\langle U\phi|U\psi\rangle = \phi^\dagger U^\dagger U\psi = \phi^\dagger\psi = \langle\phi|\psi\rangle$.
(ii) ⇒ (i): take $\phi = \psi$.
(i) ⇒ (iii): let $A = U^\dagger U - I$, a Hermitian matrix ($A^\dagger = A$). Condition (i) says
$\langle\psi|A|\psi\rangle = 0$ for every $\psi$. Expand $\langle\phi + \psi|A|\phi + \psi\rangle = 0$
and $\langle\phi + i\psi|A|\phi + i\psi\rangle = 0$: the first gives
$\mathrm{Re}\langle\phi|A|\psi\rangle = 0$ and the second $\mathrm{Im}\langle\phi|A|\psi\rangle = 0$.
So every matrix element $\langle\phi|A|\psi\rangle$ vanishes, hence $A = 0$. $\blacksquare$
:::

Unitarity has consequences you will use all the time:

* **Reversibility.** Every gate can be undone by $U^\dagger$. There is no quantum AND
  gate in the classical sense; irreversible steps happen only at measurement (lesson 3).
* **Columns (and rows) are orthonormal**, because $(U^\dagger U)_{jk} = \langle\text{col}_j|\text{col}_k\rangle = \delta_{jk}$.
  This is a quick sanity check when you write a gate by hand.
* **Eigenvalues have modulus 1**: if $U|v\rangle = \lambda|v\rangle$ then
  $\lVert v\rVert = \lVert Uv\rVert = |\lambda|\lVert v\rVert$.
* **Products of unitaries are unitary**: $(UV)^\dagger UV = V^\dagger U^\dagger U V = I$. A
  whole circuit is one unitary.

```python run
import numpy as np

def is_unitary(U, tol=1e-10):
    U = np.asarray(U, dtype=complex)
    return np.allclose(U.conj().T @ U, np.eye(U.shape[0]), atol=tol)

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
AND_like = np.array([[1, 1], [0, 0]])          # sends |0> and |1> both to |0>
print("H unitary?          ", is_unitary(H))
print("'erase' unitary?    ", is_unitary(AND_like))
print("eigenvalues of H:   ", np.linalg.eigvals(H), "moduli", np.abs(np.linalg.eigvals(H)))
```

## The Pauli gates

The three **Pauli matrices** are the most important gates of all:

$$
X = \begin{pmatrix}0&1\\1&0\end{pmatrix},\qquad
Y = \begin{pmatrix}0&-i\\i&0\end{pmatrix},\qquad
Z = \begin{pmatrix}1&0\\0&-1\end{pmatrix}.
$$

| gate | action on basis | name | Bloch sphere | eigenstates (eigenvalue $+1$, $-1$) |
|---|---|---|---|---|
| $X$ | $\ket{0}\leftrightarrow\ket{1}$ | bit flip, quantum NOT | rotate $\pi$ about $x$ | $\ket{+}$, $\ket{-}$ |
| $Z$ | $\ket{0}\mapsto\ket{0}$, $\ket{1}\mapsto-\ket{1}$ | phase flip | rotate $\pi$ about $z$ | $\ket{0}$, $\ket{1}$ |
| $Y$ | $\ket{0}\mapsto i\ket{1}$, $\ket{1}\mapsto -i\ket{0}$ | bit and phase flip | rotate $\pi$ about $y$ | $\ket{+i}$, $\ket{-i}$ |

The Pauli matrices are both **unitary** and **Hermitian** ($P^\dagger = P$), so each squares
to the identity: $X^2 = Y^2 = Z^2 = I$. Distinct Paulis **anticommute** and multiply
cyclically:

$$
XY = iZ,\quad YZ = iX,\quad ZX = iY,\qquad XY = -YX,\ \text{etc.}
$$

Together with $I$, they form a basis of all $2\times 2$ complex matrices, and every
Hermitian $2\times2$ matrix is $a_0 I + a_x X + a_y Y + a_z Z$ with real coefficients. They
also give the Bloch vector you met in lesson 1 a neat meaning:
$x = \langle\psi|X|\psi\rangle$, $y = \langle\psi|Y|\psi\rangle$, $z = \langle\psi|Z|\psi\rangle$
(check the first: $\langle\psi|X|\psi\rangle = \alpha^*\beta + \beta^*\alpha = 2\,\mathrm{Re}\,\alpha^*\beta$).

The $Z$ gate is the first example of a gate that changes **only a relative phase**. Applied
to $|0\rangle$ or $|1\rangle$ it does nothing observable (it multiplies $|1\rangle$ by the
global phase $-1$). Applied to $|{+}\rangle$ it gives $|{-}\rangle$, a different state.

## The Hadamard gate and interference

The **Hadamard gate** is the workhorse that creates and removes superpositions:

$$
H = \frac{1}{\sqrt2}\begin{pmatrix}1&1\\1&-1\end{pmatrix} = \frac{X + Z}{\sqrt2},
\qquad H|0\rangle = |{+}\rangle,\quad H|1\rangle = |{-}\rangle .
$$

$H$ is Hermitian and unitary, so $H^2 = I$: it also maps $|{+}\rangle \mapsto |0\rangle$ and
$|{-}\rangle \mapsto |1\rangle$. In other words $H$ **swaps the Z basis and the X basis**.
On the Bloch sphere it is a rotation by $\pi$ about the diagonal axis $(\hat x + \hat z)/\sqrt2$,
which exchanges the $z$ and $x$ axes and flips $y$.

This is the interference promised in lesson 1, now done by a gate. Applying $H$ twice to
$|0\rangle$:

$$
|0\rangle \xrightarrow{H} \tfrac{1}{\sqrt2}(|0\rangle + |1\rangle)
\xrightarrow{H} \tfrac12\big[(|0\rangle + |1\rangle) + (|0\rangle - |1\rangle)\big] = |0\rangle .
$$

After the first $H$, a measurement would give a fair coin. A classical randomiser applied
twice would still give a fair coin. But the two paths to $|1\rangle$ carry amplitudes
$+\tfrac12$ and $-\tfrac12$ and cancel, so the second $H$ returns $|0\rangle$ with certainty.

Because $H$ swaps the X and Z bases, conjugating by it swaps the Paulis:

$$
HXH = Z, \qquad HZH = X, \qquad HYH = -Y .
$$

## Phase gates: S, T and P(φ)

Rotations about the $z$ axis change only the relative phase. The family is

$$
P(\varphi) = \begin{pmatrix}1&0\\0&e^{i\varphi}\end{pmatrix},\qquad
S = P(\tfrac{\pi}{2}) = \begin{pmatrix}1&0\\0&i\end{pmatrix},\qquad
T = P(\tfrac{\pi}{4}) = \begin{pmatrix}1&0\\0&e^{i\pi/4}\end{pmatrix}.
$$

$P(\varphi)$ sends $\cos\frac\theta2|0\rangle + e^{i\phi}\sin\frac\theta2|1\rangle$ to
$\cos\frac\theta2|0\rangle + e^{i(\phi + \varphi)}\sin\frac\theta2|1\rangle$: it adds
$\varphi$ to the azimuth, a rotation by $\varphi$ about $z$. Phases add, so
$P(a)P(b) = P(a+b)$, which gives

$$
T^2 = S,\qquad S^2 = Z,\qquad T^8 = I,\qquad S^\dagger = P(-\tfrac{\pi}{2}),\qquad T^\dagger = P(-\tfrac{\pi}{4}).
$$

(The $T$ gate is sometimes called the $\pi/8$ gate, for the historical reason that
$T = e^{i\pi/8}\,\mathrm{diag}(e^{-i\pi/8}, e^{i\pi/8})$.)

## Rotation gates and the Bloch sphere

Every Pauli matrix $P$ satisfies $P^2 = I$. That makes its exponential easy: in the power
series of $e^{-i\theta P/2}$ the even powers give $I$ and the odd ones give $P$, so

$$
e^{-i\theta P/2} = \cos\tfrac{\theta}{2}\,I - i\sin\tfrac{\theta}{2}\,P .
$$

This defines the three **rotation gates**:

$$
R_x(\theta) = \begin{pmatrix}\cos\frac\theta2 & -i\sin\frac\theta2\\ -i\sin\frac\theta2 & \cos\frac\theta2\end{pmatrix},\quad
R_y(\theta) = \begin{pmatrix}\cos\frac\theta2 & -\sin\frac\theta2\\ \sin\frac\theta2 & \cos\frac\theta2\end{pmatrix},\quad
R_z(\theta) = \begin{pmatrix}e^{-i\theta/2} & 0\\ 0 & e^{i\theta/2}\end{pmatrix}.
$$

More generally, for a real unit vector $\hat n$, $(\hat n\cdot\vec\sigma)^2 = I$ (because the
Paulis anticommute), and $R_{\hat n}(\theta) = e^{-i\theta\,\hat n\cdot\vec\sigma/2} =
\cos\frac\theta2 I - i\sin\frac\theta2\,(n_xX + n_yY + n_zZ)$.

:::theorem Single-qubit gates are rotations
$R_{\hat n}(\theta)$ rotates the Bloch vector by angle $\theta$ about the axis $\hat n$
(anticlockwise when $\hat n$ points at you). Conversely, every $2\times2$ unitary is
$U = e^{i\alpha}R_{\hat n}(\theta)$ for some global phase $\alpha$, axis $\hat n$ and angle
$\theta$; and also $U = e^{i\alpha}R_z(\beta)R_y(\gamma)R_z(\delta)$ for real
$\alpha, \beta, \gamma, \delta$ (the **ZYZ decomposition**).
:::

You will prove the $z$ case in an exercise. Two consequences matter right away. First,
$R_z(\varphi) = e^{-i\varphi/2}P(\varphi)$: the rotation gate and the phase gate differ only
by a global phase, so they are the same physical operation on a single qubit. Second, the
Paulis are rotations by $\pi$: $R_x(\pi) = -iX$, $R_y(\pi) = -iY$, $R_z(\pi) = -iZ$.

:::warning A rotation by 2π is minus the identity
$R_{\hat n}(2\pi) = \cos\pi\,I = -I$. On the sphere you are back where you started, and on a
lone qubit $-I$ is a harmless global phase. But it is not the identity matrix, and in lesson 6
you will see that "harmless" global phases become relative phases once a gate is *controlled*
by another qubit. You need a rotation by $4\pi$ to get exactly $I$.
:::

:::aside Going deeper: universality with H and T
The rotations form a continuous family, but real hardware offers a finite menu of gates. The
**Solovay-Kitaev theorem** (see Nielsen and Chuang, chapter 4 and appendix 3) says that
products of $H$ and $T$ approximate *any* single-qubit unitary to accuracy $\varepsilon$
using only $O(\log^c(1/\varepsilon))$ gates, with $c \approx 4$ in the standard construction.
Modern number-theoretic methods (Ross and Selinger) approximate a $z$-rotation with a T-count of
about $3\log_2(1/\varepsilon)$, which is essentially optimal. This is why
$\{H, T\}$ plus one two-qubit gate (lesson 4) is called a **universal gate set**, and why
fault-tolerant machines measure their cost in **T-count**: in error-corrected hardware the T
gate is by far the most expensive one.
:::

## Circuits: pictures and the order of matrix products

A **quantum circuit** draws qubits as horizontal wires and gates as boxes. **Time flows from
left to right.** This circuit applies $H$, then $S$, then $T$ to one qubit starting in
$|0\rangle$:

```text
|0> ──[H]──[S]──[T]──  =  T S H |0>
```

The crucial detail: the *first* gate in time is the *rightmost* matrix, because it acts on
the state first. The circuit above is the matrix $TSH$, not $HST$. Matrix multiplication does
not commute, so getting this wrong gives wrong answers, not just ugly ones.

Your simulator now gains a gate library and a circuit runner. Each gate is a NumPy matrix,
and a circuit is a list of gate names applied in time order.

```python run
import numpy as np

I2 = np.eye(2, dtype=complex)
X = np.array([[0, 1], [1, 0]], dtype=complex)
Y = np.array([[0, -1j], [1j, 0]], dtype=complex)
Z = np.array([[1, 0], [0, -1]], dtype=complex)
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
S = np.diag([1, 1j])
T = np.diag([1, np.exp(1j * np.pi / 4)])

def rx(t): return np.cos(t / 2) * I2 - 1j * np.sin(t / 2) * X
def ry(t): return np.cos(t / 2) * I2 - 1j * np.sin(t / 2) * Y
def rz(t): return np.cos(t / 2) * I2 - 1j * np.sin(t / 2) * Z

GATES = {"I": I2, "X": X, "Y": Y, "Z": Z, "H": H, "S": S, "T": T,
         "Sdg": S.conj().T, "Tdg": T.conj().T}

def run(circuit, psi):
    """Apply gates in time order (left to right in the picture)."""
    for g in circuit:
        U = GATES[g] if isinstance(g, str) else g
        psi = U @ psi
    return psi

def circuit_matrix(circuit):
    U = I2
    for g in circuit:
        U = (GATES[g] if isinstance(g, str) else g) @ U   # new gate goes on the LEFT
    return U

def bloch(psi):
    a, b = psi
    return np.round([2 * (np.conj(a) * b).real, 2 * (np.conj(a) * b).imag,
                     abs(a)**2 - abs(b)**2], 6)

ket0 = np.array([1, 0], dtype=complex)
print("H|0>            Bloch:", bloch(run(["H"], ket0)))
print("H then S on |0> Bloch:", bloch(run(["H", "S"], ket0)), " (this is |+i>)")
print("H then H on |0>      :", run(["H", "H"], ket0).round(6), " (interference!)")
print("HZH == X ?", np.allclose(circuit_matrix(["H", "Z", "H"]), X))
print("T T == S ?", np.allclose(T @ T, S), "   S S == Z ?", np.allclose(S @ S, Z))
print("Rx(pi) == -iX ?", np.allclose(rx(np.pi), -1j * X))
print("Rz(phi) == e^{-i phi/2} P(phi) ?",
      np.allclose(rz(0.7), np.exp(-0.35j) * np.diag([1, np.exp(0.7j)])))
print("Ry(2 pi) =\n", ry(2 * np.pi).real.round(6))
```

:::example Conjugating by Hadamard
**Problem.** Compute $HZH$ by hand and interpret the result with the Bloch sphere.

**Plan.** Multiply the three matrices, remembering that the scalar $\frac{1}{\sqrt2}$ appears
twice. Then think of $H$ as "change of basis between Z and X".

**Solution.**

1. $ZH = \frac{1}{\sqrt2}\begin{pmatrix}1&0\\0&-1\end{pmatrix}\begin{pmatrix}1&1\\1&-1\end{pmatrix} = \frac{1}{\sqrt2}\begin{pmatrix}1&1\\-1&1\end{pmatrix}$.
2. $H(ZH) = \frac12\begin{pmatrix}1&1\\1&-1\end{pmatrix}\begin{pmatrix}1&1\\-1&1\end{pmatrix} = \frac12\begin{pmatrix}0&2\\2&0\end{pmatrix} = X$.
3. Interpretation: read the circuit $H$, $Z$, $H$ in time order. The first $H$ maps the X
   basis to the Z basis ($|{+}\rangle \to |0\rangle$, $|{-}\rangle \to |1\rangle$). $Z$ then flips
   the sign of $|1\rangle$. The last $H$ maps back. Net effect on the X basis:
   $|{+}\rangle \mapsto |{+}\rangle$, $|{-}\rangle \mapsto -|{-}\rangle$, which is exactly
   what $X$ does to its eigenstates.

**Check.** On the sphere, $H$ exchanges the $x$ and $z$ axes, so a $\pi$ rotation about $z$,
seen through $H$, is a $\pi$ rotation about $x$: that is $X$ (up to phase, and here exactly).
The code above confirms `HZH == X`. The general lesson: **$UAU^\dagger$ is "$A$ in the basis
rotated by $U$"**. You will use this to measure in other bases in lesson 3.
:::

:::example Steering a qubit to |+i⟩
**Problem.** Using only gates from $\{H, S, T, X, Z\}$, prepare $|{+i}\rangle = \frac{1}{\sqrt2}(|0\rangle + i|1\rangle)$
from $|0\rangle$. Then find a circuit that undoes it.

**Plan.** Use the Bloch picture: $|0\rangle$ is the north pole and $|{+i}\rangle$ the point
$+\hat y$ on the equator. First move to the equator, then turn around the $z$ axis.

**Solution.**

1. $H$ takes the north pole to $+\hat x$: $H|0\rangle = |{+}\rangle$.
2. $S$ rotates by $\pi/2$ about $z$, which takes $+\hat x$ to $+\hat y$:
   $S|{+}\rangle = \frac{1}{\sqrt2}(|0\rangle + i|1\rangle) = |{+i}\rangle$.
3. The circuit is `|0> ──[H]──[S]──`, the matrix $SH$.
4. To undo it, apply the inverse $(SH)^\dagger = H^\dagger S^\dagger = HS^\dagger$, that is the
   circuit `──[S†]──[H]──`: undo the last gate first. Since $S^\dagger = S^3 = ZS$ you can
   also write it as $S$, $Z$, $H$ (or $Z$, $S$, $H$, since diagonal gates commute) if your menu has no $S^\dagger$.

**Check.** $HS^\dagger|{+i}\rangle = H\frac{1}{\sqrt2}(|0\rangle + (-i)(i)|1\rangle) = H|{+}\rangle = |0\rangle$. The
simulator above printed Bloch vector $(0, 1, 0)$ for `["H", "S"]`.
:::

:::warning Common mistakes
1. **Multiplying in picture order.** The circuit `─[A]─[B]─` is the matrix $BA$. The first gate
   is rightmost. Inverses reverse the order too: $(BA)^\dagger = A^\dagger B^\dagger$.
2. **Using transpose instead of conjugate transpose.** $U^{-1} = U^\dagger = (U^*)^T$. For
   $S$, the transpose is $S$ itself but the inverse is $\mathrm{diag}(1, -i)$. In NumPy: `U.conj().T`.
3. **Confusing $R_z(\varphi)$ with $P(\varphi)$.** They differ by the global phase $e^{-i\varphi/2}$:
   identical on one qubit, different when controlled.
4. **Forgetting the half angle.** $R_x(\theta)$ has $\cos(\theta/2)$ in it but rotates the
   Bloch vector by the full $\theta$. $R_x(\pi)$ is a bit flip, not $R_x(\pi/2)$.
5. **Testing equality of gates with `np.allclose` only.** Two gates that differ by a global
   phase, like $R_x(\pi)$ and $X$, act identically on one qubit but fail `np.allclose`.
:::

:::quiz Quick check
- q: 'Which matrices are unitary? Select all that apply.'
  type: multi
  options:
    - '$\begin{pmatrix}0 & i\\ i & 0\end{pmatrix}$'
    - '$\begin{pmatrix}1 & 1\\ 0 & 1\end{pmatrix}$'
    - '$\frac{1}{\sqrt2}\begin{pmatrix}1 & i\\ i & 1\end{pmatrix}$'
    - '$\begin{pmatrix}1 & 0\\ 0 & 2\end{pmatrix}$'
  answer: [A, C]
  solution: |
    1. Check that the columns are orthonormal.
    2. A: columns $(0, i)$ and $(i, 0)$ have length 1 and inner product $0^* \cdot i + i^*\cdot 0 = 0$. Unitary (it is $iX$).
    3. B: the second column $(1,1)$ has length $\sqrt2$. Not unitary (it is a shear, which stretches vectors).
    4. C: columns $(1, i)/\sqrt2$ and $(i, 1)/\sqrt2$ have length 1; inner product $\frac12(1\cdot i + (-i)\cdot 1) = 0$. Unitary (it is $R_x(-\pi/2)$).
    5. D: the second column has length 2. Not unitary; it would turn $|1\rangle$ into a vector of length 2.
    6. Correct set: **A and C**.
- q: 'A circuit applies $H$ first and then $T$. Which matrix describes it?'
  options: ['$HT$', '$TH$', '$H + T$', '$H^\dagger T^\dagger$']
  answer: B
  solution: |
    1. The state after the first gate is $H|\psi\rangle$.
    2. Applying $T$ next gives $T(H|\psi\rangle) = (TH)|\psi\rangle$.
    3. So the circuit is **$TH$**: the first gate in time is rightmost. $HT$ is the reverse order; a sum of gates is not a circuit; daggers would give the inverse of $TH$ (in reverse order).
- q: 'What is $S^2$?'
  options: ['$I$', '$Z$', '$T$', '$X$']
  answer: B
  solution: |
    1. $S = \mathrm{diag}(1, i)$, so $S^2 = \mathrm{diag}(1, i^2) = \mathrm{diag}(1, -1) = Z$.
    2. **B**. In angles: $P(\pi/2)P(\pi/2) = P(\pi)$. $T$ is the square root of $S$, not its square.
- q: 'Starting from $|0\rangle$, which single gate gives the state $|1\rangle$ up to a global phase? Select all that apply.'
  type: multi
  options: ['$X$', '$Y$', '$R_x(\pi)$', '$Z$', '$H$']
  answer: [A, B, C]
  solution: |
    1. $X|0\rangle = |1\rangle$.
    2. $Y|0\rangle = i|1\rangle$, which is $|1\rangle$ times the global phase $i$.
    3. $R_x(\pi) = -iX$, so $R_x(\pi)|0\rangle = -i|1\rangle$: also $|1\rangle$ up to phase.
    4. $Z|0\rangle = |0\rangle$: no change.
    5. $H|0\rangle = |{+}\rangle$, on the equator, not the south pole.
    6. Correct set: **A, B and C**.
:::

## Exercises

:::exercise [easy] Pauli algebra by hand
Compute $XZ$ and $ZX$ as matrices. Show that $XZ = -ZX$ and that $Y = iXZ$. Then use these
facts (not matrix multiplication) to show $Y^2 = I$.

:::solution
1. $XZ = \begin{pmatrix}0&1\\1&0\end{pmatrix}\begin{pmatrix}1&0\\0&-1\end{pmatrix} = \begin{pmatrix}0&-1\\1&0\end{pmatrix}$.
2. $ZX = \begin{pmatrix}1&0\\0&-1\end{pmatrix}\begin{pmatrix}0&1\\1&0\end{pmatrix} = \begin{pmatrix}0&1\\-1&0\end{pmatrix} = -XZ$.
3. $iXZ = \begin{pmatrix}0&-i\\i&0\end{pmatrix} = Y$.
4. $Y^2 = (iXZ)(iXZ) = i^2\,XZXZ = -X(ZX)Z = -X(-XZ)Z = X^2Z^2 = I$.

The anticommutation $XZ = -ZX$ is the algebraic heart of quantum mechanics' "you cannot
know both": it is why the bit value (Z) and the phase (X) cannot both be sharp.
:::
:::

:::exercise [easy] Unitarity checker
Write `is_unitary(U, tol=1e-10)` returning `True` if the square matrix `U` is unitary and
`False` otherwise (including for non-square input).

```python starter
import numpy as np

def is_unitary(U, tol=1e-10):
    # your code here
    pass
```
```python tests
import numpy as np
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
assert is_unitary(H)
assert is_unitary(np.diag([1, 1j]))
assert not is_unitary(np.array([[1, 1], [0, 1]])), "a shear is not unitary"
assert not is_unitary(np.array([[0, 1j], [1j, 0]]) * 1.01)
assert is_unitary(np.array([[0, 1j], [1j, 0]]))
assert not is_unitary(np.ones((2, 3))), "non-square matrices are not unitary"
assert is_unitary(np.kron(H, H)), "4x4 works too"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def is_unitary(U, tol=1e-10):
    U = np.asarray(U, dtype=complex)
    if U.ndim != 2 or U.shape[0] != U.shape[1]:
        return False
    return np.allclose(U.conj().T @ U, np.eye(U.shape[0]), atol=tol)
```
We test $U^\dagger U = I$ with a tolerance, because floating-point gates such as $H$ (with its
$1/\sqrt2$) are only unitary up to rounding. `U.conj().T` is the conjugate transpose; using `U.T`
alone would wrongly accept or reject complex matrices.
:::
:::

:::exercise [medium] Rotation gates
Implement `rx(t)`, `ry(t)`, `rz(t)` as $2\times 2$ complex arrays using
$R_P(\theta) = \cos\frac\theta2 I - i\sin\frac\theta2 P$.

```python starter
import numpy as np

X = np.array([[0, 1], [1, 0]], dtype=complex)
Y = np.array([[0, -1j], [1j, 0]], dtype=complex)
Z = np.array([[1, 0], [0, -1]], dtype=complex)

def rx(t):
    pass

def ry(t):
    pass

def rz(t):
    pass
```
```python tests
import numpy as np
assert np.allclose(rx(np.pi), -1j * X)
assert np.allclose(ry(np.pi), -1j * Y)
assert np.allclose(rz(np.pi), -1j * Z)
assert np.allclose(ry(np.pi / 2) @ np.array([1, 0]), np.array([1, 1]) / np.sqrt(2)), "Ry(pi/2)|0> = |+>"
assert np.allclose(rz(0.3) @ rz(0.5), rz(0.8)), "rotations about one axis add"
assert np.allclose(rx(2 * np.pi), -np.eye(2)), "a 2*pi rotation is -I"
assert np.allclose(rx(4 * np.pi), np.eye(2))
for g in (rx(0.37), ry(1.1), rz(-2.0)):
    assert np.allclose(g.conj().T @ g, np.eye(2)), "rotations must be unitary"
print("All tests passed!")
```

:::solution
```python
import numpy as np

X = np.array([[0, 1], [1, 0]], dtype=complex)
Y = np.array([[0, -1j], [1j, 0]], dtype=complex)
Z = np.array([[1, 0], [0, -1]], dtype=complex)
I2 = np.eye(2, dtype=complex)

def rx(t):
    return np.cos(t / 2) * I2 - 1j * np.sin(t / 2) * X

def ry(t):
    return np.cos(t / 2) * I2 - 1j * np.sin(t / 2) * Y

def rz(t):
    return np.cos(t / 2) * I2 - 1j * np.sin(t / 2) * Z
```
The formula comes from the power series of $e^{-i\theta P/2}$ and $P^2 = I$. Note that
$R_y(\theta)$ is a **real** matrix, a plain 2-D rotation of the amplitudes by $\theta/2$;
that makes $R_y$ the natural gate for setting the probability $|\beta|^2 = \sin^2(\theta/2)$.
`scipy.linalg.expm(-1j * t / 2 * X)` gives the same matrix and is a good cross-check.
:::
:::

:::exercise [medium] Phase gates and global phase
1. Show $T^2 = S$, $S^2 = Z$ and $T^8 = I$.
2. Show that $P(\varphi) = e^{i\varphi/2}R_z(\varphi)$.
3. Is $T$ equal to $R_z(\pi/4)$? Explain the physical and the mathematical answer.

:::solution
1. Diagonal matrices multiply entry by entry: $T^2 = \mathrm{diag}(1, e^{i\pi/2}) = \mathrm{diag}(1, i) = S$;
   $S^2 = \mathrm{diag}(1, i^2) = Z$; $T^8 = \mathrm{diag}(1, e^{2\pi i}) = I$.
2. $e^{i\varphi/2}R_z(\varphi) = e^{i\varphi/2}\,\mathrm{diag}(e^{-i\varphi/2}, e^{i\varphi/2}) = \mathrm{diag}(1, e^{i\varphi}) = P(\varphi)$.
3. Mathematically no: $T = e^{i\pi/8}R_z(\pi/4)$, and $e^{i\pi/8} \ne 1$. Physically, on a single
   qubit, yes: they differ by a global phase, so no measurement can distinguish $T|\psi\rangle$
   from $R_z(\pi/4)|\psi\rangle$. The difference becomes physical only if the gate is applied
   conditionally on another qubit (lesson 6), where the global phase turns into a relative phase
   between the control's branches.
:::
:::

:::exercise [medium] A circuit runner
Write `circuit_unitary(gates)` that takes a list of $2\times 2$ matrices **in time order**
(the order they appear in the circuit picture, left to right) and returns the single matrix
the whole circuit implements.

```python starter
import numpy as np

def circuit_unitary(gates):
    # your code here
    pass
```
```python tests
import numpy as np
X = np.array([[0, 1], [1, 0]], dtype=complex)
Z = np.diag([1, -1]).astype(complex)
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
S = np.diag([1, 1j])
assert np.allclose(circuit_unitary([H, Z, H]), X)
U = circuit_unitary([H, S])
assert np.allclose(U, S @ H), "H first, then S, is the matrix S @ H"
assert np.allclose(U @ np.array([1, 0]), np.array([1, 1j]) / np.sqrt(2)), "H then S makes |+i>"
assert np.allclose(circuit_unitary([]), np.eye(2)), "the empty circuit is the identity"
A = circuit_unitary([X, H, S, Z])
assert np.allclose(A, Z @ S @ H @ X)
print("All tests passed!")
```

:::solution
```python
import numpy as np

def circuit_unitary(gates):
    U = np.eye(2, dtype=complex)
    for G in gates:
        U = G @ U          # each later gate multiplies on the LEFT
    return U
```
After the first $k$ gates the accumulated matrix is $G_k\cdots G_2G_1$. The next gate acts after
all of them, so it goes on the left. Starting from the identity makes the empty circuit correct
for free.
:::
:::

:::exercise [hard] Rz really rotates the Bloch sphere
Let $U = R_z(\varphi)$. Show that $U^\dagger XU = \cos\varphi\,X - \sin\varphi\,Y$ and
$U^\dagger YU = \sin\varphi\,X + \cos\varphi\,Y$, and $U^\dagger ZU = Z$. Using
$x = \langle\psi|X|\psi\rangle$ etc., deduce that the Bloch vector of $U|\psi\rangle$ is the
Bloch vector of $|\psi\rangle$ rotated by $\varphi$ about the $z$ axis.

:::hint
$U = \mathrm{diag}(e^{-i\varphi/2}, e^{i\varphi/2})$. For a diagonal $U$, $(U^\dagger AU)_{jk} = U_{jj}^*A_{jk}U_{kk}$.
:::

:::solution
1. With $u_0 = e^{-i\varphi/2}$, $u_1 = e^{i\varphi/2}$, the off-diagonal entries of $U^\dagger AU$
   are $(U^\dagger AU)_{01} = u_0^*A_{01}u_1 = e^{i\varphi}A_{01}$ and $(U^\dagger AU)_{10} = e^{-i\varphi}A_{10}$.
   Diagonal entries are unchanged ($|u_j|^2 = 1$).
2. For $X$: $U^\dagger XU = \begin{pmatrix}0 & e^{i\varphi}\\ e^{-i\varphi} & 0\end{pmatrix}$.
   Compare $\cos\varphi X - \sin\varphi Y = \begin{pmatrix}0 & \cos\varphi + i\sin\varphi\\ \cos\varphi - i\sin\varphi & 0\end{pmatrix}$. Equal.
3. For $Y$: $U^\dagger YU = \begin{pmatrix}0 & -ie^{i\varphi}\\ ie^{-i\varphi} & 0\end{pmatrix}$ and
   $\sin\varphi X + \cos\varphi Y = \begin{pmatrix}0 & \sin\varphi - i\cos\varphi\\ \sin\varphi + i\cos\varphi & 0\end{pmatrix}$.
   Since $-ie^{i\varphi} = -i\cos\varphi + \sin\varphi$ and $ie^{-i\varphi} = i\cos\varphi + \sin\varphi$, equal.
4. $Z$ is diagonal, so $U^\dagger ZU = Z$.
5. The new Bloch components are $x' = \langle\psi|U^\dagger XU|\psi\rangle = x\cos\varphi - y\sin\varphi$,
   $y' = \langle\psi|U^\dagger YU|\psi\rangle = x\sin\varphi + y\cos\varphi$, $z' = z$.
6. That is the matrix $\begin{pmatrix}\cos\varphi & -\sin\varphi & 0\\ \sin\varphi & \cos\varphi & 0\\ 0&0&1\end{pmatrix}$
   acting on $(x, y, z)$: an anticlockwise rotation by $\varphi$ about $z$. $\blacksquare$

The same computation with the roles of the Paulis permuted proves the theorem for $R_x$ and
$R_y$, and by conjugation for any axis. The map $U \mapsto$ (3×3 rotation) is two-to-one: $U$
and $-U$ give the same rotation, which is the mathematical face of "a $2\pi$ rotation is $-I$".
:::
:::

:::exercise [hard] ZYZ decomposition
Every single-qubit unitary can be written $U = e^{i\alpha}R_z(\beta)R_y(\gamma)R_z(\delta)$.
Write `zyz(U)` that returns real numbers `(alpha, beta, gamma, delta)` with this property.

```python starter
import numpy as np

def rz(t):
    return np.diag([np.exp(-1j * t / 2), np.exp(1j * t / 2)])

def ry(t):
    return np.array([[np.cos(t / 2), -np.sin(t / 2)], [np.sin(t / 2), np.cos(t / 2)]], dtype=complex)

def zyz(U):
    # return alpha, beta, gamma, delta
    pass
```
```python tests
import numpy as np
def rebuild(a, b, g, d):
    return np.exp(1j * a) * rz(b) @ ry(g) @ rz(d)
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
tests = [H, np.eye(2), np.array([[0, 1], [1, 0]]), np.diag([1, 1j]),
         np.diag([1, np.exp(1j * np.pi / 4)]), np.array([[0, -1j], [1j, 0]])]
rng = np.random.default_rng(7)
for _ in range(50):
    M = rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2))
    Q, R = np.linalg.qr(M)
    tests.append(Q)
for U in tests:
    a, b, g, d = zyz(U)
    assert np.allclose(rebuild(a, b, g, d), U), f"failed for\n{U}"
print("All tests passed!")
```

:::hint
Compute the product $R_z(\beta)R_y(\gamma)R_z(\delta)$ symbolically: its first column is
$\big(e^{-i(\beta+\delta)/2}\cos\frac\gamma2,\ e^{i(\beta-\delta)/2}\sin\frac\gamma2\big)$ and its
determinant is 1. So first strip the global phase with $\alpha = \frac12\arg\det U$, then read
$\gamma$ from the moduli and $\beta\pm\delta$ from the phases of the first column of
$V = e^{-i\alpha}U$.
:::

:::solution
```python
import numpy as np

def rz(t):
    return np.diag([np.exp(-1j * t / 2), np.exp(1j * t / 2)])

def ry(t):
    return np.array([[np.cos(t / 2), -np.sin(t / 2)], [np.sin(t / 2), np.cos(t / 2)]], dtype=complex)

def zyz(U):
    U = np.asarray(U, dtype=complex)
    alpha = np.angle(np.linalg.det(U)) / 2
    V = np.exp(-1j * alpha) * U                    # now det V = 1
    a, b = V[0, 0], V[1, 0]
    gamma = 2 * np.arctan2(abs(b), abs(a))
    s = -2 * np.angle(a) if abs(a) > 1e-12 else 0.0   # beta + delta
    d = 2 * np.angle(b) if abs(b) > 1e-12 else 0.0    # beta - delta
    beta, delta = (s + d) / 2, (s - d) / 2
    return alpha, beta, gamma, delta
```
1. $\det[R_z(\beta)R_y(\gamma)R_z(\delta)] = 1$, so $\det U = e^{2i\alpha}$ and
   $\alpha = \frac12\arg\det U$. (The other choice $\alpha + \pi$ also works: it flips the sign of $V$, which the angles absorb.)
2. A $2\times2$ matrix with determinant 1 whose first column is $(a, b)$ and which is unitary must have second column $(-b^*, a^*)$, so the first column determines $V$ completely.
3. Matching the first column: $|a| = \cos\frac\gamma2$, $|b| = \sin\frac\gamma2$ with $\gamma\in[0,\pi]$, so `arctan2` gives $\gamma$; $\arg a = -(\beta+\delta)/2$ and $\arg b = (\beta-\delta)/2$.
4. If $a = 0$ or $b = 0$, only one of $\beta\pm\delta$ matters and we may set the other to 0.

This is how compilers turn an arbitrary one-qubit gate into hardware rotations: most hardware
implements $R_z$ "for free" in software, so only $R_y$ (or a fixed $\pi/2$ pulse) is physical.
:::
:::

:::summary
- Gates are **unitary** matrices ($U^\dagger U = I$): linear, norm- and inner-product-preserving, reversible, with eigenvalues on the unit circle. Circuits are products of unitaries.
- **Paulis**: $X$ (bit flip), $Z$ (phase flip), $Y = iXZ$. Each squares to $I$; distinct ones anticommute; $x, y, z$ of the Bloch vector are their expectation values.
- **Hadamard** $H = (X+Z)/\sqrt2$ swaps the Z and X bases; $HH = I$ is interference in action; $HXH = Z$, $HZH = X$.
- **Phase gates** $P(\varphi)$, with $S = P(\pi/2)$, $T = P(\pi/4)$, $T^2 = S$, $S^2 = Z$, change only the relative phase.
- **Rotations** $R_{\hat n}(\theta) = \cos\frac\theta2 I - i\sin\frac\theta2\,\hat n\cdot\vec\sigma$ rotate the Bloch vector by $\theta$; every one-qubit gate is $e^{i\alpha}R_z(\beta)R_y(\gamma)R_z(\delta)$.
- In a circuit, time runs left to right but matrices multiply right to left: `─[A]─[B]─` is $BA$.
- Global phases (like $R_z$ vs $P$, or $R(2\pi) = -I$) are invisible on one qubit but matter once gates are controlled.
:::
