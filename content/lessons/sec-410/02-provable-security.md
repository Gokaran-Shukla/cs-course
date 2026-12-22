---
title: "Provable security"
minutes: 120
objectives:
  - "State security definitions as games with an adversary's advantage, in both asymptotic and concrete form"
  - "Read and write a security reduction, and turn one into code that converts an attacker into a solver"
  - "Use the hybrid argument and game hopping, including the PRP/PRF switching lemma with its proof"
  - "Judge what a proof does and does not guarantee: tightness, idealised models and the gap to implementations"
---

In 2016 Karthikeyan Bhargavan and Gaëtan Leurent decrypted cookies from HTTPS and OpenVPN
connections that used the 64-bit block ciphers Triple-DES and Blowfish. They did not break either
cipher. They collected about 785 GB of traffic and waited for two ciphertext blocks to collide, which
the birthday paradox makes likely after about $2^{32}$ blocks. Their "Sweet32" attack surprised many
practitioners, but not anyone who had read the security proof of CBC mode: its bound has a term
$(q\ell)^2/2^{n}$, which for $n = 64$ reaches 1 at exactly that amount of data. The proof had predicted
the attack twenty years earlier. This lesson teaches you to read such proofs: what a security
definition is, how a reduction turns any attacker into a solver for a hard problem, how hybrid
arguments and game hops chain small steps, and how to extract the numbers that tell you when a system
stops being safe.

## Security as a game

A proof needs a definition, and modern cryptography defines security as a **game** between a
**challenger**, who runs the scheme with secret keys, and an **adversary** $A$, an arbitrary algorithm.
The game ends with $A$ outputting a bit, and the definition bounds how much better than a trivial
strategy $A$ can do. You met the first examples in sec-311: PRG security, PRP security and IND-CPA.

:::definition Distinguishing advantage
Let $D_0$ and $D_1$ be two distributions (or two oracles), the "real" and the "ideal" world. An adversary
$A$ receives a sample (or oracle access) from one of them and outputs a bit. Its **advantage** is
$$\mathrm{Adv}(A) = \bigl|\Pr[A(D_0) = 1] - \Pr[A(D_1) = 1]\bigr|.$$
:::

Two ways to say "small" are in use.

* **Asymptotic security.** Everything is parametrised by a **security parameter** $\lambda$ (think: key
  length). Adversaries are **probabilistic polynomial-time (PPT)** algorithms. A function $\varepsilon(\lambda)$
  is **negligible** if for every polynomial $p$ there is $\lambda_0$ with $\varepsilon(\lambda) < 1/p(\lambda)$ for all
  $\lambda > \lambda_0$; equivalently it shrinks faster than any inverse polynomial. A scheme is secure if every
  PPT adversary has negligible advantage. Examples: $2^{-\lambda}$ and $\lambda^{-\log \lambda}$ are negligible;
  $\lambda^{-100}$ is not.
* **Concrete security.** A scheme is $(t, q, \varepsilon)$-secure if every adversary running in time at most $t$
  and making at most $q$ oracle queries has advantage at most $\varepsilon$. This is what engineers need: AES
  is believed to be roughly $(t, q, t/2^{128} + q^2/2^{129})$-secure as a PRF (the second term is the switching
  lemma you will prove below).

The asymptotic view is robust and composes neatly: a polynomial times a negligible function is negligible,
so a polynomial number of steps that each lose a negligible amount still lose a negligible amount. The
concrete view tells you *how many* steps you can afford. Good papers state both.

The quantity being measured can always be estimated empirically for a toy scheme, which is a good way to
build intuition. Here a "PRG" built from a linear congruential generator (the kind behind many standard
library `rand()` functions) is distinguished from random with advantage close to 1, by noticing that the
lowest bit of an LCG modulo a power of two alternates:

```python run
import numpy as np
rng = np.random.default_rng(0)

def lcg_prg(seed, blocks=8):
    """A bad PRG: 8 outputs of the 32-bit LCG x -> 1664525 x + 1013904223 mod 2^32."""
    out, x = [], seed
    for _ in range(blocks):
        x = (1664525 * x + 1013904223) % 2**32
        out.append(x)
    return out

def D(y):
    """Distinguisher: output 1 if the lowest bits alternate."""
    low = [v & 1 for v in y]
    return int(all(low[i] != low[i + 1] for i in range(len(low) - 1)))

def advantage(D, real, ideal, trials=20000):
    p_real = np.mean([D(real()) for _ in range(trials)])
    p_ideal = np.mean([D(ideal()) for _ in range(trials)])
    return p_real, p_ideal, abs(p_real - p_ideal)

real = lambda: lcg_prg(int(rng.integers(0, 2**32)))
ideal = lambda: rng.integers(0, 2**32, 8).tolist()
p1, p0, adv = advantage(D, real, ideal)
print("Pr[D=1 | LCG] = %.3f   Pr[D=1 | uniform] = %.4f   advantage = %.3f" % (p1, p0, adv))
print("exact advantage: 1 - 2/2^8 =", 1 - 2 / 2**8)
```

## Reductions: proofs by contrapositive

We cannot prove that AES or discrete logarithms are hard; that would imply $\mathrm{P} \ne \mathrm{NP}$ and
more. What we *can* prove is a **conditional** statement: "if the building block is secure, so is the
construction". The proof is a **reduction**: we show how to turn any adversary $A$ against the construction
into an adversary $B$ against the building block, with related running time and advantage. If no good $B$
exists, no good $A$ exists.

:::definition Reduction
A **reduction** from the security of $\Pi$ to an assumption $X$ is an efficient algorithm $B$ that, given
black-box access to any adversary $A$ attacking $\Pi$, attacks $X$ with
$\mathrm{Adv}_X(B^A) \ge \mathrm{Adv}_\Pi(A)/L$ and running time $t_B \le t_A + t_{\mathrm{extra}}$. The factor $L$ is
the **loss**; the reduction is **tight** if $L$ is a small constant.
:::

Here is the reduction behind every stream cipher. Let $G : \{0,1\}^n \to \{0,1\}^{\ell}$ and encrypt
$m \in \{0,1\}^\ell$ under key $k$ as $E_k(m) = G(k) \oplus m$. **One-time (eavesdropper) security** is the game:
$A$ picks two messages $m_0, m_1$ of length $\ell$; the challenger picks a random key $k$ and bit $b$ and
gives $A$ the ciphertext $c = G(k) \oplus m_b$; $A$ outputs a guess $b'$ and wins if $b' = b$. Define
$\varepsilon_A = \Pr[\text{win}] - \tfrac12$.

:::theorem PRG implies one-time secure encryption
For every adversary $A$ there is a distinguisher $B$ for $G$, running in about the same time, with
$\mathrm{Adv}^{\mathrm{prg}}_G(B) = \varepsilon_A$. Hence if $G$ is a secure PRG, $\varepsilon_A$ is negligible.
:::

:::proof
Construct $B$: on input $y \in \{0,1\}^\ell$, run $A$ to get $(m_0, m_1)$, pick a random bit $b$, give $A$
the ciphertext $c = y \oplus m_b$, receive $b'$, and output $1$ if $b' = b$, else $0$.

*Case $y = G(k)$ for random $k$.* Then $c$ is exactly a real ciphertext and $A$'s view is exactly the
game's, so $\Pr[B = 1] = \Pr[A \text{ wins}] = \tfrac12 + \varepsilon_A$.

*Case $y$ uniform.* Then $c = y \oplus m_b$ is uniform and independent of $b$ (the one-time pad), so
$A$'s output is independent of $b$ and $\Pr[B = 1] = \tfrac12$.

Subtracting, $\mathrm{Adv}^{\mathrm{prg}}_G(B) = |\tfrac12 + \varepsilon_A - \tfrac12| = \varepsilon_A$. $B$'s running time is $A$'s plus one
XOR and a coin flip. $\blacksquare$
:::

Notice the shape, because every reduction has it: $B$ **simulates** $A$'s world using its own challenge,
and the simulation is *perfect* in the real case and *useless to $A$* in the ideal case. The hard part of
writing a reduction is always making the simulation faithful; the most common error in published proofs
is a simulation that differs from the real game in some corner case.

:::example Is a doubled PRG still a PRG?
**Problem.** $G : \{0,1\}^n \to \{0,1\}^{2n}$ is a secure PRG. Is $G'(s) = G(s) \,\|\, G(s)$ a secure PRG?

**Plan.** Before attempting a proof, look for an attack: repeated structure is suspicious.

**Solution.**

1. Distinguisher $D(z)$: split $z$ into halves $z_1, z_2$ of $2n$ bits; output 1 if $z_1 = z_2$.
2. On $G'(s)$ the halves are always equal: $\Pr[D = 1] = 1$.
3. On uniform $z$ of $4n$ bits the halves are equal with probability $2^{-2n}$.
4. So $\mathrm{Adv}(D) = 1 - 2^{-2n}$: $G'$ is badly broken whatever $G$ is.

**Check.** The lesson generalises: a "proof" that $G'$ is secure would have to fail somewhere, and it fails
in the simulation step, since a reduction given one string $y$ cannot produce a sample whose two halves
are *independent* challenges. Contrast $G''(s_1, s_2) = G(s_1)\,\|\,G(s_2)$ with independent seeds, which
*is* secure, by the hybrid argument below. Seeds, nonces and keys that are "the same but used twice"
are behind many real breaks, from two-time pads to nonce reuse in sec-311.
:::

## The hybrid argument

Many constructions use a primitive many times. The **hybrid argument** proves security by walking from
the real world to the ideal world one step at a time.

:::theorem Many independent PRG outputs
If $G$ is a PRG with $\mathrm{Adv}^{\mathrm{prg}}_G(B) \le \varepsilon$ for all $B$ running in time $t$, then
$G^{(q)}(s_1, \dots, s_q) = G(s_1)\,\|\,\cdots\,\|\,G(s_q)$ satisfies $\mathrm{Adv}(A) \le q\,\varepsilon$ for all $A$
running in time about $t - q\,t_G$, where $t_G$ is the time to evaluate $G$.
:::

:::proof
Define **hybrid** distributions $H_0, \dots, H_q$: in $H_i$ the first $i$ blocks are $G(s_j)$ for fresh random
seeds and the remaining $q - i$ blocks are uniform. Then $H_q$ is the real output of $G^{(q)}$ and $H_0$ is
uniform. Write $p_i = \Pr[A(H_i) = 1]$. By the triangle inequality,
$$\mathrm{Adv}(A) = |p_q - p_0| = \Bigl|\sum_{i=1}^{q} (p_i - p_{i-1})\Bigr| \le \sum_{i=1}^{q} |p_i - p_{i-1}|.$$
For each $i$, build $B_i$: on input $y$, sample $G(s_1), \dots, G(s_{i-1})$ itself, put $y$ in block $i$,
fill blocks $i+1, \dots, q$ with uniform strings, and run $A$. If $y = G(s)$, $A$ sees $H_i$; if $y$ is
uniform, $A$ sees $H_{i-1}$. So $|p_i - p_{i-1}| = \mathrm{Adv}(B_i) \le \varepsilon$, and the sum is at most $q\varepsilon$.
(A single reduction $B$ that picks $i$ at random achieves advantage exactly $\mathrm{Adv}(A)/q$, a loss of $q$.)
$\blacksquare$
:::

The averaging step hides a useful fact: some consecutive pair of hybrids must differ by at least
$\mathrm{Adv}(A)/q$. Here it is numerically. A slightly biased "PRG" outputs a first bit equal to 1 with probability
$\tfrac12 + \beta$; the adversary takes a majority vote over the first bits of $q$ blocks. We can compute every
hybrid probability exactly with binomial distributions.

```python run
import numpy as np
from scipy.stats import binom

def hybrid_probs(q, beta):
    """p_i = Pr[majority of q first-bits is 1] when i blocks are biased and q - i are uniform."""
    ps = []
    for i in range(q + 1):
        biased = binom.pmf(np.arange(i + 1), i, 0.5 + beta)
        fair = binom.pmf(np.arange(q - i + 1), q - i, 0.5)
        total = np.convolve(biased, fair)          # distribution of the number of ones
        ps.append(total[q // 2 + 1:].sum())        # q is odd: majority means > q/2
    return ps

q, beta = 101, 0.02
p = hybrid_probs(q, beta)
gaps = np.diff(p)
print("p_0 = %.4f (uniform)   p_q = %.4f (real)" % (p[0], p[-1]))
print("total advantage %.4f = sum of gaps %.4f" % (p[-1] - p[0], gaps.sum()))
print("largest single gap %.5f >= advantage / q = %.5f" % (gaps.max(), (p[-1] - p[0]) / q))
print("single-block advantage of a 1-bit test: %.4f" % beta)
```

Two lessons hide in the output. The majority test over 101 blocks has advantage about 0.157, far more than
the single-block bias $\beta = 0.02$: weak biases add up, which is why they matter. And the largest single gap,
about 0.0016, is just above the average $0.157/101$, exactly as the pigeonhole step promises. (The theorem's
bound $q\beta \approx 2$ is vacuous here: a guarantee is an upper bound, not an estimate.)

## Game hopping and the switching lemma

Complex proofs are written as a sequence of games $G_0, G_1, \dots, G_k$, where $G_0$ is the real attack game
and $G_k$ is one in which the adversary obviously cannot win. Each **hop** is justified in one of three ways:

1. **Bridging step**: the games are the same distribution written differently; probabilities are equal.
2. **Reduction step**: telling $G_i$ from $G_{i+1}$ is breaking an assumption; the difference is bounded by its advantage.
3. **Failure-event step**: the games are identical unless a "bad" event happens.

The third kind rests on a one-line lemma that Mihir Bellare and Phillip Rogaway called the **fundamental lemma
of game playing**.

:::theorem Identical-until-bad
If games $G$ and $G'$ are identical unless an event $\mathrm{Bad}$ occurs (they run the same code with the same
randomness up to the moment $\mathrm{Bad}$ is set), then $|\Pr[G \Rightarrow 1] - \Pr[G' \Rightarrow 1]| \le \Pr[\mathrm{Bad}]$.
:::

:::proof
On the event $\neg\mathrm{Bad}$ the two games produce the same output, so
$\Pr[G \Rightarrow 1 \wedge \neg\mathrm{Bad}] = \Pr[G' \Rightarrow 1 \wedge \neg\mathrm{Bad}]$. Hence
$|\Pr[G \Rightarrow 1] - \Pr[G' \Rightarrow 1]| = |\Pr[G \Rightarrow 1 \wedge \mathrm{Bad}] - \Pr[G' \Rightarrow 1 \wedge \mathrm{Bad}]|$, a difference of two
numbers in $[0, \Pr[\mathrm{Bad}]]$, so at most $\Pr[\mathrm{Bad}]$. $\blacksquare$
:::

Its most famous application lets us analyse modes of operation as if the block cipher were a random
*function*, even though it is a *permutation*.

:::theorem PRP/PRF switching lemma
Let $\pi$ be a uniformly random permutation and $f$ a uniformly random function on $\{0,1\}^n$. Any adversary
making $q$ queries satisfies $\bigl|\Pr[A^{\pi} = 1] - \Pr[A^{f} = 1]\bigr| \le \dfrac{q(q-1)}{2^{n+1}}$.
:::

:::proof
Assume without loss of generality that $A$ never repeats a query. Implement $f$ by **lazy sampling**: answer each
new query with a fresh uniform $n$-bit string. Implement $\pi$ the same way, but if the fresh string equals an
earlier answer, set $\mathrm{Bad}$ and resample from the unused values. These two games are identical until $\mathrm{Bad}$.
The $i$-th answer collides with one of the $i - 1$ earlier ones with probability at most $(i-1)/2^n$, so
$\Pr[\mathrm{Bad}] \le \sum_{i=1}^{q} (i-1)/2^n = q(q-1)/2^{n+1}$. Apply identical-until-bad. $\blacksquare$
:::

The bound is tight: the adversary that queries $q$ distinct inputs and outputs 1 when it sees two equal
outputs (impossible for a permutation) achieves about that advantage. Watch the simulation agree with the
formula, on a 16-bit block so collisions come quickly:

```python run
import numpy as np
rng = np.random.default_rng(1)
n = 16
for q in [50, 100, 300]:
    trials = 4000
    # Against a random permutation this adversary never sees a collision, so its advantage
    # is just the collision probability for a random function.
    hits = sum(len(set(rng.integers(0, 2**n, q).tolist())) < q for _ in range(trials))
    print("q = %3d   simulated advantage %.3f   bound q(q-1)/2^(n+1) = %.3f   exact 1-exp(-q^2/2^(n+1)) = %.3f"
          % (q, hits / trials, q * (q - 1) / 2**(n + 1), 1 - np.exp(-q * (q - 1) / 2**(n + 1))))
```

At $q = 300$ the simple bound (0.68) overshoots the exact value (0.50) because a union bound overcounts, but
both say the same thing: security is gone around $q \approx 2^{n/2}$.

:::example Reading the bound for counter mode
**Problem.** Randomised counter mode encrypts each message of $\ell$ blocks with a random $n$-bit starting
counter $r$ as $c_j = m_j \oplus E_k(r + j)$. Bound the IND-CPA advantage of an adversary that encrypts $q$
messages, and evaluate it for AES ($n = 128$) and for a 64-bit block cipher.

**Plan.** Hop from $E_k$ to a random permutation (reduction to PRP security), then to a random function
(switching lemma), then argue the ciphertexts are uniform unless two counter ranges overlap (identical-until-bad).

**Solution.**

1. $G_0 \to G_1$: replace $E_k$ by a random permutation $\pi$. Cost: $\mathrm{Adv}^{\mathrm{prp}}_E(B)$.
2. $G_1 \to G_2$: replace $\pi$ by a random function $f$. At most $q\ell$ blocks are evaluated in total (counting the
   challenge), so the cost is at most $(q\ell)^2/2^{n+1}$.
3. In $G_2$, if no two of the $q$ counter ranges $\{r_i + 1, \dots, r_i + \ell\}$ overlap, every keystream block is a fresh
   uniform value and the challenge ciphertext is a one-time pad: advantage 0. Two ranges with uniform starts overlap
   with probability at most $(2\ell - 1)/2^n$, so by a union bound over pairs, $\Pr[\mathrm{Bad}] \le \binom{q}{2}\frac{2\ell-1}{2^n} \le \frac{q^2 \ell}{2^n}$.
4. Total: $\mathrm{Adv}^{\mathrm{cpa}} \le \mathrm{Adv}^{\mathrm{prp}}_E(B) + \dfrac{(q\ell)^2}{2^{n+1}} + \dfrac{q^2\ell}{2^n}$.

```python run
from math import log2
def ctr_bound_log2(log_q, log_l, n):
    a = 2 * (log_q + log_l) - (n + 1)       # switching lemma term
    b = 2 * log_q + log_l - n               # counter overlap term
    return log2(2**a + 2**b)

print("AES,  2^32 messages of 2^16 blocks (1 MiB): bound = 2^%.1f" % ctr_bound_log2(32, 16, 128))
print("64-bit block, 2^16 messages of 2^16 blocks (32 GiB total): bound = 2^%.1f" % ctr_bound_log2(16, 16, 64))
```

**Check.** For AES the extra terms are about $2^{-33}$: negligible next to anything else. For a 64-bit block
the bound reaches $2^{-1}$ after $2^{32}$ blocks, 32 GiB of data, exactly the regime of the Sweet32 attack. The
proof does not merely permit the attack; its dominant term *is* the attack.
:::

## What a proof does not tell you

A theorem is only as good as its definition, its model and its assumptions. When you read a proof, ask five
questions.

1. **Is the definition the right one?** IND-CPA says nothing about an attacker who can submit chosen ciphertexts;
   padding-oracle attacks (sec-311) live exactly in that gap, and IND-CCA closes it. A proof of the wrong property
   is no protection.
2. **Is the reduction tight?** A loss factor $L$ means the scheme is only as strong as the assumption *minus* $\log_2 L$
   bits. Full-domain-hash RSA signatures have a proof with loss about $q_H$, the number of hash queries: with
   $q_H = 2^{60}$ the 2048-bit modulus must be pushed up for the proof to mean anything. Multi-user settings add
   another factor of the number of users. Neal Koblitz and Alfred Menezes' essays "Another look at provable
   security" collect cases where non-tight proofs misled designers.
3. **Which model?** A proof in the **standard model** assumes only the stated hardness assumptions. A proof in the
   **random oracle model (ROM)** treats a hash function as a truly random function that the reduction may
   *program*. ROM proofs are a useful heuristic, and most deployed signatures and key exchanges rely on them, but
   Ran Canetti, Oded Goldreich and Shai Halevi showed in 1998 that there are (contrived) schemes secure in the ROM
   and insecure with *every* real hash function. The **generic group model** plays a similar role for discrete logarithms.
4. **Are the assumptions plausible?** "Hard" assumptions differ greatly in how long and hard they have been
   studied. Factoring and discrete logarithms have decades of attention (and a quantum threat, lesson 6); a new
   ad-hoc assumption invented for one paper deserves suspicion.
5. **Does the model match the implementation?** Proofs model algorithms, not machines. Lesson 1's side channels
   leak exactly what the definitions assume is hidden. "Provably secure" schemes have been broken through timing,
   bad randomness, error messages and parsing bugs, none of which appear in the game.

:::aside Simulation-based definitions
Game-based definitions say "the adversary cannot tell these two worlds apart". A second style says "anything the
adversary learns, it could have computed itself". Formally, for every real adversary there is a **simulator**
that, given only what the adversary is allowed to learn, produces a view indistinguishable from the real one.
Shafi Goldwasser and Silvio Micali proved in 1984 that this **semantic security** is equivalent to
indistinguishability for encryption. The simulation style becomes essential for protocols, where "what you are
allowed to learn" is complicated: it is the language of zero-knowledge proofs (lesson 4) and of secure
multiparty computation (lesson 5), where security means "the real protocol is as good as an ideal trusted party".
:::

:::warning Common mistakes
1. **Reducing in the wrong direction.** To prove the construction secure, you turn an attacker on the
   *construction* into an attacker on the *assumption*. Showing that breaking the assumption breaks the
   construction proves nothing about security.
2. **An unfaithful simulation.** The reduction must give $A$ exactly the distribution it expects (correct key
   distribution, consistent oracle answers, same message lengths). If $A$ can detect the simulation, the bound fails.
3. **Ignoring the loss.** "Secure if AES is secure" with a loss of $2^{64}$ is a far weaker statement than with a loss of 2.
4. **Confusing negligible with small.** $2^{-40}$ is small but, for an adversary making $2^{40}$ attempts, not
   comfortable; $\lambda^{-3}$ looks tiny for $\lambda = 1000$ but is not negligible.
5. **Forgetting the adversary's resources.** A bound in terms of $q$ is useless until you plug in a realistic
   $q$, as the Sweet32 example shows.
6. **Treating a ROM proof as a standard-model proof.** It is evidence, not a guarantee, and it assumes the hash
   is used exactly as modelled (domain separation, full input).
:::

:::quiz Quick check
- q: "Which of these functions of the security parameter n are negligible? Select all that apply."
  type: multi
  options: ["$2^{-n}$", "$n^{-50}$", "$2^{-\\sqrt{n}}$", "$1/(n \\log n)$"]
  answer: [A, C]
  solution: |
    1. $2^{-n}$ shrinks faster than $1/p(n)$ for every polynomial $p$: negligible (A).
    2. $n^{-50}$ is an inverse polynomial, so it is not smaller than $n^{-51}$ eventually: not negligible.
    3. $2^{-\sqrt{n}}$: for any $c$, $2^{\sqrt{n}} > n^c$ once $n$ is large, so it is negligible (C).
    4. $1/(n \log n)$ is larger than $1/n^2$, an inverse polynomial: not negligible.
- q: "In the proof that a PRG gives one-time secure encryption, what does the distinguisher B do with its challenge string y?"
  options: ["Uses y as the key and encrypts with G(y)", "XORs y with one of the adversary's two messages and gives the result to the adversary", "Checks whether y is in the range of G", "Gives y to the adversary unchanged as a hint"]
  answer: B
  solution: |
    1. B must simulate the encryption game, so it forms a ciphertext $c = y \oplus m_b$ for a random $b$: **B**.
    2. If $y = G(k)$ the simulation is perfect; if $y$ is uniform, $c$ is a one-time pad and hides $b$.
    3. A would not simulate the game; C needs exponential time in general; D gives the adversary the wrong distribution.
- q: "A mode of operation has security bound Adv_prp + (q l)^2 / 2^(n+1). With a 128-bit block, roughly how many blocks can be encrypted before the second term reaches 2^-32?"
  options: ["$2^{32}$", "$2^{48}$", "$2^{64}$", "$2^{96}$"]
  answer: B
  solution: |
    1. Let $N = q\ell$ blocks. We need $N^2 / 2^{129} = 2^{-32}$.
    2. So $N^2 = 2^{97}$ and $N = 2^{48.5}$, about $2^{48}$ blocks: **B**.
    3. $2^{64}$ is the birthday point where the bound reaches about 1/2, far too late; $2^{32}$ is overly cautious; $2^{96}$ ignores the square.
- q: "What is the main reason a security proof in the random oracle model is weaker evidence than one in the standard model?"
  options: ["Random oracles are slower than real hash functions", "Some schemes are secure in the random oracle model but insecure with every real hash function", "Random oracle proofs never give concrete bounds", "The random oracle model assumes P = NP"]
  answer: B
  solution: |
    1. The ROM replaces a hash by an ideal random function the reduction can program.
    2. Canetti, Goldreich and Halevi built schemes secure in the ROM yet broken by *any* instantiation: **B**.
    3. A is about speed, irrelevant to proofs; C is false (ROM proofs usually give concrete bounds); D is unrelated.
:::

## Exercises

:::exercise [easy] Break the doubled PRG
`G2(s)` returns a 32-bit integer whose top 16 bits equal its bottom 16 bits (a "PRG" applied twice to the same
seed). Write a distinguisher `D(z)` that returns 1 for outputs of this kind and rarely for uniform 32-bit integers.

```python starter
def D(z):
    # z is an integer in [0, 2**32)
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
def G2(s):
    h = (s * 40503 + 12345) % 2**16      # some 16-bit function of the seed
    return (h << 16) | h
real = np.mean([D(G2(int(rng.integers(0, 2**16)))) for _ in range(5000)])
ideal = np.mean([D(int(rng.integers(0, 2**32))) for _ in range(5000)])
assert real - ideal > 0.99, f"advantage too small: {real - ideal}"
```

:::solution
```python
def D(z):
    return int((z >> 16) == (z & 0xFFFF))
```
The two halves of a real output are always equal, so $\Pr[D = 1 \mid \text{real}] = 1$. For a uniform
32-bit integer the halves agree with probability $2^{-16}$, so the advantage is $1 - 2^{-16}$.
:::
:::

:::exercise [easy] When does the birthday bound bite?
Write `switching_bound(q, n)` returning $q(q-1)/2^{n+1}$, and `max_queries(n, eps)` returning the largest
integer $q$ with `switching_bound(q, n) <= eps`.

```python starter
def switching_bound(q, n):
    # your code here
    pass

def max_queries(n, eps):
    # your code here
    pass
```

```python tests
assert switching_bound(1, 64) == 0
assert abs(switching_bound(2**16, 32) - (2**16 * (2**16 - 1)) / 2**33) < 1e-15
for n, eps in [(16, 0.01), (64, 2**-20), (128, 2**-32), (32, 0.5)]:
    q = max_queries(n, eps)
    assert switching_bound(q, n) <= eps < switching_bound(q + 1, n), f"wrong q for n={n}, eps={eps}"
print(max_queries(64, 2**-20), "queries keep a 64-bit PRP within 2^-20 of a PRF")
```

:::hint
Start from $q \approx \sqrt{2^{n+1}\varepsilon}$ and adjust by one or two up or down. Use integers (`math.isqrt`) for
large $n$, because floating point cannot represent $2^{129}$ exactly near the boundary.
:::

:::solution
```python
from math import isqrt

def switching_bound(q, n):
    return q * (q - 1) / 2**(n + 1)

def max_queries(n, eps):
    q = isqrt(int(2**(n + 1) * eps)) + 2
    while switching_bound(q, n) > eps:
        q -= 1
    while switching_bound(q + 1, n) <= eps:
        q += 1
    return q
```
Solving $q^2 \approx 2^{n+1}\varepsilon$ gives the starting point; the two loops correct rounding. For $n = 64$ and
$\varepsilon = 2^{-20}$ the answer is about $2^{22.5}$: a 64-bit block cipher should be rekeyed after a few million blocks
if you want the switching term below one in a million.
:::
:::

:::exercise [medium] A PRF that is not one
$F_k(x) = k \oplus x$ on 32-bit values. Write `distinguisher(oracle)` that makes two queries to `oracle` (either
$F_k$ for a random $k$ or a truly random function) and returns 1 if it believes it is talking to $F_k$.

```python starter
def distinguisher(oracle):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
def real_oracle():
    k = int(rng.integers(0, 2**32))
    return lambda x: k ^ x
def random_oracle():
    table = {}
    def f(x):
        if x not in table:
            table[x] = int(rng.integers(0, 2**32))
        return table[x]
    return f
p1 = np.mean([distinguisher(real_oracle()) for _ in range(3000)])
p0 = np.mean([distinguisher(random_oracle()) for _ in range(3000)])
assert p1 - p0 > 0.99, f"advantage {p1 - p0}"
```

:::hint
For $F_k$, the XOR of two outputs does not depend on $k$ at all.
:::

:::solution
```python
def distinguisher(oracle):
    x1, x2 = 0, 1
    return int(oracle(x1) ^ oracle(x2) == x1 ^ x2)
```
$F_k(x_1) \oplus F_k(x_2) = x_1 \oplus x_2$ for every key, so the test always passes against $F_k$. Against a random
function the two outputs are independent and uniform, so the test passes with probability $2^{-32}$. Advantage
$1 - 2^{-32}$. Any PRF candidate that is linear (over XOR, or any group) falls to the same idea.
:::
:::

:::exercise [medium] Exact hybrids
A "PRG" outputs blocks whose first bit is 1 with probability $\tfrac12 + \beta$. The adversary sees $q$ blocks ($q$ odd)
and outputs 1 if the majority of first bits are 1. Write `hybrid_probs(q, beta)` returning the list
$p_0, \dots, p_q$, where $p_i$ is the probability that the adversary outputs 1 when the first $i$ blocks are biased and
the rest uniform. Then write `largest_gap(ps)` returning $\max_i |p_i - p_{i-1}|$.

```python starter
import numpy as np
from scipy.stats import binom

def hybrid_probs(q, beta):
    # your code here
    pass

def largest_gap(ps):
    # your code here
    pass
```

```python tests
import numpy as np
ps = hybrid_probs(7, 0.1)
assert len(ps) == 8
assert abs(ps[0] - 0.5) < 1e-12, "with no biased blocks the majority is a fair coin"
from scipy.stats import binom
assert abs(ps[-1] - binom.sf(3, 7, 0.6)) < 1e-12, "all blocks biased"
assert all(ps[i] < ps[i + 1] for i in range(7)), "more biased blocks, more ones"
for q, beta in [(7, 0.1), (51, 0.03), (101, 0.01)]:
    ps = hybrid_probs(q, beta)
    assert largest_gap(ps) >= (ps[-1] - ps[0]) / q - 1e-12, "some hybrid gap must carry its share"
```

:::solution
```python
import numpy as np
from scipy.stats import binom

def hybrid_probs(q, beta):
    ps = []
    for i in range(q + 1):
        biased = binom.pmf(np.arange(i + 1), i, 0.5 + beta)
        fair = binom.pmf(np.arange(q - i + 1), q - i, 0.5)
        ones = np.convolve(biased, fair)       # pmf of the total number of ones
        ps.append(float(ones[q // 2 + 1:].sum()))
    return ps

def largest_gap(ps):
    return max(abs(ps[i] - ps[i - 1]) for i in range(1, len(ps)))
```
The number of ones is the sum of two independent binomials, whose distribution is the convolution of their
probability mass functions. The telescoping sum $p_q - p_0 = \sum (p_i - p_{i-1})$ has $q$ terms, so the largest
must be at least the average: this is the pigeonhole step that turns any adversary against $q$ blocks into a
distinguisher for one block that loses only a factor $q$.
:::
:::

:::exercise [hard] A reduction you can run
Implement the reduction from the theorem "PRG implies one-time secure encryption". Write `B(y, A, rng)`: it gets a
32-bit challenge `y` and an adversary object `A` with methods `A.choose()` returning two 32-bit messages and
`A.guess(c)` returning a bit, and returns 1 if `A` guesses the hidden bit correctly. The tests measure B's advantage
against a weak $G$ and check that it matches the adversary's advantage $\varepsilon_A$.

```python starter
def B(y, A, rng):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
def G(s):                               # weak PRG: 16-bit seed -> its value repeated twice
    return (s << 16) | s
class Halves:                           # wins the encryption game every time
    def choose(self): return 0, 1
    def guess(self, c): return 0 if (c >> 16) == (c & 0xFFFF) else 1
class Lazy(Halves):                     # wins only when it does not flip a coin
    def guess(self, c):
        return int(rng.integers(0, 2)) if rng.random() < 0.5 else Halves.guess(self, c)

for A, eps in [(Halves(), 0.5), (Lazy(), 0.25)]:
    p_real = np.mean([B(G(int(rng.integers(0, 2**16))), A, rng) for _ in range(6000)])
    p_unif = np.mean([B(int(rng.integers(0, 2**32)), A, rng) for _ in range(6000)])
    assert abs((p_real - p_unif) - eps) < 0.04, f"advantage {p_real - p_unif:.3f}, expected {eps}"
```

:::hint
Follow the proof exactly: get $(m_0, m_1)$ from `A.choose()`, flip a bit $b$ with `rng`, form $c = y \oplus m_b$,
and compare `A.guess(c)` with $b$.
:::

:::solution
```python
def B(y, A, rng):
    m0, m1 = A.choose()
    b = int(rng.integers(0, 2))
    c = y ^ (m1 if b else m0)
    return int(A.guess(c) == b)
```
When `y` is a real output of `G`, `c` is distributed exactly like a ciphertext in the game, so $B$ outputs 1 with
probability $\tfrac12 + \varepsilon_A$ (1.0 for `Halves`, 0.75 for `Lazy`). When `y` is uniform, `c` is a one-time-pad
encryption that carries no information about `b`, so $B$ outputs 1 with probability $\tfrac12$. The measured
advantage is therefore $\varepsilon_A$, exactly as the proof claims, and the reduction is tight (loss 1).
:::
:::

:::exercise [hard] Prove a composition
Let $G : \{0,1\}^n \to \{0,1\}^{2n}$ be a PRG with advantage at most $\varepsilon$ against all distinguishers running in
time $t$. Define $G_2 : \{0,1\}^n \to \{0,1\}^{3n}$ by: compute $G(s) = y_0 \,\|\, y_1$ with $|y_0| = |y_1| = n$, and output
$y_0 \,\|\, G(y_1)$. Prove that $G_2$ is a PRG with advantage at most $2\varepsilon$ (against distinguishers running in time
about $t - t_G$). Use two hybrids and write each reduction explicitly.

:::hint
Use three distributions: $H_0 = G_2(s)$; $H_1 = u_0 \,\|\, G(u_1)$ with $u_0, u_1$ uniform $n$-bit strings; $H_2$ uniform
on $3n$ bits. Each neighbouring pair differs by one use of $G$.
:::

:::solution
Let $D$ be any distinguisher and $p_j = \Pr[D(H_j) = 1]$.

1. **$H_0$ to $H_1$.** Build $B_1$: on input $z \in \{0,1\}^{2n}$, split $z = z_0 \| z_1$ and output $D(z_0 \,\|\, G(z_1))$.
   If $z = G(s)$, the input to $D$ is exactly $G_2(s)$, distributed as $H_0$. If $z$ is uniform, $z_0, z_1$ are
   independent uniform strings and the input is distributed as $H_1$. So $|p_0 - p_1| = \mathrm{Adv}(B_1) \le \varepsilon$.
   $B_1$ runs in time $t_D + t_G$.
2. **$H_1$ to $H_2$.** Build $B_2$: on input $w \in \{0,1\}^{2n}$, pick uniform $u_0 \in \{0,1\}^n$ and output $D(u_0 \,\|\, w)$.
   If $w = G(u_1)$ for uniform $u_1$, the input is $H_1$; if $w$ is uniform, the input is uniform on $3n$ bits, $H_2$.
   So $|p_1 - p_2| = \mathrm{Adv}(B_2) \le \varepsilon$.
3. By the triangle inequality, $\mathrm{Adv}(D) = |p_0 - p_2| \le |p_0 - p_1| + |p_1 - p_2| \le 2\varepsilon$. $\blacksquare$

The same argument repeated $k$ times shows that iterating "output half, re-seed with the other half" stretches $n$
bits to $(k+1)n$ bits with advantage at most $k\varepsilon$: this is how one secure PRG with a little stretch yields any
polynomial stretch, and, arranged in a binary tree, how Goldreich, Goldwasser and Micali built a pseudorandom
*function* from a PRG.
:::
:::

:::summary
- Security is defined by a **game**; the adversary's **advantage** measures how much better than trivial it does. Asymptotic security asks for negligible advantage against PPT adversaries; **concrete security** gives a bound in terms of time $t$ and queries $q$.
- A **reduction** turns any adversary against a construction into one against an assumption by **simulating** the adversary's world; its quality is measured by the **loss**.
- The **hybrid argument** walks from real to ideal one step at a time; a telescoping sum shows some step carries at least $1/q$ of the advantage, so the loss is $q$.
- **Game hopping** chains bridging, reduction and failure-event steps; the identical-until-bad lemma bounds the last kind, and gives the **PRP/PRF switching lemma** $q(q-1)/2^{n+1}$.
- Plugging numbers into bounds tells you when to rekey: birthday terms make 64-bit blocks unsafe after about $2^{32}$ blocks (Sweet32).
- A proof is only as good as its **definition, model (standard vs random oracle), assumptions, tightness** and the match between model and implementation.
:::
