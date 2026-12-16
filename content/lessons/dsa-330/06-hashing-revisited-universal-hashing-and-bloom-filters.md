---
title: "Hashing revisited: universal hashing and Bloom filters"
minutes: 90
objectives:
  - "Explain why any fixed hash function can be attacked, and define universal families of hash functions"
  - "Prove that the Carter-Wegman family is universal and bound expected chain lengths"
  - "Build a static perfect hash table with the two-level FKS scheme"
  - "Design Bloom filters and count-min sketches, deriving their error rates and optimal parameters"
---

In December 2011, at the Chaos Communication Congress in Berlin, Alexander Klink and Julian
Wälde showed that they could freeze a web server with a single HTTP request. The request
carried a form with a hundred thousand fields whose names had been chosen to land in the
same slot of the server's hash table. Every insertion walked the whole chain, so the server
did $\Theta(n^2)$ work, minutes of CPU time, for one cheap request. PHP, Java, Python,
Ruby and ASP.NET were all vulnerable. The fix that spread through every major language was
not a better fixed hash function: no fixed function can be safe, as you will prove. The fix
was to **choose the hash function at random** when the program starts. This lesson gives the
theory behind that fix, **universal hashing**, and then follows hashing into two places
where it trades a little accuracy for a lot of memory: **Bloom filters**, which answer "have
I seen this before?" in about ten bits per item, and **sketches**, which count a stream of
millions of items in a few kilobytes.

## No fixed hash function is safe

Recall from dsa-230 lesson 4 that a hash table with **separate chaining** stores $n$ keys
in $m$ buckets, key $x$ going to bucket $h(x)$, and that operations cost $O(1 + \text{chain
length})$. If $h$ spreads keys evenly, chains have length about $n/m$.

But "spreads evenly" depends on the keys. Fix any hash function $h$ from a universe $U$ of
possible keys to $\{0, \dots, m-1\}$. If $|U| > (n-1)m$, then by the **pigeonhole
principle** some bucket receives at least $n$ keys of $U$. An adversary who knows $h$ simply
inserts those $n$ keys, and every operation costs $\Theta(n)$.

Python's integers make this easy to see, because `hash(i) == i` for small non-negative
integers. A table using `hash(key) % m` is defeated by multiples of $m$:

```python run
def chain_lengths(keys, m, h):
    buckets = [0] * m
    for k in keys:
        buckets[h(k) % m] += 1
    return max(buckets)

m = 1024
honest = list(range(10_000))                      # ordinary keys
attack = [i * m for i in range(10_000)]           # chosen by someone who knows h
print("hash(12345) =", hash(12345))
print("longest chain, ordinary keys:", chain_lengths(honest, m, hash))
print("longest chain, attack keys:  ", chain_lengths(attack, m, hash))
```

With the attack keys every one of the 10,000 keys lands in bucket 0. Python itself is safe
here only because its `dict` scrambles the hash bits before using them, and because, since
Python 3.3, the hashes of strings and bytes (what attackers usually control, such as form
fields) are computed with a **secret random key** chosen when the interpreter starts (the
keyed function SipHash, described in PEP 456). Run `hash("hello")` in two different Python
processes and you will see two different numbers.

## Universal hashing

The cure is to pick $h$ at random, *after* the adversary has chosen the keys, from a
**family** $\mathcal{H}$ of functions. We need the family to make collisions rare for every
fixed pair of keys.

:::definition Universal family
A family $\mathcal{H}$ of functions from $U$ to $\{0, 1, \dots, m-1\}$ is **universal** if
for every pair of distinct keys $x \ne y$ in $U$,
$$\Pr_{h \in \mathcal{H}}\big[h(x) = h(y)\big] \le \frac1m,$$
where $h$ is chosen uniformly at random from $\mathcal{H}$.
:::

That is the collision probability a truly random function would have, but it asks only
about *pairs*, which is all a chaining analysis needs.

:::theorem Expected chain length
Store $n$ keys in a chained table of size $m$ with $h$ chosen from a universal family. For
any key $x$, the expected number of *other* stored keys in $x$'s bucket is at most
$(n-1)/m$ if $x$ is stored, and at most $n/m$ otherwise. So with $m \ge n$, every operation
takes expected $O(1)$ time, for every set of keys.
:::

:::proof
For each stored key $y \ne x$ let $I_y$ be 1 if $h(y) = h(x)$ and 0 otherwise. The number
of other keys in $x$'s bucket is $\sum_y I_y$, and by linearity of expectation (math-222
lesson 3) its expectation is $\sum_y \Pr[h(y) = h(x)] \le (\text{number of such } y)/m$.
There are $n - 1$ such keys if $x$ is stored and $n$ otherwise.
:::

Note what is random and what is not: the keys are arbitrary, even chosen by an adversary,
and the expectation is over the choice of $h$ only. The adversary would have to know $h$
to beat it, which is why the choice must be secret.

**A universal family.** Larry Carter and Mark Wegman gave the classic construction in 1979.
Choose a prime $p$ larger than every key, so keys are numbers in $\{0, \dots, p-1\}$. For
$a \in \{1, \dots, p-1\}$ and $b \in \{0, \dots, p-1\}$ let
$$h_{a,b}(x) = \big((ax + b) \bmod p\big) \bmod m.$$

:::theorem The Carter-Wegman family is universal
The family $\{h_{a,b}\}$, with $a$ and $b$ chosen uniformly and independently as above, is
universal.
:::

:::proof
Fix keys $x \ne y$ and write $r = (ax + b) \bmod p$ and $s = (ay + b) \bmod p$. First,
$r \ne s$: $r - s \equiv a(x - y) \pmod p$, and neither $a$ nor $x - y$ is divisible by
the prime $p$. Second, the map $(a, b) \mapsto (r, s)$ is a bijection from the $p(p-1)$
choices of $(a, b)$ to the $p(p-1)$ pairs with $r \ne s$: given $(r, s)$ we recover
$a \equiv (r - s)(x - y)^{-1}$ and $b \equiv r - ax \pmod p$, using that $x - y$ has an
inverse modulo a prime. So $(r, s)$ is uniformly distributed over pairs of distinct values.

$x$ and $y$ collide exactly when $r \equiv s \pmod m$. For a fixed $r$, the values
$s \ne r$ in $\{0, \dots, p-1\}$ with $s \equiv r \pmod m$ number at most
$\lceil p/m \rceil - 1 \le (p - 1)/m$. So the collision probability is at most
$\frac{(p-1)/m}{p-1} = \frac1m$.
:::

```python run
import random

P = (1 << 61) - 1                 # a Mersenne prime, larger than any 60-bit key

def random_hash(m, rng=random):
    a = rng.randrange(1, P)
    b = rng.randrange(0, P)
    return lambda x: ((a * x + b) % P) % m

def chain_lengths(keys, m, h):
    buckets = [0] * m
    for k in keys:
        buckets[h(k)] += 1
    return max(buckets)

m = 1024
attack = [i * m for i in range(10_000)]
rng = random.Random(2024)
for trial in range(3):
    h = random_hash(m, rng)
    print("random h, longest chain on attack keys:", chain_lengths(attack, m, h))
```

The attack keys now behave like any other keys: about $10{,}000/1024 \approx 10$ per bucket
on average, with a longest chain of about a dozen. In practice, faster families are
used, such as **multiply-shift** hashing (Dietzfelbinger and others, 1997), which computes
$(a x \bmod 2^w) \gg (w - \ell)$ with one multiplication and one shift for a table of
$2^\ell$ buckets and is universal up to a factor of 2.

:::example Universality, checked exhaustively
**Problem.** For $p = 7$ and $m = 4$, check by brute force that the Carter-Wegman family is
universal on $U = \{0, \dots, 6\}$, and that the family $\{x \mapsto (ax \bmod 7) \bmod 4\}$
*without* $b$ is not.

**Plan.** For each pair $x \ne y$, count the functions under which they collide and divide
by the size of the family. Report the worst pair.

**Solution.**

```python run
from fractions import Fraction
from itertools import combinations

p, m = 7, 4
U = range(p)
with_b = [(a, b) for a in range(1, p) for b in range(p)]
without_b = [(a, 0) for a in range(1, p)]

def worst_pair(family):
    worst = (Fraction(0), None)
    for x, y in combinations(U, 2):
        coll = sum(((a * x + b) % p) % m == ((a * y + b) % p) % m for a, b in family)
        worst = max(worst, (Fraction(coll, len(family)), (x, y)))
    return worst

print("with b:    worst collision probability", worst_pair(with_b), " bound 1/m =", Fraction(1, m))
print("without b: worst collision probability", worst_pair(without_b))
```

1. With $b$, there are 42 functions, and no pair collides under more than 6 of them:
   probability $1/7$, comfortably below $1/m = 1/4$. Universal.
2. Without $b$, the pair $(4, 6)$ collides under 2 of the 6 functions: probability
   $1/3 > 1/4$. Not universal.

**Check.** The proof needs the random shift $b$ to make $(r, s)$ uniform over *all* pairs of
distinct residues. Without it, $(r, s) = (ax \bmod p,\ ay \bmod p)$ takes only $p - 1$ of the
$p(p-1)$ possible values, too few to spread the collisions evenly, and some pairs collide
too often.
:::

## Perfect hashing for static sets

Expected $O(1)$ is good, but some applications want **worst-case** $O(1)$ lookups: a
compiler's table of keywords, a router's table of addresses, the words of a dictionary
shipped with an app. When the set of keys is **static** (known in advance and never
changed), Fredman, Komlós and Szemerédi showed in 1984 how to get it with $O(n)$ space,
using universal hashing twice. This is **FKS perfect hashing**.

**Level one.** Hash the $n$ keys into $m = n$ buckets with a random $h$ from a universal
family. Bucket $i$ receives $n_i$ keys.

**Level two.** For each bucket, build a secondary table of size $m_i = n_i^2$ with its own
random $h_i$, re-choosing $h_i$ until it has **no collisions** in that bucket.

A lookup computes $h(x)$, then $h_{h(x)}(x)$, and compares one stored key: two hash
evaluations and one comparison, always.

:::theorem FKS uses linear space and expected linear construction time
(a) With $m_i = n_i^2$, a random $h_i$ is collision-free with probability more than $1/2$,
so the expected number of tries per bucket is less than 2.
(b) With $m = n$, $E\big[\sum_i n_i^2\big] < 2n$, so the probability that the total
second-level size exceeds $4n$ is less than $1/2$; re-choose $h$ until it does not.
:::

:::proof
(a) The expected number of colliding pairs in bucket $i$ is at most $\binom{n_i}{2} / n_i^2 < \frac12$
by universality and linearity. The number of collisions is a non-negative integer, so by
Markov's inequality $\Pr[\text{at least one}] < \frac12$.

(b) $\sum_i n_i^2 = \sum_i \big(n_i + 2\binom{n_i}{2}\big) = n + 2C$, where $C$ is the number of
colliding pairs at level one. By universality $E[C] \le \binom{n}{2}/n = (n-1)/2$, so
$E[\sum n_i^2] \le n + (n - 1) < 2n$. Markov gives $\Pr[\sum n_i^2 \ge 4n] < \frac12$.
:::

Squaring the bucket sizes sounds wasteful, but the buckets are tiny: the total is at most
$4n$ slots, plus $O(n)$ for the level-one array and the parameters $(a_i, b_i)$. You will
build one in the exercises. Modern variants (CHD, BBHash, RecSplit) store only the
*function*, not the keys, in under 3 bits per key; they are used to index huge static
key sets such as genome $k$-mers.

## Bloom filters: membership in a few bits

Sometimes we only need to ask "is $x$ in the set?", we can tolerate an occasional wrong
"yes", and we cannot afford to store the items. A web browser checking URLs against a list
of millions of malicious sites; a database checking whether a key *might* be in a file on
disk before paying for a disk read (LevelDB, RocksDB and Cassandra all do this); a
spell-checker in 1970s memory. Burton Bloom's 1970 answer is the **Bloom filter**.

A Bloom filter is an array of $m$ bits, all 0 at first, and $k$ hash functions
$h_1, \dots, h_k$ into $\{0, \dots, m-1\}$.

* **Add** $x$: set bits $h_1(x), \dots, h_k(x)$ to 1.
* **Query** $x$: answer "maybe present" if all $k$ bits are 1, "definitely absent" otherwise.

There are **no false negatives**: an added item's bits stay 1 for ever. There can be
**false positives**: an item never added whose $k$ bits were all set by other items. You
cannot delete (clearing a bit might remove other items too; the **counting Bloom filter**
keeps small counters instead of bits to allow it).

```python run
import hashlib, math

class BloomFilter:
    def __init__(self, m, k, salt=b"lesson6"):
        self.m, self.k, self.salt = m, k, salt
        self.bits = bytearray((m + 7) // 8)

    def _positions(self, item):
        d = hashlib.blake2b(repr(item).encode(), digest_size=16, salt=self.salt).digest()
        h1 = int.from_bytes(d[:8], "little")
        h2 = int.from_bytes(d[8:], "little") | 1          # odd, so steps are never 0
        return [(h1 + i * h2) % self.m for i in range(self.k)]

    def add(self, item):
        for pos in self._positions(item):
            self.bits[pos // 8] |= 1 << (pos % 8)

    def __contains__(self, item):
        return all(self.bits[pos // 8] >> (pos % 8) & 1 for pos in self._positions(item))

bf = BloomFilter(m=1000, k=4)
for word in ["flow", "cut", "matching", "suffix", "hash"]:
    bf.add(word)
print("flow" in bf, "hash" in bf, "graph" in bf, "tree" in bf)
```

The $k$ positions come from two hash values by **double hashing**,
$g_i(x) = h_1(x) + i\,h_2(x) \bmod m$; Kirsch and Mitzenmacher (2006) proved this gives the
same asymptotic false-positive rate as $k$ independent hash functions while computing only
one cryptographic digest. The `salt` plays the role of the secret random choice.

**The false-positive rate.** Model the hash positions as independent and uniform. After
$n$ items have been added, a particular bit is still 0 only if all $kn$ bit-settings missed
it:
$$\Pr[\text{bit is } 0] = \left(1 - \frac1m\right)^{kn} \approx e^{-kn/m}.$$
A new item is a false positive if its $k$ bits are all 1, so the **false-positive rate** is
approximately
$$\varepsilon \approx \left(1 - e^{-kn/m}\right)^k.$$
(This treats the $k$ bits as independent, which is not quite true; the approximation is very
accurate for realistic sizes.)

**The best $k$.** Too few hash functions and each query checks too few bits; too many and
the array fills with 1s. Write $q = e^{-kn/m}$, so $k = -\frac{m}{n}\ln q$ and
$$\ln \varepsilon = k \ln(1 - q) = -\frac{m}{n} \ln q \,\ln(1 - q).$$
The product $\ln q \ln(1 - q)$ is symmetric under $q \leftrightarrow 1 - q$ and is largest
at $q = \frac12$, so $\varepsilon$ is smallest there: **half the bits are 1**, and
$$k^* = \frac{m}{n}\ln 2, \qquad \varepsilon = 2^{-k^*} \approx 0.6185^{\,m/n}.$$
Turning it around, to reach false-positive rate $\varepsilon$ you need
$$\frac{m}{n} = \frac{\ln(1/\varepsilon)}{(\ln 2)^2} \approx 1.44 \log_2 \frac{1}{\varepsilon}
\text{ bits per item}.$$
About **9.6 bits per item for 1%**, 14.4 for 0.1%, independent of how large the items are.

:::example Sizing a filter for a million URLs
**Problem.** A crawler must remember which of $n = 10^6$ URLs it has visited, with at most
1% false positives (a false positive means skipping a page, which is acceptable). How many
bits and hash functions? Then test the formula on a smaller filter.

**Plan.** Use $m = n \ln(1/\varepsilon)/(\ln 2)^2$ and $k = (m/n)\ln 2$. For the test,
insert $n = 5{,}000$ items into a filter sized the same way and query 50,000 items that
were never inserted.

**Solution.**

1. $m = 10^6 \times \ln 100 / (\ln 2)^2 = 10^6 \times 4.605 / 0.4805 \approx 9{,}585{,}059$
   bits, about **1.2 MB**. Storing the URLs themselves (say 60 bytes each) would take 60 MB.
2. $k = 9.585 \times 0.693 \approx 6.64$, so $k = 7$.

```python run
import hashlib, math

class BloomFilter:
    def __init__(self, m, k, salt=b"lesson6"):
        self.m, self.k, self.salt = m, k, salt
        self.bits = bytearray((m + 7) // 8)
    def _positions(self, item):
        d = hashlib.blake2b(repr(item).encode(), digest_size=16, salt=self.salt).digest()
        h1 = int.from_bytes(d[:8], "little")
        h2 = int.from_bytes(d[8:], "little") | 1
        return [(h1 + i * h2) % self.m for i in range(self.k)]
    def add(self, item):
        for pos in self._positions(item):
            self.bits[pos // 8] |= 1 << (pos % 8)
    def __contains__(self, item):
        return all(self.bits[pos // 8] >> (pos % 8) & 1 for pos in self._positions(item))

def size(n, eps):
    m = math.ceil(n * math.log(1 / eps) / math.log(2) ** 2)
    return m, max(1, round(m / n * math.log(2)))

print("one million URLs at 1%:", size(10**6, 0.01))
n, eps = 5_000, 0.01
m, k = size(n, eps)
bf = BloomFilter(m, k)
for i in range(n):
    bf.add(f"https-page-{i}")
assert all(f"https-page-{i}" in bf for i in range(n)), "no false negatives"
fp = sum(f"other-page-{i}" in bf for i in range(50_000)) / 50_000
print(f"m = {m}, k = {k}: measured false-positive rate {fp:.4f}, "
      f"predicted {(1 - math.exp(-k * n / m)) ** k:.4f}")
```

**Check.** The measured rate on 50,000 fresh items is close to the predicted 1%, and every
inserted item is found. The filter uses $m/n \approx 9.6$ bits per item.
:::

## Sketches: counting a stream in small space

A Bloom filter answers yes/no. Often we want *how many*: how many times has each search
query, IP address or product appeared in today's stream of a billion events? Storing a
counter per distinct item may be impossible. The **count-min sketch** (Graham Cormode and
S. Muthukrishnan, 2005) keeps a small $d \times w$ array of counters and $d$ hash functions
$h_1, \dots, h_d$ into $\{0, \dots, w-1\}$, chosen from a universal family.

* **Add** $x$ (with count $c$): for each row $j$, add $c$ to counter $[j][h_j(x)]$.
* **Estimate** $x$: return $\min_j$ counter $[j][h_j(x)]$.

Every counter that $x$ touches includes all of $x$'s own count, plus the counts of whatever
collided with it, so **the estimate never underestimates**. Taking the minimum over rows
picks the row with the least collision noise.

:::theorem Count-min guarantee
Let $N$ be the total of all counts added. With $w = \lceil e/\varepsilon \rceil$ and
$d = \lceil \ln(1/\delta) \rceil$, for any item $x$ with true count $f_x$, the estimate
$\hat f_x$ satisfies $f_x \le \hat f_x$ always, and $\hat f_x \le f_x + \varepsilon N$ with
probability at least $1 - \delta$.
:::

:::proof
In row $j$ the counter equals $f_x + X_j$, where $X_j = \sum_{y \ne x} f_y\,[h_j(y) = h_j(x)]$
is the noise. By universality each indicator has expectation at most $1/w$, so
$E[X_j] \le N/w \le \varepsilon N/e$. By Markov's inequality
$\Pr[X_j \ge \varepsilon N] \le 1/e$. The rows use independent hash functions, so all $d$
rows exceed $\varepsilon N$ with probability at most $e^{-d} \le \delta$, and the minimum is
then within $\varepsilon N$.
:::

For $\varepsilon = 0.001$ and $\delta = 0.01$ that is $2{,}719 \times 5$ counters, about
14,000 numbers, whatever the size of the stream or the number of distinct items. The error
is relative to the *total* $N$, so heavy hitters (items with large counts) are estimated
well and rare items poorly, which is exactly what applications such as finding the most
frequent queries need. A relative of the idea, **HyperLogLog** (Flajolet and others, 2007),
estimates the *number of distinct* items in a stream to within about 2% using 1.5 KB; it is
built into Redis and many databases.

**Similarity sketches.** Another hashing trick will power this module's plagiarism detector.
The **Jaccard similarity** of two sets is $J(A, B) = |A \cap B| / |A \cup B|$. Andrei Broder's
**MinHash** (1997) picks a random hash function $h$ and records $\min_{a \in A} h(a)$. For a
random enough $h$, the element of $A \cup B$ with the smallest hash is equally likely to be
any of them, and the two minimums agree exactly when that element is in $A \cap B$:
$$\Pr\Big[\min_{a \in A} h(a) = \min_{b \in B} h(b)\Big] = J(A, B).$$
So with 200 hash functions, the fraction of agreeing minimums estimates $J$ to within a few
per cent, and each document is summarised by 200 numbers however long it is. Search engines
used it to find near-duplicate web pages.

```python run
import random

P = (1 << 61) - 1
rng = random.Random(1)
funcs = [(rng.randrange(1, P), rng.randrange(P)) for _ in range(200)]

def signature(items):
    keys = [hash(x) % P for x in items]               # items -> numbers (salted per process)
    return [min((a * k + b) % P for k in keys) for a, b in funcs]

def shingles(text, k=3):
    words = text.lower().split()
    return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}

doc1 = "the maximum flow in a network equals the capacity of its minimum cut as ford and fulkerson proved"
doc2 = "as ford and fulkerson proved the maximum flow in a network equals the capacity of a minimum cut"
A, B = shingles(doc1), shingles(doc2)
exact = len(A & B) / len(A | B)
s1, s2 = signature(A), signature(B)
estimate = sum(x == y for x, y in zip(s1, s2)) / len(s1)
print(f"exact Jaccard {exact:.3f}, MinHash estimate {estimate:.3f}")
```

## Common mistakes

:::warning Mistakes to watch for
1. **A fixed or public hash function on untrusted input.** Choose the function (or its key)
   at random when the program starts, and keep it secret.
2. **Choosing $h$ once per key.** Universal hashing picks *one* function for the whole
   table; a fresh random choice for each lookup would never find anything.
3. **Prime not larger than the keys.** Carter-Wegman needs $p > $ every key. Map strings to
   integers first (a polynomial hash modulo a big prime, or a keyed digest).
4. **Expecting deletions from a Bloom filter.** Clearing bits can create false negatives.
   Use a counting Bloom filter, or rebuild.
5. **Too few bits per item.** The false-positive rate grows quickly once more than half
   the bits are 1. Size the filter for the *final* number of items.
6. **Reading count-min estimates as exact.** They are upper bounds with additive error
   $\varepsilon N$; for rare items that error can exceed the true count many times over.
:::

:::quiz Quick check
- q: "A chained table of size $m = 1000$ holds $n = 3000$ keys, with $h$ drawn from a universal family. What is the expected number of other keys in the bucket of a key $x$ that is not stored?"
  options: ["At most 1", "At most 3", "At most 3000", "It depends on the keys and can be 3000"]
  answer: B
  solution: |
    1. For each of the $n$ stored keys $y$, $\Pr[h(y) = h(x)] \le 1/m$.
    2. By linearity, the expected count is at most $n/m = 3000/1000 = 3$: **B**.
    3. A is the bound for $n = m$. C is the worst case for a *fixed* function. D is exactly what universal hashing rules out: the bound holds for every set of keys, in expectation over $h$.
- q: "A Bloom filter has $m = 8000$ bits and will hold $n = 1000$ items. What is the best number of hash functions?"
  options: ["1", "5 or 6", "8", "1000"]
  answer: B
  solution: |
    1. The optimum is $k^* = (m/n)\ln 2 = 8 \times 0.693 \approx 5.5$.
    2. So 5 or 6: **B** (both give a false-positive rate of about 2.2%).
    3. A wastes the bits; C, the bits per item, fills too many bits; D would set nearly every bit.
- q: "Which statements about Bloom filters are true? Select all that apply."
  type: multi
  options: ["They never report an added item as absent", "They can report an item that was never added as present", "At the optimal number of hash functions, about half the bits are 1", "Items can be deleted by clearing their bits"]
  answer: [A, B, C]
  solution: |
    1. A: an added item's bits are set and never cleared.
    2. B: its bits may all have been set by other items, a false positive.
    3. C: the optimum is at $e^{-kn/m} = 1/2$, the fraction of bits still 0.
    4. D is false: a bit may be shared with other items, so clearing it can create false negatives.
    5. So the answer is **A, B and C**.
- q: "A count-min sketch has width $w = 2719$ and depth 5. After a stream of $N = 10^6$ items, the estimate for item $x$ is 1,850. What can you say about the true count $f_x$?"
  options: ["$f_x = 1850$", "$f_x \\le 1850$, and with probability at least about 0.99, $f_x \\ge 1850 - 1000$", "$f_x \\ge 1850$", "Nothing"]
  answer: B
  solution: |
    1. Count-min never underestimates, so $f_x \le 1850$.
    2. With $w = \lceil e/\varepsilon\rceil$ for $\varepsilon = 0.001$, the overestimate is at most $\varepsilon N = 1000$ with probability at least $1 - e^{-5} \approx 0.993$: so $f_x \ge 850$ with that probability. That is **B**.
    3. A ignores collisions; C reverses the one-sided error; D ignores the guarantee.
:::

## Exercises

:::exercise [easy] A Carter-Wegman hash function
Write `make_hash(a, b, p, m)` returning a function `h` with
$h(x) = ((ax + b) \bmod p) \bmod m$, and `random_member(p, m, rng)` returning `make_hash` of
random $a \in [1, p-1]$, $b \in [0, p-1]$ drawn with `rng.randrange`.

```python starter
import random

def make_hash(a, b, p, m):
    pass

def random_member(p, m, rng):
    pass
```

```python tests
import random
h = make_hash(3, 4, 7, 5)
assert [h(x) for x in range(7)] == [4, 0, 3, 1, 2, 0, 1]
h2 = random_member(101, 10, random.Random(0))
assert all(0 <= h2(x) < 10 for x in range(101))
rng = random.Random(1)
values = {tuple(random_member(101, 10, rng)(x) for x in range(5)) for _ in range(50)}
assert len(values) > 30, "different draws should give different functions"
```

:::solution
```python
import random

def make_hash(a, b, p, m):
    return lambda x: ((a * x + b) % p) % m

def random_member(p, m, rng):
    return make_hash(rng.randrange(1, p), rng.randrange(0, p), p, m)
```
The closure remembers `a`, `b`, `p` and `m`, so the returned function is one fixed member of
the family. Choosing `a` from 1 upwards matters: with $a = 0$ every key would land in the
same bucket.
:::
:::

:::exercise [easy] Sizing a Bloom filter
Write `bloom_size(n, eps)` returning `(m, k)`: the number of bits
$m = \lceil n \ln(1/\varepsilon) / (\ln 2)^2 \rceil$ and the number of hash functions
$k = \max(1, \operatorname{round}((m/n)\ln 2))$.

```python starter
import math

def bloom_size(n, eps):
    pass
```

```python tests
assert bloom_size(10**6, 0.01) == (9585059, 7)
assert bloom_size(1000, 0.05) == (6236, 4)
m, k = bloom_size(10, 0.5)
assert k >= 1 and m >= 1
assert bloom_size(1000, 0.001)[0] > bloom_size(1000, 0.01)[0], "stricter rate needs more bits"
```

:::solution
```python
import math

def bloom_size(n, eps):
    m = math.ceil(n * math.log(1 / eps) / math.log(2) ** 2)
    k = max(1, round(m / n * math.log(2)))
    return m, k
```
These come from setting the fraction of zero bits to $1/2$, which minimises the
false-positive rate; then $\varepsilon = 2^{-k}$ and $m/n = \ln(1/\varepsilon)/(\ln 2)^2$.
Rounding $k$ to the nearest integer changes the rate only slightly, because the minimum is
flat.
:::
:::

:::exercise [medium] Is this family universal?
A family of hash functions is given as a list of Python functions. Write
`collision_probability(family, U)` returning, as a `Fraction`, the largest fraction of the
family under which some pair of distinct keys of `U` collide, and `is_universal(family, U, m)`
returning whether that is at most $1/m$.

```python starter
from fractions import Fraction
from itertools import combinations

def collision_probability(family, U):
    pass

def is_universal(family, U, m):
    pass
```

```python tests
from fractions import Fraction
from itertools import product
p, m = 7, 3
cw = [(lambda a, b: (lambda x: ((a * x + b) % p) % m))(a, b) for a in range(1, p) for b in range(p)]
assert is_universal(cw, range(p), m)
assert collision_probability(cw, range(p)) == Fraction(5, 21)
mod_only = [lambda x: x % m]
assert not is_universal(mod_only, range(p), m), "a single function is never universal here"
assert collision_probability(mod_only, range(p)) == 1
U = range(3)
all_funcs = [(lambda t: (lambda x: t[x]))(t) for t in product(range(2), repeat=3)]
assert is_universal(all_funcs, U, 2), "the family of all functions is universal"
```

:::hint
For each pair `x < y` of keys, count how many functions in the family give `h(x) == h(y)`.
The answer is the maximum of `Fraction(count, len(family))` over pairs.
:::

:::solution
```python
from fractions import Fraction
from itertools import combinations

def collision_probability(family, U):
    worst = Fraction(0)
    for x, y in combinations(list(U), 2):
        count = sum(1 for h in family if h(x) == h(y))
        worst = max(worst, Fraction(count, len(family)))
    return worst

def is_universal(family, U, m):
    return collision_probability(family, U) <= Fraction(1, m)
```
Universality is a statement about *every pair*, with probability over the choice of
function, so the brute-force check loops over pairs on the outside and functions on the
inside. A single function fails as soon as any two keys share a bucket, which the
pigeonhole principle forces whenever $|U| > m$. The family of all functions from $U$ to
$\{0, 1\}$ collides on a fixed pair for exactly half its members, meeting the bound.
`Fraction` keeps the comparison with $1/m$ exact.
:::
:::

:::exercise [medium] A Bloom filter class
Write a class `Bloom(m, k)` with `add(item)` and `might_contain(item)`, for string items,
using a bit array and `k` positions from double hashing of a `hashlib.blake2b` digest. The
tests check that there are no false negatives and that the false-positive rate is near the
formula.

```python starter
import hashlib

class Bloom:
    def __init__(self, m, k):
        pass

    def add(self, item):
        pass

    def might_contain(self, item):
        pass
```

```python tests
import math
b = Bloom(2000, 3)
words = [f"w{i}" for i in range(200)]
for w in words:
    b.add(w)
assert all(b.might_contain(w) for w in words), "a Bloom filter has no false negatives"
n, m, k = 2000, 19171, 7
b = Bloom(m, k)
for i in range(n):
    b.add(f"in-{i}")
fp = sum(b.might_contain(f"out-{i}") for i in range(20000)) / 20000
predicted = (1 - math.exp(-k * n / m)) ** k
assert abs(fp - predicted) < 0.006, (fp, predicted)
assert Bloom(100, 2).might_contain("anything") is False, "an empty filter contains nothing"
```

:::hint
`hashlib.blake2b(item.encode(), digest_size=16).digest()` gives 16 bytes; turn the two halves
into integers `h1` and `h2` with `int.from_bytes`, make `h2` odd, and use positions
`(h1 + i * h2) % m` for `i` in `range(k)`. Store bits in a `bytearray` of `(m + 7) // 8`
bytes.
:::

:::solution
```python
import hashlib

class Bloom:
    def __init__(self, m, k):
        self.m, self.k = m, k
        self.bits = bytearray((m + 7) // 8)

    def _positions(self, item):
        d = hashlib.blake2b(item.encode(), digest_size=16).digest()
        h1 = int.from_bytes(d[:8], "little")
        h2 = int.from_bytes(d[8:], "little") | 1
        return [(h1 + i * h2) % self.m for i in range(self.k)]

    def add(self, item):
        for pos in self._positions(item):
            self.bits[pos >> 3] |= 1 << (pos & 7)

    def might_contain(self, item):
        return all(self.bits[pos >> 3] >> (pos & 7) & 1 for pos in self._positions(item))
```
Each item sets its $k$ bits; a query needs all $k$ to be set. Packing eight bits per byte
makes the filter use $m/8$ bytes. With $m/n \approx 9.6$ and $k = 7$, as in the test, the
predicted rate is about 1%, and the measurement on 20,000 fresh strings lands within a
fraction of a per cent of it. (For an application facing an adversary, add a secret
random key: `blake2b` takes a `key=` argument.)
:::
:::

:::exercise [hard] FKS perfect hashing
Write a class `PerfectHash(keys)` for a list of distinct non-negative integers below
$2^{61} - 1$, built with the two-level FKS scheme (first level $m = n$, retried until the
total second-level size $\sum n_i^2 \le 4n$; second level size $n_i^2$, retried until
collision-free). Provide `__contains__(x)` doing two hash evaluations and one comparison, and
an attribute `space` equal to $\sum_i n_i^2$.

```python starter
import random

P = (1 << 61) - 1

class PerfectHash:
    def __init__(self, keys):
        pass

    def __contains__(self, x):
        pass
```

```python tests
import random
rng = random.Random(1)
for n in [0, 1, 2, 10, 500, 5000]:
    keys = rng.sample(range(10**15), n)
    ph = PerfectHash(keys)
    assert all(k in ph for k in keys), "every key must be found"
    others = [rng.randrange(10**15) for _ in range(2000)]
    assert all((x in ph) == (x in set(keys)) for x in others), "non-keys must be rejected"
    assert ph.space <= 4 * max(n, 1), "second level too large"
attack = [i * 1024 for i in range(3000)]
ph = PerfectHash(attack)
assert all(k in ph for k in attack) and (5 not in ph)
```

:::hint
Store, for each first-level bucket `i`, the parameters `(a_i, b_i, m_i)` and a list `slots_i`
of length `m_i` holding a key or `None`. To build bucket `i`: if it has $n_i$ keys, set
$m_i = n_i^2$ and draw $(a_i, b_i)$ until the keys land in distinct slots. For an empty bucket
use $m_i = 0$ and make `__contains__` return `False` without hashing.
:::

:::solution
```python
import random

P = (1 << 61) - 1

class PerfectHash:
    def __init__(self, keys):
        rng = random.Random()
        n = len(keys)
        self.m = max(n, 1)
        while True:                                   # level one
            self.a, self.b = rng.randrange(1, P), rng.randrange(P)
            buckets = [[] for _ in range(self.m)]
            for k in keys:
                buckets[((self.a * k + self.b) % P) % self.m].append(k)
            self.space = sum(len(B) ** 2 for B in buckets)
            if self.space <= 4 * self.m:
                break
        self.tables = []
        for B in buckets:                             # level two
            mi = len(B) ** 2
            if mi == 0:
                self.tables.append((0, 0, 0, []))
                continue
            while True:
                a, b = rng.randrange(1, P), rng.randrange(P)
                slots = [None] * mi
                ok = True
                for k in B:
                    j = ((a * k + b) % P) % mi
                    if slots[j] is not None:
                        ok = False
                        break
                    slots[j] = k
                if ok:
                    break
            self.tables.append((a, b, mi, slots))

    def __contains__(self, x):
        i = ((self.a * x + self.b) % P) % self.m
        a, b, mi, slots = self.tables[i]
        if mi == 0:
            return False
        return slots[((a * x + b) % P) % mi] == x
```
The first loop retries the level-one function until $\sum n_i^2 \le 4n$, which by the theorem
happens with probability more than $1/2$ per try (expected fewer than 2 tries, each $O(n)$).
Each bucket's loop retries until its $n_i$ keys are collision-free in $n_i^2$ slots, again
fewer than 2 expected tries, each $O(n_i)$. So construction takes expected $O(n)$ time, the
space is $O(n)$, and every lookup is two hash evaluations and one comparison, in the worst
case. The attack keys, which defeat `k % 1024`, are handled like any others because the
functions are chosen at random after the keys are fixed.
:::
:::

:::exercise [hard] A count-min sketch
Write a class `CountMin(eps, delta, seed=0)` with width $\lceil e/\varepsilon \rceil$, depth
$\lceil \ln(1/\delta) \rceil$, Carter-Wegman row functions drawn from `random.Random(seed)`,
and methods `add(x, count=1)` (for non-negative integer items `x`) and `estimate(x)`. Keep the
running total as attribute `N`.

```python starter
import math, random

P = (1 << 61) - 1

class CountMin:
    def __init__(self, eps, delta, seed=0):
        pass

    def add(self, x, count=1):
        pass

    def estimate(self, x):
        pass
```

```python tests
import random, math
from collections import Counter
rng = random.Random(7)
stream = [int(rng.paretovariate(1.1)) for _ in range(100_000)]   # a few heavy hitters, a long tail
true = Counter(stream)
cm = CountMin(eps=0.002, delta=0.01, seed=3)
for x in stream:
    cm.add(x)
assert cm.N == len(stream)
assert len(cm.rows) == math.ceil(math.log(100)) and len(cm.rows[0]) == math.ceil(math.e / 0.002)
assert all(cm.estimate(x) >= c for x, c in true.items()), "count-min never underestimates"
within = sum(cm.estimate(x) <= c + 0.002 * cm.N for x, c in true.items()) / len(true)
assert within >= 0.98, within
top = max(true, key=true.get)
assert cm.estimate(top) - true[top] <= 0.002 * cm.N
assert cm.estimate(10**12) <= 0.002 * cm.N, "an item never added should get a small estimate"
```

:::hint
Store `self.rows` as a list of `d` lists of `w` zeros and `self.funcs` as `d` pairs `(a, b)`.
Row `j`'s bucket for `x` is `((a * x + b) % P) % w`. `add` increases one counter per row;
`estimate` takes the minimum of the `d` counters `x` maps to.
:::

:::solution
```python
import math, random

P = (1 << 61) - 1

class CountMin:
    def __init__(self, eps, delta, seed=0):
        rng = random.Random(seed)
        self.w = math.ceil(math.e / eps)
        self.d = math.ceil(math.log(1 / delta))
        self.funcs = [(rng.randrange(1, P), rng.randrange(P)) for _ in range(self.d)]
        self.rows = [[0] * self.w for _ in range(self.d)]
        self.N = 0

    def _cells(self, x):
        return [((a * x + b) % P) % self.w for a, b in self.funcs]

    def add(self, x, count=1):
        self.N += count
        for row, c in zip(self.rows, self._cells(x)):
            row[c] += count

    def estimate(self, x):
        return min(row[c] for row, c in zip(self.rows, self._cells(x)))
```
Every counter $x$ touches contains $x$'s full count, so the minimum is never too small. In
each row the noise from other items has expectation at most $N/w \le \varepsilon N / e$, so it
exceeds $\varepsilon N$ with probability at most $1/e$ (Markov), and all $d$ independent rows do
so with probability at most $e^{-d} \le \delta$. The sketch uses $5 \times 1360$ counters for a
stream with thousands of distinct values, and its memory would not grow if the stream had
billions.
:::
:::

:::summary
- Any **fixed** hash function has a large set of keys that all collide (pigeonhole), and attackers exploit this (**hash flooding**). Choose the function at random, and keep it secret.
- A family is **universal** if distinct keys collide with probability at most $1/m$. Then every chained-table operation takes expected $O(1 + n/m)$ time on every key set.
- **Carter-Wegman** $h_{a,b}(x) = ((ax+b) \bmod p) \bmod m$ is universal: $(ax+b, ay+b) \bmod p$ is uniform over distinct pairs.
- **FKS perfect hashing** stores a static set in $O(n)$ space with worst-case $O(1)$ lookups: $n$ first-level buckets, then collision-free secondary tables of size $n_i^2$; expected $O(n)$ construction by Markov's inequality.
- A **Bloom filter** with $m$ bits and $k$ hashes has no false negatives and false-positive rate $\approx (1 - e^{-kn/m})^k$; the optimum $k = (m/n)\ln 2$ needs about $1.44\log_2(1/\varepsilon)$ bits per item (9.6 for 1%).
- The **count-min sketch** estimates counts in a stream with $O(\frac1\varepsilon \log\frac1\delta)$ counters, never underestimating and overestimating by at most $\varepsilon N$ with probability $1 - \delta$. **MinHash** estimates Jaccard similarity from short signatures.
:::
