---
title: "Vector search and vector databases"
minutes: 130
objectives:
  - "Compute exact nearest neighbours under cosine, inner-product and Euclidean similarity, and measure an approximate index by its recall"
  - "Explain why exact and tree-based search fail in high dimensions, and how locality-sensitive hashing trades recall for speed"
  - "Build an inverted-file (IVF) index and compress vectors with product quantisation"
  - "Explain graph indexes such as HNSW and search them with a beam search"
  - "Describe what a vector database adds to an index: updates, filtering, hybrid search, sharding and memory budgets"
---

An online shop wants its search box to understand "warm waterproof jacket for a hike in the rain", even
for products whose descriptions never use those words. A neural **embedding model** turns every product
description, and every query, into a vector of 768 numbers, placed so that texts with similar meanings
get nearby vectors. Search becomes geometry: find the product vectors closest to the query vector. With
100 million products, though, the vectors take 307 GB as 32-bit floats, and comparing a query with every
one of them means streaming 307 GB through the CPUs for *each* query, while the shop needs answers in 20
milliseconds at thousands of queries per second. The same problem sits behind recommendation systems,
image search, duplicate detection, and the retrieval step that feeds documents to large language models.
This lesson builds the indexes that answer it, approximately, in milliseconds, and the databases built
around them.

## Embeddings and similarity

An **embedding** is a vector $x \in \mathbb{R}^d$ produced by a model trained so that geometric closeness
reflects semantic similarity. Three similarity measures are common:

| Measure | Formula | Use |
|---|---|---|
| **inner product** | $\langle q, x \rangle = \sum_i q_i x_i$ | recommendation scores, models trained with dot products |
| **cosine similarity** | $\dfrac{\langle q, x \rangle}{\lVert q\rVert\,\lVert x\rVert}$ | text embeddings, where only direction matters |
| **Euclidean distance** | $\lVert q - x \rVert$ | image descriptors, and most index algorithms internally |

For **unit vectors** (normalised to length 1) they all agree: $\lVert q - x\rVert^2 = 2 - 2\cos(q, x)$, so
the nearest vector by distance is the most similar by cosine. Systems therefore normalise vectors once at
insertion and then use whichever is fastest.

The **$k$-nearest-neighbour ($k$-NN) query** returns the $k$ vectors most similar to the query. Exact
search is a matrix-vector product followed by a partial sort, $O(nd)$ work per query:

```python run
import numpy as np, time

rng = np.random.default_rng(0)
n, d = 100_000, 128
X = rng.normal(size=(n, d)).astype(np.float32)
X /= np.linalg.norm(X, axis=1, keepdims=True)          # normalise once
q = X[42] + 0.05 * rng.normal(size=d).astype(np.float32)   # a query near vector 42
q /= np.linalg.norm(q)

t = time.perf_counter()
scores = X @ q                                          # cosine = dot product for unit vectors
top = np.argpartition(-scores, 10)[:10]                 # the 10 best, unordered: O(n)
top = top[np.argsort(-scores[top])]                     # then order just those 10
dt = time.perf_counter() - t
print("top 5 ids:", top[:5].tolist(), " scores:", [round(float(s), 3) for s in scores[top[:5]]])
print(f"exact search over {n:,} x {d} floats: {dt * 1000:.1f} ms, {X.nbytes / 1e6:.0f} MB scanned")
d2 = ((X[top[:3]] - q) ** 2).sum(axis=1)
print("check ||q - x||^2 = 2 - 2 cos:", [round(float(v), 4) for v in d2], [round(float(v), 4) for v in 2 - 2 * scores[top[:3]]])
print(f"scaled to 100 million x 768: about {100e6 * 768 * 4 / 1e9:.0f} GB per query")
```

Vector 42 comes first, as it should. A hundred thousand vectors take milliseconds; a hundred million
would take seconds per query even on many cores, which is the gap approximate indexes close.

## Why approximate, and how to measure it

For low-dimensional data, tree indexes such as k-d trees find exact neighbours by pruning whole regions
of space. In high dimensions they stop working, because of the **curse of dimensionality**: as $d$ grows,
the distances from a query to all points concentrate around the same value (Kevin Beyer and colleagues,
*When Is "Nearest Neighbor" Meaningful?*, ICDT 1999), so no region can be ruled out and the tree visits
almost every leaf.

```python run
import numpy as np
rng = np.random.default_rng(1)
for d in (2, 10, 100, 1000):
    X = rng.random((2000, d))
    q = rng.random(d)
    dist = np.linalg.norm(X - q, axis=1)
    print(f"d = {d:4}: nearest / farthest distance = {dist.min() / dist.max():.3f}")
```

In two dimensions the nearest point is fifty times closer than the farthest; in a thousand, nearly as
far. (Real embeddings are less hopeless than uniform noise, because they lie near lower-dimensional
structures, but exact pruning still fails.) So vector search settles for **approximate nearest neighbours
(ANN)**: return *most* of the true top $k$, much faster.

The standard quality measure is **recall@$k$**: the fraction of the true $k$ nearest neighbours that the
index returns, averaged over test queries. Every ANN index has knobs that trade recall against **query
latency** (or throughput), and also against **memory** and **build time**. Comparisons such as Martin
Aumüller, Erik Bernhardsson and Alexander Faithfull's *ANN-Benchmarks* plot recall against queries per
second on standard datasets (SIFT1M, GloVe, Deep1B); a good index reaches 95% recall at 100 to 1,000 times
the speed of exact search.

There are three families of ANN index: **hashing**, **partitioning** (often with **quantisation**), and
**graphs**. We build one of each on the same data: 4,000 vectors in 32 dimensions, clustered like real
embeddings.

## Locality-sensitive hashing

A **locality-sensitive hash (LSH)** family makes similar vectors collide more often than dissimilar ones
(Piotr Indyk and Rajeev Motwani, STOC 1998). For cosine similarity, Moses Charikar's **random hyperplane**
hash (STOC 2002) draws a random vector $r$ and returns the bit $[\langle r, x\rangle > 0]$: which side of a
random hyperplane $x$ lies on. Two vectors at angle $\theta$ get different bits exactly when the
hyperplane passes between them, so

$$P[\text{same bit}] = 1 - \theta/\pi.$$

Concatenating $k$ such bits gives a bucket key; similar vectors share a bucket with probability
$(1-\theta/\pi)^k$, which falls quickly as $\theta$ grows, so a bucket holds mostly near neighbours. A
single table misses many true neighbours, so LSH builds $L$ independent tables and takes the union of the
query's buckets as **candidates**, which are then ranked exactly. Larger $k$ means fewer, purer candidates;
larger $L$ means higher recall and more memory.

```python run
import numpy as np

def data(n=4000, d=32, clusters=40, seed=0):
    rng = np.random.default_rng(seed)
    centres = rng.normal(size=(clusters, d))
    X = centres[rng.integers(0, clusters, n)] + 0.35 * rng.normal(size=(n, d))
    return X.astype(np.float32)

X = data()
rng = np.random.default_rng(1)
Q = X[rng.choice(len(X), 50, replace=False)] + 0.1 * rng.normal(size=(50, 32)).astype(np.float32)

def exact(q, k=10):
    return set(np.argsort(((X - q) ** 2).sum(axis=1))[:k].tolist())

def build(L, k, seed=0):
    r = np.random.default_rng(seed)
    tables = []
    for _ in range(L):
        P = r.normal(size=(X.shape[1], k))              # k random hyperplanes
        keys = (X @ P > 0) @ (1 << np.arange(k))        # k sign bits -> an integer key
        table = {}
        for i, key in enumerate(keys.tolist()):
            table.setdefault(key, []).append(i)
        tables.append((P, table))
    return tables

def search(tables, q, k=10):
    cand = set()
    for P, table in tables:
        key = int((q @ P > 0) @ (1 << np.arange(P.shape[1])))
        cand.update(table.get(key, []))
    cand = np.array(sorted(cand), dtype=int)
    if len(cand) == 0:
        return set(), 0
    best = cand[np.argsort(((X[cand] - q) ** 2).sum(axis=1))[:k]]
    return set(best.tolist()), len(cand)

print(" L  bits | recall@10 | candidates ranked (of 4,000)")
for L, k in [(1, 12), (4, 12), (8, 12), (8, 8)]:
    tables = build(L, k)
    res = [search(tables, q) for q in Q]
    recall = np.mean([len(r & exact(q)) / 10 for (r, _), q in zip(res, Q)])
    print(f"{L:2} {k:5} | {recall:9.2f} | {np.mean([c for _, c in res]):8.0f}")
```

One table finds a quarter of the true neighbours from about 16 candidates; eight tables of 8 bits find
nearly all of them from a few hundred. LSH has clean theory (provable sublinear query time for a given
approximation factor) and handles insertions trivially, but in practice it needs many tables, and so much
memory, to reach high recall. Partitioning and graph indexes usually beat it on real embeddings.

## Partitioning and compression: IVF and product quantisation

**Inverted file index (IVF).** Cluster the vectors with **k-means** into `nlist` cells; each centroid
keeps an **inverted list** of the vectors assigned to it. A query computes its distance to the centroids,
then scans only the `nprobe` nearest cells. Neighbours usually lie in the same or adjacent cells, so a few
probes find most of them while scanning a small fraction of the data. The knob is `nprobe`.

```python run
import numpy as np

def data(n=4000, d=32, clusters=40, seed=0):
    rng = np.random.default_rng(seed)
    centres = rng.normal(size=(clusters, d))
    return (centres[rng.integers(0, clusters, n)] + 0.35 * rng.normal(size=(n, d))).astype(np.float32)

def sqdist(A, B):                                         # all pairwise squared distances
    return (A ** 2).sum(1)[:, None] - 2 * A @ B.T + (B ** 2).sum(1)[None, :]

def kmeans(X, k, iters=10, seed=0):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)].copy()
    for _ in range(iters):
        a = sqdist(X, C).argmin(axis=1)
        for j in range(k):
            if (a == j).any():
                C[j] = X[a == j].mean(axis=0)
    return C, sqdist(X, C).argmin(axis=1)

X = data()
rng = np.random.default_rng(1)
Q = X[rng.choice(len(X), 50, replace=False)] + 0.1 * rng.normal(size=(50, 32)).astype(np.float32)
C, assign = kmeans(X, 64)
lists = [np.flatnonzero(assign == j) for j in range(64)]

print("nprobe | recall@10 | vectors scanned")
for nprobe in (1, 2, 4, 8, 64):
    rec, scanned = [], []
    for q in Q:
        probe = np.argsort(((C - q) ** 2).sum(axis=1))[:nprobe]
        cand = np.concatenate([lists[j] for j in probe])
        top = cand[np.argsort(((X[cand] - q) ** 2).sum(axis=1))[:10]]
        true = np.argsort(((X - q) ** 2).sum(axis=1))[:10]
        rec.append(len(set(top) & set(true)) / 10)
        scanned.append(len(cand))
    print(f"{nprobe:6} | {np.mean(rec):9.3f} | {np.mean(scanned):8.0f}")
```

Probing 2 of 64 cells already gives about 97% recall while scanning about 4% of the vectors. With
`nprobe = nlist` IVF is exact search.

**Product quantisation (PQ).** IVF reduces how many vectors are scanned; PQ shrinks each vector so that
scanning is cheap and the index fits in memory (Hervé Jégou, Matthijs Douze and Cordelia Schmid, *Product
Quantization for Nearest Neighbor Search*, TPAMI 2011). Split each $d$-dimensional vector into $m$
**subvectors** of $d/m$ dimensions. For each subspace, run k-means with 256 centroids, forming a
**codebook**. Encode a vector as the $m$ indices (one byte each) of its nearest centroid in each subspace.
A 768-dimensional float vector (3,072 bytes) becomes, with $m = 96$, 96 bytes: 32 times smaller.

The distance from a query to an encoded vector is computed by **asymmetric distance computation (ADC)**:
the query is *not* quantised. For each subspace $j$, precompute a **lookup table** $T_j[c] = \lVert
q^{(j)} - \text{codebook}_j[c]\rVert^2$ for all 256 centroids. Then the distance to any encoded vector is
the sum of $m$ table lookups, $\sum_j T_j[\text{code}_j]$: no floating-point vector arithmetic per
database vector at all. Because quantisation is lossy, systems retrieve, say, the top 100 by ADC and
**re-rank** them with full vectors (kept on SSD) to return the top 10.

```python run
import numpy as np

def data(n=4000, d=32, clusters=40, seed=0):
    rng = np.random.default_rng(seed)
    centres = rng.normal(size=(clusters, d))
    return (centres[rng.integers(0, clusters, n)] + 0.35 * rng.normal(size=(n, d))).astype(np.float32)

def sqdist(A, B):
    return (A ** 2).sum(1)[:, None] - 2 * A @ B.T + (B ** 2).sum(1)[None, :]

def kmeans(X, k, iters=8, seed=0):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)].copy()
    for _ in range(iters):
        a = sqdist(X, C).argmin(axis=1)
        for j in range(k):
            if (a == j).any():
                C[j] = X[a == j].mean(axis=0)
    return C, sqdist(X, C).argmin(axis=1)

X = data()
n, d = X.shape
m, sub = 8, d // 8                                       # 8 subvectors of 4 dimensions
books, codes = [], np.zeros((n, m), dtype=np.uint8)
for j in range(m):
    Cj, aj = kmeans(X[:, j * sub:(j + 1) * sub], 256, seed=j)
    books.append(Cj)
    codes[:, j] = aj
print(f"each vector: {d * 4} bytes as floats -> {m} bytes as PQ codes ({d * 4 // m}x smaller)")

rng = np.random.default_rng(1)
Q = X[rng.choice(n, 50, replace=False)] + 0.1 * rng.normal(size=(50, d)).astype(np.float32)
r10, r100 = [], []
for q in Q:
    T = np.stack([((books[j] - q[j * sub:(j + 1) * sub]) ** 2).sum(axis=1) for j in range(m)])  # m x 256
    adc = T[np.arange(m), codes].sum(axis=1)             # one lookup per subspace per vector
    order = np.argsort(adc)
    true = set(np.argsort(((X - q) ** 2).sum(axis=1))[:10].tolist())
    r10.append(len(set(order[:10].tolist()) & true) / 10)
    r100.append(len(set(order[:100].tolist()) & true) / 10)
print(f"recall@10 using PQ distances only:        {np.mean(r10):.2f}")
print(f"true top 10 found among the PQ top 100:   {np.mean(r100):.2f}  (re-rank these with full vectors)")
```

Ranking by compressed codes alone finds about half of the true top 10, because neighbours within a
cluster are closer together than the quantisation error; but the true top 10 are almost always among the
top 100 by ADC, and exact re-ranking of 100 vectors is cheap. **IVF-PQ** combines both: IVF chooses the
cells, PQ encodes the residual (vector minus centroid) inside them. This is the workhorse of billion-scale
search in the FAISS library (Jeff Johnson, Matthijs Douze and Hervé Jégou, *Billion-Scale Similarity
Search with GPUs*, 2017), where a lookup-and-add loop over byte codes runs at memory bandwidth.

## Graph indexes: HNSW

The most accurate in-memory indexes today are **proximity graphs**. Each vector is a node linked to some
of its near neighbours. A query starts at an entry node and walks **greedily**: move to whichever
neighbour is closest to the query, until no neighbour is closer. To avoid getting stuck in a local
minimum, the walk keeps a **beam** of the `ef` best nodes found so far, expanding the closest unexpanded
one each step, and stops when the closest unexpanded candidate is farther than the worst of the beam.
`ef` is the recall-versus-speed knob.

A graph of only nearest-neighbour links is not **navigable**: each cluster of similar vectors forms an
island, and a walk that starts in the wrong island never leaves it. Navigable graphs also need some
long-range links. **Hierarchical Navigable Small World (HNSW)** graphs (Yury Malkov and Dmitry
Yashunin, TPAMI 2020, first released in 2016) build them systematically: every vector is inserted at layer
0, and with exponentially decreasing probability also at layers 1, 2, and so on. Upper layers are sparse,
so their links are long; a search descends greedily through the layers, as in a skip list (dsa-230),
arriving at layer 0 already near the target. Each node keeps about $M$ links (typically 16 to 64), chosen
by a heuristic that prefers diverse directions over redundant close neighbours.

Here is the effect of long links on a plain graph, with the beam search that HNSW uses on each layer:

```python run
import heapq, numpy as np

def data(n=4000, d=32, clusters=40, seed=0):
    rng = np.random.default_rng(seed)
    centres = rng.normal(size=(clusters, d))
    return (centres[rng.integers(0, clusters, n)] + 0.35 * rng.normal(size=(n, d))).astype(np.float32)

X = data()
n = len(X)

def knn_graph(K, extra, seed=3):
    g = [set() for _ in range(n)]
    sq = (X ** 2).sum(axis=1)
    for s in range(0, n, 500):                            # exact K-NN, 500 rows at a time
        D = sq[s:s + 500, None] - 2 * X[s:s + 500] @ X.T + sq[None, :]
        D[np.arange(D.shape[0]), s + np.arange(D.shape[0])] = np.inf
        for r, row in enumerate(np.argpartition(D, K, axis=1)[:, :K]):
            for j in row.tolist():
                g[s + r].add(j); g[j].add(s + r)
    rng = np.random.default_rng(seed)
    for i in range(n):                                    # a few random long-range links
        for j in rng.choice(n, extra, replace=False).tolist():
            if j != i:
                g[i].add(j); g[j].add(i)
    return [sorted(s) for s in g]

def beam_search(graph, q, entry, ef, k):
    dist = lambda i: float(((X[i] - q) ** 2).sum())
    d0 = dist(entry)
    visited, comps = {entry}, 1
    candidates = [(d0, entry)]                            # min-heap: closest unexpanded first
    best = [(-d0, entry)]                                 # max-heap of the ef best found
    while candidates:
        dc, c = heapq.heappop(candidates)
        if len(best) >= ef and dc > -best[0][0]:
            break                                         # nothing left can improve the beam
        for nb in graph[c]:
            if nb not in visited:
                visited.add(nb)
                dn = dist(nb); comps += 1
                if len(best) < ef or dn < -best[0][0]:
                    heapq.heappush(candidates, (dn, nb))
                    heapq.heappush(best, (-dn, nb))
                    if len(best) > ef:
                        heapq.heappop(best)
    return [i for _, i in sorted((-d, i) for d, i in best)[:k]], comps

rng = np.random.default_rng(1)
Q = X[rng.choice(n, 50, replace=False)] + 0.1 * rng.normal(size=(50, 32)).astype(np.float32)
truth = [set(np.argsort(((X - q) ** 2).sum(axis=1))[:10].tolist()) for q in Q]
for extra, name in [(0, "8-NN links only     "), (2, "8-NN + 2 random links")]:
    g = knn_graph(8, extra)
    for ef in (10, 20, 50):
        res = [beam_search(g, q, 0, ef, 10) for q in Q]
        rec = np.mean([len(set(r) & t) / 10 for (r, _), t in zip(res, truth)])
        print(f"{name} ef={ef:3}: recall@10 {rec:.2f}, distances computed {np.mean([c for _, c in res]):5.0f} of {n}")
```

Without long links, the search is trapped in the entry node's cluster and almost always fails; with two
random long links per node, it reaches 96% recall at `ef = 20` while computing distances to about 7% of
the vectors. HNSW achieves this with far fewer distance computations on millions of vectors, because its
layers provide the long hops in an orderly way.

Graph indexes give the best recall per query time in memory, but they cost memory for links (on top of the
vectors), take long to build, and handle deletions awkwardly (removing a node can disconnect the graph, so
systems mark it deleted and repair or rebuild later). **DiskANN** (Suhas Jayaram Subramanya and
colleagues, NeurIPS 2019) adapts graph search to SSDs: compressed PQ codes stay in memory to guide the
walk, full vectors and links are read from SSD, and its Vamana graph is built to need few hops.

:::example Fitting 100 million vectors in memory
**Problem.** 100 million 768-dimensional embeddings. Estimate the memory of (a) a flat index of float32
vectors, (b) HNSW with $M = 32$ (layer 0 keeps $2M$ links of 4 bytes each), and (c) IVF-PQ with 64-byte
codes and 65,536 lists, and say which fits on a machine with 128 GB of RAM.

**Plan.** Multiply vector count by bytes per vector, add per-vector overheads (links, ids).

**Solution.**

```python run
n, d = 100_000_000, 768
flat = n * d * 4
hnsw = flat + n * 2 * 32 * 4                  # vectors plus layer-0 links (upper layers are small)
ivfpq = n * (64 + 8) + 65_536 * d * 4         # 64-byte code + 8-byte id per vector, plus centroids
for name, b in [("flat float32", flat), ("HNSW, M = 32", hnsw), ("IVF-PQ, 64 B codes", ivfpq)]:
    print(f"{name:20} {b / 1e9:7.1f} GB  {'fits' if b < 128e9 else 'does not fit'} in 128 GB")
```

1. Flat: $10^8 \times 768 \times 4$ bytes = 307 GB.
2. HNSW: the vectors plus about 26 GB of links: about 333 GB. HNSW over full vectors needs a cluster of
   machines (or vectors compressed to 8-bit or PQ inside the graph).
3. IVF-PQ: 72 bytes per vector plus 0.2 GB of centroids: about 7 GB, which fits easily, at the price of
   lower recall unless the top candidates are re-ranked with full vectors read from SSD.

**Check.** The 48-fold compression of PQ (3,072 bytes to 64) is what makes billion-scale search possible on
a few machines; the full vectors move to SSD and are touched only for re-ranking a few hundred candidates
per query. This is the design of DiskANN and of the IVF-PQ indexes in FAISS.
:::

## Vector databases

An index answers "nearest neighbours of $q$". A **vector database** (Milvus, Weaviate, Qdrant, Pinecone,
and vector support in PostgreSQL through pgvector, in Lucene-based search engines, and in most cloud
databases) wraps indexes with what applications need:

* **Records with metadata.** Each vector belongs to a record with an id and attributes (price, language,
  owner), stored alongside it.
* **Updates and deletes.** New vectors go to a small mutable segment searched by brute force or a small
  graph; segments are sealed, indexed and merged in the background, the LSM pattern again (data-360's
  lesson 3). Deletes are tombstones until a merge or rebuild.
* **Filtered search.** "Jackets similar to this one, under 100, in stock" combines similarity with a
  predicate. **Post-filtering** (search the index for the top $k'$, then drop non-matching results) can
  return too few results when the filter is selective; **pre-filtering** (find matching ids, then search
  only among them) is exact but loses the index's speed if the matching set is large. Modern engines
  choose by estimated selectivity, or **filter during the graph walk**, skipping non-matching nodes as
  results while still traversing through them.
* **Hybrid search.** Combine vector similarity with keyword relevance (BM25), often by **reciprocal rank
  fusion**: score each result by $\sum_{\text{lists}} 1/(60 + \text{rank})$ (Gordon Cormack, Charles
  Clarke and Stefan Büttcher, SIGIR 2009).
* **Sharding and replication.** Vectors are spread across shards; a query is sent to every shard (there is
  no key to route by), each returns its local top $k$, and a coordinator merges them: **scatter-gather**,
  whose latency is set by the slowest shard. Replicas add throughput and availability.

**Retrieval-augmented generation (RAG)** is now the most common use: a language model's prompt is extended
with the passages whose embeddings are nearest to the question, so the model can answer from documents it
was not trained on.

:::example Filtering: post-filter or pre-filter?
**Problem.** Each vector has a `category` attribute. A query wants the 10 nearest vectors of one category.
Compare post-filtering the index's top 100 with pre-filtering, for a common category (25% of vectors) and
a rare one (1%).

**Plan.** Simulate with exact search standing in for the index. Count how many results each strategy
returns and how many vectors it must compare.

**Solution.**

```python run
import numpy as np
rng = np.random.default_rng(5)
n, d = 20_000, 32
X = rng.normal(size=(n, d)).astype(np.float32)
category = rng.choice(["common", "rare", "other"], size=n, p=[0.25, 0.01, 0.74])
q = rng.normal(size=d).astype(np.float32)
dist = ((X - q) ** 2).sum(axis=1)

for cat in ("common", "rare"):
    match = np.flatnonzero(category == cat)
    true = match[np.argsort(dist[match])[:10]]
    top100 = np.argsort(dist)[:100]                       # what an ANN index would return
    post = [i for i in top100 if category[i] == cat][:10]
    pre = match[np.argsort(dist[match])[:10]]             # brute force over the matching subset
    print(f"{cat:6} ({len(match):5} matches): post-filter returns {len(post):2} results "
          f"({len(set(post) & set(true))} correct) | pre-filter returns {len(pre)} "
          f"after comparing {len(match):,} vectors")

# Scatter-gather over 4 shards gives the same answer as one big index:
shards = np.array_split(np.arange(n), 4)
local = [s[np.argsort(dist[s])[:10]] for s in shards]
merged = sorted(np.concatenate(local), key=lambda i: dist[i])[:10]
print("scatter-gather top 10 == global top 10:", list(merged) == list(np.argsort(dist)[:10]))
```

1. For the common category, the index's top 100 contain about 25 matches, so post-filtering returns a full
   and correct top 10 at the index's speed.
2. For the rare category, the top 100 contain about one match on average (here none): post-filtering returns too few results.
   Pre-filtering finds the exact answer by comparing only the 200 or so matching vectors, which is cheap
   *because* the filter is selective.

**Check.** The two strategies fail in opposite regimes, which is why databases estimate the selectivity
of the filter (lesson 5 of data-360 again) and pick a strategy per query, or filter inside the graph walk.
The last line confirms that merging each shard's local top 10 gives the global top 10: no global
neighbour can be missing from its own shard's local top 10.
:::

:::warning Common mistakes
- **Mixing similarity measures.** An index built for Euclidean distance on unnormalised vectors does not
  return cosine neighbours. Normalise at insertion if the model expects cosine.
- **Reporting latency without recall.** Any index is fast at 30% recall. Always quote recall@$k$ (measured
  against exact search on held-out queries) next to latency or throughput.
- **Tuning on the wrong queries.** Recall depends on the query distribution; tune `nprobe` or `ef` on real
  queries, not on database vectors re-used as queries (which trivially find themselves).
- **Post-filtering with a selective filter.** It silently returns fewer than $k$ results. Detect the
  shortfall and fall back to pre-filtering.
- **Forgetting the re-rank.** PQ distances are approximate; retrieve more candidates than you need and
  re-rank with full vectors.
- **Ignoring the embedding model.** No index fixes poor embeddings, and changing the model means
  re-embedding and re-indexing everything; vectors from two models are not comparable.
:::

:::quiz Quick check
- q: "For unit vectors, which statement about cosine similarity and Euclidean distance is true?"
  options: ["They can rank neighbours differently", "Squared distance equals 2 - 2 x cosine, so they give the same ranking", "Distance equals 1 - cosine", "Cosine is only defined in two dimensions"]
  answer: B
  solution: |
    1. Expand: ||q - x||^2 = ||q||^2 + ||x||^2 - 2<q, x>.
    2. For unit vectors that is 1 + 1 - 2 cos(q, x) = 2 - 2 cos.
    3. A decreasing function of cosine gives the same ordering: **B**. C omits the factor and the square; A is false for unit vectors (it can happen for unnormalised ones).
- q: "An index returns 7 of the true 10 nearest neighbours for one query and 9 for another. What is its recall@10 over these two queries?"
  options: ["0.7", "0.8", "0.9", "16"]
  answer: B
  solution: |
    1. Recall per query: 7/10 = 0.7 and 9/10 = 0.9.
    2. The average over queries is (0.7 + 0.9) / 2 = **0.8**.
- q: "Which changes typically raise recall at the cost of speed or memory? Select all that apply."
  type: multi
  options: ["Increasing `nprobe` in an IVF index", "Increasing `ef` in an HNSW search", "Adding more hash tables to an LSH index", "Using fewer bytes per vector in product quantisation"]
  answer: [A, B, C]
  solution: |
    1. A: more cells probed means more candidates scanned: higher recall, slower queries.
    2. B: a wider beam explores more of the graph: higher recall, more distance computations.
    3. C: each extra table adds candidates (higher recall) and memory.
    4. D: fewer bytes per vector is coarser quantisation, which *lowers* accuracy while saving memory.
- q: "Why does a graph built only from each vector's nearest neighbours perform badly for clustered data?"
  options: ["Distances are too expensive to compute", "Clusters form disconnected islands, so a greedy walk from an entry point in one cluster cannot reach the others", "Graphs cannot store float vectors", "Nearest-neighbour links are always symmetric"]
  answer: B
  solution: |
    1. Near neighbours of a vector in a tight cluster are all in the same cluster.
    2. With no links between clusters, the walk can only move within the entry point's cluster, so queries elsewhere fail.
    3. Long-range links (HNSW's upper layers, or random links) make the graph navigable: **B**.
:::

## Exercises

:::exercise [easy] Exact top-k by cosine
Write `top_k_cosine(q, X, k)` returning the indices (a Python list of ints) of the `k` rows of the NumPy
array `X` with the highest cosine similarity to `q`, best first, breaking ties by smaller index. Do not
assume the rows are normalised.

```python starter
import numpy as np

def top_k_cosine(q, X, k):
    pass
```

```python tests
import numpy as np
X = np.array([[1.0, 0.0], [0.0, 1.0], [2.0, 2.0], [-1.0, 0.0], [10.0, 0.5]])
assert top_k_cosine(np.array([1.0, 0.0]), X, 2) == [0, 4]
assert top_k_cosine(np.array([1.0, 1.0]), X, 1) == [2], "length must not matter"
assert top_k_cosine(np.array([0.0, 3.0]), X, 5)[-1] == 3
Y = np.array([[1.0, 1.0], [2.0, 2.0], [0.0, 1.0]])
assert top_k_cosine(np.array([1.0, 1.0]), Y, 2) == [0, 1], "ties by smaller index"
assert all(isinstance(i, int) for i in top_k_cosine(np.array([1.0, 0.0]), X, 3))
```

:::solution
```python
import numpy as np

def top_k_cosine(q, X, k):
    sims = (X @ q) / (np.linalg.norm(X, axis=1) * np.linalg.norm(q))
    order = np.lexsort((np.arange(len(X)), -sims))      # by -similarity, then by index
    return [int(i) for i in order[:k]]
```
Dividing by both norms turns the dot product into the cosine, so `[2, 2]` and `[1, 1]` score the same.
`np.lexsort` sorts by its *last* key first, so `-sims` is the primary key and the index breaks ties. For a
very large `X` you would use `np.argpartition` to find the top `k` in linear time and sort only those.
:::
:::

:::exercise [easy] Recall@k
Write `recall_at_k(approx, exact, k)`, where `approx` and `exact` are lists (one entry per query) of lists
of ids. For each query, recall is the number of ids among the first `k` of `approx` that also appear among
the first `k` of `exact`, divided by `k`. Return the mean over queries.

```python starter
def recall_at_k(approx, exact, k):
    pass
```

```python tests
assert recall_at_k([[1, 2, 3]], [[1, 2, 3]], 3) == 1.0
assert recall_at_k([[3, 2, 9]], [[1, 2, 3]], 3) == 2 / 3, "order does not matter"
assert recall_at_k([[1, 2], [5, 6]], [[1, 3], [5, 6]], 2) == 0.75
assert recall_at_k([[1, 2, 3, 4]], [[4, 3, 2, 1]], 2) == 0.0, "only the first k of each count"
assert recall_at_k([[]], [[1, 2]], 2) == 0.0, "returning nothing scores zero"
```

:::solution
```python
def recall_at_k(approx, exact, k):
    scores = [len(set(a[:k]) & set(e[:k])) / k for a, e in zip(approx, exact)]
    return sum(scores) / len(scores)
```
Recall ignores the order inside the top `k`, and divides by `k` rather than by the number returned, so
an index cannot score well by returning fewer results. The fourth test shows why both lists are cut at
`k`: the approximate list's best two (`1` and `2`) are not the true best two (`4` and `3`).
:::
:::

:::exercise [medium] Random-hyperplane LSH
Write `build_lsh(X, L, k, seed)` that builds `L` hash tables, each from `k` random hyperplanes drawn with
`np.random.default_rng(seed)` (normal entries); a vector's key in a table is its tuple (or integer) of `k`
sign bits. Write `lsh_candidates(index, q)` returning the sorted list of ids (Python ints) that share a
bucket with `q` in at least one table.

```python starter
import numpy as np

def build_lsh(X, L, k, seed):
    pass

def lsh_candidates(index, q):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
centres = rng.normal(size=(30, 24))
X = (centres[rng.integers(0, 30, 3000)] + 0.3 * rng.normal(size=(3000, 24))).astype(np.float32)
index = build_lsh(X, 8, 8, seed=1)
assert 17 in lsh_candidates(index, X[17]), "a stored vector always shares its own buckets"
qs = X[rng.choice(3000, 40, replace=False)] + 0.05 * rng.normal(size=(40, 24)).astype(np.float32)
rec, sizes = [], []
for q in qs:
    cand = lsh_candidates(index, q)
    assert cand == sorted(cand) and all(isinstance(i, int) for i in cand)
    true = set(np.argsort(((X - q) ** 2).sum(axis=1))[:10].tolist())
    rec.append(len(true & set(cand)) / 10)
    sizes.append(len(cand))
assert np.mean(rec) >= 0.8, f"recall too low: {np.mean(rec)}"
assert np.mean(sizes) < 750, f"too many candidates: {np.mean(sizes)}"
```

:::hint
For one table: `P = rng.normal(size=(d, k))`, then `bits = X @ P > 0` gives an `n x k` boolean array; turn
each row into a key with `tuple(row)` or `int(row @ (1 << np.arange(k)))`, and store a dict from key to list
of ids. Keep `P` with its dict so that queries use the same hyperplanes.
:::

:::solution
```python
import numpy as np

def build_lsh(X, L, k, seed):
    rng = np.random.default_rng(seed)
    weights = 1 << np.arange(k)
    index = []
    for _ in range(L):
        P = rng.normal(size=(X.shape[1], k))
        keys = (X @ P > 0) @ weights
        table = {}
        for i, key in enumerate(keys.tolist()):
            table.setdefault(key, []).append(i)
        index.append((P, table))
    return index

def lsh_candidates(index, q):
    cand = set()
    for P, table in index:
        key = int((q @ P > 0) @ (1 << np.arange(P.shape[1])))
        cand.update(table.get(key, []))
    return sorted(cand)
```
Each table puts a vector in the bucket named by which side of each of `k` random hyperplanes it lies on.
A near neighbour at a small angle $\theta$ lands in the query's bucket with probability
$(1 - \theta/\pi)^k$ per table, and the chance of missing it in all `L` tables shrinks geometrically with
`L`. Eight tables of eight bits reach high recall while returning only a small fraction of the 3,000
vectors as candidates, which are then ranked exactly.
:::
:::

:::exercise [medium] Searching an IVF index
Write `ivf_search(q, X, centroids, lists, nprobe, k)`: find the `nprobe` centroids nearest to `q`
(squared Euclidean distance), gather the ids in their inverted lists (`lists[j]` is a NumPy array of ids),
and return `(ids, scanned)`: the `k` gathered ids nearest to `q` as a list of ints, nearest first, and the
number of vectors whose distance was computed (not counting centroids).

```python starter
import numpy as np

def ivf_search(q, X, centroids, lists, nprobe, k):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
centres = rng.normal(size=(25, 16))
X = (centres[rng.integers(0, 25, 3000)] + 0.3 * rng.normal(size=(3000, 16))).astype(np.float32)
C = X[rng.choice(3000, 32, replace=False)].copy()
for _ in range(8):                                           # a few rounds of k-means
    a = ((X[:, None, :] - C[None]) ** 2).sum(-1).argmin(1)
    for j in range(32):
        if (a == j).any():
            C[j] = X[a == j].mean(0)
a = ((X[:, None, :] - C[None]) ** 2).sum(-1).argmin(1)
lists = [np.flatnonzero(a == j) for j in range(32)]
q = X[5] + 0.05
ids, scanned = ivf_search(q, X, C, lists, 32, 10)
exact = np.argsort(((X - q) ** 2).sum(1))[:10].tolist()
assert ids == exact and scanned == 3000, "probing every list is exact search"
recs = []
for i in range(0, 3000, 100):
    q = X[i] + 0.05 * rng.normal(size=16).astype(np.float32)
    ids, scanned = ivf_search(q, X, C, lists, 3, 10)
    assert scanned < 1000 and len(ids) == 10 and all(isinstance(x, int) for x in ids)
    exact = set(np.argsort(((X - q) ** 2).sum(1))[:10].tolist())
    recs.append(len(exact & set(ids)) / 10)
assert np.mean(recs) >= 0.9, np.mean(recs)
```

:::hint
`np.argsort(((centroids - q) ** 2).sum(axis=1))[:nprobe]` gives the lists to probe; `np.concatenate` joins
their id arrays.
:::

:::solution
```python
import numpy as np

def ivf_search(q, X, centroids, lists, nprobe, k):
    probe = np.argsort(((centroids - q) ** 2).sum(axis=1))[:nprobe]
    cand = np.concatenate([lists[j] for j in probe])
    d = ((X[cand] - q) ** 2).sum(axis=1)
    best = cand[np.argsort(d, kind="stable")[:k]]
    return [int(i) for i in best], len(cand)
```
The coarse step compares the query with 32 centroids instead of 3,000 vectors; the fine step scans only
the probed lists. Neighbours of a query usually sit in the cell of its nearest centroid or a neighbouring
cell, so three probes recover most of them while scanning about a tenth of the data. A query near a cell
boundary is the typical miss, which is why `nprobe` greater than 1 matters.
:::
:::

:::exercise [hard] Product quantisation with lookup tables
Using the given `kmeans`, write `pq_train(X, m, seed)` that splits the `d` columns into `m` equal
subspaces and trains a codebook of 256 centroids in each (call `kmeans(sub, 256, seed=seed + j)` for
subspace `j`), returning the list of codebooks; `pq_encode(X, books)` returning an `n x m` array of
`uint8` codes (nearest centroid per subspace); and `adc(q, codes, books)` returning a NumPy array of
approximate squared distances from `q` to every encoded vector, computed with one lookup table per
subspace.

```python starter
import numpy as np

def sqdist(A, B):
    return (A ** 2).sum(1)[:, None] - 2 * A @ B.T + (B ** 2).sum(1)[None, :]

def kmeans(X, k, iters=8, seed=0):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)].copy()
    for _ in range(iters):
        a = sqdist(X, C).argmin(axis=1)
        for j in range(k):
            if (a == j).any():
                C[j] = X[a == j].mean(axis=0)
    return C

def pq_train(X, m, seed=0):
    pass

def pq_encode(X, books):
    pass

def adc(q, codes, books):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
centres = rng.normal(size=(40, 32))
X = (centres[rng.integers(0, 40, 4000)] + 0.35 * rng.normal(size=(4000, 32))).astype(np.float32)
books = pq_train(X, 8, seed=0)
assert len(books) == 8 and books[0].shape == (256, 4)
codes = pq_encode(X, books)
assert codes.shape == (4000, 8) and codes.dtype == np.uint8
recon = np.hstack([books[j][codes[:, j]] for j in range(8)])
err = ((X - recon) ** 2).sum(1).mean() / ((X - X.mean(0)) ** 2).sum(1).mean()
assert err < 0.1, f"reconstruction error too high: {err}"
q = X[7] + 0.1
d = adc(q, codes, books)
assert d.shape == (4000,)
assert np.allclose(d, ((recon - q) ** 2).sum(1), rtol=1e-3, atol=1e-2), "ADC = distance to the reconstruction"
hits = []
for i in range(0, 4000, 200):
    q = X[i] + 0.1 * rng.normal(size=32).astype(np.float32)
    top100 = set(np.argsort(adc(q, codes, books))[:100].tolist())
    true = set(np.argsort(((X - q) ** 2).sum(1))[:10].tolist())
    hits.append(len(true & top100) / 10)
assert np.mean(hits) >= 0.9, np.mean(hits)
```

:::hint
Subspace `j` is columns `j * s` to `(j + 1) * s` with `s = d // m`. Encoding is `sqdist(sub, books[j]).argmin(1)`.
For ADC, build `T` of shape `m x 256` with `T[j] = ((books[j] - q_j) ** 2).sum(1)`; then
`T[np.arange(m), codes]` picks one entry per subspace for every vector (shape `n x m`), and `.sum(1)` adds
them.
:::

:::solution
```python
import numpy as np

def sqdist(A, B):
    return (A ** 2).sum(1)[:, None] - 2 * A @ B.T + (B ** 2).sum(1)[None, :]

def kmeans(X, k, iters=8, seed=0):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)].copy()
    for _ in range(iters):
        a = sqdist(X, C).argmin(axis=1)
        for j in range(k):
            if (a == j).any():
                C[j] = X[a == j].mean(axis=0)
    return C

def pq_train(X, m, seed=0):
    s = X.shape[1] // m
    return [kmeans(X[:, j * s:(j + 1) * s], 256, seed=seed + j) for j in range(m)]

def pq_encode(X, books):
    m = len(books)
    s = X.shape[1] // m
    codes = np.empty((len(X), m), dtype=np.uint8)
    for j, B in enumerate(books):
        codes[:, j] = sqdist(X[:, j * s:(j + 1) * s], B).argmin(axis=1)
    return codes

def adc(q, codes, books):
    m = len(books)
    s = len(q) // m
    T = np.stack([((B - q[j * s:(j + 1) * s]) ** 2).sum(axis=1) for j, B in enumerate(books)])
    return T[np.arange(m), codes].sum(axis=1)
```
Because squared Euclidean distance is a sum over coordinates, it splits exactly into a sum over
subspaces, and the distance from `q` to a reconstructed vector is the sum of `q`'s distances to the chosen
centroid in each subspace: precisely the table entries. So ADC is *exact* for the reconstruction and
approximate only through quantisation error. The table costs `256 x d` operations per query, after which
each database vector costs `m` byte lookups and additions, which is why IVF-PQ scans run at memory speed.
Re-ranking the top 100 with full vectors then recovers the true top 10.
:::
:::

:::exercise [hard] Beam search on a proximity graph
Write `beam_search(graph, X, q, entry, ef, k)` where `graph[i]` lists the neighbours of node `i`. Keep a
min-heap of candidates to expand and a set of the `ef` best nodes found (by squared distance to `q`).
Repeatedly expand the closest unexpanded candidate; stop when it is farther than the worst of the `ef`
best (and the beam is full); a neighbour joins both structures if the beam is not full or it is closer than
the beam's worst. Return `(ids, comps)`: the `k` nearest found (ints, nearest first) and the number of
distance computations (each visited node, including the entry, once).

```python starter
import heapq
import numpy as np

def beam_search(graph, X, q, entry, ef, k):
    pass
```

```python tests
import numpy as np
X = np.array([[float(i), 0.0] for i in range(10)])
path = [[i - 1, i + 1] if 0 < i < 9 else ([1] if i == 0 else [8]) for i in range(10)]
ids, comps = beam_search(path, X, np.array([6.2, 0.0]), 0, 2, 2)
assert ids == [6, 7], ids
assert comps <= 10
rng = np.random.default_rng(0)
centres = rng.normal(size=(30, 24))
Y = (centres[rng.integers(0, 30, 3000)] + 0.3 * rng.normal(size=(3000, 24))).astype(np.float32)
sq = (Y ** 2).sum(1)
D = sq[:, None] - 2 * Y @ Y.T + sq[None, :]
np.fill_diagonal(D, np.inf)
nn = np.argpartition(D, 8, axis=1)[:, :8]
g = [set() for _ in range(3000)]
for i in range(3000):
    for j in nn[i].tolist() + rng.choice(3000, 2, replace=False).tolist():
        if j != i:
            g[i].add(int(j)); g[int(j)].add(i)
g = [sorted(s) for s in g]
recs, cs = [], []
for i in range(0, 3000, 75):
    q = Y[i] + 0.05 * rng.normal(size=24).astype(np.float32)
    ids, comps = beam_search(g, Y, q, 0, 40, 10)
    assert len(ids) == 10 and all(isinstance(x, int) for x in ids)
    true = set(np.argsort(((Y - q) ** 2).sum(1))[:10].tolist())
    recs.append(len(true & set(ids)) / 10); cs.append(comps)
assert np.mean(recs) >= 0.9, np.mean(recs)
assert np.mean(cs) < 750, np.mean(cs)
```

:::hint
Store the beam as a max-heap of `(-distance, id)` so that `-best[0][0]` is the worst distance in it. Keep a
`visited` set so that each node's distance is computed once. After the loop, sort the beam by distance and
return the first `k` ids.
:::

:::solution
```python
import heapq
import numpy as np

def beam_search(graph, X, q, entry, ef, k):
    def dist(i):
        return float(((X[i] - q) ** 2).sum())
    d0 = dist(entry)
    visited, comps = {entry}, 1
    candidates = [(d0, entry)]
    best = [(-d0, entry)]
    while candidates:
        dc, c = heapq.heappop(candidates)
        if len(best) >= ef and dc > -best[0][0]:
            break
        for nb in graph[c]:
            if nb in visited:
                continue
            visited.add(nb)
            dn = dist(nb)
            comps += 1
            if len(best) < ef or dn < -best[0][0]:
                heapq.heappush(candidates, (dn, nb))
                heapq.heappush(best, (-dn, nb))
                if len(best) > ef:
                    heapq.heappop(best)
    ranked = sorted((-d, i) for d, i in best)
    return [int(i) for _, i in ranked[:k]], comps
```
The candidate heap decides *where to look next* (always the most promising unexpanded node) and the beam
remembers *what was found*. The stopping rule is the key: once the nearest unexpanded candidate is farther
than everything in a full beam, expanding it cannot improve the beam, because in a good proximity graph
closer nodes are reached through closer nodes. On the path graph the walk marches from node 0 towards 6.2
and stops just past it. On the clustered data, the random links let the walk leave the entry's cluster, and
a beam of 40 reaches high recall while computing distances to well under a quarter of the vectors; HNSW's
layers replace the random links with a hierarchy that needs far fewer hops on millions of vectors.
:::
:::

:::summary
- **Embeddings** turn items into vectors whose closeness reflects similarity; for unit vectors, cosine,
  inner product and Euclidean distance give the same ranking.
- Exact $k$-NN costs $O(nd)$ per query, and tree indexes fail in high dimensions (**curse of
  dimensionality**), so systems use **approximate** indexes measured by **recall@$k$** against latency,
  memory and build time.
- **LSH** (random hyperplanes) hashes similar vectors to the same buckets across several tables; simple
  and update-friendly, but memory-hungry for high recall.
- **IVF** clusters vectors and probes the `nprobe` nearest cells; **product quantisation** compresses each
  vector to a few bytes and computes distances by **table lookups** (ADC); **IVF-PQ** with re-ranking scales
  to billions.
- **Graph indexes** (HNSW, DiskANN) walk a navigable proximity graph with a **beam search**; long-range
  links (HNSW's upper layers) make the graph navigable; `ef` trades recall for speed.
- **Vector databases** add records and metadata, LSM-style updates, **filtered** and **hybrid** search,
  and **scatter-gather** sharding around these indexes, and power retrieval-augmented generation.
:::
