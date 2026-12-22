---
title: "Graph neural networks for molecules and materials"
minutes: 130
objectives:
  - "Turn molecules and periodic crystals into graphs with cutoffs, radial basis features and periodic images"
  - "State the message-passing framework and explain why it is invariant to permutations, rotations and translations"
  - "Implement a small continuous-filter message-passing network with backpropagation in NumPy, and verify its gradients"
  - "Explain what message passing cannot see (receptive field, the Weisfeiler-Leman limit, angles, long range) and how modern architectures respond"
---

A materials database holds the computed properties of a hundred thousand crystals, each with a different number of atoms, a different
unit cell and a different arrangement. A chemistry database holds a hundred thousand small molecules. You want one model that reads *any*
of them and predicts a property, that gives the same answer however the atoms are numbered and however the structure is rotated, whose
predictions for a big system are a sum of sensible local pieces, and that can learn from data what "sensible" means rather than relying on
hand-made descriptors. The structure that fits all of these demands is a **graph** with atoms as nodes and nearby pairs as edges, and the
model is a **graph neural network**. This lesson builds one from scratch, trains it on molecular energies, and is honest about where it
beats a simple physical baseline and where it does not.

## Atoms as graphs

A **graph** $\mathcal G = (V, E)$ has nodes $V$ and edges $E \subseteq V \times V$. For an atomistic system:

* **Nodes** are atoms, with **node features** $h_i^{(0)}$, usually a learned **embedding** of the element (a lookup table row per element,
  like word embeddings) and sometimes extra information such as charge or spin.
* **Edges** connect atoms closer than a **cutoff radius** $r_c$ (typically 4 to 6 Å), with **edge features** computed from the distance
  $r_{ij}$, and in equivariant models from the direction $\hat{\mathbf r}_{ij}$ as well.

Chemical bonds are *not* used as edges in most modern models: bonding is ambiguous in metals, transition states and solids, and the
distance cutoff lets the network learn what matters. A raw distance is a poor input for a neural network, so it is expanded in a
**radial basis**, for example Gaussians $e_k(r) = \exp(-\gamma(r - \mu_k)^2)$ on a grid of centres $\mu_k$ (the choice in SchNet) or
$\sin(k\pi r/r_c)/r$ (Bessel functions, in DimeNet), and multiplied by a smooth **cutoff function** such as

$$
f_c(r) = \tfrac12\Big(\cos\frac{\pi r}{r_c} + 1\Big) \quad (r < r_c), \qquad f_c(r) = 0 \quad (r \ge r_c).
$$

The cutoff function goes to zero *with zero slope* at $r_c$. Without it, an atom crossing the cutoff sphere would make the energy jump, and
the forces, its derivatives, would contain spikes: fatal for molecular dynamics.

**Crystals** add periodicity. A crystal is a unit cell with lattice vectors $\mathbf a_1, \mathbf a_2, \mathbf a_3$ (rows of a cell matrix) and atoms
at positions inside it; the infinite crystal repeats the cell at every lattice translation $\mathbf T = n_1\mathbf a_1 + n_2\mathbf a_2 + n_3\mathbf a_3$.
The graph of a crystal has one node per atom *in the cell*, and an edge from $i$ to every periodic **image** of $j$ (including images of $i$
itself) within the cutoff. The result is a **multigraph**: there can be several edges between the same two nodes, each with its own lattice
shift, and an atom alone in its cell has edges to its own images. To find the images, you must search enough cells in each direction: the
number is the cutoff divided by the spacing between opposite faces of the cell, $V/|\mathbf a_j \times \mathbf a_k|$.

:::example Coordination shells of three crystals
**Problem.** Build periodic neighbour lists for face-centred cubic (fcc) and body-centred cubic (bcc) metals with cubic lattice constant
$a = 1$, using their one-atom primitive cells, and for rock-salt NaCl ($a = 5.64$ Å, a two-atom primitive cell). Check the nearest-neighbour
counts and distances against textbook values: 12 at $a/\sqrt2$, 8 at $a\sqrt3/2$, and 6 at $a/2$.

**Plan.** For each lattice shift in a box large enough to cover the cutoff, compute every vector from atom $i$ to the image of atom $j$, and
keep pairs shorter than the cutoff (excluding an atom's zero-shift self).

**Solution.**

```python run
import numpy as np
import itertools
from collections import Counter

def neighbour_list(cell, frac, cutoff):
    """Edges (i, j, lattice shift, distance) of a periodic structure. Rows of `cell` are lattice vectors."""
    cell = np.asarray(cell, float)
    pos = np.asarray(frac, float) @ cell
    vol = abs(np.linalg.det(cell))
    widths = [vol / np.linalg.norm(np.cross(cell[(k + 1) % 3], cell[(k + 2) % 3])) for k in range(3)]
    nmax = [int(np.ceil(cutoff / w)) for w in widths]
    edges = []
    for shift in itertools.product(*[range(-m, m + 1) for m in nmax]):
        d = pos[None, :, :] + np.array(shift) @ cell - pos[:, None, :]
        r = np.linalg.norm(d, axis=-1)
        for i, j in zip(*np.where((r < cutoff) & (r > 1e-8))):
            edges.append((int(i), int(j), shift, float(r[i, j])))
    return edges

fcc = np.array([[0, .5, .5], [.5, 0, .5], [.5, .5, 0]])          # primitive cell, a = 1
bcc = 0.5 * np.array([[-1, 1, 1], [1, -1, 1], [1, 1, -1]])
for name, cell, frac, rc in [("fcc", fcc, [[0, 0, 0]], 0.75), ("bcc", bcc, [[0, 0, 0]], 0.9),
                             ("NaCl", 5.64 * fcc, [[0, 0, 0], [.5, .5, .5]], 3.0)]:
    e = neighbour_list(cell, frac, rc)
    per_atom = Counter(i for i, *_ in e)
    print(f"{name:5s}: neighbours per atom {dict(per_atom)}, distances {sorted({round(x[3], 4) for x in e})}")
print("fcc expected 12 at", round(1 / np.sqrt(2), 4), "| bcc expected 8 at", round(np.sqrt(3) / 2, 4), "| NaCl expected 6 at 2.82")
```

1. The fcc and bcc cells contain one atom, so all 12 or 8 edges join atom 0 to images of itself.
2. In NaCl each ion has six neighbours of the other species at half the cubic lattice constant.

**Check.** All three match. A common bug is searching only shifts $-1, 0, 1$: for a small or strongly sheared cell and a cutoff of 5 Å
you need more, which is why the code computes `nmax` from the face spacings.
:::

## Message passing

Almost every graph neural network for atoms fits the **message-passing neural network** (MPNN) framework. For $t = 0, \dots, L - 1$,

$$
\mathbf m_i^{(t)} = \sum_{j \in \mathcal N(i)} M_t\big(h_i^{(t)}, h_j^{(t)}, \mathbf e_{ij}\big), \qquad
h_i^{(t+1)} = U_t\big(h_i^{(t)}, \mathbf m_i^{(t)}\big),
$$

and then a **readout** produces the output, for an energy $E = \sum_i \phi\big(h_i^{(L)}\big)$. Here $\mathcal N(i)$ is the set of neighbours of
$i$, $\mathbf e_{ij}$ the edge features, $M_t$ the **message function** and $U_t$ the **update function**, both small neural networks with
weights shared by all atoms and edges.

Check the symmetries against lesson 2:

* **Permutations.** Messages are summed over neighbours and the weights are shared, so relabelling atoms relabels the $h_i$: the layers are
  permutation-equivariant and the summed readout is invariant.
* **Rotations and translations.** If the edge features depend only on distances, every quantity is invariant.
* **Locality and extensivity.** After $L$ layers, $h_i$ depends only on atoms within $L r_c$ of atom $i$: its **receptive field**. The
  energy is a sum of local terms, so it is extensive and a model trained on small cells can be applied to large ones.

Two influential designs are special cases.

**SchNet** uses **continuous-filter convolutions**: the message is the neighbour's features multiplied elementwise by a filter generated from
the distance, $\mathbf m_i = \sum_j W(r_{ij}) \odot h_j$, with $W(r) = \text{MLP}(\mathbf e(r))\,f_c(r)$. It generalises a CNN, whose filters are
indexed by discrete grid offsets, to atoms at arbitrary positions.

**CGCNN** (the crystal graph convolutional neural network) uses a gated message built from the concatenation $\mathbf z_{ij} = [h_i, h_j,
\mathbf e_{ij}]$: $\mathbf m_i = \sum_j \sigma(W_f\mathbf z_{ij} + b_f) \odot g(W_s\mathbf z_{ij} + b_s)$, where $\sigma$ is a sigmoid gate and $g$ a
softplus. It was among the first models to predict formation energies and band gaps of crystals directly from their structure.

We will implement a SchNet-like network, simplified so that you can follow every gradient:

$$
W^{(t)}_{ij} = f_c(r_{ij})\,\mathbf e(r_{ij})^\top A^{(t)}, \qquad
\mathbf m_i^{(t)} = \sum_{j \ne i} W^{(t)}_{ij} \odot h_j^{(t)}, \qquad
h_i^{(t+1)} = h_i^{(t)} + \tanh\big(B^{(t)\top}\mathbf m_i^{(t)}\big),
$$

with element embeddings $h_i^{(0)} = \text{Emb}[Z_i]$ and readout $E = \sum_i \mathbf w^\top h_i^{(L)}$. The update is a **residual
connection** (ai-300 lesson 4), which keeps deep stacks trainable.

## Backpropagation through a graph

Training needs the gradient of the loss with respect to every weight. A framework such as PyTorch does this automatically, but doing it
once by hand shows exactly how gradients flow along edges. Write $\mathbf u_i = \tanh(B^\top\mathbf m_i)$ for one layer, and suppose the
gradient $\bar h_i' = \partial\mathcal L/\partial h_i^{(t+1)}$ has arrived from above. Then, layer by layer (the bar denotes
$\partial\mathcal L/\partial(\cdot)$):

1. Through the tanh: $\bar{\mathbf p}_i = \bar h_i' \odot (1 - \mathbf u_i^2)$, where $\mathbf p_i = B^\top\mathbf m_i$ is the pre-activation.
2. The update weights: $\bar B = \sum_i \mathbf m_i\bar{\mathbf p}_i^\top$, and $\bar{\mathbf m}_i = B\,\bar{\mathbf p}_i$.
3. The filters: $\bar W_{ij} = \bar{\mathbf m}_i \odot h_j$, and since $W_{ij} = A^\top\mathbf g_{ij}$ with $\mathbf g_{ij} = f_c(r_{ij})\mathbf e(r_{ij})$,
   $\bar A = \sum_{ij}\mathbf g_{ij}\bar W_{ij}^\top$.
4. The incoming features receive two contributions, the residual path and every message they were sent in:
   $\bar h_j = \bar h_j' + \sum_i W_{ij} \odot \bar{\mathbf m}_i$.

Step 4 is the graph-specific part: a node's gradient is a sum over the nodes it sent messages to, which is message passing run backwards
along the edges. Finally the embedding table gets $\bar h^{(0)}_i$ added to the row of element $Z_i$. Always **check gradients** against
finite differences before training (ai-300 lesson 2):

```python run
import numpy as np

rng = np.random.default_rng(0)
S, n, K, d, L = 4, 5, 8, 6, 2                      # structures, atoms, basis size, features, layers
rc, mu = 3.0, np.linspace(0.8, 3.0, 8)
Z = rng.integers(0, 2, size=(S, n))
R = rng.uniform(0, 2.5, size=(S, n, 3))
y = rng.normal(size=S)

def edge_features(R):                                # g_ij = f_c(r_ij) e(r_ij), zero on the diagonal
    r = np.linalg.norm(R[:, :, None] - R[:, None], axis=-1)
    fc = 0.5 * (np.cos(np.pi * r / rc) + 1) * (r < rc)
    fc[:, np.arange(r.shape[1]), np.arange(r.shape[1])] = 0
    return np.exp(-(r[..., None] - mu) ** 2 / (2 * 0.15**2)) * fc[..., None]

def init(seed):
    r = np.random.default_rng(seed)
    p = {"emb": 0.5 * r.normal(size=(2, d)), "w": 0.1 * r.normal(size=d)}
    for l in range(L):
        p[f"A{l}"] = 0.3 * r.normal(size=(K, d)); p[f"B{l}"] = r.normal(size=(d, d)) / np.sqrt(d)
    return p

def forward(p, Z, G):
    H, cache = p["emb"][Z], []
    for l in range(L):
        W = G @ p[f"A{l}"]                           # (S, n, n, d) distance-dependent filters
        M = np.einsum("sijd,sjd->sid", W, H)        # messages
        U = np.tanh(M @ p[f"B{l}"])
        cache.append((H, W, M, U)); H = H + U
    return (H @ p["w"]).sum(1), H, cache

def loss_and_grad(p, Z, G, y):
    E, H, cache = forward(p, Z, G)
    res = E - y
    g = {k: np.zeros_like(v) for k, v in p.items()}
    dE = 2 * res / len(y)
    g["w"] = np.einsum("s,sid->d", dE, H)
    dH = dE[:, None, None] * p["w"]
    for l in reversed(range(L)):
        Hin, W, M, U = cache[l]
        dP = dH * (1 - U**2)                                  # step 1
        g[f"B{l}"] = np.einsum("sid,sie->de", M, dP)          # step 2
        dM = dP @ p[f"B{l}"].T
        dW = np.einsum("sid,sjd->sijd", dM, Hin)              # step 3
        g[f"A{l}"] = np.einsum("sijk,sijd->kd", G, dW)
        dH = dH + np.einsum("sijd,sid->sjd", W, dM)           # step 4: residual + messages sent
    np.add.at(g["emb"], Z, dH)
    return np.mean(res**2), g

G = edge_features(R)
p = init(1)
loss, g = loss_and_grad(p, Z, G, y)
for name in ["emb", "A0", "B1", "w"]:
    idx = tuple(int(rng.integers(0, s)) for s in p[name].shape)
    q = {k: v.copy() for k, v in p.items()}; q[name][idx] += 1e-6
    q2 = {k: v.copy() for k, v in p.items()}; q2[name][idx] -= 1e-6
    numeric = (loss_and_grad(q, Z, G, y)[0] - loss_and_grad(q2, Z, G, y)[0]) / 2e-6
    print(f"{name:4s}{str(idx):10s} backprop {g[name][idx]: .8f}   finite difference {numeric: .8f}")
perm = rng.permutation(n)
print("energy invariant to atom order:", np.allclose(forward(p, Z[:, perm], edge_features(R[:, perm]))[0], forward(p, Z, G)[0]))
```

The analytic and numerical gradients agree to about eight digits, and permuting the atoms leaves the predicted energies unchanged.

:::example Does message passing beat a pair potential?
**Problem.** Clusters of six atoms of two elements have energies from a reference model with species-dependent Morse pair terms *and* an
embedded-atom many-body term $-c\sum_i (1 + Z_i/2)\sqrt{\rho_i}$, where $\rho_i = \sum_j e^{-2(r_{ij} - 1)}$ is a local density, the form used for
metals. With 800 training and 400 test clusters, compare (a) a **composition baseline** (an energy per atom of each element), (b) a
**pair model** linear in radial basis functions for each pair of species, and (c) the three-layer message-passing network.

**Plan.** Fit the per-element reference energies by least squares and subtract them from every target, so that the other models learn only
the structure-dependent part; this is standard practice and makes training far better conditioned. Then fit the pair model by least squares
and train the network with Adam on mini-batches of 64.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
n_atoms, rc, K, d, L = 6, 3.0, 16, 16, 3
morse = {(0, 0): (1.0, 1.2), (0, 1): (1.5, 1.1), (1, 1): (0.7, 1.4)}      # (well depth, equilibrium distance)

def reference_energy(Zs, R):
    r = np.linalg.norm(R[:, None] - R[None], axis=-1)
    E, rho = 0.0, np.zeros(len(Zs))
    for i in range(len(Zs)):
        for j in range(i + 1, len(Zs)):
            De, re = morse[tuple(sorted((Zs[i], Zs[j])))]
            E += De * ((1 - np.exp(-1.6 * (r[i, j] - re))) ** 2 - 1)
            rho[i] += np.exp(-2 * (r[i, j] - 1)); rho[j] += np.exp(-2 * (r[i, j] - 1))
    return E - 3.0 * np.sum(np.sqrt(rho) * (1 + 0.5 * Zs))      # many-body embedding term

def make(count):
    Zs, Rs = [], []
    while len(Zs) < count:
        R = rng.uniform(0, 2.4, size=(n_atoms, 3))
        if (np.linalg.norm(R[:, None] - R[None], axis=-1) + 9 * np.eye(n_atoms)).min() > 0.9:
            Zs.append(rng.integers(0, 2, n_atoms)); Rs.append(R)
    Zs, Rs = np.array(Zs), np.array(Rs)
    return Zs, Rs, np.array([reference_energy(z, r) for z, r in zip(Zs, Rs)])

Ztr, Rtr, ytr = make(800)
Zte, Rte, yte = make(400)
mu = np.linspace(0.8, rc, K)
def edge_features(R):
    r = np.linalg.norm(R[:, :, None] - R[:, None], axis=-1)
    fc = 0.5 * (np.cos(np.pi * r / rc) + 1) * (r < rc)
    fc[:, np.arange(n_atoms), np.arange(n_atoms)] = 0
    return np.exp(-(r[..., None] - mu) ** 2 / (2 * 0.15**2)) * fc[..., None]
Gtr, Gte = edge_features(Rtr), edge_features(Rte)

# (a) composition baseline
counts = lambda Z: np.stack([(Z == 0).sum(1), (Z == 1).sum(1)], 1).astype(float)
e_ref, *_ = np.linalg.lstsq(counts(Ztr), ytr, rcond=None)
rtr, rte = ytr - counts(Ztr) @ e_ref, yte - counts(Zte) @ e_ref
print(f"spread of energies {ytr.std():.2f} | (a) composition baseline MAE {np.abs(rte).mean():.3f}")

# (b) pair model: radial basis summed separately for each pair of species
def pair_features(Z, G):
    cols = []
    for a, b in [(0, 0), (0, 1), (1, 1)]:
        m = ((Z[:, :, None] == a) & (Z[:, None, :] == b)) | ((Z[:, :, None] == b) & (Z[:, None, :] == a))
        cols.append(0.5 * (G * m[..., None]).sum((1, 2)))
    return np.concatenate(cols + [np.ones((len(Z), 1))], 1)
c, *_ = np.linalg.lstsq(pair_features(Ztr, Gtr), rtr, rcond=None)
print(f"(b) pair model MAE {np.abs(pair_features(Zte, Gte) @ c - rte).mean():.3f}")

# (c) message-passing network (same forward and backward pass as above)
def init(seed):
    r = np.random.default_rng(seed)
    p = {"emb": 0.5 * r.normal(size=(2, d)), "w": 0.1 * r.normal(size=d)}
    for l in range(L):
        p[f"A{l}"] = 0.3 * r.normal(size=(K, d)); p[f"B{l}"] = r.normal(size=(d, d)) / np.sqrt(d)
    return p
def forward(p, Z, G):
    H, cache = p["emb"][Z], []
    for l in range(L):
        W = G @ p[f"A{l}"]; M = np.einsum("sijd,sjd->sid", W, H); U = np.tanh(M @ p[f"B{l}"])
        cache.append((H, W, M, U)); H = H + U
    return (H @ p["w"]).sum(1), H, cache
def loss_and_grad(p, Z, G, y):
    E, H, cache = forward(p, Z, G)
    g = {k: np.zeros_like(v) for k, v in p.items()}
    dE = 2 * (E - y) / len(y)
    g["w"] = np.einsum("s,sid->d", dE, H); dH = dE[:, None, None] * p["w"]
    for l in reversed(range(L)):
        Hin, W, M, U = cache[l]
        dP = dH * (1 - U**2); g[f"B{l}"] = np.einsum("sid,sie->de", M, dP); dM = dP @ p[f"B{l}"].T
        g[f"A{l}"] = np.einsum("sijk,sijd->kd", G, np.einsum("sid,sjd->sijd", dM, Hin))
        dH = dH + np.einsum("sijd,sid->sjd", W, dM)
    np.add.at(g["emb"], Z, dH)
    return g

p = init(1)
m1 = {k: 0 * v for k, v in p.items()}; m2 = {k: 0 * v for k, v in p.items()}
for it in range(1, 3001):
    lr = 3e-3 if it <= 2000 else 1e-3
    batch = rng.choice(len(rtr), 64, replace=False)
    g = loss_and_grad(p, Ztr[batch], Gtr[batch], rtr[batch])
    for k in p:                                              # Adam
        m1[k] = 0.9 * m1[k] + 0.1 * g[k]; m2[k] = 0.999 * m2[k] + 0.001 * g[k] ** 2
        p[k] -= lr * (m1[k] / (1 - 0.9**it)) / (np.sqrt(m2[k] / (1 - 0.999**it)) + 1e-8)
    if it % 1000 == 0:
        print(f"    step {it}: train MAE {np.abs(forward(p, Ztr, Gtr)[0] - rtr).mean():.3f}, "
              f"test MAE {np.abs(forward(p, Zte, Gte)[0] - rte).mean():.3f}")
print(f"(c) message passing MAE {np.abs(forward(p, Zte, Gte)[0] - rte).mean():.3f}")
```

1. The composition baseline removes the large per-element offsets; what remains has an MAE of about 4 energy units.
2. The pair model explains most of the rest: pair interactions dominate, as they usually do.
3. The network beats the pair model by about a fifth, because it can represent the many-body embedding term, which a sum over pairs
   cannot.

**Check.** The test errors of (b) and (c) are both small compared with the spread, and the ordering is the one physics predicts: the
network's extra flexibility pays only for the many-body part. Note also the gap between training and test error for the network; with 800
structures and about 1,600 weights it is starting to overfit, and more data, weight decay or early stopping would help. A strong
physical baseline is not a formality. In published benchmarks, well-tuned linear models on good descriptors are often within a factor of two
of deep networks at small data sizes; networks pull ahead as the data grow.
:::

## What message passing cannot see

A message-passing network sees the world through a narrow window, and knowing its blind spots is part of using it well.

**The receptive field is finite.** After $L$ layers an atom knows only about atoms within $L r_c$. Electrostatics and dispersion decay as
powers of distance and do not respect any cutoff; for ionic solids, charged molecules and interfaces, models add an explicit long-range term
(a learned charge per atom fed into an Ewald sum, for instance).

**Distances alone can be ambiguous.** Plain message passing on a graph is at most as powerful as the **Weisfeiler-Leman** (1-WL) test of
graph isomorphism, which repeatedly relabels each node by its own label and the multiset of its neighbours' labels. Two graphs that 1-WL
cannot separate (for example two triangles versus one hexagon: every node has two neighbours with identical labels) get identical
outputs. With geometry the situation is better but not perfect: there are pairs of distinct 3D structures whose atoms all have identical
lists of neighbour distances, and a model that uses only distances within each neighbourhood cannot tell them apart.

**Angles matter.** Bond angles carry chemistry (tetrahedral carbon, the bent water molecule), and two-body messages see them only
indirectly. **DimeNet** sends messages along edges and includes the angle between consecutive edges; **PaiNN** carries vector features;
**NequIP**, **Allegro** and **MACE** use the tensor-product messages of lesson 2, and MACE builds many-body features in a single layer, so that
two layers suffice for state-of-the-art accuracy.

**Depth has its own problems.** Repeated averaging makes node features increasingly similar (**over-smoothing**), and information from many
distant atoms has to squeeze through a few intermediate nodes (**over-squashing**). Residual connections, normalisation and modest depth
(two to six layers) are the usual remedies.

In practice you would write such models with a graph library rather than by hand. A typical PyTorch Geometric training step looks like
this (not runnable here):

```python
from torch_geometric.nn.models import SchNet
from torch_geometric.loader import DataLoader

model = SchNet(hidden_channels=128, num_filters=128, num_interactions=6, cutoff=5.0)
loader = DataLoader(train_dataset, batch_size=32, shuffle=True)     # each item: z, pos, y
opt = torch.optim.Adam(model.parameters(), lr=5e-4)
for batch in loader:
    pred = model(batch.z, batch.pos, batch.batch)                   # one energy per structure
    loss = torch.nn.functional.l1_loss(pred.squeeze(), batch.y)
    opt.zero_grad(); loss.backward(); opt.step()
```

Batching graphs of different sizes is done by stacking all atoms of a batch into one big disconnected graph and keeping a `batch` vector
that says which structure each atom belongs to; the readout then sums per structure (a "scatter-add"). The standard datasets to practise on
are **QM9** (about 134,000 small organic molecules with DFT properties), **MD17** (molecular dynamics trajectories of small molecules, with
forces), the **Materials Project** and **OQMD** databases of crystals, **Matbench** (a benchmark suite of materials property tasks with fixed
splits) and **OC20** from the Open Catalyst project (adsorbates on catalyst surfaces).

:::warning Common mistakes
1. **A hard cutoff.** Dropping edges abruptly at $r_c$ makes energies discontinuous and forces spiky. Multiply every edge contribution by a
   smooth cutoff function whose value *and slope* vanish at $r_c$.
2. **Too few periodic images.** Searching only neighbouring cells misses neighbours in small or sheared cells. Compute the number of images
   from the cutoff and the face spacings, and test on a known crystal.
3. **Regressing raw total energies.** Totals are dominated by per-element offsets that scale with size. Subtract a fitted composition
   baseline (or predict energy per atom when the task asks for it), and standardise the remainder.
4. **Mean readout for extensive targets.** Averaging node features gives an intensive quantity; use a sum for energies, a mean for
   intensive properties such as band gaps, and think about which one your target is.
5. **Skipping the gradient check.** A hand-written or custom layer with a wrong gradient still trains a little, just badly. Compare with
   finite differences on a tiny batch first.
6. **Comparing against nothing.** Report a composition baseline and a pair or descriptor model; a network that only matches them has not
   earned its complexity.
:::

:::quiz Quick check
- q: "A message-passing network has 4 layers and a cutoff of 5 Å. Beyond what distance can an atom's final features not depend on other atoms?"
  options: ["5 Å", "10 Å", "20 Å", "There is no limit, because messages propagate everywhere"]
  answer: C
  solution: |
    1. Each layer lets information travel one cutoff radius.
    2. After 4 layers the receptive field is $4 \times 5 = 20$ Å: **C**.
    3. A is the one-layer value; B would be two layers; D ignores the finite number of layers.
- q: "Why is the cosine cutoff function preferred over simply dropping edges beyond r_c?"
  options: ["It makes the network faster", "Its value and slope go to zero at r_c, so energies and forces stay continuous as atoms cross the cutoff", "It makes the model rotation-invariant", "It increases the receptive field"]
  answer: B
  solution: |
    1. With a hard cutoff, the energy jumps when an atom crosses $r_c$, and the force (the derivative) has a spike.
    2. $f_c(r) = \frac12(\cos(\pi r/r_c) + 1)$ is 0 with zero slope at $r_c$, removing both: **B**.
    3. Speed (A), invariance (C, which comes from using distances) and the receptive field (D) are unaffected.
- q: "Which statements about a crystal graph are true? Select all that apply."
  type: multi
  options: ["An atom alone in its unit cell can have edges to its own periodic images", "There can be several edges between the same pair of nodes, with different lattice shifts", "Each node is one atom of the infinite crystal", "The number of nodes equals the number of atoms in the unit cell"]
  answer: [A, B, D]
  solution: |
    1. A is true: in fcc with a one-atom cell, all 12 neighbours are images of the same atom.
    2. B is true: the crystal graph is a multigraph; each edge carries its lattice shift.
    3. D is true and C is false: nodes are the atoms of the unit cell, not of the infinite crystal; periodicity lives in the edges.
- q: "Two molecular graphs are indistinguishable by the 1-WL test. What follows for a plain message-passing network on these graphs (with only node labels and no geometry)?"
  options: ["It assigns them the same output, whatever its weights", "It distinguishes them if it has enough layers", "It distinguishes them if the hidden dimension is large enough", "Its output is random"]
  answer: A
  solution: |
    1. Message passing with shared weights and sum aggregation computes a function of the same information that 1-WL refines, so it can be no more discriminating than 1-WL.
    2. If 1-WL cannot separate the graphs, every such network gives them identical outputs: **A**.
    3. Depth (B) and width (C) do not help; the limitation is in the aggregation scheme. Adding geometry, angles or higher-order messages does help.
:::

## Exercises

:::exercise [easy] A smooth cutoff
Write `cosine_cutoff(r, rc)` returning $\frac12(\cos(\pi r/r_c) + 1)$ for $r < r_c$ and 0 otherwise, and `cosine_cutoff_deriv(r, rc)` returning its
derivative with respect to $r$. Both take arrays.

```python starter
import numpy as np

def cosine_cutoff(r, rc):
    pass

def cosine_cutoff_deriv(r, rc):
    pass
```

```python tests
import numpy as np
r = np.linspace(0, 6, 601)
f, df = cosine_cutoff(r, 5.0), cosine_cutoff_deriv(r, 5.0)
assert np.isclose(f[0], 1.0) and np.all(f[r >= 5.0] == 0)
assert np.all(np.diff(f) <= 1e-15), "the cutoff should decrease monotonically"
assert abs(cosine_cutoff(np.array([4.999999]), 5.0)[0]) < 1e-10
assert abs(cosine_cutoff_deriv(np.array([4.999999]), 5.0)[0]) < 1e-5, "the slope must vanish at rc"
h = 1e-6
num = (cosine_cutoff(r[50:450] + h, 5.0) - cosine_cutoff(r[50:450] - h, 5.0)) / (2 * h)
assert np.allclose(df[50:450], num, atol=1e-7)
```

:::solution
```python
import numpy as np

def cosine_cutoff(r, rc):
    r = np.asarray(r, float)
    return np.where(r < rc, 0.5 * (np.cos(np.pi * r / rc) + 1.0), 0.0)

def cosine_cutoff_deriv(r, rc):
    r = np.asarray(r, float)
    return np.where(r < rc, -0.5 * np.pi / rc * np.sin(np.pi * r / rc), 0.0)
```
At $r = r_c$ the cosine is $-1$, so the value is 0, and the sine is 0, so the slope is 0: both the energy and the force switch off smoothly.
Its second derivative does *not* vanish at $r_c$, which is why some codes use polynomial envelopes that are smoother still.
:::
:::

:::exercise [easy] Radial basis expansion
Write `gaussian_rbf(r, centres, gamma)` returning an array of shape `r.shape + (len(centres),)` with entries $\exp(-\gamma(r - \mu_k)^2)$. Then
the tests check that the expansion lets a linear model fit a Lennard-Jones curve.

```python starter
import numpy as np

def gaussian_rbf(r, centres, gamma):
    pass
```

```python tests
import numpy as np
r = np.linspace(0.95, 3.0, 300)
B = gaussian_rbf(r, np.linspace(0.9, 3.0, 30), gamma=60.0)
assert B.shape == (300, 30)
assert np.isclose(gaussian_rbf(np.array(1.5), np.array([1.5]), 10.0)[0], 1.0)
assert gaussian_rbf(np.zeros((2, 3)), np.arange(4.0), 1.0).shape == (2, 3, 4)
V = 4 * (r**-12 - r**-6)
c, *_ = np.linalg.lstsq(B, V, rcond=None)
assert np.abs(B @ c - V).max() < 0.05 * np.ptp(V), "a linear model on the basis should fit the curve well"
```

:::solution
```python
import numpy as np

def gaussian_rbf(r, centres, gamma):
    r = np.asarray(r, float)
    return np.exp(-gamma * (r[..., None] - np.asarray(centres, float)) ** 2)
```
Adding a trailing axis to `r` and broadcasting against the centres builds every basis function at every distance at once. The expansion
turns one number into a smooth, localised feature vector; a linear layer on top can then represent almost any smooth radial function,
which is exactly what the filter network of SchNet learns.
:::
:::

:::exercise [medium] Coordination numbers with periodic images
Write `coordination(cell, frac, cutoff)` that returns, for each atom in the unit cell, the number of neighbours (including periodic images)
closer than `cutoff`. Rows of `cell` are lattice vectors and `frac` holds fractional coordinates. Make sure it works for a cutoff longer than
the cell.

```python starter
import numpy as np
import itertools

def coordination(cell, frac, cutoff):
    pass
```

```python tests
import numpy as np
fcc = np.array([[0, .5, .5], [.5, 0, .5], [.5, .5, 0]])
assert list(coordination(fcc, [[0, 0, 0]], 0.75)) == [12]
assert list(coordination(fcc, [[0, 0, 0]], 1.05)) == [18], "second shell of fcc: 6 more at distance a"
bcc_conv = np.eye(3)
assert list(coordination(bcc_conv, [[0, 0, 0], [.5, .5, .5]], 0.9)) == [8, 8]
assert list(coordination(bcc_conv, [[0, 0, 0], [.5, .5, .5]], 1.05)) == [14, 14]
sc = 0.5 * np.eye(3)                       # simple cubic, a = 0.5: cutoff of 1.2 spans several cells
assert list(coordination(sc, [[0, 0, 0]], 0.51)) == [6]
assert list(coordination(sc, [[0, 0, 0]], 1.01)) == [32]
```

:::hint
The number of images needed along lattice vector $k$ is $\lceil r_c / w_k \rceil$, where $w_k$ is the spacing between the two faces of the
cell spanned by the other two vectors: the cell volume divided by the area $|\mathbf a_i \times \mathbf a_j|$. Exclude only the zero-distance
self pair.
:::

:::solution
```python
import numpy as np
import itertools

def coordination(cell, frac, cutoff):
    cell = np.asarray(cell, float)
    pos = np.asarray(frac, float) @ cell
    vol = abs(np.linalg.det(cell))
    nmax = [int(np.ceil(cutoff * np.linalg.norm(np.cross(cell[(k + 1) % 3], cell[(k + 2) % 3])) / vol))
            for k in range(3)]
    counts = np.zeros(len(pos), dtype=int)
    for shift in itertools.product(*[range(-m, m + 1) for m in nmax]):
        d = pos[None, :, :] + np.array(shift) @ cell - pos[:, None, :]
        r = np.linalg.norm(d, axis=-1)
        counts += ((r < cutoff) & (r > 1e-8)).sum(1)
    return counts
```
Every pair $(i, \text{image of } j)$ within the cutoff is counted once from $i$'s side. The face-spacing formula makes the search box just big
enough for any cell shape. The second shells (fcc: 6 at distance $a$; bcc: 6 at $a$, giving 14) are classic checks; for the simple cubic
lattice with a cutoff of twice the lattice constant, the shells at $a$, $a\sqrt2$, $a\sqrt3$ and $2a$ hold $6 + 12 + 8 + 6 = 32$ atoms.
:::
:::

:::exercise [medium] Per-element reference energies
Write `fit_reference(counts, energies)` that returns per-element reference energies by least squares, and `residual_energies(counts,
energies, refs)`. `counts` has shape `(n_structures, n_elements)`. The tests make a dataset where the energy is a sum of per-element constants
plus a small structural part, and check that you recover the constants and that the residuals are small.

```python starter
import numpy as np

def fit_reference(counts, energies):
    pass

def residual_energies(counts, energies, refs):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
counts = rng.integers(1, 30, size=(200, 3)).astype(float)
true_refs = np.array([-3.7, -8.1, -1.2])
structural = 0.05 * rng.normal(size=200) * np.sqrt(counts.sum(1))
E = counts @ true_refs + structural
refs = fit_reference(counts, E)
assert np.allclose(refs, true_refs, atol=0.02)
res = residual_energies(counts, E, refs)
assert res.shape == (200,) and res.std() < 0.01 * E.std()
assert abs(res.mean()) < 0.1
```

:::solution
```python
import numpy as np

def fit_reference(counts, energies):
    refs, *_ = np.linalg.lstsq(np.asarray(counts, float), np.asarray(energies, float), rcond=None)
    return refs

def residual_energies(counts, energies, refs):
    return np.asarray(energies, float) - np.asarray(counts, float) @ refs
```
Total energies are dominated by the energy of each atom on its own (mostly its core electrons), which scales with composition and carries no
information about structure. Removing it reduces the target's spread by orders of magnitude here, so the network can spend its capacity on
what actually depends on the arrangement of atoms. The same step underlies "energy per atom above the elements" in materials databases.
:::
:::

:::exercise [hard] Colour refinement: the Weisfeiler-Leman test
Write `wl_colours(adj, labels, iters)` implementing 1-WL colour refinement on a graph given as an adjacency list (`adj[i]` is the list of
neighbours of node `i`): at each iteration, a node's new colour is determined by its old colour and the *sorted multiset* of its neighbours'
colours. Return the multiset (sorted list) of final colour signatures, built so that colours from two different graphs refined together are
comparable. Then `wl_equivalent(adj1, labels1, adj2, labels2, iters)` returns whether the two graphs get the same colour histogram.

```python starter
def wl_colours(adj, labels, iters):
    pass

def wl_equivalent(adj1, labels1, adj2, labels2, iters=3):
    pass
```

```python tests
two_triangles = [[1, 2], [0, 2], [0, 1], [4, 5], [3, 5], [3, 4]]
hexagon = [[1, 5], [0, 2], [1, 3], [2, 4], [3, 5], [4, 0]]
path6 = [[1], [0, 2], [1, 3], [2, 4], [3, 5], [4]]
c = ["C"] * 6
assert wl_equivalent(two_triangles, c, hexagon, c), "1-WL cannot separate two triangles from a hexagon"
assert not wl_equivalent(hexagon, c, path6, c), "a ring and a chain differ in degrees"
assert not wl_equivalent(hexagon, ["C", "C", "C", "C", "C", "N"], hexagon, c), "labels matter"
# Pyridine-like ring with N at position 0 versus position 3 is the same graph up to relabelling
assert wl_equivalent(hexagon, ["N", "C", "C", "C", "C", "C"], hexagon, ["C", "C", "C", "N", "C", "C"])
```

:::hint
Use the nested tuple `(old colour, tuple(sorted(neighbour colours)))` itself as the new colour: it is hashable, and identical structures in
different graphs automatically get identical colours, so there is no need for a shared relabelling table. Compare the sorted lists of final
colours.
:::

:::solution
```python
def wl_colours(adj, labels, iters):
    colours = [str(l) for l in labels]
    for _ in range(iters):
        colours = [(colours[i], tuple(sorted(colours[j] for j in adj[i]))) for i in range(len(adj))]
    return sorted(colours, key=repr)

def wl_equivalent(adj1, labels1, adj2, labels2, iters=3):
    if len(adj1) != len(adj2):
        return False
    return wl_colours(adj1, labels1, iters) == wl_colours(adj2, labels2, iters)
```
Each node's colour after $t$ rounds encodes its $t$-hop neighbourhood as a tree of labels, which is exactly what $t$ layers of sum-aggregation
message passing can compute. In two triangles and in a hexagon every carbon sees two carbons, which see two carbons, forever, so no number of
rounds separates them, and neither can a plain message-passing network. Geometry (the triangle's 60 degree angles) or higher-order messages
break the tie. (Using the nested tuples directly makes colours grow with each round; real implementations hash them to short integers.)
:::
:::

:::exercise [hard] Backpropagation through a message
For one structure, a single message-passing layer computes $W_{ij} = \mathbf g_{ij}^\top A$ (shape `(n, n, d)` from `G` of shape `(n, n, K)` and
`A` of shape `(K, d)`), messages $\mathbf m_i = \sum_j W_{ij} \odot h_j$, outputs $h_i' = h_i + \tanh(B^\top\mathbf m_i)$ (as `tanh(m @ B)`), and energy
$E = \sum_i \mathbf w\cdot h_i'$. Write `energy(G, H, A, B, w)` and `grads(G, H, A, B, w)` returning $\partial E/\partial A$, $\partial E/\partial B$
and $\partial E/\partial H$. The tests compare with finite differences.

```python starter
import numpy as np

def energy(G, H, A, B, w):
    pass

def grads(G, H, A, B, w):
    # return dA, dB, dH
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
n, K, d = 5, 6, 4
G = rng.uniform(size=(n, n, K)); G[np.arange(n), np.arange(n)] = 0
H, A, B, w = rng.normal(size=(n, d)), rng.normal(size=(K, d)) * 0.3, rng.normal(size=(d, d)) * 0.5, rng.normal(size=d)
dA, dB, dH = grads(G, H, A, B, w)
def fd(X, idx, f):
    Xp, Xm = X.copy(), X.copy(); Xp[idx] += 1e-6; Xm[idx] -= 1e-6
    return (f(Xp) - f(Xm)) / 2e-6
for idx in [(0, 0), (3, 2), (5, 3)]:
    assert np.isclose(dA[idx], fd(A, idx, lambda X: energy(G, H, X, B, w)), atol=1e-6)
for idx in [(0, 1), (2, 3)]:
    assert np.isclose(dB[idx], fd(B, idx, lambda X: energy(G, H, A, X, w)), atol=1e-6)
for idx in [(1, 0), (4, 3)]:
    assert np.isclose(dH[idx], fd(H, idx, lambda X: energy(G, X, A, B, w)), atol=1e-6)
```

:::hint
Start from $\partial E/\partial h_i' = \mathbf w$ for every $i$. Then $\bar{\mathbf p}_i = \mathbf w \odot (1 - \mathbf u_i^2)$, $\bar B = \sum_i \mathbf m_i\bar{\mathbf p}_i^\top$,
$\bar{\mathbf m}_i = B\bar{\mathbf p}_i$, $\bar W_{ij} = \bar{\mathbf m}_i \odot h_j$, $\bar A = \sum_{ij}\mathbf g_{ij}\bar W_{ij}^\top$, and
$\bar h_j = \mathbf w + \sum_i W_{ij}\odot\bar{\mathbf m}_i$.
:::

:::solution
```python
import numpy as np

def energy(G, H, A, B, w):
    W = G @ A
    M = np.einsum('ijd,jd->id', W, H)
    return float(((H + np.tanh(M @ B)) @ w).sum())

def grads(G, H, A, B, w):
    W = G @ A
    M = np.einsum('ijd,jd->id', W, H)
    U = np.tanh(M @ B)
    dHout = np.broadcast_to(w, H.shape)
    dP = dHout * (1 - U**2)
    dB = M.T @ dP
    dM = dP @ B.T
    dW = np.einsum('id,jd->ijd', dM, H)
    dA = np.einsum('ijk,ijd->kd', G, dW)
    dH = dHout + np.einsum('ijd,id->jd', W, dM)
    return dA, dB, dH
```
The gradient with respect to a node's input features has two parts: the residual path ($\mathbf w$) and the messages that node *sent*
($\sum_i W_{ij}\odot\bar{\mathbf m}_i$, a sum over the receivers $i$). That second sum is message passing in reverse, along the same edges.
Writing it out once makes automatic differentiation in graph libraries much less mysterious, and is the same calculation that turns an
energy model into a force model in lesson 4, where the derivative is taken with respect to positions.
:::
:::

:::summary
- Atomistic systems become graphs with atoms as nodes and pairs within a **cutoff** as edges; distances are expanded in a **radial basis**
  and damped by a **smooth cutoff function**; crystals become **multigraphs** with edges to **periodic images**.
- The **message-passing** framework (messages summed over neighbours, shared update functions, summed readout) is permutation-equivariant,
  rotation- and translation-invariant when it uses distances, local, and extensive.
- **SchNet** uses continuous filters generated from distances; **CGCNN** uses gated messages on crystal graphs; both are special cases.
- Backpropagation through a layer sends gradients back along the edges: a node's gradient sums over the messages it sent. Always check
  gradients against finite differences.
- Subtract a **composition baseline** and compare with a **pair model**; networks earn their keep on many-body effects and larger datasets.
- Message passing is limited by its **receptive field**, by the **Weisfeiler-Leman** bound when only connectivity or distances are used, by
  missing **angles**, by **long-range** physics and by **over-smoothing**; angular and equivariant models (DimeNet, PaiNN, NequIP, MACE)
  address several of these.
:::
