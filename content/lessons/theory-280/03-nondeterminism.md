---
title: "Nondeterminism"
minutes: 90
objectives:
  - "Define an NFA with $\\varepsilon$-transitions and decide acceptance by tracking the set of possible states"
  - "Convert any NFA into an equivalent DFA with the subset construction, and prove the conversion correct"
  - "Prove that the subset construction's exponential blow-up cannot be avoided in general"
  - "Build NFAs for union, concatenation and Kleene star, and so prove the regular languages closed under them"
---

Try designing a DFA for the binary strings whose **third symbol from the end** is a `1`. The
trouble is that you never know which symbol is the third from the end until the input stops,
so the machine has to remember the last three symbols at all times: $2^3 = 8$ states. For the
tenth symbol from the end it needs 1,024 states. Yet a person would describe the language in
one sentence: "at some point, *guess* that this `1` is the one, then check that exactly two
more symbols follow". A machine that is allowed to guess needs only four states. This lesson
makes guessing precise, shows that guessing never lets a finite automaton recognise anything
new, and shows that it can nonetheless save an exponential number of states.

## Machines that may guess

A **nondeterministic finite automaton** may have zero, one or several transitions from a
state on the same symbol, and may also move without reading anything.

:::definition Nondeterministic finite automaton
An **NFA** is a 5-tuple $N = (Q, \Sigma, \delta, q_0, F)$ like a DFA, except that the transition
function is

$$
\delta : Q \times \Sigma_\varepsilon \to \mathcal{P}(Q), \qquad \Sigma_\varepsilon = \Sigma \cup \{\varepsilon\},
$$

where $\mathcal{P}(Q)$ is the set of all subsets of $Q$. A transition labelled $\varepsilon$
(an **$\varepsilon$-transition**) is taken without reading a symbol. $N$ **accepts** $w$ if
there is **at least one** way to follow transitions from $q_0$, reading all of $w$, that ends
in a state of $F$.
:::

So an NFA accepts when *some* sequence of choices leads to acceptance; choices that get stuck
(no transition available) or end outside $F$ simply die. You can picture the NFA as a lucky
guesser that always makes the right choice if one exists, or as a machine that explores all
choices in parallel.

Here is the four-state NFA for "third symbol from the end is 1":

```text
       0,1
      +---+
      |   v      1          0,1          0,1
start --> (A) --------> (B) -------> (C) -------> ((D))
```

In state $A$ it loops, reading the input, until it guesses "this 1 is third from the end"
and moves to $B$; it then must read exactly two more symbols. If it guessed too early it
reaches $D$ with input left over and gets stuck (no transitions leave $D$); if it guessed too
late or never, it never reaches $D$. The string is accepted precisely when the right guess
exists.

## Simulating an NFA: sets of states

You do not need luck to simulate an NFA. Keep the **set** of all states the NFA could be in
after reading the input so far. Two operations do all the work.

:::definition $\varepsilon$-closure
The **$\varepsilon$-closure** $E(S)$ of a set of states $S$ is the set of states reachable from
some state of $S$ by following zero or more $\varepsilon$-transitions.
:::

Then define the set of states reachable on a string, by recursion:

$$
\hat\delta(\varepsilon) = E(\{q_0\}), \qquad
\hat\delta(wc) = E\Big(\bigcup_{p \in \hat\delta(w)} \delta(p, c)\Big).
$$

$N$ accepts $w$ exactly when $\hat\delta(w) \cap F \ne \emptyset$. In Python an NFA uses the same
dictionary format as a DFA, except that `delta` maps `(state, symbol)` to a **set** of states,
missing keys mean the empty set, and the symbol `""` stands for $\varepsilon$:

```python run
def eps_closure(nfa, S):
    closure, stack = set(S), list(S)
    while stack:                                   # depth-first search on eps-edges
        q = stack.pop()
        for r in nfa["delta"].get((q, ""), set()):
            if r not in closure:
                closure.add(r)
                stack.append(r)
    return closure

def nfa_accepts(nfa, w, trace=False):
    current = eps_closure(nfa, {nfa["start"]})
    for c in w:
        moved = set()
        for q in current:
            moved |= nfa["delta"].get((q, c), set())
        current = eps_closure(nfa, moved)
        if trace:
            print(f"  after {c!r}: {sorted(current)}")
    return bool(current & nfa["accept"])

third_last = {
    "states": {"A", "B", "C", "D"}, "alphabet": {"0", "1"},
    "delta": {("A", "0"): {"A"}, ("A", "1"): {"A", "B"},
              ("B", "0"): {"C"}, ("B", "1"): {"C"},
              ("C", "0"): {"D"}, ("C", "1"): {"D"}},
    "start": "A", "accept": {"D"},
}
print("10110:", nfa_accepts(third_last, "10110", trace=True))
print("10011:", nfa_accepts(third_last, "10011"))
```

On `10110` the set grows as `1`s give new guesses, and the final set contains $D$ because the
`1` in position 3 is the third from the end. Each step costs at most $|Q|$ set operations, so
the simulation runs in time $O(|w| \cdot |Q|^2)$: slower per symbol than a DFA, but never
exponential. (The proof that it is right is the lemma in the next section.)

## The subset construction

The simulation already shows the idea: the set of possible states is itself a finite piece of
information. There are only $2^{|Q|}$ subsets of $Q$, so a DFA can use the subsets as its states.

:::theorem Subset construction (Rabin and Scott, 1959)
For every NFA $N = (Q, \Sigma, \delta, q_0, F)$ there is a DFA $D$ with at most $2^{|Q|}$ states
such that $L(D) = L(N)$. Consequently a language is regular if and only if some NFA accepts it.
:::

:::proof
Define $D = (\mathcal{P}(Q), \Sigma, \delta_D, S_0, F_D)$ by

* $S_0 = E(\{q_0\})$,
* $\delta_D(S, c) = E\big(\bigcup_{p \in S} \delta(p, c)\big)$ for each set $S \subseteq Q$ and symbol $c$,
* $F_D = \{\, S \subseteq Q : S \cap F \ne \emptyset \,\}$.

$\delta_D$ is a genuine function (each $S$ and $c$ give exactly one set), so $D$ is a DFA.

**Claim:** $\hat\delta_D(S_0, w) = \hat\delta(w)$ for every string $w$, where the right side is
the set of NFA states reachable on $w$. By induction on $|w|$: for $w = \varepsilon$ both are
$E(\{q_0\})$. If the claim holds for $w$, then

$$
\hat\delta_D(S_0, wc) = \delta_D\big(\hat\delta_D(S_0, w), c\big) = \delta_D\big(\hat\delta(w), c\big)
= E\Big(\bigcup_{p \in \hat\delta(w)} \delta(p,c)\Big) = \hat\delta(wc).
$$

So $D$ accepts $w$ $\iff$ $\hat\delta(w) \in F_D$ $\iff$ $\hat\delta(w) \cap F \ne \emptyset$
$\iff$ $N$ accepts $w$.

It remains to check that $\hat\delta(w)$ really is the set of states the NFA can be in after
reading $w$ along *some* path. This is another induction on $|w|$: a path reading $wc$ is a path
reading $w$, then one $c$-transition from the state it reached, then any number of
$\varepsilon$-moves, which is exactly the recursive formula. Finally, every DFA is an NFA (with
singleton sets), so NFAs accept exactly the regular languages. $\blacksquare$
:::

In practice you build only the subsets reachable from $S_0$, with a breadth-first search much
like the product construction. Python's `frozenset` is a hashable set, so it can be a DFA state:

```python run
from collections import deque

def eps_closure(nfa, S):
    closure, stack = set(S), list(S)
    while stack:
        q = stack.pop()
        for r in nfa["delta"].get((q, ""), set()):
            if r not in closure:
                closure.add(r); stack.append(r)
    return frozenset(closure)

def subset_construction(nfa):
    sigma = sorted(nfa["alphabet"])
    start = eps_closure(nfa, {nfa["start"]})
    delta, seen, todo = {}, {start}, deque([start])
    while todo:
        S = todo.popleft()
        for c in sigma:
            moved = set()
            for q in S:
                moved |= nfa["delta"].get((q, c), set())
            T = eps_closure(nfa, moved)
            delta[(S, c)] = T
            if T not in seen:
                seen.add(T); todo.append(T)
    return {"states": seen, "alphabet": set(sigma), "delta": delta, "start": start,
            "accept": {S for S in seen if S & nfa["accept"]}}

third_last = {
    "states": {"A", "B", "C", "D"}, "alphabet": {"0", "1"},
    "delta": {("A", "0"): {"A"}, ("A", "1"): {"A", "B"},
              ("B", "0"): {"C"}, ("B", "1"): {"C"},
              ("C", "0"): {"D"}, ("C", "1"): {"D"}},
    "start": "A", "accept": {"D"},
}
dfa = subset_construction(third_last)
print("DFA states:", len(dfa["states"]))
for S in sorted(dfa["states"], key=lambda S: (len(S), sorted(S))):
    print("  ", "{" + ",".join(sorted(S)) + "}", "accepting" if S in dfa["accept"] else "")
```

Every reachable subset contains $A$ (the NFA can always keep waiting) and records which of
$B, C, D$ are "live guesses": that is exactly a record of the last three symbols. The empty set,
when it is reachable, is a perfectly good DFA state: it is the dead state.

:::example Subset construction by hand
**Problem.** Convert this NFA over $\{a, b\}$, with an $\varepsilon$-transition, to a DFA.
States $1, 2, 3$; start $1$; accept $\{3\}$; transitions
$1 \xrightarrow{\varepsilon} 2$, $1 \xrightarrow{a} 3$, $2 \xrightarrow{a} 1$, $3 \xrightarrow{a} 2$,
$3 \xrightarrow{b} 2$, $3 \xrightarrow{b} 3$.

**Plan.** Start from $E(\{1\})$ and compute $\delta_D$ for each new subset on $a$ and $b$.

**Solution.**

1. $S_0 = E(\{1\}) = \{1, 2\}$.
2. From $\{1,2\}$ on $a$: $\delta(1,a) \cup \delta(2,a) = \{3\} \cup \{1\} = \{1,3\}$, closure $\{1,2,3\}$.
   On $b$: nothing, so $\emptyset$.
3. From $\{1,2,3\}$ on $a$: $\{3\} \cup \{1\} \cup \{2\} = \{1,2,3\}$, closure $\{1,2,3\}$.
   On $b$: $\delta(3,b) = \{2,3\}$, closure $\{2,3\}$.
4. From $\{2,3\}$ on $a$: $\{1\} \cup \{2\} = \{1,2\}$, closure $\{1,2\}$. On $b$: $\{2,3\}$.
5. From $\emptyset$: $\emptyset$ on both symbols (the dead state).
6. Accepting subsets are those containing 3: $\{1,2,3\}$ and $\{2,3\}$.

The DFA has 4 states, out of the $2^3 = 8$ possible subsets.

**Check.**

```python run
def eps_closure(nfa, S):
    closure, stack = set(S), list(S)
    while stack:
        q = stack.pop()
        for r in nfa["delta"].get((q, ""), set()):
            if r not in closure:
                closure.add(r); stack.append(r)
    return frozenset(closure)

nfa = {"states": {1, 2, 3}, "alphabet": {"a", "b"},
       "delta": {(1, ""): {2}, (1, "a"): {3}, (2, "a"): {1},
                 (3, "a"): {2}, (3, "b"): {2, 3}},
       "start": 1, "accept": {3}}

S0 = eps_closure(nfa, {1})
seen, todo = [S0], [S0]
while todo:
    S = todo.pop(0)
    for c in "ab":
        T = eps_closure(nfa, set().union(*[nfa["delta"].get((q, c), set()) for q in S]))
        print(f"{set(S) or '{}'} --{c}--> {set(T) or '{}'}")
        if T not in seen:
            seen.append(T); todo.append(T)
print("number of DFA states:", len(seen))
```

The program prints the same eight transitions as the hand calculation.
:::

## The blow-up is unavoidable

Is the $2^{|Q|}$ bound just a weakness of the construction? No: some languages really do need
exponentially more states without guessing.

:::theorem
Let $L_k = \{\, w \in \{0,1\}^* : \text{the } k\text{-th symbol from the end of } w \text{ is } 1 \,\}$.
Some NFA with $k + 1$ states accepts $L_k$, but every DFA accepting $L_k$ has at least $2^k$ states.
:::

:::proof
The NFA is the one from section 1 with a chain of $k$ states after the loop.

For the lower bound, let $M$ be any DFA for $L_k$. Take two **different** strings
$x, y \in \{0,1\}^k$. They differ in some position $i$ (counting from the left, $1 \le i \le k$);
say $x_i = 1$ and $y_i = 0$. Let $z = 0^{i-1}$. In $xz$ the $k$-th symbol from the end is
the symbol in position $(k + i - 1) - k + 1 = i$, namely $x_i = 1$, so $xz \in L_k$; likewise
$yz \notin L_k$. If $x$ and $y$ led $M$ to the same state, then $xz$ and $yz$ would also end in
the same state, and $M$ would accept both or neither. So the $2^k$ strings of length $k$ lead
to $2^k$ different states. $\blacksquare$
:::

```python run
from collections import deque

def eps_closure(nfa, S):
    return frozenset(S)            # this NFA has no epsilon moves

def subset_size(nfa):
    sigma = sorted(nfa["alphabet"])
    start = eps_closure(nfa, {nfa["start"]})
    seen, todo = {start}, deque([start])
    while todo:
        S = todo.popleft()
        for c in sigma:
            T = eps_closure(nfa, set().union(*[nfa["delta"].get((q, c), set()) for q in S]))
            if T not in seen:
                seen.add(T); todo.append(T)
    return len(seen)

def kth_from_last(k):
    delta = {(0, "0"): {0}, (0, "1"): {0, 1}}
    for i in range(1, k):
        delta[(i, "0")] = {i + 1}
        delta[(i, "1")] = {i + 1}
    return {"states": set(range(k + 1)), "alphabet": {"0", "1"}, "delta": delta,
            "start": 0, "accept": {k}}

for k in range(1, 13):
    print(f"k = {k:2}: NFA states = {k + 1:2}, subset-construction DFA states = {subset_size(kth_from_last(k))}")
```

The subset construction produces exactly $2^k$ states, which the theorem says is optimal. This
gap is why regex engines and lexer generators think hard about when to determinise: a
20-character pattern can turn into a million-state DFA.

## Closure under union, concatenation and star

NFAs make three closure proofs almost pictorial, because $\varepsilon$-transitions let you glue
machines together. Let $N_1, N_2$ be NFAs with disjoint state sets.

```text
UNION:          (new) --eps--> [ start of N1 ... ]
                (new) --eps--> [ start of N2 ... ]

CONCATENATION:  [ N1 ... each accepting state of N1 ] --eps--> [ start of N2 ... accepting states of N2 ]

STAR:                            +------------- eps -------------+
                                 v                               |
                ((new)) --eps--> [ start of N1 ... each accepting state of N1 ]
```

* **Union** $L_1 \cup L_2$: a new start state with $\varepsilon$-transitions to both old
  starts. The machine guesses which language the input is in.
* **Concatenation** $L_1 L_2$: $\varepsilon$-transitions from every accepting state of $N_1$ to
  the start of $N_2$; only $N_2$'s accepting states accept. The machine guesses where the first
  part ends.
* **Star** $L_1^*$: a **new** start state, which is accepting (for $\varepsilon$) and has an
  $\varepsilon$-transition to the old start; plus $\varepsilon$-transitions from every
  accepting state of $N_1$ back to the old start. The machine guesses where each piece ends.

:::theorem
The regular languages are closed under union, concatenation and Kleene star.
:::

:::proof
For star (the other two are similar and shorter). Let $N$ be the star machine built from $N_1$.
($\supseteq$) If $w = w_1 \cdots w_m$ with each $w_i \in L(N_1)$, then $N$ accepts $w$: for
$m = 0$ it stays in the new accepting start state; otherwise it moves by $\varepsilon$ to
$N_1$'s start, runs $N_1$ on $w_1$ to an accepting state, jumps back by $\varepsilon$, runs
$w_2$, and so on, ending in an accepting state of $N_1$ after $w_m$.
($\subseteq$) Take an accepting path of $N$ on $w$. If it never leaves the new start, $w = \varepsilon$.
Otherwise cut the path at each use of a "back" $\varepsilon$-transition. Each piece starts at
$N_1$'s start state, follows only $N_1$'s transitions and ends in an accepting state of $N_1$,
so the symbols it reads form a string of $L(N_1)$. Hence $w \in L(N_1)^*$. $\blacksquare$
:::

```python run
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

def tag(nfa, t):
    """Rename every state q to (t, q) so two machines share no states."""
    return {"states": {(t, q) for q in nfa["states"]}, "alphabet": set(nfa["alphabet"]),
            "delta": {((t, q), c): {(t, r) for r in R} for (q, c), R in nfa["delta"].items()},
            "start": (t, nfa["start"]), "accept": {(t, q) for q in nfa["accept"]}}

def add(delta, key, targets):
    delta.setdefault(key, set()).update(targets)

def union(n1, n2):
    a, b = tag(n1, 1), tag(n2, 2)
    delta = {**a["delta"], **b["delta"]}
    add(delta, ("new", ""), {a["start"], b["start"]})
    return {"states": a["states"] | b["states"] | {"new"}, "alphabet": a["alphabet"] | b["alphabet"],
            "delta": delta, "start": "new", "accept": a["accept"] | b["accept"]}

def concat(n1, n2):
    a, b = tag(n1, 1), tag(n2, 2)
    delta = {**a["delta"], **b["delta"]}
    for f in a["accept"]:
        add(delta, (f, ""), {b["start"]})
    return {"states": a["states"] | b["states"], "alphabet": a["alphabet"] | b["alphabet"],
            "delta": delta, "start": a["start"], "accept": set(b["accept"])}

def star(n1):
    a = tag(n1, 1)
    delta = dict(a["delta"])
    add(delta, ("new", ""), {a["start"]})
    for f in a["accept"]:
        add(delta, (f, ""), {a["start"]})
    return {"states": a["states"] | {"new"}, "alphabet": a["alphabet"], "delta": delta,
            "start": "new", "accept": a["accept"] | {"new"}}

def literal(s):
    """An NFA accepting exactly the one string s."""
    return {"states": set(range(len(s) + 1)), "alphabet": set(s),
            "delta": {(i, c): {i + 1} for i, c in enumerate(s)}, "start": 0, "accept": {len(s)}}

# (ab | b)* a : any sequence of 'ab' and 'b' pieces, then an 'a'
m = concat(star(union(literal("ab"), literal("b"))), literal("a"))
for w in ["a", "aba", "bba", "abbaba", "aa", "ab", ""]:
    print(f"{w!r:9} {nfa_accepts(m, w)}")
```

:::example Why the star needs a new start state
**Problem.** A tempting shortcut for star is: make $N_1$'s old start state accepting and add
$\varepsilon$-transitions from accepting states back to it, with no new state. Show that this
can accept strings not in $L_1^*$.

**Plan.** Find an $N_1$ whose start state has an incoming transition, so that "accepting the
start state" also accepts some paths that return to it mid-string.

**Solution.**

1. Let $N_1$ have states $s, t$, start $s$, accepting $\{t\}$, with $s \xrightarrow{a} t$ and
   $s \xrightarrow{b} s$. Then $L_1 = b^* a$ (some $b$s then one $a$).
2. $L_1^*$ consists of strings that are empty or end in $a$: every piece ends in $a$.
3. The shortcut makes $s$ accepting. Then the string $b$ is accepted: start in $s$, read $b$,
   stay in $s$, which is now accepting.
4. But $b$ does not end in $a$ and is non-empty, so $b \notin L_1^*$. The shortcut is wrong.

**Check.** With a fresh start state, reading $b$ from the new start is impossible (it has only
an $\varepsilon$-move to $s$, and after reading $b$ we are in $s$, which stays non-accepting).
The new state carries the "accept $\varepsilon$" duty without letting other paths borrow it.
:::

:::warning Common mistakes
1. **Thinking an NFA needs every branch to accept.** One accepting branch is enough; dead or
   rejecting branches do not matter.
2. **Forgetting $\varepsilon$-closure at the start.** The start set is $E(\{q_0\})$, not
   $\{q_0\}$. Missing it rejects strings like $\varepsilon$ when acceptance is one
   $\varepsilon$-move away.
3. **Forgetting the closure after each symbol.** Take the closure *after* every move, or states
   reached by a symbol followed by $\varepsilon$-moves go missing.
4. **Dropping the empty set.** In the subset construction $\emptyset$ is a real (dead) state;
   without it the DFA's transition function is not total.
5. **The star shortcut.** Making the old start state accepting can add wrong strings (worked
   example 2). Use a new start state.
6. **Assuming nondeterminism adds power.** For finite automata it adds convenience and
   succinctness, never new languages. (For pushdown automata in lesson 7 it does add power.)
:::

:::quiz Quick check
- q: "An NFA reads a string and ends with the set of possible states $\\{q_2, q_5\\}$. Only $q_5$ is accepting. Does it accept?"
  options: ["Yes", "No, because $q_2$ rejects", "Only if $q_2$ has an epsilon-move to $q_5$", "It depends on the order of the branches"]
  answer: A
  solution: |
    1. An NFA accepts if at least one possible run ends in an accepting state.
    2. $q_5$ is in the final set and is accepting, so some run accepts: **yes**.
    3. B uses the wrong ("all branches") rule; C is irrelevant because the set is already closed under epsilon-moves; D is wrong because acceptance depends only on the set, not on any order.
- q: "An NFA has 5 states. What is the largest number of states the subset construction can produce?"
  options: ["5", "10", "25", "32"]
  answer: D
  solution: |
    1. The DFA's states are subsets of the 5 NFA states.
    2. A 5-element set has $2^5 = 32$ subsets, including the empty set.
    3. So at most **32**; only the reachable ones are built, so often fewer.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["Every DFA is also an NFA", "Some regular language has an NFA exponentially smaller than any DFA for it", "Some language accepted by an NFA is not regular", "The empty set can be a state of the subset-construction DFA"]
  answer: [A, B, D]
  solution: |
    1. A DFA's transitions can be written as singleton sets, with no epsilon-moves: A is true.
    2. The language "k-th symbol from the end is 1" has a $(k+1)$-state NFA but needs $2^k$ DFA states: B is true.
    3. The subset construction turns every NFA into a DFA, so NFA languages are exactly the regular ones: C is false.
    4. If some input kills every branch, the reachable set is empty, the dead state: D is true.
- q: "In the union construction, the new start state has epsilon-transitions to the two old start states. What does it guess?"
  options: ["Which of the two languages the input belongs to", "Where the input splits into two pieces", "How many pieces the input has", "Nothing; it is deterministic"]
  answer: A
  solution: |
    1. After the first epsilon-move the machine runs only $N_1$ or only $N_2$ on the whole input.
    2. So the choice is which language to check: A.
    3. B describes concatenation and C describes star; D is wrong because two epsilon-moves from one state are a genuine choice.
:::

## Exercises

:::exercise [easy] Epsilon-closure
Write `eps_closure(nfa, S)` returning the set of states reachable from the set `S` using zero or
more $\varepsilon$-transitions (key symbol `""`). Beware of $\varepsilon$-cycles.

```python starter
def eps_closure(nfa, S):
    # your code here
    pass
```

```python tests
n = {"delta": {(1, ""): {2}, (2, ""): {3, 1}, (3, "a"): {4}, (4, ""): {5}}}
assert eps_closure(n, {1}) == {1, 2, 3}, "follow chains and survive the 1-2 cycle"
assert eps_closure(n, {4}) == {4, 5}
assert eps_closure(n, set()) == set()
assert eps_closure(n, {3}) == {3}, "a symbol edge is not an epsilon edge"
```

:::solution
```python
def eps_closure(nfa, S):
    closure, stack = set(S), list(S)
    while stack:
        q = stack.pop()
        for r in nfa["delta"].get((q, ""), set()):
            if r not in closure:
                closure.add(r)
                stack.append(r)
    return closure
```
This is graph search on the $\varepsilon$-edges. The `if r not in closure` test is what makes
cycles harmless: each state is pushed at most once, so the search takes time proportional to
the number of $\varepsilon$-edges. Starting the closure with `S` itself covers "zero moves".
:::
:::

:::exercise [easy] Ends in abb
Build an NFA over $\{a, b\}$ with at most 4 states, no $\varepsilon$-transitions, accepting
exactly the strings that end in `abb`.

```python starter
def nfa_accepts(nfa, w):
    cur = {nfa["start"]}
    for c in w:
        cur = set().union(*[nfa["delta"].get((q, c), set()) for q in cur])
    return bool(cur & nfa["accept"])

ends_abb = {"states": set(), "alphabet": {"a", "b"}, "delta": {}, "start": None, "accept": set()}
```

```python tests
from itertools import product
assert len(ends_abb["states"]) <= 4
for n in range(10):
    for t in product("ab", repeat=n):
        w = "".join(t)
        assert nfa_accepts(ends_abb, w) == w.endswith("abb"), f"wrong on {w!r}"
```

:::solution
```python
def nfa_accepts(nfa, w):
    cur = {nfa["start"]}
    for c in w:
        cur = set().union(*[nfa["delta"].get((q, c), set()) for q in cur])
    return bool(cur & nfa["accept"])

ends_abb = {"states": {0, 1, 2, 3}, "alphabet": {"a", "b"},
            "delta": {(0, "a"): {0, 1}, (0, "b"): {0},
                      (1, "b"): {2}, (2, "b"): {3}},
            "start": 0, "accept": {3}}
```
State 0 reads any prefix; on an $a$ it may guess "this is the start of the final `abb`" and move
to 1, then it must read exactly `bb`. State 3 has no outgoing transitions, so a premature guess
dies. Compare the DFA, which must track the longest suffix matching a prefix of `abb`: the NFA
needs no such bookkeeping.
:::
:::

:::exercise [medium] Simulate with epsilon-moves
Write `nfa_accepts(nfa, w)` for NFAs that may have $\varepsilon$-transitions. Use the set-of-states
method.

```python starter
def nfa_accepts(nfa, w):
    # your code here
    pass
```

```python tests
# (a|b)* followed by optional 'c': built with epsilon-moves
n = {"states": {0, 1, 2, 3}, "alphabet": {"a", "b", "c"},
     "delta": {(0, ""): {1, 2}, (1, "a"): {0}, (1, "b"): {0}, (2, ""): {3}, (2, "c"): {3}},
     "start": 0, "accept": {3}}
for w, ok in [("", True), ("ab", True), ("abc", True), ("c", True), ("cc", False), ("ca", False)]:
    assert nfa_accepts(n, w) == ok, f"wrong on {w!r}"
```

:::hint
Close the start set first, and close again after every symbol.
:::

:::solution
```python
def nfa_accepts(nfa, w):
    def close(S):
        S, stack = set(S), list(S)
        while stack:
            q = stack.pop()
            for r in nfa["delta"].get((q, ""), set()):
                if r not in S:
                    S.add(r); stack.append(r)
        return S
    cur = close({nfa["start"]})
    for c in w:
        moved = set()
        for q in cur:
            moved |= nfa["delta"].get((q, c), set())
        cur = close(moved)
    return bool(cur & nfa["accept"])
```
This is the recursive definition of $\hat\delta$ turned into a loop. In the test machine the empty
string is accepted only through the chain $0 \to 2 \to 3$ of $\varepsilon$-moves, which the
initial closure finds.
:::
:::

:::exercise [medium] Your own subset construction
Write `determinise(nfa)` returning a DFA (dictionary format of lesson 2, total transition
function) accepting the same language. Build only reachable subsets, and support
$\varepsilon$-moves.

```python starter
def determinise(nfa):
    # your code here
    pass
```

```python tests
from itertools import product
def run_dfa(d, w):
    q = d["start"]
    for c in w:
        q = d["delta"][(q, c)]
    return q in d["accept"]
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
n = {"states": {1, 2, 3}, "alphabet": {"a", "b"},
     "delta": {(1, ""): {2}, (1, "a"): {3}, (2, "a"): {1}, (3, "a"): {2}, (3, "b"): {2, 3}},
     "start": 1, "accept": {3}}
d = determinise(n)
assert len(d["states"]) == 4, "4 reachable subsets, as in the worked example"
for k in range(9):
    for t in product("ab", repeat=k):
        w = "".join(t)
        assert run_dfa(d, w) == nfa_accepts(n, w), f"disagree on {w!r}"
```

:::hint
Represent each DFA state as a `frozenset`. Use a queue of subsets still to process, and a set of
subsets already seen.
:::

:::solution
```python
from collections import deque

def determinise(nfa):
    def close(S):
        S, stack = set(S), list(S)
        while stack:
            for r in nfa["delta"].get((stack.pop(), ""), set()):
                if r not in S:
                    S.add(r); stack.append(r)
        return frozenset(S)
    sigma = sorted(nfa["alphabet"])
    start = close({nfa["start"]})
    delta, seen, todo = {}, {start}, deque([start])
    while todo:
        S = todo.popleft()
        for c in sigma:
            T = close(set().union(*[nfa["delta"].get((q, c), set()) for q in S]))
            delta[(S, c)] = T
            if T not in seen:
                seen.add(T); todo.append(T)
    return {"states": seen, "alphabet": set(sigma), "delta": delta, "start": start,
            "accept": {S for S in seen if S & nfa["accept"]}}
```
Every subset that enters the queue gets a transition on every symbol, including the empty set
if it is reached, so $\delta$ is total. Correctness is the theorem of section 3: the DFA state
after $w$ is exactly the set of NFA states reachable on $w$.
:::
:::

:::exercise [hard] Closure under reversal
Write `reverse_nfa(nfa)` returning an NFA for $L^R = \{w^R : w \in L\}$, then prove the
construction correct. Your NFA may use a new state named `"new"` (assume no existing state has
that name).

```python starter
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

def reverse_nfa(nfa):
    # your code here
    pass
```

```python tests
from itertools import product
aba = {"states": {0, 1, 2, 3}, "alphabet": {"a", "b"},
       "delta": {(0, "a"): {1}, (0, "b"): {0}, (1, "a"): {1}, (1, "b"): {2},
                 (2, "a"): {3}, (2, "b"): {0}, (3, "a"): {3}, (3, "b"): {3}},
       "start": 0, "accept": {3}}                       # contains 'aba' (a palindrome!)
pre = {"states": {0, 1, 2, 3}, "alphabet": {"a", "b"},
       "delta": {(0, "a"): {1}, (1, "b"): {2}, (2, "b"): {3}, (3, "a"): {3}, (3, "b"): {3}},
       "start": 0, "accept": {3}, }                     # starts with 'abb'
for M in (aba, pre):
    R = reverse_nfa(M)
    for k in range(9):
        for t in product("ab", repeat=k):
            w = "".join(t)
            assert nfa_accepts(R, w) == nfa_accepts(M, w[::-1]), f"wrong on {w!r}"
```

:::hint
Reverse every arrow. The old start state becomes the only accepting state. The old machine may
have several accepting states, but you need one start state: make a new one with
$\varepsilon$-transitions to each of them.
:::

:::solution
```python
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

def reverse_nfa(nfa):
    delta = {}
    for (q, c), targets in nfa["delta"].items():
        for r in targets:
            delta.setdefault((r, c), set()).add(q)      # arrow q -c-> r becomes r -c-> q
    delta.setdefault(("new", ""), set()).update(nfa["accept"])
    return {"states": set(nfa["states"]) | {"new"}, "alphabet": set(nfa["alphabet"]),
            "delta": delta, "start": "new", "accept": {nfa["start"]}}
```
**Proof.** A path in $N$ labelled $c_1 c_2 \cdots c_n$ (with $\varepsilon$s allowed) from $q_0$ to
some $f \in F$ becomes, read backwards in $N^R$, a path labelled $c_n \cdots c_1$ from $f$ to $q_0$,
because every arrow was reversed; and conversely. So $N$ has an accepting path on $w$ iff
$N^R$ has a path on $w^R$ from some $f \in F$ to $q_0$. Prefixing the $\varepsilon$-move from
`new` to $f$, this happens iff $N^R$ accepts $w^R$. Hence $L(N^R) = L(N)^R$ and the regular
languages are closed under reversal. Note that reversing a DFA usually gives an NFA (several
arrows into one state become several arrows out), which is one reason NFAs are so convenient
in proofs.
:::
:::

:::exercise [hard] Delete one symbol
For a language $L$ over $\Sigma$, let
$\operatorname{drop}(L) = \{\, xy : xcy \in L \text{ for some } c \in \Sigma \,\}$, the strings
obtained by deleting exactly one symbol from a string of $L$. Given a DFA for $L$ (lesson 2
format), write `drop_nfa(dfa)` returning an NFA for $\operatorname{drop}(L)$. Explain why it is
correct.

```python starter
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

def drop_nfa(dfa):
    # your code here
    pass
```

```python tests
from itertools import product
div3 = {"states": {0, 1, 2}, "alphabet": {"0", "1"},
        "delta": {(r, c): (2 * r + int(c)) % 3 for r in range(3) for c in "01"},
        "start": 0, "accept": {0}}
def in_div3(w):
    return (int(w, 2) if w else 0) % 3 == 0
N = drop_nfa(div3)
for k in range(9):
    for t in product("01", repeat=k):
        w = "".join(t)
        expected = any(in_div3(w[:i] + c + w[i:]) for i in range(len(w) + 1) for c in "01")
        assert nfa_accepts(N, w) == expected, f"wrong on {w!r}"
```

:::hint
Use states $(q, 0)$ ("no symbol deleted yet") and $(q, 1)$ ("already deleted one"). The deleted
symbol is never read, so it is an $\varepsilon$-move that pretends to read it.
:::

:::solution
```python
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

def drop_nfa(dfa):
    sigma = dfa["alphabet"]
    delta = {}
    for q in dfa["states"]:
        for c in sigma:
            r = dfa["delta"][(q, c)]
            delta.setdefault(((q, 0), c), set()).add((r, 0))   # read normally
            delta.setdefault(((q, 1), c), set()).add((r, 1))
            delta.setdefault(((q, 0), ""), set()).add((r, 1))  # guess: c is the deleted symbol
    return {"states": {(q, b) for q in dfa["states"] for b in (0, 1)}, "alphabet": set(sigma),
            "delta": delta, "start": (dfa["start"], 0),
            "accept": {(q, 1) for q in dfa["accept"]}}
```
An accepting run on $xy$ must use exactly one $\varepsilon$-move (the only way from layer 0 to
layer 1, and only layer 1 accepts). If it reads $x$ in layer 0, then jumps from $(p,0)$ to
$(\delta(p,c), 1)$, then reads $y$, the DFA's run on $xcy$ goes through exactly the same states
$p = \hat\delta(q_0, x)$, then $\delta(p, c)$, then $\hat\delta(\delta(p,c), y) \in F$. So
$xcy \in L$. Conversely any such $x, c, y$ gives this run. The NFA guesses *where* the deleted
symbol was and *what* it was, two guesses that a DFA would have to track for every possibility
at once, which is what its subset construction does.
:::
:::

:::summary
- An **NFA** may have several transitions on a symbol, none, or **$\varepsilon$-transitions**; it accepts if **some** run ends in an accepting state.
- Simulate an NFA by tracking the **set** of possible states, taking the **$\varepsilon$-closure** at the start and after each symbol.
- The **subset construction** turns an NFA with $n$ states into a DFA with at most $2^n$ states (one per reachable subset, $\emptyset$ as dead state). So NFAs accept exactly the **regular** languages.
- The blow-up can be necessary: "the $k$-th symbol from the end is 1" has a $(k+1)$-state NFA but needs $2^k$ DFA states, proved by a distinguishing-suffix argument.
- $\varepsilon$-transitions make the closure proofs for **union**, **concatenation** and **star** easy; the star construction needs a **new** accepting start state.
- Regular languages are also closed under **reversal** (reverse the arrows) and many other operations that a machine can carry out by guessing.
:::
