---
title: "Suffix arrays and tries"
minutes: 90
objectives:
  - "Implement a trie and use it for prefix search and autocomplete"
  - "Define the suffix array of a string, build it by prefix doubling, and search it with binary search"
  - "Compute the LCP array with Kasai's algorithm and prove that it runs in linear time"
  - "Use suffix and LCP arrays to count distinct substrings and find longest repeated and longest common substrings"
---

Lesson 3 searched a text for one pattern in $O(n + m)$ time. That is optimal for one
search, but it reads the whole text every time. A search engine, a genome browser or a
plagiarism checker asks *millions* of questions of the *same* text: does this phrase occur?
how often? what is the longest passage these two essays share? For those you want to
spend some time once, **preprocessing** the text into an index, and then answer each
question in time that depends on the *pattern*, not on the text. This lesson builds the two
classic indexes: the **trie**, for a dictionary of many words, and the **suffix array**,
for all the substrings of one long text. The suffix array is a sorted list of integers, yet
with one extra array it answers questions that seem to need $\Theta(n^2)$ work, such as
"how many different substrings does this text contain?", in linear time.

## Tries: a tree of prefixes

A **trie** (from re*trie*val, usually pronounced "try") stores a set of strings as a rooted
tree. Each edge is labelled with one character, each node stands for the string spelled by
the path from the root to it, and nodes where a stored word ends are marked. Words that
share a prefix share the path for that prefix:

```text
            (root)
           /   |   \
          c    d    t
          |    |    |
          a    o    o
        / | \   \    \
       r  t  b   g*   p*
       *  *  *
  stored: car, cat, cab, dog, top      (* marks the end of a word)
```

To **insert** a word, walk down from the root following its characters, creating missing
nodes, and mark the last node. To **search**, walk down; the word is present if the walk
succeeds and ends on a marked node. Both take $O(L)$ time for a word of length $L$,
independent of how many words are stored. The real strength is **prefix queries**: all
words starting with "ca" live in the subtree below the node for "ca".

```python run
class Trie:
    def __init__(self):
        self.root = {}                      # node: dict char -> child node
        self.END = "$end"                   # key marking that a word ends here
        self.COUNT = "$count"               # how many words pass through this node

    def insert(self, word):
        node = self.root
        node[self.COUNT] = node.get(self.COUNT, 0) + 1
        for ch in word:
            node = node.setdefault(ch, {})
            node[self.COUNT] = node.get(self.COUNT, 0) + 1
        node[self.END] = True

    def _walk(self, prefix):
        node = self.root
        for ch in prefix:
            if ch not in node:
                return None
            node = node[ch]
        return node

    def contains(self, word):
        node = self._walk(word)
        return node is not None and node.get(self.END, False)

    def count_prefix(self, prefix):
        node = self._walk(prefix)
        return 0 if node is None else node.get(self.COUNT, 0)

    def complete(self, prefix, limit=5):
        """Up to `limit` stored words that start with prefix, in alphabetical order."""
        node, out = self._walk(prefix), []
        def dfs(node, path):
            if len(out) >= limit:
                return
            if node.get(self.END):
                out.append(path)
            for ch in sorted(k for k in node if not k.startswith("$")):
                dfs(node[ch], path + ch)
        if node is not None:
            dfs(node, prefix)
        return out

t = Trie()
for w in ["car", "cat", "cab", "cabbage", "card", "care", "dog", "top"]:
    t.insert(w)
print(t.contains("car"), t.contains("ca"), t.contains("cabbag"))
print("words starting with 'ca':", t.count_prefix("ca"))
print("autocomplete 'car':", t.complete("car"))
```

The keys `"$end"` and `"$count"` cannot clash with real characters because they are longer
than one character. Tries cost memory: one node per character of every stored word that is
not shared, and in Python each node is a dictionary. **Compressed tries** (radix trees, or
PATRICIA trees) merge chains of single-child nodes into one edge labelled with a whole
string, so the number of nodes is at most about twice the number of words. Routers store
IP address prefixes this way for longest-prefix matching, and the **Aho-Corasick** automaton
mentioned in lesson 3 is a trie of patterns with KMP-style failure links added.

## From tries to suffixes

Here is the key observation for indexing a single text $s$ of length $n$:

> **Every substring of $s$ is a prefix of some suffix of $s$.**

The substring $s[i : j]$ is the first $j - i$ characters of the suffix $s[i:]$. So if we
build a trie of all $n$ suffixes (a **suffix trie**), then "does $P$ occur in $s$?" is "can I
walk $P$ down from the root?", in $O(m)$ time. The trouble is size: the suffixes have total
length $n(n+1)/2$, and a suffix trie can have $\Theta(n^2)$ nodes. Compressing single-child
chains gives the **suffix tree**, which has $O(n)$ nodes and can be built in $O(n)$ time
(Peter Weiner, 1973; Esko Ukkonen's online algorithm, 1995). Suffix trees are powerful but
intricate and memory-hungry, typically 10 to 20 bytes or more per text character.

In 1990 Udi Manber and Gene Myers proposed a much leaner alternative. Keep only the
*order* of the suffixes.

## Suffix arrays

The **suffix array** of $s$ is the list of starting positions of its suffixes, sorted in
lexicographic (dictionary) order of the suffixes. For $s = \texttt{banana}$:

| rank | start | suffix |
|---|---|---|
| 0 | 5 | a |
| 1 | 3 | ana |
| 2 | 1 | anana |
| 3 | 0 | banana |
| 4 | 4 | na |
| 5 | 2 | nana |

so $\text{SA} = [5, 3, 1, 0, 4, 2]$. A shorter string that is a prefix of a longer one sorts
first ("a" before "ana"), as in a dictionary. The array is $n$ integers: 4 bytes per
character for texts under 4 GB, a fraction of a suffix tree.

**Searching.** All suffixes that begin with $P$ are *consecutive* in the suffix array,
because they share the prefix $P$ and sorted order groups strings with a common prefix
together. So binary search (dsa-130) for the first suffix $\ge P$ and the first suffix whose
first $m$ characters are $> P$; the occurrences are exactly the positions in between. Each
comparison of $P$ with a suffix costs $O(m)$, so a search costs $O(m \log n)$, and counting
the occurrences costs no more however many there are.

```python run
def suffix_array_naive(s):
    return sorted(range(len(s)), key=lambda i: s[i:])

def occurrences(s, sa, p):
    """All start positions of p in s, using binary search on the suffix array."""
    m = len(p)
    lo, hi = 0, len(sa)
    while lo < hi:                          # first suffix whose first m chars are >= p
        mid = (lo + hi) // 2
        if s[sa[mid]:sa[mid] + m] < p:
            lo = mid + 1
        else:
            hi = mid
    start = lo
    hi = len(sa)
    while lo < hi:                          # first suffix whose first m chars are > p
        mid = (lo + hi) // 2
        if s[sa[mid]:sa[mid] + m] <= p:
            lo = mid + 1
        else:
            hi = mid
    return sorted(sa[start:lo])

s = "banana"
sa = suffix_array_naive(s)
print("SA:", sa)
for i in sa:
    print(f"  {i}: {s[i:]}")
for p in ["ana", "na", "ban", "nab", "a"]:
    print(f"occurrences of {p!r}:", occurrences(s, sa, p))
```

Comparing the slice `s[sa[mid]:sa[mid] + m]` with `p` compares only the first $m$ characters
of the suffix, which is what "begins with" needs.

## Building the suffix array by prefix doubling

The naive construction sorts $n$ strings of average length $n/2$; comparisons can cost
$\Theta(n)$ each (think of $\texttt{aaaa\dots a}$), so it is $O(n^2 \log n)$ in the worst
case. **Prefix doubling** (Manber and Myers' original method, also due to Karp, Miller and
Rosenberg, 1972) sorts suffixes by their first $1, 2, 4, 8, \dots$ characters, reusing each
round's result in the next.

Let $\text{rank}_k(i)$ be the position of the $k$-character prefix of suffix $i$ among all
distinct $k$-character prefixes (equal prefixes get equal ranks; a suffix shorter than $k$
uses what it has). The trick:

> The first $2k$ characters of suffix $i$ are its first $k$ characters followed by the
> first $k$ characters of suffix $i + k$.

So comparing two suffixes on their first $2k$ characters is the same as comparing the
*pairs* $(\text{rank}_k(i), \text{rank}_k(i+k))$ lexicographically, using $-1$ when $i + k$
runs past the end (an absent tail sorts first). Each round is one sort of $n$ pairs of
integers, and after $\lceil \log_2 n \rceil$ rounds every prefix that matters has been
compared, so all ranks are distinct. With Python's sort that is $O(n \log n)$ per round and
$O(n \log^2 n)$ in total; with radix sort (dsa-231 lesson 3) each round is $O(n)$, giving
$O(n \log n)$.

```python run
def suffix_array(s):
    n = len(s)
    if n == 0:
        return []
    rank = [ord(c) for c in s]                 # round 0: rank by first character
    sa = list(range(n))
    k = 1
    while True:
        key = lambda i: (rank[i], rank[i + k] if i + k < n else -1)
        sa.sort(key=key)
        new = [0] * n
        for j in range(1, n):                  # equal keys share a rank
            new[sa[j]] = new[sa[j - 1]] + (key(sa[j]) != key(sa[j - 1]))
        rank = new
        if rank[sa[-1]] == n - 1:              # all ranks distinct: done
            return sa
        k *= 2

import random
rng = random.Random(0)
for _ in range(2000):
    s = "".join(rng.choice("ab") for _ in range(rng.randint(0, 25)))
    assert suffix_array(s) == sorted(range(len(s)), key=lambda i: s[i:])
print("prefix doubling agrees with naive sorting on 2,000 random strings")
print(suffix_array("banana"), suffix_array("mississippi"))
```

:::theorem Prefix doubling is correct
After the round with step $k$, the array is sorted by the first $2k$ characters of each
suffix, and $\text{rank}$ gives equal numbers exactly to suffixes with equal $2k$-prefixes.
:::

:::proof
By induction on the rounds. Initially ranks compare first characters. Suppose $\text{rank}_k$
correctly orders suffixes by their first $k$ characters. For suffixes $i$ and $j$, write
$A$, $B$ for their first $k$ characters and $A'$, $B'$ for the next $k$ (the first $k$ of
suffixes $i + k$ and $j + k$, possibly shorter or empty). Lexicographic order on $AA'$ versus
$BB'$ compares $A$ with $B$ first and, only if they are equal, $A'$ with $B'$. The pair key
does exactly this, because $\text{rank}_k$ orders $A$ against $B$ and $A'$ against $B'$
correctly, and the $-1$ for an empty tail sorts a shorter string before its extensions.
Equal pairs mean equal $2k$-prefixes, so the new ranks are right. Once $2k \ge n$ every
suffix is determined by its $2k$-prefix and all ranks differ.
:::

:::aside Going deeper: linear time and the BWT
Suffix arrays can be built in $O(n)$ time. The **DC3 / skew** algorithm of Kärkkäinen and
Sanders (2003) sorts the suffixes at positions not divisible by 3 recursively and merges in
the rest; **SA-IS** (Nong, Zhang and Chan, 2009) uses "induced sorting" and is what fast
libraries such as `libsais` and `divsufsort` are built around. From the suffix array you get
the **Burrows-Wheeler transform** (BWT), the last characters of the sorted rotations, which
groups similar contexts together and is the heart of the `bzip2` compressor. Add a little
bookkeeping and you have the **FM-index** (Ferragina and Manzini, 2000), a *compressed* index
that can be smaller than the text itself; DNA read aligners such as BWA and Bowtie map
billions of short reads to the human genome with it.
:::

## The LCP array and Kasai's algorithm

Adjacent suffixes in the suffix array tend to share long prefixes, and those shared lengths
are where the interesting questions live. The **LCP array** stores, for each rank $r \ge 1$,
the length of the **longest common prefix** of the suffixes at ranks $r - 1$ and $r$:
$$\text{LCP}[r] = \text{lcp}\big(s[\text{SA}[r-1]:],\ s[\text{SA}[r]:]\big), \qquad \text{LCP}[0] = 0.$$
For banana: a / ana / anana / banana / na / nana gives $\text{LCP} = [0, 1, 3, 0, 0, 2]$.

Computing each entry by comparison could take $O(n)$, so $O(n^2)$ in all. In 2001 Toru
Kasai and co-authors noticed that if you visit suffixes in **text order** $i = 0, 1, 2,
\dots$ instead of sorted order, the LCP values can drop by at most one at each step.

:::theorem Kasai's lemma
Let suffix $i$ have rank $r > 0$ and $\text{LCP}[r] = h > 0$. Then the suffix $i + 1$, at
its own rank $r'$, has $\text{LCP}[r'] \ge h - 1$.
:::

:::proof
Let $j$ be the suffix just before $i$ in sorted order, so suffixes $j$ and $i$ share their
first $h \ge 1$ characters and $s[j:] < s[i:]$. Dropping the shared first character,
suffixes $j + 1$ and $i + 1$ share their first $h - 1$ characters and still
$s[j+1:] < s[i+1:]$. So suffix $j + 1$ sorts somewhere *before* suffix $i + 1$. Every suffix
sorted between them is squeezed between two strings that start with the same $h - 1$
characters, so it starts with them too. In particular, the suffix immediately before
$i + 1$ shares at least $h - 1$ characters with it.
:::

So Kasai's algorithm keeps a running value $h$, starts each comparison at $h$ instead of 0,
and decreases $h$ by one before moving to the next suffix:

```python run
def suffix_array(s):
    n = len(s)
    if n == 0:
        return []
    rank, sa, k = [ord(c) for c in s], list(range(n)), 1
    while True:
        key = lambda i: (rank[i], rank[i + k] if i + k < n else -1)
        sa.sort(key=key)
        new = [0] * n
        for j in range(1, n):
            new[sa[j]] = new[sa[j - 1]] + (key(sa[j]) != key(sa[j - 1]))
        rank = new
        if rank[sa[-1]] == n - 1:
            return sa
        k *= 2

def lcp_array(s, sa):
    n = len(s)
    rank = [0] * n
    for r, i in enumerate(sa):
        rank[i] = r
    lcp, h = [0] * n, 0
    for i in range(n):                       # suffixes in text order
        if rank[i] > 0:
            j = sa[rank[i] - 1]              # the suffix sorted just before i
            while i + h < n and j + h < n and s[i + h] == s[j + h]:
                h += 1
            lcp[rank[i]] = h
            if h > 0:
                h -= 1                       # Kasai's lemma: lose at most one
        else:
            h = 0
    return lcp

s = "banana"
sa = suffix_array(s)
print("SA :", sa)
print("LCP:", lcp_array(s, sa))
```

The running time is $O(n)$: $h$ never exceeds $n$, it decreases at most once per suffix
(at most $n$ times in total), so it increases at most $2n$ times, and each successful
character comparison is one increase. (Resetting $h = 0$ at rank 0 is also fine: that
happens once.)

## What suffix and LCP arrays answer

Three classic questions become one-liners.

**Number of distinct substrings.** List all substrings as prefixes of suffixes in sorted
order. Suffix $\text{SA}[r]$ has $n - \text{SA}[r]$ prefixes, and the first $\text{LCP}[r]$
of them already appeared as prefixes of the previous suffix (and only those: anything
counted earlier and shared with this suffix is also shared with the previous one, by the
squeezing argument above). So
$$\#\{\text{distinct substrings}\} = \frac{n(n+1)}{2} - \sum_{r} \text{LCP}[r].$$

**Longest repeated substring.** A substring occurring twice is a common prefix of two
different suffixes. The longest common prefix of two suffixes is the minimum of the LCP
values between them in sorted order, so the best pair is adjacent: the answer has length
$\max_r \text{LCP}[r]$, starting at $\text{SA}[r]$.

**Longest common substring of two strings $a$ and $b$.** Build the arrays for
$a + \texttt{\#} + b$, where $\texttt{\#}$ is in neither string. A common substring is a
common prefix of a suffix starting in $a$ and one starting in $b$; take the maximum LCP over
adjacent ranks whose suffixes come from *different* strings. The separator stops a match
running from $a$ into $b$. This is the core of the plagiarism detector in this module's
project.

:::example Counting and repeating in "banana"
**Problem.** Using the suffix and LCP arrays, count the distinct substrings of
$\texttt{banana}$ and find its longest repeated substring. Check against brute force.

**Plan.** $\text{SA} = [5, 3, 1, 0, 4, 2]$ and $\text{LCP} = [0, 1, 3, 0, 0, 2]$ from above.
Apply the two formulas.

**Solution.**

1. $n = 6$, so there are $6 \cdot 7 / 2 = 21$ substrings counted with repetition (as
   positions).
2. $\sum \text{LCP} = 0 + 1 + 3 + 0 + 0 + 2 = 6$.
3. Distinct substrings: $21 - 6 = 15$.
4. $\max \text{LCP} = 3$ at rank 2, where $\text{SA}[2] = 1$: the substring $s[1:4] =
   \texttt{ana}$. It occurs at positions 1 and 3 (overlapping).

```python run
def suffix_array(s):
    return sorted(range(len(s)), key=lambda i: s[i:])     # fine for small examples

def lcp_array(s, sa):
    n = len(s)
    rank = [0] * n
    for r, i in enumerate(sa):
        rank[i] = r
    lcp, h = [0] * n, 0
    for i in range(n):
        if rank[i] > 0:
            j = sa[rank[i] - 1]
            while i + h < n and j + h < n and s[i + h] == s[j + h]:
                h += 1
            lcp[rank[i]] = h
            h = max(h - 1, 0)
        else:
            h = 0
    return lcp

s = "banana"
sa = suffix_array(s)
lcp = lcp_array(s, sa)
n = len(s)
print("distinct substrings:", n * (n + 1) // 2 - sum(lcp))
print("brute force:        ", len({s[i:j] for i in range(n) for j in range(i + 1, n + 1)}))
r = max(range(n), key=lambda r: lcp[r])
print("longest repeat:", repr(s[sa[r]:sa[r] + lcp[r]]))
```

**Check.** Brute force over all $O(n^2)$ substrings also finds 15, and "ana" is indeed the
longest substring occurring twice ("anan" occurs once).
:::

:::example The longest passage two essays share
**Problem.** Two student essays are suspiciously similar. Find the longest passage they
share, character for character.

**Plan.** Join them with a separator that occurs in neither, build the suffix and LCP
arrays, and take the largest LCP between adjacent suffixes from different essays. Check
with a dynamic programming brute force (dsa-231 lesson 6's longest common substring
recurrence).

**Solution.**

```python run
def suffix_array(s):
    n = len(s)
    if n == 0:
        return []
    rank, sa, k = [ord(c) for c in s], list(range(n)), 1
    while True:
        key = lambda i: (rank[i], rank[i + k] if i + k < n else -1)
        sa.sort(key=key)
        new = [0] * n
        for j in range(1, n):
            new[sa[j]] = new[sa[j - 1]] + (key(sa[j]) != key(sa[j - 1]))
        rank = new
        if rank[sa[-1]] == n - 1:
            return sa
        k *= 2

def lcp_array(s, sa):
    n = len(s)
    rank = [0] * n
    for r, i in enumerate(sa):
        rank[i] = r
    lcp, h = [0] * n, 0
    for i in range(n):
        if rank[i] > 0:
            j = sa[rank[i] - 1]
            while i + h < n and j + h < n and s[i + h] == s[j + h]:
                h += 1
            lcp[rank[i]] = h
            h = max(h - 1, 0)
        else:
            h = 0
    return lcp

def longest_common_substring(a, b):
    u = a + "\0" + b                      # "\0" occurs in neither essay
    sa = suffix_array(u)
    lcp = lcp_array(u, sa)
    best, where = 0, 0
    for r in range(1, len(u)):
        i, j = sa[r - 1], sa[r]
        if (i < len(a)) != (j < len(a)):  # one suffix from each essay
            if lcp[r] > best:
                best, where = lcp[r], min(i, j)
    return a[where:where + best]

def lcs_dp(a, b):                         # O(|a||b|) reference
    best, end = 0, 0
    prev = [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best, end = cur[j], i
        prev = cur
    return a[end - best:end]

essay1 = ("Graphs model networks of every kind. The maximum flow in a network equals "
          "the capacity of its minimum cut, a fact proved by Ford and Fulkerson in 1956.")
essay2 = ("As Ford and Fulkerson showed, the maximum flow in a network equals the "
          "capacity of its minimum cut. This duality has many applications.")
shared = longest_common_substring(essay1, essay2)
print(repr(shared), len(shared))
print("DP agrees on the length:", len(lcs_dp(essay1, essay2)) == len(shared))
```

1. The joined string has about 230 characters; building both arrays is near-instant.
2. Adjacent suffixes from different essays with the largest LCP give the shared passage:
   "he maximum flow in a network equals the capacity of its minimum cut", 67 characters
   (the "t" of "the" is capitalised in one essay and not the other, so it is not shared).

**Check.** The quadratic dynamic programme finds a common substring of the same length.
For two 100,000-character documents the DP needs $10^{10}$ steps; the suffix-array method
needs a few million.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Sorting with `key=lambda i: s[i:]` on long texts.** Each key is a copy of the suffix,
   so this uses $\Theta(n^2)$ memory and time. It is a fine test oracle and a bad index.
2. **Forgetting that occurrences are a range.** You do not need to search for each
   occurrence; two binary searches give the whole block.
3. **A separator that occurs in the text, or the same separator twice.** For several
   documents, use a different separator for each (or track document boundaries when
   computing LCPs), or matches can run across boundaries.
4. **LCP between non-adjacent suffixes.** $\text{LCP}[r]$ is about ranks $r-1$ and $r$ only;
   for ranks $p < q$ the common prefix is $\min(\text{LCP}[p+1..q])$, a range-minimum query.
5. **Off-by-one in Kasai.** Decrease $h$ *after* recording it, and never below 0.
6. **Trie end markers.** A node existing does not mean a word ends there ("ca" in a trie
   holding "car"); keep an explicit end flag.
:::

:::quiz Quick check
- q: "What is the suffix array of `abab`?"
  options: ["`[2, 0, 3, 1]`", "`[0, 2, 1, 3]`", "`[0, 1, 2, 3]`", "`[3, 1, 2, 0]`"]
  answer: A
  solution: |
    1. The suffixes are 0: `abab`, 1: `bab`, 2: `ab`, 3: `b`.
    2. Sorted: `ab` (2) < `abab` (0) < `b` (3) < `bab` (1), since a prefix sorts before its extensions.
    3. So the suffix array is `[2, 0, 3, 1]`: **A**.
    4. B puts `abab` before `ab`, forgetting that a prefix comes first; C is text order; D is not sorted.
- q: "A text of length 1,000,000 has its suffix array built. How long does it take to count the occurrences of a pattern of length 20?"
  options: ["$O(20 \\log 1{,}000{,}000)$ character comparisons, however many occurrences there are", "$O(1{,}000{,}000)$, one pass over the text", "$O(\\text{number of occurrences})$", "$O(20)$"]
  answer: A
  solution: |
    1. Occurrences form one block in the suffix array, found by two binary searches.
    2. Each binary search makes $O(\log n)$ steps of $O(m)$ comparisons: $O(m \log n)$, about $20 \times 20 = 400$ comparisons here.
    3. Counting is then the difference of two indices, so the number of occurrences does not matter: **A**.
    4. B is lesson 3's single search; C would be the cost of *listing* them; D needs a suffix tree (or extra LCP tricks).
- q: "For `banana` the LCP array is `[0, 1, 3, 0, 0, 2]`. Which statements are true? Select all that apply."
  type: multi
  options: ["It has 15 distinct substrings", "Its longest repeated substring has length 3", "Its longest repeated substring is `nan`", "The sum of the LCP array counts substring occurrences that are repeats of earlier ones in sorted order"]
  answer: [A, B, D]
  solution: |
    1. A: $6 \cdot 7/2 - (0+1+3+0+0+2) = 21 - 6 = 15$.
    2. B: the maximum LCP is 3.
    3. C is false: the maximum LCP is between `ana` and `anana`, so the repeat is `ana`; `nan` occurs once.
    4. D: each $\text{LCP}[r]$ counts the prefixes of suffix $\text{SA}[r]$ already seen as prefixes of the previous suffix, which is exactly why subtracting the sum gives the distinct count.
    5. So the answer is **A, B and D**.
- q: "In Kasai's algorithm, suffix 7 has LCP 5 with its predecessor in sorted order. What can you say about suffix 8?"
  options: ["Its LCP with its predecessor is at least 4", "Its LCP with its predecessor is exactly 4", "Its LCP with its predecessor is at most 4", "Nothing"]
  answer: A
  solution: |
    1. Kasai's lemma: dropping the first character keeps a shared prefix of length $5 - 1 = 4$ with suffix (predecessor + 1), which sorts before suffix 8.
    2. Anything between them shares those 4 characters, so the LCP of suffix 8 with its immediate predecessor is **at least** 4: **A**.
    3. It can be larger (another suffix may be even closer), so B and C are wrong.
:::

## Exercises

:::exercise [easy] A counting trie
Write a class `Trie` with `insert(word)`, `contains(word)` (is this exact word stored?) and
`count_prefix(prefix)` (how many stored words start with `prefix`; inserting the same word
twice counts twice).

```python starter
class Trie:
    def __init__(self):
        pass

    def insert(self, word):
        pass

    def contains(self, word):
        pass

    def count_prefix(self, prefix):
        pass
```

```python tests
t = Trie()
for w in ["car", "cat", "cart", "dog", "car"]:
    t.insert(w)
assert t.contains("car") and t.contains("cart") and t.contains("dog")
assert not t.contains("ca"), "a prefix is not a stored word"
assert not t.contains("cars")
assert t.count_prefix("ca") == 4, "car, cat, cart, car"
assert t.count_prefix("car") == 3
assert t.count_prefix("") == 5
assert t.count_prefix("x") == 0
t.insert("")
assert t.contains("") and t.count_prefix("") == 6
```

:::solution
```python
class Trie:
    def __init__(self):
        self.children = {}
        self.count = 0          # words passing through this node
        self.ends = 0           # words ending exactly here

    def insert(self, word):
        node = self
        node.count += 1
        for ch in word:
            if ch not in node.children:
                node.children[ch] = Trie()
            node = node.children[ch]
            node.count += 1
        node.ends += 1

    def _walk(self, prefix):
        node = self
        for ch in prefix:
            node = node.children.get(ch)
            if node is None:
                return None
        return node

    def contains(self, word):
        node = self._walk(word)
        return node is not None and node.ends > 0

    def count_prefix(self, prefix):
        node = self._walk(prefix)
        return 0 if node is None else node.count
```
Every node keeps how many inserted words pass through it, so a prefix count is one walk of
$O(|\text{prefix}|)$ steps, however many words share the prefix. Using a small class per node
instead of a dict with special keys avoids any clash with real characters.
:::
:::

:::exercise [easy] Suffix array by sorting
Write `suffix_array_naive(s)` returning the suffix array of `s` by sorting the starting
positions with the suffixes as keys.

```python starter
def suffix_array_naive(s):
    pass
```

```python tests
assert suffix_array_naive("banana") == [5, 3, 1, 0, 4, 2]
assert suffix_array_naive("abab") == [2, 0, 3, 1]
assert suffix_array_naive("") == []
assert suffix_array_naive("aaa") == [2, 1, 0], "shorter suffixes of a run sort first"
assert suffix_array_naive("mississippi") == [10, 7, 4, 1, 0, 9, 8, 6, 3, 5, 2]
```

:::solution
```python
def suffix_array_naive(s):
    return sorted(range(len(s)), key=lambda i: s[i:])
```
Python compares strings lexicographically, and a proper prefix sorts first, which is exactly
the suffix-array order. It is $O(n^2 \log n)$ in the worst case and uses quadratic memory for
the keys, but it is one line, obviously correct, and therefore the perfect test oracle.
:::
:::

:::exercise [medium] Prefix doubling
Write `suffix_array(s)` using prefix doubling. The tests compare it with sorting on random
strings and check it handles a run of 3,000 equal letters quickly (naive sorting would build
4.5 million characters of keys).

```python starter
def suffix_array(s):
    pass
```

```python tests
import random
assert suffix_array("banana") == [5, 3, 1, 0, 4, 2]
assert suffix_array("") == [] and suffix_array("z") == [0]
rng = random.Random(5)
for _ in range(2000):
    s = "".join(rng.choice("abc"[:rng.randint(1, 3)]) for _ in range(rng.randint(0, 30)))
    assert suffix_array(s) == sorted(range(len(s)), key=lambda i: s[i:]), s
assert suffix_array("a" * 3000) == list(range(2999, -1, -1))
```

:::hint
Start with `rank[i] = ord(s[i])`. In each round sort the positions by the pair
`(rank[i], rank[i + k] if i + k < n else -1)`, then give new ranks by walking the sorted list
and adding 1 whenever the pair changes. Stop when the largest rank is `n - 1`; otherwise
double `k`.
:::

:::solution
```python
def suffix_array(s):
    n = len(s)
    if n == 0:
        return []
    rank = [ord(c) for c in s]
    sa = list(range(n))
    k = 1
    while True:
        key = lambda i: (rank[i], rank[i + k] if i + k < n else -1)
        sa.sort(key=key)
        new = [0] * n
        for j in range(1, n):
            new[sa[j]] = new[sa[j - 1]] + (key(sa[j]) != key(sa[j - 1]))
        rank = new
        if rank[sa[-1]] == n - 1:
            return sa
        k *= 2
```
Round $k$ sorts by $2k$-character prefixes using the previous round's ranks for the two
halves (the theorem in the lesson). After at most $\lceil \log_2 n \rceil + 1$ rounds all ranks
are distinct. Each round sorts $n$ small tuples, so the whole thing is $O(n \log^2 n)$ with
no long string comparisons, which is why the run of 3,000 `a`s is fast.
:::
:::

:::exercise [medium] Count occurrences with a suffix array
Write `count_occurrences(s, sa, p)` returning how many times `p` (non-empty) occurs in `s`,
given the suffix array `sa`, using two binary searches. Do not scan all suffixes.

```python starter
def count_occurrences(s, sa, p):
    pass
```

```python tests
import random
def naive(t, p):
    return sum(t[i:i + len(p)] == p for i in range(len(t) - len(p) + 1))
s = "banana"
sa = [5, 3, 1, 0, 4, 2]
assert count_occurrences(s, sa, "ana") == 2
assert count_occurrences(s, sa, "a") == 3
assert count_occurrences(s, sa, "banana") == 1
assert count_occurrences(s, sa, "nab") == 0
assert count_occurrences(s, sa, "bananas") == 0
rng = random.Random(9)
for _ in range(500):
    s = "".join(rng.choice("ab") for _ in range(rng.randint(1, 30)))
    sa = sorted(range(len(s)), key=lambda i: s[i:])
    p = "".join(rng.choice("ab") for _ in range(rng.randint(1, 4)))
    assert count_occurrences(s, sa, p) == naive(s, p), (s, p)
```

:::hint
Compare `p` with `s[sa[mid]:sa[mid] + len(p)]`, the first `len(p)` characters of the suffix.
One binary search finds the first rank where that slice is `>= p`, the other the first rank
where it is `> p`. The answer is the difference.
:::

:::solution
```python
def count_occurrences(s, sa, p):
    m = len(p)
    def first(strict):
        lo, hi = 0, len(sa)
        while lo < hi:
            mid = (lo + hi) // 2
            head = s[sa[mid]:sa[mid] + m]
            if head < p or (strict and head == p):
                lo = mid + 1
            else:
                hi = mid
        return lo
    return first(True) - first(False)
```
Taking only the first $m$ characters of each suffix turns "starts with $p$" into equality, and
sorted order of suffixes is also sorted order of their $m$-character heads (truncating
preserves $\le$). So the suffixes whose head equals $p$ form a contiguous block, found in
$O(m \log n)$ time.
:::
:::

:::exercise [hard] Kasai and distinct substrings
Write `lcp_array(s, sa)` with Kasai's algorithm and `distinct_substrings(s)` returning the
number of distinct non-empty substrings of `s` in $O(n \log^2 n)$ or better (use your
suffix-array code). The tests compare with a brute-force set of substrings.

```python starter
def lcp_array(s, sa):
    pass

def distinct_substrings(s):
    pass
```

```python tests
import random
assert lcp_array("banana", [5, 3, 1, 0, 4, 2]) == [0, 1, 3, 0, 0, 2]
assert distinct_substrings("banana") == 15
assert distinct_substrings("") == 0
assert distinct_substrings("aaaa") == 4
rng = random.Random(10)
for _ in range(1000):
    s = "".join(rng.choice("abc"[:rng.randint(1, 3)]) for _ in range(rng.randint(0, 25)))
    brute = len({s[i:j] for i in range(len(s)) for j in range(i + 1, len(s) + 1)})
    assert distinct_substrings(s) == brute, s
assert distinct_substrings("ab" * 1500) == 2 * 3000 - 1, "two distinct substrings of every length except the full one"
```

:::hint
Kasai: compute `rank` (the inverse of `sa`), then for `i` in text order compare suffix `i` with
the suffix just before it, starting from the current `h`, and decrease `h` by one afterwards.
Distinct substrings: $n(n+1)/2 - \sum \text{LCP}$.
:::

:::solution
```python
def _suffix_array(s):
    n = len(s)
    if n == 0:
        return []
    rank, sa, k = [ord(c) for c in s], list(range(n)), 1
    while True:
        key = lambda i: (rank[i], rank[i + k] if i + k < n else -1)
        sa.sort(key=key)
        new = [0] * n
        for j in range(1, n):
            new[sa[j]] = new[sa[j - 1]] + (key(sa[j]) != key(sa[j - 1]))
        rank = new
        if rank[sa[-1]] == n - 1:
            return sa
        k *= 2

def lcp_array(s, sa):
    n = len(s)
    rank = [0] * n
    for r, i in enumerate(sa):
        rank[i] = r
    lcp, h = [0] * n, 0
    for i in range(n):
        if rank[i] > 0:
            j = sa[rank[i] - 1]
            while i + h < n and j + h < n and s[i + h] == s[j + h]:
                h += 1
            lcp[rank[i]] = h
            if h > 0:
                h -= 1
        else:
            h = 0
    return lcp

def distinct_substrings(s):
    n = len(s)
    sa = _suffix_array(s)
    return n * (n + 1) // 2 - sum(lcp_array(s, sa))
```
Kasai's lemma lets each comparison start where the previous one left off minus one, so the
total number of character comparisons is $O(n)$. The counting formula subtracts, for each
suffix in sorted order, the prefixes it shares with its predecessor, which are exactly the
substrings already counted. For $(\texttt{ab})^{1500}$, of length 3,000, every length $L$
from 1 to 3,000 has exactly two distinct substrings (starting with `a` or with `b`) except
$L = 3000$, which has one: $2 \cdot 3000 - 1 = 5999$, computed in well under a second
where brute force would build 4.5 million strings.
:::
:::

:::exercise [hard] Longest common substring
Write `longest_common_substring(a, b)` returning the **length** of the longest string that is
a substring of both `a` and `b`, using a suffix array and LCP array of `a + "\0" + b` (the
strings never contain `"\0"`). The tests compare with dynamic programming.

```python starter
def longest_common_substring(a, b):
    pass
```

```python tests
import random
def dp(a, b):
    best, prev = 0, [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                best = max(best, cur[j])
        prev = cur
    return best
assert longest_common_substring("xabcdy", "zzabcdq") == 4
assert longest_common_substring("abc", "def") == 0
assert longest_common_substring("", "abc") == 0
assert longest_common_substring("aaaa", "aa") == 2
rng = random.Random(12)
for _ in range(1000):
    a = "".join(rng.choice("ab") for _ in range(rng.randint(0, 15)))
    b = "".join(rng.choice("ab") for _ in range(rng.randint(0, 15)))
    assert longest_common_substring(a, b) == dp(a, b), (a, b)
```

:::hint
After building the arrays for `u = a + "\0" + b`, a suffix starts in
$a$ when its position is less than `len(a)`. Look at every adjacent pair of ranks; when one
suffix comes from `a` and the other from `b`, their LCP is a candidate. Why can the LCP not
run across the separator?
:::

:::solution
```python
def longest_common_substring(a, b):
    u = a + "\0" + b
    n = len(u)
    rank, sa, k = [ord(c) for c in u], list(range(n)), 1     # prefix doubling
    while True:
        key = lambda i: (rank[i], rank[i + k] if i + k < n else -1)
        sa.sort(key=key)
        new = [0] * n
        for j in range(1, n):
            new[sa[j]] = new[sa[j - 1]] + (key(sa[j]) != key(sa[j - 1]))
        rank = new
        if rank[sa[-1]] == n - 1:
            break
        k *= 2
    rank = [0] * n
    for r, i in enumerate(sa):
        rank[i] = r
    best, h = 0, 0
    for i in range(n):
        if rank[i] > 0:
            j = sa[rank[i] - 1]
            while i + h < n and j + h < n and u[i + h] == u[j + h]:
                h += 1
            if (i < len(a)) != (j < len(a)):        # one suffix from each string
                best = max(best, h)
            h = max(h - 1, 0)
        else:
            h = 0
    return best
```
A common substring of $a$ and $b$ is a common prefix of a suffix starting in $a$ and one
starting in $b$. For the pair with the longest such prefix, every suffix sorted between
them shares that prefix too, so somewhere in between an adjacent pair switches from one
string to the other with at least that LCP: checking adjacent cross pairs is enough. The
separator occurs once, at different offsets in different suffixes, and never in $b$, so no
common prefix of two suffixes can contain it, and every LCP measured is a genuine common
substring. (The separator itself is a suffix starting at index `len(a)`; it counts as
"from $b$" here but its LCP with anything is 0.)
:::
:::

:::summary
- A **trie** stores words along shared prefix paths: insert, search and prefix counting take $O(L)$ for a word of length $L$. Compressed tries (radix trees) and Aho-Corasick build on it.
- Every substring is a prefix of a suffix, so an index of all suffixes indexes all substrings. **Suffix trees** do this in $O(n)$ space but are heavy.
- The **suffix array** lists suffix start positions in sorted order. Occurrences of a pattern form a contiguous block, found by binary search in $O(m \log n)$.
- **Prefix doubling** sorts suffixes by $1, 2, 4, \dots$ characters using pairs of ranks: $O(n \log^2 n)$ with comparison sorting, $O(n \log n)$ with radix sort; SA-IS achieves $O(n)$.
- The **LCP array** holds longest common prefixes of adjacent sorted suffixes; **Kasai's algorithm** computes it in $O(n)$ because the LCP drops by at most one from suffix $i$ to $i+1$.
- Distinct substrings $= n(n+1)/2 - \sum \text{LCP}$; the longest repeated substring has length $\max \text{LCP}$; the longest common substring of $a$ and $b$ is the largest LCP between adjacent suffixes from different strings of $a\texttt{\#}b$.
:::
