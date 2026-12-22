---
title: "The polynomial hierarchy"
minutes: 140
objectives:
  - "Define oracle machines and the classes $\\mathsf{P}^{A}$ and $\\mathsf{NP}^{A}$"
  - "Define $\\Sigma_k^p$, $\\Pi_k^p$ and $\\Delta_k^p$ by alternating quantifiers and by oracles, and prove the two definitions agree"
  - "Place natural problems (minimisation, exact optimisation, games of bounded length) in the hierarchy"
  - "Prove the collapse theorems: $\\Sigma_k^p = \\Pi_k^p$ collapses PH to level $k$, and a PH-complete problem would collapse it"
---

A chip designer hands you a Boolean formula $\phi$ with 40 variables and asks: *is there an equivalent formula with at most 25
gates?* A "yes" seems to have a short certificate, the smaller formula $\psi$, but checking it means confirming that $\psi(x) =
\phi(x)$ for **all** $2^{40}$ inputs, which is a coNP question. So the problem has the shape "there exists $\psi$ such that for all
$x$ ...", one quantifier more than NP. Problems like this are everywhere in optimisation, verification and games, and they live in
the **polynomial hierarchy**: the tower of classes you get by letting quantifiers alternate, or equivalently by giving NP machines
an NP oracle, then an oracle for that, and so on.

## Oracle machines

:::definition Oracle Turing machine
An **oracle Turing machine** $M^{A}$ has an extra **query tape** and three special states. When it enters the query state with a
string $q$ on the query tape, in one step it moves to the YES state if $q \in A$ and to the NO state otherwise. $A$ is the
**oracle**. $\mathsf{P}^{A}$ is the class of languages decided by polynomial-time deterministic oracle machines with oracle $A$,
and $\mathsf{NP}^{A}$ the same for nondeterministic ones. For a class $\mathcal{C}$ with a complete problem $A$, write
$\mathsf{P}^{\mathcal{C}} = \mathsf{P}^{A}$, for example $\mathsf{P}^{\mathsf{NP}} = \mathsf{P}^{\mathsf{SAT}}$.
:::

An oracle is a subroutine you are charged one step for. $\mathsf{P}^{\mathsf{SAT}}$ contains NP (ask the oracle once) and coNP (ask
once and flip the answer), and much more: it can ask many **adaptive** questions, where each question depends on earlier answers.
A typical $\mathsf{P}^{\mathsf{NP}}$ computation is optimisation by binary search.

```python run
from itertools import combinations

def make_clique_oracle(adj):
    """An 'NP oracle' for CLIQUE on a fixed graph: does it have a clique of size >= k? Counts its calls."""
    calls = []
    n = len(adj)
    def has_clique(k):
        calls.append(k)
        if k <= 1:
            return n >= k
        return any(all(adj[u][v] for u, v in combinations(S, 2)) for S in combinations(range(n), k))
    return has_clique, calls

def max_clique_size(n, has_clique):
    lo, hi = 0, n                      # the answer lies in [lo, hi]
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if has_clique(mid):
            lo = mid
        else:
            hi = mid - 1
    return lo

import random
random.seed(1)
n = 12
adj = [[0] * n for _ in range(n)]
for u, v in combinations(range(n), 2):
    if random.random() < 0.5:
        adj[u][v] = adj[v][u] = 1
oracle, calls = make_clique_oracle(adj)
print("maximum clique size:", max_clique_size(n, oracle))
print("oracle questions asked (adaptively):", calls)
```

Four questions, each depending on the answer to the last: $\lceil \log_2 (n+1) \rceil$ adaptive NP queries compute the clique
number. Deciding "the largest clique has size **exactly** $k$" needs only two (non-adaptive) queries: "is there a clique of size
$k$?" (yes) and "is there one of size $k+1$?" (no). Languages that are the intersection of an NP and a coNP language form the class
$\mathsf{DP}$, which sits inside $\mathsf{P}^{\mathsf{NP}}$.

## The hierarchy by quantifiers

:::definition The polynomial hierarchy
For $k \ge 1$, a language $L$ is in $\Sigma_k^p$ if there are a polynomial-time machine $V$ and a polynomial $q$ such that
$$
x \in L \iff \exists y_1\, \forall y_2\, \exists y_3 \cdots Q_k y_k \;\; V(x, y_1, \ldots, y_k) = 1,
$$
where every $y_i$ ranges over strings of length at most $q(|x|)$ and $Q_k$ is $\exists$ if $k$ is odd and $\forall$ if $k$ is even.
$\Pi_k^p$ is the same with the quantifiers starting with $\forall$; equivalently $\Pi_k^p = \mathsf{co}\Sigma_k^p$. Set
$\Sigma_0^p = \Pi_0^p = \mathsf{P}$, $\Delta_{k+1}^p = \mathsf{P}^{\Sigma_k^p}$, and
$$
\mathsf{PH} = \bigcup_{k \ge 0} \Sigma_k^p .
$$
:::

So $\Sigma_1^p = \mathsf{NP}$, $\Pi_1^p = \mathsf{coNP}$, $\Delta_2^p = \mathsf{P}^{\mathsf{NP}}$. Two adjacent quantifiers of the same
kind merge into one (pair up the strings), so only **alternations** count. Adding a dummy quantifier shows

$$
\Sigma_k^p \cup \Pi_k^p \;\subseteq\; \Delta_{k+1}^p \;\subseteq\; \Sigma_{k+1}^p \cap \Pi_{k+1}^p,
$$

and the picture is a ladder:

```text
              Σ3       Π3
                \     /
                  Δ3
                /     \
              Σ2       Π2         Σ2 = NP^NP,  Π2 = coNP^NP
                \     /
                  Δ2              Δ2 = P^NP  ⊇ DP
                /     \
         NP = Σ1       Π1 = coNP
                \     /
                  P
```

The canonical complete problems are quantified formulas with a fixed number of alternations.

:::definition $\Sigma_k\mathsf{SAT}$
$\Sigma_k\mathsf{SAT}$ is the set of true sentences $\exists \vec{x}_1 \forall \vec{x}_2 \cdots Q_k \vec{x}_k\; \phi(\vec{x}_1, \ldots, \vec{x}_k)$,
where $\phi$ is a Boolean formula and each $\vec{x}_i$ a block of variables.
:::

$\Sigma_k\mathsf{SAT}$ is $\Sigma_k^p$-complete. Membership is clear. For hardness, take $L$ with verifier $V$; by the Cook-Levin
construction from theory-281, "$V(x, y_1, \ldots, y_k) = 1$" is equivalent to "$\exists$ a tableau $z$ such that
$\psi_x(y_1, \ldots, y_k, z)$" for a polynomial-size formula $\psi_x$. If the last quantifier $Q_k$ is $\exists$, merge $z$ into it.
If $Q_k$ is $\forall$, use the fact that the tableau is **unique** once the inputs are fixed, so "$V$ accepts" is also equivalent to
"$\forall z$, ($z$ is the correct tableau) $\Rightarrow$ (it accepts)", and merge $z$ into the $\forall$ block. Either way you get a
$\Sigma_k\mathsf{SAT}$ instance. Here is a brute-force evaluator, exponential of course:

```python run
from itertools import product

def eval_blocks(phi, blocks, quants, prefix=()):
    """Evaluate Q1 x1 Q2 x2 ... phi(x1 + x2 + ...), each xi a block of `blocks[i]` bits."""
    if not blocks:
        return phi(prefix)
    combine = any if quants[0] == "E" else all
    return combine(eval_blocks(phi, blocks[1:], quants[1:], prefix + bits)
                   for bits in product((0, 1), repeat=blocks[0]))

# Sigma_2: exists (a, b) for all (c, d): (a or c) and (b or not c) and (a or b or d) and (not a or not d or b)
phi = lambda v: (v[0] or v[2]) and (v[1] or not v[2]) and (v[0] or v[1] or v[3]) and (not v[0] or not v[3] or v[1])
print("Sigma_2 sentence true?", eval_blocks(phi, [2, 2], "EA"))
print("Pi_2 version (for all a,b exists c,d) true?", eval_blocks(phi, [2, 2], "AE"))
print("Sigma_1 (exists everything) true?", eval_blocks(phi, [4], "E"))
```

## Quantifiers equal oracles

The two descriptions of the hierarchy, alternating quantifiers and towers of oracles, coincide. This is the lesson's main theorem.

:::theorem
For every $k \ge 1$: $\Sigma_{k+1}^p = \mathsf{NP}^{\Sigma_k^p}$. In particular $\Sigma_2^p = \mathsf{NP}^{\mathsf{NP}}$.
:::

:::proof
We prove $\Sigma_2^p = \mathsf{NP}^{\mathsf{SAT}}$; the general step is identical with $\Sigma_k\mathsf{SAT}$ as oracle.

($\subseteq$) Let $x \in L \iff \exists y\, \forall z\; V(x, y, z) = 1$. The NP oracle machine guesses $y$, then builds (Cook-Levin)
a formula $\psi_{x,y}$ that is satisfiable iff $\exists z\; V(x, y, z) = 0$, asks the SAT oracle about it, and accepts iff the
answer is NO. Some branch accepts iff some $y$ makes $\forall z\, V = 1$.

($\supseteq$) Let $N$ be a polynomial-time NP oracle machine with oracle SAT. On a computation branch it asks queries
$q_1, \ldots, q_m$ ($m$ polynomial) and receives answers $a_1, \ldots, a_m$. Then $x \in L(N^{\mathsf{SAT}})$ iff

> **there exist** a branch $b$, answers $a_1, \ldots, a_m$, and assignments $w_i$ for every query with $a_i = $ YES, such that
> the branch $b$ given these answers accepts and asks exactly $q_1, \ldots, q_m$, and $w_i$ satisfies $q_i$ whenever $a_i = $ YES;
> and **for all** assignments $u_i$, every query with $a_i = $ NO is falsified by $u_i$.

The YES answers are certified existentially and the NO answers universally, and checking a branch given its answers takes
polynomial time. The statement has the form $\exists \forall$, so $L \in \Sigma_2^p$. $\blacksquare$
:::

The proof shows why a $\Sigma_2$ machine is more than "NP twice": the second quantifier is what lets it **trust** a NO answer.
Since a nondeterministic machine can always negate its oracle's answers, $\mathsf{NP}^{\mathsf{NP}} = \mathsf{NP}^{\mathsf{coNP}}$, so the
oracle's polarity does not matter, but the machine's does: $\mathsf{coNP}^{\mathsf{NP}} = \Pi_2^p$.

:::example Minimum DNF is in $\Sigma_2^p$
**Problem.** MIN-DNF: given a DNF formula $\phi$ (an OR of ANDs of literals) on $n$ variables and a number $k$, is there a DNF with at
most $k$ terms equivalent to $\phi$? Place it in the hierarchy and solve small cases.

**Plan.** Write the definition as a quantifier prefix, then evaluate it by brute force for $n = 3$.

**Solution.**

1. $(\phi, k) \in$ MIN-DNF $\iff \exists \psi\, \forall x\; [\psi \text{ has} \le k \text{ terms and } \psi(x) = \phi(x)]$.
2. $\psi$ has polynomial size (we may assume each term has at most $n$ literals and $k \le |\phi|$), and the bracket is checkable in
   polynomial time. So MIN-DNF $\in \Sigma_2^p$. (Umans proved in 2001 that it is $\Sigma_2^p$-complete.)
3. For a small instance, enumerate the existential choice (sets of $k$ terms) and the universal one (all inputs). Only terms that
   imply $\phi$, called **implicants**, can appear, which prunes the search.

```python run
from itertools import product, combinations

def term_true(term, x):                     # term: 0 = negated, 1 = positive, None = absent
    return all(t is None or t == xi for t, xi in zip(term, x))

def has_dnf_with_k_terms(f, n, k):
    pts = list(product([0, 1], repeat=n))
    implicants = [t for t in product([0, 1, None], repeat=n)
                  if all(f(x) for x in pts if term_true(t, x))]
    for chosen in combinations(implicants, k):                         # exists psi ...
        if all(any(term_true(t, x) for t in chosen) == f(x) for x in pts):   # ... for all x
            return True
    return False

tests = {"majority": lambda x: sum(x) >= 2,
         "parity": lambda x: sum(x) % 2 == 1,
         "x0 or (x1 and x2)": lambda x: x[0] or (x[1] and x[2])}
for name, f in tests.items():
    k = next(k for k in range(9) if has_dnf_with_k_terms(f, 3, k))
    print(f"{name:18} needs {k} terms")
```

**Check.** Majority is $x_0x_1 \lor x_1x_2 \lor x_0x_2$: 3 terms. Parity needs 4, because any term with fewer than 3 literals covers
two inputs of opposite parity. The third function is its own 2-term DNF. All match.
:::

Other natural residents: **succinct** versions of NP problems (where the input is a circuit describing an exponential graph) often
climb a level or more; **two-round games** ("does player 1 have a move such that every reply leaves a position satisfying $P$?") sit in
$\Sigma_2^p$; and with a fixed number $k$ of moves a game sits in $\Sigma_k^p$. Unbounded games go all the way to PSPACE, as theory-281
showed with TQBF.

## Collapse theorems

The levels are believed to be all distinct, but as usual nothing is proved. What *is* proved is that the hierarchy is fragile:
one equality makes everything above it fall.

:::theorem Collapse
If $\Sigma_k^p = \Pi_k^p$ for some $k \ge 1$, then $\mathsf{PH} = \Sigma_k^p$. In particular, if $\mathsf{NP} = \mathsf{coNP}$ then
$\mathsf{PH} = \mathsf{NP}$, and if $\mathsf{P} = \mathsf{NP}$ then $\mathsf{PH} = \mathsf{P}$.
:::

:::proof
We show $\Sigma_{k+1}^p \subseteq \Sigma_k^p$; then induction gives $\Sigma_j^p = \Sigma_k^p$ for all $j \ge k$. Let
$L \in \Sigma_{k+1}^p$:
$$
x \in L \iff \exists y_1 \; \underbrace{\forall y_2 \exists y_3 \cdots Q y_{k+1}\; V(x, y_1, \ldots, y_{k+1})}_{\text{a } \Pi_k^p \text{ predicate of } (x, y_1)}.
$$
The underbraced part defines a language $L' = \{(x, y_1) : \ldots\} \in \Pi_k^p = \Sigma_k^p$, so it can be rewritten as
$\exists z_1 \forall z_2 \cdots Q' z_k\; V'(x, y_1, z_1, \ldots, z_k)$. Substituting, $x \in L \iff \exists y_1 \exists z_1 \forall z_2
\cdots$, and the two adjacent $\exists$ merge into one block. That is a $\Sigma_k^p$ definition of $L$. For the special cases:
$\mathsf{P} = \mathsf{NP}$ implies $\mathsf{NP} = \mathsf{coNP}$ (P is closed under complement), so $\mathsf{PH} = \mathsf{NP} = \mathsf{P}$. $\blacksquare$
:::

:::example If NP = coNP then $\Sigma_2^p$ = NP, concretely
**Problem.** Assume $\mathsf{NP} = \mathsf{coNP}$. Show directly that every $\Sigma_2\mathsf{SAT}$ instance
$\exists \vec{a}\, \forall \vec{b}\; \phi(\vec{a}, \vec{b})$ has an NP certificate.

**Plan.** Use the hypothesis on the inner tautology question, then merge certificates.

**Solution.**

1. The language $\mathsf{TAUT}' = \{(\phi, \vec{a}) : \forall \vec{b}\; \phi(\vec{a}, \vec{b})\}$ is in coNP.
2. By hypothesis it is in NP: there is a polynomial-time verifier $W$ with $(\phi, \vec{a}) \in \mathsf{TAUT}' \iff \exists w\, W(\phi, \vec{a}, w) = 1$.
3. Then the sentence is true $\iff \exists (\vec{a}, w)\; W(\phi, \vec{a}, w) = 1$, a single existential: an NP certificate is the pair $(\vec{a}, w)$.

**Check.** The certificate is polynomial in size and verified in polynomial time, so $\Sigma_2\mathsf{SAT} \in \mathsf{NP}$, and since it is
$\Sigma_2^p$-complete, $\Sigma_2^p = \mathsf{NP}$. This is exactly the induction step of the theorem for $k = 1$.
:::

Two more consequences of the same kind:

* **$\mathsf{PH} \subseteq \mathsf{PSPACE}$**, because a $\Sigma_k^p$ predicate is a quantified formula that can be evaluated by the
  recursive, space-reusing algorithm for TQBF.
* **If PH has a complete problem, it collapses.** A PH-complete language $A$ lies in some $\Sigma_k^p$; every PH language reduces to
  $A$, and $\Sigma_k^p$ is closed under polynomial-time reductions, so $\mathsf{PH} = \Sigma_k^p$. By the same token, $\mathsf{PH} =
  \mathsf{PSPACE}$ would make TQBF land in some $\Sigma_k^p$ and collapse PH. So PH is believed to be a proper part of PSPACE.

:::aside Where PH meets counting and circuits
Two famous results tie PH to the next lessons. **Toda's theorem** (1991) says $\mathsf{PH} \subseteq \mathsf{P}^{\#\mathsf{P}}$: one call to
a *counting* oracle ("how many satisfying assignments?") is as powerful as the whole hierarchy. Its proof uses randomness (lesson 3)
in an essential way. The **Karp-Lipton theorem** (lesson 4) says that if NP has polynomial-size circuits then
$\mathsf{PH} = \Sigma_2^p$, which is why most researchers believe NP does not have small circuits: a collapse of PH is considered
nearly as unlikely as $\mathsf{P} = \mathsf{NP}$. And the **Sipser-Gács-Lautemann theorem** (lesson 3) puts randomised polynomial
time inside $\Sigma_2^p \cap \Pi_2^p$.
:::

:::warning Common mistakes
1. **Counting quantifiers instead of alternations.** $\exists y_1 \exists y_2\, \forall z$ is $\Sigma_2$, not $\Sigma_3$: adjacent
   quantifiers of the same kind merge.
2. **Thinking $\mathsf{NP}^{\mathsf{NP}} = \mathsf{NP}$ "because the oracle is just NP".** An NP machine cannot verify a NO answer from
   its oracle by itself; that needs a universal quantifier, which is the extra power.
3. **Confusing $\Delta_2^p$ with $\Sigma_2^p$.** $\mathsf{P}^{\mathsf{NP}}$ is deterministic with an NP oracle; it contains NP and coNP but is
   not known to contain $\Sigma_2^p$ (and is believed not to).
4. **Unbounded quantified strings.** Every $y_i$ must be polynomially bounded; otherwise the "hierarchy" swallows undecidable
   problems.
5. **Collapsing downwards.** $\Sigma_2^p = \Pi_2^p$ collapses everything **above** level 2 to level 2; it says nothing about whether
   $\mathsf{NP} = \mathsf{coNP}$.
:::

:::quiz Quick check
- q: 'Which class does the sentence form $\exists y_1\, \exists y_2\, \forall z\, \exists w\; V(x, y_1, y_2, z, w)$ define?'
  options: ['$\Sigma_3^p$', '$\Sigma_4^p$', '$\Pi_3^p$', '$\Sigma_2^p$']
  answer: A
  solution: |
    1. Merge $\exists y_1 \exists y_2$ into one existential block.
    2. The pattern is then $\exists \forall \exists$: three alternating blocks starting with $\exists$, which is $\Sigma_3^p$: **A**.
    3. B counts quantifiers rather than blocks; C starts with the wrong quantifier; D drops the last block.
- q: 'What is $\mathsf{coNP}^{\mathsf{NP}}$?'
  options: ['$\Pi_2^p$', '$\Sigma_2^p$', '$\mathsf{P}^{\mathsf{NP}}$', '$\mathsf{coNP}$']
  answer: A
  solution: |
    1. $\mathsf{coNP}^{\mathsf{NP}}$ is the complement class of $\mathsf{NP}^{\mathsf{NP}} = \Sigma_2^p$ (complementing the machine's acceptance, the oracle stays the same).
    2. The complement of $\Sigma_2^p$ is $\Pi_2^p$: **A**.
- q: 'Suppose someone proves $\Sigma_3^p = \Pi_3^p$. Which follow? Select all that apply.'
  type: multi
  options: ['$\mathsf{PH} = \Sigma_3^p$', '$\Sigma_5^p = \Sigma_3^p$', '$\mathsf{NP} = \mathsf{coNP}$', '$\mathsf{PH} \ne \mathsf{PSPACE}$ is then proved']
  answer: [A, B]
  solution: |
    1. The collapse theorem gives $\mathsf{PH} = \Sigma_3^p$ (A), hence every higher level equals $\Sigma_3^p$ (B).
    2. Nothing follows about lower levels, so C does not follow.
    3. D does not follow either: PSPACE could still equal $\Sigma_3^p$, which is consistent with a collapse at level 3.
- q: 'How many oracle queries does binary search use to find the clique number of an $n$-vertex graph with a CLIQUE oracle?'
  options: ['About $\log_2 n$, chosen adaptively', 'Exactly 2', 'About $n$', 'One']
  answer: A
  solution: |
    1. The clique number lies in $\{0, \ldots, n\}$; each query halves the range of candidates.
    2. So about $\log_2 (n+1)$ queries, each depending on earlier answers: **A**. Two queries (B) suffice to *check* a claimed value $k$, which is the DP problem, not to find it.
:::

## Exercises

:::exercise [easy] Evaluate a $\Sigma_2$ sentence
Write `sigma2(phi, n1, n2)` that returns whether $\exists a \in \{0,1\}^{n_1}\, \forall b \in \{0,1\}^{n_2}\; \phi(a, b)$, where `phi`
takes two tuples of bits. Also write `pi2(phi, n1, n2)` for $\forall a\, \exists b$.

```python starter
from itertools import product

def sigma2(phi, n1, n2):
    pass

def pi2(phi, n1, n2):
    pass
```

```python tests
assert sigma2(lambda a, b: a[0] == 1 or b[0] == 1, 1, 1) is True
assert sigma2(lambda a, b: a[0] == b[0], 1, 1) is False
assert pi2(lambda a, b: a[0] == b[0], 1, 1) is True
assert pi2(lambda a, b: a[0] != a[1] and b[0] == 1, 2, 1) is False
assert sigma2(lambda a, b: sum(a) >= sum(b), 3, 3) is True
assert pi2(lambda a, b: (sum(a) + sum(b)) % 2 == 0, 3, 2) is True
assert sigma2(lambda a, b: True, 0, 2) is True and pi2(lambda a, b: False, 0, 0) is False
```

:::solution
```python
from itertools import product

def sigma2(phi, n1, n2):
    return any(all(phi(a, b) for b in product((0, 1), repeat=n2))
               for a in product((0, 1), repeat=n1))

def pi2(phi, n1, n2):
    return all(any(phi(a, b) for b in product((0, 1), repeat=n2))
               for a in product((0, 1), repeat=n1))
```
The quantifier prefix becomes nested `any`/`all`. The order matters: in the second test no single `a` works for every `b`, but in
the third every `a` has a matching `b`. With zero bits, `product` yields one empty tuple, so the quantifier is over a single
empty assignment, which is the correct convention.
:::
:::

:::exercise [easy] Place the problem
Give the lowest level of the hierarchy (among P, NP, coNP, DP, $\Delta_2^p$, $\Sigma_2^p$, $\Pi_2^p$) that obviously contains each
problem, with the quantifier form that shows it.

1. TAUT: is formula $\phi$ true under every assignment?
2. EXACT-CLIQUE: is the largest clique of $G$ of size exactly $k$?
3. MIN-FORMULA: is there **no** formula smaller than $\phi$ that is equivalent to it?
4. UNIQUE-SAT: does $\phi$ have exactly one satisfying assignment?
5. Is there a set of $k$ vertices that meets every triangle of $G$? (triangle hitting set)

:::solution
1. **coNP**: $\forall x\; \phi(x)$.
2. **DP**: "$\exists$ a $k$-clique" (NP) and "$\lnot \exists$ a $(k+1)$-clique" (coNP).
3. **$\Pi_2^p$**: $\forall \psi$ smaller $\exists x\; \psi(x) \ne \phi(x)$. (It is coNP-hard; whether it is $\Pi_2^p$-complete is a long-studied question.)
4. **DP**: "$\exists$ a satisfying assignment" and "$\lnot \exists$ two distinct satisfying assignments".
5. **NP**: guess the $k$ vertices; checking all $O(n^3)$ triangles takes polynomial time, so the "for all triangles" is a polynomial
   loop, not a quantifier over exponentially many objects. Not every "for all" climbs the hierarchy.
:::
:::

:::exercise [medium] Optimisation with an oracle
Write `clique_number(n, oracle)` that finds the size of a largest clique using only calls `oracle(k)` (which says whether the graph
has a clique of size at least `k`), with **at most** $\lceil \log_2 (n+1) \rceil$ calls. Then write `exact_clique(n, oracle, k)`
deciding "the clique number is exactly $k$" with at most 2 calls.

```python starter
def clique_number(n, oracle):
    pass

def exact_clique(n, oracle, k):
    pass
```

```python tests
import math
from itertools import combinations
import random

def make(adj):
    calls = []
    n = len(adj)
    def oracle(k):
        calls.append(k)
        if k <= 1:
            return n >= k
        return any(all(adj[u][v] for u, v in combinations(S, 2)) for S in combinations(range(n), k))
    return oracle, calls

random.seed(5)
for trial in range(30):
    n = random.randint(0, 9)
    adj = [[0] * n for _ in range(n)]
    for u, v in combinations(range(n), 2):
        if random.random() < 0.6:
            adj[u][v] = adj[v][u] = 1
    truth = max([k for k in range(n + 1) if k <= 1 and n >= k or
                 any(all(adj[a][b] for a, b in combinations(S, 2)) for S in combinations(range(n), k))])
    oracle, calls = make(adj)
    assert clique_number(n, oracle) == truth, f"n={n}"
    assert len(calls) <= math.ceil(math.log2(n + 1)), f"too many calls: {len(calls)}"
    for k in range(n + 1):
        oracle, calls = make(adj)
        assert exact_clique(n, oracle, k) == (k == truth)
        assert len(calls) <= 2
```

:::hint
Keep an interval `[lo, hi]` known to contain the answer, starting with `[0, n]`; query the upper middle `mid = (lo + hi + 1) // 2`.
For `exact_clique`, the answer is yes iff `oracle(k)` and not `oracle(k + 1)`.
:::

:::solution
```python
def clique_number(n, oracle):
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if oracle(mid):
            lo = mid
        else:
            hi = mid - 1
    return lo

def exact_clique(n, oracle, k):
    return oracle(k) and not oracle(k + 1)
```
Each query at least halves the number of candidates in $[lo, hi]$, which starts at $n + 1$, so at most
$\lceil \log_2(n+1) \rceil$ queries are made. This shows that computing the clique number is in $\mathsf{FP}^{\mathsf{NP}}$ with logarithmically
many queries. `exact_clique` is the DP pattern: one NP question answered yes and one answered no.
:::
:::

:::exercise [medium] The ladder of inclusions
Prove that $\Sigma_k^p \cup \Pi_k^p \subseteq \Delta_{k+1}^p \subseteq \Sigma_{k+1}^p \cap \Pi_{k+1}^p$.

:::hint
For the first inclusion, a $\mathsf{P}$ machine with a $\Sigma_k^p$ oracle can ask about its own input. For the second, $\mathsf{P}^{A} \subseteq \mathsf{NP}^{A}$,
and $\mathsf{P}^{A}$ is closed under complement.
:::

:::solution
1. Let $L \in \Sigma_k^p$. The machine $\mathsf{P}^{L}$ that asks "$x \in L$?" and copies the answer decides $L$, so
   $L \in \mathsf{P}^{\Sigma_k^p} = \Delta_{k+1}^p$. For $L \in \Pi_k^p$, its complement $\bar{L}$ is in $\Sigma_k^p$; ask about $\bar{L}$ and flip.
2. $\Delta_{k+1}^p = \mathsf{P}^{\Sigma_k^p} \subseteq \mathsf{NP}^{\Sigma_k^p} = \Sigma_{k+1}^p$ (a deterministic machine is a special nondeterministic one,
   and the theorem of this lesson identifies $\mathsf{NP}^{\Sigma_k^p}$ with $\Sigma_{k+1}^p$).
3. $\mathsf{P}^{A}$ is closed under complement (flip the final answer), so $\Delta_{k+1}^p = \mathsf{co}\Delta_{k+1}^p \subseteq \mathsf{co}\Sigma_{k+1}^p = \Pi_{k+1}^p$.
4. Together: $\Delta_{k+1}^p \subseteq \Sigma_{k+1}^p \cap \Pi_{k+1}^p$.
:::
:::

:::exercise [hard] Minimum DNF size
Write `min_dnf_terms(f, n)`: the smallest number of terms of a DNF equivalent to the Boolean function `f` (a function of an
$n$-tuple of bits). The constant-false function needs 0 terms and the constant-true function 1 (the empty term). Your search must
use the $\exists\forall$ structure: choose terms, then check all inputs. Make it fast enough for $n \le 4$ by using only implicants.

```python starter
from itertools import product, combinations

def min_dnf_terms(f, n):
    pass
```

```python tests
assert min_dnf_terms(lambda x: False, 3) == 0
assert min_dnf_terms(lambda x: True, 3) == 1
assert min_dnf_terms(lambda x: sum(x) >= 2, 3) == 3
assert min_dnf_terms(lambda x: sum(x) % 2 == 1, 3) == 4
assert min_dnf_terms(lambda x: sum(x) % 2 == 0, 4) == 8
assert min_dnf_terms(lambda x: x[0] or (x[1] and x[2]), 3) == 2
assert min_dnf_terms(lambda x: (x[0] and x[1]) or (x[2] and x[3]), 4) == 2
assert min_dnf_terms(lambda x: x[0] != x[1], 2) == 2
```

:::hint
A term is a tuple over `{0, 1, None}`. A term that is true at some point where `f` is false can never appear in an equivalent DNF,
so keep only the implicants. A further big saving: you only need **prime** implicants (implicants with no removable literal), since
replacing a term by a prime implicant containing it keeps the DNF correct and the count the same. Then try $k = 0, 1, 2, \ldots$ in
order.
:::

:::solution
```python
from itertools import product, combinations

def min_dnf_terms(f, n):
    pts = list(product((0, 1), repeat=n))
    ones = [x for x in pts if f(x)]
    def covers(t, x):
        return all(ti is None or ti == xi for ti, xi in zip(t, x))
    implicants = [t for t in product((0, 1, None), repeat=n)
                  if all(f(x) for x in pts if covers(t, x))]
    def prime(t):
        for i in range(n):
            if t[i] is not None:
                bigger = t[:i] + (None,) + t[i + 1:]
                if bigger in impl_set:
                    return False
        return True
    impl_set = set(implicants)
    primes = [t for t in implicants if prime(t)]
    for k in range(len(ones) + 1):
        for chosen in combinations(primes, k):                         # exists
            if all(any(covers(t, x) for t in chosen) for x in ones):   # for all true points
                return k
```
Because every chosen term is an implicant, the DNF can never be true where `f` is false, so the universal check only needs the
true points. Restricting to prime implicants is safe: each term of a minimum DNF can be enlarged to a prime implicant without
changing the function or the number of terms. Parity on 4 variables needs all 8 minterms, since every implicant of parity is a
full minterm. The search is still exponential, as you should expect for a $\Sigma_2^p$-complete problem.
:::
:::

:::exercise [hard] PH inside PSPACE, and the price of a complete problem
Prove: (a) $\mathsf{PH} \subseteq \mathsf{PSPACE}$; (b) if $\mathsf{PH} = \mathsf{PSPACE}$ then PH collapses to some finite level;
(c) if PH has a complete language under polynomial-time reductions, then PH collapses.

:::solution
(a) Let $L \in \Sigma_k^p$ with $x \in L \iff \exists y_1 \forall y_2 \cdots Q y_k\; V(x, \vec y) = 1$. Evaluate the quantifiers by
recursion: for $\exists y_1$, loop over all strings $y_1$ of length at most $q(|x|)$, evaluate the rest recursively, and return
true if any call does; $\forall$ is the same with "all". The recursion depth is $k$, each level stores one string of polynomial
length, and the space for one call is reused by the next. Running $V$ takes polynomial space. So $L \in \mathsf{PSPACE}$.

(b) TQBF is PSPACE-complete. If $\mathsf{PSPACE} = \mathsf{PH}$ then $\mathsf{TQBF} \in \Sigma_k^p$ for some $k$ (PH is a union of the
levels). Every PSPACE language reduces to TQBF in polynomial time and $\Sigma_k^p$ is closed under such reductions (compose the
reduction with the verifier), so $\mathsf{PSPACE} \subseteq \Sigma_k^p$, hence $\mathsf{PH} = \Sigma_k^p$.

(c) The same argument with the PH-complete language $A$ in place of TQBF: $A \in \Sigma_k^p$ for some $k$, every language in PH
reduces to $A$, so $\mathsf{PH} \subseteq \Sigma_k^p$.

Since PH is believed infinite, (b) and (c) say that PH is believed to be strictly inside PSPACE and to have no complete problems,
even though each level $\Sigma_k^p$ has one.
:::
:::

:::summary
- An **oracle** answers membership questions in one step; $\mathsf{P}^{\mathsf{NP}}$ does adaptive optimisation (binary search), and DP is "one NP yes plus one NP no".
- $\Sigma_k^p$ is defined by $k$ **alternating** polynomially bounded quantifiers over a polynomial-time predicate; $\Pi_k^p$ is its complement; PH is their union.
- **Quantifiers equal oracles**: $\Sigma_{k+1}^p = \mathsf{NP}^{\Sigma_k^p}$; the universal quantifier is what certifies the oracle's NO answers.
- $\Sigma_k\mathsf{SAT}$ is $\Sigma_k^p$-complete; MIN-DNF is a natural $\Sigma_2^p$-complete problem; bounded games sit at finite levels.
- **Collapse**: $\Sigma_k^p = \Pi_k^p$ implies $\mathsf{PH} = \Sigma_k^p$; $\mathsf{P} = \mathsf{NP}$ implies $\mathsf{PH} = \mathsf{P}$.
- $\mathsf{PH} \subseteq \mathsf{PSPACE}$, and a PH-complete problem or $\mathsf{PH} = \mathsf{PSPACE}$ would collapse PH; PH is believed infinite.
:::
