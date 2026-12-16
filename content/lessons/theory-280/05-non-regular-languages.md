---
title: "Non-regular languages"
minutes: 100
objectives:
  - "State the pumping lemma for regular languages precisely and prove it with the pigeonhole principle"
  - "Prove that a language is not regular by playing the pumping game, and search for counterexamples in Python"
  - "Use closure properties to transfer non-regularity from one language to another"
  - "State and prove the Myhill-Nerode theorem, and use it both to prove non-regularity and to find the size of a minimal DFA"
---

Can a regular expression check that the brackets in a line of code are balanced? Can a DFA
recognise the strings $a^n b^n$, some $a$s followed by **the same number** of $b$s? Try to
design one and you hit a wall: after reading the $a$s the machine must know how many there were,
and there is no upper limit. A DFA with 100 states can count to 100, but not to 101. This lesson
turns that intuition into proofs. You will learn two tools, the pumping lemma (quick to apply)
and the Myhill-Nerode theorem (which gives an exact characterisation of regular languages and,
as a bonus, proves that the minimal DFA from lesson 2 really is minimal). Proving that something
is *impossible* is a new skill, and this is the first place in the course where you need it.

## Long strings make DFAs loop

Let $M$ be a DFA with $p$ states, and feed it a string $s$ with $|s| \ge p$. While reading the
first $p$ symbols it visits $p + 1$ states (counting the start). There are only $p$ different
states, so by the **pigeonhole principle** (math-220, lesson 3) some state $q$ is visited twice.
Cut $s$ at those two visits:

```text
          x               y                 z
  q0 ----------> q ----------> q ----------------> (accept or reject)
                  \___________/
                  a loop back to q
```

The part $y$ takes $M$ from $q$ back to $q$. So $M$ cannot tell whether it went round that loop
once, twice, or not at all: $xz$, $xyz$, $xyyz$, $xy^3z$, ... all end in the same state. If
$s = xyz$ is accepted, so is every $xy^iz$. That is the whole idea; the pumping lemma states it
carefully.

:::theorem Pumping lemma for regular languages
If $L$ is regular, there is a number $p \ge 1$ (the **pumping length**) such that every string
$s \in L$ with $|s| \ge p$ can be written as $s = xyz$ where

1. $|y| \ge 1$,
2. $|xy| \le p$, and
3. $xy^iz \in L$ for **every** $i \ge 0$.
:::

:::proof
Let $M = (Q, \Sigma, \delta, q_0, F)$ be a DFA for $L$ and let $p = |Q|$. Take $s = s_1 s_2 \cdots s_n
\in L$ with $n \ge p$. Let $r_0 = q_0$ and $r_j = \hat\delta(q_0, s_1 \cdots s_j)$ for $1 \le j \le n$.
Among $r_0, r_1, \ldots, r_p$ there are $p + 1$ states but only $p$ distinct values, so
$r_a = r_b$ for some $0 \le a < b \le p$. Put

$$
x = s_1 \cdots s_a, \qquad y = s_{a+1} \cdots s_b, \qquad z = s_{b+1} \cdots s_n .
$$

Then $|y| = b - a \ge 1$ and $|xy| = b \le p$. Since $\hat\delta(r_a, y) = r_b = r_a$, a short
induction on $i$ gives $\hat\delta(r_a, y^i) = r_a$ for all $i \ge 0$. Therefore
$\hat\delta(q_0, xy^iz) = \hat\delta(\hat\delta(r_a, y^i), z) = \hat\delta(r_a, z) = r_n \in F$,
so $xy^iz \in L$ for every $i \ge 0$. $\blacksquare$
:::

Pay attention to the quantifiers, because the whole method depends on them:

$$
\exists p\ \ \forall s \in L,\ |s| \ge p\ \ \exists\, x,y,z \text{ with } s = xyz,\ |y| \ge 1,\ |xy| \le p\ \ \forall i \ge 0:\ xy^iz \in L.
$$

## Proving non-regularity: the pumping game

To show $L$ is **not** regular, show that the property above fails. Negating the quantifiers turns
the proof into a game against an adversary who claims $L$ is regular:

1. The adversary picks the pumping length $p$. You do not know it, so your argument must work
   for **every** $p$.
2. **You** pick a string $s \in L$ with $|s| \ge p$ (it may depend on $p$).
3. The adversary picks **any** split $s = xyz$ with $|y| \ge 1$ and $|xy| \le p$. You must handle
   every possible split.
4. **You** pick an $i \ge 0$ with $xy^iz \notin L$.

If you have a winning strategy, $L$ is not regular. Almost all the skill lies in step 2: choose
$s$ so that the condition $|xy| \le p$ traps $y$ inside a region you control.

:::example $\{a^nb^n : n \ge 0\}$ is not regular
**Problem.** Prove that $L = \{a^n b^n : n \ge 0\}$ is not regular.

**Plan.** Choose $s = a^p b^p$. Because $|xy| \le p$ and the first $p$ symbols are all $a$s, the
adversary's $y$ is made only of $a$s. Pumping then changes the number of $a$s but not of $b$s.

**Solution.**

1. Suppose $L$ were regular, with pumping length $p$.
2. Take $s = a^p b^p \in L$; $|s| = 2p \ge p$.
3. Let $s = xyz$ be any split with $|y| \ge 1$ and $|xy| \le p$. Since $xy$ lies within the first
   $p$ symbols, $x = a^j$ and $y = a^k$ with $k \ge 1$, and $z = a^{p-j-k} b^p$.
4. Pump with $i = 2$: $xy^2z = a^{p+k} b^p$. Since $k \ge 1$, it has more $a$s than $b$s, so it is not in $L$.
5. This contradicts the pumping lemma, so $L$ is not regular. $\blacksquare$

**Check.** Note what we did *not* do: we did not pick $p$ (say $p = 3$), and we did not pick the
split. Our argument covered all $p$ and all splits.
:::

You cannot run a proof over all $p$, but a computer can play the game for any particular $p$ and
search every split for you. This is a superb way to test a candidate string before writing the
proof, and to discover when a string is a bad choice.

```python run
def splits(s, p):
    """All ways to write s = xyz with |y| >= 1 and |xy| <= p."""
    for a in range(0, p):                       # a = |x|
        for b in range(a + 1, min(p, len(s)) + 1):   # b = |xy|
            yield s[:a], s[a:b], s[b:]

def pumps_out(member, s, p, pumps=range(0, 5)):
    """Play the pumping game for one p. Return (True, moves) if every split can be pumped out
    of the language with some i in pumps, else (False, a split that survives)."""
    assert member(s) and len(s) >= p, "s must be in L and at least p long"
    moves = []
    for x, y, z in splits(s, p):
        i = next((i for i in pumps if not member(x + y * i + z)), None)
        if i is None:
            return False, (x, y, z)
        moves.append(((x, y, z), i))
    return True, moves

def anbn(w):
    n = len(w) // 2
    return w == "a" * n + "b" * n

for p in range(1, 9):
    ok, info = pumps_out(anbn, "a" * p + "b" * p, p)
    print(f"p = {p}: every split pumped out? {ok}   ({len(info)} splits checked)")

ok, moves = pumps_out(anbn, "aaabbb", 3)
for (x, y, z), i in moves:
    print(f"   x={x!r:6} y={y!r:6} z={z!r:9} -> i={i}: {x + y * i + z!r}")
```

Now try the same search on a bad choice of string, $s = (ab)^p$ for the language $L = (ab)^*$,
which *is* regular. A split survives, as it must:

```python run
import re

def splits(s, p):
    for a in range(0, p):
        for b in range(a + 1, min(p, len(s)) + 1):
            yield s[:a], s[a:b], s[b:]

def pumps_out(member, s, p, pumps=range(0, 5)):
    for x, y, z in splits(s, p):
        if all(member(x + y * i + z) for i in pumps):
            return False, (x, y, z)
    return True, None

abstar = lambda w: re.fullmatch("(ab)*", w) is not None
for p in (2, 3, 4):
    print(p, pumps_out(abstar, "ab" * p, p))
```

The surviving split $y = ab$ is exactly the loop in the DFA for $(ab)^*$. When your search finds a
survivor for a language you believe is non-regular, either the language is regular after all or
you should choose a different $s$.

:::example Primes in unary are not regular
**Problem.** Prove that $P = \{a^m : m \text{ is prime}\}$ is not regular.

**Plan.** Here $y$ is some block $a^k$, and pumping $i$ times gives length $m + (i-1)k$. Choose $i$
so this length factors.

**Solution.**

1. Suppose $P$ were regular with pumping length $p$. Choose a prime $m \ge p + 2$ (there are
   infinitely many primes) and $s = a^m$.
2. Any split has $y = a^k$ with $1 \le k \le p$. Pump with $i = m - k$. The length becomes
   $$
   (m - k) + (m - k)k = (m - k)(1 + k).
   $$
3. Both factors exceed 1: $1 + k \ge 2$, and $m - k \ge m - p \ge 2$. So the length is composite
   and $xy^{m-k}z \notin P$.
4. This contradicts the pumping lemma, so $P$ is not regular. $\blacksquare$

**Check.** With $m = 7$, $p = 5$, $k = 2$: $i = 5$ gives length $5 \cdot 3 = 15$, not prime.
The choice $m \ge p + 2$ was needed so that $m - k \ge 2$ for every possible $k$.
:::

## Closure properties as a shortcut

Once you know one language is not regular, closure properties give you many more for free. The
logic is a proof by contradiction: if $L$ were regular, combining it with a regular language would
give a regular result, but the result is known not to be regular.

**Example.** Let $E = \{w \in \{a,b\}^* : w \text{ has equally many } a\text{s and } b\text{s}\}$.
Then

$$
E \cap L(a^*b^*) = \{a^nb^n : n \ge 0\}.
$$

If $E$ were regular, the right side would be regular, since regular languages are closed under
intersection (lesson 2) and $a^*b^*$ is regular. It is not, so $E$ is not regular. This is much
easier than pumping $E$ directly, where the adversary has more room.

Useful facts for such arguments: the regular languages are closed under union, intersection,
complement, concatenation, star and reversal. So, for instance, the complement of a non-regular
language is non-regular. But be careful: **the union of two non-regular languages can be regular**
(a language and its complement have union $\Sigma^*$), so the transfer only works in the direction
"regular op regular = regular".

## Myhill-Nerode: the exact answer

The pumping lemma gives a necessary condition for regularity, not a sufficient one: some
non-regular languages satisfy it (you will see one in the common mistakes). The Myhill-Nerode
theorem gives the exact answer, and it formalises the question every DFA design starts from:
*what must be remembered about the prefix?*

:::definition Distinguishable strings
Let $L$ be a language. A string $z$ **distinguishes** $x$ and $y$ (with respect to $L$) if exactly
one of $xz$ and $yz$ is in $L$. If no string distinguishes $x$ and $y$, they are
**$L$-equivalent**, written $x \equiv_L y$.
:::

$\equiv_L$ is an equivalence relation (reflexive, symmetric and transitive, since it is defined by
"agree on every $z$"), so it partitions $\Sigma^*$ into classes (math-220, lesson 5). The number of
classes is the **index** of $\equiv_L$. Intuitively, two prefixes are equivalent when a machine may
safely forget which of the two it has read.

:::theorem Myhill-Nerode (1957-58)
$L$ is regular if and only if $\equiv_L$ has finitely many classes. Moreover, the minimal number of
states of a DFA for $L$ equals the number of classes.
:::

:::proof
**(DFA gives an upper bound.)** Let $M$ be a DFA for $L$ with $n$ states. If
$\hat\delta(q_0, x) = \hat\delta(q_0, y)$, then for every $z$ the runs on $xz$ and $yz$ end in the
same state, so $x \equiv_L y$. Hence strings in different classes reach different states, and
$\equiv_L$ has at most $n$ classes.

**(Classes give a DFA.)** Suppose $\equiv_L$ has finitely many classes; write $[x]$ for the class
of $x$. Define a DFA whose states are the classes, with start $[\varepsilon]$, transitions
$\delta([x], c) = [xc]$ and accepting states $F = \{[x] : x \in L\}$. These are well defined:

* if $x \equiv_L y$ then $xc \equiv_L yc$, because any $z$ distinguishing $xc$ and $yc$ would make
  $cz$ distinguish $x$ and $y$;
* if $x \equiv_L y$ then $x \in L \iff y \in L$ (take $z = \varepsilon$).

By induction on $|w|$, $\hat\delta([\varepsilon], w) = [w]$, so the DFA accepts $w$ iff $[w] \in F$
iff $w \in L$. It has exactly as many states as there are classes.

Together: a DFA for $L$ exists iff the index is finite, and the smallest has exactly index-many
states. $\blacksquare$
:::

To prove $L$ is **not** regular, exhibit an infinite set of strings that are **pairwise
distinguishable**: then there are infinitely many classes. For $\{a^nb^n\}$, the strings
$a^0, a^1, a^2, \ldots$ work, because $z = b^i$ distinguishes $a^i$ from $a^j$ ($i \ne j$):
$a^ib^i \in L$ but $a^jb^i \notin L$. That is the whole proof, and it needs no case analysis over
splits.

**The minimal DFA, revisited.** Lesson 2 promised a proof that Moore's algorithm gives a minimal
DFA. After it has run, all states are reachable and any two states are distinguishable. Strings
reaching different states are then $L$-inequivalent (a string distinguishing the states
distinguishes the strings), so the number of states is at most the index of $\equiv_L$; by the
theorem it is also at least the index. So the result has exactly the minimal number of states.
Mapping each state to the class of any string that reaches it is then a bijection that respects
the transitions and the accepting states, which is why the minimal DFA is **unique up to renaming
states**.

You can estimate the index of $\equiv_L$ experimentally: give each prefix a **signature**, the
list of answers "is $xz \in L$?" for every short suffix $z$. Prefixes with different signatures
are certainly distinguishable, so the number of different signatures is a **lower bound** on the
number of classes, hence on the size of any DFA.

```python run
from itertools import product

def strings(sigma, n):
    return ["".join(t) for k in range(n + 1) for t in product(sorted(sigma), repeat=k)]

def nerode_lower_bound(member, sigma, m, k):
    """Distinct signatures of prefixes of length <= m, over suffixes of length <= k."""
    suffixes = strings(sigma, k)
    return len({tuple(member(x + z) for z in suffixes) for x in strings(sigma, m)})

anbn = lambda w: w == "a" * (len(w) // 2) + "b" * (len(w) // 2)
div3 = lambda w: (int(w, 2) if w else 0) % 3 == 0
pal  = lambda w: w == w[::-1]

print(" m   div by 3   a^n b^n   palindromes")
for m in range(1, 9):
    print(f"{m:2} {nerode_lower_bound(div3, '01', m, 3):8} {nerode_lower_bound(anbn, 'ab', m, m):9}"
          f" {nerode_lower_bound(pal, 'ab', m, m):12}")
```

For "divisible by 3" the count settles at 3, the size of the minimal DFA. For $a^nb^n$ it grows
like $2m + 1$ and for palindromes like $2^{m+1} - 1$: every longer look reveals more classes, the
experimental signature of a non-regular language. (Growth in an experiment is evidence, not proof;
the proof is the infinite pairwise-distinguishable set.)

:::warning Common mistakes
1. **Choosing $p$.** "Let $p = 5$" proves nothing. The adversary picks $p$; your string must be
   given in terms of an arbitrary $p$.
2. **Choosing the split.** "Let $y = ab$" proves nothing either. You must show that **every**
   split with $|y| \ge 1$ and $|xy| \le p$ can be pumped out.
3. **Forgetting $|xy| \le p$.** This condition is your best weapon: it pins $y$ to the start of
   $s$. Choose $s$ so the first $p$ symbols are all the same.
4. **Forgetting $i = 0$.** Pumping *down* (deleting $y$) is often the easiest move, for example
   for $\{a^ib^j : i > j\}$ with $s = a^{p+1}b^p$.
5. **Using the pumping lemma to prove regularity.** The converse is false. The language
   $\{a^ib^jc^k : i = 0 \text{ or } j = k\}$ is not regular, yet every long string in it can be
   pumped (pump the first symbol). Myhill-Nerode, or closure under intersection with $ab^*c^*$,
   proves it non-regular.
6. **Wrong-direction closure.** "$L_1 \cup L_2$ is not regular, so $L_1$ is not regular" is valid
   only if $L_2$ is regular. Two non-regular languages can have a regular union.
:::

:::quiz Quick check
- q: "In the pumping game for proving $L$ non-regular, which choices are yours? Select all that apply."
  type: multi
  options: ["The pumping length $p$", "The string $s$", "The split $s = xyz$", "The number $i$"]
  answer: [B, D]
  solution: |
    1. The lemma says *there exists* $p$, so the adversary picks it: not A.
    2. It says *for every* long $s \in L$, so to refute it you exhibit one $s$: B.
    3. It says *there exists* a split, so the adversary picks it and you must handle all splits: not C.
    4. It says *for every* $i$, so to refute it you exhibit one $i$: D.
- q: "In the proof that $a^nb^n$ is not regular with $s = a^pb^p$, why must $y$ consist only of $a$s?"
  options: ["Because $|xy| \\le p$ and the first $p$ symbols are $a$s", "Because $|y| \\ge 1$", "Because we chose $y = a$", "Because $i = 2$"]
  answer: A
  solution: |
    1. $xy$ is a prefix of $s$ of length at most $p$.
    2. The first $p$ symbols of $a^pb^p$ are all $a$, so $y$, which lies inside $xy$, contains only $a$s: A.
    3. B only says $y$ is non-empty; C is wrong because we do not choose the split; D is the later pumping step.
- q: "Which of these languages are regular? Select all that apply."
  type: multi
  options: ["$\\{a^nb^n : n \\le 1000\\}$", "$\\{a^nb^n : n \\ge 0\\}$", "$\\{a^mb^n : m, n \\ge 0\\}$", "$\\{w : w \\text{ has equally many } a \\text{ and } b\\}$"]
  answer: [A, C]
  solution: |
    1. A is finite, and every finite language is regular (union of single strings): regular.
    2. B is the standard non-regular example.
    3. C is $a^*b^*$: regular.
    4. D intersected with $a^*b^*$ gives B, so D is not regular (closure under intersection).
- q: "A language $L$ has an infinite set of strings, every two of which are distinguishable. What follows?"
  options: ["$L$ is not regular", "$L$ is regular but needs a large DFA", "$L$ is finite", "Nothing; the pumping lemma must be used"]
  answer: A
  solution: |
    1. Pairwise distinguishable strings lie in different classes of the Myhill-Nerode relation.
    2. Infinitely many such strings mean infinitely many classes.
    3. By the Myhill-Nerode theorem, $L$ is not regular: A. B contradicts the theorem; C does not follow; D is wrong because Myhill-Nerode is a complete proof method on its own.
:::

## Exercises

:::exercise [easy] All the splits
Write `splits(s, p)` returning a list of all triples `(x, y, z)` with `x + y + z == s`,
`len(y) >= 1` and `len(x + y) <= p`. How many are there when $|s| \ge p$?

```python starter
def splits(s, p):
    pass
```

```python tests
r = splits("abcd", 2)
assert sorted(r) == sorted([("", "a", "bcd"), ("", "ab", "cd"), ("a", "b", "cd")])
assert len(splits("aaaaaa", 4)) == 10, "p(p+1)/2 splits"
assert all(x + y + z == "hello" and y and len(x + y) <= 3 for x, y, z in splits("hello", 3))
assert splits("ab", 5) == [] or all(len(x + y) <= 2 for x, y, z in splits("ab", 5))
```

:::solution
```python
def splits(s, p):
    out = []
    for a in range(0, p):
        for b in range(a + 1, min(p, len(s)) + 1):
            out.append((s[:a], s[a:b], s[b:]))
    return out
```
A split is fixed by the cut points $a = |x|$ and $b = |xy|$ with $0 \le a < b \le p$. When
$|s| \ge p$ there are $\binom{p+1}{2} = p(p+1)/2$ such pairs. This is why a computer can check
every split for a given $p$, while a proof must reason about all of them at once.
:::
:::

:::exercise [easy] Twice as many b's
Prove that $L = \{a^nb^{2n} : n \ge 0\}$ is not regular, using the pumping lemma.

:::solution
Suppose $L$ is regular with pumping length $p$. Take $s = a^pb^{2p} \in L$, with $|s| = 3p \ge p$.
For any split with $|xy| \le p$ and $|y| \ge 1$, $y = a^k$ with $k \ge 1$, because the first $p$
symbols are $a$s. Then $xy^0z = a^{p-k}b^{2p}$. It has $2p$ $b$s, so it would be in $L$ only with
$p - k = p$ $a$s; since $k \ge 1$ it is not in $L$. This contradicts the pumping lemma, so $L$ is
not regular. $\blacksquare$ (Pumping up with $i = 2$ works too: $a^{p+k}b^{2p}$ needs $2p + 2k$ $b$s.)
:::
:::

:::exercise [medium] A pumping-game player
Write `refutes(member, s, p)` that returns `True` if, for **every** split of `s` (with
$|y| \ge 1$, $|xy| \le p$), some $i \in \{0, 1, 2, 3, 4\}$ gives $xy^iz \notin L$, and `False`
otherwise. Assume `member(s)` is true and `len(s) >= p`. Then use it to check, for $p = 1, \ldots, 7$,
whether $s = a^pba^p$ is a good choice for the palindromes over $\{a, b\}$.

```python starter
def refutes(member, s, p):
    pass
```

```python tests
import re
pal = lambda w: w == w[::-1]
anbn = lambda w: w == "a" * (len(w) // 2) + "b" * (len(w) // 2)
for p in range(1, 8):
    assert refutes(pal, "a" * p + "b" + "a" * p, p), f"a^p b a^p should work for p={p}"
    assert refutes(anbn, "a" * p + "b" * p, p)
abstar = lambda w: re.fullmatch("(ab)*", w) is not None
assert not refutes(abstar, "ab" * 3, 3), "(ab)* is regular: some split survives"
assert not refutes(pal, "a" * 4, 4), "a^p is a bad choice for palindromes"
```

:::solution
```python
def refutes(member, s, p):
    for a in range(0, p):
        for b in range(a + 1, min(p, len(s)) + 1):
            x, y, z = s[:a], s[a:b], s[b:]
            if all(member(x + y * i + z) for i in range(5)):
                return False                     # this split survives every pump we tried
    return True
```
For palindromes, $s = a^pba^p$ traps $y$ among the leading $a$s, and pumping changes the number of
$a$s on the left only, breaking the symmetry around the single $b$. The bad choice $a^p$ fails
because every pump of $a^p$ is still a palindrome. Note that `refutes` returning `True` for small
$p$ is evidence that the string is a good choice, not a proof; the proof is the argument in the
previous sentence, which works for every $p$.
:::
:::

:::exercise [medium] Palindromes by Myhill-Nerode
Prove that the palindromes over $\{a, b\}$ are not regular by finding an infinite set of pairwise
distinguishable strings.

:::hint
Try the strings $a^nb$ for $n \ge 0$. Which suffix completes $a^ib$ into a palindrome?
:::

:::solution
Let $x_n = a^nb$ for $n \ge 0$. Take $i \ne j$ and let $z = a^i$. Then $x_iz = a^iba^i$ is a
palindrome, but $x_jz = a^jba^i$ is not: its reversal is $a^iba^j \ne a^jba^i$ because the single
$b$ sits at a different position. So $z$ distinguishes $x_i$ and $x_j$. The strings $x_0, x_1,
\ldots$ are pairwise distinguishable, so $\equiv_L$ has infinitely many classes and, by the
Myhill-Nerode theorem, the palindromes are not regular. $\blacksquare$ (The set of strings $a^n$ works too,
with $z = ba^i$; any infinite pairwise-distinguishable set will do.)
:::
:::

:::exercise [hard] Powers of two
Prove that $L = \{a^{2^n} : n \ge 0\}$ (unary strings whose length is a power of 2) is not regular.

:::hint
Pump up once. If $|s| = 2^m$ with $2^m > p$, then $xy^2z$ has length $2^m + k$ with
$1 \le k \le p$. Where is the next power of 2 after $2^m$?
:::

:::solution
Suppose $L$ is regular with pumping length $p$. Choose $m$ with $2^m > p$ and let $s = a^{2^m}$,
so $|s| \ge p$. Any split has $y = a^k$ with $1 \le k \le p < 2^m$. Pump with $i = 2$: the length
becomes $2^m + k$, and
$$
2^m < 2^m + k < 2^m + 2^m = 2^{m+1}.
$$
So the new length lies strictly between two consecutive powers of 2 and is not itself a power of 2.
Hence $xy^2z \notin L$, contradicting the pumping lemma, and $L$ is not regular. $\blacksquare$

Notice the slack in the choice of $s$: with only $2^m \ge p$, the case $k = 2^m$ would pump up to
exactly $2^{m+1}$, so we asked for $2^m > p$ to make every inequality strict. In general a unary language is regular only if its set of lengths is eventually periodic
(a unary DFA is a path that runs into a single cycle), which rules out the squares, the powers of 2
and the primes alike.
:::
:::

:::exercise [hard] Lower bounds by experiment
Write `nerode_lower_bound(member, sigma, m, k)`: the number of different signatures among all
prefixes of length at most `m`, where the signature of $x$ is the tuple of answers `member(x + z)`
for all suffixes $z$ of length at most `k` (in a fixed order). Explain why the result is a lower
bound on the number of states of every DFA for the language, and use it to find the exact size of
the minimal DFA for "binary numbers divisible by 5".

```python starter
from itertools import product

def nerode_lower_bound(member, sigma, m, k):
    pass
```

```python tests
div5 = lambda w: (int(w, 2) if w else 0) % 5 == 0
assert nerode_lower_bound(div5, "01", 6, 4) == 5
even_a = lambda w: w.count("a") % 2 == 0
assert nerode_lower_bound(even_a, "ab", 5, 3) == 2
anbn = lambda w: w == "a" * (len(w) // 2) + "b" * (len(w) // 2)
assert [nerode_lower_bound(anbn, "ab", m, m) for m in range(1, 6)] == [3, 5, 7, 9, 11]
```

:::hint
Generate the strings of length at most $n$ with `itertools.product` for each length. Put the
signatures in a set and return its size.
:::

:::solution
```python
from itertools import product

def nerode_lower_bound(member, sigma, m, k):
    def strings(n):
        return ["".join(t) for L in range(n + 1) for t in product(sorted(sigma), repeat=L)]
    suffixes = strings(k)
    return len({tuple(member(x + z) for z in suffixes) for x in strings(m)})
```
If two prefixes have different signatures, some suffix $z$ in the list distinguishes them, so
they lie in different Myhill-Nerode classes. Hence the number of signatures is at most the number
of classes, which equals the minimal number of DFA states. For "divisible by 5" the bound is 5,
and the `mod_dfa(5, 2)` machine from lesson 2 has 5 states, so 5 is exact: the experiment found
the lower bound and the construction matches it. For $a^nb^n$ the bound $2m + 1$ keeps growing with
$m$, consistent with infinitely many classes. The two classes the code finds for "even number of
$a$s" correspond to the two states of the obvious DFA.
:::
:::

:::summary
- A DFA with $p$ states that reads $p$ symbols repeats a state (**pigeonhole**), so the part between the repeats can be **pumped**.
- **Pumping lemma**: if $L$ is regular, some $p$ makes every $s \in L$ with $|s| \ge p$ split as $xyz$ with $|y| \ge 1$, $|xy| \le p$ and $xy^iz \in L$ for all $i \ge 0$.
- To prove non-regularity, play the game: the adversary picks $p$ and the split, **you** pick $s$ and $i$. Use $|xy| \le p$ to trap $y$; remember $i = 0$.
- **Closure** transfers non-regularity: if $L \cap R$ is non-regular for a regular $R$, $L$ is non-regular.
- **Myhill-Nerode**: $L$ is regular iff $\equiv_L$ has finitely many classes, and the minimal DFA has exactly that many states. An infinite set of pairwise **distinguishable** strings proves non-regularity.
- The minimal DFA is **unique** up to renaming, which completes the story of minimisation from lesson 2.
:::
