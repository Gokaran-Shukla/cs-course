---
title: "Machine-learned interatomic potentials"
minutes: 140
objectives:
  - "Explain the potential energy surface and the physical requirements on a model of it: symmetry, smoothness, locality and energy conservation"
  - "Build atom-centred descriptors (radial and angular symmetry functions) and an atomic-energy model in the Behler-Parrinello form"
  - "Derive forces from energies by the chain rule and fit energies and forces together, weighting them sensibly"
  - "Validate a potential the way physicists do: equation of state, phonons, molecular-dynamics stability and energy conservation, and extrapolation checks"
---

To watch a crack grow in a metal, a battery electrolyte decompose or a protein fold, you need molecular dynamics: Newton's equations for
every atom, stepped forward a femtosecond at a time, for millions of steps. Each step needs the forces on all atoms. Density functional
theory gives accurate forces, but a single evaluation for a few hundred atoms takes minutes to hours, so a nanosecond would take centuries.
Classical force fields evaluate in microseconds but are hand-built functional forms that are often wrong for bond breaking, unusual
coordination or new chemistry. A **machine-learned interatomic potential** (MLIP) is trained on DFT energies and forces and then evaluated
at a cost close to a classical potential, with errors of a few meV per atom. This lesson builds one from scratch for a model metal, and,
just as important, validates it against the physics a materials scientist cares about.

## The potential energy surface

In the **Born-Oppenheimer approximation** the electrons, being much lighter than the nuclei, adjust instantly to the nuclear positions. The
ground-state energy of the electrons plus the nuclear repulsion then defines a function of the nuclear positions alone, the **potential
energy surface** (PES) $E(\mathbf r_1, \dots, \mathbf r_N)$. The nuclei move on it classically (to a good approximation for all but the
lightest atoms) with forces

$$
\mathbf F_i = -\frac{\partial E}{\partial \mathbf r_i},
$$

and for a periodic crystal the **stress** is the derivative with respect to a homogeneous strain $\varepsilon$ of the cell,
$\sigma_{\alpha\beta} = \frac{1}{V}\frac{\partial E}{\partial \varepsilon_{\alpha\beta}}$. An MLIP is a model of $E$; everything else follows by
differentiation. The requirements come straight from physics:

| Requirement | Why | How models meet it |
|---|---|---|
| **Invariance** under rotations, translations, reflections and permutations of like atoms | the energy is a scalar of an isolated system | invariant descriptors or equivariant networks (lessons 2 and 3) |
| **Smoothness** | forces and their derivatives (phonons, elastic constants) must exist and be continuous | smooth basis functions and cutoff functions |
| **Energy conservation** | molecular dynamics must not heat up or cool down | forces computed as the exact gradient of the model energy |
| **Locality** | screening in most materials makes distant atoms barely matter; linear scaling with size | a sum of atomic energies, each depending on atoms within a cutoff |
| **Extensivity** | two distant copies have twice the energy | the same sum |

The last two are the decisive design choice of modern MLIPs, introduced by Behler and Parrinello for neural-network potentials in 2007:

$$
E = \sum_{i=1}^{N} E_{Z_i}\big(\mathcal{N}_i\big),
$$

where $\mathcal N_i$ is the **atomic environment** of atom $i$ (the positions and elements of the atoms within the cutoff $r_c$, relative to
atom $i$) and $E_{Z}$ is one learned function per element. The total energy is never decomposed in the training data: DFT gives only the total,
and the model learns whatever split into atomic energies explains it best. The price of locality is the loss of long-range physics beyond
$r_c$, which, as in lesson 3, is added back explicitly when it matters.

## Describing an atomic environment

The atomic energy must be an invariant function of a variable number of neighbours. The classical approach maps the environment to a
fixed-length **descriptor** vector that is already invariant, and learns $E_Z$ on top of it. Behler's **atom-centred symmetry functions**
(ACSF) are the simplest. The radial functions count neighbours in soft shells:

$$
G_i^{2} = \sum_{j \ne i} e^{-\eta(r_{ij} - r_s)^2} f_c(r_{ij}),
$$

one function for each choice of $(\eta, r_s)$. The angular functions add three-body information through the angle $\theta_{ijk}$ at atom
$i$:

$$
G_i^{4} = 2^{1 - \zeta}\sum_{j, k \ne i,\ j < k} (1 + \lambda\cos\theta_{ijk})^{\zeta}\, e^{-\eta(r_{ij}^2 + r_{ik}^2 + r_{jk}^2)} f_c(r_{ij}) f_c(r_{ik}) f_c(r_{jk}),
$$

with $\lambda = \pm1$ selecting angles near $0$ or near $\pi$ and $\zeta$ setting the angular resolution. Every term is built from distances
and angles, and every sum runs over all neighbours, so the descriptor is invariant to rotations, translations and permutations.

```python run
import numpy as np
from scipy.spatial.transform import Rotation

def fc(r, rc):
    return np.where(r < rc, 0.5 * (np.cos(np.pi * r / rc) + 1), 0.0)

def acsf(P, i, rc=4.0, radial=((1.0, 1.0), (1.0, 2.0), (1.0, 3.0)), angular=((0.1, 1, 1), (0.1, 1, -1), (0.1, 4, 1))):
    """Radial G2 for each (eta, rs) and angular G4 for each (eta, zeta, lambda) of atom i."""
    d = P - P[i]
    r = np.linalg.norm(d, axis=1)
    nb = [j for j in range(len(P)) if j != i and r[j] < rc]
    g2 = [sum(np.exp(-eta * (r[j] - rs) ** 2) * fc(r[j], rc) for j in nb) for eta, rs in radial]
    g4 = []
    for eta, zeta, lam in angular:
        total = 0.0
        for a in range(len(nb)):
            for b in range(a + 1, len(nb)):
                j, k = nb[a], nb[b]
                cos = d[j] @ d[k] / (r[j] * r[k])
                rjk = np.linalg.norm(P[j] - P[k])
                total += (1 + lam * cos) ** zeta * np.exp(-eta * (r[j]**2 + r[k]**2 + rjk**2)) \
                         * fc(r[j], rc) * fc(r[k], rc) * fc(rjk, rc)
        g4.append(2 ** (1 - zeta) * total)
    return np.array(g2 + g4)

water = np.array([[0.0, 0.0, 0.0], [0.957, 0.0, 0.0], [-0.240, 0.927, 0.0]])     # O, H, H in Angstrom
print("O descriptor:", acsf(water, 0).round(4))
R = Rotation.random(random_state=2).as_matrix()
moved = water[[0, 2, 1]] @ R.T + np.array([1.0, -2.0, 0.5])                   # rotate, translate, swap the H atoms
print("after rotation, translation and swapping H:", acsf(moved, 0).round(4))
linear = np.array([[0.0, 0, 0], [0.957, 0, 0], [-0.957, 0, 0]])                # same bond lengths, 180 degree angle
print("linear molecule:", acsf(linear, 0).round(4), "<- radial part identical, angular part differs")
```

The radial part cannot tell a bent molecule from a linear one with the same bond lengths; the angular functions can. Choosing how many
functions to use, and with which parameters, is the main craft of ACSF potentials.

Later descriptors systematise that choice. **SOAP** (smooth overlap of atomic positions) smears each neighbour into a Gaussian, expands the
resulting density in radial functions times spherical harmonics, and forms rotation-invariant **power spectrum** combinations. The **atomic
cluster expansion** (ACE) builds a complete, body-ordered basis: one-body projections of the neighbour density onto radial times spherical
harmonic functions, multiplied together and contracted with Clebsch-Gordan coefficients into invariants of body order 2, 3, 4 and higher. A
model *linear* in the ACE basis is already highly accurate, and MACE (lesson 3) can be read as a neural network built from ACE-like
features. **Moment tensor potentials** (MTP) are a related polynomial family. The trend is clear: systematic, complete bases with
controllable body order, and linear or shallow models on top.

## Forces from energies, and fitting both

With the atomic-energy form, the force on atom $m$ follows from the chain rule through the descriptors:

$$
\mathbf F_m = -\sum_i \frac{\partial E_{Z_i}}{\partial \mathbf r_m} = -\sum_i \sum_k \frac{\partial E_{Z_i}}{\partial G_{ik}}\,\frac{\partial G_{ik}}{\partial \mathbf r_m}.
$$

Two facts make this powerful. First, forces computed this way are the exact gradient of the model energy, so molecular dynamics conserves the
model's energy (up to time-step error); this is called a **conservative** model. Second, if the model is **linear in its parameters**,
$E = \mathbf c^\top\boldsymbol\Phi(\mathbf R)$ for some features $\boldsymbol\Phi$ of the whole structure, then the forces are linear in
the same parameters, $\mathbf F_m = -\mathbf c^\top\partial\boldsymbol\Phi/\partial\mathbf r_m$, and fitting energies and forces together is one
**weighted linear least-squares** problem:

$$
\min_{\mathbf c}\ \sum_{s}\ w_E^2\Big(\frac{\mathbf c^\top\boldsymbol\Phi_s - E_s}{N_s}\Big)^2 \;+\; \sum_{s}\sum_{m,\alpha} w_F^2\Big(-\mathbf c^\top\frac{\partial\boldsymbol\Phi_s}{\partial r_{m\alpha}} - F_{s,m\alpha}\Big)^2 \;+\; \lambda\lVert\mathbf c\rVert^2 .
$$

For neural networks the same loss is minimised by gradient descent, with forces obtained by automatic differentiation of the energy with
respect to positions (a "double backward" through the network during training). In PyTorch (not runnable here):

```python
pos.requires_grad_(True)
energy = model(species, pos, cell)                       # one energy per structure
forces = -torch.autograd.grad(energy.sum(), pos, create_graph=True)[0]
loss = w_E**2 * ((energy - E_ref) / n_atoms).pow(2).mean() + w_F**2 * (forces - F_ref).pow(2).mean()
loss.backward()                                          # gradients flow through the force computation too
```

Three practical points about the loss:

* **Normalise energies per atom**, so that large structures do not dominate.
* **Weights carry units.** Energies are in eV per atom, forces in eV/Å; the weights should reflect the accuracy you expect from each (for
  example 1 meV/atom and 0.05 eV/Å), or equivalently the noise in the DFT labels.
* **Forces are rich data.** One DFT calculation gives one energy but $3N$ force components, each a slope of the PES. For an 8-atom cell that is
  24 labels instead of 1, and for a 100-atom cell 300. Fitting forces is usually the single biggest improvement in data efficiency.

:::example A potential for a model metal
**Problem.** Our "DFT" is a second-moment tight-binding potential (the Gupta form) with copper-like parameters, applied to a periodic chain:
$E = \sum_i\big[\tfrac12\sum_j A e^{-p(r_{ij}/r_0 - 1)} - \xi\sqrt{\rho_i}\big]$ with $\rho_i = \sum_j e^{-2q(r_{ij}/r_0 - 1)}$, all terms smoothly
cut off at 6 Å. The square root makes the energy genuinely many-body: an atom's bond to one neighbour weakens when it has more
neighbours. From 40 training cells of 8 atoms (lattice spacings 1.85 to 2.35 Å, atoms rattled by 0.06 Å), fit three linear models and test
them on 200 new cells:

1. a **pair model**: energy linear in the radial descriptors $\sum_i G_{ik}$, which is exactly a pair potential expanded in Gaussians;
2. a **many-body model**: adding all products $\sum_i G_{ik}G_{il}$, so the atomic energy is a quadratic function of the local density
   features (an embedded-atom-like form), fitted to **energies only**;
3. the same many-body model fitted to **energies and forces**.

**Plan.** Compute the descriptors and their derivatives with respect to every atomic position, assemble the weighted least-squares problem,
and compare errors.

**Solution.**

```python run
import numpy as np

A_, XI, P_, Q_, R0, RC = 0.0855, 1.224, 10.96, 2.278, 2.556, 6.0       # eV, Angstrom
fcut = lambda r: np.where(r < RC, 0.5 * (np.cos(np.pi * r / RC) + 1), 0.0)
dfcut = lambda r: np.where(r < RC, -0.5 * np.pi / RC * np.sin(np.pi * r / RC), 0.0)

def separations(x, L, nimg=3):
    """Signed separations d[i, j, s] = x_j + s L - x_i over periodic images s; self-pairs masked by r = inf."""
    s = np.arange(-nimg, nimg + 1)
    d = x[None, :, None] - x[:, None, None] + s * L
    r = np.abs(d)
    r[np.arange(len(x)), np.arange(len(x)), nimg] = np.inf
    return d, np.where(np.isfinite(r), r, 2 * RC)                     # masked pairs sit beyond the cutoff

def reference(x, L):
    """'DFT': Gupta-type energy (eV) and forces (eV/A) of a periodic chain."""
    d, r = separations(x, L)
    phi = A_ * np.exp(-P_ * (r / R0 - 1)); g = np.exp(-2 * Q_ * (r / R0 - 1))
    dphi = phi * (-P_ / R0 * fcut(r) + dfcut(r)); dg = g * (-2 * Q_ / R0 * fcut(r) + dfcut(r))
    rho = (g * fcut(r)).sum((1, 2))
    E = 0.5 * (phi * fcut(r)).sum() - XI * np.sqrt(rho).sum()
    t = (0.5 * dphi - 0.5 * XI / np.sqrt(rho)[:, None, None] * dg) * np.sign(d)   # dE/dr_ij times dr/dx_j
    return E, -(t.sum((0, 2)) - t.sum((1, 2)))

MU, ETA = np.linspace(1.5, 5.5, 16), 2.0
IU = np.triu_indices(len(MU))
def features(x, L, many_body=True):
    """Structure features Phi (energy = c . Phi) and force features (forces = Ff @ c)."""
    d, r = separations(x, L)
    e = np.exp(-ETA * (r[..., None] - MU) ** 2)
    G = (e * fcut(r)[..., None]).sum((1, 2))                                    # G[i, k]
    db = e * (-2 * ETA * (r[..., None] - MU) * fcut(r)[..., None] + dfcut(r)[..., None]) * np.sign(d)[..., None]
    n = len(x)
    J = np.transpose(db.sum(2), (0, 2, 1)).copy()                              # J[i, k, m] = dG[i, k]/dx_m
    J[np.arange(n), :, np.arange(n)] -= db.sum((1, 2))
    phi, dphi = [G.sum(0)], [J.sum(0)]
    if many_body:
        dQ = J[:, :, None, :] * G[:, None, :, None] + G[:, :, None, None] * J[:, None, :, :]
        phi.append((G[:, :, None] * G[:, None, :]).sum(0)[IU]); dphi.append(dQ.sum(0)[IU])
    phi = np.concatenate(phi + [[n]])                                          # last feature: a constant per atom
    dphi = np.concatenate(dphi + [np.zeros((1, n))])
    return phi, -dphi.T

rng = np.random.default_rng(1)
def sample(count, N=8):
    data = []
    for _ in range(count):
        a = rng.uniform(1.85, 2.35)
        x = np.arange(N) * a + 0.06 * rng.normal(size=N)
        data.append((x, N * a) + reference(x, N * a))
    return data
train, test = sample(40), sample(200)

def fit(data, many_body, use_forces=True, wE=1.0, wF=0.1):
    rows, rhs = [], []
    for x, L, E, F in data:
        phi, ff = features(x, L, many_body)
        rows.append(wE * phi / len(x)); rhs.append(wE * E / len(x))
        if use_forces:
            rows.extend(wF * ff); rhs.extend(wF * F)
    c, *_ = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)
    return c

for name, mb, uf in [("pair model, energies + forces", False, True), ("many-body, energies only", True, False),
                     ("many-body, energies + forces", True, True)]:
    c = fit(train, mb, uf)
    eE, eF = [], []
    for x, L, E, F in test:
        phi, ff = features(x, L, mb)
        eE.append((phi @ c - E) / len(x)); eF.extend(ff @ c - F)
    print(f"{name:30s} {len(c):3d} parameters | energy MAE {1000 * np.mean(np.abs(eE)):7.3f} meV/atom"
          f" | force RMSE {np.sqrt(np.mean(np.square(eF))):.4f} eV/A")
print(f"spread of test forces: {np.std([f for *_, F in test for f in F]):.2f} eV/A")
```

1. The pair model is wrong by tens of meV/Å in the forces: no pair potential can mimic the square-root embedding over this range of
   densities.
2. The many-body model has 153 parameters but only 40 energies to fit them; fitted to energies alone it is under-determined and barely
   better.
3. Adding the 320 force components makes the same model essentially exact on this problem: about 0.01 meV/atom and 0.002 eV/Å.

**Check.** The force errors fall from about 5% of the force spread to about 0.1%. The improvement from forces is the general lesson; the
near-perfect accuracy is special to this toy, whose reference is itself a simple function of radial densities. Real DFT data have noise,
three dimensions, angles and many elements, and good potentials reach a few meV/atom and a few tens of meV/Å.
:::

## Validating a potential like a physicist

A low test error on random snapshots is necessary but nowhere near sufficient. Test snapshots come from the same distribution as the
training data, while the uses of a potential (a phase transition, a defect, a surface, a hot liquid) probe configurations that may be rare
or absent in it. Physicists validate on **derived properties**, each computed with both the MLIP and the reference method:

| Property | What it probes | How |
|---|---|---|
| **Equation of state** $E(V)$, lattice constant, bulk modulus | uniform compression and expansion | energy of the perfect crystal over a range of volumes; fit a Birch-Murnaghan curve |
| **Elastic constants** | small strains of the cell | second derivatives of $E$ with respect to strain, or stress-strain slopes |
| **Phonons** | second derivatives of $E$ at equilibrium | finite displacements in a supercell (the method of the phonopy code), dynamical matrix, dispersion along high-symmetry paths |
| **Defects and surfaces** | under-coordinated, strained environments | vacancy, interstitial and surface energies; migration barriers by the nudged elastic band method |
| **Molecular dynamics** | the whole sampled PES at temperature | stability over long runs, energy conservation, radial distribution functions, diffusion coefficients, melting point |

**Phonons** are the most sensitive common test. For a crystal with one atom per primitive cell (spacing $a$, mass $M$), displace one atom
by a small $\delta$ in a supercell and read the forces on all atoms. This gives the **force constants** $\Phi_{0n} = -\partial F_n/\partial u_0$, and the
**dynamical matrix**, here a $1\times1$ function of the wavevector $k$,

$$
D(k) = \frac{1}{M}\sum_n \Phi_{0n}\,e^{ikna}, \qquad \omega(k) = \sqrt{D(k)}.
$$

Two physical checks come free: the **acoustic sum rule** $\sum_n\Phi_{0n} = 0$ (translating the whole crystal costs no energy, so
$\omega(0) = 0$), and the long-wavelength slope, which is the speed of sound. The supercell must be larger than the range of the force
constants, or the images of the displaced atom interfere.

**Molecular dynamics** with the **velocity Verlet** integrator,

$$
\mathbf v \leftarrow \mathbf v + \tfrac{\Delta t}{2M}\mathbf F, \qquad \mathbf r \leftarrow \mathbf r + \Delta t\,\mathbf v, \qquad \mathbf F \leftarrow \mathbf F(\mathbf r), \qquad \mathbf v \leftarrow \mathbf v + \tfrac{\Delta t}{2M}\mathbf F,
$$

is time-reversible and symplectic (sci-300 lesson 5), so with a conservative potential the total energy fluctuates but does not drift. A
drift, or atoms flying apart, signals non-conservative forces, a time step too large for the stiffest vibration, or the trajectory wandering
into a region where the potential was never trained, the most common failure of MLIPs.

:::example Equation of state, phonons and a molecular-dynamics run
**Problem.** Validate the many-body potential from the previous example: (1) the equation of state of the perfect chain from 1.6 to 2.8 Å,
including spacings *outside* the training range of 1.85 to 2.35 Å; (2) the phonon dispersion at the equilibrium spacing (2.06 Å) from finite
displacements in a 16-atom supercell, for a copper mass of 63.546 u; (3) energy conservation in a 1,000-step velocity Verlet run at 300 K with
a 1 fs time step. Finally, train a **committee** of five models on bootstrap resamples of the training set and see whether their
disagreement warns about extrapolation.

**Plan.** The block repeats the setup of the previous example so that it runs on its own. Useful conversions: with energies in eV, lengths
in Å and masses in u, the time unit is 10.18 fs and a frequency $\sqrt{D}$ converts to THz by $f = 15.633\sqrt{D}$.

**Solution.**

```python run
import numpy as np

A_, XI, P_, Q_, R0, RC = 0.0855, 1.224, 10.96, 2.278, 2.556, 6.0
fcut = lambda r: np.where(r < RC, 0.5 * (np.cos(np.pi * r / RC) + 1), 0.0)
dfcut = lambda r: np.where(r < RC, -0.5 * np.pi / RC * np.sin(np.pi * r / RC), 0.0)
def separations(x, L, nimg=3):
    s = np.arange(-nimg, nimg + 1)
    d = x[None, :, None] - x[:, None, None] + s * L
    r = np.abs(d); r[np.arange(len(x)), np.arange(len(x)), nimg] = np.inf
    return d, np.where(np.isfinite(r), r, 2 * RC)
def reference(x, L):
    d, r = separations(x, L)
    phi = A_ * np.exp(-P_ * (r / R0 - 1)); g = np.exp(-2 * Q_ * (r / R0 - 1))
    dphi = phi * (-P_ / R0 * fcut(r) + dfcut(r)); dg = g * (-2 * Q_ / R0 * fcut(r) + dfcut(r))
    rho = (g * fcut(r)).sum((1, 2))
    t = (0.5 * dphi - 0.5 * XI / np.sqrt(rho)[:, None, None] * dg) * np.sign(d)
    return 0.5 * (phi * fcut(r)).sum() - XI * np.sqrt(rho).sum(), -(t.sum((0, 2)) - t.sum((1, 2)))
MU, ETA = np.linspace(1.5, 5.5, 16), 2.0
IU = np.triu_indices(len(MU))
def features(x, L):
    d, r = separations(x, L)
    e = np.exp(-ETA * (r[..., None] - MU) ** 2)
    G = (e * fcut(r)[..., None]).sum((1, 2))
    db = e * (-2 * ETA * (r[..., None] - MU) * fcut(r)[..., None] + dfcut(r)[..., None]) * np.sign(d)[..., None]
    n = len(x)
    J = np.transpose(db.sum(2), (0, 2, 1)).copy(); J[np.arange(n), :, np.arange(n)] -= db.sum((1, 2))
    dQ = J[:, :, None, :] * G[:, None, :, None] + G[:, :, None, None] * J[:, None, :, :]
    phi = np.concatenate([G.sum(0), (G[:, :, None] * G[:, None, :]).sum(0)[IU], [n]])
    dphi = np.concatenate([J.sum(0), dQ.sum(0)[IU], np.zeros((1, n))])
    return phi, -dphi.T
rng = np.random.default_rng(1)
train = []
for _ in range(40):
    a = rng.uniform(1.85, 2.35); x = np.arange(8) * a + 0.06 * rng.normal(size=8)
    train.append((x, 8 * a) + reference(x, 8 * a))
def fit(data, wF=0.1):
    rows, rhs = [], []
    for x, L, E, F in data:
        phi, ff = features(x, L)
        rows.append(phi / len(x)); rhs.append(E / len(x)); rows.extend(wF * ff); rhs.extend(wF * F)
    return np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)[0]
c = fit(train)
def mlip(x, L):
    phi, ff = features(x, L)
    return phi @ c, ff @ c

# 1. Equation of state, with a bootstrap committee for uncertainty
committee = [fit([train[i] for i in rng.integers(0, 40, 40)]) for _ in range(5)]
print(" a (A)   reference   MLIP    (meV/atom)  committee spread")
for a in [1.6, 1.8, 1.9, 2.06, 2.2, 2.3, 2.5, 2.8]:
    x = np.arange(8) * a
    e_ref, e_ml = reference(x, 8 * a)[0] / 8, mlip(x, 8 * a)[0] / 8
    spread = np.std([features(x, 8 * a)[0] @ cc / 8 for cc in committee])
    flag = "  <- outside training range" if not 1.85 <= a <= 2.35 else ""
    print(f"{a:5.2f}  {e_ref:9.4f}  {e_ml:9.4f}   {1000 * (e_ml - e_ref):9.2f}   {1000 * spread:9.2f}{flag}")

# 2. Phonons by finite displacements in a 16-atom supercell
M, Ns, a0, delta = 63.546, 16, 2.06, 0.01
def force_constants(model):
    x0, L = np.arange(Ns) * a0, Ns * a0
    Fp = model(x0 + delta * np.eye(Ns)[0], L)[1]; Fm = model(x0 - delta * np.eye(Ns)[0], L)[1]
    return -(Fp - Fm) / (2 * delta)
def frequencies_THz(Phi, k):
    n = np.arange(Ns); n = np.where(n > Ns // 2, n - Ns, n)                 # nearest image of each atom
    D = (Phi[None, :] * np.cos(np.outer(k, n * a0))).sum(1) / M
    return 15.633 * np.sqrt(np.maximum(D, 0))
k = np.linspace(0, np.pi / a0, 6)
Phi_ref, Phi_ml = force_constants(reference), force_constants(mlip)
print("\nk (1/A):     ", k.round(3))
print("ref  f (THz):", frequencies_THz(Phi_ref, k).round(3))
print("MLIP f (THz):", frequencies_THz(Phi_ml, k).round(3))
print(f"acoustic sum rule: reference {Phi_ref.sum():.1e}, MLIP {Phi_ml.sum():.1e} eV/A^2")

# 3. Molecular dynamics: velocity Verlet at 300 K
kB, tu, dt = 8.617e-5, 10.18, 1.0 / 10.18                                     # 1 fs in internal units
x, L = np.arange(Ns) * a0, Ns * a0
v = rng.normal(size=Ns) * np.sqrt(kB * 300 / M); v -= v.mean()
E, F = mlip(x, L); total, err = [], []
for step in range(1000):
    v += 0.5 * dt * F / M; x = x + dt * v; E, F = mlip(x, L); v += 0.5 * dt * F / M
    total.append(E + 0.5 * M * (v**2).sum())
    if step % 100 == 0:
        err.append(abs(E - reference(x, L)[0]) / Ns)
print(f"\nMD: total energy fluctuation {1000 * np.ptp(total) / Ns:.4f} meV/atom over 1 ps;"
      f" MLIP vs reference along the trajectory: max {1000 * max(err):.3f} meV/atom")
```

1. **Equation of state.** Inside the training range the MLIP is within a fraction of a meV/atom of the reference. At 1.6 Å and 2.8 Å, outside
   it, the errors jump to hundreds of meV/atom, and the committee spread jumps with them. Just outside (1.8 Å) the model still holds; at
   2.5 Å it is already off by more than 10 meV/atom: extrapolation degrades gradually, then catastrophically.
2. **Phonons.** The dispersion agrees to better than 0.001 THz across the zone, and both models satisfy the acoustic sum rule.
3. **Molecular dynamics.** The total energy fluctuates by a tiny amount and does not drift, and the MLIP stays accurate along its own
   trajectory.

**Check.** The phonon frequencies rise from zero at $k = 0$ (the sum rule) to a maximum at the zone boundary $\pi/a$, the shape of a chain
with interactions beyond nearest neighbours. The most important line is the equation of state at 1.6 Å: a potential with a superb test
error is badly wrong just outside its data, and strongly compressed configurations are exactly what a shock, a collision cascade or a
high-pressure simulation visits. The committee spread grows by orders of magnitude at the same place, which is the
basis of the on-the-fly learning of lesson 6.
:::

## From a toy to production

The workflow for a real material follows the same steps:

1. **Generate reference data** with DFT (codes such as VASP, Quantum ESPRESSO, CP2K or GPAW): perfect and strained cells, rattled cells,
   snapshots from short ab initio MD at several temperatures, defects, surfaces, and anything the application will visit. Keep the DFT
   settings (functional, k-points, cutoff, smearing) identical across the whole dataset: mixing settings creates inconsistent labels.
2. **Fit** a potential. Linear ACE and MTP models fit in minutes; equivariant networks (NequIP, Allegro, MACE) or descriptor networks
   (DeePMD-kit, n2p2) train on GPUs for hours.
3. **Validate** on held-out data *and* on derived properties, as above, comparing with DFT wherever DFT can still be afforded.
4. **Iterate with active learning**: run MD with the potential, detect configurations where it is uncertain, compute them with DFT, add them,
   refit (lesson 6). The FLARE code and the on-the-fly mode of VASP automate this loop.
5. **Run** the production simulations in LAMMPS or through ASE, typically millions of atom-steps per second per GPU.

A recent development is the **universal** or **foundation** potential: models such as M3GNet, CHGNet and MACE-MP-0, trained on the
relaxation trajectories in the Materials Project (over a million structures covering most of the periodic table). They give reasonable
results for almost any inorganic material out of the box, and **fine-tuning** them on a few hundred DFT calculations of your own system is
often the fastest route to a production-quality potential. They inherit the systematic errors of their training functional (usually PBE,
which typically overestimates lattice constants and underestimates phonon frequencies), so validate them as carefully as any other model.

:::warning Common mistakes
1. **Validating only on test RMSE.** Random snapshots from the training distribution say little about defects, surfaces, compression or melting.
   Always compute the properties you will use the potential for, against DFT.
2. **Training on energies only.** A single energy per structure gives far fewer constraints than $3N$ force components. Fit forces (and
   stresses for cells that change shape), with per-atom energy normalisation and sensible weights.
3. **Non-conservative forces.** Predicting forces directly (not as a gradient) can be faster and is sometimes accurate, but MD with such forces
   can heat up or drift. Check energy conservation in NVE runs.
4. **Inconsistent DFT settings.** Training data from different functionals, pseudopotentials or k-point densities disagree systematically, and the
   model learns the inconsistency as noise.
5. **Too small a supercell for phonons.** Force constants longer than half the supercell wrap around and corrupt the dispersion; converge the
   supercell size, just as with DFT phonons.
6. **Trusting the model outside its data.** Monitor descriptor distances or committee spread during production runs, and stop or retrain
   when they leave the training range.
:::

:::quiz Quick check
- q: "Why does a Behler-Parrinello potential write the energy as a sum of atomic energies?"
  options: ["Because DFT provides atomic energies as labels", "To make the model local, extensive and applicable to systems of any size", "Because neural networks cannot output a single number for a whole structure", "To make the model rotation-invariant"]
  answer: B
  solution: |
    1. DFT gives only total energies, so A is false: the split into atomic energies is learned.
    2. A sum of contributions that each depend on atoms within a cutoff makes the model local and extensive, and lets the same atomic networks be applied to any number of atoms: **B**.
    3. C is false, and D is achieved by the invariant descriptors, not by the sum.
- q: "A linear potential E = c . Phi(R) is fitted to energies and forces. Which statements are true? Select all that apply."
  type: multi
  options: ["The forces are linear in c, so the joint fit is a linear least-squares problem", "The forces are exactly minus the gradient of the model energy, so MD with them conserves energy (up to time-step error)", "Forces add 3N labels per structure, which often constrains many more parameters than energies alone", "Energies should be normalised per atom so that large cells do not dominate the energy term"]
  answer: [A, B, C, D]
  solution: |
    1. A: $\mathbf F = -\mathbf c^\top\partial\boldsymbol\Phi/\partial\mathbf r$ is linear in $\mathbf c$, so stacking energy and force rows gives one least-squares problem.
    2. B: the forces are computed as the exact gradient, so the model is conservative.
    3. C: one structure of $N$ atoms gives 1 energy and $3N$ force components.
    4. D: total energies grow with size, so per-atom normalisation balances structures of different sizes.
    5. All four are correct.
- q: "Phonon frequencies computed from a potential give omega(k = 0) = 0.4 THz for an acoustic branch. What is the most likely problem?"
  options: ["The supercell is too large", "The force constants violate the acoustic sum rule, for example because forces do not sum to zero or the displacement is too large", "The atomic mass is wrong", "The phonons are correct; acoustic branches start at a finite frequency"]
  answer: B
  solution: |
    1. Translating the whole crystal costs no energy, so the force constants must sum to zero and acoustic frequencies must vanish at $k = 0$.
    2. A nonzero value means $\sum_n\Phi_{0n} \ne 0$: forces that do not sum to zero (a non-conservative or non-translation-invariant model), numerical noise, or an anharmonic, too-large displacement: **B**.
    3. A wrong mass (C) rescales all frequencies but cannot make $\omega(0)$ nonzero; D is false; a larger supercell (A) can only help.
- q: "During an MD run with an MLIP, the spread of a committee of models rises sharply. What should you conclude and do?"
  options: ["Nothing: committee spread is noise", "The trajectory has probably entered a region with little training data; compute some of these configurations with DFT, add them and refit", "Reduce the time step, because spread measures integration error", "Switch to a larger cutoff"]
  answer: B
  solution: |
    1. Committee members agree where training data constrain them and disagree where they do not.
    2. A sharp rise signals extrapolation, so the right response is to label those configurations with DFT and retrain, the on-the-fly active learning of lesson 6: **B**.
    3. A ignores the warning; C confuses model uncertainty with integration error; D changes the model without addressing the missing data.
:::

## Exercises

:::exercise [easy] Forces by finite differences
Write `numerical_forces(energy, P, h=1e-5)` that returns the forces $-\partial E/\partial\mathbf r_i$ for positions `P` of shape `(n, 3)` by central
differences. You will use it to check every analytic force you ever write.

```python starter
import numpy as np

def numerical_forces(energy, P, h=1e-5):
    pass
```

```python tests
import numpy as np
def lj(P):
    r = np.linalg.norm(P[:, None] - P[None], axis=-1)
    iu = np.triu_indices(len(P), 1)
    return np.sum(4 * (r[iu]**-12 - r[iu]**-6))
def lj_forces(P):
    d = P[:, None] - P[None]; r = np.linalg.norm(d, axis=-1); np.fill_diagonal(r, np.inf)
    return ((24 * (2 * r**-12 - r**-6) / r**2)[..., None] * d).sum(1)
P = np.array([[0, 0, 0], [1.1, 0, 0], [0.4, 1.0, 0], [0.5, 0.3, 0.95]])
F = numerical_forces(lj, P)
assert F.shape == (4, 3)
assert np.allclose(F, lj_forces(P), atol=1e-5)
assert np.allclose(F.sum(0), 0, atol=1e-6), "forces from a translation-invariant energy sum to zero"
```

:::solution
```python
import numpy as np

def numerical_forces(energy, P, h=1e-5):
    P = np.asarray(P, float)
    F = np.zeros_like(P)
    for i in range(P.shape[0]):
        for a in range(P.shape[1]):
            Pp, Pm = P.copy(), P.copy()
            Pp[i, a] += h; Pm[i, a] -= h
            F[i, a] = -(energy(Pp) - energy(Pm)) / (2 * h)
    return F
```
Central differences have error $O(h^2)$, so $h = 10^{-5}$ in Å gives forces accurate to about $10^{-8}$ before rounding error takes over. The cost is
$6N$ energy evaluations, far too slow for MD but perfect as a test of analytic or automatically differentiated forces.
:::
:::

:::exercise [easy] Radial symmetry functions
Write `g2(P, i, etas, rs, rc)` returning the vector of radial symmetry functions $G_i^2 = \sum_{j\ne i} e^{-\eta(r_{ij} - r_s)^2}f_c(r_{ij})$ of atom `i`,
one entry for each pair `(etas[k], rs[k])`, with the cosine cutoff.

```python starter
import numpy as np

def g2(P, i, etas, rs, rc):
    pass
```

```python tests
import numpy as np
from scipy.spatial.transform import Rotation
rng = np.random.default_rng(0)
P = rng.uniform(0, 4, size=(10, 3))
etas, rs = np.array([0.5, 1.0, 4.0]), np.array([1.0, 2.0, 2.5])
G = g2(P, 3, etas, rs, 3.5)
assert G.shape == (3,)
R = Rotation.random(random_state=1).as_matrix()
assert np.allclose(g2(P @ R.T - 2.0, 3, etas, rs, 3.5), G)
perm = np.r_[3, np.arange(3), np.arange(4, 10)]
assert np.allclose(g2(P[perm], 0, etas, rs, 3.5), G), "relabelling the neighbours must not matter"
far = np.vstack([P, [[100, 100, 100]]])
assert np.allclose(g2(far, 3, etas, rs, 3.5), G), "atoms beyond the cutoff contribute nothing"
pair = np.array([[0, 0, 0], [1.5, 0, 0.0]])
fc = 0.5 * (np.cos(np.pi * 1.5 / 3.5) + 1)
assert np.isclose(g2(pair, 0, [1.0], [1.0], 3.5)[0], np.exp(-0.25) * fc)
```

:::solution
```python
import numpy as np

def g2(P, i, etas, rs, rc):
    P = np.asarray(P, float)
    r = np.linalg.norm(P - P[i], axis=1)
    r = np.delete(r, i)
    fc = np.where(r < rc, 0.5 * (np.cos(np.pi * r / rc) + 1), 0.0)
    etas, rs = np.asarray(etas, float), np.asarray(rs, float)
    return (np.exp(-etas[:, None] * (r[None, :] - rs[:, None]) ** 2) * fc[None, :]).sum(1)
```
Distances make it invariant to rotations and translations; summing over neighbours makes it invariant to their order; the cutoff makes it
local. Each $(\eta, r_s)$ pair is a soft count of neighbours in a shell around $r_s$ of width about $1/\sqrt\eta$.
:::
:::

:::exercise [medium] Angular symmetry functions
Write `g4(P, i, eta, zeta, lam, rc)` for the angular function defined in the lesson (sum over unordered neighbour pairs $j < k$ of atom $i$, with all
three cutoff factors). Check that it is invariant and that it distinguishes a bent from a linear triatomic with the same bond lengths.

```python starter
import numpy as np

def g4(P, i, eta, zeta, lam, rc):
    pass
```

```python tests
import numpy as np
from scipy.spatial.transform import Rotation
bent = np.array([[0.0, 0, 0], [0.96, 0, 0], [-0.24, 0.93, 0]])
lin = np.array([[0.0, 0, 0], [0.96, 0, 0], [-0.96, 0, 0]])
v_b, v_l = g4(bent, 0, 0.1, 1, 1, 4.0), g4(lin, 0, 0.1, 1, 1, 4.0)
assert v_l < 1e-12, "lambda = +1 suppresses angles near 180 degrees (1 + cos = 0)"
assert v_b > 0.1
assert g4(lin, 0, 0.1, 1, -1, 4.0) > g4(bent, 0, 0.1, 1, -1, 4.0), "lambda = -1 favours angles near 180 degrees"
rng = np.random.default_rng(3)
P = rng.uniform(0, 3, size=(7, 3))
R = Rotation.random(random_state=4).as_matrix()
assert np.isclose(g4(P @ R.T + 1, 2, 0.2, 2, 1, 3.0), g4(P, 2, 0.2, 2, 1, 3.0))
p = np.array([2, 0, 1, 3, 4, 5, 6])
assert np.isclose(g4(P[p], 0, 0.2, 2, 1, 3.0), g4(P, 2, 0.2, 2, 1, 3.0))
```

:::hint
Collect the neighbours within the cutoff, then loop over pairs `(j, k)` with `j < k`. The angle at atom `i` uses the vectors $\mathbf r_j - \mathbf r_i$ and
$\mathbf r_k - \mathbf r_i$; the third cutoff factor uses $r_{jk}$.
:::

:::solution
```python
import numpy as np

def g4(P, i, eta, zeta, lam, rc):
    P = np.asarray(P, float)
    fc = lambda r: 0.5 * (np.cos(np.pi * r / rc) + 1) if r < rc else 0.0
    d = P - P[i]
    r = np.linalg.norm(d, axis=1)
    nb = [j for j in range(len(P)) if j != i and r[j] < rc]
    total = 0.0
    for a in range(len(nb)):
        for b in range(a + 1, len(nb)):
            j, k = nb[a], nb[b]
            cos = d[j] @ d[k] / (r[j] * r[k])
            rjk = np.linalg.norm(P[j] - P[k])
            total += (1 + lam * cos) ** zeta * np.exp(-eta * (r[j]**2 + r[k]**2 + rjk**2)) * fc(r[j]) * fc(r[k]) * fc(rjk)
    return 2 ** (1 - zeta) * total
```
The factor $(1 + \lambda\cos\theta)^\zeta$ is a soft angular histogram centred at $0$ ($\lambda = 1$) or $\pi$ ($\lambda = -1$), sharper for larger $\zeta$; the prefactor
$2^{1-\zeta}$ keeps its maximum at 2. Three-body information like this is what separates a bent water molecule from a linear one with identical
bond lengths, which no radial descriptor can do.
:::
:::

:::exercise [medium] Weighted energy and force fitting
Write `fit_energy_force(Phi_E, E, n_atoms, Phi_F, F, wE, wF, lam=0.0)` that returns the coefficients minimising
$\sum_s w_E^2((\Phi_{E,s}\cdot\mathbf c - E_s)/N_s)^2 + \sum w_F^2(\Phi_F\mathbf c - F)^2 + \lambda\lVert\mathbf c\rVert^2$. `Phi_E` has one row per structure,
`Phi_F` one row per force component. Solve it as an augmented least-squares problem.

```python starter
import numpy as np

def fit_energy_force(Phi_E, E, n_atoms, Phi_F, F, wE, wF, lam=0.0):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
p, S = 12, 5
c_true = rng.normal(size=p)
n_atoms = rng.integers(4, 20, size=S)
Phi_E = rng.normal(size=(S, p)) * n_atoms[:, None]
Phi_F = rng.normal(size=(60, p))
E, F = Phi_E @ c_true, Phi_F @ c_true
c = fit_energy_force(Phi_E, E, n_atoms, Phi_F, F, 1.0, 0.1)
assert np.allclose(c, c_true), "noise-free data must be fitted exactly"
c_E = fit_energy_force(Phi_E, E, n_atoms, Phi_F[:0], F[:0], 1.0, 0.1)
assert not np.allclose(c_E, c_true), "5 energies cannot determine 12 coefficients"
c_r = fit_energy_force(Phi_E, E, n_atoms, Phi_F, F + 0.5 * rng.normal(size=60), 1.0, 0.1, lam=10.0)
assert np.linalg.norm(c_r) < np.linalg.norm(fit_energy_force(Phi_E, E, n_atoms, Phi_F, F + 0.5 * rng.normal(size=60), 1.0, 0.1))
```

:::hint
Stack the rows $w_E\Phi_{E,s}/N_s$ and $w_F\Phi_F$, with right-hand sides $w_EE_s/N_s$ and $w_FF$. Ridge regularisation is $\sqrt\lambda\,I$ appended as extra rows
with zero right-hand side.
:::

:::solution
```python
import numpy as np

def fit_energy_force(Phi_E, E, n_atoms, Phi_F, F, wE, wF, lam=0.0):
    Phi_E, Phi_F = np.asarray(Phi_E, float), np.asarray(Phi_F, float)
    n = np.asarray(n_atoms, float)[:, None]
    p = Phi_E.shape[1]
    A = np.vstack([wE * Phi_E / n, wF * Phi_F.reshape(-1, p), np.sqrt(lam) * np.eye(p)])
    b = np.concatenate([wE * np.asarray(E, float) / n[:, 0], wF * np.asarray(F, float).ravel(), np.zeros(p)])
    c, *_ = np.linalg.lstsq(A, b, rcond=None)
    return c
```
Weighted least squares is ordinary least squares on scaled rows, and ridge is ordinary least squares with $p$ extra rows. Using `lstsq`
(QR or SVD inside) rather than the normal equations avoids squaring the condition number (sci-300 lesson 6), which matters because energy and
force rows can differ in scale by orders of magnitude.
:::
:::

:::exercise [hard] Phonons of a chain from force constants
Write `force_constants(force_fn, n_cells, a, delta)` that, for a monatomic periodic chain of `n_cells` atoms at spacing `a`, displaces atom 0 by
$\pm$`delta`, calls `force_fn(x, L)` (returning the forces on all atoms) and returns $\Phi_{0n} = -\partial F_n/\partial u_0$ by central differences.
Then write `dispersion(Phi, a, mass, k)` returning the angular frequencies $\omega(k) = \sqrt{D(k)}$, using the nearest periodic image of each atom
(atom $n$ sits at $na$ for $n \le N/2$ and at $(n - N)a$ otherwise). The tests use a nearest-neighbour spring chain, whose exact answer is
$\omega = 2\sqrt{K/M}\,|\sin(ka/2)|$.

```python starter
import numpy as np

def force_constants(force_fn, n_cells, a, delta=1e-3):
    pass

def dispersion(Phi, a, mass, k):
    pass
```

```python tests
import numpy as np
K, M, a = 3.0, 2.0, 1.5
def springs(x, L):
    right = np.roll(x, -1) - x; right[-1] += L        # stretch of each spring
    t = K * (right - a)
    return t - np.roll(t, 1)
Phi = force_constants(springs, 10, a)
assert Phi.shape == (10,)
assert np.isclose(Phi[0], 2 * K) and np.isclose(Phi[1], -K) and np.isclose(Phi[-1], -K)
assert abs(Phi.sum()) < 1e-8, "acoustic sum rule"
k = np.linspace(-np.pi / a, np.pi / a, 41)
assert np.allclose(dispersion(Phi, a, M, k), 2 * np.sqrt(K / M) * np.abs(np.sin(k * a / 2)), atol=1e-6)
def springs2(x, L):                                    # add second-neighbour springs K2
    f = springs(x, L)
    s2 = np.roll(x, -2) - x; s2[-2:] += L
    t2 = 0.5 * (s2 - 2 * a)
    return f + t2 - np.roll(t2, 2)
w = dispersion(force_constants(springs2, 10, a), a, M, k)
exact = np.sqrt((2 * K * (1 - np.cos(k * a)) + 2 * 0.5 * (1 - np.cos(2 * k * a))) / M)
assert np.allclose(w, exact, atol=1e-6)
```

:::hint
Build the equilibrium positions `x0 = arange(N) * a` with `L = N * a`. Since the chain is symmetric about atom 0, $D(k) = \frac1M\sum_n\Phi_{0n}\cos(k x_n)$
with $x_n$ the nearest-image position; take the square root of `max(D, 0)`.
:::

:::solution
```python
import numpy as np

def force_constants(force_fn, n_cells, a, delta=1e-3):
    x0 = np.arange(n_cells) * a
    L = n_cells * a
    e0 = np.zeros(n_cells); e0[0] = delta
    return -(np.asarray(force_fn(x0 + e0, L)) - np.asarray(force_fn(x0 - e0, L))) / (2 * delta)

def dispersion(Phi, a, mass, k):
    N = len(Phi)
    n = np.arange(N)
    xn = np.where(n <= N // 2, n, n - N) * a
    D = (np.asarray(Phi)[None, :] * np.cos(np.outer(np.atleast_1d(k), xn))).sum(1) / mass
    return np.sqrt(np.maximum(D, 0.0))
```
For a nearest-neighbour chain $\Phi_{00} = 2K$ and $\Phi_{0,\pm1} = -K$, giving $D = \frac{2K}{M}(1 - \cos ka) = \frac{4K}{M}\sin^2\frac{ka}{2}$. The finite-displacement method is
exactly what phonopy does in three dimensions, with a $3\times3$ block per atom pair and one dynamical matrix per wavevector. Because the springs are
harmonic, central differences are exact here; for a real potential, a displacement of about 0.01 Å balances anharmonicity against noise.
:::
:::

:::exercise [hard] Velocity Verlet and energy conservation
Write `velocity_verlet(x, v, force_fn, energy_fn, mass, dt, n_steps)` returning arrays of positions, velocities and total energies after each step.
The tests run a periodic harmonic chain and check that (1) the total energy is conserved to second order in the time step (halving `dt` reduces the
fluctuation about four times), (2) the integrator is time-reversible: running forward, flipping the velocities and running again returns to the
start.

```python starter
import numpy as np

def velocity_verlet(x, v, force_fn, energy_fn, mass, dt, n_steps):
    # return xs (n_steps, N), vs (n_steps, N), etot (n_steps,)
    pass
```

```python tests
import numpy as np
K, M, a, N = 3.0, 2.0, 1.0, 8
def U(x):
    s = np.roll(x, -1) - x; s[-1] += N * a
    return 0.5 * K * np.sum((s - a) ** 2)
def F(x):
    s = np.roll(x, -1) - x; s[-1] += N * a
    t = K * (s - a)
    return t - np.roll(t, 1)
rng = np.random.default_rng(0)
x0 = np.arange(N) * a + 0.1 * rng.normal(size=N)
v0 = rng.normal(size=N); v0 -= v0.mean()
_, _, e1 = velocity_verlet(x0, v0, F, U, M, 0.05, 400)
_, _, e2 = velocity_verlet(x0, v0, F, U, M, 0.025, 800)
f1, f2 = np.ptp(e1), np.ptp(e2)
assert f1 < 1e-2 * e1.mean(), "energy should be well conserved"
assert 3.0 < f1 / f2 < 5.0, f"fluctuation should scale as dt^2 (ratio {f1 / f2:.2f})"
xs, vs, _ = velocity_verlet(x0, v0, F, U, M, 0.05, 300)
xb, vb, _ = velocity_verlet(xs[-1], -vs[-1], F, U, M, 0.05, 300)
assert np.allclose(xb[-1], x0, atol=1e-9) and np.allclose(vb[-1], -v0, atol=1e-9), "Verlet is time-reversible"
```

:::hint
Keep the force from the end of one step for the start of the next, so each step costs one force evaluation. Total energy is
`energy_fn(x) + 0.5 * mass * sum(v**2)`.
:::

:::solution
```python
import numpy as np

def velocity_verlet(x, v, force_fn, energy_fn, mass, dt, n_steps):
    x, v = np.array(x, float), np.array(v, float)
    f = force_fn(x)
    xs, vs, etot = [], [], []
    for _ in range(n_steps):
        v = v + 0.5 * dt * f / mass
        x = x + dt * v
        f = force_fn(x)
        v = v + 0.5 * dt * f / mass
        xs.append(x.copy()); vs.append(v.copy())
        etot.append(energy_fn(x) + 0.5 * mass * np.sum(v**2))
    return np.array(xs), np.array(vs), np.array(etot)
```
Velocity Verlet is symplectic: it exactly conserves a "shadow" energy that differs from the true one by $O(\Delta t^2)$, so the true energy oscillates
with an amplitude proportional to $\Delta t^2$ but never drifts. Each half-kick and drift is reversible, so the whole step is. If an MD run with an
MLIP drifts while this test passes, the problem is the potential (non-conservative or extrapolating forces), not the integrator.
:::
:::

:::summary
- An MLIP models the Born-Oppenheimer **potential energy surface**; forces and stresses are its derivatives, and it must be invariant, smooth,
  local, extensive and **conservative**.
- The **Behler-Parrinello** form writes the energy as a sum of atomic energies of local environments, described by invariant descriptors:
  **symmetry functions** (radial $G^2$, angular $G^4$), **SOAP**, or the complete, body-ordered **ACE** basis; equivariant networks learn the
  description instead.
- Forces follow from energies by the chain rule; for models linear in their parameters, fitting **energies and forces** together is one weighted
  least-squares problem, and forces supply $3N$ labels per structure.
- Validate on **derived properties** against DFT: equation of state, elastic constants, **phonons** (finite displacements, acoustic sum rule),
  defects, and **MD** stability and energy conservation with velocity Verlet.
- Potentials fail outside their data; a **committee** of models flags it, and active learning (lesson 6) fixes it. **Universal potentials**
  trained on large databases are good starting points for fine-tuning.
:::
