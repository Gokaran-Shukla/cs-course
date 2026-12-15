---
title: "Project: Image compression and a movie recommender"
---

The singular value decomposition says that every matrix is a sum of rank-1 patterns, largest
first, and that keeping the first $k$ of them gives the best rank-$k$ approximation there is
(lesson 6). In this project you put that theorem to work twice. First you compress images: a
photo is a matrix, and a few dozen singular triples can store it recognisably in a fraction of the
space. Then you build a film recommender: a ratings table is a matrix with most entries missing,
and a low-rank matrix that agrees with the ratings you know is a prediction for the ones you
don't. Along the way you use projections and least squares (lessons 4 and 7), conditioning
(lesson 3) and plenty of NumPy. Build it yourself first; a reference solution is folded away at
the end.

## What you'll build

A Python module, `svdlab.py`, with two parts and a short written report.

**Part A: an image compressor.** Given a greyscale image (a 2-D array of brightness values from 0
to 1), it computes a rank-$k$ approximation, reports how much storage it saves and how much error
it makes, chooses the smallest $k$ that meets an error target, and shows the original beside
compressed versions:

```text
rank   storage   relative error
   5     3.9%        0.087
  10     7.8%        0.058
  20    15.7%        0.045
  50    39.1%        0.032
smallest k with error <= 0.05: 15
```

**Part B: a film recommender.** Given a users-by-films ratings matrix with missing entries (`nan`),
it holds back some known ratings as a test set, predicts every missing rating with a low-rank
model, measures the root-mean-square error (RMSE) of its predictions on the held-back ratings, and
recommends unseen films to a user:

```text
predict the global mean:            RMSE 1.18
mean + user and film offsets:       RMSE 1.06
iterative low-rank (rank 4):        RMSE 0.80
top 5 unseen films for user 0: [85, 63, 100, 34, 140]
```

**The report** (half a page, Markdown is fine) explains, with your own plots and numbers, how you
chose $k$ in each part and what the singular values told you.

## Specification

Everything runs in the browser, so you will generate data in code. Two generators are given here;
copy them into your module. `make_image` is the synthetic "photo" from lesson 6. `make_ratings`
builds a ratings table the way real ones behave: each user and film has a hidden position in a
small "taste space" (rank 4 here), plus a generosity offset per user and a popularity offset per
film; ratings are rounded to whole stars from 1 to 5, and only 10% of them are observed.

```python run
import numpy as np

def make_image(n=256, seed=0):
    y, x = np.mgrid[0:n, 0:n] / n
    img = 0.3 + 0.4 * x * (1 - y)                                    # lighting gradient
    img += 0.5 * ((x - 0.35)**2 + (y - 0.4)**2 < 0.04)               # bright disc
    img -= 0.3 * ((abs(x - 0.72) < 0.12) & (abs(y - 0.7) < 0.18))    # dark rectangle
    img += 0.08 * np.sin(40 * x) * (y > 0.85)                        # striped strip
    img += 0.02 * np.random.default_rng(seed).normal(size=(n, n))    # sensor noise
    return np.clip(img, 0, 1)

def make_ratings(n_users=300, n_films=200, rank=4, density=0.1, noise=0.5, seed=0):
    rng = np.random.default_rng(seed)
    P = rng.normal(size=(n_users, rank))              # users' hidden tastes
    Q = rng.normal(size=(n_films, rank))              # films' hidden qualities
    user_bias = rng.normal(0, 0.5, size=(n_users, 1))
    film_bias = rng.normal(0, 0.5, size=(1, n_films))
    true = 3.5 + user_bias + film_bias + 0.5 * P @ Q.T
    R = np.clip(np.round(true + noise * rng.normal(size=true.shape)), 1, 5)
    mask = rng.random(size=R.shape) < density         # which ratings we get to see
    return np.where(mask, R, np.nan), np.clip(true, 1, 5)

img = make_image()
R, truth = make_ratings()
print("image:", img.shape, " min", img.min().round(3), " max", img.max().round(3))
print("ratings:", R.shape, " observed:", np.count_nonzero(~np.isnan(R)), "of", R.size)
print("user 0's known ratings:", R[0][~np.isnan(R[0])])
```

Your module must provide these functions (you may add more):

**Part A**

1. `compress(img, k)` returns the factors `(Uk, sk, Vtk)` of the rank-`k` truncated SVD.
2. `decompress(Uk, sk, Vtk)` rebuilds the image, clipped to $[0, 1]$.
3. `storage_ratio(shape, k)` returns $k(m + n + 1)/(mn)$.
4. `relative_error(img, approx)` returns $\lVert \text{img} - \text{approx} \rVert_F / \lVert \text{img} \rVert_F$.
5. `choose_k(img, target)` returns the smallest $k$ whose rank-$k$ approximation has relative error at most `target`, **computed from the singular values alone** (Eckart–Young), without building any approximation.
6. A plot of the singular values on a logarithmic scale, and a figure showing the image at four ranks.

**Part B**

7. `split(R, test_fraction=0.1, seed=1)` returns a training matrix (with the test ratings replaced by `nan`) and the test set as three arrays: rows, columns and true values.
8. `rmse(pred, test)` returns the RMSE of a full prediction matrix on the test entries.
9. `baseline(train)` returns the prediction "global mean + user offset + film offset", with the offsets **damped** so that a user with two ratings does not get an extreme offset.
10. `low_rank_predict(train, k)` returns a full prediction matrix from a rank-`k` model of the ratings (see the leads for two ways, and implement at least the iterative one). Keep the completion step in its own function, `hard_impute(M, k)`, that fills the `nan` entries of any matrix `M` with a rank-`k` fit, so you can test it on its own.
11. `recommend(pred, train, user, n=5)` returns the indices of the `n` films with the highest predicted rating that `user` has **not** rated.
12. Your chosen $k$ for Part B must be selected using a **validation** split carved out of the training data, never the test set.

## Leads

**First step.** Before writing any functions, play. Compute `np.linalg.svd(img, compute_uv=False)`
and plot it with `plt.semilogy`. Rebuild the image at ranks 1, 5 and 20 and look at them. For the
ratings, count how many each user and each film has (`(~np.isnan(R)).sum(axis=1)`), and look at a
histogram of the known ratings. Ten minutes of looking will save you an hour of debugging.

### Lead 1: the compressor

`compress` and `decompress` are a few lines each; the work is in getting the shapes right.

:::hint
Use `full_matrices=False`, keep `U[:, :k]`, `s[:k]` and `Vt[:k]`, and rebuild with broadcasting:
`(Uk * sk) @ Vtk` scales column $i$ of `Uk` by $\sigma_i$. Clipping with `np.clip(..., 0, 1)` is
needed because a low-rank approximation can overshoot slightly below 0 or above 1. Lesson 6's
exercise "Truncate the SVD" is exactly this.
:::

### Lead 2: choosing k without trying every k

Eckart–Young gives the error of every rank at once: $\lVert A - A_k \rVert_F^2 = \sigma_{k+1}^2 +
\dots + \sigma_r^2$. So one SVD answers `choose_k` for any target.

:::hint
With `s` the singular values, the squared error of rank $k$ is `(s[k:]**2).sum()`. Compute all of
these at once with a reversed cumulative sum: `np.cumsum((s**2)[::-1])[::-1]` gives, at position
$i$, the sum of $\sigma_j^2$ for $j \ge i$. Divide the square root by $\lVert A \rVert_F =
\sqrt{\sum\sigma_j^2}$ and find the first $k$ under the target. Check your answer by actually
building the approximations at $k$ and $k - 1$. (Clipping changes the error very slightly; mention
it in your report.)
:::

### Lead 3: what does "storage" really mean?

$k(m + n + 1)$ numbers sounds small, but an image pixel is usually one byte (0 to 255), while a
NumPy float is eight. Measure the honest saving in **bytes**.

:::hint
The original 8-bit image needs $mn$ bytes. Store the factors as `float16` (2 bytes each) or
`float32` and compare `Uk.astype(np.float16).nbytes + ...` with `m * n`. Then rebuild from the
low-precision factors and measure the extra error. The singular values span a wide range, so
consider folding $\sqrt{\sigma_i}$ into both $\mathbf{u}_i$ and $\mathbf{v}_i$ before rounding the
factors, which keeps their entries a similar size.
:::

### Lead 4: honest evaluation for the recommender

A recommender is only as good as its predictions of ratings it has **not** seen. Hold some back.

:::hint
`rows, cols = np.nonzero(~np.isnan(R))` lists the known entries. Choose a random 10% of them with
a seeded generator, copy `R`, and set those entries to `np.nan` in the copy. Keep the true values
for scoring. To tune $k$, apply the same `split` again **to the training matrix** to get a
validation set; only touch the test set once, at the very end. RMSE is
`np.sqrt(np.mean((pred[rows, cols] - values)**2))`.
:::

### Lead 5: the baseline you must beat

Before any linear algebra, predict each rating as "global mean + how generous this user is + how
popular this film is". Surprisingly hard to beat by much, and the low-rank model works on what is
left over.

:::hint
Let $\mu$ be the mean of the known training ratings. A user's offset is the average of
$r_{ui} - \mu$ over their known ratings, but divide the sum by (count + $\beta$) with a damping
constant like $\beta = 5$ rather than by the count, so users with few ratings stay near 0 (this is
ridge regression from lesson 7, in its simplest form). Then compute film offsets from what is left,
$r_{ui} - \mu - b_u$. Compare with predicting $\mu$ everywhere: the offsets should cut the RMSE
noticeably.
:::

### Lead 6: a low-rank model of the leftovers

Subtract the baseline from the known ratings to get **residuals**. The hidden tastes live in the
residual matrix, which should be approximately low-rank. The problem: most of its entries are
unknown, and the SVD needs every entry.

:::hint
The quick version fills unknown residuals with 0 and takes a truncated SVD. Try it: it helps a
little, but it treats "unknown" as "exactly average", which pulls every prediction towards the
baseline. The better version is **iterative imputation** (often called hard-impute): start with
$Z = 0$; repeat (a) fill the unknown entries of the residual matrix with the current $Z$, keeping
the known ones; (b) set $Z$ to the rank-$k$ truncated SVD of the filled matrix. Twenty to fifty
rounds are plenty here. Each step is a projection onto the set of rank-$k$ matrices (lesson 6)
followed by putting the known data back, and it converges to a low-rank matrix that fits the known
residuals.
:::

### Lead 7: choosing k, and what goes wrong when k is too big

Plot validation RMSE against $k$ for the iterative method. With too small a $k$ the model cannot
represent the tastes; with too large a $k$ it starts fitting noise in the few known ratings
(overfitting, lesson 7).

:::hint
On the generated data, the validation curve should have a clear minimum near the true rank. A
popular refinement is **soft-impute**: instead of keeping the top $k$ singular values unchanged,
shrink every singular value by a constant, $\sigma_i \to \max(\sigma_i - \lambda, 0)$, which is to
the SVD what ridge is to least squares. Try a few $\lambda$ values with a generous $k$ and compare.
Also clip final predictions to the rating range $[1, 5]$.
:::

### Lead 8: recommending, and explaining

A recommendation list is the films a user has not rated, sorted by predicted rating.

:::hint
Set the scores of films the user has already rated to `-np.inf` and use `np.argsort(...)[::-1][:n]`.
To explain a recommendation, use the film factors: the rows of $V_k\Sigma_k^{1/2}$ place each film in
taste space, and cosine similarity (lesson 1) finds the films the user rated highly that are
nearest to the recommended one ("because you liked film 12 and film 40").
:::

## How to test

| Test | What to do | Expected |
|---|---|---|
| Full rank is lossless | `decompress(*compress(img, 256))` | equals `img` to about $10^{-12}$ |
| Eckart–Young | compare `relative_error` at rank $k$ with $\sqrt{\sum_{i>k}\sigma_i^2}/\lVert A\rVert_F$ | equal (before clipping) |
| `choose_k` is minimal | error at `choose_k(img, t)` and at one rank less | first $\le t$, second $> t$ |
| Storage | `storage_ratio((256, 256), 20)` | $20 \cdot 513 / 65536 \approx 0.157$ |
| A rank-1 image | `np.outer(a, b)` for random positive `a`, `b` | `choose_k(..., 1e-10) == 1` |
| Split is a partition | count known entries in train plus test | equals the count in `R`; no overlap |
| Baseline beats the mean | RMSE of `baseline` vs predicting $\mu$ | noticeably lower |
| Recovering a planted matrix | hide 10% of the entries of an exact rank-3 matrix (say $100 \times 80$) and run the iterative completion step alone, without the baseline or clipping, with $k = 3$ | hidden entries recovered to about $10^{-10}$ or better |
| Recommendations are unseen | every index from `recommend` | is `nan` in that user's training row |
| No test leakage | search your code for where `test` is used | only in the final evaluation |

The "planted matrix" test is the most convincing one: if your method cannot recover a matrix that
really is low-rank, it will not work on ratings.

## Stretch goals

* **Colour.** Compress an RGB image (shape $m \times n \times 3$). Compare three separate SVDs, one
  per channel, with a single SVD of the $m \times 3n$ matrix of channels side by side. Which needs
  fewer numbers for the same error?
* **Tiles.** Split the image into $32 \times 32$ blocks and compress each block with its own rank.
  Does choosing the rank per block (more for busy blocks, fewer for flat ones) beat one global SVD at
  the same storage? This is the idea behind adaptive codecs.
* **Your own photos.** On your own computer, load a photo with `matplotlib.pyplot.imread`, convert
  it to grey, and repeat Part A. Real photos have slower-decaying singular values than the synthetic
  image: how does that change your choice of $k$?
* **Alternating least squares.** Fit the factors directly: with film factors fixed, each user's
  factor is a small ridge regression on that user's known ratings (lesson 7), and vice versa. It
  never fills in unknown entries, so it scales to huge, very sparse tables.
* **Cold start.** How should you recommend to a new user with two ratings? Try folding them into
  the existing film factors with one small least-squares solve.
* **Real data.** Repeat Part B on the MovieLens 100K data set from GroupLens (943 users, 1,682
  films, 100,000 ratings), working on your own computer. Expect the baseline to beat the global
  mean by a wide margin and a well-tuned low-rank model to improve on the baseline by a smaller but
  clear amount.

:::challenge Build your own
Low-rank structure is everywhere, and the SVD is the start of several active research areas. Here
are open-ended projects at this level, each with a concrete way in.

1. **Randomised SVD.** For a $10^5 \times 10^4$ matrix, even the thin SVD is slow, but you only want
   the top 50 singular triples. Randomised methods multiply the matrix by a random $n \times (k + p)$
   matrix, orthonormalise the result with QR (lesson 4), and do a small SVD in that subspace. *Lead:*
   read Halko, Martinsson and Tropp, "Finding structure with randomness" (SIAM Review, 2011),
   sections 1 and 4. First milestone: implement their basic range finder with two power iterations,
   and show on your test image that its top-20 singular values match `np.linalg.svd` to three digits
   while running faster on a $4000 \times 4000$ matrix. Compare with scikit-learn's `randomized_svd`.
2. **When is completion possible?** How many ratings must you see to recover a rank-$r$ matrix
   exactly? *Lead:* Candès and Recht, "Exact matrix completion via convex optimization" (2009), and
   Mazumder, Hastie and Tibshirani, "Spectral regularization algorithms for learning large incomplete
   matrices" (JMLR, 2010), which introduces soft-impute. First milestone: for planted rank-$r$
   $200 \times 200$ matrices, plot the recovery success rate against the fraction of entries
   observed, for $r = 2, 5, 10$, and look for the sharp threshold the theory predicts.
3. **Netflix-style factorisation.** The Netflix Prize (2006 to 2009) made matrix factorisation
   famous. *Lead:* Koren, Bell and Volinsky, "Matrix factorization techniques for recommender
   systems" (IEEE Computer, 2009). First milestone: implement their biased factorisation model
   trained by stochastic gradient descent on MovieLens 100K, and compare its test RMSE with your
   iterative SVD. The Surprise library for Python gives reference implementations to check against.
4. **Eigenfaces.** Faces are vectors of pixels, and a few hundred principal components describe them
   well. *Lead:* Turk and Pentland, "Eigenfaces for recognition" (1991); use the Olivetti faces data
   set (scikit-learn's `fetch_olivetti_faces`, 400 images of 40 people). First milestone: compute
   the top 50 principal components with the SVD (lesson 6's PCA), display them as images, and
   recognise people by nearest neighbour in the 50-dimensional space; report accuracy against $k$.
5. **Low rank plus sparse.** Security-camera video stacked as columns of a matrix is low-rank (the
   static background) plus sparse (the people walking past). *Lead:* Candès, Li, Ma and Wright,
   "Robust principal component analysis?" (Journal of the ACM, 2011). First milestone: build a
   synthetic "video" (a fixed background plus a small moving square, 100 frames), implement
   principal component pursuit with the augmented Lagrangian (alternating) algorithm that the paper
   describes, and separate the square from the background.
6. **Meaning from word counts.** Latent semantic analysis applies a truncated SVD to a
   documents-by-words matrix, and documents about the same topic land close together even when they
   share no words. *Lead:* Deerwester and colleagues, "Indexing by latent semantic analysis" (1990);
   use the 20 Newsgroups data set (scikit-learn's `fetch_20newsgroups`) with `TfidfVectorizer` and
   `TruncatedSVD`. First milestone: for a few query documents, list the nearest five documents by
   cosine similarity in a 100-dimensional space, and measure how often they come from the same
   newsgroup.
:::

## Reference solution

Only open this after you have a working module of your own. Your numbers may differ slightly in
the last digits; the conclusions should not.

:::solution Show a reference solution
```python
import numpy as np

# ---------------------------------------------------------------- Part A: images
def make_image(n=256, seed=0):
    y, x = np.mgrid[0:n, 0:n] / n
    img = 0.3 + 0.4 * x * (1 - y)
    img += 0.5 * ((x - 0.35)**2 + (y - 0.4)**2 < 0.04)
    img -= 0.3 * ((abs(x - 0.72) < 0.12) & (abs(y - 0.7) < 0.18))
    img += 0.08 * np.sin(40 * x) * (y > 0.85)
    img += 0.02 * np.random.default_rng(seed).normal(size=(n, n))
    return np.clip(img, 0, 1)

def compress(img, k):
    U, s, Vt = np.linalg.svd(img, full_matrices=False)
    return U[:, :k], s[:k], Vt[:k]

def decompress(Uk, sk, Vtk):
    return np.clip((Uk * sk) @ Vtk, 0, 1)

def storage_ratio(shape, k):
    m, n = shape
    return k * (m + n + 1) / (m * n)

def relative_error(img, approx):
    return np.linalg.norm(img - approx) / np.linalg.norm(img)

def choose_k(img, target):
    s = np.linalg.svd(img, compute_uv=False)
    tail = np.cumsum((s**2)[::-1])[::-1]          # tail[i] = sum of s_j^2 for j >= i
    errors = np.sqrt(np.append(tail[1:], 0.0)) / np.sqrt(tail[0])   # errors[k-1] = error of rank k
    return int(np.argmax(errors <= target)) + 1

# ---------------------------------------------------------------- Part B: ratings
def make_ratings(n_users=300, n_films=200, rank=4, density=0.1, noise=0.5, seed=0):
    rng = np.random.default_rng(seed)
    P = rng.normal(size=(n_users, rank))
    Q = rng.normal(size=(n_films, rank))
    user_bias = rng.normal(0, 0.5, size=(n_users, 1))
    film_bias = rng.normal(0, 0.5, size=(1, n_films))
    true = 3.5 + user_bias + film_bias + 0.5 * P @ Q.T
    R = np.clip(np.round(true + noise * rng.normal(size=true.shape)), 1, 5)
    mask = rng.random(size=R.shape) < density
    return np.where(mask, R, np.nan), np.clip(true, 1, 5)

def split(R, test_fraction=0.1, seed=1):
    rng = np.random.default_rng(seed)
    rows, cols = np.nonzero(~np.isnan(R))
    held = rng.random(rows.size) < test_fraction
    train = R.copy()
    train[rows[held], cols[held]] = np.nan
    return train, (rows[held], cols[held], R[rows[held], cols[held]])

def rmse(pred, test):
    r, c, v = test
    return float(np.sqrt(np.mean((pred[r, c] - v)**2)))

def baseline(train, damping=5.0):
    known = ~np.isnan(train)
    mu = np.nanmean(train)
    dev = np.where(known, train - mu, 0.0)
    b_user = dev.sum(axis=1) / (known.sum(axis=1) + damping)
    dev2 = np.where(known, train - mu - b_user[:, None], 0.0)
    b_film = dev2.sum(axis=0) / (known.sum(axis=0) + damping)
    return mu + b_user[:, None] + b_film[None, :]

def hard_impute(M, k, iters=50, shrink=0.0):
    """Rank-k completion of M (nan = unknown); soft-impute if shrink > 0."""
    known = ~np.isnan(M)
    target = np.where(known, M, 0.0)
    Z = np.zeros_like(target)
    for _ in range(iters):
        filled = np.where(known, target, Z)           # known entries stay, unknown ones from Z
        U, s, Vt = np.linalg.svd(filled, full_matrices=False)
        s_k = np.maximum(s[:k] - shrink, 0.0)
        Z = (U[:, :k] * s_k) @ Vt[:k]                 # best rank-k fit (Eckart-Young)
    return Z

def low_rank_predict(train, k, iters=50, shrink=0.0):
    base = baseline(train)
    return np.clip(base + hard_impute(train - base, k, iters, shrink), 1, 5)

def recommend(pred, train, user, n=5):
    scores = np.where(np.isnan(train[user]), pred[user], -np.inf)
    return [int(i) for i in np.argsort(scores)[::-1][:n]]

# ---------------------------------------------------------------- the report's numbers
if __name__ == "__main__":
    img = make_image()
    print("rank   storage   relative error")
    for k in [5, 10, 20, 50]:
        err = relative_error(img, decompress(*compress(img, k)))
        print(f"{k:4}   {storage_ratio(img.shape, k):6.1%}      {err:.3f}")
    print("smallest k with error <= 0.05:", choose_k(img, 0.05))

    R, truth = make_ratings()
    train, test = split(R)
    fit, val = split(train, seed=2)                   # validation split inside the training data
    best_k = min(range(1, 9), key=lambda k: rmse(low_rank_predict(fit, k), val))
    print("k chosen on validation:", best_k)

    mu = np.nanmean(train)
    print(f"predict the global mean:            RMSE {rmse(np.full(R.shape, mu), test):.2f}")
    print(f"mean + user and film offsets:       RMSE {rmse(baseline(train), test):.2f}")
    pred = low_rank_predict(train, best_k)
    print(f"iterative low-rank (rank {best_k}):        RMSE {rmse(pred, test):.2f}")
    print("top 5 unseen films for user 0:", recommend(pred, train, 0))
```

How it fits together, and what the numbers say:

* **Part A.** One SVD gives every rank. `choose_k` never builds an approximation: by Eckart–Young
  the squared error of rank $k$ is the tail sum $\sum_{i>k}\sigma_i^2$, which a reversed cumulative
  sum provides for every $k$ at once. The singular values fall steeply for the first dozen ranks
  (the shapes) and then flatten into a slowly decaying floor (the noise), which is why the error
  improves quickly up to about rank 20 and slowly after it.
* **Part B.** The baseline removes the easy structure (generous users, popular films). The residuals
  are close to a rank-4 matrix observed through a small window of entries. Filling unknown entries
  with 0 and taking one SVD helps only a little (on this data, RMSE about 1.02 against 1.06 for the
  baseline), because the zeros drag the factors towards "no opinion". Iterating, so that each round
  fills the unknowns with the current low-rank guess, gets close to the true structure: about 0.80
  at rank 4. The noise in the data itself (about 0.54 RMSE between the true preferences and the
  rounded, noisy ratings) is a floor no method can beat.
* **Choosing $k$.** The validation curve has its minimum at or near the planted rank of 4. Larger
  ranks fit noise in the roughly 18 known ratings per user and get worse (about 0.96 at rank 8),
  which is overfitting exactly as in lesson 7; soft-impute's shrinkage reduces that damage.
* **Honesty.** The test set is touched once, in the last three lines. Every choice before that used
  the validation split carved out of the training data.
:::
