---
title: "Project: A file compressor with arithmetic coding and an adaptive model"
---

In this module you learnt that compression is two jobs: a **model** that predicts the next symbol,
and a **coder** that charges $-\log_2 p$ bits for whatever actually happens. Lesson 4 gave you a
working integer arithmetic coder; this project turns it into a real tool that compresses any file,
byte for byte, and gets it back exactly. You will build the coder, then spend most of your effort where
the real gains are, in the model, and measure every decision against the entropy bounds of lessons 1
to 3 and against the compressors on your own computer. Build it yourself first; a reference solution
is folded away at the end.

## What you'll build

A Python module with two functions, `compress(data, order)` and `decompress(blob)`, where `data` and the
result of `decompress` are `bytes`. Inside: a 32-bit integer arithmetic coder driven by an **adaptive
context model** of order $k$ (the previous $k$ bytes select a table of counts). Nothing about the
statistics is stored in the file: compressor and decompressor learn them in lock-step. A session might
look like this:

```text
>>> blob = compress(text, order=2)
>>> len(text), len(blob)
(194958, 79529)
>>> decompress(blob) == text
True
>>> 8 * len(blob) / len(text)            # bits per byte
3.26
```

## Specification

Your compressor must:

1. Accept any `bytes` object, including the empty one, and return `bytes`.
2. Write a small header: a 4-byte magic string (for example `b"AC01"`), the model order (1 byte) and
   the original length (8 bytes, big-endian), followed by the coded bits packed into bytes.
3. Use an integer arithmetic coder with 32-bit `low` and `high`, E1/E2/E3 renormalisation and pending
   bits, as in lesson 4. No floating point anywhere in the coder.
4. Use an adaptive model: counts start at 1 for all 256 byte values in every context, are updated
   **after** each byte is coded, and are halved (keeping each at least 1) when a table's total exceeds
   $2^{16}$.
5. Support model orders 0, 1, 2 and 3.
6. Make `decompress(compress(x, k)) == x` hold for every input and every supported order, and raise
   `ValueError` on a blob with the wrong magic string.
7. Compress 100 kB of text in a few seconds in ordinary Python.

How good should it be? Lesson 4's theorem says the coder adds at most a couple of bits per file to the
model's ideal code length $\sum_i -\log_2 p(x_i \mid \text{context})$, so the compressed size measures your
**model**. On English text, order 2 should reach roughly 3 to 3.5 bits per byte on files of a few
hundred kilobytes; zlib (DEFLATE) usually gets about 2.7 to 3, and bzip2 and xz do better still. Beating
DEFLATE with a pure context model is a realistic stretch goal.

## Leads

**First step.** Before any compression, write a `BitWriter` (collects bits, packs 8 to a byte, pads the
last byte with zeros) and a `BitReader` (returns bits one at a time, and 0 forever after the end, since the
decoder reads up to 32 bits ahead). Test that writing any list of bits and reading it back gives the same
bits followed by zeros.

### Milestone 1: a static coder

Take the encoder and decoder from lesson 4, but give them a **fixed** frequency table that both sides
know (for example counts for the letters of a short alphabet). Encode random symbol sequences drawn from
those frequencies and check the round trip and the length.

:::hint
Compute the ideal length $\sum_i -\log_2(f(x_i)/T)$ next to the real output length; they should differ by
at most a few bits. If the output is much longer, check the narrowing step: it must be
`high = low + r * c_hi // T - 1` and `low = low + r * c_lo // T` with the **old** `low` in both lines, so
compute `high` first or keep `r` and the old `low` in variables.
:::

### Milestone 2: an adaptive order-0 model

Replace the fixed table with counts that start at 1 and increase after each byte. Store the original
length in the header so the decoder knows when to stop (no end-of-file symbol needed).

:::hint
The golden rule: look up the interval of byte $x_i$ with the counts as they were **before** $x_i$, code it,
then update. The decoder can only do the same. A quick check that you got it right: compressing
`b"a" * 10000` should cost only a few hundred bits, because the model quickly becomes very confident.
Try different increments (1, 8, 32): a larger increment makes the model learn faster, which often helps.
:::

### Milestone 3: fast cumulative counts and rescaling

Summing a list of 256 counts for every byte is slow. Keep the counts in a **Fenwick tree** (binary indexed
tree), which gives prefix sums and updates in $O(\log 256) = 8$ steps, and lets the decoder find the symbol
for a target count by descending the tree. When a table's total passes $2^{16}$, halve every count.

:::hint
A Fenwick tree stores in `tree[i]` the sum of the counts in a block of length `i & -i` ending at position
`i` (1-based). Prefix sum: walk `i -= i & -i`; update: walk `i += i & -i`. To find the symbol whose
cumulative range contains `target`, descend with steps $128, 64, \dots, 1$, moving right whenever the
partial sum stays at most `target`. Halving keeps the total far below $2^{30}$ (the coder's limit) and makes
the model forget old statistics, which helps on files whose content changes.
:::

### Milestone 4: context models of order k

Keep a dictionary from context (the previous $k$ bytes) to its own frequency table, created on first use.
Measure bits per byte for orders 0 to 3 on several kinds of file.

:::hint
Use `bytes(history[-k:])` as the dictionary key (and `b""` for order 0). At the start of the file the
context is shorter than $k$; that is fine, those short contexts simply get their own tables. Expect order
1 or 2 to win on text of a few hundred kilobytes, and higher orders to lose because each of their many
contexts has to learn 256 counts from scratch: the trade-off from lesson 4's last exercise.
:::

### Milestone 5: the file format and a command-line tool

Add the header, the `ValueError` check, and a small command-line wrapper (`python ac.py c in out`,
`python ac.py d in out`) that reads and writes files in binary mode.

:::hint
`struct.pack(">BQ", order, len(data))` writes the order and length in 9 bytes. In the decoder, unpack them
from `blob[4:13]`, and read the coded bits from `blob[13:]`. Always open files with `"rb"` and `"wb"`: text
mode would change line endings on some systems and break the round trip.
:::

### Milestone 6: measure and compare

Write a benchmark that reports, for each test file and each order, the compressed size in bits per byte,
the ideal size $\sum -\log_2 p$ that your model assigned, the order-0 entropy of the file, and the sizes
from `zlib`, `bz2` and `lzma` (all in Python's standard library).

:::hint
Compute the ideal size inside `compress` by adding `-log2((c_hi - c_lo) / T)` for every byte; the real size
should exceed it by only the header and a few bits. If it exceeds it by more, your coder is losing precision
(for example, a total too large for the registers).
:::

## How to test

A compressor that loses a single bit is worthless, so test the round trip relentlessly.

| Test | Input | Expected |
|---|---|---|
| Empty | `b""` | header only; round trip gives `b""` |
| One byte | `b"x"` | round trip; a few bytes of output |
| One repeated byte | `b"\x00" * 100000` | tiny output (well under 1 kB) |
| Every byte value | `bytes(range(256)) * 100` | round trip; order 1 compresses it far better than order 0 |
| Random bytes | 100 kB from `random.getrandbits(8)` | round trip; output slightly **larger** than the input (pigeonhole) |
| Skewed binary | random choices from `b"ab"` with probability 0.9 for `a` | about $h(0.1) \approx 0.47$ bits per byte |
| Text | your own notes, source code, a book from the Canterbury corpus | round trip; clearly below 8 bits per byte |
| Corrupted magic | a blob with its first byte changed | `ValueError` |
| Every order | all of the above with orders 0 to 3 | round trip |

Also run a **randomised test**: a few hundred random inputs of random lengths (0 to 2,000 bytes) drawn from
random skewed distributions, checking the round trip for every order. Bugs in the E3 (underflow) case only
show up on unlucky inputs, and random testing is how you find them. The **Canterbury corpus** and the older
**Calgary corpus** are the standard small benchmark sets for lossless compression; the Large Canterbury
corpus includes a bacterial genome (E.coli) and the King James Bible.

## Stretch goals

* **Binary decomposition.** Code each byte as 8 binary decisions, each with its own adaptive probability
  in a context made of the previous bytes plus the bits of the current byte seen so far. This is how LZMA
  and the PAQ family work; it makes mixing models much easier.
* **PPM.** Implement prediction by partial matching: try the longest context first, and code an **escape**
  symbol to fall back to shorter contexts when the current byte has never been seen there. Compare with
  your fixed-order models.
* **Model mixing.** Run orders 0 to 3 at once and mix their predictions (for binary decisions, average them
  in the logistic domain with weights learnt online by gradient descent). Measure the gain over the best
  single order.
* **Dictionary preprocessing.** Put LZ77 in front (replace long repeats by pointers) and arithmetic-code
  the literals and pointers with adaptive models. This is roughly how LZMA beats DEFLATE.
* **Speed.** Profile your code. How many kilobytes per second does it manage? Try vectorising the bit
  output, or port the coder to C or Rust and call it from Python.
* **A different coder.** Replace the arithmetic coder with **rANS** (range asymmetric numeral systems) and
  compare speed and size.

:::challenge Build your own
Compression is a doorway into machine learning, statistics and coding research. Here are open-ended
projects at this level, each with a concrete lead.

1. **A context-mixing compressor.** The strongest general-purpose compressors (PAQ8, cmix) mix hundreds of
   models with a small neural network. *Lead:* read Matt Mahoney's free book *Data Compression Explained*
   (chapters on context mixing) and the source of his small `lpaq1` compressor. First milestone: a binary
   coder with order-1 and order-2 bit predictors mixed by a single logistic mixer, beating your best
   single-order model on the Canterbury corpus. The benchmark everyone uses is **enwik8** (the first
   $10^8$ bytes of an English Wikipedia dump), the file of the **Hutter Prize**.
2. **Language models are compressors.** A model that predicts text well can be turned into a compressor by
   your arithmetic coder, and the compressed size is exactly its log-loss. *Lead:* read *Language Modeling
   Is Compression* (Delétang and others, ICLR 2024). First milestone: train a character-level $n$-gram
   model with Kneser–Ney smoothing on one book from Project Gutenberg, use it as the model in your
   compressor on a different book, and compare bits per character with your adaptive model and with xz.
   Then try a tiny transformer or LSTM.
3. **Universal coding with context-tree weighting.** CTW (Willems, Shtarkov and Tjalkens, *IEEE
   Transactions on Information Theory*, 1995) mixes **all** context models up to depth $D$ at once, with a
   provable redundancy bound close to the $\tfrac12\log_2 n$ per parameter of lesson 4. *Lead:* implement the
   Krichevsky–Trofimov estimator (start counts at $\tfrac12$) first, then binary CTW on a bit stream. First
   milestone: on data from a known order-2 binary Markov source, plot your excess code length against
   $\tfrac12 \log_2 n$ times the number of parameters.
4. **Genome compression.** DNA has four letters, so 2 bits per base is the naive baseline, and good models
   reach about 1.6 to 1.9. *Lead:* take the E.coli file of the Large Canterbury corpus; use high-order
   context models (orders 10 to 16, stored in a hash table) and add an "inverted repeats" model that also
   predicts from the reverse complement, as in the GeCo compressors. First milestone: beat 2 bits per base
   and beat xz on the same file.
5. **Lossless image compression.** Predict each pixel from its neighbours (as in the LOCO-I algorithm behind
   JPEG-LS), and arithmetic-code the prediction **residuals** with adaptive models conditioned on a measure
   of local texture. *Lead:* use the Kodak test images (24 photographs that are the standard benchmark) and
   compare with PNG, which uses DEFLATE on filtered rows. First milestone: beat PNG on greyscale versions of
   the images.
6. **Joint source-channel coding.** Arithmetic-coded data is fragile: one flipped bit corrupts everything
   after it. *Lead:* add a CRC or the Hamming codes of lesson 6 to blocks of your compressed output, simulate
   a binary symmetric channel, and measure how much data survives; then compare with resynchronising the
   coder every 4 kB. This is the trade-off studied under "error-resilient entropy coding" in the video-coding
   literature.
:::

## Reference solution

Open this only after you have a working compressor of your own. It implements milestones 1 to 5 in about
170 lines; on this module's six lesson files joined together (about 195 kB of text) it reaches about 5.0,
4.0, 3.3 and 3.3 bits per byte with orders 0 to 3, against about 2.7 for zlib.

:::solution Show a reference solution
```python
import struct

PREC = 32
FULL, HALF, QUARTER = (1 << PREC) - 1, 1 << (PREC - 1), 1 << (PREC - 2)
MAX_TOTAL = 1 << 16          # keep totals far below QUARTER
INC = 32                     # adapt faster than +1
MAGIC = b"AC01"


class FrequencyTable:
    """Adaptive counts for 256 byte values, with O(log n) cumulative sums (a Fenwick tree)."""
    def __init__(self, n=256):
        self.n = n
        self.tree = [0] * (n + 1)
        self.freq = [0] * n
        self.total = 0
        for s in range(n):
            self._add(s, 1)

    def _add(self, s, delta):
        self.freq[s] += delta
        self.total += delta
        i = s + 1
        while i <= self.n:
            self.tree[i] += delta
            i += i & -i

    def cum(self, s):                      # sum of freq[0..s-1]
        total, i = 0, s
        while i > 0:
            total += self.tree[i]
            i -= i & -i
        return total

    def find(self, target):                # the symbol s with cum(s) <= target < cum(s + 1)
        pos, rem, step = 0, target, 1 << self.n.bit_length()
        while step:
            nxt = pos + step
            if nxt <= self.n and self.tree[nxt] <= rem:
                pos = nxt
                rem -= self.tree[nxt]
            step >>= 1
        return pos

    def update(self, s):
        self._add(s, INC)
        if self.total > MAX_TOTAL:         # halve every count, keeping each at least 1
            old = self.freq
            self.tree = [0] * (self.n + 1)
            self.freq = [0] * self.n
            self.total = 0
            for t in range(self.n):
                self._add(t, (old[t] + 1) // 2)


class ContextModel:
    def __init__(self, order):
        self.order = order
        self.tables = {}

    def table(self, history):
        ctx = bytes(history[-self.order:]) if self.order else b""
        if ctx not in self.tables:
            self.tables[ctx] = FrequencyTable()
        return self.tables[ctx]


class BitWriter:
    def __init__(self):
        self.out, self.acc, self.nbits = bytearray(), 0, 0
    def write(self, bit):
        self.acc = (self.acc << 1) | bit
        self.nbits += 1
        if self.nbits == 8:
            self.out.append(self.acc)
            self.acc, self.nbits = 0, 0
    def finish(self):
        while self.nbits:
            self.write(0)
        return bytes(self.out)


class BitReader:
    def __init__(self, data):
        self.data, self.pos = data, 0
    def read(self):
        byte, bit = divmod(self.pos, 8)
        self.pos += 1
        if byte >= len(self.data):
            return 0                         # pad with zeros past the end
        return (self.data[byte] >> (7 - bit)) & 1


def compress(data, order=1):
    model = ContextModel(order)
    w = BitWriter()
    low, high, pending = 0, FULL, 0

    def emit(bit):
        nonlocal pending
        w.write(bit)
        for _ in range(pending):
            w.write(1 - bit)
        pending = 0

    for i, s in enumerate(data):
        t = model.table(data[max(0, i - order):i])
        c_lo = t.cum(s)
        c_hi, T = c_lo + t.freq[s], t.total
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
        t.update(s)
    pending += 1
    emit(0 if low < QUARTER else 1)
    header = MAGIC + struct.pack(">BQ", order, len(data))
    return header + w.finish()


def decompress(blob):
    if blob[:4] != MAGIC:
        raise ValueError("not an AC01 file")
    order, n = struct.unpack(">BQ", blob[4:13])
    rd = BitReader(blob[13:])
    model = ContextModel(order)
    low, high, value = 0, FULL, 0
    for _ in range(PREC):
        value = 2 * value + rd.read()
    out = bytearray()
    for i in range(n):
        t = model.table(out[max(0, i - order):i])
        T = t.total
        r = high - low + 1
        s = t.find(((value - low + 1) * T - 1) // r)
        c_lo = t.cum(s)
        c_hi = c_lo + t.freq[s]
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
            low, high, value = 2 * low, 2 * high + 1, 2 * value + rd.read()
        t.update(s)
    return bytes(out)
```

How it fits together:

* **One model, used twice.** `compress` and `decompress` build identical `ContextModel` objects and call
  `table` and `update` in the same order, so their counts never differ. The decoder looks up the context in
  `out`, the bytes it has already produced, exactly the bytes the encoder used.
* **The Fenwick tree** makes each lookup and update about 8 steps instead of up to 256; `find` descends the
  implicit tree from the largest power of two, so the decoder finds its symbol in 9 steps.
* **Rescaling** at $2^{16}$ keeps the slice of every byte at least one integer wide (the interval is always
  wider than $2^{30}$ after renormalisation) and lets the model adapt to changing content. The increment of
  32 makes recent bytes count more than the initial uniform counts.
* **The header** stores the length, so no end-of-file symbol wastes probability; the final two bits from
  `emit` (with one pending bit) pin a point inside the last interval, and the reader's zero padding is part
  of that point.
* **Where the bits go.** The output size is within a few bytes of $\sum -\log_2 p$, so all further gains must
  come from the model: that is what the stretch goals and the challenge are about.
:::
