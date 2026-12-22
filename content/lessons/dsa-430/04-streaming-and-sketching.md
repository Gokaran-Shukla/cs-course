---
title: "Streaming and sketching"
minutes: 105
objectives:
  - "State the streaming model and explain why exact answers usually need linear memory"
  - "Implement and prove reservoir sampling and the Misra–Gries heavy-hitters algorithm"
  - "Build Count-Min and AMS sketches from pairwise and four-wise independent hashing, and prove their error bounds"
  - "Estimate the number of distinct elements with a k-minimum-values sketch"
  - "Use linearity of sketches to handle deletions and to merge summaries from many machines"
---

A network router forwards tens of millions of packets per second. The operator asks three
questions: which source addresses send the most traffic, roughly how many distinct addresses
were seen today, and is today's traffic distribution unusually skewed? The router has a few
megabytes of fast memory and sees each packet once, as it flies past. It cannot store the
stream, and it cannot even keep one counter per address: there are $2^{128}$ possible IPv6
addresses. Yet all three questions can be answered to within a percent or so using
**kilobytes**. This lesson shows how: by giving up exactness and determinism, and keeping a
small randomised summary, a **sketch**, whose error you can prove.

## The streaming model

A **data stream** is a sequence $a_1, a_2, \dots, a_m$ of items from a universe $[n] =
\{1, \dots, n\}$, read once, in order. A **streaming algorithm** processes each item as it
arrives using memory that is small compared with both $m$ and $n$, ideally
$O(\mathrm{polylog}(m, n))$ bits, and answers a query at the end (or at any time).

The **frequency** of item $i$ is $f_i = |\{t : a_t = i\}|$, so the stream defines a
**frequency vector** $f \in \mathbb{Z}^n$ with $\sum_i f_i = m$. Many questions are about its
**frequency moments**
$$F_p = \sum_i f_i^p,$$
where $F_0$ is the number of **distinct elements** (with $0^0 = 0$), $F_1 = m$ is the length,
and $F_2$, the **surprise number** or self-join size, measures skew: a database planner uses it
to estimate the size of a join. In the **cash-register** model items only arrive; in the
**turnstile** model each update is $(i, \pm c)$, so counts can also decrease.

Exact answers are hopeless in small space. For example, any deterministic algorithm that counts
distinct elements exactly must, after the first half of the stream, be able to tell for every
$i$ whether $i$ has appeared (a later arrival of $i$ changes the answer or not), so its memory
encodes an arbitrary subset of $[n]$: $n$ bits. Alon, Matias and Szegedy (1996), in the paper
that founded the field, proved that even *approximate* deterministic answers need linear space
for $F_0$ and $F_2$, so **both randomness and approximation are necessary**. The target is an
**$(\varepsilon, \delta)$-approximation**: an estimate within a factor $1 \pm \varepsilon$ (or
an additive $\varepsilon m$) of the truth with probability at least $1 - \delta$.

Our tools from math-420 and dsa-330: linearity of expectation, Markov and Chebyshev
inequalities, the **median trick** (the median of $O(\log(1/\delta))$ independent estimates,
each good with probability $2/3$, is good with probability $1 - \delta$ by a Chernoff bound), and
**$k$-wise independent hash families** (random polynomials of degree $k - 1$ over a prime
field).

## Sampling: the reservoir

The simplest summary is a uniform random sample. But how do you sample $k$ items uniformly from
a stream whose length you do not know in advance?

**Reservoir sampling** (Algorithm R, popularised by Vitter, 1985): keep the first $k$ items.
When item $t > k$ arrives, with probability $k/t$ replace a uniformly random slot of the
reservoir by it; otherwise discard it.

:::theorem Reservoir sampling is uniform
After $t \ge k$ items, every $k$-subset of the first $t$ positions is equally likely to be the
reservoir; in particular each position is in it with probability $k/t$.
:::

:::proof
We prove the single-position statement by induction on $t$ (the subset version is the same
argument with more bookkeeping). For $t = k$ it is certain. Suppose each of the first $t - 1$
positions is in the reservoir with probability $k/(t-1)$. Item $t$ enters with probability
$k/t$. An earlier item survives step $t$ unless item $t$ enters *and* picks its slot, which has
probability $\frac{k}{t}\cdot\frac1k = \frac1t$. So it is present with probability
$\frac{k}{t-1}\cdot\bigl(1 - \frac1t\bigr) = \frac{k}{t-1}\cdot\frac{t-1}{t} = \frac{k}{t}$.
$\blacksquare$
:::

```python run
import random
from collections import Counter

def reservoir(stream, k, rng):
    R = []
    for t, x in enumerate(stream, start=1):
        if t <= k:
            R.append(x)
        elif rng.random() < k / t:
            R[rng.randrange(k)] = x
    return R

rng = random.Random(0)
counts = Counter()
for trial in range(20000):
    counts.update(reservoir(range(10), 3, rng))
print("each of 10 items should appear in about 3/10 of 20000 samples = 6000:")
print(sorted(counts.items()))
```

Sampling answers many questions roughly, but not all: a sample of size $k$ almost always misses
an item that appears $m/1000$ times when $k \ll 1000$, and it says nothing reliable about the
number of distinct items. For those we need sketches designed for the question.

## Heavy hitters: Misra–Gries

The **heavy hitters** problem: report every item with $f_i > m/k$. There are fewer than $k$ of
them. The **Misra–Gries** algorithm (1982), a generalisation of Boyer and Moore's majority vote,
keeps at most $k$ (item, counter) pairs:

* if the arriving item $x$ has a counter, increment it;
* else if fewer than $k$ counters exist, create one for $x$ with value 1;
* else decrement **every** counter by 1, delete counters that reach 0, and discard $x$.

The estimate $\hat f_x$ is $x$'s counter, or 0 if it has none.

:::theorem Misra–Gries error bound
For every item $x$, $f_x - \frac{m}{k+1} \le \hat f_x \le f_x$.
:::

:::proof
Counters only increase on arrivals of their own item, so $\hat f_x \le f_x$. Each arrival of
$x$ that is not counted in $\hat f_x$ is lost in a **decrement step**: either $x$ itself was
discarded, or $x$'s counter was decremented. A decrement step reduces the total of all counters
by $k$ *and* discards one arrival, so it destroys $k + 1$ units of count, all coming from
distinct arrivals. At most $m$ units exist, so there are at most $m/(k+1)$ decrement steps, and
$x$ loses at most one unit in each. $\blacksquare$
:::

So every item with $f_x > m/(k+1)$ keeps a counter at the end. With $k$ counters we get a
candidate list that contains every heavy hitter; a second pass over the data (when one is
allowed) counts the candidates exactly and removes impostors. With $O(k \log n)$ bits of memory,
this is optimal for deterministic algorithms. The same summary also **merges**: two
Misra–Gries summaries of different streams can be added and trimmed back to $k$ counters with
the same guarantee for the combined stream (Agarwal and co-authors, 2012), so data centres can
summarise locally and combine.

:::example Misra–Gries by hand
**Problem.** Run Misra–Gries with $k = 2$ on the stream `a b a c a b d a`, then compare the
estimates with the bound.

**Plan.** Track the counters after each item.

**Solution.**

1. `a` → {a: 1}. `b` → {a: 1, b: 1}.
2. `a` → {a: 2, b: 1}.
3. `c`: no counter and no room. Decrement all: {a: 1}; `b` reaches 0 and is deleted; `c` is
   discarded.
4. `a` → {a: 2}. `b` → {a: 2, b: 1}.
5. `d`: decrement all: {a: 1}; `d` discarded.
6. `a` → {a: 2}.

Here $m = 8$, $\frac{m}{k+1} = 2.67$. True counts: $a: 4, b: 2, c: 1, d: 1$. Estimates: $a: 2,
b: 0, c: 0, d: 0$.

```python run
from collections import Counter

def misra_gries(stream, k):
    C = {}
    for x in stream:
        if x in C:
            C[x] += 1
        elif len(C) < k:
            C[x] = 1
        else:
            for y in list(C):
                C[y] -= 1
                if C[y] == 0:
                    del C[y]
    return C

stream = list("abacabda")
C, f = misra_gries(stream, 2), Counter(stream)
for x in sorted(f):
    print(x, "true", f[x], "estimate", C.get(x, 0), " lower bound", round(f[x] - len(stream) / 3, 2))
```

**Check.** Each estimate lies between $f_x - 2.67$ and $f_x$. There were exactly 2 decrement
steps, each destroying $k + 1 = 3$ units: the counters end at total $8 - 6 = 2$, as observed. No item
has $f_x > m/k = 4$ strictly, but `a`, with $f_a = 4 > m/(k+1)$, is guaranteed a counter, and
indeed kept one.
:::

## Count-Min: a linear sketch for point queries

Misra–Gries cannot handle deletions. A **linear sketch** stores $S f$ for a random matrix $S$
with few rows; updates $(i, c)$ just add $c$ times column $i$, so deletions, merges (add the
sketches) and differences of streams come for free.

The **Count-Min sketch** (Cormode and Muthukrishnan, 2005) is a $d \times w$ array of counters
$C$ and $d$ hash functions $h_1, \dots, h_d : [n] \to [w]$, each drawn from a **pairwise
independent** family (for $x \ne y$, $\Pr[h(x) = h(y)] \le 1/w$). An update $(i, c)$ adds $c$ to
$C[j, h_j(i)]$ for each row $j$. The point query answers
$$\hat f_i = \min_j C[j, h_j(i)].$$

:::theorem Count-Min guarantee
In the cash-register model (all $f_i \ge 0$), with $w = \lceil e/\varepsilon \rceil$ and $d =
\lceil \ln(1/\delta) \rceil$: always $\hat f_i \ge f_i$, and $\Pr[\hat f_i > f_i + \varepsilon
m] \le \delta$. The sketch uses $O(\varepsilon^{-1}\log(1/\delta))$ counters.
:::

:::proof
In row $j$, $C[j, h_j(i)] = f_i + X_j$ with $X_j = \sum_{i' \ne i,\, h_j(i') = h_j(i)} f_{i'}
\ge 0$, so every row overestimates and so does the minimum. By pairwise independence and
linearity of expectation, $\mathbb{E}[X_j] = \sum_{i' \ne i} f_{i'}\Pr[h_j(i') = h_j(i)] \le
m/w \le \varepsilon m/e$. Markov's inequality gives $\Pr[X_j > \varepsilon m] \le 1/e$. The rows
use independent hash functions, so the minimum is bad only if every row is bad: probability at
most $e^{-d} \le \delta$. $\blacksquare$
:::

The error is relative to $m$, which is excellent for heavy items and useless for rare ones: that
is the right trade-off for heavy hitters with deletions (find items with $f_i > m/k$ by keeping
candidates whose estimate exceeds the threshold). **Count-Sketch** (Charikar, Chen and
Farach-Colton, 2002) adds random signs and takes a median, giving error $\varepsilon\sqrt{F_2}$
instead of $\varepsilon m$, which is far smaller for skewed data.

```python run
import random
from collections import Counter

P = (1 << 61) - 1                                   # a Mersenne prime

class CountMin:
    def __init__(self, w, d, rng):
        self.w, self.d = w, d
        self.ab = [(rng.randrange(1, P), rng.randrange(P)) for _ in range(d)]
        self.C = [[0] * w for _ in range(d)]
    def _h(self, j, x):
        a, b = self.ab[j]
        return ((a * x + b) % P) % self.w           # pairwise independent (up to rounding)
    def update(self, x, c=1):
        for j in range(self.d):
            self.C[j][self._h(j, x)] += c
    def query(self, x):
        return min(self.C[j][self._h(j, x)] for j in range(self.d))

rng = random.Random(3)
stream = [int(rng.paretovariate(0.7)) for _ in range(30000)]   # a few heavy items...
stream += [rng.randrange(10**6) for _ in range(20000)]            # ...and a long tail
rng.shuffle(stream)
f = Counter(stream)
cm = CountMin(w=272, d=5, rng=rng)                               # eps = 0.01, delta = e^-5
for x in stream:
    cm.update(x)
m = len(stream)
errs = [cm.query(x) - f[x] for x in f]
print("never underestimates:", min(errs) >= 0)
print(f"largest error {max(errs)} vs eps*m = {0.01 * m:.0f};  counters used: {272 * 5} for {len(f)} distinct items")
for x, c in f.most_common(3):
    print(f"item {x}: true {c}, estimate {cm.query(x)}")
```

:::example Sizing a sketch
**Problem.** A router sees $m = 10^9$ packets a day and must estimate per-source counts within
$10^5$ packets, failing with probability at most $10^{-4}$ per query. How big is the Count-Min
sketch?

**Plan.** Translate into $\varepsilon$ and $\delta$ and apply the formulas.

**Solution.**

1. $\varepsilon m = 10^5$ gives $\varepsilon = 10^{-4}$, so $w = \lceil e \cdot 10^4 \rceil =
   27{,}183$.
2. $\delta = 10^{-4}$ gives $d = \lceil \ln 10^4 \rceil = \lceil 9.21 \rceil = 10$.
3. $271{,}830$ counters of 4 bytes: about 1.1 MB, independent of the number of distinct
   sources.

**Check.** One exact counter per possible IPv4 source would need $2^{32}$ counters, 16 GB. If
queries are made for a million sources, a union bound says about $10^6 \cdot 10^{-4} = 100$
of them may exceed the error; for a guarantee on *all* of them simultaneously set $\delta =
10^{-10}$, which only raises $d$ to 24.
:::

## Estimating $F_2$: the AMS sketch

Alon, Matias and Szegedy's estimator for the second moment is a beautiful use of random signs.
Pick a hash function $s : [n] \to \{-1, +1\}$ from a **four-wise independent** family and
maintain the single number
$$Z = \sum_i s(i) f_i,$$
by adding $s(a_t)$ for each arriving item. Then estimate $F_2$ by $Z^2$.

:::theorem The AMS estimator
$\mathbb{E}[Z^2] = F_2$ and $\mathrm{Var}[Z^2] \le 2F_2^2$. Averaging $t = \lceil 6/\varepsilon^2
\rceil$ independent copies gives a value within $(1 \pm \varepsilon)F_2$ with probability at least
$\tfrac23$; the median of $O(\log(1/\delta))$ such averages succeeds with probability $1 -
\delta$.
:::

:::proof
Expand: $Z^2 = \sum_i f_i^2 s(i)^2 + \sum_{i \ne j} f_i f_j s(i)s(j)$. Since $s(i)^2 = 1$ and,
by pairwise independence, $\mathbb{E}[s(i)s(j)] = \mathbb{E}[s(i)]\mathbb{E}[s(j)] = 0$ for $i
\ne j$, we get $\mathbb{E}[Z^2] = F_2$.

For the variance, expand $Z^4 = \sum_{i,j,k,l} f_if_jf_kf_l\, s(i)s(j)s(k)s(l)$. By four-wise
independence the expectation of a term is zero unless every index appears an even number of
times: either all four equal ($\sum_i f_i^4$) or two distinct pairs, which can be arranged in
$\binom42 = 6$ ways ($6\sum_{i<j} f_i^2 f_j^2$). So
$$\mathrm{Var}[Z^2] = \mathbb{E}[Z^4] - F_2^2 = \sum_i f_i^4 + 6\sum_{i<j}f_i^2f_j^2 -
\Bigl(\sum_i f_i^4 + 2\sum_{i<j}f_i^2f_j^2\Bigr) = 4\sum_{i<j}f_i^2f_j^2 \le 2F_2^2.$$
The average $Y$ of $t$ independent copies has variance at most $2F_2^2/t \le
\varepsilon^2F_2^2/3$, and Chebyshev gives $\Pr[|Y - F_2| > \varepsilon F_2] \le
\frac{\varepsilon^2F_2^2/3}{\varepsilon^2F_2^2} = \frac13$. The median trick finishes it.
$\blacksquare$
:::

The space is $O(\varepsilon^{-2}\log(1/\delta))$ counters plus the hash seeds: independent of
$n$ and only logarithmic in $m$. A four-wise independent sign can be built from a random cubic
polynomial over $\mathbb{Z}_p$, taking one bit of its value (the bias is at most $1/p$, negligible
for $p = 2^{61} - 1$). The sketch is linear, so it handles deletions, and $Z$ for the difference
of two streams estimates $\|f - g\|_2^2$: how different two traffic patterns are.

```python run
import random, statistics
from collections import Counter

P = (1 << 61) - 1

def make_sign(rng):
    c = [rng.randrange(P) for _ in range(4)]       # random cubic: four-wise independent
    return lambda x: 1 if (((c[0] * x + c[1]) * x + c[2]) * x + c[3]) % P & 1 else -1

def ams_f2(stream, groups, per_group, rng):
    signs = [[make_sign(rng) for _ in range(per_group)] for _ in range(groups)]
    Z = [[0] * per_group for _ in range(groups)]
    for x in stream:
        for g in range(groups):
            for r in range(per_group):
                Z[g][r] += signs[g][r](x)
    return statistics.median(sum(z * z for z in row) / per_group for row in Z)

rng = random.Random(7)
stream = [int(rng.paretovariate(1.3)) for _ in range(5000)]
F2 = sum(c * c for c in Counter(stream).values())
est = ams_f2(stream, groups=5, per_group=24, rng=rng)
print(f"true F2 = {F2},  AMS estimate = {est:.0f},  relative error = {abs(est - F2) / F2:.3f}")
```

## Counting distinct elements

For $F_0$, hash each item to a uniform real $h(x) \in (0, 1)$ (in practice, 64 random bits).
Equal items get equal hashes, so the set of hash values seen has $F_0$ distinct, uniformly
random numbers; the more of them there are, the smaller the smallest ones. The **$k$-minimum
values** (KMV) sketch, due in this form to Bar-Yossef and co-authors (2002), keeps the $k$
smallest distinct hash values and estimates
$$\hat F_0 = \frac{k - 1}{v_{(k)}},$$
where $v_{(k)}$ is the $k$-th smallest. (If fewer than $k$ distinct values arrive, the answer is
exact: their count.)

Why does it work? For $D$ uniform points in $(0, 1)$, the $k$-th smallest is about $k/D$, so
$k/v_{(k)} \approx D$; the $k - 1$ in place of $k$ makes the estimate exactly unbiased (a property
of the beta distribution). Its relative standard error is about $1/\sqrt{k - 2}$, so $k = 1{,}000$
counters give about 3% error, whatever $F_0$ is. The cleanest rigorous form of the analysis
(math-420, Chebyshev again): $\hat F_0 > (1 + \varepsilon)D$ requires at least $k$ of the $D$
hashes to fall below $\frac{k}{(1+\varepsilon)D}$, a count whose mean is $\frac{k}{1+\varepsilon}$
and whose variance is at most that, so the probability is $O\bigl(1/(\varepsilon^2 k)\bigr)$; the
other side is symmetric. With $k = O(1/\varepsilon^2)$ and the median trick you get an $(\varepsilon,
\delta)$-approximation.

The famous practical descendant is **HyperLogLog** (Flajolet, Fusy, Gandouet and Meunier, 2007):
it stores, for each of $m$ buckets, only the maximum number of leading zeros of the hashes in the
bucket, about 6 bits per bucket, with standard error about $1.04/\sqrt{m}$. Twelve kilobytes count
billions of distinct items within 1%, and the sketch merges by taking maxima. Kane, Nelson and
Woodruff (2010) found an algorithm with optimal space $O(\varepsilon^{-2} + \log n)$ bits.

```python run
import hashlib, heapq, random

def h01(x, seed=0):
    d = hashlib.blake2b(f"{seed}:{x}".encode(), digest_size=8).digest()
    return (int.from_bytes(d, "big") + 0.5) / 2**64

def kmv(stream, k, seed=0):
    heap, members = [], set()           # max-heap (negated) of the k smallest hash values
    for x in stream:
        v = h01(x, seed)
        if v in members:
            continue
        if len(heap) < k:
            heapq.heappush(heap, -v); members.add(v)
        elif v < -heap[0]:
            members.discard(-heapq.heappushpop(heap, -v)); members.add(v)
    return len(heap) if len(heap) < k else (k - 1) / (-heap[0])

rng = random.Random(5)
for D in [500, 20000, 200000]:
    stream = [rng.randrange(D) for _ in range(3 * D)]
    true = len(set(stream))
    est = kmv(stream, k=400)
    print(f"distinct {true:7d}  estimate {est:9.0f}  error {abs(est - true) / true:.3f}")
```

:::aside Going deeper: lower bounds through communication
Why do $F_0$ and $F_2$ need randomness, and why does $F_p$ for $p > 2$ need polynomial space
$n^{1 - 2/p}$? Streaming lower bounds come from **communication complexity**: split the stream
between Alice (first half) and Bob (second half); Alice can send Bob the algorithm's memory, so
memory is at least the number of bits any one-way protocol needs. The *Index* and *Set
Disjointness* problems, which need $\Omega(n)$ bits even with randomness, encode exact counting,
high moments and many graph problems. Muthukrishnan's survey *Data Streams: Algorithms and
Applications* and Cormode and Yi's *Small Summaries for Big Data* are the standard references.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Using Python's built-in `hash` as a random hash function.** It is not random (small
   integers hash to themselves), and for strings it changes between runs. Use a seeded family:
   $((ax + b) \bmod p) \bmod w$ with random $a, b$, or a cryptographic hash with a seed.
2. **Too little independence.** Count-Min needs pairwise independence, AMS needs *four-wise*
   independence of the signs for the variance bound; a pairwise family makes the mean right but
   the variance uncontrolled.
3. **Sharing hash functions between rows or copies.** The $e^{-d}$ and median-trick arguments
   need *independent* rows; reusing one hash function across rows gives $d$ copies of the same
   error.
4. **Reading Count-Min's guarantee as relative error.** It is additive, $\varepsilon m$; an
   item seen 10 times in a stream of $10^9$ may be estimated at $10^5$.
5. **Counting repeated hash values twice in KMV.** The sketch keeps the $k$ smallest *distinct*
   values; inserting a repeated item's hash again shrinks $v_{(k)}$ and inflates the estimate.
6. **Forgetting that Misra–Gries counters are lower bounds.** A counter of 0 does not mean the
   item never appeared; it means it appeared at most $m/(k+1)$ times.
:::

:::quiz Quick check
- q: "Reservoir sampling with $k = 5$ has seen 100 items. With what probability does item 101 enter the reservoir?"
  options: ["$5/101$", "$1/101$", "$5/100$", "$1/5$"]
  answer: A
  solution: |
    1. Item $t$ enters with probability $k/t$.
    2. Here $k = 5$, $t = 101$: **A**.
    3. B is the probability that a given *earlier* item is evicted at this step; C uses the wrong $t$; D is the probability of choosing a particular slot.
- q: "Misra–Gries with $k = 9$ counters processes $m = 1000$ items. An item's counter at the end is 0. What can you say about its true frequency?"
  options: ["It is at most 100", "It is 0", "It is at most 111", "Nothing"]
  answer: A
  solution: |
    1. The bound says $f_x - m/(k+1) \le \hat f_x$, so $f_x \le \hat f_x + m/(k+1) = 0 + 1000/10 = 100$: **A**.
    2. B confuses a lower-bound estimate with the truth; C uses $m/k$; D ignores the theorem.
- q: "A Count-Min sketch should have additive error at most $0.001\\,m$ with failure probability $0.01$. Which dimensions does the theorem give?"
  options: ["width 2719, depth 5", "width 1000, depth 100", "width 2719, depth 100", "width 5, depth 2719"]
  answer: A
  solution: |
    1. $w = \\lceil e/\\varepsilon \\rceil = \\lceil 2718.28 \\rceil = 2719$.
    2. $d = \\lceil \\ln(1/\\delta) \\rceil = \\lceil \\ln 100 \\rceil = \\lceil 4.61 \\rceil = 5$: **A**.
    3. B forgets the factor $e$ and uses $1/\\delta$ rows; C uses $1/\\delta$ rows; D swaps width and depth.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["The AMS estimator $Z^2$ is an unbiased estimate of $F_2$", "Count-Min can process deletions as long as final frequencies are non-negative", "Exact deterministic distinct counting is possible in $O(\\log n)$ bits", "KMV's relative error depends on $k$, not on the number of distinct items"]
  answer: [A, B, D]
  solution: |
    1. A: $\\mathbb{E}[Z^2] = F_2$ by pairwise independence of the signs.
    2. B: Count-Min is linear; its overestimate proof needs only non-negative final frequencies.
    3. C is false: exact counting needs $\\Omega(n)$ bits.
    4. D: the standard error is about $1/\\sqrt{k-2}$ regardless of $F_0$.
    5. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Reservoir sampling
Write `reservoir(stream, k, rng)` returning a list of `min(k, length)` items sampled uniformly
without replacement from the iterable `stream`, using `rng.random()` and `rng.randrange()`.

```python starter
def reservoir(stream, k, rng):
    # your code here
    pass
```

```python tests
import random
from collections import Counter
r = random.Random(0)
assert sorted(reservoir(range(3), 5, r)) == [0, 1, 2], "short stream: keep everything"
s = reservoir(range(100), 10, r)
assert len(s) == 10 and len(set(s)) == 10 and set(s) <= set(range(100))
cnt = Counter()
for _ in range(6000):
    cnt.update(reservoir(iter(range(12)), 4, r))
for x in range(12):
    assert abs(cnt[x] / 6000 - 4 / 12) < 0.03, f"item {x} sampled with frequency {cnt[x] / 6000:.3f}"
```

:::solution
```python
def reservoir(stream, k, rng):
    R = []
    for t, x in enumerate(stream, start=1):
        if t <= k:
            R.append(x)
        elif rng.random() < k / t:
            R[rng.randrange(k)] = x
    return R
```
`enumerate(..., start=1)` gives the item's position $t$. The proof in the lesson shows each
position survives with probability $k/t$. The tests check the frequency $4/12$ empirically, with
a tolerance of about four standard deviations.
:::
:::

:::exercise [easy] Misra–Gries
Write `misra_gries(stream, k)` returning the dictionary of at most `k` counters.

```python starter
def misra_gries(stream, k):
    # your code here
    pass
```

```python tests
import random
from collections import Counter
assert misra_gries("abacabda", 2) == {"a": 2}
r = random.Random(1)
for _ in range(60):
    k = r.randint(1, 6)
    stream = [min(int(r.paretovariate(1.0)), 30) for _ in range(r.randint(1, 300))]
    C, f, m = misra_gries(stream, k), Counter(stream), len(stream)
    assert len(C) <= k
    for x in f:
        assert f[x] - m / (k + 1) <= C.get(x, 0) <= f[x], (x, f[x], C.get(x, 0))
```

:::solution
```python
def misra_gries(stream, k):
    C = {}
    for x in stream:
        if x in C:
            C[x] += 1
        elif len(C) < k:
            C[x] = 1
        else:
            for y in list(C):
                C[y] -= 1
                if C[y] == 0:
                    del C[y]
    return C
```
`list(C)` copies the keys so we can delete while iterating. A decrement step costs $O(k)$, but
there are at most $m/(k+1)$ of them, so the total time is $O(m)$ dictionary operations: amortised
$O(1)$ per item.
:::
:::

:::exercise [medium] Exact heavy hitters in two passes
Write `heavy_hitters(stream, k)` returning the sorted list of items with $f_x > m/k$ exactly.
You may read the list `stream` twice, but use at most $k$ counters in the first pass (Misra–Gries
with $k$ counters) and count only the candidates in the second.

```python starter
def heavy_hitters(stream, k):
    # your code here
    pass
```

```python tests
import random
from collections import Counter
r = random.Random(2)
for _ in range(100):
    k = r.randint(1, 6)
    stream = [min(int(r.paretovariate(0.8)), 15) for _ in range(r.randint(1, 200))]
    f, m = Counter(stream), len(stream)
    assert heavy_hitters(stream, k) == sorted(x for x in f if f[x] > m / k), (stream, k)
assert heavy_hitters([1, 1, 2], 1) == [], "nothing exceeds all of the stream"
```

:::hint
Every item with $f_x > m/k > m/(k+1)$ keeps a counter, by the theorem. So the candidates are the
keys left after Misra–Gries. Count them exactly in a second pass and filter.
:::

:::solution
```python
from collections import Counter

def misra_gries(stream, k):
    C = {}
    for x in stream:
        if x in C:
            C[x] += 1
        elif len(C) < k:
            C[x] = 1
        else:
            for y in list(C):
                C[y] -= 1
                if C[y] == 0:
                    del C[y]
    return C

def heavy_hitters(stream, k):
    candidates = set(misra_gries(stream, k))
    exact = Counter(x for x in stream if x in candidates)
    m = len(stream)
    return sorted(x for x in candidates if exact[x] > m / k)
```
Any item with $f_x > m/k$ has estimate $\hat f_x \ge f_x - m/(k+1) > 0$, so it is a candidate.
False candidates (items whose counter survived by luck) are removed by the exact second count.
Total memory is $O(k)$ counters in both passes.
:::
:::

:::exercise [medium] Count-Min sketch
Write a class `CountMin(eps, delta, seed)` with methods `update(x, c=1)` and `query(x)` for
integer items, using $w = \lceil e/\varepsilon\rceil$, $d = \lceil\ln(1/\delta)\rceil$ and
hash functions $((a x + b) \bmod p) \bmod w$ with $p = 2^{61} - 1$ and $a, b$ drawn from
`random.Random(seed)`. Store `w` and `d` as attributes.

```python starter
import math, random

class CountMin:
    def __init__(self, eps, delta, seed=0):
        pass
    def update(self, x, c=1):
        pass
    def query(self, x):
        pass
```

```python tests
import random, math
from collections import Counter
cm = CountMin(0.01, 0.01, seed=1)
assert (cm.w, cm.d) == (272, 5)
r = random.Random(4)
stream = [int(r.paretovariate(1.2)) for _ in range(20000)]
for x in stream:
    cm.update(x)
f, m = Counter(stream), len(stream)
errs = [cm.query(x) - f[x] for x in f]
assert min(errs) >= 0, "Count-Min never underestimates"
bad = sum(e > 0.01 * m for e in errs)
assert bad <= 0.05 * len(f) + 1, f"{bad} of {len(f)} items exceed eps*m"
cm2 = CountMin(0.01, 0.01, seed=1)
for x in [5, 5, 5, 9]:
    cm2.update(x)
cm2.update(5, -2)
assert cm2.query(5) >= 1 and cm2.query(9) >= 1, "deletions are just negative updates"
```

:::hint
Keep a list of $d$ pairs $(a, b)$ and a $d \times w$ list of lists. `update` adds `c` to one
counter per row; `query` takes the minimum over rows.
:::

:::solution
```python
import math, random

class CountMin:
    P = (1 << 61) - 1

    def __init__(self, eps, delta, seed=0):
        rng = random.Random(seed)
        self.w = math.ceil(math.e / eps)
        self.d = math.ceil(math.log(1 / delta))
        self.ab = [(rng.randrange(1, self.P), rng.randrange(self.P)) for _ in range(self.d)]
        self.C = [[0] * self.w for _ in range(self.d)]

    def _h(self, j, x):
        a, b = self.ab[j]
        return ((a * x + b) % self.P) % self.w

    def update(self, x, c=1):
        for j in range(self.d):
            self.C[j][self._h(j, x)] += c

    def query(self, x):
        return min(self.C[j][self._h(j, x)] for j in range(self.d))
```
With $\delta = 0.01$, each query fails with probability at most 1%, so a few items out of
hundreds may exceed $\varepsilon m$; the test allows 5%. The final `mod w` makes the family only
approximately pairwise independent (collision probability at most about $1/w + 1/p$), which is
negligible here.
:::
:::

:::exercise [hard] The AMS sketch
Write `ams_f2(stream, groups, per_group, seed)` that estimates $F_2$ of a stream of integers by
the median over `groups` of the mean over `per_group` of $Z^2$, with four-wise independent signs
from random cubic polynomials mod $p = 2^{61}-1$ (sign = lowest bit of the value). Draw all
coefficients from `random.Random(seed)`. Then explain why pairwise independent signs would not
be enough for the variance bound.

```python starter
import random, statistics

def ams_f2(stream, groups, per_group, seed=0):
    # your code here
    pass
```

```python tests
import random
from collections import Counter
r = random.Random(9)
for trial in range(3):
    stream = [int(r.paretovariate(1.5)) for _ in range(3000)] + [r.randrange(500) for _ in range(1000)]
    F2 = sum(c * c for c in Counter(stream).values())
    est = ams_f2(stream, groups=7, per_group=40, seed=trial)
    assert abs(est - F2) / F2 < 0.35, f"estimate {est} vs F2 {F2}"
assert ams_f2([], 3, 3) == 0
```

:::hint
For speed, count frequencies first with a `Counter` (allowed here because $Z$ is linear: $Z =
\sum_i s(i) f_i$), then compute each $Z$ as a sum over distinct items. In a true stream you would
add $s(a_t)$ item by item, with the same result.
:::

:::solution
```python
import random, statistics
from collections import Counter

def ams_f2(stream, groups, per_group, seed=0):
    P = (1 << 61) - 1
    rng = random.Random(seed)
    f = Counter(stream)
    means = []
    for g in range(groups):
        total = 0
        for r in range(per_group):
            c0, c1, c2, c3 = (rng.randrange(P) for _ in range(4))
            Z = 0
            for x, fx in f.items():
                v = (((c0 * x + c1) * x + c2) * x + c3) % P
                Z += fx if v & 1 else -fx
            total += Z * Z
        means.append(total / per_group)
    return statistics.median(means) if means else 0
```
Grouping by item is equivalent to streaming because $Z$ is a linear function of $f$. With 40
copies per group the mean has relative standard deviation at most $\sqrt{2/40} \approx 0.22$,
and the median of 7 groups is much more reliable than any one group.

*Why four-wise.* The variance computation needs $\mathbb{E}[s(i)s(j)s(k)s(l)] = 0$ whenever
some index appears an odd number of times, for four *distinct* or partly repeated indices. With
only pairwise independence, products of three or four signs can be correlated; for example
$s(i)s(j)s(k)s(l)$ could equal 1 for many quadruples, adding cross terms that make
$\mathbb{E}[Z^4]$, and so the variance, as large as $F_2^2$ times a factor growing with $n$.
The mean would still be right; the concentration would not.
:::
:::

:::exercise [hard] Distinct elements with KMV
Write `kmv_estimate(stream, k, seed=0)` that keeps the $k$ smallest *distinct* hash values
(hash with `blake2b` of `f"{seed}:{x}"` mapped to $(0, 1)$ as in the lesson) in memory $O(k)$
and returns $(k - 1)/v_{(k)}$, or the exact count if fewer than $k$ distinct values appear.

```python starter
import hashlib, heapq

def kmv_estimate(stream, k, seed=0):
    # your code here
    pass
```

```python tests
import random
r = random.Random(17)
assert kmv_estimate([1, 2, 2, 3, 3, 3], 10) == 3, "exact when fewer than k distinct"
for D in [3000, 30000]:
    stream = [r.randrange(D) for _ in range(2 * D)]
    true = len(set(stream))
    errs = [abs(kmv_estimate(stream, 300, seed) - true) / true for seed in range(4)]
    assert max(errs) < 0.25, errs
    assert sum(errs) / len(errs) < 0.12, errs
dup = list(range(1000)) * 5
assert abs(kmv_estimate(dup, 200) - kmv_estimate(list(range(1000)), 200)) < 1e-9, "repeats must not change the sketch"
```

:::hint
Keep a max-heap of the $k$ smallest values (store negatives in `heapq`) and a set of the values
in it, so a repeated item is recognised and skipped. A new value enters only if it is smaller
than the current $k$-th smallest.
:::

:::solution
```python
import hashlib, heapq

def kmv_estimate(stream, k, seed=0):
    def h(x):
        d = hashlib.blake2b(f"{seed}:{x}".encode(), digest_size=8).digest()
        return (int.from_bytes(d, "big") + 0.5) / 2**64
    heap, members = [], set()
    for x in stream:
        v = h(x)
        if v in members:
            continue
        if len(heap) < k:
            heapq.heappush(heap, -v)
            members.add(v)
        elif v < -heap[0]:
            out = -heapq.heappushpop(heap, -v)
            members.discard(out)
            members.add(v)
    if len(heap) < k:
        return len(heap)
    return (k - 1) / (-heap[0])
```
The sketch depends only on the *set* of items, which is why duplicates change nothing and why two
KMV sketches with the same seed merge exactly: keep the $k$ smallest of their union. With $k =
300$ the relative standard error is about $1/\sqrt{298} \approx 0.058$, so the 25% tolerance is
over four standard deviations. Each item costs $O(\log k)$; memory is $O(k)$ whatever the stream
length.
:::
:::

:::summary
- Streaming algorithms see each item once and keep memory polylogarithmic in the stream; exact or deterministic answers for distinct counts or $F_2$ need linear space, so we accept $(\varepsilon, \delta)$-approximations.
- Reservoir sampling keeps a uniform sample of size $k$ from a stream of unknown length: item $t$ enters with probability $k/t$.
- Misra–Gries with $k$ counters underestimates each frequency by at most $m/(k+1)$, so every item with $f_x > m/k$ survives; a second pass makes heavy hitters exact.
- Count-Min uses $O(\varepsilon^{-1}\log\delta^{-1})$ counters and pairwise independent hashing to give point estimates with additive error $\varepsilon m$; it is linear, so it handles deletions and merges.
- AMS estimates $F_2$ with four-wise independent random signs: unbiased, variance at most $2F_2^2$, then averaging and the median trick.
- KMV (and its practical cousin HyperLogLog) estimates the number of distinct elements from the $k$ smallest hash values, with relative error about $1/\sqrt k$.
:::
