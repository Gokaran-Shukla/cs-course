---
title: "Many qubits and entanglement"
minutes: 90
objectives:
  - "Build multi-qubit states and gates with the tensor (Kronecker) product, using a clear qubit-ordering convention"
  - "Apply a one-qubit or controlled gate to any qubit of an n-qubit state efficiently by reshaping"
  - "Prepare the Bell states with H and CNOT and compute the effect of measuring one qubit"
  - "Decide whether a two-qubit state is a product state or entangled"
  - "State and prove the no-cloning theorem"
---

Two qubits sit in two separate labs. You measure the first and get 0; at that instant you
know, with certainty, that the second will also give 0, however far away it is. Yet no
message travelled between them, and before your measurement neither qubit had a definite
value. Even stranger, you will see that the same perfect agreement appears if both labs
measure in the X basis instead, something no pair of pre-agreed classical coins can do. This
is **entanglement**, the resource behind teleportation, superdense coding and much of the power
of quantum algorithms. To describe it you need the mathematics of many qubits, which is also
where the exponential cost of simulation comes from.

## Two qubits: the tensor product

If qubit A is in state $|a\rangle = a_0|0\rangle + a_1|1\rangle$ and qubit B is in
$|b\rangle = b_0|0\rangle + b_1|1\rangle$, the pair is described by their **tensor product**

$$
|a\rangle\otimes|b\rangle =
\begin{pmatrix}a_0\\a_1\end{pmatrix}\otimes\begin{pmatrix}b_0\\b_1\end{pmatrix}
= \begin{pmatrix}a_0b_0\\a_0b_1\\a_1b_0\\a_1b_1\end{pmatrix}
= a_0b_0|00\rangle + a_0b_1|01\rangle + a_1b_0|10\rangle + a_1b_1|11\rangle .
$$

We write $|a\rangle|b\rangle$, $|a, b\rangle$ or $|ab\rangle$ for $|a\rangle\otimes|b\rangle$. The four
vectors $|00\rangle, |01\rangle, |10\rangle, |11\rangle$ form the **computational basis** of the
two-qubit space $\mathbb{C}^2\otimes\mathbb{C}^2 = \mathbb{C}^4$. A general two-qubit state is any
unit vector there:

$$
|\psi\rangle = \sum_{i,j\in\{0,1\}}\psi_{ij}|ij\rangle, \qquad \sum_{ij}|\psi_{ij}|^2 = 1 .
$$

For matrices the tensor product is the **Kronecker product**: $A\otimes B$ is the block matrix
whose $(i,j)$ block is $A_{ij}B$. NumPy calls it `np.kron`. It satisfies
$(A\otimes B)(|a\rangle\otimes|b\rangle) = A|a\rangle\otimes B|b\rangle$, it is bilinear, and
$(A\otimes B)(C\otimes D) = AC\otimes BD$.

:::definition Qubit ordering convention
For $n$ qubits labelled $0, 1, \dots, n-1$, this course writes basis states as
$|q_0q_1\cdots q_{n-1}\rangle = |q_0\rangle\otimes|q_1\rangle\otimes\cdots\otimes|q_{n-1}\rangle$, so
**qubit 0 is the leftmost factor and the most significant bit** of the index:
$|q_0\cdots q_{n-1}\rangle$ is basis vector number $\sum_k q_k2^{n-1-k}$. For example $|110\rangle$
is index 6. This is the convention of Nielsen and Chuang.
:::

:::warning Endianness
Some software (notably Qiskit) uses the opposite convention: qubit 0 is the *least*
significant bit, printed on the *right*. Neither is wrong, but mixing them silently reverses
your circuits. When you compare your simulator with a library, check its convention first.
:::

The space of $n$ qubits is $(\mathbb{C}^2)^{\otimes n} = \mathbb{C}^{2^n}$, so an $n$-qubit state
needs $2^n$ complex amplitudes. That is the exponential you met in lesson 1. Note what it means:
a general state of $n$ qubits is **not** a list of $n$ single-qubit states (that would need only
$2n$ amplitudes). Most states of many qubits cannot be split into pieces at all, and those are the
entangled ones.

```python run
import numpy as np

ket0 = np.array([1, 0], dtype=complex)
ket1 = np.array([0, 1], dtype=complex)
plus = (ket0 + ket1) / np.sqrt(2)

def basis_state(bits):
    """|bits> for a string such as '101', qubit 0 leftmost."""
    v = np.array([1], dtype=complex)
    for b in bits:
        v = np.kron(v, ket1 if b == "1" else ket0)
    return v

print("|0>|+> =", np.kron(ket0, plus).round(3))
print("|+>|0> =", np.kron(plus, ket0).round(3), " (order matters!)")
print("|110> has its 1 at index", np.argmax(basis_state("110")))
for n in (1, 2, 3, 10):
    print(f"{n} qubits: vector length {basis_state('0' * n).size}")
```

## Gates on one qubit of many

A gate $U$ applied to qubit 1 of a three-qubit register, leaving the others alone, is the
$8\times8$ matrix $I\otimes U\otimes I$. You could build it with `np.kron` and multiply, but
that matrix has $4^n$ entries: at 20 qubits that is $10^{12}$ numbers, for a gate that really only
mixes pairs of amplitudes. A simulator should never build it.

The trick is to **reshape** the state vector of length $2^n$ into an $n$-dimensional array of
shape $(2, 2, \dots, 2)$. With our ordering and NumPy's default (row-major) layout, axis $k$ of
that array is qubit $k$: entry `psi[q0, q1, ..., q_{n-1}]` is the amplitude of
$|q_0q_1\cdots q_{n-1}\rangle$. Applying $U$ to qubit $k$ means contracting $U$'s column index
with axis $k$:

$$
\psi'_{q_0\cdots q_k'\cdots q_{n-1}} = \sum_{q_k} U_{q_k'q_k}\,\psi_{q_0\cdots q_k\cdots q_{n-1}} .
$$

`np.tensordot(U, psi, axes=([1], [k]))` does exactly this sum, but puts the new index first, so
`np.moveaxis` puts it back in position $k$. This costs $O(2^n)$ time and no extra matrices. It is
**step 4 of your simulator**.

```python run
import numpy as np

def apply_1q(state, U, k, n):
    """Apply the 2x2 gate U to qubit k (qubit 0 = leftmost) of an n-qubit state."""
    psi = state.reshape([2] * n)
    psi = np.tensordot(U, psi, axes=([1], [k]))   # new axis 0 is qubit k
    psi = np.moveaxis(psi, 0, k)
    return psi.reshape(-1)

H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
X = np.array([[0, 1], [1, 0]], dtype=complex)
I2 = np.eye(2)

n = 3
state = np.zeros(2 ** n, dtype=complex); state[0] = 1         # |000>
fast = apply_1q(state, X, 1, n)                               # X on qubit 1 -> |010>
slow = np.kron(np.kron(I2, X), I2) @ state
print("X on qubit 1 of |000>: index", np.argmax(abs(fast)), "(|010> = 2)  agrees with kron:", np.allclose(fast, slow))

# H on every qubit: the uniform superposition over all 2^n strings
s = state
for k in range(n):
    s = apply_1q(s, H, k, n)
print("H on all qubits:", s.real.round(4))

# random check against the Kronecker construction
rng = np.random.default_rng(0)
v = rng.normal(size=8) + 1j * rng.normal(size=8); v /= np.linalg.norm(v)
U = np.linalg.qr(rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2)))[0]
for k in range(3):
    mats = [I2, I2, I2]; mats[k] = U
    big = np.kron(np.kron(mats[0], mats[1]), mats[2])
    print(f"qubit {k}: reshape method == kron method?", np.allclose(apply_1q(v, U, k, 3), big @ v))
```

`np.einsum` can do the same contraction with an explicit index string, and is a good alternative
when you want to apply a two-qubit gate (reshape it to shape $(2,2,2,2)$ and contract two axes).

## CNOT and controlled gates

One-qubit gates can never create correlations between qubits. For that you need a gate that
acts on two qubits at once, and the standard one is the **controlled-NOT**, or **CNOT**: it flips
the **target** qubit if and only if the **control** qubit is 1.

$$
\mathrm{CNOT}|c\rangle|t\rangle = |c\rangle|t\oplus c\rangle, \qquad
\mathrm{CNOT}_{0\to1} = \begin{pmatrix}1&0&0&0\\0&1&0&0\\0&0&0&1\\0&0&1&0\end{pmatrix}
\quad(\text{basis order } |00\rangle, |01\rangle, |10\rangle, |11\rangle),
$$

where $\oplus$ is addition mod 2 (XOR). In circuits the control is a dot and the target a
circled plus:

```text
 c: ──●──        |00> -> |00>     |10> -> |11>
      │          |01> -> |01>     |11> -> |10>
 t: ──⊕──
```

More generally, for any one-qubit gate $U$ the **controlled-$U$** gate applies $U$ to the target
when the control is 1:

$$
CU = |0\rangle\langle0|\otimes I + |1\rangle\langle1|\otimes U .
$$

CNOT is controlled-$X$. **Controlled-Z** (CZ) is $\mathrm{diag}(1, 1, 1, -1)$: it flips the sign
of $|11\rangle$ only, so it is symmetric in its two qubits. Since $HXH = Z$, a CNOT is a CZ with
Hadamards on the target, which is how many superconducting machines actually implement CNOT.
Here is where a "global" phase stops being global: controlled-$(e^{i\gamma}I)$ is
$\mathrm{diag}(1, 1, e^{i\gamma}, e^{i\gamma}) = P(\gamma)\otimes I$, a real phase gate on the
*control*.

:::aside Going deeper: universality
CNOT together with all one-qubit gates is **universal**: every unitary on $n$ qubits is a
product of them (Nielsen and Chuang, section 4.5). With the finite set $\{H, T, \mathrm{CNOT}\}$
you can approximate any unitary arbitrarily well. But "can" is not "cheaply": almost all
$n$-qubit unitaries need exponentially many gates. Quantum algorithms are the rare unitaries that
are both useful and short.
:::

## Bell states and entanglement

Apply $H$ to qubit 0 of $|00\rangle$, then a CNOT from qubit 0 to qubit 1:

```text
 q0: |0> ──[H]──●──
                │        |00>  ->  (|00> + |11>) / sqrt(2)
 q1: |0> ───────⊕──
```

$$
|00\rangle \xrightarrow{H\otimes I} \tfrac{1}{\sqrt2}(|0\rangle + |1\rangle)|0\rangle
= \tfrac{1}{\sqrt2}(|00\rangle + |10\rangle)
\xrightarrow{\mathrm{CNOT}} \tfrac{1}{\sqrt2}(|00\rangle + |11\rangle) = |\Phi^+\rangle .
$$

Starting from the other basis states gives the four **Bell states**, an orthonormal basis of
two-qubit space:

$$
|\Phi^\pm\rangle = \frac{|00\rangle \pm |11\rangle}{\sqrt2}, \qquad
|\Psi^\pm\rangle = \frac{|01\rangle \pm |10\rangle}{\sqrt2}.
$$

($|00\rangle \to |\Phi^+\rangle$, $|01\rangle \to |\Psi^+\rangle$, $|10\rangle \to |\Phi^-\rangle$,
$|11\rangle \to |\Psi^-\rangle$.)

**Measuring part of a system.** The Born rule from lesson 3 extends naturally. Measuring qubit 0
of $|\psi\rangle = \sum_{ij}\psi_{ij}|ij\rangle$ gives $b$ with probability
$P(b) = \sum_j|\psi_{bj}|^2$, and the state collapses to the part consistent with $b$,
renormalised: $\frac{1}{\sqrt{P(b)}}\sum_j\psi_{bj}|b\,j\rangle$. For $|\Phi^+\rangle$:

* $P(q_0 = 0) = P(q_0 = 1) = \frac12$: each qubit alone looks like a fair coin;
* after outcome 0 the state is $|00\rangle$, after outcome 1 it is $|11\rangle$: the second qubit's
  result is now **certain and equal** to the first.

That alone could be faked by a classical pair of coins secretly glued together (both heads or both
tails). Here is what cannot: apply $H\otimes H$ to $|\Phi^+\rangle$, which means measuring both qubits
in the X basis. A short calculation (an exercise below) shows $(H\otimes H)|\Phi^+\rangle = |\Phi^+\rangle$,
so the X-basis results are *also* perfectly correlated. The glued coins, in contrast, become
completely uncorrelated in the X basis. Correlations that persist in every basis are the signature
of entanglement; their extreme form, violating a **Bell inequality**, rules out every
local hidden-variable explanation (see the CHSH game in Aaronson's notes).

:::definition Product and entangled states
A state of two systems A and B is a **product state** if $|\psi\rangle = |a\rangle\otimes|b\rangle$ for
some states $|a\rangle, |b\rangle$. Otherwise it is **entangled**.
:::

For two qubits there is a clean test. Arrange the amplitudes in a $2\times2$ matrix
$M = \begin{pmatrix}\psi_{00}&\psi_{01}\\ \psi_{10}&\psi_{11}\end{pmatrix}$ (that is
`psi.reshape(2, 2)`).

:::theorem Product test for two qubits
$|\psi\rangle$ is a product state if and only if $\det M = \psi_{00}\psi_{11} - \psi_{01}\psi_{10} = 0$,
that is, if and only if $M$ has rank 1.
:::

:::proof
If $|\psi\rangle = |a\rangle|b\rangle$ then $\psi_{ij} = a_ib_j$, so $M = ab^T$ is an outer product, of
rank 1 and determinant $a_0b_0a_1b_1 - a_0b_1a_1b_0 = 0$.
Conversely, if $\det M = 0$ then (as $M \ne 0$) $M$ has rank 1, so all its rows are multiples of
one nonzero row vector: $M = ab^T$ for some vectors $a, b$. Then $\psi_{ij} = a_ib_j$, which says
$|\psi\rangle = (\sum_i a_i|i\rangle)\otimes(\sum_j b_j|j\rangle)$. Normalisation gives
$1 = \sum|a_i|^2|b_j|^2 = \lVert a\rVert^2\lVert b\rVert^2$, so after rescaling $a$ by $c$ and $b$ by
$1/c$ both factors are unit vectors. $\blacksquare$
:::

For $|\Phi^+\rangle$, $M = \frac{1}{\sqrt2}I$ with $\det M = \frac12 \ne 0$: entangled. More
generally, the **singular value decomposition** $M = \sum_k s_k u_kv_k^T$ gives the **Schmidt
decomposition** $|\psi\rangle = \sum_k s_k|u_k\rangle|v_k\rangle$; the number of nonzero singular values
(1 or 2) is the **Schmidt rank**, and the state is entangled exactly when it is 2. The Bell states
have $s_1 = s_2 = 1/\sqrt2$, as entangled as two qubits can be. This generalises to any two
subsystems, which is how entanglement is measured in physics and in tensor-network simulators.

```python run
import numpy as np

def schmidt_coefficients(psi):
    return np.linalg.svd(psi.reshape(2, 2), compute_uv=False)

s = 1 / np.sqrt(2)
for name, psi in [("|0>|+>", np.kron([1, 0], [s, s])),
                  ("Phi+", np.array([s, 0, 0, s])),
                  ("(|00>+|01>+|10>-|11>)/2", np.array([1, 1, 1, -1]) / 2),
                  ("0.99|00> + 0.14|11>", np.array([0.99, 0, 0, np.sqrt(1 - 0.99**2)]))]:
    sv = schmidt_coefficients(psi)
    det = np.linalg.det(psi.reshape(2, 2))
    print(f"{name:26} det={det:+.3f}  Schmidt coeffs={sv.round(3)}  ->",
          "product" if np.isclose(sv[1], 0) else "entangled")
```

:::note Entanglement does not send messages
Measuring qubit 0 of $|\Phi^+\rangle$ changes the description of qubit 1, but whoever holds qubit 1
sees a fair coin whether or not, and however, qubit 0 was measured. Only by comparing results,
which requires ordinary communication, do the correlations appear. You will check this
"no-signalling" property in lesson 5.
:::

## The no-cloning theorem

CNOT seems to copy: $\mathrm{CNOT}|x\rangle|0\rangle = |x\rangle|x\rangle$ for $x = 0, 1$. Can some
cleverer circuit copy *any* state, so that you could make many copies of an unknown qubit and then
learn it by tomography? No.

:::theorem No-cloning
There is no unitary $U$ on two qubits and fixed "blank" state $|e\rangle$ such that
$U(|\psi\rangle|e\rangle) = |\psi\rangle|\psi\rangle$ for every state $|\psi\rangle$. More precisely, if $U$
clones two states $|\psi\rangle$ and $|\phi\rangle$, then they are either orthogonal or the same
state.
:::

:::proof
Suppose $U|\psi\rangle|e\rangle = |\psi\rangle|\psi\rangle$ and $U|\phi\rangle|e\rangle = |\phi\rangle|\phi\rangle$.
Take the inner product of the two left-hand sides and of the two right-hand sides. Unitaries
preserve inner products, and inner products of tensor products multiply, so

$$
\langle\phi|\psi\rangle\langle e|e\rangle = \langle\phi|\psi\rangle\langle\phi|\psi\rangle
\quad\Longrightarrow\quad \langle\phi|\psi\rangle = \langle\phi|\psi\rangle^2 .
$$

So $\langle\phi|\psi\rangle$ is $0$ or $1$: the states are orthogonal, or (both being unit vectors)
identical. A universal cloner would have to clone $|0\rangle$ and $|{+}\rangle$, whose inner product is
$1/\sqrt2$: impossible. $\blacksquare$
:::

There is also a two-line argument from **linearity**: if $U$ cloned $|0\rangle$ and $|1\rangle$, then
$U|{+}\rangle|0\rangle = \frac{1}{\sqrt2}(|00\rangle + |11\rangle)$ by linearity, which is the Bell state,
not the clone $|{+}\rangle|{+}\rangle = \frac12(|00\rangle + |01\rangle + |10\rangle + |11\rangle)$. That is exactly
what CNOT does to $|{+}\rangle|0\rangle$: it **entangles** instead of copying.

No-cloning is not a technical nuisance; it is load-bearing. It is why quantum key distribution is
secure, why quantum error correction must be cleverer than "keep three copies", why you cannot use
entanglement to signal faster than light, and why teleportation (next lesson) must destroy the
original.

:::example A Bell state, step by step in the simulator
**Problem.** Simulate $H$ on qubit 0 then CNOT$_{0\to1}$ on $|00\rangle$, check that the result is
$|\Phi^+\rangle$, then measure qubit 0 and show the effect on qubit 1.

**Plan.** Use `apply_1q` and a controlled-gate routine built on the same reshaping idea: restrict to
the slice where the control axis equals 1 and apply the target gate there. Then measure one qubit
with the partial Born rule.

**Solution.**

1. Start from `state = [1, 0, 0, 0]`.
2. Apply $H$ to qubit 0: amplitudes $(1, 0, 1, 0)/\sqrt2$, i.e. $\frac{1}{\sqrt2}(|00\rangle + |10\rangle)$.
3. Apply CNOT: in the slice $q_0 = 1$, swap the $q_1 = 0$ and $q_1 = 1$ amplitudes: $(1, 0, 0, 1)/\sqrt2$.
4. Measure qubit 0: $P(1) = |\psi_{10}|^2 + |\psi_{11}|^2 = \frac12$; then qubit 1 is certain.

```python run
import numpy as np

def apply_1q(state, U, k, n):
    psi = np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def apply_controlled(state, U, c, t, n):
    """Apply U to qubit t on the part of the state where qubit c is 1."""
    psi = state.reshape([2] * n).copy()
    idx = [slice(None)] * n
    idx[c] = 1
    sub = psi[tuple(idx)]                     # one axis fewer: qubit c removed
    tt = t if t < c else t - 1                # position of the target inside the slice
    sub = np.moveaxis(np.tensordot(U, sub, axes=([1], [tt])), 0, tt)
    psi[tuple(idx)] = sub
    return psi.reshape(-1)

def measure_qubit(state, k, n, rng):
    psi = state.reshape([2] * n)
    p1 = float(np.sum(np.abs(np.take(psi, 1, axis=k)) ** 2))
    b = int(rng.random() < p1)
    out = psi.copy()
    idx = [slice(None)] * n
    idx[k] = 1 - b
    out[tuple(idx)] = 0                       # remove the branch that did not happen
    out = out.reshape(-1)
    return b, out / np.linalg.norm(out)

H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
X = np.array([[0, 1], [1, 0]], dtype=complex)
state = np.array([1, 0, 0, 0], dtype=complex)
state = apply_1q(state, H, 0, 2)
print("after H on q0 :", state.real.round(4))
state = apply_controlled(state, X, 0, 1, 2)
print("after CNOT    :", state.real.round(4), "(Phi+)")

rng = np.random.default_rng(1)
for trial in range(5):
    b0, post = measure_qubit(state, 0, 2, rng)
    b1, _ = measure_qubit(post, 1, 2, rng)
    print(f"trial {trial}: qubit 0 -> {b0}, then qubit 1 -> {b1}")
```

**Check.** The final amplitudes are $(0.7071, 0, 0, 0.7071)$, and in every trial the two results
agree, while each varies from trial to trial, exactly as computed by hand.
:::

:::example Product or entangled?
**Problem.** Decide whether each state is a product state, and if so, factor it:
(1) $\frac12(|00\rangle + |01\rangle + |10\rangle + |11\rangle)$; (2) $\frac12(|00\rangle + |01\rangle + |10\rangle - |11\rangle)$;
(3) $\frac{1}{\sqrt2}(|01\rangle - i|11\rangle)$.

**Plan.** Form $M$ (row = qubit 0, column = qubit 1) and compute $\det M$. If it is zero, read the
factors off a nonzero row and column.

**Solution.**

1. $M = \frac12\begin{pmatrix}1&1\\1&1\end{pmatrix}$, $\det M = 0$: product. Every row is
   $\propto(1, 1)$, so qubit 1 is $|{+}\rangle$; the column is $\propto(1, 1)$, so qubit 0 is $|{+}\rangle$:
   the state is $|{+}\rangle|{+}\rangle$.
2. $M = \frac12\begin{pmatrix}1&1\\1&-1\end{pmatrix}$, $\det M = \frac14(-1 - 1) = -\frac12 \ne 0$:
   **entangled**. (It is CZ applied to $|{+}\rangle|{+}\rangle$: a two-qubit gate made entanglement out of a
   product state.)
3. $M = \frac{1}{\sqrt2}\begin{pmatrix}0&1\\0&-i\end{pmatrix}$, $\det M = 0$: product. The rows are
   multiples of $(0, 1)$, so qubit 1 is $|1\rangle$; the column $(1, -i)/\sqrt2$ gives qubit 0 in
   $|{-i}\rangle$. The state is $|{-i}\rangle|1\rangle$.

**Check.** Multiply back: $|{-i}\rangle|1\rangle = \frac{1}{\sqrt2}(|0\rangle - i|1\rangle)|1\rangle = \frac{1}{\sqrt2}(|01\rangle - i|11\rangle)$. ✓
:::

:::warning Common mistakes
1. **Kronecker order.** `np.kron(a, b)` puts `a` on the left (qubit 0). `np.kron(plus, ket0)` and `np.kron(ket0, plus)` are different states.
2. **Building $2^n\times2^n$ matrices.** Correct but hopeless beyond about 12 qubits. Use the reshape method.
3. **Forgetting `moveaxis` after `tensordot`.** `tensordot` puts the contracted output axis first; without moving it back you silently apply the gate to the wrong qubit (the test "agrees with kron" catches this).
4. **Assuming a Bell state is "either 00 or 11, we just don't know which".** That classical mixture gives *uncorrelated* X-basis outcomes; $|\Phi^+\rangle$ gives perfectly correlated ones.
5. **Not renormalising after a partial measurement.** The surviving amplitudes must be divided by $\sqrt{P(b)}$.
6. **Concluding that CNOT copies.** It copies basis states only; on superpositions it entangles.
:::

:::quiz Quick check
- q: 'In this course''s convention (qubit 0 leftmost), at which index of a 3-qubit state vector is the amplitude of $|011\rangle$?'
  options: ['1', '3', '6', '0']
  answer: B
  solution: |
    1. Qubit 0 is the most significant bit, so $|q_0q_1q_2\rangle$ is index $4q_0 + 2q_1 + q_2$.
    2. $|011\rangle$: $4\cdot0 + 2\cdot1 + 1 = 3$. **B**.
    3. Index 6 would be $|110\rangle$, the answer in the opposite (little-endian) convention, which reverses the bit string.
- q: 'Which states are entangled? Select all that apply.'
  type: multi
  options:
    - '$\frac{1}{\sqrt2}(|01\rangle + |10\rangle)$'
    - '$\frac{1}{\sqrt2}(|00\rangle + |01\rangle)$'
    - '$\frac12(|00\rangle - |01\rangle - |10\rangle + |11\rangle)$'
    - '$\frac{1}{\sqrt3}(|00\rangle + |01\rangle + |11\rangle)$'
  answer: [A, D]
  solution: |
    1. Compute $\det M = \psi_{00}\psi_{11} - \psi_{01}\psi_{10}$.
    2. A: $0\cdot0 - \frac12 = -\frac12 \ne 0$: entangled (it is $|\Psi^+\rangle$).
    3. B: $\frac{1}{\sqrt2}\cdot0 - \frac{1}{\sqrt2}\cdot0 = 0$: product, $|0\rangle|{+}\rangle$.
    4. C: $\frac14(1\cdot1 - (-1)(-1)) = 0$: product, $|{-}\rangle|{-}\rangle$.
    5. D: $\frac13(1\cdot1 - 1\cdot0) = \frac13 \ne 0$: entangled, even though it is not a Bell state.
    6. Correct set: **A and D**.
- q: 'What does CNOT (control qubit 0, target qubit 1) do to $|{+}\rangle|0\rangle$?'
  options: ['$|{+}\rangle|{+}\rangle$', '$|{+}\rangle|0\rangle$ (no change)', '$\frac{1}{\sqrt2}(|00\rangle + |11\rangle)$', '$\frac{1}{\sqrt2}(|00\rangle + |10\rangle)$']
  answer: C
  solution: |
    1. $|{+}\rangle|0\rangle = \frac{1}{\sqrt2}(|00\rangle + |10\rangle)$.
    2. CNOT leaves $|00\rangle$ alone and maps $|10\rangle \to |11\rangle$.
    3. Result: $\frac{1}{\sqrt2}(|00\rangle + |11\rangle) = |\Phi^+\rangle$. **C**.
    4. A would be a successful clone, which no-cloning forbids; D is the input state itself, written out.
- q: 'Which statements follow from the no-cloning theorem? Select all that apply.'
  type: multi
  options:
    - 'No circuit can copy an unknown state $|\psi\rangle$ onto a blank qubit.'
    - 'No circuit can copy the basis states $|0\rangle$ and $|1\rangle$.'
    - 'A device that copies both $|0\rangle$ and $|{+}\rangle$ cannot exist.'
    - 'Classical bits cannot be copied.'
  answer: [A, C]
  solution: |
    1. A: this is the theorem's main statement.
    2. B is false: CNOT copies $|0\rangle$ and $|1\rangle$ onto a blank $|0\rangle$. Orthogonal states can be cloned.
    3. C: $\langle 0|{+}\rangle = 1/\sqrt2$ is neither 0 nor 1, so by the theorem no unitary clones both.
    4. D is false: classical bits are basis states and copy freely (that is fan-out in ordinary circuits).
    5. Correct set: **A and C**.
:::

## Exercises

:::exercise [easy] Tensor products by hand
Write out all four amplitudes (in the order $|00\rangle, |01\rangle, |10\rangle, |11\rangle$) of
1. $|{+}\rangle\otimes|1\rangle$;
2. $(X\otimes H)|00\rangle$;
3. $(H\otimes H)|11\rangle$.

:::solution
1. $\frac{1}{\sqrt2}(|0\rangle + |1\rangle)|1\rangle = \frac{1}{\sqrt2}(|01\rangle + |11\rangle)$: amplitudes $(0, \frac{1}{\sqrt2}, 0, \frac{1}{\sqrt2})$.
2. $(X|0\rangle)\otimes(H|0\rangle) = |1\rangle|{+}\rangle = \frac{1}{\sqrt2}(|10\rangle + |11\rangle)$: $(0, 0, \frac{1}{\sqrt2}, \frac{1}{\sqrt2})$.
3. $|{-}\rangle|{-}\rangle = \frac12(|0\rangle - |1\rangle)(|0\rangle - |1\rangle) = \frac12(|00\rangle - |01\rangle - |10\rangle + |11\rangle)$:
   $(\frac12, -\frac12, -\frac12, \frac12)$. The sign of $|x_0x_1\rangle$ is $(-1)^{x_0 + x_1}$, a pattern you will meet again in lesson 6.

In each case the gate acts on each factor separately because $(A\otimes B)(|a\rangle|b\rangle) = A|a\rangle\otimes B|b\rangle$.
:::
:::

:::exercise [easy] Basis states from bit strings
Write `basis_state(bits)` that returns the state vector for a bit string such as `"101"`, with
qubit 0 the leftmost character. Do it **without** `np.kron`: compute the index directly.

```python starter
import numpy as np

def basis_state(bits):
    # your code here
    pass
```
```python tests
import numpy as np
v = basis_state("101")
assert v.shape == (8,), "3 qubits need 8 amplitudes"
assert v[5] == 1 and np.count_nonzero(v) == 1, "|101> is index 5"
assert np.argmax(basis_state("0001")) == 1
assert np.argmax(basis_state("1000")) == 8
assert np.allclose(basis_state("10"), np.kron([0, 1], [1, 0]))
assert np.iscomplexobj(basis_state("1")), "use a complex dtype"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def basis_state(bits):
    n = len(bits)
    v = np.zeros(2 ** n, dtype=complex)
    v[int(bits, 2)] = 1
    return v
```
`int("101", 2)` reads the string as a binary number with the leftmost character most significant,
which is exactly our ordering convention, so it gives index 5 directly. Building the vector with
repeated `np.kron` would produce the same thing in $O(2^n)$ time with many temporary arrays.
:::
:::

:::exercise [medium] A one-qubit gate on qubit k
Write `apply_1q(state, U, k, n)` that applies the $2\times2$ matrix `U` to qubit `k` of the
`n`-qubit `state`, **without** building any matrix bigger than $2\times2$.

```python starter
import numpy as np

def apply_1q(state, U, k, n):
    # your code here
    pass
```
```python tests
import numpy as np
from functools import reduce
rng = np.random.default_rng(5)
I2 = np.eye(2)
for n in (1, 2, 3, 4):
    v = rng.normal(size=2**n) + 1j * rng.normal(size=2**n); v /= np.linalg.norm(v)
    U = np.linalg.qr(rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2)))[0]
    for k in range(n):
        mats = [I2] * n; mats[k] = U
        big = reduce(np.kron, mats)
        out = apply_1q(v, U, k, n)
        assert out.shape == (2**n,), "return a flat vector"
        assert np.allclose(out, big @ v), f"wrong result for n={n}, k={k}"
X = np.array([[0, 1], [1, 0]])
e = np.zeros(8); e[0] = 1
assert np.argmax(apply_1q(e, X, 2, 3)) == 1, "X on qubit 2 (rightmost) of |000> gives |001>"
print("All tests passed!")
```

:::hint
`psi = state.reshape([2] * n)`, then `np.tensordot(U, psi, axes=([1], [k]))`, then
`np.moveaxis(..., 0, k)`, then flatten. Or: `np.einsum` with an index string built for $n$ axes.
:::

:::solution
```python
import numpy as np

def apply_1q(state, U, k, n):
    psi = np.asarray(state, dtype=complex).reshape([2] * n)
    psi = np.tensordot(U, psi, axes=([1], [k]))   # contract U's input index with axis k
    psi = np.moveaxis(psi, 0, k)                  # the output index lands first; put it back
    return psi.reshape(-1)
```
Reshaping in C order makes axis $k$ the $k$-th bit from the left, i.e. qubit $k$ in our convention.
`tensordot` computes $\sum_{q_k}U_{q'q_k}\psi_{\dots q_k\dots}$ for all other indices at once, which
is the action of $I\otimes\cdots\otimes U\otimes\cdots\otimes I$, in $O(2^n)$ operations instead of
the $O(4^n)$ of a dense matrix-vector product.
:::
:::

:::exercise [medium] Product or entangled?
Write `is_product(psi, tol=1e-9)` for **two-qubit** states, returning `True` for product states and
`False` for entangled ones.

```python starter
import numpy as np

def is_product(psi, tol=1e-9):
    # your code here
    pass
```
```python tests
import numpy as np
s = 1 / np.sqrt(2)
assert not is_product(np.array([s, 0, 0, s])), "Phi+ is entangled"
assert not is_product(np.array([0, s, -s, 0])), "Psi- is entangled"
assert is_product(np.kron([s, s], [0.6, 0.8j]))
assert is_product(np.array([1, 1, 1, 1]) / 2)
assert not is_product(np.array([1, 1, 1, -1]) / 2)
assert is_product(np.array([0, s, 0, -1j * s]))
assert not is_product(np.array([1, 1, 0, 1]) / np.sqrt(3))
rng = np.random.default_rng(2)
for _ in range(20):
    a = rng.normal(size=2) + 1j * rng.normal(size=2); a /= np.linalg.norm(a)
    b = rng.normal(size=2) + 1j * rng.normal(size=2); b /= np.linalg.norm(b)
    assert is_product(np.kron(a, b))
print("All tests passed!")
```

:::solution
```python
import numpy as np

def is_product(psi, tol=1e-9):
    M = np.asarray(psi, dtype=complex).reshape(2, 2)
    return abs(np.linalg.det(M)) < tol
```
By the product-test theorem, a two-qubit state factors exactly when its amplitude matrix has rank 1,
i.e. zero determinant. An equivalent and more general test is that the second singular value
(second Schmidt coefficient) is zero, `np.linalg.svd(M, compute_uv=False)[1] < tol`, which extends to
splitting any number of qubits into two groups. Note $|\det M| = s_1s_2$, so for normalised states
$|\det M| \le \frac12$, with equality for maximally entangled states such as the Bell states.
:::
:::

:::exercise [medium] All four Bell states
Show that the circuit "$H$ on qubit 0, then CNOT$_{0\to1}$" maps $|xy\rangle$ to
$\frac{1}{\sqrt2}\big(|0\,y\rangle + (-1)^x|1\,\bar y\rangle\big)$, where $\bar y = 1 - y$. List the four
outputs, and prove they are orthonormal.

:::solution
1. $H|x\rangle = \frac{1}{\sqrt2}(|0\rangle + (-1)^x|1\rangle)$, so $(H\otimes I)|xy\rangle = \frac{1}{\sqrt2}(|0y\rangle + (-1)^x|1y\rangle)$.
2. CNOT leaves $|0y\rangle$ alone and maps $|1y\rangle \to |1\bar y\rangle$, giving $\frac{1}{\sqrt2}(|0y\rangle + (-1)^x|1\bar y\rangle)$.
3. The four outputs: $|00\rangle \to \frac{|00\rangle + |11\rangle}{\sqrt2} = |\Phi^+\rangle$, $|01\rangle \to \frac{|01\rangle + |10\rangle}{\sqrt2} = |\Psi^+\rangle$,
   $|10\rangle \to \frac{|00\rangle - |11\rangle}{\sqrt2} = |\Phi^-\rangle$, $|11\rangle \to \frac{|01\rangle - |10\rangle}{\sqrt2} = |\Psi^-\rangle$.
4. Orthonormality, the quick way: the circuit is a product of unitaries, hence unitary, and unitaries
   map orthonormal bases to orthonormal bases. The direct way: $|\Phi^\pm\rangle$ live on
   $\{|00\rangle, |11\rangle\}$ and $|\Psi^\pm\rangle$ on $\{|01\rangle, |10\rangle\}$, so states from different
   pairs share no basis vector; within a pair, $\langle\Phi^+|\Phi^-\rangle = \frac12(1 - 1) = 0$, and each
   has norm $\frac12 + \frac12 = 1$.

Running the circuit **backwards** (CNOT, then $H$) maps each Bell state to a distinct basis state:
this **Bell measurement** is the key step of both protocols in lesson 5.
:::
:::

:::exercise [hard] Controlled gates on any pair of qubits
Write `apply_controlled(state, U, c, t, n)` that applies the one-qubit gate `U` to qubit `t`
whenever qubit `c` is 1 ($c \ne t$), for an `n`-qubit `state`, without building big matrices.

```python starter
import numpy as np

def apply_controlled(state, U, c, t, n):
    # your code here
    pass
```
```python tests
import numpy as np
from functools import reduce
P0 = np.diag([1, 0]); P1 = np.diag([0, 1]); I2 = np.eye(2)
def dense(U, c, t, n):
    a = [I2] * n; a[c] = P0
    b = [I2] * n; b[c] = P1; b[t] = U
    return reduce(np.kron, a) + reduce(np.kron, b)
X = np.array([[0, 1], [1, 0]])
CNOT = np.array([[1,0,0,0],[0,1,0,0],[0,0,0,1],[0,0,1,0]])
v = np.array([0.1, 0.2, 0.3, 0.4j]); v = v / np.linalg.norm(v)
assert np.allclose(apply_controlled(v, X, 0, 1, 2), CNOT @ v), "CNOT 0->1"
rng = np.random.default_rng(9)
for n in (2, 3, 4):
    psi = rng.normal(size=2**n) + 1j * rng.normal(size=2**n); psi /= np.linalg.norm(psi)
    U = np.linalg.qr(rng.normal(size=(2, 2)) + 1j * rng.normal(size=(2, 2)))[0]
    for c in range(n):
        for t in range(n):
            if c != t:
                assert np.allclose(apply_controlled(psi, U, c, t, n), dense(U, c, t, n) @ psi), f"n={n} c={c} t={t}"
assert np.allclose(v, np.array([0.1, 0.2, 0.3, 0.4j]) / np.linalg.norm([0.1, 0.2, 0.3, 0.4])), "do not modify the input"
print("All tests passed!")
```

:::hint
Reshape to $n$ axes and **copy**. Index with `slice(None)` everywhere except `1` on axis `c`: that
view has $n-1$ axes, and the target is at position `t` if `t < c`, otherwise `t - 1`. Apply the
one-qubit gate there (tensordot plus moveaxis) and write the result back into the view.
:::

:::solution
```python
import numpy as np

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)   # np.array makes a copy
    idx = [slice(None)] * n
    idx[c] = 1                                  # the half of the state where control = 1
    sub = psi[tuple(idx)]
    tt = t if t < c else t - 1                  # target's axis after removing axis c
    sub = np.moveaxis(np.tensordot(U, sub, axes=([1], [tt])), 0, tt)
    psi[tuple(idx)] = sub
    return psi.reshape(-1)
```
$CU = |0\rangle\langle0|_c\otimes I + |1\rangle\langle1|_c\otimes U_t$: the control-0 half of the amplitudes
is untouched and the control-1 half gets $U$ on the target. Indexing axis $c$ with the integer 1
selects exactly that half (and drops the axis, hence the `tt` shift). Copying first matters: without
the copy you would overwrite the caller's array. The same pattern with several fixed indices gives
Toffoli and other multi-controlled gates.
:::
:::

:::exercise [hard] Measuring one qubit
Write `measure_qubit(state, k, n, rng)` that measures qubit `k` of an `n`-qubit state in the
computational basis, returning `(bit, new_state)` with the new state collapsed and normalised.
Use `rng.random()` once to decide the outcome: outcome 1 if `rng.random() < P(1)`.

```python starter
import numpy as np

def measure_qubit(state, k, n, rng):
    # your code here
    pass
```
```python tests
import numpy as np
s = 1 / np.sqrt(2)
bell = np.array([s, 0, 0, s])
rng = np.random.default_rng(0)
seen = set()
for _ in range(40):
    b, post = measure_qubit(bell, 0, 2, rng)
    assert np.isclose(np.linalg.norm(post), 1), "renormalise the collapsed state"
    assert np.allclose(post, [1, 0, 0, 0]) if b == 0 else np.allclose(post, [0, 0, 0, 1])
    seen.add(b)
assert seen == {0, 1}, "both outcomes should occur for a Bell state"
prod = np.kron([0.6, 0.8], [s, -s])               # qubit 1 is |->, unaffected by measuring qubit 0
b, post = measure_qubit(prod, 0, 2, np.random.default_rng(3))
expected = np.kron([1, 0] if b == 0 else [0, 1], [s, -s])
assert np.allclose(post, expected)
ghz = np.zeros(8); ghz[0] = ghz[7] = s
b, post = measure_qubit(ghz, 2, 3, np.random.default_rng(4))
assert np.allclose(post, np.eye(8)[7 * b]), "measuring any qubit of GHZ fixes all three"
w = np.array([0, 1, 1, 0, 1, 0, 0, 0]) / np.sqrt(3)
ones = sum(measure_qubit(w, 1, 3, np.random.default_rng(i))[0] for i in range(3000))
assert abs(ones / 3000 - 1/3) < 0.04, "P(qubit 1 = 1) for the W state is 1/3"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def measure_qubit(state, k, n, rng):
    psi = np.asarray(state, dtype=complex).reshape([2] * n)
    p1 = float(np.sum(np.abs(np.take(psi, 1, axis=k)) ** 2))
    b = int(rng.random() < p1)
    out = psi.copy()
    idx = [slice(None)] * n
    idx[k] = 1 - b
    out[tuple(idx)] = 0                      # delete the branch that did not occur
    out = out.reshape(-1)
    return b, out / np.linalg.norm(out)
```
1. $P(q_k = 1)$ is the total probability of all basis states whose bit $k$ is 1: `np.take(psi, 1, axis=k)` selects them.
2. Collapse keeps only the amplitudes consistent with the outcome (the projector $|b\rangle\langle b|$ on qubit $k$) and divides by $\sqrt{P(b)}$ to renormalise.
3. For a product state the other qubits are untouched; for GHZ, $\frac{1}{\sqrt2}(|000\rangle + |111\rangle)$, one measurement fixes them all; for the W state $\frac{1}{\sqrt3}(|001\rangle + |010\rangle + |100\rangle)$ the probability is $\frac13$ and the remaining two qubits are left entangled after outcome 0.
:::
:::

:::exercise [hard] Correlated in every basis
1. Show that $(H\otimes H)|\Phi^+\rangle = |\Phi^+\rangle$, so measuring both qubits of $|\Phi^+\rangle$ in the
   X basis gives perfectly correlated outcomes.
2. Now consider a classical source that with probability $\frac12$ emits $|00\rangle$ and with probability
   $\frac12$ emits $|11\rangle$. Show that if both qubits are measured in the X basis, the two outcomes
   are independent fair coins.
3. More generally, show that $(U\otimes U^*)|\Phi^+\rangle = |\Phi^+\rangle$ for every unitary $U$, where
   $U^*$ is the entrywise complex conjugate.

:::hint
For part 3, write $|\Phi^+\rangle = \frac{1}{\sqrt2}\sum_i|i\rangle|i\rangle$ and use the amplitude matrix:
$(A\otimes B)$ maps the amplitude matrix $M$ to $AMB^T$.
:::

:::solution
1. $(H\otimes H)\frac{1}{\sqrt2}(|00\rangle + |11\rangle) = \frac{1}{\sqrt2}(|{+}{+}\rangle + |{-}{-}\rangle)$.
   Expand: $|{+}{+}\rangle = \frac12(|00\rangle + |01\rangle + |10\rangle + |11\rangle)$ and
   $|{-}{-}\rangle = \frac12(|00\rangle - |01\rangle - |10\rangle + |11\rangle)$; their sum is $|00\rangle + |11\rangle$. So the
   result is $\frac{1}{\sqrt2}(|00\rangle + |11\rangle) = |\Phi^+\rangle$: after the Hadamards the outcomes
   are 00 or 11 only.
2. Emitted $|00\rangle$: applying $H\otimes H$ gives $|{+}{+}\rangle$, all four outcomes with probability $\frac14$.
   Emitted $|11\rangle$: $|{-}{-}\rangle$, again all four with probability $\frac14$. Averaging, each of
   00, 01, 10, 11 has probability $\frac14$: independent fair coins, no correlation.
3. For a two-qubit state with amplitude matrix $M$ (so $\psi_{ij} = M_{ij}$),
   $[(A\otimes B)\psi]_{ij} = \sum_{kl}A_{ik}B_{jl}M_{kl} = (AMB^T)_{ij}$. For $|\Phi^+\rangle$, $M = I/\sqrt2$, so
   $(U\otimes U^*)$ gives $\frac{1}{\sqrt2}UU^{*T} = \frac{1}{\sqrt2}UU^\dagger = \frac{1}{\sqrt2}I$. Unchanged. $\blacksquare$

Since $H$ is real ($H^* = H$), part 1 is a special case. Part 3 says: whatever basis Alice measures in,
there is a matching basis for Bob in which his result equals hers. Classical shared randomness can be
perfectly correlated in one basis only. This basis-independence is what Bell-inequality experiments
test, and it is what teleportation will exploit.
:::
:::

:::summary
- $n$ qubits live in $\mathbb{C}^{2^n}$, built with the **tensor product**; `np.kron` implements it. In this course **qubit 0 is leftmost and most significant**; libraries may differ.
- Apply a one-qubit gate to qubit $k$ by reshaping to $(2,)^n$, `tensordot` on axis $k$, and `moveaxis`: $O(2^n)$ work, no big matrices.
- **CNOT** flips the target when the control is 1; controlled-$U = |0\rangle\langle0|\otimes I + |1\rangle\langle1|\otimes U$. One-qubit gates plus CNOT are universal.
- $H$ then CNOT turns $|00\rangle, |01\rangle, |10\rangle, |11\rangle$ into the four **Bell states**, which are perfectly correlated in every basis.
- Measuring one qubit: probability is the sum of $|\text{amplitude}|^2$ over consistent basis states; then keep those amplitudes and renormalise.
- A two-qubit state is a **product** iff its amplitude matrix has rank 1 ($\det = 0$); otherwise it is **entangled**. The SVD gives the Schmidt decomposition.
- **No-cloning**: a unitary that copies $|\psi\rangle$ and $|\phi\rangle$ forces $\langle\phi|\psi\rangle \in \{0, 1\}$. CNOT copies basis states but entangles superpositions.
:::
