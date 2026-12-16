---
title: "Entropy"
minutes: 90
objectives:
  - "Define self-information and entropy, and compute them in bits and in nats"
  - "Prove that $0 \\le H(X) \\le \\log_2 n$ and say exactly when each bound is reached"
  - "Interpret entropy as the average number of yes/no questions needed to find an outcome"
  - "Use the binary entropy function and the grouping rule"
  - "Estimate entropy from data and correct the downward bias of the plug-in estimate"
---

A weather station on a remote island sends one report a day by satellite, and every bit costs
money. There are four possible reports: *sunny* (probability 1/2), *cloudy* (1/4), *rain* (1/8)
and *snow* (1/8). The obvious scheme spends two bits a day: `00`, `01`, `10`, `11`. A cleverer
scheme gives sunny the one-bit word `0`, cloudy `10`, rain `110` and snow `111`. On average that
costs $\tfrac12\cdot 1 + \tfrac14\cdot 2 + \tfrac18\cdot 3 + \tfrac18\cdot 3 = 1.75$ bits a day, a
12.5% saving. Can a third engineer do better still? No: 1.75 bits is a hard floor, and the number
that sets the floor is the **entropy** of the weather. This lesson defines entropy, proves its
basic properties, and shows how to measure it from data. The rest of the module builds on it:
compression (lessons 3 and 4), communication over noisy channels (lesson 5) and error-correcting
codes (lesson 6) are all measured against it.

## Surprise: the information in one outcome

Before averaging, we need a measure for a single outcome. Learning that a fair coin landed heads
tells you less than learning the winning lottery numbers. Rare events carry more information
because they are more surprising. Claude Shannon, in his 1948 paper *A Mathematical Theory of
Communication*, asked what a measure of surprise should satisfy. Writing $I(p)$ for the
information gained when an event of probability $p$ happens, three requirements are natural:

1. $I(p)$ is **decreasing**: rarer events are more informative, and $I(1) = 0$ (a certain event tells
   you nothing).
2. $I(p)$ is **continuous**: a tiny change in probability gives a tiny change in information.
3. $I(pq) = I(p) + I(q)$: for two **independent** events, the information in seeing both is the
   sum of the information in each.

The third rule turns multiplication into addition, which is the job of a logarithm. One can prove
that the only functions satisfying all three are $I(p) = -c \log p$ for a constant $c > 0$.
Choosing the constant is choosing a unit.

:::definition Self-information
The **self-information** (or **surprisal**) of an outcome $x$ with probability $p(x) > 0$ is
$$ I(x) = -\log_2 p(x) = \log_2 \frac{1}{p(x)} \quad \text{bits.} $$
With the natural logarithm the unit is the **nat**; with $\log_{10}$ it is the **hartley**.
Since $\ln p = \ln 2 \cdot \log_2 p$, one bit is $\ln 2 \approx 0.693$ nats.
:::

A fair coin toss carries $-\log_2 \tfrac12 = 1$ bit. A fair die roll carries $\log_2 6 \approx 2.585$
bits. A specific card from a shuffled deck carries $\log_2 52 \approx 5.70$ bits. An event of
probability $2^{-k}$ carries exactly $k$ bits, as many as $k$ fair coin tosses.

```python run
import numpy as np

events = {
    "fair coin lands heads": 1 / 2,
    "fair die shows a six": 1 / 6,
    "a named card is drawn": 1 / 52,
    "it rains (p = 1/8)": 1 / 8,
    "1-in-a-million event": 1e-6,
}
for name, p in events.items():
    bits = -np.log2(p)
    nats = -np.log(p)
    print(f"{name:24s} p = {p:<10.3g} surprise = {bits:6.3f} bits = {nats:6.3f} nats")
```

## Entropy: the average surprise

A source does not produce one outcome; it keeps producing them. The quantity that matters is the
**average** surprise per outcome.

:::definition Entropy
Let $X$ be a discrete random variable taking values in a finite set $\mathcal{X}$ with
probability mass function $p(x) = P(X = x)$. The **entropy** of $X$ is
$$ H(X) = -\sum_{x \in \mathcal{X}} p(x) \log_2 p(x) = E\!\left[\log_2 \frac{1}{p(X)}\right]. $$
We use the convention $0 \log 0 = 0$, justified by the limit $\lim_{t \to 0^+} t \log t = 0$:
outcomes that never happen contribute nothing.
:::

Three things about this definition deserve attention.

* $H(X)$ depends **only on the probabilities**, not on the values. A die whose faces read
  1 to 6 and a die whose faces read "cat, dog, ..." have the same entropy. That is why we
  often write $H(p_1, \dots, p_n)$.
* It is an **expected value** of the random variable $-\log_2 p(X)$, so everything you learnt
  about expectations in math-222 applies, including Jensen's inequality below.
* The trick in the formula, $p(X)$ with the random variable plugged into its own mass function,
  is worth a second look: the outcome $x$ is drawn with probability $p(x)$, and it then "costs"
  $-\log_2 p(x)$.

```python run
import numpy as np

def entropy(p, base=2):
    """Entropy of a probability vector, ignoring zero entries (0 log 0 = 0)."""
    p = np.asarray(p, dtype=float)
    p = p[p > 0]
    return float(-(p * np.log(p)).sum() / np.log(base))

print("fair coin       :", entropy([0.5, 0.5]))
print("biased coin 0.9 :", round(entropy([0.9, 0.1]), 4))
print("fair die        :", round(entropy([1 / 6] * 6), 4))
print("weather station :", entropy([1 / 2, 1 / 4, 1 / 8, 1 / 8]))
print("certain outcome :", entropy([1.0, 0.0, 0.0]))
print("weather in nats :", round(entropy([1 / 2, 1 / 4, 1 / 8, 1 / 8], base=np.e), 4))
```

:::example The weather station's floor
**Problem.** Compute the entropy of the weather, $p = (\tfrac12, \tfrac14, \tfrac18, \tfrac18)$,
and compare it with the average length of the code `0, 10, 110, 111`.

**Plan.** Use the definition; every probability is a power of 2, so every logarithm is a whole
number.

**Solution.**

1. The surprisals are $-\log_2 \tfrac12 = 1$, $-\log_2 \tfrac14 = 2$, and $-\log_2 \tfrac18 = 3$ twice.
2. $H = \tfrac12 \cdot 1 + \tfrac14 \cdot 2 + \tfrac18 \cdot 3 + \tfrac18 \cdot 3 = 0.5 + 0.5 + 0.375 + 0.375 = 1.75$ bits.
3. The code's word lengths are 1, 2, 3, 3, **exactly** the surprisals, so its average length is
   also 1.75 bits.

**Check.** The code is as good as the entropy allows. This is no coincidence: when every
probability is a power of $\tfrac12$, the ideal word length $-\log_2 p(x)$ is a whole number and can
be used directly. Lesson 3 proves that no code that can be decoded without separators beats $H$, and
shows what to do when the probabilities are not powers of $\tfrac12$.
:::

## How small and how large can entropy be?

:::theorem Bounds on entropy
If $X$ takes at most $n$ distinct values, then
$$ 0 \le H(X) \le \log_2 n. $$
$H(X) = 0$ if and only if $X$ is constant (one outcome has probability 1), and
$H(X) = \log_2 n$ if and only if $X$ is uniform on $n$ values.
:::

The upper bound uses **Jensen's inequality**: if $f$ is concave and $Y$ is a random variable,
then $E[f(Y)] \le f(E[Y])$, with equality for strictly concave $f$ only when $Y$ is constant. (The
chord of a concave function lies below the curve.) The logarithm is strictly concave.

:::proof
*Lower bound.* Every term $-p(x)\log_2 p(x)$ is $\ge 0$, because $0 < p(x) \le 1$ gives
$\log_2 p(x) \le 0$. A sum of non-negative terms is zero only if each term is zero, and
$-p \log_2 p = 0$ only when $p \in \{0, 1\}$. So $H(X) = 0$ exactly when one outcome has
probability 1.

*Upper bound.* Let $S = \{x : p(x) > 0\}$ be the support, with $|S| \le n$. Apply Jensen to the
concave $\log_2$ and the random variable $Y = 1/p(X)$:
$$ H(X) = E\!\left[\log_2 \frac{1}{p(X)}\right] \le \log_2 E\!\left[\frac{1}{p(X)}\right]
   = \log_2 \sum_{x \in S} p(x) \cdot \frac{1}{p(x)} = \log_2 |S| \le \log_2 n. $$
Equality in Jensen needs $1/p(X)$ to be constant on $S$, so $X$ is uniform on its support; equality
in the last step needs $|S| = n$. Together: $X$ is uniform on all $n$ values. $\blacksquare$
:::

So uncertainty is greatest when every outcome is equally likely, and spreading probability evenly
is the only way to reach the maximum. A 6-sided die cannot carry more than $\log_2 6 \approx 2.585$
bits per roll, however it is made.

### The binary entropy function

A variable with two outcomes, probabilities $q$ and $1 - q$, has entropy
$$ h(q) = -q \log_2 q - (1-q) \log_2 (1-q), $$
called the **binary entropy function**. It appears everywhere in this module: in the capacity of a
noisy channel (lesson 5) and in bounds on codes (lesson 6).

```python run
import numpy as np
import matplotlib.pyplot as plt

def h(q):
    q = np.asarray(q, dtype=float)
    out = np.zeros_like(q)
    m = (q > 0) & (q < 1)
    out[m] = -q[m] * np.log2(q[m]) - (1 - q[m]) * np.log2(1 - q[m])
    return out

for q in [0.0, 0.01, 0.1, 0.11, 0.25, 0.5, 0.9]:
    print(f"h({q:4}) = {float(h(np.array([q]))[0]):.4f} bits")

q = np.linspace(0, 1, 401)
plt.plot(q, h(q))
plt.xlabel("q = P(X = 1)"); plt.ylabel("h(q) in bits")
plt.title("Binary entropy function"); plt.grid(True)
plt.show()
```

Notice: $h$ is symmetric ($h(q) = h(1-q)$), concave, zero at both ends and 1 at $q = \tfrac12$.
It rises very steeply near 0: a coin with a 1% bias towards tails already carries 0.08 bits, and a
coin with $q = 0.11$ carries almost exactly half a bit. The slope at 0 is infinite, a fact that
matters for estimation later in this lesson.

## Entropy as a game of yes/no questions

Here is a second, very concrete meaning. A friend draws $X$ from a known distribution, and you must
find out which value it is by asking yes/no questions. Every strategy is a binary tree: each
internal node is a question, each leaf is an outcome, and the number of questions for outcome $x$
is the depth $\ell(x)$ of its leaf. Reading "yes" as 1 and "no" as 0 turns the path into a binary
codeword of length $\ell(x)$, so **question strategies and prefix codes are the same thing**.

The best strategy asks questions that split the remaining probability as evenly as possible, so
that each answer is close to a fair coin and delivers close to one full bit. Lesson 3 proves that
the minimum average number of questions $L^*$ satisfies
$$ H(X) \le L^* < H(X) + 1, $$
and that by asking about many independent draws at once you can get as close to $H(X)$ per draw as
you like. Entropy is therefore *the* average number of yes/no questions needed per outcome.

:::example A horse race
**Problem.** Eight horses run a race with winning probabilities
$(\tfrac12, \tfrac14, \tfrac18, \tfrac1{16}, \tfrac1{64}, \tfrac1{64}, \tfrac1{64}, \tfrac1{64})$
(a classic example from Cover and Thomas). How many yes/no questions do you need on average to
learn the winner? Compare with simply asking for the horse's number in binary.

**Plan.** Compute $H$, then design a question strategy that splits probability in half each time.

**Solution.**

1. Surprisals: 1, 2, 3, 4, 6, 6, 6, 6 bits.
2. $H = \tfrac12\cdot1 + \tfrac14\cdot2 + \tfrac18\cdot3 + \tfrac1{16}\cdot4 + 4\cdot\tfrac1{64}\cdot6
   = 0.5 + 0.5 + 0.375 + 0.25 + 0.375 = 2$ bits.
3. Strategy: "Is it horse 1?" (splits $\tfrac12$ / $\tfrac12$). If not, "Is it horse 2?" (splits the
   remaining $\tfrac14$ / $\tfrac14$), and so on; for the last four equally likely horses, two
   questions halve and halve again. Horse $i$ needs exactly its surprisal in questions.
4. Average: 2 questions, the entropy.

**Check.** Asking for the number in binary always costs $\log_2 8 = 3$ questions. The clever
strategy saves a third, exactly the gap between $\log_2 n$ and $H$.

```python run
import numpy as np
p = np.array([1/2, 1/4, 1/8, 1/16, 1/64, 1/64, 1/64, 1/64])
questions = np.array([1, 2, 3, 4, 6, 6, 6, 6])
print("entropy           :", -(p * np.log2(p)).sum())
print("average questions :", (p * questions).sum())
print("binary number     :", np.log2(len(p)))
```
:::

### The grouping rule

The question game suggests a useful identity. Ask first "is it outcome 1?". The answer is a coin
with bias $p_1$, worth $h(p_1)$ bits on average. With probability $1 - p_1$ the answer is "no" and
you still face the other outcomes, now with probabilities $p_i / (1 - p_1)$.

:::theorem Grouping rule
For $p_1 < 1$,
$$ H(p_1, p_2, \dots, p_n) = h(p_1) + (1 - p_1)\, H\!\left(\frac{p_2}{1-p_1}, \dots, \frac{p_n}{1-p_1}\right). $$
:::

:::proof
Write $s = 1 - p_1$. Expand the right-hand side:
$$ (1-p_1) H\!\left(\tfrac{p_2}{s}, \dots\right) = -\sum_{i \ge 2} p_i \log_2 \frac{p_i}{s}
   = -\sum_{i \ge 2} p_i \log_2 p_i + \log_2 s \sum_{i\ge2} p_i
   = -\sum_{i \ge 2} p_i \log_2 p_i + s \log_2 s. $$
Adding $h(p_1) = -p_1 \log_2 p_1 - s \log_2 s$ cancels the $s\log_2 s$ terms and leaves
$-\sum_{i \ge 1} p_i \log_2 p_i = H(p_1, \dots, p_n)$. $\blacksquare$
:::

For the weather station: $H = h(\tfrac12) + \tfrac12 H(\tfrac12, \tfrac14, \tfrac14)
= 1 + \tfrac12 \cdot 1.5 = 1.75$ bits, as before. The grouping rule is a first glimpse of the **chain
rule** in lesson 2, and Shannon used it, with continuity and the maximum at the uniform
distribution, as an axiom from which the formula for $H$ can be derived.

## Estimating entropy from data

In practice nobody hands you $p$. You have $N$ samples and count how often each symbol appears.
The **plug-in** (or maximum-likelihood) estimate replaces $p(x)$ by the observed frequency
$\hat p(x) = n_x / N$ and computes $\hat H = H(\hat p)$.

```python run
from collections import Counter
import numpy as np

text = """information theory began with a single question how fast can a message be sent
over a noisy wire and how small can a file be made the answer to both turned out to be
the same number the entropy of the source which counts the average surprise of each symbol
english text is far from random letters such as e and t are common while q and z are rare
and that unevenness is what a compressor exploits"""
letters = [c for c in text.lower() if c.isalpha() or c == " "]
counts = Counter(letters)
N = len(letters)
p_hat = np.array([c / N for c in counts.values()])
H_hat = -(p_hat * np.log2(p_hat)).sum()
print("symbols seen     :", len(counts), "out of 27 possible")
print("sample size      :", N)
print(f"plug-in entropy  : {H_hat:.3f} bits per character")
print(f"uniform maximum  : {np.log2(27):.3f} bits per character")
print("five most common :", counts.most_common(5))
```

Single-letter frequencies of long English texts give about 4.1 bits per character, against the
$\log_2 27 \approx 4.75$ of uniform letters and space. But letters are not independent: after "q"
comes "u". In his 1951 paper *Prediction and Entropy of Printed English*, Shannon had people guess
text letter by letter and estimated that, with long context, English carries only about 0.6 to 1.3
bits per letter. That redundancy is what text compressors exploit; lesson 4 measures it.

### The plug-in estimate is biased low

Because $H$ is a concave function of $p$ and $E[\hat p] = p$, Jensen gives
$$ E[\hat H] = E[H(\hat p)] \le H(E[\hat p]) = H(p). $$
On average the plug-in estimate **underestimates** the entropy. Intuitively, a finite sample makes
the distribution look lumpier than it is, and rare symbols may not appear at all. For $K$ symbols
with non-zero probability and $N$ samples, a Taylor expansion gives the bias to first order:
$$ E[\hat H] \approx H - \frac{K - 1}{2N \ln 2} \text{ bits}, $$
which suggests the **Miller–Madow** correction: add $(\hat K - 1)/(2N\ln 2)$, where $\hat K$ is the
number of distinct symbols seen.

:::example How badly does a small sample mislead?
**Problem.** A fair 16-sided die has entropy exactly 4 bits. If you roll it $N = 50$ times and use
the plug-in estimate, what do you expect to get, and does Miller–Madow help?

**Plan.** Predict the bias with the formula, then simulate many repetitions with a seeded generator
and average.

**Solution.**

1. Predicted bias: $(16 - 1)/(2 \cdot 50 \cdot \ln 2) \approx 0.216$ bits, so we expect
   $\hat H \approx 3.78$.
2. Simulate 20,000 experiments of 50 rolls each and average both estimators:

```python run
import numpy as np
rng = np.random.default_rng(320)

def plug_in(samples, K):
    counts = np.bincount(samples, minlength=K)
    p = counts[counts > 0] / len(samples)
    return -(p * np.log2(p)).sum(), (counts > 0).sum()

K, N, reps = 16, 50, 20_000
raw, mm = [], []
for _ in range(reps):
    x = rng.integers(0, K, size=N)
    H, k_seen = plug_in(x, K)
    raw.append(H)
    mm.append(H + (k_seen - 1) / (2 * N * np.log(2)))
print(f"true entropy        : 4.000")
print(f"predicted plug-in   : {4 - (K - 1) / (2 * N * np.log(2)):.3f}")
print(f"mean plug-in        : {np.mean(raw):.3f}")
print(f"mean Miller-Madow   : {np.mean(mm):.3f}")
```

3. The plug-in average is about 3.76, a little below even the first-order prediction of 3.78
   (higher-order terms add to the bias when $N$ is only about three times $K$). The corrected
   estimator averages about 3.97, much closer.

**Check.** With $N = 50$ and 16 symbols, about $16 \cdot (15/16)^{50} \approx 0.6$ symbols are
expected never to appear, so the sample really does look less spread out than the truth. More data
shrinks the bias like $1/N$.
:::

:::aside Continuous variables
For a continuous random variable with density $f$, the analogue
$h(X) = -\int f(x) \log_2 f(x)\,dx$ is called **differential entropy**. It behaves differently: it
can be negative (a uniform density on $[0, \tfrac12]$ has $h = -1$ bit) and it changes when you
rescale $X$. A normal variable with variance $\sigma^2$ has $h = \tfrac12 \log_2 (2\pi e \sigma^2)$,
the largest of any density with that variance; this fact gives the capacity of the Gaussian
channel in lesson 5. Differences such as mutual information remain meaningful in the continuous
case.
:::

:::warning Common mistakes
- **Taking $\log 0$.** Code like `-(p * np.log2(p)).sum()` returns `nan` when some $p = 0$. Drop zero
  entries first; by convention they contribute nothing.
- **Mixing units.** `np.log` gives nats, `np.log2` gives bits. A result of 0.693 for a fair coin
  means you computed nats. Say which unit you use.
- **Thinking entropy depends on the values.** $H$ sees only probabilities. Relabelling outcomes, or
  replacing the numbers 1 to 6 by 10 to 60, changes the mean and variance but not the entropy.
- **Confusing entropy with variance.** A distribution on $\{0, 1000\}$ with probabilities
  $\tfrac12, \tfrac12$ has huge variance but only 1 bit of entropy.
- **Trusting plug-in estimates from small samples.** They are biased low, and the bias grows with
  the number of symbols. With fewer samples than symbols, the estimate says more about $N$ than
  about the source.
- **Forgetting that probabilities must sum to 1.** Feeding raw counts to an entropy function
  gives nonsense; normalise first.
:::

:::quiz Quick check
- q: 'A source emits four symbols with probabilities $\tfrac12, \tfrac14, \tfrac18, \tfrac18$. What is its entropy?'
  options: ['2 bits', '1.75 bits', '1.5 bits', '4 bits']
  answer: B
  solution: |
    1. The surprisals are 1, 2, 3 and 3 bits.
    2. Weighting by the probabilities gives $0.5 + 0.5 + 0.375 + 0.375 = 1.75$ bits: answer **B**.
    3. A is $\log_2 4$, the maximum for four symbols, reached only by the uniform distribution. C and D come from arithmetic slips (D counts symbols, not bits).
- q: 'Which statements about the entropy of a variable with 8 possible values are true? Select all that apply.'
  type: multi
  options: ['It is at most 3 bits', 'It is exactly 3 bits only for the uniform distribution', 'It can be negative if one outcome is very likely', 'It does not change if the 8 values are relabelled']
  answer: [A, B, D]
  solution: |
    1. A: $H \le \log_2 8 = 3$ bits.
    2. B: equality in Jensen needs a uniform distribution on all 8 values.
    3. C is false: every term $-p\log_2 p$ is non-negative, so a discrete entropy is never negative. (Differential entropy can be, but that is a different quantity.)
    4. D: entropy depends only on the probabilities.
- q: 'A fair coin has entropy 1 bit. What is it in nats?'
  options: ['1', '$\ln 2 \approx 0.693$', '$\log_2 e \approx 1.443$', '$e \approx 2.718$']
  answer: B
  solution: |
    1. In nats, $H = -2 \cdot \tfrac12 \ln \tfrac12 = \ln 2$.
    2. So 1 bit $= \ln 2 \approx 0.693$ nats: answer **B**.
    3. C is the conversion the other way round (1 nat $\approx 1.443$ bits).
- q: 'You estimate the entropy of a 100-symbol alphabet from 200 samples with the plug-in formula. What should you expect?'
  options: ['An unbiased estimate', 'An estimate that is too high on average', 'An estimate that is too low on average', 'An estimate that is always exactly $\log_2 100$']
  answer: C
  solution: |
    1. Entropy is concave in $p$, so by Jensen $E[H(\hat p)] \le H(p)$.
    2. With only 2 samples per symbol the sample looks lumpier than the truth and many symbols are missing, so the bias is large and downward: answer **C**.
    3. The first-order bias is $(K-1)/(2N\ln 2) = 99/(400 \ln 2) \approx 0.36$ bits.
:::

## Exercises

:::exercise [easy] An entropy function
Write `entropy(p)` that returns the entropy in bits of the probability vector `p` (a list or array
that sums to 1). Zero entries must be allowed.

```python starter
import numpy as np

def entropy(p):
    pass
```

```python tests
import numpy as np
assert abs(entropy([0.5, 0.5]) - 1) < 1e-12, "a fair coin has 1 bit"
assert abs(entropy([1/2, 1/4, 1/8, 1/8]) - 1.75) < 1e-12, "the weather station has 1.75 bits"
assert abs(entropy([1, 0, 0])) < 1e-12, "a certain outcome has 0 bits (no nan!)"
assert abs(entropy([1/6] * 6) - np.log2(6)) < 1e-12
assert abs(entropy(np.array([0.25, 0, 0.75])) - 0.8112781244591328) < 1e-12
```

:::solution
```python
import numpy as np

def entropy(p):
    p = np.asarray(p, dtype=float)
    p = p[p > 0]                       # 0 log 0 = 0
    return float(-(p * np.log2(p)).sum())
```
Filtering out zeros before taking the logarithm implements the convention $0 \log 0 = 0$. Without
it, `0 * log2(0)` is `0 * -inf = nan`, which poisons the whole sum.
:::
:::

:::exercise [easy] Binary entropy and half a bit
Write `h(q)` for the binary entropy function in bits, valid for every $q \in [0, 1]$. Then use it
to check that a coin with $q = 0.11$ carries about half a bit.

```python starter
import math

def h(q):
    pass
```

```python tests
assert h(0) == 0 and h(1) == 0, "h is 0 at both ends"
assert abs(h(0.5) - 1) < 1e-12
assert abs(h(0.1) - h(0.9)) < 1e-12, "h is symmetric"
assert abs(h(0.11) - 0.5) < 0.001, "q = 0.11 gives about half a bit"
assert abs(h(0.25) - 0.8112781244591328) < 1e-12
```

:::solution
```python
import math

def h(q):
    if q <= 0 or q >= 1:
        return 0.0
    return -q * math.log2(q) - (1 - q) * math.log2(1 - q)
```
The endpoints are handled separately because $\log 0$ is undefined; the limit gives 0 there.
$h(0.11) \approx 0.49992$, so a coin that lands heads 11% of the time is worth half a fair coin.
That is why a binary symmetric channel with crossover probability 0.11 has capacity almost exactly
$\tfrac12$ bit per use (lesson 5).
:::
:::

:::exercise [medium] The entropy of a text
Write `text_entropy(s)` that returns the plug-in entropy, in bits per character, of the
characters of the string `s` (every character counts, including spaces and capitals).

```python starter
from collections import Counter
import math

def text_entropy(s):
    pass
```

```python tests
assert text_entropy("aaaa") == 0, "one symbol repeated has entropy 0"
assert abs(text_entropy("abab") - 1) < 1e-12
assert abs(text_entropy("abcd") - 2) < 1e-12
assert abs(text_entropy("aab") - 0.9182958340544896) < 1e-12
assert abs(text_entropy("hello world") - 2.845350936622437) < 1e-12
```

:::hint
`Counter(s)` counts each character. Divide each count by `len(s)` to get $\hat p$.
:::

:::solution
```python
from collections import Counter
import math

def text_entropy(s):
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values()) + 0.0
```
Only characters that occur appear in the `Counter`, so there are no zero probabilities to worry
about. For "hello world" the counts are l: 3, o: 2 and six letters once each (h, e, space, w, r,
d), giving about 2.85 bits per character. The `+ 0.0` turns `-0.0` (from a single repeated symbol)
into a plain `0.0`.
:::
:::

:::exercise [medium] The entropy of a sum of dice
Two fair dice have $\log_2 36 \approx 5.17$ bits of entropy as an ordered pair, but their **sum**
has less, because different pairs give the same sum. Write `dice_sum_entropy(n)` that returns the
entropy in bits of the sum of `n` fair six-sided dice.

```python starter
import numpy as np

def dice_sum_entropy(n):
    pass
```

```python tests
import numpy as np
assert abs(dice_sum_entropy(1) - np.log2(6)) < 1e-12
assert abs(dice_sum_entropy(2) - 3.2744019192887706) < 1e-9
assert dice_sum_entropy(3) < 3 * np.log2(6), "the sum loses information"
assert dice_sum_entropy(3) > dice_sum_entropy(2), "more dice, more spread"
assert abs(dice_sum_entropy(10) - 4.4797) < 1e-3
```

:::hint
The distribution of a sum of independent variables is the **convolution** of their distributions.
Start with `p = np.ones(6) / 6` and apply `np.convolve(p, die)` once for each extra die.
:::

:::solution
```python
import numpy as np

def dice_sum_entropy(n):
    die = np.ones(6) / 6
    p = die.copy()
    for _ in range(n - 1):
        p = np.convolve(p, die)
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())
```
Convolution adds up the probabilities of every way of reaching each total. For two dice the sum
has 11 values and $3.27$ bits, about $1.9$ bits fewer than the ordered pair: that much information
about *which* die showed what is lost by adding. For many dice the sum is close to normal with
variance $n \cdot 35/12$, and its entropy grows only like $\tfrac12 \log_2 n$, while the pair's
grows like $n$.
:::
:::

:::exercise [hard] A corrected entropy estimator
Write `miller_madow(samples)` that takes a 1-D array of integer symbols and returns the plug-in
entropy estimate in bits **plus** the Miller–Madow correction $(\hat K - 1)/(2N \ln 2)$, where
$\hat K$ is the number of distinct symbols observed and $N$ the sample size.

```python starter
import numpy as np

def miller_madow(samples):
    pass
```

```python tests
import numpy as np
assert abs(miller_madow(np.array([3, 3, 3, 3]))) < 1e-12, "one symbol: no correction"
x = np.array([0, 1, 0, 1])
assert abs(miller_madow(x) - (1 + 1 / (8 * np.log(2)))) < 1e-12
rng = np.random.default_rng(5)
est = [miller_madow(rng.integers(0, 8, size=40)) for _ in range(4000)]
plug = []
for _ in range(4000):
    s = rng.integers(0, 8, size=40)
    c = np.bincount(s); c = c[c > 0] / 40
    plug.append(-(c * np.log2(c)).sum())
assert abs(np.mean(est) - 3) < abs(np.mean(plug) - 3), "the correction reduces the bias"
assert abs(np.mean(est) - 3) < 0.03, f"corrected mean should be close to 3, got {np.mean(est):.3f}"
```

:::hint
`np.unique(samples, return_counts=True)` gives the observed symbols and their counts. The number of
distinct symbols is the length of the counts array.
:::

:::solution
```python
import numpy as np

def miller_madow(samples):
    _, counts = np.unique(samples, return_counts=True)
    N = counts.sum()
    p = counts / N
    H = -(p * np.log2(p)).sum()
    return float(H + (len(counts) - 1) / (2 * N * np.log(2)))
```
The correction comes from a second-order Taylor expansion of $H(\hat p)$ around $p$: the linear
term averages to zero and the quadratic term contributes $-(K-1)/(2N)$ nats. Using $\hat K$ instead
of the unknown $K$ is the practical compromise. For 8 equally likely symbols and $N = 40$, the
plug-in estimator averages about 2.87 bits while the corrected one averages about 2.99. Better
estimators exist (for example the NSB estimator of Nemenman, Shafee and Bialek), but Miller–Madow
is the standard first fix.
:::
:::

:::exercise [hard] Inverting the binary entropy function
Many bounds in coding theory ask the reverse question: which bias $q \le \tfrac12$ gives a coin
with exactly $H$ bits? Write `inv_h(H)` that returns the unique $q \in [0, \tfrac12]$ with
$h(q) = H$, for $0 \le H \le 1$, accurate to $10^{-10}$. Then explain why the inverse is unique on
$[0, \tfrac12]$.

```python starter
import math

def inv_h(H):
    pass
```

```python tests
import math
def h(q):
    return 0.0 if q <= 0 or q >= 1 else -q*math.log2(q) - (1-q)*math.log2(1-q)
assert inv_h(0) == 0 or abs(inv_h(0)) < 1e-10
assert abs(inv_h(1) - 0.5) < 1e-6, "h is flat near 1/2, so floating point limits accuracy there"
for H in [0.1, 0.25, 0.5, 0.8112781244591328, 0.99]:
    q = inv_h(H)
    assert 0 <= q <= 0.5, "answer must lie in [0, 1/2]"
    assert abs(h(q) - H) < 1e-9, f"h(inv_h({H})) should be {H}"
assert abs(inv_h(0.8112781244591328) - 0.25) < 1e-9
```

:::hint
On $[0, \tfrac12]$, $h$ is continuous and strictly increasing, so **bisection** works: keep an
interval $[lo, hi]$ with $h(lo) \le H \le h(hi)$ and halve it about 60 times.
:::

:::solution
```python
import math

def inv_h(H):
    def h(q):
        return 0.0 if q <= 0 or q >= 1 else -q*math.log2(q) - (1-q)*math.log2(1-q)
    lo, hi = 0.0, 0.5
    for _ in range(100):
        mid = (lo + hi) / 2
        if h(mid) < H:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
```
*Uniqueness.* The derivative is $h'(q) = \log_2 \frac{1-q}{q}$, which is positive for
$0 < q < \tfrac12$. So $h$ is strictly increasing there, rising continuously from 0 to 1; by the
intermediate value theorem each $H \in [0, 1]$ is hit exactly once. Bisection halves the interval
each step, so 100 steps shrink it far below $10^{-10}$. Newton's method would converge faster but
struggles near $q = 0$, where $h'$ blows up.
:::
:::

:::summary
- The **self-information** of an outcome is $-\log_2 p(x)$ bits: rare events are more informative, and information from independent events adds.
- **Entropy** $H(X) = -\sum p(x)\log_2 p(x)$ is the average surprise; it depends only on the probabilities, with $0 \log 0 = 0$. One bit is $\ln 2$ nats.
- $0 \le H(X) \le \log_2 n$: zero only for a certain outcome, maximal only for the uniform distribution (proof by Jensen's inequality).
- The **binary entropy function** $h(q)$ is symmetric, concave, peaks at 1 bit for $q = \tfrac12$, and is about $\tfrac12$ at $q = 0.11$.
- Entropy is the minimum average number of yes/no questions (bits of a prefix code) per outcome, up to less than one extra question; lesson 3 proves it.
- The **grouping rule** $H(p_1,\dots,p_n) = h(p_1) + (1-p_1)H(\text{rest, renormalised})$ previews the chain rule.
- The plug-in estimate from data is **biased low**; the Miller–Madow correction adds $(\hat K-1)/(2N\ln 2)$ bits.
:::
