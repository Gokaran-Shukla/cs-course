---
title: "Variational algorithms: VQE and QAOA"
minutes: 110
objectives:
  - "State and prove the variational principle and explain the hybrid quantum-classical loop of VQE"
  - "Estimate the energy of a Pauli-sum Hamiltonian from measurements, and work out the shot cost of a target precision"
  - "Derive the parameter-shift rule and use it to compute exact gradients of circuit expectation values"
  - "Run VQE for the hydrogen molecule and a spin chain, and QAOA for MaxCut, on a NumPy simulator"
  - "Explain the main obstacles: expressibility, local minima, barren plateaus and measurement cost"
---

Phase estimation can measure a molecule's energy to any precision, but it needs millions of
error-corrected gates. Today's machines have a few hundred noisy qubits that lose coherence after
a few hundred layers of gates. Is there anything useful a *short* circuit can do? In 2014 Peruzzo
and colleagues proposed a compromise: let the quantum computer do only what it is good at, preparing
and measuring a highly entangled state, and let a classical computer do the rest, steering the
circuit's parameters downhill towards the lowest energy. This is the **variational quantum
eigensolver** (VQE). Its sibling for optimisation problems is the **quantum approximate optimisation
algorithm** (QAOA). This lesson builds both, finds the bond energy of a hydrogen molecule to
chemical accuracy, and is honest about why neither has yet beaten a classical computer.

## The variational principle and the VQE loop

:::theorem Variational principle
For any Hermitian $H$ with smallest eigenvalue $E_0$ and any normalised state $|\psi\rangle$,
$$
\langle\psi|H|\psi\rangle \ge E_0 ,
$$
with equality exactly when $|\psi\rangle$ is a ground state.
:::

*Proof.* Expand $|\psi\rangle = \sum_jc_j|u_j\rangle$ in the eigenbasis $H|u_j\rangle = E_j|u_j\rangle$. Then $\langle\psi|H|\psi\rangle = \sum_j|c_j|^2E_j \ge \sum_j|c_j|^2E_0 = E_0$,
since the weights $|c_j|^2$ are non-negative and sum to 1. Equality needs all the weight on eigenvalue $E_0$. $\square$

So every state gives an **upper bound** on the ground-state energy, and the lower the bound the better the state. VQE searches a family of states
$|\psi(\boldsymbol\theta)\rangle = U(\boldsymbol\theta)|0\rangle$, called the **ansatz**, prepared by a parameterised circuit:

1. **Prepare** $|\psi(\boldsymbol\theta)\rangle$ on the quantum computer.
2. **Measure** the energy $E(\boldsymbol\theta) = \langle\psi(\boldsymbol\theta)|H|\psi(\boldsymbol\theta)\rangle$ by sampling (next section).
3. **Update** $\boldsymbol\theta$ with a classical optimiser and repeat until $E$ stops decreasing.

The circuit can be shallow, and each run is short, which is why VQE suits noisy hardware. The price is that you get only the best energy *within
the ansatz*, and you have to measure it statistically.

**The hydrogen molecule.** A standard small benchmark is $\mathrm{H}_2$ in the minimal STO-3G basis at bond length $0.735$ Å. After mapping fermions to
qubits (the parity mapping) and removing two qubits by symmetry, the electronic Hamiltonian is a two-qubit Pauli sum,
$$
H = g_0\,II + g_1\,IZ + g_2\,ZI + g_3\,ZZ + g_4\,XX ,
$$
with $g_0 = -1.052373$, $g_1 = 0.397937$, $g_2 = -0.397937$, $g_3 = -0.011280$, $g_4 = 0.180931$ hartree (these are the coefficients used in the
Qiskit tutorials; the electronic structure package that computes them is not needed here). The nuclear repulsion $0.719969$ hartree is added at
the end. The ground state lives in the span of $|01\rangle$ and $|10\rangle$, so a one-parameter ansatz suffices:
$$
|\psi(\theta)\rangle = X_1\,\mathrm{CNOT}_{0\to1}\,R_y(\theta)_0\,|00\rangle = \cos\tfrac\theta2|01\rangle + \sin\tfrac\theta2|10\rangle .
$$

```python run
import numpy as np

I2 = np.eye(2); X = np.array([[0, 1], [1, 0]]); Z = np.diag([1.0, -1.0])
G = {"II": -1.052373245772859, "IZ": 0.39793742484318045, "ZI": -0.39793742484318045,
     "ZZ": -0.01128010425623538, "XX": 0.18093119978423156}
NUC = 0.7199689944489797
mats = {"I": I2, "X": X, "Z": Z}
H = sum(c * np.kron(mats[p[0]], mats[p[1]]) for p, c in G.items())

def ansatz(theta):
    return np.array([0, np.cos(theta / 2), np.sin(theta / 2), 0])   # |00>,|01>,|10>,|11>

thetas = np.linspace(-np.pi, np.pi, 721)
E = np.array([ansatz(t) @ H @ ansatz(t) for t in thetas])
k = np.argmin(E)
exact = np.linalg.eigvalsh(H)[0]
print(f"best theta = {thetas[k]:.4f},  VQE energy = {E[k] + NUC:.6f} Ha")
print(f"exact (full configuration interaction) = {exact + NUC:.6f} Ha")
print(f"error = {abs(E[k] - exact) * 1000:.4f} mHa  (chemical accuracy is 1.6 mHa)")
print("Hartree-Fock state |01> gives", (ansatz(0) @ H @ ansatz(0) + NUC).round(6), "Ha")
```

The Hartree-Fock state $|01\rangle$ ($\theta = 0$) misses about $20$ millihartree of **correlation energy**; one rotation recovers it. Chemists call an error
below $1.6$ mHa (1 kcal/mol) **chemical accuracy**.

## Measuring the energy

A quantum computer cannot output $\langle\psi|H|\psi\rangle$; it outputs bit strings. Write $H = \sum_jc_jP_j$ and estimate each $\langle P_j\rangle$ separately.
A Pauli string is measured by rotating each qubit into the $Z$ basis ($H$ for an $X$ factor, $HS^\dagger$ for a $Y$ factor, as in lesson 4) and measuring all
qubits; each shot gives the eigenvalue $\pm1$ equal to the parity of the outcome bits on the string's support.

**Shot noise.** A single shot of $P_j$ is a $\pm1$ random variable with mean $\langle P_j\rangle$ and variance $1 - \langle P_j\rangle^2$. With $S_j$ shots for term $j$, the estimate
$\hat E = \sum_jc_j\overline{P_j}$ has variance
$$
\mathrm{Var}(\hat E) = \sum_j\frac{c_j^2\,(1 - \langle P_j\rangle^2)}{S_j} .
$$
Minimising the total $S = \sum_jS_j$ for a target variance $\epsilon^2$ (a Lagrange multiplier calculation) gives $S_j\propto|c_j|\sqrt{1-\langle P_j\rangle^2}$, and in the worst case
$$
S \approx \frac{\big(\sum_j|c_j|\big)^2}{\epsilon^2}.
$$
For chemical accuracy $\epsilon = 1.6\times10^{-3}$ and $\mathrm{H}_2$'s $\sum|c_j| \approx 1$ (the constant $II$ term needs no measurement) that is up to about
400,000 shots *per energy evaluation*, and an optimisation needs hundreds of evaluations. For real molecules $\sum_j|c_j|$ grows quickly with size, and this **measurement cost** is often the bottleneck of VQE.

**Grouping.** Terms that commute qubit by qubit (on each qubit the two strings have the same Pauli or one has $I$) can be measured from the *same* shots.
For $\mathrm{H}_2$, $\{II, IZ, ZI, ZZ\}$ are all read from one $Z$-basis measurement and $XX$ from one $X$-basis measurement: two circuits instead of five.

```python run
import numpy as np

G = {"II": -1.052373245772859, "IZ": 0.39793742484318045, "ZI": -0.39793742484318045,
     "ZZ": -0.01128010425623538, "XX": 0.18093119978423156}
H1 = np.array([[1, 1], [1, -1]]) / np.sqrt(2)

def ansatz(theta):
    return np.array([0, np.cos(theta / 2), np.sin(theta / 2), 0])

def sample_bits(psi, shots, rng):
    p = np.abs(psi) ** 2
    idx = rng.choice(4, size=shots, p=p / p.sum())
    return (idx >> 1) & 1, idx & 1                       # bits of qubit 0 and qubit 1

def energy_from_shots(theta, shots, rng):
    psi = ansatz(theta)
    b0, b1 = sample_bits(psi, shots, rng)                # Z-basis group
    z0, z1 = 1 - 2 * b0, 1 - 2 * b1
    E = G["II"] + G["IZ"] * z1.mean() + G["ZI"] * z0.mean() + G["ZZ"] * (z0 * z1).mean()
    b0, b1 = sample_bits(np.kron(H1, H1) @ psi, shots, rng)   # X-basis group: rotate, then measure Z
    E += G["XX"] * ((1 - 2 * b0) * (1 - 2 * b1)).mean()
    return E

rng = np.random.default_rng(0)
theta = -0.2235
exact = ansatz(theta) @ sum(c * np.kron(*[{"I": np.eye(2), "Z": np.diag([1, -1]), "X": np.array([[0, 1], [1, 0]])}[ch] for ch in p])
                            for p, c in G.items()) @ ansatz(theta)
for shots in (100, 1000, 10000, 100000):
    est = [energy_from_shots(theta, shots, rng) for _ in range(200)]
    print(f"shots={shots:6d}: mean {np.mean(est):.5f}  spread (std) {np.std(est)*1000:7.2f} mHa   exact {exact:.5f}")
```

The spread falls like $1/\sqrt{\text{shots}}$: a hundred times more shots for ten times more precision. To get below $1.6$ mHa here you need a few times
$10^4$ shots per group, fewer than the worst case because near an eigenstate the energy hardly fluctuates from shot to shot.

## Gradients: the parameter-shift rule

Optimisers work best with gradients, but finite differences are fragile when every energy carries shot noise: dividing a noisy difference by a small step
amplifies the noise. Quantum circuits allow something better.

:::theorem Parameter-shift rule
Suppose $\theta$ enters the circuit only through one gate $e^{-i\theta P/2}$ with $P$ a Pauli string (for example $R_x, R_y, R_z$ or a Pauli-string
exponential from lesson 4). Then for any observable,
$$
\frac{\partial E}{\partial\theta} = \frac{E(\theta + \pi/2) - E(\theta - \pi/2)}{2}\quad\text{exactly.}
$$
:::

*Proof.* Write the circuit as $V_2\,e^{-i\theta P/2}\,V_1$. Using $e^{-i\theta P/2} = \cos\frac\theta2 I - i\sin\frac\theta2 P$, the state is a combination of two fixed
vectors with coefficients $\cos\frac\theta2$ and $\sin\frac\theta2$, so $E(\theta) = \langle\psi(\theta)|O|\psi(\theta)\rangle$ is a combination of $\cos^2\frac\theta2$, $\sin^2\frac\theta2$ and
$\sin\frac\theta2\cos\frac\theta2$, that is, $E(\theta) = a + b\cos\theta + c\sin\theta$ for constants $a, b, c$. Then
$E'(\theta) = -b\sin\theta + c\cos\theta$, while
$\frac12[E(\theta + \frac\pi2) - E(\theta - \frac\pi2)] = \frac12[b(\cos(\theta+\frac\pi2) - \cos(\theta-\frac\pi2)) + c(\sin(\theta+\frac\pi2) - \sin(\theta-\frac\pi2))] = -b\sin\theta + c\cos\theta$. $\square$

The shifts are large ($\pm\pi/2$), so the two energies differ by an $O(1)$ amount and shot noise is not amplified. Each partial derivative costs two energy
evaluations, so a gradient of $d$ parameters costs $2d$: the quantum version of backpropagation does *not* exist, a real disadvantage compared with
classical neural networks.

```python run
import numpy as np

def ry(t):
    c, s = np.cos(t / 2), np.sin(t / 2)
    return np.array([[c, -s], [s, c]])

def apply_1q(psi, U, q, n):
    return np.moveaxis(np.tensordot(U, psi.reshape([2] * n), axes=([1], [q])), 0, q).reshape(-1)

def cnot_chain(psi, n):
    T = psi.reshape([2] * n)
    for q in range(n - 1):
        T = T.copy(); idx = [slice(None)] * n; idx[q] = 1
        T[tuple(idx)] = np.flip(T[tuple(idx)], axis=q)     # flips qubit q+1 where qubit q is 1
    return T.reshape(-1)

def circuit(params, n, L):
    psi = np.zeros(2 ** n); psi[0] = 1
    p = params.reshape(L + 1, n)
    for l in range(L):
        for q in range(n):
            psi = apply_1q(psi, ry(p[l, q]), q, n)
        psi = cnot_chain(psi, n)
    for q in range(n):
        psi = apply_1q(psi, ry(p[L, q]), q, n)
    return psi

n, L = 3, 2
rng = np.random.default_rng(1)
O = np.diag(rng.normal(size=2 ** n))                 # any observable
E = lambda p: circuit(p, n, L) @ O @ circuit(p, n, L)
theta = rng.uniform(0, 2 * np.pi, (L + 1) * n)
shift = np.array([(E(theta + np.pi / 2 * e) - E(theta - np.pi / 2 * e)) / 2 for e in np.eye(theta.size)])
h = 1e-6
fd = np.array([(E(theta + h * e) - E(theta - h * e)) / (2 * h) for e in np.eye(theta.size)])
print("parameter shift :", shift.round(6))
print("finite difference:", fd.round(6))
print("agree:", np.allclose(shift, fd, atol=1e-6))
```

## VQE for a spin chain: choosing an ansatz

For larger problems the ansatz matters. Two families dominate:

* **Hardware-efficient ansätze**: layers of single-qubit rotations and a fixed pattern of native two-qubit gates. Cheap to run, but with no physics
  built in.
* **Problem-inspired ansätze**: for chemistry, the **unitary coupled cluster** (UCCSD) ansatz $e^{T - T^\dagger}|\text{HF}\rangle$, built from fermionic excitations
  and implemented with Pauli exponentials (lesson 4); for lattice models, the **Hamiltonian variational ansatz**, which alternates exponentials of the
  Hamiltonian's own terms.

An ansatz has to be **expressive** enough to contain (nearly) the ground state, and **trainable**, with a landscape an optimiser can descend. These pull
in opposite directions. Here is VQE for the 4-site transverse-field Ising chain with a hardware-efficient $R_y$-CNOT ansatz:

```python run
import numpy as np
from scipy.optimize import minimize

def ry(t):
    c, s = np.cos(t / 2), np.sin(t / 2)
    return np.array([[c, -s], [s, c]])

def apply_1q(psi, U, q, n):
    return np.moveaxis(np.tensordot(U, psi.reshape([2] * n), axes=([1], [q])), 0, q).reshape(-1)

def cnot_chain(psi, n):
    T = psi.reshape([2] * n)
    for q in range(n - 1):
        T = T.copy(); idx = [slice(None)] * n; idx[q] = 1
        T[tuple(idx)] = np.flip(T[tuple(idx)], axis=q)
    return T.reshape(-1)

def circuit(params, n, L):
    psi = np.zeros(2 ** n); psi[0] = 1
    p = params.reshape(L + 1, n)
    for l in range(L):
        for q in range(n):
            psi = apply_1q(psi, ry(p[l, q]), q, n)
        psi = cnot_chain(psi, n)
    for q in range(n):
        psi = apply_1q(psi, ry(p[L, q]), q, n)
    return psi

def tfim(n, h):
    X = np.array([[0, 1], [1, 0]]); Z = np.diag([1.0, -1.0])
    def op(k, A, B=None):
        mats = [np.eye(2)] * n; mats = list(mats); mats[k] = A
        if B is not None: mats[k + 1] = B
        M = np.array([[1.0]])
        for m in mats: M = np.kron(M, m)
        return M
    return -sum(op(i, Z, Z) for i in range(n - 1)) - h * sum(op(i, X) for i in range(n))

n, h = 4, 1.0
H = tfim(n, h)
E0 = np.linalg.eigvalsh(H)[0]
for L in (1, 2, 3):
    rng = np.random.default_rng(L)
    best = minimize(lambda p: circuit(p, n, L) @ H @ circuit(p, n, L),   # one random start; use several in practice
                    rng.uniform(0, 2 * np.pi, (L + 1) * n), method="BFGS").fun
    print(f"layers={L}  parameters={(L+1)*n:2d}  VQE energy {best:.6f}   exact {E0:.6f}   error {best-E0:.2e}")
```

One layer is not expressive enough; three layers reach the exact energy. Expressibility can fail in subtle ways: if you replace the CNOTs in this ansatz by
CZ gates, the circuit looks just as entangling, but for this chain its best fidelity with the ground state is stuck near $0.994$ however many layers you add,
because the gates it generates form a restricted subgroup. Always test an ansatz on instances you can solve exactly.

:::example Chemical accuracy for H₂ by hand
**Problem.** Find the optimal $\theta$ and energy for the $\mathrm{H}_2$ ansatz analytically.

**Plan.** Compute each $\langle P_j\rangle$ for $|\psi(\theta)\rangle = c|01\rangle + s|10\rangle$ with $c = \cos\frac\theta2$, $s = \sin\frac\theta2$, then minimise $a + b\cos\theta + c'\sin\theta$.

**Solution.**

1. $\langle II\rangle = 1$. $Z$ on qubit 1 gives $-1$ on $|01\rangle$ and $+1$ on $|10\rangle$: $\langle IZ\rangle = s^2 - c^2 = -\cos\theta$. Similarly $\langle ZI\rangle = \cos\theta$, and $\langle ZZ\rangle = -1$.
2. $XX$ swaps $|01\rangle\leftrightarrow|10\rangle$, so $\langle XX\rangle = 2cs = \sin\theta$.
3. $E(\theta) = (g_0 - g_3) + (g_2 - g_1)\cos\theta + g_4\sin\theta$, exactly the form promised by the parameter-shift proof.
4. The minimum of $b\cos\theta + c'\sin\theta$ is $-\sqrt{b^2 + c'^2}$, at $\tan\theta = c'/b$ with $\cos\theta$ opposite in sign to $b$: here $b = -0.795875$, $c' = 0.180931$.
5. $E_{\min} = -1.041093 - \sqrt{0.633417 + 0.032736} = -1.041093 - 0.816182 = -1.857275$ Ha, and $\theta = \arctan(c'/b) = -0.2235$.

**Check.** Adding the nuclear repulsion gives $-1.137306$ Ha, matching the exact diagonalisation printed earlier. The ansatz contains the exact ground state, so VQE
is exact up to shot noise.
:::

## QAOA for combinatorial optimisation

Many optimisation problems ask for the bit string $x$ maximising a cost $C(x) = \sum_\alpha C_\alpha(x)$ made of local clauses. **MaxCut** is the standard example: given a
graph, colour the vertices with two colours to maximise the number of edges whose ends differ, $C(x) = \sum_{(i,j)\in E}x_i\oplus x_j$. As an operator this is the
diagonal Hamiltonian $C = \sum_{(i,j)}\frac{1 - Z_iZ_j}{2}$. MaxCut is NP-hard; the best classical polynomial-time approximation (Goemans-Williamson) guarantees a
ratio of $0.878$.

QAOA (Farhi, Goldstone and Gutmann, 2014) alternates two Hamiltonians $p$ times, starting from the uniform superposition:
$$
|\boldsymbol\gamma,\boldsymbol\beta\rangle = e^{-i\beta_pB}e^{-i\gamma_pC}\cdots e^{-i\beta_1B}e^{-i\gamma_1C}\,|+\rangle^{\otimes n}, \qquad B = \sum_iX_i ,
$$
and chooses the $2p$ angles to maximise $\langle C\rangle$. The **cost layer** $e^{-i\gamma C}$ is a product of $e^{-i\gamma(1 - Z_iZ_j)/2}$ gates, one $ZZ$ exponential per edge;
the **mixer** $e^{-i\beta B}$ is an $R_x(2\beta)$ on every qubit. As $p\to\infty$ QAOA can reproduce adiabatic evolution and reaches the optimum; at small $p$ it is a
heuristic, and the question is whether it ever beats the best classical heuristics. So far, for MaxCut, it has not been shown to.

```python run
import numpy as np
from scipy.optimize import minimize

edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (0, 2), (1, 4), (3, 5)]
n = 6
x = np.arange(2 ** n)
bits = (x[:, None] >> (n - 1 - np.arange(n))) & 1
cut = sum(bits[:, i] ^ bits[:, j] for i, j in edges).astype(float)    # C(x) for every x
print("best cut (brute force):", int(cut.max()), " e.g.", format(int(np.argmax(cut)), "06b"))

def mixer(psi, beta):
    U = np.array([[np.cos(beta), -1j * np.sin(beta)], [-1j * np.sin(beta), np.cos(beta)]])   # Rx(2 beta)
    T = psi.reshape([2] * n)
    for q in range(n):
        T = np.moveaxis(np.tensordot(U, T, axes=([1], [q])), 0, q)
    return T.reshape(-1)

def qaoa_state(params):
    p = len(params) // 2
    psi = np.ones(2 ** n, dtype=complex) / np.sqrt(2 ** n)
    for g, b in zip(params[:p], params[p:]):
        psi = np.exp(-1j * g * cut) * psi        # the cost layer is diagonal
        psi = mixer(psi, b)
    return psi

def expected_cut(params):
    return np.sum(np.abs(qaoa_state(params)) ** 2 * cut)

for p in (1, 2, 3):
    rng = np.random.default_rng(p)
    best = max((minimize(lambda v: -expected_cut(v), rng.uniform(0, 1, 2 * p), method="BFGS") for _ in range(8)),
               key=lambda r: -r.fun)
    probs = np.abs(qaoa_state(best.x)) ** 2
    print(f"p={p}: <C> = {-best.fun:.3f}, ratio {-best.fun/cut.max():.3f}, "
          f"P(optimal cut) = {probs[cut == cut.max()].sum():.3f}")
```

The approximation ratio climbs with $p$, and so does the probability that one sample is an optimal cut. In practice you sample the final state and keep the best
bit string seen, which is better than $\langle C\rangle$ suggests.

## Why variational algorithms are hard

Four problems stand between VQE or QAOA and a practical advantage:

1. **Expressibility versus trainability.** A deep, generic ansatz can express almost anything, but its energy landscape becomes flat.
2. **Barren plateaus** (McClean and colleagues, 2018). For random parameterised circuits that are deep enough to look random, the variance of every gradient
   component decays exponentially with $n$. The gradient is then smaller than shot noise, and the optimiser is blind. How fast it decays depends on the cost: a
   **global** cost (involving all qubits) plateaus at shallow depth, while a **local** cost (a few qubits) is trainable for longer (Cerezo and colleagues, 2021).
3. **Local minima.** Even without plateaus, variational landscapes are riddled with poor local minima.
4. **Measurement cost and noise.** Millions of shots per evaluation, each from a noisy device; noise itself also flattens landscapes.

The code below measures the variance of one gradient component over random parameters of the $R_y$-CZ ansatz with $n$ layers, for a global cost $\langle Z^{\otimes n}\rangle$ and
a local one $\langle Z_0\rangle$:

```python run
import numpy as np

def ry(t):
    c, s = np.cos(t / 2), np.sin(t / 2)
    return np.array([[c, -s], [s, c]])

def probs(params, n, L):
    T = np.zeros([2] * n); T[(0,) * n] = 1
    p = params.reshape(L, n)
    for l in range(L):
        for q in range(n):
            T = np.moveaxis(np.tensordot(ry(p[l, q]), T, axes=([1], [q])), 0, q)
        for q in range(n - 1):
            T = T.copy(); idx = [slice(None)] * n; idx[q] = 1; idx[q + 1] = 1
            T[tuple(idx)] *= -1                                   # CZ
    return (T ** 2).reshape(-1)

print(" n   Var(dE/dtheta_0) global <Z...Z>   local <Z_0>")
for n in (2, 4, 6, 8, 10):
    x = np.arange(2 ** n)
    parity = (-1.0) ** np.array([bin(v).count("1") for v in x])
    z0 = 1 - 2 * ((x >> (n - 1)) & 1)
    rng = np.random.default_rng(0)
    g_glob, g_loc = [], []
    for _ in range(200):
        th = rng.uniform(0, 2 * np.pi, n * n)
        e = np.zeros(n * n); e[0] = np.pi / 2
        d = (probs(th + e, n, n) - probs(th - e, n, n)) / 2   # parameter shift on the probabilities
        g_glob.append(d @ parity); g_loc.append(d @ z0)
    print(f"{n:2d}        {np.var(g_glob):.2e}                  {np.var(g_loc):.2e}")
```

The global-cost variance drops by about a factor of 3.5 for every two qubits added: exponential decay, the signature of a barren plateau. The local cost decays far more
slowly at this depth. Problem-inspired ansätze, good initial parameters (for example from a smaller instance) and local costs are the main defences.

:::aside Going deeper: where variational algorithms stand
No variational algorithm has yet produced a result on a quantum device that could not be reproduced faster classically: classical methods such as coupled cluster,
the density-matrix renormalisation group and tensor networks are formidable for exactly the weakly entangled problems small variational circuits can represent.
Variational methods are best viewed as tools for exploring what near-term devices can do, as subroutines (for example to prepare a good initial state for phase
estimation), and as a testbed for error mitigation (zero-noise extrapolation, symmetry verification), which the module project explores.
:::

## VQE in Qiskit

The Qiskit primitives estimate expectation values of Pauli sums directly, grouping and sampling for you. A minimal $\mathrm{H}_2$ VQE (shown, not run):

```python
# Qiskit (not run here); typical output shown below
import numpy as np
from scipy.optimize import minimize
from qiskit import QuantumCircuit
from qiskit.circuit import Parameter
from qiskit.quantum_info import SparsePauliOp
from qiskit.primitives import StatevectorEstimator

H = SparsePauliOp.from_list([("II", -1.052373245772859), ("IZ", 0.39793742484318045),
                             ("ZI", -0.39793742484318045), ("ZZ", -0.01128010425623538),
                             ("XX", 0.18093119978423156)])
th = Parameter("theta")
qc = QuantumCircuit(2)
qc.ry(th, 1); qc.cx(1, 0); qc.x(0)        # little-endian: Qiskit's qubit 1 is our qubit 0
est = StatevectorEstimator()
energy = lambda x: est.run([(qc, H, x)]).result()[0].data.evs
res = minimize(energy, [0.1], method="COBYLA")
print(res.fun + 0.7199689944489797)
```

```text
-1.1373060357...
```

On hardware you would swap the estimator for a hardware-backed one and add error mitigation; the module project does exactly that.

:::warning Common mistakes
1. **Forgetting constant terms or the nuclear repulsion.** The $II$ coefficient and $E_{\text{nuc}}$ shift every energy; leaving them out gives meaningless "errors".
2. **Mixing endianness between a Hamiltonian file and a circuit.** `"IZ"` means $Z$ on qubit 1 in this course and $Z$ on qubit 0 in Qiskit's labels. Test with a basis state.
3. **Finite-difference gradients with shot noise.** A step of $10^{-3}$ divides shot noise by $10^{-3}$. Use the parameter-shift rule.
4. **Measuring non-commuting terms from the same shots.** Only qubit-wise commuting terms share a measurement basis; $XX$ and $ZZ$ commute as matrices but not qubit by qubit.
5. **Trusting one optimiser run.** Variational landscapes have local minima; use several starts and check against exact results on small instances.
6. **Reporting the energy below $E_0$.** By the variational principle this is impossible for an exact expectation value; if it happens, it is shot noise, a bug, or a missing term.
:::

:::quiz Quick check
- q: 'A VQE run reports an energy $0.01$ Ha *below* the exact ground-state energy, from exact (noiseless, infinite-shot) expectation values. What do you conclude?'
  options: ['There is a bug: the variational principle forbids it', 'VQE has found a better state than the ground state', 'The ansatz is too expressive', 'The optimiser converged']
  answer: A
  solution: |
    1. For any normalised state $\langle\psi|H|\psi\rangle \ge E_0$.
    2. An exact expectation below $E_0$ is impossible, so the Hamiltonian, the state's normalisation or the bookkeeping (for example a missing constant term) is wrong: **A**.
    3. B and C misread the principle; D is irrelevant.
- q: 'The parameter-shift rule for a gate $e^{-i\theta P/2}$ uses shifts of'
  options: ['$\pm\pi/2$, and is exact', '$\pm10^{-6}$, and is approximate', '$\pm\pi$, and is exact', '$\pm\pi/4$, and is approximate']
  answer: A
  solution: |
    1. $E(\theta) = a + b\cos\theta + c\sin\theta$, and $\frac12[E(\theta+\pi/2) - E(\theta-\pi/2)] = E'(\theta)$ exactly: **A**.
    2. B describes finite differences; shifting by $\pi$ gives $E(\theta+\pi) - E(\theta-\pi) = 0$.
- q: 'Which of these terms can be measured together from one set of shots? Select all that apply.'
  type: multi
  options: ['$ZZI$ and $IZZ$', '$XIX$ and $XXI$', '$ZZ$ and $XX$', '$IZ$ and $ZI$']
  answer: [A, B, D]
  solution: |
    1. Terms share a measurement basis when, on every qubit, they have the same Pauli or one has $I$ (qubit-wise commuting).
    2. A: qubits 0 to 2 have $(Z,I)$, $(Z,Z)$, $(I,Z)$: compatible.
    3. B: $(X,X)$, $(I,X)$, $(X,I)$: compatible, all in the $X$ basis.
    4. C: $(Z,X)$ on both qubits: incompatible (they commute as matrices, but need different bases).
    5. D: $(I,Z)$, $(Z,I)$: compatible.
- q: 'Roughly how many shots does one energy estimate need for standard error $\epsilon$ when $\sum_j|c_j| = \lambda$?'
  options: ['About $\lambda^2/\epsilon^2$', 'About $\lambda/\epsilon$', 'About $\log(1/\epsilon)$', 'About $1/\epsilon$, independent of $\lambda$']
  answer: A
  solution: |
    1. The variance is $\sum_jc_j^2(1-\langle P_j\rangle^2)/S_j$; with optimal allocation the total is about $(\sum|c_j|)^2/\epsilon^2$: **A**.
    2. B and D are the Heisenberg-limited scaling of phase estimation, not sampling; C is far too optimistic.
:::

## Exercises

:::exercise [easy] Energy of a Pauli sum
Write `expectation(psi, terms)` returning $\langle\psi|H|\psi\rangle$ (a real number) for `terms`, a list of `(coefficient, "PAULISTRING")`, by building each Pauli string
with `np.kron`.

```python starter
import numpy as np

def expectation(psi, terms):
    # your code here
    pass
```

```python tests
import numpy as np
h2 = [(-1.052373245772859, "II"), (0.39793742484318045, "IZ"), (-0.39793742484318045, "ZI"),
      (-0.01128010425623538, "ZZ"), (0.18093119978423156, "XX")]
psi = np.array([0, 1, 0, 0], dtype=complex)
assert np.isclose(expectation(psi, h2), -1.052373245772859 - 0.39793742484318045 - 0.39793742484318045 + 0.01128010425623538)
g = np.array([0, np.cos(-0.2235 / 2), np.sin(-0.2235 / 2), 0])
assert abs(expectation(g, h2) - (-1.857275)) < 1e-5
assert np.isclose(expectation(np.array([1, 1j]) / np.sqrt(2), [(2.0, "Y")]), 2.0), "|+i> has <Y> = 1"
assert isinstance(float(expectation(psi, h2)), float)
print("All tests passed!")
```

:::solution
```python
import numpy as np

def expectation(psi, terms):
    table = {"I": np.eye(2), "X": np.array([[0, 1], [1, 0]]),
             "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1, -1])}
    total = 0.0
    for c, p in terms:
        M = np.array([[1.0 + 0j]])
        for ch in p:
            M = np.kron(M, table[ch])
        total += c * np.vdot(psi, M @ psi).real
    return total
```
`np.vdot` conjugates its first argument, giving $\langle\psi|P|\psi\rangle$, which is real because $P$ is Hermitian; taking `.real` drops rounding noise in the imaginary part.
:::
:::

:::exercise [easy] The variational bound in practice
For a random Hermitian $4\times4$ matrix, generate 1,000 random normalised states and check that every one has energy at least $E_0$. Then write
`best_of_random(H, k, rng)` returning the lowest energy among $k$ random complex states. Why does random sampling become hopeless for many qubits?

```python starter
import numpy as np

def best_of_random(H, k, rng):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
A = rng.normal(size=(4, 4)) + 1j * rng.normal(size=(4, 4)); H = (A + A.conj().T) / 2
E0 = np.linalg.eigvalsh(H)[0]
b = best_of_random(H, 1000, rng)
assert b >= E0 - 1e-12, "no state can go below E0"
assert b - E0 < 0.5, "with 1000 samples in dimension 4 you get reasonably close"
B = rng.normal(size=(256, 256)); H8 = (B + B.T) / 2
E8 = np.linalg.eigvalsh(H8)
b8 = best_of_random(H8, 1000, rng)
assert b8 >= E8[0] - 1e-12 and (b8 - E8[0]) > 0.5 * (np.mean(E8) - E8[0]), "in 256 dimensions random states stay near the middle of the spectrum"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def best_of_random(H, k, rng):
    d = H.shape[0]
    best = np.inf
    for _ in range(k):
        v = rng.normal(size=d) + 1j * rng.normal(size=d)
        v /= np.linalg.norm(v)
        best = min(best, np.vdot(v, H @ v).real)
    return best
```
Every value respects the bound because $\langle\psi|H|\psi\rangle$ is a weighted average of eigenvalues. But a random state in dimension $D$ has weight about $1/D$ on the
ground state, and its energy concentrates near the *average* eigenvalue $\mathrm{tr}H/D$, with fluctuations shrinking like $1/\sqrt D$. With $D = 2^n$ that is exponentially
hopeless, which is why VQE needs a structured ansatz and an optimiser rather than random guessing.
:::
:::

:::exercise [medium] Parameter-shift gradients
Write `param_shift_grad(E, theta)` returning the gradient of a function `E(theta)` (a NumPy array of parameters, each entering through one gate $e^{-i\theta_kP/2}$)
by the parameter-shift rule.

```python starter
import numpy as np

def param_shift_grad(E, theta):
    # your code here
    pass
```

```python tests
import numpy as np
def ry(t):
    c, s = np.cos(t / 2), np.sin(t / 2); return np.array([[c, -s], [s, c]])
def rz(t):
    return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])
CX = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]])
O = np.kron(np.array([[0, 1], [1, 0]]), np.diag([1, -1])) + 0.5 * np.kron(np.eye(2), np.array([[0, -1j], [1j, 0]]))
def E(th):
    psi = np.array([1, 0, 0, 0], dtype=complex)
    psi = np.kron(ry(th[0]), rz(th[1])) @ psi
    psi = CX @ psi
    psi = np.kron(rz(th[2]), ry(th[3])) @ np.kron(ry(th[4]), np.eye(2)) @ psi
    return np.vdot(psi, O @ psi).real
rng = np.random.default_rng(9)
for _ in range(5):
    th = rng.uniform(-3, 3, 5)
    g = param_shift_grad(E, th)
    fd = np.array([(E(th + 1e-6 * e) - E(th - 1e-6 * e)) / 2e-6 for e in np.eye(5)])
    assert np.allclose(g, fd, atol=1e-6), "must match the true gradient"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def param_shift_grad(E, theta):
    theta = np.asarray(theta, dtype=float)
    g = np.zeros_like(theta)
    for k in range(theta.size):
        e = np.zeros_like(theta); e[k] = np.pi / 2
        g[k] = (E(theta + e) - E(theta - e)) / 2
    return g
```
The test circuit uses $R_y$ and $R_z$, both of the form $e^{-i\theta P/2}$, with an observable that is not diagonal, and the shift rule matches finite differences to
$10^{-6}$. The rule needs each parameter to appear in exactly one such gate; if a parameter is shared by several gates, apply the rule to each occurrence and add
(the chain rule).
:::
:::

:::exercise [medium] Energy from shots
For the $\mathrm{H}_2$ Hamiltonian and ansatz of the lesson, write `estimate_h2(theta, shots, rng)` that estimates $E(\theta)$ by sampling: `shots` measurements in the
$Z$ basis for the terms $IZ, ZI, ZZ$, and `shots` in the $X$ basis for $XX$. Also write `predicted_std(theta, shots)` giving the standard deviation of your estimator,
$\sqrt{\mathrm{Var}}$, accounting for the fact that the $Z$-basis terms share shots (compute the variance of the per-shot combination $g_1z_1 + g_2z_0 + g_3z_0z_1$ exactly).

```python starter
import numpy as np

G = {"II": -1.052373245772859, "IZ": 0.39793742484318045, "ZI": -0.39793742484318045,
     "ZZ": -0.01128010425623538, "XX": 0.18093119978423156}

def estimate_h2(theta, shots, rng):
    # your code here
    pass

def predicted_std(theta, shots):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
for theta in (-0.2235, 0.8, 2.0):
    c, s = np.cos(theta / 2), np.sin(theta / 2)
    exact = (G["II"] - G["ZZ"]) + (G["ZI"] - G["IZ"]) * np.cos(theta) + G["XX"] * np.sin(theta)
    est = np.array([estimate_h2(theta, 500, rng) for _ in range(400)])
    sd = predicted_std(theta, 500)
    assert abs(est.mean() - exact) < 4 * sd / np.sqrt(400) + 1e-9, "the estimator must be unbiased"
    assert 0.8 < est.std() / sd < 1.2, f"spread {est.std()} should match prediction {sd}"
print("All tests passed!")
```

:::hint
For the ansatz state, $z_0 z_1 = -1$ on every shot (only $|01\rangle$ and $|10\rangle$ occur), and $z_1 = -z_0$. The per-shot $Z$-basis value is therefore a two-valued random variable;
its variance is $p(1-p)(v_a - v_b)^2$. The $X$-basis term $x_0x_1$ is $\pm1$ with mean $\sin\theta$.
:::

:::solution
```python
import numpy as np

G = {"II": -1.052373245772859, "IZ": 0.39793742484318045, "ZI": -0.39793742484318045,
     "ZZ": -0.01128010425623538, "XX": 0.18093119978423156}

def _state(theta):
    return np.array([0, np.cos(theta / 2), np.sin(theta / 2), 0])

def estimate_h2(theta, shots, rng):
    psi = _state(theta)
    idx = rng.choice(4, size=shots, p=np.abs(psi) ** 2)
    z0 = 1 - 2 * ((idx >> 1) & 1); z1 = 1 - 2 * (idx & 1)
    E = G["II"] + np.mean(G["IZ"] * z1 + G["ZI"] * z0 + G["ZZ"] * z0 * z1)
    H1 = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    phi = np.kron(H1, H1) @ psi
    p = np.abs(phi) ** 2
    idx = rng.choice(4, size=shots, p=p / p.sum())
    x0 = 1 - 2 * ((idx >> 1) & 1); x1 = 1 - 2 * (idx & 1)
    return E + G["XX"] * np.mean(x0 * x1)

def predicted_std(theta, shots):
    p01 = np.cos(theta / 2) ** 2                        # outcome |01>: z0 = +1, z1 = -1
    v01 = G["IZ"] * (-1) + G["ZI"] * (+1) + G["ZZ"] * (-1)
    v10 = G["IZ"] * (+1) + G["ZI"] * (-1) + G["ZZ"] * (-1)
    var_z = p01 * (1 - p01) * (v01 - v10) ** 2
    var_x = G["XX"] ** 2 * (1 - np.sin(theta) ** 2)
    return np.sqrt((var_z + var_x) / shots)
```
Grouped terms must be treated as one random variable per shot: here $z_1 = -z_0$ makes the $IZ$ and $ZI$ contributions perfectly correlated, so adding their separate
variances would be wrong. The independent $X$-basis circuit adds its own variance $g_4^2(1-\sin^2\theta)$. At the optimum both are small, which is a general feature: near an
eigenstate, energy fluctuations vanish (the variance of $H$ in an eigenstate is zero).
:::
:::

:::exercise [hard] QAOA for MaxCut
Write `qaoa_expectation(edges, n, gammas, betas)` returning $\langle C\rangle$ for the depth-$p$ QAOA state on an $n$-vertex graph ($p$ = `len(gammas)`), and
`qaoa_optimise(edges, n, p, rng)` returning the best $\langle C\rangle$ found by BFGS from several random starts. The tests compare with an independent matrix
implementation and require a good ratio on a small graph.

```python starter
import numpy as np
from scipy.optimize import minimize

def qaoa_expectation(edges, n, gammas, betas):
    # your code here
    pass

def qaoa_optimise(edges, n, p, rng):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.linalg import expm
def ref(edges, n, gammas, betas):
    X = np.array([[0, 1], [1, 0]]); Z = np.diag([1.0, -1.0])
    def op(ms):
        M = np.array([[1.0]])
        for m in ms: M = np.kron(M, m)
        return M
    C = sum((np.eye(2 ** n) - op([Z if k in e else np.eye(2) for k in range(n)])) / 2 for e in edges)
    B = sum(op([X if k == i else np.eye(2) for k in range(n)]) for i in range(n))
    psi = np.ones(2 ** n) / np.sqrt(2 ** n)
    for g, b in zip(gammas, betas):
        psi = expm(-1j * b * B) @ expm(-1j * g * C) @ psi
    return np.vdot(psi, C @ psi).real
tri = [(0, 1), (1, 2), (0, 2)]
sq = [(0, 1), (1, 2), (2, 3), (3, 0)]
rng = np.random.default_rng(0)
for edges, n in [(tri, 3), (sq, 4), ([(0, 1), (1, 2), (2, 3), (3, 4), (4, 0), (0, 2)], 5)]:
    for p in (1, 2):
        g, b = rng.uniform(0, 2, p), rng.uniform(0, 2, p)
        assert np.isclose(qaoa_expectation(edges, n, g, b), ref(edges, n, g, b)), "mismatch with reference"
assert np.isclose(qaoa_expectation(sq, 4, [0.0], [0.3]), 2.0), "gamma = 0 leaves |+>^n: half of the edges are cut on average"
best = qaoa_optimise(sq, 4, 2, rng)
assert best <= 4 + 1e-9 and best > 3.9, "p = 2 QAOA should nearly solve MaxCut on the 4-cycle"
print("All tests passed!")
```

:::hint
Precompute the cut value of every bit string; the cost layer is then elementwise multiplication by $e^{-i\gamma C(x)}$. The mixer is $R_x(2\beta)$ on each qubit, applied by
reshaping. Optimise the negative of $\langle C\rangle$.
:::

:::solution
```python
import numpy as np
from scipy.optimize import minimize

def qaoa_expectation(edges, n, gammas, betas):
    x = np.arange(2 ** n)
    bits = (x[:, None] >> (n - 1 - np.arange(n))) & 1
    cut = sum(bits[:, i] ^ bits[:, j] for i, j in edges).astype(float)
    psi = np.ones(2 ** n, dtype=complex) / np.sqrt(2 ** n)
    for g, b in zip(gammas, betas):
        psi = np.exp(-1j * g * cut) * psi
        U = np.array([[np.cos(b), -1j * np.sin(b)], [-1j * np.sin(b), np.cos(b)]])
        T = psi.reshape([2] * n)
        for q in range(n):
            T = np.moveaxis(np.tensordot(U, T, axes=([1], [q])), 0, q)
        psi = T.reshape(-1)
    return float(np.sum(np.abs(psi) ** 2 * cut))

def qaoa_optimise(edges, n, p, rng, starts=10):
    f = lambda v: -qaoa_expectation(edges, n, v[:p], v[p:])
    return max(-minimize(f, rng.uniform(0, np.pi, 2 * p), method="BFGS").fun for _ in range(starts))
```
Because $C$ is diagonal, the cost layer costs $O(2^n)$ with no gates at all in the simulator; on hardware it is one $ZZ$ exponential per edge. The 4-cycle is
bipartite (maximum cut 4); at $p = 1$ QAOA reaches only $\langle C\rangle = 3$ (ratio $3/4$, the known value for rings), while $p = 2$ comes close to 4.
:::
:::

:::exercise [hard] VQE for the Ising chain
Write `vqe_tfim(n, h, layers, rng)` returning the lowest energy found by VQE for the open transverse-field Ising chain $H = -\sum_iZ_iZ_{i+1} - h\sum_iX_i$ using the
$R_y$-CNOT-chain ansatz of the lesson ($\text{layers}$ entangling layers and a final rotation layer), BFGS and at least three random starts. The tests require
$10^{-3}$ accuracy for $n = 4$ with three layers at several field strengths.

```python starter
import numpy as np
from scipy.optimize import minimize

def vqe_tfim(n, h, layers, rng):
    # your code here
    pass
```

```python tests
import numpy as np
X = np.array([[0, 1], [1, 0]]); Z = np.diag([1.0, -1.0])
def exact(n, h):
    def op(ms):
        M = np.array([[1.0]])
        for m in ms: M = np.kron(M, m)
        return M
    H = -sum(op([Z if k in (i, i + 1) else np.eye(2) for k in range(n)]) for i in range(n - 1))
    H = H - h * sum(op([X if k == i else np.eye(2) for k in range(n)]) for i in range(n))
    return np.linalg.eigvalsh(H)[0]
rng = np.random.default_rng(42)
for h in (0.5, 1.0, 2.0):
    e = vqe_tfim(4, h, 3, rng)
    E0 = exact(4, h)
    assert e >= E0 - 1e-9, "VQE can never go below the ground state"
    assert e - E0 < 1e-3, f"h={h}: VQE {e} vs exact {E0}"
e1 = vqe_tfim(4, 1.0, 1, rng)
assert e1 - exact(4, 1.0) > 1e-2, "one layer is not expressive enough"
print("All tests passed!")
```

:::solution
```python
import numpy as np
from scipy.optimize import minimize

def vqe_tfim(n, h, layers, rng, starts=3):
    X = np.array([[0, 1], [1, 0]]); Z = np.diag([1.0, -1.0])
    def op(ms):
        M = np.array([[1.0]])
        for m in ms:
            M = np.kron(M, m)
        return M
    H = -sum(op([Z if k in (i, i + 1) else np.eye(2) for k in range(n)]) for i in range(n - 1))
    H = H - h * sum(op([X if k == i else np.eye(2) for k in range(n)]) for i in range(n))

    def ry(t):
        c, s = np.cos(t / 2), np.sin(t / 2)
        return np.array([[c, -s], [s, c]])

    def state(params):
        T = np.zeros([2] * n); T[(0,) * n] = 1
        p = params.reshape(layers + 1, n)
        for l in range(layers + 1):
            for q in range(n):
                T = np.moveaxis(np.tensordot(ry(p[l, q]), T, axes=([1], [q])), 0, q)
            if l < layers:
                for q in range(n - 1):
                    T = T.copy(); idx = [slice(None)] * n; idx[q] = 1
                    T[tuple(idx)] = np.flip(T[tuple(idx)], axis=q)
        return T.reshape(-1)

    energy = lambda p: state(p) @ H @ state(p)
    return min(minimize(energy, rng.uniform(0, 2 * np.pi, (layers + 1) * n), method="BFGS").fun
               for _ in range(starts))
```
The $R_y$ gates keep every amplitude real, which is enough because this Hamiltonian has real matrix elements and a real ground state. The CNOT inside the
`flip` acts on qubit $q+1$ (axis $q$ of the slice, because fixing qubit $q$ removes one axis). Several random starts guard against local minima; with three layers
(16 parameters for a 16-dimensional real state) the ansatz contains the ground state and BFGS finds it.
:::
:::

:::summary
- The variational principle $\langle\psi|H|\psi\rangle \ge E_0$ makes every trial state an upper bound; VQE minimises it over a parameterised circuit in a quantum-classical loop.
- Energies are estimated from Pauli measurements; the shot cost is about $(\sum_j|c_j|)^2/\epsilon^2$, reduced by grouping qubit-wise commuting terms.
- The parameter-shift rule $\partial_\theta E = \frac12[E(\theta+\frac\pi2) - E(\theta-\frac\pi2)]$ gives exact gradients, at two evaluations per parameter.
- For $\mathrm{H}_2$ a one-parameter ansatz reaches the exact $-1.13731$ Ha; for spin chains, ansatz depth controls expressibility.
- QAOA alternates cost and mixer layers to approximate combinatorial optima; its ratio improves with depth $p$.
- Barren plateaus, local minima, measurement cost and noise are the central obstacles; no variational algorithm has yet beaten classical methods on a useful problem.
:::
