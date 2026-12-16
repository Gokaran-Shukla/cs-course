---
title: "Hash tables"
minutes: 80
objectives:
  - "Explain how a hash function turns keys into array positions, and what makes a hash function good"
  - "Implement a hash map with separate chaining and with linear probing, including resizing and deletion"
  - "Analyse collisions with the load factor and the birthday paradox, and state expected and worst-case costs"
  - "Explain how Python's `dict` and `set` work, and the rules hashable keys must follow"
---

Look up a word in a Python dictionary of ten million entries and it takes about as long as in
a dictionary of ten. Binary search on a sorted list would need about 24 comparisons for ten
million keys; a dict needs, on average, one or two. It does not compare your key against
the stored keys at all. Instead it **computes** where the key should be, from the key
itself, and looks there. That is **hashing**, and the **hash table** built on it is probably
the most used data structure in all of programming: Python's `dict`, `set`, object attributes,
module namespaces, database indexes and compiler symbol tables all depend on it. This lesson
shows how it works, why it is fast, and the one way it can go badly wrong.

## From keys to array positions

Suppose the keys are small integers, say student numbers from 0 to 999. Then you can store
each record in an array of 1000 slots at the index equal to its key: a **direct-address
table**. Every lookup is one array access, $O(1)$.

Real keys are not small integers. They are strings, tuples, large IDs. The idea of hashing is
to **convert** any key into a small integer and then use direct addressing:

* A **hash function** $h$ maps each key to an integer. Python's built-in `hash` is one.
* The table is an array of $m$ **buckets** (slots). Key $k$ belongs in bucket $h(k) \bmod m$.

```python run
m = 8
for key in ["apple", "banana", "cherry", 42, 3.5, (1, 2)]:
    print(f"{key!r:10} hash = {hash(key):>21}   bucket = {hash(key) % m}")
```

(Your string hashes will differ from anyone else's, and change each time Python starts. That
is deliberate, as you will see below.)

Since there are far more possible keys than buckets, two different keys will sometimes land in
the same bucket. That is a **collision**. Collisions are not a bug; they are unavoidable, and
every hash table needs a **collision resolution** strategy. The two classic ones are **separate
chaining** and **open addressing**, and both are built below.

The most important number describing a hash table is its **load factor**

$$\alpha = \frac{n}{m} = \frac{\text{number of keys}}{\text{number of buckets}}.$$

Keep $\alpha$ bounded by a constant, by growing the table as keys arrive, and the expected cost
of every operation stays $O(1)$.

## What makes a good hash function

A good hash function is:

1. **Deterministic:** the same key always gives the same hash (within one run of the program).
2. **Consistent with equality:** if `a == b`, then `hash(a) == hash(b)`. Otherwise a lookup for
   `b` searches the wrong bucket and misses `a`.
3. **Uniform:** keys spread evenly over the buckets, even when the keys themselves are similar
   (`"user1"`, `"user2"`, `"user3"`...).
4. **Fast:** it runs on every lookup.

For strings a classic choice is the **polynomial hash**: treat the characters as digits in base
$B$,

$$h(s) = \left(s_0 B^{L-1} + s_1 B^{L-2} + \dots + s_{L-1}\right) \bmod M,$$

computed left to right with Horner's rule ($h \leftarrow (h \cdot B + s_i) \bmod M$). Every
character affects the result, and so does the order: `"ab"` and `"ba"` hash differently.
Java's `String.hashCode` is this with $B = 31$ and arithmetic modulo $2^{32}$.

:::example Why "add up the characters" is a bad hash
**Problem.** Compare two hash functions for 2,000 variable-like names, `var0` to `var1999`, in a
table of 1,024 buckets: (a) the sum of the character codes, (b) the polynomial hash with
$B = 31$. Measure the longest chain.

**Plan.** Hash every key, count keys per bucket, and look at the maximum.

**Solution.**

```python run
from collections import Counter

def sum_hash(s):
    return sum(ord(c) for c in s)

def poly_hash(s, B=31, M=2**61 - 1):
    h = 0
    for c in s:
        h = (h * B + ord(c)) % M
    return h

keys = [f"var{i}" for i in range(2000)]
m = 1024
for name, h in [("sum of codes", sum_hash), ("polynomial", poly_hash)]:
    counts = Counter(h(k) % m for k in keys)
    print(f"{name:13}: buckets used = {len(counts):4}, longest chain = {max(counts.values())}")
print("sum_hash('var12') == sum_hash('var21'):", sum_hash("var12") == sum_hash("var21"))
```

**Check.** Summing ignores order, so every anagram collides (`var12` and `var21`), and the sums
of short similar strings fall in a narrow range: only a few dozen buckets are ever used and the
chains are long. The polynomial hash spreads the keys over most of the table with short chains,
close to what random placement would give. A hash function that looks reasonable can still
destroy performance; always measure the distribution on realistic keys.
:::

**Python's `hash`.** Integers hash to themselves (reduced modulo the prime $2^{61} - 1$ on 64-bit
builds), so `hash(42) == 42`, which is why equal numbers of different types agree:
`hash(1) == hash(1.0) == hash(True)`. Strings and bytes use **SipHash**, a fast keyed hash, with
a **random key chosen when Python starts**. That randomisation exists because of **hash
flooding**: an attacker who knows the hash function can send a web server thousands of keys that
all collide (in a form or a JSON body), turning every dictionary operation into a linear scan and
the server's work into $\Theta(n^2)$. Attacks like this were demonstrated against many languages'
web frameworks in 2011, and Python turned on hash randomisation by default in version 3.3.

## Separate chaining

In **separate chaining**, each bucket holds a small list (a **chain**) of the `(key, value)`
pairs that hashed there. Lookup computes the bucket and searches its chain.

```text
 bucket 0: [ ]
 bucket 1: [ ("cherry", 7) ]
 bucket 2: [ ("apple", 3), ("fig", 1) ]      <- collision: two keys in one bucket
 bucket 3: [ ]
 bucket 4: [ ("banana", 5) ]
   ...
```

When $\alpha$ exceeds a threshold (0.75 here), we **resize**: allocate twice as many buckets and
**rehash** every key into its new bucket (its position changes because $m$ changed). By the
argument of lesson 1, doubling makes the cost of rehashing $O(1)$ amortised per insertion.

```python run
class ChainedHashMap:
    def __init__(self, buckets=8):
        self._b = [[] for _ in range(buckets)]
        self._n = 0

    def __len__(self):
        return self._n

    def _chain(self, key):
        return self._b[hash(key) % len(self._b)]

    def __getitem__(self, key):
        for k, v in self._chain(key):
            if k == key:
                return v
        raise KeyError(key)

    def __setitem__(self, key, value):
        chain = self._chain(key)
        for i, (k, _) in enumerate(chain):
            if k == key:
                chain[i] = (key, value)      # existing key: replace
                return
        chain.append((key, value))           # new key
        self._n += 1
        if self._n / len(self._b) > 0.75:
            self._resize(2 * len(self._b))

    def __delitem__(self, key):
        chain = self._chain(key)
        for i, (k, _) in enumerate(chain):
            if k == key:
                chain.pop(i)
                self._n -= 1
                return
        raise KeyError(key)

    def __contains__(self, key):
        return any(k == key for k, _ in self._chain(key))

    def _resize(self, new_m):
        old = self._b
        self._b = [[] for _ in range(new_m)]
        for chain in old:
            for k, v in chain:
                self._b[hash(k) % new_m].append((k, v))   # rehash

    def longest_chain(self):
        return max(len(c) for c in self._b)

ages = ChainedHashMap()
for i, name in enumerate(["Ada", "Alan", "Grace", "Edsger", "Barbara", "Donald", "Tony"]):
    ages[name] = 30 + i
ages["Ada"] = 36
del ages["Tony"]
print(len(ages), ages["Ada"], "Grace" in ages, "Tony" in ages)

big = ChainedHashMap()
for i in range(100_000):
    big[f"key{i}"] = i
print("buckets:", len(big._b), " load factor:", round(len(big) / len(big._b), 2),
      " longest chain:", big.longest_chain())
```

With 100,000 keys and a load factor below 0.75, the longest chain is still only a handful of
items. That is the typical behaviour of a good hash function.

**Analysis.** Assume **simple uniform hashing**: each key is equally likely to land in any
bucket, independently of the others. Then the expected length of a chain is $\alpha$, so:

* an unsuccessful search examines a whole chain: expected $\Theta(1 + \alpha)$;
* a successful search examines about half a chain on average: also $\Theta(1 + \alpha)$.

The "1" is the cost of computing the hash and finding the bucket. With $\alpha$ kept below a
constant by resizing, every operation is **$O(1)$ expected**, and insertion is $O(1)$ expected
amortised (because of resizing). The **worst case** is $\Theta(n)$: if every key lands in one
bucket, the table is a linked list in disguise.

Notice that this is a different kind of promise from lesson 1. "Expected" is an average over the
randomness of the hash function. It is not a guarantee for every input, which is exactly the gap
hash flooding exploits.

## Open addressing and linear probing

**Open addressing** stores the entries directly in the array, with no chains. On a collision
the key **probes** other slots in a fixed sequence until it finds a free one. The simplest
sequence is **linear probing**: try $h(k)$, then $h(k)+1$, $h(k)+2$, ..., wrapping round at the
end. A lookup follows the same sequence and stops at the key or at an empty slot.

:::example Tracing linear probing
**Problem.** A table has $m = 7$ slots and $h(k) = k \bmod 7$. Insert 10, 24, 3, 17, then look up
31.

**Solution.**

1. 10: $10 \bmod 7 = 3$; slot 3 is empty. Store it there.
2. 24: $24 \bmod 7 = 3$; slot 3 is taken, try 4: empty. Store at 4.
3. 3: $3 \bmod 7 = 3$; slots 3 and 4 are taken, slot 5 is empty. Store at 5.
4. 17: $17 \bmod 7 = 3$; slots 3, 4, 5 taken; store at 6.
5. Look up 31: $31 \bmod 7 = 3$. Probe 3 (10), 4 (24), 5 (3), 6 (17), then wrap to 0: empty.
   An empty slot means 31 is absent: 5 probes for one miss.

```text
 slot:  0     1     2     3     4     5     6
      +-----+-----+-----+-----+-----+-----+-----+
      |     |     |     | 10  | 24  |  3  | 17  |
      +-----+-----+-----+-----+-----+-----+-----+
                          ^--- one cluster of 4 ---^
```

**Check.** Every key that hashes anywhere into slots 3 to 6 now has to walk to the end of this
run. Runs of occupied slots, called **clusters**, attract more keys and grow, and that is
linear probing's weakness, known as **primary clustering**.
:::

**Deletion needs care.** If we simply emptied slot 4 (removing 24), a later lookup for 3 would
stop at the empty slot 4 and wrongly report 3 as missing. The standard fix is a **tombstone**: a
special marker meaning "deleted, but keep probing past me". Lookups skip tombstones; insertions
may reuse them. Too many tombstones slow lookups down, so a table is periodically rebuilt
(resizing does that for free).

**Analysis.** For linear probing with a good hash function, Donald Knuth showed in 1962 that the
expected number of probes is about

$$\text{successful: } \frac{1}{2}\left(1 + \frac{1}{1-\alpha}\right), \qquad \text{unsuccessful: } \frac{1}{2}\left(1 + \frac{1}{(1-\alpha)^2}\right).$$

These blow up as $\alpha$ approaches 1, so open-addressing tables must keep $\alpha$ well below 1,
typically at most 0.5 to 0.7. In exchange they use no chain objects and their probes touch
neighbouring memory, which caches love (lesson 2). Let's compare theory and measurement:

```python run
import random

def probes_unsuccessful(alpha, m=10_007, trials=2000):
    table = [False] * m
    for _ in range(int(alpha * m)):          # fill with random keys
        i = random.randrange(m)
        while table[i]:
            i = (i + 1) % m
        table[i] = True
    total = 0
    for _ in range(trials):                  # look up absent keys
        i, count = random.randrange(m), 1
        while table[i]:
            i, count = (i + 1) % m, count + 1
        total += count
    return total / trials

random.seed(1)
print(" alpha   measured   Knuth")
for alpha in [0.25, 0.5, 0.75, 0.9]:
    knuth = 0.5 * (1 + 1 / (1 - alpha) ** 2)
    print(f"  {alpha:4}  {probes_unsuccessful(alpha):8.2f}  {knuth:7.2f}")
```

At $\alpha = 0.5$ a miss costs about 2.5 probes; at 0.9 it costs about 50. That curve is why
resizing thresholds exist.

## Collisions are sooner than you think

How many keys can you insert into $m$ buckets before a collision is likely? Intuition says about
$m/2$. The truth is far fewer, and the reason is the **birthday paradox**: in a room of just 23
people, there is a better than even chance that two share a birthday, although there are 365
days.

With $n$ keys hashed uniformly into $m$ buckets, each of the $\binom{n}{2} = n(n-1)/2$ pairs
collides with probability $1/m$. So the **expected number of colliding pairs** is

$$\frac{n(n-1)}{2m},$$

which reaches 1 when $n \approx \sqrt{2m}$. The probability of **no** collision at all is

$$P(\text{no collision}) = \prod_{i=0}^{n-1} \frac{m - i}{m} \approx e^{-n(n-1)/(2m)}.$$

```python run
import math, random

def p_no_collision(n, m):
    p = 1.0
    for i in range(n):
        p *= (m - i) / m
    return p

print("birthdays, 23 people: P(shared) =", round(1 - p_no_collision(23, 365), 4))
m = 1_000_000
for n in [100, 1000, 1178, 2000, 5000]:
    print(f"n = {n:5} keys in 1,000,000 buckets: P(collision) = {1 - p_no_collision(n, m):.3f},"
          f" expected colliding pairs = {n * (n - 1) / (2 * m):.2f}")

random.seed(0)                     # one experiment: hash 2000 random keys
hits = set()
collisions = 0
for _ in range(2000):
    b = random.randrange(m)
    collisions += b in hits
    hits.add(b)
print("simulated collisions for n = 2000:", collisions)
```

With a million buckets, about 1,200 keys already make a collision more likely than not. This is
why every hash table must handle collisions, even a nearly empty one. The same arithmetic shows
up in security (a hash with $b$-bit outputs offers only about $2^{b/2}$ protection against someone
looking for any two inputs that collide) and in generating random IDs (how long a random ID must
be so that duplicates are vanishingly unlikely).

## Python's `dict` and `set`

CPython's `dict` is an open-addressing hash table with a few refinements:

* It probes not linearly but with a pseudo-random sequence driven by the higher bits of the hash
  (the next index is roughly `5*i + 1 + perturb`, with `perturb` shifted right each step), which
  avoids primary clustering.
* It resizes when about two thirds of its slots are used.
* Since Python 3.6 it stores entries in a compact array in **insertion order**, with a separate
  small table of indices into it; Python 3.7 made "dicts keep insertion order" a language
  guarantee.
* It caches each key's hash next to the entry and compares hashes before calling `==`, so
  comparisons of unequal keys are almost always skipped.

A `set` is the same idea storing keys only. The costs follow directly:

| Operation | Expected | Worst case |
|---|---|---|
| `d[k]`, `d[k] = v`, `del d[k]`, `k in d` | $O(1)$ | $O(n)$ |
| `s.add(x)`, `s.discard(x)`, `x in s` | $O(1)$ | $O(n)$ |
| iterate over `d` or `s` | $O(n)$ | $O(n)$ |
| `s & t` (intersection) | $O(\min(\lvert s\rvert, \lvert t\rvert))$ | |
| `s \| t` (union) | $O(\lvert s\rvert + \lvert t\rvert)$ | |

**What can be a key.** A key must be **hashable**: it must have a hash that never changes while
it is in the table, consistent with its equality. Immutable built-ins (numbers, strings, tuples
of hashable items, `frozenset`) are hashable; lists, dicts and sets are not. If a key could
change after insertion, its hash would change, and the table would look in the wrong bucket and
never find it again. That is why Python refuses:

```python run expect-error
locations = {}
locations[(51.5, -0.1)] = "London"      # a tuple: fine
print(locations)
locations[[51.5, -0.1]] = "London"      # a list: TypeError: unhashable type: 'list'
```

For your own classes, recall from *Objects and classes*: if you define `__eq__`, define
`__hash__` from the **same** attributes (for example `hash((self.x, self.y))`), and only for
objects you will not mutate while they are keys. A `@dataclass(frozen=True)` does this for you.

:::warning Common mistakes
1. **Mutating a key after inserting it.** The entry is now in the bucket for its old hash and
   becomes unfindable. Use immutable keys.
2. **Defining `__eq__` without a matching `__hash__`.** Equal objects must have equal hashes, or
   lookups miss. (Python makes such classes unhashable to protect you.)
3. **Believing "$O(1)$" is a guarantee.** It is **expected** time under a good hash function. A
   poor hash, or an adversary choosing keys, gives $\Theta(n)$ per operation.
4. **Emptying a slot on delete with open addressing.** It breaks the probe chain of every key
   behind it. Use a tombstone.
5. **Letting the load factor grow.** Without resizing, chains grow as $\alpha = n/m$ and linear
   probing degrades sharply as $\alpha \to 1$.
6. **Relying on an order that is not promised.** Dicts keep insertion order, but sets have no
   meaningful order: never depend on the order in which a set iterates.
:::

:::quiz Quick check
- q: "A chaining hash table has 1,000 buckets and holds 3,000 keys. Under simple uniform hashing, what is the expected length of a chain?"
  options: ["1", "3", "0.33", "1,000"]
  answer: B
  solution: |
    1. The load factor is $\alpha = n/m = 3000/1000 = 3$.
    2. Under simple uniform hashing the expected chain length is $\alpha$, so **3** (B).
    3. 0.33 is $m/n$, the wrong way round. A table this full would normally have been resized long ago.
- q: "Which properties must a hash function for a hash table have? Select all that apply."
  type: multi
  options: ["Equal keys get equal hashes", "Different keys always get different hashes", "The same key gives the same hash every time during a run", "The hash is a prime number"]
  answer: [A, C]
  solution: |
    1. A is essential: otherwise a lookup for an equal key searches the wrong bucket.
    2. B is impossible in general: there are more keys than hash values, so collisions must happen. We only want them to be rare and spread out.
    3. C is essential: a key's position must not move while it is stored.
    4. D is not a requirement. (A prime **number of buckets** sometimes helps a weak hash spread better, but that is a different matter.)
- q: "In a linear-probing table of size 7 with $h(k) = k \\bmod 7$, keys 5, 12 and 19 are inserted in that order. Where does 19 go?"
  options: ["Slot 5", "Slot 6", "Slot 0", "Slot 1"]
  answer: C
  solution: |
    1. All three hash to slot 5, since $5, 12, 19 \equiv 5 \pmod 7$.
    2. 5 goes to slot 5; 12 finds slot 5 full and goes to 6.
    3. 19 finds 5 and 6 full and wraps round to slot **0** (C).
- q: "Roughly how many uniformly hashed keys make the expected number of colliding pairs equal to 1 in a table of $m = 20{,}000$ buckets?"
  options: ["About 20", "About 200", "About 10,000", "About 20,000"]
  answer: B
  solution: |
    1. Expected colliding pairs $= n(n-1)/(2m) \approx n^2 / (2m)$.
    2. Setting $n^2/(2m) = 1$ gives $n = \sqrt{2m} = \sqrt{40{,}000} = 200$: **B**.
    3. The intuition that collisions wait until the table is about half full (C) is the birthday paradox at work.
- q: "Why does Python raise `TypeError` for `{[1, 2]: 'x'}`?"
  options: ["Lists are too long to hash quickly", "A list could change after insertion, changing its hash, so lists are unhashable", "Dict keys must be strings", "Lists compare by identity"]
  answer: B
  solution: |
    1. A key's hash decides its bucket; if the key could be mutated, its hash would change and the dict could no longer find it.
    2. So mutable built-ins like `list` define no hash: **B**.
    3. Keys need not be strings (C); lists compare by value with `==` (D); hashing a tuple of the same length is fine (A).
:::

## Exercises

:::exercise [easy] A polynomial string hash
Write `poly_hash(s, B=31, M=10**9 + 7)` computing $\left(\sum_i \text{ord}(s_i) B^{L-1-i}\right) \bmod M$
with Horner's rule, reducing modulo `M` at every step.

```python starter
def poly_hash(s, B=31, M=10**9 + 7):
    pass
```

```python tests
assert poly_hash("") == 0
assert poly_hash("a") == 97
assert poly_hash("ab") == (97 * 31 + 98) % (10**9 + 7)
assert poly_hash("ab") != poly_hash("ba"), "order must matter"
s = "the quick brown fox"
expected = sum(ord(c) * pow(31, len(s) - 1 - i, 10**9 + 7) for i, c in enumerate(s)) % (10**9 + 7)
assert poly_hash(s) == expected
assert 0 <= poly_hash("z" * 1000) < 10**9 + 7
```

:::solution
```python
def poly_hash(s, B=31, M=10**9 + 7):
    h = 0
    for c in s:
        h = (h * B + ord(c)) % M
    return h
```
Horner's rule rewrites $s_0 B^{L-1} + \dots + s_{L-1}$ as $(\dots((s_0) B + s_1) B + \dots) B + s_{L-1}$,
so each character costs one multiplication and one addition. Reducing modulo $M$ each step keeps
the numbers small (in languages with fixed-size integers this prevents overflow; in Python it
keeps the arithmetic fast) and gives the same result as reducing once at the end.
:::
:::

:::exercise [easy] Group anagrams
Write `group_anagrams(words)` returning a list of groups (lists) of words that are anagrams of
each other, each group in the order the words appeared, groups ordered by first appearance. It
must run in expected $O(nL \log L)$ for $n$ words of length up to $L$: no comparing every pair.

```python starter
def group_anagrams(words):
    pass
```

```python tests
assert group_anagrams(["eat", "tea", "tan", "ate", "nat", "bat"]) == [["eat", "tea", "ate"], ["tan", "nat"], ["bat"]]
assert group_anagrams([]) == []
assert group_anagrams(["a"]) == [["a"]]
assert group_anagrams(["ab", "ba", "ab"]) == [["ab", "ba", "ab"]]
```

:::hint
Two words are anagrams exactly when their sorted letters are equal. Use the sorted letters, as a
string or tuple, as a dict key, and append each word to the list stored under its key.
:::

:::solution
```python
def group_anagrams(words):
    groups = {}
    for w in words:
        key = "".join(sorted(w))          # a canonical form: equal for all anagrams
        groups.setdefault(key, []).append(w)
    return list(groups.values())
```
A **canonical form** turns "are these equivalent?" into "are these equal?", and equality is what
hash tables are good at. Sorting each word costs $O(L \log L)$ and each dict operation is $O(1)$
expected; since dicts keep insertion order, the groups come out in order of first appearance.
Comparing all pairs would be $O(n^2 L)$.
:::
:::

:::exercise [medium] Chaining with resizing in both directions
Here is a chaining map without deletion or resizing. Add `__delitem__` (raise `KeyError` if
absent), make `__setitem__` double the number of buckets when the load factor exceeds 0.75, and
make `__delitem__` halve it (never below 8 buckets) when the load factor drops below 0.125.

```python starter
class HashMap:
    def __init__(self):
        self._b = [[] for _ in range(8)]
        self._n = 0

    def __len__(self):
        return self._n

    def _chain(self, key):
        return self._b[hash(key) % len(self._b)]

    def __getitem__(self, key):
        for k, v in self._chain(key):
            if k == key:
                return v
        raise KeyError(key)

    def __setitem__(self, key, value):
        chain = self._chain(key)
        for i, (k, _) in enumerate(chain):
            if k == key:
                chain[i] = (key, value)
                return
        chain.append((key, value))
        self._n += 1
        # resize here

    def __delitem__(self, key):
        pass
```

```python tests
m = HashMap()
for i in range(100):
    m[i] = i * i
assert len(m) == 100 and m[7] == 49
assert len(m._b) >= 100 / 0.75, "should have grown to keep load factor <= 0.75"
for i in range(0, 100, 2):
    del m[i]
assert len(m) == 50 and m[7] == 49
try:
    m[8]
    assert False, "deleted key should raise KeyError"
except KeyError:
    pass
try:
    del m[1000]
    assert False, "deleting a missing key should raise KeyError"
except KeyError:
    pass
for i in range(1, 100, 2):
    del m[i]
assert len(m) == 0 and len(m._b) == 8, "should shrink back to 8 buckets"
import random
ref, t = {}, HashMap()
for _ in range(5000):
    k = random.randint(0, 300)
    if k in ref and random.random() < 0.5:
        del ref[k]; del t[k]
    else:
        ref[k] = t[k] = random.random()
assert len(t) == len(ref) and all(t[k] == v for k, v in ref.items())
assert len(t) / len(t._b) <= 0.75
```

:::hint
Write one helper `_resize(new_m)` that rebuilds the buckets and rehashes every pair, and call it
from both methods. Changing the number of buckets changes `hash(k) % len(self._b)`, so every pair
must be re-inserted, not copied bucket by bucket.
:::

:::solution
```python
class HashMap:
    def __init__(self):
        self._b = [[] for _ in range(8)]
        self._n = 0

    def __len__(self):
        return self._n

    def _chain(self, key):
        return self._b[hash(key) % len(self._b)]

    def __getitem__(self, key):
        for k, v in self._chain(key):
            if k == key:
                return v
        raise KeyError(key)

    def _resize(self, new_m):
        old = self._b
        self._b = [[] for _ in range(new_m)]
        for chain in old:
            for k, v in chain:
                self._b[hash(k) % new_m].append((k, v))

    def __setitem__(self, key, value):
        chain = self._chain(key)
        for i, (k, _) in enumerate(chain):
            if k == key:
                chain[i] = (key, value)
                return
        chain.append((key, value))
        self._n += 1
        if self._n > 0.75 * len(self._b):
            self._resize(2 * len(self._b))

    def __delitem__(self, key):
        chain = self._chain(key)
        for i, (k, _) in enumerate(chain):
            if k == key:
                chain.pop(i)
                self._n -= 1
                if len(self._b) > 8 and self._n < 0.125 * len(self._b):
                    self._resize(len(self._b) // 2)
                return
        raise KeyError(key)
```
The thresholds 0.75 and 0.125 leave a wide gap, for the reason in lesson 1: after either resize
the load factor is near the middle of the band, so many operations must happen before the next
resize, and they pay for it. Rehashing is unavoidable because a key's bucket depends on the
number of buckets.
:::
:::

:::exercise [medium] Two sum in one pass
Write `two_sum(nums, target)` returning a pair of indices `(i, j)` with `i < j` and
`nums[i] + nums[j] == target`, choosing the pair with the smallest `j` (and, for that `j`, any
valid `i`), or `None` if there is none. It must be expected $O(n)$.

```python starter
def two_sum(nums, target):
    pass
```

```python tests
r = two_sum([2, 7, 11, 15], 9)
assert r == (0, 1)
assert two_sum([3, 3], 6) == (0, 1), "the same value twice"
assert two_sum([3], 6) is None, "an item cannot pair with itself"
assert two_sum([1, 2, 3], 100) is None
r = two_sum([5, 1, 4, 9, 6], 10)
assert r is not None and r[1] == 3 and [5, 1, 4, 9, 6][r[0]] == 1, "smallest j is 3 (1 + 9)"
import random, time
big = random.sample(range(10**9), 200_000)
t = time.perf_counter(); two_sum(big, -1)
assert time.perf_counter() - t < 2, "should be linear time"
```

:::hint
Scan left to right. For each `nums[j]`, the partner you need is `target - nums[j]`. Keep a dict
from each value already seen to its index; if the partner is in it, you are done. Check before
adding `nums[j]` itself, so an item never pairs with itself.
:::

:::solution
```python
def two_sum(nums, target):
    seen = {}                        # value -> an index where it appeared
    for j, x in enumerate(nums):
        need = target - x
        if need in seen:
            return (seen[need], j)
        seen[x] = j
    return None
```
Each step does two expected-$O(1)$ dict operations, so the whole scan is expected $O(n)$. The
first `j` at which a partner exists is the first time we return, so it is the smallest. The
quadratic alternative tries every pair; sorting with two pointers (from *Choosing the right
algorithm*) is $O(n \log n)$ and loses the original indices unless you carry them along.
:::
:::

:::exercise [hard] Linear probing with tombstones
Implement `ProbingMap` with open addressing and linear probing: `__setitem__`, `__getitem__`,
`__delitem__` (with tombstones), `__contains__` and `__len__`. Keep the load factor, counting
tombstones as used slots, at most 0.5 by doubling and rebuilding (which also clears tombstones).

```python starter
EMPTY = object()      # never used
TOMB = object()       # deleted: keep probing past it

class ProbingMap:
    def __init__(self, m=8):
        self._keys = [EMPTY] * m
        self._vals = [None] * m
        self._n = 0            # live keys
        self._used = 0         # live keys + tombstones

    def __len__(self):
        return self._n

    # your methods here
```

```python tests
p = ProbingMap()
for i in range(50):
    p[f"k{i}"] = i
assert len(p) == 50 and p["k31"] == 31 and "k49" in p and "zzz" not in p
p["k3"] = -3
assert p["k3"] == -3 and len(p) == 50
del p["k3"]
assert "k3" not in p and len(p) == 49
try:
    p["k3"]
    assert False, "deleted key should raise KeyError"
except KeyError:
    pass
try:
    del p["nope"]
    assert False
except KeyError:
    pass
class Same:                      # every key collides: a hard test for probing
    def __init__(self, x): self.x = x
    def __hash__(self): return 1
    def __eq__(self, o): return isinstance(o, Same) and o.x == self.x
q = ProbingMap()
ks = [Same(i) for i in range(20)]
for k in ks:
    q[k] = k.x
del q[ks[5]]
assert q[ks[19]] == 19, "a tombstone must not stop the probe"
assert Same(5) not in q
q[Same(5)] = 55
assert q[ks[5]] == 55 and len(q) == 20
import random
ref, t = {}, ProbingMap()
for _ in range(20000):
    k = random.randint(0, 500)
    if k in ref and random.random() < 0.5:
        del ref[k]; del t[k]
    else:
        ref[k] = t[k] = random.random()
assert len(t) == len(ref) and all(t[k] == v for k, v in ref.items())
assert all((k in t) == (k in ref) for k in range(600))
assert t._used <= 0.5 * len(t._keys)
```

:::hint
Write one helper `_find(key)` that probes from `hash(key) % m` and returns `(index, found)`:
the key's index if present; otherwise the index where it should be inserted, which is the
**first tombstone** passed, or else the empty slot that ended the search. Lookups and deletions
use the first half of the answer, insertions the second. Rebuild by re-inserting every live key
into a fresh table of twice the size.
:::

:::solution
```python
EMPTY = object()      # never used
TOMB = object()       # deleted: keep probing past it

class ProbingMap:
    def __init__(self, m=8):
        self._keys = [EMPTY] * m
        self._vals = [None] * m
        self._n = 0            # live keys
        self._used = 0         # live keys + tombstones

    def __len__(self):
        return self._n

    def _find(self, key):
        m = len(self._keys)
        i = hash(key) % m
        first_tomb = None
        while True:
            k = self._keys[i]
            if k is EMPTY:
                return (first_tomb if first_tomb is not None else i), False
            if k is TOMB:
                if first_tomb is None:
                    first_tomb = i
            elif k == key:
                return i, True
            i = (i + 1) % m

    def __getitem__(self, key):
        i, found = self._find(key)
        if not found:
            raise KeyError(key)
        return self._vals[i]

    def __contains__(self, key):
        return self._find(key)[1]

    def __setitem__(self, key, value):
        i, found = self._find(key)
        if found:
            self._vals[i] = value
            return
        if self._keys[i] is EMPTY:
            self._used += 1               # reusing a tombstone does not use a new slot
        self._keys[i], self._vals[i] = key, value
        self._n += 1
        if self._used > 0.5 * len(self._keys):
            self._rebuild(2 * len(self._keys))

    def __delitem__(self, key):
        i, found = self._find(key)
        if not found:
            raise KeyError(key)
        self._keys[i], self._vals[i] = TOMB, None
        self._n -= 1                      # _used unchanged: the tombstone still occupies the slot

    def _rebuild(self, new_m):
        old = [(k, v) for k, v in zip(self._keys, self._vals) if k is not EMPTY and k is not TOMB]
        self._keys, self._vals = [EMPTY] * new_m, [None] * new_m
        self._n = self._used = 0
        for k, v in old:
            self[k] = v
```
`EMPTY` and `TOMB` are unique sentinel objects compared with `is`, so no real key can be mistaken
for them. The probe loop always terminates because the load factor (tombstones included) is at
most 0.5, so empty slots exist. Counting tombstones in `_used` matters: a table that only ever
inserts and deletes would otherwise fill with tombstones, and every unsuccessful search would walk
the whole array.
:::
:::

:::exercise [hard] Rabin-Karp substring search
Write `find_all(text, pattern)` returning every index where `pattern` occurs in `text`, using a
**rolling** polynomial hash: compute the hash of each length-$L$ window of `text` from the
previous window's hash in $O(1)$, compare it with the pattern's hash, and only on a hash match
confirm with a real string comparison. Expected time $O(n + L)$ when there are few matches.

```python starter
def find_all(text, pattern, B=256, M=1_000_000_007):
    pass
```

```python tests
assert find_all("abracadabra", "abra") == [0, 7]
assert find_all("aaaaa", "aa") == [0, 1, 2, 3], "overlapping matches"
assert find_all("hello", "xyz") == []
assert find_all("abc", "abcd") == [], "pattern longer than text"
assert find_all("abc", "") == [0, 1, 2, 3], "the empty pattern matches everywhere"
assert find_all("mississippi", "issi") == [1, 4]
import random
txt = "".join(random.choice("ab") for _ in range(3000))
for pat in ["ab", "aba", "bbbb", "abababa"]:
    assert find_all(txt, pat) == [i for i in range(len(txt) - len(pat) + 1) if txt.startswith(pat, i)]
assert find_all("aXbXc", "X", B=2, M=3) == [1, 3], "a tiny modulus causes false hash matches: confirm them"
```

:::hint
With $h(s_i \dots s_{i+L-1}) = \sum_j s_{i+j} B^{L-1-j} \bmod M$, moving the window one step right
means: subtract the leaving character times $B^{L-1}$, multiply by $B$, add the entering
character, all modulo $M$. Precompute $B^{L-1} \bmod M$ with `pow(B, L - 1, M)`. Handle the empty
pattern before anything else.
:::

:::solution
```python
def find_all(text, pattern, B=256, M=1_000_000_007):
    n, L = len(text), len(pattern)
    if L == 0:
        return list(range(n + 1))
    if L > n:
        return []
    high = pow(B, L - 1, M)               # weight of the leaving character
    hp = hw = 0
    for k in range(L):
        hp = (hp * B + ord(pattern[k])) % M
        hw = (hw * B + ord(text[k])) % M
    out = []
    for i in range(n - L + 1):
        if hw == hp and text[i:i + L] == pattern:     # confirm: hashes can collide
            out.append(i)
        if i + L < n:                                 # roll the window one step right
            hw = ((hw - ord(text[i]) * high) * B + ord(text[i + L])) % M
    return out
```
Rolling the hash makes each window cost $O(1)$ instead of $O(L)$. Equal strings always have equal
hashes, so no match is missed; unequal strings occasionally share a hash, so each hash match is
confirmed. With a large prime modulus, false matches are rare (about one window in $M$), giving
expected $O(n + L)$ time. The last test uses a deliberately tiny modulus to force false matches
and check the confirmation step. Python's `%` always returns a non-negative result, so the
subtraction cannot leave a negative hash; in C or Java you would add $M$ first. This algorithm is
due to Michael Rabin and Richard Karp (1987), and the rolling hash idea is also used to find
duplicate blocks of data in backup and file-synchronisation tools.
:::
:::

:::summary
- A **hash table** computes a key's position: bucket $h(k) \bmod m$. A **hash function** must be deterministic, consistent with `==`, uniform and fast.
- **Collisions** are unavoidable; by the **birthday paradox** they start after about $\sqrt{2m}$ keys. The expected number of colliding pairs is $n(n-1)/(2m)$.
- **Separate chaining** keeps a list per bucket; expected cost $\Theta(1 + \alpha)$ with **load factor** $\alpha = n/m$. **Linear probing** stores entries in the array, needs **tombstones** for deletion, and degrades sharply as $\alpha \to 1$ because of **clustering**.
- Resizing by doubling keeps $\alpha$ bounded, so operations are $O(1)$ **expected** (amortised for inserts); the worst case is $\Theta(n)$.
- Python's `dict` and `set` are open-addressing tables with randomised string hashing (against **hash flooding**); dicts keep insertion order.
- Keys must be **hashable**: immutable, with `__hash__` consistent with `__eq__`.
:::
