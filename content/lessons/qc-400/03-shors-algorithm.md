---
title: "Shor's algorithm"
minutes: 110
objectives:
  - "Reduce factoring to order finding and prove the reduction succeeds with probability at least one half"
  - "Construct the modular multiplication unitary, find its eigenstates, and explain why order finding is phase estimation"
  - "Recover the order from a measurement with continued fractions, and explain why $2L$ counting qubits suffice"
  - "Simulate Shor's algorithm end to end for small numbers such as 15, 21 and 91"
  - "Estimate the resources needed to factor cryptographic numbers and explain what this means for public-key cryptography"
---

Every time your browser opens a secure connection, it may rely on a simple bet: multiplying two
1,024-bit primes takes microseconds, but recovering them from their 2,048-bit product would take the
world's computers longer than the age of the universe with the best known classical algorithm. In 1994
Peter Shor showed that a quantum computer could win that bet in polynomial time. Nobody has run his
algorithm on a number larger than a few bits *honestly*, and the machines that could break real keys do not
exist yet. But the algorithm is the single most important reason quantum computing is taken seriously, and
every piece of it is now in your hands: the QFT from lesson 1 and phase estimation from lesson 2. This lesson
assembles them and factors 15, 21 and 91 on your simulator.

## From factoring to order finding

:::definition Order
For integers $a$ and $N$ with $\gcd(a, N) = 1$, the **order** of $a$ modulo $N$ is the smallest $r \ge 1$ with $a^r \equiv 1 \pmod N$.
The sequence $a^0, a^1, a^2, \dots \bmod N$ is periodic with period exactly $r$.
:::

For example, modulo 15 the powers of 7 are $1, 7, 4, 13, 1, 7, \dots$, so the order is $4$. Finding $r$ classically seems to need about
$r$ steps, and $r$ can be as large as $N$: exponential in the number of bits $L = \lceil\log_2N\rceil$.

**Why the order helps.** Suppose $r$ is even. Then $a^r - 1 = (a^{r/2} - 1)(a^{r/2} + 1) \equiv 0 \pmod N$, so $N$ divides the product. $N$ does not divide
$a^{r/2} - 1$ (that would make $r/2$ an order smaller than $r$). If $N$ also does not divide $a^{r/2} + 1$, that is if $a^{r/2} \not\equiv -1$, then $N$ shares a
factor with each bracket without dividing either, and
$$
\gcd(a^{r/2} - 1, N) \quad\text{and}\quad \gcd(a^{r/2} + 1, N)
$$
are non-trivial factors of $N$. Euclid's algorithm computes them in $O(L^3)$ time or better.

:::theorem The reduction works often
Let $N$ be odd with $m \ge 2$ distinct prime factors, and pick $a$ uniformly from the integers in $[1, N)$ coprime to $N$. Then
$$
P\big(r \text{ is even and } a^{r/2}\not\equiv -1 \pmod N\big) \ge 1 - 2^{1-m} \ge \tfrac12 .
$$
:::

*Proof sketch.* By the Chinese remainder theorem, choosing $a$ is the same as choosing independent $a_i$ modulo each prime power $p_i^{\alpha_i}$.
Let $2^{d_i}$ be the largest power of 2 dividing the order $r_i$ of $a_i$; then $r = \mathrm{lcm}(r_i)$. The bad cases ($r$ odd, or $a^{r/2}\equiv-1$) both
force all the $d_i$ to be equal. Each group $\mathbb{Z}^*_{p_i^{\alpha_i}}$ is cyclic of even order, and exactly half its elements have the maximal $d_i$, so given
$d_1$, each other $d_i$ matches it with probability at most $\frac12$. All $m-1$ match with probability at most $2^{1-m}$. (Nielsen and Chuang, appendix 4, has the details.) $\square$

The classical shell of Shor's algorithm, for an $L$-bit $N$:

1. If $N$ is even, return 2. If $N = p^k$ for some $k \ge 2$, return $p$ (checkable classically in polynomial time).
2. Pick a random $a \in [2, N-1]$. If $\gcd(a, N) > 1$, return it (a lucky factor).
3. **Find the order $r$ of $a$ modulo $N$** (the quantum part).
4. If $r$ is odd or $a^{r/2}\equiv-1$, go back to step 2. Otherwise return $\gcd(a^{r/2}-1, N)$.

```python run
from math import gcd

def classical_order(a, N):
    r, y = 1, a % N
    while y != 1:
        y = (y * a) % N
        r += 1
    return r

N = 15
print(" a  order r  a^(r/2) mod N   factors from gcd")
for a in range(2, N):
    if gcd(a, N) > 1:
        print(f"{a:2d}  (shares the factor {gcd(a, N)} with N)")
        continue
    r = classical_order(a, N)
    if r % 2 == 1:
        print(f"{a:2d}  {r:3d}      r odd: useless"); continue
    h = pow(a, r // 2, N)
    if h == N - 1:
        print(f"{a:2d}  {r:3d}      {h:3d} = -1 mod N: useless"); continue
    print(f"{a:2d}  {r:3d}      {h:3d}             {gcd(h - 1, N)} x {gcd(h + 1, N)}")
```

Everything except step 3 is fast classically. The rest of the lesson is about step 3.

## Order finding is phase estimation

Let $L = \lceil\log_2N\rceil$ and define on $L$ qubits the **modular multiplication** operator
$$
U_a|y\rangle = |ay \bmod N\rangle \quad (0 \le y < N), \qquad U_a|y\rangle = |y\rangle \quad (N \le y < 2^L).
$$
Because $a$ is invertible modulo $N$, $y \mapsto ay \bmod N$ is a permutation of $\{0, \dots, N-1\}$, so $U_a$ is a permutation matrix and hence unitary.

**Its eigenstates.** For $s = 0, 1, \dots, r-1$ define
$$
|u_s\rangle = \frac{1}{\sqrt r}\sum_{k=0}^{r-1}e^{-2\pi isk/r}\,|a^k \bmod N\rangle .
$$
Applying $U_a$ shifts each $|a^k\rangle$ to $|a^{k+1}\rangle$; re-indexing the sum with $k' = k+1$ (and using $a^r \equiv 1$ to wrap around) gives
$$
U_a|u_s\rangle = \frac{1}{\sqrt r}\sum_{k'}e^{-2\pi is(k'-1)/r}|a^{k'}\rangle = e^{2\pi is/r}|u_s\rangle .
$$
So the eigenphases are $\varphi_s = s/r$. Phase estimation on $|u_s\rangle$ would give an estimate of $s/r$, and $r$ is its denominator.

**But you cannot prepare $|u_s\rangle$ without knowing $r$.** Here is the beautiful part. Sum the eigenstates:
$$
\frac{1}{\sqrt r}\sum_{s=0}^{r-1}|u_s\rangle = \frac1r\sum_{k=0}^{r-1}\Big(\sum_{s=0}^{r-1}e^{-2\pi isk/r}\Big)|a^k\rangle = |a^0\rangle = |1\rangle ,
$$
because the inner sum of roots of unity is $r$ for $k = 0$ and $0$ otherwise. The easy state $|1\rangle$ is an equal superposition of all the eigenstates.
By lesson 2, phase estimation on input $|1\rangle$ therefore returns an estimate of $s/r$ for a **uniformly random** $s \in \{0, \dots, r-1\}$. That is
enough, as the next section shows.

**The controlled powers are cheap.** Phase estimation needs controlled-$U_a^{2^j}$ for $j$ up to $t-1 \approx 2L$. Naively that is $2^{2L}$ applications
of $U_a$: hopeless. But $U_a^{2^j} = U_{a^{2^j} \bmod N}$, and the numbers $a^{2^j}\bmod N$ are computed classically by repeated squaring before the circuit
runs. Each controlled-$U_c$ is a reversible modular multiplication by a known constant, $O(L^2)$ gates with schoolbook arithmetic. With $t = O(L)$ of
them, plus the QFT, the whole quantum part costs $O(L^3)$ gates. (In the circuit literature the controlled powers together are called **modular
exponentiation**: they map $|x\rangle|1\rangle \mapsto |x\rangle|a^x \bmod N\rangle$.)

```python run
import numpy as np

def modmul_unitary(a, N, L):
    U = np.zeros((2 ** L, 2 ** L))
    for y in range(2 ** L):
        U[(a * y) % N if y < N else y, y] = 1
    return U

N, a, L = 15, 7, 4
U = modmul_unitary(a, N, L)
print("unitary:", np.allclose(U.T @ U, np.eye(2 ** L)))
r = 4
orbit = [pow(a, k, N) for k in range(r)]
print("orbit of 1 under multiplication by 7:", orbit)
ket1 = np.zeros(2 ** L); ket1[1] = 1
total = np.zeros(2 ** L, dtype=complex)
for s in range(r):
    u = np.zeros(2 ** L, dtype=complex)
    for k, y in enumerate(orbit):
        u[y] = np.exp(-2j * np.pi * s * k / r) / np.sqrt(r)
    lam = np.vdot(u, U @ u)
    print(f"s={s}: U|u_s> = lambda |u_s>? {np.allclose(U @ u, lam * u)}   phase/2pi = {np.angle(lam)/(2*np.pi) % 1:.3f}  (s/r = {s/r})")
    total += u
print("sum of |u_s> / sqrt(r) == |1>?", np.allclose(total / np.sqrt(r), ket1))
print("U^(2^j) = U_{a^(2^j) mod N}?", all(np.allclose(np.linalg.matrix_power(U, 2 ** j),
      modmul_unitary(pow(a, 2 ** j, N), N, L)) for j in range(6)))
```

## Reading the answer: continued fractions

Phase estimation with $t$ counting qubits returns $m$ with $m/2^t \approx s/r$. How close must it be, and how do you get $r$ from it?

:::definition Continued fraction
Every rational $x = m/2^t$ can be written as $x = a_0 + \cfrac{1}{a_1 + \cfrac{1}{a_2 + \cdots}}$, written $[a_0; a_1, a_2, \dots, a_K]$, with integer
$a_i$ obtained by repeatedly splitting off the integer part and inverting the remainder (Euclid's algorithm in disguise). Truncating after
$a_k$ gives the **convergents** $p_k/q_k$, computed by $p_k = a_kp_{k-1} + p_{k-2}$, $q_k = a_kq_{k-1} + q_{k-2}$.
:::

:::theorem Legendre's criterion
If $s/r$ is a fraction with $\left|\frac{s}{r} - x\right| \le \frac{1}{2r^2}$, then $s/r$ is a convergent of the continued fraction of $x$.
:::

Choose $t = 2L$ (often $2L + 1$ for margin). Then $2^t \ge N^2 > r^2$, and phase estimation returns the nearest estimate $m$, which satisfies
$|m/2^t - s/r| \le 2^{-(t+1)} \le \frac{1}{2N^2} < \frac{1}{2r^2}$, with probability at least $4/\pi^2$. By Legendre's criterion, $s/r$ (in lowest terms) is then among
the convergents of $m/2^t$: take the last convergent whose denominator is below $N$.

Two snags remain, both mild:

* If $\gcd(s, r) = g > 1$, the convergent is $(s/g)/(r/g)$ and you learn only a divisor $r' = r/g$ of $r$. Detect it by checking $a^{r'} \equiv 1$; fix it by
  repeating and taking the least common multiple of the denominators, or by trying small multiples of $r'$.
* $s = 0$ gives $m = 0$ and no information.

The probability that a random $s < r$ is coprime to $r$ is $\phi(r)/r \ge c/\log\log r$ for a constant $c$, so $O(\log\log N)$ repetitions suffice; in
practice two or three runs plus the lcm trick almost always work.

```python run
from fractions import Fraction

def continued_fraction(num, den):
    terms = []
    while den:
        q, rem = divmod(num, den)
        terms.append(q)
        num, den = den, rem
    return terms

def convergents(terms):
    p_prev, p = 1, terms[0]
    q_prev, q = 0, 1
    out = [(p, q)]
    for a in terms[1:]:
        p_prev, p = p, a * p + p_prev
        q_prev, q = q, a * q + q_prev
        out.append((p, q))
    return out

t, N = 10, 21                      # 2^10 = 1024 >= 21^2 = 441
for m in (171, 341, 512, 853):
    terms = continued_fraction(m, 2 ** t)
    conv = convergents(terms)
    best = [q for p, q in conv if q < N][-1]
    print(f"m={m:4d}: m/2^t = {m/2**t:.5f} = {terms}; convergents {[f'{p}/{q}' for p, q in conv]}; denominator < N: {best}")
print("Python's Fraction agrees:", Fraction(171, 1024).limit_denominator(N - 1))
```

For $N = 21$ and $a = 2$ the order is $6$, and the four outcomes above are the nearest integers to $sT/r$ for $s = 1, 2, 3, 5$. The outcome $171$
gives $1/6$, so $r = 6$; $341$ gives $1/3$, a divisor ($s = 2$ shares a factor with 6); $512$ gives $1/2$ (another divisor); $853$ gives $5/6$.

:::example Factoring 15 by hand
**Problem.** Factor $N = 15$ with $a = 7$, using $t = 8$ counting qubits.

**Plan.** Predict the phase estimation outcomes, recover $r$, then apply the gcd step.

**Solution.**

1. $\gcd(7, 15) = 1$. The order is $r = 4$ (powers $1, 7, 4, 13$).
2. $2^8 = 256$ and $256/4 = 64$ is an integer, so every phase $s/4$ has an exact 8-bit expansion. Phase estimation returns
   $m \in \{0, 64, 128, 192\}$, each with probability $\frac14$.
3. Suppose $m = 192$. Then $m/256 = 3/4$, already in lowest terms: $r = 4$. Check $7^4 = 2401 = 160\cdot15 + 1$. Good.
4. $7^{2} = 49 \equiv 4 \pmod{15}$, which is not $-1$. So $\gcd(4 - 1, 15) = 3$ and $\gcd(4 + 1, 15) = 5$.
5. If instead $m = 128$, then $m/256 = 1/2$ gives $r' = 2$, and $7^2 \equiv 4 \neq 1$: a divisor of the order. Trying $2r' = 4$ works. If $m = 0$, run again.

**Check.** $3\times5 = 15$. With probability $\frac12$ ($m = 64$ or $192$) a single run gives $r$ directly. This is the computation performed on a
seven-qubit nuclear magnetic resonance device by Vandersypen and colleagues in 2001, with the circuit heavily simplified using the known answer.
:::

## Simulating the whole algorithm

A full state-vector simulation of $t + L = 3L$ qubits is feasible only for tiny $N$. But a shortcut gives *exactly* the right output distribution.
After the controlled powers the state is
$$
\frac{1}{\sqrt{2^t}}\sum_{x=0}^{2^t-1}|x\rangle\,|a^x \bmod N\rangle .
$$
Group the terms by the value $y$ in the second register. Since the work register is never touched again, measuring it now would not change the
statistics of the counting register (operations on different registers commute). For each $y$, the counting register holds a uniform superposition
over the $x$ with $a^x \equiv y$: a **periodic state** with period $r$, exactly as in lesson 1. The inverse QFT turns it into peaks near $s2^t/r$. Summing over $y$:
$$
P(m) = \sum_{y}\Big|\frac{1}{2^t}\sum_{x:\,a^x\equiv y}e^{-2\pi ixm/2^t}\Big|^2 .
$$
Computing this needs the table of $a^x \bmod N$ for all $2^t$ values of $x$, which is exponential in $L$; that is why the simulation is limited to small
numbers and the quantum computer is not.

```python run
import numpy as np
from math import gcd
from fractions import Fraction

def order_finding_probs(a, N, t):
    T = 2 ** t
    values = np.array([pow(a, x, N) for x in range(T)])
    P = np.zeros(T)
    for y in np.unique(values):
        ind = (values == y).astype(complex)        # periodic indicator of {x : a^x = y}
        P += np.abs(np.fft.fft(ind) / T) ** 2      # inverse QFT, then |amplitude|^2
    return P

N, a = 21, 2
L = int(np.ceil(np.log2(N))); t = 2 * L
P = order_finding_probs(a, N, t)
print(f"N={N}, a={a}, t={t}: total probability {P.sum():.6f}")
for m in np.argsort(P)[::-1][:8]:
    print(f"  m={m:4d}  P={P[m]:.3f}  m/2^t={m/2**t:.4f}  ->  {Fraction(int(m), 2**t).limit_denominator(N - 1)}")

def shor(N, rng, t_extra=0, max_tries=20):
    L = int(np.ceil(np.log2(N))); t = 2 * L + t_extra
    for attempt in range(1, max_tries + 1):
        a = int(rng.integers(2, N - 1))
        if gcd(a, N) > 1:
            return gcd(a, N), a, None, attempt
        P = order_finding_probs(a, N, t)
        m = int(rng.choice(2 ** t, p=P / P.sum()))
        r = Fraction(m, 2 ** t).limit_denominator(N - 1).denominator
        for k in (1, 2, 3, 4, 6):                      # try small multiples if r is a divisor
            if pow(a, k * r, N) == 1:
                r = k * r; break
        else:
            continue
        if r % 2 == 0 and pow(a, r // 2, N) != N - 1:
            f = gcd(pow(a, r // 2, N) - 1, N)
            if 1 < f < N:
                return f, a, r, attempt
    return None

rng = np.random.default_rng(2024)
for N in (15, 21, 33, 35, 39, 51, 55, 77, 91):
    f, a, r, attempt = shor(N, rng)
    how = f"order r={r}" if r else "lucky gcd, no quantum step needed"
    print(f"N={N:3d} = {f} x {N // f}   (a={a}, {how}, attempt {attempt})")
```

:::example Reading a noisy outcome for 21
**Problem.** For $N = 21$, $a = 2$, $t = 10$, the measurement returns $m = 853$. Find $r$ and the factors.

**Plan.** Continued fractions of $853/1024$, keep the last convergent with denominator below 21, verify, then gcd.

**Solution.**

1. $853/1024 = [0; 1, 4, 1, 84, 2]$ with convergents $0, 1, 4/5, 5/6, 424/509, 853/1024$.
2. The last denominator below 21 is $6$, from $5/6$. Check: $|853/1024 - 5/6| = 0.00033 < 1/(2\cdot6^2) = 0.0139$, as Legendre requires.
3. Verify $2^6 = 64 = 3\cdot21 + 1 \equiv 1$. So $r = 6$, which is even.
4. $2^3 = 8 \not\equiv -1 \pmod{21}$. So $\gcd(7, 21) = 7$ and $\gcd(9, 21) = 3$.

**Check.** $3\times7 = 21$. Note that $853 \ne 5\cdot1024/6 = 853.33$: the phase $5/6$ is not a 10-bit fraction, so the outcome is only the nearest
integer, and continued fractions recover the exact rational anyway. That is the whole point of choosing $2^t \ge N^2$.
:::

## How big a machine breaks RSA?

The asymptotic cost is $O(L^3)$ gates on about $2L$ to $3L$ logical qubits with schoolbook arithmetic (Beauregard's circuit uses $2L + 3$ qubits), against
the classical **general number field sieve**, which runs in time $\exp\big(O(L^{1/3}(\log L)^{2/3})\big)$. For $L = 2048$ the classical cost is far beyond
reach, while the quantum gate count is in the billions: large, but polynomial.

The catch is error correction (lesson 7). Billions of gates need logical error rates near $10^{-12}$, so each logical qubit is built from hundreds or
thousands of physical qubits. Published engineering estimates have fallen steadily: Gidney and Ekerå (2019) estimated about 20 million noisy physical
qubits running for about 8 hours to factor a 2048-bit RSA modulus; Gidney (2025) brought the estimate below one million noisy qubits running for under a
week, using more compact arithmetic and error-correction techniques. Today's devices have hundreds to a few thousand physical qubits with error rates around
$10^{-3}$. Because data recorded today could be decrypted once such machines exist ("harvest now, decrypt later"), public-key systems are already being
migrated to **post-quantum cryptography**: schemes such as the lattice-based ML-KEM (Kyber) and ML-DSA (Dilithium), for which no efficient quantum
algorithm is known.

:::aside Going deeper: the hidden subgroup problem
Order finding, discrete logarithms (which break elliptic-curve cryptography too), and Simon's problem (lesson 8) are all instances of the **hidden
subgroup problem**: a function on a group is constant on the cosets of an unknown subgroup and distinct across cosets; find the subgroup. For abelian
groups the QFT over the group solves it efficiently, always by the pattern you just used: superpose, evaluate, Fourier transform, sample. For
non-abelian groups such as the symmetric group (which would solve graph isomorphism) no efficient algorithm is known, and lattice cryptography leans on
the dihedral group being hard too.
:::

## Shor in Qiskit

Library implementations exist, but they hide the structure. A typical hand-built version for $N = 15$, $a = 7$ uses a hard-coded permutation circuit for
multiplication by $7^{2^j}\bmod 15$ (shown, not run; output from a noiseless sampler):

```python
# Qiskit (not run here); typical output shown below
from qiskit import QuantumCircuit
from qiskit.circuit.library import QFTGate, UnitaryGate
from qiskit.primitives import StatevectorSampler
import numpy as np

def mod_mult_gate(c, N=15, L=4):
    U = np.zeros((2**L, 2**L))
    for y in range(2**L):
        U[(c * y) % N if y < N else y, y] = 1
    return UnitaryGate(U, label=f"x{c} mod {N}")

t, L = 8, 4
qc = QuantumCircuit(t + L, t)
qc.h(range(t)); qc.x(t)                         # work register starts in |1>
for j in range(t):
    qc.append(mod_mult_gate(pow(7, 2**j, 15)).control(1), [j] + list(range(t, t + L)))
qc.append(QFTGate(t).inverse(), range(t))
qc.measure(range(t), range(t))
counts = StatevectorSampler().run([qc], shots=2000).result()[0].data.c.get_counts()
print({int(k, 2): v for k, v in counts.items()})
```

```text
{192: 497, 0: 511, 64: 494, 128: 498}
```

:::warning Common mistakes
1. **Too few counting qubits.** With $2^t < N^2$, Legendre's criterion can fail and continued fractions return the wrong denominator. Use $t \ge 2L$.
2. **Taking the convergent's denominator as $r$ without checking.** When $\gcd(s, r) > 1$ you get a proper divisor. Always verify $a^{r} \equiv 1 \pmod N$.
3. **Forgetting the classical cases.** Even $N$, prime powers and lucky $\gcd(a, N) > 1$ must be handled first; the quantum part assumes $N$ is odd with two or more prime factors.
4. **Computing $U_a^{2^j}$ as repeated multiplication by $a$ in the circuit.** That costs $2^j$ multiplications. Precompute $a^{2^j} \bmod N$ classically.
5. **Overstating demonstrations.** Many "factoring 15 or 21" experiments compile the circuit using the known factors. An honest demonstration must not need the answer to build the circuit.
:::

:::quiz Quick check
- q: 'For $N = 15$ and $a = 2$, what is the order $r$, and which factors does the gcd step give?'
  options: ['$r = 4$; factors 3 and 5', '$r = 2$; factors 3 and 5', '$r = 4$; no factors, because $2^2 \equiv -1$', '$r = 8$; factors 3 and 5']
  answer: A
  solution: |
    1. Powers of 2 mod 15: $1, 2, 4, 8, 16 \equiv 1$. So $r = 4$.
    2. $2^{r/2} = 4 \not\equiv -1 = 14$.
    3. $\gcd(3, 15) = 3$ and $\gcd(5, 15) = 5$: **A**.
    4. B has the wrong order; C is wrong because $4 \ne 14$; D overcounts.
- q: 'Why does phase estimation on the easy input $|1\rangle$ work, although $|1\rangle$ is not an eigenstate of $U_a$?'
  options: ['Because $|1\rangle = \frac{1}{\sqrt r}\sum_s|u_s\rangle$, so phase estimation samples $s/r$ for a uniformly random $s$', 'Because $U_a|1\rangle = |1\rangle$', 'Because the inverse QFT turns any state into an eigenstate', 'It does not work; you must prepare $|u_1\rangle$']
  answer: A
  solution: |
    1. Summing the eigenstates $|u_s\rangle$ makes every term cancel except $|a^0\rangle = |1\rangle$.
    2. Phase estimation on a superposition of eigenstates samples one eigenphase with probability $|c_s|^2 = 1/r$: **A**.
    3. B is false ($U_a|1\rangle = |a\rangle$); C is not a property of the QFT; D is unnecessary.
- q: 'Which choices are needed or sensible in Shor''s algorithm for an $L$-bit $N$? Select all that apply.'
  type: multi
  options: ['$t \approx 2L$ counting qubits', 'Precomputing $a^{2^j} \bmod N$ classically', 'Verifying a candidate $r$ by checking $a^r \equiv 1 \pmod N$', 'Using $t = L$ counting qubits to save space', 'Preparing the eigenstate $|u_1\rangle$ before phase estimation']
  answer: [A, B, C]
  solution: |
    1. A: $2^t \ge N^2$ guarantees Legendre's criterion for the nearest estimate.
    2. B: this makes every controlled power a single modular multiplication.
    3. C: needed because continued fractions may return a divisor of $r$.
    4. D: too few bits; the estimate is not precise enough to pin down $s/r$.
    5. E: impossible without knowing $r$, and unnecessary.
- q: 'The phase estimation outcome is $m = 512$ with $t = 10$ for some $a$ modulo 21. What do you learn?'
  options: ['$r$ is a multiple of 2', '$r = 2$ for certain', '$r = 512$', 'Nothing at all']
  answer: A
  solution: |
    1. $512/1024 = 1/2$, so $s/r = 1/2$ in lowest terms.
    2. That means $r = 2s$, a multiple of 2 (for $a = 2$, $r = 6$ and $s = 3$). So **A**.
    3. B is the common mistake of taking the denominator as $r$ without checking; C confuses $m$ with $r$; D is too pessimistic.
:::

## Exercises

:::exercise [easy] The order, classically
Write `classical_order(a, N)` returning the order of $a$ modulo $N$ (assume $\gcd(a, N) = 1$).

```python starter
def classical_order(a, N):
    # your code here
    pass
```

```python tests
assert classical_order(7, 15) == 4
assert classical_order(2, 21) == 6
assert classical_order(1, 35) == 1
assert classical_order(14, 15) == 2
for a, N in [(3, 91), (5, 77), (2, 101)]:
    r = classical_order(a, N)
    assert pow(a, r, N) == 1 and all(pow(a, k, N) != 1 for k in range(1, r)), f"wrong order for {a} mod {N}"
print("All tests passed!")
```

:::solution
```python
def classical_order(a, N):
    r, y = 1, a % N
    while y != 1:
        y = (y * a) % N
        r += 1
    return r
```
This takes $r$ multiplications, and $r$ can be as large as $N - 1$ (for example $r = 100$ for $a = 2$ modulo the prime 101). For an $L$-bit $N$ that is
exponential in $L$, which is why order finding is the step that needs the quantum computer.
:::
:::

:::exercise [easy] From order to factors
Write `factor_from_order(a, r, N)` that returns a non-trivial factor of $N$ obtained from the order $r$ of $a$, or `None` when $r$ is odd or
$a^{r/2}\equiv -1 \pmod N$.

```python starter
from math import gcd

def factor_from_order(a, r, N):
    # your code here
    pass
```

```python tests
assert factor_from_order(7, 4, 15) in (3, 5)
assert factor_from_order(2, 6, 21) in (3, 7)
assert factor_from_order(14, 2, 15) is None, "14^1 = -1 mod 15: useless"
assert factor_from_order(4, 3, 21) is None, "odd order: useless"
assert factor_from_order(3, 6, 91) in (7, 13)
print("All tests passed!")
```

:::solution
```python
from math import gcd

def factor_from_order(a, r, N):
    if r % 2 == 1:
        return None
    h = pow(a, r // 2, N)
    if h == N - 1:
        return None
    f = gcd(h - 1, N)
    return f if 1 < f < N else gcd(h + 1, N)
```
`pow(a, r // 2, N)` uses fast modular exponentiation, so this is efficient for huge $N$. When $h\not\equiv\pm1$, $N$ divides $(h-1)(h+1)$ but neither factor,
so $\gcd(h-1, N)$ is a proper divisor. (It cannot be 1: then $N$ would have to divide $h + 1$.)
:::
:::

:::exercise [medium] Continued fractions
Write `order_candidate(m, t, N)` that returns the denominator of the last convergent of $m/2^t$ whose denominator is less than $N$. Implement the
continued fraction and convergents yourself (no `fractions` module).

```python starter
def order_candidate(m, t, N):
    # your code here
    pass
```

```python tests
from fractions import Fraction
assert order_candidate(192, 8, 15) == 4
assert order_candidate(171, 10, 21) == 6
assert order_candidate(853, 10, 21) == 6
assert order_candidate(341, 10, 21) == 3
assert order_candidate(0, 10, 21) == 1
import random
random.seed(1)
for _ in range(300):
    N = random.randint(5, 200); t = 2 * N.bit_length()
    r = random.randint(2, N - 1); s = random.randrange(1, r)
    m = round(s * 2 ** t / r) % 2 ** t
    q = order_candidate(m, t, N)
    assert q == r // __import__("math").gcd(s, r), f"m={m}, t={t}, N={N}: expected {r} / gcd(s, r)"
print("All tests passed!")
```

:::hint
Euclid's algorithm on $(m, 2^t)$ produces the terms $a_k$. Track $p_k, q_k$ with $p_{-1} = 1, p_{-2} = 0$, $q_{-1} = 0, q_{-2} = 1$, and stop before
$q_k$ reaches $N$.
:::

:::solution
```python
def order_candidate(m, t, N):
    num, den = m, 2 ** t
    p_prev, p = 0, 1          # p_{-2}, p_{-1}
    q_prev, q = 1, 0          # q_{-2}, q_{-1}
    best = 1
    while den:
        a, rem = divmod(num, den)
        p_prev, p = p, a * p + p_prev
        q_prev, q = q, a * q + q_prev
        if q >= N:
            break
        best = q
        num, den = den, rem
    return best
```
The second group of tests feeds in the nearest outcome $m = \mathrm{round}(s2^t/r)$, which by the lesson satisfies Legendre's criterion because
$2^t \ge N^2$. The convergent recovered is $s/r$ in lowest terms, whose denominator is $r/\gcd(s, r)$: exactly the "divisor of $r$" snag.
:::
:::

:::exercise [medium] The modular multiplication unitary
Write `modmul_unitary(a, N, L)` returning the $2^L\times2^L$ permutation matrix of $U_a$, acting as the identity on $y \ge N$. The tests check
unitarity, the eigenphases $s/r$, and that $U_a^{2^j} = U_{a^{2^j}\bmod N}$.

```python starter
import numpy as np

def modmul_unitary(a, N, L):
    # your code here
    pass
```

```python tests
import numpy as np
U = modmul_unitary(7, 15, 4)
assert U.shape == (16, 16)
assert np.allclose(U.T @ U, np.eye(16)), "must be a permutation (unitary)"
assert U[7, 1] == 1 and U[4, 7] == 1 and U[15, 15] == 1
for a, N, L, r in [(7, 15, 4, 4), (2, 21, 5, 6), (4, 21, 5, 3)]:
    U = modmul_unitary(a, N, L)
    ph = np.sort(np.round((np.angle(np.linalg.eigvals(U)) / (2 * np.pi)) % 1, 8) % 1)
    for s in range(r):
        assert np.any(np.isclose(ph, s / r)), f"phase {s}/{r} missing for a={a}, N={N}"
    for j in range(4):
        assert np.allclose(np.linalg.matrix_power(U, 2 ** j), modmul_unitary(pow(a, 2 ** j, N), N, L))
print("All tests passed!")
```

:::solution
```python
import numpy as np

def modmul_unitary(a, N, L):
    D = 2 ** L
    U = np.zeros((D, D))
    for y in range(D):
        U[(a * y) % N if y < N else y, y] = 1
    return U
```
Column $y$ has a single 1 in row $ay \bmod N$. Because $\gcd(a, N) = 1$ the map is a bijection of $\{0,\dots,N-1\}$, so every row also has exactly one 1:
a permutation matrix, hence unitary. Its eigenvalues on the orbit of 1 are the $r$-th roots of unity; other orbits (cycles of the permutation) contribute
roots of unity of their own lengths, which are divisors of $r$. The power identity is just $a^{2^j}y \equiv (a^{2^j} \bmod N)\,y$.
:::
:::

:::exercise [hard] The order-finding distribution
Write `order_finding_probs(a, N, t)` returning the exact probability of each counting outcome $m$ (length $2^t$) for order finding with input $|1\rangle$
in the work register. The tests check exact peaks for $N = 15$, the total mass near $s2^t/r$, and agreement with a brute-force simulation.

```python starter
import numpy as np

def order_finding_probs(a, N, t):
    # your code here
    pass
```

```python tests
import numpy as np
P = order_finding_probs(7, 15, 8)
assert np.isclose(P.sum(), 1)
assert np.allclose(P[[0, 64, 128, 192]], 0.25), "for r = 4 dividing 2^t, the peaks are exact"
P = order_finding_probs(2, 21, 10)
near = sum(P[int(np.floor(s * 1024 / 6))] + P[int(np.ceil(s * 1024 / 6)) % 1024] for s in range(6) if s * 1024 % 6) + P[0] + P[512]
assert near > 0.85, "most probability lies on the integers next to s 2^t / r"
# brute force: full state vector of t counting + L work qubits, controlled powers, inverse QFT
a, N, t, L = 4, 21, 6, 5
T, D = 2 ** t, 2 ** L
joint = np.zeros((T, D), dtype=complex)
for x in range(T):
    joint[x, pow(a, x, N)] = 1 / np.sqrt(T)
F_inv = np.exp(-2j * np.pi * np.outer(np.arange(T), np.arange(T)) / T) / np.sqrt(T)
brute = np.sum(np.abs(F_inv @ joint) ** 2, axis=1)
assert np.allclose(order_finding_probs(a, N, t), brute), "must match brute force"
print("All tests passed!")
```

:::hint
Compute $a^x \bmod N$ for every $x < 2^t$. For each distinct value, the counting register holds the indicator of the $x$ that give it (normalised by
$2^{-t/2}$); apply $F^\dagger$ (NumPy's forward FFT divided by $\sqrt{2^t}$) and add $|\cdot|^2$.
:::

:::solution
```python
import numpy as np

def order_finding_probs(a, N, t):
    T = 2 ** t
    values = np.array([pow(a, x, N) for x in range(T)])
    P = np.zeros(T)
    for y in np.unique(values):
        branch = (values == y) / np.sqrt(T)               # counting amplitudes paired with |y>
        P += np.abs(np.fft.fft(branch) / np.sqrt(T)) ** 2
    return P
```
The joint state is $\sum_y\big(\sum_{x:\,a^x = y}2^{-t/2}|x\rangle\big)|y\rangle$, and the $|y\rangle$ are orthonormal, so the marginal probability of $m$ is the sum
over $y$ of the squared magnitudes of the inverse-QFT'd branches. Each branch is periodic with period $r$, which is why the result has the Fejér peaks of
lesson 1. The brute-force test builds the same joint state as a $(2^t, 2^L)$ array and multiplies by the full $F^\dagger$ matrix.
:::
:::

:::exercise [hard] Shor end to end
Write `shor(N, rng)` that returns a non-trivial factor of $N$ (odd, composite, not a prime power) using the full algorithm: random $a$, lucky gcd
check, order finding by **sampling** from the exact distribution (you may reuse the previous exercise's idea), continued fractions, verification
(try small multiples of the candidate), and the gcd step. Repeat until it succeeds.

```python starter
import numpy as np
from math import gcd

def shor(N, rng):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
for N in (15, 21, 33, 35, 39, 51, 55, 57, 65, 77, 85, 91):
    for _ in range(2):
        f = shor(N, rng)
        assert f is not None and 1 < f < N and N % f == 0, f"shor({N}) returned {f}"
print("All tests passed!")
```

:::hint
Sample $m$ with `rng.choice(2**t, p=P)` after normalising `P`. Recover the candidate with `Fraction(m, 2**t).limit_denominator(N - 1).denominator`
(or your own continued fractions), then test $k\cdot r$ for $k = 1, \dots, 6$ until $a^{kr}\equiv1$.
:::

:::solution
```python
import numpy as np
from math import gcd
from fractions import Fraction

def _probs(a, N, t):
    T = 2 ** t
    values = np.array([pow(a, x, N) for x in range(T)])
    P = np.zeros(T)
    for y in np.unique(values):
        P += np.abs(np.fft.fft((values == y).astype(float)) / T) ** 2
    return P / P.sum()

def shor(N, rng):
    if N % 2 == 0:
        return 2
    L = N.bit_length(); t = 2 * L
    while True:
        a = int(rng.integers(2, N - 1))
        g = gcd(a, N)
        if g > 1:
            return g                               # lucky classical factor
        m = int(rng.choice(2 ** t, p=_probs(a, N, t)))
        r = Fraction(m, 2 ** t).limit_denominator(N - 1).denominator
        for k in range(1, 7):
            if pow(a, k * r, N) == 1:
                r = k * r
                break
        else:
            continue                               # bad sample: try again
        if r % 2 == 0:
            h = pow(a, r // 2, N)
            if h != N - 1:
                f = gcd(h - 1, N)
                if 1 < f < N:
                    return f
```
Each loop iteration is one run of the quantum computer plus cheap classical post-processing. Three things can make an iteration fail: a bad sample
($m$ far from any $s2^t/r$, or $s = 0$), a candidate that is a divisor of $r$ by more than a factor 6, or a useless $a$ ($r$ odd or $a^{r/2}\equiv-1$).
Each happens with probability bounded away from 1, so the expected number of iterations is a small constant. The prime-power check is omitted
because the tests avoid prime powers; a full implementation would test whether $N = p^k$ by taking integer $k$-th roots for $k \le \log_2 N$.
:::
:::

:::summary
- Factoring reduces to order finding: if $r$ is even and $a^{r/2}\not\equiv-1$, then $\gcd(a^{r/2}\pm1, N)$ are factors; a random $a$ works with probability at least $\frac12$.
- $U_a|y\rangle = |ay \bmod N\rangle$ is a permutation with eigenstates $|u_s\rangle$ and eigenphases $s/r$; the easy state $|1\rangle$ is their uniform superposition.
- Phase estimation on $|1\rangle$ with $t = 2L$ counting qubits samples $m \approx s2^t/r$ for random $s$; the controlled powers are cheap because $U_a^{2^j} = U_{a^{2^j}\bmod N}$.
- Continued fractions recover $s/r$ in lowest terms (Legendre's criterion); verify $a^r\equiv1$ and handle divisors with repeats or small multiples.
- The quantum part costs $O(L^3)$ gates; classical simulation needs $a^x$ for all $2^t$ values of $x$, which is why only small $N$ can be simulated.
- Breaking RSA-2048 needs an error-corrected machine; estimates have fallen from about 20 million to under a million noisy physical qubits, and cryptography is migrating to post-quantum schemes.
:::
