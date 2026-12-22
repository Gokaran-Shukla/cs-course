---
title: "Unsupervised learning: clustering and PCA"
minutes: 90
objectives:
  - "State the k-means objective and prove that Lloyd's algorithm never increases it"
  - "Implement k-means with k-means++ initialisation and restarts, and choose k with the elbow and silhouette methods"
  - "Derive principal component analysis as maximum variance and as minimum reconstruction error"
  - "Use PCA to compress, denoise and visualise data, and choose the number of components"
  - "Recognise when k-means and PCA fail, and name the methods that go further"
---

A shop has two years of purchase records for 240 customers and no labels at all: nobody has marked anyone as a "bargain
hunter" or a "loyal regular". The marketing team still wants to know whether the customers fall into natural groups, and a
data scientist wants to squeeze 50 correlated measurements per customer into a handful of numbers without losing what matters.
Both are **unsupervised learning**: finding structure in inputs $\mathbf{x}_1, \dots, \mathbf{x}_n$ with no targets $y$. There is no
test accuracy to aim at, which makes the methods simple to state and surprisingly subtle to use well. This lesson covers the two
workhorses: **k-means clustering**, which groups points, and **principal component analysis**, which finds the few directions
along which the data actually vary. You met PCA's linear algebra in math-221 lesson 6; here it becomes a learning tool.

## What unsupervised learning is for

Without labels, the goal must be stated differently. The common tasks are:

* **Clustering**: partition the points into groups that are similar inside and different between (customer segments, topics in
  documents, cell types in gene-expression data).
* **Dimensionality reduction**: represent each point with far fewer numbers while keeping most of its information (compression,
  visualisation in 2-D, removing noise, speeding up later supervised learning).
* **Density estimation and anomaly detection**: learn where data usually lie, and flag points that do not (fraud, machine faults).

Each method defines "structure" through an objective, and the answer is only as meaningful as that objective is for your
problem. Unsupervised results are also judged differently: by stability (do you get the same groups on a resample?), by usefulness
downstream, and by whether a domain expert recognises them.

## k-means clustering

**k-means** describes each of $k$ clusters by a **centroid** $\boldsymbol{\mu}_j \in \mathbb{R}^d$ and assigns every point to its nearest
centroid. It chooses the centroids and the assignment $c_i \in \{1, \dots, k\}$ to minimise the **within-cluster sum of squares** (also
called the **inertia** or **distortion**):

$$
J(c, \boldsymbol{\mu}) = \sum_{i=1}^{n}\big\lVert\mathbf{x}_i - \boldsymbol{\mu}_{c_i}\big\rVert^2 .
$$

Minimising $J$ exactly is NP-hard, but minimising over one set of variables with the other fixed is easy, which gives **Lloyd's
algorithm**:

1. **Initialise** $k$ centroids (for now, $k$ distinct data points chosen at random).
2. **Assignment step**: set each $c_i$ to the index of the nearest centroid.
3. **Update step**: set each $\boldsymbol{\mu}_j$ to the mean of the points assigned to it.
4. Repeat 2 and 3 until the assignments stop changing.

:::theorem Lloyd's algorithm converges
Neither step increases $J$, and the algorithm stops after finitely many iterations at a point where neither step can improve $J$.
:::

:::proof
With the centroids fixed, $J$ is a sum of separate terms, one per point, and the assignment step makes each term as small as it can
be. With the assignments fixed, the terms for cluster $j$ are $\sum_{i : c_i = j}\lVert\mathbf{x}_i - \boldsymbol{\mu}_j\rVert^2$, a convex quadratic in
$\boldsymbol{\mu}_j$ with gradient $-2\sum_{i : c_i = j}(\mathbf{x}_i - \boldsymbol{\mu}_j)$, which vanishes at the mean of those points (lesson 1's "the mean
minimises squared loss", in $d$ dimensions). So both steps can only lower $J$ or leave it unchanged. There are finitely many ways to
assign $n$ points to $k$ clusters, and with a consistent tie-breaking rule no assignment can repeat once $J$ has strictly decreased, so
the algorithm must stop.
:::

The algorithm stops at a **local** minimum, which can be poor. A single bad start can merge two true clusters and split another.
Each iteration costs $O(nkd)$.

```python run
import numpy as np

def kmeans(X, k, rng, max_iter=100):
    C = X[rng.choice(len(X), k, replace=False)]           # k random data points
    for it in range(max_iter):
        labels = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
        newC = np.array([X[labels == j].mean(axis=0) if np.any(labels == j) else C[j] for j in range(k)])
        if np.allclose(newC, C):
            break
        C = newC
    inertia = ((X - C[labels]) ** 2).sum()
    return C, labels, inertia

rng = np.random.default_rng(0)
true_centres = np.array([[0, 0], [4, 0], [2, 3.5]])
X = np.vstack([rng.normal(c, 0.6, (50, 2)) for c in true_centres])
C, labels, J = kmeans(X, 3, np.random.default_rng(1))
print("centroids found:\n", C.round(2))
print("cluster sizes:", np.bincount(labels), " inertia:", round(J, 1))
```

The centroids land close to the true centres, and each cluster has about 50 points. Cluster numbers are arbitrary: the "first" cluster
could be any of the three, so never compare cluster labels between runs without matching them up.

## Making k-means work in practice

**Scale the features.** k-means uses Euclidean distance, so a feature measured in large units dominates, just as in k-NN. Standardise
first unless the units are genuinely comparable.

**Initialise carefully: k-means++.** Arthur and Vassilvitskii (2007) proposed spreading the initial centroids out: pick the first
centroid uniformly at random from the data; then pick each next one with probability proportional to $D(\mathbf{x})^2$, the squared
distance from $\mathbf{x}$ to the nearest centroid chosen so far. Points far from all current centroids are likely picks, so the seeds
tend to land in different clusters. They proved this initialisation alone gives an expected $J$ within a factor $O(\log k)$ of the
optimum.

**Restart.** Run k-means several times from different initialisations and keep the solution with the lowest $J$. It is cheap insurance
against bad local minima.

**Choose $k$.** $J$ always decreases as $k$ grows ($k = n$ gives $J = 0$), so you cannot simply minimise it. Two common heuristics:

* The **elbow method**: plot the best $J$ against $k$ and look for the point where adding clusters stops paying off.
* The **silhouette**: for point $i$, let $a_i$ be its mean distance to the other points in its cluster and $b_i$ its mean distance to the
  points of the nearest *other* cluster. Its silhouette is $s_i = (b_i - a_i)/\max(a_i, b_i) \in [-1, 1]$: near 1 when the point sits snugly
  in its cluster, near 0 on a border, negative when it is probably in the wrong cluster. Choose the $k$ with the highest mean silhouette.

Neither is a law; domain knowledge often decides ("marketing can run four campaigns, not nine").

:::example Customer segments
**Problem.** 240 customers are described by their average spend per visit (in currency units, roughly 10 to 100) and their number of
visits per month (roughly 1 to 15). Find the natural number of segments and describe them.

**Plan.** Standardise both features (their scales differ by a factor of about 5). For each $k$ from 1 to 7, run k-means from 10 random
starts and keep the best $J$. Look for the elbow, then describe the clusters in original units.

**Solution.**

```python run
import numpy as np

def kmeans(X, k, rng, max_iter=100):
    C = X[rng.choice(len(X), k, replace=False)]
    for _ in range(max_iter):
        labels = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
        newC = np.array([X[labels == j].mean(axis=0) if np.any(labels == j) else C[j] for j in range(k)])
        if np.allclose(newC, C):
            break
        C = newC
    return C, labels, ((X - C[labels]) ** 2).sum()

rng = np.random.default_rng(0)
segments = np.array([[20, 2], [60, 8], [35, 12], [80, 3]])          # spend, visits
F = np.vstack([rng.normal(c, [6, 1.2], (60, 2)) for c in segments])
mu, sd = F.mean(axis=0), F.std(axis=0)
Z = (F - mu) / sd

print(" k   best inertia over 10 starts")
for k in range(1, 8):
    J = min(kmeans(Z, k, np.random.default_rng(s))[2] for s in range(10))
    print(f"{k:2d}   {J:8.1f}")

single = [round(kmeans(Z, 4, np.random.default_rng(s))[2], 1) for s in range(10)]
print("k = 4, ten single runs:", single)

C, labels, J = min((kmeans(Z, 4, np.random.default_rng(s)) for s in range(10)), key=lambda r: r[2])
for j in range(4):
    spend, visits = C[j] * sd + mu                                   # back to original units
    print(f"segment {j}: {np.sum(labels == j):3d} customers, spend {spend:5.1f} per visit, {visits:4.1f} visits/month")
```

1. Standardising puts both features on an equal footing before computing distances.
2. The best inertia drops steeply up to $k = 4$ and then only slowly: the elbow is at 4.
3. Most single runs at $k = 4$ reach the same low inertia, but at least one gets stuck at a much worse local minimum, which is why we
   restart.
4. Mapping the centroids back through $\mathbf{z}\,\sigma + \mu$ makes the segments readable: occasional low spenders, frequent mid spenders,
   very frequent modest spenders, and rare big spenders.

**Check.** The four recovered segments match the four groups used to simulate the data, each with about 60 customers. Without
standardising, the spend feature (standard deviation about 22) would dominate visits (about 4) and the clusters would be cut mainly along
spend.
:::

**Where k-means fails.** Its objective prefers compact, roughly spherical clusters of similar size, separated by straight boundaries
(the boundary between two centroids is the perpendicular bisector, so the cells form a **Voronoi diagram**). Elongated clusters,
clusters of very different sizes or densities, and non-convex shapes such as lesson 1's two moons all defeat it. Alternatives:

* **Gaussian mixture models** fit $k$ Gaussians with their own covariance matrices by the **EM algorithm**, giving soft (probabilistic)
  assignments and elliptical clusters; k-means is the limiting case with equal spherical covariances and hard assignments.
* **DBSCAN** grows clusters through dense regions and can find arbitrary shapes and flag outliers, with no $k$ to choose.
* **Hierarchical (agglomerative) clustering** repeatedly merges the closest pair of clusters, producing a tree (a **dendrogram**) that you can
  cut at any level.

## Principal component analysis

High-dimensional data are rarely spread evenly in all directions. Ten sensors on one machine, or fifty survey answers from one person,
tend to move together, so the points lie near a lower-dimensional subspace plus noise. **Principal component analysis** (**PCA**) finds
that subspace.

Centre the data, $\tilde{\mathbf{x}}_i = \mathbf{x}_i - \bar{\mathbf{x}}$, and let $S = \frac1n\sum_i\tilde{\mathbf{x}}_i\tilde{\mathbf{x}}_i^\top = \frac1n\tilde X^\top\tilde X$ be the
**sample covariance matrix**. The variance of the data projected onto a unit vector $\mathbf{u}$ is

$$
\frac1n\sum_i(\mathbf{u}^\top\tilde{\mathbf{x}}_i)^2 = \mathbf{u}^\top S\,\mathbf{u}.
$$

**Maximum-variance view.** The **first principal component** is the direction of greatest variance: maximise $\mathbf{u}^\top S\mathbf{u}$ subject to
$\mathbf{u}^\top\mathbf{u} = 1$. The Lagrangian (math-223) $\mathbf{u}^\top S\mathbf{u} - \lambda(\mathbf{u}^\top\mathbf{u} - 1)$ has gradient
$2S\mathbf{u} - 2\lambda\mathbf{u}$, so at the optimum $S\mathbf{u} = \lambda\mathbf{u}$: $\mathbf{u}$ is an **eigenvector** of $S$, and the variance it captures is
$\mathbf{u}^\top S\mathbf{u} = \lambda$, its eigenvalue. The best choice is the eigenvector with the largest eigenvalue. The second component maximises
variance among directions orthogonal to the first, and so on: the principal components are the eigenvectors $\mathbf{u}_1, \dots, \mathbf{u}_d$ of
$S$, ordered by eigenvalue $\lambda_1 \ge \dots \ge \lambda_d \ge 0$. Because $S$ is symmetric they are orthonormal (math-221 lesson 5).

**Minimum-reconstruction-error view.** Alternatively, look for the $k$-dimensional subspace that the data are *closest* to. Projecting
$\tilde{\mathbf{x}}$ onto the span of orthonormal $\mathbf{u}_1, \dots, \mathbf{u}_k$ gives $\sum_{j \le k}(\mathbf{u}_j^\top\tilde{\mathbf{x}})\mathbf{u}_j$, and by Pythagoras the
squared error is $\lVert\tilde{\mathbf{x}}\rVert^2 - \sum_{j \le k}(\mathbf{u}_j^\top\tilde{\mathbf{x}})^2$. Summing over the data, the total error is a constant minus the
captured variance, so *minimising reconstruction error is the same as maximising captured variance*, and the minimum total squared error
is exactly $n\sum_{j > k}\lambda_j$, the variance in the discarded directions.

In code, never form $S$: take the SVD of the centred data $\tilde X = U\Sigma V^\top$ (math-221 lesson 6). Then $S = V\frac{\Sigma^2}{n}V^\top$, so
the principal components are the columns of $V$ (rows of `Vt`), the eigenvalues are $\lambda_j = \sigma_j^2/n$, and the **scores** (coordinates
in the new basis) are $\tilde XV = U\Sigma$. The **explained-variance ratio** of component $j$ is $\lambda_j/\sum_l\lambda_l$.

```python run
import numpy as np

rng = np.random.default_rng(0)
n = 500
latent = rng.normal(size=(n, 2))                  # two hidden factors drive everything
A = rng.normal(size=(2, 10))                      # how each of 10 sensors mixes them
X = latent @ A + 0.3 * rng.normal(size=(n, 10))   # plus independent sensor noise

mean = X.mean(axis=0)
U, s, Vt = np.linalg.svd(X - mean, full_matrices=False)
lam = s ** 2 / n
ratio = lam / lam.sum()
print("explained variance ratio:", ratio.round(3))
print("cumulative             :", np.cumsum(ratio).round(3))

for k in [1, 2, 3, 10]:
    Z = (X - mean) @ Vt[:k].T                      # scores, shape (n, k)
    X_hat = Z @ Vt[:k] + mean                      # reconstruction
    err = np.sum((X - X_hat) ** 2)
    print(f"k = {k:2d}: reconstruction error {err:9.2f}   n * (sum of discarded eigenvalues) = {n * lam[k:].sum():9.2f}")
```

Two components explain about 94% of the variance, and the eigenvalues after that are all small and nearly equal: the signature of pure
noise. The reconstruction error matches $n\sum_{j > k}\lambda_j$ exactly, as derived.

:::example Denoising with PCA
**Problem.** The 10-sensor readings above are noisy versions of a signal that truly lives in two dimensions. How much of the noise does a
2-component PCA reconstruction remove, and what happens if you keep too many or too few components?

**Plan.** Since we simulated the data, we know the clean signal `latent @ A`. Compare it with the PCA reconstruction for several $k$.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
n = 500
latent = rng.normal(size=(n, 2))
A = rng.normal(size=(2, 10))
clean = latent @ A
X = clean + 0.3 * rng.normal(size=(n, 10))

mean = X.mean(axis=0)
U, s, Vt = np.linalg.svd(X - mean, full_matrices=False)
print("error of the raw data vs the clean signal: %.4f per entry" % np.mean((X - clean) ** 2))
for k in [1, 2, 3, 5, 10]:
    X_hat = (X - mean) @ Vt[:k].T @ Vt[:k] + mean
    print(f"k = {k:2d}: error vs clean signal {np.mean((X_hat - clean) ** 2):.4f} per entry")
```

1. The raw data differ from the clean signal by the noise variance, $0.3^2 = 0.09$ per entry.
2. Projecting onto the top 2 components keeps the signal (which lies in a 2-D subspace) and throws away the noise in the 8 discarded
   directions, about $8/10$ of it.
3. With $k = 1$ part of the signal is lost; with larger $k$ more noise is let back in, until $k = 10$ reproduces the raw data.

**Check.** At $k = 2$ the error falls to about a fifth of the raw noise level, close to the $2/10$ we would expect if the noise were spread
evenly over the 10 directions. This is the bias-variance trade-off again, with $k$ as the capacity.
:::

## PCA in practice, and its limits

**Standardise when units differ.** PCA chases variance, so a feature measured in grams instead of kilograms gets a thousand times more
weight. Standardising each feature first (PCA on the **correlation** matrix) is usual unless all features share a unit.

**Choosing $k$.** Keep enough components to explain a target fraction of the variance (90% or 95% are common), look for an elbow in the
**scree plot** of eigenvalues, or treat $k$ as a hyperparameter and choose it by cross-validation of whatever task comes next.

**Uses.** Visualising high-dimensional data in the plane of the first two components; compressing (storing $k$ scores instead of $d$
numbers); speeding up and regularising later models (**principal component regression**); and **whitening**, rescaling the scores by
$1/\sqrt{\lambda_j}$ so every direction has unit variance.

**PCA then k-means.** Clustering in a few principal components often works better than in all the raw features, because the discarded
directions mostly contain noise that blurs the distances.

**Limits.** PCA finds *linear* structure. Data on a curved surface (a "Swiss roll") need nonlinear methods: **kernel PCA** (lesson 5's
trick, applied to the covariance), or the neighbourhood-preserving visualisation methods **t-SNE** and **UMAP**, which are excellent for
pictures but distort global distances. And maximum variance is not the same as maximum relevance: the direction that separates two
classes may carry little variance and be discarded. If you have labels, check that the components you keep still predict them.

:::warning Common mistakes
1. **Forgetting to centre before PCA.** Without centring, the first "component" points at the mean of the data, not along the direction of
   greatest spread. Subtract the mean (computed on training data only, if PCA feeds a supervised model).
2. **Mixing units.** Both k-means and PCA are dominated by large-scale features unless you standardise.
3. **Trusting one k-means run.** Use k-means++ and several restarts, and keep the lowest inertia.
4. **Comparing cluster labels across runs.** Cluster 0 in one run may be cluster 2 in the next. Match clusters by their centroids or compare
   partitions with a permutation-invariant score.
5. **Choosing $k$ by minimising inertia.** It always decreases with $k$. Use the elbow, the silhouette, or the needs of the application.
6. **Reading meaning into every component.** Components beyond the first few, or ones with nearly equal eigenvalues, can rotate freely and
   mostly describe noise. Interpret only well-separated, large components.
:::

:::quiz Quick check
- q: "During Lloyd's algorithm, what can happen to the inertia $J$ from one iteration to the next?"
  options: ["It can increase or decrease", "It never increases", "It always strictly decreases until $J = 0$", "It increases until the clusters stabilise"]
  answer: B
  solution: |
    1. The assignment step picks the nearest centroid for each point, which cannot increase any point's term.
    2. The update step moves each centroid to the mean of its points, which minimises that cluster's sum of squares.
    3. So $J$ never increases: **B**. It stops decreasing at a local minimum, which usually has $J > 0$, so C is wrong; A and D contradict the argument.
- q: "PCA on centred data gives eigenvalues $6, 3, 0.6, 0.4$. What fraction of the variance do the first two components explain?"
  options: ["$0.6$", "$0.9$", "$0.5$", "$0.95$"]
  answer: B
  solution: |
    1. Total variance $= 6 + 3 + 0.6 + 0.4 = 10$.
    2. The first two explain $(6 + 3)/10 = 0.9$: **B**.
    3. A is the first component alone. C and D come from adding the wrong eigenvalues.
- q: "Which statements about PCA are true? Select all that apply."
  type: multi
  options: ["The principal components are eigenvectors of the covariance matrix", "Keeping the top $k$ components minimises the total squared reconstruction error among all $k$-dimensional subspaces", "PCA's components are unaffected by rescaling one feature", "The rows of `Vt` from the SVD of the centred data matrix are the principal components"]
  answer: [A, B, D]
  solution: |
    1. A is true: maximising $\mathbf{u}^\top S\mathbf{u}$ on the unit sphere gives $S\mathbf{u} = \lambda\mathbf{u}$.
    2. B is true: minimising reconstruction error is equivalent to maximising captured variance.
    3. C is false: rescaling a feature changes its variance and hence the components, which is why we standardise features with different units.
    4. D is true: with $\tilde X = U\Sigma V^\top$, $S = V(\Sigma^2/n)V^\top$, so the columns of $V$ (rows of `Vt`) are the eigenvectors.
- q: "k-means with $k = 2$ is run on lesson 1's two interleaving moons. What is the most likely result?"
  options: ["It separates the two moons perfectly", "It cuts the data roughly with a straight line, mixing the moons", "It fails to converge", "It puts all points in one cluster"]
  answer: B
  solution: |
    1. With two centroids, the boundary between clusters is the perpendicular bisector of the centroids: a straight line.
    2. The moons are not linearly separable, so a straight cut mixes them: **B**.
    3. C is wrong: Lloyd's algorithm always converges. D is wrong: each cluster keeps its points as long as its centroid is nearest to some of them.
:::

## Exercises

:::exercise [easy] The assignment step
Write `assign(X, C)` returning, for each row of `X`, the index of the nearest row of `C` (squared Euclidean distance; ties to the smaller
index). Use broadcasting.

```python starter
import numpy as np

def assign(X, C):
    pass
```

```python tests
import numpy as np
X = np.array([[0.0, 0.0], [0.9, 0.0], [5.0, 5.0], [2.5, 0.0]])
C = np.array([[0.0, 0.0], [5.0, 0.0], [5.0, 5.0]])
assert assign(X, C).tolist() == [0, 0, 2, 0], "2.5 is equidistant from centres 0 and 1: smaller index wins"
rng = np.random.default_rng(0)
X = rng.normal(size=(100, 3)); C = rng.normal(size=(4, 3))
ref = [int(np.argmin([np.sum((x - c) ** 2) for c in C])) for x in X]
assert assign(X, C).tolist() == ref
```

:::solution
```python
import numpy as np

def assign(X, C):
    D = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)    # (n, k)
    return D.argmin(axis=1)
```
`argmin` returns the first index of the minimum, which gives the tie rule. The broadcast creates an $n \times k \times d$ array; for very large
data you would use $\lVert\mathbf{x}\rVert^2 - 2\mathbf{x}^\top\boldsymbol{\mu} + \lVert\boldsymbol{\mu}\rVert^2$ instead, as in lesson 5's RBF kernel.
:::
:::

:::exercise [easy] The update step, with empty clusters
Write `update(X, labels, C_old)` returning the new centroids: the mean of the points in each cluster, but for a cluster with **no** points,
keep its old centroid `C_old[j]`. Do not modify `C_old`.

```python starter
import numpy as np

def update(X, labels, C_old):
    pass
```

```python tests
import numpy as np
X = np.array([[0.0, 0.0], [2.0, 0.0], [10.0, 10.0]])
C_old = np.array([[1.0, 1.0], [9.0, 9.0], [-5.0, -5.0]])
C = update(X, np.array([0, 0, 1]), C_old)
assert np.allclose(C, [[1.0, 0.0], [10.0, 10.0], [-5.0, -5.0]]), "cluster 2 is empty and keeps its centre"
assert np.allclose(C_old, [[1.0, 1.0], [9.0, 9.0], [-5.0, -5.0]]), "C_old must not change"
rng = np.random.default_rng(1)
X = rng.normal(size=(50, 2)); lab = rng.integers(0, 3, 50)
C = update(X, lab, np.zeros((3, 2)))
J_new = np.sum((X - C[lab]) ** 2)
for j in range(3):
    Cp = C.copy(); Cp[j] += 0.01
    assert np.sum((X - Cp[lab]) ** 2) > J_new, "the mean minimises the within-cluster sum of squares"
```

:::solution
```python
import numpy as np

def update(X, labels, C_old):
    C = C_old.copy()
    for j in range(len(C_old)):
        members = X[labels == j]
        if len(members) > 0:
            C[j] = members.mean(axis=0)
    return C
```
An empty cluster's mean is undefined (NumPy would return `nan` with a warning), and one `nan` centroid quietly breaks every later distance. Keeping
the old centroid is the simplest fix; another is to move it to the point currently farthest from its centroid, which also tends to lower $J$.
:::
:::

:::exercise [medium] k-means++ seeding
Write `kmeans_pp(X, k, rng)` returning a $k \times d$ array of initial centroids. Pick the first as `X[rng.integers(len(X))]`. Then, for each next
centroid, compute every point's squared distance $D^2$ to its nearest chosen centroid and pick index `rng.choice(len(X), p=D2 / D2.sum())`. Follow
exactly this order of random calls, so that results are reproducible.

```python starter
import numpy as np

def kmeans_pp(X, k, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X = np.vstack([rng.normal(c, 0.1, (30, 2)) for c in [[0, 0], [10, 0], [0, 10], [10, 10]]])
r = np.random.default_rng(42)
first = X[r.integers(len(X))]
C = kmeans_pp(X, 4, np.random.default_rng(42))
assert C.shape == (4, 2) and np.allclose(C[0], first), "first centre from rng.integers"
assert all(any(np.allclose(c, x) for x in X) for c in C), "centres are data points"
hits = 0
for s in range(50):
    C = kmeans_pp(X, 4, np.random.default_rng(s))
    hits += len({(int(round(c[0] / 10)), int(round(c[1] / 10))) for c in C}) == 4
assert hits >= 48, f"well-separated blobs should almost always get one seed each, got {hits}/50"
```

:::hint
Keep an array `D2` of each point's squared distance to the nearest chosen centre, starting with the distances to the first one, and after
adding a centre update it with `np.minimum(D2, new_distances)`. Points already chosen have $D^2 = 0$ and can never be picked again.
:::

:::solution
```python
import numpy as np

def kmeans_pp(X, k, rng):
    n = len(X)
    centres = [X[rng.integers(n)]]
    D2 = ((X - centres[0]) ** 2).sum(axis=1)
    for _ in range(1, k):
        idx = rng.choice(n, p=D2 / D2.sum())
        centres.append(X[idx])
        D2 = np.minimum(D2, ((X - X[idx]) ** 2).sum(axis=1))
    return np.array(centres)
```
After the first seed lands in one blob, every point of that blob has a tiny $D^2$ (about $0.01$-scale), while points in the other blobs have
$D^2 \approx 100$ or more, so the next seed lands in another blob with near certainty. Uniform random seeding, by contrast, puts two seeds in the
same blob quite often (with four equal blobs, the chance that four uniform picks hit four different blobs is only $4!/4^4 \approx 9\%$).
:::
:::

:::exercise [medium] PCA by the SVD
Write `pca(X, k)` returning `(mean, components, ratio)`: the column means, a $k \times d$ array whose rows are the top $k$ principal directions, and the
explained-variance ratios of those $k$ components. Use `np.linalg.svd` on the centred data. Also write `project(X, mean, components)` returning the
$n \times k$ scores.

```python starter
import numpy as np

def pca(X, k):
    pass

def project(X, mean, components):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
X = rng.normal(size=(300, 4)) @ np.diag([5.0, 2.0, 1.0, 0.2]) @ np.linalg.qr(rng.normal(size=(4, 4)))[0] + 7
mean, V, ratio = pca(X, 2)
assert V.shape == (2, 4) and np.allclose(V @ V.T, np.eye(2)), "components are orthonormal"
S = np.cov(X.T, bias=True); w, E = np.linalg.eigh(S)
assert np.allclose(np.abs(V @ E[:, ::-1][:, :2]), np.eye(2), atol=1e-8), "top eigenvectors of the covariance, up to sign"
assert np.allclose(ratio, w[::-1][:2] / w.sum()), "ratios from the eigenvalues"
Z = project(X, mean, V)
assert Z.shape == (300, 2) and np.allclose(Z.mean(axis=0), 0), "scores of centred data have mean 0"
assert np.allclose(Z.var(axis=0), w[::-1][:2]), "the variance of each score is its eigenvalue"
```

:::hint
`U, s, Vt = np.linalg.svd(X - mean, full_matrices=False)`; the eigenvalues are `s**2 / n`. The scores are `(X - mean) @ components.T`.
:::

:::solution
```python
import numpy as np

def pca(X, k):
    n = len(X)
    mean = X.mean(axis=0)
    U, s, Vt = np.linalg.svd(X - mean, full_matrices=False)
    lam = s ** 2 / n
    return mean, Vt[:k], lam[:k] / lam.sum()

def project(X, mean, components):
    return (X - mean) @ components.T
```
The SVD returns singular values in decreasing order, so the first $k$ rows of `Vt` are the top components. Each component is defined only up to
sign (if $\mathbf{u}$ is an eigenvector, so is $-\mathbf{u}$), which is why the test compares absolute values. The SVD route avoids forming
$\tilde X^\top\tilde X$, which would square the condition number.
:::
:::

:::exercise [hard] k-means with restarts
Write `kmeans_best(X, k, n_init, seed)` that runs Lloyd's algorithm `n_init` times, each time seeding with your k-means++ (use one generator
`rng = np.random.default_rng(seed)` for all runs) and iterating until the labels stop changing (at most 300 iterations, empty clusters keep their old
centre). Return `(C, labels, inertia)` of the run with the lowest inertia.

```python starter
import numpy as np

def kmeans_best(X, k, n_init, seed):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
true = np.array([[0, 0], [6, 0], [3, 5], [9, 5], [6, 10]])
X = np.vstack([rng.normal(c, 0.8, (40, 2)) for c in true])
C, lab, J = kmeans_best(X, 5, 10, 0)
assert C.shape == (5, 2) and lab.shape == (200,)
assert np.isclose(J, np.sum((X - C[lab]) ** 2)), "inertia must match the returned solution"
assert np.allclose(C, [X[lab == j].mean(0) for j in range(5)]), "at convergence every centre is the mean of its points"
d = ((C[:, None] - true[None]) ** 2).sum(-1)
assert np.all(d.min(axis=1) < 0.3) and len(set(d.argmin(axis=1))) == 5, "one centre near each true centre"
for s in range(5):
    _, _, J1 = kmeans_best(X, 5, 1, 100 + s)
    assert J <= J1 + 1e-9, "the best of 10 restarts is at least as good as a single run"
```

:::hint
Combine your `assign`, `update` and `kmeans_pp`. Inside one run: seed, then loop `labels = assign(X, C)`; stop if the labels equal the previous
labels; otherwise `C = update(X, labels, C)`. Compute the inertia at the end and keep the best run.
:::

:::solution
```python
import numpy as np

def _assign(X, C):
    return ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)

def _update(X, labels, C_old):
    C = C_old.copy()
    for j in range(len(C)):
        if np.any(labels == j):
            C[j] = X[labels == j].mean(axis=0)
    return C

def _kmeans_pp(X, k, rng):
    n = len(X)
    centres = [X[rng.integers(n)]]
    D2 = ((X - centres[0]) ** 2).sum(axis=1)
    for _ in range(1, k):
        idx = rng.choice(n, p=D2 / D2.sum())
        centres.append(X[idx])
        D2 = np.minimum(D2, ((X - X[idx]) ** 2).sum(axis=1))
    return np.array(centres, dtype=float)

def kmeans_best(X, k, n_init, seed):
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(n_init):
        C = _kmeans_pp(X, k, rng)
        labels = None
        for _ in range(300):
            new = _assign(X, C)
            if labels is not None and np.array_equal(new, labels):
                break
            labels = new
            C = _update(X, labels, C)
        J = np.sum((X - C[labels]) ** 2)
        if best is None or J < best[2]:
            best = (C, labels, J)
    return best
```
Stopping when the *labels* stop changing (rather than when the centroids stop moving) is exact: once the assignment repeats, the update produces
the same centroids, so nothing can change again. At that point each centroid is the mean of its points, which the second test checks. Restarts
cost $n_{\text{init}}$ times as much, but guard against the bad local minima you saw in the customer example.
:::
:::

:::exercise [hard] The silhouette score
Write `silhouette(X, labels)` returning the mean silhouette $\frac1n\sum_is_i$, with $a_i$ the mean Euclidean distance from point $i$ to the **other**
points of its cluster, $b_i$ the smallest mean distance from $i$ to the points of another cluster, and $s_i = (b_i - a_i)/\max(a_i, b_i)$. If point $i$ is
alone in its cluster, set $s_i = 0$. Assume at least two clusters.

```python starter
import numpy as np

def silhouette(X, labels):
    pass
```

```python tests
import numpy as np
X = np.array([[0.0], [1.0], [10.0], [11.0]]); lab = np.array([0, 0, 1, 1])
# point 0: a = 1, b = mean(10, 11) = 10.5 -> s = 9.5/10.5
s0 = 9.5 / 10.5; s1 = (9.5 - 1) / 9.5
assert np.isclose(silhouette(X, lab), (s0 + s1 + s1 + s0) / 4)
assert np.isclose(silhouette(np.array([[0.0], [5.0], [6.0]]), np.array([0, 1, 1])), (0 + (5 - 1) / 5 + (6 - 1) / 6) / 3), "singleton gets 0"
rng = np.random.default_rng(0)
B = np.vstack([rng.normal(c, 0.3, (40, 2)) for c in [[0, 0], [8, 0], [4, 7]]]); good = np.repeat([0, 1, 2], 40)
assert silhouette(B, good) > 0.8, "well-separated, correctly labelled blobs score near 1"
assert abs(silhouette(B, rng.integers(0, 3, 120))) < 0.1, "random labels score near 0"
```

:::hint
Build the full $n \times n$ distance matrix once: `D = np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1))`. For point $i$ and cluster $c$, the mean distance is
`D[i, labels == c].mean()`, except that for its own cluster you must exclude $D_{ii} = 0$: divide the sum by (size − 1).
:::

:::solution
```python
import numpy as np

def silhouette(X, labels):
    D = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).sum(axis=2))
    clusters = np.unique(labels)
    s = np.zeros(len(X))
    for i in range(len(X)):
        own = labels == labels[i]
        size = own.sum()
        if size == 1:
            continue                                  # s_i = 0 for a singleton
        a = D[i, own].sum() / (size - 1)              # excludes D[i, i] = 0
        b = min(D[i, labels == c].mean() for c in clusters if c != labels[i])
        s[i] = (b - a) / max(a, b)
    return s.mean()
```
The silhouette compares each point's cohesion ($a_i$) with its separation from the nearest rival cluster ($b_i$). With random labels both are
averages over random subsets of the same points, so they are nearly equal and $s_i \approx 0$. To choose $k$, compute the mean silhouette of the
best k-means solution for each candidate $k$ and take the maximum. Its cost is $O(n^2)$, so for large data sets it is computed on a random
sample.
:::
:::

:::summary
- **Unsupervised learning** finds structure without labels: **clustering**, **dimensionality reduction**, density estimation. Results are judged by stability and usefulness, not test accuracy.
- **k-means** minimises the within-cluster sum of squares; **Lloyd's algorithm** alternates assignment and mean updates, never increases the objective, and stops at a local minimum.
- Use **standardised** features, **k-means++** seeding and several **restarts**; choose $k$ with the **elbow** or the **silhouette**. k-means prefers compact, spherical clusters; Gaussian mixtures, DBSCAN and hierarchical clustering handle other shapes.
- **PCA** finds orthonormal directions of maximum variance: the eigenvectors of the covariance matrix, computed from the **SVD** of the centred data. Keeping the top $k$ also minimises the reconstruction error, which equals $n\sum_{j > k}\lambda_j$.
- Choose $k$ by **explained-variance ratio** or downstream validation; PCA can compress, **denoise** and visualise, but it is linear and variance is not the same as relevance.
:::
