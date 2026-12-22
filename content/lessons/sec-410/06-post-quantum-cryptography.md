---
title: "Post-quantum cryptography"
minutes: 120
objectives:
  - "Explain which cryptography Shor's and Grover's algorithms break or weaken, and why migration is urgent now"
  - "Define the learning-with-errors problem and show why noise turns easy linear algebra into a hard problem"
  - "Build and analyse Regev encryption and a ring-LWE scheme in the style of ML-KEM, including decryption failure"
  - "Implement hash-based signatures (Lamport one-time signatures and Merkle trees) and explain their state problem"
  - "Plan a migration: hybrid key exchange, sizes, crypto agility and implementation pitfalls"
---

Everything in sec-311's public-key lesson rests on two problems, factoring and discrete logarithms, and in 1994 Peter Shor
showed that a large enough quantum computer solves both in polynomial time. No such machine exists yet; estimates of when one
might range from about a decade to never. Why, then, did the US federal standards process publish its first post-quantum
standards, FIPS 203, 204 and 205, in August 2024, and why had major browsers and messaging apps already switched their key
exchange to post-quantum hybrids by then? Because an attacker can **record encrypted traffic today and decrypt it once a quantum
computer exists**. If your medical records or state secrets must stay confidential for 20 years, and migrating a large system
takes 10, you are already late. This lesson explains the threat precisely and builds the new mathematics, lattices and hash
trees, from scratch in small runnable examples.

## The quantum threat, precisely

A quantum computer is not a faster classical computer; it speeds up specific problems (you met the model in the quantum
computing track, if you took it). Two algorithms matter for cryptography.

* **Shor's algorithm** finds the period of a function $x \mapsto a^x \bmod N$ using the quantum Fourier transform, which yields the
  factors of $N$; the same idea computes discrete logarithms in any finite cyclic group, including elliptic-curve groups. It runs in
  time polynomial in the key length. **RSA, finite-field Diffie–Hellman, DSA, ECDH, ECDSA and EdDSA are all completely broken**: no
  larger key size helps. Resource estimates for RSA-2048 have fallen over the years, from billions of physical qubits to under a
  million noisy qubits running for about a week, but all remain far beyond today's machines.
* **Grover's algorithm** searches an unstructured space of size $N$ in about $\sqrt{N}$ steps. A 128-bit key search costs about $2^{64}$
  quantum operations, but those operations must run *sequentially* on an error-corrected machine, so in practice the attack is much
  harder than $2^{64}$ classical work. **Symmetric cryptography and hashes survive**: use 256-bit keys (AES-256) where long-term
  security against quantum adversaries is required, and keep SHA-256 or larger hashes.

Michele Mosca turned the urgency into an inequality. Let $x$ be how long your data must stay secret, $y$ how long migration takes, and
$z$ how long until a cryptographically relevant quantum computer exists. If
$$x + y > z,$$
data encrypted today will be exposed. For key exchange this "harvest now, decrypt later" threat is immediate. For **signatures** it
is less urgent (a forged signature in 2040 does not change a signature verified in 2025), except for long-lived roots of trust such
as firmware keys and certificate authorities.

:::example Does this system need to migrate now?
**Problem.** A health-records service encrypts data in transit with ECDH-based TLS and at rest with AES-128 under keys
wrapped by RSA-2048. Records must stay confidential for 25 years. The team estimates migration will take 6 years. Assume, as a
planning figure, that a cryptographically relevant quantum computer might exist in 15 years. Which parts are at risk, and how urgent
is each?

**Plan.** Apply Mosca's inequality to each use of public-key cryptography, and Grover's square root to each symmetric key.

**Solution.**

1. **Key exchange in transit (ECDH).** Recorded traffic can be decrypted once Shor is available: $x + y = 25 + 6 = 31 > z = 15$. At risk
   **now**: every session recorded from today is exposed in about 15 years, while it must stay secret for 25. Switch to hybrid
   ECDH + ML-KEM first.
2. **RSA-wrapped keys at rest.** An attacker who steals the stored wrapped keys can later unwrap them with Shor: same inequality,
   same urgency, but the attacker must first obtain the stored data. Re-wrap with ML-KEM or with a symmetric key-encryption key.
3. **AES-128 at rest.** Grover reduces it to roughly 64-bit quantum security, with an expensive sequential attack. Move to AES-256 for
   25-year data during the same migration; it is cheap.
4. **Signatures** (certificates authenticating the servers) matter only for forging *future* sessions, so they can follow later, before
   $z$, with the roots of trust prioritised.

```python run
def mosca(x_secrecy, y_migration, z_quantum):
    slack = z_quantum - (x_secrecy + y_migration)
    return "safe margin of %d years" % slack if slack > 0 else "exposed for %d years: start now" % -slack

for name, x in [("session keys for health records", 25), ("one-day session tokens", 0)]:
    print("%-33s -> %s" % (name, mosca(x, 6, 15)))
```

**Check.** Even short-lived secrets need migration within $z - y = 9$ years, because the migration itself takes 6. The planning figure for
$z$ is uncertain, which argues for starting early: the cost of migrating too soon is money; the cost of migrating too late is every
recorded secret.
:::

Post-quantum (or **quantum-resistant**) cryptography means classical algorithms, running on ordinary computers, whose hardness is
believed to resist quantum attacks too. The main families are:

| Family | Hard problem | Standardised or leading schemes | Character |
|---|---|---|---|
| **Lattices** | learning with errors, short vectors | ML-KEM (Kyber, FIPS 203), ML-DSA (Dilithium, FIPS 204), Falcon | fast, kilobyte-sized keys; the default choice |
| **Hash-based** | preimage and collision resistance of a hash | SLH-DSA (SPHINCS+, FIPS 205), XMSS, LMS | most conservative assumptions; large or stateful signatures |
| **Codes** | decoding random linear codes | Classic McEliece, HQC | McEliece: unbroken since 1978, public keys of hundreds of kilobytes |
| **Multivariate** | solving quadratic systems | UOV variants | tiny signatures, big keys; Rainbow was broken in 2022 |
| **Isogenies** | maps between elliptic curves | SQIsign | tiny keys; SIKE was broken classically in 2022 |

The last two rows carry a warning. SIKE, a finalist in the standards competition, fell in July 2022 to a *classical* attack by
Wouter Castryck and Thomas Decru that recovers a key in about an hour on a laptop, and Ward Beullens broke the Rainbow signature
scheme the same year "in a weekend on a laptop". New assumptions need years of cryptanalysis, which is why the standards favour
lattices and hashes and why cautious deployments combine old and new algorithms.

## Learning with errors

Solving a linear system $As = b$ modulo a prime $q$ is easy: Gaussian elimination works over any field. Oded Regev's 2005 insight
was that adding a little noise makes it hard.

:::definition Learning with errors (LWE)
Fix a dimension $n$, a modulus $q$, and an **error distribution** $\chi$ on small integers (for example a narrow discrete Gaussian, or
the centred binomial distribution). Pick a secret $s \in \mathbb{Z}_q^n$. An **LWE sample** is $(a, \langle a, s\rangle + e \bmod q)$ with
$a$ uniform in $\mathbb{Z}_q^n$ and $e \leftarrow \chi$. **Search-LWE**: given $m$ samples, written $(A, b = As + e)$, find $s$.
**Decision-LWE**: distinguish $(A, As + e)$ from $(A, u)$ with $u$ uniform.
:::

Regev proved that solving LWE on average is at least as hard as solving worst-case lattice problems (approximate shortest vectors)
for quantum algorithms, and Chris Peikert later gave a classical version for some parameters: a rare case of a cryptographic
assumption backed by a **worst-case to average-case reduction**, an idea that goes back to Miklós Ajtai in 1996. The best known
attacks, classical or quantum, use lattice reduction (the BKZ algorithm) and take time exponential in $n$.

Watch the noise destroy Gaussian elimination:

```python run
import numpy as np
rng = np.random.default_rng(0)
q, n = 97, 6

def solve_mod(A, b, q):
    """Gaussian elimination over Z_q (q prime) for a square invertible A."""
    M = np.concatenate([A % q, (b % q)[:, None]], axis=1).astype(np.int64)
    for col in range(len(A)):
        piv = next(r for r in range(col, len(A)) if M[r, col] % q)
        M[[col, piv]] = M[[piv, col]]
        M[col] = M[col] * pow(int(M[col, col]), -1, q) % q
        for r in range(len(A)):
            if r != col:
                M[r] = (M[r] - M[r, col] * M[col]) % q
    return M[:, -1]

s = rng.integers(0, q, n)
A = rng.integers(0, q, (n, n))
print("secret            ", s)
print("no noise   ->     ", solve_mod(A, A @ s, q))
e = rng.integers(-1, 2, n)                    # errors in {-1, 0, 1}
print("noise", e, "->", solve_mod(A, A @ s + e, q))
```

Elimination multiplies and adds rows, and each step amplifies the errors until they are as large as $q$: the "solution" is noise. The
secret is still determined by enough samples (it is the unique $s$ that makes all residuals small), but finding it is a search
problem, and for ternary secrets the obvious search costs $3^n$. You will run that brute force in the exercises for $n = 8$; at
$n = 768$, with properly chosen parameters, all known attacks need more than $2^{180}$ operations.

## Regev encryption

Regev's paper also gave a public-key encryption scheme, which is the conceptual ancestor of ML-KEM.

:::definition Regev encryption (one bit)
**Key generation:** secret $s \in \mathbb{Z}_q^n$; public key $(A, b = As + e)$ with $A \in \mathbb{Z}_q^{m \times n}$ and small $e$.
**Encryption** of $\mu \in \{0, 1\}$: pick a random $r \in \{0,1\}^m$ and output $u = r^{\top}A$ and $v = r^{\top}b + \mu\lfloor q/2 \rfloor$.
**Decryption:** compute $w = v - \langle u, s\rangle \bmod q$ and output 0 if $w$ is closer to 0 than to $q/2$, else 1.
:::

**Correctness.** $w = r^{\top}(As + e) + \mu\lfloor q/2\rfloor - r^{\top}As = r^{\top}e + \mu\lfloor q/2 \rfloor$. If $|r^{\top}e| < q/4$, rounding
recovers $\mu$. With $m$ samples and errors bounded by $B$, $|r^{\top}e| \le mB$, so $mB < q/4$ guarantees correctness; with random
errors, concentration (math-420) makes $r^{\top}e$ much smaller than the worst case, typically $O(\sqrt{m}\,\sigma)$, and schemes are
designed for a tiny but nonzero **decryption failure probability**.

**Security, in one paragraph.** By decision-LWE, the public key $(A, b)$ is indistinguishable from uniform $(A, u)$. If it *were* uniform,
then by the **leftover hash lemma** $(r^{\top}A, r^{\top}u)$ would be statistically close to uniform for $m$ somewhat larger than
$(n+1)\log_2 q$, hiding $\mu$ completely. So any adversary that distinguishes encryptions of 0 and 1 distinguishes LWE samples from
uniform: a reduction of exactly the shape you wrote in lesson 2.

```python run
import numpy as np
rng = np.random.default_rng(1)
n, m, q = 32, 128, 3329

s = rng.integers(0, q, n)
A = rng.integers(0, q, (m, n))
e = rng.integers(-2, 3, m)                     # small errors in [-2, 2]
b = (A @ s + e) % q

def encrypt(bit):
    r = rng.integers(0, 2, m)
    return (r @ A) % q, (r @ b + bit * (q // 2)) % q

def decrypt(u, v):
    w = (v - u @ s) % q
    return int(q // 4 < w < 3 * q // 4)

bits = rng.integers(0, 2, 2000)
dec = np.array([decrypt(*encrypt(int(x))) for x in bits])
print("decryption errors:", int((dec != bits).sum()), "of", len(bits))
print("worst case |r.e| <= m*2 =", m * 2, " threshold q/4 =", q // 4)

# Decryption failure appears when the noise is too wide for the modulus
# (a fresh key's error vector for every trial, to average over keys):
for width in [2, 50, 100, 200, 400]:
    errs = 0
    for _ in range(1000):
        b_wide = (A @ s + rng.integers(-width, width + 1, m)) % q
        r = rng.integers(0, 2, m); bit = int(rng.integers(0, 2))
        u, v = (r @ A) % q, (r @ b_wide + bit * (q // 2)) % q
        errs += decrypt(u, v) != bit
    print("error width %3d -> failure rate %.3f" % (width, errs / 1000))
```

:::example Choosing a modulus that never fails
**Problem.** You want Regev encryption with $m = 128$ samples and errors uniform in $\{-2, \dots, 2\}$. What is the smallest $q$ that
**guarantees** correct decryption, and how much smaller could $q$ be if you accept a failure probability of about $2^{-40}$?

**Plan.** Bound $|r^{\top}e|$ in the worst case, then estimate its typical size with the central limit theorem and a Gaussian tail
(math-420's concentration tools give the same order rigorously).

**Solution.**

1. Worst case: at most $m = 128$ terms of size at most 2, so $|r^{\top}e| \le 256$. Correctness needs $256 < q/4$, so $q > 1024$; the next prime is 1031.
2. Typical case: each term $r_i e_i$ has mean 0 and variance $\Pr[r_i = 1]\,\mathbb{E}[e_i^2] = \tfrac12 \cdot 2 = 1$, so $r^{\top}e$ has standard deviation about $\sqrt{128} \approx 11.3$.
3. A Gaussian exceeds $t$ standard deviations with probability about $e^{-t^2/2}$; for $2^{-40}$ we need $t^2/2 \approx 40 \ln 2$, so $t \approx 7.4$, a noise bound of about 84.
4. Then $q > 4 \times 84 = 336$ suffices with failure probability about $2^{-40}$: three times smaller than the worst-case modulus.

```python run
import numpy as np
rng = np.random.default_rng(6)
m = 128
r = rng.integers(0, 2, (50000, m), dtype=np.int8)
e = rng.integers(-2, 3, (50000, m), dtype=np.int8)
noise = (r * e).sum(axis=1, dtype=np.int64)
print("standard deviation of r.e: %.2f (predicted %.2f)" % (noise.std(), np.sqrt(m * 0.5 * 2)))
print("largest |r.e| in 50,000 trials: %d   worst case: %d   7.4-sigma bound: %.0f"
      % (np.abs(noise).max(), 2 * m, 7.4 * np.sqrt(m)))
```

**Check.** The simulated standard deviation matches $\sqrt{128}$ and the largest noise seen is far below the worst case, as concentration
predicts. Real schemes go further: ML-KEM's parameters accept a failure probability around $2^{-139}$ or smaller, chosen so that failures
are too rare for an attacker to exploit. In the bounded case the worst-case modulus wastes a factor of 3 here, and the waste grows like
$\sqrt{m}$, which is why practical lattice schemes are designed around typical rather than worst-case noise.
:::

Wider noise means harder LWE but more decryption failures: parameter selection is a negotiation between security and correctness.
Decryption failures are not merely annoying; an attacker who can submit ciphertexts and observe failures learns about the secret,
which is one reason real schemes add the transform described next.

## From LWE to ML-KEM: rings, modules and KEMs

Plain LWE has public keys of $m \times n$ elements: about a megabyte at secure sizes. **Ring-LWE** (Vadim Lyubashevsky, Chris Peikert
and Oded Regev, 2010) replaces vectors by polynomials in the ring $R_q = \mathbb{Z}_q[x]/(x^n + 1)$ with $n$ a power of two. In this
ring $x^n = -1$, so multiplication is a **negacyclic convolution**: coefficients that wrap past degree $n - 1$ come back with a minus
sign. One ring element $a$ stands for an $n \times n$ structured matrix, so the key shrinks by a factor of $n$, and multiplication runs in
$O(n \log n)$ with the **number-theoretic transform (NTT)**, a fast Fourier transform modulo $q$. **Module-LWE**, used by ML-KEM and
ML-DSA, works with small $k \times k$ matrices of ring elements, trading a little efficiency for flexibility: ML-KEM uses $n = 256$,
$q = 3329$ and $k = 2, 3, 4$ for its three security levels (ML-KEM-512, -768, -1024).

Here is a ring-LWE encryption of 256 bits at ML-KEM's $n$ and $q$, without ML-KEM's compression and module structure, with errors from
the centred binomial distribution ($\eta = 2$) that ML-KEM uses:

```python run
import numpy as np
rng = np.random.default_rng(2)
n, q = 256, 3329

def polymul(a, b):
    """Multiply in Z_q[x]/(x^n + 1): convolve, then fold the top half back with a minus sign."""
    c = np.convolve(a, b)
    r = c[:n].copy()
    r[: n - 1] -= c[n:]
    return r % q

def cbd():                       # centred binomial, eta = 2: values in [-2, 2], variance 1
    return rng.integers(0, 2, (n, 2)).sum(1) - rng.integers(0, 2, (n, 2)).sum(1)

# key generation
a, s, e = rng.integers(0, q, n), cbd(), cbd()
b = (polymul(a, s) + e) % q

# encryption of a 256-bit message (e.g. a key for AES)
msg = rng.integers(0, 2, n)
r, e1, e2 = cbd(), cbd(), cbd()
u = (polymul(a, r) + e1) % q
v = (polymul(b, r) + e2 + (q // 2) * msg) % q

# decryption
w = (v - polymul(u, s)) % q
dec = ((w > q // 4) & (w < 3 * q // 4)).astype(int)
noise = (w - (q // 2) * msg) % q
noise = np.where(noise > q // 2, noise - q, noise)
print("message recovered:", bool((dec == msg).all()))
print("largest noise coefficient: %d   (decoding threshold q/4 = %d)" % (abs(noise).max(), q // 4))
print("ciphertext: 2 polynomials x 256 coefficients x 12 bits = %d bytes" % (2 * n * 12 // 8))
print("ML-KEM-512 sends 3 polynomials (2 for u, 1 for v) compressed to 10 and 4 bits: %d bytes"
      % (2 * n * 10 // 8 + n * 4 // 8))
```

The decryption noise is $e r + e_2 - e_1 s$, a sum of products of small polynomials; each coefficient is a sum of about 512 small
terms, so its standard deviation is about $\sqrt{512} \approx 23$, far below $q/4 = 832$. ML-KEM also **compresses** ciphertext coefficients
(dropping low-order bits adds a little more noise), which is why its failure probability is about $2^{-139}$ to $2^{-174}$ rather than
astronomically small.

Two more ingredients turn this into ML-KEM:

* **A KEM, not encryption.** A **key encapsulation mechanism** has $\mathrm{Encaps}(pk) \to (c, K)$ and $\mathrm{Decaps}(sk, c) \to K$: it
  transports a random shared key $K$, which then keys AES-GCM. This is all that TLS and messaging protocols need, and it is simpler
  to make secure.
* **The Fujisaki–Okamoto transform.** The scheme above is only IND-CPA secure; an attacker who can submit modified ciphertexts and
  observe decryption results (or failures) can recover $s$. The FO transform derives the encryption randomness from the message with a
  hash, and on decapsulation **re-encrypts** and checks that the ciphertext matches, returning a pseudorandom key derived from a secret
  value otherwise ("implicit rejection"). This gives IND-CCA security in the (quantum) random oracle model.

Lattice signatures follow a different template. ML-DSA uses Lyubashevsky's **Fiat–Shamir with aborts**: a Schnorr-like Σ-protocol
(lesson 4) over module lattices, $z = y + cs$, where the response is *rejected and recomputed* whenever it would leak information about the
short secret $s$, so that the distribution of accepted $z$ is independent of $s$. Falcon instead uses hash-and-sign with a trapdoor for
NTRU lattices and fast Fourier sampling, giving smaller signatures at the cost of a much harder implementation.

## Hash-based signatures

Signatures can be built from a hash function alone, with security resting only on preimage and second-preimage resistance: the
most conservative assumption in cryptography.

**Lamport one-time signatures** (Leslie Lamport, 1979). The secret key is $2 \times 256$ random strings $x_{i,0}, x_{i,1}$; the public key
is their hashes $y_{i,j} = H(x_{i,j})$. To sign $m$, compute the 256-bit digest $d = H(m)$ and reveal $x_{i, d_i}$ for each bit $i$. The
verifier hashes each revealed value and compares with $y_{i,d_i}$. Forging a signature on a different digest requires a preimage of
some $y_{i, 1-d_i}$.

```python run
import hashlib, random
H = lambda data: hashlib.sha256(data).digest()
rng = random.Random(4)

def bits(digest):
    return [(digest[i // 8] >> (7 - i % 8)) & 1 for i in range(256)]

sk = [[rng.randbytes(32) for _ in range(2)] for _ in range(256)]
pk = [[H(x) for x in pair] for pair in sk]

def sign(msg):
    return [sk[i][b] for i, b in enumerate(bits(H(msg)))]

def verify(msg, sig):
    return all(H(sig[i]) == pk[i][b] for i, b in enumerate(bits(H(msg))))

sig = sign(b"transfer 10 coins to Ann")
print("valid:", verify(b"transfer 10 coins to Ann", sig), "  tampered:", verify(b"transfer 99 coins to Ann", sig))
print("sizes: public key %d bytes, signature %d bytes" % (256 * 2 * 32, 256 * 32))
```

The keys are big and, critically, **each key can sign only once**: two signatures on different digests reveal both secrets for every
bit where the digests differ, and an attacker can then sign any digest that agrees with one of them in each position. You will measure
how quickly this becomes a practical forgery in the exercises. (The Winternitz scheme shrinks signatures by signing several bits per hash
chain; SLH-DSA uses a variant.)

**Merkle trees** (Ralph Merkle, 1979) turn many one-time keys into one public key. Put the hashes of $2^h$ one-time public keys at the
leaves of a binary tree in which each node is the hash of its two children; the **root** is the public key. A signature consists of the
index of a fresh one-time key, its one-time signature and public key, and the **authentication path**: the $h$ sibling hashes needed to
recompute the root.

```python run
import hashlib
H = lambda data: hashlib.sha256(data).digest()

def build_tree(leaves):
    levels = [leaves]
    while len(levels[-1]) > 1:
        prev = levels[-1]
        levels.append([H(prev[i] + prev[i + 1]) for i in range(0, len(prev), 2)])
    return levels                                # levels[-1][0] is the root

def auth_path(levels, index):
    path = []
    for level in levels[:-1]:
        path.append(level[index ^ 1])            # the sibling at this level
        index //= 2
    return path

def root_from_path(leaf, index, path):
    node = leaf
    for sibling in path:
        node = H(node + sibling) if index % 2 == 0 else H(sibling + node)
        index //= 2
    return node

leaves = [H(b"one-time public key %d" % i) for i in range(8)]       # h = 3
levels = build_tree(leaves)
root = levels[-1][0]
path = auth_path(levels, 5)
print("root:", root.hex()[:16], "...  path length:", len(path))
print("leaf 5 authenticates:", root_from_path(leaves[5], 5, path) == root)
print("wrong leaf rejected: ", root_from_path(leaves[4], 5, path) == root)
```

This gives **stateful** schemes (XMSS, LMS): the signer must never reuse a leaf, so it must store and update a counter reliably, which is
hard with backups, virtual machine snapshots and multiple signing servers. A rolled-back counter means a reused one-time key. SPHINCS+,
standardised as **SLH-DSA**, removes the state: it uses a huge hyper-tree of few-time signature keys and selects a leaf pseudorandomly from
the message, so that collisions in leaf choice are improbable and few-time keys tolerate the rare reuse. The price is signatures of 8 to
50 kilobytes, slower signing, and the confidence that only a hash-function break can hurt it.

## Migrating in practice

Sizes change the engineering more than speed does. Approximate sizes in bytes:

| Scheme | Public key | Ciphertext or signature | Notes |
|---|---|---|---|
| X25519 (ECDH) | 32 | 32 | broken by Shor |
| ML-KEM-768 | 1,184 | 1,088 | the main standardised KEM |
| Classic McEliece (smallest) | 261,120 | about 100 | tiny ciphertexts, huge keys |
| Ed25519 | 32 | 64 | broken by Shor |
| ML-DSA-65 | 1,952 | 3,309 | the main standardised signature |
| Falcon-512 | 897 | about 666 | compact but hard to implement safely |
| SLH-DSA-128s | 32 | 7,856 | hash-based, stateless; the "f" variant signs faster with 17,088-byte signatures |

Practical guidance that has emerged:

1. **Go hybrid first.** Combine a classical and a post-quantum key exchange and derive the session key from both shared secrets (for
   example, X25519 with ML-KEM-768, now the default in major browsers' TLS). The result is secure if *either* component is, which hedges
   against a SIKE-style surprise and against implementation bugs in new code.
2. **Prioritise key exchange over signatures**, because of harvest now, decrypt later. Plan signature migration around the lifetime of
   roots of trust.
3. **Build crypto agility**: algorithm identifiers, negotiable parameters and the ability to rotate keys and algorithms without redesigning
   protocols. Many systems discovered during this migration that they had hard-coded RSA in dozens of places.
4. **Measure the size impact.** A TLS handshake with post-quantum certificates can exceed the initial congestion window or a UDP packet;
   some middleboxes failed on large ClientHello messages.
5. **Remember lesson 1.** Post-quantum code has its own side channels. The "KyberSlash" timing leaks (2023–2024) came from a division by $q$
   on secret-dependent values, which takes variable time on many processors; constant-time reductions fixed them. Lattice signing with
   rejection sampling and Falcon's floating-point Gaussian sampler are notoriously hard to make constant-time.

:::warning Common mistakes
1. **"Quantum computers break all cryptography."** Shor breaks factoring- and discrete-log-based public-key schemes. Grover only halves the
   effective bits of symmetric keys and hashes; AES-256 and SHA-256 remain fine.
2. **Doubling RSA or ECC key sizes.** Shor is polynomial; larger keys only delay it slightly. Replace the algorithm.
3. **Waiting for a quantum computer to appear before migrating.** Recorded traffic is already at risk (Mosca's inequality).
4. **Reusing a one-time signature key**, or restoring a stateful signer from a backup: both reuse leaves and enable forgeries.
5. **Ignoring decryption failures.** In a CCA setting they leak the secret; use the standardised parameters and the FO transform as specified.
6. **Rolling your own lattice code.** Correct NTTs, constant-time sampling, compression and encoding are subtle; use audited implementations
   and known-answer tests.
:::

:::quiz Quick check
- q: "Which of these does Shor's algorithm break when run on a large error-corrected quantum computer? Select all that apply."
  type: multi
  options: ["RSA-4096", "ECDH over Curve25519", "AES-256", "SHA-256 preimage resistance"]
  answer: [A, B]
  solution: |
    1. Shor factors integers and computes discrete logarithms in any cyclic group in polynomial time: RSA (any size, A) and elliptic-curve Diffie–Hellman (B) are broken.
    2. AES-256 is only affected by Grover's square-root speed-up, leaving about 128-bit security: not broken (C).
    3. Hash preimages are likewise only affected by Grover: SHA-256 keeps about 128-bit quantum preimage security (D).
- q: "In Regev decryption, w = v - <u, s> equals r.e + mu * floor(q/2). What must hold for decryption to be correct?"
  options: ["|r.e| < q/4", "r.e = 0", "|r.e| < q/2", "s must be small"]
  answer: A
  solution: |
    1. Decryption rounds $w$ to the nearer of $0$ and $q/2$.
    2. It succeeds exactly when the noise $r^{\top}e$ moves $w$ by less than a quarter of $q$: **A**.
    3. B is sufficient but far too strong (the noise is never exactly zero); C allows $w$ to land nearer the wrong value; D is not required for correctness in Regev's scheme (the secret may be uniform).
- q: "A server signs with a Merkle-tree (stateful) hash-based scheme and is restored from yesterday's backup. What is the risk?"
  options: ["None: the root public key is unchanged", "It may reuse one-time keys already used since the backup, enabling forgeries", "The authentication paths become invalid", "The hash function's collision resistance is reduced"]
  answer: B
  solution: |
    1. The backup holds yesterday's counter, so the server will reuse leaves it has already used since then.
    2. Two signatures from one Lamport or Winternitz key reveal enough secrets to forge: **B**.
    3. A ignores the state; C is false (paths depend only on the tree); D is unrelated to state.
- q: "Why do deployments combine X25519 with ML-KEM in a hybrid key exchange rather than switching to ML-KEM alone?"
  options: ["ML-KEM is slower than X25519 by a factor of 1000", "The session stays secure if either scheme remains unbroken, hedging against new attacks or bugs in the newer scheme", "X25519 makes ML-KEM's ciphertexts smaller", "Standards forbid using ML-KEM alone"]
  answer: B
  solution: |
    1. The session key is derived from both shared secrets, so an attacker must break both.
    2. Classical X25519 is well understood; ML-KEM resists quantum attacks: the hybrid keeps security if either holds, which is **B**.
    3. A is false (ML-KEM is very fast); C is false (no size effect); D is false (pure ML-KEM is permitted).
:::

## Exercises

:::exercise [easy] Lamport signatures
Implement `keygen(rng)`, `sign(sk, msg)` and `verify(pk, msg, sig)` for Lamport one-time signatures with SHA-256, as in the lesson.
`rng` is a `random.Random` (use `rng.randbytes(32)`); keys are lists of 256 pairs.

```python starter
import hashlib
H = lambda data: hashlib.sha256(data).digest()

def bits(digest):
    return [(digest[i // 8] >> (7 - i % 8)) & 1 for i in range(256)]

def keygen(rng):
    # your code here: return (sk, pk)
    pass

def sign(sk, msg):
    pass

def verify(pk, msg, sig):
    pass
```

```python tests
import random
rng = random.Random(1)
sk, pk = keygen(rng)
assert len(sk) == 256 and len(pk) == 256 and all(len(pair) == 2 for pair in pk)
sig = sign(sk, b"hello")
assert len(sig) == 256
assert verify(pk, b"hello", sig)
assert not verify(pk, b"hellp", sig), "a different message must fail"
sk2, pk2 = keygen(rng)
assert not verify(pk2, b"hello", sig), "a different key must fail"
bad = list(sig); bad[17] = bytes(32)
assert not verify(pk, b"hello", bad), "a corrupted signature must fail"
```

:::solution
```python
import hashlib
H = lambda data: hashlib.sha256(data).digest()

def bits(digest):
    return [(digest[i // 8] >> (7 - i % 8)) & 1 for i in range(256)]

def keygen(rng):
    sk = [[rng.randbytes(32), rng.randbytes(32)] for _ in range(256)]
    pk = [[H(a), H(b)] for a, b in sk]
    return sk, pk

def sign(sk, msg):
    return [sk[i][b] for i, b in enumerate(bits(H(msg)))]

def verify(pk, msg, sig):
    if len(sig) != 256:
        return False
    return all(H(sig[i]) == pk[i][b] for i, b in enumerate(bits(H(msg))))
```
For each digest bit the signer reveals the preimage of the matching public hash. The verifier only hashes, so verification is fast; the
security of a single signature rests on the one-wayness of SHA-256. In a real system the secret strings come from a cryptographically
secure generator (`secrets` or a seeded PRF), not `random.Random`, which the tests use only for reproducibility.
:::
:::

:::exercise [easy] A Merkle root
Write `merkle_root(leaves)` for a list of 32-byte leaves whose length is a power of two, hashing each pair of children as
`H(left + right)` with SHA-256, and `verify_path(leaf, index, path, root)`, where `path` lists the siblings from the leaf level upwards.

```python starter
import hashlib
H = lambda data: hashlib.sha256(data).digest()

def merkle_root(leaves):
    # your code here
    pass

def verify_path(leaf, index, path, root):
    # your code here
    pass
```

```python tests
L = [H(bytes([i])) for i in range(4)]
assert merkle_root(L) == H(H(L[0] + L[1]) + H(L[2] + L[3]))
assert merkle_root([L[0]]) == L[0]
assert verify_path(L[2], 2, [L[3], H(L[0] + L[1])], merkle_root(L))
assert not verify_path(L[2], 3, [L[3], H(L[0] + L[1])], merkle_root(L)), "the index fixes left/right order"
big = [H(bytes([i, 1])) for i in range(16)]
r = merkle_root(big)
assert not verify_path(big[0], 0, [big[1]] * 4, r)
```

:::solution
```python
import hashlib
H = lambda data: hashlib.sha256(data).digest()

def merkle_root(leaves):
    level = list(leaves)
    while len(level) > 1:
        level = [H(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]

def verify_path(leaf, index, path, root):
    node = leaf
    for sibling in path:
        node = H(node + sibling) if index % 2 == 0 else H(sibling + node)
        index //= 2
    return node == root
```
Each level halves the number of nodes until one remains. When verifying, the low bit of the index says whether the current node is a
left child (hash node then sibling) or a right child (sibling then node); ignoring the order would let an attacker swap subtrees.
Real schemes also hash leaves and internal nodes with different prefixes (domain separation) so that a leaf cannot be confused with an
internal node.
:::
:::

:::exercise [medium] Negacyclic multiplication
Write `polymul(a, b, q)` that multiplies two coefficient lists of equal length $n$ in $\mathbb{Z}_q[x]/(x^n + 1)$ and returns a list of $n$
integers in $[0, q)$.

```python starter
def polymul(a, b, q):
    # your code here
    pass
```

```python tests
import random
q = 3329
assert polymul([0, 1, 0, 0], [0, 0, 0, 1], q) == [q - 1, 0, 0, 0], "x * x^3 = x^4 = -1"
assert polymul([1, 2], [3, 4], 17) == [(3 - 8) % 17, (4 + 6) % 17], "(1+2x)(3+4x) = 3 + 10x + 8x^2, and x^2 = -1"
rng = random.Random(2)
n = 16
a = [rng.randrange(q) for _ in range(n)]; b = [rng.randrange(q) for _ in range(n)]
M = [[0] * n for _ in range(n)]                  # the negacyclic matrix of a
for i in range(n):
    for j in range(n):
        M[i][j] = a[i - j] if i >= j else (-a[n + i - j]) % q
ref = [sum(M[i][j] * b[j] for j in range(n)) % q for i in range(n)]
assert polymul(a, b, q) == ref, "must match multiplication by the structured matrix"
```

:::hint
Compute the ordinary product (length $2n - 1$), then for each $k \ge n$ subtract coefficient $k$ from coefficient $k - n$, because
$x^k = x^{k-n} \cdot x^n = -x^{k-n}$.
:::

:::solution
```python
def polymul(a, b, q):
    n = len(a)
    c = [0] * (2 * n - 1)
    for i, ai in enumerate(a):
        for j, bj in enumerate(b):
            c[i + j] += ai * bj
    r = c[:n]
    for k in range(n, 2 * n - 1):
        r[k - n] -= c[k]
    return [v % q for v in r]
```
In $\mathbb{Z}_q[x]/(x^n+1)$, $x^n = -1$, so a term of degree $k \ge n$ folds back to degree $k - n$ with its sign flipped. The test's matrix shows
the structure that makes ring-LWE compact: column $j$ of the matrix is $a$ multiplied by $x^j$, a rotation with sign flips, so one
polynomial of $n$ coefficients describes $n^2$ matrix entries. This quadratic loop is fine for learning; real code uses the NTT for
$O(n \log n)$.
:::
:::

:::exercise [medium] Regev encryption
Write `keygen(n, m, q, rng)` returning `(s, (A, b))`, `encrypt(pk, bit, q, rng)` returning `(u, v)`, and `decrypt(s, ct, q)`, following the
lesson's definition with errors uniform in $\{-2, \dots, 2\}$ and $r$ uniform in $\{0,1\}^m$. `rng` is a NumPy generator.

```python starter
import numpy as np

def keygen(n, m, q, rng):
    # your code here
    pass

def encrypt(pk, bit, q, rng):
    pass

def decrypt(s, ct, q):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
q = 3329
s, pk = keygen(40, 160, q, rng)
A, b = pk
assert A.shape == (160, 40) and b.shape == (160,)
resid = (b - A @ s) % q
resid = np.where(resid > q // 2, resid - q, resid)
assert np.abs(resid).max() <= 2, "b must equal As + e with small e"
msgs = rng.integers(0, 2, 500)
out = [decrypt(s, encrypt(pk, int(m), q, rng), q) for m in msgs]
assert out == [int(m) for m in msgs], "every bit must decrypt correctly"
u1, v1 = encrypt(pk, 1, q, rng); u2, v2 = encrypt(pk, 1, q, rng)
assert not (np.array_equal(u1, u2) and v1 == v2), "encryption must be randomised"
```

:::solution
```python
import numpy as np

def keygen(n, m, q, rng):
    s = rng.integers(0, q, n)
    A = rng.integers(0, q, (m, n))
    e = rng.integers(-2, 3, m)
    return s, (A, (A @ s + e) % q)

def encrypt(pk, bit, q, rng):
    A, b = pk
    r = rng.integers(0, 2, len(b))
    return (r @ A) % q, int((r @ b + bit * (q // 2)) % q)

def decrypt(s, ct, q):
    u, v = ct
    w = (v - u @ s) % q
    return int(q // 4 < w < 3 * q // 4)
```
The decryption noise is $r^{\top}e$, at most $160 \times 2 = 320 < q/4 = 832$ in absolute value, so decryption is always correct here. Encryption
is randomised by the subset $r$: encrypting the same bit twice gives unrelated-looking ciphertexts, which IND-CPA security requires.
Note that NumPy's `int64` arithmetic is safe at these sizes ($160 \times 3329^2 \approx 1.8 \times 10^9$); larger parameters need care.
:::
:::

:::exercise [hard] Why one-time means one time
A Lamport-style signer uses a toy 16-bit digest (the first two bytes of SHA-256) and has signed several messages with the same key.
Write `forge(signed, candidates)` where `signed` is a list of `(msg, sig)` pairs, each `sig` a list of 16 revealed secrets, and
`candidates` is a list of new messages. Return `(msg, sig)` for the first candidate whose every digest bit is covered by some revealed
secret, or `None`. Then, in a comment, estimate how many signatures with one 256-bit Lamport key make a forgery of a random message likely.

```python starter
import hashlib

def digest_bits(msg):
    d = hashlib.sha256(msg).digest()[:2]
    return [(d[i // 8] >> (7 - i % 8)) & 1 for i in range(16)]

def forge(signed, candidates):
    # your code here
    pass
```

```python tests
import random
rng = random.Random(5)
sk = [[rng.randbytes(16), rng.randbytes(16)] for _ in range(16)]
pk = [[hashlib.sha256(x).digest() for x in pair] for pair in sk]
def sign(msg):
    return [sk[i][b] for i, b in enumerate(digest_bits(msg))]
def verify(msg, sig):
    return all(hashlib.sha256(sig[i]).digest() == pk[i][b] for i, b in enumerate(digest_bits(msg)))
signed = [(m, sign(m)) for m in [b"pay Ann 5", b"pay Bob 7", b"pay Cy 2"]]
cands = [b"pay Mallory %d" % k for k in range(3000)]
result = forge(signed, cands)
assert result is not None, "with three signatures a forgery among 3000 candidates is very likely"
msg, sig = result
assert msg in cands and verify(msg, sig), "the forged signature must verify"
assert forge([], cands[:5]) is None, "with no signatures nothing can be forged"
```

:::hint
Collect, for every bit position $i$ and value $v$, a revealed secret if some signed digest had bit $i$ equal to $v$. A candidate is
forgeable when all 16 of its (position, value) pairs are in that collection.
:::

:::solution
```python
import hashlib

def digest_bits(msg):
    d = hashlib.sha256(msg).digest()[:2]
    return [(d[i // 8] >> (7 - i % 8)) & 1 for i in range(16)]

def forge(signed, candidates):
    known = {}
    for msg, sig in signed:
        for i, b in enumerate(digest_bits(msg)):
            known[(i, b)] = sig[i]
    for msg in candidates:
        bits = digest_bits(msg)
        if all((i, b) in known for i, b in enumerate(bits)):
            return msg, [known[(i, b)] for i, b in enumerate(bits)]
    return None

# With k signatures from one key, each (position, value) pair is revealed with probability 1 - 2^-k,
# so a random new digest of L bits is fully covered with probability (1 - 2^-k)^L.
# For L = 16, k = 3: (7/8)^16 ~ 0.12, so a forgery appears within a few dozen candidates.
# For L = 256: k = 2 gives (3/4)^256 ~ 1e-32 (safe-looking), but k = 8 gives (255/256)^256 ~ 0.37
# and k = 10 gives about 0.78: a handful of reuses lets an attacker sign almost anything by
# trying a few random messages. One-time keys must be used exactly once.
```
Each signature reveals one secret per bit position; after several signatures most positions have both secrets revealed. A forger
simply tries messages until every bit of the new digest is covered. The calculation in the comment shows why the danger is not
gradual: security collapses after a few reuses, which is why stateful schemes guard their counters so carefully and why SLH-DSA's
few-time keys are designed with a precise bound on how many reuses they tolerate.
:::
:::

:::exercise [hard] Why the dimension must be large
Toy LWE: $n = 8$, $q = 97$, a ternary secret $s \in \{-1, 0, 1\}^8$ and $m = 16$ samples with errors in $\{-1, 0, 1\}$. Write
`brute_force(A, b, q)` that tries all $3^8 = 6561$ ternary secrets and returns the one (as a list) for which every residual
$b - As \bmod q$, taken in the centred range $(-q/2, q/2]$, has absolute value at most 1. Then, in a comment, compute how many candidates
the same search needs at ML-KEM-768's secret dimension $n = 768$ with coefficients in $\{-2, \dots, 2\}$.

```python starter
import numpy as np
import itertools

def brute_force(A, b, q):
    # your code here
    pass
```

```python tests
import numpy as np
for seed in range(3):
    rng = np.random.default_rng(seed)
    n, q, m = 8, 97, 16
    s = rng.integers(-1, 2, n)
    A = rng.integers(0, q, (m, n))
    b = (A @ s + rng.integers(-1, 2, m)) % q
    assert list(brute_force(A, b, q)) == list(s), f"failed for seed {seed}"
```

:::hint
Build a $6561 \times 8$ array of all candidates with `itertools.product`, compute all residuals at once with one matrix product, centre
them, and keep the row whose largest absolute residual is at most 1.
:::

:::solution
```python
import numpy as np
import itertools

def brute_force(A, b, q):
    n = A.shape[1]
    C = np.array(list(itertools.product([-1, 0, 1], repeat=n)))
    R = (b[None, :] - C @ A.T) % q
    R = np.where(R > q // 2, R - q, R)
    good = np.where(np.abs(R).max(axis=1) <= 1)[0]
    return [int(v) for v in C[good[0]]] if len(good) else None

# At n = 768 with 5 possible values per coefficient the search space has 5**768 candidates,
# about 2^1783. Even the best lattice-reduction attacks, far cleverer than brute force,
# are estimated to need more than 2^180 operations for ML-KEM-768's parameters.
```
With 16 samples, a wrong candidate has each residual uniform over 97 values, so all 16 land in $\{-1, 0, 1\}$ with probability $(3/97)^{16}$, about
$10^{-24}$: only the true secret survives. The search cost $3^n$ is what grows: doubling $n$ squares it. Real attacks do not enumerate but reduce
the lattice spanned by the samples to find the short vector $(s, e)$; their cost is also exponential in $n$, which is why security comes from
dimensions in the hundreds.
:::
:::

:::summary
- **Shor's algorithm** breaks RSA, Diffie–Hellman and all elliptic-curve public-key schemes; **Grover** only square-roots symmetric search, so AES-256 and SHA-256 survive. Mosca's inequality $x + y > z$ explains why migration of key exchange is urgent now.
- **LWE** hides a secret behind noisy linear equations; noise defeats Gaussian elimination, and hardness is backed by worst-case lattice problems.
- **Regev encryption** decrypts correctly when the accumulated noise is below $q/4$; noise width trades security against **decryption failures**. **Ring- and module-LWE** use $\mathbb{Z}_q[x]/(x^n+1)$ for compact keys; ML-KEM adds compression, a KEM interface and the **Fujisaki–Okamoto** transform.
- **Hash-based signatures** need only a hash: Lamport keys are strictly **one-time**, Merkle trees combine many of them, stateful schemes must never reuse a leaf, and **SLH-DSA** is stateless at the cost of large signatures.
- Migrate with **hybrids**, crypto agility and attention to sizes, and keep lesson 1 in mind: post-quantum implementations need constant-time code too.
:::
