---
title: "Scaling, emergence and data"
minutes: 110
objectives:
  - "Explain two current theories of where neural scaling exponents come from, and reproduce one in numpy"
  - "Distinguish genuine emergence from metric artefacts, and predict a 'sudden' ability from smooth per-token loss"
  - "Estimate the value of repeated data with a data-constrained scaling law"
  - "Simulate model collapse from training on generated data, and explain why accumulating real data prevents it"
  - "Identify open problems in scaling and data, labelled by how well established each claim is"
---

In 2022 a large study reported that language models could not do three-digit addition, or unscramble words, or answer
questions in Persian, until they reached a certain size, and then they suddenly could. If abilities appear without warning
as models grow, nobody can say what the next model will do before it is trained, which matters for science and for safety.
A year later another group re-analysed the same kind of data and argued that most of the "sudden" jumps were made by the
scoring rule, not the model. Both papers were careful, both were partly right, and the disagreement is a perfect entry point
to one of the most active research areas in AI: why scaling works, what it predicts, and what happens when the data runs out.

This lesson builds on ai-301 lesson 4, where you fitted $L = E + AN^{-\alpha}$ and derived the compute-optimal split between
parameters and tokens. Here the questions are the ones without settled answers.

## Why power laws? Two theories of the exponent

The empirical facts are robust: over many orders of magnitude, test loss falls as a power law in parameters $N$, data $D$
and compute $C$ (Hestness et al., *Deep Learning Scaling is Predictable, Empirically*, 2017; Kaplan et al., *Scaling Laws
for Neural Language Models*, 2020; Hoffmann et al., *Training Compute-Optimal Large Language Models*, 2022), with exponents
that differ by domain (text, images, code, speech) and are mostly between 0.05 and 0.5. **Why** a power law, and what sets
the exponent, is open. Two families of explanation are popular.

**The data manifold.** Suppose the inputs lie on a manifold of intrinsic dimension $d$ and the model is a piecewise
approximator that spends its $N$ parameters on cells covering the manifold. Each cell has linear size about $N^{-1/d}$, and
a smooth target is approximated within a cell with error proportional to a power of that size. Sharma and Kaplan, *Scaling
Laws from the Data Manifold Dimension* (2022), argued this gives $\alpha \approx 4/d$ for the cross-entropy loss and checked it
by measuring the intrinsic dimension of network representations. Bahri, Dyer, Kaplan, Lee and Sharma, *Explaining Neural
Scaling Laws* (2024), separated **variance-limited** regimes (one of $N$ or $D$ is effectively infinite, and loss approaches its
limit as $1/N$ or $1/D$) from **resolution-limited** regimes (the manifold story) where the exponents are small.

**Many skills with Zipfian frequencies.** Michaud, Liu, Girit and Tegmark, *The Quantization Model of Neural Scaling* (2023),
proposed that a task decomposes into discrete pieces of knowledge or skill, **quanta**, used with frequencies that follow a
power law $p_k \propto k^{-(\alpha + 1)}$. A model with capacity for $n$ quanta learns the $n$ most frequent ones; the
remaining loss comes from the examples that need the unlearned quanta:
$$
L(n) \propto \sum_{k > n} p_k \approx \int_n^\infty k^{-(\alpha+1)}\,dk \propto n^{-\alpha}.
$$
If the number of learnable quanta is proportional to $N$, the loss scales as $N^{-\alpha}$: smooth power-law scaling in
aggregate, built from many small **discrete** steps. Hutter, *Learning Curve Theory* (2021), gave a similar argument for the
data exponent with Zipf-distributed features.

```python run
import numpy as np

alpha = 0.5                                   # Zipf exponent of quanta use: p_k ~ k^-(alpha+1)
K = 10**6
k = np.arange(1, K + 1)
p = k ** -(alpha + 1.0); p /= p.sum()
tail = np.cumsum(p[::-1])[::-1]              # tail[n] = sum of p_k for k > n

ns = np.array([10, 30, 100, 300, 1000, 3000, 10000])
L = tail[ns]                                  # loss when the n most frequent quanta are learned
for n, l in zip(ns, L):
    print(f"quanta learned {n:6d}   loss {l:.5f}")
slope = np.polyfit(np.log(ns), np.log(L), 1)[0]
print(f"fitted exponent {-slope:.3f}  (theory: alpha = {alpha})")
```

The fitted exponent is close to $\alpha$ (slightly above because the Zipf tail is truncated at $K$). The quantization model
makes a striking prediction: if you could look at **individual** examples, their losses should drop in steps at particular
scales, while the average falls smoothly. Michaud et al. found some evidence of this by clustering examples by which
gradients they share; whether quanta are real units inside networks or a convenient fiction is **open**.

:::note What a theory of scaling would buy you
A predictive theory would tell you the exponent for a new domain before spending compute, say whether a data source
changes the exponent or only the constant, and say when a power law will **break**. Caballero, Gupta, Rish and Krueger,
*Broken Neural Scaling Laws* (2023), fitted smoothly broken power laws to many curves that bend; today such fits are
descriptive, not predictive.
:::

## Emergence: real, or a property of the ruler?

Wei et al., *Emergent Abilities of Large Language Models* (2022), defined an ability as **emergent** if it is not present in
smaller models but is present in larger ones, so that it cannot be predicted by extrapolating the performance of smaller
models. Plotted against model size on a log axis, accuracy on many BIG-bench tasks (Srivastava et al., *Beyond the
Imitation Game: Quantifying and extrapolating the capabilities of language models*, 2023) sat near chance and then shot up.

Schaeffer, Miranda and Koyejo, *Are Emergent Abilities of Large Language Models a Mirage?* (2023), pointed out that most of
these tasks used **exact match**: the answer scores 1 only if every token is right. Suppose the per-token probability of the
correct token improves smoothly with scale, $p(N) = e^{-L(N)}$ with $L(N) = AN^{-\alpha}$. An answer of $k$ tokens is exactly
right with probability
$$
\mathrm{EM}(N) = p(N)^k = \exp\!\big(-kAN^{-\alpha}\big),
$$
which stays near 0 while $kAN^{-\alpha} \gg 1$ and climbs to near 1 within a couple of orders of magnitude once $kAN^{-\alpha}$
falls below 1. A smooth improvement looks like a sudden jump through a **nonlinear metric**. With a continuous metric, such as
the per-token log-likelihood or the edit distance to the answer, the same models improve smoothly.

:::example The mirage, computed
**Problem.** A family of models has per-token loss $L(N) = 3000\,N^{-0.5}$ nats on the answer tokens of a 10-token arithmetic
task. Tabulate per-token accuracy and exact-match accuracy from $N = 10^6$ to $10^{12}$, and find where exact match crosses 50%.

**Plan.** Compute $p = e^{-L}$ and $\mathrm{EM} = p^{10}$ on a log grid; solve $\mathrm{EM} = 0.5$ analytically.

**Solution.**

```python run
import numpy as np

A, alpha, k = 3000.0, 0.5, 10
for N in 10.0 ** np.arange(6, 13):
    L = A * N ** -alpha
    p = np.exp(-L)
    em = p ** k
    print(f"N = 1e{int(np.log10(N)):2d}   per-token loss {L:6.3f}   per-token acc {p:5.3f}   exact match {em:6.4f}  " + "#" * int(40 * em))

N_half = (k * A / np.log(2)) ** (1 / alpha)      # solve k A N^-alpha = ln 2
print(f"exact match = 50% at N = {N_half:.2e}")
```

1. The per-token loss falls by the same factor, $\sqrt{10} \approx 3.2$, every decade: a straight line on a log-log plot, with
   no threshold anywhere.
2. Exact match is below 0.01% up to $N = 10^7$, then goes 5%, 39%, 74% over the next three decades. On a plot covering
   $10^6$ to $10^{12}$, almost all of the change happens in a window of two decades.
3. Solving $kAN^{-\alpha} = \ln 2$ gives $N_{1/2} = (kA/\ln 2)^{1/\alpha} \approx 1.9 \times 10^{9}$.

**Check.** Plot both on a log-$N$ axis and the exact-match curve looks emergent while the per-token curve is a gentle slope.
The **prediction** is the useful part: from small models alone you can fit $A$ and $\alpha$ on the per-token loss and
forecast the jump (exercise 6).
:::

The resolution is not "emergence is fake". **Established:** many reported jumps disappear or become predictable under
continuous metrics or with more model sizes sampled. **Still debated:** some abilities seem to require a qualitative change
in the network's computation (for example the formation of induction heads, which Olsson et al., *In-context Learning and
Induction Heads* (2022), showed happens in a sharp **phase change** during training; lesson 3 builds one by hand), and
downstream accuracy can depend on more than the pretraining loss. Ganguli et al., *Predictability and Surprise in Large
Generative Models* (2022), framed the policy-relevant version: the aggregate loss is predictable, specific capabilities
much less so. McKenzie et al., *Inverse Scaling: When Bigger Isn't Better* (2023), collected tasks where larger models do
**worse**, a reminder that "more capable" is not monotone on every task. Ruan, Maddison and Hashimoto, *Observational
Scaling Laws and the Predictability of Language Model Performance* (2024), showed that a few principal components of
benchmark scores across many public models predict downstream performance better than model size does.

**Grokking** is emergence in training time rather than model size. Power et al., *Grokking: Generalization Beyond
Overfitting on Small Algorithmic Datasets* (2022), trained small transformers on modular arithmetic: training accuracy hit
100% early, while test accuracy stayed at chance for thousands of steps and then jumped to 100%. Nanda et al. (lesson 3)
showed that a generalising circuit grows steadily the whole time and the jump happens when weight decay removes the
memorising solution: again, a smooth hidden quantity behind a sudden visible one.

## Data: quality, selection and repetition

Scaling laws treat data as an undifferentiated count of tokens $D$. In practice **which** tokens matters as much as how many.
Three threads of current research:

**Quality filtering and selection.** Training on web text filtered by a classifier that scores "educational value" (as in
Penedo et al., *The FineWeb Datasets: Decanting the Web for the Finest Text Data at Scale*, 2024) or on carefully generated
textbook-style text (Gunasekar et al., *Textbooks Are All You Need*, 2023) gives better models per token. Xie et al.,
*DoReMi: Optimizing Data Mixtures Speeds Up Language Model Pretraining* (2023), learned the mixture weights of data sources
with a small proxy model. How to choose data **in a principled way**, rather than by trial on proxies, is open.

**Beating the power law by pruning.** Sorscher, Geirhos, Shekhar, Ganguli and Morcos, *Beyond neural scaling laws: beating
power law scaling via data pruning* (2022), analysed a teacher-student perceptron in which you keep only a fraction of the
training examples, chosen by a difficulty score. With an ideal score, test error can fall **exponentially** in the number of
kept examples rather than as a power law. The best strategy flips with data size: with little data keep the easy examples,
with abundant data keep the hard ones. Achieving this on web-scale data needs a cheap, good difficulty score, and that is
**unsolved**.

**Repetition.** If unique data $U$ is limited, how much is a second, third or tenth pass worth? Muennighoff et al., *Scaling
Data-Constrained Language Models* (2023), trained hundreds of models and fitted an **effective data** formula. With $D$ total
tokens drawn from $U$ unique ones, so $R = D/U - 1$ repetitions beyond the first pass,
$$
D' = U + U R^{*}\left(1 - e^{-R/R^{*}}\right),
$$
with a fitted $R^* \approx 15$. Each extra epoch is worth a fraction $e^{-R/R^*}$ of fresh data: the first few repeats are
nearly as good as new tokens, and value saturates at $D' \to U(1 + R^*)$.

:::example How many epochs are worth it?
**Problem.** You have $U = 100$ billion unique tokens of a scarce language and budget for $D = 400$ billion training tokens
(4 epochs). How many effective tokens is that, and at how many epochs does an extra epoch become worth less than half an
epoch of fresh data? Use $R^* = 15$.

**Plan.** Plug into $D'$; the marginal value of repeats is $dD'/dD = e^{-R/R^*}$, which equals $\tfrac12$ at $R = R^* \ln 2$.

**Solution.**

```python run
import numpy as np

def effective_data(U, D, R_star=15.0):
    R = max(D / U - 1.0, 0.0)
    return U + U * R_star * (1 - np.exp(-R / R_star))

U = 100e9
for epochs in [1, 2, 4, 8, 16, 32, 64]:
    Dp = effective_data(U, epochs * U)
    print(f"{epochs:3d} epochs: D' = {Dp/1e9:7.1f} B effective tokens  ({Dp / (epochs * U):5.1%} of face value)")
R_half = 15.0 * np.log(2)
print(f"an extra epoch is worth half a fresh one after R = {R_half:.1f} repeats, i.e. about {R_half + 1:.0f} epochs")
```

1. Four epochs give $D' \approx 372$ billion effective tokens, 93% of face value.
2. Beyond roughly 11 epochs each pass is worth less than half a fresh epoch; by 64 epochs the total is only about 25% of face
   value.

**Check.** The asymptote is $U(1 + R^*) = 1.6$ trillion effective tokens: no amount of repetition beats 16 epochs' worth of
unique data. Treat the constant as a fit for one model family and setup, not a law of nature.
:::

How much human text is there? Villalobos et al., *Will we run out of data? Limits of LLM scaling based on human-generated
data* (2024), estimated the stock of public human-written text at a few hundred trillion tokens and projected, under their
central assumptions, that frontier training runs would use datasets of that size somewhere around the late 2020s. The
precise date is **speculative**; the direction (data, not compute, becoming the binding constraint for text) is widely
accepted and is why repetition, synthetic data and multimodal data are active research topics.

## Synthetic data and model collapse

If human text runs short, train on model-generated text? Shumailov et al., *AI models collapse when trained on recursively
generated data* (2024), showed that repeatedly training each generation on the previous generation's samples makes models
lose the **tails** of the distribution first and eventually collapse to a narrow mode. They called this **model collapse**.

The mechanism fits in a few lines. Fit a Gaussian by maximum likelihood to $n$ samples, sample $n$ new points from the fit,
refit, repeat. The estimated variance has $\mathbb E[\hat\sigma^2_{t+1}] = \frac{n-1}{n}\sigma_t^2$, and more importantly
$\mathbb E[\log \hat\sigma^2_{t+1}] < \log \sigma^2_t$ (Jensen's inequality on the noisy estimate), so $\log\sigma_t$ performs
a random walk with a downward drift and $\sigma_t \to 0$ almost surely. Estimation errors **compound** because each generation
treats the last one's mistakes as ground truth.

```python run
import numpy as np

rng = np.random.default_rng(0)
chains, n = 500, 20                       # 500 independent experiments, 20 samples per generation

for accumulate in [False, True]:
    pool = [rng.normal(0, 1, (chains, n))]  # generation 0: real data from N(0, 1)
    for g in range(1, 101):
        data = np.concatenate(pool, axis=1) if accumulate else pool[-1]
        mu, sd = data.mean(axis=1), data.std(axis=1)      # maximum-likelihood fit
        pool.append(rng.normal(mu[:, None], sd[:, None], (chains, n)))
        if g in (1, 10, 50, 100):
            label = "accumulate" if accumulate else "replace   "
            print(f"{label} generation {g:3d}: median fitted std {np.median(sd):.4f}")
```

With **replacement** (each generation sees only the previous generation's output) the fitted standard deviation decays from
1 to about 0.005 in 100 generations. With **accumulation** (each generation trains on all data so far, including the
original real samples) it stays close to 1. Gerstgrasser et al., *Is Model Collapse Inevitable? Breaking the Curse of
Recursion by Accumulating Real and Synthetic Data* (2024), proved the error stays bounded under accumulation for linear
models and confirmed it empirically for language models.

So the **established** part is narrow: recursive training on pure model output, without fresh real data, degrades. The
**open** part is broad: synthetic data that is filtered, verified (for example code that passes tests, or maths checked by a
proof assistant) or generated by a stronger model is used successfully, and lesson 4 shows that reinforcement learning on
self-generated, verified reasoning is a central technique. When synthetic data helps, and how to measure the diversity it
loses, are live questions.

## The frontier: status and open problems

| Claim | Status |
|---|---|
| Pretraining loss follows smooth power laws in $N$, $D$, $C$ over many orders of magnitude | **established** |
| The exponents come from data-manifold dimension or from Zipfian quanta | **competing hypotheses**, partial evidence for each |
| Many "emergent" jumps are artefacts of discontinuous metrics | **established** for many tasks |
| Some capabilities involve genuine qualitative transitions (phase changes in circuits) | **established** in small models (induction heads, grokking); **open** at scale |
| Downstream task performance is predictable before training | **partly**: from per-token loss or observational scaling, with large error bars |
| Data selection can beat power-law scaling | **theory** in toy models; **open** at web scale |
| A few epochs of repeated data are nearly as good as fresh data | **established** empirically for one family of setups |
| Recursive training on pure synthetic data collapses | **established**; accumulating real data prevents it |
| Text data will be the binding constraint within a few years | **projection**, sensitive to assumptions |

Open problems, each with a lead:

1. **Do quanta exist?** *Lead:* train a small transformer on a synthetic mixture of tasks whose frequencies follow a Zipf law
   (for example sparse parity problems of different sizes, as in Michaud et al.), and measure per-task loss against model
   size. Milestone: show step-like per-task curves whose average is a power law with the predicted exponent.
2. **Predicting the exponent.** *Lead:* measure the intrinsic dimension of a dataset (with the TwoNN estimator of Facco,
   d'Errico, Rodriguez and Laio, *Estimating the intrinsic dimension of datasets by a minimal neighborhood information*, 2017)
   for several image or text subsets, and test whether $\alpha \approx 4/d$ predicts the scaling exponent you measure with
   small models.
3. **Scalable pruning metrics.** *Lead:* reproduce Sorscher et al.'s perceptron result in numpy (it is a short simulation),
   then test self-supervised difficulty scores on a small image dataset such as CIFAR-10; milestone: a pruned subset whose
   learning curve is steeper than the unpruned one.
4. **Measuring what synthetic data loses.** *Lead:* extend the Gaussian simulation to a mixture or a Zipf distribution and
   track tail mass and diversity; then repeat with a character-level language model trained on its own samples, comparing
   replace, accumulate and verify-then-accumulate.
5. **Scaling laws for new axes.** Test-time compute, reinforcement learning steps and the number of retrieved documents are
   new scaling axes with few careful studies. *Lead:* Snell, Lee, Xu and Kumar, *Scaling LLM Test-Time Compute Optimally can
   be More Effective than Scaling Model Parameters* (2024), and lesson 4 of this module.

:::warning Common mistakes
1. **Calling an ability emergent from a few points on an exact-match plot.** Check a continuous metric, sample more model
   sizes, and see whether a smooth per-token trend predicts the jump.
2. **Extrapolating a power law past its break.** Fit on a range, hold out the largest runs, and report the extrapolation
   error; curves bend at irreducible loss, at data limits and at regime changes.
3. **Counting repeated tokens at face value.** Ten epochs of a dataset are worth far less than ten times the data; use an
   effective-data model or measure it.
4. **Reading model collapse as "synthetic data is always harmful".** The theorem is about recursive training without fresh
   real data and without selection. Filtering and verification change the picture.
5. **Comparing exponents across different loss definitions.** Nats per token, bits per byte and error rates scale
   differently; compare like with like.
:::

:::quiz Quick check
- q: "Per-token accuracy rises smoothly with scale. Why can exact-match accuracy on a 10-token answer look like a sudden jump?"
  options: ["Exact match is $p^{10}$, which stays near 0 until $p$ is close to 1 and then rises steeply", "Larger models use a different tokeniser", "Exact match is a continuous metric", "Per-token accuracy is computed only for large models"]
  answer: A
  solution: |
    1. All ten tokens must be right, so exact match is $p^{10}$ (assuming independence).
    2. For $p = 0.7$ that is 0.03; for $p = 0.95$ it is 0.60. A modest change in $p$ makes a huge change in $p^{10}$, all within a narrow range of scales: **A**.
    3. B is irrelevant to the argument; C is backwards (exact match is discontinuous); D is false.
- q: "In the quantization model, quanta are used with frequencies $p_k \\propto k^{-1.3}$. What loss exponent $\\alpha$ in $L \\propto n^{-\\alpha}$ does it predict?"
  options: ["0.3", "1.3", "2.3", "0.77"]
  answer: A
  solution: |
    1. The model writes $p_k \propto k^{-(\alpha+1)}$, so $\alpha + 1 = 1.3$ and $\alpha = 0.3$.
    2. Check: the tail sum $\sum_{k>n} k^{-1.3} \approx n^{-0.3}/0.3$, a power law with exponent 0.3: **A**.
    3. B and C confuse the frequency exponent with the loss exponent; D is $1/1.3$, which has no role here.
- q: "In the Gaussian model-collapse simulation, what keeps the fitted standard deviation close to its true value?"
  options: ["Training each generation on all data so far, including the original real samples", "Using more generations", "Replacing the data with the newest samples each time", "Fitting with the maximum-likelihood variance instead of the unbiased one"]
  answer: A
  solution: |
    1. Collapse comes from each generation treating the previous generation's estimation error as truth, with nothing pulling it back.
    2. Keeping the real data in the pool anchors every fit to the true distribution, so errors stay bounded: **A**.
    3. B makes collapse worse; C is the collapsing setup; D changes the drift slightly but the log-variance still random-walks to $-\infty$.
- q: "Which statements are well established, rather than hypotheses or projections? Select all that apply."
  type: multi
  options: ["Pretraining loss follows smooth power laws over many orders of magnitude", "Scaling exponents are set by the intrinsic dimension of the data manifold", "Recursive training on only the previous model's samples loses the tails and collapses", "Text data will run out in a specific year"]
  answer: [A, C]
  solution: |
    1. A is among the most reproduced findings in deep learning.
    2. B is one of two competing hypotheses with partial evidence.
    3. C is shown theoretically and empirically.
    4. D is a projection depending on assumptions about growth and the stock of text.
    5. So **A and C**.
:::

## Exercises

:::exercise [easy] Exact match from per-token accuracy
Write `exact_match(p, k)` returning the probability that all `k` tokens are correct when each is correct independently
with probability `p` (arrays allowed), and `p_needed(em, k)` returning the per-token accuracy needed to reach exact-match
accuracy `em`.

```python starter
import numpy as np

def exact_match(p, k):
    pass

def p_needed(em, k):
    pass
```

```python tests
import numpy as np
assert abs(exact_match(0.9, 10) - 0.9 ** 10) < 1e-12
assert np.allclose(exact_match(np.array([0.5, 1.0]), 3), [0.125, 1.0])
assert abs(p_needed(0.5, 10) - 0.5 ** 0.1) < 1e-12
assert abs(exact_match(p_needed(0.8, 20), 20) - 0.8) < 1e-12
```

:::solution
```python
import numpy as np

def exact_match(p, k):
    return np.asarray(p, dtype=float) ** k

def p_needed(em, k):
    return em ** (1.0 / k)
```
To reach 50% exact match on a 10-token answer you need $0.5^{0.1} \approx 0.933$ per token; for a 20-token answer, $0.966$.
Longer answers make the curve steeper and push the apparent threshold to larger models.
:::
:::

:::exercise [easy] Fitting a pure power law
Write `fit_power_law(N, L)` that fits $L = AN^{-\alpha}$ by least squares in log-log space and returns `(A, alpha)`.

```python starter
import numpy as np

def fit_power_law(N, L):
    pass
```

```python tests
import numpy as np
N = np.logspace(6, 9, 8)
A, alpha = fit_power_law(N, 12.0 * N ** -0.08)
assert abs(alpha - 0.08) < 1e-9 and abs(A - 12.0) < 1e-6
r = np.random.default_rng(0)
A2, a2 = fit_power_law(N, 5.0 * N ** -0.3 * np.exp(0.01 * r.normal(size=8)))
assert abs(a2 - 0.3) < 0.02, "noisy data should still give an exponent near 0.3"
```

:::solution
```python
import numpy as np

def fit_power_law(N, L):
    slope, intercept = np.polyfit(np.log(N), np.log(L), 1)
    return float(np.exp(intercept)), float(-slope)
```
Taking logarithms turns $L = AN^{-\alpha}$ into a line, $\log L = \log A - \alpha\log N$. This works only without an irreducible
term $E$; with one, fit $E + AN^{-\alpha}$ by nonlinear least squares as in ai-301 lesson 4, or the line will bend and the
exponent will be underestimated.
:::
:::

:::exercise [medium] The quantization model's exponent
Write `quanta_loss(n, alpha, K=10**6)` returning the loss $\sum_{k > n} p_k$ of a model that has learned the `n` most frequent
of `K` quanta with $p_k \propto k^{-(\alpha+1)}$ (normalised to sum to 1). Then write `measured_exponent(alpha)` that fits the
exponent from `n` in `[100, 300, 1000, 3000, 10000]`.

```python starter
import numpy as np

def quanta_loss(n, alpha, K=10**6):
    pass

def measured_exponent(alpha):
    pass
```

```python tests
import numpy as np
assert abs(quanta_loss(0, 0.5) - 1.0) < 1e-9, "with nothing learned the loss is the full mass"
assert quanta_loss(10, 0.5) > quanta_loss(100, 0.5) > 0
for a in [0.3, 0.6, 1.0]:
    m = measured_exponent(a)
    assert abs(m - a) < 0.1 * a + 0.02, f"alpha = {a}: measured {m:.3f}"
```

:::hint
Build the normalised `p` once with `np.arange(1, K + 1) ** -(alpha + 1)`. The loss for `n` learned quanta is `p[n:].sum()`
(Python indices start at 0, so `p[n:]` holds quanta $n+1, \dots, K$).
:::

:::solution
```python
import numpy as np

def quanta_loss(n, alpha, K=10**6):
    p = np.arange(1, K + 1, dtype=float) ** -(alpha + 1.0)
    p /= p.sum()
    return float(p[n:].sum())

def measured_exponent(alpha):
    ns = np.array([100, 300, 1000, 3000, 10000])
    L = np.array([quanta_loss(n, alpha) for n in ns])
    return float(-np.polyfit(np.log(ns), np.log(L), 1)[0])
```
The tail of a power law with exponent $\alpha + 1$ is a power law with exponent $\alpha$, so a Zipf distribution of skill
use turns "learn the next most useful skill" into a smooth power law in the number of skills learned. The measured value
sits slightly above $\alpha$ because truncating at $K$ removes some tail mass, which matters more for small $\alpha$.
:::
:::

:::exercise [medium] Replace versus accumulate
Write `final_std(accumulate, generations=60, n=20, chains=400, seed=0)` that runs the Gaussian recursive-training experiment
and returns the median fitted standard deviation after the last generation.

```python starter
import numpy as np

def final_std(accumulate, generations=60, n=20, chains=400, seed=0):
    rng = np.random.default_rng(seed)
    pool = [rng.normal(0, 1, (chains, n))]
    # your code here
    pass
```

```python tests
rep = final_std(False)
acc = final_std(True)
assert rep < 0.3, f"replacement should collapse, got {rep:.3f}"
assert acc > 0.8, f"accumulation should stay near 1, got {acc:.3f}"
assert final_std(False, generations=5) > rep, "collapse progresses with generations"
```

:::hint
Each generation: choose the data (`pool[-1]` or all of `pool` joined along axis 1), fit `mu` and `sd` per chain, and append
`rng.normal(mu[:, None], sd[:, None], (chains, n))` to the pool.
:::

:::solution
```python
import numpy as np

def final_std(accumulate, generations=60, n=20, chains=400, seed=0):
    rng = np.random.default_rng(seed)
    pool = [rng.normal(0, 1, (chains, n))]
    sd = None
    for _ in range(generations):
        data = np.concatenate(pool, axis=1) if accumulate else pool[-1]
        mu, sd = data.mean(axis=1), data.std(axis=1)
        pool.append(rng.normal(mu[:, None], sd[:, None], (chains, n)))
    return float(np.median(sd))
```
With replacement, each fit sees only $n$ points from the previous fit, so $\log\hat\sigma$ takes a random walk with drift about
$-1/n$ per generation and the median falls to about $e^{-3} \approx 0.05$ after 60 generations. With accumulation the pool
always contains the 20 real samples and the synthetic data around them is an increasingly good copy of them, so the fit is
anchored.
:::
:::

:::exercise [hard] The value of the next epoch
Using $D' = U + UR^*(1 - e^{-R/R^*})$ with $R = D/U - 1$, write `effective_data(U, D, R_star=15.0)`, then
`epochs_for_target(U, target, R_star=15.0)` returning the (possibly fractional) number of epochs $D/U$ needed to reach
`target` effective tokens, or `None` if the target is unreachable.

```python starter
import numpy as np

def effective_data(U, D, R_star=15.0):
    pass

def epochs_for_target(U, target, R_star=15.0):
    pass
```

```python tests
import numpy as np
U = 1e9
assert abs(effective_data(U, U) - U) < 1e-3, "one epoch is face value"
assert abs(effective_data(U, 4 * U) / (4 * U) - 0.93) < 0.01
e = epochs_for_target(U, 3e9)
assert abs(effective_data(U, e * U) - 3e9) < 1.0, "the epochs found must reach the target"
assert 3.0 < e < 3.5
assert epochs_for_target(U, 17e9) is None, "beyond U(1 + R*) nothing helps"
assert abs(epochs_for_target(U, U) - 1.0) < 1e-9
```

:::hint
Solve $D' = T$ for $R$: $1 - e^{-R/R^*} = (T/U - 1)/R^*$, so $R = -R^*\ln\!\big(1 - (T/U - 1)/R^*\big)$, valid when
$(T/U - 1)/R^* < 1$. Handle $T \le U$ separately.
:::

:::solution
```python
import numpy as np

def effective_data(U, D, R_star=15.0):
    R = max(D / U - 1.0, 0.0)
    return U + U * R_star * (1 - np.exp(-R / R_star))

def epochs_for_target(U, target, R_star=15.0):
    if target <= U:
        return target / U
    x = (target / U - 1.0) / R_star
    if x >= 1.0:
        return None
    R = -R_star * np.log(1.0 - x)
    return 1.0 + R
```
The function $D'(D)$ is increasing and concave with asymptote $U(1 + R^*)$, so it can be inverted in closed form below the
asymptote and not at all above it. Three effective "unique-data units" cost about 3.3 epochs; sixteen would cost infinitely
many. In a real project you would also fit $R^*$ for your own setting rather than borrow it.
:::
:::

:::exercise [hard] Forecast the jump
You are given per-token losses of small models (sizes `N_small`). Write `forecast_em(N_small, loss_small, N_big, k)` that
fits $L = AN^{-\alpha}$ to the small models and returns the predicted exact-match accuracy $e^{-kL(N)}$ at each size in
`N_big`. Then write `half_scale(N_small, loss_small, k)` returning the predicted size at which exact match reaches 50%.

```python starter
import numpy as np

def forecast_em(N_small, loss_small, N_big, k):
    pass

def half_scale(N_small, loss_small, k):
    pass
```

```python tests
import numpy as np
r = np.random.default_rng(1)
N_small = np.logspace(5, 7, 6)
true = lambda N: 3000.0 * N ** -0.5
loss_small = true(N_small) * np.exp(0.01 * r.normal(size=6))
N_big = np.array([1e8, 1e9, 1e10])
pred = forecast_em(N_small, loss_small, N_big, 10)
actual = np.exp(-10 * true(N_big))
assert np.all(np.abs(pred - actual) < 0.12), f"forecast {pred} vs actual {actual}"
h = half_scale(N_small, loss_small, 10)
assert 1e9 < h < 4e9, f"half scale {h:.2e}"
small_em = np.exp(-10 * loss_small)
assert small_em.max() < 0.01, "the small models alone show no ability at all"
```

:::hint
Fit in log-log space as in exercise 2. For the half scale solve $kAN^{-\alpha} = \ln 2$.
:::

:::solution
```python
import numpy as np

def _fit(N, L):
    slope, intercept = np.polyfit(np.log(N), np.log(L), 1)
    return np.exp(intercept), -slope

def forecast_em(N_small, loss_small, N_big, k):
    A, alpha = _fit(N_small, loss_small)
    return np.exp(-k * A * np.asarray(N_big, dtype=float) ** -alpha)

def half_scale(N_small, loss_small, k):
    A, alpha = _fit(N_small, loss_small)
    return float((k * A / np.log(2)) ** (1 / alpha))
```
None of the small models gets even 1% exact match, so on that metric they show nothing to extrapolate. Their per-token loss,
however, follows a clean power law, and pushing it through the exact-match formula forecasts the jump at about
$2 \times 10^{9}$ parameters. This is the core of the "mirage" argument and of observational-scaling methods: predict with a smooth
quantity, then transform. The forecast is only as good as two assumptions: that the power law continues, and that tokens are
independent (real errors are correlated, which usually makes exact match higher than $p^k$).
:::
:::

:::summary
- Scaling laws are robust, but **why** power laws arise is open; leading hypotheses are **data-manifold dimension**
  ($\alpha \approx 4/d$) and **Zipfian quanta** (frequencies $\propto k^{-(\alpha+1)}$ give loss $\propto n^{-\alpha}$).
- Many **emergent abilities** are produced by discontinuous metrics such as exact match ($p^k$); smooth per-token trends can
  forecast them. Genuine phase changes exist in training (induction heads, grokking).
- **Data quality and selection** matter as much as quantity; ideal pruning can beat power-law scaling in theory.
- **Repeated data** loses value as $e^{-R/R^*}$ per extra epoch ($R^* \approx 15$ in one large study): a few epochs are nearly
  free, many are nearly worthless.
- **Model collapse**: recursive training on pure model output random-walks the fitted distribution to a point; keeping real
  data in the mix prevents it.
- Label claims: power laws (established), exponent theories (competing), emergence artefacts (established for many tasks),
  data-exhaustion dates (projection).
:::
