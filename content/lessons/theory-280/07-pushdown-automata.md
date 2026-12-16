---
title: "Pushdown automata"
minutes: 110
objectives:
  - "Define a pushdown automaton, trace its configurations and simulate it in Python"
  - "Design PDAs for context-free languages, using nondeterminism where it is needed"
  - "Convert a context-free grammar into an equivalent PDA, and explain why PDAs accept exactly the context-free languages"
  - "Prove a language is not context-free with the pumping lemma for context-free languages, and use closure properties correctly"
  - "Simulate a Turing machine and place each machine of this module in the Chomsky hierarchy"
---

Every JSON validator, every bracket-matching editor and every compiler's parser keeps the same
data structure at its heart: a **stack**. When it meets an opening `{` it pushes, when it meets a
closing `}` it pops and checks that the two belong together. A finite automaton plus one stack
turns out to be exactly as powerful as a context-free grammar: this lesson's main theorem. You will
build such machines, see that (unlike for finite automata) nondeterminism genuinely adds power to
them, prove that some simple-looking languages such as $a^nb^nc^n$ are beyond any stack machine, and
finish by giving the machine a tape instead of a stack, which takes you to the edge of the next
module.

## A finite automaton with a stack

A **pushdown automaton** reads its input left to right like an NFA, but it also has a stack of
unbounded size. Each move may read an input symbol (or not), pop the top of the stack (or not),
and push a string onto the stack.

:::definition Pushdown automaton
A **pushdown automaton** (**PDA**) is a 6-tuple $P = (Q, \Sigma, \Gamma, \delta, q_0, F)$ where
$Q$ is a finite set of states, $\Sigma$ the input alphabet, $\Gamma$ the **stack alphabet**,
$q_0$ the start state, $F \subseteq Q$ the accepting states, and

$$
\delta : Q \times \Sigma_\varepsilon \times \Gamma_\varepsilon \to \mathcal{P}_{\text{fin}}(Q \times \Gamma^*)
$$

gives, for a state, an input symbol or $\varepsilon$, and a symbol to pop or $\varepsilon$, a finite
set of possible moves: a next state and a string to push. A move $(r, \gamma) \in
\delta(q, a, X)$ is written $a, X \to \gamma$ on an arrow from $q$ to $r$.
:::

A **configuration** is a triple (state, remaining input, stack contents), written with the top
of the stack on the left. $P$ **accepts** $w$ if some sequence of moves leads from
$(q_0, w, \varepsilon)$ to a configuration $(q, \varepsilon, \gamma)$ with $q \in F$: all input
read, in an accepting state, whatever is left on the stack. Like an NFA, a PDA is nondeterministic
by default: it accepts if **any** sequence of choices accepts.

(Textbooks differ in small ways: Sipser's definition pushes at most one symbol per move, and some
books start with a bottom marker already on the stack or accept by empty stack. All these versions
accept the same languages.)

Here is a PDA for $\{a^nb^n : n \ge 0\}$. It first pushes a bottom marker `$` so it can later tell
when the stack is empty, pushes an `A` for each $a$, then pops one `A` for each $b$:

```text
          eps,eps -> $          eps,eps -> eps          eps,$ -> eps
 start -> (q0) -----------> (q1) --------------> (q2) -------------> ((q3))
                            |  ^                 |  ^
                            +--+                 +--+
                         a,eps -> A           b,A -> eps
```

On `aabb` the configurations are

$$
(q_0, aabb, \varepsilon) \to (q_1, aabb, \$) \to (q_1, abb, A\$) \to (q_1, bb, AA\$)
\to (q_2, bb, AA\$) \to (q_2, b, A\$) \to (q_2, \varepsilon, \$) \to (q_3, \varepsilon, \varepsilon).
$$

The move from $q_1$ to $q_2$ is a guess ("the $a$s are over"). A wrong guess, such as moving to $q_2$
too early, gets stuck: no move reads $a$ in $q_2$.

## Simulating a PDA

Simulate a PDA by breadth-first search over configurations. One snag: $\varepsilon$-moves that push
could make the stack grow forever without reading input, so the search bounds the stack height. For
the PDAs in this lesson a bound of $2|w| + 4$ is plenty (and every context-free language has a PDA,
built from a Chomsky-normal-form grammar, whose stack never needs to exceed $|w| + 2$).

In Python a PDA's `delta` maps `(state, input symbol or "", pop symbol or "")` to a set of
`(next state, push string)` pairs. Stack symbols are single characters, and the stack is a string
with its top at index 0.

```python run
from collections import deque

def pda_accepts(pda, w, max_stack=None, trace=False):
    if max_stack is None:
        max_stack = 2 * len(w) + 4
    start = (pda["start"], 0, "")
    parent = {start: None}
    todo = deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            if trace:                                   # print the accepting run
                path, c = [], (q, i, stack)
                while c:
                    path.append(c); c = parent[c]
                for (s, j, st) in reversed(path):
                    print(f"   ({s}, {w[j:] or 'eps'}, {st or 'eps'})")
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:          # read a symbol, or not
            for X in ([stack[0]] if stack else []) + [""]:       # pop the top, or not
                for r, push in pda["delta"].get((q, a, X), ()):
                    new_stack = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), new_stack)
                    if len(new_stack) <= max_stack and cfg not in parent:
                        parent[cfg] = (q, i, stack)
                        todo.append(cfg)
    return False

anbn = {
    "start": "q0", "accept": {"q3"},
    "delta": {("q0", "", ""): {("q1", "$")},
              ("q1", "a", ""): {("q1", "A")},
              ("q1", "", ""): {("q2", "")},
              ("q2", "b", "A"): {("q2", "")},
              ("q2", "", "$"): {("q3", "")}},
}
print("aabb:")
pda_accepts(anbn, "aabb", trace=True)
for w in ["", "ab", "aaabbb", "aab", "abb", "ba", "abab"]:
    print(f"{w!r:9} {pda_accepts(anbn, w)}")
```

## Nondeterminism really matters here

For finite automata, nondeterminism adds no power (lesson 3). For pushdown automata it does.

:::example A PDA for even-length palindromes
**Problem.** Design a PDA for $\{ww^R : w \in \{a, b\}^*\}$, the even-length palindromes.

**Plan.** Push the first half onto the stack; then pop and compare against the second half. The
stack reverses the first half for free. The machine cannot see where the middle is, so it
**guesses**.

**Solution.**

1. $q_0 \to q_1$ on $\varepsilon, \varepsilon \to \$$ (bottom marker).
2. In $q_1$, push each symbol: $a, \varepsilon \to a$ and $b, \varepsilon \to b$.
3. Guess the middle: $q_1 \to q_2$ on $\varepsilon, \varepsilon \to \varepsilon$.
4. In $q_2$, match: $a, a \to \varepsilon$ and $b, b \to \varepsilon$.
5. $q_2 \to q_3$ on $\varepsilon, \$ \to \varepsilon$; $q_3$ accepts.

```python run
from collections import deque
from itertools import product

def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

wwr = {"start": "q0", "accept": {"q3"},
       "delta": {("q0", "", ""): {("q1", "$")},
                 ("q1", "a", ""): {("q1", "a")}, ("q1", "b", ""): {("q1", "b")},
                 ("q1", "", ""): {("q2", "")},
                 ("q2", "a", "a"): {("q2", "")}, ("q2", "b", "b"): {("q2", "")},
                 ("q2", "", "$"): {("q3", "")}}}

strings = ["".join(t) for n in range(11) for t in product("ab", repeat=n)]
bad = [w for w in strings if pda_accepts(wwr, w) != (len(w) % 2 == 0 and w == w[::-1])]
print("strings tested:", len(strings), " disagreements:", bad)
```

**Check.** No disagreements on all 2,047 strings up to length 10. On `abba`, one branch guesses the
middle after `ab`, pops `b` then `a` while reading `ba`, and accepts; every other guess gets stuck.
:::

A PDA is **deterministic** (a **DPDA**) if in every configuration at most one move is possible.
The language above has no DPDA: a deterministic machine reading $a^n b b a^n \ldots$ cannot know
whether the middle has passed. (The proof is beyond this module.) By contrast
$\{wcw^R\}$, with a marker `c` in the middle, has a DPDA: push until the `c`, then match. So

$$
\text{regular} \subsetneq \text{deterministic context-free} \subsetneq \text{context-free}.
$$

The deterministic context-free languages matter in practice: they are exactly the languages of the
LR(1) grammars that parser generators such as yacc and Bison accept, and they can be parsed in
linear time.

## Grammars and PDAs are equivalent

:::theorem
A language is context-free if and only if some pushdown automaton accepts it.
:::

**From grammar to PDA.** Use the stack to hold the part of a leftmost derivation that has not yet
been matched against the input. The PDA has a start state $q_0$, a main state $q_{\text{loop}}$ and an
accepting state $q_{\text{acc}}$:

1. $q_0 \to q_{\text{loop}}$ on $\varepsilon, \varepsilon \to S\$$: push the start variable above a
   bottom marker.
2. **Expand**: for each rule $A \to \alpha$, a loop $\varepsilon, A \to \alpha$. If a variable is on
   top, replace it by the right side of one of its rules (a nondeterministic choice).
3. **Match**: for each terminal $a$, a loop $a, a \to \varepsilon$. If a terminal is on top, it must
   equal the next input symbol.
4. $q_{\text{loop}} \to q_{\text{acc}}$ on $\varepsilon, \$ \to \varepsilon$.

:::proof
(Sketch.) Consider a moment when the PDA has read input $x$ and its stack is $\beta\$$. By induction
on the number of moves, $S \Rightarrow^* x\beta$ by a leftmost derivation: an expand move performs
one leftmost derivation step on the first symbol of $\beta$ (which is the leftmost variable, since
all terminals before it have been matched), and a match move shifts one terminal from $\beta$ to $x$.
Conversely, every leftmost derivation $S \Rightarrow^* w$ can be followed by the PDA, expanding at
each derivation step and matching terminals as soon as they reach the top. The PDA reaches
$q_{\text{acc}}$ with all input read exactly when $\beta = \varepsilon$ and $x = w$, that is, when
$S \Rightarrow^* w$. $\blacksquare$
:::

```python run
from collections import deque
from itertools import product

def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

def cfg_to_pda(grammar, start):
    """Grammar with single-character variables and terminals -> PDA."""
    delta = {}
    def add(key, move):
        delta.setdefault(key, set()).add(move)
    add(("q0", "", ""), ("loop", start + "$"))
    terminals = set()
    for A, rhss in grammar.items():
        for rhs in rhss:
            add(("loop", "", A), ("loop", "".join(rhs)))          # expand
            terminals |= {s for s in rhs if s not in grammar}
    for a in terminals:
        add(("loop", a, a), ("loop", ""))                        # match
    add(("loop", "", "$"), ("acc", ""))
    return {"delta": delta, "start": "q0", "accept": {"acc"}}

def is_balanced(w):
    d = 0
    for c in w:
        d += 1 if c == "(" else -1
        if d < 0:
            return False
    return d == 0

P = cfg_to_pda({"S": [("(", "S", ")", "S"), ()]}, "S")
strings = ["".join(t) for n in range(11) for t in product("()", repeat=n)]
print("disagreements:", [w for w in strings if pda_accepts(P, w) != is_balanced(w)])
print("number of transitions:", sum(len(v) for v in P["delta"].values()))
```

This "expand and match" machine is exactly a **top-down parser**. Real top-down parsers (recursive
descent, LL(1)) remove the guessing by looking at the next input symbol to choose the rule, which is
possible only for suitable grammars.

**From PDA to grammar.** The converse needs a cleverer construction, which we only outline. First
adjust the PDA so it empties its stack before accepting and every move either pushes one symbol or
pops one. Then make a variable $A_{pq}$ for each pair of states, meant to generate exactly the
strings that take the PDA from state $p$ with some stack to state $q$ with the **same** stack,
never dipping below it. Such a computation either pops, at the end, the symbol it pushed first
(giving rules $A_{pq} \to a A_{rs} b$), or returns to its starting stack height somewhere in the
middle at a state $r$ (giving $A_{pq} \to A_{pr}A_{rq}$). The start variable is $A_{q_0 q_{\text{acc}}}$.
Sipser's *Introduction to the Theory of Computation* (section 2.2) gives the details and the proof.

## Beyond context-free

The stack forgets what it pops. Matching $a^nb^n$ uses the stack once; matching $a^nb^nc^n$ would
need the count of $a$s twice, and that is impossible. The tool is a pumping lemma for grammars.

:::theorem Pumping lemma for context-free languages
If $L$ is context-free, there is a number $p$ such that every $s \in L$ with $|s| \ge p$ can be
written as $s = uvxyz$ with

1. $|vy| \ge 1$,
2. $|vxy| \le p$, and
3. $uv^ixy^iz \in L$ for every $i \ge 0$.
:::

:::proof
(Sketch.) Take a grammar for $L$ in Chomsky normal form with $b$ variables, and let $p = 2^b$.
A parse tree whose longest root-to-leaf path has $h$ variables yields at most $2^{h-1}$ symbols
(each variable node has at most two children). So for $|s| \ge p$, any parse tree of $s$ has a path
with at least $b + 1$ variables. Look at the bottom $b + 1$ variables on a longest path: two of them
are the same variable $R$ (pigeonhole). The upper $R$ generates $vxy$ and the lower $R$ generates
$x$, so $s = uvxyz$. Replacing the subtree of the lower $R$ by a copy of the upper subtree, or the
upper by the lower, gives parse trees for $uv^ixy^iz$ for every $i$. Because the upper $R$ uses a
rule $R \to BC$, $v$ and $y$ are not both empty; because we chose the repeat among the bottom
$b + 1$ variables, $|vxy| \le 2^b = p$. $\blacksquare$
:::

:::example $\{a^nb^nc^n\}$ is not context-free
**Problem.** Prove that $L = \{a^nb^nc^n : n \ge 0\}$ is not context-free.

**Plan.** Play the game as in lesson 5, now with two pumped pieces. Choose $s = a^pb^pc^p$. The
window $vxy$ is at most $p$ long, so it cannot touch both the $a$s and the $c$s.

**Solution.**

1. Suppose $L$ is context-free with pumping length $p$; take $s = a^pb^pc^p$.
2. Consider any split $s = uvxyz$ with $|vy| \ge 1$, $|vxy| \le p$. Since the $b$ block has length
   $p$, the window $vxy$ lies within $a^pb^p$ or within $b^pc^p$; it never contains both an $a$ and
   a $c$.
3. Pump with $i = 2$. If $v$ or $y$ contains two different letters, $uv^2xy^2z$ has them out of
   order (such as $\ldots ab \ldots ab \ldots$), so it is not in $L$. Otherwise $v$ and $y$ each
   consist of one letter, and together they involve at most two of $a, b, c$. Pumping increases the
   count of at least one letter (as $|vy| \ge 1$) but not of the letter the window misses. The
   three counts are no longer equal.
4. Either way $uv^2xy^2z \notin L$, contradicting the lemma. So $L$ is not context-free. $\blacksquare$

**Check.** The heart of the argument is step 2: $|vxy| \le p$ plays the role that $|xy| \le p$ played
for regular languages.
:::

**Closure.** The context-free languages are closed under union ($S \to S_1 \mid S_2$), concatenation
($S \to S_1S_2$) and star ($S \to SS_1 \mid \varepsilon$), and under intersection with a **regular**
language (run a PDA and a DFA in parallel, a product construction). But they are **not** closed
under intersection:

$$
\{a^nb^nc^m : n, m \ge 0\} \cap \{a^mb^nc^n : n, m \ge 0\} = \{a^nb^nc^n : n \ge 0\}.
$$

Both languages on the left are context-free (each matches only one pair of blocks), and the result is
not. You will show in the exercises that they are not closed under complement either.

## A glimpse of the next step: Turing machines

What if the machine could move back and forth over its memory and rewrite it? Replace the stack by
a **tape**: an unbounded row of cells, initially holding the input followed by blanks `_`, with a
head that reads one cell, writes a symbol, and moves left or right. That is a **Turing machine**
(Alan Turing, 1936). Its transition function maps (state, symbol read) to (next state, symbol to
write, direction), and it stops when it enters `accept` or `reject`. Module theory-281 studies Turing
machines properly; here is a simulator and a machine that decides $\{a^nb^nc^n\}$, the language no
PDA can handle. It repeatedly crosses off one `a` (as `X`), one `b` (as `Y`) and one `c` (as `Z`):

```python run
import re
from itertools import product

def run_tm(tm, w, max_steps=100_000, trace=False):
    tape = dict(enumerate(w))
    head, q = 0, tm["start"]
    for step in range(max_steps):
        if q in ("accept", "reject"):
            return q == "accept"
        sym = tape.get(head, "_")
        if trace:
            cells = "".join(tape.get(k, "_") for k in range(max(tape, default=0) + 2))
            print(f"{q:7} {cells[:head]}[{cells[head]}]{cells[head + 1:]}")
        if (q, sym) not in tm["delta"]:
            return False                      # no move defined: reject
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write
        head = max(0, head + (1 if move == "R" else -1))
    return None                               # gave up: may not halt

d = {}
def rule(q, syms, r, write, move):
    for s in syms:
        d[(q, s)] = (r, s if write is None else write, move)

rule("start", "_", "accept", None, "R")       # everything crossed off (or empty input)
rule("start", "X", "start", None, "R")
rule("start", "a", "findb", "X", "R")         # cross off an a
rule("start", "Y", "check", None, "R")        # no a left: the rest must be Y...YZ...Z
rule("findb", "aY", "findb", None, "R")
rule("findb", "b", "findc", "Y", "R")         # cross off a b
rule("findc", "bZ", "findc", None, "R")
rule("findc", "c", "back", "Z", "L")          # cross off a c
rule("back", "abcYZ", "back", None, "L")
rule("back", "X", "start", None, "R")
rule("check", "YZ", "check", None, "R")
rule("check", "_", "accept", None, "R")
tm = {"start": "start", "delta": d}

run_tm(tm, "aabbcc", trace=True)
strings = ["".join(t) for n in range(8) for t in product("abc", repeat=n)]
bad = [w for w in strings if run_tm(tm, w) != bool(re.fullmatch(r"(a*)(b*)(c*)", w)
       and len(set(map(len, re.fullmatch(r"(a*)(b*)(c*)", w).groups()))) == 1)]
print("strings tested:", len(strings), " disagreements:", bad)
```

The machines of this module form the first levels of the **Chomsky hierarchy**:

| Machine | Memory | Languages | Grammar rules | Example beyond the previous level |
|---|---|---|---|---|
| DFA / NFA | finite | regular | right-linear | |
| PDA | finite + one stack | context-free | $A \to \alpha$ | $a^nb^n$ |
| Linear-bounded automaton | tape of input size | context-sensitive | $\alpha \to \beta$, $\lvert\alpha\rvert \le \lvert\beta\rvert$ | $a^nb^nc^n$ |
| Turing machine | unbounded tape | recognisable | unrestricted | the halting problem (theory-281) |

The Turing machine is believed to capture **everything** that can be computed (the Church-Turing
thesis), and yet, by the counting argument of lesson 1, some languages are beyond it too. That is
where theory-281 begins.

:::warning Common mistakes
1. **Popping an empty stack.** A move that pops `X` is only possible when `X` is on top. Push a
   bottom marker `$` first so the machine can detect "empty" and finish cleanly.
2. **Forgetting that acceptance needs all the input.** Reaching an accepting state halfway does
   not accept; the whole input must be read.
3. **Expecting a DPDA for everything.** Even palindromes need the nondeterministic guess of the
   middle. Do not try to determinise a PDA with a subset construction: sets of stacks are not finite.
4. **Choosing the split in the CFL pumping lemma.** As before, the adversary chooses $u, v, x, y, z$;
   handle every case, including $v$ or $y$ straddling two blocks.
5. **Assuming closure under intersection or complement.** Context-free languages are closed under
   union, concatenation, star and intersection with a regular language, but **not** under
   intersection or complement in general.
6. **Unbounded $\varepsilon$-pushes in a simulator.** A breadth-first search over configurations can
   run forever if $\varepsilon$-moves keep pushing. Bound the stack height, as the simulator here does.
:::

:::quiz Quick check
- q: "A PDA is in configuration $(q, ab, X\\$)$ (top on the left) and takes the move $a, X \\to YY$ to state $r$. What is the new configuration?"
  options: ['$(r, b, YY\$)$', '$(r, ab, YYX\$)$', '$(r, b, YYX\$)$', '$(r, b, \$)$']
  answer: A
  solution: |
    1. The move reads $a$, so the remaining input becomes $b$.
    2. It pops $X$ from the top, leaving $\$$, then pushes $YY$, giving $YY\$$.
    3. So the configuration is $(r, b, YY\$)$: A. B forgets to read and to pop; C forgets to pop; D forgets to push.
- q: "Which languages are context-free? Select all that apply."
  type: multi
  options: ['$\{a^nb^n : n \ge 0\}$', '$\{a^nb^nc^n : n \ge 0\}$', '$\{ww^R : w \in \{a,b\}^*\}$', '$\{a^ib^jc^k : i = j\}$']
  answer: [A, C, D]
  solution: |
    1. A: $S \to aSb \mid \varepsilon$.
    2. B: not context-free, by the pumping lemma for context-free languages.
    3. C: $S \to aSa \mid bSb \mid \varepsilon$.
    4. D: $S \to TC$, $T \to aTb \mid \varepsilon$, $C \to cC \mid \varepsilon$; the $c$s are unconstrained.
- q: "In the grammar-to-PDA construction, what does the stack hold while the PDA runs?"
  options: ["The not-yet-matched rest of a leftmost sentential form", "The input read so far", "The parse tree", "The states visited so far"]
  answer: A
  solution: |
    1. The PDA pushes $S$, expands the variable on top by a rule, and pops terminals as they match the input.
    2. So input read so far, followed by the stack, is always a leftmost sentential form: the stack is the unmatched rest, A.
    3. The input read is not stored (B); the tree and the visited states are not stored either.
- q: "Which operations are the context-free languages closed under? Select all that apply."
  type: multi
  options: ["Union", "Intersection", "Intersection with a regular language", "Complement", "Kleene star"]
  answer: [A, C, E]
  solution: |
    1. Union and star have simple grammar constructions: A and E.
    2. Intersection with a regular language: run the PDA and a DFA in parallel: C.
    3. $\{a^nb^nc^m\} \cap \{a^mb^nc^n\} = \{a^nb^nc^n\}$ shows intersection fails: not B.
    4. Complement fails too (otherwise De Morgan with union would give intersection): not D.
:::

## Exercises

The coding exercises use the simulator `pda_accepts` from section 2, included in each starter.

:::exercise [easy] Twice as many b's
Build a PDA `p` (dictionary format) for $\{a^nb^{2n} : n \ge 0\}$.

```python starter
from collections import deque
def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

p = {"start": "q0", "accept": set(), "delta": {}}
```

```python tests
from itertools import product
for n in range(10):
    for t in product("ab", repeat=n):
        w = "".join(t)
        k = w.count("a")
        assert pda_accepts(p, w) == (w == "a" * k + "b" * (2 * k)), f"wrong on {w!r}"
```

:::solution
```python
from collections import deque
def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

p = {"start": "q0", "accept": {"q3"},
     "delta": {("q0", "", ""): {("q1", "$")},
               ("q1", "a", ""): {("q1", "AA")},      # two stack symbols per a
               ("q1", "", ""): {("q2", "")},
               ("q2", "b", "A"): {("q2", "")},
               ("q2", "", "$"): {("q3", "")}}}
```
Pushing two symbols for each $a$ makes the stack count $2n$, and each $b$ pops one. Pushing one
symbol per $a$ and popping one per *two* $b$s also works but needs an extra state to count the
$b$s in pairs.
:::
:::

:::exercise [easy] A deterministic bracket checker
Build a **deterministic** PDA `br` for the balanced strings over $\{(, )\}$ (lesson 6), and check
determinism: from every configuration at most one move applies. (Hint for determinism: make sure
an $\varepsilon$-move from a state never competes with a reading move that pops the same symbol.)

```python starter
from collections import deque
def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

br = {"start": "q0", "accept": set(), "delta": {}}
```

```python tests
from itertools import product
def bal(w):
    d = 0
    for c in w:
        d += 1 if c == "(" else -1
        if d < 0: return False
    return d == 0
for n in range(11):
    for t in product("()", repeat=n):
        w = "".join(t)
        assert pda_accepts(br, w) == bal(w), f"wrong on {w!r}"
for (q, a, X), moves in br["delta"].items():
    assert len(moves) == 1, "one move per key"
    for (q2, a2, X2) in br["delta"]:
        if q2 == q and (q2, a2, X2) != (q, a, X):
            clash = (a == a2 or a == "" or a2 == "") and (X == X2 or X == "" or X2 == "")
            assert not clash, f"moves {(q, a, X)} and {(q2, a2, X2)} can both apply"
```

:::solution
```python
from collections import deque
def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

br = {"start": "q0", "accept": {"q1"},
      "delta": {("q0", "", ""): {("q1", "$")},
                ("q1", "(", "$"): {("q2", "($")},     # depth 0 -> 1
                ("q2", "(", "("): {("q2", "((")},     # deeper
                ("q2", ")", "("): {("q3", "")},       # close one bracket...
                ("q3", "", "$"): {("q1", "$")},       # ...and look: back at depth 0
                ("q3", "", "("): {("q2", "(")}}}      # ...or still inside
```
State `q1` means "depth 0" (only `$` on the stack) and is the only accepting state; `q2` means
"depth at least 1". After a `)` the machine does not know the new depth, so it moves to `q3`, which
**peeks** at the top with an $\varepsilon$-move that pops and pushes back the same symbol. Every
state has moves for distinct (input, top) combinations, and `q3` has no reading moves at all, so at
most one move ever applies: the PDA is deterministic. A `)` at depth 0 has no move, so the machine
rejects. The tempting shortcut of an $\varepsilon$-move "pop `$` and accept" from the main state
would compete with the move that reads `(` with `$` on top, breaking determinism.
:::
:::

:::exercise [medium] Equal numbers of a's and b's
Build a PDA `eq` for $\{w \in \{a, b\}^* : \#_a(w) = \#_b(w)\}$.

```python starter
from collections import deque
def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

eq = {"start": "q0", "accept": set(), "delta": {}}
```

```python tests
from itertools import product
for n in range(11):
    for t in product("ab", repeat=n):
        w = "".join(t)
        assert pda_accepts(eq, w) == (w.count("a") == w.count("b")), f"wrong on {w!r}"
```

:::hint
Let the stack hold the **surplus**: a pile of `A`s when more $a$s than $b$s have been read so far,
a pile of `B`s in the opposite case. A new symbol either cancels one of the opposite kind on top or
adds to the pile.
:::

:::solution
```python
from collections import deque
def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

eq = {"start": "q0", "accept": {"q2"},
      "delta": {("q0", "", ""): {("q1", "$")},
                ("q1", "a", "$"): {("q1", "A$")}, ("q1", "a", "A"): {("q1", "AA")},
                ("q1", "a", "B"): {("q1", "")},          # a cancels a surplus b
                ("q1", "b", "$"): {("q1", "B$")}, ("q1", "b", "B"): {("q1", "BB")},
                ("q1", "b", "A"): {("q1", "")},          # b cancels a surplus a
                ("q1", "", "$"): {("q2", "")}}}
```
**Invariant:** after reading $x$, the stack holds $|h(x)|$ copies of `A` (if $h(x) > 0$) or `B` (if
$h(x) < 0$) above `$`, where $h(x) = \#_a(x) - \#_b(x)$. Each move keeps this true. The machine can
pop `$` and accept only when the stack holds nothing else, that is when $h = 0$. It is deterministic
except for the final $\varepsilon$-move, which matters only at the end of the input.
:::
:::

:::exercise [medium] Not closed under complement
Prove that the context-free languages are not closed under complement.

:::hint
Suppose they were. Use De Morgan's law
$L_1 \cap L_2 = \overline{\overline{L_1} \cup \overline{L_2}}$ together with closure under union.
:::

:::solution
Suppose, for a contradiction, that the complement of every context-free language is context-free.
Let $L_1 = \{a^nb^nc^m\}$ and $L_2 = \{a^mb^nc^n\}$, both context-free (for example
$L_1$: $S \to TC$, $T \to aTb \mid \varepsilon$, $C \to cC \mid \varepsilon$). Then
$\overline{L_1}$ and $\overline{L_2}$ are context-free by assumption, their union is context-free by
closure under union, and its complement is context-free by assumption again. By De Morgan's law
that complement is
$$
\overline{\overline{L_1} \cup \overline{L_2}} = L_1 \cap L_2 = \{a^nb^nc^n : n \ge 0\},
$$
which is not context-free (section 5). Contradiction. $\blacksquare$

Notice the contrast with regular languages, where complement is just "swap the accepting states".
That trick needs determinism: for a nondeterministic machine, "some run rejects" is not the same as
"no run accepts". Deterministic context-free languages, by contrast, *are* closed under complement
(a harder theorem), one of several ways in which the two classes differ.
:::
:::

:::exercise [hard] Grammar to PDA
Write `cfg_to_pda(grammar, start)` for grammars whose variables and terminals are single characters
(dictionary format of lesson 6), following the expand-and-match construction of section 4.

```python starter
from collections import deque
def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

def cfg_to_pda(grammar, start):
    pass
```

```python tests
from itertools import product
pal = {"S": [("a", "S", "a"), ("b", "S", "b"), ("a",), ("b",), ()]}
P = cfg_to_pda(pal, "S")
for n in range(9):
    for t in product("ab", repeat=n):
        w = "".join(t)
        assert pda_accepts(P, w) == (w == w[::-1]), f"palindromes: wrong on {w!r}"
eq = {"S": [("a", "S", "b", "S"), ("b", "S", "a", "S"), ()]}
P = cfg_to_pda(eq, "S")
for n in range(9):
    for t in product("ab", repeat=n):
        w = "".join(t)
        assert pda_accepts(P, w) == (w.count("a") == w.count("b")), f"equal counts: wrong on {w!r}"
```

:::hint
Three states. The first move pushes `start + "$"`. Then add one expand loop per rule and one match
loop per terminal on the main state, and a final move that pops `$`.
:::

:::solution
```python
from collections import deque
def pda_accepts(pda, w, max_stack=None):
    max_stack = 2 * len(w) + 4 if max_stack is None else max_stack
    start = (pda["start"], 0, "")
    seen, todo = {start}, deque([start])
    while todo:
        q, i, stack = todo.popleft()
        if i == len(w) and q in pda["accept"]:
            return True
        for a in ([w[i]] if i < len(w) else []) + [""]:
            for X in ([stack[0]] if stack else []) + [""]:
                for r, push in pda["delta"].get((q, a, X), ()):
                    ns = push + (stack[1:] if X else stack)
                    cfg = (r, i + len(a), ns)
                    if len(ns) <= max_stack and cfg not in seen:
                        seen.add(cfg); todo.append(cfg)
    return False

def cfg_to_pda(grammar, start):
    delta = {}
    def add(key, move):
        delta.setdefault(key, set()).add(move)
    add(("q0", "", ""), ("loop", start + "$"))
    terminals = set()
    for A, rhss in grammar.items():
        for rhs in rhss:
            add(("loop", "", A), ("loop", "".join(rhs)))
            terminals |= {s for s in rhs if s not in grammar}
    for a in terminals:
        add(("loop", a, a), ("loop", ""))
    add(("loop", "", "$"), ("acc", ""))
    return {"delta": delta, "start": "q0", "accept": {"acc"}}
```
Pushing the whole right side as one string puts its first symbol on top, so the leftmost symbol of
the sentential form is always the next to be expanded or matched: the PDA follows a leftmost
derivation. The number of transitions is the number of rules plus the number of terminals plus two,
so the PDA is about as large as the grammar.
:::
:::

:::exercise [hard] A Turing machine for palindromes
Using the simulator `run_tm` from section 6 (in the starter), write the transition table `pal_tm`
of a Turing machine that decides the palindromes over $\{a, b\}$ (of any length). Strategy: erase
the first symbol, remember it in the state, run to the right end, check and erase the last symbol,
run back, repeat.

```python starter
def run_tm(tm, w, max_steps=100_000):
    tape = dict(enumerate(w))
    head, q = 0, tm["start"]
    for _ in range(max_steps):
        if q in ("accept", "reject"):
            return q == "accept"
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]:
            return False
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write
        head = max(0, head + (1 if move == "R" else -1))
    return None

pal_tm = {"start": "q0", "delta": {}}
```

```python tests
from itertools import product
for n in range(9):
    for t in product("ab", repeat=n):
        w = "".join(t)
        assert run_tm(pal_tm, w) == (w == w[::-1]), f"wrong on {w!r}"
```

:::hint
States: `q0` (at the left end), `ra` and `rb` (running right, remembering `a` or `b`), `ca` and `cb`
(at the last symbol, checking it), and `back` (running left). The ends are marked by blanks `_`,
because you erase each symbol you have checked.
:::

:::solution
```python
def run_tm(tm, w, max_steps=100_000):
    tape = dict(enumerate(w))
    head, q = 0, tm["start"]
    for _ in range(max_steps):
        if q in ("accept", "reject"):
            return q == "accept"
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]:
            return False
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write
        head = max(0, head + (1 if move == "R" else -1))
    return None

delta = {
    ("q0", "_"): ("accept", "_", "R"),      # nothing left: palindrome
    ("q0", "a"): ("ra", "_", "R"),          # erase first symbol, remember it
    ("q0", "b"): ("rb", "_", "R"),
}
for x in "ab":
    for s in "ab":
        delta[("r" + x, s)] = ("r" + x, s, "R")      # run to the right end
    delta[("r" + x, "_")] = ("c" + x, "_", "L")      # step back onto the last symbol
    delta[("c" + x, x)] = ("back", "_", "L")         # matches: erase it
    delta[("c" + x, "_")] = ("accept", "_", "R")     # the remembered symbol was the middle one
    delta[("c" + x, "b" if x == "a" else "a")] = ("reject", "_", "R")
for s in "ab":
    delta[("back", s)] = ("back", s, "L")            # run back to the left end
delta[("back", "_")] = ("q0", "_", "R")
pal_tm = {"start": "q0", "delta": delta}
```
Each round erases one symbol from each end, so after at most $|w|/2 + 1$ rounds the tape is blank.
Each round walks across the remaining string twice, so the machine takes $O(|w|^2)$ steps. A
**one-tape** Turing machine needs quadratic time for palindromes (a classical result about crossing
sequences), whereas a PDA reads the string once; the machines differ in what they can do *and* in
how fast they do it, which is the subject of complexity theory in theory-281.
:::
:::

:::summary
- A **PDA** is an NFA with an unbounded **stack**: each move may read a symbol, pop the top and push a string. It accepts if some run reads all the input and ends in an accepting state.
- Simulate a PDA by **breadth-first search over configurations** (state, position, stack), bounding the stack height.
- **Nondeterminism adds power** to PDAs: even palindromes $ww^R$ need a guess of the middle; deterministic PDAs (and LR parsers) handle a smaller class.
- **PDAs and CFGs are equivalent.** A grammar becomes an expand-and-match PDA (a top-down parser); a PDA becomes a grammar with variables $A_{pq}$.
- The **pumping lemma for CFLs** ($s = uvxyz$, $|vy| \ge 1$, $|vxy| \le p$) proves $a^nb^nc^n$ is not context-free. CFLs are closed under union, concatenation, star and intersection with regular languages, but **not** under intersection or complement.
- A **Turing machine** replaces the stack by a read-write tape and can decide $a^nb^nc^n$; the machines of this module are the first levels of the **Chomsky hierarchy**, continued in theory-281.
:::
