---
title: "First quantum algorithms"
minutes: 95
objectives:
  - "Describe the query model and build bit oracles and phase oracles"
  - "Derive phase kickback and use it to turn a bit oracle into a phase oracle"
  - "Derive Deutsch's, the Deutsch-Jozsa and the Bernstein-Vazirani algorithms step by step"
  - "Prove and use the Hadamard-transform identity $H^{\\otimes n}|x\\rangle = 2^{-n/2}\\sum_z(-1)^{x\\cdot z}|z\\rangle$"
  - "Compare quantum and classical query counts honestly, deterministic and randomised"
---

Someone hands you a black box that computes a function $f:\{0,1\}^n \to \{0,1\}$. You are promised
that $f$ is either **constant** (the same output for every input) or **balanced** (0 on exactly half
the inputs and 1 on the other half). Which is it? With a classical computer that must be *certain*,
you may need to try $2^{n-1} + 1$ inputs: half the inputs plus one. For $n = 50$ that is more than
$5\times10^{14}$ queries. A quantum computer needs **one**. A second black box computes
$f(x) = s\cdot x \bmod 2$ for a secret string $s$; classically you need $n$ queries to learn $s$,
quantumly one. This lesson derives both algorithms line by line. They solve artificial problems, but
the trick at their heart, **phase kickback followed by interference**, is the same one that powers
Shor's factoring algorithm.

## The query model and oracles

In the **query model** an algorithm gets access to $f$ only through a black box, an **oracle**, and
we count how many times it calls the oracle (the **query complexity**), ignoring all other work. It is
the cleanest setting in which to compare classical and quantum computation, because lower bounds can
actually be proved.

A quantum computer must call $f$ through a **unitary**. The obvious map $|x\rangle \mapsto |f(x)\rangle$ is
not unitary (two inputs with the same output would merge). The standard fix keeps the input and XORs
the output into an extra **ancilla** qubit:

:::definition Bit oracle and phase oracle
The **bit oracle** (or standard oracle) of $f:\{0,1\}^n \to \{0,1\}$ acts on $n+1$ qubits as

$$
U_f|x\rangle|y\rangle = |x\rangle|y\oplus f(x)\rangle, \qquad x\in\{0,1\}^n,\ y\in\{0,1\}.
$$

The **phase oracle** acts on $n$ qubits as

$$
O_f|x\rangle = (-1)^{f(x)}|x\rangle .
$$

:::

$U_f$ is a permutation of basis states, and applying it twice gives $y\oplus f(x)\oplus f(x) = y$, so
$U_f^2 = I$: it is its own inverse, hence unitary. Any classical circuit for $f$ can be made reversible
(replace AND and OR by Toffoli gates, and uncompute the scratch bits), so a quantum computer can build
$U_f$ from a classical description of $f$ at a modest overhead. The phase oracle is diagonal, with
entries $\pm1$, so it is obviously unitary. In a simulator it is just an elementwise multiplication
by a vector of signs, which is **step 6 of your simulator**:

```python run
import numpy as np

def phase_signs(f, n):
    """The diagonal of the phase oracle: (-1)^f(x) for x = 0 .. 2^n - 1."""
    return np.array([(-1) ** f(x) for x in range(2 ** n)], dtype=float)

def bit_oracle(f, n):
    """U_f as a 2^(n+1) x 2^(n+1) permutation matrix (fine for small n only).
    Basis |x>|y> has index 2*x + y (the ancilla y is the last, least significant qubit)."""
    N = 2 ** (n + 1)
    U = np.zeros((N, N))
    for x in range(2 ** n):
        for y in (0, 1):
            U[2 * x + (y ^ f(x)), 2 * x + y] = 1
    return U

f = lambda x: x & 1                      # n = 2: the last bit of x (balanced)
print("phase-oracle signs:", phase_signs(f, 2))
U = bit_oracle(f, 2)
print("U_f is a permutation matrix:", np.allclose(U @ U.T, np.eye(8)), "  U_f^2 = I:", np.allclose(U @ U, np.eye(8)))
```

How do the two kinds of oracle relate? Through the single most useful trick in this module.

## Phase kickback

Put the ancilla of a bit oracle in the state $|{-}\rangle = \frac{1}{\sqrt2}(|0\rangle - |1\rangle)$:

$$
U_f|x\rangle|{-}\rangle = \frac{1}{\sqrt2}\big(|x\rangle|f(x)\rangle - |x\rangle|1\oplus f(x)\rangle\big).
$$

If $f(x) = 0$ this is $|x\rangle\frac{1}{\sqrt2}(|0\rangle - |1\rangle) = |x\rangle|{-}\rangle$. If $f(x) = 1$ it is
$|x\rangle\frac{1}{\sqrt2}(|1\rangle - |0\rangle) = -|x\rangle|{-}\rangle$. Either way

$$
\boxed{\;U_f|x\rangle|{-}\rangle = (-1)^{f(x)}|x\rangle|{-}\rangle\;}
$$

The ancilla is unchanged; the oracle's answer has been **kicked back** as a phase onto the input
register. With the ancilla in $|{-}\rangle$, a bit oracle **is** a phase oracle on the input, by linearity
for any superposition of inputs: $U_f\big(\sum_x a_x|x\rangle\big)|{-}\rangle = \big(\sum_x(-1)^{f(x)}a_x|x\rangle\big)|{-}\rangle$.

Why it works: $|{-}\rangle$ is an eigenvector of $X$ with eigenvalue $-1$, and $U_f$ applies $X$ to the
ancilla exactly when $f(x) = 1$. This is a special case of a general principle that you will meet again
in phase estimation (next module):

:::theorem Phase kickback
If $U|u\rangle = e^{i\varphi}|u\rangle$, then controlled-$U$ maps
$(a|0\rangle + b|1\rangle)|u\rangle \mapsto (a|0\rangle + e^{i\varphi}b|1\rangle)|u\rangle$. The eigenvalue of the target
becomes a **relative phase on the control**.
:::

:::proof
Controlled-$U$ does nothing to $|0\rangle|u\rangle$ and maps $|1\rangle|u\rangle \mapsto |1\rangle U|u\rangle = e^{i\varphi}|1\rangle|u\rangle$.
Apply linearity to $a|0\rangle|u\rangle + b|1\rangle|u\rangle$. $\blacksquare$
:::

Here is the warning from lesson 2 cashed in: $e^{i\varphi}$ is a *global* phase for $U$ acting on
$|u\rangle$ alone, invisible. Controlled, it becomes a *relative* phase on the control, perfectly visible.
The simplest example is CNOT with the target in $|{-}\rangle$: it acts as $Z$ on the control.

```python run
import numpy as np
X = np.array([[0, 1], [1, 0]]); I2 = np.eye(2)
P0, P1 = np.diag([1, 0]), np.diag([0, 1])
CNOT = np.kron(P0, I2) + np.kron(P1, X)
plus = np.array([1, 1]) / np.sqrt(2)
minus = np.array([1, -1]) / np.sqrt(2)
out = CNOT @ np.kron(plus, minus)
print("CNOT |+>|-> =", out.round(4))
print("   |->|->  =", np.kron(minus, minus).round(4), " -> the control flipped from |+> to |->")
```

## Deutsch's algorithm

Start with $n = 1$. There are four functions $f:\{0,1\}\to\{0,1\}$: two constant ($f \equiv 0$,
$f \equiv 1$) and two balanced ($f(x) = x$, $f(x) = 1 - x$). Is $f$ constant or balanced? Equivalently:
what is $f(0)\oplus f(1)$? Classically you must evaluate both $f(0)$ and $f(1)$: two queries. Deutsch's
algorithm uses one.

```text
 q0: |0> ──[H]──┤     ├──[H]──[M]══  f(0) XOR f(1)
                │ U_f │
 q1: |1> ──[H]──┤     ├────────────  (ancilla, stays |->)
```

**Step 1.** $|0\rangle|1\rangle \xrightarrow{H\otimes H} |{+}\rangle|{-}\rangle = \frac{1}{\sqrt2}(|0\rangle + |1\rangle)|{-}\rangle$.

**Step 2.** Phase kickback:

$$
U_f|{+}\rangle|{-}\rangle = \tfrac{1}{\sqrt2}\big((-1)^{f(0)}|0\rangle + (-1)^{f(1)}|1\rangle\big)|{-}\rangle
= (-1)^{f(0)}\,\tfrac{1}{\sqrt2}\big(|0\rangle + (-1)^{f(0)\oplus f(1)}|1\rangle\big)|{-}\rangle .
$$

(We factored out $(-1)^{f(0)}$ and used $(-1)^{a}(-1)^{b} = (-1)^{a\oplus b}$ for bits.)

**Step 3.** The first qubit is now $|{+}\rangle$ if $f(0) = f(1)$ and $|{-}\rangle$ if not, up to a global
phase. $H$ maps these to $|0\rangle$ and $|1\rangle$:

$$
\longrightarrow\ \pm\,|f(0)\oplus f(1)\rangle|{-}\rangle .
$$

**Step 4.** Measuring qubit 0 gives $f(0)\oplus f(1)$ **with certainty**, after one query.

What happened: the single query evaluated $f$ on a superposition of both inputs, writing both
answers into relative phases. Neither answer can be read out individually (a measurement would
give one random $x$). But the *global property* $f(0)\oplus f(1)$ is a relative phase, which the
final $H$ converts by interference into a definite bit. "Evaluating $f$ on all inputs at once" is
not the speedup by itself; the speedup is that interference extracts a joint property.

## The Hadamard transform

To go to $n$ bits we need to know what $H^{\otimes n}$, a Hadamard on each of $n$ qubits, does to a
basis state.

:::theorem The Hadamard transform
For $x\in\{0,1\}^n$, with $x\cdot z = x_0z_0 \oplus x_1z_1 \oplus \cdots \oplus x_{n-1}z_{n-1}$ (the bitwise
inner product mod 2) and $N = 2^n$,

$$
H^{\otimes n}|x\rangle = \frac{1}{\sqrt N}\sum_{z\in\{0,1\}^n}(-1)^{x\cdot z}|z\rangle .
$$

In particular $H^{\otimes n}|0^n\rangle = \frac{1}{\sqrt N}\sum_z|z\rangle$, the uniform superposition.
:::

:::proof
For one qubit, $H|x_k\rangle = \frac{1}{\sqrt2}\big(|0\rangle + (-1)^{x_k}|1\rangle\big) = \frac{1}{\sqrt2}\sum_{z_k\in\{0,1\}}(-1)^{x_kz_k}|z_k\rangle$.
The tensor product of $n$ such factors is

$$
\bigotimes_{k}\frac{1}{\sqrt2}\sum_{z_k}(-1)^{x_kz_k}|z_k\rangle
= \frac{1}{\sqrt{2^n}}\sum_{z_0,\dots,z_{n-1}}(-1)^{x_0z_0 + \cdots + x_{n-1}z_{n-1}}|z_0\cdots z_{n-1}\rangle ,
$$

expanding the product of sums into a sum over all choices. Since $(-1)^m$ depends only on $m \bmod 2$,
the exponent may be replaced by $x\cdot z$. $\blacksquare$
:::

So $H^{\otimes n}$ is the $N\times N$ matrix with entries $(-1)^{x\cdot z}/\sqrt N$ (a **Walsh-Hadamard**
matrix). It is its own inverse. It is the "Fourier transform over bit strings", and its key property
is the **orthogonality of characters**:

$$
\sum_{x\in\{0,1\}^n}(-1)^{x\cdot z} = \begin{cases}N & z = 0^n\\ 0 & z \ne 0^n\end{cases}
$$

(for $z \ne 0$, flipping one bit $x_k$ where $z_k = 1$ pairs every term with its negative).

```python run
import numpy as np

def apply_1q(state, U, k, n):
    return np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k).reshape(-1)

H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)

def hadamard_all(state, n):
    for k in range(n):
        state = apply_1q(state, H, k, n)
    return state

n, N = 3, 8
x = 0b101
e = np.zeros(N); e[x] = 1
out = hadamard_all(e, n)
formula = np.array([(-1) ** bin(x & z).count("1") for z in range(N)]) / np.sqrt(N)
print("H^3 |101> =", (out * np.sqrt(N)).round(3), "/ sqrt(8)")
print("matches (-1)^(x.z)/sqrt(N)?", np.allclose(out, formula))
```

(`bin(x & z).count("1")` counts the positions where both bit strings have a 1, which is $x\cdot z$
before reducing mod 2.)

## The Deutsch-Jozsa algorithm

Now $f:\{0,1\}^n\to\{0,1\}$, promised constant or balanced. The circuit is Deutsch's with $n$ input qubits:

```text
 x: |0>^n ──/n──[H^n]──┤     ├──[H^n]──[M]══  all zeros?  -> constant : balanced
                       │ U_f │
 y: |1>   ──────[H]────┤     ├────────────── (ancilla in |->)
```

Using the phase oracle directly (kickback makes the ancilla a spectator, so we drop it):

1. $|0^n\rangle \xrightarrow{H^{\otimes n}} \frac{1}{\sqrt N}\sum_x|x\rangle$.
2. $\xrightarrow{O_f} \frac{1}{\sqrt N}\sum_x(-1)^{f(x)}|x\rangle$.
3. $\xrightarrow{H^{\otimes n}} \frac{1}{N}\sum_z\Big[\sum_x(-1)^{f(x)}(-1)^{x\cdot z}\Big]|z\rangle$, using the Hadamard transform on each $|x\rangle$.
4. The amplitude of $|0^n\rangle$ is $\displaystyle a_{0} = \frac{1}{N}\sum_x(-1)^{f(x)}$.
   If $f$ is constant, every term is the same sign: $a_0 = \pm1$, so the measurement gives $0^n$ **with
   certainty**. If $f$ is balanced, half the terms are $+1$ and half $-1$: $a_0 = 0$, so the measurement
   **never** gives $0^n$.
5. Rule: output "constant" if you see all zeros, otherwise "balanced". It is always right, after one query.

:::important Honest accounting of the speedup
* **Deterministic classical** algorithms need $2^{n-1} + 1$ queries in the worst case: after seeing
  $2^{n-1}$ equal answers the function could still be either. Quantum: 1. That is an exponential
  separation, for **exact** (zero-error) algorithms.
* **Randomised classical** algorithms do almost as well as quantum ones: query $k$ random inputs and say
  "constant" if all answers agree. With independently chosen random inputs, a balanced function
  fools this with probability exactly $2^{1-k}$ (each answer is a fair coin, and all $k$ must agree). Ten queries
  give error below $0.2\%$ for every $n$. So Deutsch-Jozsa shows no exponential speedup over
  **bounded-error** classical computation.

Its importance is conceptual: it was the first example (1992) of a quantum algorithm beating every
deterministic classical one exponentially, and it inspired Simon's and Shor's algorithms, where the
quantum advantage survives against randomised algorithms too.
:::

## The Bernstein-Vazirani algorithm

Now the oracle computes $f_s(x) = s\cdot x \bmod 2$ for a hidden $s\in\{0,1\}^n$. Find $s$. Classically,
each query returns one bit of information and there are $2^n$ possible $s$, so you need at least $n$
queries, even with randomness; querying $x = 0\cdots010\cdots0$ (a single 1 in position $k$) returns
$s_k$, so $n$ suffice. Quantumly: run **the same circuit as Deutsch-Jozsa**.

After step 2 the state is $\frac{1}{\sqrt N}\sum_x(-1)^{s\cdot x}|x\rangle$, which by the Hadamard-transform
theorem is exactly $H^{\otimes n}|s\rangle$. Since $H^{\otimes n}$ is its own inverse, step 3 gives
$|s\rangle$: measuring reads out all $n$ bits of $s$, with certainty, after **one** query. In the language
of step 3 above, the amplitude of $|z\rangle$ is $\frac1N\sum_x(-1)^{(s\oplus z)\cdot x}$, which is 1 for
$z = s$ and 0 otherwise by the orthogonality of characters.

The BV oracle has a beautiful circuit. $f_s(x) = \bigoplus_{k: s_k = 1}x_k$, so $U_{f_s}$ is just a CNOT
from every input qubit $k$ with $s_k = 1$ onto the ancilla:

```text
 s = 101:
 x0: ─────────[H]──●───────────[H]──[M]══ 1
                   │
 x1: ─────────[H]──┼───────────[H]──[M]══ 0
                   │
 x2: ─────────[H]──┼────●──────[H]──[M]══ 1
                   │    │
 y : ──[X]────[H]──⊕────⊕──────────────── (|->)
```

With the ancilla in $|{-}\rangle$, each CNOT kicks back a $Z$ onto its control, so the oracle is
$Z^{s_0}\otimes Z^{s_1}\otimes\cdots$ on the inputs, and $HZH = X$ turns each of those into a bit flip
of a $|0\rangle$: the algorithm is "secretly" just $n$ independent single-qubit circuits. That viewpoint
also tells you that BV's advantage, $n$ versus 1, is only polynomial; its importance is again the
interference mechanism, and the fact that, unlike DJ, the separation holds even against randomised
classical algorithms.

```python run
import numpy as np

def hadamard_all(state, n):
    psi = state.reshape([2] * n)
    H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    for k in range(n):
        psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def phase_signs(f, n):
    return np.array([(-1) ** f(x) for x in range(2 ** n)], dtype=float)

def run_dj_circuit(f, n):
    state = np.zeros(2 ** n); state[0] = 1
    state = hadamard_all(state, n)
    state = phase_signs(f, n) * state        # the oracle: one query
    state = hadamard_all(state, n)
    return np.abs(state) ** 2                # outcome probabilities

n = 6
rng = np.random.default_rng(0)
balanced_table = rng.permutation([0] * 32 + [1] * 32)
tests = {"constant 0": lambda x: 0,
         "constant 1": lambda x: 1,
         "parity of x": lambda x: bin(x).count("1") % 2,
         "random balanced": lambda x: int(balanced_table[x])}
for name, f in tests.items():
    p = run_dj_circuit(f, n)
    print(f"Deutsch-Jozsa, {name:16}: P(000000) = {p[0]:.3f} ->", "constant" if p[0] > 0.5 else "balanced")

s = 0b101101
p = run_dj_circuit(lambda x: bin(s & x).count("1") % 2, n)
print("\nBernstein-Vazirani, hidden s = 101101: most likely outcome",
      format(int(np.argmax(p)), "06b"), "with probability", p.max().round(6))
```

:::example Deutsch's algorithm for f(x) = NOT x
**Problem.** Trace Deutsch's algorithm, including the ancilla, for the balanced function $f(x) = 1 - x$
($f(0) = 1$, $f(1) = 0$), and check the output.

**Plan.** Write the two-qubit state after each step using the bit oracle explicitly, not the kickback
shortcut, to see the kickback happen.

**Solution.**

1. Start $|0\rangle|1\rangle$. After $H\otimes H$:
   $\frac12(|0\rangle + |1\rangle)(|0\rangle - |1\rangle) = \frac12(|00\rangle - |01\rangle + |10\rangle - |11\rangle)$.
2. Apply $U_f|x\rangle|y\rangle = |x\rangle|y\oplus f(x)\rangle$. For $x = 0$, $f = 1$: $|00\rangle\to|01\rangle$, $|01\rangle\to|00\rangle$.
   For $x = 1$, $f = 0$: unchanged. Result: $\frac12(|01\rangle - |00\rangle + |10\rangle - |11\rangle)$.
3. Factor: $= \frac12\big(-(|00\rangle - |01\rangle) + (|10\rangle - |11\rangle)\big) = \frac{1}{\sqrt2}(-|0\rangle + |1\rangle)\otimes|{-}\rangle = -|{-}\rangle|{-}\rangle$.
   The ancilla is still $|{-}\rangle$; the first qubit went from $|{+}\rangle$ to $|{-}\rangle$ (with global phase $-1$).
4. $H$ on qubit 0: $-|1\rangle|{-}\rangle$. Measuring qubit 0 gives $1 = f(0)\oplus f(1)$: balanced. ✓

**Check.** The formula $\pm|f(0)\oplus f(1)\rangle$ predicts $|1\rangle$ with sign $(-1)^{f(0)} = -1$, matching step 4.
:::

:::example Bernstein-Vazirani by hand for n = 2
**Problem.** Let $s = 11$, so $f(x) = x_0\oplus x_1$. Trace the input register through the algorithm.

**Plan.** Use the phase-oracle form: uniform superposition, signs $(-1)^{s\cdot x}$, Hadamards.

**Solution.**

1. $H^{\otimes2}|00\rangle = \frac12(|00\rangle + |01\rangle + |10\rangle + |11\rangle)$.
2. Signs $(-1)^{x_0\oplus x_1}$ are $+, -, -, +$: $\frac12(|00\rangle - |01\rangle - |10\rangle + |11\rangle)$.
3. Recognise it as $|{-}\rangle|{-}\rangle$ (from lesson 4, exercise 1) $= H^{\otimes2}|11\rangle$.
4. $H^{\otimes 2}$ again gives $|11\rangle = |s\rangle$. Measuring yields $s = 11$ with certainty.

**Check.** The function $x_0\oplus x_1$ is also *balanced*, so Deutsch-Jozsa on it gives a nonzero
string, here $11$, consistent with "balanced". Every BV function with $s \ne 0$ is balanced, and the
DJ circuit on it returns $s$.
:::

:::warning Common mistakes
1. **Starting the ancilla in $|0\rangle$.** Then $U_f$ writes $f(x)$ into the ancilla and entangles it with the input instead of kicking back a phase, and the interference is destroyed. The ancilla must be $|{-}\rangle$ ($X$ then $H$ on $|0\rangle$).
2. **Forgetting the final Hadamards.** Before them the answer is in relative phases; measuring then gives a uniformly random $x$ and no information.
3. **Thinking "the quantum computer tries all inputs and picks the answer".** It cannot read out $f$ on all inputs; it extracts one global property through interference. Problems without such structure (lesson 7) get at most a square-root speedup.
4. **Overstating Deutsch-Jozsa.** Its exponential advantage is over *exact* classical algorithms; a randomised classical algorithm solves it with tiny error in a constant number of queries.
5. **Mixing up $x\cdot z$ with an integer product.** It is the parity of the bitwise AND: `bin(x & z).count("1") % 2`, not `x * z`.
:::

:::quiz Quick check
- q: 'What does $U_f$ do to $|x\rangle|{-}\rangle$?'
  options:
    - '$|x\rangle|f(x)\rangle$'
    - '$(-1)^{f(x)}|x\rangle|{-}\rangle$'
    - '$|x\rangle|{-}\rangle$ for all $f$'
    - '$|f(x)\rangle|{-}\rangle$'
  answer: B
  solution: |
    1. $U_f|x\rangle|{-}\rangle = \frac{1}{\sqrt2}(|x\rangle|f(x)\rangle - |x\rangle|1\oplus f(x)\rangle)$.
    2. If $f(x) = 0$ this is $|x\rangle|{-}\rangle$; if $f(x) = 1$ the two terms swap and it is $-|x\rangle|{-}\rangle$.
    3. So **B**: phase kickback. A is what happens with the ancilla in $|0\rangle$; C ignores the sign, which is a relative phase once $x$ is in superposition; D is not even unitary.
- q: 'In Deutsch-Jozsa with $n = 3$, what is the amplitude of $|000\rangle$ just before measurement for $f(x) = 1$ on exactly two of the eight inputs (a function that breaks the promise)?'
  options: ['$0$', '$\frac12$', '$\frac14$', '$1$']
  answer: B
  solution: |
    1. $a_0 = \frac1N\sum_x(-1)^{f(x)}$ with $N = 8$.
    2. Six inputs give $+1$ and two give $-1$: the sum is $6 - 2 = 4$.
    3. $a_0 = 4/8 = \frac12$, so $P(000) = \frac14$. **B**.
    4. $0$ is the balanced case and $1$ the constant case; $\frac14$ is the probability, not the amplitude.
- q: 'Which statements about Bernstein-Vazirani are true? Select all that apply.'
  type: multi
  options:
    - 'It finds the hidden string $s$ with one query, with certainty.'
    - 'A randomised classical algorithm needs about $n$ queries to find $s$.'
    - 'It gives an exponential speedup over randomised classical algorithms.'
    - 'It uses the same circuit as Deutsch-Jozsa.'
  answer: [A, B, D]
  solution: |
    1. A: after the oracle the register is $H^{\otimes n}|s\rangle$; the final Hadamards give $|s\rangle$ exactly.
    2. B: each classical query returns one bit and $s$ has $n$ bits of entropy, so about $n$ queries are needed; $n$ suffice.
    3. C is false: $n$ versus 1 is a linear, polynomial gap, not exponential.
    4. D: yes, the circuit is identical; only the promise on $f$ differs.
    5. Correct set: **A, B and D**.
- q: 'What is $\sum_{x\in\{0,1\}^3}(-1)^{x\cdot z}$ for $z = 010$?'
  options: ['$8$', '$0$', '$-8$', '$4$']
  answer: B
  solution: |
    1. $x\cdot z = x_1$ (only the middle bit of $z$ is 1).
    2. Half of the 8 strings have $x_1 = 0$ (term $+1$) and half have $x_1 = 1$ (term $-1$).
    3. The sum is $4 - 4 = 0$. **B**. Only $z = 000$ gives $8$: the orthogonality of characters.
:::

## Exercises

:::exercise [easy] Deutsch for a constant function
Trace Deutsch's algorithm (with the ancilla) for $f \equiv 1$ and show that it outputs 0.

:::solution
1. After $H\otimes H$: $|{+}\rangle|{-}\rangle = \frac12(|00\rangle - |01\rangle + |10\rangle - |11\rangle)$.
2. $f \equiv 1$ flips the ancilla for both inputs: $|x0\rangle \leftrightarrow |x1\rangle$, so the state becomes
   $\frac12(|01\rangle - |00\rangle + |11\rangle - |10\rangle) = -|{+}\rangle|{-}\rangle$.
3. $H$ on qubit 0: $-|0\rangle|{-}\rangle$. Measuring gives 0, meaning $f(0)\oplus f(1) = 0$: constant. ✓

The oracle produced only a global phase $-1$: a constant function gives every input the same phase,
which carries no relative information, and the final $H$ returns the input register to $|0\rangle$.
:::
:::

:::exercise [easy] Phase oracle from a truth table
Write `phase_signs(table)` that takes a truth table (a list of 0s and 1s, entry $x$ being $f(x)$,
length $2^n$) and returns the NumPy array of $(-1)^{f(x)}$, and `apply_phase_oracle(state, table)`
that applies $O_f$ to a state vector.

```python starter
import numpy as np

def phase_signs(table):
    pass

def apply_phase_oracle(state, table):
    pass
```
```python tests
import numpy as np
assert np.allclose(phase_signs([0, 1, 1, 0]), [1, -1, -1, 1])
assert np.allclose(phase_signs([1, 1]), [-1, -1])
uniform = np.ones(4) / 2
assert np.allclose(apply_phase_oracle(uniform, [0, 0, 0, 1]), [0.5, 0.5, 0.5, -0.5])
v = np.array([0.6, 0.8j])
assert np.allclose(apply_phase_oracle(v, [0, 1]), [0.6, -0.8j])
assert np.isclose(np.linalg.norm(apply_phase_oracle(uniform, [1, 0, 1, 1])), 1), "oracles preserve norm"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def phase_signs(table):
    return 1.0 - 2.0 * np.asarray(table, dtype=float)      # 0 -> +1, 1 -> -1

def apply_phase_oracle(state, table):
    return phase_signs(table) * np.asarray(state)
```
$(-1)^{b} = 1 - 2b$ for a bit $b$, which vectorises nicely. Because $O_f$ is diagonal, applying it is an
elementwise product: $O(2^n)$ work and no matrix. This is how every serious state-vector simulator
applies diagonal gates and oracles.
:::
:::

:::exercise [medium] A fast Hadamard transform
Write `hadamard_all(state, n)` returning $H^{\otimes n}$ applied to an `n`-qubit state, in $O(n2^n)$
time, without building a $2^n\times2^n$ matrix.

```python starter
import numpy as np

def hadamard_all(state, n):
    # your code here
    pass
```
```python tests
import numpy as np
from functools import reduce
H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
rng = np.random.default_rng(3)
for n in (1, 2, 3, 5):
    v = rng.normal(size=2**n) + 1j * rng.normal(size=2**n)
    assert np.allclose(hadamard_all(v, n), reduce(np.kron, [H] * n) @ v), f"n = {n}"
n = 4
e = np.zeros(16); e[0] = 1
assert np.allclose(hadamard_all(e, n), np.ones(16) / 4), "uniform superposition"
x = 0b1011
e = np.zeros(16); e[x] = 1
formula = np.array([(-1) ** bin(x & z).count("1") for z in range(16)]) / 4
assert np.allclose(hadamard_all(e, n), formula)
v = rng.normal(size=16)
assert np.allclose(hadamard_all(hadamard_all(v, 4), 4), v), "H^n is its own inverse"
print("All tests passed!")
```

:::hint
Loop over the $n$ axes of `state.reshape([2] * n)` and apply $H$ to each with `tensordot` and
`moveaxis`. Each pass is $O(2^n)$.
:::

:::solution
```python
import numpy as np

def hadamard_all(state, n):
    H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    psi = np.asarray(state).reshape([2] * n)
    for k in range(n):
        psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [k])), 0, k)
    return psi.reshape(-1)
```
$H^{\otimes n} = (H\otimes I\cdots)(I\otimes H\cdots)\cdots$: the single-qubit Hadamards act on different qubits,
commute, and can be applied one at a time, each touching every amplitude once. That gives $n\cdot2^n$
operations instead of $4^n$, the same idea as the fast Walsh-Hadamard transform (and as the FFT).
:::
:::

:::exercise [medium] Deutsch-Jozsa as a function
Write `deutsch_jozsa(table)` that takes the truth table of a function promised to be constant or
balanced (length $2^n$) and returns `"constant"` or `"balanced"`, by simulating the circuit
(Hadamards, phase oracle, Hadamards) and looking at the probability of $|0^n\rangle$. Also count
queries: your simulation should apply the oracle exactly once.

```python starter
import numpy as np

def deutsch_jozsa(table):
    # your code here
    pass
```
```python tests
import numpy as np
rng = np.random.default_rng(8)
for n in (1, 2, 3, 6, 9):
    N = 2 ** n
    assert deutsch_jozsa([0] * N) == "constant"
    assert deutsch_jozsa([1] * N) == "constant"
    for _ in range(5):
        t = rng.permutation([0] * (N // 2) + [1] * (N // 2))
        assert deutsch_jozsa(list(t)) == "balanced", f"failed on n={n}"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def deutsch_jozsa(table):
    N = len(table)
    n = int(round(np.log2(N)))
    H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)

    def hadamard_all(psi):
        psi = psi.reshape([2] * n)
        for k in range(n):
            psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [k])), 0, k)
        return psi.reshape(-1)

    state = np.zeros(N); state[0] = 1
    state = hadamard_all(state)
    state = (1 - 2 * np.asarray(table, dtype=float)) * state   # the single query
    state = hadamard_all(state)
    p0 = abs(state[0]) ** 2
    return "constant" if p0 > 0.5 else "balanced"
```
By the derivation, $P(0^n)$ is exactly 1 for constant and exactly 0 for balanced functions, so any
threshold strictly between works; $\frac12$ is robust to rounding. On real noisy hardware you would
take several shots and decide by majority. (Of course, a simulator that reads the whole truth table to
build the oracle has secretly made $2^n$ classical queries: simulating the quantum advantage costs
classical work. That is the point of building quantum hardware.)
:::
:::

:::exercise [medium] CNOT in the Hadamard basis
1. Show that CNOT$_{0\to1}$ with its target in $|{-}\rangle$ applies $Z$ to its control: $\mathrm{CNOT}(|c\rangle|{-}\rangle) = (Z|c\rangle)|{-}\rangle$ for $c\in\{0,1\}$.
2. Show that $(H\otimes H)\,\mathrm{CNOT}_{0\to1}\,(H\otimes H) = \mathrm{CNOT}_{1\to0}$: in the X basis, control and target swap roles.

:::hint
For part 2, use $\mathrm{CNOT}_{0\to1} = |0\rangle\langle0|\otimes I + |1\rangle\langle1|\otimes X = \frac12\big(I\otimes I + Z\otimes I + I\otimes X - Z\otimes X\big)$ and conjugate each Pauli.
:::

:::solution
1. $\mathrm{CNOT}|0\rangle|{-}\rangle = |0\rangle|{-}\rangle$, and $\mathrm{CNOT}|1\rangle|{-}\rangle = |1\rangle X|{-}\rangle = -|1\rangle|{-}\rangle$. So the
   control picks up $(-1)^c$, which is $Z|c\rangle$. This is phase kickback with $f(c) = c$.
2. Write $|0\rangle\langle0| = \frac{I+Z}{2}$ and $|1\rangle\langle1| = \frac{I-Z}{2}$:
   $\mathrm{CNOT}_{0\to1} = \frac{I+Z}{2}\otimes I + \frac{I-Z}{2}\otimes X = \frac12(II + ZI + IX - ZX)$.
   Conjugating by $H\otimes H$ swaps $X\leftrightarrow Z$ on each qubit (and $HIH = I$):
   $\frac12(II + XI + IZ - XZ) = I\otimes\frac{I+Z}{2} + X\otimes\frac{I-Z}{2} = I\otimes|0\rangle\langle0| + X\otimes|1\rangle\langle1|$,
   which is CNOT with control qubit 1 and target qubit 0. $\blacksquare$

"Which qubit is the control" is basis-dependent: information can flow "backwards" through a CNOT in
the X basis. Phase kickback is exactly this backwards flow.
:::
:::

:::exercise [hard] Bernstein-Vazirani with a real oracle circuit
Simulate the full $(n+1)$-qubit BV circuit, with the oracle built **only from CNOT gates** onto an
ancilla (qubit $n$, the last one). Write `bv(s_bits)` taking a string such as `"1011"`, and returning
the measured string of the first $n$ qubits (the most likely outcome; it should be certain). Helpers
are provided.

```python starter
import numpy as np

def apply_1q(state, U, k, n):
    return np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k).reshape(-1)

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)
    idx = [slice(None)] * n; idx[c] = 1
    tt = t if t < c else t - 1
    psi[tuple(idx)] = np.moveaxis(np.tensordot(U, psi[tuple(idx)], axes=([1], [tt])), 0, tt)
    return psi.reshape(-1)

H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
X = np.array([[0, 1], [1, 0]], dtype=complex)

def bv(s_bits):
    # your code here
    pass
```
```python tests
import numpy as np
for s in ["1", "0", "10", "11", "101", "0000", "1011", "110010", "1111111"]:
    assert bv(s) == s, f"hidden {s}, got {bv(s)}"
print("All tests passed!")
```

:::hint
Total qubits $m = n + 1$. Start in $|0\rangle^{\otimes m}$; apply $X$ then $H$ to the ancilla; $H$ to each input; a
CNOT from input $k$ to the ancilla for each $k$ with $s_k = 1$; $H$ to each input. The probability of input
string $z$ is the sum over the ancilla: `probs.reshape(2 ** n, 2).sum(axis=1)`.
:::

:::solution
```python
import numpy as np

def apply_1q(state, U, k, n):
    return np.moveaxis(np.tensordot(U, state.reshape([2] * n), axes=([1], [k])), 0, k).reshape(-1)

def apply_controlled(state, U, c, t, n):
    psi = np.array(state, dtype=complex).reshape([2] * n)
    idx = [slice(None)] * n; idx[c] = 1
    tt = t if t < c else t - 1
    psi[tuple(idx)] = np.moveaxis(np.tensordot(U, psi[tuple(idx)], axes=([1], [tt])), 0, tt)
    return psi.reshape(-1)

H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
X = np.array([[0, 1], [1, 0]], dtype=complex)

def bv(s_bits):
    n = len(s_bits)
    m = n + 1                                   # qubit n is the ancilla
    state = np.zeros(2 ** m, dtype=complex); state[0] = 1
    state = apply_1q(state, X, n, m)            # ancilla |1>
    for k in range(m):
        state = apply_1q(state, H, k, m)        # inputs |+>, ancilla |->
    for k, bit in enumerate(s_bits):            # the oracle: CNOTs onto the ancilla
        if bit == "1":
            state = apply_controlled(state, X, k, n, m)
    for k in range(n):
        state = apply_1q(state, H, k, m)
    probs = (np.abs(state) ** 2).reshape(2 ** n, 2).sum(axis=1)   # ignore the ancilla
    return format(int(np.argmax(probs)), f"0{n}b")
```
The CNOTs compute $y\oplus\bigoplus_{k:s_k=1}x_k = y\oplus(s\cdot x)$, which is $U_{f_s}$. With the ancilla in
$|{-}\rangle$ each CNOT kicks back $Z$ onto its control, and the final Hadamards turn $Z^{s_k}$ into a flip of
qubit $k$ exactly when $s_k = 1$. Because the ancilla is the least significant qubit, reshaping the
probabilities to $(2^n, 2)$ and summing over the last axis marginalises it out. The output is certain:
`probs` is 1 at index $s$.
:::
:::

:::exercise [hard] Deutsch-Jozsa without the promise
Let $f:\{0,1\}^n\to\{0,1\}$ be **any** function with exactly $w$ inputs mapping to 1, and $N = 2^n$.
1. Show that the DJ circuit outputs $0^n$ with probability $\left(1 - \frac{2w}{N}\right)^2$.
2. A randomised classical tester queries $k$ uniformly random inputs (with replacement) and says
   "constant" if all answers agree. For a balanced $f$, show it errs with probability exactly $2^{1-k}$.
3. For $n = 20$ and a target error below $10^{-6}$, how many queries does the classical tester need?
   How many does the deterministic classical algorithm need? And DJ?

:::solution
1. The amplitude of $0^n$ is $a_0 = \frac1N\sum_x(-1)^{f(x)} = \frac{(N - w) - w}{N} = 1 - \frac{2w}{N}$, so
   $P(0^n) = (1 - 2w/N)^2$. It is 1 for $w \in \{0, N\}$ (constant), 0 for $w = N/2$ (balanced), and
   in between otherwise: DJ measures how far $f$ is from balanced.
2. For balanced $f$ each query independently returns 0 or 1 with probability $\frac12$. The tester errs
   when all $k$ answers agree: all zeros ($2^{-k}$) or all ones ($2^{-k}$), total $2^{1-k}$.
3. $2^{1-k} < 10^{-6}$ needs $k - 1 > 6\log_2 10 \approx 19.93$, so $k = 21$ queries, **independent of $n$**.
   The deterministic algorithm needs $2^{19} + 1 = 524\,289$ queries for $n = 20$. DJ needs 1.

So against exact classical algorithms the gap is $1$ versus half a million; against a randomised
algorithm allowed a one-in-a-million error it is 1 versus 21. In complexity-theory terms, DJ gives an oracle
separation of exact quantum from deterministic classical computation (EQP versus P), but not of BQP from BPP. Bernstein-Vazirani (and, much more strongly,
Simon's and Shor's algorithms) give separations that survive randomness.
:::
:::

:::summary
- In the **query model** we count oracle calls. The **bit oracle** $U_f|x\rangle|y\rangle = |x\rangle|y\oplus f(x)\rangle$ is unitary (its own inverse); the **phase oracle** is $O_f|x\rangle = (-1)^{f(x)}|x\rangle$.
- **Phase kickback**: with the ancilla in $|{-}\rangle$, $U_f$ acts as $O_f$ on the inputs. Generally, controlling a gate on its eigenvector turns the eigenvalue into a relative phase on the control.
- **Hadamard transform**: $H^{\otimes n}|x\rangle = N^{-1/2}\sum_z(-1)^{x\cdot z}|z\rangle$, and $\sum_x(-1)^{x\cdot z} = N\delta_{z,0}$.
- **Deutsch**: one query gives $f(0)\oplus f(1)$. **Deutsch-Jozsa**: amplitude of $0^n$ is $\frac1N\sum_x(-1)^{f(x)}$, so one query tells constant ($\pm1$) from balanced ($0$).
- **Bernstein-Vazirani**: the same circuit returns $s$ for $f(x) = s\cdot x$, using one query instead of $n$; its oracle is a fan of CNOTs.
- The pattern of every algorithm here: **superpose, query (phases), interfere, measure**. Be honest about speedups: DJ's exponential gap is over exact classical algorithms only.
:::
