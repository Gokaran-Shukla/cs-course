---
title: "Turing machines"
minutes: 110
objectives:
  - "State the formal definition of a Turing machine and trace its computation as a sequence of configurations"
  - "Design Turing machines at the formal, implementation and high-level descriptions, and test them in a Python simulator"
  - "Distinguish deciders from recognisers, and accepting, rejecting and looping"
  - "Explain why multi-tape and nondeterministic Turing machines recognise exactly the same languages as the basic model"
---

In 1936 a 23-year-old Alan Turing wanted to settle a question posed by David Hilbert: is there a
mechanical procedure that decides, for any statement of mathematical logic, whether it is provable?
To answer *no*, he first had to say exactly what a "mechanical procedure" is. He pictured a human
clerk with a pencil, an eraser and an endless strip of squared paper, who looks at one square at a
time, has only a few states of mind, and follows fixed rules. Strip that picture down to its
bones and you get the **Turing machine**: a model so simple that its whole rulebook fits in a small
table, yet (as the next lesson argues) powerful enough to run every program you will ever write.
In this lesson you will define it precisely, watch it compute, build machines that add, copy and
compare, and see why adding extra tapes or nondeterminism does not let it recognise anything new.

## The machine

At the end of theory-280 you met the machine informally: replace the stack of a pushdown automaton
by a **tape** that the machine can read, rewrite and move along in both directions.

```text
         finite control
          +--------+
          |  q3    |
          +---+----+
              | head
              v
   +---+---+---+---+---+---+---+---
   | 1 | 0 | x | 1 | # | 0 | _ | _   ...  (blanks forever)
   +---+---+---+---+---+---+---+---
```

:::definition Turing machine
A **Turing machine** (TM) is a 7-tuple $M = (Q, \Sigma, \Gamma, \delta, q_0, q_{\text{accept}}, q_{\text{reject}})$ where

1. $Q$ is a finite set of **states**;
2. $\Sigma$ is the **input alphabet**, which does not contain the **blank** symbol $\sqcup$;
3. $\Gamma$ is the **tape alphabet**, with $\sqcup \in \Gamma$ and $\Sigma \subseteq \Gamma$;
4. $\delta : Q \times \Gamma \to Q \times \Gamma \times \{L, R\}$ is the **transition function**;
5. $q_0 \in Q$ is the start state, and $q_{\text{accept}}, q_{\text{reject}} \in Q$ are the accept and
   reject states, with $q_{\text{accept}} \ne q_{\text{reject}}$.
:::

A move $\delta(q, a) = (r, b, D)$ means: *in state $q$, reading $a$, write $b$ over it, move the head
one cell in direction $D$, and enter state $r$*. We draw it as an arrow from $q$ to $r$ labelled
$a \to b, D$. The machine starts in $q_0$ with the input $w = w_1 \cdots w_n$ on the leftmost $n$
cells, blanks everywhere else, and the head on the first cell. The tape has a left end and is
infinite to the right; if the machine tries to move left from the first cell, the head stays put.
As soon as it enters $q_{\text{accept}}$ or $q_{\text{reject}}$ it **halts**.

Three things distinguish a TM from the automata of theory-280:

| | DFA | PDA | Turing machine |
|---|---|---|---|
| Memory | none beyond the state | one stack | a tape, unbounded to the right |
| Head movement | right only, one symbol per step | right only | left or right, any number of times |
| Can write? | no | push and pop | overwrites any cell it visits |
| When does it stop? | at the end of the input | at the end of the input | only when it enters accept or reject, possibly **never** |

The last row is the important one. A DFA always stops after $|w|$ steps. A TM may run forever.

In code we write the blank as `_`, name the halting states `accept` and `reject`, and store
$\delta$ as a Python dictionary. We use one convenient shortcut that does not change what the model
can do: **if no move is listed for (state, symbol), the machine goes to `reject`**. A full
transition function would just list all those missing moves explicitly.

## Configurations and computation

A snapshot of a running machine is called a **configuration**: the current state, the tape
contents and the head position. We write it as a string $u\,q\,v$: the tape holds $uv$ (followed by
blanks), the machine is in state $q$, and the head is on the first symbol of $v$. For example
$10\,q_7\,011$ means the tape is $10011\sqcup\sqcup\cdots$, the state is $q_7$ and the head is on the
third cell (the second `0`).

One configuration **yields** the next by one application of $\delta$. If $\delta(q_i, b) = (q_j, c, L)$
then $ua\,q_i\,bv$ yields $u\,q_j\,acv$; if $\delta(q_i, b) = (q_j, c, R)$ then $ua\,q_i\,bv$ yields
$uac\,q_j\,v$. The **start configuration** on input $w$ is $q_0\,w$. A configuration is **accepting**
or **rejecting** if its state is $q_{\text{accept}}$ or $q_{\text{reject}}$; both are **halting**.

:::definition Accepting, recognising, deciding
$M$ **accepts** $w$ if there is a sequence of configurations $C_1, \ldots, C_k$ where $C_1$ is the
start configuration on $w$, each $C_i$ yields $C_{i+1}$, and $C_k$ is accepting. The **language of
$M$** is $L(M) = \{w : M \text{ accepts } w\}$, and we say $M$ **recognises** $L(M)$.

On any input, $M$ either **accepts**, **rejects**, or **loops** (runs forever). A TM that halts on
every input is a **decider**, and a decider **decides** its language.

A language is **Turing-recognisable** (also called **recursively enumerable**) if some TM recognises it,
and **decidable** (also called **recursive**) if some TM decides it.
:::

The difference between recognising and deciding is the heart of this module. A recogniser must say
*yes* on every string in the language, but on a string outside it may either say *no* or run forever;
you can never be sure, after waiting a million steps, that it will not say yes at step one million and
one. A decider always gives an answer.

Here is the simulator we will use throughout the module. It extends the one from theory-280: it
returns the outcome, the number of steps and the final tape, it can print each configuration, and it
gives up after `max_steps` (a simulator cannot tell "looping" from "slow", which is exactly the
point of lesson 3).

```python run
def run_tm(tm, w, max_steps=10_000, trace=False):
    """Run tm on input w. Return (outcome, steps, tape) where outcome is
    'accept', 'reject' or 'timeout' (still running after max_steps)."""
    tape = dict(enumerate(w))
    head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps:
            return "timeout", steps, tape_str(tape)
        sym = tape.get(head, "_")
        if trace:
            print(config_str(tape, head, q))
        if (q, sym) not in tm["delta"]:
            q = "reject"                          # no move listed: reject
            break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[move])
        steps += 1
    if trace:
        print(config_str(tape, head, q))
    return q, steps, tape_str(tape)

def tape_str(tape):
    """The tape contents from cell 0, without the trailing blanks."""
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return cells.rstrip("_")

def config_str(tape, head, q):
    cells = "".join(tape.get(i, "_") for i in range(max(max(tape, default=0), head) + 1))
    return f"{cells[:head]} {q} {cells[head:].rstrip('_') or '_'}"

# A machine that accepts binary strings with an even number of 1s.
parity = {"start": "even", "delta": {
    ("even", "0"): ("even", "0", "R"), ("even", "1"): ("odd", "1", "R"),
    ("odd", "0"): ("odd", "0", "R"),   ("odd", "1"): ("even", "1", "R"),
    ("even", "_"): ("accept", "_", "R"),            # (odd, _) is missing: reject
}}
print(run_tm(parity, "1011", trace=True))
print(run_tm(parity, "1001"))
```

Read the trace line by line: the text before the state name is the tape to the left of the head,
the text after it starts with the symbol under the head. This machine never writes anything new and
only moves right, so it is really a DFA in disguise. Every DFA can be turned into a TM this way;
the interesting machines are the ones that go back and use the tape.

A machine that loops is just as easy to write. This one walks right forever on any input:

```python run
def run_tm(tm, w, max_steps=10_000, trace=False):      # the simulator from section 2
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: break
        sym = tape.get(head, "_")
        if trace: print(cells(tape, head)[:head], q, cells(tape, head)[head:].rstrip("_") or "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    out = q if q in ("accept", "reject") else "timeout"
    return out, steps, cells(tape, -1).rstrip("_")

def cells(tape, head):
    return "".join(tape.get(i, "_") for i in range(max(max(tape, default=-1), head) + 1))

walker = {"start": "q", "delta": {("q", s): ("q", s, "R") for s in "01_"}}
print(run_tm(walker, "01", max_steps=50))
```

The outcome `timeout` is the simulator admitting it gave up. It is not a third answer of the
machine; the machine itself simply never halts.

## Designing machines

There are three levels at which to describe a Turing machine:

1. a **formal description**: the full 7-tuple, usually as a table or diagram;
2. an **implementation description**: English prose that says how the head moves and what it writes,
   without naming every state;
3. a **high-level description**: an algorithm in English (or pseudocode) that ignores the tape
   entirely.

Early in this lesson you work at levels 1 and 2 to build intuition. From the next lesson on you will
mostly work at level 3, trusting (as you will justify there) that anything you can describe as an
algorithm can be turned into a table.

Some tricks appear again and again in TM design:

* **Crossing off.** Replace a symbol you have dealt with by a marker such as `x`, so you can find
  the next unprocessed one.
* **Remembering in the state.** A TM has no variables, but a finite amount of information (such as
  "the symbol I just crossed off was a 1") can be stored by having one copy of a group of states for
  each value.
* **Marking the left end.** The head cannot sense the left end of the tape (it just stays put when it
  bumps into it). Overwrite the first symbol by a special marked version, so the machine can recognise
  cell 0 when it returns.
* **Scanning.** "Move right until you see `#`" is a single state with a loop on every other symbol.

:::example Comparing two halves: $\{w\#w : w \in \{0,1\}^*\}$
**Problem.** Build a TM that decides $B = \{w\#w : w \in \{0,1\}^*\}$. This language is not
context-free (try the pumping lemma for CFLs from theory-280), so no PDA can do it.

**Plan (implementation description).** Zig-zag across the `#`. Cross off the first unmatched symbol on
the left, remembering whether it was 0 or 1; run right past `#` and past the crossed-off symbols to the
first unmatched symbol on the right; if it matches, cross it off, otherwise reject. Run back to the
leftmost uncrossed symbol and repeat. When the left half is used up, check that only crossed-off
symbols remain on the right.

**Solution.**

1. State `q1` is at the first unmatched left symbol. On `0` write `x` and go to `q2` (carrying 0);
   on `1` write `x` and go to `q3` (carrying 1); on `#` the left side is used up: go to `q8`.
2. `q2` and `q3` scan right over `0` and `1` until `#`, then move to `q4` (looking for a 0) or `q5`
   (looking for a 1).
3. `q4`/`q5` skip `x`s. On the expected symbol, write `x` and turn back in `q6`. Any other symbol has
   no move, which means reject.
4. `q6` scans left to `#`, then `q7` scans left over `0`/`1` to the rightmost `x`, and steps right
   into `q1`.
5. `q8` checks that only `x`s are left on the right, then accepts at the blank.

```python run
from itertools import product

def run_tm(tm, w, max_steps=10_000, trace=False):      # the simulator from section 2
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: break
        sym = tape.get(head, "_")
        if trace: print(cells(tape, head)[:head], q, cells(tape, head)[head:].rstrip("_") or "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    out = q if q in ("accept", "reject") else "timeout"
    return out, steps, cells(tape, -1).rstrip("_")

def cells(tape, head):
    return "".join(tape.get(i, "_") for i in range(max(max(tape, default=-1), head) + 1))

def rules(d, q, syms, r, write, move):
    """Add the same move for several symbols; write=None means 'write back what you read'."""
    for s in syms:
        d[(q, s)] = (r, s if write is None else write, move)

d = {}
rules(d, "q1", "0", "q2", "x", "R"); rules(d, "q1", "1", "q3", "x", "R")
rules(d, "q1", "#", "q8", None, "R")
rules(d, "q2", "01", "q2", None, "R"); rules(d, "q2", "#", "q4", None, "R")
rules(d, "q3", "01", "q3", None, "R"); rules(d, "q3", "#", "q5", None, "R")
rules(d, "q4", "x", "q4", None, "R"); rules(d, "q4", "0", "q6", "x", "L")
rules(d, "q5", "x", "q5", None, "R"); rules(d, "q5", "1", "q6", "x", "L")
rules(d, "q6", "01x", "q6", None, "L"); rules(d, "q6", "#", "q7", None, "L")
rules(d, "q7", "01", "q7", None, "L"); rules(d, "q7", "x", "q1", None, "R")
rules(d, "q8", "x", "q8", None, "R"); rules(d, "q8", "_", "accept", None, "R")
wsharpw = {"start": "q1", "delta": d}

print(run_tm(wsharpw, "01#01", trace=True)[:2])

# Brute-force check against the definition on every string up to length 7.
bad = []
for n in range(8):
    for t in product("01#", repeat=n):
        s = "".join(t)
        expected = s.count("#") == 1 and s.split("#")[0] == s.split("#")[1]
        if (run_tm(wsharpw, s)[0] == "accept") != expected:
            bad.append(s)
print("disagreements:", bad)
```

**Check.** The trace shows the zig-zag, each round crossing off one symbol on each side, and the
brute-force test agrees with the definition on all $3^0 + \cdots + 3^7 = 3280$ strings. Each round
walks across the input twice, so on an input of length $n$ the machine takes about $n^2$ steps.
:::

:::example Binary increment, and the left-end trap
**Problem.** Build a TM that takes a non-empty binary number (most significant bit first), adds 1 to
it and accepts, leaving the result on the tape. So `1011` becomes `1100` and `111` becomes `1000`.

**Plan.** Run to the right end, then move left adding 1 with a carry: a `1` becomes `0` and the carry
continues; a `0` becomes `1` and we are done. The trap is `111`: the carry runs off the left end. When
the head tries to move left from cell 0 it stays there, and the machine would then read the `0` it just
wrote and happily turn it into `1`, giving the wrong answer `011`. So we **mark the left end**: the
first symbol is overwritten by `O` (a marked 0) or `I` (a marked 1).

**Solution.**

1. `start`: mark the first symbol (`0`→`O`, `1`→`I`) and go right in `right`.
2. `right`: skip `0`/`1`; at the blank step back left into `carry`.
3. `carry`: on `1` write `0` and keep going left. On `0` write `1` and go to `clean`. On `O` write `1`
   and accept (we are already at the left end). On `I` the number was all ones: write `1` and go to
   `append`.
4. `clean`: go left to the marked cell and unmark it, then accept.
5. `append`: the digits after cell 0 are now all `0`; run right and write one more `0` at the blank.
   ($1^n + 1 = 1\,0^n$.)

```python run
def run_tm(tm, w, max_steps=10_000, trace=False):      # the simulator from section 2
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: break
        sym = tape.get(head, "_")
        if trace: print(cells(tape, head)[:head], q, cells(tape, head)[head:].rstrip("_") or "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    out = q if q in ("accept", "reject") else "timeout"
    return out, steps, cells(tape, -1).rstrip("_")

def cells(tape, head):
    return "".join(tape.get(i, "_") for i in range(max(max(tape, default=-1), head) + 1))

def rules(d, q, syms, r, write, move):
    """Add the same move for several symbols; write=None means 'write back what you read'."""
    for s in syms:
        d[(q, s)] = (r, s if write is None else write, move)

d = {}
rules(d, "start", "0", "right", "O", "R"); rules(d, "start", "1", "right", "I", "R")
rules(d, "right", "01", "right", None, "R"); rules(d, "right", "_", "carry", None, "L")
rules(d, "carry", "1", "carry", "0", "L"); rules(d, "carry", "0", "clean", "1", "L")
rules(d, "carry", "O", "accept", "1", "R"); rules(d, "carry", "I", "append", "1", "R")
rules(d, "clean", "01", "clean", None, "L")
rules(d, "clean", "O", "accept", "0", "R"); rules(d, "clean", "I", "accept", "1", "R")
rules(d, "append", "0", "append", None, "R"); rules(d, "append", "_", "accept", "0", "R")
inc = {"start": "start", "delta": d}

print(run_tm(inc, "111", trace=True))
wrong = [n for n in range(300) if run_tm(inc, bin(n)[2:])[2] != bin(n + 1)[2:]]
print("numbers 0..299 that come out wrong:", wrong)
```

**Check.** `111` becomes `1000`, and every number from 0 to 299 is incremented correctly (the test
compares with Python's own `bin`). Delete the two `O`/`I` rules of `carry` and rerun to see the trap
in action.
:::

## Variants that change nothing

Turing's model is remarkably **robust**: many natural changes give exactly the same class of
recognisable languages. Here are the standard ones, each proved by showing that each model can
**simulate** the other.

* **Stay-put moves.** Allowing $D = S$ (do not move) adds nothing: replace a stay-put move by a move
  right followed by a move left through a fresh state. (Our simulator accepts `S` for convenience.)
* **Doubly infinite tape.** A tape infinite in both directions can be folded in half: store cells
  $0, 1, 2, \ldots$ on one track and $-1, -2, \ldots$ on a second track of the same tape, using pairs
  of symbols as the tape alphabet.
* **Multi-tape machines.** A $k$-tape TM has $k$ tapes, each with its own head, and
  $\delta : Q \times \Gamma^k \to Q \times \Gamma^k \times \{L, R, S\}^k$. Input starts on tape 1.

:::theorem
Every multi-tape Turing machine has an equivalent single-tape Turing machine. If the multi-tape
machine halts in $t(n) \ge n$ steps, the single-tape one halts in $O(t(n)^2)$ steps.
:::

:::proof
Let $M$ have $k$ tapes. The single-tape machine $S$ stores all $k$ tapes on its one tape, separated by
`#`, as $\#\,w_1\#w_2\#\cdots\#w_k\#$. To record where each head is, $S$ uses a **dotted** copy
$\dot a$ of each symbol $a$: exactly one symbol in each segment is dotted, the one under that tape's
head. To simulate one move of $M$, $S$:

1. scans from the left `#` to the right end, remembering in its state the $k$ dotted symbols (a finite
   amount of information, since $\Gamma^k$ is finite);
2. now knows which move $M$ makes, and makes a second pass updating each segment: rewriting the dotted
   symbol and moving the dot left or right;
3. if a dot moves onto a `#` (a tape of $M$ grows), shifts everything from there one cell right to make
   room for a blank.

If $M$ runs for $t(n)$ steps, each of its tapes has length at most $t(n)$, so $S$'s tape has length
$O(t(n))$ (with $k$ fixed). Each simulated step is a constant number of passes plus at most $k$ shifts,
each $O(t(n))$, so the total is $t(n) \cdot O(t(n)) = O(t(n)^2)$ steps. $S$ accepts or rejects exactly
when $M$ does.
:::

Because of this theorem, you may use as many tapes as you like when describing a machine. A two-tape
machine decides $w\#w$ in linear time: copy $w$ to tape 2, then compare.

### Nondeterministic Turing machines

A **nondeterministic Turing machine** (NTM) has $\delta : Q \times \Gamma \to \mathcal{P}(Q \times
\Gamma \times \{L, R\})$: in each configuration there may be several possible moves. As for NFAs, its
computation is a **tree** of configurations, and it **accepts** $w$ if **some** branch reaches
$q_{\text{accept}}$. An NTM is a decider if every branch halts on every input.

:::theorem
Every nondeterministic Turing machine has an equivalent deterministic Turing machine.
:::

:::proof
Let $N$ be an NTM. Every node of its computation tree has at most $b$ children, where $b$ is the largest
number of choices in any entry of $\delta$. A deterministic $D$ explores this tree **breadth-first**:
all configurations reachable in $0$ steps, then in $1$ step, then $2$, and so on, accepting as soon as it
meets an accepting configuration. (Concretely, $D$ can use three tapes: the input, a simulation tape, and
an address tape holding a string over $\{1, \ldots, b\}$ that says which choice to make at each step; it
tries the addresses in shortlex order, re-running $N$ from the start for each.)

If $N$ accepts $w$, some accepting configuration is at a finite depth $d$, and breadth-first search
reaches it after examining at most $1 + b + \cdots + b^d$ nodes, so $D$ accepts. If $N$ does not accept,
no accepting configuration exists and $D$ never accepts. So $L(D) = L(N)$. **Depth**-first search would
be wrong: it can disappear down an infinite branch and never come back to an accepting one.

If $N$ is a decider, every branch halts, so by König's lemma (a finitely branching tree with no infinite
path is finite) the whole tree is finite; $D$ can then reject once it has explored the entire tree, and
so it is a decider too.
:::

The proof says nothing about speed: the simulation may take time exponential in the depth. Whether
that exponential blow-up is really necessary for polynomial-time machines is the P versus NP question
of lesson 5. Here is the breadth-first simulation in Python, on an NTM that accepts binary strings whose
third symbol from the end is `1`. It "guesses" which `1` is third from the end.

```python run
from collections import deque

def ntm_accepts(ntm, w, max_configs=100_000):
    """Breadth-first search of an NTM's configurations. delta maps (q, sym) to a LIST of moves."""
    start = (ntm["start"], 0, tuple(w))
    seen, queue = {start}, deque([start])
    while queue and len(seen) <= max_configs:
        q, head, tape = queue.popleft()
        if q == "accept":
            return True
        if q == "reject":
            continue
        sym = tape[head] if head < len(tape) else "_"
        for r, write, move in ntm["delta"].get((q, sym), []):
            t = list(tape) + ["_"] * (head + 1 - len(tape))
            t[head] = write
            nxt = (r, max(0, head + (1 if move == "R" else -1)), tuple(t))
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return False

third = {"start": "q0", "delta": {
    ("q0", "0"): [("q0", "0", "R")],
    ("q0", "1"): [("q0", "1", "R"), ("c1", "1", "R")],   # guess: this 1 is third from the end
    ("c1", "0"): [("c2", "0", "R")], ("c1", "1"): [("c2", "1", "R")],
    ("c2", "0"): [("c3", "0", "R")], ("c2", "1"): [("c3", "1", "R")],
    ("c3", "_"): [("accept", "_", "R")],
}}
for w in ["100", "0110", "1011", "11", "000100"]:
    print(w, ntm_accepts(third, w), "  expected:", len(w) >= 3 and w[-3] == "1")
```

:::warning Common mistakes
1. **Falling off the left end.** Moving left from cell 0 does not crash or reject: the head silently
   stays where it is. Machines that "search left for the start" must mark cell 0, as the increment
   machine did.
2. **Treating "timeout" as "reject".** A simulator that gives up after $N$ steps has not learnt that
   the machine rejects. A recogniser is allowed to run forever on strings outside its language.
3. **Confusing recognising with deciding.** "$M$ recognises $L$" only promises acceptance on strings in
   $L$. To decide $L$, $M$ must halt on **every** input.
4. **Forgetting that the blank is not an input symbol.** $\sqcup \notin \Sigma$, which is how a machine
   finds the end of its input. Writing a blank in the middle of the tape can therefore confuse a machine
   that scans for "the end"; use a separate marker such as `x`.
5. **Depth-first simulation of an NTM.** It can follow an infinite branch forever and miss an accepting
   one. Simulate breadth-first.
6. **Thinking more tapes or nondeterminism give more power.** They change the *running time*, not what
   can be recognised or decided.
:::

:::quiz Quick check
- q: 'A TM in configuration $01\,q_3\,10$ has $\delta(q_3, 1) = (q_5, 0, L)$. What is the next configuration?'
  options: ['$0\,q_5\,100$', '$010\,q_5\,0$', '$0\,q_5\,110$', '$01\,q_5\,00$']
  answer: A
  solution: |
    1. The head reads the first symbol after $q_3$, which is $1$.
    2. The machine writes $0$ over it, so the tape becomes $0100$.
    3. It moves left, so the head is now on the cell before, the second symbol ($1$); the state is $q_5$.
    4. In $uqv$ notation that is $0\,q_5\,100$: **A**. B moved right instead of left; C forgot to write the $0$; D wrote but did not move.
- q: "Which statements about a Turing machine $M$ that recognises a language $L$ are always true? Select all that apply."
  type: multi
  options: ["If $w \\in L$, then $M$ halts on $w$", "If $w \\notin L$, then $M$ halts on $w$", "If $M$ accepts $w$, then $w \\in L$", "$M$ is a decider for $L$"]
  answer: [A, C]
  solution: |
    1. Recognising $L$ means $L(M) = L$: $M$ accepts exactly the strings of $L$.
    2. A: if $w \in L$, $M$ accepts $w$, and accepting is halting. True.
    3. B: on $w \notin L$, $M$ may reject **or loop**. Not always true.
    4. C: $M$ accepts only strings of $L$. True.
    5. D: a decider must halt on every input, which B shows is not guaranteed. So the answer is **A and C**.
- q: "What does a TM do if it is on cell 0 and its move says L?"
  options: ["It rejects", "The head stays on cell 0", "It crashes and loops forever", "It moves to cell $-1$, a blank"]
  answer: B
  solution: |
    1. By the convention of the definition, the tape has a left end, and a left move from cell 0 leaves the head on cell 0.
    2. The write still happens and the state still changes; only the movement is suppressed.
    3. So **B**. A and C are not part of the model, and D describes a doubly infinite tape, a different (equivalent) variant.
- q: "Why must the deterministic simulation of an NTM explore the computation tree breadth-first rather than depth-first?"
  options: ["Breadth-first search uses less memory", "Depth-first search could follow an infinite branch forever and never reach an accepting configuration on another branch", "Depth-first search would accept strings the NTM rejects", "Breadth-first search is faster"]
  answer: B
  solution: |
    1. An NTM's tree may contain infinite branches (looping computations) next to finite accepting ones.
    2. Depth-first search commits to one branch; if that branch is infinite, it never backtracks, so it never finds the accepting branch.
    3. Breadth-first search reaches every node at depth $d$ in finite time, so it finds any accepting configuration: **B**.
    4. A is backwards (BFS stores a whole level); C is false (DFS only accepts what is accepting); D is not the reason (both may take exponential time).
:::

## Exercises

All the coding exercises use the `run_tm` simulator from section 2, which returns
`(outcome, steps, tape)`. It is included in each starter so that the exercises run on their own.

:::exercise [easy] An even number of a's
Write a TM `even_a` over $\Sigma = \{a, b\}$ that accepts exactly the strings with an even number of
`a`s (including the empty string). It should never move left.

```python starter
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

even_a = {"start": "even", "delta": {
    # your moves here
}}
```

```python tests
from itertools import product
for n in range(9):
    for t in product("ab", repeat=n):
        w = "".join(t)
        out = run_tm(even_a, w)[0]
        assert out == ("accept" if w.count("a") % 2 == 0 else "reject"), f"wrong on {w!r}: {out}"
```

:::solution
```python
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

even_a = {"start": "even", "delta": {
    ("even", "a"): ("odd", "a", "R"),  ("even", "b"): ("even", "b", "R"),
    ("odd", "a"):  ("even", "a", "R"), ("odd", "b"):  ("odd", "b", "R"),
    ("even", "_"): ("accept", "_", "R"),
    ("odd", "_"):  ("reject", "_", "R"),
}}
```
The two states remember the parity of the `a`s seen so far, exactly like a two-state DFA. The blank
marks the end of the input, where the machine accepts in `even` and rejects in `odd`. (The last rule
could be left out, since a missing move rejects anyway; writing it makes the intent clear.)
:::
:::

:::exercise [easy] Flip every bit
Write a TM `flip` that replaces every `0` of its binary input by `1` and every `1` by `0`, then accepts.
The tests read the final tape.

```python starter
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

flip = {"start": "q", "delta": {
}}
```

```python tests
from itertools import product
for n in range(8):
    for t in product("01", repeat=n):
        w = "".join(t)
        out, steps, tape = run_tm(flip, w)
        assert out == "accept", f"should accept {w!r}"
        assert tape == w.translate(str.maketrans("01", "10")), f"wrong tape for {w!r}: {tape!r}"
        assert steps == len(w) + 1, f"use one pass: {steps} steps on {w!r}"
```

:::solution
```python
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

flip = {"start": "q", "delta": {
    ("q", "0"): ("q", "1", "R"),
    ("q", "1"): ("q", "0", "R"),
    ("q", "_"): ("accept", "_", "R"),
}}
```
One state is enough: the machine writes the opposite bit and moves right, and the blank after the input
tells it to stop. That is $|w|$ moves plus one for the blank, which the last test checks.
:::
:::

:::exercise [medium] Equal blocks: $\{0^n1^n : n \ge 0\}$
Write a TM `zero_one` that decides $\{0^n1^n : n \ge 0\}$ over $\Sigma = \{0, 1\}$, using crossing off.

```python starter
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

zero_one = {"start": "q0", "delta": {
}}
```

```python tests
from itertools import product
for n in range(11):
    for t in product("01", repeat=n):
        w = "".join(t)
        k = len(w) // 2
        expected = "accept" if w == "0" * k + "1" * k else "reject"
        out = run_tm(zero_one, w)[0]
        assert out == expected, f"wrong on {w!r}: got {out}, expected {expected}"
```

:::hint
Cross off the leftmost `0` as `X`, run right to the first `1` (skipping `0`s and `Y`s), cross it off as
`Y`, run back left to the `X`, step right and repeat. When the leftmost unprocessed symbol is a `Y`,
check that only `Y`s remain before the blank.
:::

:::solution
```python
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

d = {
    ("q0", "_"): ("accept", "_", "R"),     # nothing left at all
    ("q0", "0"): ("q1", "X", "R"),         # cross off a 0
    ("q0", "Y"): ("q3", "Y", "R"),         # no 0 left: only Ys may remain
    ("q1", "0"): ("q1", "0", "R"), ("q1", "Y"): ("q1", "Y", "R"),
    ("q1", "1"): ("q2", "Y", "L"),         # cross off the matching 1
    ("q2", "0"): ("q2", "0", "L"), ("q2", "Y"): ("q2", "Y", "L"),
    ("q2", "X"): ("q0", "X", "R"),         # back at the last X: next round
    ("q3", "Y"): ("q3", "Y", "R"),
    ("q3", "_"): ("accept", "_", "R"),
}
zero_one = {"start": "q0", "delta": d}
```
Each round crosses off one `0` and one `1`. Missing moves reject the bad cases: a `1` before any `0`
(`q0` has no move on `1`), too few `1`s (`q1` reaches the blank), and leftovers after the `0`s run out
(`q3` meets a `0` or `1`). Because every cell left of the head that `q2` crosses is `0` or `Y` and the
leftmost one is an `X`, the run back always stops at the right place, so cell 0 never needs a special
mark here. The machine takes $O(n^2)$ steps.
:::
:::

:::exercise [medium] Unary addition
Numbers in **unary** are written as strings of `1`s: 3 is `111`. Write a TM `add` that, given
`1^m+1^n`, accepts with `1^{m+n}` on the tape (and nothing else). For example `11+111` becomes `11111`.

```python starter
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

add = {"start": "q0", "delta": {
}}
```

```python tests
for m in range(8):
    for n in range(8):
        out, steps, tape = run_tm(add, "1" * m + "+" + "1" * n)
        assert out == "accept", f"should accept {m}+{n}"
        assert tape == "1" * (m + n), f"{m}+{n}: tape is {tape!r}"
```

:::hint
You do not need to move any `1`s. Turn the `+` into a `1`: now there is exactly one `1` too many. Where
is the easiest one to remove?
:::

:::solution
```python
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

add = {"start": "q0", "delta": {
    ("q0", "1"): ("q0", "1", "R"),
    ("q0", "+"): ("q1", "1", "R"),        # the + becomes a 1: now one 1 too many
    ("q1", "1"): ("q1", "1", "R"),
    ("q1", "_"): ("q2", "_", "L"),        # step back onto the last symbol
    ("q2", "1"): ("accept", "_", "R"),    # erase it
}}
```
After the `+` becomes `1` the tape holds $m + n + 1$ ones in a row, and erasing the last one leaves
$m + n$. In `q2` the symbol under the head is always a `1`, because at least the former `+` is there.
This takes $m + n + 3$ steps: choosing a good representation and a clever trick often matters more
than raw machinery.
:::
:::

:::exercise [hard] Powers of two: $\{0^{2^k} : k \ge 0\}$
Write a TM `pow2` that decides $\{0^{2^k} : k \ge 0\} = \{0, 00, 0000, 0^8, \ldots\}$ over
$\Sigma = \{0\}$.

```python starter
def run_tm(tm, w, max_steps=200_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

pow2 = {"start": "q1", "delta": {
}}
```

```python tests
for n in range(0, 80):
    expected = "accept" if n >= 1 and n & (n - 1) == 0 else "reject"
    out = run_tm(pow2, "0" * n)[0]
    assert out == expected, f"wrong on 0^{n}: got {out}"
```

:::hint
Sweep left to right, crossing off every **other** `0`; this halves the number of `0`s left. If a sweep
finds exactly one `0`, accept; if it finds an odd number greater than one, reject. Keep the parity of the
`0`s seen so far in the state. To find your way back, replace the very first `0` by a blank at the
start: on the way back, the first blank you meet is cell 0.
:::

:::solution
```python
def run_tm(tm, w, max_steps=200_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", steps, ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + {"L": -1, "R": 1, "S": 0}[move]); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, steps, cells.rstrip("_")

pow2 = {"start": "q1", "delta": {
    ("q1", "0"): ("q2", "_", "R"),        # erase the first 0: it marks the left end
    ("q2", "x"): ("q2", "x", "R"),
    ("q2", "_"): ("accept", "_", "R"),    # exactly one 0 was left in this sweep
    ("q2", "0"): ("q3", "x", "R"),        # second 0 of the sweep: cross it off
    ("q3", "x"): ("q3", "x", "R"),
    ("q3", "0"): ("q4", "0", "R"),        # q3: even number seen so far
    ("q3", "_"): ("q5", "_", "L"),        # sweep done with an even count: go back
    ("q4", "x"): ("q4", "x", "R"),
    ("q4", "0"): ("q3", "x", "R"),        # q4: odd count; cross off every other 0
    # (q4, _) missing: an odd count greater than one, reject
    ("q5", "0"): ("q5", "0", "L"), ("q5", "x"): ("q5", "x", "L"),
    ("q5", "_"): ("q2", "_", "R"),        # back at cell 0: start the next sweep
}}
```
This is Sipser's machine $M_2$. The blank written in cell 0 still stands for the first `0`: it is
never crossed off, so it is the first remaining `0` in every sweep. Each sweep then crosses off the
2nd, 4th, 6th, ... remaining `0`s and keeps the 1st, 3rd, 5th, ..., with `q3`/`q4` tracking whether the
count so far is even or odd. If `q2` meets the blank at the end straight away, only the cell-0 `0` is
left: accept. The count halves each sweep; a power of two halves all the way down to one, while any other number
eventually leaves an odd count above one. With $n$ zeros there are $\log_2 n$ sweeps of $O(n)$ steps, so
the machine runs in $O(n \log n)$ time.
:::
:::

:::exercise [hard] Simulating nondeterminism
Write `ntm_accepts(ntm, w, max_depth)` that returns `True` if some branch of the NTM accepts `w` within
`max_depth` steps, and `False` otherwise. The NTM's `delta` maps `(state, symbol)` to a **list** of moves
`(state, write, move)`, missing entries mean no move (that branch dies), the start state is
`ntm["start"]`, and the head stays put at cell 0 on `L`. The tests use the third-from-last NTM of
section 4 and an NTM that guesses a split of the input; one branch of the second loops forever, so a
depth-first search will fail.

```python starter
def ntm_accepts(ntm, w, max_depth=200):
    pass
```

```python tests
third = {"start": "q0", "delta": {
    ("q0", "0"): [("q0", "0", "R")],
    ("q0", "1"): [("q0", "1", "R"), ("c1", "1", "R")],
    ("c1", "0"): [("c2", "0", "R")], ("c1", "1"): [("c2", "1", "R")],
    ("c2", "0"): [("c3", "0", "R")], ("c2", "1"): [("c3", "1", "R")],
    ("c3", "_"): [("accept", "_", "R")],
}}
from itertools import product
for n in range(8):
    for t in product("01", repeat=n):
        w = "".join(t)
        assert ntm_accepts(third, w) == (len(w) >= 3 and w[-3] == "1"), f"third: wrong on {w!r}"

# 'loopy' accepts strings containing 'aa'; at each a it may also wander right forever.
loopy = {"start": "s", "delta": {
    ("s", "a"): [("wander", "a", "R"), ("s", "a", "R"), ("one", "a", "R")],
    ("s", "b"): [("s", "b", "R")],
    ("one", "a"): [("accept", "a", "R")],
    ("wander", "a"): [("wander", "a", "R")], ("wander", "b"): [("wander", "b", "R")],
    ("wander", "_"): [("wander", "_", "R")],
}}
for n in range(7):
    for t in product("ab", repeat=n):
        w = "".join(t)
        assert ntm_accepts(loopy, w) == ("aa" in w), f"loopy: wrong on {w!r}"
```

:::hint
Keep a list of all configurations `(state, head, tape)` reachable in exactly `d` steps, and build the
list for `d + 1` from it. Store the tape as a tuple (or a string) so you can put configurations in a set
and drop duplicates. Accept as soon as a configuration in state `accept` appears.
:::

:::solution
```python
def ntm_accepts(ntm, w, max_depth=200):
    level = {(ntm["start"], 0, w)}
    for depth in range(max_depth + 1):
        nxt = set()
        for q, head, tape in level:
            if q == "accept":
                return True
            if q == "reject":
                continue
            sym = tape[head] if head < len(tape) else "_"
            for r, write, move in ntm["delta"].get((q, sym), []):
                t = tape.ljust(head + 1, "_")
                t = t[:head] + write + t[head + 1:]
                nxt.add((r, max(0, head + (1 if move == "R" else -1)), t))
        if not nxt:
            return False                  # every branch has died
        level = nxt
    return False
```
This explores the computation tree level by level (breadth-first), so the `wander` branch, which never
halts, cannot stop the search from reaching the accepting branch a few levels down. Using a set merges
identical configurations reached by different choices, which can save a lot of work. The `max_depth`
limit is there because, like any simulator, this one cannot wait forever; the theorem's machine has no
such limit and simply runs until it finds an accepting configuration.
:::
:::

:::summary
- A **Turing machine** is a finite control with a read-write head on an unbounded tape; $\delta(q, a) = (r, b, D)$ writes, moves one cell left or right, and changes state. It halts only on entering $q_{\text{accept}}$ or $q_{\text{reject}}$.
- A **configuration** $u\,q\,v$ records the state, tape and head position; a computation is a sequence of configurations, each **yielding** the next.
- On each input a TM **accepts**, **rejects** or **loops**. It **recognises** $L(M)$; if it halts on every input it is a **decider** and **decides** its language. Languages are **Turing-recognisable** or **decidable** accordingly.
- Design tricks: crossing off, remembering in the state, marking the left end, scanning. Describe machines formally, at implementation level, or at a high level.
- The model is **robust**: stay-put moves, two-way infinite tapes, **multiple tapes** (with at most quadratic slowdown) and **nondeterminism** (simulated breadth-first) all recognise the same languages.
:::
