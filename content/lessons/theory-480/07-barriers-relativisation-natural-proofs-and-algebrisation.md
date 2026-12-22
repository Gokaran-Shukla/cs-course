---
title: "Barriers: relativisation, natural proofs and algebrisation"
minutes: 150
objectives:
  - "Define relativised classes and prove the Baker-Gill-Solovay theorem: oracles $A$, $B$ with $\\mathsf{P}^A = \\mathsf{NP}^A$ and $\\mathsf{P}^B \\ne \\mathsf{NP}^B$"
  - "Define natural properties and prove that, if pseudorandom functions exist, no natural property is useful against P/poly"
  - "Explain algebrisation, low-degree extensions, and why it captures arithmetisation-based results such as $\\mathsf{IP} = \\mathsf{PSPACE}$"
  - "Classify known results and techniques by which barriers they cross, and describe current approaches that try to get past them"
---

By the 1970s, complexity theorists had the time hierarchy theorem, which separates P from EXP by diagonalisation, and many expected
P versus NP to fall to a cleverer diagonal argument. By the 1980s, they had exponential lower bounds for constant-depth circuits and
monotone circuits, and many expected general circuit lower bounds to follow. Neither happened. Part of the reason is that we can
*prove* that these techniques cannot work: there are mathematical theorems of the form "any proof of $\mathsf{P} \ne \mathsf{NP}$ must have
property X", and the techniques we know lack X. This lesson proves the three main such **barriers**. They are not reasons for despair:
each one also points to what a successful proof must look like, and several modern results already cross some of them.

## Relativisation

Every argument in lesson 1 treats machines as black boxes: it simulates them step by step, and it would go through unchanged if all
machines had access to the same oracle $A$. Such arguments **relativise**.

:::definition Relativising statements
For an oracle $A$, $\mathsf{P}^A$, $\mathsf{NP}^A$, $\mathsf{PSPACE}^A$ and so on are the classes defined by the same machines with access to $A$
(for space-bounded machines, the query tape counts against the space). A statement such as $\mathcal{C} \subseteq \mathcal{D}$
**relativises** if $\mathcal{C}^A \subseteq \mathcal{D}^A$ for **every** oracle $A$.
:::

The time and space hierarchy theorems, Savitch's theorem, $\mathsf{PH} \subseteq \mathsf{PSPACE}$, $\mathsf{BPP} \subseteq \Sigma_2^p$ and the
padding arguments all relativise: their proofs only simulate machines and count resources, and the simulator can forward oracle queries.

:::theorem Baker, Gill and Solovay (1975)
There is an oracle $A$ with $\mathsf{P}^A = \mathsf{NP}^A$, and an oracle $B$ with $\mathsf{P}^B \ne \mathsf{NP}^B$.
:::

:::proof
**Oracle $A$.** Let $A$ be TQBF (any PSPACE-complete language). Then
$$
\mathsf{NP}^{A} \subseteq \mathsf{NPSPACE} = \mathsf{PSPACE} \subseteq \mathsf{P}^{A}.
$$
The first inclusion holds because an NP machine with a TQBF oracle can be simulated in polynomial space: it asks polynomially many queries of
polynomial length, and each can be answered by the polynomial-space TQBF algorithm. The equality is Savitch's theorem. The last inclusion
holds because any PSPACE language reduces to TQBF in polynomial time, so one query suffices. Since $\mathsf{P}^A \subseteq \mathsf{NP}^A$
always, $\mathsf{P}^A = \mathsf{NP}^A$.

**Oracle $B$.** For any oracle $B$, let $U_B = \{1^n : B \text{ contains some string of length } n\}$. $U_B \in \mathsf{NP}^B$: guess a
string of length $n$ and ask the oracle. We build $B$ so that $U_B \notin \mathsf{P}^B$. Let $M_1, M_2, \ldots$ list the deterministic oracle
machines, with $M_i$ clocked to run in time $n^i$ (every polynomial-time oracle machine is equivalent to one of these). Build $B$ in stages;
before stage $i$, finitely many strings have been **decided** (declared in or out of $B$).

> **Stage $i$.** Choose $n$ larger than the length of every decided string, with $2^n > n^i$. Run $M_i$ on $1^n$; answer each query from
> the decisions so far, and declare every undecided queried string to be **out** of $B$. If $M_i$ accepts, declare all strings of length $n$
> out of $B$. If $M_i$ rejects, put into $B$ one string of length $n$ that $M_i$ did not query (one exists, since $M_i$ made at most
> $n^i < 2^n$ queries).

In both cases $M_i$ answers wrongly about $1^n \in U_B$, and later stages never change decided strings, so $M_i$'s run on $1^n$ is the
same with the final $B$. Every polynomial-time oracle machine is some $M_i$, so $U_B \notin \mathsf{P}^B$. $\blacksquare$
:::

So no relativising argument can prove $\mathsf{P} = \mathsf{NP}$ (it would give $\mathsf{P}^B = \mathsf{NP}^B$) or $\mathsf{P} \ne \mathsf{NP}$ (it would give
$\mathsf{P}^A \ne \mathsf{NP}^A$). Here is the construction of $B$ run against a few toy "machines" with query budget $n^2$:

```python run
import random
from itertools import product

def build_oracle(machines, budget):
    """Baker-Gill-Solovay: build B so that every machine errs on 1^n for its own n."""
    B, decided, lengths, n = set(), set(), [], 1
    for M in machines:
        n = max([n] + [len(s) + 1 for s in decided])
        while 2 ** n <= budget(n):
            n += 1
        queried = []
        def oracle(q):
            queried.append(q)
            decided.add(q)                      # undecided queried strings are declared OUT
            return q in B
        if not M(n, oracle):                    # M says "1^n not in U_B": make it wrong
            fresh = next("".join(b) for b in product("01", repeat=n) if "".join(b) not in queried)
            B.add(fresh)
            decided.add(fresh)
        lengths.append(n)
        n += 1
    return B, lengths

def ask_all_zeros(n, O):   return O("0" * n)
def always_no(n, O):       return False
def ask_first_few(n, O):   return any(O(format(k, f"0{n}b")) for k in range(min(2 ** n, n * n)))
def ask_random(n, O):
    rng = random.Random(n)
    return any(O("".join(rng.choice("01") for _ in range(n))) for _ in range(n * n))

machines = [ask_all_zeros, always_no, ask_first_few, ask_random]
B, lengths = build_oracle(machines, budget=lambda n: n * n)
print("B =", sorted(B, key=len))
for M, n in zip(machines, lengths):
    truth = any(len(s) == n for s in B)
    answer = M(n, lambda q: q in B)
    print(f"{M.__name__:14} on 1^{n}: says {answer!s:5}  truth {truth!s:5}  -> wrong: {answer != truth}")
```

Relativisation rules out pure simulation and diagonalisation, but not everything. Lesson 5's $\mathsf{IP} = \mathsf{PSPACE}$ is **non-relativising**:
there is an oracle $C$ with $\mathsf{coNP}^C \not\subseteq \mathsf{IP}^C$ (Fortnow and Sipser), so arithmetisation must look *inside* the computation, at the
formula, in a way that an oracle hides. That raised hope that arithmetisation could separate P from NP. The third barrier explains why it does
not, by itself.

:::example A relativised world where P = NP and one where it fails, in one table
**Problem.** For each statement, say whether it holds relative to $A = \mathrm{TQBF}$, relative to the oracle $B$ above, and unrelativised.

| Statement | relative to $A$ | relative to $B$ | real world |
|---|---|---|---|
| $\mathsf{P} = \mathsf{NP}$ | true | false | open |
| $\mathsf{P} \ne \mathsf{EXP}$ | true | true | true |
| $\mathsf{NP} = \mathsf{PSPACE}$ | true | ? | open |

**Plan.** Use the BGS proofs and the fact that the time hierarchy relativises.

**Solution.**

1. Row 1 is the BGS theorem.
2. Row 2: the time hierarchy theorem's proof relativises (the diagonal machine forwards its subject's queries to the oracle, at constant
   cost per query), so $\mathsf{P}^X \ne \mathsf{EXP}^X$ for **every** oracle $X$, including $A$ and $B$.
3. Row 3 relative to $A$: $\mathsf{NP}^A = \mathsf{P}^A = \mathsf{PSPACE}$ and $\mathsf{PSPACE}^A = \mathsf{PSPACE}$ (a polynomial-space machine can answer its own
   TQBF queries), so equality holds. Relative to $B$ the construction does not decide it; other oracles give either answer.

**Check.** Row 2 shows that relativisation is not a barrier to *every* separation: it blocks only those statements that are false
relative to some oracle. Row 1 is such a statement in both directions.
:::

## Natural proofs

Circuit lower bounds do not simulate machines, so relativisation says little about them. Razborov and Rudich (1997) found a different
common pattern. Every known lower bound for a circuit class $\mathcal{C}$ (AC⁰, $\mathsf{AC}^0[p]$, monotone circuits, formulas) implicitly
defines a **property** of Boolean functions, a set $\mathcal{P}_n$ of functions on $n$ bits, such that the hard function has the property
and no function in $\mathcal{C}$ does. For example, Håstad's proof uses "does not become constant under most random restrictions", and the
average-sensitivity proof uses "is sensitive to many coordinates on average".

:::definition Natural property (Razborov and Rudich)
A property $\mathcal{P} = (\mathcal{P}_n)$ of Boolean functions is **natural** if it is

* **Constructive:** given the truth table of $f$ (length $N = 2^n$), deciding $f \in \mathcal{P}_n$ takes time $\mathrm{poly}(N) = 2^{O(n)}$.
* **Large:** at least a $2^{-O(n)} = 1/\mathrm{poly}(N)$ fraction of all functions on $n$ bits are in $\mathcal{P}_n$.

It is **useful against** a circuit class $\mathcal{C}$ if every sequence of functions $f_n \in \mathcal{P}_n$ (for infinitely many $n$) is
outside $\mathcal{C}$.
:::

:::example A natural proof that parity is not in AC⁰
**Problem.** The **average sensitivity** $\mathrm{as}(f)$ is the expected number of coordinates $i$ such that flipping $x_i$ changes $f(x)$,
for uniform $x$. Boppana (1997) proved that AC⁰ circuits of depth $d$ and size $s$ have $\mathrm{as}(f) = O((\log s)^{d-1})$. Show that
$\mathcal{P}_n = \{f : \mathrm{as}(f) \ge n/4\}$ is a natural property useful against AC⁰, and deduce that parity is not in AC⁰.

**Plan.** Check the three conditions, then evaluate parity.

**Solution.**

1. **Constructive:** compute $\mathrm{as}(f)$ by flipping each of the $n$ bits of each of the $2^n$ inputs: $O(n 2^n)$ time, polynomial in
   $N = 2^n$.
2. **Large:** for a uniformly random $f$, each pair $(x, x \oplus e_i)$ disagrees with probability $1/2$, so $\mathbb{E}[\mathrm{as}(f)] = n/2$, and the
   value concentrates sharply (it is an average of $n 2^{n-1}$ nearly independent indicators), so almost all functions have $\mathrm{as}(f) \ge n/4$.
3. **Useful:** for polynomial $s$ and constant $d$, $(\log s)^{d-1} = O(\log^{d-1} n) < n/4$ for large $n$, so no AC⁰ family has the property.
4. Parity has sensitivity $n$ at every input, so $\mathrm{as} = n \ge n/4$: parity is not in AC⁰.

**Check.** The argument is natural in exactly the Razborov-Rudich sense; the only hard part is Boppana's bound, which is a fact about AC⁰,
not about parity. (It gives a weaker size bound than Håstad's theorem, but the same conclusion.)
:::

Now the barrier. A **pseudorandom function family** (PRF) is a family $\{F_s : \{0,1\}^n \to \{0,1\}\}$ indexed by seeds $s$ of length $k$,
computable by polynomial-size circuits, such that no algorithm running in time $2^{k^{\varepsilon}}$ can tell $F_s$ (for random $s$, with
oracle access) from a truly random function with advantage more than $2^{-k^{\varepsilon}}$. PRFs can be built from one-way functions
(Goldreich, Goldwasser and Micali), and strong ones are believed to exist, for example from the hardness of factoring or of lattice problems.

:::theorem Razborov and Rudich (1997)
If strong pseudorandom function families exist in $\mathsf{P/poly}$, then no natural property is useful against $\mathsf{P/poly}$.
:::

:::proof
Suppose $\mathcal{P}$ is natural and useful against $\mathsf{P/poly}$. Take a PRF with seed length $k$ and choose the input length
$n = k^{\varepsilon/2}$ (restrict the PRF to its first $n$ input bits, fixing the rest). Build a distinguisher $D$ that, given oracle access to
a function $g : \{0,1\}^n \to \{0,1\}$:

1. queries $g$ on all $2^n$ inputs to obtain its truth table, and
2. accepts iff $g \in \mathcal{P}_n$.

*Running time:* $2^{O(n)} = 2^{O(k^{\varepsilon/2})}$, less than $2^{k^\varepsilon}$, by constructivity.

*Random $g$:* accepted with probability at least $2^{-O(n)} = 2^{-O(k^{\varepsilon/2})}$, by largeness.

*Pseudorandom $g = F_s$:* every $F_s$ has polynomial-size circuits, so by usefulness (for large $n$) $F_s \notin \mathcal{P}_n$, and $D$
accepts with probability $0$.

So $D$ distinguishes with advantage $2^{-O(k^{\varepsilon/2})} > 2^{-k^{\varepsilon}}$ in time below $2^{k^\varepsilon}$, contradicting the
security of the PRF. $\blacksquare$
:::

In words: a natural proof of $\mathsf{NP} \not\subseteq \mathsf{P/poly}$ would be an efficient test that tells random functions from functions with small
circuits, and that test would break cryptography. The barrier applies to the class of the lower bound: AC⁰ and $\mathsf{AC}^0[p]$ are too weak to
compute PRFs, which is why natural proofs work there; $\mathsf{TC}^0$ is believed to contain PRFs (Naor and Reingold), so natural proofs are
expected to fail already against constant-depth threshold circuits.

You can see the phenomenon in a small experiment: the "average sensitivity" test, which separates parity from AC⁰, cannot tell a random
function from a function built from a cryptographic hash with a secret key, which has small circuits.

```python run
import hashlib, random

def avg_sensitivity(table, n):
    return sum(table[x] != table[x ^ (1 << i)] for x in range(2 ** n) for i in range(n)) / 2 ** n

n = 12
rng = random.Random(0)
random_fn = [rng.randint(0, 1) for _ in range(2 ** n)]
key = b"secret seed 1234"
keyed_hash = [hashlib.sha256(key + x.to_bytes(2, "big")).digest()[0] & 1 for x in range(2 ** n)]
parity = [bin(x).count("1") % 2 for x in range(2 ** n)]
and_fn = [1 if x == 2 ** n - 1 else 0 for x in range(2 ** n)]
majority = [1 if bin(x).count("1") > n // 2 else 0 for x in range(2 ** n)]

for name, t in [("truly random", random_fn), ("keyed hash (small circuit)", keyed_hash),
                ("parity", parity), ("majority", majority), ("AND", and_fn)]:
    s = avg_sensitivity(t, n)
    print(f"{name:27} average sensitivity {s:6.3f}   property 'as >= n/4': {s >= n / 4}")
```

The keyed hash looks exactly like a random function to this test, as cryptography predicts; any test that is constructive and large would be
fooled in the same way.

## Algebrisation

$\mathsf{IP} = \mathsf{PSPACE}$ escapes relativisation because arithmetisation uses the **formula**, not just its input-output behaviour. Aaronson and
Wigderson (2008) asked: what if we give the machines access not only to an oracle $A$, but also to an algebraic extension of it?

:::definition Low-degree extension and algebrisation
For $A_n : \{0,1\}^n \to \{0,1\}$, a **low-degree extension** over a field $\mathbb{F}$ is a polynomial $\tilde A_n : \mathbb{F}^n \to \mathbb{F}$ of
low degree that agrees with $A_n$ on $\{0,1\}^n$. The canonical one is the **multilinear extension**
$$
\tilde A_n(z) = \sum_{x \in \{0,1\}^n} A_n(x) \prod_{i=1}^{n} \big(x_i z_i + (1 - x_i)(1 - z_i)\big).
$$
An inclusion $\mathcal{C} \subseteq \mathcal{D}$ **algebrises** if $\mathcal{C}^A \subseteq \mathcal{D}^{\tilde A}$ for every oracle $A$ and every
low-degree extension $\tilde A$ of it. A separation $\mathcal{C} \not\subseteq \mathcal{D}$ algebrises if $\mathcal{C}^{\tilde A} \not\subseteq \mathcal{D}^{A}$
for all $A, \tilde A$.
:::

The extension gives the "big" class access to exactly the kind of algebraic information that arithmetisation provides. The authors showed:

* **Known non-relativising results algebrise**: $\mathsf{IP} = \mathsf{PSPACE}$ (indeed $\mathsf{PSPACE}^A \subseteq \mathsf{IP}^{\tilde A}$), $\mathsf{MA}_{\mathsf{EXP}} \not\subseteq \mathsf{P/poly}$,
  and the other arithmetisation-based results of the early 1990s.
* **The big open problems need non-algebrising techniques**: there are $A, \tilde A$ with $\mathsf{NP}^{\tilde A} \subseteq \mathsf{P}^A$ and others with
  $\mathsf{NP}^A \not\subseteq \mathsf{P}^{\tilde A}$, so no algebrising technique settles P versus NP in either direction. The same holds for
  $\mathsf{NEXP}$ versus $\mathsf{P/poly}$, $\mathsf{RP}$ versus $\mathsf{P}$, and others.

The construction of those oracles uses lower bounds on the number of queries needed to find a 1 in a low-degree polynomial, a combination of
the BGS diagonalisation with communication complexity.

```python run
from itertools import product

p = 101
def multilinear_extension(A, n):
    pts = list(product((0, 1), repeat=n))
    def At(z):
        total = 0
        for x in pts:
            if A(x):
                term = 1
                for xi, zi in zip(x, z):
                    term = term * (zi if xi else (1 - zi)) % p
                total = (total + term) % p
        return total
    return At

A = lambda x: (x[0] and not x[1]) or x[2]           # some Boolean function of 3 bits
At = multilinear_extension(A, 3)
print("agrees on the cube:", all(At(x) == int(bool(A(x))) for x in product((0, 1), repeat=3)))
print("values off the cube:", At((5, 7, 11)), At((50, 2, 99)))
# multilinear: along any coordinate line, the values are an arithmetic progression (degree 1)
line = [At((t, 7, 11)) for t in range(5)]
print("along z1 = 0..4:", line, " differences:", [(b - a) % p for a, b in zip(line, line[1:])])
```

## What crosses the barriers

| Result or technique | Relativises? | Natural? | Algebrises? |
|---|---|---|---|
| Time and space hierarchies, padding | yes | no (not about circuits) | yes |
| Parity not in AC⁰ (Håstad; Razborov-Smolensky) | n/a | yes | n/a |
| Monotone lower bounds for CLIQUE (Razborov) | n/a | yes | n/a |
| $\mathsf{IP} = \mathsf{PSPACE}$, $\mathsf{MIP} = \mathsf{NEXP}$ | **no** | n/a | yes |
| $\mathsf{MA}_{\mathsf{EXP}} \not\subseteq \mathsf{P/poly}$ | no | no | yes |
| $\mathsf{NEXP} \not\subseteq \mathsf{ACC}^0$ (Williams) | no | no | no (believed) |

Williams' 2011 theorem is the most celebrated example of a result that is believed to sidestep all three: it combines a nondeterministic time
hierarchy (diagonalisation, so not natural) with a nontrivial **algorithm** for satisfiability of ACC⁰ circuits (which uses the structure of the
circuits, so it does not relativise or algebrise). The general **algorithms-to-lower-bounds** paradigm says: a SAT algorithm for a circuit class
that beats brute force by even a superpolynomial factor implies that NEXP is not in that class.

Other current directions:

* **Geometric complexity theory** (Mulmuley and Sohoni) attacks the algebraic version of P versus NP, the permanent versus the determinant,
  using representation theory; its techniques are non-natural by design, but simple "occurrence obstructions" were shown not to suffice
  (Bürgisser, Ikenmeyer and Panova).
* **Hardness magnification** shows that slightly superlinear lower bounds for certain problems (often variants of the **minimum circuit size
  problem**, MCSP) would imply superpolynomial ones; the catch is that the required weak bounds seem to need non-natural techniques too.
* **Meta-complexity** studies the complexity of problems about complexity itself (MCSP, time-bounded Kolmogorov complexity), with recent
  connections to one-way functions (Liu and Pass).
* **Proof complexity** asks for lower bounds on the length of proofs of tautologies in specific proof systems; a superpolynomial lower bound for
  every proof system would show $\mathsf{NP} \ne \mathsf{coNP}$.

:::warning Common mistakes
1. **Thinking a barrier says P versus NP is unprovable.** Barriers rule out families of techniques, not proofs; non-relativising and
   non-natural results already exist.
2. **Calling every diagonal argument relativising.** Diagonalisation combined with a non-black-box ingredient (such as a SAT algorithm that
   inspects circuits) can escape, as Williams' proof does.
3. **Forgetting the cryptographic assumption in natural proofs.** The barrier is conditional on the existence of strong pseudorandom
   functions; it is a theorem of the form "if cryptography is secure, then ...".
4. **Applying natural proofs to weak classes.** Natural proofs work fine against AC⁰ and $\mathsf{AC}^0[p]$, which cannot compute PRFs. The barrier bites
   only for classes strong enough to compute PRFs (believed: $\mathsf{TC}^0$ and above).
5. **Mixing up the directions in BGS.** TQBF gives $\mathsf{P}^A = \mathsf{NP}^A$; the diagonal oracle gives $\mathsf{P}^B \ne \mathsf{NP}^B$. A proof of either
   answer must fail relative to one of them.
:::

:::quiz Quick check
- q: 'Why does the existence of an oracle $A$ with $\mathsf{P}^A = \mathsf{NP}^A$ rule out relativising proofs of $\mathsf{P} \ne \mathsf{NP}$?'
  options: ['A relativising proof would also show $\mathsf{P}^A \ne \mathsf{NP}^A$, which is false', 'Because $A$ is PSPACE-complete', 'Because oracles make machines faster', 'It does not; it rules out proofs of $\mathsf{P} = \mathsf{NP}$']
  answer: A
  solution: |
    1. A proof relativises if it remains valid when every machine gets the same oracle.
    2. So it would prove $\mathsf{P}^A \ne \mathsf{NP}^A$ for every $A$, contradicting the BGS oracle with equality: **A**.
    3. D has it backwards: the oracle with equality blocks proofs of *inequality*, and $B$ blocks proofs of equality.
- q: 'Which conditions make a property of Boolean functions natural? Select all that apply.'
  type: multi
  options: ['Decidable in time polynomial in the truth-table size $2^n$', 'Satisfied by at least a $2^{-O(n)}$ fraction of all functions', 'Satisfied by no function in P/poly', 'Satisfied by parity']
  answer: [A, B]
  solution: |
    1. Natural = constructive (A) + large (B).
    2. C is usefulness against P/poly, a separate condition; the theorem says natural and useful against P/poly cannot coexist if PRFs exist.
    3. D is irrelevant to the definition.
- q: 'In the Razborov-Rudich proof, why does the distinguisher accept pseudorandom functions with probability 0?'
  options: ['Pseudorandom functions have small circuits, and a useful property excludes all such functions', 'Pseudorandom functions are constant', 'The property is large', 'The distinguisher runs in exponential time']
  answer: A
  solution: |
    1. $F_s$ is computed by a polynomial-size circuit, so it lies in P/poly.
    2. Usefulness says no function in P/poly has the property, so $D$ never accepts $F_s$: **A**.
    3. Largeness (C) is why $D$ accepts *random* functions; B is false; D concerns running time, not acceptance.
- q: 'Which results are known to be non-relativising? Select all that apply.'
  type: multi
  options: ['$\mathsf{IP} = \mathsf{PSPACE}$', '$\mathsf{NEXP} \not\subseteq \mathsf{ACC}^0$', 'The time hierarchy theorem', 'Savitch''s theorem']
  answer: [A, B]
  solution: |
    1. A: there are oracles relative to which coNP is not in IP. B: Williams' proof uses a SAT algorithm that inspects circuit structure; relativised versions fail.
    2. C and D are proved by simulation and relativise.
    3. So **A, B**.
:::

## Exercises

:::exercise [easy] Multilinear extensions
Write `mle(table, n, p)` returning a function `At(z)` that evaluates the multilinear extension of the Boolean function given by `table`
(a dict from $n$-tuples of bits to 0 or 1) at a point $z \in \mathbb{F}_p^n$.

```python starter
from itertools import product

def mle(table, n, p):
    pass
```

```python tests
from itertools import product
import random
rng = random.Random(1)
p = 97
for n in range(1, 5):
    table = {x: rng.randint(0, 1) for x in product((0, 1), repeat=n)}
    At = mle(table, n, p)
    for x in product((0, 1), repeat=n):
        assert At(x) == table[x], "must agree on the cube"
    z = [rng.randrange(p) for _ in range(n)]
    for i in range(n):
        vals = [At(z[:i] + [t] + z[i + 1:]) for t in range(3)]
        assert (vals[2] - 2 * vals[1] + vals[0]) % p == 0, "degree at most 1 in each variable"
At = mle({(0,): 0, (1,): 1}, 1, p)
assert At((42,)) == 42
```

:::solution
```python
from itertools import product

def mle(table, n, p):
    def At(z):
        total = 0
        for x in product((0, 1), repeat=n):
            if table[x]:
                term = 1
                for xi, zi in zip(x, z):
                    term = term * (zi if xi else 1 - zi) % p
                total = (total + term) % p
        return total
    return At
```
The product $\prod_i (x_i z_i + (1 - x_i)(1 - z_i))$ is the multilinear "indicator" of $x$: on the cube it is 1 at $z = x$ and 0 elsewhere,
and it has degree 1 in each $z_i$. Summing the indicators of the points where the table is 1 gives a multilinear polynomial that agrees
with the table, and the test that second differences vanish along each coordinate line checks degree $\le 1$. The identity function of one
variable extends to $z \mapsto z$, which is why `At((42,))` is 42.
:::
:::

:::exercise [easy] Does it relativise?
For each statement, say whether its standard proof relativises, and if it is known not to relativise, name the reason.

1. $\mathsf{P} \ne \mathsf{EXP}$
2. $\mathsf{NP} \subseteq \mathsf{PSPACE}$
3. $\mathsf{BPP} \subseteq \Sigma_2^p$
4. $\mathsf{coNP} \subseteq \mathsf{IP}$
5. If $\mathsf{P} = \mathsf{NP}$ then $\mathsf{EXP} = \mathsf{NEXP}$

:::solution
1. **Relativises**: diagonalisation with a clock; the diagonal machine forwards oracle queries.
2. **Relativises**: try all certificates, reusing space; oracle queries are made the same way (with the query tape counted).
3. **Relativises**: Lautemann's proof only uses the acceptance sets of random strings, which are defined the same way with an oracle.
4. **Does not relativise** (Fortnow-Sipser oracle). The proof arithmetises the formula of a coNP-complete problem; an oracle's internal
   structure is not available to arithmetise.
5. **Relativises**: padding only lengthens inputs and simulates machines.
:::
:::

:::exercise [medium] Average sensitivity
Write `avg_sensitivity(f, n)` for a function `f` on integers $0 \ldots 2^n - 1$ (bit $i$ is coordinate $i$), returning
$\mathbb{E}_x\big[\#\{i : f(x) \ne f(x \oplus 2^i)\}\big]$ as an exact `Fraction`.

```python starter
from fractions import Fraction

def avg_sensitivity(f, n):
    pass
```

```python tests
from fractions import Fraction
for n in range(1, 9):
    assert avg_sensitivity(lambda x: bin(x).count("1") % 2, n) == n
    assert avg_sensitivity(lambda x: x & 1, n) == 1, "a dictator has sensitivity 1"
    assert avg_sensitivity(lambda x: int(x == 2 ** n - 1), n) == Fraction(2 * n, 2 ** n)
    assert avg_sensitivity(lambda x: 0, n) == 0
assert avg_sensitivity(lambda x: int(bin(x).count("1") >= 2), 3) == Fraction(3, 2)
```

:::hint
Loop over all $x$ and all $i$, count disagreements, divide by $2^n$. For AND, the sensitive pairs are $(1^n, 1^n \oplus e_i)$; each is counted
from both ends.
:::

:::solution
```python
from fractions import Fraction

def avg_sensitivity(f, n):
    total = 0
    for x in range(2 ** n):
        fx = f(x)
        for i in range(n):
            if f(x ^ (1 << i)) != fx:
                total += 1
    return Fraction(total, 2 ** n)
```
Parity has sensitivity $n$ everywhere. AND is sensitive at $1^n$ ($n$ coordinates) and at each of the $n$ inputs with one zero (1 coordinate
each), $2n$ in all, averaging $2n/2^n$. Majority of 3 is sensitive at the six inputs of weight 1 or 2, at 2 coordinates each: $12/8 = 3/2$.
Average sensitivity is the property behind the natural proof in the lesson: constructive in $O(n 2^n)$, large (random functions average $n/2$),
useful against AC⁰ by Boppana's bound, and, as the experiment showed, unable to tell a keyed hash from a random function.
:::
:::

:::exercise [medium] Collapsing oracles
(a) Prove that for every PSPACE-complete $A$ (under polynomial-time reductions), $\mathsf{P}^A = \mathsf{NP}^A = \mathsf{PSPACE}^A = \mathsf{PSPACE}$.
(b) Why would an EXP-complete oracle $E$ not obviously give $\mathsf{P}^E = \mathsf{NP}^E$?

:::solution
(a) $\mathsf{PSPACE} \subseteq \mathsf{P}^A$: reduce to $A$ in polynomial time and ask once. $\mathsf{P}^A \subseteq \mathsf{NP}^A \subseteq \mathsf{PSPACE}^A$ trivially.
$\mathsf{PSPACE}^A \subseteq \mathsf{PSPACE}$: a polynomial-space machine asks queries of polynomial length (the query tape counts against its
space), and each query can be answered in polynomial space because $A \in \mathsf{PSPACE}$. So all four classes are equal.

(b) $\mathsf{P}^E = \mathsf{EXP}$ (a polynomial-time machine with an EXP oracle can be simulated in exponential time, and EXP reduces to $E$). But an NP
machine with oracle $E$ can make queries of polynomial length that encode exponential-time computations on nondeterministically guessed
inputs, and $\mathsf{NP}^E = \mathsf{NEXP}$. Whether $\mathsf{EXP} = \mathsf{NEXP}$ is open, so the trick of part (a) fails: it relied on the oracle's class being
closed under the nondeterministic simulation (Savitch for space), which is not known for exponential time.
:::
:::

:::exercise [hard] Baker-Gill-Solovay, executed
Implement `build_oracle(machines, budget)` from the lesson: each machine is a function `M(n, oracle)` returning a bool, making at most
`budget(n)` oracle queries. Return `(B, lengths)` where `lengths[i]` is the length used against machine `i`, such that, with the final `B`,
every machine answers wrongly about "$B$ contains a string of length `lengths[i]`". Machines may query strings of any length, including
longer than $n$.

```python starter
from itertools import product

def build_oracle(machines, budget):
    pass
```

```python tests
import random
def make_machine(seed):
    def M(n, O):
        rng = random.Random(seed * 1000 + n)
        hits = 0
        for _ in range(min(n * n, 50)):
            L = rng.choice([n, n, n, n + 1, n + 2, max(1, n - 1)])
            hits += O("".join(rng.choice("01") for _ in range(L)))
        return (hits + seed) % 2 == 1 if seed % 3 else hits > 0
    return M
machines = [make_machine(s) for s in range(9)]
B, lengths = build_oracle(machines, lambda n: n * n)
assert len(set(lengths)) == len(lengths), "use a fresh length for each machine"
for M, n in zip(machines, lengths):
    truth = any(len(s) == n for s in B)
    assert M(n, lambda q: q in B) != truth, f"machine is right at length {n}"
```

:::hint
Keep a set `decided` of strings whose membership is fixed. Answer queries from `B`, and add every queried string to `decided`. At each stage
choose `n` larger than every decided string's length and with `2 ** n > budget(n)`. If the machine rejects, add to `B` a string of length
`n` that it did not query. Why is the machine's behaviour on `1^n` unchanged by later stages?
:::

:::solution
```python
from itertools import product

def build_oracle(machines, budget):
    B, decided, lengths, n = set(), set(), [], 1
    for M in machines:
        n = max([n] + [len(s) + 1 for s in decided])
        while 2 ** n <= budget(n):
            n += 1
        queried = set()
        def oracle(q):
            queried.add(q)
            decided.add(q)
            return q in B
        if not M(n, oracle):
            fresh = next("".join(b) for b in product("01", repeat=n) if "".join(b) not in queried)
            B.add(fresh)
            decided.add(fresh)
        lengths.append(n)
        n += 1
    return B, lengths
```
During stage $i$ every queried string is answered from the current $B$ and then frozen. Later stages only add strings longer than every
frozen string, so the final $B$ answers all of $M_i$'s queries exactly as during the construction, and $M_i$ makes the same decision. If it
said "yes", no string of length $n$ is ever added (all later additions are longer), so it is wrong; if it said "no", we added an unqueried
string of length $n$, so it is wrong again. The budget condition $2^n > \text{budget}(n)$ guarantees an unqueried string exists. The test's
machines query strings longer than $n$ too, which is why `n` must exceed every *decided* length, not just the previous stage's $n$.
:::
:::

:::exercise [hard] The natural proofs barrier, quantified
Suppose a PRF family $\{F_s\}$ with seeds of length $k$ is computable by circuits of size $k^{c}$ and is secure against distinguishers running
in time $2^{k^{0.1}}$ with advantage $2^{-k^{0.1}}$. Suppose $\mathcal{P}$ is a property decidable in time $N^{3}$ (where $N = 2^n$ is the
truth-table length), satisfied by at least a $1/N^2$ fraction of functions, and useful against circuits of size $n^{d}$ for every constant
$d$. Choose $n$ as a function of $k$ to reach a contradiction, and check every inequality.

:::hint
Restrict $F_s$ to $n$ input bits. You need: (i) the restricted $F_s$ has circuits of size $n^{d}$ for some constant $d$, so that usefulness
excludes it; (ii) $N^3 = 2^{3n} < 2^{k^{0.1}}$; (iii) $1/N^2 = 2^{-2n} > 2^{-k^{0.1}}$. Try $n = k^{0.05}$.
:::

:::solution
Let $n = k^{0.05}$, so $k = n^{20}$.

1. **Small circuits.** Restricting $F_s$ to its first $n$ inputs (other inputs fixed to 0) and hard-wiring the seed gives a circuit of size
   $k^c = n^{20c}$. With $d = 20c$ (a constant), usefulness says no such function has $\mathcal{P}$, for large $n$.
2. **Distinguisher.** $D$ queries $g$ on all $N = 2^n$ points and runs the test for $\mathcal{P}$: time $O(N) + N^3 = 2^{3n + O(1)} = 2^{3k^{0.05} + O(1)}$,
   which is less than $2^{k^{0.1}}$ for large $k$, since $3k^{0.05} = o(k^{0.1})$.
3. **Advantage.** On a random function, $D$ accepts with probability at least $N^{-2} = 2^{-2n} = 2^{-2k^{0.05}}$; on $F_s$ with probability 0
   (step 1). The advantage $2^{-2k^{0.05}}$ exceeds $2^{-k^{0.1}}$ for large $k$, since $2k^{0.05} < k^{0.1}$ once $k^{0.05} > 2$.

So $D$ breaks the PRF, a contradiction: such a property cannot exist. The calculation shows the barrier's robustness: any polynomial in $N$
for constructivity and largeness is absorbed by taking $n$ to be a small enough power of the seed length. Only a property that is very
expensive to compute (time $2^{N^{\Omega(1)}}$) or very rare could escape, which is what "non-natural" means.
:::
:::

:::summary
- A proof **relativises** if it works relative to every oracle; simulation and diagonalisation do. **Baker-Gill-Solovay**: $\mathsf{P}^{\mathrm{TQBF}} = \mathsf{NP}^{\mathrm{TQBF}}$, and a diagonal oracle $B$ has $\mathsf{P}^B \ne \mathsf{NP}^B$, so relativising techniques cannot settle P versus NP.
- $\mathsf{IP} = \mathsf{PSPACE}$ does not relativise: arithmetisation looks inside formulas.
- A **natural property** is constructive (polynomial in $2^n$) and large ($2^{-O(n)}$ fraction). Known lower bounds for AC⁰, $\mathsf{AC}^0[p]$ and monotone circuits are natural. **Razborov-Rudich**: if strong PRFs exist, no natural property is useful against P/poly, because it would distinguish random from pseudorandom functions.
- **Algebrisation** gives the big class access to a low-degree extension of the oracle; arithmetisation results algebrise, and P versus NP, NEXP versus P/poly and others need non-algebrising techniques.
- Williams' $\mathsf{NEXP} \not\subseteq \mathsf{ACC}^0$ is believed to cross all three barriers, via the algorithms-to-lower-bounds connection. Other directions: geometric complexity theory, hardness magnification, meta-complexity, proof complexity.
:::
