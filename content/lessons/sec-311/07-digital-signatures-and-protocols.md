---
title: "Digital signatures and protocols"
minutes: 110
objectives:
  - "Define digital signatures and their security (EUF-CMA), and contrast them with MACs"
  - "Forge textbook RSA signatures and explain why hash-then-sign and RSA-PSS fix them"
  - "Implement Schnorr signatures, prove they verify, and recover a private key from a reused or predictable nonce"
  - "Explain certificates and chains of trust, and verify a certificate chain"
  - "Show a man-in-the-middle attack on unauthenticated Diffie–Hellman, fix it with signatures, and outline the TLS 1.3 handshake, forward secrecy and replay protection"
---

In 2010 a games console maker used elliptic-curve signatures to make sure its consoles ran only
software it had approved. The signature scheme, ECDSA, was standard and the key was long. But each
signature needs a fresh random number, a **nonce**, and the company's signing code used the same
number every time. At a hacker conference that December, a group showed that two signatures with
the same nonce reveal the private key with a few lines of algebra. They published the key, and
anyone could sign software as the manufacturer. This lesson builds signatures from the ground up:
what they promise, how textbook versions fail, how Schnorr signatures work and break, and how
signatures, certificates and the key exchange of lesson 6 combine into the protocol that protects
nearly every connection on the internet.

## What a signature promises

A MAC (lesson 4) lets someone holding the shared key check a message. Anyone who can check a MAC
can also create one, so a MAC cannot prove to a third party *who* wrote a message. A signature splits
the key: only the signer can sign, but everyone can verify.

:::definition Digital signature scheme
A **signature scheme** has three efficient algorithms. $\mathrm{Gen}$ outputs a key pair
$(pk, sk)$. $\mathrm{Sign}(sk, m)$ outputs a **signature** $\sigma$. $\mathrm{Verify}(pk, m, \sigma)$
outputs accept or reject. Correctness: $\mathrm{Verify}(pk, m, \mathrm{Sign}(sk, m))$ accepts.

It is **existentially unforgeable under chosen-message attack** (EUF-CMA) if no efficient attacker,
given $pk$ and signatures on messages of its choice, can output a valid pair $(m^\ast, \sigma^\ast)$
for a message $m^\ast$ it never asked to have signed, except with negligible probability.
:::

| | MAC | Digital signature |
|---|---|---|
| Keys | one shared secret | private signing key, public verification key |
| Who can verify | holders of the key | anyone |
| Who can create | anyone who can verify | only the private-key holder |
| Proves to a third party who signed | no | yes (**non-repudiation**) |
| Speed | very fast | slower (public-key arithmetic) |

Signatures do the one job symmetric cryptography cannot: they let a public key you obtained once
vouch for messages forever after. Software updates, certificates, code signing, signed emails,
cryptocurrency transactions and the TLS handshake all rest on them.

## RSA signatures: why you must hash

The RSA trapdoor runs backwards as a signature: **textbook RSA signing** is $\sigma = m^d \bmod n$ and
verification checks $\sigma^e \equiv m \pmod n$. It is correct by the same theorem as RSA decryption.
It is also hopelessly forgeable.

:::example Forging textbook RSA signatures, and the fix
**Problem.** Given only the public key $(n, e)$ and two genuine signatures, forge signatures with
textbook RSA. Then show that hash-then-sign defeats the same tricks.

**Plan.** Two classic forgeries. (1) **Existential forgery**: pick any $\sigma$ and *define*
$m = \sigma^e \bmod n$; then $(m, \sigma)$ verifies. (2) **Multiplicative forgery**: since
$(m_1 m_2)^d = m_1^d m_2^d$, the product of two signatures signs the product of two messages.

**Solution.**

```python run
import hashlib, secrets

# A toy key from two Mersenne primes (far too small and too special for real use)
p, q, e = 2**89 - 1, 2**107 - 1, 65537
n = p * q
d = pow(e, -1, (p - 1) * (q - 1))

def textbook_sign(m):  return pow(m, d, n)
def textbook_verify(m, s):  return pow(s, e, n) == m % n

# (1) Existential forgery: no key, no signatures needed
s = secrets.randbelow(n)
m = pow(s, e, n)
print("existential forgery verifies:", textbook_verify(m, s), " (m is random-looking)")

# (2) Multiplicative forgery from two genuine signatures
m1, m2 = 2, 50_000
s1, s2 = textbook_sign(m1), textbook_sign(m2)       # obtained legitimately
print("forged signature on 100000 verifies:", textbook_verify(m1 * m2, s1 * s2 % n))

# The fix: sign a hash of the message (full-domain-hash style, simplified)
def H(msg: bytes) -> int:
    return int.from_bytes(hashlib.sha256(msg).digest(), "big") % n
def sign(msg):  return pow(H(msg), d, n)
def verify(msg, sig):  return pow(sig, e, n) == H(msg)

sig = sign(b"pay Bob 10")
print("genuine:", verify(b"pay Bob 10", sig), "| altered:", verify(b"pay Bob 1000", sig))
```

1. The existential forgery is valid by construction: $\sigma^e = m$. The attacker cannot choose $m$,
   but EUF-CMA counts *any* new valid pair as a break, and such "random" messages can still be
   meaningful (a random number used as an amount, a nonce, a key).
2. The multiplicative forgery signs $100{,}000$ from signatures on 2 and 50,000.
3. With hashing, the verifier checks $\sigma^e = H(m)$. To forge, the attacker would need a message
   whose hash equals $\sigma^e$ for a chosen $\sigma$ (a preimage) or hashes that multiply correctly,
   both infeasible for a good hash.

**Check.** Both textbook forgeries verify; the hashed scheme rejects the altered message. Hashing
also lets you sign long messages. Standard RSA signatures go further: **RSA-PSS** hashes the message
with random salt and a careful encoding, and has a security proof; older **PKCS#1 v1.5** signatures
use a fixed encoding and remain widely used. Implementations that check the encoding sloppily have been
forged many times, which is one more reason to use vetted libraries.
:::

## Schnorr signatures

Claus Schnorr's 1989 scheme is the template for most modern signatures, including EdDSA (Ed25519),
used by SSH, Signal and many others, and the Schnorr signatures in Bitcoin's Taproot upgrade.
Work in a group of prime order $q$ generated by $g$, as in lesson 6 (here, the squares modulo a safe
prime $p = 2q + 1$). Let $H$ hash its input to a number modulo $q$.

:::definition Schnorr signatures
* **Key generation**: secret key $x$ uniform in $\{1, \dots, q-1\}$; public key $y = g^x$.
* **Sign** $m$: choose a fresh uniform **nonce** $k$, compute $R = g^k$, $c = H(R \,\|\, m)$ and
  $s = (k + c\,x) \bmod q$. The signature is $(R, s)$.
* **Verify** $(R, s)$ on $m$: compute $c = H(R \,\|\, m)$ and accept if $g^s = R \cdot y^c$.
:::

Correctness: $g^s = g^{k + cx} = g^k (g^x)^c = R \cdot y^c$. The idea comes from an **identification
protocol**: the signer commits to $R$, receives a challenge $c$, and answers with $s$, which only
someone knowing $x$ could compute for a random challenge. Making the challenge a hash of the
commitment and the message (the **Fiat–Shamir transform**) removes the interaction. In the random
oracle model, Schnorr signatures are EUF-CMA secure if discrete logarithms are hard.

```python run
import hashlib, secrets

q = 2305843009213697249            # prime
p = 2 * q + 1                      # safe prime (toy size: real groups are far larger)
g = 4                              # a square, so it generates the subgroup of order q

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def keygen():
    x = secrets.randbelow(q - 1) + 1
    return x, pow(g, x, p)

def sign(x, m):
    k = secrets.randbelow(q - 1) + 1       # MUST be fresh, uniform and secret
    R = pow(g, k, p)
    return R, (k + H(R, m) * x) % q

def verify(y, m, sig):
    R, s = sig
    return pow(g, s, p) == R * pow(y, H(R, m), p) % p

x, y = keygen()
sig = sign(x, b"release 4.2 is genuine")
print("verifies:", verify(y, b"release 4.2 is genuine", sig))
print("other message:", verify(y, b"release 4.3 is genuine", sig))
print("other key:", verify(keygen()[1], b"release 4.2 is genuine", sig))
```

The nonce $k$ is as secret as the key itself. Look at $s = k + cx$: if an attacker learns $k$ for one
signature, then $x = (s - k) c^{-1} \bmod q$. If the same $k$ is used twice, on messages with
challenges $c_1 \ne c_2$, then subtracting gives

$$
s_1 - s_2 \equiv (c_1 - c_2)\,x \pmod q \quad\Longrightarrow\quad x \equiv (s_1 - s_2)(c_1 - c_2)^{-1} \pmod q .
$$

The same algebra, with slightly different formulas, broke the console's ECDSA keys, and later broke
cryptocurrency wallets whose phones produced repeated nonces. Even a few *biased* bits of the nonce
across many signatures leak the key through lattice methods. The modern defence is to derive the
nonce deterministically from the secret key and the message, $k = \mathrm{PRF}_x(m)$: the same message
then always gets the same nonce (harmless) and different messages get unrelated ones. Ed25519 does this
by design, and RFC 6979 does it for ECDSA.

## Certificates and chains of trust

A signature proves that the holder of the private key for $pk$ signed. But whose key is $pk$? If an
attacker can hand you their own public key labelled "your bank", every signature check succeeds and
proves nothing. Public keys must be bound to identities.

A **certificate** is a signed statement: "the public key of `shop.example` is $pk$, valid from date
to date, signed by issuer $I$". The signer is a **certificate authority** (CA). Your browser or
operating system ships with a small set of **root** CA public keys that it trusts. A server sends a
**chain**: its own certificate, signed by an intermediate CA, whose certificate is signed by a root.

```text
 root CA key (built into your device, trusted)
        | signs
 intermediate CA certificate: "key of Intermediate X is pk_I"
        | signs
 leaf certificate: "key of shop.example is pk_S"
        | the server proves it holds sk_S by signing the handshake
 your browser
```

Verification walks the chain: each certificate's signature must verify under the next one's key,
the last must be signed by a trusted root, names must link up, every certificate must be within its
validity dates and allowed to act as a CA where needed, and the leaf's name must match the site you
asked for. Every one of those checks has been skipped by some real implementation, with predictable
results. Since CAs themselves can be hacked or misbehave, every publicly trusted certificate is now
also recorded in public, append-only **Certificate Transparency** logs built on lesson 4's Merkle
trees, so a rogue certificate for your domain can be spotted.

## Authenticated key exchange and TLS 1.3

Lesson 6's Diffie–Hellman agrees a key with *whoever is at the other end*. On an open network that
may be an attacker.

:::example A man in the middle, and the fix
**Problem.** Mallory sits on the network between Alice and Bob. Show that she can read everything in
unauthenticated Diffie–Hellman, then show that signing the exchange stops her.

**Plan.** Mallory replaces each public value with her own, so she shares one key with Alice and
another with Bob, and relays (and reads) all traffic. Then Bob signs the transcript (both public
values) with his long-term Schnorr key, whose public key Alice already trusts, for example through a
certificate. Mallory cannot produce Bob's signature over her substituted values.

**Solution.**

```python run
import hashlib, secrets

q = 2305843009213697249
p, g = 2 * q + 1, 4
def H(*parts):
    data = b"".join(len(x).to_bytes(4, "big") + x for x in parts)
    return int.from_bytes(hashlib.sha256(data).digest(), "big") % q
def b8(v):
    return v.to_bytes(8, "big")
def sign(x, m):
    k = secrets.randbelow(q - 1) + 1
    R = pow(g, k, p)
    return R, (k + H(b8(R), m) * x) % q
def verify(y, m, sig):
    R, s = sig
    return pow(g, s, p) == R * pow(y, H(b8(R), m), p) % p
def eph():
    a = secrets.randbelow(q - 1) + 1
    return a, pow(g, a, p)

# --- 1. Unauthenticated DH with Mallory in the middle ---
a, A = eph()                       # Alice -> (Mallory) -> Bob
b, B = eph()
m1, M1 = eph()                     # Mallory's value towards Bob
m2, M2 = eph()                     # Mallory's value towards Alice
alice_key = pow(M2, a, p)          # Alice thinks this is shared with Bob
bob_key = pow(M1, b, p)            # Bob thinks this is shared with Alice
print("Mallory knows Alice's key:", alice_key == pow(A, m2, p))
print("Mallory knows Bob's key:  ", bob_key == pow(B, m1, p))

# --- 2. Bob signs the transcript with his long-term key ---
bob_x = secrets.randbelow(q - 1) + 1
bob_y = pow(g, bob_x, p)           # Alice knows this key in advance (certificate)

def bob_reply(received_A):
    b, B = eph()
    transcript = b"DH" + b8(received_A) + b8(B)
    return B, sign(bob_x, transcript), b

# Honest run
B, sig, b = bob_reply(A)
print("honest run, Alice accepts:", verify(bob_y, b"DH" + b8(A) + b8(B), sig))

# Mallory substitutes M1 for A towards Bob, and her own M2 for B towards Alice
B, sig, b = bob_reply(M1)
print("Mallory forwards Bob's signature with M2, Alice accepts:",
      verify(bob_y, b"DH" + b8(A) + b8(M2), sig))
print("Mallory forwards it with the real B, Alice accepts:",
      verify(bob_y, b"DH" + b8(A) + b8(B), sig))
```

1. Without authentication, Alice and Bob each share a key with Mallory, who decrypts, reads,
   re-encrypts and forwards. Neither notices anything.
2. Bob signs *both* values he saw. Alice checks the signature over the values *she* saw.
3. If Mallory changed anything in either direction, the transcripts differ and the signature fails.

**Check.** Both substitution attempts are rejected, because Bob signed $(M_1, B)$ while Alice expects
$(A, \cdot)$. Signing only Bob's own value $B$ would not suffice: Mallory could then pass $B$ through
untouched to Alice while still substituting towards Bob, and the two would end up with different keys,
which at best breaks the connection and at worst enables subtler attacks. Sign the whole transcript.
Here only Bob is authenticated (Alice could be anyone), which is exactly the usual web situation: the
server proves its identity, and the user logs in afterwards inside the encrypted channel.
:::

**TLS 1.3** (2018), which protects HTTPS, puts all of this module together. Simplified:

```text
Client                                                Server
ClientHello: random nonce, supported AEADs,
             key share g^a (X25519)        ------->
                                           <-------   ServerHello: random nonce, key share g^b
                     both compute g^ab and derive handshake keys with HKDF
                                           <-------   {Certificate chain}
                                           <-------   {CertificateVerify: signature over the transcript hash}
                                           <-------   {Finished: HMAC over the transcript}
{Finished: HMAC over the transcript}       ------->
             both derive application keys; all data now uses AEAD (AES-GCM or ChaCha20-Poly1305)
```

(Braces mark messages already encrypted under the handshake keys.) Each piece has a job:

* **Fresh ephemeral key shares** for every connection give **forward secrecy**: the server's
  long-term signing key only authenticates; it never encrypts session keys. If it is stolen next
  year, recorded past sessions stay safe, because $a$ and $b$ were deleted after use. (Older TLS
  versions allowed RSA key transport, which lacked this.)
* The **signature over the transcript hash** authenticates the server and everything negotiated so
  far, so an attacker cannot downgrade the cipher choice or swap key shares.
* The **random nonces** make every transcript unique, so a recorded handshake cannot be **replayed**.
* The **Finished MACs** confirm that both sides derived the same keys from the same transcript.
* **Sequence numbers** inside the record layer's AEAD nonces stop reordering and replay of data.

Designing such protocols is notoriously hard; TLS 1.3 was analysed with formal verification tools
before it was finalised, after earlier versions suffered a long list of attacks (downgrades, padding
oracles, renegotiation flaws). The lesson for everyone else: **use the standard protocol and a
vetted implementation; do not design your own.**

:::warning Common mistakes
1. **Signing without hashing (textbook RSA).** It is existentially and multiplicatively forgeable.
   Use RSA-PSS, Ed25519 or ECDSA from a vetted library.
2. **Bad nonces in Schnorr, DSA or ECDSA.** Reused, predictable or slightly biased nonces leak the
   private key. Prefer deterministic-nonce schemes such as Ed25519.
3. **Trusting a public key without a certificate or a fingerprint check.** A signature only proves
   possession of *some* private key. Bind keys to identities.
4. **Partial certificate validation.** Checking the signature but not the name, the dates, the CA
   flag or the chain's end at a trusted root is the same as not checking.
5. **Authenticating only part of a handshake.** Sign or MAC the whole transcript, both directions,
   including negotiated algorithms, to block substitution and downgrade.
6. **Forgetting freshness.** Signed and MACed messages can be replayed. Include nonces, timestamps or
   counters, and remember which ones were used.
7. **Static keys for key exchange.** Without ephemeral keys there is no forward secrecy.
8. **Rolling your own protocol or crypto.** Everything in this lesson is a toy for learning. Real
   systems use TLS 1.3 or another standard protocol through vetted libraries.
:::

:::quiz Quick check
- q: "What can a digital signature provide that a MAC cannot?"
  options: ["Integrity of the message", "Verification by anyone, and proof to a third party of who signed", "Confidentiality of the message", "Faster verification"]
  answer: B
  solution: |
    1. Both MACs and signatures give integrity, so A is not the difference.
    2. With a signature only the private-key holder can sign while anyone with the public key can verify, so it proves authorship to third parties (B).
    3. Neither provides confidentiality (C), and MACs are faster (D is the opposite).
- q: "Two Schnorr signatures (R, s1) on m1 and (R, s2) on m2 share the same R. What follows?"
  options: ["Nothing, signatures may share R", "The same nonce k was used, and x = (s1 - s2)/(c1 - c2) mod q", "The messages are equal", "The public key is invalid"]
  answer: B
  solution: |
    1. R = g^k, so equal R means equal k (g has prime order q and k < q).
    2. Then s1 - s2 = (c1 - c2) x mod q, and since c1 differs from c2 for different messages (except with negligible probability), x follows (B).
    3. A is dangerously wrong; C does not follow (different messages, same nonce, is exactly the attack); D is irrelevant.
- q: "Which properties of the TLS 1.3 handshake provide forward secrecy?"
  options: ["The server's certificate chain", "Fresh ephemeral Diffie–Hellman key shares that are deleted after the handshake", "The Finished MACs", "Sequence numbers in records"]
  answer: B
  solution: |
    1. Forward secrecy means a later theft of long-term keys does not expose past sessions.
    2. Session keys come from ephemeral g^ab, and a and b are deleted, so the long-term signing key never helps decrypt old traffic (B).
    3. The certificate (A) authenticates, the Finished MACs (C) confirm keys, and sequence numbers (D) stop replay and reordering.
- q: "In a signed Diffie–Hellman exchange, what should the server sign? Select all that apply."
  type: multi
  options: ["The client's key share", "Its own key share", "The negotiated algorithms and the rest of the transcript", "Only its own key share, to keep signatures short"]
  answer: [A, B, C]
  solution: |
    1. Signing both key shares binds the key to this exact exchange: A and B.
    2. Signing the rest of the transcript, including the algorithm choices, prevents downgrade attacks: C.
    3. Signing only its own share (D) lets an attacker substitute the client's share undetected.
:::

## Exercises

:::exercise [easy] Hash-then-sign with RSA
Using the toy RSA key in the starter, write `sign(msg)` returning $H(m)^d \bmod n$ and `verify(msg, s)`,
where $H(m)$ is the SHA-256 digest of `msg` read as a big-endian integer and reduced mod $n$.

```python starter
import hashlib

p, q, e = 2**89 - 1, 2**107 - 1, 65537          # toy key: for learning only
n = p * q
d = pow(e, -1, (p - 1) * (q - 1))

def sign(msg):
    pass

def verify(msg, s):
    pass
```

```python tests
s = sign(b"hello")
assert verify(b"hello", s)
assert not verify(b"hello!", s)
assert not verify(b"hello", (s + 1) % n)
assert pow(s, e, n) == int.from_bytes(hashlib.sha256(b"hello").digest(), "big") % n
```

:::solution
```python
import hashlib

p, q, e = 2**89 - 1, 2**107 - 1, 65537
n = p * q
d = pow(e, -1, (p - 1) * (q - 1))

def _H(msg):
    return int.from_bytes(hashlib.sha256(msg).digest(), "big") % n

def sign(msg):
    return pow(_H(msg), d, n)

def verify(msg, s):
    return pow(s, e, n) == _H(msg)
```
Verification uses only the public $(n, e)$; signing needs $d$. Reducing a 256-bit hash mod a 196-bit
$n$ is a toy shortcut; real full-domain-hash and PSS encodings fill the whole modulus.
:::
:::

:::exercise [easy] Verify a Schnorr signature
Write `schnorr_verify(y, m, R, s)` for the scheme of the lesson (parameters and $H$ in the starter).

```python starter
import hashlib

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def schnorr_verify(y, m, R, s):
    pass
```

```python tests
x, k = 123456789, 987654321
y, R = pow(g, x, p), pow(g, k, p)
s = (k + H(R, b"msg") * x) % q
assert schnorr_verify(y, b"msg", R, s)
assert not schnorr_verify(y, b"msh", R, s)
assert not schnorr_verify(y, b"msg", R, (s + 1) % q)
assert not schnorr_verify(pow(g, x + 1, p), b"msg", R, s)
```

:::solution
```python
import hashlib

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def schnorr_verify(y, m, R, s):
    return pow(g, s, p) == R * pow(y, H(R, m), p) % p
```
The check $g^s = R y^c$ holds for honest signatures because $g^{k + cx} = g^k (g^x)^c$. Real
verifiers also check that $R$ and $y$ are valid group elements (here: squares modulo $p$ other than
1), to rule out small-subgroup tricks.
:::
:::

:::exercise [medium] Challenge–response without replays
A server authenticates devices: it sends a fresh random 16-byte challenge; the device returns a Schnorr
signature on `b"login:" + server_name + challenge`. Write a class `Server` with `issue()` (returns a new
challenge and remembers it) and `check(y, R, s, challenge)` that accepts only if the challenge was
issued by this server and **not used before**, and the signature verifies on the right bytes. Each
challenge may succeed at most once.

```python starter
import hashlib, secrets

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def verify(y, m, R, s):
    return pow(g, s, p) == R * pow(y, H(R, m), p) % p

class Server:
    def __init__(self, name: bytes):
        self.name = name

    def issue(self):
        pass

    def check(self, y, R, s, challenge):
        pass
```

```python tests
def device_sign(x, msg):
    k = secrets.randbelow(q - 1) + 1
    R = pow(g, k, p)
    return R, (k + H(R, msg) * x) % q
x = 4242424242; y = pow(g, x, p)
srv, other = Server(b"bank"), Server(b"evil")
c = srv.issue()
assert len(c) == 16 and srv.issue() != c
R, s = device_sign(x, b"login:bank" + c)
assert srv.check(y, R, s, c) is True
assert srv.check(y, R, s, c) is False, "replay must fail"
c2 = srv.issue()
assert srv.check(y, R, s, c2) is False, "signature over another challenge"
assert srv.check(y, *device_sign(x, b"login:bank" + b"\x00" * 16), b"\x00" * 16) is False, "never issued"
c3 = other.issue()
R3, s3 = device_sign(x, b"login:evil" + c3)
c4 = srv.issue()
assert srv.check(y, R3, s3, c4) is False
```

:::hint
Keep a set of outstanding challenges. In `check`, return `False` if the challenge is not in the set;
otherwise remove it (so it can never be used again) and then verify the signature over
`b"login:" + self.name + challenge`.
:::

:::solution
```python
import hashlib, secrets

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def verify(y, m, R, s):
    return pow(g, s, p) == R * pow(y, H(R, m), p) % p

class Server:
    def __init__(self, name: bytes):
        self.name = name
        self.pending = set()

    def issue(self):
        c = secrets.token_bytes(16)
        self.pending.add(c)
        return c

    def check(self, y, R, s, challenge):
        if challenge not in self.pending:
            return False
        self.pending.discard(challenge)          # single use, even if the signature is bad
        return verify(y, b"login:" + self.name + challenge, R, s)
```
The fresh challenge gives **freshness**: a recorded response is useless later. Including the server's
name in the signed bytes stops a malicious server from relaying its own challenge to the device and
using the answer to log in elsewhere; in real protocols the whole transcript plays this role.
Discarding the challenge even when verification fails stops an attacker from making unlimited guesses
against one challenge.
:::
:::

:::exercise [medium] Verify a certificate chain
Certificates are dictionaries `{"subject": str, "key": int, "issuer": str, "sig": (R, s)}`, where the
signature is a Schnorr signature by the issuer over `cert_bytes(subject, key)` (both helper functions
are in the starter). Write `verify_chain(chain, roots, hostname)`: `chain[0]` is the leaf and must
have subject `hostname`; each certificate must be signed by the key of the next certificate in the
chain, whose subject must equal its issuer; the last certificate must be signed by a root key from
the dictionary `roots` (name to public key) under its issuer name.

```python starter
import hashlib

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def verify(y, m, sig):
    R, s = sig
    return pow(g, s, p) == R * pow(y, H(R, m), p) % p

def cert_bytes(subject, key):
    sb = subject.encode()
    return len(sb).to_bytes(4, "big") + sb + key.to_bytes(8, "big")

def verify_chain(chain, roots, hostname):
    pass
```

```python tests
import secrets
def sign(x, m):
    k = secrets.randbelow(q - 1) + 1
    R = pow(g, k, p)
    return R, (k + H(R, m) * x) % q
def kp():
    x = secrets.randbelow(q - 1) + 1
    return x, pow(g, x, p)
root_x, root_y = kp(); int_x, int_y = kp(); leaf_x, leaf_y = kp(); evil_x, evil_y = kp()
def cert(subject, key, issuer, issuer_x):
    return {"subject": subject, "key": key, "issuer": issuer, "sig": sign(issuer_x, cert_bytes(subject, key))}
inter = cert("Intermediate X", int_y, "Root A", root_x)
leaf = cert("shop.example", leaf_y, "Intermediate X", int_x)
roots = {"Root A": root_y}
assert verify_chain([leaf, inter], roots, "shop.example")
assert not verify_chain([leaf, inter], roots, "bank.example"), "wrong hostname"
assert not verify_chain([leaf], roots, "shop.example"), "leaf is not issued by a root"
fake_leaf = dict(leaf, key=evil_y)
assert not verify_chain([fake_leaf, inter], roots, "shop.example"), "key was swapped"
self_signed = cert("shop.example", evil_y, "Root A", evil_x)
assert not verify_chain([self_signed], roots, "shop.example"), "signed by the wrong key"
bad_link = cert("shop.example", leaf_y, "Intermediate Y", int_x)
assert not verify_chain([bad_link, inter], roots, "shop.example"), "names must link"
assert not verify_chain([], roots, "shop.example")
```

:::hint
Loop over the chain with index `i`. The signer's key is `chain[i + 1]["key"]` when there is a next
certificate (and then `chain[i + 1]["subject"]` must equal `chain[i]["issuer"]`); for the last
certificate it is `roots.get(chain[i]["issuer"])`, and a missing root means failure.
:::

:::solution
```python
import hashlib

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def verify(y, m, sig):
    R, s = sig
    return pow(g, s, p) == R * pow(y, H(R, m), p) % p

def cert_bytes(subject, key):
    sb = subject.encode()
    return len(sb).to_bytes(4, "big") + sb + key.to_bytes(8, "big")

def verify_chain(chain, roots, hostname):
    if not chain or chain[0]["subject"] != hostname:
        return False
    for i, c in enumerate(chain):
        if i + 1 < len(chain):
            parent = chain[i + 1]
            if parent["subject"] != c["issuer"]:
                return False
            signer = parent["key"]
        else:
            signer = roots.get(c["issuer"])
            if signer is None:
                return False
        if not verify(signer, cert_bytes(c["subject"], c["key"]), c["sig"]):
            return False
    return True
```
Every link is checked: the name chain, every signature, and termination at a trusted root. Real
validation also checks validity dates, that intermediate certificates are permitted to act as CAs,
key-usage restrictions, path-length limits and revocation, and the hostname match follows careful
wildcard rules. Missing any one of these has caused real vulnerabilities.
:::
:::

:::exercise [hard] Recover a key from a repeated nonce
Two Schnorr signatures `(R, s1)` on `m1` and `(R, s2)` on `m2` were produced with the same nonce.
Write `recover_key(m1, s1, m2, s2, R)` returning the private key $x$. Parameters and $H$ are in the
starter.

```python starter
import hashlib

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def recover_key(m1, s1, m2, s2, R):
    pass
```

```python tests
import secrets
for _ in range(10):
    x = secrets.randbelow(q - 1) + 1
    k = secrets.randbelow(q - 1) + 1
    R = pow(g, k, p)
    m1, m2 = b"firmware v1", b"firmware v2"
    s1 = (k + H(R, m1) * x) % q
    s2 = (k + H(R, m2) * x) % q
    assert recover_key(m1, s1, m2, s2, R) == x
```

:::hint
Compute $c_1 = H(R, m_1)$ and $c_2 = H(R, m_2)$. Subtract the two signing equations to eliminate $k$,
then divide by $c_1 - c_2$ modulo the prime $q$ with `pow(..., -1, q)`.
:::

:::solution
```python
import hashlib

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def recover_key(m1, s1, m2, s2, R):
    c1, c2 = H(R, m1), H(R, m2)
    return (s1 - s2) * pow(c1 - c2, -1, q) % q
```
$s_1 - s_2 \equiv (k + c_1 x) - (k + c_2 x) = (c_1 - c_2) x \pmod q$. Since $q$ is prime and
$c_1 \ne c_2$, the difference is invertible. Two signatures and one modular inverse expose the key
completely: this is the console attack of the opening, in Schnorr form. You can spot the mistake from
outside, because the two signatures share the same $R$.
:::
:::

:::exercise [hard] Predictable nonces are as bad as repeated ones
A signer generates nonces with a linear congruential generator: $k_2 = (a k_1 + b) \bmod q$ with
public constants $a$ and $b$. You have two consecutive signatures $(R_1, s_1)$ on $m_1$ and
$(R_2, s_2)$ on $m_2$. Write `recover_key_lcg(m1, R1, s1, m2, R2, s2, a, b)` returning $x$.

```python starter
import hashlib

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def recover_key_lcg(m1, R1, s1, m2, R2, s2, a, b):
    pass
```

```python tests
import secrets
a, b = 6364136223846793005, 1442695040888963407
for _ in range(10):
    x = secrets.randbelow(q - 1) + 1
    k1 = secrets.randbelow(q - 1) + 1
    k2 = (a * k1 + b) % q
    R1, R2 = pow(g, k1, p), pow(g, k2, p)
    s1 = (k1 + H(R1, b"tx 1") * x) % q
    s2 = (k2 + H(R2, b"tx 2") * x) % q
    assert recover_key_lcg(b"tx 1", R1, s1, b"tx 2", R2, s2, a, b) == x
```

:::hint
Write both signing equations: $s_1 = k_1 + c_1 x$ and $s_2 = k_2 + c_2 x = a k_1 + b + c_2 x$. Use the
first to express $k_1$ in terms of $x$, substitute into the second, and solve the resulting linear
congruence for $x$.
:::

:::solution
```python
import hashlib

q = 2305843009213697249
p, g = 2 * q + 1, 4

def H(R, m):
    return int.from_bytes(hashlib.sha256(R.to_bytes(8, "big") + m).digest(), "big") % q

def recover_key_lcg(m1, R1, s1, m2, R2, s2, a, b):
    c1, c2 = H(R1, m1), H(R2, m2)
    # s2 = a (s1 - c1 x) + b + c2 x  =>  s2 - a s1 - b = (c2 - a c1) x
    return (s2 - a * s1 - b) * pow(c2 - a * c1, -1, q) % q
```
From $k_1 = s_1 - c_1 x$ we get $s_2 = a s_1 - a c_1 x + b + c_2 x$, a linear equation in the single
unknown $x$. The denominator $c_2 - a c_1$ is non-zero except with negligible probability. Any *known
relation* between nonces gives such an equation, which is why nonces must come from a cryptographic
generator or be derived deterministically with a PRF, never from a statistical generator such as an
LCG or Python's `random`.
:::
:::

:::summary
- A **digital signature** lets only the private-key holder sign and anyone verify; security is **EUF-CMA**. Unlike MACs, signatures give **non-repudiation**.
- **Textbook RSA signatures** are existentially and multiplicatively forgeable; always hash first, and use **RSA-PSS**, **Ed25519** or **ECDSA** from a vetted library.
- **Schnorr signatures**: $R = g^k$, $c = H(R \,\|\, m)$, $s = k + cx$; verify $g^s = R y^c$. A **reused, predictable or biased nonce** reveals $x$; deterministic nonces (Ed25519, RFC 6979) prevent this.
- **Certificates** bind public keys to names; verify the whole **chain** to a trusted root, plus names and dates. **Certificate Transparency** logs make misissuance visible.
- Unauthenticated Diffie–Hellman falls to a **man in the middle**; sign the **whole transcript**. Ephemeral keys give **forward secrecy**, nonces and sequence numbers give **freshness**.
- **TLS 1.3** combines ECDH, signatures, HKDF, MACs and AEAD. Use standard protocols and vetted libraries; all code here is a toy for learning.
:::
