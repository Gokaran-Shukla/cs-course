---
title: "Reductions"
minutes: 120
objectives:
  - "Define mapping reductions and use them to transfer decidability and undecidability between problems"
  - "Prove problems such as $E_{\\mathsf{TM}}$, $\\mathit{REGULAR}_{\\mathsf{TM}}$ and $EQ_{\\mathsf{TM}}$ undecidable by reduction from $A_{\\mathsf{TM}}$"
  - "Implement reductions as programs that transform machine descriptions, and test them by bounded simulation"
  - "State and prove Rice's theorem, and recognise when it does and does not apply"
  - "Describe the Post correspondence problem, an undecidable problem with no machines in it"
---

Every programmer would love a few more tools. One that checks whether a function can ever return a negative
number. One that says whether a web handler can ever reach the line that leaks a password. One that decides
whether two versions of a program compute the same thing, so a refactoring can be verified automatically.
None of these can exist in full generality, and you will not need a new diagonal argument for each. The
undecidability of the halting problem spreads, like a contagion, along **reductions**: if a tool for X would
give you a tool for halting, X is hopeless too. By the end of this lesson you will be able to prove, in one
paragraph, that essentially every interesting question about what programs do is undecidable (Rice's theorem).

## Mapping reductions

In the last lesson you showed $\mathit{HALT}_{\mathsf{TM}}$ undecidable by using a supposed decider for it
inside a decider for $A_{\mathsf{TM}}$. The cleanest kind of such argument transforms instances of one problem
into instances of another.

:::definition Mapping reduction
A function $f : \Sigma^* \to \Sigma^*$ is **computable** if some TM, on every input $w$, halts with just $f(w)$ on
its tape. Language $A$ is **mapping reducible** to language $B$, written $A \le_m B$, if there is a computable
function $f$ such that for every $w$,

$$
w \in A \iff f(w) \in B.
$$

The function $f$ is called a **reduction** from $A$ to $B$.
:::

```text
          A                                  B
   +-------------+         f          +-------------+
   |  yes-instances ----------------->|  yes-instances |
   |             |                    |             |
   |  no-instances  ----------------->|  no-instances  |
   +-------------+                    +-------------+
```

Both directions of the $\iff$ matter: $f$ must send yes-instances to yes-instances **and** no-instances to
no-instances. The function need not be one-to-one or onto, and it never needs to solve anything: it only
rewrites the question.

:::theorem
Suppose $A \le_m B$.

1. If $B$ is decidable, then $A$ is decidable. Equivalently, if $A$ is undecidable, then $B$ is undecidable.
2. If $B$ is Turing-recognisable, then $A$ is Turing-recognisable. Equivalently, if $A$ is not recognisable,
   then $B$ is not recognisable.
3. $\overline{A} \le_m \overline{B}$, by the same function.
:::

:::proof
Let $f$ be the reduction. (1) If $M$ decides $B$, the machine "on input $w$, compute $f(w)$ and run $M$ on it"
halts on every input and accepts exactly when $f(w) \in B$, that is, when $w \in A$. (2) The same machine works
with a recogniser $M$; it accepts exactly the $w \in A$. (3) $w \in \overline{A} \iff w \notin A \iff f(w)
\notin B \iff f(w) \in \overline{B}$.
:::

So to prove a problem $B$ undecidable, **reduce a known undecidable problem to $B$**, not the other way round.
The direction is the commonest mistake in this whole subject: a reduction $A \le_m B$ says "$B$ is at least as
hard as $A$".

Reductions are programs, so you can write them and test them. Here is a reduction between two **decidable**
problems from lesson 3, $EQ_{\mathsf{DFA}} \le_m E_{\mathsf{DFA}}$: it maps a pair of DFAs to the single DFA for
their symmetric difference. The test checks the defining property, $L(B) = L(C) \iff L(f(B, C)) = \emptyset$,
on random small DFAs, deciding each side by brute force over all short strings.

```python run
import random
from itertools import product

def f(B, C):
    """Reduction EQ_DFA -> E_DFA: the product DFA accepting where exactly one of B, C accepts."""
    delta = {((p, q), a): (B["delta"][(p, a)], C["delta"][(q, a)])
             for p in B["states"] for q in C["states"] for a in "01"}
    states = [(p, q) for p in B["states"] for q in C["states"]]
    accept = {(p, q) for (p, q) in states if (p in B["accept"]) != (q in C["accept"])}
    return {"states": states, "start": (B["start"], C["start"]), "accept": accept, "delta": delta}

def accepts(D, w):
    q = D["start"]
    for a in w:
        q = D["delta"][(q, a)]
    return q in D["accept"]

def short_strings(n):
    return ["".join(t) for k in range(n + 1) for t in product("01", repeat=k)]

def random_dfa(rng, n):
    return {"states": list(range(n)), "start": 0,
            "accept": {q for q in range(n) if rng.random() < 0.5},
            "delta": {(q, a): rng.randrange(n) for q in range(n) for a in "01"}}

rng = random.Random(4)
yes = 0
for trial in range(500):
    B, C = random_dfa(rng, rng.randint(1, 3)), random_dfa(rng, rng.randint(1, 3))
    S = short_strings(9)                                   # longer than any shortest difference here
    equal = all(accepts(B, w) == accepts(C, w) for w in S)
    empty = not any(accepts(f(B, C), w) for w in S)
    assert equal == empty
    yes += equal
print(f"500 random pairs: reduction property holds; {yes} pairs were equivalent")
```

## Undecidable problems from $A_{\mathsf{TM}}$

The pattern for every proof in this section: assume nothing; build, from $\langle M, w \rangle$, a new machine
whose behaviour encodes "does $M$ accept $w$?" in the question you care about.

### Halting, again, as a mapping reduction

:::example $A_{\mathsf{TM}} \le_m \mathit{HALT}_{\mathsf{TM}}$, as a program
**Problem.** Give a mapping reduction from $A_{\mathsf{TM}}$ to $\mathit{HALT}_{\mathsf{TM}}$, implement it on the
dictionary format for TMs, and test it.

**Plan.** We want $f(\langle M, w \rangle) = \langle M', w \rangle$ where $M'$ halts on $w$ exactly when $M$
accepts $w$. So $M'$ should behave like $M$, except that wherever $M$ would reject, $M'$ loops forever instead.

**Solution.**

1. Add a new state `loop` that moves right forever on every symbol.
2. Every move of $M$ into `reject` is redirected into `loop`.
3. In our format a missing move also means reject, so add a move into `loop` for every state and tape symbol
   that has none.
4. If $M$ accepts $w$, $M'$ makes the same moves and accepts, so it halts. If $M$ rejects $w$, $M'$ reaches `loop`
   and runs forever. If $M$ loops, so does $M'$. So $M$ accepts $w \iff M'$ halts on $w$.

```python run
import random

def to_halting(tm, alphabet):
    """f for A_TM <=_m HALT_TM: the same machine, but rejecting becomes looping forever."""
    symbols = set(alphabet) | {"_"} | {s for (_, s) in tm["delta"]} | {b for (_, b, _) in tm["delta"].values()}
    states = {tm["start"]} | {q for (q, _) in tm["delta"]} | {r for (r, _, _) in tm["delta"].values()}
    delta = {}
    for q in states - {"accept", "reject"}:
        for s in symbols:
            r, b, d = tm["delta"].get((q, s), ("reject", s, "R"))   # make implicit rejects explicit
            delta[(q, s)] = ("loop" if r == "reject" else r, b, d)
    for s in symbols:
        delta[("loop", s)] = ("loop", s, "R")
    return {"start": tm["start"], "delta": delta}

def run(tm, w, max_steps):
    tape, head, q = dict(enumerate(w)), 0, tm["start"]
    for _ in range(max_steps):
        if q in ("accept", "reject"):
            return q
        m = tm["delta"].get((q, tape.get(head, "_")))
        if m is None:
            return "reject"
        q, tape[head], d = m
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[d])
    return q if q in ("accept", "reject") else "running"

rng = random.Random(1)
counts = {"accept": 0, "reject": 0}
for trial in range(1500):
    tm = {"start": "a", "delta": {(q, s): (rng.choice("abc") if rng.random() < 0.8 else rng.choice(["accept", "reject"]),
                                           rng.choice("01_"), rng.choice("LR"))
                                  for q in "abc" for s in "01_" if rng.random() < 0.9}}
    w = "".join(rng.choice("01") for _ in range(rng.randint(0, 4)))
    out = run(tm, w, 500)
    if out == "running":
        continue                                      # cannot tell: skip, as any test must
    halts = run(to_halting(tm, "01"), w, 2000) != "running"
    assert halts == (out == "accept"), (tm, w)
    counts[out] += 1
print("checked on machines that halted within 500 steps:", counts)
```

**Check.** On over a thousand random machines that halt within the budget, $M'$ halts exactly when $M$ accepts.
The test must skip machines that are still running after 500 steps, because no test can tell whether they ever
halt; the **proof** in step 4 covers them.
:::

### The emptiness problem

$$
E_{\mathsf{TM}} = \{\langle M \rangle : M \text{ is a TM with } L(M) = \emptyset\}.
$$

:::theorem
$E_{\mathsf{TM}}$ is undecidable.
:::

:::proof
We give a mapping reduction from $A_{\mathsf{TM}}$ to $\overline{E_{\mathsf{TM}}}$. Given $\langle M, w \rangle$,
the reduction outputs $\langle M_w \rangle$, where

$M_w$ = "On input $x$: if $x \ne w$, reject. If $x = w$, run $M$ on $w$ and accept if $M$ accepts."

$M_w$ throws away its own input and asks about $w$ instead. Writing down $M_w$ is easy (a fixed checker for $w$
glued in front of $M$'s table), so the reduction is computable; it never **runs** $M$. Now

$$
L(M_w) = \begin{cases} \{w\} & \text{if } M \text{ accepts } w,\\ \emptyset & \text{otherwise,} \end{cases}
$$

so $\langle M, w \rangle \in A_{\mathsf{TM}} \iff \langle M_w \rangle \in \overline{E_{\mathsf{TM}}}$. Since
$A_{\mathsf{TM}}$ is undecidable, $\overline{E_{\mathsf{TM}}}$ is undecidable, and a language is decidable exactly
when its complement is, so $E_{\mathsf{TM}}$ is undecidable.
:::

The same proof, with part 3 of the theorem on reductions, says $\overline{A_{\mathsf{TM}}} \le_m E_{\mathsf{TM}}$;
since $\overline{A_{\mathsf{TM}}}$ is not recognisable, **$E_{\mathsf{TM}}$ is not even recognisable** (it is
co-recognisable: search for an accepted string by dovetailing).

### Regularity

$$
\mathit{REGULAR}_{\mathsf{TM}} = \{\langle M \rangle : M \text{ is a TM and } L(M) \text{ is regular}\}.
$$

:::theorem
$\mathit{REGULAR}_{\mathsf{TM}}$ is undecidable.
:::

:::proof
Reduce $A_{\mathsf{TM}}$ to it. Given $\langle M, w \rangle$, output $\langle R \rangle$ where

$R$ = "On input $x$: if $x$ has the form $0^n1^n$, accept. Otherwise run $M$ on $w$ and accept if $M$ accepts."

If $M$ accepts $w$, $R$ accepts everything: $L(R) = \Sigma^*$, which is regular. If not, $L(R) = \{0^n1^n\}$, which
is not regular (theory-280). So $\langle M, w \rangle \in A_{\mathsf{TM}} \iff \langle R \rangle \in
\mathit{REGULAR}_{\mathsf{TM}}$.
:::

### Equivalence

$$
EQ_{\mathsf{TM}} = \{\langle M_1, M_2 \rangle : L(M_1) = L(M_2)\}.
$$

$E_{\mathsf{TM}} \le_m EQ_{\mathsf{TM}}$ by $\langle M \rangle \mapsto \langle M, M_\emptyset \rangle$, where
$M_\emptyset$ rejects everything: $M$ is empty exactly when it is equivalent to $M_\emptyset$. So $EQ_{\mathsf{TM}}$
is undecidable, and since $E_{\mathsf{TM}}$ is not recognisable, neither is $EQ_{\mathsf{TM}}$. In fact
$EQ_{\mathsf{TM}}$ is not co-recognisable either (exercise 6): it is the example of a language in neither class
promised in lesson 3. This is why no tool can verify, in general, that a refactored program is equivalent to the
original.

## Rice's theorem

Look at the proofs above: each one built a machine that "does something boring unless $M$ accepts $w$, and
something interesting if it does". The same trick works for any question about the **language** of a machine.

:::definition Property of languages
A **property** of Turing-recognisable languages is a set $P$ of such languages. The language
$L_P = \{\langle M \rangle : L(M) \in P\}$ consists of the machines whose language has the property. $P$ is
**non-trivial** if some TM's language has it and some TM's language does not.
:::

Crucially, whether $\langle M \rangle \in L_P$ depends only on $L(M)$, so two machines with the same language are
both in $L_P$ or both out. Such properties are often called **semantic**: they are about what the program does,
not how it is written.

:::theorem Rice's theorem (Henry Gordon Rice, 1953)
For every non-trivial property $P$ of Turing-recognisable languages, $L_P$ is undecidable.
:::

:::proof
First suppose $\emptyset \notin P$. Since $P$ is non-trivial, some TM $T$ has $L(T) \in P$. Reduce $A_{\mathsf{TM}}$
to $L_P$: given $\langle M, w \rangle$, output $\langle S \rangle$ where

$S$ = "On input $x$: run $M$ on $w$. If $M$ rejects, reject. If $M$ accepts, run $T$ on $x$ and accept if $T$
accepts."

If $M$ accepts $w$, then $S$ behaves exactly like $T$, so $L(S) = L(T) \in P$. If $M$ does not accept $w$, then $S$
accepts nothing (it rejects or loops on every $x$), so $L(S) = \emptyset \notin P$. Hence
$\langle M, w \rangle \in A_{\mathsf{TM}} \iff \langle S \rangle \in L_P$, and $L_P$ is undecidable.

If $\emptyset \in P$, apply the argument to the complementary property $\overline{P}$ (the recognisable languages
not in $P$), which is non-trivial and does not contain $\emptyset$. It shows $L_{\overline{P}}$ is undecidable. But
$L_{\overline{P}}$ is the complement of $L_P$ among valid encodings, so $L_P$ is undecidable too.
:::

The reduction is again a program that writes programs. With recognisers modelled as Python generator functions
(as in lesson 3), it is three lines:

```python run
def rice_reduction(M, w, T):
    """Given recognisers M, T (generator functions), return S with L(S) = L(T) if M accepts w, else empty."""
    def S(x):
        accepted = yield from M(w)          # run M on w, step by step
        if not accepted:
            return False
        return (yield from T(x))            # behave exactly like T on x
    return S

def run(rec, x, steps=1000):
    g = rec(x)
    try:
        for _ in range(steps):
            next(g)
    except StopIteration as stop:
        return stop.value
    return None                              # still running

def M_even(w):                               # accepts strings of even length after len(w) steps
    for _ in w:
        yield
    return len(w) % 2 == 0

def T_has_ab(x):                             # a machine whose language has the property "contains ab"
    yield
    return "ab" in x

for w in ["01", "011"]:
    S = rice_reduction(M_even, w, T_has_ab)
    print(f"M on {w!r}: {run(M_even, w)};  S on 'xaby': {run(S, 'xaby')}, S on 'ba': {run(S, 'ba')}")
```

When $M$ accepts `01`, $S$ copies $T$; when $M$ rejects `011`, $S$ accepts nothing. A decider for "does the
language contain a string with `ab` in it?" would therefore decide whether $M$ accepts $w$.

Rice's theorem instantly settles a long list of questions. Each of these is undecidable:

* Does $M$ accept the empty string? Does $M$ accept any string at all? Infinitely many strings?
* Is $L(M)$ regular? Context-free? Finite? Equal to $\Sigma^*$?
* Does a program ever output `hello`? (Make "outputs `hello`" the accepting event.)

And just as important, here is what Rice's theorem does **not** cover:

* Properties of the **machine**, not its language: "Does $M$ have more than 5 states?" (decidable: count them),
  "Does $M$ ever move left when run on $w$?" (decidable, with a little thought: exercise 2), "Does $M$ halt on $w$
  within 1000 steps?" (decidable: run it).
* **Trivial** properties: "Is $L(M)$ Turing-recognisable?" is always yes, so it is decided by the machine that
  accepts every valid encoding.
* Undecidable is not the same as unanswerable for a **particular** program: verification tools prove properties of
  specific programs all the time, by being incomplete (they sometimes answer "don't know") or by restricting the
  programs they accept.

## An undecidable puzzle: Post's correspondence problem

Undecidability is not only about machines. In 1946 Emil Post found a simple puzzle that no algorithm can solve. You
are given a finite set of **dominos**, each with a string on top and a string on the bottom. A **match** is a
non-empty sequence of dominos (repeats allowed) in which the concatenated top strings equal the concatenated
bottom strings.

$$
\left[\frac{b}{ca}\right], \left[\frac{a}{ab}\right], \left[\frac{ca}{a}\right], \left[\frac{abc}{c}\right]
\quad\text{has the match}\quad
\left[\frac{a}{ab}\right]\left[\frac{b}{ca}\right]\left[\frac{ca}{a}\right]\left[\frac{a}{ab}\right]\left[\frac{abc}{c}\right]
$$

with both rows reading `abcaaabc`. The **Post correspondence problem** $\mathit{PCP}$ asks whether a given set has a
match.

:::theorem
$\mathit{PCP}$ is undecidable.
:::

The proof (Sipser, Theorem 5.15) is a reduction from $A_{\mathsf{TM}}$ using **computation histories**: from
$\langle M, w \rangle$ it builds dominos whose only possible matches spell out an accepting computation
$\#C_1\#C_2\#\cdots\#C_k\#$ of $M$ on $w$, the bottom row always one configuration ahead of the top, with dominos
that copy unchanged tape cells and dominos for each move of $\delta$. A match exists exactly when $M$ accepts $w$.
Computation histories are also how one proves that $\mathit{ALL}_{\mathsf{CFG}}$ (does a grammar generate every
string?) and $EQ_{\mathsf{CFG}}$ are undecidable.

PCP is recognisable: search for matches in order of length. A search can find the example's match in a fraction of a
second, but when no match exists it can never be sure:

```python run
from collections import deque

def pcp_search(dominos, max_len):
    """Breadth-first search for a shortest match of at most max_len dominos. None if there is none that short."""
    queue = deque(([i], t, b) for i, (t, b) in enumerate(dominos) if t.startswith(b) or b.startswith(t))
    seen = set()
    while queue:
        seq, top, bot = queue.popleft()
        if top == bot:
            return seq
        k = min(len(top), len(bot))
        state = (top[k:], bot[k:])                 # only the overhang matters for the future
        if len(seq) >= max_len or state in seen:
            continue
        seen.add(state)
        for i, (t, b) in enumerate(dominos):
            T, B = state[0] + t, state[1] + b
            if T.startswith(B) or B.startswith(T):
                queue.append((seq + [i], T, B))
    return None

sipser = [("b", "ca"), ("a", "ab"), ("ca", "a"), ("abc", "c")]
match = pcp_search(sipser, 10)
print(match, "".join(sipser[i][0] for i in match), "".join(sipser[i][1] for i in match))
print(pcp_search([("abc", "ab"), ("ca", "a"), ("acc", "ba")], 30))   # no match: every top is longer
```

For the second set every top string is longer than its bottom string, so no match can exist, but the search only
knows that no match of at most 30 dominos exists. Some small PCP instances have shortest matches over 200 dominos
long.

:::aside Other kinds of reduction
A mapping reduction asks one question of $B$ and repeats its answer. A **Turing reduction** $A \le_T B$ allows a
decider for $A$ to ask any number of questions of a $B$-**oracle** (a black box that answers membership in $B$
instantly) and combine the answers in any way. The proof that $\mathit{HALT}_{\mathsf{TM}}$ is undecidable in lesson 3
was a Turing reduction. Turing reductions are more permissive: $\overline{A_{\mathsf{TM}}} \le_T A_{\mathsf{TM}}$
(ask, and flip the answer), but $\overline{A_{\mathsf{TM}}} \not\le_m A_{\mathsf{TM}}$, because that would make
$\overline{A_{\mathsf{TM}}}$ recognisable. Mapping reductions are finer, which is why they separate recognisable
from co-recognisable; lesson 6 uses their polynomial-time version.
:::

:::warning Common mistakes
1. **Reducing in the wrong direction.** To show $B$ undecidable, reduce a known undecidable $A$ **to** $B$
   ($A \le_m B$). Reducing $B$ to $A_{\mathsf{TM}}$ only shows that $B$ is no harder than $A_{\mathsf{TM}}$, which is
   true of every recognisable language.
2. **Letting the reduction run $M$.** The function $f$ must be computable, so it must always halt. It may only
   **write down** a machine that would run $M$ (like $M_w$); it must never run $M$ itself.
3. **Checking only one direction of the $\iff$.** Show both that yes-instances map to yes-instances and that
   no-instances map to no-instances (including the case where $M$ loops).
4. **Applying Rice's theorem to properties of machines.** "Has 10 states" or "halts within 100 steps on $w$" are
   decidable. Rice applies only when membership depends on $L(M)$ alone, and the property is non-trivial.
5. **Testing a reduction on looping machines.** A bounded simulation cannot tell looping from slow. Test on machines
   that halt within the budget and rely on the proof for the rest.
6. **Concluding "unrecognisable" from "undecidable".** Undecidable languages may still be recognisable
   ($A_{\mathsf{TM}}$) or co-recognisable ($E_{\mathsf{TM}}$). Use reductions from $\overline{A_{\mathsf{TM}}}$ to prove
   non-recognisability.
:::

:::quiz Quick check
- q: 'You want to prove that a new language $B$ is undecidable. Which statement should you prove?'
  options: ['$A_{\mathsf{TM}} \le_m B$', '$B \le_m A_{\mathsf{TM}}$', '$B \le_m E_{\mathsf{DFA}}$', '$\overline{B} \le_m B$']
  answer: A
  solution: |
    1. If $A \le_m B$ and $B$ were decidable, $A$ would be decidable.
    2. So reducing the known undecidable $A_{\mathsf{TM}}$ **to** $B$ shows $B$ is undecidable: **A**.
    3. B shows only that $B$ is recognisable (if anything), C would show $B$ is decidable, and D says nothing useful.
- q: "Which of these languages are undecidable by Rice's theorem? Select all that apply."
  type: multi
  options: ['$\{\langle M \rangle : L(M) \text{ is finite}\}$', '$\{\langle M \rangle : M \text{ has an even number of states}\}$', '$\{\langle M \rangle : \varepsilon \in L(M)\}$', '$\{\langle M \rangle : L(M) \text{ is Turing-recognisable}\}$', '$\{\langle M \rangle : L(M) = \{0, 1\}^*\}$']
  answer: [A, C, E]
  solution: |
    1. A, C and E depend only on $L(M)$, and each is non-trivial (some machines' languages have the property and some do not). Rice's theorem applies: undecidable.
    2. B is about the machine's table, not its language: decidable by counting states.
    3. D is trivial: every $L(M)$ is recognisable, so the language is all valid encodings: decidable.
    4. So the answer is **A, C and E**.
- q: 'In the proof that $E_{\mathsf{TM}}$ is undecidable, the reduction maps $\langle M, w \rangle$ to $\langle M_w \rangle$. What is $L(M_w)$ when $M$ loops on $w$?'
  options: ['$\emptyset$', '$\{w\}$', '$\Sigma^*$', 'It is undefined because $M_w$ loops']
  answer: A
  solution: |
    1. $M_w$ rejects every $x \ne w$, and on $x = w$ runs $M$ on $w$.
    2. If $M$ loops on $w$, $M_w$ loops on $w$, which is not accepting.
    3. So $M_w$ accepts nothing: $L(M_w) = \emptyset$, **A**. Looping on an input simply means that input is not in the language (D is wrong); B is the case where $M$ accepts $w$.
- q: 'Suppose $A \le_m B$ and $B$ is Turing-recognisable. Which must be true?'
  options: ['$A$ is Turing-recognisable', '$A$ is decidable', '$B$ is decidable', '$\overline{A}$ is Turing-recognisable']
  answer: A
  solution: |
    1. Compute $f(w)$ and run the recogniser for $B$ on it: this accepts exactly the $w$ with $f(w) \in B$, that is, $w \in A$.
    2. So $A$ is recognisable: **A**.
    3. B and C need deciders, which we do not have ($A = B = A_{\mathsf{TM}}$ with $f$ the identity is a counterexample). D fails for the same example.
:::

## Exercises

:::exercise [easy] Composing reductions
Mapping reductions compose. Write `compose(f, g)` returning a reduction from $A$ to $C$, given a reduction `f` from
$A$ to $B$ and a reduction `g` from $B$ to $C$. Then write `decider_from(reduction, decide_B)` that returns a decider
for $A$. The tests use three toy problems: $A$ = binary strings whose value is divisible by 3; $B$ = unary
strings `1^n` with $n$ divisible by 3; $C$ = strings `x^n` with $n$ divisible by 3.

```python starter
def compose(f, g):
    pass

def decider_from(reduction, decide_B):
    pass
```

```python tests
f = lambda w: "1" * int(w or "0", 2)          # A -> B: binary value n becomes 1^n
g = lambda u: "x" * len(u)                    # B -> C: 1^n becomes x^n
decide_C = lambda v: set(v) <= {"x"} and len(v) % 3 == 0
h = compose(f, g)
dec = decider_from(h, decide_C)
for n in range(50):
    assert h(bin(n)[2:]) == "x" * n
    assert dec(bin(n)[2:]) == (n % 3 == 0), f"wrong on {n}"
```

:::solution
```python
def compose(f, g):
    return lambda w: g(f(w))

def decider_from(reduction, decide_B):
    return lambda w: decide_B(reduction(w))
```
If $w \in A \iff f(w) \in B$ and $u \in B \iff g(u) \in C$, then $w \in A \iff g(f(w)) \in C$, and a composition
of computable functions is computable. So $\le_m$ is **transitive**, which lets you build long chains of reductions;
lesson 7 does exactly that for NP-completeness. The second function is part 1 of the theorem on reductions: to decide
$A$, translate the question and ask $B$'s decider.
:::
:::

:::exercise [easy] Rice or not?
For each language, say whether it is decidable, and justify your answer in one or two sentences (cite Rice's theorem
where it applies, and check its conditions).

1. $\{\langle M \rangle : M \text{ accepts } 0110\}$
2. $\{\langle M \rangle : M \text{ has a state with no incoming transitions}\}$
3. $\{\langle M \rangle : L(M) \text{ contains at least 5 strings}\}$
4. $\{\langle M, w \rangle : M \text{ moves its head left at some point when run on } w\}$
5. $\{\langle M \rangle : L(M) = L(M')\}$ for the fixed machine $M'$ that accepts every string.

:::solution
1. **Undecidable** by Rice: membership depends only on $L(M)$ (is $0110 \in L(M)$?), and the property is non-trivial
   (some machines accept $0110$, some do not).
2. **Decidable**: this is a property of the transition table, checked by looking at every transition. Rice does not
   apply, because two machines with the same language can differ in this respect.
3. **Undecidable** by Rice: it depends only on $L(M)$, and is non-trivial.
4. **Decidable**, although it is about running $M$. If $M$ never moves left, it only ever reads input symbols once and
   then blanks. Run $M$ on $w$ for $|w| + |Q| + 1$ steps. If it has moved left, accept; if it has halted, reject. Otherwise
   it has finished reading $w$ and then moved right over blanks for more than $|Q|$ steps, so (pigeonhole) it has
   been in the same state twice while reading blanks, and from then on it repeats the same moves forever, never moving
   left: reject. Rice does not apply because this is about the machine's behaviour, not its language.
5. **Undecidable** by Rice: "$L(M) = \Sigma^*$" depends only on $L(M)$ and is non-trivial.
:::
:::

:::exercise [medium] Implement the halting reduction
Without looking back at section 2, write `to_halting(tm, alphabet)`: return a machine that **halts** on $w$
exactly when `tm` **accepts** $w$, for every input over `alphabet`. Machines use the module's dictionary format:
moves `L`, `R` or `S`, missing move means reject, states `accept` and `reject` halt.

```python starter
def to_halting(tm, alphabet):
    pass
```

```python tests
import random
def run(tm, w, max_steps):
    tape, head, q = dict(enumerate(w)), 0, tm["start"]
    for _ in range(max_steps):
        if q in ("accept", "reject"): return q
        m = tm["delta"].get((q, tape.get(head, "_")))
        if m is None: return "reject"
        q, tape[head], d = m
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[d])
    return q if q in ("accept", "reject") else "running"
rng = random.Random(99)
tested = 0
for trial in range(1500):
    tm = {"start": "a", "delta": {(q, s): (rng.choice("ab") if rng.random() < 0.75 else rng.choice(["accept", "reject"]),
                                           rng.choice("xy_"), rng.choice("LRS"))
                                  for q in "ab" for s in "xy_" if rng.random() < 0.8}}
    w = "".join(rng.choice("xy") for _ in range(rng.randint(0, 4)))
    out = run(tm, w, 300)
    if out == "running":
        continue
    m2 = to_halting(tm, "xy")
    out2 = run(m2, w, 3000)
    assert out2 in ("accept", "running"), f"the new machine must never reject: got {out2}"
    assert (out2 == "accept") == (out == "accept"), (tm, w)
    tested += 1
assert tested > 700
```

:::hint
Collect all states and all tape symbols (including the alphabet and `_`). For every non-halting state and every
symbol, take the original move, or a move to `reject` if there is none, and redirect `reject` to a new looping state.
:::

:::solution
```python
def to_halting(tm, alphabet):
    symbols = set(alphabet) | {"_"}
    states = {tm["start"]}
    for (q, s), (r, b, d) in tm["delta"].items():
        symbols |= {s, b}
        states |= {q, r}
    delta = {}
    for q in states - {"accept", "reject"}:
        for s in symbols:
            r, b, d = tm["delta"].get((q, s), ("reject", s, "S"))
            delta[(q, s)] = ("loop" if r == "reject" else r, b, d)
    for s in symbols:
        delta[("loop", s)] = ("loop", s, "R")
    return {"start": tm["start"], "delta": delta}
```
The new machine copies every move of the old one, except that "go to reject", explicit or implicit, becomes "go to
`loop`", and `loop` never halts. So it accepts when the old machine accepts, loops when the old machine rejects or
loops, and never rejects. The function only rewrites a table: it always halts, as a reduction must, even when the
machine it describes would not.
:::
:::

:::exercise [medium] Equivalence is undecidable
Prove that $EQ_{\mathsf{TM}}$ is undecidable by giving a mapping reduction from $E_{\mathsf{TM}}$, and explain why the
reduction also shows that $EQ_{\mathsf{TM}}$ is not Turing-recognisable.

:::hint
Equality with which fixed machine is the same as emptiness?
:::

:::solution
Let $M_\emptyset$ be a fixed TM that rejects every input (for example, its start state has no moves). Define
$f(\langle M \rangle) = \langle M, M_\emptyset \rangle$. This is computable: it copies $\langle M \rangle$ and appends
a fixed string. And

$$
\langle M \rangle \in E_{\mathsf{TM}} \iff L(M) = \emptyset = L(M_\emptyset) \iff \langle M, M_\emptyset \rangle \in EQ_{\mathsf{TM}}.
$$

So $E_{\mathsf{TM}} \le_m EQ_{\mathsf{TM}}$. $E_{\mathsf{TM}}$ is undecidable, so $EQ_{\mathsf{TM}}$ is undecidable.

For non-recognisability: section 2 showed $\overline{A_{\mathsf{TM}}} \le_m E_{\mathsf{TM}}$ (by part 3 of the theorem
on reductions applied to $A_{\mathsf{TM}} \le_m \overline{E_{\mathsf{TM}}}$). Composing with $f$ gives
$\overline{A_{\mathsf{TM}}} \le_m EQ_{\mathsf{TM}}$. If $EQ_{\mathsf{TM}}$ were recognisable, part 2 of the theorem would
make $\overline{A_{\mathsf{TM}}}$ recognisable, which it is not.
:::
:::

:::exercise [hard] Build $M_w$
Implement the reduction of the $E_{\mathsf{TM}}$ proof as a transformation of tables. Write `make_Mw(tm, w)` returning a
machine that rejects every input $x \ne w$ and, on input $w$, behaves exactly like `tm` on $w$ (same outcome). The
machine must first check its input against $w$ **without changing the tape**, return the head to cell 0, and then
start `tm`. Rename `tm`'s states so they cannot clash with your checking states (but keep `accept` and `reject`). Use
moves `L`, `R`, `S`.

```python starter
def make_Mw(tm, w):
    pass
```

```python tests
import random
from itertools import product
def run(tm, w, max_steps):
    tape, head, q = dict(enumerate(w)), 0, tm["start"]
    for _ in range(max_steps):
        if q in ("accept", "reject"): return q
        m = tm["delta"].get((q, tape.get(head, "_")))
        if m is None: return "reject"
        q, tape[head], d = m
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[d])
    return q if q in ("accept", "reject") else "running"
rng = random.Random(5)
inputs = ["".join(t) for n in range(4) for t in product("01", repeat=n)]
for trial in range(300):
    tm = {"start": "c0", "delta": {(q, s): (rng.choice(["c0", "c1", "accept", "reject"]), rng.choice("01_"), rng.choice("LR"))
                                   for q in ("c0", "c1") for s in "01_" if rng.random() < 0.9}}
    w = rng.choice(inputs)
    Mw = make_Mw(tm, w)
    expected = run(tm, w, 200)
    if expected == "running":
        continue
    assert run(Mw, w, 1000) == expected, f"on w={w!r}: expected {expected} for {tm}"
    for x in inputs:
        if x != w:
            assert run(Mw, x, 1000) == "reject", f"M_w must reject {x!r} (w = {w!r})"
```

:::hint
Use states `chk0`, ..., `chkn` (with $n = |w|$): `chki` reading `w[i]` writes it back, moves right and goes to
`chk(i+1)`; `chkn` must read a blank. Then come back with states that count down the $n$ left moves, and finish with a
stay-put move (`S`) into the renamed start state of `tm`. Missing moves reject, which handles every mismatch for free.
:::

:::solution
```python
def make_Mw(tm, w):
    n = len(w)
    ren = lambda q: q if q in ("accept", "reject") else "m:" + q
    symbols = set(w) | {"_"}
    for (q, s), (r, b, d) in tm["delta"].items():
        symbols |= {s, b}
    delta = {}
    for i, c in enumerate(w):
        delta[(f"chk{i}", c)] = (f"chk{i + 1}", c, "R")      # w[i] matches: move on
    if n == 0:
        delta[("chk0", "_")] = (ren(tm["start"]), "_", "S")    # empty input: already at cell 0
    else:
        delta[(f"chk{n}", "_")] = (f"back{n - 1}", "_", "L")  # input ended exactly here
        for k in range(n - 1, 0, -1):
            for s in symbols:
                delta[(f"back{k}", s)] = (f"back{k - 1}", s, "L")
        for s in symbols:
            delta[("back0", s)] = (ren(tm["start"]), s, "S")   # at cell 0: start M
    for (q, s), (r, b, d) in tm["delta"].items():
        delta[(ren(q), s)] = (ren(r), b, d)
    return {"start": "chk0", "delta": delta}
```
The checker reads $x$ once, symbol by symbol; any mismatch, an input that is too short (a blank before `chkn`), or too
long (a non-blank at `chkn`) hits a missing move and rejects. On $x = w$ the tape is unchanged, the head is walked back
exactly $n - 1$ cells to cell 0 (counting in the state, because the left end cannot be sensed), and $M$ starts in the
configuration it would start in on $w$. The reduction is a few dozen lines that only **write** a table: it never runs
$M$, so it always halts, even when $M$ would not.
:::
:::

:::exercise [hard] Neither recognisable nor co-recognisable
Prove that $EQ_{\mathsf{TM}}$ is not co-Turing-recognisable, by giving a mapping reduction from $A_{\mathsf{TM}}$ to
$EQ_{\mathsf{TM}}$. Together with exercise 4, this shows that $EQ_{\mathsf{TM}}$ is in neither class.

:::hint
Map $\langle M, w \rangle$ to a pair of machines: one that accepts everything, and one that accepts everything if
and only if $M$ accepts $w$. Then use part 3 of the theorem on reductions.
:::

:::solution
Given $\langle M, w \rangle$, output $\langle M_1, M_2 \rangle$ where $M_1$ = "accept every input" and

$M_2$ = "On any input $x$: run $M$ on $w$; if it accepts, accept."

Writing these down is computable. If $M$ accepts $w$, $L(M_2) = \Sigma^* = L(M_1)$. If not, $M_2$ accepts nothing, so
$L(M_2) = \emptyset \ne L(M_1)$. So $A_{\mathsf{TM}} \le_m EQ_{\mathsf{TM}}$.

By part 3 of the theorem on reductions, $\overline{A_{\mathsf{TM}}} \le_m \overline{EQ_{\mathsf{TM}}}$. If
$EQ_{\mathsf{TM}}$ were co-recognisable, $\overline{EQ_{\mathsf{TM}}}$ would be recognisable, and then so would
$\overline{A_{\mathsf{TM}}}$, which is false. So $EQ_{\mathsf{TM}}$ is not co-recognisable; exercise 4 showed it is not
recognisable either. Intuitively, to confirm equality you would have to check infinitely many strings (so you can never
say yes), and to refute it you might have to wait forever for a machine that loops (so you can never say no).
:::
:::

:::exercise [hard] Searching for matches
Write `pcp_shortest(dominos, max_len)` that returns a **shortest** match (a list of domino indices) using at most
`max_len` dominos, or `None` if there is none that short. When there are several shortest matches, return any.

```python starter
def pcp_shortest(dominos, max_len):
    pass
```

```python tests
from itertools import product
def is_match(dominos, seq):
    return len(seq) > 0 and "".join(dominos[i][0] for i in seq) == "".join(dominos[i][1] for i in seq)
def brute(dominos, max_len):
    for n in range(1, max_len + 1):
        for seq in product(range(len(dominos)), repeat=n):
            if is_match(dominos, seq):
                return n
    return None
cases = [[("b", "ca"), ("a", "ab"), ("ca", "a"), ("abc", "c")],
         [("a", "ba"), ("ab", "a"), ("b", "ab")],
         [("abc", "ab"), ("ca", "a"), ("acc", "ba")],
         [("1", "111"), ("10111", "10"), ("10", "0")],
         [("a", "aa"), ("aa", "a")]]
for D in cases:
    got = pcp_shortest(D, 6)
    expected = brute(D, 6)
    if expected is None:
        assert got is None, f"{D}: no match of length <= 6 exists, got {got}"
    else:
        assert got is not None and is_match(D, got) and len(got) == expected, f"{D}: got {got}, expected length {expected}"
```

:::hint
Search breadth-first over partial sequences, so the first match you find is a shortest one. Prune a partial sequence
as soon as the top and bottom disagree (one must be a prefix of the other). The future only depends on the
**overhang** (the part of the longer row beyond the shorter), so you can skip an overhang you have already expanded.
:::

:::solution
```python
from collections import deque

def pcp_shortest(dominos, max_len):
    queue = deque(([i], t, b) for i, (t, b) in enumerate(dominos) if t.startswith(b) or b.startswith(t))
    seen = set()
    while queue:
        seq, top, bot = queue.popleft()
        if top == bot:
            return seq
        k = min(len(top), len(bot))
        state = (top[k:], bot[k:])
        if len(seq) >= max_len or state in seen:
            continue
        seen.add(state)
        for i, (t, b) in enumerate(dominos):
            T, B = state[0] + t, state[1] + b
            if T.startswith(B) or B.startswith(T):
                queue.append((seq + [i], T, B))
    return None
```
Breadth-first order means sequences are dequeued in order of length, so the first match found is a shortest one, and
skipping a repeated overhang is safe because a later copy of the same overhang has at least as many dominos already.
The famous instance $[\frac{1}{111}], [\frac{10111}{10}], [\frac{10}{0}]$ has the match `1, 0, 0, 2` (top and bottom
both `101111110`). Yet however clever the search, PCP is undecidable: on an instance with no match it can only report
"no match up to length $n$". This program is a recogniser, not a decider.
:::
:::

:::summary
- $A \le_m B$ means a computable $f$ with $w \in A \iff f(w) \in B$. If $B$ is decidable (recognisable), so is $A$; equivalently, undecidability (non-recognisability) passes **from $A$ to $B$**. Reductions compose and respect complements.
- Undecidable by reduction from $A_{\mathsf{TM}}$: $\mathit{HALT}_{\mathsf{TM}}$, $E_{\mathsf{TM}}$ (via $M_w$), $\mathit{REGULAR}_{\mathsf{TM}}$, $EQ_{\mathsf{TM}}$. $E_{\mathsf{TM}}$ is not recognisable; $EQ_{\mathsf{TM}}$ is neither recognisable nor co-recognisable.
- A reduction is a **program that writes programs**: it must always halt, so it describes machines that would run $M$ but never runs $M$ itself. Test reductions by bounded simulation on machines that halt; the proof covers the rest.
- **Rice's theorem**: every non-trivial property of the **languages** of Turing machines is undecidable. It does not apply to properties of the machine's table or to bounded behaviour.
- **Post's correspondence problem** is undecidable (by computation histories): undecidability appears in simple puzzles with no machines in them.
:::
