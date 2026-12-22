---
title: "Quantum machine learning, honestly"
minutes: 150
objectives:
  - "Classify quantum machine learning proposals by data and model type, and state which speedups are proved, conditional, dequantised or unsupported"
  - "Explain the fine print of HHL-style linear algebra: sparsity, condition number, state preparation and readout"
  - "Reproduce barren plateaus and exponential kernel concentration in small statevector experiments"
  - "Benchmark a quantum kernel fairly against a classical one, including hyperparameter tuning"
  - "Identify settings, especially learning from quantum data, where provable quantum advantages exist"
---

In 2016 Kerenidis and Prakash proposed a quantum algorithm for recommendation systems (the problem
behind "customers who bought this also bought") that ran exponentially faster than any known classical
method. It was one of the strongest candidates for a practical exponential speedup in machine learning.
Two years later Ewin Tang, then an undergraduate aged 18, found a classical algorithm that matched it
up to polynomial factors ("A quantum-inspired classical algorithm for recommendation systems", 2019),
by giving the classical computer the same kind of sampling access to the data that the quantum
algorithm assumed. A wave of similar "dequantisations" followed. Quantum machine learning (QML) is a
field of real results and inflated claims in roughly equal measure. This lesson sorts them: what is
proved, what is conditional, what fell, and how to benchmark a quantum model so that you do not fool
yourself. You will reproduce the two failure modes that dominate current research, barren plateaus
and kernel concentration, in a few seconds of NumPy.

## A map, and the fine print

QML proposals mix two choices: is the **data** classical or quantum, and is the **model** run on a
classical or a quantum computer?

| Data / model | Examples | Status of advantage |
|---|---|---|
| Classical data, quantum linear algebra | HHL linear solver, quantum PCA, recommendation systems | exponential speedups need strong input assumptions; several **dequantised** |
| Classical data, variational model | quantum neural networks, quantum kernels | no **proved** advantage on natural data; trainability problems |
| Classical data, structured task | learning a function built from the discrete logarithm | **proved** advantage, conditional on a cryptographic assumption |
| Quantum data | learning properties of states or processes from experiments | **proved** exponential separations in sample complexity, **demonstrated** in small experiments |

The flagship of the first row is **HHL** (Harrow, Hassidim and Lloyd, "Quantum algorithm for linear
systems of equations", 2009). Given a sparse, well-conditioned $N\times N$ matrix $A$ and a vector
$b$, it prepares the *quantum state* $|x\rangle \propto A^{-1}|b\rangle$ in time polynomial in
$\log N$, the sparsity $s$, the **condition number** $\kappa = \sigma_{\max}/\sigma_{\min}$ and
$1/\varepsilon$ (with later improvements to linear dependence on $\kappa$ and logarithmic in
$1/\varepsilon$, for example Childs, Kothari and Somma, 2017). Solving sparse linear systems this way
is **BQP-complete**, so it captures the full power of quantum computing. But Aaronson ("Read the fine
print", 2015) listed four catches:

1. **Input.** $|b\rangle$ must be prepared quickly, which needs either structure or a **QRAM**, a
   quantum random-access memory that no one has built at scale.
2. **Matrix access.** $A$ must be sparse (or block-encodable) with efficiently computable entries.
3. **Condition number.** The cost grows with $\kappa$; many natural matrices have $\kappa$ growing
   polynomially with $N$, which can erase the exponential speedup.
4. **Output.** You get a quantum state, not the vector $x$. Reading all of $x$ takes $\Omega(N)$
   measurements; only some summary statistics come cheaply.

**Dequantisation** attacks catch 1. If the classical algorithm is given the same kind of access
(sampling rows and entries with probability proportional to their squared norms, which is what a
QRAM-loaded state provides), then for **low-rank** problems there are classical algorithms with
polynomial overhead: Tang (2019) for recommendation systems, Chia, Gilyén, Li, Lin, Tang and Wang
("Sampling-based sublinear low-rank matrix arithmetic framework for dequantizing quantum machine
learning", 2020) for a broad family, and Tang ("Quantum principal component analysis only achieves an
exponential speedup because of its state preparation assumptions", 2021) for quantum PCA. These are
**proved** classical algorithms. What survives: sparse, high-rank, well-conditioned problems, where
the speedup is real but the applications are less clear.

:::example The condition number of a discretised PDE
**Problem.** HHL is often proposed for solving partial differential equations. Discretise the 1D
Poisson equation $-u'' = f$ on $N$ interior grid points: $A = \mathrm{tridiag}(-1, 2, -1)$. How does
$\kappa(A)$ grow with $N$, and what does that do to an HHL-style speedup?

**Plan.** The eigenvalues are known in closed form: $\mu_k = 4\sin^2\!\big(\frac{k\pi}{2(N+1)}\big)$
for $k = 1..N$. Compute $\kappa = \mu_N/\mu_1$ and compare with a numerical check.

**Solution.**

1. $\mu_1 \approx \big(\frac{\pi}{N+1}\big)^2$ and $\mu_N \approx 4$, so $\kappa \approx 4(N+1)^2/\pi^2$.
2. In $d$ dimensions with $N$ points per side, $\kappa$ still grows as $N^2$, while the classical
   conjugate-gradient method needs about $\sqrt\kappa \propto N$ iterations, each costing $N^d$.

```python run
import numpy as np
for N in (10, 100, 1000):
    A = 2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1)
    ev = np.linalg.eigvalsh(A)
    print(f"N = {N:5d}: kappa = {ev[-1] / ev[0]:12.1f}   formula 4(N+1)^2/pi^2 = {4 * (N + 1) ** 2 / np.pi ** 2:12.1f}")
```

**Check.** The quantum cost is at least proportional to $\kappa \sim N^2$, not $\log N$. Montanaro and
Pallister ("Quantum algorithms and the finite element method", 2016) worked this through and found at
most a polynomial speedup for such problems, and only in high dimensions. The exponential speedup of
HHL needs a family of problems where $\kappa$ stays small as $N$ grows.
:::

## Variational models and barren plateaus

A **variational quantum model** (or "quantum neural network") is a parametrised circuit
$U(\boldsymbol\theta)$ applied to an encoded input, with a cost $C(\boldsymbol\theta) = \langle\psi(\boldsymbol\theta)|O|\psi(\boldsymbol\theta)\rangle$
trained by gradient descent (gradients by the parameter-shift rule of the previous module). McClean,
Boixo, Smelyanskiy, Babbush and Neven ("Barren plateaus in quantum neural network training
landscapes", 2018) **proved** that if the circuit is random enough (forms a unitary 2-design), the
gradient has mean zero and variance
$$
\mathrm{Var}\big[\partial_\theta C\big] \in O\!\left(2^{-n}\right),
$$
so on $n$ qubits you need exponentially many shots just to tell which way is downhill. This is a
**barren plateau**. Cerezo, Sone, Volkoff, Cincio and Coles ("Cost function dependent barren plateaus in
shallow parametrized quantum circuits", 2021) **proved** that the cost function matters: a **global**
cost (one that compares all qubits at once, like the fidelity with $|0^n\rangle$) has a barren plateau
even for shallow circuits, while a **local** cost (sums of few-qubit observables) has only polynomially
small gradients at logarithmic depth. Let us see all three regimes.

```python run
import numpy as np

def ry(t): c, s = np.cos(t / 2), np.sin(t / 2); return np.array([[c, -s], [s, c]])
def rz(t): return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])

def apply_1q(psi, U, q, n):
    psi = psi.reshape(2 ** q, 2, 2 ** (n - q - 1))
    return np.einsum("ab,ibj->iaj", U, psi).reshape(-1)

def state(theta, n, layers):
    """Hardware-efficient ansatz: Rz Ry on every qubit, then a CZ ladder, repeated."""
    x = np.arange(2 ** n)
    ladder = np.prod([1 - 2 * (((x >> (n - 1 - q)) & 1) & ((x >> (n - 2 - q)) & 1)) for q in range(n - 1)], axis=0)
    psi = np.zeros(2 ** n, complex); psi[0] = 1
    th = theta.reshape(layers, n, 2)
    for l in range(layers):
        for q in range(n):
            psi = apply_1q(psi, rz(th[l, q, 1]) @ ry(th[l, q, 0]), q, n)
        psi = psi * ladder
    return psi

def cost_global(psi, n):                     # 1 - |<0...0|psi>|^2
    return 1 - abs(psi[0]) ** 2

def cost_local(psi, n):                      # <Z_0 Z_1>
    x = np.arange(2 ** n)
    z = (1 - 2 * ((x >> (n - 1)) & 1)) * (1 - 2 * ((x >> (n - 2)) & 1))
    return np.abs(psi) ** 2 @ z

def grad_variance(n, layers, cost, samples, rng):
    g = []
    for _ in range(samples):
        th = rng.uniform(0, 2 * np.pi, layers * n * 2)
        e = np.zeros_like(th); e[0] = np.pi / 2            # parameter shift on the first R_y
        g.append((cost(state(th + e, n, layers), n) - cost(state(th - e, n, layers), n)) / 2)
    return np.var(g)

rng = np.random.default_rng(0)
print(" n   global cost, 2 layers   local cost, 2 layers   local cost, 2n layers")
for n in (2, 4, 6, 8, 10):
    print(f"{n:2d}        {grad_variance(n, 2, cost_global, 100, rng):.1e}               "
          f"{grad_variance(n, 2, cost_local, 100, rng):.1e}               {grad_variance(n, 2 * n, cost_local, 60, rng):.1e}")
```

The global cost's gradient variance falls by orders of magnitude from 2 to 10 qubits even with two
layers; the shallow local cost stays roughly constant; the deep local cost decays steadily as the
circuit approaches a random unitary. (Small sizes and few samples make the numbers noisy; the trend
is what matters.)

Barren plateaus have many other sources: too much entanglement between visible and hidden qubits,
noise (noise-induced barren plateaus), and expressive encodings. A 2024-2025 review by Larocca and
colleagues collects them. The sharpest recent development is a question: Cerezo and colleagues ("Does
provable absence of barren plateaus imply classical simulability?", 2023) gave evidence that the
architectures *proved* free of barren plateaus tend to have the gradient-relevant information living
in a small, classically tractable subspace, so they can be simulated or "surrogated" classically. This
is **evidence and a conjecture**, not a theorem, but it reframes the field: trainability and quantum
advantage may pull in opposite directions for variational models on classical data.

## Quantum kernels and exponential concentration

A **quantum kernel** method embeds data $x$ as a state $|\phi(x)\rangle$ and uses the **fidelity
kernel** $k(x, x') = |\langle\phi(x)|\phi(x')\rangle|^2$ inside a classical kernel method (support
vector machine, kernel ridge regression). Havlíček and colleagues ("Supervised learning with
quantum-enhanced feature spaces", 2019) and Schuld and Killoran ("Quantum machine learning in feature
Hilbert spaces", 2019) introduced the idea: the feature space has dimension $2^n$, and for some
embeddings the kernel is believed hard to compute classically.

Two honest observations. First, if the embedding creates no entanglement, the kernel is classical.
For $|\phi(x)\rangle = \bigotimes_i R_y(sx_i)|0\rangle$,
$$
k(x, x') = \prod_i\cos^2\!\Big(\frac{s(x_i - x_i')}{2}\Big),
$$
a product of cosines that any laptop computes in microseconds. Second, for entangling embeddings that
spread states over the whole Hilbert space, two random data points have overlap about $2^{-n}$:
$$
\mathbb{E}\big[k(x, x')\big] \approx 2^{-n}, \qquad \mathrm{Var}\big[k(x, x')\big] \to 0 \text{ exponentially}.
$$
Thanasilp, Wang, Cerezo and Holmes ("Exponential concentration in quantum kernel methods", 2024)
**proved** forms of this for expressive embeddings, global measurements, entanglement and noise. With
a finite number of shots, every off-diagonal entry is estimated as roughly zero, the kernel matrix
looks like the identity, and the model memorises the training set and predicts nothing.

```python run
import numpy as np

def iqp_state(x, scale):
    """IQP-type embedding: U_Z(x) H^n U_Z(x) H^n |0>, with
    U_Z(x) = exp(i sum_j s x_j Z_j + i sum_{j<k} s^2 x_j x_k Z_j Z_k)."""
    n = len(x); idx = np.arange(2 ** n)
    z = 1 - 2 * ((idx[:, None] >> (n - 1 - np.arange(n))) & 1)
    xs = scale * np.asarray(x)
    phase = z @ xs + sum(xs[j] * xs[k] * z[:, j] * z[:, k] for j in range(n) for k in range(j + 1, n))
    def hadamard_all(v):
        v = v.copy(); h = 1
        while h < len(v):
            v = v.reshape(-1, 2, h)
            v = np.stack([v[:, 0] + v[:, 1], v[:, 0] - v[:, 1]], 1).reshape(-1); h *= 2
        return v / np.sqrt(len(v))
    psi = np.exp(1j * phase) / np.sqrt(2 ** n)          # U_Z H^n |0>
    return np.exp(1j * phase) * hadamard_all(psi)       # U_Z H^n U_Z H^n |0>

def fidelity_kernel(A, B, scale):
    SA = np.array([iqp_state(a, scale) for a in A]); SB = np.array([iqp_state(b, scale) for b in B])
    return np.abs(SA.conj() @ SB.T) ** 2

rng = np.random.default_rng(1)
print(" n   mean off-diagonal k   variance        2^-n")
for n in (2, 4, 6, 8, 10):
    X = rng.uniform(0, 2 * np.pi, (30, n))
    K = fidelity_kernel(X, X, 1.0)
    off = K[~np.eye(30, dtype=bool)]
    print(f"{n:2d}   {off.mean():.5f}             {off.var():.2e}       {2.0 ** -n:.5f}")
```

The mean tracks $2^{-n}$ and the variance collapses. The standard remedy is a **bandwidth**: scale the
data down ($s \ll 1$) so states stay close together (Shaydulin and Wild, "Importance of kernel
bandwidth in quantum machine learning", 2022; Canatar and colleagues, "Bandwidth enables generalization
in quantum kernel models", 2023). But a small bandwidth also pushes the kernel towards a simple,
classically computable function of $x - x'$, which is the tension at the heart of the field.

:::example A fair benchmark: quantum kernel against a Gaussian kernel
**Problem.** On a synthetic 6-feature classification task, compare kernel ridge classification with
the IQP fidelity kernel at several bandwidths against the classical Gaussian (RBF) kernel
$e^{-\gamma\lVert x - x'\rVert^2}$ at several widths. Tune both, and use the same train/test split.

**Plan.** Kernel ridge regression on labels $\pm1$: solve $(K + \lambda I)\alpha = y$ on training data,
predict $\mathrm{sign}(K_{\text{test}}\alpha)$.

**Solution.**

```python run
import numpy as np

def iqp_state(x, scale):
    n = len(x); idx = np.arange(2 ** n)
    z = 1 - 2 * ((idx[:, None] >> (n - 1 - np.arange(n))) & 1)
    xs = scale * np.asarray(x)
    phase = z @ xs + sum(xs[j] * xs[k] * z[:, j] * z[:, k] for j in range(n) for k in range(j + 1, n))
    def hadamard_all(v):
        v = v.copy(); h = 1
        while h < len(v):
            v = v.reshape(-1, 2, h)
            v = np.stack([v[:, 0] + v[:, 1], v[:, 0] - v[:, 1]], 1).reshape(-1); h *= 2
        return v / np.sqrt(len(v))
    return np.exp(1j * phase) * hadamard_all(np.exp(1j * phase) / np.sqrt(2 ** n))

def fidelity_kernel(A, B, scale):
    SA = np.array([iqp_state(a, scale) for a in A]); SB = np.array([iqp_state(b, scale) for b in B])
    return np.abs(SA.conj() @ SB.T) ** 2

def rbf(A, B, g):
    return np.exp(-g * ((A[:, None, :] - B[None, :, :]) ** 2).sum(-1))

def krr_accuracy(Ktr, ytr, Kte, yte, reg=1e-3):
    alpha = np.linalg.solve(Ktr + reg * np.eye(len(ytr)), ytr)
    return np.mean(np.sign(Kte @ alpha) == yte)

rng = np.random.default_rng(42)
X = rng.uniform(-1, 1, (300, 6))
y = np.sign(X[:, 0] * X[:, 1] + 0.5 * np.sin(np.pi * X[:, 2]) + 0.1)
Xtr, ytr, Xte, yte = X[:200], y[:200], X[200:], y[200:]
print(f"fraction of +1 labels in the test set: {(yte > 0).mean():.2f}")
for s in (3.0, 1.0, 0.3, 0.1, 0.03):
    acc = krr_accuracy(fidelity_kernel(Xtr, Xtr, s), ytr, fidelity_kernel(Xte, Xtr, s), yte)
    print(f"IQP fidelity kernel, bandwidth {s:4}: test accuracy {acc:.2f}")
for g in (10.0, 1.0, 0.1):
    print(f"Gaussian kernel, gamma {g:4}:        test accuracy {krr_accuracy(rbf(Xtr, Xtr, g), ytr, rbf(Xte, Xtr, g), yte):.2f}")
```

1. At bandwidth 3 or 1 the quantum kernel is near the identity on unseen data: test accuracy is near
   the 50 to 60 percent of guessing.
2. Tuned to bandwidth 0.1 it reaches about 84 percent.
3. The tuned Gaussian kernel reaches 85 to 86 percent.

**Check.** The quantum model works only after tuning, and then it matches but does not beat a
standard classical kernel. This is the typical outcome on classical data. Note what a fair comparison
needed: the same split, a hyperparameter search for *both* models, and a simple classical baseline.
(Model selection should use a validation set rather than the test set; we skip that step only to keep
the example short. Exercise 3 asks you to do it properly.)
:::

Huang and colleagues ("Power of data in quantum machine learning", 2021) made this precise: classical
models trained on data can match quantum kernel models unless the **geometric difference** between
the quantum kernel and the best classical kernel is large, and they showed how to construct datasets
where it is (the "projected quantum kernel"). Those datasets were engineered to favour the quantum
kernel; no natural classical dataset is known with a provable gap.

## Where quantum learning advantages are real

The firm results are in two places.

* **Structured classical tasks.** Liu, Arunachalam and Temme ("A rigorous and robust quantum speed-up
  in supervised machine learning", 2021) built a classification task from the discrete logarithm. A
  quantum kernel learns it efficiently, while any efficient classical learner would break a
  cryptographic assumption. **Proved, conditional** on that assumption; the task is artificial.
* **Quantum data.** If the data are quantum states produced by an experiment, a learner with a quantum
  memory can process several copies jointly. Huang, Kueng and Preskill ("Information-theoretic bounds on
  quantum advantage in machine learning", 2021) **proved** that for predicting averages over inputs the
  advantage is at most polynomial, but for some tasks (predicting properties to small worst-case error,
  learning certain processes) a quantum memory gives exponential savings in the number of
  experiments. Huang and colleagues ("Quantum advantage in learning from experiments", 2022)
  **demonstrated** such a separation on a superconducting processor, with the learning done
  quantumly on copies of the state. In the other direction, Huang, Kueng, Torlai, Albert and Preskill
  ("Provably efficient machine learning for quantum many-body problems", 2022) **proved** that
  *classical* ML on classical shadow data (lesson 6) learns ground-state properties of gapped
  Hamiltonians efficiently: a reminder that the right comparison is often quantum data with classical
  learning.

:::warning Common mistakes
1. **No classical baseline, or an untuned one.** Bowles, Ahmed and Schuld ("Better than classical?
   The subtle art of benchmarking quantum machine learning models", 2024) benchmarked many popular
   quantum models against standard classical ones on common tasks and found the classical models
   generally did as well or better. Always tune the classical model with the same care.
2. **Ignoring input and output costs.** An "exponential speedup" that assumes a QRAM or reads out
   only a quantum state may disappear end to end.
3. **Calling product-state embeddings quantum.** Without entanglement the kernel and the model are
   classically simulable, often in closed form.
4. **Shot-free simulations.** Noiseless statevector kernels hide concentration: with $S$ shots,
   entries below about $1/S$ are indistinguishable from zero.
5. **Toy datasets.** Downscaled MNIST on four qubits tells you nothing about scaling. Report how
   performance and cost change with $n$.
6. **Confusing trainability with advantage.** A model that trains well may be well trained *because*
   it lives in a classically tractable subspace.
:::

## Open problems and leads

| Problem | Status | Lead |
|---|---|---|
| A natural classical-data task with provable quantum advantage | **open** | Read Liu, Arunachalam and Temme (2021); try to replace the discrete logarithm by a problem with physical meaning while keeping the hardness argument |
| Do barren-plateau-free models always admit classical surrogates? | **conjectured** (Cerezo and colleagues, 2023) | Take a local-cost, shallow model from this lesson, compute its gradients from Pauli expectation values on small light cones, and build the classical surrogate explicitly |
| Kernels between "concentrated" and "classical" | **open** | Measure, for the IQP kernel, both test accuracy and the geometric difference to the best Gaussian kernel as the bandwidth varies, on a dataset of your choice |
| Learning from quantum data with near-term memory | separations **proved**; practical regimes **open** | Simulate Pauli-channel learning with and without a two-copy quantum memory for 4-6 qubits and compare the number of experiments needed |
| End-to-end linear-algebra applications without QRAM | **open** | Find a sparse, well-conditioned family (for example from a physical Hamiltonian) where the output statistic you need is cheap to read out, and write the full cost including state preparation |

:::quiz Quick check
- q: 'Which assumption did Tang''s dequantisation of the quantum recommendation algorithm give the classical computer?'
  options: ['Sampling access to rows and entries with probability proportional to their squared norms', 'A quantum random-access memory', 'Exact knowledge of the singular value decomposition', 'Exponentially many processors']
  answer: A
  solution: |
    1. The quantum algorithm assumed the data were loaded so that it could prepare states with amplitudes proportional to the entries.
    2. The classical analogue is length-squared sampling access: **A**.
    3. With that access and a low-rank matrix, a classical algorithm matches the quantum one up to polynomial factors. B is a quantum resource; C would make the problem trivial; D is not what was assumed.
- q: 'Which statements about barren plateaus are correct? Select all that apply.'
  type: multi
  options: ['For 2-design circuits the gradient variance is exponentially small in $n$', 'Global cost functions can have barren plateaus even at shallow depth', 'Local costs never have barren plateaus at any depth', 'Noise can itself cause barren plateaus']
  answer: [A, B, D]
  solution: |
    1. A is McClean and colleagues' theorem.
    2. B is Cerezo and colleagues' result, visible in the lesson's first column.
    3. C is false: deep circuits approach 2-designs, and then even local costs plateau (third column).
    4. D: noise-induced barren plateaus are a known phenomenon.
- q: 'For the product embedding $\bigotimes_i R_y(sx_i)|0\rangle$, what is the fidelity kernel?'
  options: ['$\prod_i\cos^2(s(x_i - x_i'')/2)$', '$\sum_i\cos^2(s(x_i - x_i'')/2)$', '$e^{-s\lVert x - x''\rVert^2}$', 'It cannot be computed classically']
  answer: A
  solution: |
    1. Per qubit, $\langle0|R_y(-sx)R_y(sx'')|0\rangle = \cos(s(x - x'')/2)$.
    2. The overlap of product states is the product of overlaps; squaring gives **A**.
    3. B adds instead of multiplying; C is the Gaussian kernel (which A approaches for small $s$); D is false.
- q: 'With an embedding for which $k(x, x'') \approx 2^{-n}$ on 20 qubits, about how many shots per entry would you need to estimate an off-diagonal kernel entry to within 50% relative error?'
  options: ['Of the order of $10^{6}$ or more', 'About 100', 'About 20', 'One']
  answer: A
  solution: |
    1. The entry is about $2^{-20} \approx 10^{-6}$, estimated as a frequency of an outcome.
    2. To see even a few occurrences you need of the order of $10^{6}$ to $10^{7}$ shots per entry: **A**.
    3. For a training set of size $m$ there are $m^2/2$ entries, so this is hopeless at scale.
:::

## Exercises

:::exercise [easy] The product-state kernel is classical
Write `product_kernel(x, y, s)` returning $\prod_i\cos^2(s(x_i - y_i)/2)$. The tests check it against a
state-vector computation of $|\langle\phi(x)|\phi(y)\rangle|^2$ for $|\phi(x)\rangle = \bigotimes_iR_y(sx_i)|0\rangle$.

```python starter
import numpy as np

def product_kernel(x, y, s):
    pass
```

```python tests
import numpy as np
from functools import reduce
def phi(x, s):
    return reduce(np.kron, [np.array([np.cos(s * xi / 2), np.sin(s * xi / 2)]) for xi in x])
rng = np.random.default_rng(3)
for _ in range(5):
    x, y = rng.uniform(-2, 2, 5), rng.uniform(-2, 2, 5)
    for s in (0.3, 1.0, 2.5):
        assert abs(product_kernel(x, y, s) - abs(phi(x, s) @ phi(y, s)) ** 2) < 1e-12
assert abs(product_kernel([0.4, 1.0], [0.4, 1.0], 1.0) - 1) < 1e-12
```

:::solution
```python
import numpy as np

def product_kernel(x, y, s):
    d = np.asarray(x, float) - np.asarray(y, float)
    return float(np.prod(np.cos(s * d / 2) ** 2))
```
Each qubit contributes $\cos(s(x_i - y_i)/2)$ to the overlap. For small $s$,
$\cos^2(u/2) \approx e^{-u^2/4}$, so the kernel approaches a Gaussian kernel with $\gamma = s^2/4$: the
"quantum" model is a classical one in disguise.
:::
:::

:::exercise [easy] Condition numbers
Write `poisson_kappa(N)` returning the exact condition number of $\mathrm{tridiag}(-1, 2, -1)$ of size
$N$ from the closed-form eigenvalues $4\sin^2(k\pi/(2(N+1)))$, $k = 1..N$.

```python starter
import numpy as np

def poisson_kappa(N):
    pass
```

```python tests
import numpy as np
for N in (2, 5, 50):
    A = 2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1)
    ev = np.linalg.eigvalsh(A)
    assert abs(poisson_kappa(N) - ev[-1] / ev[0]) < 1e-6 * ev[-1] / ev[0]
assert abs(poisson_kappa(10 ** 6) / (4 * (10 ** 6 + 1) ** 2 / np.pi ** 2) - 1) < 1e-6
```

:::solution
```python
import numpy as np

def poisson_kappa(N):
    mu = lambda k: 4 * np.sin(k * np.pi / (2 * (N + 1))) ** 2
    return mu(N) / mu(1)
```
For large $N$ this approaches $4(N+1)^2/\pi^2$: a million grid points give $\kappa \approx 4\times10^{11}$.
Any algorithm whose cost is proportional to $\kappa$ pays that factor, which is why preconditioning is
as important for quantum linear solvers as for classical ones.
:::
:::

:::exercise [medium] Kernel ridge classification with a validation set
Write `krr_predict(Ktr, ytr, Kte, reg)` returning $\mathrm{sign}(K_{\text{te}}(K_{\text{tr}} + \text{reg}\cdot I)^{-1}y_{\text{tr}})$
and `select_and_test(kernel_fn, params, X, y, n_train, n_val)` that splits `X, y` in order into
training, validation and test parts, picks the parameter with the best validation accuracy (first one
on ties), and returns `(best_param, test_accuracy)`. Here `kernel_fn(A, B, param)` returns a kernel
matrix; use `reg = 1e-3`.

```python starter
import numpy as np

def krr_predict(Ktr, ytr, Kte, reg):
    pass

def select_and_test(kernel_fn, params, X, y, n_train, n_val):
    pass
```

```python tests
import numpy as np
def rbf(A, B, g):
    return np.exp(-g * ((A[:, None, :] - B[None, :, :]) ** 2).sum(-1))
rng = np.random.default_rng(1)
X = rng.uniform(-1, 1, (300, 4))
y = np.sign(X[:, 0] ** 2 + X[:, 1] ** 2 - 0.6)        # only 2 of the 4 features matter
pred = krr_predict(rbf(X[:100], X[:100], 3.0), y[:100], rbf(X[:100], X[:100], 3.0), 1e-3)
assert np.mean(pred == y[:100]) > 0.9, "training accuracy should be high"
best, acc = select_and_test(rbf, [100.0, 3.0, 0.001], X, y, 150, 75)
assert best == 3.0, f"the middle width should win on validation, got {best}"
assert acc > 0.75
```

:::hint
Split with slices: train `[:n_train]`, validation `[n_train:n_train + n_val]`, test the rest. For each
parameter, build the train-train and val-train kernels, predict, score. Then rebuild for the test set
with the best parameter only.
:::

:::solution
```python
import numpy as np

def krr_predict(Ktr, ytr, Kte, reg):
    alpha = np.linalg.solve(Ktr + reg * np.eye(len(ytr)), ytr)
    return np.sign(Kte @ alpha)

def select_and_test(kernel_fn, params, X, y, n_train, n_val):
    Xtr, ytr = X[:n_train], y[:n_train]
    Xva, yva = X[n_train:n_train + n_val], y[n_train:n_train + n_val]
    Xte, yte = X[n_train + n_val:], y[n_train + n_val:]
    best, best_acc = None, -1.0
    for p in params:
        acc = np.mean(krr_predict(kernel_fn(Xtr, Xtr, p), ytr, kernel_fn(Xva, Xtr, p), 1e-3) == yva)
        if acc > best_acc:
            best, best_acc = p, acc
    test = np.mean(krr_predict(kernel_fn(Xtr, Xtr, best), ytr, kernel_fn(Xte, Xtr, best), 1e-3) == yte)
    return best, float(test)
```
A very large $\gamma$ (here 100) makes the kernel nearly the identity and the model
memorises; a very small one makes it nearly constant and it underfits. Choosing on a validation set and
reporting the untouched test set is the minimum standard for any QML benchmark, quantum or classical.
:::
:::

:::exercise [medium] Geometric difference
Huang and colleagues define, for kernel matrices normalised to trace $m$ (the number of data points),
$g(K_C\,\|\,K_Q) = \sqrt{\lambda_{\max}\big(\sqrt{K_Q}\,(K_C + \text{reg}\,I)^{-1}\sqrt{K_Q}\big)}$. A value
near 1 means the classical kernel can fit anything the quantum one can. Write `geometric_difference(KC, KQ, reg=1e-6)`.

```python starter
import numpy as np

def geometric_difference(KC, KQ, reg=1e-6):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
A = rng.normal(size=(20, 20)); K = A @ A.T
assert abs(geometric_difference(K, K) - 1) < 1e-3, "a kernel compared with itself gives 1"
assert abs(geometric_difference(K, 3 * K) - 1) < 1e-3, "normalisation removes overall scale"
I = np.eye(20)
assert geometric_difference(np.ones((20, 20)) + 1e-3 * I, I) > 10, "a near-constant classical kernel cannot fit an identity kernel"
```

:::hint
Normalise each matrix by `K * m / np.trace(K)`. A symmetric positive semi-definite square root is
`V @ np.diag(np.sqrt(np.clip(w, 0, None))) @ V.T` from `w, V = np.linalg.eigh(K)`.
:::

:::solution
```python
import numpy as np

def geometric_difference(KC, KQ, reg=1e-6):
    m = KC.shape[0]
    KC = KC * m / np.trace(KC)
    KQ = KQ * m / np.trace(KQ)
    w, V = np.linalg.eigh(KQ)
    sq = V @ np.diag(np.sqrt(np.clip(w, 0, None))) @ V.T
    M = sq @ np.linalg.solve(KC + reg * np.eye(m), sq)
    return float(np.sqrt(np.max(np.linalg.eigvalsh((M + M.T) / 2))))
```
The quantity bounds how much worse a classical kernel model can be than the quantum one on *any*
labelling: if $g$ is small, no labelling favours the quantum kernel much. It is a property of the data
and the kernels only, which is why Huang and colleagues recommend computing it *before* running a
quantum experiment.
:::
:::

:::exercise [hard] Measuring a barren plateau
Write `global_grad_variance(n, layers, samples, seed)` using the lesson's ansatz (copied into the
starter) and the global cost $1 - |\langle0^n|\psi\rangle|^2$: the variance over `samples` random
parameter vectors of the parameter-shift derivative with respect to the first parameter. Then write
`decay_rate(ns, layers, samples, seed)` returning the slope $b$ of a least-squares fit
$\log_2\mathrm{Var} = a + bn$.

```python starter
import numpy as np

def ry(t): c, s = np.cos(t / 2), np.sin(t / 2); return np.array([[c, -s], [s, c]])
def rz(t): return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])

def apply_1q(psi, U, q, n):
    psi = psi.reshape(2 ** q, 2, 2 ** (n - q - 1))
    return np.einsum("ab,ibj->iaj", U, psi).reshape(-1)

def state(theta, n, layers):
    x = np.arange(2 ** n)
    ladder = np.prod([1 - 2 * (((x >> (n - 1 - q)) & 1) & ((x >> (n - 2 - q)) & 1)) for q in range(n - 1)], axis=0)
    psi = np.zeros(2 ** n, complex); psi[0] = 1
    th = theta.reshape(layers, n, 2)
    for l in range(layers):
        for q in range(n):
            psi = apply_1q(psi, rz(th[l, q, 1]) @ ry(th[l, q, 0]), q, n)
        psi = psi * ladder
    return psi

def global_grad_variance(n, layers, samples, seed):
    pass

def decay_rate(ns, layers, samples, seed):
    pass
```

```python tests
v2 = global_grad_variance(2, 2, 200, 1)
v8 = global_grad_variance(8, 2, 200, 1)
assert v2 > 0.01, v2
assert v8 / v2 < 0.05, f"the variance should fall by more than 20x from 2 to 8 qubits, got ratio {v8 / v2}"
b = decay_rate([2, 4, 6, 8], 2, 150, 2)
assert b < -0.8, f"expected roughly exponential decay (slope below -0.8 per qubit in log2), got {b}"
```

:::hint
Build `theta` uniformly in $[0, 2\pi)$ with `np.random.default_rng(seed)`; shift the first entry by
$\pm\pi/2$; the derivative is half the difference of the two costs. For the fit, use `np.polyfit(ns, np.log2(vars), 1)[0]`.
:::

:::solution
```python
import numpy as np

def ry(t): c, s = np.cos(t / 2), np.sin(t / 2); return np.array([[c, -s], [s, c]])
def rz(t): return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])

def apply_1q(psi, U, q, n):
    psi = psi.reshape(2 ** q, 2, 2 ** (n - q - 1))
    return np.einsum("ab,ibj->iaj", U, psi).reshape(-1)

def state(theta, n, layers):
    x = np.arange(2 ** n)
    ladder = np.prod([1 - 2 * (((x >> (n - 1 - q)) & 1) & ((x >> (n - 2 - q)) & 1)) for q in range(n - 1)], axis=0)
    psi = np.zeros(2 ** n, complex); psi[0] = 1
    th = theta.reshape(layers, n, 2)
    for l in range(layers):
        for q in range(n):
            psi = apply_1q(psi, rz(th[l, q, 1]) @ ry(th[l, q, 0]), q, n)
        psi = psi * ladder
    return psi

def global_grad_variance(n, layers, samples, seed):
    rng = np.random.default_rng(seed)
    cost = lambda th: 1 - abs(state(th, n, layers)[0]) ** 2
    g = []
    for _ in range(samples):
        th = rng.uniform(0, 2 * np.pi, layers * n * 2)
        e = np.zeros_like(th); e[0] = np.pi / 2
        g.append((cost(th + e) - cost(th - e)) / 2)
    return float(np.var(g))

def decay_rate(ns, layers, samples, seed):
    v = [global_grad_variance(n, layers, samples, seed + n) for n in ns]
    return float(np.polyfit(ns, np.log2(v), 1)[0])
```
A slope of about $-1$ or steeper in $\log_2$ means the variance halves (or worse) with every added
qubit, so the shots needed to resolve a gradient double with every qubit. For a shallow circuit the
reason is that the global cost depends on all qubits at once: with product-like states,
$|\langle0^n|\psi\rangle|^2$ is a product of $n$ factors, each typically below 1.
:::
:::

:::exercise [hard] Exponential concentration of a fidelity kernel
Using the IQP embedding from the lesson (copied into the starter), write
`offdiag_stats(n, m, scale, seed)` that draws `m` points uniformly in $[0, 2\pi)^n$ and returns the mean
and variance of the off-diagonal entries of the fidelity kernel. Then write `shots_to_resolve(mean)`
returning the number of shots needed so that the expected count of the measured outcome is at least
10, that is $\lceil 10/\text{mean}\rceil$.

```python starter
import numpy as np

def iqp_state(x, scale):
    n = len(x); idx = np.arange(2 ** n)
    z = 1 - 2 * ((idx[:, None] >> (n - 1 - np.arange(n))) & 1)
    xs = scale * np.asarray(x)
    phase = z @ xs + sum(xs[j] * xs[k] * z[:, j] * z[:, k] for j in range(n) for k in range(j + 1, n))
    def hadamard_all(v):
        v = v.copy(); h = 1
        while h < len(v):
            v = v.reshape(-1, 2, h)
            v = np.stack([v[:, 0] + v[:, 1], v[:, 0] - v[:, 1]], 1).reshape(-1); h *= 2
        return v / np.sqrt(len(v))
    return np.exp(1j * phase) * hadamard_all(np.exp(1j * phase) / np.sqrt(2 ** n))

def offdiag_stats(n, m, scale, seed):
    pass

def shots_to_resolve(mean):
    pass
```

```python tests
import numpy as np
m4, v4 = offdiag_stats(4, 25, 1.0, 0)
m8, v8 = offdiag_stats(8, 25, 1.0, 0)
assert 0.5 * 2 ** -4 < m4 < 2 * 2 ** -4, m4
assert 0.5 * 2 ** -8 < m8 < 2 * 2 ** -8, m8
assert v8 < v4 / 50, "variance collapses much faster than the mean"
ms, _ = offdiag_stats(8, 25, 0.05, 0)
assert ms > 0.5, "a small bandwidth keeps kernel values large"
assert shots_to_resolve(2 ** -20) == 10485760
```

:::hint
Stack the states into an $m\times2^n$ matrix $S$; the kernel is `np.abs(S.conj() @ S.T) ** 2`. Select
off-diagonal entries with a boolean mask `~np.eye(m, dtype=bool)`.
:::

:::solution
```python
import math
import numpy as np

def iqp_state(x, scale):
    n = len(x); idx = np.arange(2 ** n)
    z = 1 - 2 * ((idx[:, None] >> (n - 1 - np.arange(n))) & 1)
    xs = scale * np.asarray(x)
    phase = z @ xs + sum(xs[j] * xs[k] * z[:, j] * z[:, k] for j in range(n) for k in range(j + 1, n))
    def hadamard_all(v):
        v = v.copy(); h = 1
        while h < len(v):
            v = v.reshape(-1, 2, h)
            v = np.stack([v[:, 0] + v[:, 1], v[:, 0] - v[:, 1]], 1).reshape(-1); h *= 2
        return v / np.sqrt(len(v))
    return np.exp(1j * phase) * hadamard_all(np.exp(1j * phase) / np.sqrt(2 ** n))

def offdiag_stats(n, m, scale, seed):
    rng = np.random.default_rng(seed)
    X = rng.uniform(0, 2 * np.pi, (m, n))
    S = np.array([iqp_state(x, scale) for x in X])
    K = np.abs(S.conj() @ S.T) ** 2
    off = K[~np.eye(m, dtype=bool)]
    return float(off.mean()), float(off.var())

def shots_to_resolve(mean):
    return math.ceil(10 / mean)
```
At 20 qubits about ten million shots per kernel entry are needed merely to see the overlap, and a
training set of 1,000 points has half a million entries. The variance collapsing faster than the mean
means the entries also stop carrying information about *which* pairs are similar. Shrinking the
bandwidth fixes both, at the price of moving the kernel towards a classical one: measure both effects
before claiming anything.
:::
:::

:::summary
- Sort QML claims by data (classical or quantum) and model; ask what is proved, conditional, dequantised or merely hoped.
- HHL solves sparse linear systems in a BQP-complete way, but its speedup depends on state preparation, sparsity, condition number and readout; for discretised PDEs $\kappa \sim N^2$ leaves at most a polynomial gain.
- Dequantisation (Tang and others) gives classical algorithms with polynomial overhead for low-rank problems under the same sampling access.
- Barren plateaus: gradient variance $O(2^{-n})$ for random circuits and for global costs even at shallow depth; models proved free of them may be classically simulable (conjectured).
- Fidelity kernels concentrate exponentially ($k \approx 2^{-n}$); bandwidth helps but pushes kernels towards classical ones; tuned classical baselines usually match quantum models on classical data.
- Firm advantages: structured cryptographic tasks (conditional) and learning from quantum data with quantum memory (proved, demonstrated).
:::
