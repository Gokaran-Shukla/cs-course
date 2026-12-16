---
title: "Regular expressions"
minutes: 100
objectives:
  - "Read and write regular expressions, and give the language of an expression by structural recursion"
  - "Parse a regular expression and convert it to an NFA with Thompson's construction"
  - "Convert a finite automaton to a regular expression by state elimination"
  - "State and prove Kleene's theorem: regular expressions and finite automata describe the same languages"
  - "Explain why practical regex engines can be exponentially slow, and which of their features are not regular"
---

Every programmer meets regular expressions: `grep 'error|warn' log.txt`, a pattern that checks
a postcode, a search-and-replace in an editor. They feel like a mini-language invented for text
processing, but they began in 1951 as Stephen Kleene's notation for describing what networks of
idealised neurons could recognise. Kleene proved a theorem that still underpins every regex
engine: the languages you can describe with a regular expression are **exactly** the languages a
finite automaton can recognise. In this lesson you will prove it in both directions, and in doing
so you will write the core of a real regex engine. You will also see why some regex engines take
longer than the age of the universe on a 50-character input, and how Thompson's 1968 method avoids
that.

## Syntax and meaning

:::definition Regular expression
The **regular expressions** over an alphabet $\Sigma$ are defined inductively:

* $\emptyset$ and $\varepsilon$ are regular expressions, and so is every symbol $a \in \Sigma$;
* if $R$ and $S$ are regular expressions, so are $(R \mid S)$, $(RS)$ and $(R^*)$.

Their **languages** are defined by recursion on the same structure:

$$
L(\emptyset) = \emptyset,\quad L(\varepsilon) = \{\varepsilon\},\quad L(a) = \{a\},
$$
$$
L(R \mid S) = L(R) \cup L(S),\quad L(RS) = L(R)\,L(S),\quad L(R^*) = L(R)^*.
$$
:::

So a regular expression is a recipe that combines one-symbol languages with exactly the three
operations of lesson 1: union, concatenation and star. To save brackets, **star binds tightest,
then concatenation, then union**: $ab^* \mid c$ means $(a(b^*)) \mid c$. Common shorthands, all
definable from the basic operations:

| Shorthand | Meaning | Example |
|---|---|---|
| $R^+$ | $RR^*$, one or more | $(0 \mid 1)^+$: non-empty binary strings |
| $R?$ | $R \mid \varepsilon$, optional | $-?\,d^+$: integers with optional sign |
| $\Sigma$ or `.` | any one symbol | $\Sigma^* aba \Sigma^*$: contains $aba$ |
| `[a-z]` | a class: $a \mid b \mid \cdots \mid z$ | identifiers: `[a-z][a-z0-9]*` |

A few examples over $\{0, 1\}$ to read carefully:

| Expression | Language |
|---|---|
| $(0 \mid 1)^* 1 (0 \mid 1)(0 \mid 1)$ | third symbol from the end is 1 (lesson 3) |
| $0^* (1 0^* 1 0^*)^*$ | even number of 1s |
| $(0 \mid 10)^* (1 \mid \varepsilon)$ | no two 1s in a row |
| $(01)^* \mid (10)^*$ | alternating strings of even length |

The structure of an expression is a tree, and code that handles regular expressions works on
that tree. Here is a complete **recursive-descent parser** for the basic syntax (with `()`
written for $\varepsilon$, and $\emptyset$ left out because you never type it). Each function
handles one precedence level, exactly as in the grammar

```text
alt  ->  cat ( '|' cat )*
cat  ->  star*                (an empty concatenation means epsilon)
star ->  atom '*'*
atom ->  symbol | '(' alt ')'
```

```python run
def parse(pattern):
    """Parse a regular expression into a tree of tuples:
    ('sym', c), ('eps',), ('alt', R, S), ('cat', R, S), ('star', R)."""
    pos = 0
    def peek():
        return pattern[pos] if pos < len(pattern) else None
    def eat(c):
        nonlocal pos
        assert peek() == c, f"expected {c!r} at {pos} in {pattern!r}"
        pos += 1
    def alt():
        node = cat()
        while peek() == "|":
            eat("|")
            node = ("alt", node, cat())
        return node
    def cat():
        node = ("eps",)
        while peek() is not None and peek() not in "|)":
            nxt = star()
            node = nxt if node == ("eps",) else ("cat", node, nxt)
        return node
    def star():
        node = atom()
        while peek() == "*":
            eat("*")
            node = ("star", node)
        return node
    def atom():
        nonlocal pos
        c = peek()
        if c == "(":
            eat("("); node = alt(); eat(")")
            return node
        if c is None or c in "|)*":
            raise SyntaxError(f"unexpected {c!r} at position {pos}")
        pos += 1
        return ("sym", c)
    tree = alt()
    if pos != len(pattern):
        raise SyntaxError(f"unexpected {peek()!r} at position {pos}")
    return tree

def show_tree(t, indent=0):
    label = t[0] + (" " + t[1] if t[0] == "sym" else "")
    print("  " * indent + label)
    for child in t[1:]:
        if isinstance(child, tuple):
            show_tree(child, indent + 1)

show_tree(parse("ab*|c"))
print()
show_tree(parse("(a|b)*abb"))
```

The first tree shows the precedence rules at work: the union is at the root and the star applies
only to `b`.

:::warning Regular-expression algebra traps
Some identities hold for every $R, S$: $R \mid \emptyset = R$, $R\varepsilon = R$,
$R\emptyset = \emptyset$, $\emptyset^* = \varepsilon$, $(R^*)^* = R^*$, $R^*R^* = R^*$,
$(R \mid S)^* = (R^*S^*)^*$. Some look true but are **false** in general:

* $RS = SR$ fails: $ab \ne ba$.
* $(R \mid S)^* = R^* \mid S^*$ fails: $ab \in L((a \mid b)^*)$ but not in $L(a^* \mid b^*)$.
* $(RS)^* = R^*S^*$ fails: $aab \in L(a^*b^*)$ but not in $L((ab)^*)$.
* $R^* \emptyset = \varepsilon$ fails: anything concatenated with $\emptyset$ is $\emptyset$.
:::

## From expressions to automata: Thompson's construction

To match a regular expression you can turn it into an NFA. Ken Thompson's 1968 construction does
this by recursion on the tree, building for each subexpression an NFA **fragment** with exactly
one start state and one accepting state, and no transitions into the start or out of the accept
state:

```text
symbol a:     (s) --a--> (f)               epsilon:   (s) --eps--> (f)

R S:          [ R ] --eps--> [ S ]          start of R, accept of S

R | S:        (s) --eps--> [ R ] --eps--> (f)
              (s) --eps--> [ S ] --eps--> (f)

R*:           (s) --eps--> [ R ] --eps--> (f)      plus  (s) --eps--> (f)      (zero copies)
                             ^-----eps------+      R's accept back to R's start (more copies)
```

These are the union, concatenation and star constructions of lesson 3, specialised to fragments.
Each node of the tree adds at most two states, so a regular expression with $m$ symbols and
operators gives an NFA with at most $2m$ states and at most $4m$ transitions.

:::theorem Regular expressions describe regular languages
For every regular expression $R$, $L(R)$ is regular.
:::

:::proof
By **structural induction** on $R$, the form of induction that follows the inductive definition.
Base cases: $\emptyset$, $\{\varepsilon\}$ and $\{a\}$ are accepted by NFAs with at most two
states (no transitions, one $\varepsilon$-transition, one $a$-transition). Inductive cases: if
$L(R)$ and $L(S)$ are regular, then $L(R \mid S) = L(R) \cup L(S)$, $L(RS) = L(R)L(S)$ and
$L(R^*) = L(R)^*$ are regular by the closure theorem of lesson 3. $\blacksquare$
:::

```python run
def parse(pattern):
    pos = 0
    def peek():
        return pattern[pos] if pos < len(pattern) else None
    def alt():
        nonlocal pos
        node = cat()
        while peek() == "|":
            pos += 1
            node = ("alt", node, cat())
        return node
    def cat():
        node = ("eps",)
        while peek() is not None and peek() not in "|)":
            nxt = star()
            node = nxt if node == ("eps",) else ("cat", node, nxt)
        return node
    def star():
        nonlocal pos
        node = atom()
        while peek() == "*":
            pos += 1
            node = ("star", node)
        return node
    def atom():
        nonlocal pos
        c = peek()
        pos += 1
        if c == "(":
            node = alt()
            pos += 1                      # skip ')'
            return node
        return ("sym", c)
    return alt()

def thompson(tree):
    delta, count = {}, [0]
    def new():
        count[0] += 1
        return count[0]
    def edge(p, c, q):
        delta.setdefault((p, c), set()).add(q)
    def build(node):                      # returns (start, accept) of a fragment
        kind = node[0]
        if kind in ("sym", "eps"):
            s, f = new(), new()
            edge(s, node[1] if kind == "sym" else "", f)
        elif kind == "cat":
            s, m1 = build(node[1])
            m2, f = build(node[2])
            edge(m1, "", m2)
        elif kind == "alt":
            s, f = new(), new()
            for child in node[1:]:
                cs, cf = build(child)
                edge(s, "", cs); edge(cf, "", f)
        elif kind == "star":
            s, f = new(), new()
            cs, cf = build(node[1])
            edge(s, "", cs); edge(s, "", f); edge(cf, "", cs); edge(cf, "", f)
        return s, f
    start, accept = build(tree)
    return {"states": set(range(1, count[0] + 1)),
            "alphabet": {c for (_, c) in delta if c != ""},
            "delta": delta, "start": start, "accept": {accept}}

def nfa_accepts(nfa, w):
    def close(S):
        S, stack = set(S), list(S)
        while stack:
            for r in nfa["delta"].get((stack.pop(), ""), set()):
                if r not in S:
                    S.add(r); stack.append(r)
        return S
    cur = close({nfa["start"]})
    for c in w:
        cur = close(set().union(*[nfa["delta"].get((q, c), set()) for q in cur]))
    return bool(cur & nfa["accept"])

nfa = thompson(parse("(a|b)*abb"))
print("Thompson NFA states:", len(nfa["states"]))
for w in ["abb", "aabb", "babb", "ab", "abba", ""]:
    print(f"{w!r:8} {nfa_accepts(nfa, w)}")
```

(This compact parser skips error checking to keep the block short; the full one is above.)

:::example Checking our engine against Python's
**Problem.** Our `parse` + `thompson` + `nfa_accepts` pipeline is a regex matcher. Check that it
agrees with Python's `re.fullmatch` on several patterns and on every string over $\{a,b\}$ up to
length 9.

**Plan.** Python's `re` uses the same notation for `|`, `*` and brackets, so the patterns can be
passed to both unchanged. `re.fullmatch` asks whether the *whole* string matches, which is the
automaton notion of acceptance (plain `re.search` would look for a match anywhere inside).

**Solution.**

1. Build the NFA for each pattern once.
2. Loop over all $2^{10} - 1 = 1023$ strings of length at most 9.
3. Count disagreements.

```python run
import re
from itertools import product

def parse(p):
    pos = 0
    def peek(): return p[pos] if pos < len(p) else None
    def alt():
        nonlocal pos
        n = cat()
        while peek() == "|":
            pos += 1; n = ("alt", n, cat())
        return n
    def cat():
        n = ("eps",)
        while peek() is not None and peek() not in "|)":
            m = star(); n = m if n == ("eps",) else ("cat", n, m)
        return n
    def star():
        nonlocal pos
        n = atom()
        while peek() == "*":
            pos += 1; n = ("star", n)
        return n
    def atom():
        nonlocal pos
        c = peek(); pos += 1
        if c == "(":
            n = alt(); pos += 1; return n
        return ("sym", c)
    return alt()

def thompson(tree):
    delta, count = {}, [0]
    def new():
        count[0] += 1; return count[0]
    def edge(a, c, b): delta.setdefault((a, c), set()).add(b)
    def build(n):
        if n[0] in ("sym", "eps"):
            s, f = new(), new(); edge(s, n[1] if n[0] == "sym" else "", f)
        elif n[0] == "cat":
            s, m1 = build(n[1]); m2, f = build(n[2]); edge(m1, "", m2)
        elif n[0] == "alt":
            s, f = new(), new()
            for ch in n[1:]:
                cs, cf = build(ch); edge(s, "", cs); edge(cf, "", f)
        else:
            s, f = new(), new(); cs, cf = build(n[1])
            for a, b in [(s, cs), (s, f), (cf, cs), (cf, f)]: edge(a, "", b)
        return s, f
    s, f = build(tree)
    return {"delta": delta, "start": s, "accept": {f}}

def nfa_accepts(nfa, w):
    def close(S):
        S, st = set(S), list(S)
        while st:
            for r in nfa["delta"].get((st.pop(), ""), set()):
                if r not in S: S.add(r); st.append(r)
        return S
    cur = close({nfa["start"]})
    for c in w:
        cur = close(set().union(*[nfa["delta"].get((q, c), set()) for q in cur]))
    return bool(cur & nfa["accept"])

patterns = ["(a|b)*abb", "a*(ba*ba*)*", "(ab|b)*a", "((a|())b)*", "a(a|b)*a|a"]
strings = ["".join(t) for n in range(10) for t in product("ab", repeat=n)]
for p in patterns:
    nfa = thompson(parse(p))
    bad = [w for w in strings if nfa_accepts(nfa, w) != bool(re.fullmatch(p, w))]
    print(f"{p:14} strings tested: {len(strings)}  disagreements: {len(bad)}")
```

**Check.** Zero disagreements for every pattern, including one with an explicit $\varepsilon$
written as `()`. Testing against an independent implementation like this is called
**differential testing**, and it is exactly how you will test the project's regex engine.
:::

## From automata to expressions: state elimination

The other direction of Kleene's theorem needs a way to read a regular expression off any finite
automaton. The idea is to let arrows carry whole regular expressions instead of single symbols,
then remove states one at a time, patching the arrows so that the language does not change.

:::definition Generalised NFA
A **generalised NFA** (**GNFA**) is a finite automaton whose arrows are labelled by regular
expressions. It reads a whole block of input matching an arrow's label in one move. We use GNFAs
with a start state that has no incoming arrows, a single accepting state with no outgoing
arrows, and at most one arrow from each state to each state (parallel arrows are merged with $\mid$).
:::

**Eliminating a state** $k$. For every pair of other states $i$ and $j$, a path
$i \to k \to \cdots \to k \to j$ reads something matching $R_{ik}$, then any number of loops
$R_{kk}$, then $R_{kj}$. So replace the label of $i \to j$ by

$$
R_{ij} \;\mid\; R_{ik}\,(R_{kk})^*\,R_{kj},
$$

and delete $k$. (A missing arrow counts as $\emptyset$, which makes the whole new term vanish.)

```text
              R_kk                                    R_ij | R_ik (R_kk)* R_kj
             +----+
             v    |                   ==>
  (i) --R_ik--> (k) --R_kj--> (j)            (i) -------------------------------> (j)
   +---------------R_ij-------^
```

:::theorem Kleene's theorem (1956)
A language is regular if and only if some regular expression describes it.
:::

:::proof
"If" is the theorem of section 2. For "only if", let $M$ be a DFA for the language. Build a GNFA:
add a new start state $s$ with an $\varepsilon$-arrow to $M$'s start, a new accepting state $t$
with $\varepsilon$-arrows from each of $M$'s accepting states, and merge parallel arrows with
$\mid$. This GNFA accepts $L(M)$.

**Claim:** eliminating one state $k \notin \{s, t\}$ as above does not change the language. A
run of the old GNFA from $s$ to $t$ visits $k$ in maximal consecutive stretches
$i \to k \to k \to \cdots \to k \to j$ with $i, j \ne k$; such a stretch reads a string in
$L(R_{ik}(R_{kk})^*R_{kj})$, so the new GNFA can read the same string with the single arrow
$i \to j$. Conversely, a move of the new GNFA along $i \to j$ reads a string matching either
$R_{ij}$ (an old move) or $R_{ik}(R_{kk})^*R_{kj}$ (a sequence of old moves through $k$). So both
GNFAs accept the same strings.

Eliminate the states of $M$ one at a time. Each step preserves the language, and at the end only
$s$ and $t$ remain, joined by one arrow labelled by some regular expression $R$ (or by nothing,
meaning $\emptyset$). The GNFA with two states accepts exactly $L(R)$, so $L(R) = L(M)$. $\blacksquare$
:::

The code applies a few simplifications as it builds expressions (such as $\varepsilon R = R$ and
$R \mid R = R$), otherwise the output fills the screen. Then it checks the result by turning the
expression *back* into an NFA:

```python run
import re
from itertools import product

EPS = ("eps",)
def alt(a, b):                       # None stands for the empty language
    if a is None: return b
    if b is None or a == b: return a
    return ("alt", a, b)
def cat(a, b):
    if a is None or b is None: return None
    if a == EPS: return b
    if b == EPS: return a
    return ("cat", a, b)
def star(a):
    if a is None or a == EPS: return EPS
    return a if a[0] == "star" else ("star", a)

def show(r, prec=0):
    """Print with as few brackets as precedence allows; epsilon is written ()."""
    kind = r[0]
    if kind == "sym": return r[1]
    if kind == "eps": return "()"
    if kind == "alt":
        s = show(r[1], 0) + "|" + show(r[2], 0)
        return f"({s})" if prec > 0 else s
    if kind == "cat":
        s = show(r[1], 1) + show(r[2], 1)
        return f"({s})" if prec > 1 else s
    return show(r[1], 3) + "*"

def dfa_to_regex(dfa):
    R = {}
    def add(i, j, r):
        R[(i, j)] = alt(R.get((i, j)), r)
    for (p, c), q in dfa["delta"].items():
        add(p, q, ("sym", c))
    add("START", dfa["start"], EPS)
    for f in dfa["accept"]:
        add(f, "END", EPS)
    for k in sorted(dfa["states"], key=repr):           # eliminate each original state
        loop = star(R.get((k, k)))
        ins = [i for (i, j) in R if j == k and i != k]
        outs = [j for (i, j) in R if i == k and j != k]
        for i in ins:
            for j in outs:
                add(i, j, cat(R[(i, k)], cat(loop, R[(k, j)])))
        R = {key: r for key, r in R.items() if k not in key}
    r = R.get(("START", "END"))
    return None if r is None else show(r)

even_ones = {"states": {"e", "o"}, "alphabet": {"0", "1"},
             "delta": {("e", "0"): "e", ("e", "1"): "o", ("o", "0"): "o", ("o", "1"): "e"},
             "start": "e", "accept": {"e"}}
div3 = {"states": {0, 1, 2}, "alphabet": {"0", "1"},
        "delta": {(r, c): (2 * r + int(c)) % 3 for r in range(3) for c in "01"},
        "start": 0, "accept": {0}}

for name, d, truth in [("even 1s", even_ones, lambda w: w.count("1") % 2 == 0),
                       ("div by 3", div3, lambda w: (int(w, 2) if w else 0) % 3 == 0)]:
    rx = dfa_to_regex(d)
    strings = ["".join(t) for n in range(12) for t in product("01", repeat=n)]
    bad = sum(bool(re.fullmatch(rx, w)) != truth(w) for w in strings)
    print(f"{name}: {rx}\n   checked {len(strings)} strings, disagreements: {bad}")
```

The expression for "divisible by 3" is correct but long. Different elimination orders give
different (equivalent) expressions, and in the worst case the expression can be exponentially
longer than the automaton. Finding the *shortest* equivalent expression is a hard problem, which
is why tools rarely try.

:::example State elimination by hand
**Problem.** Find a regular expression for the DFA over $\{a, b\}$ with states $1, 2$, start $1$,
accepting $\{2\}$, and transitions $1 \xrightarrow{a} 1$, $1 \xrightarrow{b} 2$,
$2 \xrightarrow{a} 1$, $2 \xrightarrow{b} 2$. (It accepts the strings ending in $b$.)

**Plan.** Add $s$ and $t$, eliminate state 1, then state 2.

**Solution.**

1. Arrows: $s \xrightarrow{\varepsilon} 1$, $1 \xrightarrow{a} 1$, $1 \xrightarrow{b} 2$,
   $2 \xrightarrow{a} 1$, $2 \xrightarrow{b} 2$, $2 \xrightarrow{\varepsilon} t$.
2. Eliminate 1. Its loop is $a$. Arrows into 1 come from $s$ (label $\varepsilon$) and 2
   (label $a$); the only arrow out goes to 2 (label $b$). New labels:
   * $s \to 2$: $\varepsilon\, a^* b = a^*b$;
   * $2 \to 2$: old $b$, plus $a\, a^* b$, giving $b \mid aa^*b$.
3. Eliminate 2. Its loop is $b \mid aa^*b$. In: $s$ (label $a^*b$). Out: $t$ (label $\varepsilon$).
   New label $s \to t$: $a^*b\,(b \mid aa^*b)^*$.

**Check.** Every string matching $a^*b(b \mid aa^*b)^*$ ends in $b$, since each piece ends in $b$.
Conversely, a string ending in $b$ splits after each $b$ into pieces of the form $a^*b$, and
$a^*b = b \mid aa^*b$, so it matches. A human would simplify to $(a \mid b)^* b$; the algorithm's
answer is equivalent, just less elegant.
:::

## Regexes in the wild

The `re` module of Python, and the regex libraries of Perl, Java and JavaScript, are not built on
the subset construction or on Thompson's simulation. They use **backtracking**: try one choice,
and if the match fails later, go back and try the next. On most patterns this is fast. On some it
takes exponential time, because the number of ways to split the input explodes:

```python run
import re, time

for n in range(18, 31, 2):
    t = time.perf_counter()
    re.fullmatch(r"(a|aa)*b", "a" * n)        # no b, so every split must be tried
    print(f"n = {n}: {1000 * (time.perf_counter() - t):8.2f} ms")
```

Each extra two characters multiplies the time by about $2.6$: the number of ways to write $n$ as
a sum of 1s and 2s is a Fibonacci number. With a pattern like `(a*)*b` and a few dozen characters,
a backtracking engine may never finish; such **catastrophic backtracking** has taken down real web
services. Thompson's simulation, which tracks the *set* of NFA states, takes time
$O(|w| \cdot m)$ for an expression of size $m$, whatever the pattern. Russ Cox's article series
*Regular Expression Matching Can Be Simple And Fast* tells this story well, and Google's RE2
library and Rust's `regex` crate use automata for exactly this reason.

Why do the backtracking engines persist? Because they offer features that automata cannot
provide. A **backreference** such as `(a*)b\1` matches $a^n b a^n$: the second block must repeat
exactly what the first block matched. As lesson 5 will prove, $\{a^nba^n : n \ge 0\}$ is not a
regular language, so no finite automaton can match it. "Regex" in programming has grown beyond
regular expressions in the mathematical sense, and those extensions cost the linear-time guarantee.

:::warning Common mistakes
1. **Precedence.** $ab^*$ is $a(b^*)$, not $(ab)^*$; $a \mid bc$ is $a \mid (bc)$. When unsure,
   draw the tree.
2. **$\varepsilon$ versus $\emptyset$.** $\varepsilon$ matches the empty string; $\emptyset$
   matches nothing. $R\varepsilon = R$ but $R\emptyset = \emptyset$; $\emptyset^* = \varepsilon$.
3. **"Distributing" a star.** $(R \mid S)^* \ne R^* \mid S^*$ and $(RS)^* \ne R^*S^*$.
4. **`search` versus `fullmatch`.** A language question asks whether the *whole* string
   matches. Python's `re.search("ab*", "xxabbb")` succeeds because it finds a match inside.
5. **Star of a fragment without fresh states.** Building $R^*$ by looping $R$'s accept back to
   its start and making that start accepting can accept wrong strings (lesson 3, worked example 2).
   Thompson's construction adds new start and accept states.
6. **Forgetting the $R_{ij}$ term** in state elimination. The new label is $R_{ij} \mid
   R_{ik}R_{kk}^*R_{kj}$; dropping $R_{ij}$ loses the paths that avoided $k$.
:::

:::quiz Quick check
- q: "Which strings are in the language of `ab*|c`? Select all that apply."
  type: multi
  options: ["`a`", "`abbb`", "`c`", "`abab`", "`ac`"]
  answer: [A, B, C]
  solution: |
    1. By precedence, `ab*|c` means $(a(b^*)) \mid c$.
    2. The left part matches an `a` followed by any number of `b`s: `a` (A) and `abbb` (B).
    3. The right part matches `c` (C).
    4. `abab` would need $(ab)^*$, and `ac` would need concatenation with `c`, which the union does not give: D and E are out.
- q: "Is $(a \\mid b)^* = (a^* b^*)^*$ as languages?"
  options: ["Yes", "No, the right side misses `ba`", "No, the right side misses the empty string", "No, the left side misses `aab`"]
  answer: A
  solution: |
    1. Both sides contain only strings over $\{a, b\}$, so the right is a subset of the left.
    2. Any string over $\{a, b\}$ is a sequence of single symbols, and each symbol $a$ or $b$ matches $a^*b^*$ (take the other part empty). So it matches $(a^*b^*)^*$.
    3. Hence they are equal: **yes**. `ba` = $(b)(a)$ with pieces $a^0b^1$ and $a^1b^0$; the empty string is zero pieces.
- q: "Thompson's construction is applied to a regular expression with 10 symbols and operators. What is the largest number of NFA states it can produce?"
  options: ["10", "20", "40", "1024"]
  answer: B
  solution: |
    1. Each node of the expression tree adds at most two new states (a symbol: 2; union or star: 2 new; concatenation: 0 new).
    2. So 10 nodes give at most $2 \times 10 = 20$ states.
    3. 1024 confuses Thompson's construction with the subset construction, which can be exponential.
- q: "Why can Python's `re` take exponential time while Thompson's simulation cannot?"
  options: ["`re` backtracks through choices one at a time; Thompson tracks all choices at once as a set of states", "`re` is written in Python", "Thompson's method only works on short strings", "`re` builds a DFA first"]
  answer: A
  solution: |
    1. A backtracking engine follows one choice and retries others after failure; the number of choice sequences can be exponential.
    2. Thompson's method keeps the set of all NFA states reachable so far, at most $m$ of them, and updates it once per symbol: time $O(|w| \cdot m)$.
    3. B is false (the engine is written in C), C is false, and D is false (building a DFA would give linear-time matching too).
:::

## Exercises

:::exercise [easy] Write the expressions
Give Python regular expressions (using only literal symbols, `|`, `*` and brackets) for these
languages over $\{a, b\}$. They are checked with `re.fullmatch`.

* `no_aa`: strings with no two $a$s in a row.
* `odd_len`: strings of odd length.
* `ends_ab_or_ba`: strings that end in $ab$ or in $ba$.

```python starter
no_aa = ""
odd_len = ""
ends_ab_or_ba = ""
```

```python tests
import re
from itertools import product
for n in range(10):
    for t in product("ab", repeat=n):
        w = "".join(t)
        assert bool(re.fullmatch(no_aa, w)) == ("aa" not in w), f"no_aa wrong on {w!r}"
        assert bool(re.fullmatch(odd_len, w)) == (len(w) % 2 == 1), f"odd_len wrong on {w!r}"
        assert bool(re.fullmatch(ends_ab_or_ba, w)) == (w[-2:] in ("ab", "ba")), f"ends_ab_or_ba wrong on {w!r}"
for name in ("no_aa", "odd_len", "ends_ab_or_ba"):
    assert set(globals()[name]) <= set("ab|*()"), f"{name}: use only a, b, |, * and brackets"
```

:::solution
```python
no_aa = "(b|ab)*(a|())"
odd_len = "(a|b)((a|b)(a|b))*"
ends_ab_or_ba = "(a|b)*(ab|ba)"
```
* `no_aa`: every $a$ except possibly a final one is followed by $b$, so the string is a sequence
  of pieces $b$ and $ab$, optionally followed by one last $a$. The optional part is written
  `(a|())`, union with $\varepsilon$.
* `odd_len`: one symbol, then any number of pairs.
* `ends_ab_or_ba`: anything, then one of the two endings.
:::
:::

:::exercise [easy] Does it match the empty string?
A regular expression is **nullable** if $\varepsilon \in L(R)$. Write `nullable(r)` for trees in
the format of this lesson (also allow `("empty",)` for $\emptyset$), by structural recursion.

```python starter
def nullable(r):
    # r is ('empty',), ('eps',), ('sym', c), ('alt', R, S), ('cat', R, S) or ('star', R)
    pass
```

```python tests
assert nullable(("eps",)) and nullable(("star", ("sym", "a")))
assert not nullable(("sym", "a")) and not nullable(("empty",))
assert nullable(("alt", ("sym", "a"), ("eps",)))
assert not nullable(("cat", ("star", ("sym", "a")), ("sym", "b")))
assert nullable(("cat", ("star", ("sym", "a")), ("alt", ("eps",), ("sym", "b"))))
```

:::solution
```python
def nullable(r):
    kind = r[0]
    if kind in ("eps", "star"):
        return True
    if kind in ("empty", "sym"):
        return False
    if kind == "alt":
        return nullable(r[1]) or nullable(r[2])
    return nullable(r[1]) and nullable(r[2])     # cat
```
Follow the definition of $L$: $\varepsilon \in L(R \mid S)$ iff it is in either part;
$\varepsilon \in L(RS)$ iff it splits as $\varepsilon\varepsilon$, so both parts must contain
it; a star always contains $\varepsilon$ (zero pieces), even $\emptyset^*$.
:::
:::

:::exercise [medium] Enumerate a regular expression
Write `strings_upto(r, n)` returning the set of strings of $L(R)$ of length at most `n`, for trees
in the lesson's format (including `("empty",)`). Use the recursive definition of $L$, truncating
at length `n` as you go.

```python starter
def strings_upto(r, n):
    pass
```

```python tests
a, b = ("sym", "a"), ("sym", "b")
assert strings_upto(("star", a), 3) == {"", "a", "aa", "aaa"}
assert strings_upto(("cat", ("star", a), b), 2) == {"b", "ab"}
assert strings_upto(("alt", a, ("eps",)), 5) == {"", "a"}
assert strings_upto(("cat", a, ("empty",)), 5) == set()
assert strings_upto(("star", ("alt", ("cat", a, b), b)), 3) == {"", "b", "ab", "bb", "abb", "bab", "bbb"}
assert strings_upto(("star", ("empty",)), 4) == {""}
```

:::hint
For concatenation, combine pairs and keep only results of length at most `n`. For star, repeat
"concatenate with one more piece" until nothing new appears, as `star_upto` did in lesson 1.
:::

:::solution
```python
def strings_upto(r, n):
    kind = r[0]
    if kind == "empty":
        return set()
    if kind == "eps":
        return {""}
    if kind == "sym":
        return {r[1]} if n >= 1 else set()
    if kind == "alt":
        return strings_upto(r[1], n) | strings_upto(r[2], n)
    if kind == "cat":
        left, right = strings_upto(r[1], n), strings_upto(r[2], n)
        return {x + y for x in left for y in right if len(x) + len(y) <= n}
    pieces = strings_upto(r[1], n) - {""}      # star
    result, frontier = {""}, {""}
    while frontier:
        frontier = {x + y for x in frontier for y in pieces if len(x) + len(y) <= n} - result
        result |= frontier
    return result
```
Truncation is safe because concatenation never shortens strings: every string of length at most
$n$ in $L(RS)$ is $xy$ with both $x$ and $y$ of length at most $n$. Removing $\varepsilon$ from the
pieces of a star changes nothing (gluing in an empty piece adds nothing) but guarantees the loop
stops, because each round makes strings strictly longer.
:::
:::

:::exercise [medium] Prove an identity
Prove that $(a^* b)^* a^* = (a \mid b)^*$ over the alphabet $\{a, b\}$.

:::hint
One inclusion is trivial. For the other, take any string over $\{a,b\}$ and cut it just after
each $b$.
:::

:::solution
($\subseteq$) Every string matching the left side is a string over $\{a, b\}$, which is exactly
$L((a \mid b)^*)$.

($\supseteq$) Let $w \in \{a,b\}^*$ contain $k \ge 0$ copies of $b$. Cut $w$ immediately after each
$b$. This gives $k$ pieces that each consist of some $a$s followed by one $b$ (each matches $a^*b$),
followed by a final piece that consists only of $a$s (possibly none), matching $a^*$. So
$w \in L((a^*b)^*)\,L(a^*)$.

Both inclusions hold, so the languages are equal. $\blacksquare$ The same "cut after each marker"
argument proves many regex identities, and it is the reason $b^*(ab^*)^*$, $(a^*b)^*a^*$ and
$(a \mid b)^*$ all describe the same language.
:::
:::

:::exercise [hard] Matching with derivatives
The **derivative** of a language $L$ by a symbol $c$ is $c^{-1}L = \{w : cw \in L\}$. Janusz
Brzozowski showed in 1964 that derivatives of regular expressions can be computed symbolically:

$$
c^{-1}\emptyset = c^{-1}\varepsilon = \emptyset,\quad c^{-1}c = \varepsilon,\quad c^{-1}d = \emptyset\ (d \ne c),
$$
$$
c^{-1}(R \mid S) = c^{-1}R \mid c^{-1}S,\quad c^{-1}(R^*) = (c^{-1}R)\,R^*,
$$
$$
c^{-1}(RS) = (c^{-1}R)\,S \;\mid\; \big(c^{-1}S \text{ if } R \text{ is nullable, otherwise } \emptyset\big).
$$

Then $w = c_1 \cdots c_n \in L(R)$ iff $c_n^{-1} \cdots c_1^{-1} R$ is nullable. Write
`derivative(r, c)` and `matches(r, w)`. Use simplifying constructors so the expressions stay small.

```python starter
def nullable(r):
    kind = r[0]
    if kind in ("eps", "star"): return True
    if kind in ("empty", "sym"): return False
    if kind == "alt": return nullable(r[1]) or nullable(r[2])
    return nullable(r[1]) and nullable(r[2])

def derivative(r, c):
    pass

def matches(r, w):
    pass
```

```python tests
import re
from itertools import product
def parse(p):
    pos = 0
    def peek(): return p[pos] if pos < len(p) else None
    def alt():
        nonlocal pos
        n = cat()
        while peek() == "|":
            pos += 1; n = ("alt", n, cat())
        return n
    def cat():
        n = ("eps",)
        while peek() is not None and peek() not in "|)":
            m = star(); n = m if n == ("eps",) else ("cat", n, m)
        return n
    def star():
        nonlocal pos
        n = atom()
        while peek() == "*":
            pos += 1; n = ("star", n)
        return n
    def atom():
        nonlocal pos
        c = peek(); pos += 1
        if c == "(":
            n = alt(); pos += 1; return n
        return ("sym", c)
    return alt()
for pat in ["(a|b)*abb", "a*(ba*ba*)*", "(ab|b)*a", "((a|())b)*"]:
    r = parse(pat)
    for n in range(9):
        for t in product("ab", repeat=n):
            w = "".join(t)
            assert matches(r, w) == bool(re.fullmatch(pat, w)), f"{pat} on {w!r}"
assert matches(parse("(a|aa)*b"), "a" * 200) is False, "should be fast, no backtracking"
```

:::hint
Write helpers `mk_alt` and `mk_cat` that apply $\emptyset \mid R = R$,
$\emptyset R = R\emptyset = \emptyset$ and $\varepsilon R = R\varepsilon = R$. For unions that
is not enough: also flatten nested unions into a *set* of alternatives (so that duplicates vanish
and the order does not matter) and rebuild them in a fixed order. Without this the expressions
grow at every step and the last test times out.
:::

:::solution
```python
def nullable(r):
    kind = r[0]
    if kind in ("eps", "star"): return True
    if kind in ("empty", "sym"): return False
    if kind == "alt": return nullable(r[1]) or nullable(r[2])
    return nullable(r[1]) and nullable(r[2])

EMPTY, EPS = ("empty",), ("eps",)

def terms(r):
    """The alternatives of r, with nested unions flattened."""
    return terms(r[1]) | terms(r[2]) if r[0] == "alt" else {r}

def mk_alt(a, b):
    ts = sorted((terms(a) | terms(b)) - {EMPTY}, key=repr)   # drop empty, duplicates; fix order
    if not ts:
        return EMPTY
    r = ts[-1]
    for t in reversed(ts[:-1]):
        r = ("alt", t, r)
    return r

def mk_cat(a, b):
    if a == EMPTY or b == EMPTY: return EMPTY
    if a == EPS: return b
    if b == EPS: return a
    return ("cat", a, b)

def derivative(r, c):
    kind = r[0]
    if kind in ("empty", "eps"):
        return EMPTY
    if kind == "sym":
        return EPS if r[1] == c else EMPTY
    if kind == "alt":
        return mk_alt(derivative(r[1], c), derivative(r[2], c))
    if kind == "star":
        return mk_cat(derivative(r[1], c), r)
    first = mk_cat(derivative(r[1], c), r[2])                 # cat
    return mk_alt(first, derivative(r[2], c)) if nullable(r[1]) else first

def matches(r, w):
    for c in w:
        r = derivative(r, c)
        if r == EMPTY:
            return False
    return nullable(r)
```
Each rule follows from the definition. For example, a string $cw$ in $L(RS)$ splits as $xy$ with
$x \in L(R)$, $y \in L(S)$; either $x$ is non-empty and starts with $c$ (giving $(c^{-1}R)S$), or
$x = \varepsilon$, which needs $R$ nullable, and then $cw \in L(S)$ (giving $c^{-1}S$). For star,
$cw \in L(R^*)$ means the first non-empty piece starts with $c$: $w \in (c^{-1}R)R^*$. Brzozowski proved
that, once unions are treated as sets (associative, commutative, idempotent), an expression has
only finitely many different derivatives, and they are precisely the
states of a DFA for $L(R)$: Brzozowski's construction builds DFAs directly from expressions, and
some modern regex engines are based on it. No backtracking happens, so `(a|aa)*b` on 200 `a`s is
instant.
:::
:::

:::exercise [hard] Plus and question mark
Extend the parser and Thompson's construction to support `R+` (one or more) and `R?` (zero or
one), with the same precedence as `*`. Write `full_match(pattern, w)`. Keep the NFA linear in the
size of the pattern: do **not** build `R+` as `RR*` by copying `R`'s fragment twice.

```python starter
def full_match(pattern, w):
    # parse (with + and ?), build a Thompson NFA, simulate it
    pass
```

```python tests
import re
from itertools import product
pats = ["a+b?", "(ab)+|b?", "(a|b)?(ab)+a?", "((a+)?b)+", "a?a?a?aaa"]
for p in pats:
    for n in range(9):
        for t in product("ab", repeat=n):
            w = "".join(t)
            assert full_match(p, w) == bool(re.fullmatch(p, w)), f"{p} on {w!r}"
assert full_match("a?" * 25 + "a" * 25, "a" * 25), "Thompson handles the classic pathological case"
```

:::hint
`R+`: like the star fragment but **without** the arrow $s \to f$ that skips $R$. `R?`: like the
star fragment but **without** the arrow from $R$'s accept back to $R$'s start.
:::

:::solution
```python
def full_match(pattern, w):
    pos = 0
    def peek():
        return pattern[pos] if pos < len(pattern) else None
    def alt():
        nonlocal pos
        node = cat()
        while peek() == "|":
            pos += 1
            node = ("alt", node, cat())
        return node
    def cat():
        node = ("eps",)
        while peek() is not None and peek() not in "|)":
            nxt = postfix()
            node = nxt if node == ("eps",) else ("cat", node, nxt)
        return node
    def postfix():
        nonlocal pos
        node = atom()
        while peek() is not None and peek() in "*+?":
            node = ({"*": "star", "+": "plus", "?": "opt"}[peek()], node)
            pos += 1
        return node
    def atom():
        nonlocal pos
        c = peek()
        pos += 1
        if c == "(":
            node = alt()
            pos += 1
            return node
        return ("sym", c)

    delta, count = {}, [0]
    def new():
        count[0] += 1
        return count[0]
    def edge(p, c, q):
        delta.setdefault((p, c), set()).add(q)
    def build(node):
        kind = node[0]
        if kind in ("sym", "eps"):
            s, f = new(), new()
            edge(s, node[1] if kind == "sym" else "", f)
        elif kind == "cat":
            s, m1 = build(node[1]); m2, f = build(node[2]); edge(m1, "", m2)
        elif kind == "alt":
            s, f = new(), new()
            for child in node[1:]:
                cs, cf = build(child); edge(s, "", cs); edge(cf, "", f)
        else:                                   # star, plus, opt
            s, f = new(), new()
            cs, cf = build(node[1])
            edge(s, "", cs); edge(cf, "", f)
            if kind in ("star", "opt"):
                edge(s, "", f)                  # may skip R
            if kind in ("star", "plus"):
                edge(cf, "", cs)                # may repeat R
        return s, f

    start, accept = build(alt())
    def close(S):
        S, stack = set(S), list(S)
        while stack:
            for r in delta.get((stack.pop(), ""), set()):
                if r not in S:
                    S.add(r); stack.append(r)
        return S
    cur = close({start})
    for c in w:
        cur = close(set().union(*[delta.get((q, c), set()) for q in cur]))
    return accept in cur
```
The three postfix operators share one fragment shape and differ only in which two optional arrows
they include: star has both "skip" and "repeat", plus has only "repeat" (so $R$ runs at least once),
and question mark has only "skip" (so $R$ runs at most once). Each still adds two states, so the NFA
stays linear in the pattern size. The last test is the example from Russ Cox's article: a
backtracking engine needs about $2^{25}$ steps for it, the set simulation a few thousand.
:::
:::

:::summary
- A **regular expression** is built from $\emptyset$, $\varepsilon$ and symbols with union $\mid$, concatenation and star; precedence is star, then concatenation, then union. Its language is defined by **structural recursion**.
- **Thompson's construction** turns an expression with $m$ symbols and operators into an NFA with at most $2m$ states, one fragment per tree node.
- **State elimination** turns any automaton into an equivalent expression: remove state $k$ by replacing each label $R_{ij}$ with $R_{ij} \mid R_{ik}R_{kk}^*R_{kj}$.
- **Kleene's theorem**: regular expressions, DFAs and NFAs all describe exactly the **regular languages**.
- Backtracking regex engines can take **exponential time**; simulating the NFA with a set of states takes $O(|w| \cdot m)$. Features such as **backreferences** go beyond regular languages.
- **Brzozowski derivatives** give another matcher and another way to build DFAs directly from expressions.
:::
