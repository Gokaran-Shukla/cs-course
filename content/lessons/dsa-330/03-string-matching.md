---
title: "String matching"
minutes: 90
objectives:
  - "State the string-matching problem and explain why the naive algorithm can take Θ(nm) time"
  - "Implement Rabin-Karp with a rolling hash and bound its false-positive probability"
  - "Compute the prefix function and use it in the Knuth-Morris-Pratt algorithm, with a proof of linear time"
  - "Use the Z-function and the prefix function to answer questions about periods and borders"
---

A virologist has the genome of a new virus, about 30,000 letters of A, C, G and T, and a
list of short sequences known to bind a drug. A lawyer searches ten thousand contracts for
one clause. Your editor highlights every occurrence of a word as you type. All of them are
the same question: **where does this pattern occur in this text?** Python answers it in one
line, `text.find(pattern)`, and most of the time that is the right answer. But the
algorithms behind that line are some of the most elegant in computer science, and they
matter as soon as the text is a whole genome, the patterns number in thousands, or an
adversary chooses the input. In this lesson you will build three of them, prove why the
best one never looks at a text character more than twice on average, and use the same idea
to answer questions about repetition in strings.

## The problem and the naive algorithm

We have a **text** $T$ of length $n$ and a **pattern** $P$ of length $m \le n$, both strings
over some **alphabet** $\Sigma$. The pattern **occurs** at position (or **shift**) $i$ if
$T[i : i+m] = P$, that is, $T[i+j] = P[j]$ for $0 \le j < m$. The **string-matching
problem** is to report every such $i$; occurrences may overlap ("aa" occurs at 0, 1 and 2 in
"aaaa").

The **naive algorithm** tries every shift and compares character by character:

```python run
def naive(text, pattern):
    n, m = len(text), len(pattern)
    out, comparisons = [], 0
    for i in range(n - m + 1):
        j = 0
        while j < m:
            comparisons += 1
            if text[i + j] != pattern[j]:
                break
            j += 1
        if j == m:
            out.append(i)
    return out, comparisons

print(naive("abracadabra", "abra"))
print(naive("aaaa", "aa"))

# the worst case: almost-matches everywhere
text = "a" * 10_000
pattern = "a" * 49 + "b"
occ, comps = naive(text, pattern)
print("occurrences:", occ, " comparisons:", comps, " = about n*m =", len(text) * len(pattern))
```

On ordinary English text most shifts fail at the first or second character, so the naive
method is fast in practice. But on repetitive data (DNA, logs, binary files, or input
chosen by an attacker) it takes $\Theta(nm)$ time: for each of about $n$ shifts it walks
nearly the whole pattern before failing, and then **forgets everything it has learned** and
starts the next shift from scratch. Both algorithms in this lesson fix exactly that.

## Rabin-Karp: compare fingerprints, not strings

Michael Rabin and Richard Karp's idea (1987) is to give every length-$m$ window of the text
a small number, a **fingerprint**, that can be updated in $O(1)$ time as the window slides,
and to compare characters only when the fingerprints agree.

Treat a string $a_0 a_1 \dots a_{m-1}$ as the digits of a number in base $x$, reduced
modulo a large prime $p$:
$$h(a) = \left(a_0 x^{m-1} + a_1 x^{m-2} + \dots + a_{m-1}\right) \bmod p,$$
where each character is its code number. This is a **polynomial hash**. Sliding the
window one step right removes the leading digit and appends a new one:
$$h(a_1 \dots a_m) = \big((h(a_0 \dots a_{m-1}) - a_0 x^{m-1}) \cdot x + a_m\big) \bmod p.$$
That is a **rolling hash**: $O(1)$ arithmetic per step, once $x^{m-1} \bmod p$ is known.

```python run
import random

def rabin_karp(text, pattern, mod=(1 << 61) - 1, seed=None):
    n, m = len(text), len(pattern)
    if m == 0:
        return list(range(n + 1))
    if m > n:
        return []
    x = random.Random(seed).randrange(256, mod - 1)     # random base
    hp = ht = 0
    for i in range(m):
        hp = (hp * x + ord(pattern[i])) % mod
        ht = (ht * x + ord(text[i])) % mod
    high = pow(x, m - 1, mod)                           # x^(m-1) mod p
    out = []
    for i in range(n - m + 1):
        if ht == hp and text[i:i + m] == pattern:       # verify: no false matches
            out.append(i)
        if i + m < n:                                   # roll the window
            ht = ((ht - ord(text[i]) * high) * x + ord(text[i + m])) % mod
    return out

print(rabin_karp("abracadabra", "abra", seed=1))
print(rabin_karp("a" * 10_000, "a" * 49 + "b", seed=1))
```

When fingerprints differ, the strings certainly differ. When they agree, the strings
*probably* agree, and the code checks. Two different windows with equal fingerprints are a
**false positive** (a spurious hit), and the whole analysis is about how rare they are.

:::theorem Collision probability of the polynomial hash
Let $a \ne b$ be strings of length $m$ with character codes less than the prime $p$. If the
base $x$ is chosen uniformly at random from $\{0, 1, \dots, p - 1\}$, then
$$\Pr[h(a) = h(b)] \le \frac{m - 1}{p}.$$
:::

:::proof
$h(a) - h(b) \equiv \sum_{j=0}^{m-1} (a_j - b_j)\, x^{m-1-j} \pmod p$. This is a polynomial
in $x$ of degree at most $m - 1$. It is not the zero polynomial modulo $p$: some $a_j \ne b_j$,
and $|a_j - b_j| < p$, so that coefficient is non-zero mod $p$. Because $p$ is prime, the
integers mod $p$ form a field, and a non-zero polynomial of degree at most $m - 1$ over a
field has at most $m - 1$ roots. So at most $m - 1$ of the $p$ equally likely values of $x$
make $h(a) = h(b)$.
:::

With the Mersenne prime $p = 2^{61} - 1$, a pattern of length 1,000 and a text of length
$10^9$, the expected number of spurious hits is at most $n(m-1)/p \approx 4 \times 10^{-7}$.
Each costs $O(m)$ to rule out, so the expected running time is $O(n + m)$. The worst case
is still $O(nm)$ (when the pattern really does occur at almost every shift, as in "aaaa"),
but that is the size of the output's verification, not wasted work.

Two things make Rabin-Karp more than a curiosity. First, fingerprints are tiny, so you can
search for **many patterns of the same length at once**: put all pattern fingerprints in a
set and test each window's fingerprint against it, $O(n + km)$ for $k$ patterns. Second,
fingerprints of windows are exactly what **plagiarism detectors** compare: hash every
$k$-word window of two documents and count shared fingerprints. The project at the end of
this module uses this.

:::warning Why the base must be random
With a *fixed* base and modulus, an adversary can construct many different strings with the
same hash (lesson 6 calls this **hash flooding**), and Rabin-Karp degrades to the naive
algorithm. The theorem above needs $x$ to be random and unknown to whoever chose the input.
Small moduli such as $10^9 + 7$ are fine for one search of short patterns but collide
quickly by the birthday effect (dsa-230) when you store millions of fingerprints.
:::

## Knuth-Morris-Pratt: never re-read the text

Suppose we are matching $P = \texttt{ababaca}$ and have matched $\texttt{ababa}$ when the
text has $\texttt{b}$ where the pattern wants $\texttt{c}$. The naive algorithm moves the
pattern one step and starts again. But we already *know* the last five text characters:
they are $\texttt{ababa}$. Which shifts could still succeed? Only those where a prefix of
the pattern lines up with the end of what we have read, and those are determined by the
pattern alone.

A **border** of a string $w$ is a string that is both a **proper prefix** and a **suffix**
of $w$ (proper: shorter than $w$). The borders of $\texttt{ababa}$ are $\texttt{aba}$,
$\texttt{a}$ and the empty string. The **prefix function** of $P$ is
$$\pi[i] = \text{length of the longest border of } P[0..i].$$

| $i$ | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|
| $P[i]$ | a | b | a | b | a | c | a |
| $\pi[i]$ | 0 | 0 | 1 | 2 | 3 | 0 | 1 |

After a mismatch with $k$ characters matched, the longest prefix of $P$ that could still be
lined up is the longest border of $P[0..k-1]$, of length $\pi[k-1]$. So the
**Knuth-Morris-Pratt (KMP)** algorithm (Donald Knuth, James Morris and Vaughan Pratt, 1977)
keeps one number $k$, the length of the pattern prefix currently matched, and on a mismatch
sets $k \leftarrow \pi[k-1]$ *without moving in the text*. It never steps back.

One fact about borders makes everything work.

:::theorem Borders of borders
If $u$ is the longest border of $w$, then the borders of $w$ are $u$ and the borders of
$u$. Hence the border lengths of $P[0..i]$ are exactly
$\pi[i], \pi[\pi[i]-1], \pi[\pi[\pi[i]-1]-1], \dots$, down to 0.
:::

:::proof
Let $v$ be a border of $w$ shorter than $u$. Then $v$ is a prefix of $w$, hence a prefix of
$u$ (both are prefixes of $w$ and $v$ is shorter); and $v$ is a suffix of $w$, hence a
suffix of $u$ (both are suffixes of $w$). So $v$ is a border of $u$. Conversely, a border
of $u$ is a prefix of $u$, hence of $w$, and a suffix of $u$, hence of $w$. Applying the
same fact to $u$, and so on, lists every border in decreasing order of length.
:::

Computing $\pi$ uses the same trick on the pattern itself. If the longest border of
$P[0..i-1]$ has length $k$ and $P[i] = P[k]$, the border extends by one character. If not,
try the next shorter border, $k \leftarrow \pi[k-1]$, until it extends or $k = 0$.

```python run
def prefix_function(p):
    pi = [0] * len(p)
    k = 0                                  # length of the current border
    for i in range(1, len(p)):
        while k > 0 and p[i] != p[k]:
            k = pi[k - 1]                  # fall back to the next shorter border
        if p[i] == p[k]:
            k += 1
        pi[i] = k
    return pi

def kmp_search(text, p):
    if not p:
        return list(range(len(text) + 1))
    pi, k, out = prefix_function(p), 0, []
    for i, ch in enumerate(text):
        while k > 0 and ch != p[k]:
            k = pi[k - 1]
        if ch == p[k]:
            k += 1
        if k == len(p):                    # full match ending at i
            out.append(i - len(p) + 1)
            k = pi[k - 1]                  # keep going: matches may overlap
    return out

print(prefix_function("ababaca"))
print(kmp_search("abababacaba", "ababaca"))
print(kmp_search("aaaa", "aa"))
```

:::theorem KMP runs in O(n + m) time
Computing $\pi$ takes $O(m)$ time and the search takes $O(n)$ time.
:::

:::proof
Look at the search loop and the variable $k$. Each text character increases $k$ by at most
1, so over the whole run $k$ increases by at most $n$ in total. Each iteration of the inner
`while` loop *decreases* $k$ by at least 1 (because $\pi[k-1] < k$), and $k$ never goes
below 0. A quantity that rises by at most $n$ in total and never drops below 0 can fall at
most $n$ times. So the `while` loop runs at most $n$ times *over the whole search*, and
everything else is $O(1)$ per character: $O(n)$. The same argument with $m$ in place of $n$
bounds the computation of $\pi$. This is an **amortised** argument, the potential method of
dsa-230 lesson 1 with potential $k$.
:::

Correctness follows from the borders-of-borders theorem: the invariant is "$k$ is the
length of the longest prefix of $P$ that is a suffix of the text read so far". When the next
character arrives, the new longest such prefix is some border of the old one, extended by
that character, and the `while` loop tries those borders longest first.

:::example Computing a prefix function by hand
**Problem.** Compute $\pi$ for $P = \texttt{aabaaab}$ and use it to say where KMP restarts
after matching $\texttt{aabaa}$ and then seeing a mismatch.

**Plan.** Follow the algorithm: keep $k$, compare $P[i]$ with $P[k]$, fall back through
$\pi$ on a mismatch.

**Solution.**

1. $i = 1$: $k = 0$, $P[1] = \texttt{a} = P[0]$, so $k = 1$; $\pi[1] = 1$.
2. $i = 2$: $P[2] = \texttt{b} \ne P[1] = \texttt{a}$; fall back $k = \pi[0] = 0$; $P[2] \ne P[0]$; $\pi[2] = 0$.
3. $i = 3$: $P[3] = \texttt{a} = P[0]$, $k = 1$; $\pi[3] = 1$.
4. $i = 4$: $P[4] = \texttt{a} = P[1]$, $k = 2$; $\pi[4] = 2$.
5. $i = 5$: $P[5] = \texttt{a} \ne P[2] = \texttt{b}$; fall back $k = \pi[1] = 1$; $P[5] = P[1] = \texttt{a}$, so $k = 2$; $\pi[5] = 2$.
6. $i = 6$: $P[6] = \texttt{b} = P[2]$, $k = 3$; $\pi[6] = 3$.

So $\pi = [0, 1, 0, 1, 2, 2, 3]$. After matching $\texttt{aabaa}$ (that is, $k = 5$) and a
mismatch, KMP sets $k = \pi[4] = 2$: it keeps the final $\texttt{aa}$ as a matched prefix
and compares the same text character with $P[2] = \texttt{b}$ next.

```python run
def prefix_function(p):
    pi = [0] * len(p)
    k = 0
    for i in range(1, len(p)):
        while k > 0 and p[i] != p[k]:
            k = pi[k - 1]
        if p[i] == p[k]:
            k += 1
        pi[i] = k
    return pi

def brute_pi(p):          # straight from the definition
    return [max(L for L in range(i + 1) if p[:L] == p[i + 1 - L:i + 1] and L <= i)
            for i in range(len(p))]

print(prefix_function("aabaaab"), brute_pi("aabaaab"))
```

**Check.** The definition-based version agrees. And by hand: $P[0..6] = \texttt{aabaaab}$
ends in $\texttt{aab}$, which is also its prefix, and no longer border exists
($\texttt{aaab} \ne \texttt{aaba}$), so $\pi[6] = 3$.
:::

:::example Finding a motif in a genome
**Problem.** Find every occurrence of the motif $\texttt{TATAAA}$ (the "TATA box", a common
promoter signal) in a random 200,000-letter DNA sequence with a few copies planted, and check
that the naive method, KMP, Rabin-Karp and Python's own `str.find` all agree. Count the
character comparisons the naive method and KMP make.

**Plan.** Generate the sequence with a fixed seed so the run is repeatable, plant the motif,
run all four methods, compare their outputs, then instrument the comparison counts.

**Solution.**

```python run
import random

def naive(text, p):
    return [i for i in range(len(text) - len(p) + 1) if text[i:i + len(p)] == p]

def prefix_function(p):
    pi = [0] * len(p)
    k = 0
    for i in range(1, len(p)):
        while k > 0 and p[i] != p[k]:
            k = pi[k - 1]
        if p[i] == p[k]:
            k += 1
        pi[i] = k
    return pi

def kmp_search(text, p, count=False):
    pi, k, out, comps = prefix_function(p), 0, [], 0
    for i, ch in enumerate(text):
        while k > 0 and ch != p[k]:
            comps += 1
            k = pi[k - 1]
        comps += 1
        if ch == p[k]:
            k += 1
        if k == len(p):
            out.append(i - len(p) + 1)
            k = pi[k - 1]
    return (out, comps) if count else out

def rabin_karp(text, p, mod=(1 << 61) - 1):
    n, m = len(text), len(p)
    x = random.Random(0).randrange(256, mod - 1)
    hp = ht = 0
    for i in range(m):
        hp = (hp * x + ord(p[i])) % mod
        ht = (ht * x + ord(text[i])) % mod
    high, out = pow(x, m - 1, mod), []
    for i in range(n - m + 1):
        if ht == hp and text[i:i + m] == p:
            out.append(i)
        if i + m < n:
            ht = ((ht - ord(text[i]) * high) * x + ord(text[i + m])) % mod
    return out

def find_all(text, p):                 # Python's built-in search, in a loop
    out, i = [], text.find(p)
    while i != -1:
        out.append(i)
        i = text.find(p, i + 1)
    return out

rng = random.Random(42)
dna = list(rng.choice("ACGT") for _ in range(200_000))
for pos in (1_000, 50_000, 123_456):
    dna[pos:pos + 6] = "TATAAA"
dna = "".join(dna)
motif = "TATAAA"
results = [naive(dna, motif), kmp_search(dna, motif), rabin_karp(dna, motif), find_all(dna, motif)]
print("occurrences:", len(results[0]), " all four agree:", all(r == results[0] for r in results))
print("planted ones found:", [p in results[0] for p in (1_000, 50_000, 123_456)])
_, comps = kmp_search(dna, motif, count=True)
print("KMP comparisons:", comps, " = %.2f per text letter" % (comps / len(dna)))
```

1. The naive method, KMP, Rabin-Karp and `str.find` return identical lists, including the
   three planted copies (a random sequence also contains a few by chance: the motif has
   probability $4^{-6}$ at each position, about 49 expected chance hits in 200,000).
2. KMP makes fewer than 2 comparisons per text letter, as the proof promises.

**Check.** Agreement between four independent methods is strong evidence that all are
correct. The count printed, 43 including the three planted copies, is consistent with the
expected $200{,}000 / 4096 \approx 49$ chance hits: a count like this is roughly Poisson,
with a standard deviation of about $\sqrt{49} = 7$ (math-222).
:::

## The Z-function

A second linear-time tool is often easier to apply. The **Z-function** of a string $s$ is
$$Z[i] = \text{length of the longest common prefix of } s \text{ and } s[i:],$$
with $Z[0] = |s|$ by convention. For $s = \texttt{aabxaab}$ it is $[7, 1, 0, 0, 3, 1, 0]$.

To match $P$ in $T$, compute the Z-function of $P + \texttt{\$} + T$, where $\texttt{\$}$ is a
character in neither string. $P$ occurs at position $i$ of $T$ exactly when the Z-value at
$m + 1 + i$ equals $m$: the separator stops any common prefix from running longer.

The linear-time algorithm keeps the **Z-box** $[l, r)$, the rightmost window found so far
that matches a prefix of $s$. For a new $i < r$, the box tells us $s[i:r]$ equals
$s[i-l : r-l]$, so $Z[i]$ is at least $\min(r - i, Z[i - l])$ for free; only characters
beyond $r$ need comparing, and each comparison that succeeds pushes $r$ right. Since $r$
only moves right and stops at $n$, the total work is $O(n)$.

```python run
def z_function(s):
    n = len(s)
    z = [0] * n
    l = r = 0
    for i in range(1, n):
        if i < r:
            z[i] = min(r - i, z[i - l])          # reuse what the box already knows
        while i + z[i] < n and s[z[i]] == s[i + z[i]]:
            z[i] += 1                            # extend past r by direct comparison
        if i + z[i] > r:
            l, r = i, i + z[i]
    if n:
        z[0] = n
    return z

def z_search(text, p):
    s = p + "\0" + text                          # "\0" occurs in neither string
    z = z_function(s)
    return [i - len(p) - 1 for i in range(len(p) + 1, len(s)) if z[i] >= len(p)]

print(z_function("aabxaab"))
print(z_search("abababacaba", "ababaca"), z_search("aaaa", "aa"))
```

The prefix function and the Z-function carry the same information about borders and can be
converted into each other in linear time; use whichever makes your problem easier. Both
answer questions such as "what is the shortest period of this string?" and "what is its
longest prefix that is also a palindrome?" (the hard exercises).

:::aside Going deeper: what real libraries do
**Boyer-Moore** (1977) compares the pattern from its *right* end and, on a mismatch, jumps
ahead using tables of where characters occur in the pattern; on natural-language text it
skips most characters and runs in sublinear time on average. Its simplification
**Boyer-Moore-Horspool** is a common default. CPython's `str.find` uses a Horspool-like
fast search, and since Python 3.10 switches to the **Two-Way** algorithm of Crochemore and
Perrin (1991) for long patterns, which guarantees linear time with constant extra memory.
For **many** patterns at once (virus signatures, banned words) the **Aho-Corasick** automaton
(1975) generalises KMP's failure links to a trie of all patterns: lesson 4 builds tries. The
`grep` family combines these with automata for regular expressions (theory-280).
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Off-by-one in the prefix function.** $\pi[i]$ is about $P[0..i]$ *inclusive*, and the
   fallback is $k \leftarrow \pi[k-1]$, not $\pi[k]$. Test against a brute-force
   definition on random strings.
2. **Forgetting to continue after a full match.** After reporting a match, set
   $k \leftarrow \pi[m-1]$; setting $k = 0$ misses overlapping occurrences ("aa" in "aaa").
3. **Trusting fingerprints without checking.** Equal hashes do not prove equal strings.
   Verify, or accept a known tiny error probability deliberately (Monte Carlo, lesson 5).
4. **Python's negative modulo.** In Python `(a - b) % p` is always non-negative, but in C,
   Java or JavaScript it can be negative; add $p$ before taking the remainder there.
5. **Separator that occurs in the text.** In the Z-function trick, choose a separator that
   is in neither string, or the match lengths can run across it.
6. **Fixed hash base on untrusted input.** Choose the base at random at run time (lesson 6).
:::

:::quiz Quick check
- q: "What is the prefix function of `abcabd`?"
  options: ["`[0, 0, 0, 1, 2, 0]`", "`[0, 0, 0, 1, 2, 3]`", "`[0, 1, 2, 3, 4, 5]`", "`[0, 0, 0, 0, 0, 0]`"]
  answer: A
  solution: |
    1. $\pi[0] = 0$ always; `ab` and `abc` have no border, so $\pi[1] = \pi[2] = 0$.
    2. `abca` has border `a`: $\pi[3] = 1$. `abcab` has border `ab`: $\pi[4] = 2$.
    3. `abcabd` ends in `d`, which no prefix ends with except the whole string, so $\pi[5] = 0$.
    4. So the answer is **A**. B would need `abc` to end the string; C and D ignore the definition.
- q: "Why does KMP run in $O(n)$ time on the text even though its inner loop is a `while`?"
  options: ["The `while` loop runs at most once per character", "The matched length $k$ rises by at most 1 per character and each `while` step lowers it, so there are at most $n$ `while` steps in total", "The prefix function is at most 1 everywhere", "KMP skips characters like Boyer-Moore"]
  answer: B
  solution: |
    1. A single character can trigger several fallbacks, so A is false.
    2. But $k$ goes up by at most $n$ over the whole run and never below 0, so the total number of decreases is at most $n$: the amortised argument, **B**.
    3. C is false (for `aaaa` it is $[0, 1, 2, 3]$). D is false: KMP reads every text character exactly once.
- q: "Rabin-Karp with a random base and prime $p = 2^{61} - 1$ searches for a pattern of length 100. Which statements are true? Select all that apply."
  type: multi
  options: ["Two different windows collide with probability at most $99/p$", "If the code verifies hits, it never reports a false occurrence", "Its worst-case running time is $O(n + m)$", "Its expected running time is $O(n + m)$ when the pattern occurs only a few times"]
  answer: [A, B, D]
  solution: |
    1. A is the collision theorem with $m = 100$.
    2. B: verification compares the actual characters, so every reported hit is real.
    3. C is false: when the pattern occurs at nearly every shift (pattern `aa...a` in text `aaaa...`), each hit costs $O(m)$ to verify, giving $\Theta(nm)$.
    4. D: spurious hits are so rare that their expected cost is negligible, and true hits are few.
    5. So the answer is **A, B and D**.
- q: "You compute the Z-function of `P + '$' + T` with $|P| = 4$. At index 9 of this combined string the Z-value is 4. Where does $P$ occur in $T$?"
  options: ["At position 9", "At position 4", "At position 5", "At position 8"]
  answer: B
  solution: |
    1. The combined string has $P$ at indices 0 to 3, the separator at index 4, and $T$ starting at index 5.
    2. Index 9 of the combined string is index $9 - 5 = 4$ of $T$.
    3. A Z-value of $|P| = 4$ there means $P$ occurs at position **4** of $T$: **B**.
    4. A forgets the offset; C is the offset itself; D subtracts only the separator.
:::

## Exercises

:::exercise [easy] All occurrences, naively
Write `find_all(text, pattern)` returning the sorted list of all (possibly overlapping)
positions where `pattern` occurs in `text`, using the naive method. For an empty pattern
return every position `0 .. len(text)`.

```python starter
def find_all(text, pattern):
    pass
```

```python tests
assert find_all("abracadabra", "abra") == [0, 7]
assert find_all("aaaa", "aa") == [0, 1, 2], "occurrences may overlap"
assert find_all("abc", "d") == []
assert find_all("ab", "abc") == [], "pattern longer than text"
assert find_all("ab", "") == [0, 1, 2]
```

:::solution
```python
def find_all(text, pattern):
    m = len(pattern)
    return [i for i in range(len(text) - m + 1) if text[i:i + m] == pattern]
```
There are $n - m + 1$ shifts (none when $m > n$, since the range is then empty), and the
slice comparison checks each one. This is the $O(nm)$ algorithm, and it is the perfect
reference implementation for testing the clever ones.
:::
:::

:::exercise [easy] Borders by definition
Write `longest_border(w)` returning the length of the longest border of `w` (the longest
string that is both a proper prefix and a suffix), straight from the definition. Then
`slow_prefix_function(p)` should return the list of `longest_border(p[:i + 1])`.

```python starter
def longest_border(w):
    pass

def slow_prefix_function(p):
    pass
```

```python tests
assert longest_border("ababa") == 3
assert longest_border("abc") == 0
assert longest_border("aaaa") == 3
assert longest_border("a") == 0, "a border must be proper"
assert longest_border("") == 0
assert slow_prefix_function("ababaca") == [0, 0, 1, 2, 3, 0, 1]
assert slow_prefix_function("aabaaab") == [0, 1, 0, 1, 2, 2, 3]
```

:::solution
```python
def longest_border(w):
    for L in range(len(w) - 1, 0, -1):        # proper: shorter than w
        if w[:L] == w[-L:]:
            return L
    return 0

def slow_prefix_function(p):
    return [longest_border(p[:i + 1]) for i in range(len(p))]
```
Trying lengths from longest to shortest returns the first, hence longest, border. Note
`w[-L:]` needs $L \ge 1$ (`w[-0:]` would be the whole string), which the loop guarantees.
This takes $O(m^3)$ time for the whole prefix function, which is exactly why the linear
algorithm is worth the thought, and why this slow version is the right thing to test it with.
:::
:::

:::exercise [medium] Knuth-Morris-Pratt
Write `prefix_function(p)` in $O(m)$ time and `kmp(text, p)` returning all occurrence
positions in $O(n + m)$ time (empty pattern: every position). The tests compare with the
naive method on thousands of random strings over a small alphabet, where borders are common.

```python starter
def prefix_function(p):
    pass

def kmp(text, p):
    pass
```

```python tests
import random
def naive(t, p):
    return [i for i in range(len(t) - len(p) + 1) if t[i:i + len(p)] == p]
def slow_pi(p):
    return [max(L for L in range(i + 1) if L <= i and p[:L] == p[i + 1 - L:i + 1]) for i in range(len(p))]
assert prefix_function("ababaca") == [0, 0, 1, 2, 3, 0, 1]
assert kmp("aaaa", "aa") == [0, 1, 2]
assert kmp("ab", "") == [0, 1, 2]
rng = random.Random(1)
for _ in range(3000):
    p = "".join(rng.choice("ab") for _ in range(rng.randint(1, 6)))
    t = "".join(rng.choice("ab") for _ in range(rng.randint(0, 30)))
    assert prefix_function(p) == slow_pi(p), p
    assert kmp(t, p) == naive(t, p), (t, p)
```

:::hint
In `prefix_function`, keep `k` = the current border length; for each new character fall back
with `k = pi[k - 1]` while it does not extend. In `kmp`, the same loop runs over the text; when
`k` reaches `len(p)`, record `i - len(p) + 1` and set `k = pi[k - 1]`.
:::

:::solution
```python
def prefix_function(p):
    pi = [0] * len(p)
    k = 0
    for i in range(1, len(p)):
        while k > 0 and p[i] != p[k]:
            k = pi[k - 1]
        if p[i] == p[k]:
            k += 1
        pi[i] = k
    return pi

def kmp(text, p):
    if not p:
        return list(range(len(text) + 1))
    pi, k, out = prefix_function(p), 0, []
    for i, ch in enumerate(text):
        while k > 0 and ch != p[k]:
            k = pi[k - 1]
        if ch == p[k]:
            k += 1
        if k == len(p):
            out.append(i - len(p) + 1)
            k = pi[k - 1]
    return out
```
Both loops maintain "$k$ is the longest prefix of $p$ that ends here", trying shorter
borders in decreasing order (borders of borders). The amortised argument bounds the total
fallbacks by the total increases, giving linear time. The tests use the two-letter alphabet
deliberately: with only `a` and `b`, long borders and overlapping matches are everywhere,
which is where off-by-one errors hide.
:::
:::

:::exercise [medium] Rabin-Karp for many patterns
Write `multi_search(text, patterns)` where all patterns have the same length $m \ge 1$.
Return a dict mapping each pattern to the sorted list of its occurrence positions. Use one
rolling hash over the text and a dictionary from fingerprints to patterns, and verify hits.

```python starter
import random

def multi_search(text, patterns):
    pass
```

```python tests
import random
def naive(t, p):
    return [i for i in range(len(t) - len(p) + 1) if t[i:i + len(p)] == p]
r = multi_search("the cat sat on the mat", ["cat", "mat", "dog", "the"])
assert r == {"cat": [4], "mat": [19], "dog": [], "the": [0, 15]}
assert multi_search("ab", ["abc"]) == {"abc": []}
rng = random.Random(6)
for _ in range(300):
    m = rng.randint(1, 4)
    pats = list({"".join(rng.choice("abc") for _ in range(m)) for _ in range(rng.randint(1, 5))})
    t = "".join(rng.choice("abc") for _ in range(rng.randint(0, 40)))
    assert multi_search(t, pats) == {p: naive(t, p) for p in pats}
```

:::hint
Compute each pattern's fingerprint with the same base and modulus, and store
`fingerprint -> list of patterns` (two different patterns may, very rarely, share one). Roll
the window across the text; at each position look the fingerprint up, and for each candidate
pattern compare the actual slice.
:::

:::solution
```python
import random

def multi_search(text, patterns):
    out = {p: [] for p in patterns}
    if not patterns:
        return out
    m, n = len(patterns[0]), len(text)
    if m > n:
        return out
    mod = (1 << 61) - 1
    x = random.randrange(256, mod - 1)
    def h(s):
        v = 0
        for ch in s:
            v = (v * x + ord(ch)) % mod
        return v
    table = {}
    for p in patterns:
        table.setdefault(h(p), []).append(p)
    high = pow(x, m - 1, mod)
    ht = h(text[:m])
    for i in range(n - m + 1):
        for p in table.get(ht, ()):
            if text[i:i + m] == p:
                out[p].append(i)
        if i + m < n:
            ht = ((ht - ord(text[i]) * high) * x + ord(text[i + m])) % mod
    return out
```
Each window costs one dictionary lookup instead of one comparison per pattern, so searching
for $k$ patterns costs $O(n + km)$ expected time rather than $k$ separate searches. The
verification keeps the answer exact; the random base keeps spurious lookups rare whatever
the input.
:::
:::

:::exercise [hard] The shortest repeating unit
Write `period_root(s)` returning the shortest string `u` such that `s` is `u` repeated a whole
number of times (`"abab" -> "ab"`, `"abc" -> "abc"`, `"" -> ""`). Use the prefix function
for $O(n)$ time. The tests compare with brute force.

```python starter
def period_root(s):
    pass
```

```python tests
import random
def brute(s):
    for L in range(1, len(s) + 1):
        if len(s) % L == 0 and s[:L] * (len(s) // L) == s:
            return s[:L]
    return s
assert period_root("abab") == "ab"
assert period_root("abc") == "abc"
assert period_root("aaaa") == "a"
assert period_root("abaab") == "abaab", "period 3 does not divide 5"
assert period_root("") == ""
rng = random.Random(2)
for _ in range(2000):
    u = "".join(rng.choice("ab") for _ in range(rng.randint(1, 4)))
    s = u * rng.randint(1, 4) + ("".join(rng.choice("ab") for _ in range(rng.randint(0, 2))) if rng.random() < 0.3 else "")
    assert period_root(s) == brute(s), s
```

:::hint
A string of length $n$ with longest border of length $b$ has smallest **period** $p = n - b$
(it equals itself shifted by $p$). It is a whole number of repetitions of a block exactly
when that period divides $n$. Why is no shorter block possible?
:::

:::solution
```python
def period_root(s):
    n = len(s)
    if n == 0:
        return ""
    pi = [0] * n
    k = 0
    for i in range(1, n):
        while k > 0 and s[i] != s[k]:
            k = pi[k - 1]
        if s[i] == s[k]:
            k += 1
        pi[i] = k
    p = n - pi[-1]                  # the smallest period
    return s[:p] if n % p == 0 else s
```
A border of length $b$ means $s[i] = s[i + n - b]$ for all valid $i$, so $n - b$ is a period;
the longest border gives the smallest period $p$. If $p$ divides $n$, $s$ is $s[:p]$
repeated. If $s$ were $u^k$ with $|u| = q$, then $q$ would be a period, so $q \ge p$; and if
$p$ does not divide $n$, no proper block works either. Such a block would have length
$q < n$ dividing $n$, so $q \le n/2$ and $p \le q$, giving $p + q \le n$. The
**Fine-Wilf periodicity lemma** says two periods with $p + q \le n$ make $\gcd(p, q)$ a period
too. Since $p \nmid n$ but $q \mid n$, $p$ does not divide $q$, so $\gcd(p, q) < p$,
contradicting the minimality of $p$. So the answer is the whole string.
:::
:::

:::exercise [hard] The shortest palindrome
Write `shortest_palindrome(s)`: add the fewest characters to the **front** of `s` to make a
palindrome, and return the result (`"aacecaaa" -> "aaacecaaa"`, `"abcd" -> "dcbabcd"`). Aim for
$O(n)$ time. The tests compare with brute force.

```python starter
def shortest_palindrome(s):
    pass
```

```python tests
import random
def brute(s):
    for L in range(len(s), -1, -1):
        if s[:L] == s[:L][::-1]:
            return s[L:][::-1] + s
assert shortest_palindrome("aacecaaa") == "aaacecaaa"
assert shortest_palindrome("abcd") == "dcbabcd"
assert shortest_palindrome("") == ""
assert shortest_palindrome("abba") == "abba"
rng = random.Random(3)
for _ in range(3000):
    s = "".join(rng.choice("ab") for _ in range(rng.randint(0, 12)))
    assert shortest_palindrome(s) == brute(s), s
```

:::hint
You need the longest prefix of `s` that is a palindrome; everything after it must be mirrored
onto the front. A prefix of `s` that is a palindrome equals its own reverse, so it is a
prefix of `s` and a suffix of `reversed(s)`. Compute the prefix function of
`s + "#" + s[::-1]` with a separator that is in neither part.
:::

:::solution
```python
def shortest_palindrome(s):
    t = s + "\0" + s[::-1]
    pi = [0] * len(t)
    k = 0
    for i in range(1, len(t)):
        while k > 0 and t[i] != t[k]:
            k = pi[k - 1]
        if t[i] == t[k]:
            k += 1
        pi[i] = k
    L = pi[-1] if s else 0          # longest palindromic prefix of s
    return s[L:][::-1] + s
```
The last value of the prefix function is the longest prefix of $t$ that is also a suffix of
$t$; the separator stops it from being longer than $s$. A prefix $s[:L]$ is a suffix of
$\text{reverse}(s)$ exactly when $s[:L]$ reversed equals $s[:L]$, that is, when it is a
palindrome. Adding the mirror of $s[L:]$ in front gives a palindrome with $n - L$ new
characters. No shorter addition works: if adding $k$ characters gives a palindrome $X$ of
length $n + k$, then $s[:n-k]$ occupies positions $k$ to $n - 1$ of $X$, a stretch
symmetric about $X$'s centre, so it is itself a palindrome, and $n - k \le L$. One linear
pass replaces the brute force's $O(n^2)$.
:::
:::

:::summary
- **String matching** reports every shift where $P$ occurs in $T$. The naive algorithm is $\Theta(nm)$ in the worst case because it forgets what it has read.
- **Rabin-Karp** compares rolling **polynomial hashes** and verifies hits. With a random base and prime $p$, two different windows collide with probability at most $(m-1)/p$, so the expected time is $O(n + m)$; it extends naturally to many patterns and to document fingerprinting.
- A **border** is a proper prefix that is also a suffix. The **prefix function** $\pi[i]$ is the longest border of $P[0..i]$, and the borders of a string are its longest border and that border's borders.
- **KMP** keeps the matched length $k$ and falls back with $k \leftarrow \pi[k-1]$; it never re-reads the text. An amortised argument gives $O(n + m)$.
- The **Z-function** (longest common prefix of $s$ and each suffix) gives an alternative linear matcher via $P + \texttt{\$} + T$.
- The smallest period of $s$ is $|s| - \pi[|s|-1]$; prefix functions of combined strings answer palindrome and repetition questions.
- Libraries use Boyer-Moore-style skipping and Two-Way for speed, and **Aho-Corasick** for many patterns.
:::
