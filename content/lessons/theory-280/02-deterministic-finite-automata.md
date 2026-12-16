---
title: "Deterministic finite automata"
minutes: 90
objectives:
  - "State the formal definition of a DFA and the language it accepts, and simulate one in Python"
  - "Design a DFA by deciding what it must remember, and prove it correct by induction on the input"
  - "Build DFAs for the complement, intersection and union of regular languages with the product construction"
  - "Test two DFAs for equivalence and minimise a DFA by partition refinement"
---

How does a program check that a 16-digit card number has a valid check digit, or that a
huge binary number is divisible by 3, while reading it one character at a time and using
only a handful of bytes of memory, however long the input is? How does `grep` scan a
gigabyte log file at the speed of the disk? The answer is the simplest model of computation
there is: a machine with a fixed, finite number of **states**, which reads its input once,
left to right, and changes state after each symbol. It is called a deterministic finite
automaton, and it is the workhorse inside lexers, protocol checkers, text search and
hardware controllers.

## A machine with finite memory

Here is an automaton that accepts the binary strings with an even number of 1s. It has two
states: `even` (the 1s seen so far are even in number) and `odd`. It starts in `even`,
flips state on each `1`, stays put on each `0`, and accepts if it ends in `even`.

```text
              0                          0
            +---+                      +---+
            |   |          1           |   |
            v   |    ------------>     v   |
  start --> (( even ))                ( odd )
                     <------------
                           1
```

A double circle marks an **accepting** state. Now the formal version.

:::definition Deterministic finite automaton
A **deterministic finite automaton** (**DFA**) is a 5-tuple $M = (Q, \Sigma, \delta, q_0, F)$ where

* $Q$ is a finite set of **states**,
* $\Sigma$ is the input alphabet,
* $\delta : Q \times \Sigma \to Q$ is the **transition function**,
* $q_0 \in Q$ is the **start state**,
* $F \subseteq Q$ is the set of **accepting** (or final) states.
:::

"Deterministic" means $\delta$ is a function: from each state, each symbol leads to exactly
one next state. Nothing is optional and nothing is ambiguous.

To say what happens on a whole string, extend $\delta$ to the **extended transition function**
$\hat\delta : Q \times \Sigma^* \to Q$, defined by recursion on the string:

$$
\hat\delta(q, \varepsilon) = q, \qquad \hat\delta(q, wc) = \delta\big(\hat\delta(q, w), c\big)
\quad (w \in \Sigma^*,\ c \in \Sigma).
$$

So $\hat\delta(q, w)$ is the state you reach from $q$ after reading all of $w$. The DFA
**accepts** $w$ if $\hat\delta(q_0, w) \in F$, and the **language of** $M$ is

$$
L(M) = \{\, w \in \Sigma^* : \hat\delta(q_0, w) \in F \,\}.
$$

:::definition Regular language
A language is **regular** if some DFA accepts it.
:::

In Python a DFA is a dictionary, with $\delta$ stored as a dictionary keyed by
`(state, symbol)` pairs. Simulation is one loop, the recursive definition of $\hat\delta$
unrolled:

```python run
even_ones = {
    "states": {"even", "odd"},
    "alphabet": {"0", "1"},
    "delta": {("even", "0"): "even", ("even", "1"): "odd",
              ("odd", "0"): "odd",   ("odd", "1"): "even"},
    "start": "even",
    "accept": {"even"},
}

def run_dfa(dfa, w, trace=False):
    q = dfa["start"]
    for c in w:
        nxt = dfa["delta"][(q, c)]
        if trace:
            print(f"  {q:>5} --{c}--> {nxt}")
        q = nxt
    return q in dfa["accept"]

print("1011:", run_dfa(even_ones, "1011", trace=True))
for w in ["", "0", "11", "10101", "111000111"]:
    print(repr(w), "accepted" if run_dfa(even_ones, w) else "rejected")
```

The empty string is accepted because the machine never moves and `even` is accepting. The
running time is one dictionary lookup per symbol, and the memory is one state, whatever the
input length: that is the defining power and the defining limit of a DFA.

## Designing a DFA: what must you remember?

The design question is always the same: **as the input streams past, what is the least
information about the prefix read so far that lets you finish the job?** Each possible value
of that information becomes a state. If the information can take only finitely many values,
you get a DFA.

:::example Binary numbers divisible by 3
**Problem.** Design a DFA over $\{0, 1\}$ accepting the binary numerals whose value is a
multiple of 3 (leading zeros allowed, and $\varepsilon$ counts as the number 0). Prove it
correct.

**Plan.** Write $\operatorname{val}(w)$ for the number that $w$ denotes. Reading one more bit
$c$ doubles the value and adds $c$: $\operatorname{val}(wc) = 2\operatorname{val}(w) + c$. To
know the new value modulo 3 you only need the old value modulo 3. So remember
$\operatorname{val}(w) \bmod 3$: three states.

**Solution.**

1. States $Q = \{0, 1, 2\}$, start $q_0 = 0$, accepting $F = \{0\}$.
2. Transitions $\delta(r, c) = (2r + c) \bmod 3$:

| state | on `0` | on `1` |
|---|---|---|
| 0 (start, accept) | 0 | 1 |
| 1 | 2 | 0 |
| 2 | 1 | 2 |

3. **Claim:** $\hat\delta(0, w) = \operatorname{val}(w) \bmod 3$ for every $w$.
   *Proof by induction on $|w|$.* Base case: $\hat\delta(0, \varepsilon) = 0 =
   \operatorname{val}(\varepsilon) \bmod 3$. Inductive step: assume the claim for $w$ and let
   $c \in \{0,1\}$. Then
   $$
   \hat\delta(0, wc) = \delta\big(\hat\delta(0,w), c\big) = \big(2(\operatorname{val}(w) \bmod 3) + c\big) \bmod 3
   = \big(2\operatorname{val}(w) + c\big) \bmod 3 = \operatorname{val}(wc) \bmod 3,
   $$
   using the fact from math-220 (lesson 7) that reducing modulo 3 before or after adding and
   multiplying gives the same result.
4. Hence the DFA accepts $w$ exactly when $\operatorname{val}(w) \bmod 3 = 0$.

**Check.** Run it against Python's own arithmetic on every string up to length 12:

```python run
from itertools import product

def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

div3 = {
    "states": {0, 1, 2}, "alphabet": {"0", "1"},
    "delta": {(r, c): (2 * r + int(c)) % 3 for r in range(3) for c in "01"},
    "start": 0, "accept": {0},
}

bad = [w for n in range(13) for w in ("".join(t) for t in product("01", repeat=n))
       if run_dfa(div3, w) != ((int(w, 2) if w else 0) % 3 == 0)]
print("strings checked:", 2**13 - 1, " disagreements:", bad)
print("1001 (9):", run_dfa(div3, "1001"), "  1010 (10):", run_dfa(div3, "1010"))
```

The test is evidence; the induction is the proof. Changing 3 to any $k$ and 2 to any base $b$
gives a DFA with $k$ states for "divisible by $k$ in base $b$", which you will build in the
exercises.
:::

:::example Searching for a pattern
**Problem.** Design a DFA over $\{a, b\}$ accepting the strings that contain $aba$ as a
substring.

**Plan.** While scanning, you need to know how much of $aba$ you are partway through. Precisely:
remember the length of the **longest suffix of the input so far that is a prefix of $aba$**
(0, 1 or 2), or that $aba$ has already been seen (3).

**Solution.**

1. States $0, 1, 2, 3$; start $0$; accept $\{3\}$.
2. Work out each transition by asking "after appending this symbol, what is the longest
   suffix that is a prefix of $aba$?":
   * from 0: $a$ gives "a" (1); $b$ gives nothing (0);
   * from 1 (suffix $a$): $a$ makes $aa$, whose longest good suffix is $a$ (1); $b$ makes $ab$ (2);
   * from 2 (suffix $ab$): $a$ completes $aba$ (3); $b$ makes $abb$, with no good suffix (0);
   * from 3: stay in 3 on both symbols. A state you can never leave is called a **trap**
     (here an accepting one).
3. Notice the transition $1 \xrightarrow{a} 1$: a naive design that goes "back to 0 on any
   mismatch" would wrongly reject $aaba$.

```python run
from itertools import product

def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

aba = {
    "states": {0, 1, 2, 3}, "alphabet": {"a", "b"},
    "delta": {(0, "a"): 1, (0, "b"): 0, (1, "a"): 1, (1, "b"): 2,
              (2, "a"): 3, (2, "b"): 0, (3, "a"): 3, (3, "b"): 3},
    "start": 0, "accept": {3},
}
wrong = [w for n in range(11) for w in ("".join(t) for t in product("ab", repeat=n))
         if run_dfa(aba, w) != ("aba" in w)]
print("disagreements with Python's 'in':", wrong)
print("aaba:", run_dfa(aba, "aaba"), " abba:", run_dfa(aba, "abba"))
```

**Check.** No disagreements on all 2,047 strings up to length 10. This "longest suffix that
is a prefix" idea is the automaton behind the Knuth-Morris-Pratt string-search algorithm, and it works
for any pattern: a pattern of length $m$ needs $m + 1$ states.
:::

A DFA must have a transition for **every** state and **every** symbol. When a design has
nowhere sensible to go (say, a `-` sign in the middle of a number), send it to a
non-accepting **dead state** that loops to itself on every symbol. Diagrams often leave the
dead state out to reduce clutter, but your Python dictionary must include it.

## New regular languages from old: closure

Once you have DFAs for some languages, you can build DFAs for their combinations. A family of
languages is **closed** under an operation if applying the operation to members of the family
always gives a member.

**Complement.** Swap accepting and non-accepting states: $M' = (Q, \Sigma, \delta, q_0, Q \setminus F)$.
Since $\hat\delta(q_0, w)$ is the same state in both machines,
$w \in L(M') \iff \hat\delta(q_0,w) \notin F \iff w \notin L(M)$. This relies on $\delta$
being total; with a missing transition the swap goes wrong.

**Intersection and union.** Run both DFAs **in parallel**: keep a pair of states, one for each
machine.

:::theorem Product construction
Let $M_1 = (Q_1, \Sigma, \delta_1, s_1, F_1)$ and $M_2 = (Q_2, \Sigma, \delta_2, s_2, F_2)$
be DFAs. Define $M = (Q_1 \times Q_2, \Sigma, \delta, (s_1, s_2), F)$ with
$\delta((p, q), c) = (\delta_1(p, c), \delta_2(q, c))$. With $F = F_1 \times F_2$,
$L(M) = L(M_1) \cap L(M_2)$; with $F = \{(p, q) : p \in F_1 \text{ or } q \in F_2\}$,
$L(M) = L(M_1) \cup L(M_2)$. So the regular languages are closed under intersection and union.
:::

:::proof
First show by induction on $|w|$ that
$\hat\delta((p,q), w) = (\hat\delta_1(p, w), \hat\delta_2(q, w))$ for all states $p, q$.
For $w = \varepsilon$ both sides equal $(p, q)$. For $wc$:

$$
\hat\delta((p,q), wc) = \delta\big(\hat\delta((p,q),w), c\big)
= \delta\big((\hat\delta_1(p,w), \hat\delta_2(q,w)), c\big)
= \big(\hat\delta_1(p,wc), \hat\delta_2(q,wc)\big),
$$

using the induction hypothesis, then the definition of $\delta$ and of $\hat\delta_1$,
$\hat\delta_2$. Now with $F = F_1 \times F_2$: $w \in L(M) \iff
(\hat\delta_1(s_1,w), \hat\delta_2(s_2,w)) \in F_1 \times F_2 \iff w \in L(M_1)$ and
$w \in L(M_2)$. The union case is the same with "or". $\blacksquare$
:::

The construction only builds pairs that are reachable from the start pair, which is often far
fewer than $|Q_1| \cdot |Q_2|$:

```python run
from collections import deque

def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

def product_dfa(d1, d2, mode="and"):
    sigma = sorted(d1["alphabet"])
    start = (d1["start"], d2["start"])
    delta, seen, todo = {}, {start}, deque([start])
    while todo:                                   # breadth-first over reachable pairs
        p, q = todo.popleft()
        for c in sigma:
            nxt = (d1["delta"][(p, c)], d2["delta"][(q, c)])
            delta[((p, q), c)] = nxt
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    pick = (lambda a, b: a and b) if mode == "and" else (lambda a, b: a or b)
    accept = {(p, q) for (p, q) in seen if pick(p in d1["accept"], q in d2["accept"])}
    return {"states": seen, "alphabet": set(sigma), "delta": delta,
            "start": start, "accept": accept}

even_ones = {"states": {0, 1}, "alphabet": {"0", "1"},
             "delta": {(r, c): (r + int(c)) % 2 for r in (0, 1) for c in "01"},
             "start": 0, "accept": {0}}
div3 = {"states": {0, 1, 2}, "alphabet": {"0", "1"},
        "delta": {(r, c): (2 * r + int(c)) % 3 for r in range(3) for c in "01"},
        "start": 0, "accept": {0}}

both = product_dfa(even_ones, div3, "and")
print("states in product:", len(both["states"]))
for w in ["11", "110", "1001", "1111", "10010"]:
    print(f"{w:>6}  even 1s & div by 3: {run_dfa(both, w)}")
```

**Testing equivalence.** Two DFAs accept the same language exactly when no reachable pair
$(p, q)$ of their product has $p \in F_1$ but $q \notin F_2$ or the other way round (the product
for the *symmetric difference*). A breadth-first search over the product either proves
equivalence or finds a **shortest** string on which they disagree. You will write this in the
exercises; it is how tools check that an optimised circuit or protocol still does the same job.

## Minimising a DFA

Different DFAs can accept the same language. The product above has 6 states, but do all six
do different jobs? Two states $p$ and $q$ are **equivalent**, written $p \equiv q$, if
$\hat\delta(p, w) \in F \iff \hat\delta(q, w) \in F$ for every string $w$: no future input can
tell them apart. Otherwise a string $w$ that separates them **distinguishes** $p$ and $q$.
Equivalent states can be merged without changing the language.

**Moore's partition refinement** algorithm finds the equivalence classes:

1. Delete states not reachable from the start state.
2. Start with two blocks: accepting and non-accepting states (the string $\varepsilon$
   distinguishes them).
3. Repeatedly split blocks: two states in the same block stay together only if, for every
   symbol $c$, their $c$-successors are in the same block.
4. Stop when a round splits nothing. Each block becomes one state of the minimal DFA.

After round $k$, two states share a block exactly when no string of length $\le k$
distinguishes them (an induction on $k$), and since there are at most $|Q|$ blocks the
algorithm stops within $|Q|$ rounds.

```python run
def minimise(dfa):
    sigma = sorted(dfa["alphabet"])
    delta = dfa["delta"]
    # 1. keep only reachable states
    reach, stack = {dfa["start"]}, [dfa["start"]]
    while stack:
        q = stack.pop()
        for c in sigma:
            r = delta[(q, c)]
            if r not in reach:
                reach.add(r); stack.append(r)
    # 2. initial partition: accepting vs not
    block = {q: int(q in dfa["accept"]) for q in reach}
    while True:
        # 3. a state's signature: its block and its successors' blocks
        sig = {q: (block[q],) + tuple(block[delta[(q, c)]] for c in sigma) for q in reach}
        ids = {}
        new = {q: ids.setdefault(sig[q], len(ids)) for q in sorted(reach, key=repr)}
        if len(ids) == len(set(block.values())):   # 4. nothing split: stable
            break
        block = new
    states = set(new.values())
    return {"states": states, "alphabet": set(sigma),
            "delta": {(new[q], c): new[delta[(q, c)]] for q in reach for c in sigma},
            "start": new[dfa["start"]],
            "accept": {new[q] for q in reach if q in dfa["accept"]}}

# A wasteful 6-state DFA for "length is a multiple of 3"; minimising finds 3 states.
waste = {"states": set(range(6)), "alphabet": {"a", "b"},
         "delta": {(i, c): (i + 1) % 6 for i in range(6) for c in "ab"},
         "start": 0, "accept": {0, 3}}
m = minimise(waste)
print("states before:", len(waste["states"]), " after:", len(m["states"]))
print("accepting after:", m["accept"], " start:", m["start"])
```

Is the result *the* smallest possible DFA, or just smaller? It is the smallest: every DFA for
the same language has at least as many states, and the minimal one is unique up to renaming
its states. The proof uses the Myhill-Nerode theorem, which you will meet in lesson 5, where
the same idea of distinguishing strings also proves that some languages need infinitely many
states.

:::warning Common mistakes
1. **Missing transitions.** Every state needs an arrow for every symbol. In code this shows
   up as a `KeyError`; on paper it shows up as a wrong complement. Add a dead state.
2. **Complementing a partial DFA.** Swapping $F$ and $Q \setminus F$ only works when $\delta$
   is total; strings that "fell off" the partial machine are rejected by both versions.
3. **Forgetting $\varepsilon$.** The empty string is accepted exactly when the start state is
   accepting. Always ask what your machine does on $\varepsilon$.
4. **"Go back to the start on a mismatch."** For pattern search this loses overlapping
   progress ($aaba$ in the example). Ask what the longest useful suffix is.
5. **Remembering too much.** A state should hold the *least* information needed. "The whole
   prefix so far" is not finite, so it is not a DFA design.
6. **Using a union product with partial DFAs.** If one machine has no move, the pair has no
   move, and strings accepted by the other machine are lost.
:::

:::quiz Quick check
- q: "A DFA has start state $q_0 \\in F$. Which of these must be true?"
  options: ['It accepts $\varepsilon$', "It accepts every string", "It has only one state", "It accepts no non-empty string"]
  answer: A
  solution: |
    1. On $\varepsilon$ the DFA makes no moves, so it ends in $q_0$.
    2. $q_0$ is accepting, so $\varepsilon$ is accepted: A.
    3. Nothing forces the other states to be accepting or absent, so B, C and D can fail (the even-number-of-1s DFA is a counterexample to all three).
- q: "In the divisible-by-3 DFA (state = value mod 3), which state follows state 2 on input `0`?"
  options: ["0", "1", "2", "It is undefined"]
  answer: B
  solution: |
    1. Reading a bit $c$ maps $r$ to $(2r + c) \bmod 3$.
    2. With $r = 2$, $c = 0$: $(4 + 0) \bmod 3 = 1$.
    3. Check with numbers: `10` is 2; `100` is 4, and $4 \bmod 3 = 1$.
- q: "The product construction combines a 4-state DFA and a 5-state DFA. Which statements are true? Select all that apply."
  type: multi
  options: ["The product has at most 20 states", "The product has exactly 9 states", "Changing only the accepting set switches between intersection and union", "Reachable pairs may be fewer than 20"]
  answer: [A, C, D]
  solution: |
    1. States are pairs, so there are at most $4 \times 5 = 20$: A is true and B is false (9 would be a sum, not a product).
    2. The transition function is the same for both; only $F$ changes ("and" versus "or"): C is true.
    3. Building only pairs reachable from the start pair often gives fewer than 20: D is true.
- q: "Moore's algorithm starts by splitting the states into accepting and non-accepting. Why is that split always correct?"
  options: ['The empty string distinguishes any accepting state from any non-accepting one', "Accepting states have no outgoing transitions", "Accepting states are always unreachable from non-accepting ones", "The minimal DFA has exactly two states"]
  answer: A
  solution: |
    1. Two states are distinguishable if some string $w$ leads one to $F$ and the other out of $F$.
    2. Take $w = \varepsilon$: from an accepting state you stay in $F$, from a non-accepting one you stay outside. So they can never be merged: A.
    3. B and C are false in general (the even-1s DFA moves both ways), and D is false (the divisible-by-3 DFA is minimal with 3 states).
:::

## Exercises

:::exercise [easy] Ends in 01
Build a DFA (as a dictionary in the course format) over $\{0,1\}$ accepting exactly the
strings that end in `01`. Use at most 3 states.

```python starter
def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

ends01 = {
    "states": set(),
    "alphabet": {"0", "1"},
    "delta": {},
    "start": None,
    "accept": set(),
}
```

```python tests
from itertools import product
assert len(ends01["states"]) <= 3, "3 states are enough"
for n in range(10):
    for t in product("01", repeat=n):
        w = "".join(t)
        assert run_dfa(ends01, w) == w.endswith("01"), f"wrong on {w!r}"
```

:::hint
Remember how much of `01` you have just seen at the end: nothing useful, a `0`, or `01`.
From "just saw `01`", what does a `0` give?
:::

:::solution
```python
def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

ends01 = {
    "states": {"none", "0", "01"},
    "alphabet": {"0", "1"},
    "delta": {("none", "0"): "0", ("none", "1"): "none",
              ("0", "0"): "0",    ("0", "1"): "01",
              ("01", "0"): "0",   ("01", "1"): "none"},
    "start": "none",
    "accept": {"01"},
}
```
Each state records the longest suffix of the input that is a prefix of `01`. A `0` always
leaves the suffix `0` (even after `01`, since `010` ends in `0`); a `1` completes the pattern
only after a `0`. This is the pattern-search construction from worked example 2.
:::
:::

:::exercise [easy] Every a is followed by b
Build a DFA over $\{a, b\}$ accepting the strings in which every $a$ is immediately followed
by a $b$ (so $\varepsilon$, $b$, $abab$ and $abb$ are in; $a$, $aab$ and $ba$ are out).

```python starter
def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

every_a_then_b = {
    "states": set(), "alphabet": {"a", "b"}, "delta": {}, "start": None, "accept": set(),
}
```

```python tests
from itertools import product
import re
for n in range(10):
    for t in product("ab", repeat=n):
        w = "".join(t)
        expected = all(w[i + 1:i + 2] == "b" for i, c in enumerate(w) if c == "a")
        assert run_dfa(every_a_then_b, w) == expected, f"wrong on {w!r}"
```

:::solution
```python
def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

every_a_then_b = {
    "states": {"ok", "owe_b", "dead"}, "alphabet": {"a", "b"},
    "delta": {("ok", "a"): "owe_b", ("ok", "b"): "ok",
              ("owe_b", "a"): "dead", ("owe_b", "b"): "ok",
              ("dead", "a"): "dead", ("dead", "b"): "dead"},
    "start": "ok", "accept": {"ok"},
}
```
State `ok` means every $a$ so far has had its $b$; `owe_b` means the last symbol was an $a$
still waiting; two $a$s in a row break the rule for good, so they lead to a dead state. Note
that `owe_b` is not accepting, which rejects strings ending in $a$, and the dead state is
needed to make $\delta$ total.
:::
:::

:::exercise [medium] Divisibility in any base
Write `mod_dfa(k, base)` returning a DFA whose alphabet is the digit characters
`"0"`, ..., up to `base - 1` (with `2 <= base <= 10`) and which accepts the numerals whose
value is divisible by `k`. Treat $\varepsilon$ as the number 0. It should have exactly `k` states.

```python starter
def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

def mod_dfa(k, base):
    # your code here
    pass
```

```python tests
from itertools import product
for k, base in [(3, 2), (7, 10), (4, 3), (1, 5), (6, 4)]:
    d = mod_dfa(k, base)
    assert len(d["states"]) == k
    digits = "".join(str(i) for i in range(base))
    for n in range(5):
        for t in product(digits, repeat=n):
            w = "".join(t)
            value = int(w, base) if w else 0
            assert run_dfa(d, w) == (value % k == 0), f"k={k}, base={base}, w={w!r}"
```

:::hint
Follow worked example 1: in base $b$, appending digit $d$ turns value $v$ into $bv + d$.
:::

:::solution
```python
def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

def mod_dfa(k, base):
    digits = [str(i) for i in range(base)]
    return {
        "states": set(range(k)),
        "alphabet": set(digits),
        "delta": {(r, d): (base * r + int(d)) % k for r in range(k) for d in digits},
        "start": 0,
        "accept": {0},
    }
```
The proof of worked example 1 goes through word for word with 2 replaced by `base` and 3 by
`k`: by induction, the state after reading $w$ is $\operatorname{val}(w) \bmod k$. So
"divisible by 7 in decimal" is a regular language with a 7-state DFA, a fact used by
mental-arithmetic tricks and by hardware that checks divisibility on the fly.
:::
:::

:::exercise [medium] A DFA needs k states for counting mod k
Let $k \ge 1$ and $L_k = \{\, w \in \{a\}^* : |w| \text{ is a multiple of } k \,\}$. Prove that
every DFA accepting $L_k$ has at least $k$ states.

:::hint
Consider the $k$ strings $\varepsilon, a, a^2, \ldots, a^{k-1}$ and the states they lead to.
If two of them lead to the same state, append something that is accepted after one and not
after the other. The pigeonhole principle (math-220, lesson 3) does the rest.
:::

:::solution
**Proof.** Let $M$ be a DFA with $L(M) = L_k$ and suppose, for a contradiction, that it has
fewer than $k$ states. The $k$ strings $a^0, a^1, \ldots, a^{k-1}$ each lead from $q_0$ to some
state, so by the pigeonhole principle two of them lead to the same state:
$\hat\delta(q_0, a^i) = \hat\delta(q_0, a^j)$ with $0 \le i < j \le k-1$.

Append $z = a^{k-i}$. Because the machine is deterministic and in the same state after $a^i$
and after $a^j$, it ends in the same state after $a^i z$ and after $a^j z$ (formally,
$\hat\delta(q_0, xz) = \hat\delta(\hat\delta(q_0, x), z)$, which follows from the definition
of $\hat\delta$ by induction on $|z|$). So it accepts both or rejects both. But
$|a^i z| = k$, a multiple of $k$, while $|a^j z| = k + (j - i)$ with $0 < j - i < k$, not a
multiple of $k$. One is in $L_k$ and the other is not. Contradiction. So $M$ has at least $k$
states. $\blacksquare$

This "two strings that must not share a state" argument is the heart of lesson 5. When there
are *infinitely* many such strings, no DFA works at all.
:::
:::

:::exercise [hard] Equivalence with a witness
Write `distinguish(d1, d2)` that returns `None` if two DFAs over the same alphabet accept the
same language, and otherwise a **shortest** string accepted by exactly one of them (any one, if
there are several of that length).

```python starter
from collections import deque

def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

def distinguish(d1, d2):
    # your code here
    pass
```

```python tests
div3 = {"states": {0, 1, 2}, "alphabet": {"0", "1"},
        "delta": {(r, c): (2 * r + int(c)) % 3 for r in range(3) for c in "01"},
        "start": 0, "accept": {0}}
div3_big = {"states": set(range(6)), "alphabet": {"0", "1"},
            "delta": {(r, c): (2 * r + int(c)) % 6 for r in range(6) for c in "01"},
            "start": 0, "accept": {0, 3}}
div6 = {"states": set(range(6)), "alphabet": {"0", "1"},
        "delta": {(r, c): (2 * r + int(c)) % 6 for r in range(6) for c in "01"},
        "start": 0, "accept": {0}}
assert distinguish(div3, div3_big) is None, "mod 6 in {0,3} is the same as mod 3 == 0"
w = distinguish(div3, div6)
assert w is not None and run_dfa(div3, w) != run_dfa(div6, w)
assert len(w) == 2, "11 (three) is a shortest witness"
assert distinguish(div3, div3) is None
```

:::hint
Breadth-first search over pairs $(p, q)$ from $(s_1, s_2)$, remembering for each pair the
string that first reached it. BFS reaches pairs in order of string length, so the first
"disagreeing" pair you dequeue gives a shortest witness.
:::

:::solution
```python
from collections import deque

def run_dfa(dfa, w):
    q = dfa["start"]
    for c in w:
        q = dfa["delta"][(q, c)]
    return q in dfa["accept"]

def distinguish(d1, d2):
    sigma = sorted(d1["alphabet"])
    start = (d1["start"], d2["start"])
    path = {start: ""}
    todo = deque([start])
    while todo:
        p, q = todo.popleft()
        if (p in d1["accept"]) != (q in d2["accept"]):
            return path[(p, q)]
        for c in sigma:
            nxt = (d1["delta"][(p, c)], d2["delta"][(q, c)])
            if nxt not in path:
                path[nxt] = path[(p, q)] + c
                todo.append(nxt)
    return None
```
By the product lemma, the pair reached by $w$ is $(\hat\delta_1(s_1, w), \hat\delta_2(s_2, w))$,
so the DFAs disagree on $w$ exactly when that pair is "mixed" (accepting in one, not the other).
If no reachable pair is mixed, they agree on every string. BFS visits pairs in order of the
length of the first string reaching them, so the first mixed pair found has a shortest witness.
The search visits at most $|Q_1||Q_2|$ pairs, so DFA equivalence is decidable in polynomial time,
which is very much not true for the more powerful machines later in the course.
:::
:::

:::exercise [hard] Minimal size of a product
Using `minimise` from section 4 and `product_dfa` from section 3 (both provided in the starter),
write `min_states_intersection(d1, d2)` returning the number of states of the minimal DFA for
$L(M_1) \cap L(M_2)$. Then explain why the product of "even number of 1s" and "divisible by 3"
needs all 6 states.

```python starter
from collections import deque

def product_dfa(d1, d2, mode="and"):
    sigma = sorted(d1["alphabet"])
    start = (d1["start"], d2["start"])
    delta, seen, todo = {}, {start}, deque([start])
    while todo:
        p, q = todo.popleft()
        for c in sigma:
            nxt = (d1["delta"][(p, c)], d2["delta"][(q, c)])
            delta[((p, q), c)] = nxt
            if nxt not in seen:
                seen.add(nxt); todo.append(nxt)
    pick = (lambda a, b: a and b) if mode == "and" else (lambda a, b: a or b)
    accept = {(p, q) for (p, q) in seen if pick(p in d1["accept"], q in d2["accept"])}
    return {"states": seen, "alphabet": set(sigma), "delta": delta, "start": start, "accept": accept}

def minimise(dfa):
    sigma = sorted(dfa["alphabet"]); delta = dfa["delta"]
    reach, stack = {dfa["start"]}, [dfa["start"]]
    while stack:
        q = stack.pop()
        for c in sigma:
            r = delta[(q, c)]
            if r not in reach:
                reach.add(r); stack.append(r)
    block = {q: int(q in dfa["accept"]) for q in reach}
    while True:
        sig = {q: (block[q],) + tuple(block[delta[(q, c)]] for c in sigma) for q in reach}
        ids = {}
        new = {q: ids.setdefault(sig[q], len(ids)) for q in sorted(reach, key=repr)}
        if len(ids) == len(set(block.values())):
            break
        block = new
    return {"states": set(new.values()), "alphabet": set(sigma),
            "delta": {(new[q], c): new[delta[(q, c)]] for q in reach for c in sigma},
            "start": new[dfa["start"]], "accept": {new[q] for q in reach if q in dfa["accept"]}}

def min_states_intersection(d1, d2):
    # your code here
    pass
```

```python tests
even_ones = {"states": {0, 1}, "alphabet": {"0", "1"},
             "delta": {(r, c): (r + int(c)) % 2 for r in (0, 1) for c in "01"},
             "start": 0, "accept": {0}}
div3 = {"states": {0, 1, 2}, "alphabet": {"0", "1"},
        "delta": {(r, c): (2 * r + int(c)) % 3 for r in range(3) for c in "01"},
        "start": 0, "accept": {0}}
div3_big = {"states": set(range(6)), "alphabet": {"0", "1"},
            "delta": {(r, c): (2 * r + int(c)) % 6 for r in range(6) for c in "01"},
            "start": 0, "accept": {0, 3}}
assert min_states_intersection(even_ones, div3) == 6
assert min_states_intersection(div3, div3_big) == 3, "a language intersected with itself"
odd = dict(even_ones, accept={1})
assert min_states_intersection(even_ones, odd) == 1, "the empty language needs one (dead) state"
```

:::hint
The code is one line: compose the two provided functions and count states. For the explanation,
notice that each symbol acts on the six pairs as a **permutation** (on parities and on remainders
mod 3 alike), and ask what that means for two different pairs after any suffix.
:::

:::solution
```python
from collections import deque

def product_dfa(d1, d2, mode="and"):
    sigma = sorted(d1["alphabet"])
    start = (d1["start"], d2["start"])
    delta, seen, todo = {}, {start}, deque([start])
    while todo:
        p, q = todo.popleft()
        for c in sigma:
            nxt = (d1["delta"][(p, c)], d2["delta"][(q, c)])
            delta[((p, q), c)] = nxt
            if nxt not in seen:
                seen.add(nxt); todo.append(nxt)
    pick = (lambda a, b: a and b) if mode == "and" else (lambda a, b: a or b)
    accept = {(p, q) for (p, q) in seen if pick(p in d1["accept"], q in d2["accept"])}
    return {"states": seen, "alphabet": set(sigma), "delta": delta, "start": start, "accept": accept}

def minimise(dfa):
    sigma = sorted(dfa["alphabet"]); delta = dfa["delta"]
    reach, stack = {dfa["start"]}, [dfa["start"]]
    while stack:
        q = stack.pop()
        for c in sigma:
            r = delta[(q, c)]
            if r not in reach:
                reach.add(r); stack.append(r)
    block = {q: int(q in dfa["accept"]) for q in reach}
    while True:
        sig = {q: (block[q],) + tuple(block[delta[(q, c)]] for c in sigma) for q in reach}
        ids = {}
        new = {q: ids.setdefault(sig[q], len(ids)) for q in sorted(reach, key=repr)}
        if len(ids) == len(set(block.values())):
            break
        block = new
    return {"states": set(new.values()), "alphabet": set(sigma),
            "delta": {(new[q], c): new[delta[(q, c)]] for q in reach for c in sigma},
            "start": new[dfa["start"]], "accept": {new[q] for q in reach if q in dfa["accept"]}}

def min_states_intersection(d1, d2):
    return len(minimise(product_dfa(d1, d2, "and"))["states"])
```
The only new line is the last one: build the product, minimise it, count. Why are all six pairs $(e, r)$
(parity of 1s, value mod 3) needed for "even 1s and divisible by 3"? Each symbol **permutes**
the six pairs: on parity it is the identity or a swap, and on remainders $r \mapsto 2r + c$ is a
bijection mod 3 because 2 is invertible mod 3. So every string permutes the pairs too, and two
different pairs stay different after any suffix. A permutation $\pi$ of a finite set has
$\pi^m = \text{id}$ for some $m \ge 1$, so its inverse $\pi^{m-1}$ is again given by a string.
Now take two different pairs $P \ne P'$. The start pair $(0,0)$ reaches $P$ by some string $u$;
the inverse of $u$'s permutation is a string $z$ taking $P$ back to the accepting pair $(0,0)$,
and it takes $P'$ to some *other* pair, which is not accepting. So $z$ distinguishes $P$ and
$P'$, and no two of the six states can be merged. Intersecting a language with itself, by contrast,
gives a product whose pairs collapse back to 3 classes, and the intersection of a language
with its complement is empty, so one dead state suffices.
:::
:::

:::summary
- A **DFA** $(Q, \Sigma, \delta, q_0, F)$ reads its input once, moving along exactly one transition per symbol; it accepts $w$ when $\hat\delta(q_0, w) \in F$. Languages accepted by DFAs are **regular**.
- Design a DFA by asking **what the least information about the prefix is** that lets you finish; each value is a state. Prove designs correct by **induction on $|w|$** with a claim about $\hat\delta(q_0, w)$.
- $\delta$ must be **total**: add a **dead state** when needed.
- Regular languages are **closed** under complement (swap $F$) and under intersection and union (the **product construction**, run both machines in parallel).
- A BFS over the product decides whether two DFAs are **equivalent** and finds a shortest distinguishing string.
- **Moore's partition refinement** merges indistinguishable states; the result is the unique minimal DFA (proved in lesson 5).
:::
