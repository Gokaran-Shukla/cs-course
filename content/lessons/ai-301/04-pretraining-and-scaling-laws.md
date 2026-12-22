---
title: "Pretraining and scaling laws"
minutes: 100
objectives:
  - "Describe the pretraining data pipeline, including filtering and near-duplicate detection with MinHash"
  - "Convert between loss, perplexity and bits per byte, and estimate training compute with $C \\approx 6ND$"
  - "Fit power-law scaling curves and use them to extrapolate"
  - "Derive the compute-optimal split between parameters and tokens, and explain why practice often departs from it"
---

Suppose you have a budget of $10^{24}$ floating-point operations, a few weeks on a few thousand accelerators and several million
dollars of electricity. Should you train a 500-billion-parameter model on 300 billion tokens, or a 70-billion-parameter model on
2 trillion? Get it wrong and you waste most of the budget. In 2020 the answer people believed led to GPT-3, with 175 billion
parameters trained on only 300 billion tokens; in 2022 a careful study showed that a model four times smaller, trained on four
times more data, would have been better for the same cost. What makes such a question answerable at all, *before* spending the
money, is one of the most surprising empirical facts in machine learning: the loss of a language model falls as a smooth,
predictable power law in its size, its data and its compute, over many orders of magnitude. This lesson is about pretraining
at scale and the laws that govern it.

## Pretraining data

**Pretraining** is the first and by far the most expensive stage: next-token prediction, exactly as in lesson 3, on a vast
general corpus. Everything else (instruction following, chat, tool use) is built on top of the knowledge and skills it creates.
Modern models train on trillions of tokens drawn from web crawls (the Common Crawl archive is the usual starting point), books,
encyclopaedias, scientific papers, code repositories and forums. Raw web text is mostly unusable, so the data pipeline matters as
much as the model:

1. **Extraction**: turn HTML into clean text, dropping menus, adverts and boilerplate.
2. **Language identification**: keep (or weight) the languages you want.
3. **Quality filtering**: heuristics (minimum length, ratio of letters to symbols, no lines ending in "lorem ipsum") and learned
   classifiers that score how much a page resembles reference text such as encyclopaedia articles or textbooks.
4. **Deduplication**: the web repeats itself enormously (licences, templates, mirrored pages). Duplicates waste compute, make
   models memorise and regurgitate text, and leak test sets into training data.
5. **Safety and privacy filtering**: remove personal information and unwanted content.
6. **Mixing**: choose how often each source is sampled; high-quality sources such as books or code are often seen more than once.

Exact duplicates are easy: hash each document and keep one per hash. **Near-duplicates** (the same article with a different
footer) need a similarity measure. Represent a document by its set of **shingles**, the overlapping $k$-grams of words or
characters; two documents are near-duplicates when the **Jaccard similarity** $J(S_1, S_2) = |S_1 \cap S_2|/|S_1 \cup S_2|$ of their
shingle sets is high. Comparing every pair of a billion documents is impossible, so pipelines use **MinHash** (Broder, 1997):
apply a random hash function $h$ to every shingle and keep the minimum. The key fact is
$$
\Pr\big[\min h(S_1) = \min h(S_2)\big] = J(S_1, S_2),
$$
because the minimum over the union is equally likely to be any element of the union, and the two minima agree exactly when that
element lies in the intersection. With $k$ independent hash functions, the fraction of agreeing minima estimates $J$ with standard
error about $\sqrt{J(1 - J)/k}$. Signatures are then grouped into buckets (locality-sensitive hashing) so that only documents
sharing a bucket are compared.

```python run
import numpy as np, zlib

def shingles(text, k=5):
    words = text.lower().split()
    return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}

P = (1 << 31) - 1                                                     # a prime; a * x stays below 2**62

def minhash(sh, a, b):
    x = np.array([zlib.crc32(s.encode()) % P for s in sh], dtype=np.uint64)
    return ((a[:, None] * x[None, :] + b[:, None]) % P).min(axis=1)   # h(x) = (a x + b) mod P, one minimum per (a, b)

rng = np.random.default_rng(0)
k = 256
a = rng.integers(1, P, k, dtype=np.uint64); b = rng.integers(0, P, k, dtype=np.uint64)

base = ("the river rose in the night and by morning the low fields were under water so the farmers "
        "moved their animals to the hill and waited for the rain to stop and the river to fall again")
docs = {"original": base,
        "new footer": base + " share this story with your friends",
        "light edit": base.replace("farmers", "villagers").replace("animals", "sheep"),
        "different": "a recipe for bread needs flour water salt and yeast and an oven that is very hot indeed"}
S = {name: shingles(t) for name, t in docs.items()}
sig = {name: minhash(s, a, b) for name, s in S.items()}
for name in ["new footer", "light edit", "different"]:
    true_j = len(S["original"] & S[name]) / len(S["original"] | S[name])
    est = (sig["original"] == sig[name]).mean()
    print(f"original vs {name:10s}: true Jaccard {true_j:.2f}, MinHash estimate {est:.2f}")
```

Deduplication reliably improves models; in one study (Lee and colleagues, 2022) it also cut the rate at which a model emitted
memorised training text roughly tenfold.

## Measuring a language model

The quantity pretraining minimises is the average cross-entropy per token, $\mathcal{L}$ in nats. Three other forms are common.

* **Perplexity** $= e^{\mathcal{L}}$: the size of a uniform distribution that would be equally uncertain. A perplexity of 20 means
  the model is, on average, as unsure as if it chose among 20 equally likely tokens.
* **Bits per token** $= \mathcal{L}/\ln 2$.
* **Bits per byte** (or per character) $= \mathcal{L}\cdot\frac{\text{tokens}}{\text{bytes}}\cdot\frac{1}{\ln 2}$. This is the only one of
  the four that can be compared across tokenisers: a model with longer tokens makes fewer, harder predictions, so its per-token
  loss is higher even if it compresses the text equally well. Bits per byte is also literally a compression rate: a language model
  driving an arithmetic coder compresses text to about that many bits per byte.

All of these must be measured on held-out text that the model has not trained on, and on text from the distribution you care
about. Loss is an excellent guide while training, but it is not the same as usefulness; lesson 7 covers evaluation properly.

## Counting compute

Lesson 2 showed that training costs about $6N$ floating-point operations per token for a model with $N$ parameters (2 for the
forward pass, 4 for the backward pass), plus a smaller attention term. Training on $D$ tokens therefore costs
$$
C \approx 6ND \ \text{FLOPs}.
$$
Hardware is rated in peak FLOP/s, but real training achieves only part of it, because of memory traffic, communication between
devices and pipeline bubbles. The fraction achieved is the **model FLOPs utilisation** (MFU); 35% to 55% is typical for large,
well-tuned runs.

:::example What did GPT-3 cost?
**Problem.** GPT-3 (Brown and colleagues, 2020) had 175 billion parameters and was trained on 300 billion tokens. Estimate the
training compute, and the time it would take on 1,024 accelerators with a peak of $10^{15}$ FLOP/s each, at 40% MFU.

**Plan.** $C = 6ND$; then divide by the sustained throughput, number of devices times peak times MFU.

**Solution.**

1. $C = 6 \times 1.75 \times 10^{11} \times 3 \times 10^{11} = 3.15 \times 10^{23}$ FLOPs.
2. Sustained throughput: $1024 \times 10^{15} \times 0.4 = 4.1 \times 10^{17}$ FLOP/s.
3. Time: $3.15 \times 10^{23}/4.1 \times 10^{17} = 7.7 \times 10^5$ s, about 9 days.

```python run
def train_flops(N, D):
    return 6 * N * D

def days(C, devices, peak, mfu):
    return C / (devices * peak * mfu) / 86400

runs = {"GPT-2 small, 10B tokens": (124e6, 10e9), "GPT-3": (175e9, 300e9),
        "Chinchilla": (70e9, 1.4e12), "8B model on 15T tokens": (8e9, 15e12)}
for name, (N, D) in runs.items():
    C = train_flops(N, D)
    print(f"{name:24s}: C = {C:.2e} FLOPs, {days(C, 1024, 1e15, 0.4):8.3g} days on 1024 devices at 40% MFU,"
          f" {D / N:6.0f} tokens per parameter")
```

**Check.** The published estimate for GPT-3 is $3.14 \times 10^{23}$ FLOPs, matching ours. The table also previews the rest of the
lesson: the tokens-per-parameter ratio varies by a factor of a thousand between these models, and the reasons are the subject of
the next two sections. (The hardware figures are round numbers for illustration, not any particular product.)
:::

## Scaling laws

In 2020 Kaplan and colleagues trained hundreds of transformer language models, from a few thousand to 1.5 billion non-embedding
parameters, and found that test loss follows power laws:
$$
\mathcal{L}(N) \approx \Big(\frac{N_c}{N}\Big)^{\alpha_N},\qquad
\mathcal{L}(D) \approx \Big(\frac{D_c}{D}\Big)^{\alpha_D},\qquad
\mathcal{L}(C) \approx \Big(\frac{C_c}{C}\Big)^{\alpha_C},
$$
with $\alpha_N \approx 0.076$, $\alpha_D \approx 0.095$ and $\alpha_C \approx 0.050$, each holding when the other resources are not the
bottleneck. On log-log axes each is a straight line, unbroken over six or more orders of magnitude. Architecture details (depth
versus width, number of heads) mattered very little by comparison. A power law means **constant returns per multiplicative
increase**: every tenfold increase in compute buys the same fractional reduction in loss, $10^{-0.05} \approx 0.89$, an 11% drop.

A pure power law tends to zero, but a language model's loss cannot fall below the entropy of the text itself, as in lesson 3's
grammar floor. Later work therefore fits laws with an **irreducible loss** $E$:
$$
\mathcal{L}(N) = E + \frac{A}{N^{\alpha}} .
$$
On log-log axes this curve bends towards the horizontal line $\mathcal{L} = E$. Fitting it is a small nonlinear regression, and the
temptation to fit a straight line to $\log\mathcal{L}$ instead is a classic error: it underestimates how fast the reducible part
falls and gives poor extrapolations.

:::example Fitting a scaling law and extrapolating
**Problem.** Seven small models (from 1 million to 1 billion parameters) reach the losses below, generated here from a known law
$E = 1.8$, $A = 30$, $\alpha = 0.3$ plus measurement noise. Fit (a) a straight line in log-log space and (b) the law with an
irreducible term, using only the six smallest models, and compare their predictions for the largest.

**Plan.** For (a), least squares on $(\log N, \log\mathcal{L})$. For (b), nonlinear least squares with `scipy.optimize.curve_fit`,
parametrising $A$ by its logarithm for numerical stability.

**Solution.**

```python run
import numpy as np
from scipy.optimize import curve_fit

rng = np.random.default_rng(0)
N = np.array([1e6, 3e6, 1e7, 3e7, 1e8, 3e8, 1e9])
L = 1.8 + 30 * N ** -0.3 + rng.normal(0, 0.01, N.size)
fit, held = slice(0, 6), 6

slope, icept = np.polyfit(np.log(N[fit]), np.log(L[fit]), 1)               # (a) straight line in log-log
law = lambda logN, E, logA, alpha: E + np.exp(logA - alpha * logN)        # (b) with irreducible loss
(E, logA, alpha), _ = curve_fit(law, np.log(N[fit]), L[fit], p0=[1.0, 3.0, 0.3])

print("measured losses:", L.round(3))
print(f"(a) pure power law: L = {np.exp(icept):.2f} N^{slope:.3f}")
print(f"(b) with E:         L = {E:.2f} + {np.exp(logA):.1f} N^-{alpha:.3f}")
print(f"actual loss at N = 1e9: {L[held]:.3f}")
print(f"predicted by (a): {np.exp(icept) * N[held] ** slope:.3f}   by (b): {law(np.log(N[held]), E, logA, alpha):.3f}")
for big in [1e10, 1e11]:
    print(f"extrapolating to N = {big:.0e}: (a) {np.exp(icept) * big ** slope:.3f}, (b) {law(np.log(big), E, logA, alpha):.3f},"
          f" truth {1.8 + 30 * big ** -0.3:.3f}")
```

1. The straight line fits the six points reasonably but is the wrong shape: it predicts the loss keeps falling by the same
   factor for ever.
2. The law with $E$ recovers parameters close to the truth and predicts the held-out model well.
3. Extrapolating a hundredfold, the straight line predicts losses well below the irreducible 1.8, which is impossible.

**Check.** The fitted $E$ is near 1.8 and $\alpha$ near 0.3, as generated. Real scaling studies work the same way, with one more
safeguard: they hold out their largest runs and check that a fit made on small runs predicts them, before trusting any
extrapolation.
:::

## Compute-optimal training

For a fixed compute budget $C = 6ND$ there is a trade-off: a bigger model sees fewer tokens. Kaplan and colleagues concluded that
parameters should grow much faster than data ($N \propto C^{0.73}$), which encouraged very large models trained on relatively few
tokens. In 2022 Hoffmann and colleagues (the **Chinchilla** paper) revisited the question with over 400 models, trained each with
a learning-rate schedule matched to its length (a flaw in the earlier study was a fixed schedule that penalised short runs), and
modelled the loss as
$$
\mathcal{L}(N, D) = E + \frac{A}{N^{\alpha}} + \frac{B}{D^{\beta}},
$$
with fitted values $E = 1.69$, $A = 406.4$, $B = 410.7$, $\alpha = 0.34$, $\beta = 0.28$. The three terms are the entropy of text, the
penalty for a finite model and the penalty for finite data.

**The optimum.** Minimise $\mathcal{L}$ subject to $6ND = C$. Substitute $D = C/(6N)$ and set the derivative with respect to $N$ to zero:
$$
-\frac{\alpha A}{N^{\alpha + 1}} + \frac{\beta B}{D^{\beta}}\cdot\frac1N = 0
\quad\Longrightarrow\quad \alpha A\,N^{-\alpha} = \beta B\,D^{-\beta}.
$$
At the optimum, the two reducible terms are in the fixed ratio $\beta : \alpha$. Solving with $ND = C/6$ gives
$$
N_{\text{opt}} = G\Big(\frac C6\Big)^{\frac{\beta}{\alpha + \beta}},\qquad
D_{\text{opt}} = G^{-1}\Big(\frac C6\Big)^{\frac{\alpha}{\alpha + \beta}},\qquad
G = \Big(\frac{\alpha A}{\beta B}\Big)^{\frac{1}{\alpha + \beta}} .
$$
With $\alpha \approx \beta$ both exponents are near $\tfrac12$: **parameters and tokens should grow in equal proportion** with compute.
The paper's other two methods (taking the lowest loss at each budget directly, and the isoFLOP curves below) gave exponents of
0.50 and 0.49 and the now-famous rule of thumb of about **20 tokens per parameter**. Chinchilla itself, 70 billion parameters on 1.4
trillion tokens, used the same compute as the earlier 280-billion-parameter Gopher and outperformed it on nearly every benchmark.

:::example IsoFLOP curves
**Problem.** Reproduce the paper's second method. For five budgets from $10^{18}$ to $10^{22}$ FLOPs, "train" nine models of
different sizes at each budget (here we read their losses from the fitted law, plus noise), find the best size per budget, and
fit how the best size grows with compute.

**Plan.** At fixed $C$, loss is U-shaped in $\log N$: too small a model underfits, too large a model sees too few tokens. Fit a
parabola in $\log_{10}N$ to each curve, take its minimum, then fit a straight line to $\log N_{\text{opt}}$ against $\log C$.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
E, A, B, alpha, beta = 1.69, 406.4, 410.7, 0.34, 0.28
loss = lambda N, D: E + A / N ** alpha + B / D ** beta

budgets = [1e18, 1e19, 1e20, 1e21, 1e22]
best = []
for C in budgets:
    N = np.logspace(np.log10(C) / 2 - 2.5, np.log10(C) / 2 + 0.5, 9)      # nine model sizes
    L = loss(N, C / (6 * N)) + rng.normal(0, 0.005, N.size)
    c2, c1, _ = np.polyfit(np.log10(N), L, 2)                               # parabola in log N
    n_opt = 10 ** (-c1 / (2 * c2))
    best.append(n_opt)
    print(f"C = {C:.0e}: losses from {L.min():.3f} to {L.max():.3f}; best N = {n_opt:.2e}, "
          f"D = {C / 6 / n_opt:.2e} ({C / 6 / n_opt ** 2:.0f} tokens per parameter)")
a, _ = np.polyfit(np.log10(budgets), np.log10(best), 1)
print(f"fitted: N_opt grows like C^{a:.2f}; the formula's exponent beta/(alpha+beta) = {beta / (alpha + beta):.2f}")
```

1. Each budget's losses trace a U; the minimum moves to larger models as the budget grows.
2. The fitted exponent matches the closed form $\beta/(\alpha + \beta) \approx 0.45$.

**Check.** With these published constants the tokens-per-parameter ratio drifts upwards with the budget (from about 20 to 60
here), because $\alpha > \beta$. That is a known wrinkle: plugging the published constants into the closed form at Chinchilla's own
budget recommends about 32 billion parameters, not the 70 billion the paper chose from its other methods. A 2024 replication
(Besiroglu and colleagues) found that the published fit of this third method was unreliable and that a corrected fit agrees with
about 20 tokens per parameter. Notice also how flat the bottom of each U is: models within a factor of two of the optimum lose
very little, which is why the exact constant matters less than the principle of scaling $N$ and $D$ together.
:::

## Beyond compute-optimal

Compute-optimal is the cheapest way to reach a given loss *in training*. It is rarely what practitioners actually do, for three
reasons.

**Inference costs.** A model is trained once but used billions of times, and serving cost is proportional to $N$. A smaller model
trained far beyond its compute-optimal point (more tokens than 20 per parameter) costs more to train than necessary but is cheaper
for ever after. Recent open models do exactly this: models of around 8 billion parameters have been trained on about 15 trillion
tokens, nearly 2,000 tokens per parameter, and their losses were still falling.

**Running out of data.** At 20 tokens per parameter, a trillion-parameter model wants 20 trillion high-quality tokens, about as many
as exist in filtered public text. Muennighoff and colleagues (2023) found that repeating data for up to about four epochs is almost
as good as fresh data, with rapidly diminishing returns after that; synthetic data, code and better filtering are other responses.

**Loss is not capability.** Scaling laws predict loss smoothly, but some downstream abilities, such as multi-digit arithmetic, appear
to jump suddenly at a certain scale; Wei and colleagues (2022) called these **emergent abilities**. Schaeffer and colleagues (2023)
showed that many such jumps come from all-or-nothing metrics (exact match on a ten-digit answer is zero until every digit is right)
and vanish under metrics that give partial credit, though not every case is explained that way. Predicting *which* capabilities
appear at *which* scale remains an open research problem.

Two practical ingredients make scaling work at all. A **learning-rate schedule** with a short linear **warm-up** (a few thousand
steps from zero, which stabilises Adam's early statistics) followed by a **cosine decay** to about a tenth of the peak, timed to end
when training ends. And hyperparameters that transfer across sizes: the optimal learning rate shrinks as models grow, and
parametrisations such as **muP** (Yang and colleagues, 2022) rescale initialisations and learning rates per layer so that settings
tuned on a small model carry over to a large one.

:::warning Common mistakes
1. **Comparing perplexities across tokenisers.** Per-token losses depend on token length; compare bits per byte.
2. **Fitting a straight line in log-log space when there is an irreducible loss.** It extrapolates below the entropy of text.
   Fit $E + AN^{-\alpha}$ and check the fit on held-out larger runs.
3. **Counting embedding parameters in $N$ for small models.** Kaplan's clean laws use non-embedding parameters; for small models
   the embedding table is a large fraction and distorts the fit.
4. **Using one learning-rate schedule for runs of different lengths.** A cosine schedule set for a long run leaves short runs at a
   high learning rate, making them look worse than they are: the very flaw that misled the first compute-optimal estimates.
5. **Treating "compute-optimal" as "best".** It minimises training compute for a given loss; with inference costs, data limits
   or latency constraints, the right model is usually smaller and trained longer.
6. **Forgetting utilisation.** Peak FLOP/s is not achieved; budget with a realistic MFU of 30 to 50%.
7. **Leaving benchmarks in the training data.** Deduplicate against your evaluation sets, or your measurements will flatter you.
:::

:::quiz Quick check
- q: "A model's validation loss is 2.0 nats per token, and its tokeniser averages 4 bytes per token. What is its perplexity, and its loss in bits per byte?"
  options: ["Perplexity about 7.39; about 0.72 bits per byte", "Perplexity 4; 0.5 bits per byte", "Perplexity about 7.39; 2.89 bits per byte", "Perplexity 2; 8 bits per byte"]
  answer: A
  solution: |
    1. Perplexity is $e^{2.0} \approx 7.39$.
    2. Bits per token: $2.0/\ln 2 \approx 2.885$. Each token covers 4 bytes, so bits per byte $= 2.885/4 \approx 0.72$: **A**.
    3. B uses the wrong base and conversion. C forgets to divide by the 4 bytes per token. D confuses loss with perplexity.
- q: "Training a 7-billion-parameter model on 2 trillion tokens costs about how many FLOPs?"
  options: ["$8.4 \\times 10^{22}$", "$1.4 \\times 10^{22}$", "$8.4 \\times 10^{25}$", "$2.8 \\times 10^{22}$"]
  answer: A
  solution: |
    1. $C = 6ND = 6 \times 7 \times 10^9 \times 2 \times 10^{12}$.
    2. $6 \times 7 \times 2 = 84$, and $10^9 \times 10^{12} = 10^{21}$, so $C = 8.4 \times 10^{22}$: **A**.
    3. B uses $ND$ without the 6; D uses $2ND$, the forward pass only; C slips three orders of magnitude.
- q: "Under the Chinchilla analysis with $\\alpha \\approx \\beta$, how should the optimal model size change when the compute budget grows 100-fold?"
  options: ["About 10 times larger, with about 10 times more tokens", "About 100 times larger, with the same tokens", "About 3 times larger, with about 30 times more tokens", "It should stay the same; only data should grow"]
  answer: A
  solution: |
    1. With $\alpha \approx \beta$, $N_{\text{opt}} \propto C^{1/2}$ and $D_{\text{opt}} \propto C^{1/2}$.
    2. $100^{1/2} = 10$, so both grow tenfold: **A**.
    3. B is closer to the older Kaplan recommendation; C reverses the emphasis; D ignores the model-size term of the loss.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["MinHash estimates the Jaccard similarity of two shingle sets", "A pure power law in N predicts that loss tends to zero as N grows", "Models are often trained on far more than 20 tokens per parameter to make them cheaper to serve", "Scaling laws predict exactly which tasks a model will be able to do at each size"]
  answer: [A, B, C]
  solution: |
    1. A is true: the probability that two minimum hashes agree equals the Jaccard similarity.
    2. B is true, which is why fits include an irreducible term $E$.
    3. C is true: smaller, overtrained models cost less per query.
    4. D is false: scaling laws predict loss well, but specific capabilities are much harder to forecast.
:::

## Exercises

:::exercise [easy] Units of loss
Write `perplexity(loss)` for a loss in nats per token, and `bits_per_byte(loss, n_tokens, n_bytes)` for a loss in nats per token
measured on a text of `n_tokens` tokens and `n_bytes` bytes.

```python starter
import math

def perplexity(loss):
    pass

def bits_per_byte(loss, n_tokens, n_bytes):
    pass
```

```python tests
import math
assert math.isclose(perplexity(0.0), 1.0), "a perfect model has perplexity 1"
assert math.isclose(perplexity(math.log(50)), 50.0)
assert math.isclose(bits_per_byte(math.log(2), 100, 100), 1.0), "1 bit per token, 1 byte per token"
assert math.isclose(bits_per_byte(2.0, 1000, 4000), 2.0 / math.log(2) / 4)
assert bits_per_byte(3.0, 1000, 4000) > bits_per_byte(3.0, 800, 4000), "fewer tokens for the same loss per token is better"
```

:::solution
```python
import math

def perplexity(loss):
    return math.exp(loss)

def bits_per_byte(loss, n_tokens, n_bytes):
    return loss * n_tokens / n_bytes / math.log(2)
```
The total information cost of the text is `loss * n_tokens` nats whatever the tokenisation; dividing by the bytes and by $\ln 2$
expresses it per byte in bits. That makes bits per byte comparable across tokenisers, unlike perplexity per token.
:::
:::

:::exercise [easy] Days of training
Write `training_days(N, D, devices, peak, mfu)` returning the wall-clock days to train $N$ parameters on $D$ tokens with $C = 6ND$,
on `devices` accelerators of `peak` FLOP/s each, at utilisation `mfu`.

```python starter
def training_days(N, D, devices, peak, mfu):
    pass
```

```python tests
import math
assert math.isclose(training_days(175e9, 300e9, 1024, 1e15, 0.4), 3.15e23 / (1024 * 1e15 * 0.4) / 86400)
assert math.isclose(training_days(1e9, 20e9, 1, 1e15, 0.5), 6 * 1e9 * 20e9 / 0.5e15 / 86400)
assert math.isclose(training_days(1e9, 1e9, 2, 1e15, 0.5) * 2, training_days(1e9, 1e9, 1, 1e15, 0.5)), "twice the devices, half the time"
```

:::solution
```python
def training_days(N, D, devices, peak, mfu):
    return 6 * N * D / (devices * peak * mfu) / 86400
```
A day has 86,400 seconds. The estimate assumes perfect scaling across devices, which real clusters approach only with careful
parallelism (lesson 5); MFU absorbs most of the inefficiency.
:::
:::

:::exercise [medium] Fitting a power law
Write `fit_power_law(N, L)` that fits $L = aN^{-\alpha}$ by least squares on $(\ln N, \ln L)$ and returns `(a, alpha)`.

```python starter
import numpy as np

def fit_power_law(N, L):
    pass
```

```python tests
import numpy as np
N = np.array([1e6, 1e7, 1e8, 1e9])
a, alpha = fit_power_law(N, 50 * N ** -0.076)
assert np.isclose(a, 50) and np.isclose(alpha, 0.076), "exact data is fitted exactly"
rng = np.random.default_rng(0)
L = 12 * N ** -0.1 * np.exp(rng.normal(0, 0.001, 4))
a2, al2 = fit_power_law(N, L)
assert abs(al2 - 0.1) < 0.005 and alpha > 0
```

:::hint
`np.polyfit(np.log(N), np.log(L), 1)` returns the slope and intercept of the best line; the slope is $-\alpha$ and the intercept is
$\ln a$.
:::

:::solution
```python
import numpy as np

def fit_power_law(N, L):
    slope, intercept = np.polyfit(np.log(N), np.log(L), 1)
    return float(np.exp(intercept)), float(-slope)
```
Taking logarithms turns $L = aN^{-\alpha}$ into the straight line $\ln L = \ln a - \alpha\ln N$, so ordinary least squares applies. Use
this form only when there is no irreducible term, or on the reducible part $L - E$ once $E$ is known.
:::
:::

:::exercise [medium] The 20-tokens rule
Write `chinchilla_rule(C, ratio=20)` that returns `(N, D)` with $D = \text{ratio}\cdot N$ and $6ND = C$.

```python starter
import math

def chinchilla_rule(C, ratio=20):
    pass
```

```python tests
import math
N, D = chinchilla_rule(5.88e23)
assert math.isclose(N, 7e10, rel_tol=1e-9) and math.isclose(D, 1.4e12, rel_tol=1e-9), "Chinchilla's own budget"
N2, D2 = chinchilla_rule(100 * 5.88e23)
assert math.isclose(N2 / N, 10) and math.isclose(D2 / D, 10), "100x compute, 10x each"
N3, D3 = chinchilla_rule(1e21, ratio=200)
assert math.isclose(6 * N3 * D3, 1e21) and math.isclose(D3 / N3, 200)
```

:::solution
```python
import math

def chinchilla_rule(C, ratio=20):
    N = math.sqrt(C / (6 * ratio))
    return N, ratio * N
```
Substituting $D = rN$ into $C = 6ND$ gives $C = 6rN^2$, so $N = \sqrt{C/(6r)}$. The square root is the rule's essence: both $N$ and
$D$ scale as $C^{1/2}$.
:::
:::

:::exercise [medium] Warm-up and cosine decay
Write `lr_at(step, peak, warmup, total, floor_frac=0.1)`: linear warm-up from 0 to `peak` over the first `warmup` steps (so
`lr_at(warmup) == peak`), then cosine decay from `peak` at step `warmup` to `floor_frac * peak` at step `total`, and constant at
the floor afterwards.

```python starter
import math

def lr_at(step, peak, warmup, total, floor_frac=0.1):
    pass
```

```python tests
import math
assert lr_at(0, 1e-3, 100, 1000) == 0
assert math.isclose(lr_at(50, 1e-3, 100, 1000), 5e-4)
assert math.isclose(lr_at(100, 1e-3, 100, 1000), 1e-3)
assert math.isclose(lr_at(550, 1e-3, 100, 1000), 0.55e-3), "half-way through the decay: the midpoint of peak and floor"
assert math.isclose(lr_at(1000, 1e-3, 100, 1000), 1e-4) and math.isclose(lr_at(5000, 1e-3, 100, 1000), 1e-4)
vals = [lr_at(s, 1.0, 10, 100) for s in range(10, 101)]
assert all(a >= b for a, b in zip(vals, vals[1:])), "decay is monotone"
```

:::hint
After warm-up, let `progress = (step - warmup) / (total - warmup)`, clipped to 1. The cosine factor `0.5 * (1 + cos(pi * progress))`
goes from 1 to 0; blend between `peak` and the floor with it.
:::

:::solution
```python
import math

def lr_at(step, peak, warmup, total, floor_frac=0.1):
    if step < warmup:
        return peak * step / warmup
    progress = min(1.0, (step - warmup) / (total - warmup))
    floor = floor_frac * peak
    return floor + (peak - floor) * 0.5 * (1 + math.cos(math.pi * progress))
```
Warm-up keeps the first updates small while Adam's moment estimates are still noisy; the cosine decay lowers the noise of the
updates as training ends, which is where much of the final loss reduction happens. The schedule's length must match the run's
length: the flaw that skewed the first compute-optimal estimates.
:::
:::

:::exercise [hard] The compute-optimal model
Write `compute_optimal(C, E, A, B, alpha, beta)` returning `(N, D, L)`: the model size and token count that minimise
$E + A/N^{\alpha} + B/D^{\beta}$ subject to $6ND = C$, and the minimal loss. Use the closed form of the lesson.

```python starter
def compute_optimal(C, E, A, B, alpha, beta):
    pass
```

```python tests
import numpy as np
P = (1.69, 406.4, 410.7, 0.34, 0.28)
N, D, L = compute_optimal(5.88e23, *P)
assert np.isclose(6 * N * D, 5.88e23)
E, A, B, al, be = P
grid = np.logspace(9, 12, 20001)
losses = E + A / grid ** al + B / (5.88e23 / (6 * grid)) ** be
assert abs(np.log(N / grid[losses.argmin()])) < 1e-3, "matches a brute-force search"
assert np.isclose(L, losses.min())
assert np.isclose(al * A / N ** al, be * B / D ** be), "the two reducible terms are in ratio beta : alpha at the optimum"
N2, _, _ = compute_optimal(5.88e25, *P)
assert np.isclose(N2 / N, 100 ** (be / (al + be)))
```

:::hint
$G = (\alpha A/(\beta B))^{1/(\alpha + \beta)}$, $N = G\,(C/6)^{\beta/(\alpha + \beta)}$, $D = (C/6)/N$. Then evaluate the loss.
:::

:::solution
```python
def compute_optimal(C, E, A, B, alpha, beta):
    G = (alpha * A / (beta * B)) ** (1 / (alpha + beta))
    N = G * (C / 6) ** (beta / (alpha + beta))
    D = C / (6 * N)
    return N, D, E + A / N ** alpha + B / D ** beta
```
From $\alpha AN^{-\alpha} = \beta BD^{-\beta}$ and $D = C/(6N)$: $\alpha AN^{-\alpha} = \beta B(C/6)^{-\beta}N^{\beta}$, so
$N^{\alpha + \beta} = \frac{\alpha A}{\beta B}(C/6)^{\beta}$, which is the formula. The third test checks the optimality condition itself,
and the last one the scaling exponent: a hundred times more compute multiplies $N$ by $100^{0.45} \approx 8$ with these constants.
:::
:::

:::exercise [hard] Near-duplicate detection
Write `minhash_signature(shingle_set, seeds)` and `estimate_jaccard(sig1, sig2)`. For each seed `s` in `seeds`, the hash of a
shingle `x` (a string) is `zlib.crc32(x.encode(), s)` (crc32 accepts a starting value), and the signature entry is the minimum
over the set. The estimate is the fraction of positions where two signatures agree. Also write `shingles(text, k)` returning the
set of word $k$-grams (joined by single spaces).

```python starter
import zlib
import numpy as np

def shingles(text, k):
    pass

def minhash_signature(shingle_set, seeds):
    pass

def estimate_jaccard(sig1, sig2):
    pass
```

```python tests
import numpy as np
assert shingles("a b c d", 2) == {"a b", "b c", "c d"}
assert shingles("a b", 3) == set()
seeds = list(range(400))
A = {f"w{i}" for i in range(100)}
B = {f"w{i}" for i in range(50, 150)}
true_j = len(A & B) / len(A | B)
est = estimate_jaccard(minhash_signature(A, seeds), minhash_signature(B, seeds))
assert abs(est - true_j) < 0.08, f"estimate {est} should be near {true_j:.3f}"
assert estimate_jaccard(minhash_signature(A, seeds), minhash_signature(set(A), seeds)) == 1.0
C = {f"z{i}" for i in range(100)}
assert estimate_jaccard(minhash_signature(A, seeds), minhash_signature(C, seeds)) < 0.05
```

:::hint
`np.array([min(zlib.crc32(x.encode(), s) for x in shingle_set) for s in seeds])` builds a signature. The estimate is
`np.mean(sig1 == sig2)`.
:::

:::solution
```python
import zlib
import numpy as np

def shingles(text, k):
    w = text.split()
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}

def minhash_signature(shingle_set, seeds):
    return np.array([min(zlib.crc32(x.encode(), s) for x in shingle_set) for s in seeds])

def estimate_jaccard(sig1, sig2):
    return float(np.mean(np.asarray(sig1) == np.asarray(sig2)))
```
For each hash function the smallest hash over $A \cup B$ belongs to a uniformly random element of the union, and both signatures
record it exactly when that element is in $A \cap B$; so each position agrees with probability $J = 50/150 = 1/3$ here. With 400
positions the standard error is $\sqrt{J(1 - J)/400} \approx 0.024$, comfortably inside the test's tolerance. The signatures are
small and fixed-size, so billions of documents can be compared through them instead of through their text.
:::
:::

:::summary
- **Pretraining** is next-token prediction on trillions of tokens; quality filtering and **deduplication** (MinHash estimates
  Jaccard similarity of shingle sets) matter as much as the model.
- Loss in nats per token, **perplexity** $e^{\mathcal{L}}$ and **bits per byte**; only the last compares across tokenisers.
- Training compute is $C \approx 6ND$; real hardware delivers 30 to 50% of peak (**MFU**).
- Loss follows **power laws** in $N$, $D$ and $C$ over many orders of magnitude; fit $E + AN^{-\alpha}$, not a straight line, and
  validate on held-out large runs.
- The **Chinchilla** analysis minimises $E + A/N^\alpha + B/D^\beta$ at fixed $6ND$: $N$ and $D$ grow roughly as $\sqrt C$, about 20
  tokens per parameter; the optimum is flat.
- Practice overtrains small models for cheap inference, repeats scarce data a few times, and uses warm-up plus cosine schedules;
  loss is predictable, specific capabilities much less so.
:::
