---
title: "Channels and capacity"
minutes: 110
objectives:
  - "Model a noisy link as a discrete memoryless channel with a transition matrix"
  - "Define capacity as the maximum mutual information and derive it for the binary symmetric, erasure and symmetric channels"
  - "Compute the capacity of any discrete channel with the Blahut–Arimoto algorithm, with a certified error bound"
  - "State the noisy-channel coding theorem, sketch why rates below capacity work, and prove the converse with Fano's inequality"
  - "Use the Shannon–Hartley formula for the Gaussian channel"
---

Every wire, radio link and disk drive makes mistakes. A Wi-Fi bit can be flipped by a microwave
oven; a bit on a hard disk can fade; a photon from a deep-space probe can be lost in background
noise. Before 1948 engineers assumed that the only way to make errors rarer was to slow down: repeat
every bit three times, then five, then nine, and accept that perfect reliability would need infinite
repetition and a rate of zero. Shannon proved the opposite. Every channel has a number $C$, its
**capacity**, such that you can send information at any rate below $C$ with an error probability as
small as you like, and at no rate above it. A wire that flips 10% of its bits can carry about 0.53
reliable bits per use, not zero. This lesson defines capacity, computes it, and shows why the theorem
is true. The next lesson builds the codes.

## Discrete memoryless channels

A **discrete memoryless channel** (DMC) has an input alphabet $\mathcal{X}$, an output alphabet
$\mathcal{Y}$ and a **transition matrix** $W$ with $W(y \mid x) = P(Y = y \mid X = x)$: row $x$ is the
distribution of the output when $x$ is sent, so every row sums to 1. **Memoryless** means each use of
the channel acts independently:
$P(y_1 \dots y_n \mid x_1 \dots x_n) = \prod_i W(y_i \mid x_i)$.

The standard examples:

| Channel | Behaviour | Matrix (rows = inputs) |
|---|---|---|
| **Binary symmetric** BSC($\varepsilon$) | flips each bit with probability $\varepsilon$ | $\begin{pmatrix}1-\varepsilon & \varepsilon\\ \varepsilon & 1-\varepsilon\end{pmatrix}$ |
| **Binary erasure** BEC($\alpha$) | loses each bit with probability $\alpha$; output `?` | $\begin{pmatrix}1-\alpha & \alpha & 0\\ 0 & \alpha & 1-\alpha\end{pmatrix}$ |
| **Z-channel** | a 1 may turn into 0 (probability $q$); a 0 never changes | $\begin{pmatrix}1 & 0\\ q & 1-q\end{pmatrix}$ |
| **Noisy typewriter** | each of 26 letters arrives as itself or the next letter, equally likely | $W(x \mid x) = W(x{+}1 \mid x) = \tfrac12$ |

The BSC models a link with bit errors; the BEC models packet loss, where you *know* what is missing;
the Z-channel models optical links where photons can be lost but not created.

## Capacity

The channel is fixed, but the sender chooses how often to use each input, a distribution $p(x)$. The
mutual information $I(X; Y)$ then measures how much the output reveals about the input per use.

:::definition Channel capacity
The **(information) capacity** of a channel $W$ is
$$ C = \max_{p(x)} I(X; Y), $$
measured in bits per channel use, where the maximum is over all input distributions.
:::

The maximum exists because $I$ is a continuous function on the closed, bounded set of distributions;
moreover $I$ is **concave** in $p$ for fixed $W$ (Cover and Thomas, Theorem 2.7.4), so any local
maximum is global and numerical maximisation is safe. Since $I(X;Y) \le \min(H(X), H(Y))$, we always
have $0 \le C \le \min(\log_2|\mathcal{X}|, \log_2|\mathcal{Y}|)$.

:::theorem Capacities of the standard channels
- BSC($\varepsilon$): $C = 1 - h(\varepsilon)$, achieved by the uniform input.
- BEC($\alpha$): $C = 1 - \alpha$, achieved by the uniform input.
- Noisy typewriter on 26 letters: $C = \log_2 13$.
:::

:::proof
*BSC.* $I(X;Y) = H(Y) - H(Y \mid X)$. Whatever $x$ is sent, the output is $x$ flipped with probability
$\varepsilon$, so $H(Y \mid X = x) = h(\varepsilon)$ and $H(Y \mid X) = h(\varepsilon)$ for every input
distribution. Then $I \le 1 - h(\varepsilon)$ because $H(Y) \le 1$, with equality when $Y$ is uniform,
which happens for a uniform $X$.

*BEC.* Let $P(X = 1) = a$ and let $E$ be the indicator of an erasure, independent of $X$. Use
$I = H(X) - H(X \mid Y)$. If $Y$ is not `?`, it equals $X$, leaving no uncertainty; if $Y$ is `?`
(probability $\alpha$, independently of $X$), all of $H(X)$ remains. So $H(X \mid Y) = \alpha H(X)$ and
$I = (1 - \alpha) H(X) = (1-\alpha)h(a)$, maximised at $a = \tfrac12$.

*Noisy typewriter.* Every row has two outputs with probability $\tfrac12$, so $H(Y \mid X) = 1$ for any
input distribution; a uniform input makes $Y$ uniform on 26 letters, so $C = \log_2 26 - 1 = \log_2 13$.
A zero-error scheme achieves it directly: use only every other letter (A, C, E, ...); their possible
outputs never overlap, so 13 messages pass perfectly in each use. $\blacksquare$
:::

The erasure result is intuitive: a fraction $\alpha$ of the uses are wasted, and no more. The BSC is
harsher than the BEC with the same error rate: $1 - h(0.1) \approx 0.531$ but $1 - 0.1 = 0.9$, because
on the BSC you do not know *which* bits are wrong. Locating errors costs information.

These three are all **symmetric**: every row is a permutation of every other row, and every column is
a permutation of every other column (the typewriter is symmetric under shifting letters). For any
symmetric channel the same argument gives
$$ C = \log_2 |\mathcal{Y}| - H(\text{a row of } W), $$
achieved by the uniform input. (The BEC is not quite symmetric in this sense, which is why it needed
its own argument.)

## Computing capacity: the Blahut–Arimoto algorithm

For an asymmetric channel such as the Z-channel there is no symmetry to exploit, and the maximising
input is not uniform. In 1972 Richard Blahut and Suguru Arimoto independently gave an algorithm that
computes the capacity of any DMC, with a certificate of accuracy. Write $W_x = W(\cdot \mid x)$ for row
$x$ and $r = pW$ for the output distribution. A short calculation with the KL form of mutual information
gives
$$ I(p) = \sum_x p(x)\, D(W_x \,\|\, r). $$
Each input $x$ contributes the divergence between its output distribution and the average output: how
distinguishable it is. The algorithm repeatedly moves weight towards inputs that are more
distinguishable than average:

1. Start with the uniform $p$.
2. Compute $r = pW$ and $D_x = D(W_x \,\|\, r)$ for every input $x$.
3. Update $p(x) \leftarrow p(x)\, 2^{D_x} \,/\, \sum_{x'} p(x') 2^{D_{x'}}$ and repeat from step 2.

:::theorem Capacity sandwich
For any input distribution $p$ with output distribution $r = pW$,
$$ I(p) \;\le\; C \;\le\; \max_x D(W_x \,\|\, r). $$
:::

:::proof
The left inequality is the definition of $C$ as a maximum. For the right, take any input distribution
$p'$ with output $r' = p'W$. For every distribution $r$ on outputs,
$$ \sum_x p'(x) D(W_x \,\|\, r) = \sum_{x,y} p'(x)W(y \mid x) \log_2 \frac{W(y\mid x)}{r'(y)}
   + \sum_y r'(y) \log_2 \frac{r'(y)}{r(y)} = I(p') + D(r' \,\|\, r) \ge I(p'). $$
So $I(p') \le \sum_x p'(x) D(W_x \,\|\, r) \le \max_x D(W_x \,\|\, r)$. Maximising over $p'$ gives
$C \le \max_x D(W_x \,\|\, r)$. $\blacksquare$
:::

Both bounds are cheap to compute at every iteration, so we can stop as soon as they are within a
tolerance, knowing $C$ to that accuracy. (Blahut and Arimoto also proved that the iteration converges
to $C$: it is an alternating maximisation of a concave function of two arguments.)

```python run
import numpy as np

def blahut_arimoto(W, tol=1e-10, max_iter=100_000):
    """Capacity in bits of the channel with transition matrix W (rows = inputs)."""
    W = np.asarray(W, dtype=float)
    p = np.full(W.shape[0], 1 / W.shape[0])
    for it in range(max_iter):
        r = p @ W
        with np.errstate(divide="ignore", invalid="ignore"):
            terms = np.where(W > 0, W * np.log2(W / r), 0.0)
        D = terms.sum(axis=1)                      # D(W_x || r) for each input x
        lower, upper = p @ D, D.max()
        if upper - lower < tol:
            break
        p = p * np.exp2(D)
        p /= p.sum()
    return lower, upper, p, it

channels = {
    "BSC(0.1)": [[0.9, 0.1], [0.1, 0.9]],
    "BEC(0.2)": [[0.8, 0.2, 0.0], [0.0, 0.2, 0.8]],
    "Z-channel q = 0.5": [[1.0, 0.0], [0.5, 0.5]],
}
for name, W in channels.items():
    lo, up, p, it = blahut_arimoto(W)
    print(f"{name:18s} C = {lo:.6f} bits (upper bound {up:.6f}), input {np.round(p, 4)}, {it} iterations")
print("1 - h(0.1) =", round(1 - (-0.1*np.log2(0.1) - 0.9*np.log2(0.9)), 6))
```

:::example The Z-channel
**Problem.** In a Z-channel a sent 1 arrives as 0 with probability $q = \tfrac12$; a sent 0 always
arrives correctly. Find its capacity and the best input distribution, and explain why the best
input is not uniform.

**Plan.** Write $I$ as a function of $a = P(X = 1)$, maximise by calculus, and compare with
Blahut–Arimoto.

**Solution.**

1. $P(Y = 1) = a(1-q) = a/2$. Given $X = 0$ the output is certain; given $X = 1$ it is a fair coin.
   So $H(Y \mid X) = a \cdot h(\tfrac12) = a$, and $I(a) = h(a/2) - a$.
2. Differentiate: $h'(t) = \log_2\frac{1-t}{t}$, so $I'(a) = \tfrac12 \log_2 \frac{1 - a/2}{a/2} - 1$.
3. Setting $I'(a) = 0$: $\frac{1 - a/2}{a/2} = 4$, so $a/2 = \tfrac15$ and $a = \tfrac25$.
4. $C = h(\tfrac15) - \tfrac25 = 0.7219 - 0.4 = 0.3219$ bits, which equals $\log_2 \tfrac54$.

**Check.** Blahut–Arimoto above gives $C = 0.321928$ with input $(0.6, 0.4)$. The uniform input gives
only $h(\tfrac14) - \tfrac12 \approx 0.311$ bits. A 1 is the "fragile" input, so the best strategy sends
it less often than a 0. The general formula, derived the same way, is
$C = \log_2\!\big(1 + (1-q)\,q^{q/(1-q)}\big)$, and you can check it in the exercises.
:::

## The noisy-channel coding theorem

To beat noise we send **blocks**. An $(M, n)$ **code** has $M$ messages, an encoder that maps message
$w$ to a **codeword** $x^n(w)$ of $n$ channel inputs, and a decoder that maps the received $y^n$ to a
guess $\hat w$. Its **rate** is $R = \frac{\log_2 M}{n}$ bits per channel use, and its **maximal error
probability** is the largest, over messages, of $P(\hat w \ne w)$. A rate $R$ is **achievable** if there
are codes of rate at least $R$ whose error probability tends to 0 as $n \to \infty$.

:::theorem Noisy-channel coding theorem (Shannon, 1948)
For a discrete memoryless channel with capacity $C$:
1. (**Achievability**) every rate $R < C$ is achievable;
2. (**Converse**) no rate $R > C$ is achievable: for any sequence of codes with rate $R > C$, the
   average error probability stays bounded away from 0 (in fact it tends to 1).
:::

The operational question ("how fast can I send reliably?") has the same answer as the information
question ("what is $\max I(X;Y)$?"). That is the theorem's real content.

### Why rates below capacity work: random codes and typical sets

The achievability proof is famous for not constructing a code at all. Shannon picked the $2^{nR}$
codewords **at random**, each symbol i.i.d. from the capacity-achieving distribution, and showed that
the *average* error probability over all random codes tends to 0 when $R < C$; then some particular
code must be at least as good as the average.

The intuition comes from the typical sets of lesson 3. Send a codeword $x^n$. By the AEP the output
$y^n$ lands, with high probability, in a "noise ball" of about $2^{nH(Y \mid X)}$ sequences that are
jointly typical with $x^n$. All outputs together lie in about $2^{nH(Y)}$ typical sequences. If the
noise balls of different codewords do not overlap much, the decoder can tell which codeword was sent.
How many non-overlapping balls fit?
$$ \frac{2^{nH(Y)}}{2^{nH(Y \mid X)}} = 2^{n(H(Y) - H(Y \mid X))} = 2^{nI(X;Y)}. $$
So about $2^{nC}$ messages can be distinguished: rate $C$. The decoder in the proof looks for the
unique codeword jointly typical with $y^n$; the probability that a *wrong* random codeword looks
jointly typical is about $2^{-nI(X;Y)}$, and with $2^{nR}$ wrong codewords the union bound gives a total
of about $2^{-n(I - R)}$, which vanishes when $R < I$.

You can watch this happen. Below, random binary codes of rate $\tfrac13$ are used on a BSC with
$\varepsilon = 0.1$ (capacity 0.531), decoded by choosing the nearest codeword in Hamming distance
(which is maximum-likelihood decoding for the BSC). Then the same is done at rate $\tfrac23$, above
capacity.

```python run
import numpy as np
rng = np.random.default_rng(0)
eps = 0.1

def block_error(n, k, trials):
    M = 2 ** k
    code = rng.integers(0, 2, (M, n), dtype=np.uint8)      # a random codebook
    errors = 0
    for _ in range(trials):
        w = rng.integers(M)
        y = code[w] ^ (rng.random(n) < eps)                 # BSC: flip each bit w.p. eps
        d = (code != y).sum(axis=1)                         # Hamming distance to every codeword
        guess = rng.choice(np.flatnonzero(d == d.min()))    # nearest codeword, ties at random
        errors += guess != w
    return errors / trials

print("rate 1/3 (below capacity 0.531):")
for n in [9, 18, 27, 36]:
    print(f"  n = {n:2d}, {2**(n//3):5d} codewords: block error {block_error(n, n // 3, 1000):.3f}")
print("rate 2/3 (above capacity):")
for n in [9, 12, 15, 18]:
    print(f"  n = {n:2d}, {2**(2*n//3):5d} codewords: block error {block_error(n, 2 * n // 3, 300):.3f}")
```

Below capacity, the error rate falls steadily as blocks get longer; above it, it is large and creeps
upwards (the converse says it must tend to 1, slowly at these tiny sizes). Random codes
are terrible to *decode* (the decoder searched all $2^k$ codewords), which is why lesson 6 studies codes
with structure. Modern LDPC and polar codes come within a fraction of a decibel of capacity with fast
decoders, a story that took fifty years.

### Why rates above capacity fail: the converse

The converse has a complete proof that uses only tools from lesson 2.

:::proof
Let the message $W$ be uniform on $2^{nR}$ values, so $H(W) = nR$. It is encoded as $X^n$, sent through
the channel to give $Y^n$, and decoded as $\hat W$; let $P_e = P(\hat W \ne W)$.

1. Split the entropy of the message: $nR = H(W) = H(W \mid Y^n) + I(W; Y^n)$.
2. **Fano's inequality** (lesson 2) with at most $2^{nR}$ values:
   $H(W \mid Y^n) \le h(P_e) + P_e \log_2(2^{nR} - 1) \le 1 + P_e\, nR$.
3. **Data processing**: $W \to X^n \to Y^n$ is a Markov chain, so $I(W; Y^n) \le I(X^n; Y^n)$.
4. **Memorylessness**: $H(Y^n \mid X^n) = \sum_i H(Y_i \mid Y^{i-1}, X^n) = \sum_i H(Y_i \mid X_i)$,
   because $Y_i$ depends only on $X_i$. With $H(Y^n) \le \sum_i H(Y_i)$ (conditioning reduces
   entropy, through the chain rule):
   $$ I(X^n; Y^n) = H(Y^n) - \sum_i H(Y_i \mid X_i) \le \sum_i \big(H(Y_i) - H(Y_i \mid X_i)\big)
      = \sum_i I(X_i; Y_i) \le nC. $$
5. Combine: $nR \le 1 + P_e nR + nC$, that is
   $$ P_e \;\ge\; 1 - \frac{C}{R} - \frac{1}{nR}. $$
If $R > C$, the right-hand side tends to $1 - C/R > 0$: the error probability cannot go to zero. $\blacksquare$
:::

The theorem is a statement about long blocks. For finite $n$ there is a penalty: the best achievable
rate is approximately $C - \sqrt{V/n}\,Q^{-1}(P_e)$, where $V$ is the **channel dispersion** (Polyanskiy,
Poor and Verdú, 2010). Short packets, as in control systems, pay a real price for their shortness.

## The Gaussian channel and the Shannon–Hartley formula

Many physical channels add continuous noise: $Y = X + Z$, with $Z \sim \mathcal{N}(0, N)$, and the
transmitter limited to average power $E[X^2] \le P$. Here
$I(X;Y) = h(Y) - h(Z)$ (differential entropies), and since a Gaussian has the largest differential
entropy for its variance (the aside in lesson 1), the best input is Gaussian, giving
$$ C = \tfrac12 \log_2\!\left(1 + \frac{P}{N}\right) \text{ bits per use.} $$
A band-limited channel of bandwidth $B$ hertz allows $2B$ independent uses per second, which gives the
**Shannon–Hartley** formula
$$ C = B \log_2(1 + \text{SNR}) \text{ bits per second}, $$
where SNR $= P/N$ is the signal-to-noise ratio (often quoted in decibels: $10\log_{10}\text{SNR}$).

:::example An old telephone line
**Problem.** An analogue telephone line passes about 3 kHz of bandwidth with an SNR of 30 dB. What is
its capacity? Modems of the 1990s reached 33.6 kbit/s on good lines; how does that compare?

**Plan.** Convert decibels to a ratio, then apply Shannon–Hartley.

**Solution.**

1. 30 dB means $10\log_{10}\text{SNR} = 30$, so SNR $= 10^3 = 1000$.
2. $C = 3000 \times \log_2(1001) \approx 3000 \times 9.967 \approx 29{,}900$ bits per second.

```python run
import numpy as np
for B, snr_db in [(3000, 30), (3400, 35), (20e6, 25)]:
    snr = 10 ** (snr_db / 10)
    print(f"B = {B:>10,.0f} Hz, SNR = {snr_db} dB: C = {B * np.log2(1 + snr):>14,.0f} bit/s")
```

**Check.** About 30 kbit/s, the same order as real modems; 33.6 kbit/s modems relied on lines with
somewhat more bandwidth and SNR (about 3.4 kHz and 35 dB give 39 kbit/s). (56k modems needed a digital
link at one end, which changes the noise.) A 20 MHz Wi-Fi channel at 25 dB supports about 166 Mbit/s
per spatial stream: the same formula, scaled up.
:::

:::warning Common mistakes
- **Thinking noise forces the rate to zero.** Repetition codes do need rate $\to 0$ for error $\to 0$,
  but good codes do not: any rate below $C$ works with vanishing error.
- **Using a uniform input for every channel.** It is optimal for symmetric channels, not in general;
  for the Z-channel it loses about 0.011 bits per use.
- **Confusing the BSC and the BEC.** An erasure tells you *where* the problem is; a flip does not. BEC($\alpha$) has capacity $1 - \alpha$, BSC($\alpha$) only $1 - h(\alpha)$.
- **Forgetting that BSC($\varepsilon$) and BSC($1-\varepsilon$) have the same capacity.** A channel that
  flips 90% of bits is as good as one that flips 10%: just invert the output. Only $\varepsilon = \tfrac12$
  is useless.
- **Reading capacity as a guarantee for short blocks.** The theorem is asymptotic; at a block length of
  100 bits the best codes fall noticeably short of $C$.
- **Mixing logarithm bases in Blahut–Arimoto.** If $D$ is in bits, the update multiplies by $2^{D}$; with
  nats, by $e^{D}$. Mixing them changes the iteration (it still converges, but the bounds are wrong).
:::

:::quiz Quick check
- q: 'What is the capacity of a binary symmetric channel with crossover probability 0.11?'
  options: ['About 0.5 bits per use', 'About 0.89 bits per use', 'About 0.11 bits per use', 'Zero, because the channel makes errors']
  answer: A
  solution: |
    1. $C = 1 - h(0.11)$ and $h(0.11) \approx 0.4999$.
    2. So $C \approx 0.5$ bits per use: answer **A**.
    3. B is $1 - \varepsilon$, the capacity of an *erasure* channel with that loss rate. C confuses $C$ with $\varepsilon$. D ignores coding.
- q: 'Which channels have capacity exactly 1 bit per use? Select all that apply.'
  type: multi
  options: ['BSC(0)', 'BSC(1)', 'BSC(0.5)', 'BEC(0)']
  answer: [A, B, D]
  solution: |
    1. A: a perfect wire carries 1 bit per use.
    2. B: a channel that always flips is perfect once the receiver inverts every bit: $1 - h(1) = 1$.
    3. C: $1 - h(0.5) = 0$; the output is independent of the input.
    4. D: no erasures means a perfect binary wire.
- q: 'A code for a channel of capacity 0.5 has rate 0.75. What does the converse guarantee for long blocks?'
  options: ['The error probability is at least about $1/3$', 'The error probability can be made arbitrarily small with enough decoding effort', 'The error probability is exactly $0.25$', 'Nothing, because the converse only applies to random codes']
  answer: A
  solution: |
    1. The converse gives $P_e \ge 1 - C/R - 1/(nR) \to 1 - 0.5/0.75 = 1/3$.
    2. So no code of that rate gets below about $1/3$: answer **A**.
    3. B contradicts the converse. D is false: the converse holds for every code and every decoder.
- q: 'In Blahut–Arimoto, after some iteration $p\cdot D = 0.7121$ and $\max_x D_x = 0.7125$ bits. What do you know?'
  options: ['$0.7121 \le C \le 0.7125$', '$C = 0.7123$ exactly', '$C \ge 0.7125$', 'Nothing until the algorithm converges']
  answer: A
  solution: |
    1. The sandwich theorem says $I(p) \le C \le \max_x D(W_x\,\|\,r)$ at every iteration, and $I(p) = \sum_x p(x)D_x$.
    2. So $C$ lies between the two numbers: answer **A**.
    3. B assumes the midpoint, which is not guaranteed. C reverses the upper bound. D ignores the certificate.
:::

## Exercises

:::exercise [easy] Capacities of the binary channels
Write `bsc_capacity(eps)` and `bec_capacity(alpha)` in bits per use.

```python starter
import math

def bsc_capacity(eps):
    pass

def bec_capacity(alpha):
    pass
```

```python tests
assert abs(bsc_capacity(0.1) - 0.5310044064107188) < 1e-12
assert bsc_capacity(0) == 1 and bsc_capacity(1) == 1
assert abs(bsc_capacity(0.5)) < 1e-12
assert abs(bsc_capacity(0.2) - bsc_capacity(0.8)) < 1e-12, "BSC(e) and BSC(1-e) are equally good"
assert abs(bec_capacity(0.2) - 0.8) < 1e-12
assert bec_capacity(0.1) > bsc_capacity(0.1), "erasures are kinder than flips"
```

:::solution
```python
import math

def bsc_capacity(eps):
    if eps <= 0 or eps >= 1:
        return 1.0
    return 1 + eps * math.log2(eps) + (1 - eps) * math.log2(1 - eps)

def bec_capacity(alpha):
    return 1 - alpha
```
$1 - h(\varepsilon)$ written out: $h(\varepsilon) = -\varepsilon\log_2\varepsilon - (1-\varepsilon)\log_2(1-\varepsilon)$.
At $\varepsilon \in \{0, 1\}$ the channel is deterministic and carries a full bit. With the same
fraction of damaged bits, the erasure channel carries more because the receiver knows which bits to
distrust.
:::
:::

:::exercise [easy] The repetition code
Send each bit $n$ times ($n$ odd) over BSC($\varepsilon$) and decode by majority vote. Write
`repetition_error(n, eps)` giving the probability that the decoded bit is wrong. How long a repetition
code do you need for an error rate below $10^{-6}$ when $\varepsilon = 0.1$, and what is its rate?

```python starter
from math import comb

def repetition_error(n, eps):
    pass
```

```python tests
assert abs(repetition_error(1, 0.1) - 0.1) < 1e-12
assert abs(repetition_error(3, 0.1) - 0.028) < 1e-12, "3 eps^2 (1-eps) + eps^3"
assert abs(repetition_error(5, 0.1) - 0.00856) < 1e-12
assert repetition_error(23, 0.1) < 1e-6 < repetition_error(21, 0.1)
```

:::solution
```python
from math import comb

def repetition_error(n, eps):
    return sum(comb(n, j) * eps**j * (1 - eps)**(n - j) for j in range(n // 2 + 1, n + 1))
```
The majority is wrong when more than half of the $n$ copies are flipped: a binomial tail. The tests show
that $n = 23$ is the shortest odd length below $10^{-6}$ (about $4.7 \times 10^{-7}$), so the rate is
$1/23 \approx 0.043$ bits per use. Capacity is 0.531, more than 12 times higher: Shannon's theorem says codes exist that reach error
$10^{-6}$ at, say, rate 0.5. Repetition spends redundancy very inefficiently.
:::
:::

:::exercise [medium] Capacity by brute force for binary inputs
For a channel with **two** inputs, capacity is a maximum over one number, $a = P(X = 1)$. Write
`mutual_info(p, W)` (bits, for input distribution `p` and matrix `W`) and `binary_capacity(W)` that
returns `(C, a)` by evaluating $a$ on a grid of 100,001 points in $[0, 1]$.

```python starter
import numpy as np

def mutual_info(p, W):
    pass

def binary_capacity(W):
    pass
```

```python tests
import numpy as np
C, a = binary_capacity([[0.9, 0.1], [0.1, 0.9]])
assert abs(C - 0.5310044064107188) < 1e-9 and abs(a - 0.5) < 1e-4
C, a = binary_capacity([[1, 0], [0.5, 0.5]])
assert abs(C - np.log2(1.25)) < 1e-9 and abs(a - 0.4) < 1e-4, "Z-channel: a = 2/5"
C, a = binary_capacity([[0.6, 0.3, 0.1], [0.1, 0.3, 0.6]])
assert abs(C - 0.28582905499237093) < 1e-9
assert abs(mutual_info([1, 0], [[0.9, 0.1], [0.1, 0.9]])) < 1e-12, "a constant input carries nothing"
```

:::hint
Write $I$ in the form $\sum_x p(x) D(W_x \,\|\, r)$ with $r = pW$, skipping terms where $W = 0$ or
$p = 0$. For the grid, loop over `np.linspace(0, 1, 100001)` and keep the best.
:::

:::solution
```python
import numpy as np

def mutual_info(p, W):
    p, W = np.asarray(p, float), np.asarray(W, float)
    r = p @ W
    total = 0.0
    for x in range(len(p)):
        if p[x] == 0:
            continue
        m = W[x] > 0
        total += p[x] * (W[x, m] * np.log2(W[x, m] / r[m])).sum()
    return float(total)

def binary_capacity(W):
    grid = np.linspace(0, 1, 100001)
    vals = [mutual_info([1 - a, a], W) for a in grid]
    i = int(np.argmax(vals))
    return vals[i], float(grid[i])
```
Because $I$ is concave in $a$, the grid's best point is next to the true maximiser and the value is
accurate to second order: an error of $10^{-5}$ in $a$ costs only about $10^{-10}$ in $I$. Brute force
does not scale to many inputs (a grid over $m$ inputs has $N^{m-1}$ points), which is why Blahut–Arimoto
matters.
:::
:::

:::exercise [medium] Symmetric channels
Write `symmetric_capacity(W)` for a channel whose rows are permutations of each other and whose columns
are permutations of each other, using $C = \log_2|\mathcal{Y}| - H(\text{row})$. Check it on a 3-ary
channel and on the noisy typewriter.

```python starter
import numpy as np

def symmetric_capacity(W):
    pass
```

```python tests
import numpy as np
W3 = [[0.7, 0.2, 0.1], [0.1, 0.7, 0.2], [0.2, 0.1, 0.7]]
assert abs(symmetric_capacity(W3) - 0.4281828512741166) < 1e-12
T = np.zeros((26, 26))
for i in range(26):
    T[i, i] = T[i, (i + 1) % 26] = 0.5
assert abs(symmetric_capacity(T) - np.log2(13)) < 1e-12
assert abs(symmetric_capacity([[0.9, 0.1], [0.1, 0.9]]) - 0.5310044064107188) < 1e-12
```

:::solution
```python
import numpy as np

def symmetric_capacity(W):
    W = np.asarray(W, float)
    row = W[0][W[0] > 0]
    return float(np.log2(W.shape[1]) + (row * np.log2(row)).sum())
```
*Why the formula holds.* Every row has the same entropy, so $H(Y \mid X) = H(\text{row})$ for any input.
With a uniform input, each output's probability is the column sum divided by $|\mathcal{X}|$, and the
columns are permutations of each other so all column sums are equal: $Y$ is uniform, and
$H(Y) = \log_2|\mathcal{Y}|$ is the largest possible. Both terms are at their best simultaneously. For
the 3-ary channel, $\log_2 3 - H(0.7, 0.2, 0.1) = 1.585 - 1.157 = 0.428$ bits.
:::
:::

:::exercise [hard] Blahut–Arimoto with a certificate
Write `capacity(W, tol)` that runs Blahut–Arimoto from the uniform input and returns
`(lower, upper, p)` with `upper - lower < tol`, where `lower` $= I(p)$ and `upper` $= \max_x D(W_x \,\|\, r)$
(both in bits). It must handle zeros in `W`.

```python starter
import numpy as np

def capacity(W, tol=1e-9):
    pass
```

```python tests
import numpy as np
lo, up, p = capacity([[1, 0], [0.5, 0.5]])
assert up - lo < 1e-9 and lo <= np.log2(1.25) + 1e-12 <= up + 2e-12
assert np.allclose(p, [0.6, 0.4], atol=1e-4)
lo, up, p = capacity([[0.8, 0.2, 0], [0, 0.2, 0.8]])
assert abs(lo - 0.8) < 1e-9, "BEC(0.2)"
rng = np.random.default_rng(2)
for _ in range(20):
    W = rng.dirichlet(np.ones(4), size=3)
    lo, up, p = capacity(W, 1e-8)
    assert 0 <= up - lo < 1e-8 and abs(p.sum() - 1) < 1e-12
    for _ in range(50):                      # no random input beats the computed capacity
        q = rng.dirichlet(np.ones(3)); r = q @ W
        Iq = sum(q[x] * (W[x] * np.log2(W[x] / r)).sum() for x in range(3))
        assert Iq <= up + 1e-12
```

:::hint
Use `np.where(W > 0, W * np.log2(W / r), 0.0)` inside `np.errstate(divide="ignore", invalid="ignore")`
to compute all the terms of $D(W_x \,\|\, r)$ at once. The update is `p = p * np.exp2(D); p /= p.sum()`.
:::

:::solution
```python
import numpy as np

def capacity(W, tol=1e-9):
    W = np.asarray(W, float)
    p = np.full(W.shape[0], 1 / W.shape[0])
    while True:
        r = p @ W
        with np.errstate(divide="ignore", invalid="ignore"):
            D = np.where(W > 0, W * np.log2(W / r), 0.0).sum(axis=1)
        lower, upper = float(p @ D), float(D.max())
        if upper - lower < tol:
            return lower, upper, p
        p = p * np.exp2(D)
        p /= p.sum()
```
Inputs with larger $D(W_x \,\|\, r)$ are more distinguishable from the average output, and the update
multiplies their weight by $2^{D_x}$. At the optimum every input in use has the same divergence, equal to
$C$ (the **Kuhn–Tucker conditions** for capacity), so the lower and upper bounds meet. The test's random
inputs illustrate the sandwich theorem: none ever exceeds the certified upper bound. Terms with
$W(y \mid x) = 0$ contribute 0, and $r(y) > 0$ wherever some $W(y \mid x) > 0$ with $p(x) > 0$, so no
division by zero survives the `where`.
:::
:::

:::exercise [hard] The Z-channel in closed form
Derive the capacity of the Z-channel with $W = \begin{pmatrix}1 & 0\\ q & 1-q\end{pmatrix}$, $0 < q < 1$:
show that the best $a = P(X = 1)$ satisfies $a(1-q) = \frac{1}{1 + 2^{h(q)/(1-q)}}$ and that
$C = \log_2\!\big(1 + (1-q)\,q^{q/(1-q)}\big)$. Then write `z_capacity(q)` returning `(C, a)` from these
formulas.

```python starter
import math

def z_capacity(q):
    pass
```

```python tests
import math
C, a = z_capacity(0.5)
assert abs(C - math.log2(1.25)) < 1e-12 and abs(a - 0.4) < 1e-12
def I(a, q):
    h = lambda t: 0 if t <= 0 or t >= 1 else -t*math.log2(t) - (1-t)*math.log2(1-t)
    return h(a * (1 - q)) - a * h(q)
for q in [0.05, 0.2, 0.5, 0.8, 0.95]:
    C, a = z_capacity(q)
    assert abs(I(a, q) - C) < 1e-12, "C must equal I at the optimal a"
    assert all(I(b / 1000, q) <= C + 1e-12 for b in range(1001)), "nothing on a grid does better"
    assert a < 0.5, "the fragile input is used less than half the time"
```

:::hint
$P(Y = 1) = a(1-q)$ and $H(Y \mid X) = a\,h(q)$, so $I(a) = h(a(1-q)) - a\,h(q)$. Set the derivative to
zero using $h'(t) = \log_2\frac{1-t}{t}$; solve for $t = a(1-q)$. For $C$, substitute back and simplify
$h(t) - a\,h(q)$ using the optimality condition; $2^{-h(q)/(1-q)} = q^{q/(1-q)}(1-q)$ helps.
:::

:::solution
*Derivation.* With $t = a(1-q)$, $I(a) = h(t) - a\,h(q)$ and
$I'(a) = (1-q)\log_2\frac{1-t}{t} - h(q) = 0$, so $\frac{1-t}{t} = 2^{h(q)/(1-q)} =: K$ and
$t = \frac{1}{1+K}$. Since $I$ is concave, this stationary point is the maximum. Substituting,
$h(t) = \log_2(1+K) - \frac{K}{1+K}\log_2 K$ and $a\,h(q) = \frac{t}{1-q}h(q) = \frac{\log_2 K}{1+K}$.
Hence $C = \log_2(1+K) - \frac{K+1}{1+K}\log_2 K = \log_2\frac{1+K}{K} = \log_2(1 + 1/K)$. Finally
$1/K = 2^{-h(q)/(1-q)} = 2^{(q\log_2 q + (1-q)\log_2(1-q))/(1-q)} = (1-q)\,q^{q/(1-q)}$.

```python
import math

def z_capacity(q):
    h = -q * math.log2(q) - (1 - q) * math.log2(1 - q)
    K = 2 ** (h / (1 - q))
    a = 1 / ((1 + K) * (1 - q))
    C = math.log2(1 + (1 - q) * q ** (q / (1 - q)))
    return C, a
```
For $q = \tfrac12$: $K = 4$, $t = \tfrac15$, $a = \tfrac25$ and $C = \log_2\tfrac54$, matching the lesson. The
optimal $a$ is always below $\tfrac12$ (it tends to $\tfrac12$ as $q \to 0$ and to $1/e \approx 0.37$ as $q \to 1$):
the input that can be damaged is used sparingly.
:::
:::

:::summary
- A **discrete memoryless channel** is a transition matrix $W(y \mid x)$ used independently at each step.
- **Capacity** $C = \max_{p(x)} I(X;Y)$; $I$ is concave in $p$, so the maximum is well behaved.
- BSC($\varepsilon$): $C = 1 - h(\varepsilon)$; BEC($\alpha$): $C = 1 - \alpha$; symmetric channels: $C = \log_2|\mathcal{Y}| - H(\text{row})$, all with uniform inputs. Asymmetric channels (the Z-channel) need non-uniform inputs.
- **Blahut–Arimoto** updates $p(x) \propto p(x)2^{D(W_x\|pW)}$, and the bounds $I(p) \le C \le \max_x D(W_x\,\|\,pW)$ certify its accuracy.
- **Noisy-channel coding theorem:** every rate below $C$ is achievable with vanishing error, and no rate above it is. Random coding with typical sets shows achievability (about $2^{nI}$ distinguishable noise balls); Fano + data processing prove the converse $P_e \ge 1 - C/R - 1/(nR)$.
- The Gaussian channel has $C = \tfrac12\log_2(1 + P/N)$ per use, and a band-limited one $C = B\log_2(1+\text{SNR})$ bits per second.
:::
