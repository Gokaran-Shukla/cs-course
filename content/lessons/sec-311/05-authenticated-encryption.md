---
title: "Authenticated encryption"
minutes: 95
objectives:
  - "Define chosen-ciphertext security and ciphertext integrity, and explain why confidentiality alone fails under active attack"
  - "Compare encrypt-then-MAC, MAC-then-encrypt and encrypt-and-MAC, and say which is safe and why"
  - "Build an AEAD scheme with associated data from a stream cipher and HMAC, with separate keys and unambiguous encoding"
  - "Explain the nonce rules of AES-GCM and ChaCha20-Poly1305, and recover a polynomial MAC key from a reused nonce"
---

In 2014 three researchers showed that anyone who could run JavaScript in your browser and watch your
network traffic could steal the session cookie for any site you were logged into over SSL 3.0. The
cipher was fine, the MAC was fine, and both were used as the standard said. The flaw was the order in
which they were combined: SSL computed the MAC of the plaintext, then padded and encrypted, and the
padding was not covered by the MAC. By sending slightly modified ciphertexts and watching which ones
the server rejected, the attacker learned one byte of the cookie for about every 256 requests. The
attack, named POODLE, finished off SSL 3.0. This lesson explains how to combine encryption and
authentication so that this cannot happen, and why the result, **authenticated encryption**, is what
you should use every time you encrypt.

## Active attackers need a stronger definition

Lesson 3's IND-CPA game lets the attacker *see* encryptions. Real attackers also *send* things: they
modify ciphertexts in transit, replay them, or submit made-up ones, and watch how the receiver
reacts (an error message, a different response time, a closed connection). Each reaction is a little
**decryption oracle**.

:::definition IND-CCA security
The **chosen-ciphertext** game is the IND-CPA game of lesson 3 with one extra power: the attacker may
also ask for the decryption of any ciphertext *except the challenge* $c^\ast$ itself, before and after
seeing it. A scheme is **IND-CCA secure** if every efficient attacker has negligible advantage in
guessing which of $m_0, m_1$ was encrypted.
:::

CBC and CTR modes are IND-CPA secure but fail IND-CCA completely, because they are malleable. In CTR
mode, flip the first bit of $c^\ast$ to get a *different* ciphertext $c'$, which the oracle must
decrypt. The answer is $m_b$ with its first bit flipped; flip it back and you know $m_b$. One query,
advantage 1. (You will code this in an exercise.) The lesson: **if the receiver will decrypt anything,
the attacker can learn a lot from the answers.** The cure is a receiver that refuses to decrypt
anything it did not encrypt itself.

:::definition Ciphertext integrity and authenticated encryption
A scheme has **ciphertext integrity** (INT-CTXT) if no efficient attacker, given encryptions of
messages of its choice, can produce a *new* ciphertext that decrypts successfully (rather than to an
error symbol $\bot$), except with negligible probability. A scheme that is both IND-CPA secure and
INT-CTXT is called **authenticated encryption** (AE).
:::

:::theorem Authenticated encryption implies CCA security (Bellare and Namprempre, 2000)
If a scheme is IND-CPA secure and has ciphertext integrity, then it is IND-CCA secure.
:::

:::proof
(Sketch.) Take any CCA attacker. Every decryption query is either a ciphertext it received from the
encryption oracle, whose plaintext it already knows, or a new ciphertext. By ciphertext integrity, a
new ciphertext decrypts to $\bot$ except with negligible probability. So we can simulate the
decryption oracle *without the key*: answer "the known plaintext" for old ciphertexts and $\bot$ for
new ones. This simulation is wrong only with negligible probability, so the attacker's advantage is
almost the same as against a game without a decryption oracle, which is the CPA game, where its
advantage is negligible by IND-CPA security. $\blacksquare$
:::

The proof explains the engineering rule: a decryption oracle is harmless when *every* forged
ciphertext is rejected *before* any plaintext is processed, and rejected in the same way.

## Three ways to combine a cipher and a MAC

Given an IND-CPA cipher (CTR or CBC mode) and a secure MAC (HMAC), with *independent* keys $k_E$ and
$k_M$, there are three obvious combinations:

| Composition | Sends | Used by | Verdict |
|---|---|---|---|
| **Encrypt-then-MAC** (EtM) | $c = E_{k_E}(m)$, $t = \mathrm{MAC}_{k_M}(c)$ | IPsec ESP, many modern protocols | **secure** (AE) for any IND-CPA cipher and secure MAC |
| **MAC-then-encrypt** (MtE) | $E_{k_E}(m \,\|\, \mathrm{MAC}_{k_M}(m))$ | SSL and TLS up to 1.2 (CBC suites) | not generically secure; padding oracles (POODLE, Lucky Thirteen) |
| **Encrypt-and-MAC** (E&M) | $E_{k_E}(m)$, $\mathrm{MAC}_{k_M}(m)$ | older SSH | not generically secure: a deterministic MAC on the plaintext reveals equal messages |

Encrypt-then-MAC wins because the receiver checks the tag on the ciphertext first and, if it fails,
stops: no padding check, no decryption, no behaviour that depends on the plaintext. Any modified
ciphertext is a forgery against the MAC. With MAC-then-encrypt, the receiver must decrypt (and
unpad) *before* it can check anything, so errors in decryption become an oracle. Encrypt-and-MAC fails
even IND-CPA: HMAC is deterministic, so the same message always gets the same tag, and the attacker
sees which messages repeat.

Two details matter as much as the order:

* **Separate keys.** Using one key for both the cipher and the MAC can break otherwise sound
  constructions (CBC encryption and CBC-MAC with one key is a classic disaster). Derive two keys
  from one master key with a key-derivation function.
* **The MAC must cover everything the receiver uses**: the nonce or IV, the ciphertext, and any
  header data, encoded so that different inputs can never produce the same bytes.

:::example Building encrypt-then-MAC with associated data
**Problem.** Build a scheme `seal(key, nonce, ad, m)` / `open(key, nonce, ad, c)` from our toy
TOY64 cipher in CTR mode and HMAC-SHA256. `ad` is **associated data**: information such as a
packet header that must be authenticated but is sent in the clear. Show that tampering with the
ciphertext, the nonce or the associated data is detected.

**Plan.** (1) Derive $k_E$ and $k_M$ from the master key with HMAC and fixed labels. (2) Encrypt with
CTR. (3) MAC an unambiguous encoding of (ad, nonce, ciphertext), with lengths, and append the tag.
(4) On opening, verify in constant time first; decrypt only if valid.

**Solution.**

```python run
import hashlib, hmac, secrets

# --- TOY64 block cipher from lesson 3 (for learning only) ---
def F(key, i, half):
    return hashlib.sha256(key + bytes([i]) + half).digest()[:4]
def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))
def E(key, block):
    L, R = block[:4], block[4:]
    for i in range(8):
        L, R = R, xor(L, F(key, i, R))
    return L + R
def ctr(key, nonce, m):                          # nonce: 4 bytes, counter: 4 bytes
    ks = b"".join(E(key, nonce + i.to_bytes(4, "big")) for i in range((len(m) + 7) // 8))
    return xor(m, ks)

# --- encrypt-then-MAC AEAD ---
def subkeys(master):
    return (hmac.new(master, b"toy-aead enc", hashlib.sha256).digest(),
            hmac.new(master, b"toy-aead mac", hashlib.sha256).digest())

def mac_input(ad, nonce, c):                    # lengths make the encoding unambiguous
    return len(ad).to_bytes(8, "big") + ad + nonce + len(c).to_bytes(8, "big") + c

def seal(master, nonce, ad, m):
    k_enc, k_mac = subkeys(master)
    c = ctr(k_enc, nonce, m)
    return c + hmac.new(k_mac, mac_input(ad, nonce, c), hashlib.sha256).digest()

def open_(master, nonce, ad, sealed):
    k_enc, k_mac = subkeys(master)
    c, tag = sealed[:-32], sealed[-32:]
    expected = hmac.new(k_mac, mac_input(ad, nonce, c), hashlib.sha256).digest()
    if not hmac.compare_digest(expected, tag):
        return None                              # one uniform failure, nothing decrypted
    return ctr(k_enc, nonce, c)

key = secrets.token_bytes(32)
nonce = secrets.token_bytes(4)
header = b"to:bob seq:17"
sealed = seal(key, nonce, header, b"transfer 10 to carol")
print("honest      :", open_(key, nonce, header, sealed))

flipped = bytearray(sealed); flipped[9] ^= 0x01
print("flipped bit :", open_(key, nonce, header, bytes(flipped)))
print("other nonce :", open_(key, secrets.token_bytes(4), header, sealed))
print("other header:", open_(key, nonce, b"to:eve seq:17", sealed))
print("truncated   :", open_(key, nonce, header, sealed[:-1]))
```

1. Two independent-looking subkeys come from the master key via HMAC with different labels (a
   simplified form of the standard key-derivation function HKDF).
2. CTR encryption hides the message; the HMAC tag covers associated data, nonce and ciphertext.
3. `open_` checks the tag first, with `compare_digest`, and returns the same `None` for every kind
   of failure.

**Check.** Only the honest input opens. Flipping a ciphertext bit, which in lesson 3 silently edited
the plaintext, is now rejected; so are a changed nonce, a changed header and a truncated tag. The
nonce must still never repeat under one key, because CTR underneath is still a stream cipher, and
the scheme still reveals the message length.
:::

## AEAD in practice: GCM and ChaCha20-Poly1305

The interface of the example, encryption with a key, a nonce, associated data and a message, and
decryption that returns either the message or a single failure, is called **AEAD** (authenticated
encryption with associated data). It is what TLS 1.3, QUIC, SSH, WireGuard and most messaging apps
use, almost always one of two standard schemes:

* **AES-GCM**: AES in CTR mode, plus a fast polynomial MAC called GHASH computed in the finite field
  with $2^{128}$ elements. Hardware support for AES makes it very fast on desktop and server chips.
* **ChaCha20-Poly1305**: the ChaCha20 stream cipher plus the Poly1305 polynomial MAC, computed
  modulo the prime $2^{130} - 5$. Fast in software everywhere, including phones without AES hardware.

Both use 96-bit nonces and both are, in effect, encrypt-then-MAC. Both MACs are **Carter–Wegman**
MACs, and that makes their nonce rule even stricter than CTR's. Here is the idea in a small field.
Choose a prime $p$, split the message into blocks $m_1, \dots, m_L$ (numbers below $p$), and evaluate
a polynomial at a secret point $r$, masked by a one-time value $s$:

$$
t = \bigl(m_1 r^{L} + m_2 r^{L-1} + \dots + m_L r + s\bigr) \bmod p .
$$

The point $r$ is fixed per key (in GCM, $r = \mathrm{AES}_k(0^{128})$); the mask $s$ is derived from
the nonce, $s = \mathrm{PRF}_k(\text{nonce})$. If $s$ is fresh and random, an attacker who sees
$(m, t)$ learns nothing about $r$, because $s$ hides it like a one-time pad, and a forgery succeeds
with probability at most about $L / p$ (a non-zero polynomial of degree $L$ has at most $L$ roots,
math-220). If a nonce repeats, $s$ repeats, and subtracting two tags cancels it.

:::example Nonce reuse destroys the MAC
**Problem.** A sender reuses a nonce for two one-block messages under a polynomial MAC with
$p = 2^{61} - 1$. Recover the secret point $r$ and the mask $s$ for that nonce, and forge a tag for a
message the sender never sent.

**Plan.** With one block, $t = (m r + s) \bmod p$. Two messages under the same $s$ give two linear
equations in $r$ and $s$. Subtract: $t_1 - t_2 \equiv (m_1 - m_2) r$, so
$r \equiv (t_1 - t_2)(m_1 - m_2)^{-1}$; then $s \equiv t_1 - m_1 r$.

**Solution.**

```python run
import secrets

p = 2**61 - 1                                   # a Mersenne prime

def poly_mac(r, s, blocks):
    acc = 0
    for m in blocks:                             # Horner's rule
        acc = (acc + m) * r % p
    return (acc + s) % p

r = secrets.randbelow(p)                         # per-key secret point
s = secrets.randbelow(p)                         # per-NONCE mask, reused by mistake

m1, m2 = 31337, 4242
t1, t2 = poly_mac(r, s, [m1]), poly_mac(r, s, [m2])

# Attacker sees (m1, t1) and (m2, t2) under the same nonce
r_rec = (t1 - t2) * pow(m1 - m2, -1, p) % p
s_rec = (t1 - m1 * r_rec) % p
print("recovered r and s correctly:", r_rec == r, s_rec == s)

evil = [10**15, 999]                             # any message, any length
forged = poly_mac(r_rec, s_rec, evil)
print("forged tag verifies:", forged == poly_mac(r, s, evil))
```

1. Both tags share $s$; subtracting removes it.
2. $m_1 - m_2 \ne 0$ is invertible modulo the prime $p$, so $r$ follows, then $s$.
3. With $r$ and $s$ known, the attacker computes valid tags for anything under that nonce.

**Check.** Both values are recovered exactly and the forgery verifies. In GCM the situation is worse
still: $r$ is the same for *every* nonce, so once it is known, every other (nonce, message, tag)
triple the attacker has seen reveals that nonce's mask too, and all of them can be forged. With
longer messages the subtraction gives a polynomial equation in $r$ rather than a linear one, but
polynomials over a finite field can be factored efficiently, so the attack still works (Antoine
Joux called it the "forbidden attack"; it was found against real web servers that reused GCM nonces).
:::

In real code you never implement any of this. You call a vetted library, and the code looks like
this (shown, not run here, because the library is not available in the browser):

```python
# with the widely used Python package "cryptography"
import os
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

key = ChaCha20Poly1305.generate_key()
aead = ChaCha20Poly1305(key)
nonce = os.urandom(12)                    # 96 bits, NEVER reused with this key
ct = aead.encrypt(nonce, b"transfer 10 to carol", b"to:bob seq:17")
pt = aead.decrypt(nonce, ct, b"to:bob seq:17")   # raises InvalidTag if anything changed
```

Choosing nonces: a counter that is never reset is safest when one party holds the key. Random 96-bit
nonces are fine up to about $2^{32}$ messages per key; beyond that the birthday bound (lesson 4) makes
a repeat too likely. Where nonce management is risky, **misuse-resistant** schemes such as AES-GCM-SIV
lose much less when a nonce repeats (they reveal only whether the same message was sent twice).

:::aside Going deeper: what AEAD still does not promise
AEAD protects one message. It does not stop **replay** (the same sealed message sent twice), **reordering**
or **dropping** of messages; protocols handle those with sequence numbers inside the associated data, as
in the example's `seq:17`. AEAD does not hide the **length** of the message, which can leak a lot (the
size of a compressed web page can reveal a secret token inside it). And standard AES-GCM and
ChaCha20-Poly1305 are not **key-committing**: a cleverly built ciphertext can decrypt validly under two
different keys, which has broken some password-based and multi-recipient systems. These are active
research and engineering topics; see the module's readings.
:::

:::warning Common mistakes
1. **Encrypting without authenticating.** Unauthenticated CBC or CTR is malleable and fails against
   active attackers. Always use an AEAD scheme.
2. **MAC-then-encrypt or encrypt-and-MAC.** Only encrypt-then-MAC is generically safe. Better still,
   use a standard AEAD rather than composing your own.
3. **Decrypting (or acting on) plaintext before the tag is verified.** Streaming APIs tempt you to
   process data as it arrives. Release no plaintext until verification succeeds.
4. **Different error messages for different failures.** "Bad padding" versus "bad MAC" is an oracle.
   Fail in one uniform way, in constant time.
5. **Reusing a nonce with GCM or ChaCha20-Poly1305.** It leaks the XOR of plaintexts and the MAC key.
   Use a counter or random 96-bit nonces with a limit on messages per key.
6. **One key for two jobs.** Derive separate encryption and MAC keys, and separate keys for each
   direction of a connection.
7. **Ambiguous MAC inputs.** Concatenating fields without lengths lets `("ab", "c")` and `("a", "bc")`
   collide. Length-prefix each field.
8. **Shipping toy code.** The TOY64 AEAD and the polynomial MAC here are for learning; use AES-GCM or
   ChaCha20-Poly1305 from a vetted library.
:::

:::quiz Quick check
- q: "Which combination is generically secure for any IND-CPA cipher and secure MAC with independent keys?"
  options: ["MAC-then-encrypt", "Encrypt-and-MAC", "Encrypt-then-MAC", "All three"]
  answer: C
  solution: |
    1. Encrypt-then-MAC: the tag covers the ciphertext, so any modified ciphertext is a MAC forgery and is rejected before decryption. It is generically secure (C).
    2. MAC-then-encrypt requires decrypting before verifying, which created padding oracles such as POODLE (A is wrong).
    3. Encrypt-and-MAC tags the plaintext with a deterministic MAC, revealing repeated messages, so it is not even IND-CPA (B is wrong).
- q: "Why is CTR mode alone not IND-CCA secure?"
  options: ["Its keystream is too short", "An attacker can flip a bit of the challenge, ask for its decryption, and flip the bit back", "It needs padding", "Its nonce is public"]
  answer: B
  solution: |
    1. CTR is malleable: flipping ciphertext bit i flips plaintext bit i.
    2. The modified ciphertext is not the challenge, so the CCA oracle decrypts it, revealing the challenge plaintext with one bit flipped (B).
    3. A and C are false (CTR needs no padding), and D is fine: nonces may be public.
- q: "A sender reuses a nonce with AES-GCM. What can an attacker who sees both messages do? Select all that apply."
  type: multi
  options: ["Learn the XOR of the two plaintexts", "Recover the GHASH authentication key and forge messages", "Recover the AES key directly", "Nothing, because GCM is authenticated"]
  answer: [A, B]
  solution: |
    1. GCM encrypts in CTR mode, so a repeated nonce repeats the keystream: c1 XOR c2 = m1 XOR m2 (A).
    2. The repeated mask cancels in the difference of the tags, leaving a polynomial equation for the authentication key, which can be solved; then forgeries follow (B).
    3. The AES key itself is not revealed by this attack (C is wrong), and D ignores the nonce requirement.
- q: "What is associated data in an AEAD scheme?"
  options: ["Data that is encrypted but not authenticated", "Data that is authenticated but sent unencrypted", "The nonce", "Data appended to the key"]
  answer: B
  solution: |
    1. Associated data, such as a packet header, must be readable by routers but protected from modification.
    2. So it is authenticated but not encrypted (B).
    3. A is the dangerous opposite; the nonce (C) is a separate input; D is not a thing.
:::

## Exercises

:::exercise [easy] Derive two subkeys
Write `subkeys(master)` returning a pair `(k_enc, k_mac)` of 32-byte keys computed as HMAC-SHA256 of
the labels `b"enc"` and `b"mac"` under the master key.

```python starter
import hashlib, hmac

def subkeys(master):
    pass
```

```python tests
a, b = subkeys(b"m" * 32)
assert len(a) == len(b) == 32 and a != b
assert subkeys(b"m" * 32) == (a, b), "deterministic"
assert subkeys(b"n" * 32)[0] != a, "different master keys give different subkeys"
import hashlib, hmac
assert a == hmac.new(b"m" * 32, b"enc", hashlib.sha256).digest()
```

:::solution
```python
import hashlib, hmac

def subkeys(master):
    return (hmac.new(master, b"enc", hashlib.sha256).digest(),
            hmac.new(master, b"mac", hashlib.sha256).digest())
```
HMAC under a secret key behaves as a pseudorandom function, so outputs for different labels look
like independent random keys. The standard tool is HKDF, which adds a salt and an "extract" step for
inputs, such as Diffie–Hellman results, that are not uniformly random.
:::
:::

:::exercise [easy] Evaluate a polynomial MAC
Write `poly_mac(r, s, blocks, p)` returning $(m_1 r^L + \dots + m_L r + s) \bmod p$ for the list
`blocks` $= [m_1, \dots, m_L]$, using Horner's rule (one multiplication per block).

```python starter
def poly_mac(r, s, blocks, p):
    pass
```

```python tests
p = 101
assert poly_mac(3, 5, [], p) == 5
assert poly_mac(3, 5, [7], p) == (7 * 3 + 5) % p
assert poly_mac(3, 5, [1, 2, 3], p) == (1 * 27 + 2 * 9 + 3 * 3 + 5) % p
big = 2**61 - 1
assert poly_mac(2, 0, [1] * 61, big) == (2**62 - 2) % big
```

:::solution
```python
def poly_mac(r, s, blocks, p):
    acc = 0
    for m in blocks:
        acc = (acc + m) * r % p
    return (acc + s) % p
```
Horner's rule rewrites $m_1 r^3 + m_2 r^2 + m_3 r$ as $((m_1 r + m_2) r + m_3) r$, which needs no
powers and keeps every intermediate value below $p$. Poly1305 and GHASH are computed exactly this way,
one block at a time, which is why they are so fast.
:::
:::

:::exercise [medium] An unambiguous encoding
Two fields concatenated without lengths are ambiguous: `b"ab" + b"c" == b"a" + b"bc"`. Write
`encode(*fields)` that turns any number of byte strings into one byte string such that different
lists of fields always give different encodings: write the number of fields, then each field
preceded by its length, all lengths as 8-byte big-endian integers.

```python starter
def encode(*fields):
    pass
```

```python tests
assert encode(b"ab", b"c") != encode(b"a", b"bc")
assert encode(b"") != encode()
assert encode(b"", b"") != encode(b"")
assert encode(b"x") == (1).to_bytes(8, "big") + (1).to_bytes(8, "big") + b"x"
seen = set()
for fields in [(), (b"",), (b"", b""), (b"a",), (b"a", b""), (b"", b"a"), (b"ab",), (b"a", b"b")]:
    e = encode(*fields)
    assert e not in seen, fields
    seen.add(e)
```

:::hint
Decoding must be possible: read 8 bytes for the count, then repeatedly 8 bytes for a length and
that many bytes of data. If you can always decode, two different inputs cannot share an encoding.
:::

:::solution
```python
def encode(*fields):
    out = len(fields).to_bytes(8, "big")
    for f in fields:
        out += len(f).to_bytes(8, "big") + f
    return out
```
The encoding is **injective** because it can be decoded uniquely: the count says how many fields to
read, and each length says exactly where its field ends. Feeding a MAC an injective encoding means a
tag on one tuple of fields can never be reused for a different tuple.
:::
:::

:::exercise [medium] Open, safely
Complete `open_sealed(k_enc, k_mac, nonce, ad, sealed)` for a scheme where `sealed` is the CTR
ciphertext followed by a 32-byte HMAC-SHA256 tag over `encode(ad, nonce, ciphertext)` (the encoding
from the previous exercise is in the starter). Return the plaintext, or `None` if anything is wrong.
Verify before decrypting. A `ctr` function is provided.

```python starter
import hashlib, hmac

def encode(*fields):
    out = len(fields).to_bytes(8, "big")
    for f in fields:
        out += len(f).to_bytes(8, "big") + f
    return out

def ctr(key, nonce, m):                          # toy keystream: for learning only
    ks = b""
    i = 0
    while len(ks) < len(m):
        ks += hashlib.sha256(key + nonce + i.to_bytes(8, "big")).digest()
        i += 1
    return bytes(a ^ b for a, b in zip(m, ks))

def open_sealed(k_enc, k_mac, nonce, ad, sealed):
    pass
```

```python tests
import hashlib, hmac, secrets
ke, km = secrets.token_bytes(32), secrets.token_bytes(32)
n, ad, m = secrets.token_bytes(12), b"hdr", b"attack at dawn"
c = ctr(ke, n, m)
sealed = c + hmac.new(km, encode(ad, n, c), hashlib.sha256).digest()
assert open_sealed(ke, km, n, ad, sealed) == m
for i in range(len(sealed)):
    bad = bytearray(sealed); bad[i] ^= 0x80
    assert open_sealed(ke, km, n, ad, bytes(bad)) is None, f"flip at byte {i} not detected"
assert open_sealed(ke, km, n, b"hdR", sealed) is None
assert open_sealed(ke, km, n, ad, sealed[:31]) is None, "too short to hold a tag"
assert open_sealed(ke, km, n, ad, b"") is None
```

:::solution
```python
import hashlib, hmac

def encode(*fields):
    out = len(fields).to_bytes(8, "big")
    for f in fields:
        out += len(f).to_bytes(8, "big") + f
    return out

def ctr(key, nonce, m):
    ks = b""
    i = 0
    while len(ks) < len(m):
        ks += hashlib.sha256(key + nonce + i.to_bytes(8, "big")).digest()
        i += 1
    return bytes(a ^ b for a, b in zip(m, ks))

def open_sealed(k_enc, k_mac, nonce, ad, sealed):
    if len(sealed) < 32:
        return None
    c, tag = sealed[:-32], sealed[-32:]
    expected = hmac.new(k_mac, encode(ad, nonce, c), hashlib.sha256).digest()
    if not hmac.compare_digest(expected, tag):
        return None
    return ctr(k_enc, nonce, c)
```
The function never touches the plaintext of a forged ciphertext: every failure, whether a short
input, a changed header or a flipped bit in the ciphertext or the tag, takes the same path and
returns the same `None`. That uniformity is what makes the decryption oracle useless to an attacker.
:::
:::

:::exercise [hard] A chosen-ciphertext attack on unauthenticated CTR
The scheme `enc(m) = nonce + ctr(k, nonce, m)` is IND-CPA secure but not authenticated. Write
`cca_recover(challenge, dec_oracle)` that recovers the plaintext of `challenge` using `dec_oracle`,
which decrypts any ciphertext **except** `challenge` itself (for which it raises `ValueError`).

```python starter
def cca_recover(challenge, dec_oracle):
    pass
```

```python tests
import hashlib, secrets
def make():
    k = secrets.token_bytes(32)
    def ks(nonce, n):
        out = b""; i = 0
        while len(out) < n:
            out += hashlib.sha256(k + nonce + i.to_bytes(8, "big")).digest(); i += 1
        return out[:n]
    def enc(m):
        nonce = secrets.token_bytes(12)
        return nonce + bytes(a ^ b for a, b in zip(m, ks(nonce, len(m))))
    return enc, ks
for secret in [b"the launch code is 0000", b"x", b"a much longer secret message " * 3]:
    enc, ks = make()
    ch = enc(secret)
    queries = []
    def dec_oracle(c):
        if c == ch:
            raise ValueError("cannot decrypt the challenge")
        queries.append(c)
        return bytes(a ^ b for a, b in zip(c[12:], ks(c[:12], len(c) - 12)))
    assert cca_recover(ch, dec_oracle) == secret
    assert len(queries) <= 2, "one query is enough"
```

:::hint
Flip one bit in the ciphertext part (not the 12-byte nonce), ask the oracle to decrypt the result,
then flip the same bit of the answer back.
:::

:::solution
```python
def cca_recover(challenge, dec_oracle):
    modified = bytearray(challenge)
    modified[-1] ^= 0x01                  # last byte is ciphertext, not nonce
    answer = bytearray(dec_oracle(bytes(modified)))
    answer[-1] ^= 0x01
    return bytes(answer)
```
CTR decryption is $m = c \oplus \text{keystream}$, so flipping bit $i$ of $c$ flips bit $i$ of $m$.
The modified ciphertext is a legal query because it differs from the challenge, and the oracle
returns the challenge plaintext with one bit flipped. With an AEAD scheme the modified ciphertext
would fail verification and the oracle would return only "invalid", which is exactly the content of
the Bellare–Namprempre theorem.
:::
:::

:::exercise [hard] Forge after a nonce reuse
A server tags messages of exactly one block with the polynomial MAC $t = (m r + s_n) \bmod p$,
$p = 2^{61} - 1$, where $r$ is fixed per key and $s_n$ depends on the nonce $n$. You saw three tagged
messages: two under the **same** nonce $n_1$ and one under a different nonce $n_2$. Write
`forge(obs, new_m)` where `obs` is a list of `(nonce, m, t)` triples (in any order), returning a pair
`(nonce, tag)` whose tag is valid for `new_m` under the nonce $n_2$, the one that was **not** reused.

```python starter
P = 2**61 - 1

def forge(obs, new_m):
    pass
```

```python tests
import secrets
P = 2**61 - 1
for _ in range(20):
    r = secrets.randbelow(P)
    s = {b"n1": secrets.randbelow(P), b"n2": secrets.randbelow(P)}
    tag = lambda n, m: (m * r + s[n]) % P
    ms = [secrets.randbelow(P) for _ in range(3)]
    while ms[0] == ms[1]:
        ms[1] = secrets.randbelow(P)
    obs = [(b"n1", ms[0], tag(b"n1", ms[0])), (b"n2", ms[2], tag(b"n2", ms[2])), (b"n1", ms[1], tag(b"n1", ms[1]))]
    secrets.SystemRandom().shuffle(obs)
    new_m = secrets.randbelow(P)
    n, t = forge(obs, new_m)
    assert n == b"n2" and t == tag(b"n2", new_m)
```

:::hint
Group the observations by nonce. The repeated nonce gives $r$ as in the worked example. Then the
single observation under the other nonce gives that nonce's mask: $s_{n_2} = t - m r$.
:::

:::solution
```python
P = 2**61 - 1

def forge(obs, new_m):
    by_nonce = {}
    for n, m, t in obs:
        by_nonce.setdefault(n, []).append((m, t))
    reused = next(n for n, v in by_nonce.items() if len(v) >= 2)
    other = next(n for n in by_nonce if n != reused)
    (m1, t1), (m2, t2) = by_nonce[reused][:2]
    r = (t1 - t2) * pow(m1 - m2, -1, P) % P
    m3, t3 = by_nonce[other][0]
    s_other = (t3 - m3 * r) % P
    return other, (new_m * r + s_other) % P
```
The reused nonce leaks the per-key point $r$. Since $r$ is shared by all nonces, every other observed
tag now reveals its own nonce's mask, so the attacker can forge under nonces that were used
correctly. This is why one nonce reuse with AES-GCM compromises authentication for the whole key,
not just for the two messages involved.
:::
:::

:::summary
- Active attackers turn every receiver reaction into a **decryption oracle**; **IND-CCA** captures this, and malleable modes such as CTR and CBC fail it.
- **Authenticated encryption** = IND-CPA + **ciphertext integrity**; by Bellare–Namprempre it implies IND-CCA.
- **Encrypt-then-MAC** with independent keys is generically secure; MAC-then-encrypt (padding oracles) and encrypt-and-MAC (leaks equality) are not.
- MAC everything the receiver uses (nonce, ciphertext, **associated data**) with an unambiguous encoding; verify first, in constant time, and fail uniformly.
- **AES-GCM** and **ChaCha20-Poly1305** are the standard AEAD schemes; their **Carter–Wegman** MACs make nonce reuse catastrophic, leaking both plaintext XORs and the MAC key.
- Use a vetted AEAD library with a nonce counter or random 96-bit nonces; all toy constructions here are for learning only.
:::
