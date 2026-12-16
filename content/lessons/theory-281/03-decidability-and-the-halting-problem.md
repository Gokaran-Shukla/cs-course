---
title: "Decidability and the halting problem"
minutes: 110
objectives:
  - "Write deciders for questions about finite automata and grammars, such as acceptance, emptiness and equivalence"
  - "Prove that the acceptance problem $A_{\\mathsf{TM}}$ is undecidable by diagonalisation, and that the halting problem is undecidable"
  - "Prove that a language is decidable exactly when it and its complement are both recognisable, and use this to find a language that is not even recognisable"
  - "Use dovetailing to run infinitely many computations fairly, and relate recognisers to enumerators"
---

Imagine a tool built into your editor that looks at any program and its input and tells you, before you
run it, whether it will finish or hang forever. Compilers would warn about every infinite loop; operating
systems would never freeze; half of all debugging would disappear. Such a tool is not merely hard to
build: it is **impossible**, and the proof is short enough to fit on a napkin. This lesson shows which
questions about machines *can* be answered by algorithms (many questions about finite automata and
grammars), proves that the halting question cannot, and then finds a problem so hard that no machine can
even recognise it.

## Problems that algorithms can solve

The questions in this lesson are about machines, so they take encodings as input. We start with automata,
where the news is good.

:::definition Acceptance, emptiness and equivalence problems
$$
\begin{aligned}
A_{\mathsf{DFA}} &= \{\langle B, w \rangle : B \text{ is a DFA that accepts } w\}\\
E_{\mathsf{DFA}} &= \{\langle B \rangle : B \text{ is a DFA with } L(B) = \emptyset\}\\
EQ_{\mathsf{DFA}} &= \{\langle B, C \rangle : B, C \text{ are DFAs with } L(B) = L(C)\}
\end{aligned}
$$
and similarly $A_{\mathsf{CFG}}$, $E_{\mathsf{CFG}}$, $A_{\mathsf{TM}}$, and so on.
:::

:::theorem
$A_{\mathsf{DFA}}$, $E_{\mathsf{DFA}}$ and $EQ_{\mathsf{DFA}}$ are decidable.
:::

:::proof
**$A_{\mathsf{DFA}}$.** On input $\langle B, w \rangle$, simulate $B$ on $w$ (one transition per symbol)
and accept if the final state is accepting. This takes $|w|$ steps, so it always halts.

**$E_{\mathsf{DFA}}$.** $L(B)$ is non-empty exactly when some accepting state can be reached from the start
state. Mark the start state, then repeatedly mark every state with a transition from a marked state, until
no new state is marked (at most $|Q|$ rounds). Accept if no accepting state is marked.

**$EQ_{\mathsf{DFA}}$.** Build the **symmetric difference**
$L(D) = (L(B) \cap \overline{L(C)}) \cup (\overline{L(B)} \cap L(C))$, the strings on which $B$ and $C$
disagree. Regular languages are closed under complement, intersection and union (theory-280), and the
product construction builds $D$ effectively: its states are pairs $(p, q)$, and $(p, q)$ is accepting when
exactly one of $p$, $q$ is. Then $L(B) = L(C)$ if and only if $L(D) = \emptyset$, which the $E_{\mathsf{DFA}}$
decider checks.
:::

These deciders are the reason tools can check regular-expression rules or protocol state machines exhaustively.
The same ideas work for NFAs and regular expressions (convert them to DFAs first). For grammars,
$A_{\mathsf{CFG}}$ is decidable (the CYK algorithm, or try every derivation of length $2|w| - 1$ of a
Chomsky-normal-form grammar), and so is $E_{\mathsf{CFG}}$ (mark variables that can produce terminal
strings). But $EQ_{\mathsf{CFG}}$ is **undecidable**, as is $EQ_{\mathsf{TM}}$: the line between possible
and impossible runs through the middle of familiar territory.

:::example Deciding equivalence of two DFAs
**Problem.** Implement the $EQ_{\mathsf{DFA}}$ decider and use it on two DFAs over $\{0, 1\}$: $B$ accepts
strings with an even number of 1s; $C$ accepts strings whose number of 1s is divisible by 4 **or** has
remainder 2 when divided by 4.

**Plan.** Explore the reachable states of the product automaton by breadth-first search, and report a state
where the two machines disagree, if one is reachable. As a bonus, keep the string that reaches each pair, so a
"no" answer comes with a counterexample.

**Solution.**

1. Start from the pair of start states, with the empty string.
2. For each pair $(p, q)$ taken from the queue: if exactly one of $p$, $q$ is accepting, the DFAs disagree on
   the string that led here.
3. Otherwise, for each symbol, add the successor pair if it is new.
4. If the queue empties, no reachable pair disagrees: the languages are equal.

```python run
from collections import deque

def equivalent(B, C, alphabet="01"):
    start = (B["start"], C["start"])
    seen, queue = {start: ""}, deque([start])
    while queue:
        p, q = queue.popleft()
        if (p in B["accept"]) != (q in C["accept"]):
            return False, seen[(p, q)]            # a shortest string they disagree on
        for a in alphabet:
            nxt = (B["delta"][(p, a)], C["delta"][(q, a)])
            if nxt not in seen:
                seen[nxt] = seen[(p, q)] + a
                queue.append(nxt)
    return True, None

B = {"start": 0, "accept": {0}, "delta": {(s, a): (s + (a == "1")) % 2 for s in range(2) for a in "01"}}
C = {"start": 0, "accept": {0, 2}, "delta": {(s, a): (s + (a == "1")) % 4 for s in range(4) for a in "01"}}
C3 = {"start": 0, "accept": {0}, "delta": {(s, a): (s + (a == "1")) % 3 for s in range(3) for a in "01"}}
print("B vs C: ", equivalent(B, C))
print("B vs C3:", equivalent(B, C3))
```

**Check.** "Divisible by 4 or remainder 2 mod 4" is exactly "even", so $B$ and $C$ are equivalent. The
mod-3 machine disagrees with $B$ already on `11` (two 1s: even, but not divisible by 3), the shortest
counterexample. The search visits at most $|Q_B| \cdot |Q_C|$ pairs, so it always halts.
:::

## The acceptance problem for Turing machines

Now ask the same question about Turing machines:

$$
A_{\mathsf{TM}} = \{\langle M, w \rangle : M \text{ is a TM that accepts } w\}.
$$

The universal machine $U$ of lesson 2 **recognises** $A_{\mathsf{TM}}$: it simulates $M$ on $w$ and accepts if
$M$ does. But it is not a decider: if $M$ loops on $w$, so does $U$. Could a cleverer machine always halt with
the right answer? No.

:::theorem Turing, 1936
$A_{\mathsf{TM}}$ is undecidable.
:::

:::proof
Suppose, for a contradiction, that a TM $H$ decides $A_{\mathsf{TM}}$:

$$
H(\langle M, w \rangle) = \begin{cases} \text{accept} & \text{if } M \text{ accepts } w,\\ \text{reject} & \text{if } M \text{ does not accept } w. \end{cases}
$$

Use $H$ to build a new TM $D$: "On input $\langle M \rangle$, where $M$ is a TM: run $H$ on
$\langle M, \langle M \rangle \rangle$; if $H$ accepts, **reject**; if $H$ rejects, **accept**." Since $H$
always halts, so does $D$, and

$$
D(\langle M \rangle) = \begin{cases} \text{reject} & \text{if } M \text{ accepts } \langle M \rangle,\\ \text{accept} & \text{if } M \text{ does not accept } \langle M \rangle. \end{cases}
$$

Now run $D$ on its own description $\langle D \rangle$. Substituting $M = D$:

$$
D(\langle D \rangle) = \begin{cases} \text{reject} & \text{if } D \text{ accepts } \langle D \rangle,\\ \text{accept} & \text{if } D \text{ does not accept } \langle D \rangle. \end{cases}
$$

Either way $D$ does the opposite of what it does, which is impossible. So $H$ cannot exist.
:::

Why is this called **diagonalisation**? List all Turing machines $M_1, M_2, \ldots$ (there are countably many,
because each has a finite description) and make a table whose entry in row $M_i$, column
$\langle M_j \rangle$ says whether $M_i$ accepts $\langle M_j \rangle$:

```text
           <M1>    <M2>    <M3>    <M4>   ...
   M1     [acc]    rej     acc     rej
   M2      acc    [acc]    acc     acc
   M3      rej     rej    [rej]    rej
   M4      acc     rej     acc    [rej]
   ...
   D       rej     rej     acc     acc    ...   (the opposite of the diagonal)
```

$D$ was built to differ from row $M_i$ in column $\langle M_i \rangle$, the bracketed diagonal entry, for
every $i$. So $D$ is not in the list. But the list contains every TM, and if $H$ existed, $D$ would be a TM.
It is the same argument as Cantor's proof that the real numbers are uncountable, and the same argument you saw
in theory-280 lesson 1 that some languages have no decider. The new ingredient is that the undecidable
language is now a **natural** one, not an artificial diagonal set.

The proof works for any programming language, not just Turing machines. Here it is as a Python experiment:
give it any function `h(f, x)` that claims to predict whether `f(x)` halts, and it builds a program that
proves the claim wrong. (Real looping would freeze the page, so `trouble` returns the marker
`"LOOPS"` where a real program would run `while True: pass`.)

```python run
def make_trouble(h):
    def trouble(x):
        if h(trouble, x):          # h predicts: trouble(x) halts
            return "LOOPS"         # ...so do the opposite: loop forever (here, a marker)
        return "halts"             # h predicts it loops, so halt at once
    return trouble

candidates = {
    "always says halts":   lambda f, x: True,
    "always says loops":   lambda f, x: False,
    "short names halt":    lambda f, x: len(f.__name__) < 8,
    "guess from the code": lambda f, x: "while" not in f.__code__.co_names,
}
for name, h in candidates.items():
    t = make_trouble(h)
    predicted = "halts" if h(t, t) else "LOOPS"
    actual = t(t)
    print(f"{name:20}  predicts {predicted:6} actually {actual:6}  {'WRONG' if predicted != actual else 'right'}")
```

Every candidate is wrong on its own `trouble` program, and so would any other `h` you could write. Note what
this does **not** say: a tool can be right on many programs (linters do warn about some infinite loops), and
it can say "I don't know". What is impossible is a tool that always halts and is always right.

## The halting problem

The problem people usually mean by "the halting problem" asks only whether the machine halts:

$$
\mathit{HALT}_{\mathsf{TM}} = \{\langle M, w \rangle : M \text{ is a TM that halts on input } w\}.
$$

:::theorem
$\mathit{HALT}_{\mathsf{TM}}$ is undecidable.
:::

:::proof
Suppose a TM $R$ decides $\mathit{HALT}_{\mathsf{TM}}$. We build a decider $S$ for $A_{\mathsf{TM}}$, which
is impossible by the previous theorem.

$S$ = "On input $\langle M, w \rangle$:

1. Run $R$ on $\langle M, w \rangle$.
2. If $R$ rejects, $M$ loops on $w$, so it certainly does not accept: **reject**.
3. If $R$ accepts, $M$ halts on $w$, so simulate $M$ on $w$ until it halts (this is now safe). If $M$
   accepted, **accept**; if it rejected, **reject**."

$S$ always halts: stage 1 halts because $R$ is a decider, and stage 3 runs $M$ only when $M$ is known to halt.
And $S$ accepts exactly when $M$ accepts $w$. So $S$ decides $A_{\mathsf{TM}}$, a contradiction.
:::

This proof has a shape you will use again and again: **if I could solve problem X, I could solve problem Y;
Y is known to be unsolvable; so X is unsolvable too.** That is a **reduction** from $Y$ to $X$, and it is the
subject of the next lesson.

:::aside The busy beaver
How long can a small machine run before halting? Let $S(n)$ be the largest number of steps taken by any
$n$-state, 2-symbol Turing machine (on a two-way tape, starting blank) that eventually halts. $S$ is a
perfectly well-defined function, but it is **not computable**: if it were, you could decide halting on a blank
tape by running a machine for $S(n) + 1$ steps. It grows faster than any computable function. Small values
can still be found by hand and by brute force. Here is $n = 2$, checking all $12^4 = 20{,}736$ machines
(each of the 4 table entries chooses a symbol to write, a direction, and one of A, B or halt):

```python run
from itertools import product

options = [(w, m, n) for w in (0, 1) for m in (-1, 1) for n in "ABH"]
best_steps = best_ones = 0
for table in product(options, repeat=4):
    delta = dict(zip([("A", 0), ("A", 1), ("B", 0), ("B", 1)], table))
    tape, head, q, steps = {}, 0, "A", 0
    while q != "H" and steps < 100:
        w, m, q = delta[(q, tape.get(head, 0))]
        tape[head] = w
        head += m
        steps += 1
    if q == "H":
        best_steps = max(best_steps, steps)
        best_ones = max(best_ones, sum(tape.values()))
print("S(2) =", best_steps, "  most 1s left on the tape:", best_ones)
```

The cut-off of 100 steps is safe here only because the answer for 2 states is already known to be 6; in general,
no cut-off can be justified, which is the whole point. The known values are $S(1) = 1$, $S(2) = 6$,
$S(3) = 21$, $S(4) = 107$, and $S(5) = 47{,}176{,}870$, established in 2024 by the bbchallenge collaboration with
a proof checked by the Coq proof assistant. For six states, some machines are known to run longer than a tower
of exponentials, and deciding whether certain of them halt is as hard as open problems in number theory.
:::

## Recognisable, co-recognisable and decidable

A language is **co-Turing-recognisable** if its complement is Turing-recognisable.

:::theorem
A language $L$ is decidable if and only if both $L$ and $\overline{L}$ are Turing-recognisable.
:::

:::proof
($\Rightarrow$) If $M$ decides $L$, then $M$ recognises $L$, and the machine that runs $M$ and swaps accept
with reject recognises (in fact decides) $\overline{L}$.

($\Leftarrow$) Let $M_1$ recognise $L$ and $M_2$ recognise $\overline{L}$. Build $M$ = "On input $w$: run
$M_1$ and $M_2$ on $w$ **in parallel**, one step of each in turn (on two tapes). If $M_1$ accepts, accept; if
$M_2$ accepts, reject." Every $w$ is in $L$ or in $\overline{L}$, so one of the two machines eventually
accepts, and $M$ halts. It accepts exactly when $M_1$ does, that is, when $w \in L$. So $M$ decides $L$.
:::

Running them one after the other would not work: if $M_1$ loops on $w$, you never get to $M_2$. Taking turns
is the essential trick.

:::theorem
$\overline{A_{\mathsf{TM}}}$ is not Turing-recognisable.
:::

:::proof
$A_{\mathsf{TM}}$ is recognisable (by $U$). If $\overline{A_{\mathsf{TM}}}$ were recognisable too, the previous
theorem would make $A_{\mathsf{TM}}$ decidable, contradicting Turing's theorem.
:::

So no machine, however patient, can confirm that $M$ does **not** accept $w$ for every such pair. Every
language falls into exactly one of four classes:

| Class | Examples |
|---|---|
| decidable (recognisable **and** co-recognisable) | $A_{\mathsf{DFA}}$, $EQ_{\mathsf{DFA}}$, $A_{\mathsf{CFG}}$, the primes |
| recognisable but not co-recognisable | $A_{\mathsf{TM}}$, $\mathit{HALT}_{\mathsf{TM}}$ |
| co-recognisable but not recognisable | $\overline{A_{\mathsf{TM}}}$, $\overline{\mathit{HALT}_{\mathsf{TM}}}$ |
| neither | $EQ_{\mathsf{TM}}$ (lesson 4), and uncountably many others |

### Dovetailing and enumerators

Taking turns generalises to infinitely many computations. Python **generators** make a good model of
step-by-step computation: a recogniser is a generator function that `yield`s once per step and finally
`return`s `True` (accept) or `False` (reject), or never returns at all. Here are two recognisers that may loop,
and a decider built from them by alternating steps:

```python run
def rec_even_ones(w):            # recognises: an even number of 1s (loops otherwise)
    if w.count("1") % 2 == 0:
        yield
        return True
    while True:
        yield

def rec_odd_ones(w):             # recognises the complement (loops otherwise)
    if w.count("1") % 2 == 1:
        yield
        return True
    while True:
        yield

def decide(rec_L, rec_coL, w):
    """Alternate one step of each recogniser until one of them accepts."""
    g1, g2 = rec_L(w), rec_coL(w)
    while True:
        for g, answer in ((g1, True), (g2, False)):
            try:
                next(g)
            except StopIteration as stop:
                if stop.value:                    # this recogniser accepted
                    return answer

for w in ["", "1", "1011", "0110"]:
    print(repr(w), decide(rec_even_ones, rec_odd_ones, w))
```

An **enumerator** is a TM with a printer: it runs (perhaps forever) and prints strings, and the language it
**enumerates** is the set of strings it ever prints, in any order, possibly with repeats. Sipser's name for
recognisable languages, **recursively enumerable**, comes from this theorem: *a language is Turing-recognisable
if and only if some enumerator enumerates it.* An enumerator gives a recogniser at once (on input $w$, run the
enumerator and accept if it ever prints $w$). For the converse, the naive enumerator "for each string $s_1, s_2,
\ldots$ in shortlex order, run the recogniser on it and print it if it accepts" gets stuck on the first string
on which the recogniser loops. The fix is **dovetailing**: for $i = 1, 2, 3, \ldots$, run the recogniser for $i$
steps on each of $s_1, \ldots, s_i$, and print those that accept. Every accepted string $s_j$, accepted after
$t$ steps, is printed in round $\max(j, t)$. Exercise 5 asks you to build one.

:::warning Common mistakes
1. **Believing simulation decides acceptance.** Simulating $M$ on $w$ recognises $A_{\mathsf{TM}}$ but does not
   decide it: when $M$ loops, the simulation loops. "Run it and see" is never a decider unless you know a bound
   on the running time.
2. **Getting the diagonal argument backwards.** $D$ runs $H$ on $\langle M, \langle M \rangle \rangle$ (the
   machine on its own description) and does the **opposite**. Doing the same as $H$ gives no contradiction.
3. **Running two recognisers one after the other.** To decide $L$ from recognisers of $L$ and $\overline{L}$,
   alternate their steps; sequential runs can hang on the first.
4. **Thinking "undecidable" means "never solvable in practice".** Many instances are easy: you can prove that a
   particular program halts. Undecidability says no single algorithm handles **all** instances correctly.
5. **Confusing $\overline{A_{\mathsf{TM}}}$ with $A_{\mathsf{TM}}$.** $A_{\mathsf{TM}}$ is recognisable; its
   complement is not. Undecidable languages need not be unrecognisable.
6. **Thinking undecidability depends on Turing machines.** The proof only uses programs that can take programs
   as input; it applies to every Turing-complete language.
:::

:::quiz Quick check
- q: "Which of these languages are decidable? Select all that apply."
  type: multi
  options: ['$E_{\mathsf{DFA}}$', '$A_{\mathsf{CFG}}$', '$A_{\mathsf{TM}}$', '$EQ_{\mathsf{DFA}}$', '$\mathit{HALT}_{\mathsf{TM}}$']
  answer: [A, B, D]
  solution: |
    1. A: check whether an accepting state is reachable from the start state: decidable.
    2. B: the CYK algorithm (or trying all derivations of bounded length in Chomsky normal form) decides it.
    3. C: undecidable by Turing's diagonal argument.
    4. D: build the symmetric-difference DFA and test it for emptiness: decidable.
    5. E: undecidable, by reduction from $A_{\mathsf{TM}}$.
    6. So the decidable ones are **A, B and D**.
- q: 'In the proof that $A_{\mathsf{TM}}$ is undecidable, what does $D$ do on input $\langle M \rangle$?'
  options: ['Runs $H$ on $\langle M, \langle M \rangle \rangle$ and outputs the opposite answer', 'Runs $M$ on $\langle M \rangle$ and outputs the same answer', 'Runs $H$ on $\langle M, \langle D \rangle \rangle$ and outputs the same answer', 'Runs $M$ on every input and accepts if $M$ always halts']
  answer: A
  solution: |
    1. $D$ asks the supposed decider $H$ whether $M$ accepts its own description, $\langle M \rangle$.
    2. It then does the opposite: rejects if $H$ says yes, accepts if $H$ says no. This is **A**.
    3. B would loop when $M$ loops, and would give no contradiction. C and D are not the construction (D could never halt).
- q: 'Suppose $L$ is Turing-recognisable and $\overline{L}$ is also Turing-recognisable. What can you conclude?'
  options: ['$L$ is decidable', '$L$ is regular', '$L$ is undecidable', 'Nothing: both are possible']
  answer: A
  solution: |
    1. Run a recogniser for $L$ and one for $\overline{L}$ in parallel, alternating steps.
    2. Every string is in one of the two languages, so one of the recognisers accepts, and the combined machine halts with the right answer.
    3. So $L$ is decidable: **A**. B is too strong (for example $\{a^nb^nc^n\}$ is decidable but not regular); C contradicts step 2; D is wrong because the theorem settles it.
- q: "Why can no enumerator for a recognisable language simply test the strings $s_1, s_2, \\ldots$ one at a time with the recogniser?"
  options: ["The recogniser might loop on some $s_j$ and the enumerator would never reach the later strings", "There are uncountably many strings", "Enumerators may not print strings out of shortlex order", "The recogniser might accept strings outside the language"]
  answer: A
  solution: |
    1. A recogniser may run forever on strings not in the language.
    2. Testing one string to completion before moving on gets stuck forever at the first such string, so later members are never printed: **A**. Dovetailing (interleaving more and more steps on more and more strings) fixes this.
    3. B is false: $\Sigma^*$ is countable. C is false: an enumerator may print in any order. D is false by the definition of a recogniser.
:::

## Exercises

:::exercise [easy] Is the language empty?
Write `dfa_empty(B)` that decides $E_{\mathsf{DFA}}$: return `True` exactly when the DFA `B` accepts no string
at all. DFAs are dictionaries with keys `start`, `accept` (a set) and `delta` (a dict from `(state, symbol)` to
state); the alphabet is `"01"`.

```python starter
def dfa_empty(B, alphabet="01"):
    pass
```

```python tests
from itertools import product
def accepts(B, w):
    q = B["start"]
    for a in w:
        q = B["delta"][(q, a)]
    return q in B["accept"]
import random
rng = random.Random(3)
for trial in range(400):
    n = rng.randint(1, 5)
    B = {"start": 0, "accept": {q for q in range(n) if rng.random() < 0.25},
         "delta": {(q, a): rng.randrange(n) for q in range(n) for a in "01"}}
    brute = not any(accepts(B, "".join(t)) for k in range(n + 1) for t in product("01", repeat=k))
    assert dfa_empty(B) == brute, f"wrong on {B}"
```

:::solution
```python
def dfa_empty(B, alphabet="01"):
    reached, frontier = {B["start"]}, [B["start"]]
    while frontier:
        q = frontier.pop()
        for a in alphabet:
            r = B["delta"][(q, a)]
            if r not in reached:
                reached.add(r)
                frontier.append(r)
    return not (reached & B["accept"])
```
The language is empty exactly when no accepting state is reachable from the start state, so a graph search
decides it in time proportional to the number of transitions. The brute-force test only checks strings of
length up to $n$, which is enough: if an $n$-state DFA accepts anything, it accepts a string of length less than
$n$ (a shortest accepted string visits no state twice, the pigeonhole idea behind the pumping lemma).
:::
:::

:::exercise [easy] A bounded question is decidable
Let $L_k = \{\langle M, w \rangle : M \text{ runs for at least } k \text{ steps on } w\}$ for a fixed $k$.
Write `runs_at_least(tm, w, k)` that decides it, for machines in the lesson's dictionary format (missing move =
reject, which counts as halting without taking a step). Then explain in one sentence why this does not contradict
the undecidability of the halting problem.

```python starter
def runs_at_least(tm, w, k):
    pass
```

```python tests
walker = {"start": "q", "delta": {("q", s): ("q", s, "R") for s in "01_"}}
assert runs_at_least(walker, "01", 1000) is True
stopper = {"start": "q", "delta": {("q", "0"): ("q", "0", "R"), ("q", "_"): ("accept", "_", "R")}}
assert runs_at_least(stopper, "000", 4) is True       # 3 moves over 0s plus 1 at the blank
assert runs_at_least(stopper, "000", 5) is False
assert runs_at_least(stopper, "010", 1) is True
assert runs_at_least(stopper, "010", 2) is False      # stuck on the 1 after one move
assert runs_at_least(stopper, "", 0) is True
```

:::solution
```python
def runs_at_least(tm, w, k):
    tape, head, q = dict(enumerate(w)), 0, tm["start"]
    for step in range(k):
        if q in ("accept", "reject"):
            return False                     # halted after only `step` steps
        move = tm["delta"].get((q, tape.get(head, "_")))
        if move is None:
            return False                     # no move: it rejects now
        q, tape[head], d = move
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[d])
    return True                              # survived k steps
```
The decider never simulates more than $k$ steps, so it always halts. There is no contradiction with the halting
problem because $k$ is a fixed number: the question "does it run for at least 1000 steps?" is answered by
waiting 1000 steps. The halting problem asks about **every** number of steps at once, and no finite amount of
waiting answers that.
:::
:::

:::exercise [medium] Equivalence with a witness
Write `dfa_diff(B, C)` that returns `None` if the DFAs `B` and `C` (over `"01"`) accept the same language, and
otherwise a **shortest** string on which they disagree (any one, if several have that length).

```python starter
def dfa_diff(B, C, alphabet="01"):
    pass
```

```python tests
from itertools import product
def accepts(B, w):
    q = B["start"]
    for a in w:
        q = B["delta"][(q, a)]
    return q in B["accept"]
import random
rng = random.Random(7)
for trial in range(300):
    m, n = rng.randint(1, 4), rng.randint(1, 4)
    B = {"start": 0, "accept": {q for q in range(m) if rng.random() < 0.5},
         "delta": {(q, a): rng.randrange(m) for q in range(m) for a in "01"}}
    C = {"start": 0, "accept": {q for q in range(n) if rng.random() < 0.5},
         "delta": {(q, a): rng.randrange(n) for q in range(n) for a in "01"}}
    brute = None
    for k in range(m * n + 1):
        for t in product("01", repeat=k):
            if accepts(B, "".join(t)) != accepts(C, "".join(t)):
                brute = "".join(t); break
        if brute is not None: break
    got = dfa_diff(B, C)
    if brute is None:
        assert got is None, f"should be equivalent, got {got!r}"
    else:
        assert got is not None and len(got) == len(brute), f"expected a witness of length {len(brute)}, got {got!r}"
        assert accepts(B, got) != accepts(C, got), f"{got!r} is not a witness"
```

:::hint
Breadth-first search over pairs of states, remembering the string that first reached each pair. Breadth-first
order guarantees the first disagreeing pair you meet is reached by a shortest string.
:::

:::solution
```python
from collections import deque

def dfa_diff(B, C, alphabet="01"):
    start = (B["start"], C["start"])
    seen, queue = {start: ""}, deque([start])
    while queue:
        p, q = queue.popleft()
        if (p in B["accept"]) != (q in C["accept"]):
            return seen[(p, q)]
        for a in alphabet:
            nxt = (B["delta"][(p, a)], C["delta"][(q, a)])
            if nxt not in seen:
                seen[nxt] = seen[(p, q)] + a
                queue.append(nxt)
    return None
```
This is the worked example's product search with the counterexample returned. Because there are at most
$|Q_B| \cdot |Q_C|$ pairs, two DFAs that differ at all differ on a string shorter than that, which is why the
brute-force test can stop at length $mn$. Real tools that check regular expressions or protocol models for
equivalence report exactly such counterexamples.
:::
:::

:::exercise [medium] Deciding from two recognisers
Write `decide(rec_L, rec_coL, w)` which takes two recognisers, written as generator functions in the style of
section 4 (they `yield` once per step, and `return True` to accept or `return False` to reject, or never return),
where `rec_L` recognises $L$ and `rec_coL` recognises $\overline{L}$. Return `True` if $w \in L$ and `False`
otherwise. Your function must halt even when one of the recognisers loops forever, and also when a recogniser
**rejects** (a rejecting recogniser tells you nothing, so carry on with the other one).

```python starter
def decide(rec_L, rec_coL, w):
    pass
```

```python tests
def rec_mult3(w):                 # accepts multiples of 3 written in binary; loops on others,
    n = int(w or "0", 2)          # after a number of steps that depends on n
    for _ in range(n % 7):
        yield
    if n % 3 == 0:
        return True
    while True:
        yield

def rec_not_mult3(w):             # accepts non-multiples; REJECTS multiples of 3 after a few steps
    n = int(w or "0", 2)
    for _ in range(n % 5):
        yield
    return n % 3 != 0

for n in range(60):
    w = bin(n)[2:]
    assert decide(rec_mult3, rec_not_mult3, w) == (n % 3 == 0), f"wrong on {w}"
```

:::solution
```python
def decide(rec_L, rec_coL, w):
    running = [(rec_L(w), True), (rec_coL(w), False)]
    while running:
        still = []
        for g, answer in running:
            try:
                next(g)
                still.append((g, answer))
            except StopIteration as stop:
                if stop.value:            # accepted: we know the answer
                    return answer
                # rejected: this recogniser is finished; keep running the other
        running = still
    raise ValueError("both recognisers rejected: they do not recognise complementary languages")
```
The two recognisers take turns, one step each. Since every $w$ is in exactly one of $L$ and $\overline{L}$,
one of them eventually accepts, so the loop ends. A recogniser that rejects is dropped (its answer "no, or I
can't tell" adds nothing), which the test's `rec_not_mult3` exercises. This is the ($\Leftarrow$) direction of
the theorem, as a program.
:::
:::

:::exercise [hard] An enumerator by dovetailing
Write `enumerate_lang(rec, alphabet, count)` that returns a list of the first `count` distinct strings
**printed** by a dovetailing enumerator for the language recognised by `rec` (a generator function as before).
In round $i = 1, 2, 3, \ldots$, run `rec` for $i$ steps on each of the first $i$ strings of $\Sigma^*$ in
shortlex order (the empty string first), and print each string that accepts within those steps and has not been
printed before. Within a round, handle the strings in shortlex order. Restarting each computation from scratch in
each round is fine.

```python starter
def enumerate_lang(rec, alphabet, count):
    pass
```

```python tests
def rec_pal(w):                       # palindromes, accepted after len(w) steps; loops on others
    for _ in range(len(w)):
        yield
    if w == w[::-1]:
        return True
    while True:
        yield
got = enumerate_lang(rec_pal, "ab", 10)
assert len(got) == 10 and len(set(got)) == 10, got
assert all(w == w[::-1] for w in got), got
assert set(got) >= {"", "a", "b", "aa", "bb"}, got
assert got[:3] == ["", "a", "b"], got

def rec_slow(w):                      # accepts strings with more a's than b's, after 3*len(w) steps
    for _ in range(3 * len(w)):
        yield
    if w.count("a") > w.count("b"):
        return True
    while True:
        yield
got = enumerate_lang(rec_slow, "ab", 8)
assert all(w.count("a") > w.count("b") for w in got) and len(set(got)) == 8, got
```

:::hint
Write a helper `shortlex(alphabet, i)` for the first `i` strings (generate lengths 0, 1, 2, ... with
`itertools.product`). Write a helper `accepts_within(rec, w, steps)` that creates the generator, calls `next` at
most `steps` times and returns `True` only if it returned `True` in time. Then loop over rounds.
:::

:::solution
```python
from itertools import product, count as counter

def shortlex(alphabet, i):
    out = []
    for n in counter():
        for t in product(alphabet, repeat=n):
            if len(out) == i:
                return out
            out.append("".join(t))

def accepts_within(rec, w, steps):
    g = rec(w)
    for _ in range(steps + 1):           # +1: the final next() raises StopIteration
        try:
            next(g)
        except StopIteration as stop:
            return bool(stop.value)
    return False

def enumerate_lang(rec, alphabet, count):
    printed = []
    for i in counter(1):
        for w in shortlex(alphabet, i):
            if w not in printed and accepts_within(rec, w, i):
                printed.append(w)
                if len(printed) == count:
                    return printed
```
In round $i$ the enumerator gives the first $i$ strings $i$ steps each. A string $s_j$ that the recogniser
accepts after $t$ steps is printed in round $\max(j, t)$ at the latest, so **every** member of the language is
eventually printed, even though the recogniser loops on infinitely many non-members. The total work grows like
the square of the number of rounds, but for computability only finiteness matters. This is the proof that every
recognisable language is recursively enumerable.
:::
:::

:::exercise [hard] Diagonalising against a list of deciders
Write `diagonal(deciders, alphabet)` that takes a list of $n$ decider functions (each maps a string to `True` or
`False`) and returns a new decider `d` that differs from every one of them: for each $i$, `d` must disagree with
`deciders[i]` on the $i$-th string of $\Sigma^*$ in shortlex order (the empty string is string 0). On every other
string `d` may answer anything, but it must answer.

```python starter
def diagonal(deciders, alphabet="01"):
    pass
```

```python tests
from itertools import product
strings = [""] + ["".join(t) for n in range(1, 4) for t in product("01", repeat=n)]
ds = [lambda w: True, lambda w: False, lambda w: len(w) % 2 == 0, lambda w: w.count("1") > 0,
      lambda w: w.endswith("0"), lambda w: w == w[::-1], lambda w: int(w or "0", 2) % 3 == 0]
d = diagonal(ds)
for i, f in enumerate(ds):
    assert d(strings[i]) != f(strings[i]), f"d agrees with decider {i} on {strings[i]!r}"
    assert any(d(s) != f(s) for s in strings), "d must differ from each decider"
assert d("1111111") in (True, False)
```

:::hint
Compute the index of the input string in shortlex order. If it is less than $n$, flip the answer of the decider
with that index; otherwise answer anything you like.
:::

:::solution
```python
def diagonal(deciders, alphabet="01"):
    k = len(alphabet)
    def index(w):                         # position of w in shortlex order
        before = sum(k ** j for j in range(len(w)))     # strings shorter than w
        rank = 0
        for c in w:
            rank = rank * k + alphabet.index(c)          # w's rank among strings of its length
        return before + rank
    def d(w):
        i = index(w)
        if i < len(deciders):
            return not deciders[i](w)     # flip the diagonal entry
        return False
    return d
```
This is the diagonal construction of the lesson in miniature: `d` is built from the list, yet is not in it,
because it disagrees with entry $i$ at position $i$. If you could list **all** deciders (all Turing machines that
halt on every input), the same construction would give a decider not in the list. Since `d` itself is clearly
computable from the list, the conclusion is that the set of all deciders cannot be listed by any algorithm,
another face of undecidability.
:::
:::

:::exercise [hard] A language that is not even recognisable
Let $J = \{\langle M \rangle : M \text{ is a TM that does not accept } \langle M \rangle\}$. Prove directly, with
a diagonal argument and without using the theorems about complements, that $J$ is not Turing-recognisable.

:::hint
Suppose $R$ recognises $J$. What does $R$ do on input $\langle R \rangle$?
:::

:::solution
Suppose some TM $R$ recognises $J$, so for every TM $M$: $R$ accepts $\langle M \rangle$ if and only if
$\langle M \rangle \in J$, that is, if and only if $M$ does not accept $\langle M \rangle$. Take $M = R$:

$$
R \text{ accepts } \langle R \rangle \iff R \text{ does not accept } \langle R \rangle,
$$

which is impossible. So no such $R$ exists. Notice that, unlike the proof for $A_{\mathsf{TM}}$, this needs no
decider $H$ and no new machine $D$: the supposed recogniser contradicts itself directly. The argument also
shows why the theorem is about **recognising**: $R$ is only required to accept members of $J$, and that
alone is contradictory. (For comparison, $\overline{J} = \{\langle M \rangle : M$ accepts $\langle M \rangle\}$,
for valid encodings, is recognisable: simulate $M$ on $\langle M \rangle$.)
:::
:::

:::summary
- Questions about finite automata are decidable: $A_{\mathsf{DFA}}$ (simulate), $E_{\mathsf{DFA}}$ (reachability), $EQ_{\mathsf{DFA}}$ (emptiness of the symmetric difference). $A_{\mathsf{CFG}}$ and $E_{\mathsf{CFG}}$ are decidable too; $EQ_{\mathsf{CFG}}$ is not.
- $A_{\mathsf{TM}}$ is **recognisable** (by the universal machine) but **undecidable**: from a decider $H$ build $D$, which does the opposite of $H$ on $\langle M, \langle M \rangle \rangle$, and run $D$ on $\langle D \rangle$. This is **diagonalisation**.
- The **halting problem** $\mathit{HALT}_{\mathsf{TM}}$ is undecidable: a decider for it would give one for $A_{\mathsf{TM}}$. No program, in any language, can correctly predict halting for all programs.
- $L$ is decidable **if and only if** $L$ and $\overline{L}$ are both recognisable (run recognisers in parallel). Hence $\overline{A_{\mathsf{TM}}}$ is **not recognisable**.
- **Dovetailing** interleaves more and more steps of more and more computations; it shows that recognisable languages are exactly those an **enumerator** can list.
- The **busy beaver** function $S(n)$ is well defined but not computable; $S(5) = 47{,}176{,}870$ was established in 2024.
:::
