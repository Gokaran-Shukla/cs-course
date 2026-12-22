---
title: "Why science is different"
minutes: 110
objectives:
  - "Name the ways scientific data and goals differ from the benchmarks of mainstream machine learning, and what each implies for model design"
  - "Use units and dimensional analysis (the Buckingham pi theorem) to build models that extrapolate"
  - "Design evaluation splits that measure the generalisation you actually need, and detect leakage between related samples"
  - "Exploit cheap physics with delta-learning, and read learning curves to plan how much data to compute"
---

A group trains a neural network on a hundred thousand formation energies computed with density functional theory (DFT). On a random
test split the mean absolute error is a superb 25 meV per atom, so they use the model to screen ten thousand new compositions from a
chemical family that is not in the database, and send the twenty best to a colleague who computes them properly. Not one of the twenty is
stable; the model's errors on the new family are ten times larger than the test error promised. Nothing was wrong with the network, the
optimiser or the code. What went wrong is that the test measured the wrong thing, the model knew nothing about the physics that does not
change from one family to the next, and nobody asked the model how sure it was. This module is about machine learning when the data come
from nature or from expensive simulations of it, and this first lesson is about the habits that separate a model that *scores well* from a
model that *is right where you need it*.

## Five ways science is not ImageNet

The methods of ai-300 were developed on benchmarks such as image classification, where data are plentiful, cheap to label, and the test
set is drawn from the same distribution as the training set. Scientific problems usually break all three assumptions, and add two more.

| | Mainstream benchmark | Typical scientific problem | What it implies |
|---|---|---|---|
| **Data** | millions of cheap labels | tens to thousands of labels, each an experiment or a CPU-day | strong prior knowledge, sample efficiency, active learning (lesson 6) |
| **Labels** | human annotations | simulations or measurements with noise *and* systematic error | know your label error; never fit below it |
| **Structure** | little is known in advance | units, symmetries, conservation laws, limits are known exactly | build them into the model (lessons 2 to 4, 7) |
| **Goal** | interpolate within the training distribution | discover something *new*: extrapolate to new compounds, conditions, scales | evaluate out of distribution; quantify uncertainty |
| **Use** | a prediction | a decision: which experiment to run, which material to make | predictions must come with honest error bars (lesson 5) |

Two ideas run through the whole module. An **inductive bias** is any assumption a model makes beyond the data: a convolution assumes that a
pattern means the same thing anywhere in an image; a Gaussian process with a smooth kernel assumes smooth functions. In science many
inductive biases are not assumptions at all but *facts*: the energy of a molecule does not change when you rotate it, and a force is the
negative gradient of an energy. Putting facts into the model costs nothing and saves data. The second idea is that **generalisation is
always relative to a distribution**. A model "generalises" to the test set you chose; whether it generalises to the place you will use it
is a separate question that only a well-designed evaluation answers.

There are four main places to put physics into a model, and the rest of the module visits each:

1. **Inputs.** Choose features that are dimensionless, invariant or physically meaningful (this lesson, and descriptors in lesson 4).
2. **Architecture.** Build symmetry into the network so that it cannot be violated (lessons 2 and 3); derive forces from energies
   (lesson 4).
3. **Loss.** Penalise violations of a differential equation or a conservation law (lesson 7).
4. **Hybrids.** Keep a physical model and learn only what it gets wrong (delta-learning, below), or learn a solution operator that
   replaces a solver (lesson 7).

## Units are free information

Every physical quantity carries **dimensions** (mass M, length L, time T, and so on). An equation between physical quantities must be
dimensionally homogeneous, which constrains its form before you see any data. The **Buckingham pi theorem** makes this precise: if a
relation involves $n$ variables built from $k$ independent dimensions, it can be rewritten as a relation between $n - k$ **dimensionless
groups** $\Pi_1, \dots, \Pi_{n-k}$, each a product of powers of the variables.

Finding the groups is linear algebra. Write each variable's dimensions as a column of exponents; this is the **dimension matrix** $D$. A
product $\prod_i q_i^{a_i}$ is dimensionless exactly when $D\mathbf a = \mathbf 0$, so the groups are a basis of the **null space** of $D$. Take
the drag force $F$ on a sphere of diameter $D_s$ moving at speed $v$ through a fluid of density $\rho$ and viscosity $\mu$:

| | $F$ | $\rho$ | $v$ | $D_s$ | $\mu$ |
|---|---|---|---|---|---|
| M | 1 | 1 | 0 | 0 | 1 |
| L | 1 | $-3$ | 1 | 1 | $-1$ |
| T | $-2$ | 0 | $-1$ | 0 | $-1$ |

```python run
import sympy as sp

names = ["F", "rho", "v", "D", "mu"]
Dmat = sp.Matrix([[1, 1, 0, 0, 1],      # mass
                  [1, -3, 1, 1, -1],    # length
                  [-2, 0, -1, 0, -1]])  # time
print("rank of the dimension matrix:", Dmat.rank(), "-> number of groups:", len(names) - Dmat.rank())
basis = Dmat.nullspace()
print("a null-space basis found by sympy:")
for vec in basis:
    print("  ", dict(zip(names, list(vec))))

# Any product of powers of groups is again a group, so we may pick a convenient basis.
drag_coeff = sp.Matrix([1, -1, -2, -2, 0])     # F / (rho v^2 D^2)
reynolds = sp.Matrix([0, 1, 1, 1, -1])         # rho v D / mu
for name, vec in [("drag coefficient", drag_coeff), ("Reynolds number", reynolds)]:
    print(f"{name:17s} exponents {list(vec)}  dimensions {list(Dmat * vec)}")
print("independent:", sp.Matrix.hstack(drag_coeff, reynolds).rank() == 2)
print("span the same space as sympy's basis:",
      sp.Matrix.hstack(*basis, drag_coeff, reynolds).rank() == 2)
```

Five variables and three dimensions leave two groups, so *every* law of sphere drag has the form $F/(\rho v^2 D_s^2) = \phi(\mathrm{Re})$ with
$\mathrm{Re} = \rho v D_s/\mu$, the **Reynolds number**. A model that learns $\phi$ of one variable from data is far easier to fit than a model of
five variables, and it automatically transfers from water to air, from millimetres to metres, as long as $\mathrm{Re}$ stays in the range it saw.

:::example The pendulum that went to the Moon
**Problem.** You time a pendulum in the lab: 40 measurements with string lengths $L$ from 0.2 to 1 m and release angles $\theta_0$ from
0.1 to 1.2 rad, all at $g = 9.81\ \mathrm{m\,s^{-2}}$, with 0.2% timing noise. Predict the period of a 3 m pendulum on Earth, a 0.6 m
pendulum on the Moon ($g = 1.62$) and a 2 m pendulum on Mars ($g = 3.71$) released from 1.5 rad.

**Plan.** Compare a generic model (a cubic polynomial in $L$ and $\theta_0$; $g$ never varied, so no data-driven model can learn its effect)
with a model built on dimensional analysis. The variables $T, L, g, \theta_0$ involve two dimensions (L and T), and $\theta_0$ is already
dimensionless, so the law must be $T\sqrt{g/L} = f(\theta_0)$. Symmetry under $\theta_0 \to -\theta_0$ makes $f$ even, so we fit
$f(\theta_0) = c_0 + c_2\theta_0^2 + c_4\theta_0^4$. The exact answer, used to make and check the data, is
$T = 4\sqrt{L/g}\,K(\sin^2(\theta_0/2))$, with $K$ the complete elliptic integral of the first kind.

**Solution.**

1. Generate the lab data and fit both models by least squares.
2. Evaluate both inside the training range and at the three new places.

```python run
import numpy as np
from scipy.special import ellipk

def period(L, g, th):                       # exact period of a pendulum (ellipk takes m = k^2)
    return 4 * np.sqrt(L / g) * ellipk(np.sin(th / 2) ** 2)

rng = np.random.default_rng(0)
n = 40
L, g, th = rng.uniform(0.2, 1.0, n), np.full(n, 9.81), rng.uniform(0.1, 1.2, n)
T = period(L, g, th) * (1 + 0.002 * rng.normal(size=n))

def poly(L, th):                            # generic cubic in (L, theta)
    return np.column_stack([np.ones_like(L), L, th, L**2, L*th, th**2, L**3, th**3, L*L*th, L*th*th])
c_gen, *_ = np.linalg.lstsq(poly(L, th), T, rcond=None)

y = T * np.sqrt(g / L)                      # dimensionless period
A = np.column_stack([np.ones_like(th), th**2, th**4])
c_phys, *_ = np.linalg.lstsq(A, y, rcond=None)
print("fitted f(theta) coefficients:", c_phys.round(4))
print("small-angle theory:          ", np.round([2*np.pi, 2*np.pi/16, 2*np.pi*11/3072], 4))

cases = {"Earth, L=0.6, inside": (0.6, 9.81, 0.8), "Earth, L=3 m": (3.0, 9.81, 0.8),
         "Moon, L=0.6 m": (0.6, 1.62, 0.8), "Mars, L=2 m, 1.5 rad": (2.0, 3.71, 1.5)}
for name, (Lt, gt, tt) in cases.items():
    gen = (poly(np.array([Lt]), np.array([tt])) @ c_gen)[0]
    phys = np.sqrt(Lt / gt) * np.array([1, tt**2, tt**4]) @ c_phys
    print(f"{name:22s} true {period(Lt, gt, tt):6.3f} s   generic {gen:6.3f} s   dimensional {phys:6.3f} s")
```

**Check.** Inside the training range both models are excellent. Outside it the generic model fails badly: it predicts the same period on
the Moon as on Earth (it never saw $g$ change) and a 3 m pendulum that swings almost three times too slowly (a cubic extrapolated). The
dimensional model is within a millisecond everywhere, even at 1.5 rad, beyond the angles it was trained on, because the part it had to
*learn* is a gentle function of one variable and everything else came from the units. Its leading coefficient is within 0.05% of $2\pi$,
and the next is close to the small-angle series $2\pi(1 + \theta_0^2/16 + 11\theta_0^4/3072 + \dots)$; the quartic coefficient differs
because the fit absorbs the higher terms.
:::

The lesson generalises. **Non-dimensionalise first**: rescale inputs and outputs by the natural scales of the problem (a bond length, a
thermal energy $k_BT$, a diffusion time $L^2/D$). The learning problem shrinks, the numbers become order one (which also helps
optimisation), and the model inherits the scaling laws for free.

## Honest evaluation: leakage between related samples

The model in the opening story was evaluated with a random split. Scientific datasets are full of near-duplicates: the same crystal
structure with one element swapped, the same molecule in two conformations, the same simulation at neighbouring temperatures. A random
split puts siblings on both sides, and the model can score well by remembering the sibling. This is **leakage**: information about the
test set reaching the model through the training set, so the test error underestimates the error you will see in use.

The cure is to split by **groups**: decide what a "new" sample means for your application, label every sample with its group, and keep
each group entirely on one side. **Group k-fold cross-validation** partitions the *groups* into $k$ folds. Common choices:

| Split | Groups | Measures |
|---|---|---|
| random | none | interpolation among close relatives (often optimistic) |
| group / leave-cluster-out | chemical family, structure prototype, clusters found by k-means on features | transfer to new families |
| scaffold split (molecules) | the molecule's ring scaffold | transfer to new chemotypes |
| time split | date of discovery or publication | prospective use, the honest test of a discovery model |
| property extrapolation | train on low values, test on the top few percent | whether the model can find the *best* candidates |

:::example Measuring leakage in a materials dataset
**Problem.** A dataset has 480 compounds in 40 chemical families of 12. Each compound has 6 descriptors; compounds in a family have
similar descriptors, and the property depends mostly on the family plus a small within-family trend. Estimate how well a
3-nearest-neighbour model predicts the property of a compound from a family it has never seen.

**Plan.** Compare 5-fold cross-validation with random folds against 5-fold group cross-validation in which whole families are held out.
Also compute the error of predicting the mean, the baseline any model must beat.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(1)
n_fam, per = 40, 12
centres = rng.normal(size=(n_fam, 6))                 # family-level descriptors
w = rng.normal(size=6)
X, y, groups = [], [], []
for f in range(n_fam):
    offset = np.sin(centres[f] @ w / 2) + 0.3 * np.cos(2 * centres[f, 0])
    for _ in range(per):
        x = centres[f] + 0.15 * rng.normal(size=6)    # a sibling: small variation on the family
        X.append(x)
        y.append(offset + 0.2 * (x - centres[f]).sum() + 0.03 * rng.normal())
        groups.append(f)
X, y, groups = np.array(X), np.array(y), np.array(groups)

def knn_predict(Xtr, ytr, Xte, k=3):
    d2 = ((Xte[:, None, :] - Xtr[None, :, :]) ** 2).sum(-1)
    return ytr[np.argsort(d2, axis=1)[:, :k]].mean(1)

def cv_mae(folds):
    errs = []
    for te in folds:
        tr = np.setdiff1d(np.arange(len(y)), te)
        errs.append(np.abs(knn_predict(X[tr], y[tr], X[te]) - y[te]).mean())
    return np.mean(errs)

random_folds = np.array_split(rng.permutation(len(y)), 5)
family_folds = [np.where(np.isin(groups, fs))[0] for fs in np.array_split(rng.permutation(n_fam), 5)]
print(f"random 5-fold MAE : {cv_mae(random_folds):.3f}")
print(f"family 5-fold MAE : {cv_mae(family_folds):.3f}")
print(f"predict-the-mean  : {np.abs(y - y.mean()).mean():.3f}")
```

1. With random folds each test compound has eleven siblings, most of them in training; its nearest neighbours are siblings and the error is
   tiny.
2. With family folds the nearest neighbours belong to *other* families, and the error is about seven times larger, two thirds of the
   way to the predict-the-mean baseline.

**Check.** Same model, same data, a sevenfold difference in the reported error. The family split is the one that answers the question
asked. The random split is not "wrong"; it answers a different question (how well can I fill in a family I have already sampled?), and
you should report the one that matches the use.
:::

Two further habits complete honest evaluation. **Keep a final test set locked away** until the end: if you choose hyperparameters,
features or architectures by looking at test error, the test set has become a validation set and its error is optimistic. And **report
against baselines**: the mean, a linear model on sensible features, and the best physics model available. In materials ML a
composition-only model and a "same as the nearest known compound" rule are hard to beat by as much as papers often claim.

## Labels are simulations: noise, systematic error and delta-learning

Most scientific labels come from a computation or a measurement with a known accuracy. A DFT formation energy has a **systematic error**
relative to experiment that depends on the exchange-correlation functional and is often a few tens of meV per atom or more, and it is
correlated across chemically similar compounds; a measured melting point has instrument noise. Two consequences:

* A model cannot be more accurate than its labels in any meaningful sense. A test error below the label error means you are fitting the
  quirks of one method, and probably that your split leaks.
* Labels at *different* levels of theory are related. A cheap method (a classical force field, a semi-local DFT functional, a coarse
  simulation) is usually wrong in a smooth, learnable way compared with an expensive one (a hybrid functional, coupled cluster, a fine
  simulation).

**Delta-learning** (often written $\Delta$-learning) uses the second fact: instead of learning the expensive property $y_{\text{hi}}(x)$
directly, learn the *correction* $\Delta(x) = y_{\text{hi}}(x) - y_{\text{lo}}(x)$ and predict $y_{\text{lo}}(x) + \hat\Delta(x)$. The cheap method
carries the hard, rough part of the function; the model learns only the smooth difference. Chemists use it to reach coupled-cluster
accuracy from DFT, and materials scientists to correct band gaps from semi-local functionals, which famously underestimate them.

To compare the two strategies, plot a **learning curve**: test error against the number of training labels $N$. For most smooth problems
the curve is close to a power law, $\varepsilon(N) \approx aN^{-b}$, a straight line on log-log axes. The exponent $b$ tells you how fast
data pay off; the offset $a$ tells you how hard the target is. Delta-learning lowers $a$, often by an order of magnitude.

:::example How many expensive calculations does delta-learning save?
**Problem.** A property $y_{\text{hi}}$ of three descriptors costs a day per evaluation; a cheap method $y_{\text{lo}}$ captures most of its
structure but is off by a smooth correction. Using kernel ridge regression (ai-201, and the GP mean of ai-400 lesson 5), compare direct
learning with delta-learning for $N = 10$ to $320$ expensive labels, and fit power laws to both learning curves.

**Plan.** Average the test MAE over 5 random training sets for each $N$, then fit $\log\varepsilon = \log a - b\log N$ by least squares.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(2)
def cheap(X):        # a fast, rough method that gets the hard structure right
    return 3 * np.sin(2 * np.pi * X[:, 0]) * np.cos(np.pi * X[:, 1]) + 2 * X[:, 2]**2 + 4 * X[:, 0] * X[:, 1]
def expensive(X):    # the target: the cheap answer plus a smooth correction
    return 1.08 * cheap(X) - 0.25 + 0.3 * X[:, 1] + 0.1 * np.sin(3 * X[:, 2])

def gauss_K(A, B, ell=0.25):
    return np.exp(-((A[:, None] - B[None]) ** 2).sum(-1) / (2 * ell**2))
def krr(X, y, Xs, lam=1e-6):
    m = y.mean()
    alpha = np.linalg.solve(gauss_K(X, X) + lam * np.eye(len(X)), y - m)
    return gauss_K(Xs, X) @ alpha + m

Xte = rng.uniform(size=(2000, 3)); yte = expensive(Xte)
Ns, direct, delta = [10, 20, 40, 80, 160, 320], [], []
for N in Ns:
    e1, e2 = [], []
    for rep in range(5):
        X = rng.uniform(size=(N, 3)); y = expensive(X)
        e1.append(np.abs(krr(X, y, Xte) - yte).mean())
        e2.append(np.abs(cheap(Xte) + krr(X, y - cheap(X), Xte) - yte).mean())
    direct.append(np.mean(e1)); delta.append(np.mean(e2))
    print(f"N = {N:4d}   direct MAE {direct[-1]:.4f}   delta MAE {delta[-1]:.4f}")

for name, err in [("direct", direct), ("delta", delta)]:
    slope, intercept = np.polyfit(np.log(Ns), np.log(err), 1)
    print(f"{name:6s}: error ~ {np.exp(intercept):.2f} * N^({slope:.2f})")
```

1. With 10 labels the delta model is already better than the direct model with 80.
2. Both curves are roughly straight on log-log axes; delta-learning shifts the curve down by about an order of magnitude.

**Check.** Reading off the curves, reaching an MAE of 0.05 takes about 150 expensive labels directly and about 30 with delta-learning:
a fivefold saving in the expensive resource, paid for with cheap calculations at every point you predict. (The power-law fit is only
a summary; real curves bend, especially once the error reaches the label noise.)
:::

## A checklist before you train anything

Combine the ideas of this lesson into a routine you run on every new scientific ML problem:

1. **What decision will the model support, and where will it be used?** Write down the distribution of future inputs. Design the test
   split to mimic it (group, scaffold, time or extrapolation split), and lock the test set away.
2. **What is the label error?** Find out the noise and the systematic error of the method that produced the labels. Your target accuracy
   should be a fraction of the spread of the data and no better than the label error.
3. **What is known exactly?** Units, symmetries (lesson 2), conservation laws, limits (an energy that must vanish at infinite
   separation; a rate that must be positive), smoothness. Put each into the inputs, the architecture or the loss.
4. **What cheap physics exists?** A force field, a lower level of theory, an analytic approximation. Use it as a feature, a baseline,
   or the base of a delta model.
5. **What are the baselines?** Predict-the-mean, linear on good features, nearest neighbour in descriptor space, the cheap physics model.
6. **Does the model need uncertainty?** If its predictions decide what to compute or make next, yes (lessons 5 and 6).
7. **How much data will it take?** Fit a learning curve on what you have before spending a month computing more.

:::warning Common mistakes
1. **Random splits on clustered data.** Near-duplicates on both sides of the split make every model look good. Group by family,
   prototype, scaffold or simulation run, or cluster the descriptors and hold out whole clusters.
2. **Tuning on the test set.** Each look at the test error leaks a little. Use nested or separate validation, and evaluate the final test
   once.
3. **Fitting dimensional quantities with generic models.** A model of $T(L, g)$ trained at one $g$ cannot know how $g$ enters. Fit the
   dimensionless form, and normalise inputs by natural scales.
4. **Reporting accuracy below the label error.** If DFT differs from experiment by 0.1 eV, a "0.01 eV" model is matching DFT, not nature;
   say which.
5. **Ignoring the cheap model.** Learning the full property when a cheap method gets most of it right wastes the most expensive thing
   you have, labelled data.
6. **Extrapolating without noticing.** Check how far each query is from the training data (nearest-neighbour distance in descriptor
   space, or a model's uncertainty) and flag the far ones.
:::

:::quiz Quick check
- q: "A relation involves 7 physical variables whose dimensions are built from mass, length, time and temperature, and the dimension matrix has rank 4. How many independent dimensionless groups describe it?"
  options: ["7", "4", "3", "11"]
  answer: C
  solution: |
    1. By the Buckingham pi theorem the number of groups is the number of variables minus the rank of the dimension matrix.
    2. That is $7 - 4 = 3$: **C**.
    3. A ignores the constraint of dimensional homogeneity; B is the rank, not the null-space dimension; D adds instead of subtracting.
- q: "A model scores an MAE of 0.02 eV with random 5-fold cross-validation and 0.20 eV when whole chemical families are held out. What is the most likely explanation?"
  options: ["The model is underfitting", "Leakage: test compounds have close relatives in the training folds under the random split", "The family split has a bug, because errors cannot differ that much", "The labels are noisier in some families"]
  answer: B
  solution: |
    1. The same model and data give a tenfold difference that depends only on how samples are assigned to folds.
    2. A random split leaves siblings of each test compound in training, so the model can interpolate from them; holding out families removes that help. That is leakage: **B**.
    3. A would raise both errors; C is wrong because such gaps are common on clustered data; D cannot explain a difference that depends on the split alone.
- q: "Which statements about delta-learning are correct? Select all that apply."
  type: multi
  options: ["It learns the difference between an expensive and a cheap method", "It needs the cheap method to be evaluated at every point where you predict", "It helps most when the difference is smoother than the expensive property itself", "It removes the need for any expensive labels"]
  answer: [A, B, C]
  solution: |
    1. A is the definition: the model learns $y_{hi} - y_{lo}$.
    2. B is true: a prediction is $y_{lo}(x) + \hat\Delta(x)$, so the cheap method must be run at $x$.
    3. C is true: the saving comes from the correction being easier to learn than the full function.
    4. D is false: the correction is learned from expensive labels, just fewer of them.
- q: "A learning curve follows error = 2 N^(-0.5). Roughly how many labels are needed to reach an error of 0.05?"
  options: ["40", "400", "1,600", "16,000"]
  answer: C
  solution: |
    1. Solve $2N^{-1/2} = 0.05$: $N^{1/2} = 40$, so $N = 1600$: **C**.
    2. A confuses $N$ with $\sqrt N$; B and D are off by a factor of four and ten.
    3. Note the lesson: halving the error with exponent 0.5 costs four times the data.
:::

## Exercises

:::exercise [easy] Is it dimensionless?
Write `dimensions(exponents, D)` that returns the dimension vector of the product $\prod_i q_i^{a_i}$, where `D` is the dimension matrix
(rows = base dimensions, columns = variables) and `exponents` the vector $\mathbf a$. Then write `is_dimensionless(exponents, D)`.

```python starter
import numpy as np

def dimensions(exponents, D):
    pass

def is_dimensionless(exponents, D):
    pass
```

```python tests
import numpy as np
#             F   rho  v   D   mu
D = np.array([[1, 1, 0, 0, 1],
              [1, -3, 1, 1, -1],
              [-2, 0, -1, 0, -1]])
assert np.allclose(dimensions([1, 0, 0, 0, 0], D), [1, 1, -2]), "force is M L T^-2"
assert is_dimensionless([0, 1, 1, 1, -1], D), "the Reynolds number is dimensionless"
assert is_dimensionless([1, -1, -2, -2, 0], D), "the drag coefficient is dimensionless"
assert not is_dimensionless([1, -1, -2, -1, 0], D)
assert np.allclose(dimensions([0, 0, 1, 0, 0], D), [0, 1, -1]), "speed is L T^-1"
```

:::solution
```python
import numpy as np

def dimensions(exponents, D):
    return np.asarray(D, dtype=float) @ np.asarray(exponents, dtype=float)

def is_dimensionless(exponents, D):
    return bool(np.allclose(dimensions(exponents, D), 0.0))
```
The dimensions of a product of powers are the exponent-weighted sum of the variables' dimension vectors, which is a matrix-vector product.
A group is dimensionless exactly when that sum is zero, so dimensionless groups form the null space of $D$.
:::
:::

:::exercise [easy] Group k-fold splits
Write `group_kfold(groups, k, seed=0)` that returns a list of `k` pairs `(train_idx, test_idx)` of index arrays such that every sample is
tested exactly once and no group appears in both the training and the test part of any fold. Shuffle the *groups* (not the samples) with
the seed before dividing them into `k` nearly equal parts.

```python starter
import numpy as np

def group_kfold(groups, k, seed=0):
    pass
```

```python tests
import numpy as np
groups = np.repeat(np.arange(17), np.arange(1, 18))       # 17 groups of different sizes
folds = group_kfold(groups, 4, seed=3)
assert len(folds) == 4
seen = np.concatenate([te for _, te in folds])
assert sorted(seen.tolist()) == list(range(len(groups))), "every sample must be tested exactly once"
for tr, te in folds:
    assert len(set(groups[tr]) & set(groups[te])) == 0, "a group leaked across the split"
    assert len(tr) + len(te) == len(groups)
sizes = [len(set(groups[te])) for _, te in folds]
assert max(sizes) - min(sizes) <= 1, "groups should be shared out evenly between folds"
```

:::solution
```python
import numpy as np

def group_kfold(groups, k, seed=0):
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    rng = np.random.default_rng(seed)
    parts = np.array_split(rng.permutation(uniq), k)
    all_idx = np.arange(len(groups))
    folds = []
    for part in parts:
        test_mask = np.isin(groups, part)
        folds.append((all_idx[~test_mask], all_idx[test_mask]))
    return folds
```
Shuffling and splitting the unique group labels, then mapping back to samples with `np.isin`, guarantees that a group is wholly on one
side. Folds hold nearly equal numbers of *groups*, so they can hold different numbers of samples; that is normal.
:::
:::

:::exercise [medium] Fit and use a learning curve
Write `fit_power_law(N, err)` returning `(a, b)` for the least-squares fit of $\log\varepsilon = \log a - b\log N$, and
`labels_needed(a, b, target)` returning the smallest whole number $N$ with $aN^{-b} \le$ `target`.

```python starter
import numpy as np

def fit_power_law(N, err):
    pass

def labels_needed(a, b, target):
    pass
```

```python tests
import numpy as np
N = np.array([25, 50, 100, 200, 400])
a, b = fit_power_law(N, 3.0 * N ** -0.7)
assert abs(a - 3.0) < 1e-8 and abs(b - 0.7) < 1e-10
n = labels_needed(3.0, 0.7, 0.01)
assert 3.0 * n ** -0.7 <= 0.01 < 3.0 * (n - 1) ** -0.7
rng = np.random.default_rng(0)
noisy = 2.0 * N ** -0.5 * np.exp(0.02 * rng.normal(size=5))
a2, b2 = fit_power_law(N, noisy)
assert abs(b2 - 0.5) < 0.05
assert labels_needed(2.0, 0.5, 0.05) == 1600
```

:::hint
`np.polyfit(np.log(N), np.log(err), 1)` returns the slope and intercept. For the inverse, solve $aN^{-b} = $ target for $N$, take the
ceiling, and guard against rounding by checking neighbours.
:::

:::solution
```python
import numpy as np

def fit_power_law(N, err):
    slope, intercept = np.polyfit(np.log(N), np.log(err), 1)
    return float(np.exp(intercept)), float(-slope)

def labels_needed(a, b, target):
    n = int(np.ceil((a / target) ** (1.0 / b)))
    while n > 1 and a * (n - 1) ** (-b) <= target:   # rounding guard
        n -= 1
    while a * n ** (-b) > target:
        n += 1
    return n
```
On log-log axes a power law is a straight line with slope $-b$, so a linear fit recovers it. Inverting gives $N = (a/\varepsilon)^{1/b}$;
the small loops correct the floating-point ceiling. With $b = 0.5$, halving the error costs four times the data: a sobering number to
know before launching a big computing campaign.
:::
:::

:::exercise [medium] A pendulum model that travels
Using the dimensional form $T\sqrt{g/L} = f(\theta_0)$, write `fit_pendulum(L, g, theta, T)` that fits $f(\theta) = c_0 + c_2\theta^2 + c_4\theta^4
+ c_6\theta^6$ by least squares and returns the coefficients, and `predict_period(coeffs, L, g, theta)`. Your model, trained only on
Earth data with $\theta_0 \le 1.2$, must predict Martian and lunar periods to within 0.1%.

```python starter
import numpy as np

def fit_pendulum(L, g, theta, T):
    pass

def predict_period(coeffs, L, g, theta):
    pass
```

```python tests
import numpy as np
from scipy.special import ellipk
def exact(L, g, th):
    return 4 * np.sqrt(L / g) * ellipk(np.sin(th / 2) ** 2)
rng = np.random.default_rng(5)
L = rng.uniform(0.2, 1.0, 60); th = rng.uniform(0.05, 1.2, 60); g = np.full(60, 9.81)
c = fit_pendulum(L, g, th, exact(L, g, th))
assert abs(c[0] - 2 * np.pi) < 1e-3, "the leading coefficient should be 2 pi"
for Lt, gt, tt in [(2.0, 3.71, 1.0), (0.6, 1.62, 0.5), (10.0, 9.81, 1.1)]:
    rel = abs(predict_period(c, Lt, gt, tt) / exact(Lt, gt, tt) - 1)
    assert rel < 1e-3, f"relative error {rel:.2e} too large at L={Lt}, g={gt}"
```

:::solution
```python
import numpy as np

def fit_pendulum(L, g, theta, T):
    y = np.asarray(T) * np.sqrt(np.asarray(g) / np.asarray(L))
    th2 = np.asarray(theta) ** 2
    A = np.column_stack([np.ones_like(th2), th2, th2**2, th2**3])
    coeffs, *_ = np.linalg.lstsq(A, y, rcond=None)
    return coeffs

def predict_period(coeffs, L, g, theta):
    th2 = np.asarray(theta, dtype=float) ** 2
    f = coeffs[0] + coeffs[1] * th2 + coeffs[2] * th2**2 + coeffs[3] * th2**3
    return np.sqrt(np.asarray(L) / np.asarray(g)) * f
```
All of the dependence on $L$ and $g$ is fixed by the units, so the model only has to learn a smooth even function of the angle. That is why
it transfers to other planets and to a 10 m pendulum, inputs it never saw: those changes act only through $\sqrt{L/g}$, which the model
gets exactly.
:::
:::

:::exercise [hard] Delta-learning versus direct learning
Write `krr_fit_predict(X, y, Xs, ell, lam)` (Gaussian kernel ridge regression that subtracts the mean of `y` and adds it back) and
`delta_predict(X, y_hi, y_lo_train, Xs, y_lo_test, ell, lam)` that learns $y_{\text{hi}} - y_{\text{lo}}$ and returns predictions of $y_{\text{hi}}$ at
`Xs`. The tests build a cheap and an expensive model of a Morse binding curve and check that delta-learning with 8 labels beats direct
learning with 8 labels by at least a factor of 10.

```python starter
import numpy as np

def krr_fit_predict(X, y, Xs, ell=0.3, lam=1e-8):
    pass

def delta_predict(X, y_hi, y_lo_train, Xs, y_lo_test, ell=0.3, lam=1e-8):
    pass
```

```python tests
import numpy as np
def morse(r, De, a, re):
    return De * (1 - np.exp(-a * (r - re)))**2 - De
hi = lambda r: morse(r, 4.75, 1.94, 0.741)            # "expensive": accurate H2-like curve (eV, Angstrom)
lo = lambda r: morse(r, 5.40, 1.80, 0.760)            # "cheap": overbinds, slightly wrong shape
r_tr = np.linspace(0.5, 2.5, 8)[:, None]
r_te = np.linspace(0.55, 2.45, 200)[:, None]
direct = krr_fit_predict(r_tr, hi(r_tr[:, 0]), r_te, ell=0.3)
delta = delta_predict(r_tr, hi(r_tr[:, 0]), lo(r_tr[:, 0]), r_te, lo(r_te[:, 0]), ell=0.3)
e_direct = np.abs(direct - hi(r_te[:, 0])).max()
e_delta = np.abs(delta - hi(r_te[:, 0])).max()
assert direct.shape == (200,) and delta.shape == (200,)
assert e_delta * 10 < e_direct, f"delta {e_delta:.4f} should be 10x better than direct {e_direct:.4f}"
assert e_delta < 0.02
```

:::hint
Kernel ridge regression predicts $\bar y + K_{*X}(K_{XX} + \lambda I)^{-1}(\mathbf y - \bar y)$. For the delta model call it on
`y_hi - y_lo_train` and add `y_lo_test` to the result.
:::

:::solution
```python
import numpy as np

def _gauss(A, B, ell):
    return np.exp(-((A[:, None, :] - B[None, :, :]) ** 2).sum(-1) / (2 * ell**2))

def krr_fit_predict(X, y, Xs, ell=0.3, lam=1e-8):
    X, Xs, y = np.atleast_2d(X), np.atleast_2d(Xs), np.asarray(y, float)
    m = y.mean()
    alpha = np.linalg.solve(_gauss(X, X, ell) + lam * np.eye(len(X)), y - m)
    return _gauss(Xs, X, ell) @ alpha + m

def delta_predict(X, y_hi, y_lo_train, Xs, y_lo_test, ell=0.3, lam=1e-8):
    corr = krr_fit_predict(X, np.asarray(y_hi) - np.asarray(y_lo_train), Xs, ell, lam)
    return np.asarray(y_lo_test) + corr
```
The binding curve has a steep repulsive wall that eight points cannot resolve, so direct learning misses it. The difference between two
Morse curves is small and smooth, so eight points pin it down, and the cheap curve supplies the wall. This is exactly why chemists learn
corrections to DFT rather than total energies.
:::
:::

:::exercise [hard] Leave-cluster-out without group labels
Often no family labels exist. Write `kmeans(X, k, seed=0, iters=100)` (Lloyd's algorithm with centres initialised at `k` distinct random
samples; return the label of each sample) and `cluster_cv_mae(X, y, k_clusters, predict)` that clusters the descriptors into
`k_clusters` groups and returns the mean absolute error of leave-one-cluster-out cross-validation, where `predict(Xtr, ytr, Xte)` is any
model. The tests check that cluster cross-validation exposes the leakage that random cross-validation hides.

```python starter
import numpy as np

def kmeans(X, k, seed=0, iters=100):
    pass

def cluster_cv_mae(X, y, k_clusters, predict):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
centres = rng.normal(scale=3.0, size=(12, 4))
X = np.repeat(centres, 15, axis=0) + 0.2 * rng.normal(size=(180, 4))
fam = np.repeat(np.arange(12), 15)
y = np.sin(centres[:, 0])[fam] + 0.5 * np.cos(centres[:, 1])[fam] + 0.01 * rng.normal(size=180)
labels = kmeans(X, 12, seed=0)
assert labels.shape == (180,) and len(np.unique(labels)) <= 12
same = np.mean([len(np.unique(labels[fam == f])) == 1 for f in range(12)])
assert same >= 0.75, "well-separated families should mostly fall in one cluster each"
def nn1(Xtr, ytr, Xte):
    d = ((Xte[:, None] - Xtr[None]) ** 2).sum(-1)
    return ytr[d.argmin(1)]
cl = cluster_cv_mae(X, y, 12, nn1)
perm = rng.permutation(180); errs = []
for te in np.array_split(perm, 12):
    tr = np.setdiff1d(np.arange(180), te)
    errs.append(np.abs(nn1(X[tr], y[tr], X[te]) - y[te]).mean())
assert cl > 10 * np.mean(errs), "cluster CV should reveal a much larger error than random CV"
```

:::hint
Lloyd's algorithm alternates two steps: assign each point to its nearest centre, then move each centre to the mean of its points (keep
the old centre if a cluster is empty). For the cross-validation, loop over the unique labels, holding out one cluster at a time, and
average the absolute errors over *all* samples.
:::

:::solution
```python
import numpy as np

def kmeans(X, k, seed=0, iters=100):
    X = np.asarray(X, float)
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), size=k, replace=False)].copy()
    labels = np.zeros(len(X), dtype=int)
    for _ in range(iters):
        d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(-1)
        new = d.argmin(1)
        for j in range(k):
            if np.any(new == j):
                C[j] = X[new == j].mean(0)
        if np.array_equal(new, labels):
            break
        labels = new
    return labels

def cluster_cv_mae(X, y, k_clusters, predict):
    X, y = np.asarray(X, float), np.asarray(y, float)
    labels = kmeans(X, k_clusters)
    abs_err = np.empty(len(y))
    for c in np.unique(labels):
        te = labels == c
        abs_err[te] = np.abs(predict(X[~te], y[~te], X[te]) - y[te])
    return float(abs_err.mean())
```
Clustering in descriptor space recovers families when they exist, and holding out whole clusters forces the model to predict for
samples unlike anything in training. With random folds the nearest neighbour of every test sample is a sibling, so the error is just the
label noise; with cluster folds it is the true transfer error. Real datasets are rarely this clean, so try several values of
`k_clusters` and report how the error changes.
:::
:::

:::summary
- Scientific ML has **few, expensive labels** with **systematic errors**, a great deal of **exactly known structure**, and the goal of
  **extrapolating** to something new; every design choice in this module follows from those facts.
- **Inductive biases** that are physical facts (units, symmetries, conservation, gradients) cost nothing and save data; put them in the
  inputs, the architecture, the loss, or a hybrid model.
- The **Buckingham pi theorem** reduces a law of $n$ variables in $k$ dimensions to $n - k$ dimensionless groups, found as the null space
  of the dimension matrix; models in dimensionless form transfer across scales.
- **Leakage** through near-duplicates makes random splits optimistic; use **group, cluster, scaffold, time or extrapolation splits** that
  mimic how the model will be used, and keep the test set locked.
- **Delta-learning** learns the correction from a cheap method to an expensive one and can cut the expensive data needed by an order of
  magnitude.
- **Learning curves** $\varepsilon \approx aN^{-b}$ tell you how much more data would buy before you compute it.
:::
