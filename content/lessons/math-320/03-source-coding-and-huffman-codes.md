---
title: "Source coding and Huffman codes"
minutes: 110
objectives:
  - "Classify codes as non-singular, uniquely decodable or prefix, and test a code for each property"
  - "State and prove the Kraft and McMillan inequalities"
  - "Prove the source coding theorem $H(X) \\le L^* < H(X) + 1$ and explain how coding blocks approaches the entropy"
  - "Build a Huffman code, prove that it is optimal, and turn it into a canonical code"
  - "Explain the typical set and why about $nH$ bits suffice for long sequences"
---

Morse code gives the commonest English letter, E, the shortest signal (a single dot) and rare
letters like Q long ones (dash dash dot dash). That is the right instinct: frequent symbols should
be cheap. But Morse cheats. Between letters the operator leaves a gap, a third symbol besides dot
and dash, so the receiver knows where one letter ends. A computer file has only 0s and 1s, with no
gaps. How can you give symbols codewords of different lengths and still cut a long bit string back
into symbols without ambiguity? And how short can the average codeword be? This lesson answers
both: the answer to the second is the entropy, and the answer to the first is a beautifully simple
algorithm that David Huffman found in 1952 as a student, in a term paper he wrote rather than sit
the final exam.

## Codes and decodability

A **symbol code** for a random variable $X$ with alphabet $\mathcal{X}$ is a map
$C : \mathcal{X} \to \{0, 1\}^*$ that assigns each symbol $x$ a **codeword** $C(x)$ of length
$\ell(x)$. Its **expected length** is $L(C) = \sum_x p(x)\,\ell(x)$. A sequence of symbols is encoded
by concatenating codewords: the **extension** $C(x_1 x_2 \dots x_n) = C(x_1)C(x_2)\cdots C(x_n)$.

Codes come in a hierarchy of usefulness:

* **Non-singular**: different symbols get different codewords. Necessary, but not enough.
* **Uniquely decodable**: the *extension* is non-singular, so every bit string comes from at most
  one sequence of symbols.
* **Prefix** (or **instantaneous**): no codeword is a prefix of another. Then a decoder can read
  bits until they match a codeword and emit the symbol at once, without looking ahead.

| Symbol | Singular | Non-singular only | Uniquely decodable, not prefix | Prefix |
|---|---|---|---|---|
| a | 0 | 0 | 10 | 0 |
| b | 0 | 010 | 00 | 10 |
| c | 0 | 01 | 11 | 110 |
| d | 0 | 10 | 110 | 111 |

In the second column, `010` could be "b" or "ca" or "ad". The third column is uniquely decodable
but you may have to look far ahead: after `11` you cannot know whether it was "c" or the start of
"d" until you count the zeros that follow. Every prefix code is uniquely decodable, because the
decoder never has a choice.

A prefix code is the same thing as a binary tree whose leaves are the symbols: 0 means "go left",
1 means "go right", and the codeword of a symbol is its path from the root. Decoding walks down the
tree and restarts at the root at each leaf.

```text
               root
              /    \
            0/      \1
            a       / \
                  0/   \1
                  b    / \
                     0/   \1
                     c     d        a = 0, b = 10, c = 110, d = 111
```

```python run
def is_prefix_free(words):
    # After sorting, a word that is a prefix of another sits directly before some word it prefixes.
    w = sorted(words)
    return all(not w[i + 1].startswith(w[i]) for i in range(len(w) - 1))

def decode_prefix(bits, code):
    inverse = {cw: s for s, cw in code.items()}
    out, buf = [], ""
    for b in bits:
        buf += b
        if buf in inverse:           # a complete codeword: emit it and restart
            out.append(inverse[buf])
            buf = ""
    assert buf == "", "leftover bits: the input was not a valid encoding"
    return "".join(out)

code = {"a": "0", "b": "10", "c": "110", "d": "111"}
print("prefix-free?", is_prefix_free(code.values()))
print("prefix-free? {0, 01, 011}:", is_prefix_free(["0", "01", "011"]))
msg = "abacabad"
bits = "".join(code[s] for s in msg)
print(msg, "->", bits, "->", decode_prefix(bits, code))
```

## The Kraft inequality

Short codewords are a scarce resource. If `0` is a codeword, then no other codeword may begin with
`0`, and half of all possible bit strings are gone. The Kraft inequality makes this budget exact.

:::theorem Kraft inequality
A prefix code with codeword lengths $\ell_1, \dots, \ell_m$ exists **if and only if**
$$ \sum_{i=1}^m 2^{-\ell_i} \le 1. $$
:::

:::proof
*Only if.* Think of a codeword $c$ of length $\ell$ as the interval of real numbers in $[0, 1)$
whose binary expansion starts $0.c\ldots$; it has width $2^{-\ell}$. For a prefix code these
intervals are **disjoint**: two of them overlap only if one codeword is a prefix of the other. Disjoint
subintervals of $[0, 1)$ have total width at most 1.

*If.* Sort the lengths so that $\ell_1 \le \ell_2 \le \dots \le \ell_m$. Assign codeword $i$ to be the
first $\ell_i$ bits of the binary expansion of $F_i = \sum_{j < i} 2^{-\ell_j}$ (so $F_1 = 0$). Since
the sum is at most 1, every $F_i < 1$ and fits. Each interval $[F_i, F_i + 2^{-\ell_i})$ starts where the
previous one ended, so they are disjoint. Because all earlier lengths are $\le \ell_i$, $F_i$ is a
multiple of $2^{-\ell_i}$, so its first $\ell_i$ bits describe *exactly* that interval. Disjoint intervals
mean no codeword is a prefix of another. $\blacksquare$
:::

The second half of the proof is a construction you will use again: it is the **canonical code**
built at the end of this lesson. Remarkably, giving up the prefix property buys nothing.

:::theorem McMillan inequality
Every uniquely decodable code satisfies $\sum_i 2^{-\ell_i} \le 1$.
:::

:::proof
Let $S = \sum_x 2^{-\ell(x)}$ and $\ell_{\max}$ the longest length. Raise $S$ to the power $k$:
$$ S^k = \sum_{x_1, \dots, x_k} 2^{-(\ell(x_1) + \dots + \ell(x_k))} = \sum_{n=1}^{k\ell_{\max}} a_n 2^{-n}, $$
where $a_n$ is the number of $k$-symbol sequences whose encoding has exactly $n$ bits. Unique
decodability says these encodings are all different, and there are only $2^n$ strings of $n$ bits,
so $a_n \le 2^n$. Hence $S^k \le k \ell_{\max}$ for every $k$. If $S > 1$, then $S^k$ grows
exponentially while $k\ell_{\max}$ grows linearly, which fails for large $k$. So $S \le 1$. $\blacksquare$
:::

So any lengths a uniquely decodable code can have, a prefix code can have too. From now on we
restrict attention to prefix codes, losing nothing.

## The source coding theorem for symbol codes

:::theorem Lower bound
For any uniquely decodable code for $X$, $L(C) \ge H(X)$, with equality if and only if
$p(x) = 2^{-\ell(x)}$ for every $x$.
:::

:::proof
Let $c = \sum_x 2^{-\ell(x)} \le 1$ (McMillan) and define the distribution $r(x) = 2^{-\ell(x)}/c$.
Then $\ell(x) = -\log_2 r(x) - \log_2 c$, so
$$ L - H = \sum_x p(x)\ell(x) + \sum_x p(x)\log_2 p(x)
   = \sum_x p(x)\log_2 \frac{p(x)}{r(x)} - \log_2 c = D(p \,\|\, r) + \log_2 \frac{1}{c} \ge 0, $$
because $D \ge 0$ (Gibbs) and $c \le 1$. Equality needs $p = r$ and $c = 1$, that is
$p(x) = 2^{-\ell(x)}$. $\blacksquare$
:::

The proof also says *what* the code costs: a code with lengths $\ell(x)$ behaves like a model
$r(x) = 2^{-\ell(x)}$ of the source, and the waste is the KL divergence from the truth to that
model. The ideal length for $x$ is its surprisal $-\log_2 p(x)$. Lengths must be whole numbers, so
round up.

:::theorem Upper bound (Shannon code)
The lengths $\ell(x) = \lceil \log_2 \frac{1}{p(x)} \rceil$ satisfy Kraft, and the resulting prefix
code has $L < H(X) + 1$. Hence the optimal expected length satisfies
$$ H(X) \le L^* < H(X) + 1. $$
:::

:::proof
$\ell(x) \ge \log_2 \frac{1}{p(x)}$ gives $2^{-\ell(x)} \le p(x)$, and summing gives Kraft. Also
$\ell(x) < \log_2 \frac{1}{p(x)} + 1$; multiply by $p(x)$ and sum to get $L < H + 1$. $\blacksquare$
:::

The "+1" can be painful. A coin with $P(\text{heads}) = 0.9$ has $H = 0.469$ bits, but any symbol code
needs at least 1 bit per toss. The fix is to **encode blocks**: treat $n$ symbols as one super-symbol
of $X^n = (X_1, \dots, X_n)$. For i.i.d. symbols $H(X^n) = nH(X)$ (chain rule plus independence), so the
optimal code for blocks has
$$ nH(X) \le L_n^* < nH(X) + 1 \quad\Longrightarrow\quad H(X) \le \frac{L_n^*}{n} < H(X) + \frac{1}{n}. $$
**The cost per symbol tends to the entropy.** This is the source coding theorem for symbol codes.
The price is an alphabet of size $|\mathcal{X}|^n$, which grows exponentially; arithmetic coding
(lesson 4) gets the same benefit without building the huge table.

### The typical set: why $nH$ bits suffice

There is a second, deeper view of the same theorem. For i.i.d. $X_1, X_2, \dots$, the quantity
$-\frac1n \log_2 p(X_1, \dots, X_n) = \frac1n \sum_i (-\log_2 p(X_i))$ is an average of i.i.d. random
variables with mean $H(X)$. By the weak law of large numbers (math-222):

:::theorem Asymptotic equipartition property (AEP)
$-\frac1n \log_2 p(X_1, \dots, X_n) \to H(X)$ in probability.
:::

So with high probability a long sequence has probability close to $2^{-nH}$: all "likely" sequences
are about equally likely. Call the sequences with
$2^{-n(H+\varepsilon)} \le p(x^n) \le 2^{-n(H-\varepsilon)}$ the **typical set** $A_\varepsilon^{(n)}$.
By the AEP it has probability above $1 - \varepsilon$ for large $n$, and since each member has
probability at least $2^{-n(H+\varepsilon)}$ and total probability is at most 1, it has **at most
$2^{n(H+\varepsilon)}$ members**. Number them, and send a typical sequence as a flag bit `0` followed by
its index ($n(H + \varepsilon) + 1$ bits); send anything else as `1` followed by the raw sequence. The
average length is about $n(H + \varepsilon)$ bits plus a vanishing contribution from atypical sequences.
Conversely, any scheme using $n(H - \varepsilon)$ bits can cover only a vanishing fraction of the
probability. Out of $2^n$ possible sequences of coin tosses, only about $2^{nH}$ ever really occur.

```python run
import numpy as np
rng = np.random.default_rng(1)
p = 0.1                                       # a biased coin, H = 0.469 bits
H = -p*np.log2(p) - (1-p)*np.log2(1-p)
for n in [10, 100, 1000, 10000]:
    x = rng.random((2000, n)) < p             # 2000 sequences of length n
    k = x.sum(axis=1)                         # number of ones in each
    rate = -(k*np.log2(p) + (n-k)*np.log2(1-p)) / n
    inside = np.mean(np.abs(rate - H) < 0.05)
    print(f"n = {n:5d}: -log2 p(x)/n has mean {rate.mean():.3f}, sd {rate.std():.3f};"
          f" fraction within 0.05 of H: {inside:.3f}")
```

## Huffman's algorithm

The Shannon code is within one bit of optimal but rarely optimal itself. Huffman's algorithm finds
the **optimal** prefix code, the one with the smallest expected length, by building the tree from the
leaves up:

1. Make a leaf for each symbol, weighted by its probability.
2. Repeat until one tree remains: take the two trees of **smallest** weight, join them under a new
   node whose weight is their sum.
3. Read codewords as root-to-leaf paths (0 for one branch, 1 for the other).

With a priority queue (a heap) each of the $m - 1$ merges costs $O(\log m)$, so building the code
takes $O(m \log m)$ time.

```python run
import heapq, itertools
import numpy as np

def huffman_code(probs):
    """probs: dict symbol -> probability. Returns dict symbol -> codeword."""
    if len(probs) == 1:
        return {s: "0" for s in probs}
    tie = itertools.count()                    # breaks ties so heapq never compares dicts
    heap = [(p, next(tie), {s: ""}) for s, p in probs.items()]
    heapq.heapify(heap)
    while len(heap) > 1:
        p1, _, left = heapq.heappop(heap)      # the two lightest trees
        p2, _, right = heapq.heappop(heap)
        merged = {s: "0" + c for s, c in left.items()}
        merged.update({s: "1" + c for s, c in right.items()})
        heapq.heappush(heap, (p1 + p2, next(tie), merged))
    return heap[0][2]

probs = {"a": 0.25, "b": 0.25, "c": 0.2, "d": 0.15, "e": 0.15}
code = huffman_code(probs)
for s in sorted(code):
    print(s, probs[s], code[s])
L = sum(probs[s] * len(code[s]) for s in probs)
H = -sum(p * np.log2(p) for p in probs.values())
print(f"expected length L = {L:.3f}, entropy H = {H:.4f}")
```

:::example Huffman by hand
**Problem.** Build a Huffman code for $p = (0.25, 0.25, 0.2, 0.15, 0.15)$ on symbols a to e, find
its expected length, and compare with the entropy and with the Shannon code.

**Plan.** Merge the two smallest weights repeatedly, recording the merges; then read off lengths.

**Solution.**

1. Smallest are d and e (0.15 each): merge into **de** with weight 0.30.
   Weights now: a 0.25, b 0.25, c 0.2, de 0.30.
2. Smallest are c (0.2) and one of a, b (0.25); take a: merge into **ac** with weight 0.45.
   Weights: b 0.25, de 0.30, ac 0.45.
3. Smallest are b and de: merge into **bde** with weight 0.55.
4. Merge ac and bde: the root, weight 1.
5. Depths: a, c sit two levels below the root (inside ac); b is two levels down; d and e are three.
   Lengths $(2, 2, 2, 3, 3)$, so $L = 0.25\cdot2 + 0.25\cdot2 + 0.2\cdot2 + 0.15\cdot3 + 0.15\cdot3 = 2.3$ bits.

**Check.** $H = 2.285$ bits, so the Huffman code is only 0.015 bits above the floor. The Shannon code
uses $\lceil \log_2(1/p) \rceil = (2, 2, 3, 3, 3)$, giving $L = 2.5$ bits: worse, because c is rounded up
from $2.32$ to 3 when 2 would do. Kraft check for Huffman: $3 \cdot \tfrac14 + 2 \cdot \tfrac18 = 1$; an
optimal code always uses the whole budget.
:::

### Why Huffman is optimal

:::theorem Optimality of Huffman codes
For any distribution, the Huffman code has the smallest expected length among all prefix codes (and
hence, by McMillan, among all uniquely decodable codes).
:::

:::proof
Order the symbols so that $p_1 \ge p_2 \ge \dots \ge p_m$. We first show that some optimal code has
three properties.

*(a) More likely symbols get codewords no longer than less likely ones.* If $p_j > p_k$ but
$\ell_j > \ell_k$, swapping the two codewords changes $L$ by $(p_j - p_k)(\ell_k - \ell_j) < 0$, a
contradiction.

*(b) The two longest codewords have the same length.* In an optimal tree every internal node has
two children (otherwise you could delete the node and shorten every codeword below it). So the
deepest leaf has a sibling, which is also a leaf at maximal depth.

*(c) The two least likely symbols, $m - 1$ and $m$, can be made siblings at maximal depth.* By (a)
and (b) they are at maximal depth; swapping leaves at the same depth does not change $L$, so put
them under one parent.

Now induct on $m$ (for $m = 2$, both codewords have length 1 and that is optimal). Given an
optimal code $C_m$ with property (c), merge symbols $m-1$ and $m$ into one symbol of probability
$p_{m-1} + p_m$, placed at their parent; call the resulting code $C_{m-1}$. Then
$$ L(C_m) = L(C_{m-1}) + p_{m-1} + p_m, $$
because the two merged leaves each sit one level below their parent. The term $p_{m-1} + p_m$ is the
same for every code with property (c), so $C_m$ is optimal for the $m$-symbol problem exactly when
$C_{m-1}$ is optimal for the merged $(m-1)$-symbol problem. Huffman's first step performs that merge,
then solves the smaller problem the same way, which is optimal by the induction hypothesis. $\blacksquare$
:::

Ties may be broken any way you like: different choices can give different codeword lengths (for
$p = (0.4, 0.2, 0.2, 0.1, 0.1)$ both $(1, 2, 3, 4, 4)$ and $(2, 2, 2, 3, 3)$ arise, each with
$L = 2.2$), but every Huffman code has the same, optimal, expected length. The flatter tree has
smaller variance of length, which is kinder to buffers.

## Huffman codes in practice

### Canonical codes

To decode, the receiver needs the code. Sending the whole tree is wasteful; instead, real formats
(DEFLATE, used by zip, gzip and PNG; also JPEG) send only the **lengths** and both sides build the
same **canonical Huffman code**: sort symbols by (length, symbol), give the first one the all-zeros
codeword, and get each next codeword by adding 1 and appending zeros when the length grows. This is
exactly the construction in the proof of Kraft's inequality, so it is always a prefix code.

```python run
def canonical_code(lengths):
    """lengths: dict symbol -> codeword length. Returns dict symbol -> codeword."""
    order = sorted(lengths, key=lambda s: (lengths[s], s))
    code, value, prev_len = {}, 0, lengths[order[0]]
    for i, s in enumerate(order):
        if i > 0:
            value = (value + 1) << (lengths[s] - prev_len)   # next number, padded to the new length
        code[s] = format(value, f"0{lengths[s]}b")
        prev_len = lengths[s]
    return code

print(canonical_code({"a": 2, "b": 2, "c": 2, "d": 3, "e": 3}))
print(canonical_code({"e": 1, "t": 2, "a": 3, "o": 4, "q": 4}))
```

:::example Coding blocks of a biased coin
**Problem.** A sensor reports 1 with probability 0.1 and 0 otherwise, independently. Any code for
single readings needs 1 bit each, but $H = 0.469$ bits. How close does Huffman coding of blocks of
$n$ readings get, for $n = 1, \dots, 6$?

**Plan.** List all $2^n$ blocks with their probabilities $0.9^{n-k}0.1^k$, build the Huffman code,
and divide the expected length by $n$.

**Solution.**

```python run
import heapq, itertools
import numpy as np

def huffman_lengths(p):
    tie = itertools.count()
    heap = [(pi, next(tie), [i]) for i, pi in enumerate(p)]
    heapq.heapify(heap)
    L = [0] * len(p)
    while len(heap) > 1:
        p1, _, a = heapq.heappop(heap)
        p2, _, b = heapq.heappop(heap)
        for i in a + b:
            L[i] += 1                       # every leaf under the new node gets one bit longer
        heapq.heappush(heap, (p1 + p2, next(tie), a + b))
    return L

q = 0.1
H = -q*np.log2(q) - (1-q)*np.log2(1-q)
for n in range(1, 7):
    probs = [q**sum(b) * (1-q)**(n - sum(b)) for b in itertools.product([0, 1], repeat=n)]
    L = huffman_lengths(probs)
    print(f"n = {n}: {2**n:3d} blocks, bits per reading = {np.dot(probs, L)/n:.4f}  (H = {H:.4f})")
```

1. $n = 1$ gives 1 bit per reading: no saving at all.
2. $n = 2$ gives 0.645, $n = 3$ gives 0.533, and $n = 6$ gives 0.470 bits per reading.

**Check.** Each value lies between $H$ and $H + 1/n$, as the theorem promises, and the gap closes.
But the table for $n = 6$ already has 64 entries, and for $n = 20$ it would have a million: block
Huffman coding is not the practical route to the entropy. Lesson 4's arithmetic coding is.
:::

:::warning Common mistakes
- **Checking only that codewords differ.** Non-singular is not enough: `{0, 01, 10}` has distinct
  codewords, but `010` decodes as `0|10` or `01|0`. Check the prefix property (or run the
  Sardinas–Patterson test).
- **Thinking every uniquely decodable code is prefix.** `{0, 01, 011}` is uniquely decodable (read it
  backwards) but not prefix. McMillan shows such codes never have shorter lengths, so prefer prefix codes.
- **Merging the two largest weights** or the two most recent trees. Huffman always merges the two
  **smallest** current weights, which may include a freshly merged node.
- **Expecting $L = H$.** Only when every probability is a power of $\tfrac12$. Otherwise even the optimal
  symbol code is strictly above $H$, by up to almost 1 bit per symbol for skewed sources.
- **Forgetting that the decoder needs the code.** In a real file the code table (or the canonical
  lengths) must be sent too, and for short inputs it can cost more than it saves.
- **Using a Huffman code built from one distribution on data from another.** The cost rises by
  $D(\text{true} \,\|\, 2^{-\ell})$, as the proof of the lower bound shows.
:::

:::quiz Quick check
- q: 'Can a prefix code have codeword lengths 1, 2, 2, 3?'
  options: ['Yes, because the Kraft sum is 1', 'No, because the Kraft sum is 1.125', 'Yes, but only if it is not uniquely decodable', 'No, because two codewords have the same length']
  answer: B
  solution: |
    1. Kraft sum: $\tfrac12 + \tfrac14 + \tfrac14 + \tfrac18 = 1.125 > 1$.
    2. So no prefix code, and by McMillan no uniquely decodable code, has these lengths: answer **B**.
    3. D is false: equal lengths are fine (for example 1, 2, 2 is a valid set).
- q: 'Which codes are prefix codes? Select all that apply.'
  type: multi
  options: ['`{0, 10, 110, 111}`', '`{0, 01, 011}`', '`{00, 01, 10, 11}`', '`{1, 01, 001, 0001}`']
  answer: [A, C, D]
  solution: |
    1. A: no codeword begins with another; it is the tree in the lesson.
    2. B: `0` is a prefix of `01` and `011`, so it is not prefix (though it is uniquely decodable).
    3. C: all codewords have the same length and differ, so none is a prefix of another.
    4. D: each codeword ends at its first `1`, so none can extend another.
- q: 'For $p = (0.5, 0.3, 0.2)$, what is the expected length of a Huffman code?'
  options: ['1.5 bits', '1.485 bits', '1.7 bits', '2 bits']
  answer: A
  solution: |
    1. Merge 0.3 and 0.2 into 0.5, then merge with the other 0.5. Lengths: 1, 2, 2.
    2. $L = 0.5 + 0.3\cdot2 + 0.2\cdot2 = 1.5$ bits: answer **A**.
    3. B is the entropy (about 1.485), which no symbol code reaches here. C and D come from wrong trees.
- q: 'You Huffman-code blocks of $n$ i.i.d. symbols. Which bound on bits per symbol is guaranteed?'
  options: ['$H \le L_n/n < H + 1$', '$H \le L_n/n < H + 1/n$', '$L_n/n = H$ exactly', '$L_n/n < H$']
  answer: B
  solution: |
    1. The block has entropy $nH$, so its optimal code has $nH \le L_n < nH + 1$.
    2. Dividing by $n$: $H \le L_n/n < H + 1/n$: answer **B**.
    3. A is true but weaker than what is guaranteed. C needs dyadic probabilities. D violates the lower bound.
:::

## Exercises

:::exercise [easy] The Kraft sum
Write `kraft_sum(lengths)` returning $\sum 2^{-\ell_i}$ as an exact `Fraction`, and
`prefix_code_exists(lengths)` returning whether a prefix code with those lengths exists.

```python starter
from fractions import Fraction

def kraft_sum(lengths):
    pass

def prefix_code_exists(lengths):
    pass
```

```python tests
from fractions import Fraction
assert kraft_sum([1, 2, 3, 3]) == 1
assert kraft_sum([2, 2, 2, 3, 3]) == 1
assert kraft_sum([1, 2, 2, 3]) == Fraction(9, 8)
assert prefix_code_exists([1, 2, 3, 3]) and prefix_code_exists([2, 3, 3])
assert not prefix_code_exists([1, 1, 2]), "1/2 + 1/2 + 1/4 > 1"
```

:::solution
```python
from fractions import Fraction

def kraft_sum(lengths):
    return sum(Fraction(1, 2 ** l) for l in lengths)

def prefix_code_exists(lengths):
    return kraft_sum(lengths) <= 1
```
`Fraction` keeps the sum exact, so a sum of exactly 1 is never mistaken for $1.0000000001$. Lengths
$(2, 3, 3)$ have Kraft sum $\tfrac12$: a prefix code exists but wastes half the budget, so some
codeword could be shortened. An optimal code always has Kraft sum exactly 1.
:::
:::

:::exercise [easy] Testing the prefix property
Write `is_prefix_free(words)` returning `True` if no word in the list is a prefix of another (and no
word appears twice).

```python starter
def is_prefix_free(words):
    pass
```

```python tests
assert is_prefix_free(["0", "10", "110", "111"])
assert not is_prefix_free(["0", "01", "011"])
assert is_prefix_free(["00", "01", "10", "11"])
assert not is_prefix_free(["10", "0", "101"]), "10 is a prefix of 101"
assert not is_prefix_free(["1", "1"]), "a repeated word is not allowed"
assert is_prefix_free(["1"])
```

:::solution
```python
def is_prefix_free(words):
    w = sorted(words)
    return all(not w[i + 1].startswith(w[i]) for i in range(len(w) - 1))
```
In sorted (lexicographic) order, any word that has `u` as a prefix comes after `u`, and every word
between them also starts with `u`. So it is enough to compare neighbours: $O(m \log m)$ instead of
checking all $m^2$ pairs. A repeated word is its own prefix, so duplicates are caught too.
:::
:::

:::exercise [medium] The Shannon code
Write `shannon_lengths(p)` returning the list $\lceil \log_2 (1/p_i) \rceil$ and `expected_length(p,
lengths)`. Be careful with floating point: for $p_i = 1/8$, the length must be exactly 3.

```python starter
import math

def shannon_lengths(p):
    pass

def expected_length(p, lengths):
    pass
```

```python tests
import math
assert shannon_lengths([0.5, 0.25, 0.125, 0.125]) == [1, 2, 3, 3]
assert shannon_lengths([0.25, 0.25, 0.2, 0.15, 0.15]) == [2, 2, 3, 3, 3]
assert abs(expected_length([0.25, 0.25, 0.2, 0.15, 0.15], [2, 2, 3, 3, 3]) - 2.5) < 1e-12
for p in [[0.6, 0.3, 0.1], [0.9, 0.05, 0.05], [0.4, 0.2, 0.2, 0.1, 0.1]]:
    H = -sum(x * math.log2(x) for x in p)
    L = expected_length(p, shannon_lengths(p))
    assert H <= L < H + 1, "the Shannon code is within one bit of the entropy"
    assert sum(2 ** -l for l in shannon_lengths(p)) <= 1
```

:::hint
`math.log2(1/0.125)` is exactly 3.0, but for values like $1/0.1$ rounding can push a whole number to
$3.0000000000000004$. Compute `math.ceil(-math.log2(p) - 1e-12)` to be safe.
:::

:::solution
```python
import math

def shannon_lengths(p):
    return [math.ceil(-math.log2(x) - 1e-12) for x in p]

def expected_length(p, lengths):
    return sum(x * l for x, l in zip(p, lengths))
```
The tiny tolerance stops a value that should be a whole number from being rounded up by floating
point error. The tests confirm $H \le L < H + 1$ on three distributions. For $(0.9, 0.05, 0.05)$ the
Shannon code gives lengths $(1, 5, 5)$ with $L = 1.4$, while Huffman gives $(1, 2, 2)$ with $L = 1.1$:
within one bit is a guarantee, not a description of good performance.
:::
:::

:::exercise [medium] Huffman code lengths
Write `huffman_lengths(p)` returning a list of codeword lengths of a Huffman code for the
probability list `p` (with at least two entries).

```python starter
import heapq, itertools

def huffman_lengths(p):
    pass
```

```python tests
def L(p, ls): return sum(a * b for a, b in zip(p, ls))
assert huffman_lengths([0.5, 0.25, 0.125, 0.125]) == [1, 2, 3, 3]
assert abs(L([0.25, 0.25, 0.2, 0.15, 0.15], huffman_lengths([0.25, 0.25, 0.2, 0.15, 0.15])) - 2.3) < 1e-12
assert abs(L([0.4, 0.2, 0.2, 0.1, 0.1], huffman_lengths([0.4, 0.2, 0.2, 0.1, 0.1])) - 2.2) < 1e-12
assert huffman_lengths([0.7, 0.3]) == [1, 1]
p = [0.9 ** (3 - k) * 0.1 ** k for k in [0, 1, 1, 1, 2, 2, 2, 3]]
assert abs(L(p, huffman_lengths(p)) - 1.598) < 1e-9
assert sum(2 ** -l for l in huffman_lengths([0.3, 0.3, 0.2, 0.1, 0.05, 0.05])) == 1, "Huffman uses the whole Kraft budget"
```

:::hint
Keep a heap of `(weight, tiebreak, list_of_symbol_indices)`. Each time you merge two trees, every
symbol inside them moves one level deeper, so add 1 to each of their lengths.
:::

:::solution
```python
import heapq, itertools

def huffman_lengths(p):
    tie = itertools.count()
    heap = [(pi, next(tie), [i]) for i, pi in enumerate(p)]
    heapq.heapify(heap)
    lengths = [0] * len(p)
    while len(heap) > 1:
        p1, _, a = heapq.heappop(heap)
        p2, _, b = heapq.heappop(heap)
        for i in a + b:
            lengths[i] += 1
        heapq.heappush(heap, (p1 + p2, next(tie), a + b))
    return lengths
```
We never build the tree explicitly: a symbol's depth is the number of merges that include it. The
tie-breaking counter keeps `heapq` from comparing lists when two weights are equal. The tests check
expected lengths rather than exact lengths, because ties can legitimately give different (equally
optimal) trees. For blocks of three readings of the biased sensor, $L = 1.598$ bits per block, or
0.533 per reading.
:::
:::

:::exercise [hard] Canonical Huffman: encode and decode
Write `canonical_code(lengths)` (a dict symbol $\to$ length to a dict symbol $\to$ codeword, sorted
by length then symbol, as in the lesson), and `encode(msg, code)` and `decode(bits, code)` for strings
of symbols. Decoding must work bit by bit and raise `ValueError` if bits are left over.

```python starter
def canonical_code(lengths):
    pass

def encode(msg, code):
    pass

def decode(bits, code):
    pass
```

```python tests
code = canonical_code({"a": 2, "b": 2, "c": 2, "d": 3, "e": 3})
assert code == {"a": "00", "b": "01", "c": "10", "d": "110", "e": "111"}, code
c2 = canonical_code({"x": 1, "y": 3, "z": 2, "w": 3})
assert c2 == {"x": "0", "z": "10", "w": "110", "y": "111"}, c2
msg = "abcdeedcbaaab"
assert decode(encode(msg, code), code) == msg
assert encode("de", code) == "110111"
try:
    decode("11", code)
    assert False, "incomplete input should raise ValueError"
except ValueError:
    pass
```

:::hint
Walk through the symbols in (length, symbol) order keeping an integer `value`. For each symbol after
the first, set `value = (value + 1) << (new_length - previous_length)`, and write `value` in binary
padded to the symbol's length. For decoding, invert the dict and grow a buffer one bit at a time.
:::

:::solution
```python
def canonical_code(lengths):
    order = sorted(lengths, key=lambda s: (lengths[s], s))
    code, value, prev = {}, 0, lengths[order[0]]
    for i, s in enumerate(order):
        if i > 0:
            value = (value + 1) << (lengths[s] - prev)
        code[s] = format(value, f"0{lengths[s]}b")
        prev = lengths[s]
    return code

def encode(msg, code):
    return "".join(code[s] for s in msg)

def decode(bits, code):
    inverse = {cw: s for s, cw in code.items()}
    out, buf = [], ""
    for b in bits:
        buf += b
        if buf in inverse:
            out.append(inverse[buf])
            buf = ""
    if buf:
        raise ValueError("leftover bits: " + buf)
    return "".join(out)
```
The construction counts upward in binary, and appending zeros when the length grows moves to the
first codeword of the next length whose prefix has not been used: the Kraft proof in code. Because
only the lengths are needed, a compressed file can store 4 bits per symbol for its table instead of
the whole tree, which is what DEFLATE does. Decoding is safe because the code is prefix-free: the
first time the buffer matches a codeword, no longer codeword can match.
:::
:::

:::exercise [hard] Is this code uniquely decodable?
The **Sardinas–Patterson** algorithm decides unique decodability. Let $S_1$ be the set of non-empty
"dangling suffixes" $w$ with $aw = b$ for codewords $a \ne b$. Given $S_i$, let $S_{i+1}$ be the set of
non-empty $w$ such that $aw = s$ or $sw = a$ for some codeword $a$ and some $s \in S_i$. The code is
uniquely decodable **if and only if** no $S_i$ contains a codeword. Since all suffixes are suffixes of
codewords, only finitely many sets can occur, so you can stop once nothing new appears. Write
`uniquely_decodable(code)` for a list of codewords.

```python starter
def uniquely_decodable(code):
    pass
```

```python tests
assert uniquely_decodable(["0", "10", "110", "111"]), "prefix codes are uniquely decodable"
assert uniquely_decodable(["0", "01", "011"]), "a suffix code is uniquely decodable"
assert uniquely_decodable(["10", "00", "11", "110"])
assert not uniquely_decodable(["0", "01", "10"]), "010 = 0|10 = 01|0"
assert not uniquely_decodable(["1", "011", "01110", "1110", "10011"])
assert not uniquely_decodable(["01", "10", "0110"]), "0110 = 01|10"
assert not uniquely_decodable(["0", "0"]), "a repeated codeword is ambiguous"
assert uniquely_decodable(["0", "01", "11"])
```

:::hint
Write a helper `dangling(A, B)` returning `{b[len(a):] for a in A for b in B if b.startswith(a) and
len(b) > len(a)}`. Then $S_1$ = `dangling(C, C)` and $S_{i+1}$ = `dangling(C, S) | dangling(S, C)`.
Keep a set of every suffix seen so far and stop when a new $S$ adds nothing to it.
:::

:::solution
```python
def uniquely_decodable(code):
    C = set(code)
    if len(C) < len(code):
        return False                          # two symbols share a codeword
    def dangling(A, B):
        return {b[len(a):] for a in A for b in B if len(b) > len(a) and b.startswith(a)}
    S = dangling(C, C)
    seen = set()
    while S:
        if S & C:
            return False                      # a dangling suffix is itself a codeword
        if S <= seen:
            return True                       # nothing new can appear any more
        seen |= S
        S = dangling(C, S) | dangling(S, C)
    return True
```
*Why it works (sketch).* Imagine two different parsings of the same bit string advancing in step.
Whenever one parsing's codeword ends inside the other's, the leftover piece of the longer codeword is
a dangling suffix. The sets $S_i$ track every leftover piece that can arise. If a leftover piece is
itself a whole codeword, the two parsings can end together and the string is ambiguous; if no piece
ever is, they can never realign. For `{0, 01, 10}`: $S_1 = \{1\}$ (from 0 and 01), then
$S_2 \ni 0$ (from 1 followed by 10 = "10"), and `0` is a codeword: ambiguous, as `010` shows. For
`{0, 01, 011}` the suffixes are only `1`, `11` and nothing ever matches a codeword.
:::
:::

:::summary
- A **prefix code** (no codeword is the prefix of another) can be decoded instantly and is the same as a binary tree with symbols at the leaves. **Uniquely decodable** codes are more general but no better.
- **Kraft:** lengths $\ell_i$ of a prefix code exist iff $\sum 2^{-\ell_i} \le 1$. **McMillan:** uniquely decodable codes obey the same inequality.
- **Source coding theorem:** every uniquely decodable code has $L \ge H(X)$ (proof via Gibbs: $L - H = D(p\,\|\,2^{-\ell}/c) + \log_2(1/c)$), and Shannon lengths $\lceil\log_2 1/p\rceil$ give $L < H + 1$.
- Coding **blocks** of $n$ symbols gives $H \le L_n/n < H + 1/n$, so the cost per symbol tends to $H$.
- **AEP:** for long i.i.d. sequences, $-\frac1n\log_2 p(X^n) \to H$; about $2^{nH}$ typical sequences carry nearly all the probability, so $nH$ bits suffice.
- **Huffman's algorithm** repeatedly merges the two least likely trees; it is optimal among all symbol codes (exchange argument plus induction).
- Real formats send only codeword **lengths** and rebuild a **canonical code**; Huffman's weaknesses (up to 1 bit of overhead per symbol, exponential blocks) motivate arithmetic coding.
:::
