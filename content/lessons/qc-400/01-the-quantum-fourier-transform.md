---
title: "The quantum Fourier transform"
minutes: 95
objectives:
  - "Define the quantum Fourier transform as the unitary discrete Fourier transform on $2^n$ amplitudes and relate it to NumPy's FFT"
  - "Derive the product formula for the QFT of a basis state using binary fractions"
  - "Build the QFT circuit from Hadamards, controlled phase rotations and swaps, and count its $O(n^2)$ gates"
  - "Predict the output distribution when the QFT acts on a periodic state (Fourier sampling)"
  - "Explain why the approximate QFT needs only $O(n\\log n)$ gates and bound its error"
---

The fast Fourier transform of a list of $N = 2^{30}$ numbers (about a billion) takes a laptop
some tens of seconds and about $N\log_2 N \approx 3\times10^{10}$ arithmetic operations. A quantum computer
can apply the same Fourier transform to the $2^{30}$ amplitudes of a 30-qubit register with about
**465 gates**. That sounds like an exponential speedup for one of the most used algorithms in science,
and in a precise sense it is. But there is a catch: the answer lives in amplitudes you cannot read
out. The art of quantum algorithms, from phase estimation to Shor's factoring algorithm, is to
arrange things so that one measurement after the quantum Fourier transform tells you something
valuable. This lesson builds the transform, derives its circuit, and shows exactly what a measurement
after it reveals.

Throughout, we keep the conventions of qc-300: qubit 0 is the leftmost tensor factor and the most
significant bit, so $|q_0q_1\cdots q_{n-1}\rangle$ is basis vector number $\sum_k q_k2^{n-1-k}$.

## The Fourier transform as a unitary

:::definition Quantum Fourier transform
For $N = 2^n$ and $\omega_N = e^{2\pi i/N}$, the **quantum Fourier transform** (QFT) on $n$ qubits is the
linear map defined on basis states by
$$
F_N|j\rangle = \frac{1}{\sqrt N}\sum_{k=0}^{N-1}\omega_N^{jk}\,|k\rangle , \qquad j = 0, 1, \dots, N-1 .
$$
On a general state it transforms the amplitudes: $\sum_j x_j|j\rangle \mapsto \sum_k y_k|k\rangle$ with
$y_k = \frac{1}{\sqrt N}\sum_j \omega_N^{jk}x_j$.
:::

The matrix of $F_N$ has entries $(F_N)_{kj} = \omega_N^{jk}/\sqrt N$. For one qubit, $\omega_2 = -1$ and
$F_2 = \frac{1}{\sqrt2}\begin{pmatrix}1&1\\1&-1\end{pmatrix} = H$: the Hadamard gate is the smallest
Fourier transform. For two qubits, $\omega_4 = i$:
$$
F_4 = \frac12\begin{pmatrix}1&1&1&1\\1&i&-1&-i\\1&-1&1&-1\\1&-i&-1&i\end{pmatrix}.
$$

**Unitarity.** Column $j$ of $F_N$ is the vector $v_j$ with components $\omega_N^{jk}/\sqrt N$. The inner product of
two columns is a geometric series:
$$
\langle v_j|v_{j'}\rangle = \frac1N\sum_{k=0}^{N-1}\omega_N^{(j'-j)k}
= \begin{cases}1 & j = j',\\[2pt] \dfrac1N\,\dfrac{1-\omega_N^{(j'-j)N}}{1-\omega_N^{j'-j}} = 0 & j\neq j',\end{cases}
$$
because $\omega_N^{N} = 1$ while $\omega_N^{j'-j}\neq1$ for $0 < |j'-j| < N$. So the columns are orthonormal and
$F_N^\dagger F_N = I$. This identity, "a sum of all the $N$-th roots of unity raised to a non-zero power vanishes",
is the single most useful fact in this module; you will meet it again in phase estimation and Shor's algorithm.

:::warning Sign conventions
Physicists' QFT uses $e^{+2\pi ijk/N}$; NumPy's `np.fft.fft` uses $e^{-2\pi ijk/N}$ and no normalisation.
So $F_N x$ equals `np.fft.ifft(x) * np.sqrt(N)` (the inverse FFT has the $+$ sign and a factor $1/N$).
Mixing the two up gives you $F_N^\dagger$ instead of $F_N$, which in phase estimation flips the sign of
every phase you estimate.
:::

```python run
import numpy as np

def qft_matrix(n):
    N = 2 ** n
    j, k = np.meshgrid(np.arange(N), np.arange(N))      # k = row, j = column
    return np.exp(2j * np.pi * j * k / N) / np.sqrt(N)

F4 = qft_matrix(2)
print("F_4 * 2 =\n", (2 * F4).round(3))
for n in range(1, 6):
    F = qft_matrix(n)
    print(f"n={n}: unitary? {np.allclose(F.conj().T @ F, np.eye(2**n))}")

# Relation to NumPy's FFT
rng = np.random.default_rng(1)
x = rng.normal(size=16) + 1j * rng.normal(size=16); x /= np.linalg.norm(x)
print("F x == sqrt(N) * ifft(x)?", np.allclose(qft_matrix(4) @ x, np.sqrt(16) * np.fft.ifft(x)))
print("F x == fft(x)/sqrt(N)?   ", np.allclose(qft_matrix(4) @ x, np.fft.fft(x) / 4), "(wrong sign convention)")
```

## The product formula

The QFT of a basis state is not entangled. This surprising fact is what makes a short circuit possible.
To see it, write $j$ in binary as $j = j_1j_2\cdots j_n$ (so $j = \sum_{l} j_l2^{n-l}$, with $j_1$ the most significant
bit, held by qubit 0) and introduce the **binary fraction**
$$
0.j_lj_{l+1}\cdots j_m = \frac{j_l}{2} + \frac{j_{l+1}}{4} + \cdots + \frac{j_m}{2^{m-l+1}} .
$$

Write $k = \sum_{l=1}^n k_l2^{n-l}$ too. Then $k/N = \sum_l k_l2^{-l}$ and the sum over $k$ factorises:
$$
F_N|j\rangle = \frac{1}{2^{n/2}}\sum_{k_1=0}^1\cdots\sum_{k_n=0}^1 e^{2\pi i j\sum_l k_l2^{-l}}|k_1\cdots k_n\rangle
= \frac{1}{2^{n/2}}\bigotimes_{l=1}^n\Big(\sum_{k_l=0}^{1}e^{2\pi i jk_l2^{-l}}|k_l\rangle\Big)
= \bigotimes_{l=1}^n\frac{|0\rangle + e^{2\pi i j2^{-l}}|1\rangle}{\sqrt2}.
$$
Now look at the phase $e^{2\pi ij2^{-l}}$. Multiplying $j$ by $2^{-l}$ shifts the binary point $l$ places left:
$j2^{-l} = j_1\cdots j_{n-l}\,.\,j_{n-l+1}\cdots j_n$. The integer part contributes $e^{2\pi i\cdot\text{integer}} = 1$, so only the
fractional part survives:

:::theorem Product formula for the QFT
$$
F_N|j_1\cdots j_n\rangle = \frac{\big(|0\rangle + e^{2\pi i\,0.j_n}|1\rangle\big)\big(|0\rangle + e^{2\pi i\,0.j_{n-1}j_n}|1\rangle\big)\cdots\big(|0\rangle + e^{2\pi i\,0.j_1j_2\cdots j_n}|1\rangle\big)}{2^{n/2}} .
$$
Output qubit $l$ (counting from 1) carries the phase $e^{2\pi i\,0.j_{n-l+1}\cdots j_n}$: the **first** output qubit depends only on the
**last** input bit, and the last output qubit depends on all of them.
:::

Each factor is a state on the equator of the Bloch sphere. The first output qubit is $|+\rangle$ or $|-\rangle$
depending on whether $j$ is even or odd ($e^{2\pi i\,0.j_n} = (-1)^{j_n}$). The second rotates by a quarter
turn per unit of $j \bmod 4$, and so on: output qubit $l$ is a "clock hand" that turns once every $2^l$ steps of $j$.
That is the quantum version of the fact that the Fourier transform decomposes a signal into frequencies.

```python run
import numpy as np

def qft_matrix(n):
    N = 2 ** n
    j, k = np.meshgrid(np.arange(N), np.arange(N))
    return np.exp(2j * np.pi * j * k / N) / np.sqrt(N)

def qft_product(j, n):
    """QFT|j> built from the product formula, one qubit at a time."""
    bits = [(j >> (n - 1 - m)) & 1 for m in range(n)]       # j_1 ... j_n
    state = np.array([1], dtype=complex)
    for l in range(1, n + 1):
        frac = sum(bits[m] / 2 ** (m - (n - l) + 1) for m in range(n - l, n))   # 0.j_{n-l+1}...j_n
        qubit = np.array([1, np.exp(2j * np.pi * frac)]) / np.sqrt(2)
        state = np.kron(state, qubit)
    return state

n = 4
F = qft_matrix(n)
print("product formula matches every column of F_16:",
      all(np.allclose(qft_product(j, n), F[:, j]) for j in range(2 ** n)))
j = 11
print(f"j = {j} = {j:04b}; phases of the four output qubits (in turns):")
for l in range(1, n + 1):
    print(f"  qubit {l}: 0.{format(j, '04b')[n-l:]} (binary) = {(j % 2**l) / 2**l}")
```

:::example QFT of $|5\rangle$ on three qubits
**Problem.** Write $F_8|101\rangle$ as a product state, and check one amplitude against the definition.

**Plan.** Use the product formula with $j_1j_2j_3 = 101$.

**Solution.**

1. The three binary fractions are $0.j_3 = 0.1_2 = \tfrac12$, $0.j_2j_3 = 0.01_2 = \tfrac14$, and $0.j_1j_2j_3 = 0.101_2 = \tfrac58$.
2. So
$$
F_8|101\rangle = \frac{1}{2\sqrt2}\big(|0\rangle - |1\rangle\big)\big(|0\rangle + i|1\rangle\big)\big(|0\rangle + e^{5\pi i/4}|1\rangle\big).
$$
3. Check the amplitude of $|k\rangle = |111\rangle = |7\rangle$. From the product it is $\frac{1}{2\sqrt2}\cdot(-1)\cdot i\cdot e^{5\pi i/4}$.
   Since $-1 = e^{i\pi}$ and $i = e^{i\pi/2}$, this is $\frac{1}{2\sqrt2}e^{i(\pi+\pi/2+5\pi/4)} = \frac{1}{2\sqrt2}e^{11\pi i/4}$.
4. From the definition it is $\frac{1}{\sqrt8}\omega_8^{5\cdot7} = \frac{1}{2\sqrt2}e^{2\pi i\cdot35/8} = \frac{1}{2\sqrt2}e^{35\pi i/4}$.

**Check.** $35\pi/4 - 11\pi/4 = 6\pi$, a whole number of turns, so the two agree.
:::

## The circuit

The product formula tells you what each output qubit must be; now you need gates that produce it.
Define the controlled phase rotation
$$
R_k = \begin{pmatrix}1&0\\0&e^{2\pi i/2^k}\end{pmatrix}, \qquad R_1 = Z,\; R_2 = S,\; R_3 = T .
$$
A controlled-$R_k$ is the diagonal gate $\mathrm{diag}(1,1,1,e^{2\pi i/2^k})$: it is symmetric in its two
qubits (it only multiplies the $|11\rangle$ amplitude), so "control" and "target" are interchangeable.

Work on the input $|j_1j_2\cdots j_n\rangle$:

1. Apply $H$ to qubit 1. Since $H|j_1\rangle = (|0\rangle + e^{2\pi i\,0.j_1}|1\rangle)/\sqrt2$, it carries the phase $0.j_1$.
2. Apply controlled-$R_2$ from qubit 2 to qubit 1. If $j_2 = 1$ it adds $2\pi/4$ to the phase of $|1\rangle$: the phase is now $0.j_1j_2$.
3. Continue with controlled-$R_3$ from qubit 3, ..., controlled-$R_n$ from qubit $n$. Qubit 1 is now
   $(|0\rangle + e^{2\pi i\,0.j_1j_2\cdots j_n}|1\rangle)/\sqrt2$, which is the **last** factor of the product formula.
4. Repeat on qubit 2: $H$, then controlled-$R_2,\dots,R_{n-1}$ from qubits $3,\dots,n$. It becomes $(|0\rangle + e^{2\pi i\,0.j_2\cdots j_n}|1\rangle)/\sqrt2$.
   This only works because qubit 2 still holds $j_2$: step 2 used it as a control, which does not change it.
5. Continue down to qubit $n$, which receives only an $H$: $(|0\rangle + e^{2\pi i\,0.j_n}|1\rangle)/\sqrt2$.
6. The factors are now in reverse order. Finish with $\lfloor n/2\rfloor$ SWAP gates exchanging qubits $l$ and $n+1-l$.

```text
 q0 ─[H]─[R2]─[R3]────────────────────────────x──
          │    │                              │
 q1 ──────●────┼───[H]─[R2]───────────────────┼──     (n = 3)
               │         │                    │
 q2 ───────────●─────────●───[H]──────────────x──
```

Counting gates: $n$ Hadamards, $(n-1)+(n-2)+\dots+1 = n(n-1)/2$ controlled rotations, and $\lfloor n/2\rfloor$
swaps (each three CNOTs). That is $\Theta(n^2)$ gates, against $\Theta(n2^n)$ operations for the classical FFT on
the same $2^n$ numbers. For $n = 30$ there are $30 + 435 = 465$ gates before the swaps, the number in the
hook. In practice the swaps are usually dropped and the subsequent circuit simply relabels its qubits.

The simulator below extends the reshape trick from qc-300: a one-qubit gate contracts one axis of the
$(2,2,\dots,2)$ tensor, a controlled phase multiplies the slice where both qubits are 1, and a swap
exchanges two axes. Each costs $O(2^n)$.

```python run
import numpy as np

def qft_matrix(n):
    N = 2 ** n
    j, k = np.meshgrid(np.arange(N), np.arange(N))
    return np.exp(2j * np.pi * j * k / N) / np.sqrt(N)

H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)

def apply_1q(psi, U, q):            # psi has shape (2,)*n
    return np.moveaxis(np.tensordot(U, psi, axes=([1], [q])), 0, q)

def apply_cphase(psi, a, b, phi):    # multiply amplitudes with q_a = q_b = 1 by e^{i phi}
    psi = psi.copy()
    idx = [slice(None)] * psi.ndim
    idx[a] = 1; idx[b] = 1
    psi[tuple(idx)] *= np.exp(1j * phi)
    return psi

def apply_swap(psi, a, b):
    return np.swapaxes(psi, a, b)

def qft_circuit(state, n, swaps=True):
    psi = state.reshape([2] * n).astype(complex)
    gates = 0
    for t in range(n):                       # target qubit t (t = 0 is "qubit 1")
        psi = apply_1q(psi, H, t); gates += 1
        for c in range(t + 1, n):            # controlled-R_k with k = c - t + 1
            k = c - t + 1
            psi = apply_cphase(psi, c, t, 2 * np.pi / 2 ** k); gates += 1
    if swaps:
        for q in range(n // 2):
            psi = apply_swap(psi, q, n - 1 - q); gates += 1
    return psi.reshape(-1), gates

rng = np.random.default_rng(7)
for n in range(1, 8):
    x = rng.normal(size=2**n) + 1j * rng.normal(size=2**n); x /= np.linalg.norm(x)
    y, g = qft_circuit(x, n)
    print(f"n={n}: circuit == F_N? {np.allclose(y, qft_matrix(n) @ x)}   gates = {g}  (n(n+1)/2 + n//2 = {n*(n+1)//2 + n//2})")
```

:::aside Going deeper: why the QFT is "only" $O(n^2)$
The classical FFT uses the same factorisation: an $N$-point transform splits into two $N/2$-point ones plus
$N$ "twiddle factors". The quantum circuit applies each twiddle stage to all $2^n$ amplitudes in parallel with
one or a few gates, because a gate on one qubit acts on every amplitude at once. The exponential saving is
real, but it is a saving in a *representation*: you cannot print $2^n$ outputs, so the QFT is useful only as a
subroutine whose output you sample.
:::

## What a measurement after the QFT tells you

Suppose a register holds a **periodic state**: a uniform superposition over $x_0, x_0+r, x_0+2r, \dots$ (all values
below $N$), with unknown offset $x_0$ and unknown period $r$. Measuring it directly gives a random $x$, which
says almost nothing about $r$ because the offset is random. Apply the QFT first.

Take the clean case where $r$ divides $N$, so there are $M = N/r$ terms:
$$
F_N\frac{1}{\sqrt M}\sum_{m=0}^{M-1}|x_0+mr\rangle
= \frac{1}{\sqrt{MN}}\sum_{k=0}^{N-1}\omega_N^{x_0k}\Big(\sum_{m=0}^{M-1}\omega_N^{mrk}\Big)|k\rangle .
$$
The inner sum is a geometric series in $\omega_N^{rk} = e^{2\pi ik/M}$. It equals $M$ when $k$ is a multiple of $M = N/r$
and $0$ otherwise (the roots-of-unity identity again). So
$$
F_N|\text{periodic}\rangle = \frac{1}{\sqrt r}\sum_{s=0}^{r-1}\omega_N^{x_0 sN/r}\,\Big|s\frac Nr\Big\rangle .
$$
The offset has moved into **phases**, which a measurement ignores, and the period has moved into the **positions**
of the peaks. A measurement gives $k = sN/r$ for a uniformly random $s\in\{0,\dots,r-1\}$, so $k/N = s/r$. A few
samples reveal $r$. This procedure is called **Fourier sampling**, and it is the heart of Shor's algorithm (lesson 3).

When $r$ does not divide $N$, the peaks are no longer sharp, but most of the probability still sits on the integers
nearest to $sN/r$:

```python run
import numpy as np

def fourier_sampling(n, r, x0):
    N = 2 ** n
    psi = np.zeros(N, dtype=complex)
    psi[x0::r] = 1
    psi /= np.linalg.norm(psi)
    out = np.sqrt(N) * np.fft.ifft(psi)          # F_N psi
    return np.abs(out) ** 2

n = 6; N = 2 ** n
for r, x0 in [(4, 3), (8, 5), (6, 1)]:
    p = fourier_sampling(n, r, x0)
    top = np.argsort(p)[::-1][:r]
    print(f"r={r}, x0={x0}: most likely k = {sorted(top.tolist())}")
    print(f"   N/r = {N/r:.2f};  total probability on these {r} outcomes = {p[top].sum():.3f}")
```

For $r = 6$ the peaks sit at the integers nearest to $0, 10.67, 21.33, 32, 42.67, 53.33$, and they still carry most
of the probability. Lesson 3 turns "nearest integer to $sN/r$" back into $r$ with continued fractions.

:::example Fourier sampling by hand, $N = 8$, $r = 2$
**Problem.** The state is $\frac{1}{2}(|1\rangle + |3\rangle + |5\rangle + |7\rangle)$, the odd numbers. Find $F_8$ of it.

**Plan.** Use the periodic-state formula with $x_0 = 1$, $r = 2$, $N/r = 4$, then check one amplitude directly.

**Solution.**

1. The formula predicts peaks at $k = 0$ and $k = 4$, each with amplitude of magnitude $1/\sqrt2$.
2. Phases: $\omega_8^{x_0sN/r} = \omega_8^{4s}$, which is $1$ for $s = 0$ and $\omega_8^4 = -1$ for $s = 1$.
   So the result is $\frac{1}{\sqrt2}(|0\rangle - |4\rangle)$.
3. Direct check of the amplitude of $|4\rangle$: $\frac{1}{\sqrt8}\cdot\frac12\sum_{x\in\{1,3,5,7\}}\omega_8^{4x} = \frac{1}{4\sqrt2}\sum (-1)^x = \frac{1}{4\sqrt2}(-4) = -\frac{1}{\sqrt2}$.

**Check.** In binary, $|0\rangle - |4\rangle = (|0\rangle - |1\rangle)|00\rangle$: qubit 0 is $|-\rangle$ and the others are $|0\rangle$. Makes
sense: "odd" is a statement about the last bit only, and the product formula says the last input bit controls the
first output qubit.
:::

## The inverse and the approximate QFT

Because the circuit is a product of unitaries, its inverse $F_N^\dagger$ is the same circuit run backwards with every
rotation conjugated: swaps first, then for each qubit from the last to the first, controlled-$R_k^\dagger$ gates followed by
$H$. Phase estimation uses the inverse QFT, so it is worth having both.

Look at the rotation angles: controlled-$R_k$ rotates by $2\pi/2^k$. For $n = 30$ the smallest is $2\pi/2^{30}$, about
$6\times10^{-9}$ radians. No physical device can implement that accurately, and it does not need to. The
**approximate QFT** (Coppersmith, 1994) simply omits every controlled-$R_k$ with $k > m$.

How much does that cost in accuracy? Each omitted gate $\mathrm{diag}(1,1,1,e^{i\phi})$ differs from the identity in
operator norm by $|1 - e^{i\phi}| = 2\sin(\phi/2) \le \phi$. Errors of a product of unitaries add at most linearly
(if $\|U_i - V_i\| \le \epsilon_i$ then $\|U_1\cdots U_L - V_1\cdots V_L\| \le \sum_i\epsilon_i$, by a telescoping sum). There are at
most $n$ omitted gates for each $k > m$, so
$$
\|F_N - \tilde F_N^{(m)}\| \le n\sum_{k>m}\frac{2\pi}{2^k} = \frac{2\pi n}{2^m}.
$$
Choosing $m = \log_2 n + \log_2(2\pi/\epsilon)$ makes the error at most $\epsilon$, and the gate count drops to $O(nm) = O(n\log(n/\epsilon))$.
In Shor's algorithm $m \approx \log_2 n + 3$ is plenty, because the algorithm tolerates small errors anyway.

```python run
import numpy as np

def qft_matrix(n):
    N = 2 ** n
    j, k = np.meshgrid(np.arange(N), np.arange(N))
    return np.exp(2j * np.pi * j * k / N) / np.sqrt(N)

def aqft_matrix(n, m):
    """Approximate QFT (with swaps) as a matrix, keeping only R_k with k <= m.
    The circuit is applied to all 2^n basis states at once: the last axis indexes the column."""
    H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    N = 2 ** n
    psi = np.eye(N, dtype=complex).reshape([2] * n + [N])
    for t in range(n):
        psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [t])), 0, t)
        for c in range(t + 1, n):
            k = c - t + 1
            if k <= m:
                idx = [slice(None)] * (n + 1); idx[t] = 1; idx[c] = 1
                psi[tuple(idx)] *= np.exp(2j * np.pi / 2 ** k)
    for q in range(n // 2):
        psi = np.swapaxes(psi, q, n - 1 - q)
    return psi.reshape(N, N)

n = 8
F = qft_matrix(n)
print(" m   ||F - F_m||   bound 2*pi*n/2^m   gates kept")
for m in range(1, n + 1):
    err = np.linalg.norm(F - aqft_matrix(n, m), 2)
    kept = n + sum(1 for t in range(n) for c in range(t + 1, n) if c - t + 1 <= m)
    print(f"{m:2d}   {err:10.2e}   {2*np.pi*n/2**m:12.2e}   {kept:6d}")
```

Two things to notice. First, the bound is useless until it drops below 2, the largest possible
distance between two unitaries (for small $m$ the "approximation" really is a different transform).
Second, once $m$ passes about $\log_2 n + 2$ the true error falls fast with each extra level and stays
well below the bound, because the bound adds up worst cases that no single input state suffers at once.
Keeping 30 of the 36 gates already gives an error of about $0.4$; keeping 35 gives $0.02$.

## The QFT in a real software stack

Production frameworks provide the QFT as a library gate. Here is how it looks in Qiskit. Recent versions
provide `QFTGate`; note that Qiskit numbers qubits little-endian, but because the QFT is defined on
*integers*, its matrix in the integer basis is the same $F_N$. The code and output below are shown, not run.

```python
# Qiskit (not run here); typical output shown below
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import QFTGate
from qiskit.quantum_info import Operator

n = 3
qc = QuantumCircuit(n)
qc.append(QFTGate(n), range(n))
F = Operator(qc).data
N = 2 ** n
j, k = np.meshgrid(np.arange(N), np.arange(N))
print(np.allclose(F, np.exp(2j*np.pi*j*k/N)/np.sqrt(N)))
t = transpile(qc, basis_gates=["h", "cp", "swap"])
print(t.count_ops())
```

```text
True
OrderedDict([('h', 3), ('cp', 3), ('swap', 1)])
```

The counts match the formula: $n = 3$ Hadamards, $n(n-1)/2 = 3$ controlled phases and $\lfloor n/2\rfloor = 1$ swap.

:::warning Common mistakes
1. **The wrong sign.** `np.fft.fft` is $\sqrt N F_N^\dagger$, not $\sqrt N F_N$. Use `np.fft.ifft(x) * np.sqrt(N)` for $F_N x$.
2. **Forgetting the swaps (or doing them twice).** Without the final swaps the circuit computes $F_N$ followed by a
   bit reversal. That is fine if the next stage knows it, and a silent bug if it does not. Check on a random state, not on $|0\cdots0\rangle$,
   which is invariant under bit reversal and hides the bug.
3. **Mixing up which bit is which in $0.j_l\cdots j_n$.** The first output qubit depends on the *least* significant input bit.
   Test your formula on an asymmetric input such as $|0001\rangle$.
4. **Expecting to read out the Fourier coefficients.** The QFT does not "compute the DFT" in any usable sense by itself;
   one measurement gives one sample $k$ with probability $|y_k|^2$.
5. **Using controlled-$R_k$ with angle $2\pi/k$** instead of $2\pi/2^k$.
:::

:::quiz Quick check
- q: 'What is $F_N|0\rangle$?'
  options: ['$|0\rangle$', 'The uniform superposition $\frac{1}{\sqrt N}\sum_k|k\rangle$', '$|N-1\rangle$', 'A state with random phases']
  answer: B
  solution: |
    1. With $j = 0$, every phase $\omega_N^{0\cdot k} = 1$.
    2. So $F_N|0\rangle = \frac{1}{\sqrt N}\sum_k|k\rangle = H^{\otimes n}|0\rangle$: **B**.
    3. A would mean $F_N$ fixes $|0\rangle$; C and D have no basis in the definition.
- q: 'How many controlled phase rotations does the exact QFT circuit on $n$ qubits use?'
  options: ['$n$', '$n(n-1)/2$', '$n^2$', '$2^n$']
  answer: B
  solution: |
    1. Qubit $l$ (from 1) receives rotations controlled by each later qubit: $n-l$ of them.
    2. Summing $(n-1) + (n-2) + \dots + 0 = n(n-1)/2$: **B**.
    3. $n$ counts the Hadamards; $2^n$ would be the size of the vector, not the circuit.
- q: 'A register holds a uniform superposition over $x \equiv x_0 \pmod{r}$ with $N = 64$ and $r = 8$. After the QFT, which outcomes can be measured? Select all that apply.'
  type: multi
  options: ['$0$', '$8$', '$x_0$', '$56$', '$4$']
  answer: [A, B, D]
  solution: |
    1. With $r \mid N$ the output is supported on multiples of $N/r = 8$: $0, 8, 16, \dots, 56$.
    2. So $0$ (A), $8$ (B) and $56$ (D) are possible.
    3. $x_0$ is not generally a multiple of 8, and the offset only affects phases, not positions (C wrong).
    4. $4$ is not a multiple of 8 (E wrong).
- q: 'Which statements about the QFT are true? Select all that apply.'
  type: multi
  options: ['The QFT of a computational basis state is a product state.', 'The one-qubit QFT is the Hadamard gate.', 'Dropping all rotations with $k > m$ changes the output by at most about $2\pi n/2^m$ in operator norm.', 'The QFT lets you print all $2^n$ Fourier coefficients after one run.']
  answer: [A, B, C]
  solution: |
    1. A: the product formula writes $F_N|j\rangle$ as a tensor product of one-qubit states.
    2. B: $F_2 = H$.
    3. C: that is the approximate-QFT bound derived in the lesson.
    4. D is false: measurement gives one sample.
:::

## Exercises

:::exercise [easy] The QFT matrix
Write `qft_matrix(n)` returning the $2^n\times2^n$ matrix $F_N$ with entries $\omega_N^{jk}/\sqrt N$ (row $k$, column $j$).

```python starter
import numpy as np

def qft_matrix(n):
    # your code here
    pass
```

```python tests
import numpy as np
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
assert np.allclose(qft_matrix(1), H), "the 1-qubit QFT is the Hadamard"
F = qft_matrix(2)
assert np.allclose(2 * F[1], [1, 1j, -1, -1j]), "row 1 of F_4 should be (1, i, -1, -i)/2"
for n in range(1, 7):
    F = qft_matrix(n)
    assert F.shape == (2**n, 2**n)
    assert np.allclose(F.conj().T @ F, np.eye(2**n)), "F_N must be unitary"
    assert np.allclose(F, np.sqrt(2**n) * np.fft.ifft(np.eye(2**n), axis=0)), "sign convention: e^{+2 pi i jk/N}"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def qft_matrix(n):
    N = 2 ** n
    k = np.arange(N).reshape(-1, 1)     # row index
    j = np.arange(N).reshape(1, -1)     # column index
    return np.exp(2j * np.pi * j * k / N) / np.sqrt(N)
```
Broadcasting a column of $k$ against a row of $j$ builds the whole exponent table at once. The
test against `np.fft.ifft` pins down the sign: the inverse FFT uses $e^{+2\pi ijk/N}$ with a factor $1/N$, so
$\sqrt N$ times it is exactly $F_N$.
:::
:::

:::exercise [easy] The product formula in code
Write `qft_basis(j, n)` that returns $F_N|j\rangle$ **without** building a $2^n\times2^n$ matrix, as a Kronecker product of
$n$ one-qubit states, using the product formula. (Hint for the phase of output qubit $l$: $0.j_{n-l+1}\cdots j_n = (j \bmod 2^l)/2^l$.)

```python starter
import numpy as np

def qft_basis(j, n):
    # your code here
    pass
```

```python tests
import numpy as np
for n in range(1, 7):
    N = 2 ** n
    for j in range(N):
        col = np.exp(2j * np.pi * j * np.arange(N) / N) / np.sqrt(N)
        assert np.allclose(qft_basis(j, n), col), f"wrong result for j={j}, n={n}"
print("All tests passed!")
```

:::hint
Loop $l = 1, \dots, n$; the $l$-th factor (leftmost first) is $(|0\rangle + e^{2\pi i (j \bmod 2^l)/2^l}|1\rangle)/\sqrt2$.
:::

:::solution
```python
import numpy as np

def qft_basis(j, n):
    state = np.array([1], dtype=complex)
    for l in range(1, n + 1):
        phase = (j % 2 ** l) / 2 ** l          # 0.j_{n-l+1} ... j_n
        state = np.kron(state, np.array([1, np.exp(2j * np.pi * phase)]) / np.sqrt(2))
    return state
```
Shifting the binary point of $j$ left by $l$ places gives $j/2^l$; dropping the integer part leaves $(j \bmod 2^l)/2^l$,
which is exactly the binary fraction formed by the last $l$ bits. The first factor uses only the last bit, as the theorem says.
:::
:::

:::exercise [medium] The circuit, gate by gate
Write `qft_circuit(state, n)` that applies the QFT to an $n$-qubit state vector by simulating the circuit: Hadamards,
controlled-$R_k$ gates and final swaps, using reshape (no $2^n\times2^n$ matrices). Return the new state vector.

```python starter
import numpy as np

def qft_circuit(state, n):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
for n in range(1, 9):
    N = 2 ** n
    x = rng.normal(size=N) + 1j * rng.normal(size=N); x /= np.linalg.norm(x)
    y = qft_circuit(x.copy(), n)
    assert np.allclose(y, np.sqrt(N) * np.fft.ifft(x)), f"n={n}: does not match F_N x"
e1 = np.zeros(16, dtype=complex); e1[1] = 1
assert np.allclose(qft_circuit(e1, 4), np.exp(2j*np.pi*np.arange(16)/16)/4), "QFT|0001> wrong (check swaps and bit order)"
print("All tests passed!")
```

:::hint
Reshape to `[2]*n`. Hadamard on axis `t`: `np.moveaxis(np.tensordot(H, psi, axes=([1],[t])), 0, t)`.
A controlled phase multiplies `psi[..., 1, ..., 1, ...]` (both axes set to 1) by $e^{i\phi}$. A swap is `np.swapaxes`.
:::

:::solution
```python
import numpy as np

def qft_circuit(state, n):
    H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
    psi = np.asarray(state, dtype=complex).reshape([2] * n).copy()
    for t in range(n):
        psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [t])), 0, t)
        for c in range(t + 1, n):
            k = c - t + 1
            idx = [slice(None)] * n
            idx[t] = 1; idx[c] = 1
            psi[tuple(idx)] *= np.exp(2j * np.pi / 2 ** k)
        psi = np.ascontiguousarray(psi)
    for q in range(n // 2):
        psi = np.swapaxes(psi, q, n - 1 - q)
    return psi.reshape(-1)
```
Each Hadamard puts phase $0.j_t$ on qubit $t$, and each controlled-$R_k$ from a later qubit $c$ appends the next binary digit
$j_c$ at position $k = c - t + 1$. After the loop qubit $t$ holds the factor that belongs at position $n-1-t$, so the swaps
reverse the order. `ascontiguousarray` is not needed for correctness; it just keeps NumPy's indexing from working on a view.
The test on $|0001\rangle$ catches a missing reversal, because its output is not symmetric under bit reversal.
:::
:::

:::exercise [medium] The QFT squared
Show that $F_N^2|j\rangle = |{-j} \bmod N\rangle$ and hence $F_N^4 = I$. Deduce that the eigenvalues of $F_N$ lie in $\{1, i, -1, -i\}$.
Then write `qft_square_perm(n)` returning a list `p` with `p[j]` equal to the index of the basis state $F_N^2|j\rangle$.

```python starter
import numpy as np

def qft_square_perm(n):
    # your code here
    pass
```

```python tests
import numpy as np
for n in range(1, 7):
    N = 2 ** n
    F = np.sqrt(N) * np.fft.ifft(np.eye(N), axis=0)
    F2 = F @ F
    p = qft_square_perm(n)
    assert len(p) == N
    for j in range(N):
        e = np.zeros(N); e[p[j]] = 1
        assert np.allclose(F2[:, j], e), f"F^2|{j}> should be |{p[j]}> in your answer, check it"
    ev = np.linalg.eigvals(F)
    assert np.allclose(np.min(np.abs(ev[:, None] - np.array([1, 1j, -1, -1j])[None, :]), axis=1), 0)
print("All tests passed!")
```

:::solution
**Proof.**
$F_N^2|j\rangle = \frac1N\sum_{k}\omega_N^{jk}\sum_l\omega_N^{kl}|l\rangle = \sum_l\Big(\frac1N\sum_k\omega_N^{k(j+l)}\Big)|l\rangle$. The inner sum is $1$ when
$j + l \equiv 0 \pmod N$ and $0$ otherwise (roots of unity), so $F_N^2|j\rangle = |{-j}\bmod N\rangle$. Applying the
reflection $j\mapsto -j$ twice gives the identity, so $F_N^4 = I$. If $F_N|v\rangle = \lambda|v\rangle$ then $\lambda^4|v\rangle = F_N^4|v\rangle = |v\rangle$,
so $\lambda^4 = 1$.

```python
def qft_square_perm(n):
    N = 2 ** n
    return [(-j) % N for j in range(N)]
```
This is the discrete version of the fact that Fourier-transforming a function twice gives $f(-x)$. It also explains why
running the QFT where you needed the inverse QFT is not harmlessly "almost right": $F^\dagger = F^3 = F^2F$, so you are off by the reflection $j\to -j$.
:::
:::

:::exercise [hard] Approximate QFT on a state
Write `aqft(state, n, m)` that applies the approximate QFT (with swaps), omitting every controlled-$R_k$ with $k > m$, by
reshape simulation. For $m \ge n$ it must equal the exact QFT. The tests also check the error bound $2\pi n/2^m$ on
random states.

```python starter
import numpy as np

def aqft(state, n, m):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(11)
for n in range(1, 8):
    N = 2 ** n
    for _ in range(3):
        x = rng.normal(size=N) + 1j * rng.normal(size=N); x /= np.linalg.norm(x)
        exact = np.sqrt(N) * np.fft.ifft(x)
        assert np.allclose(aqft(x, n, n), exact), f"n={n}: m=n must give the exact QFT"
        for m in range(1, n):
            y = aqft(x, n, m)
            assert np.isclose(np.linalg.norm(y), 1), "the approximate QFT is still unitary"
            assert np.linalg.norm(y - exact) <= 2 * np.pi * n / 2 ** m + 1e-12, "error bound violated"
x = np.zeros(64, dtype=complex); x[37] = 1
assert not np.allclose(aqft(x, 6, 2), np.sqrt(64) * np.fft.ifft(x)), "m=2 should differ from the exact QFT"
print("All tests passed!")
```

:::hint
Copy your circuit from the previous exercise and skip the controlled rotation when $k = c - t + 1 > m$. Why is the
result still unitary? Because you removed gates, you did not change any.
:::

:::solution
```python
import numpy as np

def aqft(state, n, m):
    H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
    psi = np.asarray(state, dtype=complex).reshape([2] * n).copy()
    for t in range(n):
        psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [t])), 0, t)
        psi = np.ascontiguousarray(psi)
        for c in range(t + 1, n):
            k = c - t + 1
            if k > m:
                break                      # all later rotations are even smaller
            idx = [slice(None)] * n
            idx[t] = 1; idx[c] = 1
            psi[tuple(idx)] *= np.exp(2j * np.pi / 2 ** k)
    for q in range(n // 2):
        psi = np.swapaxes(psi, q, n - 1 - q)
    return psi.reshape(-1)
```
The bound holds for every input: each omitted gate moves any state by at most $|1 - e^{2\pi i/2^k}| \le 2\pi/2^k$ in norm, the
errors of successive unitaries add (the telescoping argument), and for each $k > m$ at most $n$ gates are omitted, so the
total is at most $n\sum_{k>m}2\pi/2^k = 2\pi n/2^m$. Since $k$ grows with $c$, once one rotation is dropped all later ones in
the same row are dropped too, which is why `break` is safe.
:::
:::

:::exercise [hard] Fourier sampling in closed form
For a periodic state with offset $x_0 < r$ and period $r$ on $n$ qubits (all $x = x_0 + mr < N$, $m = 0,\dots,M-1$),
derive the closed form
$$
P(k) = \frac{1}{MN}\left|\frac{\sin(\pi kMr/N)}{\sin(\pi kr/N)}\right|^2 \quad(\text{and } P(k) = M/N \text{ when } kr/N \text{ is an integer}),
$$
and implement `sampling_probs(n, r, x0)` from this formula, **without** an FFT or a matrix. The tests compare with an FFT.

```python starter
import numpy as np

def sampling_probs(n, r, x0):
    # your code here
    pass
```

```python tests
import numpy as np
def reference(n, r, x0):
    N = 2 ** n
    psi = np.zeros(N, dtype=complex); psi[x0::r] = 1; psi /= np.linalg.norm(psi)
    return np.abs(np.sqrt(N) * np.fft.ifft(psi)) ** 2
for n, r, x0 in [(5, 4, 1), (6, 3, 2), (7, 5, 0), (8, 7, 6), (6, 6, 5), (4, 16, 3), (9, 10, 9)]:
    p = sampling_probs(n, r, x0)
    assert np.allclose(p, reference(n, r, x0), atol=1e-10), f"mismatch for n={n}, r={r}, x0={x0}"
    assert np.isclose(np.sum(p), 1)
print("All tests passed!")
```

:::hint
The amplitude of $|k\rangle$ is $\frac{1}{\sqrt{MN}}\omega_N^{x_0k}\sum_{m=0}^{M-1}(\omega_N^{rk})^m$. Sum the geometric series and use
$|1 - e^{i\alpha}| = 2|\sin(\alpha/2)|$. Count $M$ carefully: it depends on $x_0$.
:::

:::solution
**Derivation.** The amplitude is $\frac{1}{\sqrt{MN}}\omega_N^{x_0k}\sum_{m=0}^{M-1}e^{2\pi i mrk/N}$. The prefactor has modulus
$1/\sqrt{MN}$, so the offset drops out of the probability. If $rk/N$ is an integer every term is $1$ and the sum is $M$,
giving $P = M^2/(MN) = M/N$. Otherwise the geometric sum is $\frac{1 - e^{2\pi iMrk/N}}{1 - e^{2\pi irk/N}}$, whose modulus is
$\left|\frac{\sin(\pi Mrk/N)}{\sin(\pi rk/N)}\right|$, using $|1 - e^{i\alpha}| = 2|\sin(\alpha/2)|$.

```python
import numpy as np

def sampling_probs(n, r, x0):
    N = 2 ** n
    M = len(range(x0, N, r))                     # number of terms
    k = np.arange(N)
    num = np.sin(np.pi * k * M * r / N)
    den = np.sin(np.pi * k * r / N)
    p = np.empty(N)
    exact = np.isclose(np.mod(k * r / N + 0.5, 1.0) - 0.5, 0, atol=1e-12)   # k r / N an integer
    p[exact] = M / N
    p[~exact] = (num[~exact] / den[~exact]) ** 2 / (M * N)
    return p
```
This is the **Fejér kernel** shape: a peak of height about $M/N \approx 1/r$ at every $k$ close to $sN/r$, with side lobes
falling off like $1/(k - sN/r)^2$. Lesson 3 uses exactly this shape to prove that Shor's algorithm finds a good $k$ with
constant probability.
:::
:::

:::summary
- The QFT is the unitary DFT on amplitudes: $F_N|j\rangle = \frac{1}{\sqrt N}\sum_k\omega_N^{jk}|k\rangle$. Unitarity follows from "a sum of all $N$-th roots of unity is zero".
- NumPy's `fft` has the opposite sign: $F_N x$ = `np.sqrt(N) * np.fft.ifft(x)`.
- The product formula $F_N|j\rangle = \bigotimes_l(|0\rangle + e^{2\pi i\,0.j_{n-l+1}\cdots j_n}|1\rangle)/\sqrt2$ shows the QFT of a basis state is unentangled and leads to the circuit.
- The circuit uses $n$ Hadamards, $n(n-1)/2$ controlled-$R_k$ rotations and $\lfloor n/2\rfloor$ swaps: $\Theta(n^2)$ gates for $2^n$ amplitudes.
- After the QFT a periodic state becomes peaks at $k \approx sN/r$: the offset becomes a phase and the period becomes a position. This is Fourier sampling.
- The approximate QFT drops rotations smaller than $2\pi/2^m$, with error at most $2\pi n/2^m$, so $O(n\log n)$ gates suffice.
- You cannot read the Fourier coefficients; the QFT is a subroutine whose output you sample.
:::
