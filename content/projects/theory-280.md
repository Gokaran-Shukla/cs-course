---
title: "Project: A regular-expression engine built on Thompson's construction"
---

In this module you proved that regular expressions and finite automata describe the same
languages, and you saw that the backtracking engines inside most programming languages can take
exponential time on innocent-looking patterns. Now build an engine that cannot be tripped up: a
regex matcher that parses a pattern, turns it into an NFA with Thompson's construction, and
simulates the NFA with a set of states, so that matching always takes time proportional to
(pattern length) $\times$ (text length). It is the method of Ken Thompson's 1968 paper, and the
basis of Google's RE2 library and Rust's `regex` crate. It needs lessons 3 and 4 above all, plus the
recursive-descent parsing style of lesson 4 and the differential testing habit of the whole module.
Build it yourself first; a reference solution is folded away at the end.

## What you'll build

A module with a function `compile(pattern)` that returns an object with two methods:

```text
>>> r = compile("(ab|c)*[0-9]+\\.?")
>>> r.fullmatch("abcab42.")
True
>>> r.fullmatch("abc")
False
>>> r.search("xx c7 yy")
True
>>> compile("(a")
RegexSyntaxError: missing ')' at position 2 in '(a'
>>> compile("a?" * 30 + "a" * 30).fullmatch("a" * 30)     # instant
True
```

Here is the problem your engine solves. Python's own `re` module backtracks, and on the pattern
$a?^n a^n$ (that is, `a?` repeated $n$ times, then `a` repeated $n$ times) against the text
$a^n$, its running time roughly quadruples every time $n$ grows by 2:

```python run
import re, time

for n in range(10, 21, 2):
    pattern = "a?" * n + "a" * n
    t = time.perf_counter()
    re.fullmatch(pattern, "a" * n)
    print(f"n = {n}: {1000 * (time.perf_counter() - t):8.2f} ms")
```

At $n = 30$ that would be minutes; at $n = 40$, days. Your engine will answer in about a
millisecond.

## Specification

Your engine must:

1. Provide `compile(pattern)` returning an object with `fullmatch(text)` (does the **whole** text
   match?) and `search(text)` (does **some** substring of the text match?), both returning a
   `bool`.
2. Support this syntax, with the usual precedence (postfix operators, then concatenation, then `|`):

| Syntax | Meaning |
|---|---|
| `c` | the character `c` itself (any character that is not special) |
| `.` | any one character except a newline |
| `\c` | the character `c` literally, for example `\.`, `\*`, `\\`, `\(` |
| `[abc]`, `[a-z0-9_]` | one character from the class; ranges `x-y` allowed; `\` escapes inside |
| `[^...]` | one character **not** in the class |
| `R S` | concatenation |
| <code>R &#124; S</code> | union; either side may be empty, so <code>a&#124;</code> matches `a` or the empty string |
| `R*`, `R+`, `R?` | zero or more, one or more, zero or one |
| `( R )` | grouping; `()` matches the empty string |

3. Build an NFA by **Thompson's construction**, with at most two states per node of the parse
   tree, and match by **simulating the NFA with a set of states** (no backtracking, no
   recursion over the text). Matching must take $O(m \cdot n)$ time for a pattern of size $m$ and a
   text of length $n$.
4. Raise a `RegexSyntaxError` (a subclass of `ValueError`) whose message names the problem and its
   position for: a missing or extra `)`, a `*`, `+` or `?` with nothing before it, a trailing `\`,
   an unterminated `[`, and a backwards range such as `[z-a]`.
5. Agree with Python's `re.fullmatch` and `re.search` on every pattern in this syntax that Python
   accepts. (Python rejects repeated postfix operators like `a**`; your engine may accept them,
   with `a**` meaning the same as `a*`.)

## Leads

**First step.** Before any code, write the grammar of the pattern language, one line per
precedence level, as in lesson 4:

```text
alt     ->  cat ( '|' cat )*
cat     ->  postfix*
postfix ->  atom ( '*' | '+' | '?' )*
atom    ->  char | '.' | '\' char | class | '(' alt ')'
```

Each line becomes one function of a recursive-descent parser. Then grow the engine one milestone
at a time, testing after each.

### Milestone 1: parse to a tree

Write `parse(pattern)` returning a tree of tuples, at first for single characters, concatenation,
`|`, `*` and brackets only. Print the trees of `ab*|c`, `(a|b)*c` and `a|` and check them by eye.

:::hint
Lesson 4's `parse` is the starting point. Represent a single character as a **set** of allowed
characters, `("set", frozenset("a"), False)`, from the start: later, `.` and `[...]` become just
other sets, and the rest of the engine never needs to know which syntax produced them. An empty
concatenation (as in `a|` or `()`) is `("eps",)`.
:::

### Milestone 2: Thompson's construction

Turn the tree into an NFA. Number the states $0, 1, 2, \ldots$ and store, for each state, a list
of `(label, target)` edges, where `label` is `None` for $\varepsilon$ or a character set.

:::hint
Write a recursive `build(node)` that returns the `(start, accept)` pair of a fragment, exactly the
pictures in lesson 4: a character is two states and one labelled edge; concatenation links the
first fragment's accept to the second's start; union and star add two new states and four
$\varepsilon$-edges. A list of edge lists, indexed by state number, is both simpler and faster than
a dictionary keyed by `(state, symbol)`, because labels are now sets rather than single symbols.
:::

### Milestone 3: simulate, and `fullmatch`

Write the $\varepsilon$-closure and the step function, and use them for `fullmatch`.

:::hint
This is `nfa_accepts` from lesson 3 with one change: an edge with label `("set", chars, negated)`
fires on character `c` when `(c in chars) != negated`. Stop early and return `False` if the set
of states becomes empty. Check it against `re.fullmatch` on a few patterns now, before adding more
syntax: a bug in the core is much easier to find while the core is small.
:::

### Milestone 4: more syntax

Add `+`, `?`, `.`, escapes and character classes.

:::hint
`+` and `?` are the star fragment with one $\varepsilon$-edge removed each (lesson 4, last
exercise): do **not** build `R+` as `RR*`, which copies `R` and can double the NFA's size with
every nesting level. `.` is the negated set containing only `"\n"`. For a class, collect the
characters into a set as you parse it, expanding ranges with `chr(k) for k in range(ord(lo),
ord(hi) + 1)`. Watch the edge cases Python allows: `]` as the first character of a class is a
literal (`[]a]`), and `-` at the start or end of a class is a literal (`[a-]`).
:::

### Milestone 5: `search`

`search(text)` asks whether some substring matches. Do it in **one** pass over the text, not by
calling `fullmatch` on all $O(n^2)$ substrings.

:::hint
A match may start at any position. So, after each step, add the (closed) start set back into the
current set of states: "a new attempt may begin here". Return `True` as soon as the accepting
state appears in the set, including before reading anything (the pattern may match the empty
string). This is equivalent to matching the pattern `.*(R)` with `.` allowed to match any character.
:::

### Milestone 6: errors

Make every malformed pattern raise `RegexSyntaxError` with a clear message and position.

:::hint
Each error has one natural place to be detected: `atom` sees a `*` with nothing before it, or a
`)` where an atom should start; the `(` branch of `atom` checks for the closing `)`; the class
parser runs out of pattern before `]`; and after the top-level `alt()` returns, any leftover input
must be an unmatched `)`. Keep a `pos` variable and put it in every message.
:::

## How to test

Use three kinds of test.

* **Hand-written cases**, one per row of the syntax table, including the edge cases: the empty
  pattern, the empty text, `()`, `a|`, `[^a]` against `"\n"`, a class with `]` first, escapes
  inside classes.
* **Differential testing** against Python's `re`. Generate random small patterns over a tiny
  alphabet and random short texts, and compare both methods. Skip patterns that Python rejects.
  Thousands of cases run in seconds and find bugs that no one would think to write by hand:

```python
import random, re

def random_pattern(depth=0):
    r = random.random()
    if depth > 3 or r < 0.3:
        return random.choice(["a", "b", ".", "[ab]", "[^a]", "\\.", ""])
    if r < 0.5:
        return random_pattern(depth + 1) + random_pattern(depth + 1)
    if r < 0.65:
        return random_pattern(depth + 1) + "|" + random_pattern(depth + 1)
    if r < 0.85:
        return "(" + random_pattern(depth + 1) + ")" + random.choice("*+?")
    return "(" + random_pattern(depth + 1) + ")"

random.seed(1)
for _ in range(5000):
    p = random_pattern()
    try:
        expected = re.compile(p)
    except re.error:
        continue
    mine = compile(p)                       # your engine
    for _ in range(20):
        s = "".join(random.choice("ab.") for _ in range(random.randint(0, 8)))
        assert mine.fullmatch(s) == bool(expected.fullmatch(s)), (p, s)
        assert mine.search(s) == bool(expected.search(s)), (p, s)
print("all agree")
```

* **Performance**, to check the specification's promise:

| Test | Expected |
|---|---|
| `a?` $\times 30$ then `a` $\times 30$, text `a` $\times 30$ | `True`, in milliseconds |
| <code>(a&#124;aa)*b</code> on `a` $\times 10{,}000$ | `False`, in well under a second |
| `(x+x+)+y` on `x` $\times 5{,}000$ | `False`, in well under a second |
| `[a-z]*` on 100,000 letters | `True`, time grows linearly as the text doubles |

When a differential test fails, **shrink** the failing case by hand (or automatically: try
deleting each character of the pattern and of the text, and keep any smaller version that still
fails). A three-character failing case usually explains itself.

## Stretch goals

* **Submatches.** Report where the match is and what each group captured, like `re.search(...).span()`
  and `.group(1)`. Russ Cox's article *Regular Expression Matching: the Virtual Machine Approach*
  describes the **Pike VM**, which keeps a copy of the capture positions with each NFA state and
  still runs in linear time. Matching Python's leftmost-first rule for which captures win is the
  hard part.
* **A lazy DFA.** Cache the transitions between state *sets*: when the set $S$ meets character
  $c$, look up `(frozenset(S), c)` in a dictionary before computing the step. This is the subset
  construction of lesson 3 done on demand, and it can make matching many times faster. Cap the cache
  size so a pathological pattern cannot use unbounded memory.
* **Counted repetition.** Add `R{m}`, `R{m,}` and `R{m,n}` by expanding them into copies of `R`
  during parsing. What happens to the NFA size for `(a{50}){50}`? Real engines limit this.
* **Anchors.** Add `^` and `$` for `search`. They are zero-width: they consume no character but
  only fire at the start or end of the text, so they become a new kind of $\varepsilon$-edge.
* **Minimise.** Convert the NFA for a pattern into a DFA (lesson 3) and minimise it (lesson 2).
  Compare the sizes of the NFA, the DFA and the minimal DFA for `(a|b)*a(a|b){k}` as $k$ grows, and
  explain the result with the theorem of lesson 3, section 4.
* **Equivalence.** Write `equivalent(p, q)` that decides whether two patterns describe the same
  language and, if not, returns a shortest string on which they differ (lesson 2's product
  search on the two DFAs).

:::challenge Build your own
Now design a project of your own on top of your engine. Each idea comes with a lead.

1. **A lexer generator.** Compilers split source code into tokens with a set of regexes, one per
   token kind (numbers, identifiers, keywords, operators), using the **longest match** and, on a
   tie, the **earliest rule**. *Lead:* combine the token NFAs with one new start state (a union
   that remembers which accepting state belongs to which token), run the set simulation, and
   remember the last position where some accepting state was reached. Chapter 3 of Aho, Lam,
   Sethi and Ullman's *Compilers: Principles, Techniques, and Tools* explains the method. First
   milestone: tokenise arithmetic expressions such as `x1 = 3.5 * (y + 42)`.
2. **A grep for big files.** Build a command-line style tool that prints the lines of a text that
   contain a match, using your lazy DFA. *Lead:* get a large plain text (Project Gutenberg's
   *Complete Works of William Shakespeare* is about 5 MB), and compare your speed with Python's
   `re` on easy patterns and on pathological ones. Russ Cox's article series on regular expression
   matching and the design notes of RE2 describe the engineering. First milestone: one-pass search
   over a whole file with a cached DFA.
3. **Learning automata from examples.** Dana Angluin's L* algorithm (*Learning regular sets from
   queries and counterexamples*, 1987) learns the minimal DFA of an unknown regular language by
   asking membership questions ("is $w$ in the language?") and equivalence questions ("is this
   DFA right? if not, give a counterexample"). *Lead:* use one of your regexes as the hidden
   language, your `fullmatch` as the membership oracle and your `equivalent` as the equivalence
   oracle. First milestone: learn the 3-state "divisible by 3" DFA. Automata learning is an active
   research area for testing network protocols and legacy software; the LearnLib library is a
   real tool to compare with.
4. **Detecting dangerous regexes (ReDoS).** Can you tell, without running it, whether a pattern
   makes a *backtracking* engine take exponential time? The research answer involves ambiguity:
   a pattern is dangerous when its NFA has two different loops through the same state that read
   the same string (see Weideman, van der Merwe, Berglund and Watson, *Analyzing matching time
   behavior of backtracking regular expression matchers by using ambiguity of NFA*, 2016).
   *Lead:* on the Thompson NFA, build the product of the NFA with itself and look for a state pair
   $(p, p)$ that can reach a pair $(q, q')$ with $q \ne q'$ and come back. First milestone: flag
   `(a|aa)*b` and `(a+)+b` and pass `(ab)*b`; then test your detector against Python's timing.
5. **Regexes with intersection and complement.** Brzozowski derivatives (lesson 4) extend easily
   to `R&S` (both) and `~R` (not), which are awkward for Thompson NFAs. *Lead:* read Owens, Reppy
   and Turon, *Regular-expression derivatives re-examined* (2009), and build a derivative-based
   DFA compiler supporting `&` and `~`. First milestone: a pattern for "identifiers that are not
   keywords" written as `[a-z]+&~(if|else|while)`.
:::

## Reference solution

Only open this after you have a working engine of your own. Compare the structure with yours rather
than the exact code.

:::solution Show a reference solution
```python
class RegexSyntaxError(ValueError):
    pass

META = set("|*+?()[].\\")

def parse(pattern):
    pos = 0

    def peek():
        return pattern[pos] if pos < len(pattern) else None

    def error(msg):
        raise RegexSyntaxError(f"{msg} at position {pos} in {pattern!r}")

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
        if c == "(":
            pos += 1
            node = alt()
            if peek() != ")":
                error("missing ')'")
            pos += 1
            return node
        if c == "[":
            return char_class()
        if c == ".":
            pos += 1
            return ("any",)
        if c == "\\":
            pos += 1
            if peek() is None:
                error("trailing backslash")
            pos += 1
            return ("set", frozenset(pattern[pos - 1]), False)
        if c in "*+?":
            error(f"nothing to repeat before {c!r}")
        if c == ")":
            error("unbalanced ')'")
        pos += 1
        return ("set", frozenset(c), False)

    def char_class():
        nonlocal pos
        pos += 1                                   # skip '['
        negated = peek() == "^"
        if negated:
            pos += 1
        chars = set()
        first = True
        while peek() != "]" or first:
            if peek() is None:
                error("unterminated character class")
            c = peek()
            if c == "\\":
                pos += 1
                if peek() is None:
                    error("trailing backslash")
                c = peek()
            pos += 1
            if peek() == "-" and pos + 1 < len(pattern) and pattern[pos + 1] != "]":
                hi = pattern[pos + 1]
                if hi == "\\":
                    error("escaped range end not supported")
                if ord(hi) < ord(c):
                    error(f"bad range {c}-{hi}")
                chars |= {chr(k) for k in range(ord(c), ord(hi) + 1)}
                pos += 2
            else:
                chars.add(c)
            first = False
        pos += 1                                   # skip ']'
        return ("set", frozenset(chars), negated)

    tree = alt()
    if pos != len(pattern):
        error("unbalanced ')'")
    return tree


def compile_nfa(tree):
    """Thompson's construction. Returns (edges, start, accept) where edges[q] is a list of
    (label, target); label None is epsilon, otherwise a ('set', chars, negated) or ('any',)."""
    edges = []

    def new():
        edges.append([])
        return len(edges) - 1

    def build(node):
        kind = node[0]
        if kind == "eps":
            s, f = new(), new()
            edges[s].append((None, f))
        elif kind in ("set", "any"):
            s, f = new(), new()
            edges[s].append((node, f))
        elif kind == "cat":
            s, m1 = build(node[1])
            m2, f = build(node[2])
            edges[m1].append((None, m2))
        elif kind == "alt":
            s, f = new(), new()
            for child in node[1:]:
                cs, cf = build(child)
                edges[s].append((None, cs))
                edges[cf].append((None, f))
        else:                                       # star, plus, opt
            s, f = new(), new()
            cs, cf = build(node[1])
            edges[s].append((None, cs))
            edges[cf].append((None, f))
            if kind in ("star", "opt"):
                edges[s].append((None, f))
            if kind in ("star", "plus"):
                edges[cf].append((None, cs))
        return s, f

    start, accept = build(tree)
    return edges, start, accept


def matches_char(label, c):
    if label[0] == "any":
        return c != "\n"
    _, chars, negated = label
    return (c in chars) != negated


class Regex:
    def __init__(self, pattern):
        self.pattern = pattern
        self.edges, self.start, self.accept = compile_nfa(parse(pattern))

    def _close(self, states):
        stack, seen = list(states), set(states)
        while stack:
            q = stack.pop()
            for label, r in self.edges[q]:
                if label is None and r not in seen:
                    seen.add(r)
                    stack.append(r)
        return seen

    def _step(self, states, c):
        return self._close({r for q in states for label, r in self.edges[q]
                            if label is not None and matches_char(label, c)})

    def fullmatch(self, text):
        current = self._close({self.start})
        for c in text:
            current = self._step(current, c)
            if not current:
                return False
        return self.accept in current

    def search(self, text):
        start_set = self._close({self.start})
        current = set(start_set)
        if self.accept in current:
            return True
        for c in text:
            current = self._step(current, c) | start_set   # a new attempt may begin here
            if self.accept in current:
                return True
        return False


def compile(pattern):
    return Regex(pattern)
```

How it fits together:

* **Parsing.** Each precedence level is one nested function sharing the position `pos`. Every
  single-character construct (a literal, an escape, `.`, a class) becomes either `("any",)` or a
  `("set", chars, negated)` node, so the rest of the engine handles only six node kinds: `eps`,
  `set`, `any`, `cat`, `alt` and the three postfix operators.
* **Thompson's construction.** `build` returns the `(start, accept)` pair of each fragment. The
  postfix operators share one shape: two new states, an edge into `R` and out of it, plus an
  optional "skip" edge (`*` and `?`) and an optional "repeat" edge (`*` and `+`). Every tree node adds
  at most two states, as the specification requires.
* **Simulation.** `_close` is a depth-first search along $\varepsilon$-edges, and `_step` follows the
  labelled edges that accept the character, then closes. Each character costs $O(m)$ work for an NFA
  with $O(m)$ states and edges, so matching is $O(mn)$ whatever the pattern.
* **Search.** Re-adding `start_set` after each step starts a new attempt at every position without a
  second loop. The answer is `True` as soon as the accepting state is reachable.
* **Errors.** Each error is raised at the one point where the parser first knows it: `atom` for a
  dangling postfix operator or a stray `)`, the `(` branch for a missing `)`, `char_class` for an
  unterminated class or a backwards range, and the end of `parse` for leftover input.
:::
