---
title: "Error-correcting codes"
minutes: 110
objectives:
  - "Use Hamming distance to say how many errors a code can detect and correct, and prove it"
  - "Describe a linear code by generator and parity-check matrices over GF(2) and find its minimum distance"
  - "Encode and syndrome-decode the Hamming (7,4) code and its extended SECDED version"
  - "Prove the Hamming (sphere-packing) and Singleton bounds, and recognise perfect codes"
  - "Compare simple codes with channel capacity by simulation, and place modern codes (Reed–Solomon, LDPC, polar) in the picture"
---

Smudge a QR code with coffee, or scratch a CD, and it still works. The server memory in a data centre
quietly fixes bits flipped by cosmic rays, millions of times a day across the world. In 1950 Richard
Hamming, tired of weekend jobs on the Bell Labs relay computers that stopped at the first error,
asked: if the machine can *detect* an error, why can it not *find and fix* it? The receiver never sees
which bits were damaged, yet with a little cleverly arranged redundancy it can work out exactly which
one was flipped. Lesson 5 proved that good codes exist at any rate below capacity but gave no practical
way to build or decode them. This lesson builds real codes, with the linear algebra that makes their
decoding fast, and the bounds that say how good any code can be.

## Distance: how far apart codewords must be

A **block code** of length $n$ is a set $\mathcal{C} \subseteq \{0,1\}^n$ of **codewords**. The
**Hamming distance** $d(u, v)$ between two words is the number of positions where they differ, and the
**weight** $w(u)$ is the number of 1s, so $d(u, v) = w(u \oplus v)$ with $\oplus$ the bitwise XOR. Hamming
distance is a genuine metric; in particular it obeys the **triangle inequality**
$d(u, w) \le d(u, v) + d(v, w)$ (each position where $u$ and $w$ differ is a position where $u$ differs from
$v$ or $v$ differs from $w$).

The **minimum distance** $d$ of a code is the smallest distance between two different codewords. A
code with $M$ codewords of length $n$ has **rate** $R = \frac{\log_2 M}{n}$.

:::theorem Detection and correction
A code with minimum distance $d$ can
1. **detect** any pattern of up to $d - 1$ errors, and
2. **correct** any pattern of up to $t = \lfloor (d-1)/2 \rfloor$ errors by decoding to the nearest codeword.
:::

:::proof
(1) Changing at most $d - 1$ bits of a codeword cannot reach another codeword, which is at least $d$ away;
so the received word is not a codeword and the error is noticed.

(2) Suppose codeword $c$ is sent and $r$ received with $d(c, r) \le t$. For any other codeword $c'$, the
triangle inequality gives $d(c', r) \ge d(c', c) - d(c, r) \ge d - t \ge 2t + 1 - t = t + 1 > d(c, r)$.
So $c$ is the unique nearest codeword. Geometrically: balls of radius $t$ around the codewords do not
overlap. $\blacksquare$
:::

Two baby examples show the trade-off between rate and distance:

* The **repetition code** of length $n$ has two codewords, $00\ldots0$ and $11\ldots1$: $d = n$, rate $1/n$.
* The **single parity-check code** appends one bit making the number of 1s even: $d = 2$, rate $(n-1)/n$.
  It detects one error but cannot correct any.

Good codes have both a high rate and a large distance. The rest of the lesson is about getting both.

## Linear codes

Arithmetic on bits modulo 2 (where $1 + 1 = 0$, so addition is XOR) makes $\{0, 1\}$ a field, called
**GF(2)**, and $\{0,1\}^n$ a vector space over it. A **linear code** is a subspace: the sum of any two
codewords is a codeword. If it has dimension $k$, it has $2^k$ codewords and rate $k/n$, and we call it
an $[n, k, d]$ code.

A linear code is described compactly by a $k \times n$ **generator matrix** $G$ whose rows form a basis:
the message $m \in \{0,1\}^k$ is encoded as $c = mG$. In **systematic form** $G = [\,I_k \mid P\,]$, the
codeword is the message followed by $n - k$ **parity bits**. Equivalently, the code is the set of
solutions of $Hc^{\mathsf T} = 0$ for an $(n-k) \times n$ **parity-check matrix** $H$; for systematic $G$ one
can take $H = [\,P^{\mathsf T} \mid I_{n-k}\,]$, and then $GH^{\mathsf T} = P + P = 0$.

Linearity makes the minimum distance easy to find.

:::theorem Distance of a linear code
1. The minimum distance equals the minimum **weight** of a non-zero codeword.
2. It also equals the smallest number of columns of $H$ that add up to zero.
:::

:::proof
(1) $d(c, c') = w(c \oplus c')$, and $c \oplus c'$ is a non-zero codeword whenever $c \ne c'$. Conversely, each
non-zero codeword $c$ has weight $d(c, 0)$, and $0$ is a codeword. So the two minima are the same set of numbers.

(2) $Hc^{\mathsf T}$ is the sum of the columns of $H$ at the positions where $c$ has a 1. So a codeword of
weight $w$ is exactly a set of $w$ columns summing to zero. $\blacksquare$
:::

Part (2) is the design principle for the most famous code of all: if every column of $H$ is non-zero
and all columns are different, no one or two columns sum to zero, so $d \ge 3$ and the code corrects one
error.

## The Hamming (7,4) code and syndrome decoding

Take $r = 3$ parity checks and use as the columns of $H$ **all seven non-zero 3-bit vectors**. That gives
a $[7, 4, 3]$ code. In systematic form, with message bits $m_1 m_2 m_3 m_4$ followed by parity bits
$p_1 p_2 p_3$:
$$ G = \begin{pmatrix} 1&0&0&0&1&1&0\\ 0&1&0&0&1&0&1\\ 0&0&1&0&0&1&1\\ 0&0&0&1&1&1&1 \end{pmatrix}, \qquad
   H = \begin{pmatrix} 1&1&0&1&1&0&0\\ 1&0&1&1&0&1&0\\ 0&1&1&1&0&0&1 \end{pmatrix}. $$
So $p_1 = m_1 + m_2 + m_4$, $p_2 = m_1 + m_3 + m_4$, $p_3 = m_2 + m_3 + m_4$ (mod 2).

Decoding uses the **syndrome**. If $c$ is sent and the channel adds an error pattern $e$, the receiver
gets $r = c \oplus e$ and computes
$$ s = Hr^{\mathsf T} = Hc^{\mathsf T} + He^{\mathsf T} = He^{\mathsf T}. $$
The syndrome depends **only on the error**, not on the message. If exactly one bit, at position $j$, was
flipped, then $s$ is column $j$ of $H$; since all columns differ, $s$ says which bit to flip back. A zero
syndrome means "no error detected". This takes a 3-bit computation and a table lookup, instead of
comparing with all 16 codewords.

```python run
import numpy as np

G = np.array([[1,0,0,0,1,1,0],
              [0,1,0,0,1,0,1],
              [0,0,1,0,0,1,1],
              [0,0,0,1,1,1,1]])
H = np.array([[1,1,0,1,1,0,0],
              [1,0,1,1,0,1,0],
              [0,1,1,1,0,0,1]])
print("G H^T mod 2 =", (G @ H.T % 2).ravel(), "(all zero, so every codeword passes the checks)")

def encode(m):
    return np.array(m) @ G % 2

def decode(r):
    r = np.array(r).copy()
    s = H @ r % 2
    if s.any():                                         # find the column of H equal to s
        j = int(np.flatnonzero((H.T == s).all(axis=1))[0])
        r[j] ^= 1
    return r, r[:4]                                     # corrected codeword, message bits

c = encode([1, 0, 1, 1])
print("message 1011 -> codeword", "".join(map(str, c)))
for pos in range(7):
    r = c.copy(); r[pos] ^= 1
    fixed, msg = decode(r)
    print(f"flip bit {pos+1}: received {''.join(map(str, r))}, syndrome {H @ r % 2}, "
          f"decoded message {''.join(map(str, msg))}")
```

:::example Decoding by hand
**Problem.** The message 1011 is encoded with the Hamming (7,4) code above. The receiver gets
`1001010`. Decode it.

**Plan.** Compute the syndrome, match it with a column of $H$, flip that bit, read the first four bits.

**Solution.**

1. Encoding 1011: $p_1 = 1+0+1 = 0$, $p_2 = 1+1+1 = 1$, $p_3 = 0+1+1 = 0$, so the codeword was `1011010`.
   (The receiver does not know this; we use it only to check.)
2. Syndrome of $r = 1001010$: row 1 of $H$ checks positions 1, 2, 4, 5: $1+0+1+0 = 0$. Row 2 checks
   positions 1, 3, 4, 6: $1+0+1+1 = 1$. Row 3 checks positions 2, 3, 4, 7: $0+0+1+0 = 1$. So $s = (0,1,1)$.
3. $(0,1,1)^{\mathsf T}$ is column 3 of $H$. Flip bit 3: `1011010`.
4. The message is the first four bits: **1011**.

**Check.** The corrected word matches the codeword sent. Now suppose bits 3 *and* 6 had been flipped:
`1001000` has syndrome $(0,0,1)$, column 7, so the decoder "corrects" bit 7 and outputs `1001001`, a
different codeword, three errors from the truth. A distance-3 code corrects one error; with two, it
fails silently. That is what the extended code below is for.
:::

### The whole family, and the extended code

For any $r \ge 2$, using all $2^r - 1$ non-zero $r$-bit columns gives the **Hamming code**
$[2^r - 1,\, 2^r - 1 - r,\, 3]$. Its rate $1 - r/(2^r - 1)$ tends to 1. A neat variant orders the columns
so that column $j$ is the binary representation of $j$: then the syndrome of a single error **is** the
position of the error, written in binary.

Adding one overall parity bit gives the **extended Hamming code** $[2^r, 2^r - 1 - r, 4]$. With $d = 4$ it
corrects one error **and** detects two: **SECDED**. If the syndrome is non-zero and the overall parity is
wrong, there was one error (fix it); if the syndrome is non-zero but the overall parity is right, there
were two (report it). ECC memory uses a shortened version with 72 bits per 64 data bits.

## How good can a code be? Bounds

Fix the length $n$ and the number of errors $t$ to be corrected. How many codewords can there be?

:::theorem Hamming (sphere-packing) bound
A code of length $n$ that corrects $t$ errors has at most
$$ M \le \frac{2^n}{\sum_{i=0}^{t} \binom{n}{i}} $$
codewords. For a linear $[n, k]$ code: $\sum_{i=0}^t \binom ni \le 2^{n-k}$.
:::

:::proof
The ball of radius $t$ around a codeword contains $V = \sum_{i=0}^t \binom ni$ words (choose which $i$
positions to flip). In the proof of the correction theorem we saw these balls are disjoint. $M$ disjoint
sets of size $V$ inside a space of $2^n$ words need $MV \le 2^n$. $\blacksquare$
:::

A code that meets the bound with equality is **perfect**: the balls tile the whole space, so every word
is within distance $t$ of exactly one codeword. Hamming codes are perfect: $1 + n = 2^r = 2^{n-k}$. So
is the **binary Golay code** $[23, 12, 7]$, since $1 + 23 + 253 + 1771 = 2048 = 2^{11}$; it was used on the
Voyager missions. Apart from repetition codes of odd length and trivial cases, these are the only perfect
binary codes (a theorem of Tietäväinen and van Lint, 1973).

:::theorem Singleton bound
Every $[n, k, d]$ linear code has $d \le n - k + 1$.
:::

:::proof
Delete the last $d - 1$ coordinates of every codeword. Two different codewords differ in at least $d$
positions, so they still differ in at least one of the remaining $n - d + 1$ positions. Hence the $2^k$
shortened words are all different, and $2^k \le 2^{n - d + 1}$. $\blacksquare$
:::

Codes meeting the Singleton bound are called **maximum distance separable** (MDS). Over bits they are
rare, but over larger alphabets (symbols that are bytes, from the field GF(256)) the **Reed–Solomon codes**
are MDS: $n - k$ parity bytes correct up to $(n-k)/2$ wrong bytes anywhere. Because a whole byte counts as
one symbol, a burst of 8 consecutive bit errors costs only one or two symbol errors. That is why CDs,
DVDs, QR codes and deep-space links use Reed–Solomon codes, often with **interleaving** to spread long
bursts across many codewords.

The bounds have a counterpart in the other direction. The **Gilbert–Varshamov bound** says that codes
with $M \ge 2^n / \sum_{i=0}^{d-1}\binom ni$ and minimum distance $d$ exist: pick codewords greedily, each
time removing the ball of radius $d - 1$ around the new codeword, until no words remain. In the limit of
long codes, this gives rate $R \ge 1 - h(\delta)$ for relative distance $\delta = d/n < \tfrac12$, while the
Hamming bound gives $R \le 1 - h(\delta/2)$. Nobody knows the exact best trade-off between them, one of the
oldest open problems in coding theory.

:::example How many errors can a [15, 7] code correct?
**Problem.** A designer wants a binary linear code with 7 message bits and 8 parity bits. What is the
largest number of errors it could possibly correct?

**Plan.** Use the Hamming bound $\sum_{i=0}^t \binom{15}{i} \le 2^8 = 256$ and find the largest $t$.

**Solution.**

1. $t = 1$: $1 + 15 = 16 \le 256$. Allowed.
2. $t = 2$: $16 + \binom{15}{2} = 16 + 105 = 121 \le 256$. Allowed.
3. $t = 3$: $121 + \binom{15}{3} = 121 + 455 = 576 > 256$. Impossible.
4. So at most $t = 2$, which needs $d \ge 5$. The Singleton bound allows $d \le 9$, so it is the weaker
   bound here.

**Check.** A $[15, 7, 5]$ code really exists: the double-error-correcting **BCH code** (Bose,
Ray-Chaudhuri, Hocquenghem), which generalises Hamming codes using arithmetic in GF(16). Its balls of
radius 2 cover only $121 \times 128 = 15{,}488$ of the $32{,}768$ words: it is good but not perfect.
:::

## Codes against capacity

How do these codes compare with Shannon's limit? On a BSC with crossover probability $\varepsilon$, the
Hamming (7,4) code fails when two or more of the 7 bits flip, so its **block error probability** is
$1 - (1-\varepsilon)^7 - 7\varepsilon(1-\varepsilon)^6$. Let us simulate it alongside repetition coding and
no coding at all, measuring the **bit error rate** of the decoded message bits.

```python run
import numpy as np
rng = np.random.default_rng(6)

G = np.array([[1,0,0,0,1,1,0],[0,1,0,0,1,0,1],[0,0,1,0,0,1,1],[0,0,0,1,1,1,1]])
H = np.array([[1,1,0,1,1,0,0],[1,0,1,1,0,1,0],[0,1,1,1,0,0,1]])
# syndrome (as a number 0..7) -> position to flip (-1 for none)
fix = -np.ones(8, dtype=int)
for j in range(7):
    fix[H[0, j] * 4 + H[1, j] * 2 + H[2, j]] = j

def simulate(eps, blocks=100_000):
    m = rng.integers(0, 2, (blocks, 4))
    # Hamming (7,4)
    c = m @ G % 2
    r = c ^ (rng.random(c.shape) < eps)
    s = (r @ H.T % 2) @ np.array([4, 2, 1])
    pos = fix[s]
    rows = np.flatnonzero(pos >= 0)
    r[rows, pos[rows]] ^= 1
    ham = (r[:, :4] != m).mean()
    # repetition-3 on the same message bits
    rep = (((m[..., None] ^ (rng.random(m.shape + (3,)) < eps)).sum(-1) >= 2) != m).mean()
    unc = ((m ^ (rng.random(m.shape) < eps)) != m).mean()
    return unc, rep, ham

for eps in [0.01, 0.05, 0.1]:
    unc, rep, ham = simulate(eps)
    cap = 1 + eps*np.log2(eps) + (1-eps)*np.log2(1-eps)
    print(f"eps = {eps:4}: uncoded {unc:.5f} (rate 1) | repetition-3 {rep:.5f} (rate 0.33) | "
          f"Hamming(7,4) {ham:.5f} (rate 0.57) | capacity {cap:.3f}")
```

At $\varepsilon = 0.01$ the Hamming code cuts the bit error rate about elevenfold while keeping 57% of the
rate; repetition does better on errors but keeps only a third. At $\varepsilon = 0.1$ the Hamming code's
rate of 0.57 is *above* the capacity of 0.531, and it helps only a little (0.10 down to about 0.067): no code at that rate can be reliable,
just as the converse in lesson 5 says. Short algebraic codes like these sit far from the Shannon limit.
Getting close needs long codes with clever, **soft** decoders that use the probability of each bit rather
than a hard 0/1 decision:

| Code family | Idea | Where you meet it |
|---|---|---|
| Convolutional codes + Viterbi | a sliding-window encoder, decoded by dynamic programming (the same dynamic programming as the Viterbi algorithm for hidden Markov models) | GSM, early Wi-Fi, deep space |
| Reed–Solomon | polynomials over GF(256), MDS | CD, DVD, QR, RAID 6, storage |
| Turbo codes (1993) | two convolutional codes plus an interleaver, iterative decoding | 3G and 4G mobile |
| LDPC codes (Gallager 1962, rediscovered 1990s) | a sparse $H$, decoded by belief propagation on its graph | Wi-Fi, 5G data, DVB-S2, SSDs |
| Polar codes (Arıkan 2009) | channel polarisation; provably achieve capacity | 5G control channels |

LDPC codes are linear codes exactly as in this lesson, with $H$ very large and very sparse; their
decoders pass messages between bits and parity checks and come within a fraction of a decibel of the
Shannon limit. Polar codes were the first family *proved* to achieve capacity with efficient encoding
and decoding.

:::warning Common mistakes
- **Doing arithmetic over the integers.** Codes live in GF(2): always reduce mod 2 (`% 2`), and remember
  that $1 + 1 = 0$, so subtraction is the same as addition.
- **Assuming a distance-$d$ code corrects $d - 1$ errors.** It *detects* $d-1$ but corrects only
  $\lfloor (d-1)/2 \rfloor$. A Hamming code corrects 1 error, not 2.
- **Trusting a "corrected" word blindly.** Beyond $t$ errors a decoder silently outputs the wrong
  codeword, as the two-error example showed. Use detection (SECDED, CRCs) when silent failures are costly.
- **Confusing correcting all patterns of $t$ errors with capacity.** On a BSC($\varepsilon$) a long block
  sees about $\varepsilon n$ errors, and Shannon-style codes correct *most* such patterns, not *all*; that is
  why capacity $1 - h(\varepsilon)$ beats what the Hamming bound allows for guaranteed correction of $\varepsilon n$ errors.
- **Reading the message from the wrong positions.** Only a systematic code has the message in the first
  $k$ bits; for a non-systematic $G$ you must solve $mG = c$.
- **Forgetting that $G$ and $H$ must match.** Always check $GH^{\mathsf T} = 0 \pmod 2$ after building them.
:::

:::quiz Quick check
- q: 'A code has minimum distance 5. How many errors can it correct and how many can it detect?'
  options: ['Correct 2, detect 4', 'Correct 4, detect 5', 'Correct 2, detect 2', 'Correct 5, detect 5']
  answer: A
  solution: |
    1. Correction: $t = \lfloor (5-1)/2 \rfloor = 2$.
    2. Detection: up to $d - 1 = 4$ errors.
    3. So answer **A**. B confuses detection with correction; C and D misuse the formulas.
- q: 'Which statements about the Hamming (7,4) code are true? Select all that apply.'
  type: multi
  options: ['It is perfect', 'Its minimum distance is 3', 'It corrects every pattern of two errors', 'Its syndrome depends only on the error pattern']
  answer: [A, B, D]
  solution: |
    1. A: $1 + 7 = 8 = 2^3$, so the radius-1 balls tile $\{0,1\}^7$.
    2. B: no two columns of $H$ sum to zero but some three do, so $d = 3$.
    3. C is false: two errors produce the syndrome of some single error, and the decoder fixes the wrong bit.
    4. D: $Hr^{\mathsf T} = Hc^{\mathsf T} + He^{\mathsf T} = He^{\mathsf T}$.
- q: 'What is the largest possible minimum distance of a binary linear [10, 6] code according to the Singleton bound?'
  options: ['5', '4', '6', '7']
  answer: A
  solution: |
    1. Singleton: $d \le n - k + 1 = 10 - 6 + 1 = 5$: answer **A**.
    2. B is $n - k$, forgetting the $+1$. C and D exceed the bound. (The Hamming bound is stricter here: $d = 5$ would need $1 + 10 + 45 = 56 \le 2^4 = 16$, which fails, so in fact $d \le 4$.)
- q: 'The extended Hamming (8,4) code receives a word with a non-zero syndrome but correct overall parity. What does the decoder conclude?'
  options: ['Two errors occurred; report a detected, uncorrectable error', 'One error occurred; fix it', 'No error occurred', 'The overall parity bit itself is wrong']
  answer: A
  solution: |
    1. One error flips the overall parity; two errors leave it unchanged.
    2. A non-zero syndrome means something is wrong, and unchanged parity means an even number of errors: two (assuming at most two). Answer **A**.
    3. B is the case "syndrome non-zero, parity wrong". D is "syndrome zero, parity wrong".
:::

## Exercises

:::exercise [easy] Minimum distance by brute force
Write `hamming_distance(u, v)` for two equal-length bit strings and `min_distance(code)` for a list of
codewords (strings), returning the smallest distance between two different codewords.

```python starter
def hamming_distance(u, v):
    pass

def min_distance(code):
    pass
```

```python tests
assert hamming_distance("1011010", "1001010") == 1
assert hamming_distance("0000", "1111") == 4
assert min_distance(["000", "111"]) == 3, "repetition code"
assert min_distance(["000", "011", "101", "110"]) == 2, "even-parity code"
assert min_distance(["00000", "01101", "10110", "11011"]) == 3
```

:::solution
```python
from itertools import combinations

def hamming_distance(u, v):
    return sum(a != b for a, b in zip(u, v))

def min_distance(code):
    return min(hamming_distance(u, v) for u, v in combinations(code, 2))
```
`combinations(code, 2)` visits every unordered pair once: $\binom M2$ comparisons. That is fine for small
codes, but a linear code with $k = 50$ has $2^{50}$ codewords, which is why the theorem "distance =
minimum weight" (and smarter algorithms built on it) matters.
:::
:::

:::exercise [easy] All codewords of a linear code
Write `codewords(G)` that returns a list of all $2^k$ codewords (as tuples of 0/1) of the binary linear code
with generator matrix `G` ($k \times n$), and `min_weight(G)` returning the smallest weight of a non-zero
codeword.

```python starter
import itertools
import numpy as np

def codewords(G):
    pass

def min_weight(G):
    pass
```

```python tests
import numpy as np
G74 = np.array([[1,0,0,0,1,1,0],[0,1,0,0,1,0,1],[0,0,1,0,0,1,1],[0,0,0,1,1,1,1]])
cw = codewords(G74)
assert len(cw) == 16 and len(set(cw)) == 16
assert (0,) * 7 in cw and (1,) * 7 in cw
assert min_weight(G74) == 3
assert min_weight(np.array([[1, 1, 1, 1, 1]])) == 5, "repetition code of length 5"
assert min_weight(np.array([[1,0,0,1],[0,1,0,1],[0,0,1,1]])) == 2, "even parity"
```

:::solution
```python
import itertools
import numpy as np

def codewords(G):
    G = np.asarray(G)
    k = G.shape[0]
    return [tuple(int(b) for b in np.array(m) @ G % 2)
            for m in itertools.product([0, 1], repeat=k)]

def min_weight(G):
    return min(sum(c) for c in codewords(G) if any(c))
```
Every codeword is $mG$ for exactly one message $m$ (the rows of $G$ are independent), so looping over all
$2^k$ messages lists the code. By the theorem on linear codes, the minimum non-zero weight is the minimum
distance: 3 for the Hamming code, $n$ for repetition, 2 for parity.
:::
:::

:::exercise [medium] A syndrome decoder
Write `decode74(r)` for the systematic Hamming (7,4) code of the lesson. It takes a list of 7 bits and
returns the 4 decoded message bits as a list, correcting any single error.

```python starter
import numpy as np

H = np.array([[1,1,0,1,1,0,0],
              [1,0,1,1,0,1,0],
              [0,1,1,1,0,0,1]])

def decode74(r):
    pass
```

```python tests
import numpy as np, itertools
G = np.array([[1,0,0,0,1,1,0],[0,1,0,0,1,0,1],[0,0,1,0,0,1,1],[0,0,0,1,1,1,1]])
assert decode74([1,0,0,1,0,1,0]) == [1,0,1,1], "the worked example"
for m in itertools.product([0, 1], repeat=4):
    c = list(np.array(m) @ G % 2)
    assert decode74(c) == list(m), "no error"
    for j in range(7):
        r = c.copy(); r[j] ^= 1
        assert decode74(r) == list(m), f"single error at position {j+1} not corrected for {m}"
```

:::hint
Compute `s = H @ r % 2`. If it is non-zero, find the column `j` with `(H[:, j] == s).all()` and flip
`r[j]`. The message is the first four bits because the code is systematic.
:::

:::solution
```python
import numpy as np

H = np.array([[1,1,0,1,1,0,0],
              [1,0,1,1,0,1,0],
              [0,1,1,1,0,0,1]])

def decode74(r):
    r = np.array(r) % 2
    s = H @ r % 2
    if s.any():
        for j in range(7):
            if (H[:, j] == s).all():
                r[j] ^= 1
                break
    return [int(b) for b in r[:4]]
```
The tests try all 16 messages with no error and with each of the 7 single errors: 128 cases. Every single
error produces a different non-zero syndrome (the columns of $H$ are distinct and non-zero), so each is
located and fixed. Errors in parity positions are fixed too, although they would not have damaged the
message anyway.
:::
:::

:::exercise [medium] Sphere-packing in numbers
Write `max_t(n, k)`: the largest $t$ allowed by the Hamming bound $\sum_{i=0}^t \binom ni \le 2^{n-k}$ for a
binary $[n, k]$ code, and `is_perfect(n, k, t)`: whether equality holds. Use them to confirm that the Golay
$[23, 12]$ code could be perfect with $t = 3$.

```python starter
from math import comb

def max_t(n, k):
    pass

def is_perfect(n, k, t):
    pass
```

```python tests
assert max_t(15, 7) == 2
assert max_t(7, 4) == 1 and is_perfect(7, 4, 1)
assert max_t(23, 12) == 3 and is_perfect(23, 12, 3), "Golay"
assert is_perfect(5, 1, 2), "odd repetition codes are perfect"
assert not is_perfect(15, 7, 2)
assert all(is_perfect(2**r - 1, 2**r - 1 - r, 1) for r in range(2, 10)), "all Hamming codes"
assert max_t(10, 10) == 0
```

:::solution
```python
from math import comb

def max_t(n, k):
    t, volume = 0, 1
    while t < n and volume + comb(n, t + 1) <= 2 ** (n - k):
        t += 1
        volume += comb(n, t)
    return t

def is_perfect(n, k, t):
    return sum(comb(n, i) for i in range(t + 1)) == 2 ** (n - k)
```
The ball volume grows with $t$ until it no longer fits in $2^{n-k}$, the number of distinct syndromes. That
viewpoint explains the bound for linear codes directly: syndrome decoding needs a different syndrome for
every correctable error pattern, and there are only $2^{n-k}$ syndromes. A perfect code uses every syndrome
exactly once.
:::
:::

:::exercise [hard] Hamming codes of any size
For $r \ge 2$, let $H_r$ be the $r \times (2^r - 1)$ matrix whose column $j$ (for $j = 1, \dots, 2^r - 1$) is
the binary representation of $j$, most significant bit first. Write `syndrome_position(word, r)` that
returns the 1-based position indicated by the syndrome of `word` (0 if the syndrome is zero), and
`correct(word, r)` that returns the word with that position flipped. Then show (in words) why a single
error at position $j$ has syndrome $j$.

```python starter
import numpy as np

def syndrome_position(word, r):
    pass

def correct(word, r):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(9)
for r in [2, 3, 4, 5]:
    n = 2 ** r - 1
    Hr = np.array([[(j >> (r - 1 - i)) & 1 for j in range(1, n + 1)] for i in range(r)])
    # build a random codeword: any word with zero syndrome
    for _ in range(30):
        w = rng.integers(0, 2, n)
        w = correct(w, r)                       # nearest codeword
        assert not (Hr @ w % 2).any(), "correct() must return a codeword"
        assert syndrome_position(w, r) == 0
        j = int(rng.integers(n))
        e = w.copy(); e[j] ^= 1
        assert syndrome_position(e, r) == j + 1, "the syndrome names the position"
        assert (correct(e, r) == w).all()
```

:::hint
Instead of building $H_r$, notice that the syndrome is the XOR of the column numbers $j$ at which the word
has a 1. In Python, `functools.reduce(operator.xor, positions, 0)` computes it.
:::

:::solution
```python
import numpy as np
from functools import reduce
from operator import xor

def syndrome_position(word, r):
    return reduce(xor, (j + 1 for j, b in enumerate(word) if b), 0)

def correct(word, r):
    w = np.array(word) % 2
    p = syndrome_position(w, r)
    if p:
        w[p - 1] ^= 1
    return w
```
$H_r w^{\mathsf T}$ adds (mod 2) the columns at the positions where $w$ has a 1, and column $j$ is the
binary form of $j$, so the syndrome is the bitwise XOR of those positions. For a codeword the XOR is 0. If
one bit at position $j$ flips, the set of positions gains or loses $j$, so the XOR changes by exactly $j$:
the syndrome is $0 \oplus j = j$. Because every non-zero $r$-bit number appears as a column, *every* word is
within distance 1 of a codeword, so `correct` always returns a codeword: the code is perfect. This
ordering is the one Hamming himself used.
:::
:::

:::exercise [hard] SECDED: correct one, detect two
Extend the systematic Hamming (7,4) code with an eighth bit equal to the XOR of the first seven (so every
codeword has even weight). Write `encode84(m)` and `decode84(r)`, where `decode84` returns a pair
`(status, message)`: `("ok", m)` if no error, `("corrected", m)` if one error was fixed, and
`("double", None)` if two errors were detected.

```python starter
import numpy as np

G = np.array([[1,0,0,0,1,1,0],[0,1,0,0,1,0,1],[0,0,1,0,0,1,1],[0,0,0,1,1,1,1]])
H = np.array([[1,1,0,1,1,0,0],[1,0,1,1,0,1,0],[0,1,1,1,0,0,1]])

def encode84(m):
    pass

def decode84(r):
    pass
```

```python tests
import itertools
for m in itertools.product([0, 1], repeat=4):
    c = encode84(list(m))
    assert len(c) == 8 and sum(c) % 2 == 0
    assert decode84(c) == ("ok", list(m))
    for j in range(8):
        r = list(c); r[j] ^= 1
        assert decode84(r) == ("corrected", list(m)), f"single error at {j+1}"
    for i, j in itertools.combinations(range(8), 2):
        r = list(c); r[i] ^= 1; r[j] ^= 1
        assert decode84(r) == ("double", None), f"double error at {i+1},{j+1} must be detected"
```

:::hint
Compute the 3-bit syndrome from the first seven bits and the overall parity of all eight bits. There are
four cases: (syndrome zero, parity even), (non-zero, odd), (zero, odd) and (non-zero, even). Decide what
each means.
:::

:::solution
```python
import numpy as np

G = np.array([[1,0,0,0,1,1,0],[0,1,0,0,1,0,1],[0,0,1,0,0,1,1],[0,0,0,1,1,1,1]])
H = np.array([[1,1,0,1,1,0,0],[1,0,1,1,0,1,0],[0,1,1,1,0,0,1]])

def encode84(m):
    c = list(np.array(m) @ G % 2)
    return [int(b) for b in c] + [int(sum(c) % 2)]

def decode84(r):
    r = [int(b) % 2 for b in r]
    s = H @ np.array(r[:7]) % 2
    parity_odd = sum(r) % 2 == 1
    if not s.any() and not parity_odd:
        return "ok", r[:4]
    if not parity_odd:                      # syndrome non-zero, parity even: two errors
        return "double", None
    if s.any():                             # one error inside the first seven bits
        j = next(j for j in range(7) if (H[:, j] == s).all())
        r[j] ^= 1
    # (if the syndrome is zero, the single error was the overall parity bit itself)
    return "corrected", r[:4]
```
An even number of flips keeps the total parity even; an odd number makes it odd. One error: parity odd,
and the syndrome locates the error (or is zero when the eighth bit itself flipped). Two errors: parity
even but the syndrome is non-zero, because no two columns of $H$ sum to zero. The tests check all 16
messages with every single and every double error: $16 \times (1 + 8 + 28) = 592$ cases. Adding one bit raised
$d$ from 3 to 4 and turned silent failures into reported ones.
:::
:::

:::summary
- **Hamming distance** counts differing positions; a code with minimum distance $d$ detects $d - 1$ errors and corrects $\lfloor (d-1)/2 \rfloor$ (triangle inequality).
- A **linear code** is a subspace of $\mathrm{GF}(2)^n$: encode with $c = mG$, check with $Hc^{\mathsf T} = 0$, and $d$ is the minimum non-zero weight, or the fewest columns of $H$ summing to zero.
- **Syndrome decoding**: $s = Hr^{\mathsf T} = He^{\mathsf T}$ depends only on the error. In a Hamming code each single error has its own syndrome (equal to its position with the binary-ordered $H$).
- Hamming codes $[2^r-1, 2^r-1-r, 3]$ and the Golay $[23, 12, 7]$ code are **perfect**: they meet the **sphere-packing bound** $\sum_{i\le t}\binom ni \le 2^{n-k}$ with equality.
- The **Singleton bound** $d \le n - k + 1$ is met by Reed–Solomon codes over bytes, which handle burst errors in CDs, QR codes and storage.
- **SECDED** (extended Hamming, $d = 4$) corrects one error and reports two.
- Short algebraic codes are far from capacity; LDPC, turbo and polar codes with soft iterative decoding get close to it.
:::
