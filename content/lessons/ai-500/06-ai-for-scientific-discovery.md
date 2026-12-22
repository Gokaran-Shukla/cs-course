---
title: "AI for scientific discovery"
minutes: 120
objectives:
  - "Map the main ways machine learning contributes to science: surrogates, equation discovery, solution operators, search and automation"
  - "Build a rotation-, translation- and permutation-invariant model of a potential energy surface and show why symmetry matters"
  - "Recover governing equations from data with sparse regression (SINDy)"
  - "Detect data leakage with grouped cross-validation, and evaluate discovery claims critically"
  - "Identify open problems at the boundary of AI and the natural sciences, with concrete datasets and tools"
---

In 2020 a neural network predicted the three-dimensional structures of proteins from their amino-acid sequences with
accuracy that, for many targets, rivalled experimental methods: a problem biologists had worked on for fifty years. In 2023 a
graph network screened millions of hypothetical crystals and proposed hundreds of thousands of new stable materials, and
within months other scientists published careful arguments that many were neither new nor useful. Both stories are typical
of AI for science today: real breakthroughs, large claims, and a pressing need for scientific standards of evidence. This
lesson shows you the main methods through miniatures you can run, the evaluation traps that catch even experienced groups, and
where the open problems are, especially for physical sciences such as materials and chemistry.

## Five ways machine learning enters science

| Role | Idea | Landmark examples |
|---|---|---|
| **Surrogate** | learn a cheap approximation to an expensive simulation or experiment | machine-learned interatomic potentials; weather emulators |
| **Equation discovery** | find a compact symbolic law from data | SINDy; symbolic regression |
| **Solution operator** | learn the map from problem data (initial conditions, coefficients) to solutions | physics-informed networks; neural operators |
| **Search and design** | propose candidates (structures, molecules, programs, proofs) and check them | protein structure prediction; materials screening; program search for mathematics |
| **Automation** | close the loop: propose, test, update, with robots or code | self-driving laboratories; Bayesian optimisation (ai-400 lesson 6) |

Jumper et al., *Highly accurate protein structure prediction with AlphaFold* (2021), is the reference success: at the CASP14
blind assessment its predictions were far more accurate than any competitor's, and its database now holds predicted structures
for most known proteins. Abramson et al., *Accurate structure prediction of biomolecular interactions with AlphaFold 3* (2024),
extended it to complexes with nucleic acids, ligands and ions using a diffusion model (ai-400 lesson 7). Lam et al., *Learning
skillful medium-range global weather forecasting* (2023), trained a graph network on 39 years of reanalysis data that beat
the leading operational deterministic forecast on most verification targets at a tiny fraction of the cost, and Price et al.,
*Probabilistic weather forecasting with machine learning* (2025), did the same for ensemble forecasts with a diffusion model.

Wang et al., *Scientific discovery in the age of artificial intelligence* (2023), is a broad survey. The rest of this lesson
goes deep on the ideas that make these systems work and the evidence standards they must meet.

## Symmetry: learning a potential energy surface

The most widespread use of ML in physics and chemistry is the **machine-learned interatomic potential** (MLIP): a model of the
energy $E(\mathbf R)$ of a configuration of atoms $\mathbf R = (\mathbf r_1, \dots, \mathbf r_N)$, trained on quantum-mechanical
calculations such as density functional theory, and used to run molecular dynamics millions of times faster. Forces are
$\mathbf F_i = -\nabla_{\mathbf r_i}E$.

Physics fixes what such a model must respect. The energy is **invariant** under rotations and translations of the whole
configuration and under permutations of identical atoms; forces are **equivariant** (they rotate with the configuration).
There are three ways to build this in:

1. **Invariant descriptors.** Behler and Parrinello, *Generalized Neural-Network Representation of High-Dimensional
   Potential-Energy Surfaces* (2007), wrote $E = \sum_i E_i$ as a sum of atomic energies, each a network applied to
   **symmetry functions** of the distances and angles to the atom's neighbours within a cut-off. Bartók, Payne, Kondor and
   Csányi, *Gaussian Approximation Potentials* (2010), used kernels on similar descriptors.
2. **Invariant message passing.** Schütt et al., *SchNet: A continuous-filter convolutional neural network for modeling quantum
   interactions* (2017), and Gilmer et al., *Neural Message Passing for Quantum Chemistry* (2017), pass messages along edges
   weighted by interatomic distances.
3. **Equivariant networks.** Thomas et al., *Tensor field networks* (2018), Batzner et al., *E(3)-equivariant graph neural networks
   for data-efficient and accurate interatomic potentials* (2022), and Batatia et al., *MACE: Higher Order Equivariant Message
   Passing Neural Networks for Fast and Accurate Force Fields* (2022), carry vector and tensor features that rotate correctly
   (built from spherical harmonics), which makes them markedly more data-efficient.

:::example Why invariance matters, in thirty lines
**Problem.** Learn the Lennard-Jones energy $E = \sum_{i<j} 4(r_{ij}^{-12} - r_{ij}^{-6})$ of 3-atom clusters from 300 training
configurations with kernel ridge regression, using (a) raw Cartesian coordinates and (b) an invariant descriptor: the sorted
inverse distances. Test on held-out clusters and on the same clusters randomly rotated and translated.

**Plan.** Gaussian kernel $k(f, f') = e^{-\gamma\|f - f'\|^2}$; solve $(K + \lambda I)\alpha = y$; predict $k(f_*, F)\alpha$.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
def lj_energy(R):
    D = np.linalg.norm(R[:, None] - R[None], axis=-1)[np.triu_indices(len(R), 1)]
    return np.sum(4 * (D ** -12 - D ** -6))

def sample(n, natoms=3):
    out = []
    while len(out) < n:
        R = rng.uniform(-1, 1, (natoms, 3))
        D = np.linalg.norm(R[:, None] - R[None], axis=-1)[np.triu_indices(natoms, 1)]
        if D.min() > 0.95 and D.max() < 2.0:          # keep physically sensible clusters
            out.append(R)
    return np.array(out)

def random_motion(R):
    Q, _ = np.linalg.qr(rng.normal(size=(3, 3)))      # random orthogonal matrix
    return R @ Q.T + rng.normal(size=3)

raw = lambda Rs: Rs.reshape(len(Rs), -1)
def invariant(Rs):
    iu = np.triu_indices(Rs.shape[1], 1)
    D = np.linalg.norm(Rs[:, :, None] - Rs[:, None, :], axis=-1)[:, iu[0], iu[1]]
    return np.sort(1 / D, axis=1)                     # sorting removes the atom order

def krr(F, y, Ft, gamma, lam=1e-6):
    K = lambda A, B: np.exp(-gamma * ((A[:, None] - B[None]) ** 2).sum(-1))
    return K(Ft, F) @ np.linalg.solve(K(F, F) + lam * np.eye(len(F)), y)

Rtr, Rte = sample(300), sample(300)
Rmoved = np.array([random_motion(R) for R in Rte])
ytr, yte = np.array([lj_energy(R) for R in Rtr]), np.array([lj_energy(R) for R in Rte])
print(f"spread of test energies (std): {yte.std():.3f}")
for name, feat, gamma in [("raw coordinates", raw, 0.5), ("invariant", invariant, 8.0)]:
    rmse = np.sqrt(np.mean((krr(feat(Rtr), ytr, feat(Rte), gamma) - yte) ** 2))
    rmse_m = np.sqrt(np.mean((krr(feat(Rtr), ytr, feat(Rmoved), gamma) - yte) ** 2))
    print(f"{name:16s}: test RMSE {rmse:.3f}   after rotating and translating the test set {rmse_m:.3f}")
```

1. With raw coordinates the model is worse than predicting the mean (RMSE about 0.9 against a spread of 0.73): 300 samples
   of a 9-dimensional input cannot teach it that moving the whole cluster changes nothing. On moved clusters it is worse still.
2. With the invariant descriptor the error is about 0.013, roughly 50 times smaller than the spread, and **identical** on moved
   clusters, by construction.

**Check.** The invariant input lives in 3 dimensions instead of 9, and every training example now counts for all its
rotations, translations and relabellings. That is the general lesson of geometric deep learning: building known symmetries
into the model is equivalent to an enormous amount of data augmentation, and it guarantees the symmetry exactly, which
augmentation only approximates.
:::

Current research builds **universal** potentials trained on large DFT databases that cover most of the periodic table (for
example Batatia et al., *A foundation model for atomistic materials chemistry*, 2023, trained on relaxation trajectories from
the Materials Project database). Riebesell et al., *Matbench Discovery*, a benchmark first released in 2023, tests whether such
models identify stable crystals in a realistic prospective setting. How far universal potentials can be trusted for
properties far from their training data (defects, interfaces, magnetism, high pressure) is **open**, and fine-tuning on
system-specific data is standard practice.

## Learning equations from data

A surrogate predicts; a scientist also wants to **understand**. Brunton, Proctor and Kutz, *Discovering governing equations from
data by sparse identification of nonlinear dynamical systems* (2016), introduced **SINDy**. Given measurements $X(t)$ and
estimated derivatives $\dot X$, build a **library** $\Theta(X)$ of candidate terms (constants, polynomials, trigonometric
functions...) and look for a **sparse** coefficient matrix $\Xi$ with
$$
\dot X \approx \Theta(X)\,\Xi.
$$
Sparsity encodes the belief that physical laws have few terms. Their algorithm, **sequentially thresholded least squares**
(STLSQ), alternates least squares with setting small coefficients to zero.

:::example Rediscovering the Lorenz equations
**Problem.** Simulate the Lorenz system $\dot x = 10(y - x)$, $\dot y = x(28 - z) - y$, $\dot z = xy - \tfrac83 z$, and
recover the equations from the trajectory alone.

**Plan.** Integrate with fourth-order Runge-Kutta; estimate derivatives by central differences; library of all monomials up to
degree 2 in $(x, y, z)$ (10 terms); STLSQ with threshold 0.5.

**Solution.**

```python run
import numpy as np

def lorenz(s, sigma=10.0, rho=28.0, beta=8 / 3):
    x, y, z = s
    return np.array([sigma * (y - x), x * (rho - z) - y, x * y - beta * z])

def rk4(f, s0, dt, n):
    out, s = np.empty((n, 3)), np.array(s0, float)
    for i in range(n):
        out[i] = s
        k1 = f(s); k2 = f(s + dt / 2 * k1); k3 = f(s + dt / 2 * k2); k4 = f(s + dt * k3)
        s = s + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return out

dt = 0.002
X = rk4(lorenz, [-8, 7, 27], dt, 10000)
dX = (X[2:] - X[:-2]) / (2 * dt)                        # central differences
x, y, z = X[1:-1].T
names = ["1", "x", "y", "z", "x^2", "xy", "xz", "y^2", "yz", "z^2"]
Theta = np.c_[np.ones_like(x), x, y, z, x * x, x * y, x * z, y * y, y * z, z * z]

def stlsq(Theta, dX, threshold, iters=10):
    Xi = np.linalg.lstsq(Theta, dX, rcond=None)[0]
    for _ in range(iters):
        small = np.abs(Xi) < threshold
        Xi[small] = 0
        for k in range(dX.shape[1]):                   # refit the surviving terms
            keep = ~small[:, k]
            Xi[keep, k] = np.linalg.lstsq(Theta[:, keep], dX[:, k], rcond=None)[0]
    return Xi

Xi = stlsq(Theta, dX, threshold=0.5)
for k, v in enumerate("xyz"):
    print(f"d{v}/dt = " + " + ".join(f"{Xi[i, k]:.3f} {names[i]}" for i in range(10) if Xi[i, k] != 0))
```

1. The output is $\dot x = -9.999x + 9.999y$, $\dot y = 27.99x - 0.998y - 1.000xz$, $\dot z = -2.666z + 1.000xy$.
2. Of 30 candidate coefficients, exactly the 7 true ones survive, each within 0.1% of its true value.

**Check.** The leftover error comes from the finite-difference derivative ($O(\Delta t^2)$). With noisy measurements,
derivatives must be smoothed first (for example by total-variation regularised differentiation or by fitting a spline), and
the threshold must be chosen carefully: too low keeps spurious terms, too high deletes real ones. Exercise 5 asks you to
explore this.
:::

SINDy needs the right library. **Symbolic regression** searches over expression trees instead: Schmidt and Lipson, *Distilling
Free-Form Natural Laws from Experimental Data* (2009), used genetic programming; Udrescu and Tegmark, *AI Feynman: A
physics-inspired method for symbolic regression* (2020), combined neural fitting with tests for symmetry and separability and
rediscovered 100 equations from the Feynman lectures; Cranmer, *Interpretable Machine Learning for Science with PySR and
SymbolicRegression.jl* (2023), is a widely used open tool. Cranmer et al., *Discovering Symbolic Models from Deep Learning with
Physical Inductive Biases* (2020), trained a graph network on particle simulations and then fitted symbolic formulas to its
learned messages, recovering force laws: an example of "train a network, then distil it into an equation".

## Learning solution operators

Many scientific problems ask for solutions of differential equations for many different inputs. Two families of methods:

**Physics-informed neural networks** (PINNs; Raissi, Perdikaris and Karniadakis, *Physics-informed neural networks: A deep
learning framework for solving forward and inverse problems involving nonlinear partial differential equations*, 2019) fit a
network $u_\theta(x, t)$ to one solution by penalising the PDE residual at collocation points, with automatic differentiation
for the derivatives:
$$
\mathcal L(\theta) = \frac{1}{N_r}\sum_{i}\big|\mathcal N[u_\theta](x_i, t_i)\big|^2
+ \frac{1}{N_b}\sum_{j}\big|u_\theta(x_j, t_j) - g_j\big|^2 + \frac{1}{N_d}\sum_k\big|u_\theta(x_k, t_k) - u_k^{\text{obs}}\big|^2 .
$$
They shine for inverse problems with sparse data, but training is often hard: Krishnapriyan et al., *Characterizing possible
failure modes in physics-informed neural networks* (2021), showed failures on simple convection problems caused by the
ill-conditioned loss landscape, not by network capacity.

**Neural operators** learn the map between function spaces, from (say) the initial condition to the solution at a later time,
across many instances. Li et al., *Fourier Neural Operator for Parametric Partial Differential Equations* (2021), alternate
pointwise linear maps with convolutions applied as multiplication in Fourier space,
$$
v_{t+1}(x) = \sigma\Big(W v_t(x) + \mathcal F^{-1}\big(R_\phi \cdot \mathcal F v_t\big)(x)\Big),
$$
keeping only the lowest Fourier modes, so the same weights work at any grid resolution. Lu, Jin, Pang, Zhang and Karniadakis,
*Learning nonlinear operators via DeepONet based on the universal approximation theorem of operators* (2021), split the
network into a branch (encoding the input function) and a trunk (encoding the query point).

How good are they, really? McGreivy and Hakim, *Weak baselines and reporting biases lead to overoptimism in machine learning
for fluid-related partial differential equations* (2024), reviewed published claims and found that most comparisons used weak
numerical baselines; against strong classical solvers at equal accuracy, reported speed-ups mostly shrank or vanished. The
**established** wins are in settings like weather, where the physics is only partly known, data are abundant and classical
models are expensive; for well-posed PDEs with good solvers, the case is **contested**.

## Discovery claims, search, and the evidence they need

**Search with a checker** is where AI has made verifiable mathematical contributions. Fawzi et al., *Discovering faster matrix
multiplication algorithms with reinforcement learning* (2022), found a way to multiply $4 \times 4$ matrices over the two-element
field with 47 multiplications, improving on 49 from applying Strassen's algorithm twice. Romera-Paredes et al., *Mathematical
discoveries from program search with large language models* (2024), evolved programs written by a language model, scored by an
exact evaluator, and found larger cap sets in dimension 8 than previously known. Trinh, Wu, Le, He and Luong, *Solving olympiad
geometry without human demonstrations* (2024), combined a language model that proposes auxiliary constructions with a symbolic
deduction engine and solved 25 of 30 olympiad geometry problems in their benchmark. Davies et al., *Advancing mathematics by
guiding human intuition with AI* (2021), used attribution methods on trained models to suggest conjectures in knot theory and
representation theory that mathematicians then proved. In each case the **checker** (a verifier, a proof, a human proof)
carries the evidential weight.

In the natural sciences the checker is an experiment, and claims are harder. Merchant et al., *Scaling deep learning for
materials discovery* (2023), reported 2.2 million crystal structures predicted to be stable relative to previously known
materials, of which about 381,000 lie on the updated convex hull of formation energies. Cheetham and Seshadri, *Artificial
Intelligence Driving Materials Discovery? Perspective on the Article: Scaling Deep Learning for Materials Discovery* (2024),
examined samples of these and argued that many are minor variants of known compounds, would be disordered in reality, or lack
any evident use. Szymanski et al., *An autonomous laboratory for the accelerated synthesis of novel materials* (2023), reported a
robotic lab that synthesised 41 of 58 target compounds in 17 days; Leeman et al., *Challenges in High-Throughput Inorganic
Materials Prediction and Autonomous Synthesis* (2024), re-analysed the diffraction data and questioned whether the products
were new and correctly identified. The pattern to learn: **computational stability is not synthesisability, synthesis is not
novelty, and novelty is not usefulness**. Each step needs its own evidence.

The most common failure, though, is mundane. Kapoor and Narayanan, *Leakage and the reproducibility crisis in
machine-learning-based science* (2023), surveyed published studies across many fields and found data leakage, information from
the test set reaching training, to be widespread, inflating reported performance. In science the usual form is **group
leakage**: random splits put near-duplicates (the same protein family, polymorphs of one compound, frames of one simulation,
measurements from one patient) into both training and test sets.

```python run
import numpy as np

rng = np.random.default_rng(0)
G, per, d = 30, 20, 5                                    # 30 "chemical families", 20 members each
centres = rng.normal(0, 3, (G, d)); family_offset = rng.normal(0, 1, G)
X = np.vstack([c + 0.3 * rng.normal(size=(per, d)) for c in centres])
family = np.repeat(np.arange(G), per)
y = np.sin(X[:, 0]) + 0.5 * X[:, 1] + family_offset[family] + 0.05 * rng.normal(size=len(family))

def knn(Xtr, ytr, Xte, k=5):
    D = ((Xte[:, None] - Xtr[None]) ** 2).sum(-1)
    return ytr[np.argsort(D, axis=1)[:, :k]].mean(axis=1)

def cv_rmse(fold):
    errs = [np.mean((knn(X[fold != f], y[fold != f], X[fold == f]) - y[fold == f]) ** 2) for f in range(5)]
    return np.sqrt(np.mean(errs))

print(f"spread of y (std):                {y.std():.2f}")
print(f"5-fold CV, random split:          RMSE {cv_rmse(rng.integers(0, 5, len(y))):.2f}")
print(f"5-fold CV, whole families held out: RMSE {cv_rmse(family % 5):.2f}")
```

The random split reports an error of 0.20, a tenth of the spread: an apparently excellent model. Hold out whole families, the
realistic test for discovering something new, and the error is 1.7, barely better than predicting the mean. The model learned
each family's offset from its siblings; it learned almost nothing transferable. For materials use composition- or
structure-based clustering (for example leave-one-cluster-out, as in Meredig et al., *Can machine learning identify the next
high-temperature superconductor? Examining extrapolation performance for materials discovery*, 2018); for proteins, split by
sequence-identity clusters; for molecules, by scaffold; for time series, by time.

## The frontier: status and open problems

| Claim | Status |
|---|---|
| Learned structure predictors give near-experimental accuracy for many single-chain proteins | **established** (blind assessment) |
| ML weather models match or beat leading operational forecasts on standard scores | **established** for medium range; extremes and climate timescales debated |
| Equivariant potentials are more data-efficient than invariant or unconstrained ones | **established** |
| Universal potentials are reliable far from their training distribution | **open** |
| Neural PDE solvers beat strong classical solvers on well-posed problems | **contested** |
| Sparse regression recovers governing equations from clean data with the right library | **established**; noisy, partial data is hard |
| AI systems have produced new, verified mathematical results | **established** (with exact checkers) |
| Large-scale AI materials discovery yields many new, useful, synthesisable materials | **contested** |
| Autonomous "AI scientists" can carry out end-to-end novel research | **speculative**; early systems produce plausible but rarely significant work |

Open problems with leads:

1. **Uncertainty-aware potentials and active learning.** *Lead:* train an ensemble of small potentials (or a Gaussian process,
   ai-400 lesson 5) on a few hundred DFT or classical-force-field configurations of a simple material, run molecular dynamics,
   and add configurations where the ensemble disagrees. Datasets: MD17 (Chmiela et al., *Machine learning of accurate
   energy-conserving molecular force fields*, 2017) or a Lennard-Jones/EAM system you generate yourself. Milestone: a learning
   curve showing active selection beats random selection for the same number of labels.
2. **Equation discovery from noisy, partial observations.** *Lead:* extend the SINDy miniature to noisy data and to the case
   where one variable is unobserved; compare derivative smoothing methods, then read about weak-form SINDy, which integrates
   against test functions instead of differentiating. Milestone: recover Lorenz at 1% noise.
3. **Honest benchmarks for neural PDE solvers.** *Lead:* PDEBench (Takamoto et al., *PDEBench: An Extensive Benchmark for
   Scientific Machine Learning*, 2022) provides data; compare an FNO with a well-tuned spectral or finite-volume solver at matched
   accuracy and report cost-accuracy curves as McGreivy and Hakim recommend.
4. **Prospective materials discovery.** *Lead:* use Matbench Discovery's protocol: train on structures known before a cut-off
   date and evaluate on later ones; add a leave-one-chemical-family-out split and see how rankings of models change. For magnetic
   or spin-orbit-sensitive properties (where DFT labels are expensive and scarce) the gap between in-distribution and
   prospective performance is largely unmeasured.
5. **Program search for scientific heuristics.** *Lead:* reproduce the FunSearch idea at small scale without a language model:
   evolve Python heuristics for online bin packing (random mutations of a scoring function) against an exact simulator, then
   ask whether an LLM proposer improves sample efficiency.

:::warning Common mistakes
1. **Random splits on grouped data.** Near-duplicates in train and test inflate scores; split by family, scaffold, cluster or
   time, and say which.
2. **Weak baselines.** Compare against the best classical method at equal accuracy or equal cost, not against a coarse grid
   or an untuned solver.
3. **Breaking a known symmetry.** Raw coordinates waste data and give physically inconsistent predictions; use invariant or
   equivariant models, and conserve energy by predicting forces as gradients.
4. **Treating computed stability as discovery.** Thermodynamic stability on a DFT hull is a filter, not evidence that a
   material can be made or is useful.
5. **Trusting a surrogate outside its training distribution.** Report where the training data lie and monitor uncertainty
   during use (for example in molecular dynamics, where trajectories can drift into unseen regions).
:::

:::quiz Quick check
- q: "Why did the invariant descriptor beat raw coordinates so dramatically in the potential-energy example?"
  options: ["It encodes rotation, translation and permutation invariance exactly, so each example counts for all its symmetric copies", "Inverse distances are always more accurate than distances", "Kernel ridge regression cannot use 9-dimensional inputs", "The raw model used a smaller training set"]
  answer: A
  solution: |
    1. The energy does not change under rigid motions or relabelling, but a model on raw coordinates must learn that from data.
    2. The invariant descriptor makes all symmetric copies identical inputs, shrinking the effective input space and guaranteeing the symmetry: **A**.
    3. B overstates (the choice of inverse distances helps smoothness but is not the main effect); C is false; D is false: both used the same 300 examples.
- q: "In SINDy, what does the threshold in sequentially thresholded least squares control?"
  options: ["How small a coefficient must be to be removed, trading spurious terms against deleting real ones", "The step size of gradient descent", "The degree of the polynomial library", "The time step of the integrator"]
  answer: A
  solution: |
    1. STLSQ zeroes coefficients below the threshold and refits the rest.
    2. A low threshold keeps noise-fitted terms; a high one deletes genuine small terms: **A**.
    3. B: there is no gradient descent; C and D are chosen separately.
- q: "A model scores RMSE 0.2 with a random split but 1.7 with whole chemical families held out (target std 2.0). What should you report as its ability to predict new families?"
  options: ["The grouped result: it has little skill on unseen families", "The random-split result, since it uses more data", "The average of the two", "Neither: the model is broken"]
  answer: A
  solution: |
    1. Discovery means predicting for materials unlike the training set; the grouped split simulates that.
    2. The random split leaks family information through near-duplicates, inflating the score: report **A**.
    3. B is the leakage trap; C has no meaning; D is wrong: the model works within families, which may be useful for interpolation.
- q: "Which claims are well established? Select all that apply."
  type: multi
  options: ["ML weather models match or beat leading operational medium-range forecasts on standard scores", "Neural PDE solvers are generally faster than strong classical solvers at equal accuracy", "Search with exact checkers has produced new verified mathematical results", "Large-scale screening has delivered hundreds of thousands of new useful materials"]
  answer: [A, C]
  solution: |
    1. A is supported by peer-reviewed comparisons on standard verification scores.
    2. B is contested: careful comparisons against strong baselines often remove the advantage.
    3. C is established (matrix multiplication schemes, cap sets), because the checkers make results verifiable.
    4. D is contested: stability predictions are not synthesis, novelty or usefulness.
    5. So **A and C**.
:::

## Exercises

:::exercise [easy] A polynomial library
Write `poly_library(X)` that, for an array `X` of shape `(n, 3)` with columns $x, y, z$, returns `(Theta, names)`: the 10
columns $1, x, y, z, x^2, xy, xz, y^2, yz, z^2$ in that order and their names.

```python starter
import numpy as np

def poly_library(X):
    pass
```

```python tests
import numpy as np
X = np.array([[1.0, 2.0, 3.0], [0.0, -1.0, 2.0]])
Theta, names = poly_library(X)
assert Theta.shape == (2, 10) and len(names) == 10
assert names[:4] == ["1", "x", "y", "z"] and names[5] == "xy"
assert np.allclose(Theta[0], [1, 1, 2, 3, 1, 2, 3, 4, 6, 9])
assert np.allclose(Theta[1], [1, 0, -1, 2, 0, 0, 0, 1, -2, 4])
```

:::solution
```python
import numpy as np

def poly_library(X):
    x, y, z = X.T
    names = ["1", "x", "y", "z", "x^2", "xy", "xz", "y^2", "yz", "z^2"]
    Theta = np.c_[np.ones_like(x), x, y, z, x * x, x * y, x * z, y * y, y * z, z * z]
    return Theta, names
```
The library is the hypothesis space of SINDy: a law is discoverable only if it is a sparse combination of these columns. For
$k$ variables and degree $p$ there are $\binom{k+p}{p}$ monomials, so libraries grow quickly and columns become strongly
correlated, which is one reason sparse regression struggles in high dimensions.
:::
:::

:::exercise [easy] An invariant descriptor
Write `descriptor(R)` returning the sorted inverse interatomic distances of one configuration `R` (shape `(natoms, 3)`), and
check that it is unchanged by rotation, translation and relabelling of atoms.

```python starter
import numpy as np

def descriptor(R):
    pass
```

```python tests
import numpy as np
r = np.random.default_rng(0)
R = r.normal(size=(4, 3))
Q, _ = np.linalg.qr(r.normal(size=(3, 3)))
moved = (R @ Q.T + np.array([1.0, -2.0, 0.5]))[[2, 0, 3, 1]]
assert descriptor(R).shape == (6,), "4 atoms have 6 pairs"
assert np.allclose(descriptor(R), descriptor(moved)), "invariant to rotation, translation and permutation"
assert not np.allclose(descriptor(R), descriptor(1.1 * R)), "but sensitive to a change of shape"
```

:::solution
```python
import numpy as np

def descriptor(R):
    iu = np.triu_indices(len(R), 1)
    D = np.linalg.norm(R[:, None] - R[None], axis=-1)[iu]
    return np.sort(1.0 / D)
```
Distances are unchanged by rigid motions, and sorting removes the atom order. For three atoms the sorted distances determine
the triangle completely, so nothing is lost. For larger clusters sorted pair distances are **not** complete: different
configurations can share them, which is why practical descriptors (Behler-Parrinello functions, SOAP, ACE) also encode angles
and neighbourhoods per atom.
:::
:::

:::exercise [medium] Sequentially thresholded least squares
Write `stlsq(Theta, dX, threshold, iters=10)` as described in the lesson and test it on a synthetic sparse problem.

```python starter
import numpy as np

def stlsq(Theta, dX, threshold, iters=10):
    pass
```

```python tests
import numpy as np
r = np.random.default_rng(0)
Theta = r.normal(size=(500, 8))
Xi_true = np.zeros((8, 2)); Xi_true[1, 0] = 2.0; Xi_true[4, 0] = -0.7; Xi_true[6, 1] = 1.5
dX = Theta @ Xi_true + 0.01 * r.normal(size=(500, 2))
Xi = stlsq(Theta, dX, 0.1)
assert np.array_equal(Xi != 0, Xi_true != 0), "exactly the true terms should survive"
assert np.allclose(Xi, Xi_true, atol=0.01)
assert (stlsq(Theta, dX, 1.0) != 0).sum() == 2, "a high threshold deletes the small true term"
```

:::hint
Start from the least-squares solution. In each iteration, zero the small entries, then for each output column refit by least
squares using only the columns of `Theta` whose coefficients survived.
:::

:::solution
```python
import numpy as np

def stlsq(Theta, dX, threshold, iters=10):
    Xi = np.linalg.lstsq(Theta, dX, rcond=None)[0]
    for _ in range(iters):
        small = np.abs(Xi) < threshold
        Xi[small] = 0
        for k in range(dX.shape[1]):
            keep = ~small[:, k]
            if keep.any():
                Xi[keep, k] = np.linalg.lstsq(Theta[:, keep], dX[:, k], rcond=None)[0]
    return Xi
```
Refitting after each thresholding step matters: once spurious terms are gone, the true coefficients no longer have to
compensate for them. STLSQ is a cheap approximation to $\ell_0$-penalised regression; with threshold 1.0 the genuine
coefficient $-0.7$ is removed, a reminder that the threshold encodes a prior about how small a real term can be.
:::
:::

:::exercise [medium] Grouped versus random cross-validation
Write `cv_rmse(X, y, folds, k=5)` returning the root mean squared error of $k$-nearest-neighbour regression over 5 folds given
an array `folds` of fold labels 0 to 4, and `grouped_folds(groups)` that assigns whole groups to folds (`groups % 5` for integer
group ids). Show that the random split is far more optimistic.

```python starter
import numpy as np

def cv_rmse(X, y, folds, k=5):
    pass

def grouped_folds(groups):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
G, per, d = 30, 20, 5
centres = rng.normal(0, 3, (G, d)); off = rng.normal(0, 1, G)
X = np.vstack([c + 0.3 * rng.normal(size=(per, d)) for c in centres]); g = np.repeat(np.arange(G), per)
y = np.sin(X[:, 0]) + 0.5 * X[:, 1] + off[g] + 0.05 * rng.normal(size=len(g))
rand = cv_rmse(X, y, rng.integers(0, 5, len(y)))
grp = cv_rmse(X, y, grouped_folds(g))
assert rand < 0.4 and grp > 1.2, f"random {rand:.2f}, grouped {grp:.2f}"
f = grouped_folds(g)
assert all(len(set(f[g == j])) == 1 for j in range(G)), "each group must sit in exactly one fold"
```

:::hint
For each fold, train on `folds != f` and test on `folds == f`; collect squared errors, average over folds, then take the square
root. Neighbours come from `np.argsort` of squared distances.
:::

:::solution
```python
import numpy as np

def cv_rmse(X, y, folds, k=5):
    errs = []
    for f in range(5):
        tr, te = folds != f, folds == f
        D = ((X[te][:, None] - X[tr][None]) ** 2).sum(-1)
        pred = y[tr][np.argsort(D, axis=1)[:, :k]].mean(axis=1)
        errs.append(np.mean((pred - y[te]) ** 2))
    return float(np.sqrt(np.mean(errs)))

def grouped_folds(groups):
    return np.asarray(groups) % 5
```
With a random split, a test point's nearest neighbours are its own family members, which share its offset, so the prediction
is nearly perfect without learning the transferable part of the function. With whole families held out, neighbours come from
other families with unrelated offsets. Which split is "right" depends on the claim: interpolation within known families, or
discovery of new ones. Most discovery papers make the second claim and should report the second number.
:::
:::

:::exercise [hard] SINDy under noise
Write `sindy_lorenz(noise, threshold=0.5, smooth=0, seed=0)` that simulates the Lorenz system as in the lesson (10,000 steps of
$\Delta t = 0.002$ from $(-8, 7, 27)$), adds Gaussian noise of standard deviation `noise` to the measurements, optionally
smooths each coordinate with a centred moving average of half-width `smooth`, differentiates by central differences, and
returns the coefficient matrix $\Xi$ (10 by 3). Write `support_correct(Xi)` checking that exactly the 7 true terms are non-zero.

```python starter
import numpy as np

def sindy_lorenz(noise, threshold=0.5, smooth=0, seed=0):
    pass

def support_correct(Xi):
    pass
```

```python tests
import numpy as np
Xi = sindy_lorenz(0.0)
assert support_correct(Xi)
assert abs(Xi[1, 0] + 10) < 0.05 and abs(Xi[1, 1] - 28) < 0.1 and abs(Xi[3, 2] + 8 / 3) < 0.02
assert support_correct(sindy_lorenz(0.05)), "a little noise is averaged out by least squares over 10,000 rows"
assert not support_correct(sindy_lorenz(0.5)), "raw finite differences of noisier data should fail"
assert support_correct(sindy_lorenz(0.5, smooth=5)), "smoothing first should rescue it"
```

:::hint
The true support is: $\dot x$ uses $x, y$; $\dot y$ uses $x, y, xz$; $\dot z$ uses $z, xy$ (library indices 1, 2 / 1, 2, 6 /
3, 5). For smoothing use `np.convolve(col, np.ones(2*s+1)/(2*s+1), mode="valid")` on each column and trim the ends.
:::

:::solution
```python
import numpy as np

def _lorenz(s):
    x, y, z = s
    return np.array([10 * (y - x), x * (28 - z) - y, x * y - 8 / 3 * z])

def _simulate(dt=0.002, n=10000):
    out, s = np.empty((n, 3)), np.array([-8.0, 7.0, 27.0])
    for i in range(n):
        out[i] = s
        k1 = _lorenz(s); k2 = _lorenz(s + dt / 2 * k1); k3 = _lorenz(s + dt / 2 * k2); k4 = _lorenz(s + dt * k3)
        s = s + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return out

def _stlsq(Theta, dX, threshold, iters=10):
    Xi = np.linalg.lstsq(Theta, dX, rcond=None)[0]
    for _ in range(iters):
        small = np.abs(Xi) < threshold
        Xi[small] = 0
        for k in range(dX.shape[1]):
            keep = ~small[:, k]
            if keep.any():
                Xi[keep, k] = np.linalg.lstsq(Theta[:, keep], dX[:, k], rcond=None)[0]
    return Xi

def sindy_lorenz(noise, threshold=0.5, smooth=0, seed=0):
    dt = 0.002
    X = _simulate(dt) + noise * np.random.default_rng(seed).normal(size=(10000, 3))
    if smooth > 0:
        kern = np.ones(2 * smooth + 1) / (2 * smooth + 1)
        X = np.stack([np.convolve(X[:, k], kern, mode="valid") for k in range(3)], axis=1)
    dX = (X[2:] - X[:-2]) / (2 * dt)
    x, y, z = X[1:-1].T
    Theta = np.c_[np.ones_like(x), x, y, z, x * x, x * y, x * z, y * y, y * z, z * z]
    return _stlsq(Theta, dX, threshold)

def support_correct(Xi):
    true = np.zeros((10, 3), bool)
    true[[1, 2], 0] = True; true[[1, 2, 6], 1] = True; true[[3, 5], 2] = True
    return bool(np.array_equal(Xi != 0, true))
```
Central differences turn measurement noise $\sigma$ into derivative noise of about $\sigma\sqrt2/(2\Delta t)$, roughly 180 for
$\sigma = 0.5$. Least squares over 10,000 rows averages much of that away, which is why $\sigma = 0.05$ is harmless. The
subtler problem is that the **library** is noisy too (an errors-in-variables problem): noise in $x$, $xz$ and the other columns
biases the fitted coefficients towards zero (the coefficient 28 comes out near 25) and the support breaks. A moving average over
11 points cuts the noise by about $\sqrt{11}$ in both the library and the derivatives, and biases the signal only slightly
because the trajectory is smooth on that time scale; much wider windows (try `smooth=20`) start distorting the dynamics and
the support breaks again.
Choosing smoothing and threshold together, ideally by cross-validation on held-out trajectory segments, is most of the craft
of equation discovery from real data.
:::
:::

:::exercise [hard] A symmetric surrogate for a potential
Write `fit_potential(Rs, E, gamma=8.0, lam=1e-6)` that fits kernel ridge regression on the invariant descriptor (sorted
inverse distances) and returns a function `predict(Rs_new)`. Then show that it generalises to rotated, translated and
relabelled clusters, while the same method on raw coordinates does not.

```python starter
import numpy as np

def lj_energy(R):
    D = np.linalg.norm(R[:, None] - R[None], axis=-1)[np.triu_indices(len(R), 1)]
    return np.sum(4 * (D ** -12 - D ** -6))

def sample(n, rng, natoms=3):
    out = []
    while len(out) < n:
        R = rng.uniform(-1, 1, (natoms, 3))
        D = np.linalg.norm(R[:, None] - R[None], axis=-1)[np.triu_indices(natoms, 1)]
        if D.min() > 0.95 and D.max() < 2.0:
            out.append(R)
    return np.array(out)

def fit_potential(Rs, E, gamma=8.0, lam=1e-6):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
Rtr, Rte = sample(300, rng), sample(200, rng)
Etr, Ete = np.array([lj_energy(R) for R in Rtr]), np.array([lj_energy(R) for R in Rte])
def move(R):
    Q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    return (R @ Q.T + rng.normal(size=3))[rng.permutation(len(R))]
Rmoved = np.array([move(R) for R in Rte])
predict = fit_potential(Rtr, Etr)
rmse = lambda p: np.sqrt(np.mean((p - Ete) ** 2))
assert rmse(predict(Rte)) < 0.05, f"invariant model error {rmse(predict(Rte)):.3f}"
assert abs(rmse(predict(Rmoved)) - rmse(predict(Rte))) < 1e-8, "exactly the same on moved clusters"
F = Rtr.reshape(len(Rtr), -1)
K = lambda A, B: np.exp(-0.5 * ((A[:, None] - B[None]) ** 2).sum(-1))
raw = K(Rmoved.reshape(len(Rmoved), -1), F) @ np.linalg.solve(K(F, F) + 1e-6 * np.eye(len(F)), Etr)
assert rmse(raw) > 10 * rmse(predict(Rte)), "raw coordinates should do far worse"
```

:::hint
Compute the descriptor for every configuration, store the training descriptors and the solved coefficients
$\alpha = (K + \lambda I)^{-1}E$, and return a closure that computes the kernel between new descriptors and the stored ones.
:::

:::solution
```python
import numpy as np

def lj_energy(R):
    D = np.linalg.norm(R[:, None] - R[None], axis=-1)[np.triu_indices(len(R), 1)]
    return np.sum(4 * (D ** -12 - D ** -6))

def sample(n, rng, natoms=3):
    out = []
    while len(out) < n:
        R = rng.uniform(-1, 1, (natoms, 3))
        D = np.linalg.norm(R[:, None] - R[None], axis=-1)[np.triu_indices(natoms, 1)]
        if D.min() > 0.95 and D.max() < 2.0:
            out.append(R)
    return np.array(out)

def _desc(Rs):
    iu = np.triu_indices(Rs.shape[1], 1)
    D = np.linalg.norm(Rs[:, :, None] - Rs[:, None, :], axis=-1)[:, iu[0], iu[1]]
    return np.sort(1.0 / D, axis=1)

def fit_potential(Rs, E, gamma=8.0, lam=1e-6):
    F = _desc(Rs)
    K = lambda A, B: np.exp(-gamma * ((A[:, None] - B[None]) ** 2).sum(-1))
    alpha = np.linalg.solve(K(F, F) + lam * np.eye(len(F)), E)
    def predict(Rs_new):
        return K(_desc(np.asarray(Rs_new)), F) @ alpha
    return predict
```
Because the descriptor of a moved cluster is bit-for-bit the same (up to floating-point rounding in the distances), the
predictions are identical, so the invariance is exact rather than learned. The raw model would need training data covering
all orientations, positions and orderings: an infinite augmentation. Forces follow by differentiating `predict` with respect
to the coordinates (by automatic differentiation in practice), and because the energy is invariant the forces come out
automatically equivariant and conservative, two properties that a model predicting forces directly would have to learn.
:::
:::

:::summary
- ML enters science as **surrogates**, **equation discovery**, **solution operators**, **search with checkers** and
  **automated loops**; structure prediction and weather are the clearest established successes.
- **Symmetry** is the key inductive bias for physical models: invariant descriptors and equivariant networks make potentials
  exact in their symmetries and far more data-efficient.
- **SINDy** recovers sparse governing equations from data with a candidate library and thresholded least squares; noise in
  derivatives is the main difficulty.
- **PINNs** fit one solution with a residual loss; **neural operators** learn solution maps across instances; strong baselines
  often shrink their claimed advantages.
- Verified discoveries come with **exact checkers**; materials-discovery claims need separate evidence for stability,
  synthesis, novelty and usefulness.
- **Leakage** through grouped data is the commonest error: split by family, cluster, scaffold or time to measure discovery.
:::
