---
title: "Strings, languages and problems"
minutes: 80
objectives:
  - "Use the vocabulary of alphabets, strings, length, concatenation, reversal and $\\Sigma^*$ precisely"
  - "Build new languages with union, concatenation, power and Kleene star, and compute them on finite samples in Python"
  - "Enumerate $\\Sigma^*$ in shortlex order and convert between strings and their index"
  - "Phrase a decision problem as a language and write a decider for it"
  - "Prove by a diagonal argument that some languages have no program that decides them"
---

A compiler reads your file and must answer one question before anything else: *is this a
valid program?* A form on a website asks whether what you typed is a valid email address.
A network card checks whether a packet header has the right shape. Underneath, all three
are the same question: here is a string of symbols, is it in a certain set of strings or
not? This module studies machines that answer that question, from the very simplest (with a
fixed, finite memory) to ones with a stack. Before you meet any machine you need the
precise language for "strings" and "sets of strings", and you will see a startling fact that
can be proved with nothing but counting: there are yes-or-no questions about strings that
**no program can ever answer**.

## Alphabets and strings

:::definition Alphabet, string, length
An **alphabet** is a finite, non-empty set of symbols, usually written $\Sigma$ (capital
sigma). A **string** (or **word**) over $\Sigma$ is a finite sequence of symbols from
$\Sigma$. The **length** $|w|$ of a string $w$ is the number of symbols in it. The unique
string of length $0$ is the **empty string**, written $\varepsilon$ (epsilon).
:::

Typical alphabets are $\{0, 1\}$ (binary), $\{a, b\}$, the 26 lower-case letters, or all
Unicode characters. The definition only asks for *finite* and *non-empty*: the symbols
themselves can be anything.

Strings combine in a few standard ways:

| Name | Notation | Meaning | Example with $u = ab$, $v = bba$ |
|---|---|---|---|
| **concatenation** | $uv$ | $u$ followed by $v$ | $uv = abbba$ |
| **power** | $u^n$ | $u$ concatenated $n$ times; $u^0 = \varepsilon$ | $u^3 = ababab$ |
| **reversal** | $u^R$ | $u$ backwards | $v^R = abb$ |
| **prefix** | $x$ is a prefix of $w$ | $w = xy$ for some $y$ | prefixes of $u$: $\varepsilon, a, ab$ |
| **substring** | $x$ is a substring of $w$ | $w = yxz$ for some $y, z$ | $bb$ is a substring of $v$ |

Concatenation is associative, $(uv)w = u(vw)$, and $\varepsilon$ is its identity:
$\varepsilon w = w \varepsilon = w$. It is not commutative: $ab \ne ba$. Lengths add:
$|uv| = |u| + |v|$.

We write $\Sigma^n$ for the set of all strings of length exactly $n$, and

$$
\Sigma^* = \Sigma^0 \cup \Sigma^1 \cup \Sigma^2 \cup \cdots
$$

for the set of **all** strings over $\Sigma$ (read "sigma star"), including $\varepsilon$.
$\Sigma^+ = \Sigma^* \setminus \{\varepsilon\}$ is the set of non-empty strings. By the
product rule from math-220, $|\Sigma^n| = |\Sigma|^n$. Python strings are exactly these
mathematical strings, with `""` as $\varepsilon$ and `+` as concatenation:

```python run
from itertools import product

sigma = "ab"
u, v = "ab", "bba"
print("uv     =", u + v)
print("u^3    =", u * 3)
print("v^R    =", v[::-1])
print("|uv|   =", len(u + v), "= |u| + |v| =", len(u) + len(v))
print("u^0 is empty:", u * 0 == "")

def strings_of_length(sigma, n):
    """All strings in Sigma^n, in alphabetical order."""
    return ["".join(t) for t in product(sorted(sigma), repeat=n)]

for n in range(4):
    s = strings_of_length(sigma, n)
    print(f"Sigma^{n}: {len(s)} strings:", s if s != [""] else ["ε"])
```

:::warning Every string is finite
$\Sigma^*$ is an infinite set, but each of its members is a finite string. There is no
"infinitely long string" in $\Sigma^*$. This matters later: an automaton reads a whole input
and then stops, and an argument by induction on $|w|$ always reaches the end.
:::

## Listing every string: shortlex order

Can you list all of $\Sigma^*$ in a single sequence, so that every string turns up at some
finite position? Plain dictionary order fails over $\{a, b\}$: the list $\varepsilon, a, aa,
aaa, \ldots$ never reaches $b$. The fix is to sort by length first and alphabetically within
each length. This is **shortlex order** (also called length-lexicographic order):

$$
\varepsilon,\ a,\ b,\ aa,\ ab,\ ba,\ bb,\ aaa,\ aab,\ \ldots
$$

Every string $w$ appears after finitely many others (at most
$1 + k + k^2 + \cdots + k^{|w|}$ of them, where $k = |\Sigma|$), so shortlex gives a
**bijection** between $\Sigma^*$ and the natural numbers $\mathbb{N} = \{0, 1, 2, \ldots\}$.
In the language of math-120, $\Sigma^*$ is **countably infinite**.

There is a neat formula for the position. Number the symbols $1, 2, \ldots, k$ in alphabetical
order and read the string as a number in **bijective base $k$**, where the digits run from
$1$ to $k$ instead of $0$ to $k-1$. For $w = c_1 c_2 \cdots c_m$ with digit values $d_i$,

$$
\operatorname{index}(w) = \sum_{i=1}^{m} d_i \, k^{m-i}.
$$

```python run
def index(w, sigma):
    """Position of w in shortlex order of sigma* (empty string has index 0)."""
    sigma = sorted(sigma)
    k = len(sigma)
    n = 0
    for c in w:
        n = n * k + (sigma.index(c) + 1)   # digits run 1..k, not 0..k-1
    return n

from itertools import count, product

def shortlex(sigma):
    """Generate every string over sigma, shortest first, alphabetical within a length."""
    for n in count():
        for t in product(sorted(sigma), repeat=n):
            yield "".join(t)

gen = shortlex("ab")
for i in range(10):
    w = next(gen)
    print(i, repr(w), "index =", index(w, "ab"))
```

The column of indices matches the position exactly. You will write the inverse, from a number
back to its string, in the exercises.

## Languages and operations on them

:::definition Language
A **language** over $\Sigma$ is any set of strings over $\Sigma$, that is, any subset
$L \subseteq \Sigma^*$.
:::

A language can be finite ($\{a, ab, abb\}$), infinite (all binary strings with an even number
of 1s), empty ($\emptyset$) or everything ($\Sigma^*$). Two tiny languages cause endless
confusion, so look at them carefully:

* $\emptyset$ is the language with **no** strings.
* $\{\varepsilon\}$ is the language with **one** string, the empty one.

Because languages are sets, union $L_1 \cup L_2$, intersection $L_1 \cap L_2$ and
**complement** $\overline{L} = \Sigma^* \setminus L$ all make sense. Three more operations
come from strings:

:::definition Concatenation, power and star of languages
* **Concatenation**: $L_1 L_2 = \{\, xy : x \in L_1,\ y \in L_2 \,\}$.
* **Power**: $L^0 = \{\varepsilon\}$ and $L^{n+1} = L^n L$.
* **Kleene star**: $L^* = L^0 \cup L^1 \cup L^2 \cup \cdots$, the strings made by gluing
  together any finite number (including zero) of strings from $L$.
* **Reversal**: $L^R = \{\, w^R : w \in L \,\}$.
:::

Note that $\Sigma^*$ is just the Kleene star of the language $\Sigma$ (each symbol being a
string of length 1), so the notation is consistent. Two identities follow straight from the
definitions and are worth memorising: $L\emptyset = \emptyset L = \emptyset$ (there is no $y$
to choose), and $L\{\varepsilon\} = \{\varepsilon\}L = L$. Also $\emptyset^* = \{\varepsilon\}$,
because $\emptyset^0 = \{\varepsilon\}$ and every higher power is empty.

Infinite languages do not fit in a computer, but their strings **up to some length** do.
Working with such truncations is the standard way to experiment:

```python run
def concat(A, B):
    return {x + y for x in A for y in B}

def power(L, n):
    result = {""}
    for _ in range(n):
        result = concat(result, L)
    return result

def star_upto(L, maxlen):
    """All strings of L* with length <= maxlen."""
    result = {""}
    frontier = {""}
    while frontier:
        frontier = {x + y for x in frontier for y in L
                    if len(x + y) <= maxlen} - result
        result |= frontier
    return result

def show(S):
    return sorted(S, key=lambda w: (len(w), w))

L = {"a", "ab"}
print("L^2         =", show(power(L, 2)))
print("L {eps}     =", show(concat(L, {""})))
print("L {} (empty)=", show(concat(L, set())))
print("L* up to 4  =", show(star_upto(L, 4)))
print("empty* up to 4 =", show(star_upto(set(), 4)))
```

`star_upto` is a breadth-first search: start with $\varepsilon$ and keep appending strings
of $L$ until nothing new short enough appears. Notice that it must ignore $\varepsilon \in L$
to terminate, which the `- result` does automatically.

:::example Counting a concatenation
**Problem.** Let $A = \{a, ab\}$ and $B = \{b, bb\}$. How many strings are in $AB$? Is it
always true that $|AB| = |A| \cdot |B|$?

**Plan.** List the four products $xy$ and look for duplicates.

**Solution.**

1. $a \cdot b = ab$, $a \cdot bb = abb$, $ab \cdot b = abb$, $ab \cdot bb = abbb$.
2. The string $abb$ arises twice, from two different splits.
3. So $AB = \{ab, abb, abbb\}$ and $|AB| = 3$, not $4$.

**Check.** `len(concat({"a","ab"}, {"b","bb"}))` gives 3. In general only
$|AB| \le |A| \cdot |B|$ holds; equality needs every string of $AB$ to split in just one way.
This question of **unique decoding** is exactly what matters when designing codes such as
Huffman codes, where a message must split into codewords in only one way.
:::

## Problems are languages

A **decision problem** is a question with a yes-or-no answer for each input: "is $n$ prime?",
"is this graph connected?", "does this program compile?". Every input can be written as a
string: a number in binary, a graph as a list of edges, a program as its source text. Write
$\langle x \rangle$ for the string that encodes object $x$. Then a decision problem
**is** a language:

$$
\textsf{PRIMES} = \{\, \langle n \rangle : n \text{ is prime} \,\} \subseteq \{0,1\}^*,
$$

the set of encodings of yes-instances. Solving the problem means deciding membership in
the language.

:::definition Decider
A **decider** for a language $L$ is a program that, on every input string $w$, halts and
answers `True` if $w \in L$ and `False` if $w \notin L$. A language with a decider is
**decidable**.
:::

This module asks: what is the *weakest* kind of machine that can decide a given language?
Some languages need only a fixed number of bits of memory, however long the input is
(lessons 2 to 5); some need a stack (lessons 6 and 7); some need a full computer
(module theory-281); and some, as you are about to prove, cannot be decided at all.

```python run
def is_prime_binary(w):
    """Decider for PRIMES, with numbers written in binary without leading zeros."""
    if w == "" or (w[0] == "0") or any(c not in "01" for c in w):
        return False                     # not a valid encoding: answer no
    n = int(w, 2)
    if n < 2:
        return False
    d = 2
    while d * d <= n:
        if n % d == 0:
            return False
        d += 1
    return True

def is_palindrome(w):
    return w == w[::-1]

def is_balanced(w):
    depth = 0
    for c in w:
        depth += 1 if c == "(" else -1
        if depth < 0:
            return False
    return depth == 0

for w in ["10", "111", "1001", "1011", "0101"]:
    print(f"{w:>5} in PRIMES? {is_prime_binary(w)}   ({int(w, 2)})")
print(["abba" , is_palindrome("abba")], ["abab", is_palindrome("abab")])
print(["(()())", is_balanced("(()())")], ["())(", is_balanced("())(")])
```

Two small conventions matter here. First, strings that are not valid encodings (like
`0101`, with a leading zero) are simply not in the language, so the decider says `False`.
Second, look at what each decider *remembers*. `is_balanced` keeps one counter, which can
grow without bound. `is_palindrome` needs the whole string. A decider for "even number of
1s" would need a single bit. This difference in memory is what the whole module is about.

:::example Encoding a graph problem
**Problem.** Phrase "does an undirected graph contain a triangle?" as a language over the
alphabet $\{0, 1, \#\}$, and write a decider.

**Plan.** Choose an encoding: the adjacency matrix of an $n$-vertex graph, row by row,
rows separated by $\#$. The language is the set of encodings of graphs with a triangle.

**Solution.**

1. A valid encoding has $n$ rows, each of $n$ bits, with a symmetric matrix and zeros on the
   diagonal. Anything else is not in the language.
2. The graph has a triangle if there are $i < j < l$ with all three pairs adjacent.

```python run
from itertools import combinations

def has_triangle(w):
    rows = w.split("#")
    n = len(rows)
    if any(len(r) != n or set(r) - {"0", "1"} for r in rows):
        return False
    A = [[int(c) for c in r] for r in rows]
    if any(A[i][j] != A[j][i] for i in range(n) for j in range(n)) or any(A[i][i] for i in range(n)):
        return False
    return any(A[i][j] and A[j][l] and A[i][l] for i, j, l in combinations(range(n), 3))

print(has_triangle("011#101#110"))        # a triangle on 3 vertices
print(has_triangle("0100#1010#0101#0010"))  # a path 0-1-2-3: no triangle
print(has_triangle("01#1"))               # malformed: not in the language
```

**Check.** The first graph is $K_3$ itself, the second is a path, the third is not even a
square matrix, and the outputs are `True`, `False`, `False`.
:::

## More languages than programs

Here is the promised surprise. A program is a string (its source code), so there are only
countably many programs. But there are uncountably many languages. So most languages have
no decider at all.

:::theorem Undecidable languages exist
For any alphabet $\Sigma$, the set of all languages over $\Sigma$ is uncountable. Since the set
of programs is countable, some language over $\Sigma$ is decided by no program.
:::

:::proof
List $\Sigma^*$ in shortlex order as $s_0, s_1, s_2, \ldots$; this list contains every
string exactly once (section 2).

Suppose, for a contradiction, that the languages over $\Sigma$ could also be listed as
$L_0, L_1, L_2, \ldots$, with every language appearing somewhere. Define the **diagonal
language**

$$
D = \{\, s_i : s_i \notin L_i \,\}.
$$

$D$ is a language over $\Sigma$, so by assumption $D = L_k$ for some $k$. Ask whether
$s_k \in D$:

* If $s_k \in D$, then by the definition of $D$, $s_k \notin L_k = D$. Contradiction.
* If $s_k \notin D$, then $s_k \notin L_k$, so by the definition of $D$, $s_k \in D$.
  Contradiction.

Both cases are impossible, so no such list exists: the languages over $\Sigma$ are
uncountable.

Now every program is a finite string over some fixed alphabet (say, Unicode), so by
section 2 the programs can be listed $P_0, P_1, \ldots$. Each program decides at most one
language. If every language had a decider, listing the programs would list every language,
which we have just shown is impossible. $\blacksquare$
:::

The proof is the same diagonal argument Cantor used to show the real numbers are
uncountable: $D$ is built to disagree with $L_i$ on the single string $s_i$. You can watch
the construction on any finite list of languages:

```python run
from itertools import count, product

def shortlex(sigma):
    for n in count():
        for t in product(sorted(sigma), repeat=n):
            yield "".join(t)

# A finite list of languages, each given by a membership test.
languages = [
    ("even length",        lambda w: len(w) % 2 == 0),
    ("starts with a",      lambda w: w.startswith("a")),
    ("palindromes",        lambda w: w == w[::-1]),
    ("contains bb",        lambda w: "bb" in w),
    ("all strings",        lambda w: True),
    ("no strings",         lambda w: False),
]

gen = shortlex("ab")
for i, (name, member) in enumerate(languages):
    s = next(gen)
    in_Li = member(s)
    in_D = not in_Li                  # the diagonal flips the answer
    print(f"s_{i} = {s!r:6}  in L_{i} ({name})? {in_Li!s:5}  in D? {in_D!s:5}  -> D differs from L_{i}")
```

Whatever languages you put in the list, $D$ differs from each one somewhere, so $D$ is not on
the list. In theory-281 you will meet a concrete, natural undecidable language (the halting
problem), proved undecidable by exactly this diagonal trick applied to programs.

:::warning Common mistakes
1. **Mixing up $\varepsilon$, $\emptyset$ and $\{\varepsilon\}$.** $\varepsilon$ is a
   string; $\emptyset$ and $\{\varepsilon\}$ are languages with 0 and 1 strings. In
   particular $L\emptyset = \emptyset$ but $L\{\varepsilon\} = L$.
2. **Reading $L^2$ as $\{ww : w \in L\}$.** $L^2 = LL$ lets you choose the two halves
   independently: $\{a, b\}^2 = \{aa, ab, ba, bb\}$, not $\{aa, bb\}$.
3. **Assuming $|AB| = |A||B|$.** Different splits can give the same string (worked
   example 1); only $\le$ holds.
4. **Forgetting that $\varepsilon \in L^*$ always,** even when $L = \emptyset$.
5. **Taking complements in the wrong universe.** $\overline{L}$ means $\Sigma^* \setminus L$
   for the alphabet in use. The complement of "binary strings with an even number of 1s"
   is "binary strings with an odd number of 1s", not "everything that is not such a string,
   including `hello`".
6. **Listing $\Sigma^*$ in dictionary order.** $\varepsilon, a, aa, aaa, \ldots$ never
   reaches $b$; use shortlex.
:::

:::quiz Quick check
- q: 'How many strings are in $\{0,1\}^3$?'
  options: ["3", "6", "8", "9"]
  answer: C
  solution: |
    1. $\{0,1\}^3$ is the set of binary strings of length exactly 3.
    2. Each of the 3 positions has 2 choices, so by the product rule there are $2^3 = 8$.
    3. 3 counts positions, 6 multiplies instead of raising to a power, and 9 is $3^2$ with the roles swapped.
- q: 'Let $L = \{a, ab\}$. Which strings are in $L^2$? Select all that apply.'
  type: multi
  options: ["`aa`", "`aab`", "`aba`", "`abab`", "`ab`"]
  answer: [A, B, C, D]
  solution: |
    1. $L^2 = LL$: choose the first half from $L$ and, independently, the second half from $L$.
    2. The four choices give $a\cdot a = aa$, $a \cdot ab = aab$, $ab \cdot a = aba$, $ab \cdot ab = abab$.
    3. `ab` would need two pieces adding up to length 2 from $\{a, ab\}$, which only $a \cdot a$ does, and that is `aa`. So `ab` is not in $L^2$.
- q: 'What is $\emptyset^*$?'
  options: ['$\emptyset$', '$\{\varepsilon\}$', '$\Sigma^*$', "It is undefined"]
  answer: B
  solution: |
    1. By definition $L^* = L^0 \cup L^1 \cup \cdots$, and $L^0 = \{\varepsilon\}$ for every $L$.
    2. For $L = \emptyset$, every power from $L^1$ on is empty (there is nothing to concatenate).
    3. So $\emptyset^* = \{\varepsilon\}$. It is not $\emptyset$ because zero pieces glued together give the empty string.
- q: "In shortlex order over the alphabet $\\{a, b\\}$, starting from index 0 for the empty string, what is the string with index 5?"
  options: ["`ba`", "`ab`", "`aab`", "`bb`"]
  answer: A
  solution: |
    1. The order is: 0 ε, 1 a, 2 b, 3 aa, 4 ab, 5 ba, 6 bb, 7 aaa.
    2. Index 5 is `ba`. Check with the formula: $b$ has digit 2, $a$ digit 1, so $2 \cdot 2 + 1 = 5$.
- q: "Why does the diagonal proof show that some languages have no decider? Select all that apply."
  type: multi
  options: ["Programs are finite strings, so they can be listed", "Languages over an alphabet cannot be listed", "Every language is infinite", "Each program decides at most one language"]
  answer: [A, B, D]
  solution: |
    1. Programs are strings, so shortlex lists them all: A is a step of the proof.
    2. The diagonal argument shows that no list contains every language: B is a step.
    3. A program that always halts answers yes or no for each string, so it decides exactly one language: D is a step.
    4. C is false (finite languages exist) and is not needed: the argument counts languages, it does not care whether they are finite.
:::

## Exercises

:::exercise [easy] Language operations
Write `concat(A, B)` returning the concatenation of two finite languages (Python sets of
strings) and `reverse_lang(L)` returning $L^R$.

```python starter
def concat(A, B):
    # your code here
    pass

def reverse_lang(L):
    # your code here
    pass
```

```python tests
assert concat({"a", "ab"}, {"b", "bb"}) == {"ab", "abb", "abbb"}, "duplicates collapse in a set"
assert concat({"a"}, set()) == set(), "L times the empty language is empty"
assert concat({"x", "y"}, {""}) == {"x", "y"}, "the language {eps} is the identity"
assert reverse_lang({"abc", "", "ba"}) == {"cba", "", "ab"}
assert reverse_lang(set()) == set()
```

:::solution
```python
def concat(A, B):
    return {x + y for x in A for y in B}

def reverse_lang(L):
    return {w[::-1] for w in L}
```
A set comprehension over all pairs is the definition written in Python. Because the result
is a set, a string produced by two different splits appears once, which is why
$|AB| \le |A||B|$. If `B` is empty, the inner loop never runs and the result is empty: the
code agrees with the identity $L\emptyset = \emptyset$ without any special case.
:::
:::

:::exercise [easy] Prefixes and substrings
Write `prefixes(w)` returning the set of all prefixes of `w` (including `""` and `w` itself)
and `substrings(w)` returning the set of all substrings. How many substrings can a string of
length $n$ have at most?

```python starter
def prefixes(w):
    pass

def substrings(w):
    pass
```

```python tests
assert prefixes("abc") == {"", "a", "ab", "abc"}
assert prefixes("") == {""}
assert substrings("aba") == {"", "a", "b", "ab", "ba", "aba"}
assert len(substrings("abcd")) == 11, "4*5/2 non-empty substrings plus the empty one"
```

:::solution
```python
def prefixes(w):
    return {w[:i] for i in range(len(w) + 1)}

def substrings(w):
    return {w[i:j] for i in range(len(w) + 1) for j in range(i, len(w) + 1)}
```
A string of length $n$ has $n + 1$ prefixes, one for each cut point. A substring is fixed by
a start $i$ and end $j$ with $0 \le i \le j \le n$; the non-empty ones have $i < j$, giving
$\binom{n+1}{2} = n(n+1)/2$ of them, plus $\varepsilon$: at most $n(n+1)/2 + 1$ in total. The
bound is reached when all symbols differ (`abcd` gives 11); repeated letters make some
substrings coincide (`aba` gives 6, not 7).
:::
:::

:::exercise [medium] From index to string
Write `unrank(n, sigma)`, the inverse of `index` from section 2: it returns the string at
position `n` of the shortlex order of `sigma*`.

```python starter
def unrank(n, sigma):
    # your code here
    pass
```

```python tests
assert unrank(0, "ab") == ""
assert [unrank(i, "ab") for i in range(8)] == ["", "a", "b", "aa", "ab", "ba", "bb", "aaa"]
assert unrank(5, "ba") == "ba", "the alphabet is sorted first"
def index(w, sigma):
    sigma = sorted(sigma); n = 0
    for c in w:
        n = n * len(sigma) + sigma.index(c) + 1
    return n
assert all(index(unrank(i, "xyz"), "xyz") == i for i in range(500)), "unrank must invert index"
```

:::hint
In bijective base $k$ the last digit $d \in \{1, \ldots, k\}$ satisfies
$n \equiv d \pmod k$. Subtract 1 first so that the remainder lands in $0, \ldots, k-1$:
digit $= (n-1) \bmod k$, then continue with $(n-1) \,//\, k$.
:::

:::solution
```python
def unrank(n, sigma):
    sigma = sorted(sigma)
    k = len(sigma)
    out = []
    while n > 0:
        n -= 1
        out.append(sigma[n % k])
        n //= k
    return "".join(reversed(out))
```
`index` computes $n = n' k + d$ with $1 \le d \le k$, where $n'$ is the index of the string
without its last symbol. Given $n > 0$, $n - 1 = n'k + (d - 1)$ with $0 \le d - 1 < k$, so
`(n-1) % k` recovers $d - 1$ and `(n-1) // k` recovers $n'$. Repeating until $n = 0$ (the empty
string) peels off the symbols from last to first, which is why we reverse at the end.
:::
:::

:::exercise [medium] Strings without two a's in a row
Let $N_n$ be the number of strings in $\{a, b\}^n$ that do not contain $aa$. Write
`count_no_aa(n)` that computes $N_n$ **without** generating all strings, and explain the
recurrence. (Brute force is only for checking.)

```python starter
def count_no_aa(n):
    # your code here
    pass
```

```python tests
from itertools import product
def brute(n):
    return sum("aa" not in "".join(t) for t in product("ab", repeat=n))
for n in range(12):
    assert count_no_aa(n) == brute(n), f"wrong for n={n}"
assert count_no_aa(40) == 267914296
```

:::hint
Split the strings by their last symbol. One ending in $b$ is any good string of length
$n-1$ followed by $b$. One ending in $a$ must end in $ba$ (or be just $a$).
:::

:::solution
```python
def count_no_aa(n):
    if n == 0:
        return 1
    prev, cur = 1, 2          # N_0, N_1
    for _ in range(n - 1):
        prev, cur = cur, cur + prev
    return cur
```
A good string of length $n \ge 2$ either ends in $b$, and then deleting the $b$ leaves any good
string of length $n-1$ ($N_{n-1}$ choices), or ends in $a$, and then the symbol before must be
$b$, leaving any good string of length $n-2$ ($N_{n-2}$ choices). So
$N_n = N_{n-1} + N_{n-2}$ with $N_0 = 1$, $N_1 = 2$: the Fibonacci numbers shifted by two
(math-220, lesson 4). Notice that the argument only needed to remember *one bit* about the
string so far, "did it end in $a$?"; that is a finite automaton in disguise, as lesson 2 will show.
:::
:::

:::exercise [hard] Star is idempotent
Prove that $(L^*)^* = L^*$ for every language $L$. Then check it in Python on $L = \{ab, b\}$
for strings up to length 8, using `star_upto` from section 3.

```python starter
def star_upto(L, maxlen):
    result = {""}
    frontier = {""}
    while frontier:
        frontier = {x + y for x in frontier for y in L if len(x + y) <= maxlen} - result
        result |= frontier
    return result

def check_idempotent(L, maxlen):
    """Return True if (L*)* and L* agree on all strings of length <= maxlen."""
    # your code here
    pass
```

```python tests
assert check_idempotent({"ab", "b"}, 8) is True
assert check_idempotent({"a"}, 6) is True
assert check_idempotent(set(), 5) is True
```

:::hint
Show the two inclusions. One is immediate because $K \subseteq K^*$ for every $K$. For the
other, take a string of $(L^*)^*$, write it as a concatenation of pieces from $L^*$, and write
each piece as a concatenation of strings from $L$.
:::

:::solution
**Proof.** ($\supseteq$) For any language $K$, $K = K^1 \subseteq K^*$. Taking $K = L^*$ gives
$L^* \subseteq (L^*)^*$.

($\subseteq$) Let $w \in (L^*)^*$. Then $w = u_1 u_2 \cdots u_m$ for some $m \ge 0$ with each
$u_i \in L^*$. Each $u_i$ is in turn $u_i = v_{i,1} \cdots v_{i,r_i}$ with every
$v_{i,j} \in L$. Concatenation is associative, so
$w = v_{1,1} \cdots v_{1,r_1} v_{2,1} \cdots v_{m,r_m}$, a concatenation of
$r_1 + \cdots + r_m$ strings of $L$ (zero of them if $m = 0$, giving $w = \varepsilon$). Hence
$w \in L^*$. Both inclusions hold, so $(L^*)^* = L^*$. $\blacksquare$

```python
def star_upto(L, maxlen):
    result = {""}
    frontier = {""}
    while frontier:
        frontier = {x + y for x in frontier for y in L if len(x + y) <= maxlen} - result
        result |= frontier
    return result

def check_idempotent(L, maxlen):
    once = star_upto(L, maxlen)
    twice = star_upto(once, maxlen)
    return once == twice
```
Truncating at `maxlen` is safe here because both stars only ever concatenate, and
concatenation never shortens a string: every string of length $\le$ `maxlen` in $(L^*)^*$ is
built from pieces that are themselves of length $\le$ `maxlen`. The check is evidence, the
proof is the guarantee.
:::
:::

:::exercise [hard] A diagonal you can run
Given a finite list of deciders (Python functions from strings to bools), write
`diagonal_witness(deciders, sigma)` that returns a decider `D` (a function) such that for every
`i`, `D` and `deciders[i]` disagree on the `i`-th string of the shortlex order of `sigma*`. Then
explain why no **finite or infinite** list of deciders can contain every language.

```python starter
from itertools import count, product

def shortlex(sigma):
    for n in count():
        for t in product(sorted(sigma), repeat=n):
            yield "".join(t)

def diagonal_witness(deciders, sigma):
    # your code here
    pass
```

```python tests
from itertools import islice
ds = [lambda w: True, lambda w: len(w) % 2 == 0, lambda w: "b" in w, lambda w: w == w[::-1]]
D = diagonal_witness(ds, "ab")
strings = list(islice(shortlex("ab"), len(ds)))
for i, s in enumerate(strings):
    assert D(s) != ds[i](s), f"D must disagree with decider {i} on {s!r}"
assert D("bbbbbbbbbb") in (True, False), "D must answer every string"
```

:::hint
First pair each decider with its string: zip `range(len(deciders))` with `shortlex(sigma)` and
store the positions in a dictionary from string to index. The function you return looks the input
up: if it is $s_i$, answer the opposite of decider $i$; otherwise any fixed answer will do.
:::

:::solution
```python
from itertools import count, product

def shortlex(sigma):
    for n in count():
        for t in product(sorted(sigma), repeat=n):
            yield "".join(t)

def diagonal_witness(deciders, sigma):
    position = {}
    for i, s in zip(range(len(deciders)), shortlex(sigma)):
        position[s] = i
    def D(w):
        if w in position:
            i = position[w]
            return not deciders[i](w)     # flip decider i on string s_i
        return False                      # any fixed answer elsewhere
    return D
```
`D` flips the answer of decider $i$ on string $s_i$, so it differs from every decider in the
list. For an infinite list the same definition, $D = \{s_i : s_i \notin L_i\}$, still differs
from every $L_i$ at $s_i$, because each $s_i$ is a single, finite string that sits at a
finite position. Hence any list of languages misses some language, the set of languages is
uncountable, and since the deciders (being programs) form a countable set, some language has
no decider. In the infinite case $D$ need not be decidable itself: that is the whole point.
:::
:::

:::summary
- An **alphabet** $\Sigma$ is a finite non-empty set; a **string** is a finite sequence over it; $\varepsilon$ is the empty string and $|w|$ the length.
- $\Sigma^*$ is the set of all strings; $|\Sigma^n| = |\Sigma|^n$. **Shortlex** order lists $\Sigma^*$ as $s_0, s_1, \ldots$, so $\Sigma^*$ is countable; the index is the string read in bijective base $|\Sigma|$.
- A **language** is a subset of $\Sigma^*$. Besides the set operations you can take **concatenation** $L_1L_2$, **powers** $L^n$ and the **Kleene star** $L^*$; remember $L\emptyset = \emptyset$, $L\{\varepsilon\} = L$ and $\emptyset^* = \{\varepsilon\}$.
- A **decision problem** is a language of encodings of yes-instances; a **decider** answers membership on every input.
- The **diagonal argument** shows the languages over $\Sigma$ are uncountable while programs are countable, so **undecidable languages exist**.
- The rest of the module classifies languages by how much memory a machine needs to decide them: finite memory (regular languages) and a stack (context-free languages).
:::
