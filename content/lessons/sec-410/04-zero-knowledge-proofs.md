---
title: "Zero-knowledge proofs"
minutes: 120
objectives:
  - "Define interactive proofs by completeness, soundness and zero knowledge, and explain the simulation paradigm"
  - "Run and analyse the graph-isomorphism protocol and the Schnorr identification protocol"
  - "Prove special soundness by extracting a witness and honest-verifier zero knowledge by building a simulator"
  - "Make proofs non-interactive with Fiat–Shamir, and recognise the weak Fiat–Shamir bug"
  - "Use commitments and equality proofs, and place SNARKs and STARKs on the map"
---

You want to log in to a server without sending your password, not even a hash of it that could be replayed or
cracked. A voter wants to prove that an encrypted ballot contains a valid choice without revealing the choice. A
blockchain wants to accept a batch of ten thousand transactions after checking one short proof that all of them
were executed correctly, without re-running them. All three are the same strange-sounding request: **convince
someone that a statement is true while revealing nothing except that it is true.** In 1985 Shafi Goldwasser, Silvio
Micali and Charles Rackoff showed that this is possible and gave it a precise meaning; the idea won them the Gödel
Prize and Goldwasser and Micali the Turing Award. This lesson builds zero-knowledge proofs from small protocols you
can run, and proves their three properties.

## Interactive proofs and their three properties

A **prover** $P$ and a **verifier** $V$ exchange messages about a public statement $X$ ("$y$ has a discrete
logarithm base $g$", "these two graphs are isomorphic"). The prover holds a **witness** $w$ that certifies the
statement (the logarithm, the isomorphism). At the end the verifier accepts or rejects. Formally the statements are
membership claims $X \in L$ for a language $L$ in NP with a relation $R$, so that $X \in L$ exactly when some $w$ has
$(X, w) \in R$.

:::definition Zero-knowledge proof
An interactive protocol $(P, V)$ for a relation $R$ is a **zero-knowledge proof** if:

1. **Completeness.** If $(X, w) \in R$ and both parties follow the protocol, $V$ accepts (with probability 1, or overwhelming probability).
2. **Soundness.** If $X \notin L$, then for every cheating prover $P^*$, $V$ accepts with probability at most a small **soundness error** $s$.
3. **Zero knowledge.** For every efficient verifier $V^*$ there is an efficient **simulator** $S$ that, given only $X$ (no witness), outputs a transcript distributed indistinguishably from the transcript of a real interaction between $P(X, w)$ and $V^*(X)$.
:::

The third property is the clever one. If a simulator *without the witness* can produce conversations that look
exactly like real ones, then a real conversation cannot teach the verifier anything it could not have produced
itself. This is the **simulation paradigm** from the aside in lesson 2. Depending on how close the distributions are,
the zero knowledge is **perfect** (identical), **statistical** (negligibly different) or **computational**
(indistinguishable by efficient algorithms). If the simulator is only required for the honest verifier $V$, the property
is **honest-verifier zero knowledge (HVZK)**.

Many protocols also satisfy a stronger form of soundness. A **proof of knowledge** convinces the verifier not just that a
witness exists (every $y$ in a cyclic group *has* a discrete logarithm, so "exists" is trivial there) but that the prover
*knows* one: formally, an **extractor** that can rewind a successful prover can compute a witness from it.

## A first protocol: graph isomorphism

Two graphs $G_0, G_1$ on vertices $\{0, \dots, n-1\}$ are **isomorphic** if some permutation $\sigma$ of the vertices maps
the edges of $G_0$ exactly onto those of $G_1$. No efficient algorithm is known for general graphs, so knowing $\sigma$ is a
genuine secret. The protocol of Oded Goldreich, Silvio Micali and Avi Wigderson (1986) repeats this round:

1. $P$ picks a uniformly random permutation $\pi$ and sends $H = \pi(G_1)$, a fresh scrambled copy.
2. $V$ sends a random bit $b$.
3. If $b = 1$, $P$ sends $\tau = \pi$; if $b = 0$, $P$ sends $\tau = \pi \circ \sigma$. Either way $V$ checks that $\tau(G_b) = H$.

```python run
import random

def apply(perm, edges):
    return frozenset(frozenset((perm[u], perm[v])) for u, v in map(tuple, edges))

def compose(a, b):                  # (a o b)(i) = a[b[i]]
    return [a[b[i]] for i in range(len(b))]

def random_perm(n, rng):
    p = list(range(n)); rng.shuffle(p); return p

rng = random.Random(1)
n = 8
G0 = frozenset(frozenset(e) for e in [(0,1),(1,2),(2,3),(3,0),(0,4),(4,5),(5,6),(6,7),(7,4),(2,6)])
sigma = random_perm(n, rng)                 # the prover's secret
G1 = apply(sigma, G0)                       # public statement: G0 and G1

def honest_round(rng):
    pi = random_perm(n, rng)
    H = apply(pi, G1)                       # step 1: commitment
    b = rng.randrange(2)                    # step 2: challenge
    tau = pi if b == 1 else compose(pi, sigma)   # step 3: response
    return apply(tau, G1 if b == 1 else G0) == H

print("honest prover accepted in", sum(honest_round(rng) for _ in range(1000)), "of 1000 rounds")
```

**Completeness.** If $b = 1$, $\pi(G_1) = H$ by construction. If $b = 0$, $(\pi \circ \sigma)(G_0) = \pi(\sigma(G_0)) = \pi(G_1) = H$.

**Soundness.** Suppose $G_0$ and $G_1$ are *not* isomorphic. Whatever $H$ the cheater sends, $H$ is isomorphic to at most
one of $G_0, G_1$ (isomorphism is an equivalence relation). So for at least one value of $b$ no valid answer exists, and
the cheater fails with probability at least $\tfrac12$. After $k$ independent rounds the soundness error is $2^{-k}$.

**Zero knowledge.** The verifier sees $(H, b, \tau)$ where $\tau$ is a uniformly random permutation (since $\pi$ is uniform,
so is $\pi \circ \sigma$) and $H = \tau(G_b)$. A simulator produces exactly this distribution without $\sigma$: pick $b$ and a
random $\tau$, set $H = \tau(G_b)$. For a *dishonest* verifier, whose $b$ may depend on $H$, the simulator **guesses** $b$
first, builds $H$ as above, runs $V^*$ on $H$, and if $V^*$ asks for the other bit, **rewinds** and tries again. Because $H$ has
the same distribution whatever $b$ was guessed, $V^*$ cannot bias its challenge towards the wrong guess, so each attempt
succeeds with probability $\tfrac12$ and the expected number of attempts is 2. The real verifier cannot rewind the real
prover, which is why the simulator's power does not help any attacker.

:::example A prover who does not know the isomorphism
**Problem.** A cheater knows nothing about $\sigma$. Estimate how often it survives $k$ rounds and choose $k$ for a soundness
error below one in a million.

**Plan.** The cheater's best strategy is to guess the challenge in advance: pick $b^*$ and send $H = \pi(G_{b^*})$, so it can
answer $b = b^*$ with $\pi$ but not the other bit.

**Solution.**

```python run
import random
rng = random.Random(2)

def cheater_round():
    b_star = rng.randrange(2)        # the cheater's guess of the challenge
    b = rng.randrange(2)             # the verifier's real challenge
    return b == b_star               # it can answer only if it guessed right

for k in [1, 5, 10, 20]:
    trials = 100000
    wins = sum(all(cheater_round() for _ in range(k)) for _ in range(trials))
    print("k = %2d  cheater survives %.6f   theory 2^-k = %.6f" % (k, wins / trials, 2.0 ** -k))
k = 1
while 2.0 ** -k > 1e-6:
    k += 1
print("rounds needed for error below 1e-6:", k)
```

1. One round: the cheater survives with probability $\tfrac12$.
2. Rounds are independent, so $k$ rounds give $2^{-k}$.
3. $2^{-20} \approx 9.5 \times 10^{-7} < 10^{-6}$, so 20 rounds suffice.

**Check.** The simulation matches $2^{-k}$ (with $k = 20$ the cheater almost never survives in 100,000 tries, as expected). Note
the asymmetry: completeness is perfect, soundness costs rounds, and each round sends a whole graph, which is why the
next protocol, with a large challenge space, is preferred in practice.
:::

## Schnorr's protocol: proving you know a discrete logarithm

Work in a group of prime order $q$ generated by $g$ (here, the order-$q$ subgroup of $\mathbb{Z}_p^*$ with $p = 2q + 1$, as in
sec-311). The prover knows $x$ with $y = g^x$. Claus Schnorr's identification protocol is the template of all
**Σ-protocols** (named after the shape of their three moves: commitment, challenge, response):

1. **Commitment.** $P$ picks a random $r \in \mathbb{Z}_q$ and sends $R = g^r$.
2. **Challenge.** $V$ sends a random $c \in \mathbb{Z}_q$.
3. **Response.** $P$ sends $s = r + cx \bmod q$. $V$ accepts iff $g^s = R\,y^c$.

Completeness is one line: $g^s = g^{r + cx} = g^r (g^x)^c = R\,y^c$. This is the interactive heart of the Schnorr
signature you implemented in sec-311.

:::theorem Special soundness
From two accepting transcripts $(R, c_1, s_1)$ and $(R, c_2, s_2)$ with the **same** commitment and $c_1 \ne c_2$, one can
compute the witness $x = (s_1 - s_2)(c_1 - c_2)^{-1} \bmod q$.
:::

:::proof
Both transcripts verify: $g^{s_1} = R y^{c_1}$ and $g^{s_2} = R y^{c_2}$. Dividing, $g^{s_1 - s_2} = y^{c_1 - c_2} = g^{x(c_1 - c_2)}$.
Since $g$ has prime order $q$, exponents are equal modulo $q$: $s_1 - s_2 \equiv x(c_1 - c_2) \pmod q$. Because $q$ is prime and
$c_1 \ne c_2$, the difference $c_1 - c_2$ is invertible modulo $q$, giving the formula. $\blacksquare$
:::

Special soundness makes the protocol a **proof of knowledge**: an extractor runs the prover up to its commitment,
gives it challenge $c_1$, rewinds it to just after the commitment, gives it $c_2$, and applies the formula. A rewinding
argument (the "forking lemma" of David Pointcheval and Jacques Stern) shows this works whenever the prover succeeds
with non-negligible probability. It also means a cheater who does not know $x$ can answer at most one challenge per
commitment, so the soundness error is $1/q$. And it explains the nonce-reuse disaster of sec-311: a signer who reuses $r$
*publishes* two transcripts with the same $R$, and anyone can run the extractor.

:::theorem Honest-verifier zero knowledge
There is a simulator that, given only $(g, y)$, outputs transcripts with exactly the distribution of honest executions.
:::

:::proof
The simulator picks $c$ and $s$ uniformly from $\mathbb{Z}_q$ and sets $R = g^s y^{-c}$. The output verifies by construction.
In a real execution, $c$ is uniform and $s = r + cx$ is uniform and independent of $c$ (because $r$ is uniform), and $R$ is
the unique value with $g^s = R y^c$. In the simulation, $c$ and $s$ are uniform and independent and $R$ is that same unique
value. The two distributions are identical. $\blacksquare$
:::

The simulator "cheats" by choosing the challenge before the commitment, something a real prover cannot do because the
verifier picks $c$ *after* seeing $R$. Order matters: that is the whole content of the protocol. In a tiny group we can
check the theorem exhaustively by listing every transcript of each kind:

```python run
from collections import Counter
p, q, g = 23, 11, 4            # g = 4 has prime order 11 modulo 23
x = 7; y = pow(g, x, p)        # witness and statement

real = Counter((pow(g, r, p), c, (r + c * x) % q) for r in range(q) for c in range(q))
sim = Counter((pow(g, s, p) * pow(y, -c, p) % p, c, s) for s in range(q) for c in range(q))
print("distinct real transcripts:", len(real), "  each appears", set(real.values()), "time(s)")
print("simulated distribution identical to real:", real == sim)
print("every simulated transcript verifies:", all(pow(g, s, p) == R * pow(y, c, p) % p for (R, c, s) in sim))
```

Schnorr's protocol is HVZK but is not known to be zero knowledge against malicious verifiers with a large challenge space
(the rewinding simulator would need about $q$ attempts to guess $c$). This gap closes in the next section, in a way that
turns out to be even more useful.

## Fiat–Shamir: removing the interaction

An interactive proof convinces only the verifier who took part, and only if that verifier chose its challenge honestly.
Amos Fiat and Adi Shamir (1986) observed that a hash function can play the verifier: compute the challenge as
$c = H(\text{statement}, R)$. The prover can now produce the whole transcript alone, anyone can check it later, and
because $c$ is fixed by $R$ through the hash, the prover still cannot choose $c$ before $R$. Including a message $m$ in the
hash turns the proof into a signature: this is exactly the Schnorr signature.

```python run
import hashlib, secrets
p, q, g = 2039, 1019, 4        # toy group: p = 2q + 1, g of prime order q

def H(*parts):
    data = "|".join(str(v) for v in parts).encode()
    return int.from_bytes(hashlib.sha256(data).digest(), "big") % q

def prove(x):
    y = pow(g, x, p)
    r = secrets.randbelow(q)
    R = pow(g, r, p)
    c = H(g, p, y, R)              # the hash plays the verifier: it must bind the whole statement
    return y, (R, (r + c * x) % q)

def verify(y, proof):
    R, s = proof
    return pow(g, s, p) == R * pow(y, H(g, p, y, R), p) % p

y, proof = prove(secrets.randbelow(q))
print("proof verifies:", verify(y, proof))
print("same proof for a different statement verifies:", verify(y * g % p, proof))
```

In the random oracle model the result is a **non-interactive zero-knowledge (NIZK) proof of knowledge**: the simulator
can now *program* the random oracle to return its chosen $c$ at the point $(y, R)$, which gives zero knowledge against any
verifier, and rewinding the prover to a different oracle answer gives extraction.

The danger is in the phrase "hash the statement". If any part of the statement is left out of the hash, a prover may be
able to pick the statement *after* seeing the challenge, and soundness collapses. David Bernhard, Olivier Pereira and
Bogdan Warinschi named this **weak Fiat–Shamir** in 2012 after finding it in deployed e-voting systems, and a 2022
disclosure nicknamed "Frozen Heart" found the same bug in several zero-knowledge proof libraries.

:::example Weak Fiat–Shamir proves a false statement
**Problem.** The **Chaum–Pedersen** protocol proves that two group elements share a discrete logarithm:
$A = g^x$ and $B = h^x$ for the same secret $x$ (used, for example, to prove a decryption was done correctly). A careless
implementation computes the challenge as $c = H(R_1, R_2)$, leaving out $A$ and $B$. Show that it accepts a proof for a
pair $(A, B)$ with **different** logarithms.

**Plan.** Choose the commitments and the response first, compute $c$ from the commitments, then *solve* for a statement
$(A, B)$ that makes the verification equations hold.

**Solution.**

1. The verifier checks $g^s = R_1 A^c$ and $h^s = R_2 B^c$.
2. Pick random $r_1 \ne r_2$, set $R_1 = g^{r_1}$, $R_2 = h^{r_2}$, compute $c = H(R_1, R_2)$, and pick any $s$.
3. Solve: $A = (g^{s} R_1^{-1})^{c^{-1}} = g^{(s - r_1)/c}$ and $B = (h^{s} R_2^{-1})^{c^{-1}} = h^{(s - r_2)/c}$.
4. Since $r_1 \ne r_2$, the logarithms $(s - r_1)/c$ and $(s - r_2)/c$ differ: the statement is false, yet it verifies.

```python run
import hashlib, random
p, q, g, h = 2039, 1019, 4, 9          # g and h both have order q
rng = random.Random(5)

def Hq(*parts):
    return int.from_bytes(hashlib.sha256(repr(parts).encode()).digest(), "big") % q

def weak_verify(A, B, R1, R2, s):       # BUG: the statement (A, B) is not hashed
    c = Hq(R1, R2)
    return pow(g, s, p) == R1 * pow(A, c, p) % p and pow(h, s, p) == R2 * pow(B, c, p) % p

while True:                            # pick commitments with r1 != r2 and an invertible c
    r1, r2 = rng.randrange(q), rng.randrange(q)
    R1, R2 = pow(g, r1, p), pow(h, r2, p)
    c = Hq(R1, R2)
    if r1 != r2 and c != 0:
        break
s = rng.randrange(q); ci = pow(c, -1, q)
A = pow(pow(g, s, p) * pow(R1, -1, p) % p, ci, p)
B = pow(pow(h, s, p) * pow(R2, -1, p) % p, ci, p)
logA = next(e for e in range(q) if pow(g, e, p) == A)    # brute force is possible only in a toy group
logB = next(e for e in range(q) if pow(h, e, p) == B)
print("forged proof accepted:", weak_verify(A, B, R1, R2, s))
print("log_g A =", logA, "  log_h B =", logB, "  equal?", logA == logB)
```

**Check.** The weak verifier accepts, and brute force in the toy group confirms the two logarithms differ. With
$c = H(g, h, A, B, R_1, R_2)$ step 3 is impossible, because changing $A$ or $B$ changes $c$. The rule: **hash everything the
verifier sees**, including public parameters and the full statement, with domain separation between different proofs.
:::

## Commitments, composition and the wider landscape

A **commitment scheme** is a digital sealed envelope: $\mathrm{Com}(m; r)$ hides $m$ (**hiding**), and later the committer can
open it only to $m$ (**binding**). The **Pedersen commitment** $C = g^m h^r$ in a group of prime order $q$, with $h$ an
element whose logarithm base $g$ nobody knows, is **perfectly hiding** ($C$ is uniform whatever $m$ is, because $h^r$ is) and
**computationally binding**: two openings $(m, r) \ne (m', r')$ give $g^{m - m'} = h^{r' - r}$, which reveals $\log_g h$. It is
also **homomorphic**: $C(m_1; r_1)\,C(m_2; r_2) = C(m_1 + m_2; r_1 + r_2)$, so sums of committed values can be checked without
opening them. This is how confidential-transaction systems prove that inputs and outputs balance.

Commitments are the general tool behind the most important theoretical result of the area:

:::theorem Zero knowledge for all of NP
Assuming one-way functions exist, every language in NP has a computational zero-knowledge proof (Goldreich, Micali and
Wigderson, 1986).
:::

The proof gives a protocol for **graph 3-colouring**, which is NP-complete: the prover randomly permutes the three colours
of a valid colouring, commits to every vertex's colour, the verifier picks one edge, and the prover opens its two endpoints,
which must differ. A cheater fails on some edge, so soundness error per round is at most $1 - 1/|E|$; zero knowledge holds
because the verifier only ever sees two different random colours. Any NP statement reduces to 3-colouring, so in principle
anything checkable can be proved in zero knowledge, though this generic route is far too slow in practice.

Practical systems instead compile a statement into arithmetic **constraints** and prove satisfiability directly:

| Family | Idea | Proof size and verification | Assumptions and setup |
|---|---|---|---|
| Σ-protocols with Fiat–Shamir | Schnorr, Chaum–Pedersen, OR-proofs (Cramer, Damgård, Schoenmakers) | small, fast, but statement-specific | discrete log, random oracle; no setup |
| **zk-SNARKs** (Groth16, PLONK) | succinct non-interactive arguments of knowledge via polynomial commitments and pairings | a few hundred bytes, milliseconds to verify, for any circuit | pairing assumptions; a **trusted setup** (per circuit or universal) |
| **zk-STARKs** | transparent proofs from hash functions, FRI low-degree tests | tens to hundreds of kilobytes | hashes only (plausibly post-quantum); no trusted setup |
| **Bulletproofs** | inner-product arguments | logarithmic size, linear verification | discrete log; no setup; popular for range proofs |

Note the word **argument**: these systems are sound only against computationally bounded provers. And note **trusted
setup**: the setup's secret randomness ("toxic waste") is exactly like $\log_g h$ for Pedersen commitments, and anyone who
keeps it can forge proofs. Real ceremonies spread the setup over many participants so that one honest participant suffices.
You will see in the exercises how a known $\log_g h$ breaks binding.

:::warning Common mistakes
1. **Weak Fiat–Shamir.** Hash the full statement, all public parameters and all commitments, with a label that separates
   different proof types. Anything left out may become adversarially chosen.
2. **Reusing or biasing the commitment randomness $r$.** Two transcripts with the same $R$ reveal the witness (special
   soundness); even small biases in $r$ leak it via lattice attacks, as for Schnorr and ECDSA signatures.
3. **Confusing HVZK with zero knowledge.** A Σ-protocol run interactively with a verifier who chooses challenges maliciously
   is only guaranteed HVZK; Fiat–Shamir or a coin-tossing step fixes this.
4. **Skipping group-membership checks.** Verifiers must check that received elements lie in the prime-order subgroup;
   elements of small order break both soundness and zero knowledge.
5. **Forgetting what "zero knowledge" covers.** The statement itself is revealed. Proving "my balance is at least 100" reveals
   that fact; a badly chosen statement can leak more than intended.
6. **Treating a trusted setup as harmless.** Whoever holds the setup trapdoor can forge proofs; check how the setup was produced.
:::

:::quiz Quick check
- q: "In Schnorr's protocol the prover sends R, receives c and answers s. Which property would be lost if the prover could see c before choosing R?"
  options: ["Completeness", "Soundness", "Zero knowledge", "None: the order does not matter"]
  answer: B
  solution: |
    1. Seeing $c$ first, anyone can pick $s$ at random and set $R = g^s y^{-c}$: exactly the simulator's trick, which needs no witness.
    2. So a cheater would always be accepted: **soundness** is lost (B).
    3. Completeness is unaffected (honest provers still succeed); zero knowledge is not lost (the prover reveals no more); D is wrong because the order is the entire point.
- q: "Two accepting Schnorr transcripts are (R, 3, 10) and (R, 5, 4) in a group of order q = 11. What is the witness x?"
  options: ["3", "4", "8", "2"]
  answer: C
  solution: |
    1. Special soundness: $x = (s_1 - s_2)(c_1 - c_2)^{-1} \bmod 11$.
    2. $s_1 - s_2 = 10 - 4 = 6$ and $c_1 - c_2 = 3 - 5 = -2 \equiv 9$.
    3. $9^{-1} \bmod 11 = 5$ because $9 \cdot 5 = 45 = 4 \cdot 11 + 1$.
    4. $x = 6 \cdot 5 = 30 \equiv 8 \pmod{11}$.
    5. Check: $s_1 = r + 3x$ and $s_2 = r + 5x$ give $s_1 - s_2 = -2x = -16 \equiv 6 \pmod{11}$, as given. So $x = 8$: **C**. The other options fail this check.
- q: "Which statements about the graph-isomorphism protocol are true? Select all that apply."
  type: multi
  options: ["A cheating prover survives one round with probability at most 1/2", "The verifier learns the isomorphism sigma after enough rounds", "A simulator can produce transcripts for a malicious verifier by guessing the challenge and rewinding", "The response tau is a uniformly random permutation in every round"]
  answer: [A, C, D]
  solution: |
    1. A: if the graphs are not isomorphic, $H$ matches at most one of them, so one challenge is unanswerable: true.
    2. B: each response is uniformly random and independent of $\sigma$ (it is either $\pi$ or $\pi \circ \sigma$ with uniform $\pi$), so nothing accumulates: false.
    3. C: this is the rewinding simulator, with an expected 2 attempts per round: true.
    4. D: true, as argued in point 2.
- q: "Why does a Pedersen commitment C = g^m h^r stop being binding if the committer knows t = log_g h?"
  options: ["Because C then reveals m", "Because the committer can open C to any m' by choosing r' = r + (m - m')/t mod q", "Because the hiding property fails, which implies binding fails", "It does not: binding relies only on the size of q"]
  answer: B
  solution: |
    1. $C = g^m h^r = g^{m + tr}$. Any $(m', r')$ with $m' + tr' = m + tr$ opens the same $C$.
    2. Solving gives $r' = r + (m - m')/t \bmod q$: **B**.
    3. A is wrong: $C$ stays perfectly hiding. C reverses the logic (hiding is still perfect). D ignores the trapdoor.
:::

## Exercises

:::exercise [easy] Verify a Schnorr transcript
Write `verify(p, q, g, y, R, c, s)` that returns whether the transcript is accepting. Reject values of `c` or `s`
outside $[0, q)$ and values of `R` that are not in the order-$q$ subgroup.

```python starter
def verify(p, q, g, y, R, c, s):
    # your code here
    pass
```

```python tests
p, q, g = 2039, 1019, 4
x = 123; y = pow(g, x, p)
r = 777; R = pow(g, r, p); c = 55; s = (r + c * x) % q
assert verify(p, q, g, y, R, c, s)
assert not verify(p, q, g, y, R, c, (s + 1) % q), "wrong response"
assert not verify(p, q, g, y, R, (c + 1) % q, s), "wrong challenge"
assert not verify(p, q, g, y, R, c, s + q), "s out of range"
assert not verify(p, q, g, y, p - 1, c, s), "R = -1 has order 2, not in the subgroup"
```

:::solution
```python
def verify(p, q, g, y, R, c, s):
    if not (0 <= c < q and 0 <= s < q and 0 < R < p):
        return False
    if pow(R, q, p) != 1:                    # R must lie in the subgroup of order q
        return False
    return pow(g, s, p) == R * pow(y, c, p) % p
```
The equation $g^s = R y^c$ is the protocol's check. The range checks enforce a unique encoding; the subgroup check
($R^q = 1$) rejects elements like $p - 1$, of order 2, which an attacker could use to probe or confuse an implementation.
In real code $y$ must be checked the same way once, when the public key is registered.
:::
:::

:::exercise [easy] Answer a graph-isomorphism challenge
Write `respond(pi, sigma, b)` that returns the permutation the honest prover sends for challenge `b`, using the lesson's
convention: $G_1 = \sigma(G_0)$, $H = \pi(G_1)$, and the verifier checks $\tau(G_b) = H$.

```python starter
def respond(pi, sigma, b):
    # permutations are lists: perm[i] is the image of vertex i
    # your code here
    pass
```

```python tests
import random
def apply(perm, edges):
    return frozenset(frozenset((perm[u], perm[v])) for u, v in map(tuple, edges))
rng = random.Random(9)
n = 7
G0 = frozenset(frozenset(e) for e in [(0,1),(1,2),(2,0),(2,3),(3,4),(4,5),(5,6),(6,3)])
for _ in range(50):
    sigma = list(range(n)); rng.shuffle(sigma)
    pi = list(range(n)); rng.shuffle(pi)
    G1 = apply(sigma, G0); H = apply(pi, G1)
    for b in (0, 1):
        tau = respond(pi, sigma, b)
        assert sorted(tau) == list(range(n)), "tau must be a permutation"
        assert apply(tau, G1 if b == 1 else G0) == H, f"verifier rejects for b={b}"
```

:::solution
```python
def respond(pi, sigma, b):
    if b == 1:
        return list(pi)
    return [pi[sigma[i]] for i in range(len(sigma))]     # pi o sigma
```
For $b = 1$, $\pi(G_1) = H$ directly. For $b = 0$ the verifier applies $\tau$ to $G_0$, and $(\pi \circ \sigma)(G_0) = \pi(\sigma(G_0)) =
\pi(G_1) = H$. As a list, the composition maps vertex $i$ first by $\sigma$ and then by $\pi$, so `tau[i] = pi[sigma[i]]`.
:::
:::

:::exercise [medium] The extractor
Write `extract(q, t1, t2)` that takes two accepting Schnorr transcripts `t1 = (R, c1, s1)` and `t2 = (R, c2, s2)` with the
same commitment and returns the witness $x$. Raise `ValueError` if the commitments differ or the challenges are equal.

```python starter
def extract(q, t1, t2):
    # your code here
    pass
```

```python tests
p, q, g = 2039, 1019, 4
for x in [1, 2, 500, 1018]:
    r = (x * 37 + 11) % q
    R = pow(g, r, p)
    t1 = (R, 17, (r + 17 * x) % q)
    t2 = (R, 900, (r + 900 * x) % q)
    assert extract(q, t1, t2) == x, f"failed for x={x}"
    assert pow(g, extract(q, t2, t1), p) == pow(g, x, p)
for bad in [((5, 1, 2), (6, 3, 4)), ((5, 1, 2), (5, 1, 3))]:
    try:
        extract(q, *bad)
        assert False, "should raise ValueError"
    except ValueError:
        pass
```

:::solution
```python
def extract(q, t1, t2):
    (R1, c1, s1), (R2, c2, s2) = t1, t2
    if R1 != R2 or (c1 - c2) % q == 0:
        raise ValueError("need the same commitment and different challenges")
    return (s1 - s2) * pow(c1 - c2, -1, q) % q
```
Subtracting $s_1 = r + c_1x$ and $s_2 = r + c_2x$ removes the unknown nonce $r$, leaving $s_1 - s_2 = (c_1 - c_2)x$ modulo $q$.
Since $q$ is prime, $c_1 - c_2$ has an inverse (`pow(a, -1, q)`). This is the proof-of-knowledge extractor and, applied to
signatures, the nonce-reuse attack.
:::
:::

:::exercise [medium] The HVZK simulator
Write `simulate(p, q, g, y, rng)` that returns an accepting transcript `(R, c, s)` for the statement $y$ **without** using the
witness, with $c$ and $s$ uniform in $\mathbb{Z}_q$. `rng` is a `random.Random`.

```python starter
def simulate(p, q, g, y, rng):
    # your code here
    pass
```

```python tests
import random
from collections import Counter
rng = random.Random(4)
p, q, g = 23, 11, 4
y = pow(g, 7, p)
ts = [simulate(p, q, g, y, rng) for _ in range(11000)]
assert all(pow(g, s, p) == R * pow(y, c, p) % p for R, c, s in ts), "every transcript must verify"
cs = Counter(c for _, c, _ in ts); ss = Counter(s for _, _, s in ts)
assert len(cs) == q and len(ss) == q, "all challenges and responses should occur"
assert max(cs.values()) < 1150 and min(cs.values()) > 850, "challenges should be uniform"
assert max(ss.values()) < 1150 and min(ss.values()) > 850, "responses should be uniform"
```

:::hint
Choose $c$ and $s$ first, then solve the verification equation for $R$.
:::

:::solution
```python
def simulate(p, q, g, y, rng):
    c = rng.randrange(q)
    s = rng.randrange(q)
    R = pow(g, s, p) * pow(y, -c, p) % p
    return R, c, s
```
$R = g^s y^{-c}$ is the unique commitment that makes $(R, c, s)$ accept. By the HVZK theorem the triple has exactly the
distribution of an honest run, so seeing honest transcripts teaches a verifier nothing it could not have generated alone.
The simulator works only because it picks $c$ before $R$, which a real prover facing a real verifier cannot do.
:::
:::

:::exercise [hard] A sound Chaum–Pedersen proof
Write `prove_dleq(x, rng)` returning `(A, B, proof)` with $A = g^x$, $B = h^x$ and a Fiat–Shamir proof that $\log_g A = \log_h B$,
and `verify_dleq(A, B, proof)`. Use the strong Fiat–Shamir transform: the challenge must bind $g, h, p, A, B$ and both
commitments. The tests include the forgery from the lesson, which your verifier must reject.

```python starter
import hashlib
p, q, g, h = 2039, 1019, 4, 9

def Hq(*parts):
    return int.from_bytes(hashlib.sha256(repr(parts).encode()).digest(), "big") % q

def prove_dleq(x, rng):
    # your code here
    pass

def verify_dleq(A, B, proof):
    # your code here
    pass
```

```python tests
import random
rng = random.Random(6)
for x in [1, 77, 1000]:
    A, B, pr = prove_dleq(x, rng)
    assert A == pow(g, x, p) and B == pow(h, x, p)
    assert verify_dleq(A, B, pr), "honest proof must verify"
    assert not verify_dleq(A, B * h % p, pr), "a different statement must fail"
A2, B2, pr2 = prove_dleq(5, rng)
assert not verify_dleq(A, B, pr2), "a proof for one statement must not verify another"
# the weak Fiat-Shamir forgery from the lesson
r1, r2 = 100, 200
R1, R2 = pow(g, r1, p), pow(h, r2, p)
c = Hq(R1, R2); s = 333; ci = pow(c, -1, q)
fA = pow(pow(g, s, p) * pow(R1, -1, p) % p, ci, p)
fB = pow(pow(h, s, p) * pow(R2, -1, p) % p, ci, p)
assert not verify_dleq(fA, fB, (R1, R2, s)), "the weak Fiat-Shamir forgery must be rejected"
```

:::hint
The proof is $(R_1, R_2, s)$ with $R_1 = g^r$, $R_2 = h^r$ for one random $r$, $c = H(g, h, p, A, B, R_1, R_2)$ and
$s = r + cx \bmod q$. The verifier recomputes $c$ and checks $g^s = R_1A^c$ and $h^s = R_2B^c$.
:::

:::solution
```python
import hashlib
p, q, g, h = 2039, 1019, 4, 9

def Hq(*parts):
    return int.from_bytes(hashlib.sha256(repr(parts).encode()).digest(), "big") % q

def prove_dleq(x, rng):
    A, B = pow(g, x, p), pow(h, x, p)
    r = rng.randrange(q)
    R1, R2 = pow(g, r, p), pow(h, r, p)
    c = Hq("dleq", g, h, p, A, B, R1, R2)
    return A, B, (R1, R2, (r + c * x) % q)

def verify_dleq(A, B, proof):
    R1, R2, s = proof
    for v in (A, B, R1, R2):
        if not (0 < v < p) or pow(v, q, p) != 1:
            return False
    c = Hq("dleq", g, h, p, A, B, R1, R2)
    return pow(g, s, p) == R1 * pow(A, c, p) % p and pow(h, s, p) == R2 * pow(B, c, p) % p
```
Using the *same* $r$ for both commitments is what ties the two logarithms together: completeness gives
$g^s = g^r (g^x)^c$ and $h^s = h^r (h^x)^c$, and the special-soundness extractor applied to both equations yields one $x$ that
works for $A$ and for $B$. Because $A$ and $B$ are inside the hash, the forger can no longer solve for them after seeing $c$:
changing them changes $c$. The label `"dleq"` separates this proof's hashes from any other protocol's, and the subgroup checks
reject malformed elements.
:::
:::

:::exercise [hard] Equivocating with a trapdoor
In a Pedersen commitment $C = g^m h^r$, suppose the committer knows $t$ with $h = g^t$ (for example, because a trusted setup
leaked). Write `equivocate(m, r, m_new, t, q)` that returns `r_new` such that $(m_{\text{new}}, r_{\text{new}})$ opens the same
commitment. Then explain, in a comment, why this shows binding rests on the hardness of computing $\log_g h$.

```python starter
def equivocate(m, r, m_new, t, q):
    # your code here
    pass
```

```python tests
p, q, g = 2039, 1019, 4
t = 345
h = pow(g, t, p)
for m, r, m_new in [(10, 20, 999), (0, 1, 1), (500, 700, 3)]:
    C = pow(g, m, p) * pow(h, r, p) % p
    r_new = equivocate(m, r, m_new, t, q)
    assert 0 <= r_new < q
    assert pow(g, m_new, p) * pow(h, r_new, p) % p == C, "the new opening must match C"
```

:::hint
Write $C = g^{m + tr}$. You need $m_{\text{new}} + t\,r_{\text{new}} \equiv m + tr \pmod q$.
:::

:::solution
```python
def equivocate(m, r, m_new, t, q):
    # C = g^(m + t r). Any opening with m_new + t r_new = m + t r (mod q) is valid,
    # so r_new = r + (m - m_new) / t. Conversely, two openings (m, r) != (m', r') of the same C
    # give t = (m - m') / (r' - r): breaking binding is exactly as hard as computing log_g h.
    return (r + (m - m_new) * pow(t, -1, q)) % q
```
With the trapdoor $t$, a commitment is just $g^{m + tr}$, a single exponent that many pairs $(m, r)$ produce. Knowing $t$, the
committer can open to anything, so binding fails completely, while hiding is untouched. The converse calculation in the
comment is the reduction: an algorithm that finds two openings computes $\log_g h$. This is why $h$ must be generated so that
nobody knows its logarithm (for example, by hashing a public string to a group element), and why SNARK setup ceremonies must
destroy their trapdoors.
:::
:::

:::summary
- A **zero-knowledge proof** is complete, sound (cheaters caught except with small error) and zero knowledge: a **simulator** without the witness reproduces the verifier's view.
- The **graph-isomorphism** protocol has soundness error $\tfrac12$ per round and a rewinding simulator for any verifier.
- **Schnorr's Σ-protocol** ($R = g^r$, $s = r + cx$) has **special soundness** (two transcripts with the same $R$ reveal $x$, making it a proof of knowledge) and **honest-verifier ZK** (choose $c, s$ first, solve for $R$).
- **Fiat–Shamir** replaces the verifier by a hash of the statement and commitments; leaving anything out (**weak Fiat–Shamir**) can let provers prove false statements.
- **Pedersen commitments** are perfectly hiding, binding if $\log_g h$ is unknown, and homomorphic; commitments give ZK proofs for all of NP via 3-colouring.
- Practical systems (SNARKs, STARKs, Bulletproofs) trade proof size, verification time, assumptions and **trusted setup** against each other.
:::
