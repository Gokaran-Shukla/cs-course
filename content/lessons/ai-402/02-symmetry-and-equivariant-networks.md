---
title: "Symmetry and equivariant networks"
minutes: 120
objectives:
  - "Define groups, representations, invariance and equivariance, and test a model for them numerically"
  - "Compare four ways to obtain symmetry: data augmentation, canonicalisation, invariant features and equivariant architectures"
  - "Build permutation-equivariant layers and rotation-equivariant vector outputs, and explain why convolution is the translation-equivariant linear map"
  - "Decompose tensors into rotation irreducible parts (scalars, vectors, rank-2 tensors) and explain the role of parity and chirality"
---

Rotate a water molecule by 37 degrees and its energy does not change; its dipole moment rotates by exactly 37 degrees with it; and the
forces on its atoms rotate too. Swap the labels of its two hydrogen atoms and nothing physical changes at all. A model that takes the nine
Cartesian coordinates as input knows none of this. It has to *learn* from data that an infinite family of inputs (every rotation,
translation and relabelling of one molecule) must give related outputs, and it will learn it only approximately, near the orientations it
happened to see. Yet these facts are exact and known in advance. This lesson is about building them into models: how to state a
symmetry precisely, how to check whether a model respects it, and how to design networks that respect it by construction. These
**equivariant networks** are behind the most accurate machine-learned interatomic potentials of lesson 4.

## Groups, representations and equivariance

A **symmetry** is a transformation that leaves something unchanged. Symmetries compose (two rotations make a rotation), can be undone,
and include "do nothing", which is exactly the definition of a **group**: a set $G$ with an associative product, an identity and inverses.
The groups that matter most for atoms are:

| Group | Elements | Acts on atomic positions by |
|---|---|---|
| translations $T(3)$ | shifts $\mathbf t \in \mathbb R^3$ | $\mathbf r_i \mapsto \mathbf r_i + \mathbf t$ |
| rotations $SO(3)$ | $3\times3$ matrices with $R^\top R = I$, $\det R = 1$ | $\mathbf r_i \mapsto R\mathbf r_i$ |
| rotations and reflections $O(3)$ | $R^\top R = I$, $\det R = \pm1$ | $\mathbf r_i \mapsto R\mathbf r_i$ |
| Euclidean group $E(3)$ | all of the above combined | $\mathbf r_i \mapsto R\mathbf r_i + \mathbf t$ |
| permutations $S_n$ | relabellings of identical atoms | $\mathbf r_i \mapsto \mathbf r_{\pi(i)}$ |
| a crystal's space group | the finite set of rotations, mirrors and translations that map the crystal to itself | as above |

A group acts on different objects in different ways. A **representation** of $G$ on a vector space $V$ is a map $\rho$ that assigns to each
$g$ an invertible matrix $\rho(g)$, with $\rho(gh) = \rho(g)\rho(h)$. Under a rotation $R$, a scalar such as energy transforms with the
**trivial representation** $\rho(R) = 1$; a vector such as a force or a dipole with $\rho(R) = R$; a rank-2 tensor such as the polarisability
with $\alpha \mapsto R\alpha R^\top$.

Now the two central definitions. A function $f: X \to Y$ is **equivariant** with respect to $G$ if transforming the input transforms the
output in the corresponding way:

$$
f\big(\rho_X(g)\,x\big) = \rho_Y(g)\,f(x) \qquad \text{for all } g \in G,\ x \in X.
$$

It is **invariant** if the output does not change at all: $f(\rho_X(g)x) = f(x)$, the special case where $\rho_Y$ is trivial. Energy is
an $E(3)$-invariant function of positions; forces are $E(3)$-equivariant (rotated by $R$, unchanged by translations); and both are
permutation-equivariant (relabel the atoms and the per-atom outputs are relabelled the same way).

Equivariance composes: if $f$ and $h$ are equivariant, so is $h \circ f$. That is why we can build deep equivariant networks out of
equivariant layers, exactly as a deep CNN is translation-equivariant because each convolution is.

You should always **test** a claimed symmetry numerically. Draw random group elements, transform the input, and measure the largest
violation. A random rotation comes from the QR factorisation of a Gaussian matrix (with a sign fix that makes it uniform), or from
`scipy.spatial.transform.Rotation.random`.

```python run
import numpy as np
from scipy.spatial.transform import Rotation

rng = np.random.default_rng(0)
P = rng.normal(size=(5, 3))                      # five atoms

def energy_pairwise(P):                          # built from distances: should be E(3)-invariant
    r = np.linalg.norm(P[:, None] - P[None], axis=-1)
    iu = np.triu_indices(len(P), 1)
    return np.sum(np.exp(-r[iu]) * np.cos(r[iu]))

W = rng.normal(size=(15, 8)); v = rng.normal(size=8)
def energy_mlp(P):                               # an MLP on raw coordinates: no symmetry at all
    return np.tanh(P.ravel() @ W) @ v

def dipole(P, q):                                # sum_i q_i r_i: rotation-equivariant
    return q @ P

q = np.array([1.0, -0.5, -0.5, 0.3, -0.3])       # charges summing to zero
worst = {"pairwise energy": 0, "MLP energy": 0, "dipole (equivariance)": 0, "dipole (translation)": 0}
for seed in range(20):
    R = Rotation.random(random_state=seed).as_matrix()
    t = rng.normal(size=3)
    Q = P @ R.T + t                              # rotate every atom, then translate
    worst["pairwise energy"] = max(worst["pairwise energy"], abs(energy_pairwise(Q) - energy_pairwise(P)))
    worst["MLP energy"] = max(worst["MLP energy"], abs(energy_mlp(Q) - energy_mlp(P)))
    worst["dipole (equivariance)"] = max(worst["dipole (equivariance)"], np.abs(dipole(P @ R.T, q) - R @ dipole(P, q)).max())
    worst["dipole (translation)"] = max(worst["dipole (translation)"], np.abs(dipole(Q, q) - R @ dipole(P, q)).max())
for k, val in worst.items():
    print(f"largest violation, {k:24s}: {val:.2e}")
```

The pairwise energy is invariant to rounding error; the MLP is not invariant at all; the dipole is rotation-equivariant, and also
translation-invariant here *because the charges sum to zero* (for a charged molecule the dipole depends on the origin, which is physics,
not a bug).

## Four ways to get a symmetric model

There are four broad strategies, and it is worth knowing all of them because each is the right choice somewhere.

1. **Data augmentation.** Train on randomly transformed copies of each sample. Simple and architecture-agnostic, but the symmetry is only
   learned approximately, the cost grows with the number of copies, and it is hopeless when the group is large (all rotations *and* all
   permutations of 20 identical atoms).
2. **Canonicalisation.** Map every input to a standard pose before the model sees it: centre at the centre of mass, rotate the principal
   axes of inertia onto $x, y, z$, sort identical atoms. Cheap, but the canonical frame jumps discontinuously when two principal moments
   become equal or an axis flips sign, and the model inherits those jumps.
3. **Invariant features.** Feed the model only quantities that are already invariant: interatomic distances, angles, symmetric functions of
   them. Exact and simple; the art is choosing features that are *complete* enough to distinguish configurations that differ (lesson 4).
4. **Equivariant architectures.** Design every layer to be equivariant, carrying not only scalars but vectors and tensors through the
   network. Exact, expressive, and able to output vectors and tensors directly.

For a finite group there is also a universal trick, **group averaging** (the **Reynolds operator**): given any function $f$, the average
over the group

$$
\bar f(x) = \frac{1}{|G|}\sum_{g \in G} \rho_Y(g)^{-1} f\big(\rho_X(g)x\big)
$$

is exactly equivariant. (Substitute $x \to \rho_X(h)x$, relabel $g' = gh$, and the sum reproduces $\rho_Y(h)\bar f(x)$.) For invariance
$\rho_Y$ is trivial and $\bar f$ is the plain average of $f$ over transformed inputs. This is how predictions are symmetrised over the
eight symmetries of a square lattice, or the 48 operations of a cubic point group.

```python run
import numpy as np

rng = np.random.default_rng(1)
W = rng.normal(size=(64, 10)); v = rng.normal(size=10)
def f(img):                         # an arbitrary non-symmetric "model" on 8x8 images
    return np.tanh(img.ravel() @ W) @ v

def d4_orbit(img):                  # the 8 symmetries of the square: 4 rotations, with and without a mirror
    out = []
    for flip in (False, True):
        base = img[:, ::-1] if flip else img
        for k in range(4):
            out.append(np.rot90(base, k))
    return out

def f_sym(img):                     # Reynolds operator for invariance
    return np.mean([f(x) for x in d4_orbit(img)])

img = rng.normal(size=(8, 8))
print("f on the orbit:    ", np.round([f(x) for x in d4_orbit(img)], 3))
print("f_sym on the orbit:", np.round([f_sym(x) for x in d4_orbit(img)], 3))
```

Every image in the orbit gets the same `f_sym`, at eight times the cost of one evaluation. For continuous groups the sum becomes an
integral that can only be approximated, which is what augmentation does during training.

:::example Augmentation or invariant features?
**Problem.** You have 100 calculations of a bent triatomic molecule moving in a plane, all recorded in one orientation, and must predict
the energy of molecules in *any* orientation. Compare kernel ridge regression on raw coordinates, with 0, 4, 8 or 16 rotated copies of the
data, against kernel ridge regression on the three interatomic distances.

**Plan.** Measure two things on 500 randomly rotated test molecules: the mean absolute error, and the **invariance error**, the largest
change in prediction when 20 test molecules are rotated through 73 angles. Compare with predicting the mean.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
def energy(P):                      # P has shape (n, 3 atoms, 2): a bent triatomic in the plane
    d1, d2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    r1, r2 = np.linalg.norm(d1, axis=1), np.linalg.norm(d2, axis=1)
    th = np.arccos(np.clip((d1 * d2).sum(1) / (r1 * r2), -1, 1))
    return 4 * ((r1 - 0.96)**2 + (r2 - 0.96)**2) + 0.8 * (th - 1.82)**2 + (r1 - 0.96) * (r2 - 0.96)

def rot(a):
    return np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])

def sample(n, rotate):
    r1, r2 = 0.96 + 0.1 * rng.normal(size=(2, n)); th = 1.82 + 0.2 * rng.normal(size=n)
    P = np.zeros((n, 3, 2)); P[:, 1, 0] = r1; P[:, 2, 0] = r2 * np.cos(th); P[:, 2, 1] = r2 * np.sin(th)
    P -= P.mean(1, keepdims=True)
    if rotate:
        P = np.stack([p @ rot(a).T for p, a in zip(P, rng.uniform(0, 2 * np.pi, n))])
    return P

def dists(P):
    return np.stack([np.linalg.norm(P[:, i] - P[:, j], axis=1) for i, j in [(0, 1), (0, 2), (1, 2)]], 1)

def krr_fit(X, y, ell, lam=1e-6):
    K = lambda A, B: np.exp(-((A[:, None] - B[None]) ** 2).sum(-1) / (2 * ell**2))
    m = y.mean(); alpha = np.linalg.solve(K(X, X) + lam * np.eye(len(X)), y - m)
    return lambda Xs: K(Xs, X) @ alpha + m

Ptr = sample(100, rotate=False); ytr = energy(Ptr)
Pte = sample(500, rotate=True);  yte = energy(Pte)
probe, angles = Pte[:20], np.linspace(0, 2 * np.pi, 73)
def invariance_error(predict):
    outs = np.array([predict(probe @ rot(a).T) for a in angles])
    return np.abs(outs - outs[0]).max()

flat = lambda P: P.reshape(len(P), -1)
print(f"predict-the-mean MAE: {np.abs(yte - ytr.mean()).mean():.4f}")
for copies in [1, 4, 8, 16]:
    Pa = np.concatenate([Ptr @ rot(a).T for a in np.arange(copies) * 2 * np.pi / copies])
    f = krr_fit(flat(Pa), np.tile(ytr, copies), ell=0.8)
    pred = lambda P: f(flat(P))
    print(f"Cartesian, {copies:2d} rotated copies ({len(Pa):4d} points): "
          f"MAE {np.abs(pred(Pte) - yte).mean():.4f}, invariance error {invariance_error(pred):.1e}")
f = krr_fit(dists(Ptr), ytr, ell=0.4)
pred = lambda P: f(dists(P))
print(f"interatomic distances (100 points):         "
      f"MAE {np.abs(pred(Pte) - yte).mean():.4f}, invariance error {invariance_error(pred):.1e}")
```

1. Raw coordinates from one orientation are useless on rotated molecules, far worse than predicting the mean.
2. Augmentation helps as soon as the copies cover the circle densely: 8 copies give a good model, 16 an excellent one.
3. Distances give an exactly invariant model from the original 100 points.

**Check.** The augmented model with 16 copies reaches a similar error to the distance model, but it needed 16 times the data and about
$16^3 \approx 4000$ times the linear algebra (kernel methods scale as $N^3$), and it is exactly invariant only to the 16 angles it saw. Here the
rotation group is a single circle. In three dimensions the group of rotations is three-dimensional, and with permutations of identical atoms
the orbit of one molecule becomes enormous; augmentation then costs far more and delivers far less, which is why molecular models build
the symmetry in.
:::

## Permutations: sets, sums and message passing

Atoms of the same element are indistinguishable, so a model of a molecule must not depend on the order in which you list them. A function of
a set $\{x_1, \dots, x_n\}$ is permutation-invariant if it is a symmetric function of its arguments. The **DeepSets** theorem says that, under
mild conditions, every such function can be written as

$$
f(\{x_i\}) = \rho\Big(\sum_{i=1}^n \phi(x_i)\Big),
$$

with learnable $\phi$ and $\rho$. The sum is the key: any **permutation-invariant aggregation** (sum, mean, max) erases the order. Sums are
preferred in physics because they make the output **extensive**: two non-interacting copies of a system have twice the energy.

For per-element outputs we need permutation *equivariance*: permuting the inputs permutes the outputs. The most general linear
permutation-equivariant map on a set of feature vectors $h_i \in \mathbb R^d$ is

$$
h_i' = A\,h_i + B\sum_{j} h_j + c,
$$

with shared matrices $A$, $B$ and bias $c$: one weight for "myself", one for "everyone", and no way to single out a particular other
element. A graph adds structure: replace "everyone" by "my neighbours", and you have a **message-passing** layer, the subject of lesson 3.

```python run
import numpy as np

rng = np.random.default_rng(2)
d = 4
A, B, c = rng.normal(size=(d, d)), rng.normal(size=(d, d)), rng.normal(size=d)

def perm_equivariant_layer(H):           # H has shape (n_elements, d)
    return np.tanh(H @ A.T + H.sum(0) @ B.T + c)

def deepsets(H):                          # invariant readout: sum, then a function of the sum
    return np.sin(perm_equivariant_layer(H).sum(0)).sum()

H = rng.normal(size=(6, d))
perm = rng.permutation(6)
out, out_perm = perm_equivariant_layer(H), perm_equivariant_layer(H[perm])
print("layer is equivariant:", np.allclose(out_perm, out[perm]))
print("readout is invariant:", np.isclose(deepsets(H[perm]), deepsets(H)))
```

The same weight-sharing logic explains convolutions. A linear map on a periodic signal that commutes with every shift must be a
**circular convolution**: shift-equivariance forces each row of the matrix to be a shifted copy of the first, a circulant matrix, and
circulant matrices are diagonal in the Fourier basis. This is a group-theoretic derivation of the CNN of ai-300 lesson 4, and it reappears in
the Fourier neural operator of lesson 7.

## Rotations: vectors, tensors and irreducible representations

Distances give invariance to rotations, but sometimes the *output* must rotate: forces, dipoles, magnetic moments, polarisabilities,
stress tensors. And invariant features can be lossy: a model fed only distances to neighbours one at a time cannot tell certain different
neighbourhoods apart. Equivariant networks solve both problems by carrying geometric objects through the layers.

The simplest construction is a **vector output from scalar weights**: any sum of relative position vectors weighted by invariant functions,

$$
\mathbf v_i = \sum_{j \ne i} \phi\big(r_{ij}, h_i, h_j\big)\,(\mathbf r_i - \mathbf r_j),
$$

is rotation-equivariant and translation-invariant, because $\phi$ is invariant and the difference vector rotates. The **E(n)-equivariant graph
neural network** (EGNN) updates positions and features this way. And it is exactly the form of the force from a pair potential,
$\mathbf F_i = -\sum_j V'(r_{ij})\,\hat{\mathbf r}_{ij}$, a fact we use in the next example.

:::example An equivariant force model from pair basis functions
**Problem.** Learn the forces in clusters of eight Lennard-Jones atoms (reduced units) from 40 training clusters, with a model that is
rotation- and translation-equivariant by construction. Check the equivariance numerically and measure the accuracy on 20 new clusters.

**Plan.** Model the force as $\mathbf F_i = \sum_{j \ne i}\sum_k c_k\,b_k(r_{ij})\,\hat{\mathbf r}_{ij}$ with Gaussian radial basis functions $b_k$ and
$\hat{\mathbf r}_{ij} = (\mathbf r_i - \mathbf r_j)/r_{ij}$. The model is linear in the coefficients $c_k$, so fitting every Cartesian force component of
every atom is one least-squares problem.

**Solution.**

```python run
import numpy as np
from scipy.spatial.transform import Rotation

rng = np.random.default_rng(3)
def lj_forces(P):                                     # reference: Lennard-Jones with epsilon = sigma = 1
    d = P[:, None, :] - P[None, :, :]
    r = np.linalg.norm(d, axis=-1); np.fill_diagonal(r, np.inf)
    mag = 24 * (2 * r**-12 - r**-6) / r                # -dV/dr
    return (mag[..., None] * d / r[..., None]).sum(1)

def cluster(n=8):                                     # random cluster with no atoms closer than 0.95
    while True:
        P = rng.uniform(0, 2.2, size=(n, 3))
        r = np.linalg.norm(P[:, None] - P[None], axis=-1) + 9 * np.eye(n)
        if r.min() > 0.95:
            return P

centres, width, rcut = np.linspace(0.9, 2.6, 18), 0.12, 2.8
def design(P):                                        # shape (n_atoms, 3, n_basis)
    d = P[:, None, :] - P[None, :, :]
    r = np.linalg.norm(d, axis=-1) + np.eye(len(P))   # dummy 1 on the diagonal, masked below
    mask = (~np.eye(len(P), dtype=bool)) & (r < rcut)
    B = np.exp(-(r[..., None] - centres) ** 2 / (2 * width**2)) * mask[..., None]
    return np.einsum('ijk,ijc->ick', B, d / r[..., None])

train = [cluster() for _ in range(40)]
A = np.concatenate([design(P).reshape(-1, len(centres)) for P in train])
b = np.concatenate([lj_forces(P).ravel() for P in train])
coef, *_ = np.linalg.lstsq(A, b, rcond=None)
predict = lambda P: design(P) @ coef

test = [cluster() for _ in range(20)]
err = np.concatenate([(predict(P) - lj_forces(P)).ravel() for P in test])
ref = np.concatenate([lj_forces(P).ravel() for P in test])
print(f"force RMSE {np.sqrt(np.mean(err**2)):.3f}   (spread of the forces: {ref.std():.2f})")

P = test[0]; R = Rotation.random(random_state=1).as_matrix(); t = rng.normal(size=3)
print("equivariance violation:", np.abs(predict(P @ R.T + t) - predict(P) @ R.T).max())
# The learned radial function should resemble the true -dV/dr.
r = np.array([1.0, 1.12, 1.5, 2.0])
learned = np.exp(-(r[:, None] - centres) ** 2 / (2 * width**2)) @ coef
print("r =", r, "\nlearned f(r):", learned.round(2), "\ntrue  -V'(r):", (24 * (2 * r**-12 - r**-6) / r).round(2))
```

1. The design matrix stacks, for every atom and Cartesian component, the basis functions weighted by unit vectors.
2. One least-squares solve gives the radial force function.
3. The equivariance violation is at rounding level, as the construction guarantees.

**Check.** The force error is about 5% of the spread of the forces, mostly from the steep repulsive wall, which 18 Gaussians resolve only
roughly; the learned radial function has the right zero near $2^{1/6} \approx 1.12$ and the right signs. A bonus: any radial force function
integrates to a pair potential, so this model is automatically **conservative** (it conserves energy in molecular dynamics). Models whose
forces are not gradients of an energy need not be, which is why lesson 4 derives forces from energies.
:::

To go beyond pairwise vectors we need the general theory. Every representation of $SO(3)$ splits into **irreducible representations**
(irreps), labelled by $\ell = 0, 1, 2, \dots$ with dimension $2\ell + 1$: scalars ($\ell = 0$), vectors ($\ell = 1$), symmetric traceless rank-2
tensors ($\ell = 2$, five components), and so on. The **spherical harmonics** $Y_\ell^m(\hat{\mathbf r})$ of a direction are a basis for the
$\ell$-th irrep: rotating the direction mixes the $2\ell + 1$ harmonics of one $\ell$ among themselves by a **Wigner D-matrix** $D^{\ell}(R)$, never
across different $\ell$.

Equivariant layers then need one operation: combine two features into a new one while preserving equivariance. The **tensor product** of an
$\ell_1$ and an $\ell_2$ feature decomposes into irreps $|\ell_1 - \ell_2|, \dots, \ell_1 + \ell_2$, and the coefficients that perform the
decomposition are the **Clebsch-Gordan coefficients** familiar from adding angular momenta in quantum mechanics. In Cartesian language,
for two vectors $\mathbf u, \mathbf v$ ($1 \otimes 1 = 0 \oplus 1 \oplus 2$):

$$
\mathbf u\mathbf v^\top = \underbrace{\tfrac{\mathbf u\cdot\mathbf v}{3}I}_{\ell = 0:\ \text{dot product}} + \underbrace{\tfrac12(\mathbf u\mathbf v^\top - \mathbf v\mathbf u^\top)}_{\ell = 1:\ \text{cross product}} + \underbrace{\tfrac12(\mathbf u\mathbf v^\top + \mathbf v\mathbf u^\top) - \tfrac{\mathbf u\cdot\mathbf v}{3}I}_{\ell = 2:\ \text{symmetric traceless}},
$$

with $1 + 3 + 5 = 9$ components. A **tensor field network** layer, and its descendants NequIP, Allegro and MACE, computes messages as tensor
products of neighbour features with spherical harmonics of the bond direction, weighted by learned radial functions; the open-source library
e3nn implements the machinery.

```python run
import numpy as np
from scipy.spatial.transform import Rotation

rng = np.random.default_rng(4)
u, v = rng.normal(size=3), rng.normal(size=3)
R = Rotation.random(random_state=7).as_matrix()

def decompose(T):                    # a 3x3 tensor -> (l=0 scalar, l=1 vector, l=2 symmetric traceless)
    s = np.trace(T) / 3
    A = (T - T.T) / 2
    vec = np.array([A[2, 1], A[0, 2], A[1, 0]])     # the axial vector of the antisymmetric part
    S = (T + T.T) / 2 - s * np.eye(3)
    return s, vec, S

s, a, S = decompose(np.outer(u, v))
s2, a2, S2 = decompose(np.outer(R @ u, R @ v))
print("l=0 unchanged by rotation:   ", np.isclose(s2, s), "| equals u.v/3:", np.isclose(s, u @ v / 3))
print("l=1 rotates as a vector:     ", np.allclose(a2, R @ a), "| equals (v x u)/2:", np.allclose(a, np.cross(v, u) / 2))
print("l=2 rotates as R S R^T:      ", np.allclose(S2, R @ S @ R.T), "| traceless:", np.isclose(np.trace(S), 0))
# Parity: under inversion u -> -u, v -> -v, the cross product does NOT flip.
s3, a3, S3 = decompose(np.outer(-u, -v))
print("cross product under inversion is unchanged (a pseudovector):", np.allclose(a3, a))
```

## Reflections, chirality and the limits of symmetry

Rotations are not the whole story. **Parity** (inversion $\mathbf r \to -\mathbf r$) splits each irrep into an even and an odd version.
Positions, forces and electric dipoles are odd (**polar vectors**); angular momentum, magnetic moments and the cross product of two polar
vectors are even under inversion (**axial vectors** or pseudovectors). A model of magnetic materials must respect this, and must also respect
**time reversal**, which flips magnetic moments and spins. Equivariant libraries label irreps with their parity, written for example `1o` for a
polar vector and `1e` for an axial one.

Parity also exposes a blind spot of distance-based models. A molecule and its mirror image (two **enantiomers** of a chiral molecule) have
identical interatomic distances, so any model built only from distances is invariant under $O(3)$ and *cannot tell them apart*. Their
energies are indeed equal, so for energies that is correct; for properties that differ between enantiomers (optical rotation, binding to a
chiral receptor) it is a fatal limitation. Features that change sign under reflection, such as the signed volume
$(\mathbf r_{ij} \times \mathbf r_{ik}) \cdot \mathbf r_{il}$, restore the distinction and make the model only $SE(3)$-invariant.

Finally, symmetry constrains outputs, sometimes more than you expect. If the input is itself symmetric, say $\rho_X(g)x = x$ for some $g$, then
an equivariant model must satisfy $f(x) = \rho_Y(g)f(x)$: the output has *at least* the symmetry of the input. This is **Curie's principle**,
and it means that an equivariant model can never predict a dipole for a molecule with a centre of inversion, nor a force on an atom at a
site of high symmetry. Physically that is right. But it also means an equivariant generative or optimisation model cannot break a symmetry
on its own (it cannot decide which way a perfectly symmetric structure should distort); practical codes add a tiny random perturbation.

:::warning Common mistakes
1. **Testing symmetry with one transformation.** A rotation by 90 degrees or a single seed can hide violations. Test many random group
   elements and report the largest violation, on several inputs.
2. **Using a non-uniform or improper random rotation.** Rotating with a random orthogonal matrix with $\det = -1$ tests a reflection, not a
   rotation; Euler angles drawn uniformly do not give uniform rotations. Use `Rotation.random` or QR with the sign fix.
3. **Forgetting translations and the origin.** Absolute coordinates break translation invariance. Use relative vectors; and remember that some
   quantities (the dipole of a charged system) legitimately depend on the origin.
4. **Assuming distances are complete.** Distance-only models are blind to chirality, and invariant features of pairs alone miss
   many-body structure. Check that the features separate configurations that must be different.
5. **Averaging a vector output as if it were a scalar.** Group-averaging an equivariant output needs the $\rho_Y(g)^{-1}$ factor; averaging
   rotated input predictions of a force without rotating them back gives zero.
6. **Confusing polar and axial vectors.** A magnetic moment is unchanged by inversion; a network that treats it like a force gets the
   symmetry of every magnetic material wrong.
:::

:::quiz Quick check
- q: "A model predicts per-atom forces F(R) from positions R. Which equation states that it is rotation-equivariant?"
  options: ["F(R Q^T) = F(R)", "F(R Q^T) = F(R) Q^T", "F(R) Q^T = F(R)", "F(R + t) = F(R) + t"]
  answer: B
  solution: |
    1. Rows of `R` are atom positions; rotating every atom by $Q$ is `R Q^T`.
    2. Equivariance means the output transforms the same way: each force row is rotated, giving `F(R) Q^T`. That is **B**.
    3. A is invariance (wrong for forces); C claims forces never rotate; D is a wrong statement about translations: forces are unchanged by translations, not shifted.
- q: "Which aggregations of per-atom features give a permutation-invariant, extensive total (doubling when you take two far-apart copies of the system)?"
  options: ["Sum", "Mean", "Max", "Concatenation in input order"]
  answer: A
  solution: |
    1. Sum, mean and max are all permutation-invariant; concatenation in input order is not invariant at all.
    2. Only the sum doubles for two non-interacting copies: the mean stays the same and so does the max.
    3. So the answer is **A**, which is why energies are sums of atomic contributions.
- q: "A molecule has a centre of inversion. Which outputs must an E(3)-equivariant model (with correct parity) predict as zero? Select all that apply."
  type: multi
  options: ["The electric dipole moment", "The total energy", "The force on an atom sitting exactly at the inversion centre", "The trace of the polarisability tensor"]
  answer: [A, C]
  solution: |
    1. By Curie's principle the output must be unchanged by inversion, which maps the molecule to itself.
    2. A dipole is a polar vector: inversion sends it to minus itself, so it must equal its own negative, hence zero. A is correct.
    3. The force on the atom at the centre is also a polar vector of a site fixed by inversion, so it is zero. C is correct.
    4. The energy (scalar) and the trace of the polarisability (even under inversion) are unconstrained, so B and D need not vanish.
- q: "Two enantiomers of a chiral molecule are fed to a model that uses only interatomic distances. What does it predict?"
  options: ["Opposite signs for every output", "Identical outputs, because the two have identical distances", "Outputs that differ by a rotation", "It depends on the random seed"]
  answer: B
  solution: |
    1. Mirror images have exactly the same set of interatomic distances.
    2. A function of distances alone must therefore give the same output for both: **B**.
    3. Distinguishing them needs a parity-odd feature such as a signed volume; A, C and D describe models that have one, or none at all.
:::

## Exercises

:::exercise [easy] A uniform random rotation
Write `random_rotation(rng)` that returns a uniformly distributed $3\times3$ rotation matrix using the QR factorisation of a matrix of standard
normals: take $Q$ from `np.linalg.qr`, multiply each column by the sign of the corresponding diagonal entry of $R$, and if $\det Q < 0$, flip the
sign of one column.

```python starter
import numpy as np

def random_rotation(rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
Rs = [random_rotation(rng) for _ in range(2000)]
for R in Rs[:50]:
    assert np.allclose(R.T @ R, np.eye(3), atol=1e-10), "R must be orthogonal"
    assert np.isclose(np.linalg.det(R), 1.0), "R must be a proper rotation (det +1)"
# Uniformity check: for uniform rotations, the image of a fixed axis is uniform on the sphere, so its mean is near 0
z = np.array([R @ np.array([0, 0, 1.0]) for R in Rs])
assert np.abs(z.mean(0)).max() < 0.06
assert abs(np.mean(z[:, 2] ** 2) - 1 / 3) < 0.03
```

:::solution
```python
import numpy as np

def random_rotation(rng):
    Q, R = np.linalg.qr(rng.normal(size=(3, 3)))
    Q = Q * np.sign(np.diag(R))          # make the factorisation unique, hence Q uniform on O(3)
    if np.linalg.det(Q) < 0:
        Q[:, 0] = -Q[:, 0]               # move from the reflection coset to SO(3)
    return Q
```
QR of a Gaussian matrix gives an orthogonal $Q$, but the factorisation is only unique once the diagonal of $R$ is made positive; with that
fix $Q$ is uniform (Haar-distributed) on $O(3)$. Half of $O(3)$ has determinant $-1$, and flipping one column maps it onto $SO(3)$ uniformly.
:::
:::

:::exercise [easy] Measuring invariance
Write `invariance_error(f, P, n_trials, rng)` that returns the largest absolute change $|f(PR^\top + \mathbf t) - f(P)|$ over `n_trials` random
proper rotations $R$ (use `scipy.spatial.transform.Rotation.random` with `random_state=rng`) and translations $\mathbf t$ drawn from a standard
normal. `P` has shape `(n_atoms, 3)`.

```python starter
import numpy as np
from scipy.spatial.transform import Rotation

def invariance_error(f, P, n_trials, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
P = rng.normal(size=(6, 3))
def radius_of_gyration(P):
    c = P - P.mean(0)
    return np.sqrt((c**2).sum(1).mean())
def first_x(P):
    return P[0, 0]
assert invariance_error(radius_of_gyration, P, 30, rng) < 1e-12
assert invariance_error(first_x, P, 30, rng) > 0.1
assert invariance_error(lambda P: np.linalg.norm(P[0] - P[1]), P, 30, rng) < 1e-12
```

:::solution
```python
import numpy as np
from scipy.spatial.transform import Rotation

def invariance_error(f, P, n_trials, rng):
    base = f(P)
    worst = 0.0
    for _ in range(n_trials):
        R = Rotation.random(random_state=rng).as_matrix()
        t = rng.normal(size=3)
        worst = max(worst, float(np.abs(f(P @ R.T + t) - base)))
    return worst
```
Each atom's position is a row, so rotating all atoms is `P @ R.T`. The radius of gyration uses positions relative to the centroid and only
their lengths, so it is $E(3)$-invariant; a raw coordinate is not. Reporting the *largest* violation over many random transformations is
what makes the test trustworthy.
:::
:::

:::exercise [medium] Symmetrise a model over a point group
Write `symmetrise_vector_model(f, ops)` that returns a new function `g(P)` which is exactly equivariant under a finite group of $3\times3$ matrices
`ops` (a list closed under products), where `f(P)` returns one vector (shape `(3,)`) for positions `P` of shape `(n, 3)` of identical atoms (so `f` ignores their order). Use the Reynolds
operator $g(P) = \frac1{|G|}\sum_{Q} Q^{-1} f(PQ^\top)$.

```python starter
import numpy as np

def symmetrise_vector_model(f, ops):
    pass
```

```python tests
import numpy as np
# The group C4v: rotations by multiples of 90 degrees about z, with and without the mirror y -> -y
def rz(k):
    c, s = np.round(np.cos(k * np.pi / 2)), np.round(np.sin(k * np.pi / 2))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
m = np.diag([1.0, -1.0, 1.0])
ops = [rz(k) for k in range(4)] + [rz(k) @ m for k in range(4)]
rng = np.random.default_rng(2)
W = rng.normal(size=(3, 3))
f = lambda P: np.tanh(P @ W).sum(0)          # treats atoms as identical (permutation-invariant)
g = symmetrise_vector_model(f, ops)
P = rng.normal(size=(4, 3))
for Q in ops:
    assert np.allclose(g(P @ Q.T), Q @ g(P)), "g must be equivariant under every group element"
assert not np.allclose(f(P @ ops[1].T), ops[1] @ f(P)), "the raw model should not be equivariant"
# A square, symmetric configuration: the in-plane components must vanish (Curie's principle)
sq = np.array([[1, 0, 0.3], [0, 1, 0.3], [-1, 0, 0.3], [0, -1, 0.3]], dtype=float)
assert np.allclose(g(sq)[:2], 0, atol=1e-12)
```

:::hint
For an orthogonal matrix $Q^{-1} = Q^\top$. The inner function evaluates `f(P @ Q.T)` for each `Q`, multiplies by `Q.T` and averages.
:::

:::solution
```python
import numpy as np

def symmetrise_vector_model(f, ops):
    ops = [np.asarray(Q, float) for Q in ops]
    def g(P):
        return np.mean([Q.T @ f(P @ Q.T) for Q in ops], axis=0)
    return g
```
Replacing $P$ by $PQ_0^\top$ turns each term into $Q^\top f(P(QQ_0)^\top)$; writing $Q' = QQ_0$, the sum runs over the whole group again and the
prefactor becomes $Q_0 Q'^\top$, so $g(PQ_0^\top) = Q_0\,g(P)$. For the square configuration every group element maps the input to itself, (up to a relabelling of the identical atoms, which `f` ignores), so
$g$ must be a vector fixed by all of $C_{4v}$: only the $z$-component survives, as Curie's principle demands.
:::
:::

:::exercise [medium] A permutation-equivariant network
Write `pe_layer(H, A, B, c)` returning $\tanh(HA^\top + \mathbf 1(\sum_j h_j)^\top B^\top + c)$ for `H` of shape `(n, d_in)`, and
`set_energy(H, layers, w)` that applies a list of `(A, B, c)` layers in turn and returns $\sum_i w\cdot h_i$. Finally write
`extensive_gap(H, layers, w)` returning `set_energy(vstack([H, H])) - 2 * set_energy(H)`: the energy of two copies of the system minus twice
the energy of one. The tests confirm that the network is permutation-invariant, that the global sum term makes it **non-extensive** (the two
copies interact, however far apart they are), and that layers with `B = 0` are extensive.

```python starter
import numpy as np

def pe_layer(H, A, B, c):
    pass

def set_energy(H, layers, w):
    pass

def extensive_gap(H, layers, w):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
layers = [(rng.normal(size=(5, 3)), rng.normal(size=(5, 3)) * 0.3, rng.normal(size=5)),
          (rng.normal(size=(4, 5)), rng.normal(size=(4, 5)) * 0.3, rng.normal(size=4))]
w = rng.normal(size=4)
H = rng.normal(size=(7, 3))
p = rng.permutation(7)
assert np.allclose(pe_layer(H[p], *layers[0]), pe_layer(H, *layers[0])[p])
assert np.isclose(set_energy(H[p], layers, w), set_energy(H, layers, w))
assert abs(extensive_gap(H, layers, w)) > 1e-3, "global sums couple everything, so the energy is not extensive"
local = [(A, np.zeros_like(B), c) for A, B, c in layers]
assert abs(extensive_gap(H, local, w)) < 1e-12
```

:::solution
```python
import numpy as np

def pe_layer(H, A, B, c):
    return np.tanh(H @ A.T + H.sum(0) @ B.T + c)

def set_energy(H, layers, w):
    for A, B, c in layers:
        H = pe_layer(H, A, B, c)
    return float((H @ w).sum())

def extensive_gap(H, layers, w):
    return set_energy(np.vstack([H, H]), layers, w) - 2 * set_energy(H, layers, w)
```
The global sum $\sum_j h_j$ lets every element see every other one, however far away, so two copies of the system interact. Physical
models replace the global sum by a sum over **neighbours within a cutoff**, which keeps permutation equivariance *and* restores locality
and extensivity: the step from DeepSets to message passing in lesson 3.
:::
:::

:::exercise [medium] Telling enantiomers apart
Write `distance_fingerprint(P)` returning the sorted list of all interatomic distances, and `chirality(P)` returning the signed volume
$(\mathbf r_1 - \mathbf r_0)\cdot\big[(\mathbf r_2 - \mathbf r_0) \times (\mathbf r_3 - \mathbf r_0)\big]$ of the first four atoms. Show (in the tests) that a
molecule and its mirror image have the same fingerprint but opposite chirality, and that chirality is unchanged by proper rotations.

```python starter
import numpy as np

def distance_fingerprint(P):
    pass

def chirality(P):
    pass
```

```python tests
import numpy as np
from scipy.spatial.transform import Rotation
rng = np.random.default_rng(4)
P = rng.normal(size=(5, 3))
mirror = P * np.array([-1.0, 1.0, 1.0])
assert np.allclose(distance_fingerprint(P), distance_fingerprint(mirror))
assert np.isclose(chirality(mirror), -chirality(P)) and abs(chirality(P)) > 1e-6
R = Rotation.random(random_state=5).as_matrix()
assert np.isclose(chirality(P @ R.T + 1.0), chirality(P))
assert len(distance_fingerprint(P)) == 10
```

:::solution
```python
import numpy as np

def distance_fingerprint(P):
    P = np.asarray(P, float)
    i, j = np.triu_indices(len(P), 1)
    return np.sort(np.linalg.norm(P[i] - P[j], axis=1))

def chirality(P):
    P = np.asarray(P, float)
    a, b, c = P[1] - P[0], P[2] - P[0], P[3] - P[0]
    return float(a @ np.cross(b, c))
```
A mirror reflection has determinant $-1$; the triple product is the determinant of the three edge vectors, so it flips sign, while every
length is unchanged. Proper rotations have determinant $+1$ and leave it unchanged. A model that should distinguish enantiomers needs such a
parity-odd input or an architecture with odd-parity features.
:::
:::

:::exercise [hard] An equivariant force field you fit by least squares
Write `pair_design(P, centres, width, rcut)` returning an array of shape `(n_atoms, 3, n_basis)` with entries
$\sum_{j\ne i,\ r_{ij}<r_c} b_k(r_{ij})\,\hat{\mathbf r}_{ij}$, where $b_k(r) = \exp(-(r - \mu_k)^2/2w^2)$ and $\hat{\mathbf r}_{ij} = (\mathbf r_i - \mathbf r_j)/r_{ij}$,
and `fit_forces(configs, forces, centres, width, rcut)` returning least-squares coefficients. The tests fit Morse forces and check accuracy,
equivariance and Newton's third law (the total force vanishes).

```python starter
import numpy as np

def pair_design(P, centres, width, rcut):
    pass

def fit_forces(configs, forces, centres, width, rcut):
    pass
```

```python tests
import numpy as np
from scipy.spatial.transform import Rotation
rng = np.random.default_rng(6)
def morse_forces(P, De=1.0, a=1.5, re=1.2):
    d = P[:, None] - P[None]; r = np.linalg.norm(d, axis=-1); np.fill_diagonal(r, np.inf)
    e = np.exp(-a * (r - re))
    mag = -2 * De * a * e * (1 - e)            # -dV/dr
    return (mag[..., None] * d / r[..., None]).sum(1)
def cluster():
    while True:
        P = rng.uniform(0, 2.4, size=(7, 3))
        r = np.linalg.norm(P[:, None] - P[None], axis=-1) + 9 * np.eye(7)
        if r.min() > 0.8:
            return P
centres = np.linspace(0.7, 3.5, 25)
train = [cluster() for _ in range(30)]
c = fit_forces(train, [morse_forces(P) for P in train], centres, 0.15, 4.0)
test = [cluster() for _ in range(10)]
err = np.concatenate([(pair_design(P, centres, 0.15, 4.0) @ c - morse_forces(P)).ravel() for P in test])
ref = np.concatenate([morse_forces(P).ravel() for P in test])
assert np.sqrt(np.mean(err**2)) < 0.02 * ref.std(), "the fit should be accurate to 2% of the force spread"
P = test[0]; R = Rotation.random(random_state=2).as_matrix()
F = pair_design(P, centres, 0.15, 4.0) @ c
assert np.allclose(pair_design(P @ R.T + 3.0, centres, 0.15, 4.0) @ c, F @ R.T)
assert np.allclose(F.sum(0), 0, atol=1e-10), "pair forces obey Newton's third law"
```

:::hint
Build the difference vectors `d[i, j] = P[i] - P[j]`, put a placeholder 1 on the diagonal of the distance matrix so you never divide by zero,
and zero those entries with a mask (also masking `r >= rcut`). `np.einsum('ijk,ijc->ick', B, unit)` sums over `j`. Stack all atoms and
components of all configurations into one tall least-squares problem.
:::

:::solution
```python
import numpy as np

def pair_design(P, centres, width, rcut):
    P = np.asarray(P, float)
    n = len(P)
    d = P[:, None, :] - P[None, :, :]
    r = np.linalg.norm(d, axis=-1) + np.eye(n)
    mask = (~np.eye(n, dtype=bool)) & (r < rcut)
    B = np.exp(-(r[..., None] - np.asarray(centres)) ** 2 / (2 * width**2)) * mask[..., None]
    return np.einsum('ijk,ijc->ick', B, d / r[..., None])

def fit_forces(configs, forces, centres, width, rcut):
    A = np.concatenate([pair_design(P, centres, width, rcut).reshape(-1, len(centres)) for P in configs])
    b = np.concatenate([np.asarray(F, float).ravel() for F in forces])
    coef, *_ = np.linalg.lstsq(A, b, rcond=None)
    return coef
```
Every term is an invariant weight times a relative vector, so the model is equivariant by construction, and the term for the pair $(i, j)$
is exactly minus the term for $(j, i)$, so the forces sum to zero (momentum is conserved). The Morse force is smooth, so 25 Gaussians
represent it almost perfectly. Its limitation is the physics it can express: only pair forces. Three-body effects such as bond-angle
preferences need the many-body descriptors of lesson 4 or the tensor-product messages of equivariant networks.
:::
:::

:::exercise [hard] Rotating rank-2 tensors, piece by piece
Write `irreps_of(T)` that splits any $3\times3$ matrix into `(s, a, S)`: the $\ell = 0$ scalar $\mathrm{tr}\,T/3$, the $\ell = 1$ axial vector
$\mathbf a$ of the antisymmetric part (with $A\mathbf x = \mathbf a \times \mathbf x$ for $A = (T - T^\top)/2$), and the $\ell = 2$ symmetric traceless
part, and `rebuild(s, a, S)` that inverts it. Then write `equivariant_tensor(P)` returning a rank-2 tensor built from atomic positions that
rotates as $T \mapsto RTR^\top$, such as $\sum_i (\mathbf r_i - \bar{\mathbf r})(\mathbf r_i - \bar{\mathbf r})^\top$ (the gyration tensor, a toy
polarisability).

```python starter
import numpy as np

def irreps_of(T):
    pass

def rebuild(s, a, S):
    pass

def equivariant_tensor(P):
    pass
```

```python tests
import numpy as np
from scipy.spatial.transform import Rotation
rng = np.random.default_rng(8)
T = rng.normal(size=(3, 3))
s, a, S = irreps_of(T)
assert np.allclose(rebuild(s, a, S), T)
x = rng.normal(size=3)
assert np.allclose(((T - T.T) / 2) @ x, np.cross(a, x)), "a must be the axial vector: A x = a cross x"
assert np.allclose(S, S.T) and abs(np.trace(S)) < 1e-12
R = Rotation.random(random_state=3).as_matrix()
s2, a2, S2 = irreps_of(R @ T @ R.T)
assert np.isclose(s2, s) and np.allclose(a2, R @ a) and np.allclose(S2, R @ S @ R.T)
P = rng.normal(size=(6, 3))
assert np.allclose(equivariant_tensor(P @ R.T + 2.0), R @ equivariant_tensor(P) @ R.T)
assert len(np.concatenate([[s], a, S[np.triu_indices(3)]])) == 10   # 1 + 3 + 6 stored, of which 5 independent in S
```

:::hint
For $A$ antisymmetric, $A\mathbf x = \mathbf a\times\mathbf x$ holds with $\mathbf a = (A_{21}, A_{02}, A_{10})$ (zero-based indices). To rebuild, the
antisymmetric matrix of $\mathbf a$ is `[[0, -a2, a1], [a2, 0, -a0], [-a1, a0, 0]]`.
:::

:::solution
```python
import numpy as np

def irreps_of(T):
    T = np.asarray(T, float)
    s = np.trace(T) / 3
    A = (T - T.T) / 2
    a = np.array([A[2, 1], A[0, 2], A[1, 0]])
    S = (T + T.T) / 2 - s * np.eye(3)
    return s, a, S

def rebuild(s, a, S):
    A = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return s * np.eye(3) + A + S

def equivariant_tensor(P):
    c = np.asarray(P, float) - np.mean(P, axis=0)
    return c.T @ c
```
The nine components of a general rank-2 tensor split as $1 + 3 + 5$: the trace is invariant, the antisymmetric part is a vector (axial, as
the cross-product formula shows) and the symmetric traceless part is the five-dimensional $\ell = 2$ irrep. Rotation never mixes them, which is
why equivariant networks keep features of each $\ell$ in separate channels. The gyration tensor is symmetric, so its $\ell = 1$ part is zero:
symmetric tensor properties such as polarisability and stress live in $\ell = 0 \oplus 2$ only.
:::
:::

:::summary
- A symmetry group acts on inputs and outputs through **representations**; a model is **equivariant** if $f(\rho_X(g)x) = \rho_Y(g)f(x)$ and
  **invariant** if $\rho_Y$ is trivial. Energies are $E(3)$-invariant; forces and dipoles are equivariant. Always test symmetry numerically
  with many random group elements.
- Symmetry can come from **augmentation** (approximate, costly for big groups), **canonicalisation** (cheap but discontinuous),
  **invariant features** (exact, may be incomplete) or **equivariant architectures** (exact and expressive); **group averaging** makes any
  model equivariant under a finite group.
- **Permutation** symmetry is handled by shared weights and sums (DeepSets); local sums over neighbours give message passing; translation
  equivariance of linear maps forces **convolution**.
- Vector outputs come from invariant weights times relative vectors; general rotation equivariance uses **irreps** ($\ell = 0, 1, 2, \dots$),
  **spherical harmonics** and **tensor products** with Clebsch-Gordan coefficients ($1 \otimes 1 = 0 \oplus 1 \oplus 2$).
- **Parity** distinguishes polar from axial vectors; distance-only models cannot tell **enantiomers** apart; by **Curie's principle** an
  equivariant model's output is at least as symmetric as its input.
:::
