---
title: "Interactive proofs"
minutes: 160
objectives:
  - "Define interactive proof systems, completeness and soundness, the class IP, and the public-coin classes AM and MA"
  - "Analyse the private-coin protocol for graph non-isomorphism"
  - "Arithmetise Boolean formulas and run the sum-check protocol, proving its soundness bound"
  - "Explain why $\\mathsf{IP} = \\mathsf{PSPACE}$: the protocol for counting, the extension to quantified formulas, and $\\mathsf{IP} \\subseteq \\mathsf{PSPACE}$"
---

A colleague claims that two graphs on 100 vertices are **not** isomorphic. If they were isomorphic, a mapping of the vertices would
be a short, checkable proof; but "no mapping works" has no known short proof, since there are $100!$ mappings. Here is what you can do
instead. Secretly pick one of the two graphs at random, shuffle its vertices, and show the shuffled graph to your colleague: "which one
did I start from?" If the graphs really are different, your colleague (with unlimited computing power) can always tell. If they are
isomorphic, the shuffled graph carries no information about your choice, and your colleague can only guess. After 20 correct answers
you are convinced, with error at most one in a million. This is an **interactive proof**: a conversation, with randomness, that
convinces a weak verifier of something that has no short static proof. The surprise of this lesson is how far it goes: interaction
captures all of PSPACE.

## Interactive proof systems

:::definition Interactive proof
An **interactive proof system** for a language $L$ is a pair of interacting algorithms: a **verifier** $V$, which is probabilistic
and polynomial-time, and a **prover** $P$, which is computationally unbounded. They exchange polynomially many messages of polynomial
length on a common input $x$, after which $V$ accepts or rejects. We require:

* **Completeness:** if $x \in L$ then $\Pr[V \text{ accepts after interacting with } P] \ge 2/3$.
* **Soundness:** if $x \notin L$ then for **every** prover $P^*$, $\Pr[V \text{ accepts after interacting with } P^*] \le 1/3$.

$\mathsf{IP}$ is the class of languages with interactive proof systems.
:::

Soundness quantifies over all provers, honest or malicious, so the verifier must be suspicious of everything. As with BPP, the
constants are arbitrary: repeating the protocol (sequentially, or in parallel, which needs an argument) drives both errors down
exponentially.

Both ingredients are necessary:

* **Without randomness**, $\mathsf{IP} = \mathsf{NP}$. A deterministic verifier's questions are predictable, so the prover could write down the
  whole conversation in advance, and the transcript is an NP certificate (exercise 4).
* **Without interaction**, a probabilistic verifier reading a single message from the prover gives the class $\mathsf{MA}$ (Merlin sends,
  Arthur checks with coins), which is in $\Sigma_2^p \cap \Pi_2^p$ by the same proof as Sipser-Gács-Lautemann.

The names come from Babai: **Arthur** is the coin-flipping verifier and **Merlin** the all-powerful prover. In **public-coin**
protocols Arthur's messages are just his random bits; $\mathsf{AM}$ is the class of two-message protocols where Arthur sends coins and
Merlin answers. Goldwasser and Sipser (1986) proved that private coins buy nothing essential: any $k$-round private-coin protocol can
be simulated by a $(k+2)$-round public-coin one.

## Graph non-isomorphism

Let $\mathrm{GNI} = \{(G_0, G_1) : G_0 \not\cong G_1\}$. GNI is in coNP but not known to be in NP.

:::definition Protocol for GNI (Goldreich, Micali and Wigderson, 1986)
1. $V$ picks $b \in \{0, 1\}$ and a permutation $\pi$ of the vertices, both uniformly at random, and sends $H = \pi(G_b)$.
2. $P$ replies with a bit $b'$.
3. $V$ accepts iff $b' = b$.
:::

**Completeness.** If $G_0 \not\cong G_1$, then $H$ is isomorphic to exactly one of them, and an unbounded prover finds which, so
$b' = b$ always.

**Soundness.** If $G_0 \cong G_1$, then $\pi(G_0)$ for random $\pi$ and $\pi(G_1)$ for random $\pi$ have exactly the **same**
distribution (a random relabelling of the same isomorphism class). So $H$ is independent of $b$, and any prover is right with
probability exactly $1/2$. Repeating $k$ times in parallel and accepting only if all answers are right gives soundness error $2^{-k}$.

```python run
import random
from itertools import permutations

def relabel(edges, perm):
    return frozenset(frozenset((perm[u], perm[v])) for u, v in edges)

def isomorphic(n, E1, E2):
    A = {frozenset(e) for e in E1}
    return any(relabel(E2, p) == A for p in permutations(range(n)))

def honest_prover(n, G0, G1, H):
    return 0 if isomorphic(n, [tuple(e) for e in H], G0) else 1

def run_protocol(n, G0, G1, prover, rounds, rng):
    for _ in range(rounds):
        b = rng.randint(0, 1)
        perm = list(range(n)); rng.shuffle(perm)
        H = relabel([G0, G1][b], perm)
        if prover(n, G0, G1, H) != b:
            return False
    return True

rng = random.Random(0)
n = 6
path = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)]
star = [(0, 1), (0, 2), (0, 3), (0, 4), (0, 5)]
path2 = [(3, 0), (0, 5), (5, 1), (1, 2), (2, 4)]            # another path: isomorphic to `path`

print("non-isomorphic pair, honest prover, 10 rounds:", run_protocol(n, path, star, honest_prover, 10, rng))
wins = sum(run_protocol(n, path, path2, honest_prover, 1, rng) for _ in range(2000))
print(f"isomorphic pair: the prover answers one round correctly {wins / 2000:.3f} of the time (theory: 1/2)")
wins10 = sum(run_protocol(n, path, path2, honest_prover, 10, rng) for _ in range(2000))
print(f"isomorphic pair: the prover survives 10 rounds {wins10} times out of 2000 (theory: about 2)")
```

On the isomorphic pair the "honest" prover's rule always answers 0 (since $H$ is isomorphic to $G_0$), and it is right exactly when
$V$ happened to pick $b = 0$. No cleverer strategy exists, because $H$ carries no information about $b$.

:::aside Why this protocol matters for graph isomorphism
Goldwasser and Sipser's transformation puts GNI in AM. Boppana, Håstad and Zachos (1987) showed that if coNP $\subseteq$ AM then the
polynomial hierarchy collapses to $\Sigma_2^p$. So if graph isomorphism were NP-complete, GNI would be coNP-complete and in AM, and PH
would collapse. This is one of the main pieces of evidence that graph isomorphism is **not** NP-complete, consistent with Babai's
(2015) quasipolynomial-time algorithm for it.
:::

## Arithmetisation and the sum-check protocol

To go beyond special problems like GNI, Lund, Fortnow, Karloff and Nisan (1990) turned logic into algebra. **Arithmetisation** maps a
Boolean formula $\phi$ to a polynomial $p_\phi$ over a finite field $\mathbb{F}$ that agrees with $\phi$ on $\{0,1\}$ inputs:

$$
x \land y \mapsto xy, \qquad \lnot x \mapsto 1 - x, \qquad x \lor y \mapsto 1 - (1-x)(1-y).
$$

For a 3CNF $\phi = C_1 \land \cdots \land C_m$, each clause becomes $1 - \prod_{\ell \in C_j} (1 - \ell)$ (with $\ell = x_i$ or $1 - x_i$),
and $p_\phi$ is the product over clauses. It has polynomial size, degree at most $m$ in each variable, and can be evaluated at **any**
point of $\mathbb{F}^n$ in polynomial time. The number of satisfying assignments is

$$
\#\phi = \sum_{x \in \{0,1\}^n} p_\phi(x),
$$

:::example Arithmetising a small formula
**Problem.** Arithmetise $\phi = (x_1 \lor x_2) \land (\lnot x_1 \lor x_3)$, count its satisfying assignments by summing the polynomial
over $\{0,1\}^3$, and evaluate the polynomial at the non-Boolean point $(2, 3, 5)$ over $\mathbb{F}_{7}$.

**Plan.** Translate clause by clause, then multiply.

**Solution.**

1. $x_1 \lor x_2 \mapsto 1 - (1-x_1)(1-x_2)$ and $\lnot x_1 \lor x_3 \mapsto 1 - x_1(1 - x_3)$ (the negated literal $1 - x_1$ contributes
   the factor $1 - (1 - x_1) = x_1$).
2. $p_\phi = \big(1 - (1-x_1)(1-x_2)\big)\big(1 - x_1(1-x_3)\big)$, of degree at most 2 in $x_1$ and 1 in the others.
3. Sum over the cube. If $x_1 = 0$: the second factor is 1 and the first is $x_2$, so the 4 points contribute $0 + 0 + 1 + 1 = 2$. If
   $x_1 = 1$: the first factor is 1 and the second is $x_3$, contributing $0 + 1 + 0 + 1 = 2$. Total: $4$.
4. At $(2, 3, 5)$: first factor $1 - (-1)(-2) = -1$, second factor $1 - 2(-4) = 9$, product $-9 \equiv 5 \pmod 7$.

**Check.** Direct enumeration: $x_1 = 0$ needs $x_2 = 1$ (2 assignments), $x_1 = 1$ needs $x_3 = 1$ (2 assignments), so 4, as the sum
says. The value 5 at a non-Boolean point has no logical meaning, but it is exactly what the verifier will compute at the end of
sum-check.
:::

This is a sum of $2^n$ terms. The **sum-check protocol** lets a prover convince a verifier of the value of such a sum while the verifier
evaluates the polynomial **once**.

:::definition Sum-check protocol
Common input: a polynomial $g : \mathbb{F}^n \to \mathbb{F}$ of degree at most $d$ in each variable (the verifier can evaluate it), and a
claimed value $H$ of $\sum_{x \in \{0,1\}^n} g(x)$. Set $c_0 = H$. For rounds $i = 1, \ldots, n$:

1. $P$ sends a univariate polynomial $s_i(X)$ of degree at most $d$ (as $d + 1$ coefficients or values), claimed to equal
   $$
   S_i(X) = \sum_{x_{i+1}, \ldots, x_n \in \{0,1\}} g(r_1, \ldots, r_{i-1}, X, x_{i+1}, \ldots, x_n).
   $$
2. $V$ rejects unless $s_i(0) + s_i(1) = c_{i-1}$. Then $V$ picks $r_i \in \mathbb{F}$ uniformly at random, sends it, and sets
   $c_i = s_i(r_i)$.

Finally $V$ accepts iff $g(r_1, \ldots, r_n) = c_n$.
:::

:::theorem Sum-check is complete and sound
If $H$ is correct, the honest prover is accepted with probability 1. If $H$ is wrong, every prover is accepted with probability at most
$nd/|\mathbb{F}|$.
:::

:::proof
*Completeness:* the honest $s_i = S_i$ satisfies $S_i(0) + S_i(1) = S_{i-1}(r_{i-1})$ (with $S_0(\cdot) = H$) by definition, and
$S_n(r_n) = g(r_1, \ldots, r_n)$.

*Soundness:* call round $i$ **wrong** if $c_{i-1} \ne S_{i-1}(r_{i-1})$, that is, the claim the prover must defend is false (round 1
is wrong because $H$ is). In a wrong round, $s_i(0) + s_i(1) = c_{i-1} \ne S_i(0) + S_i(1)$, so $s_i \ne S_i$ as polynomials (if the
prover sent $s_i = S_i$, the check fails and $V$ rejects). Two distinct polynomials of degree at most $d$ agree on at most $d$ points,
so $\Pr_{r_i}[s_i(r_i) = S_i(r_i)] \le d/|\mathbb{F}|$. Unless that happens, round $i+1$ is again wrong. If every round is wrong, then at
the end $c_n = s_n(r_n) \ne S_n(r_n) = g(r)$ and $V$ rejects. So the prover escapes only if in some round $r_i$ hits one of at most $d$
agreement points; by the union bound, with probability at most $nd/|\mathbb{F}|$. $\blacksquare$
:::

With $|\mathbb{F}| \ge 3nd$, soundness error is at most $1/3$; a prime of polynomially many bits makes it exponentially small. Here is
the whole protocol, with an honest prover and a **smart cheater** that, in each round, sends a wrong polynomial chosen so that it
agrees with the true one at $d$ points, hoping that $V$'s random $r_i$ lands on one of them:

```python run
import random
from itertools import product

def lagrange_eval(vals, r, p):
    """vals[k] = s(k) for k = 0..d. Return s(r) mod p by Lagrange interpolation."""
    total = 0
    for k in range(len(vals)):
        num = den = 1
        for j in range(len(vals)):
            if j != k:
                num = num * (r - j) % p
                den = den * (k - j) % p
        total = (total + vals[k] * num * pow(den, p - 2, p)) % p
    return total

def arithmetise(clauses, p):
    def g(x):
        val = 1
        for clause in clauses:
            miss = 1
            for lit in clause:
                v = x[abs(lit) - 1]
                miss = miss * ((1 - v) if lit > 0 else v) % p
            val = val * (1 - miss) % p
        return val
    return g

def partial_sum(g, prefix, n, p):
    return sum(g(prefix + list(b)) for b in product((0, 1), repeat=n - len(prefix))) % p

def honest(g, n, d, p):
    return lambda prefix, claim: [partial_sum(g, prefix + [X], n, p) for X in range(d + 1)]

def cheater(g, n, d, p):
    def message(prefix, claim):
        true = [partial_sum(g, prefix + [X], n, p) for X in range(d + 1)]
        delta = (claim - true[0] - true[1]) % p
        if delta == 0:
            return true                       # the claim is true again: play honestly
        def e(X):                            # a degree-d "error" polynomial with roots 2, ..., d+1
            out = 1
            for a in range(2, d + 2):
                out = out * (X - a) % p
            return out
        alpha = delta * pow((e(0) + e(1)) % p, p - 2, p) % p
        return [(true[X] + alpha * e(X)) % p for X in range(d + 1)]
    return message

def sumcheck(g, n, d, p, H, prover, rng):
    claim, prefix = H % p, []
    for _ in range(n):
        vals = prover(prefix, claim)
        if len(vals) != d + 1 or (vals[0] + vals[1]) % p != claim:
            return False
        r = rng.randrange(p)
        claim, prefix = lagrange_eval(vals, r, p), prefix + [r]
    return g(prefix) % p == claim            # the verifier's single evaluation of g

clauses = [(1, 2, -3), (-1, 3, 4), (2, -4, 5), (-2, -3, -5), (1, 4, 5)]
n, d = 5, len(clauses)
rng = random.Random(0)
for p in [31, 101, 1009]:
    g = arithmetise(clauses, p)
    H = partial_sum(g, [], n, p)
    ok = all(sumcheck(g, n, d, p, H, honest(g, n, d, p), rng) for _ in range(20))
    trials = 2000
    wins = sum(sumcheck(g, n, d, p, H + 1, cheater(g, n, d, p), rng) for _ in range(trials))
    exact = 1 - (1 - d / p) ** n                 # this cheater escapes iff some r_i hits one of its d roots
    print(f"p = {p:5}: count {H}; honest accepted: {ok}; cheater claiming {H + 1} wins {wins / trials:.3f}"
          f"  (its exact chance {exact:.3f}; bound nd/p = {n * d / p:.3f})")
```

This cheater escapes exactly when some $r_i$ lands on one of its $d$ planted agreement points, so its chance is $1 - (1 - d/p)^n$,
just under the bound $nd/|\mathbb{F}|$ when that bound is small: the analysis is essentially tight, and with a field of a few thousand
elements cheating already becomes rare. (The measured rates differ from the exact ones only by sampling noise.)

:::example One round of sum-check by hand
**Problem.** Over $\mathbb{F}_{11}$, let $g(x_1, x_2) = 2x_1 x_2 + x_2 + 3$. Run sum-check on the claim $H = \sum_{x \in \{0,1\}^2} g(x)$
with the honest prover and verifier randomness $r_1 = 5$, $r_2 = 7$.

**Plan.** Compute $H$, then each $s_i$, then the checks.

**Solution.**

1. $g(0,0) = 3$, $g(0,1) = 4$, $g(1,0) = 3$, $g(1,1) = 6$, so $H = 16 \equiv 5 \pmod{11}$.
2. Round 1: $s_1(X) = g(X, 0) + g(X, 1) = 3 + (2X + 4) = 2X + 7$. Check: $s_1(0) + s_1(1) = 7 + 9 = 16 \equiv 5 = H$. ✓.
3. $V$ picks $r_1 = 5$: $c_1 = s_1(5) = 17 \equiv 6$.
4. Round 2: $s_2(X) = g(5, X) = 10X + X + 3 = 11X + 3 \equiv 3$. Check: $s_2(0) + s_2(1) = 3 + 3 = 6 = c_1$. ✓.
5. $V$ picks $r_2 = 7$: $c_2 = s_2(7) = 3$. Final check: $g(5, 7) = 2 \cdot 35 + 7 + 3 = 80 \equiv 3$. ✓ Accept.

**Check.** If the prover had claimed $H = 6$, it would have to send some $s_1$ with $s_1(0) + s_1(1) = 6$, which differs from $2X + 7$;
a degree-1 polynomial differing from $2X+7$ agrees with it at no more than one point, so $V$ catches the lie in round 1 unless $r_1$
hits that one point, probability at most $1/11$, and then must survive round 2 in the same way.
:::

## IP = PSPACE

Sum-check immediately shows that **counting** has interactive proofs: $\#\mathsf{SAT}$ (given $\phi$ and $k$, does $\phi$ have exactly $k$
satisfying assignments?) is in IP, hence $\mathsf{coNP} \subseteq \mathsf{IP}$ (take $k = 0$) and, by Toda's theorem, $\mathsf{PH} \subseteq \mathsf{IP}$.
Within weeks, Shamir closed the gap.

:::theorem Shamir (1990), building on Lund, Fortnow, Karloff and Nisan
$\mathsf{IP} = \mathsf{PSPACE}$.
:::

**$\mathsf{IP} \subseteq \mathsf{PSPACE}$.** Fix the verifier $V$ and input $x$. The best possible acceptance probability, over all provers,
can be computed by recursion over the tree of partial transcripts: at a node where $V$ speaks, average over $V$'s random choices;
at a node where $P$ speaks, take the maximum over $P$'s possible messages. The tree has exponential size but polynomial depth, and
the recursion reuses space (exactly as for TQBF in theory-281), so it runs in polynomial space. Accept iff the value is at least $2/3$
(exercise 6 fills in the details).

**$\mathsf{PSPACE} \subseteq \mathsf{IP}$.** Give a protocol for TQBF. Arithmetise $\Phi = Q_1 x_1 \cdots Q_n x_n\, \phi$ with
$$
\forall x_i\; \mapsto\; \prod_{x_i \in \{0,1\}}, \qquad \exists x_i\; \mapsto\; \coprod_{x_i \in \{0,1\}} \text{ where } a \amalg b = 1 - (1-a)(1-b).
$$
On Boolean values this computes the truth value of $\Phi$, so $\Phi$ is true iff the resulting number is 1. The verifier peels off one
operator per round exactly as in sum-check: the prover sends the univariate polynomial obtained by stripping the outermost operator,
the verifier checks consistency with the current claim (now $s(0) s(1)$ or $s(0) \amalg s(1)$ instead of $s(0) + s(1)$) and substitutes
a random field element. The one new difficulty is **degree**: each $\prod$ can double the degree in the remaining variables, so after
$n$ operators the univariate polynomials could have degree $2^n$, too long to send. Shamir's fix is a **linearisation** operator
$L_i$ that replaces $g$ by the polynomial that is linear in $x_i$ and agrees with $g$ when $x_i \in \{0, 1\}$:
$$
L_i\, g = x_i\, g(\ldots, 1, \ldots) + (1 - x_i)\, g(\ldots, 0, \ldots).
$$
Since only Boolean values of the variables are ever "summed over", inserting $L_1 L_2 \cdots L_i$ after each quantifier does not change
the final value but keeps every degree at most 2. Each $L_i$ is itself peeled off in a round of the same kind (with check
$s(r) = r\,s'(1) + (1 - r) s'(0)$). There are $O(n^2)$ operators in all, each round has soundness error $O(n/|\mathbb{F}|)$ at worst, and a field whose
elements have polynomially many bits makes the total error small. $\blacksquare$ (sketch)

This was a landmark for another reason: $\mathsf{IP} = \mathsf{PSPACE}$ **does not relativise** (there is an oracle $A$ with
$\mathsf{coNP}^A \not\subseteq \mathsf{IP}^A$), so arithmetisation is a technique that escapes the first barrier of lesson 7, although not the
third.

:::aside Beyond one prover
With **two** provers who cannot communicate (the verifier can cross-examine them like suspects in separate rooms), the class becomes
$\mathsf{MIP} = \mathsf{NEXP}$ (Babai, Fortnow and Lund, 1991). Scaling that result down, the verifier only needs to read a few bits of a
fixed proof, which is the PCP theorem of the next lesson. If the two provers share quantum entanglement, the class $\mathsf{MIP}^*$ was
shown in 2020 to equal RE, the class of recursively enumerable languages, which also resolved Connes' embedding problem in operator
algebras. Interactive proofs are also the theoretical base of practical **zero-knowledge** proofs and **succinct arguments** used to
verify computations outsourced to untrusted servers; sum-check is at the heart of many of them.
:::

:::warning Common mistakes
1. **Requiring soundness only against the honest prover.** Soundness must hold against **every** prover, including ones that adapt to
   the verifier's messages.
2. **Revealing the coins in the GNI protocol.** If the prover sees $b$ or $\pi$, it can always answer correctly; the soundness relies on
   private coins. (Public-coin protocols for GNI exist, but they are different protocols.)
3. **Arithmetising OR as $x + y$.** That gives $2$ on input $(1,1)$; use $1 - (1-x)(1-y)$.
4. **Using a field that is too small.** The soundness error of sum-check is $nd/|\mathbb{F}|$; with $|\mathbb{F}| \le nd$ it guarantees nothing.
5. **Forgetting degree control in the TQBF protocol.** Without linearisation, products double degrees and the prover's messages become
   exponentially long.
6. **Thinking $\mathsf{IP} = \mathsf{PSPACE}$ means provers are efficient.** The honest prover needs polynomial **space** but possibly exponential
   time; for counting problems it needs to count.
:::

:::quiz Quick check
- q: 'Why does an interactive proof with a deterministic verifier only capture NP?'
  options: ['The prover can predict every question, so the whole transcript is a static certificate', 'Deterministic verifiers cannot send messages', 'Because soundness becomes impossible', 'Because deterministic verifiers run in exponential time']
  answer: A
  solution: |
    1. With no randomness, the verifier's next message is a function of the conversation so far.
    2. So the prover can compute all of it in advance and send the full transcript at once; the verifier checks it in polynomial time: an NP certificate. **A**.
    3. B, C and D are false: such verifiers can talk, can be perfectly sound, and are polynomial-time by definition.
- q: 'In the GNI protocol, why can no prover beat probability $1/2$ when $G_0 \cong G_1$?'
  options: ['$H$ has the same distribution whether $b = 0$ or $b = 1$, so it carries no information about $b$', 'The prover is polynomial-time', 'Isomorphism is hard to decide', 'The verifier lies about $H$']
  answer: A
  solution: |
    1. A random relabelling of $G_0$ and a random relabelling of $G_1$ are equally distributed when the graphs are isomorphic.
    2. So $b$ is independent of everything the prover sees, and any guess is right with probability $1/2$: **A**.
    3. B is false (the prover is unbounded); C is irrelevant to soundness; D is false.
- q: 'Sum-check with $n = 20$ variables and degree $d = 10$ per variable over a field of size $p = 10^6 + 3$. What is the bound on a cheating prover''s success probability?'
  options: ['About $2 \times 10^{-4}$', 'About $10^{-5}$', '$1/2$', '$2^{-20}$']
  answer: A
  solution: |
    1. The bound is $nd/|\mathbb{F}| = 200 / (10^6 + 3) \approx 2 \times 10^{-4}$: **A**.
    2. B uses $d/|\mathbb{F}|$ for one round only; C and D are not what the analysis gives.
- q: 'Which are theorems? Select all that apply.'
  type: multi
  options: ['$\mathsf{IP} = \mathsf{PSPACE}$', '$\mathsf{coNP} \subseteq \mathsf{IP}$', '$\mathsf{GNI} \in \mathsf{NP}$', '$\mathsf{MIP} = \mathsf{NEXP}$', 'IP protocols need private coins to reach PSPACE']
  answer: [A, B, D]
  solution: |
    1. A is Shamir's theorem; B follows from the sum-check protocol for counting; D is Babai-Fortnow-Lund.
    2. C is open (GNI is in coNP and AM, not known in NP).
    3. E is false: the sum-check and Shamir protocols are public-coin, and Goldwasser-Sipser shows private coins add nothing essential.
:::

## Exercises

:::exercise [easy] Arithmetise a CNF
Write `arith(clauses, p)` returning a function `g(x)` that evaluates the arithmetisation of a CNF modulo the prime `p` at any point
`x` (a list of integers mod `p`). Clauses are tuples of nonzero integers: `3` means $x_3$ and `-3` means $\lnot x_3$ (variables are
numbered from 1). Then write `count_by_sum(clauses, n, p)` returning $\sum_{x \in \{0,1\}^n} g(x) \bmod p$.

```python starter
from itertools import product

def arith(clauses, p):
    pass

def count_by_sum(clauses, n, p):
    pass
```

```python tests
from itertools import product
import random
rng = random.Random(2)
for t in range(40):
    n = rng.randint(1, 6)
    clauses = [tuple(rng.choice([1, -1]) * rng.randint(1, n) for _ in range(3)) for _ in range(rng.randint(1, 6))]
    true = sum(all(any((x[abs(l) - 1] == 1) == (l > 0) for l in c) for c in clauses) for x in product((0, 1), repeat=n))
    assert count_by_sum(clauses, n, 1009) == true % 1009
    g = arith(clauses, 1009)
    for x in product((0, 1), repeat=n):
        assert g(list(x)) in (0, 1)
g = arith([(1, 2)], 7)
assert g([3, 4]) == (1 - (1 - 3) * (1 - 4)) % 7, "x1 OR x2 at (3, 4)"
assert arith([(-1,)], 7)([5]) == (1 - 5) % 7
```

:::solution
```python
from itertools import product

def arith(clauses, p):
    def g(x):
        val = 1
        for clause in clauses:
            miss = 1                       # product of (1 - literal): 1 iff every literal is false
            for lit in clause:
                v = x[abs(lit) - 1]
                miss = miss * ((1 - v) if lit > 0 else v) % p
            val = val * (1 - miss) % p
        return val
    return g

def count_by_sum(clauses, n, p):
    g = arith(clauses, p)
    return sum(g(list(x)) for x in product((0, 1), repeat=n)) % p
```
A clause is false exactly when every literal is false, and $1 - \ell$ is the arithmetised negation of literal $\ell$ (for $\lnot x_i$,
the literal is $1 - x_i$, so $1 - \ell = x_i$). The clause polynomial $1 - \prod (1 - \ell)$ is therefore 1 on satisfying Boolean inputs
and 0 otherwise, and the CNF is the product. On non-Boolean points the polynomial takes other values, which is exactly what sum-check
exploits.
:::
:::

:::exercise [easy] Completeness and soundness, in words
(a) A verifier for GNI sends $H = \pi(G_b)$ and also, by mistake, $b$ itself. What happens to completeness and soundness?
(b) A sum-check verifier forgets to check that $s_i$ has degree at most $d$, and accepts any list of values interpreted by interpolation
through all of them. How can a prover cheat?

:::solution
(a) Completeness is unaffected (the honest prover still answers correctly), but soundness is destroyed: a cheating prover just copies
$b$, and is accepted with probability 1 even on isomorphic graphs. The protocol's security rests entirely on the prover not knowing $b$.

(b) If degree is unchecked, the prover can send a polynomial of huge degree that satisfies $s_i(0) + s_i(1) = c_{i-1}$ and also agrees
with the true $S_i$ at many points, or simply exploit the fact that the analysis "two distinct polynomials of degree $\le d$ agree on
at most $d$ points" no longer applies: a polynomial of degree $|\mathbb{F}| - 1$ can agree with $S_i$ everywhere except at 0 or 1. Then the
random $r_i$ almost surely lands where $s_i(r_i) = S_i(r_i)$, the next claim is true, and the prover continues honestly: a false $H$ is
accepted with probability close to 1. The degree bound is what makes a lie detectable at a random point.
:::
:::

:::exercise [medium] The sum-check verifier
Write `sumcheck_verify(g, n, d, p, H, prover, rng)`. The prover is a function `prover(prefix, claim)` returning a list of $d+1$ values
$s_i(0), \ldots, s_i(d)$; the verifier checks the list length and the sum condition, picks $r_i$ with `rng.randrange(p)`, computes the
next claim by interpolation, and at the end checks $g$. A helper `lagrange_eval(vals, r, p)` is provided.

```python starter
from itertools import product

def lagrange_eval(vals, r, p):
    total = 0
    for k in range(len(vals)):
        num = den = 1
        for j in range(len(vals)):
            if j != k:
                num = num * (r - j) % p
                den = den * (k - j) % p
        total = (total + vals[k] * num * pow(den, p - 2, p)) % p
    return total

def sumcheck_verify(g, n, d, p, H, prover, rng):
    pass
```

```python tests
import random
from itertools import product
p = 1009
def g(x):
    return (3 * x[0] * x[1] + x[1] * x[2] * x[2] + 5 * x[0] + 2) % p
n, d = 3, 2
H = sum(g(list(b)) for b in product((0, 1), repeat=n)) % p
def honest(prefix, claim):
    k = n - len(prefix) - 1
    return [sum(g(prefix + [X] + list(b)) for b in product((0, 1), repeat=k)) % p for X in range(d + 1)]
rng = random.Random(0)
assert all(sumcheck_verify(g, n, d, p, H, honest, rng) for _ in range(20))
assert not any(sumcheck_verify(g, n, d, p, H + 1, honest, rng) for _ in range(20)), "honest messages cannot support a false sum"
def shifter(prefix, claim):
    vals = honest(prefix, claim)
    delta = (claim - vals[0] - vals[1]) * pow(2, p - 2, p) % p
    return [(v + delta) % p for v in vals]       # always passes the sum check, but lies
assert sum(sumcheck_verify(g, n, d, p, H + 7, shifter, rng) for _ in range(200)) == 0
assert not sumcheck_verify(g, n, d, p, H, lambda pre, c: [0, c], rng), "wrong length must be rejected"
```

:::hint
Keep `claim` (initially `H % p`) and `prefix` (initially empty). Each round: `vals = prover(prefix, claim)`; reject unless
`len(vals) == d + 1` and `(vals[0] + vals[1]) % p == claim`. Then `r = rng.randrange(p)`, `claim = lagrange_eval(vals, r, p)`,
`prefix = prefix + [r]`. After $n$ rounds, accept iff `g(prefix) % p == claim`.
:::

:::solution
```python
from itertools import product

def lagrange_eval(vals, r, p):
    total = 0
    for k in range(len(vals)):
        num = den = 1
        for j in range(len(vals)):
            if j != k:
                num = num * (r - j) % p
                den = den * (k - j) % p
        total = (total + vals[k] * num * pow(den, p - 2, p)) % p
    return total

def sumcheck_verify(g, n, d, p, H, prover, rng):
    claim, prefix = H % p, []
    for _ in range(n):
        vals = prover(prefix, claim)
        if len(vals) != d + 1 or (vals[0] + vals[1]) % p != claim:
            return False
        r = rng.randrange(p)
        claim = lagrange_eval(vals, r, p)
        prefix = prefix + [r]
    return g(prefix) % p == claim
```
Sending values at $0, \ldots, d$ is the same as sending a polynomial of degree at most $d$, so the degree check is built into the length
check. The "shifter" prover adds a constant to the true polynomial so every sum check passes; but a constant shift never agrees with the
true polynomial anywhere, so the lie survives to the end and the final evaluation of $g$ catches it every time. The smart cheater in the
lesson does better, but still only with probability about $nd/p$.
:::
:::

:::exercise [medium] Deterministic verifiers give NP
Let $\mathsf{dIP}$ be defined like IP but with a deterministic verifier (and then completeness and soundness can be taken to be 1 and 0).
Prove that $\mathsf{dIP} = \mathsf{NP}$.

:::solution
($\supseteq$) An NP language has a one-message protocol: the prover sends the certificate and the deterministic verifier checks it.

($\subseteq$) Let $L$ have a deterministic verifier $V$ with $k = \mathrm{poly}(n)$ rounds. Consider the transcript
$t = (a_1, b_1, a_2, b_2, \ldots)$ of $V$'s messages $a_i$ and the prover's answers $b_i$. An NP machine guesses the prover's answers
$b_1, b_2, \ldots$ (polynomially many, of polynomial length), then recomputes each $a_i = V(x, b_1, \ldots, b_{i-1})$ deterministically and
checks that $V$ accepts at the end. If $x \in L$, the honest prover's answers form an accepting guess. If $x \notin L$, any guess that
made $V$ accept would define a prover (one that sends exactly those answers, which is consistent because $V$'s questions are determined)
that convinces $V$, contradicting soundness. So $L \in \mathsf{NP}$. The proof breaks down for probabilistic verifiers because the
prover's answers must depend on questions it cannot predict.
:::
:::

:::exercise [hard] The honest prover for #SAT
Implement the whole protocol for counting satisfying assignments. Write `honest_prover(clauses, n, p)` returning a function
`prover(prefix, claim)` that sends the $m+1$ values $s_i(0), \ldots, s_i(m)$ of the true round polynomial (where $m$ is the number of
clauses: since no clause repeats a variable, it bounds the degree in each variable), and `prove_count(clauses, n, p, rng)` that computes the true count mod $p$, runs the
verifier against the honest prover, and returns `(count, accepted)`. The provided helpers `arith`, `lagrange_eval` and `verify` are the
solutions of the earlier exercises (the official solution repeats them so that it runs on its own).

```python starter
from itertools import product

def arith(clauses, p):
    def g(x):
        val = 1
        for clause in clauses:
            miss = 1
            for lit in clause:
                v = x[abs(lit) - 1]
                miss = miss * ((1 - v) if lit > 0 else v) % p
            val = val * (1 - miss) % p
        return val
    return g

def lagrange_eval(vals, r, p):
    total = 0
    for k in range(len(vals)):
        num = den = 1
        for j in range(len(vals)):
            if j != k:
                num = num * (r - j) % p
                den = den * (k - j) % p
        total = (total + vals[k] * num * pow(den, p - 2, p)) % p
    return total

def verify(g, n, d, p, H, prover, rng):
    claim, prefix = H % p, []
    for _ in range(n):
        vals = prover(prefix, claim)
        if len(vals) != d + 1 or (vals[0] + vals[1]) % p != claim:
            return False
        r = rng.randrange(p)
        claim, prefix = lagrange_eval(vals, r, p), prefix + [r]
    return g(prefix) % p == claim

def honest_prover(clauses, n, p):
    pass

def prove_count(clauses, n, p, rng):
    pass
```

```python tests
import random
from itertools import product
rng = random.Random(9)
p = 100003
for t in range(15):
    n = rng.randint(3, 6)
    clauses = [tuple(rng.choice([1, -1]) * v for v in rng.sample(range(1, n + 1), 3)) for _ in range(rng.randint(1, 5))]
    true = sum(all(any((x[abs(l) - 1] == 1) == (l > 0) for l in c) for c in clauses) for x in product((0, 1), repeat=n))
    count, accepted = prove_count(clauses, n, p, rng)
    assert count == true and accepted, (clauses, count, true)
    g = arith(clauses, p)
    assert not verify(g, n, len(clauses), p, true + 1, honest_prover(clauses, n, p), rng)
```

:::hint
For round $i$ (the prefix holds $r_1, \ldots, r_{i-1}$), the value $s_i(X)$ is the sum of $g(\text{prefix} + [X] + b)$ over all Boolean tails
$b$ of length $n - i$. Compute it for $X = 0, 1, \ldots, m$. The honest prover ignores `claim`. Its messages cannot support a false
claim, because $s_1(0) + s_1(1)$ is the true count.
:::

:::solution
```python
from itertools import product

def arith(clauses, p):
    def g(x):
        val = 1
        for clause in clauses:
            miss = 1
            for lit in clause:
                v = x[abs(lit) - 1]
                miss = miss * ((1 - v) if lit > 0 else v) % p
            val = val * (1 - miss) % p
        return val
    return g

def lagrange_eval(vals, r, p):
    total = 0
    for k in range(len(vals)):
        num = den = 1
        for j in range(len(vals)):
            if j != k:
                num = num * (r - j) % p
                den = den * (k - j) % p
        total = (total + vals[k] * num * pow(den, p - 2, p)) % p
    return total

def verify(g, n, d, p, H, prover, rng):
    claim, prefix = H % p, []
    for _ in range(n):
        vals = prover(prefix, claim)
        if len(vals) != d + 1 or (vals[0] + vals[1]) % p != claim:
            return False
        r = rng.randrange(p)
        claim, prefix = lagrange_eval(vals, r, p), prefix + [r]
    return g(prefix) % p == claim

def honest_prover(clauses, n, p):
    g = arith(clauses, p)
    m = len(clauses)
    def prover(prefix, claim):
        tail = n - len(prefix) - 1
        return [sum(g(prefix + [X] + list(b)) for b in product((0, 1), repeat=tail)) % p
                for X in range(m + 1)]
    return prover

def prove_count(clauses, n, p, rng):
    g = arith(clauses, p)
    count = sum(g(list(b)) for b in product((0, 1), repeat=n)) % p
    accepted = verify(g, n, len(clauses), p, count, honest_prover(clauses, n, p), rng)
    return count, accepted
```
Each clause polynomial has degree at most 1 in each variable, because no clause mentions a variable twice, so the product of $m$
clauses has degree at most $m$ in each variable. (If clauses could repeat a variable, the bound would be the number of occurrences of
the variable instead.) So $s_i$ has degree at most $m$, and $m+1$
values determine it. The prover does exponential work, $2^{n-i}$ evaluations per value, while the verifier does $O(nm)$ interpolation work
plus **one** evaluation of $g$. That asymmetry, exponential work for the prover and polynomial work for the verifier, is the essence of
the protocol.
:::
:::

:::exercise [hard] IP is in PSPACE
Prove $\mathsf{IP} \subseteq \mathsf{PSPACE}$ in detail: define the value of a partial transcript, show that the optimal prover achieves it,
and show it can be computed in polynomial space.

:::hint
Let the verifier use $\ell$ random bits in total, and treat the transcript as alternating between the verifier's messages (functions of
$x$, its random string and the previous messages) and the prover's messages. Define $\mathrm{val}(t)$ for a partial transcript $t$ as the
maximum, over prover strategies, of the probability that $V$ accepts, **conditioned** on the random strings consistent with $t$.
:::

:::solution
Fix $x$ and the verifier $V$, which uses a random string $r \in \{0,1\}^\ell$ and exchanges $k$ rounds of messages of length at most
$q$ (all polynomial in $|x|$). For a partial transcript $t$, let $R_t$ be the set of random strings $r$ under which $V$'s messages in $t$
are exactly as recorded (given the prover's messages in $t$). Define
$$
\mathrm{val}(t) = \max_{P^*} \Pr_{r \in R_t}[V \text{ accepts with } P^* \text{ continuing from } t] .
$$

*Recurrence.* If $t$ is complete, $\mathrm{val}(t)$ is the fraction of $r \in R_t$ for which $V$ accepts. If the prover speaks next,
$\mathrm{val}(t) = \max_{b} \mathrm{val}(t, b)$ over messages $b$ of length at most $q$: the prover, knowing $t$, can choose its best reply.
If the verifier speaks next, $\mathrm{val}(t) = \sum_{a} \frac{|R_{t,a}|}{|R_t|}\, \mathrm{val}(t, a)$, averaging over the possible next
messages weighted by their conditional probability. A prover that always picks a maximising reply achieves $\mathrm{val}$ at every node, and
no prover can do better (by induction from the leaves), so $\mathrm{val}(\text{empty})$ is the maximum acceptance probability.

*Space.* Evaluate the recurrence depth-first. The depth is $2k$; each level stores the current message (length $q$) and a running
maximum or sum, a rational number with denominator dividing $2^\ell$, so $O(\ell + q)$ bits. Computing $|R_t|$ or $|R_{t,a}|$ means looping
over all $r \in \{0,1\}^\ell$ and running $V$ on each, which takes polynomial space and reuses it. Total: $O(k(\ell + q)) + \mathrm{poly}$
space. Accept iff $\mathrm{val}(\text{empty}) \ge 2/3$. Completeness and soundness of the protocol say exactly that this decides $L$, so
$L \in \mathsf{PSPACE}$.
:::
:::

:::summary
- An **interactive proof** has a probabilistic polynomial-time verifier and an unbounded prover; completeness asks the honest prover to succeed, **soundness** asks every prover to fail on NO instances. IP is the class.
- Randomness is essential (deterministic verifiers give NP); interaction adds power beyond MA; public coins suffice (Goldwasser-Sipser).
- **Graph non-isomorphism** has a two-message private-coin protocol: the shuffled graph reveals the coin only if the graphs differ.
- **Arithmetisation** turns formulas into low-degree polynomials over a field; **sum-check** verifies $\sum_{x \in \{0,1\}^n} g(x)$ with one evaluation of $g$ and soundness error $nd/|\mathbb{F}|$.
- **$\mathsf{IP} = \mathsf{PSPACE}$**: optimal provers can be computed in polynomial space; TQBF has a protocol using products for $\forall$, $\amalg$ for $\exists$ and linearisation to control degree. The result does not relativise.
- Two provers give $\mathsf{MIP} = \mathsf{NEXP}$, the road to the PCP theorem.
:::
