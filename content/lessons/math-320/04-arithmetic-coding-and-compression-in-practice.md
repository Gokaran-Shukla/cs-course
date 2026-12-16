---
title: "Arithmetic coding and compression in practice"
minutes: 110
objectives:
  - "Encode and decode a message as a subinterval of $[0, 1)$, and prove that the code length is within 2 bits of $-\\log_2 P(\\text{message})$"
  - "Implement a finite-precision integer arithmetic coder with renormalisation and underflow handling"
  - "Build adaptive and context models whose probabilities are learnt on the fly by encoder and decoder alike"
  - "Explain why compression = modelling + coding, and why no compressor can shrink every file"
  - "Relate real compressors (DEFLATE, bzip2, LZMA, PPM, ANS) to the theory"
---

A smoke detector logs one reading a second: 0 for "all clear", 1 for "smoke". Smoke is rare,
say one reading in a hundred. The entropy is $h(0.01) \approx 0.08$ bits per reading, but Huffman
coding single readings costs 1 bit each, twelve times too much. Coding blocks helps, but blocks of
20 readings need a table of a million codewords. Worse, nobody tells you the probability 0.01 in
advance, and in a fire it changes in seconds. What you want is a coder that can use *any*
probability, even 0.999, for *each* symbol separately, that pays essentially $-\log_2 p$ bits for
every symbol with no rounding to whole bits, and that lets the probabilities change from one symbol
to the next. That coder exists: **arithmetic coding**. It turns compression into a clean division of
labour. A **model** predicts the next symbol; the coder charges $-\log_2$ of the predicted probability.
Everything that makes one compressor better than another lives in the model.

## A message is an interval

Fix a model that gives each symbol $s$ a probability $p(s)$, and order the symbols so each has a
**cumulative probability** $F(s) = \sum_{t < s} p(t)$. Split $[0, 1)$ into consecutive pieces of width
$p(s)$: symbol $s$ owns $[F(s), F(s) + p(s))$. To encode a message, start with the interval
$[0, 1)$ and, for each symbol, **zoom** into that symbol's share of the current interval:

$$ \text{low} \leftarrow \text{low} + w \cdot F(s), \qquad w \leftarrow w \cdot p(s). $$

After the whole message $x_1 \dots x_n$, the interval has width
$w = p(x_1)p(x_2)\cdots p(x_n) = P(x_1 \dots x_n)$, the probability of the message. Different messages
of the same length get **disjoint** intervals, and together they tile $[0, 1)$. The probabilities may
even change from one symbol to the next (use $p(x_i \mid x_1 \dots x_{i-1})$): the width is still the
probability of the whole message, by the chain rule of probability.

```text
symbols: a = 0.7, b = 0.2, c = 0.1           message "aab"

[0 ............................................ 1)
[0 ....... a ....... 0.7)[.. b ..0.9)[c 1)          after "a":  [0, 0.7)
[0 ... a ... 0.49)[ b 0.63)[c 0.7)                  after "aa": [0, 0.49)
     [0.343 ... b ... 0.441)                        after "aab": width 0.098
```

To send the interval, send a short binary fraction that identifies it. Here is the key fact.

:::theorem Shannon–Fano–Elias code length
Let $[\text{low}, \text{low} + P)$ be the interval of a message with probability $P$, and let
$\ell = \lceil \log_2 \frac1P \rceil + 1$. The $\ell$-bit binary fraction
$c = \lceil \text{low} \cdot 2^\ell \rceil / 2^\ell$ satisfies
$$ [c,\; c + 2^{-\ell}) \subseteq [\text{low},\; \text{low} + P). $$
So every bit string that starts with the $\ell$ bits of $c$ lies inside the message's interval: the
codewords of different messages form a prefix code, of length less than $\log_2 \frac1P + 2$.
:::

:::proof
By construction $c \ge \text{low}$ and $c < \text{low} + 2^{-\ell}$ (rounding up moves by less than one
step $2^{-\ell}$). Hence $c + 2^{-\ell} < \text{low} + 2 \cdot 2^{-\ell} = \text{low} + 2^{1-\ell}$. Since
$\ell - 1 \ge \log_2 \frac1P$, we have $2^{1-\ell} \le P$, so $c + 2^{-\ell} < \text{low} + P$. If two
messages' codewords were prefixes of one another, their dyadic intervals would overlap, but they lie
inside the messages' disjoint intervals. $\blacksquare$
:::

Compare with Huffman: there, each **symbol** costs up to 1 extra bit. Here the whole **message** costs at
most 2 extra bits. For a long message, the cost per symbol is $-\frac1n\log_2 P(x^n) + \frac2n$, which for
an i.i.d. source tends to $H$ (lesson 3's AEP), with no tables at all.

```python run
from fractions import Fraction as F
import math

probs = {"a": F(7, 10), "b": F(2, 10), "c": F(1, 10)}
cum, acc = {}, F(0)
for s in probs:                              # cumulative probabilities F(s)
    cum[s], acc = acc, acc + probs[s]

def encode_exact(msg):
    low, w = F(0), F(1)
    for s in msg:
        low, w = low + w * cum[s], w * probs[s]
    l = math.ceil(math.log2(1 / w)) + 1
    c = math.ceil(low * 2 ** l)
    return format(c, f"0{l}b"), low, w

def decode_exact(bits, n):
    v = F(int(bits, 2), 2 ** len(bits))      # the code value as a fraction
    out = []
    for _ in range(n):
        for s in probs:                      # which symbol's piece holds v?
            if cum[s] <= v < cum[s] + probs[s]:
                out.append(s)
                v = (v - cum[s]) / probs[s]  # zoom in: rescale that piece to [0, 1)
                break
    return "".join(out)

for msg in ["aab", "aaaaaaaaaa", "cab", "abacabaaaa"]:
    bits, low, w = encode_exact(msg)
    print(f"{msg:11s} P = {float(w):.6f}  -log2 P = {-math.log2(w):6.3f}  code = {bits} "
          f"({len(bits)} bits)  decoded: {decode_exact(bits, len(msg))}")
```

:::example Encoding "aab" by hand
**Problem.** With $p(a) = 0.7$, $p(b) = 0.2$, $p(c) = 0.1$, encode the three-symbol message "aab" and
decode it again.

**Plan.** Zoom three times, compute $\ell$, round the lower end up to $\ell$ bits; then decode by asking,
three times, which piece contains the code value.

**Solution.**

1. "a": $[0, 0.7)$. "aa": $[0, 0.49)$. "aab": low $= 0 + 0.49 \times 0.7 = 0.343$, width
   $= 0.49 \times 0.2 = 0.098$, interval $[0.343, 0.441)$.
2. $\log_2(1/0.098) = 3.35$, so $\ell = 4 + 1 = 5$ bits.
3. $0.343 \times 32 = 10.98$, rounded up to 11: $c = 11/32 = 0.34375$, codeword `01011`.
4. Check containment: $[0.34375, 0.375) \subseteq [0.343, 0.441)$. Yes.
5. Decode: $v = 0.34375$ lies in a's piece $[0, 0.7)$; rescale to $v/0.7 = 0.491$, again in a's piece;
   rescale to $0.491/0.7 = 0.7015$, which lies in b's piece $[0.7, 0.9)$. Output "aab".

**Check.** The message's information content is 3.35 bits and the code uses 5; the 2-bit overhead is
paid once, however long the message. Here 4 bits would also have worked (`0110` = 0.375 lies inside),
but the theorem only guarantees $\ell$. Note that the decoder needs to know when to stop: either the
message length is sent first, or the alphabet gets a special **end-of-file** symbol.
:::

## Arithmetic coding with integers

Exact fractions grow without limit: after a million symbols the numerator has hundreds of thousands
of digits. Practical coders, following Witten, Neal and Cleary's 1987 paper *Arithmetic Coding for
Data Compression*, keep `low` and `high` as 32-bit integers that represent the interval
$[\text{low}, \text{high}+1)$ in units of $2^{-32}$, and **renormalise**: as soon as the leading bit of
the interval is decided, they output it and double the interval.

Write $\text{HALF} = 2^{31}$ and $\text{QUARTER} = 2^{30}$. After narrowing to a symbol, repeat:

* **E1** (`high < HALF`): the interval is in the lower half, so the next output bit is 0. Double.
* **E2** (`low >= HALF`): the interval is in the upper half; output 1, subtract HALF, double.
* **E3** (`QUARTER <= low` and `high < 3*QUARTER`): the interval straddles the middle but is small.
  The next bit is not known yet, but whichever it is, the bit after it will be the opposite (the
  interval sits just below or just above $\tfrac12$: `0111...` or `1000...`). Remember one **pending**
  opposite bit, subtract QUARTER, double.

E3 prevents **underflow**: without it an interval like $[0.4999, 0.5001)$ would shrink until it held no
integers. After renormalisation the interval is always wider than a quarter of the range, so a symbol
whose frequency is $f$ out of a total $T \le 2^{16}$ always gets at least one integer.

The decoder mirrors the encoder exactly: it keeps the same `low` and `high`, plus a 32-bit window
`value` of the incoming bits, and at each step asks which symbol's slice contains `value`.

```python run
PREC = 32
FULL, HALF, QUARTER = (1 << PREC) - 1, 1 << (PREC - 1), 1 << (PREC - 2)

class AdaptiveModel:
    """Counts of every symbol seen so far, starting at 1 (Laplace's rule)."""
    def __init__(self, n_symbols):
        self.freq = [1] * n_symbols
    def interval(self, s):                       # (cumulative low, cumulative high, total)
        lo = sum(self.freq[:s])
        return lo, lo + self.freq[s], sum(self.freq)
    def find(self, target):                      # the symbol whose slice holds target
        c = 0
        for s, f in enumerate(self.freq):
            if target < c + f:
                return s, c, c + f
            c += f
    def update(self, s):
        self.freq[s] += 1

def ac_encode(symbols, n_symbols):
    model, EOF = AdaptiveModel(n_symbols), n_symbols - 1
    low, high, pending, out = 0, FULL, 0, []
    def emit(bit):
        nonlocal pending
        out.append(bit)
        out.extend([1 - bit] * pending)          # release the pending opposite bits
        pending = 0
    for s in list(symbols) + [EOF]:
        c_lo, c_hi, T = model.interval(s)
        r = high - low + 1
        high = low + r * c_hi // T - 1
        low = low + r * c_lo // T
        while True:
            if high < HALF:
                emit(0)
            elif low >= HALF:
                emit(1); low -= HALF; high -= HALF
            elif low >= QUARTER and high < 3 * QUARTER:
                pending += 1; low -= QUARTER; high -= QUARTER
            else:
                break
            low, high = 2 * low, 2 * high + 1
        model.update(s)
    pending += 1                                  # two more bits pin down a point inside
    emit(0 if low < QUARTER else 1)
    return out

def ac_decode(bits, n_symbols):
    model, EOF = AdaptiveModel(n_symbols), n_symbols - 1
    it = iter(bits)
    nxt = lambda: next(it, 0)                     # pad with zeros after the end
    low, high, value = 0, FULL, 0
    for _ in range(PREC):
        value = 2 * value + nxt()
    out = []
    while True:
        T = sum(model.freq)
        r = high - low + 1
        s, c_lo, c_hi = model.find(((value - low + 1) * T - 1) // r)
        if s == EOF:
            return out
        out.append(s)
        high = low + r * c_hi // T - 1
        low = low + r * c_lo // T
        while True:
            if high < HALF:
                pass
            elif low >= HALF:
                low -= HALF; high -= HALF; value -= HALF
            elif low >= QUARTER and high < 3 * QUARTER:
                low -= QUARTER; high -= QUARTER; value -= QUARTER
            else:
                break
            low, high, value = 2 * low, 2 * high + 1, 2 * value + nxt()
        model.update(s)

text = b"abracadabra, abracadabra, abracadabra!"
bits = ac_encode(list(text), 257)                # 256 byte values + end-of-file
print("input  :", len(text) * 8, "bits")
print("output :", len(bits), "bits")
print("round trip ok:", bytes(ac_decode(bits, 257)) == text)
```

The model is **adaptive**: it starts knowing nothing (every byte has count 1) and updates its counts
after each symbol. Because the decoder makes the same updates in the same order, the two stay in
lock-step and no probability table is ever transmitted. Keep in mind the golden rule: the encoder may
use only information the decoder will also have *at that moment*, which is why `update` comes after
coding each symbol.

## Adaptive models and the cost of learning

How much does it cost not to know the probabilities in advance? Take a binary source and the
**Laplace estimator**: after seeing $k$ ones in $m$ symbols, predict a one with probability
$\frac{k+1}{m+2}$. The ideal code length is the sum of the surprisals, and for this estimator it has a
closed form.

:::theorem Code length of the Laplace estimator
For any binary sequence of length $n$ with $k$ ones, the sequential Laplace probabilities multiply to
$$ P_{\text{L}}(x^n) = \frac{k!\,(n-k)!}{(n+1)!} = \frac{1}{(n+1)\binom{n}{k}},
   \qquad\text{so}\qquad -\log_2 P_{\text{L}}(x^n) = \log_2 (n+1) + \log_2 \binom{n}{k}. $$
:::

:::proof
The denominators are $2, 3, \dots, n+1$ whatever the order, giving $(n+1)!$. The numerators for the
ones are $1, 2, \dots, k$ (the $j$-th one seen is predicted with numerator $j$), and for the zeros
$1, 2, \dots, n-k$; their product is $k!\,(n-k)!$. $\blacksquare$
:::

This has a lovely reading: first say how many ones there are ($\log_2(n+1)$ bits, a uniform choice
among $n+1$ counts), then say which of the $\binom nk$ arrangements occurred. Using Stirling's
formula, $\log_2\binom nk \approx n\,h(k/n) - \tfrac12\log_2 n + O(1)$, so the total is about
$n\,h(k/n) + \tfrac12 \log_2 n$: the adaptive coder pays the best static code in hindsight plus only
**about $\tfrac12\log_2 n$ bits for learning the one parameter**. This $\tfrac12 \log_2 n$ per parameter is
a deep pattern: it is the same penalty as the BIC in statistics and Rissanen's **minimum description
length** principle.

:::example The smoke detector, adaptively
**Problem.** A day's log has $n = 1000$ readings with $k = 100$ ones. Compare the cost of (a) a code
that somehow knew $p = 0.1$ in advance, (b) the adaptive Laplace coder, and (c) one bit per reading.

**Plan.** (a) is $n\,h(0.1)$; (b) is the formula above; (c) is $n$.

**Solution.**

```python run
from math import comb, log2
n, k = 1000, 100
h = lambda q: -q*log2(q) - (1-q)*log2(1-q)
known = n * h(k / n)
laplace = log2(n + 1) + log2(comb(n, k))
print(f"(a) known p          : {known:7.2f} bits")
print(f"(b) adaptive Laplace : {laplace:7.2f} bits  (overhead {laplace - known:.2f})")
print(f"(c) one bit each     : {n:7d} bits")
print(f"    0.5 * log2(n)    : {0.5*log2(n):7.2f}")
```

1. Known probability: $1000 \times h(0.1) \approx 469.0$ bits.
2. Adaptive: $\log_2 1001 + \log_2\binom{1000}{100} \approx 474.4$ bits, just 5.4 bits more.
3. Naive: 1000 bits.

**Check.** The overhead (5.4 bits) is close to $\tfrac12\log_2 1000 \approx 5.0$ bits, as the
Stirling estimate predicts. Learning the probability costs a few bits, not a constant fraction.
:::

### Context models

An order-0 model treats each symbol as independent. Real data is not: in English, "u" after "q" is
nearly certain. A **context model of order $k$** keeps separate counts for each context of the previous
$k$ symbols and predicts from the counts of the current context. Higher orders predict better once
they have seen enough data, but each context must learn from scratch, so they start badly. **PPM**
(prediction by partial matching, Cleary and Witten, 1984) blends orders by falling back ("escaping")
to shorter contexts when a long one has never seen a symbol. **Context mixing** compressors such as
PAQ and cmix combine hundreds of models with a small neural network, and recent work drives an
arithmetic coder with a large language model's next-token probabilities. They are the same picture:
a better predictor, the same coder.

```python run
from collections import defaultdict
from math import log2

def adaptive_cost(data, order, alphabet=256):
    """Ideal code length in bits of a Laplace-count context model of the given order."""
    counts = defaultdict(lambda: [1] * alphabet)
    totals = defaultdict(lambda: alphabet)
    bits = 0.0
    for i, s in enumerate(data):
        ctx = data[max(0, i - order):i]
        bits += -log2(counts[ctx][s] / totals[ctx])
        counts[ctx][s] += 1
        totals[ctx] += 1
    return bits

text = (b"the cat sat on the mat. the cat ate the rat. the rat sat on the hat. " * 200)
for order in range(4):
    b = adaptive_cost(text, order)
    print(f"order {order}: {b / len(text):.3f} bits per byte")
```

On these 14,000 bytes, order 1 cuts the cost from about 3.2 to 1.8 bits per byte and order 2 to
about 1.65, but order 3 is already slightly worse: it has many more contexts, and each must learn
its counts from scratch among 256 possible bytes. Change `* 200` to `* 12` and run again: with only
840 bytes, order 0 wins outright. The right order depends on how much data there is, and choosing
and mixing orders is the central craft of statistical compression.

## Compression in practice

Most compressors you use daily follow the same split into modelling and coding, with different
models:

| Format or tool | Model | Coder |
|---|---|---|
| DEFLATE (zip, gzip, PNG) | LZ77: replace repeats by (distance, length) pointers to earlier text | Huffman (canonical) |
| bzip2 | Burrows–Wheeler transform, then move-to-front | Huffman |
| LZMA (7-Zip, xz) | LZ77 with large windows and context-modelled bits | binary arithmetic (range) coding |
| PPM, PAQ, cmix | context models, mixing | arithmetic coding |
| Zstandard, JPEG XL | LZ77 / transforms | Huffman and **ANS** |

**Asymmetric numeral systems** (ANS), introduced by Jarek Duda around 2009, achieves arithmetic-coding
compression at Huffman-like speed by keeping the state in a single integer; it is now inside Zstandard,
Apple's LZFSE and JPEG XL.

Python's standard library includes DEFLATE as `zlib`. Compare it with the order-0 entropy of a text,
and see what happens to random bytes:

```python run
import zlib
import numpy as np
from collections import Counter

text = ("Compression works because real data is predictable. In English text the letter e is "
        "common and the letter z is rare, the word the appears again and again, and after the "
        "letters informatio the next letter is almost certainly n. A compressor is a predictor "
        "joined to a coder. The predictor assigns a probability to every possible next symbol, "
        "and the coder spends about minus log two of that probability in bits. Good predictions "
        "mean short files. All the remaining art of compression lies in the model.").encode()
N = len(text)
p = np.array(list(Counter(text).values())) / N
print(f"text: {N} bytes, order-0 entropy {-(p*np.log2(p)).sum():.2f} bits/byte, "
      f"zlib {8*len(zlib.compress(text, 9))/N:.2f} bits/byte")
print(f"the text repeated 10 times: zlib {8*len(zlib.compress(text*10, 9))/(10*N):.2f} bits/byte")

rng = np.random.default_rng(0)
noise = rng.integers(0, 256, N, dtype=np.uint8).tobytes()
print(f"random bytes: {N} in, {len(zlib.compress(noise, 9))} out")
```

On a short text, DEFLATE does no better than the order-0 entropy (here slightly worse), because
its pointers need repeats to point at and it must also send its Huffman tables. Repeat the text and LZ77 replaces every copy by a pointer, far below the order-0 entropy:
order-0 entropy is a bound only for compressors that ignore context. Random bytes grow slightly.
That last result is not a weakness of zlib but a theorem.

:::theorem No compressor shrinks everything
No lossless compressor maps every $n$-bit string to a shorter string. More precisely, fewer than a
fraction $2^{1-k}$ of all $n$-bit strings can be shortened by $k$ or more bits.
:::

:::proof
A lossless compressor is an injective map (two inputs with the same output could not both be
recovered). There are $2^n$ inputs of length $n$, but only $2^0 + 2^1 + \dots + 2^{n-k} = 2^{n-k+1} - 1$
bit strings of length at most $n - k$. By the pigeonhole principle, at most $2^{n-k+1} - 1$ inputs
can be shortened by $k$ bits or more, a fraction below $2^{n-k+1}/2^n = 2^{1-k}$. For $k = 1$ the
bound says fewer than all; in particular not every string can shrink. $\blacksquare$
:::

Fewer than one file in 500 can be shortened by 10 bits. Compressors succeed only because real files
are a tiny, highly structured corner of the space of all files, and a good model concentrates
probability there. "Compressing" a compressed or encrypted file again achieves nothing.

:::warning Common mistakes
- **Letting the encoder peek.** An adaptive model must update *after* coding each symbol, using only
  what the decoder will also know. Updating first makes encoding look better but decoding impossible.
- **Zero probabilities.** A model that gives an observed symbol probability 0 makes its interval
  empty: the coder breaks, just as $D(p \,\|\, q) = \infty$ predicted in lesson 2. Start counts at 1
  (or $\tfrac12$), never at 0.
- **Forgetting the end.** A code value identifies a point, not a length; without a length header or
  an end-of-file symbol, the decoder will keep producing symbols forever.
- **Mismatched arithmetic.** The decoder must compute `low`, `high` and the frequency totals with
  exactly the same integer operations as the encoder; one different rounding desynchronises
  everything after it. Do not mix floats into an integer coder.
- **Totals too large for the precision.** With 32-bit registers the frequency total must stay well
  below $2^{30}$, or rare symbols get empty slices. Real coders halve all counts when the total gets
  large (which also lets the model forget old statistics).
- **Treating order-0 entropy as a limit for every compressor.** It bounds only compressors that model
  symbols independently. Context, repeats and structure can take you far below it.
:::

:::quiz Quick check
- q: 'With $p(a) = 0.5$, $p(b) = 0.25$, $p(c) = 0.25$ in that order, which interval represents the message "ba"?'
  options: ['$[0.5, 0.625)$', '$[0.25, 0.375)$', '$[0.5, 0.75)$', '$[0.625, 0.75)$']
  answer: A
  solution: |
    1. Cumulative starts: a at 0, b at 0.5, c at 0.75.
    2. "b" gives $[0.5, 0.75)$, width 0.25.
    3. "a" takes the first half of that: $[0.5, 0.5 + 0.25 \times 0.5) = [0.5, 0.625)$: answer **A**.
    4. C stops after the first symbol; D takes b's share again; B starts from the wrong cumulative value.
- q: 'A message has probability $P = 2^{-100.3}$ under the model. About how many bits does arithmetic coding need?'
  options: ['About 100 to 103 bits', 'About 1 bit per symbol whatever $P$ is', 'Exactly 100.3 bits', 'About 200 bits']
  answer: A
  solution: |
    1. The guaranteed length is $\lceil \log_2(1/P) \rceil + 1 = 101 + 1 = 102$ bits (finite-precision coders add a little more).
    2. So about 100 to 103 bits: answer **A**.
    3. C is impossible because lengths are whole numbers. B describes symbol-by-symbol Huffman on a skewed source, not arithmetic coding.
- q: 'Which statements about adaptive arithmetic coding are true? Select all that apply.'
  type: multi
  options: ['No probability table needs to be sent', 'The decoder must update its model in exactly the same way and order as the encoder', 'Learning one probability costs about $\tfrac12 \log_2 n$ extra bits over $n$ symbols', 'It can compress every file']
  answer: [A, B, C]
  solution: |
    1. A and B: both sides learn the same counts from the same past symbols, so nothing needs sending, provided they stay in lock-step.
    2. C: the Laplace estimator costs $n h(k/n) + \tfrac12\log_2 n + O(1)$ bits.
    3. D is false by the pigeonhole argument: no lossless compressor shrinks every file.
- q: 'Why does an integer arithmetic coder need the E3 (middle) case?'
  options: ['To stop the interval shrinking around $\tfrac12$ until it contains no integers', 'To output two bits at once for speed', 'To handle the end-of-file symbol', 'To make the code prefix-free']
  answer: A
  solution: |
    1. If the interval straddles $\tfrac12$ but keeps shrinking, neither E1 nor E2 ever applies, and with fixed precision it would eventually contain no integers (underflow).
    2. E3 expands it around the middle and remembers a pending bit: answer **A**.
    3. The other options describe things E3 does not do.
:::

## Exercises

:::exercise [easy] The interval of a message
Write `message_interval(msg, probs)` where `probs` is a dict from symbol to `Fraction` (its key order
is the order of the symbols on $[0, 1)$). Return the pair `(low, width)` as Fractions.

```python starter
from fractions import Fraction as F

def message_interval(msg, probs):
    pass
```

```python tests
from fractions import Fraction as F
probs = {"a": F(7, 10), "b": F(2, 10), "c": F(1, 10)}
assert message_interval("aab", probs) == (F(343, 1000), F(98, 1000))
assert message_interval("", probs) == (F(0), F(1))
assert message_interval("c", probs) == (F(9, 10), F(1, 10))
p2 = {"x": F(1, 2), "y": F(1, 4), "z": F(1, 4)}
assert message_interval("yx", p2) == (F(1, 2), F(1, 8))
low, w = message_interval("abcabc", probs)
assert w == F(7, 10)**2 * F(2, 10)**2 * F(1, 10)**2, "the width is the message's probability"
```

:::solution
```python
from fractions import Fraction as F

def message_interval(msg, probs):
    cum, acc = {}, F(0)
    for s in probs:
        cum[s], acc = acc, acc + probs[s]
    low, w = F(0), F(1)
    for s in msg:
        low, w = low + w * cum[s], w * probs[s]
    return low, w
```
Each symbol moves `low` to the start of its slice of the current interval and shrinks the width by its
probability, so the final width is the product of the probabilities. The empty message is the whole
interval $[0, 1)$: probability 1, zero information.
:::
:::

:::exercise [easy] The Laplace code length
Write `laplace_bits(seq)` that returns the ideal code length in bits of a 0/1 list under the
sequential Laplace estimator ($P(\text{next} = 1) = (k+1)/(m+2)$ after $k$ ones in $m$ symbols),
by adding the surprisals one symbol at a time.

```python starter
import math

def laplace_bits(seq):
    pass
```

```python tests
import math
assert abs(laplace_bits([]) - 0) < 1e-12
assert abs(laplace_bits([1]) - 1) < 1e-12, "the first symbol has probability 1/2"
assert abs(laplace_bits([0, 0]) - math.log2(3)) < 1e-12
seq = [1, 0, 0, 1, 0, 0, 0, 0, 1, 0]
k, n = sum(seq), len(seq)
assert abs(laplace_bits(seq) - (math.log2(n + 1) + math.log2(math.comb(n, k)))) < 1e-9, "matches the closed form"
assert abs(laplace_bits(sorted(seq)) - laplace_bits(seq)) < 1e-9, "only the counts matter, not the order"
```

:::solution
```python
import math

def laplace_bits(seq):
    ones, total = 0, 0.0
    for m, x in enumerate(seq):
        p1 = (ones + 1) / (m + 2)
        total += -math.log2(p1 if x == 1 else 1 - p1)
        ones += x
    return total
```
The surprisal is added *before* the count is updated: the golden rule of adaptive coding. The last
test confirms the surprising fact from the theorem: the total depends only on $n$ and $k$, not on
where the ones fall. Such a sequential predictor is called **exchangeable**.
:::
:::

:::exercise [medium] A Shannon–Fano–Elias codeword
Write `sfe_codeword(low, width)` (Fractions, with $0 \le$ `low` and `low + width` $\le 1$) returning the
bit string of $\ell = \lceil \log_2(1/\text{width}) \rceil + 1$ bits from the theorem. Compute $\ell$ exactly,
without floating-point logarithms.

```python starter
from fractions import Fraction as F
import math

def sfe_codeword(low, width):
    pass
```

```python tests
from fractions import Fraction as F
assert sfe_codeword(F(343, 1000), F(98, 1000)) == "01011"
assert sfe_codeword(F(0), F(1, 2)) == "00"
assert sfe_codeword(F(1, 2), F(1, 2)) == "10"
import random
random.seed(4)
for _ in range(500):
    a, b = sorted(random.sample(range(1, 10**6), 2))
    low, w = F(a, 10**6), F(b - a, 10**6)
    cw = sfe_codeword(low, w)
    c = F(int(cw, 2), 2 ** len(cw))
    assert low <= c and c + F(1, 2 ** len(cw)) <= low + w, "the dyadic interval must fit inside"
```

:::hint
$\lceil \log_2 (1/w) \rceil$ is the smallest whole $m \ge 0$ with $2^{-m} \le w$; find it with a loop
over Fractions. Then $c = \lceil \text{low} \cdot 2^\ell \rceil$; for a Fraction `x`, `math.ceil(x)` is exact.
:::

:::solution
```python
from fractions import Fraction as F
import math

def sfe_codeword(low, width):
    m = 0
    while F(1, 2 ** m) > width:       # smallest m with 2^-m <= width
        m += 1
    l = m + 1
    c = math.ceil(low * 2 ** l)
    return format(c, f"0{l}b")
```
Floating-point `log2` can be off by one when the width is close to a power of 2, which would break the
guarantee; exact Fractions remove that risk. The test checks the theorem's containment property on 500
random intervals: the dyadic interval $[c, c + 2^{-\ell})$ always fits inside $[\text{low}, \text{low} + w)$.
:::
:::

:::exercise [medium] Exact decoding
Write `decode_exact(bits, n, probs)` that decodes `n` symbols from the bit string `bits`, for a dict of
Fraction probabilities as in the first exercise. Interpret `bits` as the binary fraction
$0.b_1b_2\ldots$, find the symbol whose slice contains it, rescale, and repeat.

```python starter
from fractions import Fraction as F

def decode_exact(bits, n, probs):
    pass
```

```python tests
from fractions import Fraction as F
probs = {"a": F(7, 10), "b": F(2, 10), "c": F(1, 10)}
assert decode_exact("01011", 3, probs) == "aab"
assert decode_exact("0110", 3, probs) == "aab", "any point inside the interval decodes the same"
assert decode_exact("1111111", 1, probs) == "c"
p2 = {"x": F(1, 2), "y": F(1, 4), "z": F(1, 4)}
assert decode_exact("100", 2, p2) == "yx"
assert decode_exact("", 0, p2) == ""
```

:::hint
`v = F(int(bits, 2), 2 ** len(bits))` (use 0 when `bits` is empty). If $v$ is in the slice
$[F(s), F(s) + p(s))$, the new value is $(v - F(s))/p(s)$.
:::

:::solution
```python
from fractions import Fraction as F

def decode_exact(bits, n, probs):
    v = F(int(bits, 2), 2 ** len(bits)) if bits else F(0)
    out = []
    for _ in range(n):
        start = F(0)
        for s, p in probs.items():
            if start <= v < start + p:
                out.append(s)
                v = (v - start) / p
                break
            start += p
    return "".join(out)
```
Rescaling maps the chosen slice back onto $[0, 1)$, so the same test works for the next symbol: the
decoder replays the encoder's zooms. Both `01011` and `0110` lie in $[0.343, 0.441)$, so both decode to
"aab", which is why the encoder is free to pick the shortest convenient point.
:::
:::

:::exercise [hard] Does context pay?
Write `context_bits(data, order)` that returns the ideal adaptive code length in bits of the byte
string `data` under an order-`order` context model with Laplace counts over 256 symbols (each new
context starts with every count at 1). Then use it to find, for the provided text, the best order from
0 to 4.

```python starter
from collections import defaultdict
from math import log2

def context_bits(data, order):
    pass

def best_order(data, max_order=4):
    pass
```

```python tests
from math import log2
assert abs(context_bits(b"a", 0) - 8) < 1e-12, "the first byte costs log2(256) = 8 bits"
assert abs(context_bits(b"aa", 0) - (8 + log2(257 / 2))) < 1e-12
assert abs(context_bits(b"ab", 1) - 16) < 1e-12, "with order 1, each new context starts fresh"
text = b"she sells sea shells by the sea shore, the shells she sells are sea shells for sure. " * 60
b = [context_bits(text, k) for k in range(5)]
assert b[1] < b[0], "a short context helps on this text"
assert b[4] > b[1], "long contexts pay too much for learning on this much data"
assert best_order(text) == min(range(5), key=lambda k: b[k])
short = b"a quick brown fox"
assert context_bits(short, 3) > context_bits(short, 0), "on short varied text, high orders lose"
```

:::hint
Keep `counts[ctx]` (a list of 256 counts) and `totals[ctx]` in `defaultdict`s keyed by the previous
`order` bytes, `data[max(0, i - order):i]`. Add the surprisal $-\log_2(\text{count}/\text{total})$ before
incrementing.
:::

:::solution
```python
from collections import defaultdict
from math import log2

def context_bits(data, order):
    counts = defaultdict(lambda: [1] * 256)
    totals = defaultdict(lambda: 256)
    bits = 0.0
    for i, s in enumerate(data):
        ctx = data[max(0, i - order):i]
        bits -= log2(counts[ctx][s] / totals[ctx])
        counts[ctx][s] += 1
        totals[ctx] += 1
    return bits

def best_order(data, max_order=4):
    return min(range(max_order + 1), key=lambda k: context_bits(data, k))
```
Each context pays its own learning cost: about 8 bits for the first symbol it sees, and many more
contexts exist at higher orders. On the 5,100-byte rhyme, order 1 is best (about 2.63 bits per byte
against 3.45 for order 0), order 2 is close behind, and order 4 (about 3.08) has too many contexts
to learn. On a short varied string every order-3 context is new, so nearly every byte costs 8 bits, while order 0 at least learns
the common letters. PPM's escape mechanism exists to get the best of both: use a long context when it
has statistics, fall back to shorter ones when it does not. Since an arithmetic coder achieves these
ideal lengths within a couple of bits, `context_bits` is an accurate prediction of real compressed size.
:::
:::

:::exercise [hard] Counting compressible files
Write `compressible_fraction(n, k)` returning, as an exact `Fraction`, the largest possible fraction of
$n$-bit strings that a lossless compressor can shorten by **at least** $k$ bits ($1 \le k \le n$), where
outputs may be bit strings of any length including the empty string. Then explain why a compressor that
"works on everything" must be broken.

```python starter
from fractions import Fraction

def compressible_fraction(n, k):
    pass
```

```python tests
from fractions import Fraction
assert compressible_fraction(3, 1) == Fraction(7, 8), "2^0 + 2^1 + 2^2 = 7 shorter strings"
assert compressible_fraction(3, 3) == Fraction(1, 8), "only the empty string is 3 bits shorter"
assert compressible_fraction(20, 10) < Fraction(1, 2 ** 9)
for n in range(1, 15):
    for k in range(1, n + 1):
        assert compressible_fraction(n, k) < Fraction(2, 2 ** k), "below 2^(1-k)"
```

:::hint
The outputs must be distinct strings of length at most $n - k$. Count them: $\sum_{j=0}^{n-k} 2^j$.
A compressor can use each of them for at most one input.
:::

:::solution
```python
from fractions import Fraction

def compressible_fraction(n, k):
    shorter = 2 ** (n - k + 1) - 1          # strings of length 0, 1, ..., n - k
    return Fraction(shorter, 2 ** n)
```
A lossless compressor is injective, so the inputs it shortens by $k$ or more bits map to distinct
strings of length at most $n - k$, of which there are $2^{n-k+1} - 1$. The bound is achieved by a
compressor that assigns those short strings to the chosen inputs. Consequently, if a program claims to
shrink every file, two files must share an output, and one of them cannot be recovered. Even shrinking
every file by a single bit is impossible: the fraction for $k = 1$ is $1 - 2^{-n} < 1$. The theorem
holds for every compressor, which is why claims of "recursive" or "universal" compression are always
false.
:::
:::

:::summary
- Arithmetic coding maps a message to an interval of width $P(\text{message})$; sending $\lceil\log_2 1/P\rceil + 1$ bits of a point inside costs **less than 2 bits over the information content for the whole message**.
- The probabilities may change at every step, so any model, including adaptive and context models, can drive the same coder: **compression = modelling + coding**.
- Practical coders use 32-bit integers with **renormalisation**: E1/E2 output decided bits, E3 handles intervals straddling $\tfrac12$ (underflow) with pending bits.
- Adaptive models learn counts on the fly in lock-step with the decoder; update **after** coding each symbol, and never give a symbol probability 0.
- The Laplace estimator costs $\log_2(n+1) + \log_2\binom nk \approx n h(k/n) + \tfrac12\log_2 n$ bits: about $\tfrac12\log_2 n$ bits per learnt parameter.
- **Context models** (order $k$, PPM, context mixing, neural predictors) are how compressors exploit structure; DEFLATE, bzip2, LZMA and ANS-based coders follow the same split.
- By the pigeonhole principle, fewer than $2^{1-k}$ of all files can shrink by $k$ bits: no compressor shrinks everything.
:::
