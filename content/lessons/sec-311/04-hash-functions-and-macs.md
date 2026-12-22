---
title: "Hash functions and MACs"
minutes: 100
objectives:
  - "Define preimage, second-preimage and collision resistance, and use SHA-256 and SHA-3 through hashlib"
  - "Derive the birthday bound and find collisions in truncated hashes"
  - "Explain the Merkle–Damgård construction and carry out a length-extension attack on a secret-prefix MAC"
  - "Define MAC security (existential unforgeability) and use HMAC correctly, with constant-time verification"
  - "Build and verify Merkle-tree inclusion proofs"
---

In 2012 security researchers found a piece of espionage malware that had spread through computers
in the Middle East by posing as an ordinary operating-system update. Updates are digitally signed,
and the malware carried a valid-looking signature. Its authors had not stolen a signing key.
Instead they had computed two different certificates with the same MD5 hash, got the harmless
one signed by a certificate authority that still used MD5, and copied the signature onto the
malicious one. A signature on a hash is only as strong as the hash. This lesson defines what we
need from hash functions, shows the generic attacks every hash faces, and builds message
authentication codes (MACs), the tool that gives the integrity that lessons 2 and 3 showed
encryption lacks.

## What a cryptographic hash function promises

A **hash function** maps inputs of any length to a fixed-length **digest**:
$H : \{0,1\}^\ast \to \{0,1\}^n$. Because there are infinitely many inputs and only $2^n$
digests, many inputs share each digest; a **collision** is a pair $x \ne x'$ with $H(x) = H(x')$.
Collisions exist; the point is that nobody can *find* one.

:::definition Security properties of a hash function
* **Preimage resistance** (one-wayness): given a digest $y = H(x)$ for a random $x$, it is
  infeasible to find any $x'$ with $H(x') = y$.
* **Second-preimage resistance**: given $x$, it is infeasible to find $x' \ne x$ with
  $H(x') = H(x)$.
* **Collision resistance**: it is infeasible to find *any* pair $x \ne x'$ with $H(x) = H(x')$.
:::

Collision resistance implies second-preimage resistance: an algorithm that finds second preimages
finds collisions (pick any $x$, find its second preimage). The reverse fails, and collision
resistance is the hardest property to achieve, as the attack counts below show.

Python's `hashlib` provides the standard functions. **SHA-256** (from the SHA-2 family, 2001) and
**SHA-3** (2015, a completely different design) are the safe defaults; **BLAKE2** is a fast
modern alternative. **MD5** and **SHA-1** are broken: practical collisions are known (for MD5
since 2004, for SHA-1 since 2017), so they must never be used where collisions matter.

```python run
import hashlib

for data in [b"hello", b"hello!", b"Hello"]:
    print(f"{data!r:9} SHA-256 {hashlib.sha256(data).hexdigest()[:32]}...")
print()
print("SHA3-256:", hashlib.sha3_256(b"hello").hexdigest())
print("BLAKE2b :", hashlib.blake2b(b"hello", digest_size=32).hexdigest())

# Hashing a long input in pieces gives the same digest as hashing it at once
h = hashlib.sha256()
for chunk in [b"The quick brown fox ", b"jumps over ", b"the lazy dog"]:
    h.update(chunk)
print(h.hexdigest() == hashlib.sha256(b"The quick brown fox jumps over the lazy dog").hexdigest())
```

One changed character changes the digest completely: the avalanche effect again. Digests serve as
**fingerprints**: to check that a downloaded file is intact you compare its SHA-256 digest with a
published one. (That protects against accidents, or against an attacker who can change the file but
not the published digest. Against an attacker who can change both, you need a MAC or a signature.)

## Generic attacks and the birthday bound

Some attacks work on *every* hash function, treating it as a black box; their cost sets the digest
length we need. For a preimage, the attacker tries inputs until one hits the target. Each try
succeeds with probability $2^{-n}$, so about $2^n$ tries are needed.

Collisions are much cheaper, because the attacker wins when *any two* of their tries collide. This
is the **birthday paradox**: in a room of 23 people, two probably share a birthday, although 23 is
far less than 365.

:::theorem The birthday bound
Draw $q$ values independently and uniformly from a set of size $N$. The probability that all are
distinct is

$$
\prod_{i=1}^{q-1}\Bigl(1 - \frac{i}{N}\Bigr) \le e^{-q(q-1)/(2N)} .
$$

So a collision occurs with probability at least $1 - e^{-q(q-1)/(2N)}$, which is about $1/2$ when
$q \approx 1.18\sqrt{N}$.
:::

:::proof
The values are all distinct exactly when, for each $i = 1, \dots, q-1$, value $i+1$ avoids the $i$
values before it. Given that the first $i$ are distinct, this has probability $1 - i/N$, and
multiplying the conditional probabilities gives the product. Using $1 - x \le e^{-x}$ for all real
$x$,

$$
\prod_{i=1}^{q-1}\Bigl(1 - \frac{i}{N}\Bigr) \le \exp\Bigl(-\sum_{i=1}^{q-1} \frac{i}{N}\Bigr) = e^{-q(q-1)/(2N)} .
$$

Setting $e^{-q^2/(2N)} = 1/2$ gives $q = \sqrt{2 \ln 2 \cdot N} \approx 1.18\sqrt{N}$. $\blacksquare$
:::

For an $n$-bit hash, $N = 2^n$, so collisions take about $2^{n/2}$ evaluations. That is why
SHA-256 has 256 bits: its **collision security level** is $2^{128}$. A 128-bit hash such as MD5
offers at most $2^{64}$ even if perfect, which is within reach today. Let us find collisions in
SHA-256 cut down to 32 bits; the bound predicts about $1.18 \times 2^{16} \approx 77{,}000$ tries.

```python run
import hashlib

def h32(data):
    return hashlib.sha256(data).digest()[:4]          # SHA-256 truncated to 32 bits

def find_collision(prefix=b"msg-"):
    seen = {}
    i = 0
    while True:
        x = prefix + str(i).encode()
        d = h32(x)
        if d in seen:
            return seen[d], x, i + 1
        seen[d] = x
        i += 1

a, b, tries = find_collision()
print(a, b, "collide after", tries, "tries")
print(h32(a).hex(), h32(b).hex())
```

This run needs about 115,000 tries: the number of tries is itself random, and values between half
and twice the prediction are common. The attack stores every digest in a dictionary, so it needs memory as well as time. Pollard's
**rho method** finds collisions with the same time and almost no memory, by iterating
$x \mapsto H(x)$ until the sequence cycles (a nice project stretch goal).

## Inside a hash: Merkle–Damgård and length extension

How do you hash inputs of any length? MD5, SHA-1 and SHA-2 all use the **Merkle–Damgård
construction**. Start from a fixed **initial value** $h_0$ and a **compression function**
$f : \{0,1\}^n \times \{0,1\}^b \to \{0,1\}^n$ that squeezes an $n$-bit state and a $b$-bit message
block into a new state. Pad the message to whole blocks, **including its length**, then chain:

$$
h_i = f(h_{i-1}, M_i), \qquad H(M) = h_t .
$$

Merkle and Damgård proved (independently, 1989) that if $f$ is collision resistant, so is $H$:
a collision in $H$ can be traced back, block by block, to a collision in $f$. The length in the
padding is essential to that proof.

But the construction has a well-known side effect. The digest **is** the final internal state. Given
$H(M)$ and the length of $M$, anyone can continue the chain: compute
$H(M \,\|\, \mathrm{pad}(M) \,\|\, S)$ for any suffix $S$, without knowing $M$. This is a
**length-extension attack**. It does not break collision resistance, but it destroys a tempting
way to build a MAC.

:::example A length-extension forgery
**Problem.** A service authenticates requests with the tag $t = H(k \,\|\, m)$, where $k$ is a
16-byte secret and $H$ is a Merkle–Damgård hash. You see the request
`user=alice&amount=10` and its tag. Forge a valid tag for a request that ends in `&amount=1000000`.

**Plan.** We use a toy Merkle–Damgård hash (64-bit state, 8-byte blocks, our TOY64 cipher from
lesson 3 as a Davies–Meyer compression function $f(h, M) = E_M(h) \oplus h$). The forged message is
$m' = m \,\|\, \mathrm{pad} \,\|\, S$, where pad is the padding the hash appended to $k \,\|\, m$. Its
tag is obtained by starting the chain from $t$ and processing $S$ (plus the final padding for the
total length).

**Solution.**

```python run
import hashlib, secrets

def F(key, i, half):
    return hashlib.sha256(key + bytes([i]) + half).digest()[:4]
def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))
def E(key, block):
    L, R = block[:4], block[4:]
    for i in range(8):
        L, R = R, xor(L, F(key, i, R))
    return L + R

IV = bytes.fromhex("0123456789abcdef")
def md_pad(n):                                   # padding for an n-byte message
    return b"\x80" + b"\x00" * ((-(n + 9)) % 8) + (8 * n).to_bytes(8, "big")
def compress(h, block):                          # Davies-Meyer: E_block(h) XOR h
    return xor(E(block, h), h)
def toy_hash(m, state=IV, already=0):
    data = m + md_pad(already + len(m))
    for i in range(0, len(data), 8):
        state = compress(state, data[i:i + 8])
    return state

SECRET = secrets.token_bytes(16)                 # the service's key
def tag(m):
    return toy_hash(SECRET + m)                  # secret-prefix MAC: INSECURE
def verify(m, t):
    return tag(m) == t

m = b"user=alice&amount=10"
t = tag(m)
print("seen:", m, t.hex())

# --- attacker: knows m, t and the key length 16, but not the key ---
glue = md_pad(16 + len(m))
suffix = b"&amount=1000000"
forged_m = m + glue + suffix
forged_t = toy_hash(suffix, state=t, already=16 + len(m) + len(glue))
print("forged:", forged_m)
print("valid?", verify(forged_m, forged_t))
```

1. The service hashed $k \,\|\, m$ followed by `glue` = md_pad(36); the final state was $t$.
2. Hashing $k \,\|\, m \,\|\, \text{glue} \,\|\, S$ passes through exactly the same state $t$ after the
   glue, then continues over $S$ and its own padding.
3. So we start from $t$, tell the padding function how many bytes came before (36 + glue), and
   hash $S$.

**Check.** The service accepts the forged request. Many web servers parse repeated parameters by
taking the last one, so `amount=1000000` wins, while the glue bytes in the middle look like junk.
Real SHA-256 and SHA-512 are vulnerable in exactly the same way (this attack hit a popular photo
site's API in 2009). SHA-3 and BLAKE2 are not, because their output is not their whole internal
state. But the right fix is not to pick a different hash; it is to use a proper MAC.
:::

## Message authentication codes

:::definition MAC and its security
A **message authentication code** is a pair of efficient algorithms: $\mathrm{Tag}(k, m)$ outputs a
**tag** $t$, and $\mathrm{Verify}(k, m, t)$ outputs accept or reject, with
$\mathrm{Verify}(k, m, \mathrm{Tag}(k, m))$ always accepting. It is **existentially unforgeable
under chosen-message attack** (EUF-CMA) if no efficient attacker, given tags on any messages of its
choice, can output a pair $(m^\ast, t^\ast)$ that verifies for a message $m^\ast$ it never asked
about, except with negligible probability.
:::

"Existential" means the attacker wins with *any* new message, even a meaningless one: we do not try
to guess what is harmful. The secret-prefix tag above fails this definition spectacularly.

The standard construction is **HMAC** (Bellare, Canetti and Krawczyk, 1996). For a hash with block
size $b$ bytes, pad the key with zeros to $b$ bytes (hashing it first if it is longer), and use two
fixed constants $\mathrm{ipad} = \texttt{0x36}^b$ and $\mathrm{opad} = \texttt{0x5c}^b$:

$$
\mathrm{HMAC}(k, m) = H\bigl((k \oplus \mathrm{opad}) \,\|\, H((k \oplus \mathrm{ipad}) \,\|\, m)\bigr).
$$

The outer hash call hides the inner state, which defeats length extension, and HMAC is provably a
secure MAC if the compression function behaves as a pseudorandom function. Python provides it in the
`hmac` module.

```python run
import hashlib, hmac, secrets

key = secrets.token_bytes(32)
msg = b"user=alice&amount=10"
t = hmac.new(key, msg, hashlib.sha256).digest()
print("tag:", t.hex())

# HMAC from the formula, to see there is no magic (SHA-256 has a 64-byte block)
k = key.ljust(64, b"\x00")
inner = hashlib.sha256(bytes(x ^ 0x36 for x in k) + msg).digest()
mine = hashlib.sha256(bytes(x ^ 0x5c for x in k) + inner).digest()
print("formula matches hmac module:", mine == t)

def verify(key, msg, tag):
    expected = hmac.new(key, msg, hashlib.sha256).digest()
    return hmac.compare_digest(expected, tag)       # constant-time comparison

print(verify(key, msg, t), verify(key, b"user=alice&amount=1000000", t))
```

Why `hmac.compare_digest` and not `==`? A byte-by-byte comparison that stops at the first difference
takes slightly longer when more leading bytes are right. An attacker who can time many verification
attempts can then guess a valid tag one byte at a time, in about $256 \times 32$ tries instead of
$2^{256}$. `compare_digest` takes the same time whatever the inputs. This is a **side channel**:
a leak through behaviour rather than output.

:::example Authenticating a webhook
**Problem.** A payment provider sends your server notifications ("webhooks") over the internet, each
with a header containing an HMAC-SHA256 tag of the body under a key you share. An attacker can also
send requests to your server. Write the receiving check, and show that it rejects tampering,
replays of a tag on a different body, and truncated tags.

**Plan.** Recompute the tag on the exact bytes received, compare in constant time, and reject
anything that does not verify before parsing the body at all.

**Solution.**

```python run
import hashlib, hmac, json, secrets

SHARED = secrets.token_bytes(32)              # set up once, out of band

def provider_send(event):
    body = json.dumps(event, sort_keys=True).encode()
    return body, hmac.new(SHARED, body, hashlib.sha256).hexdigest()

def receive(body: bytes, tag_hex: str):
    expected = hmac.new(SHARED, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, tag_hex):
        return "REJECTED"
    return "accepted: " + str(json.loads(body))

body, tag = provider_send({"order": 1042, "status": "paid", "amount": 25})
print(receive(body, tag))
print(receive(body.replace(b"25", b"95"), tag))                  # tampered body
other, other_tag = provider_send({"order": 7, "status": "refunded", "amount": 25})
print(receive(body, other_tag))                                   # tag from another message
print(receive(body, tag[:16]))                                    # truncated tag
```

1. The provider computes the tag over the exact bytes it sends.
2. The receiver recomputes over the exact bytes it received, before any parsing, so a body that
   parses the same but differs in bytes is still rejected.
3. Comparison is constant-time and lengths must match.

**Check.** Only the genuine pair is accepted. Note what HMAC alone does *not* stop: an attacker who
recorded a genuine (body, tag) pair can send it again later, and it will verify. Real webhook
schemes include a timestamp or a unique event identifier inside the authenticated body and reject
old or repeated ones. Integrity of a message is not the same as freshness; lesson 7 returns to this.
:::

:::aside Other MACs and other uses of hashes
**CBC-MAC** builds a MAC from a block cipher by CBC-encrypting with a zero IV and keeping only the
last block; it is secure only for messages of one fixed length (the project asks you to forge it for
variable lengths). **Poly1305** and **GMAC** are fast one-time MACs built from polynomial arithmetic,
used inside authenticated encryption (lesson 5). Hashes also give **commitments** (publish
$H(r \,\|\, x)$ now, reveal $r, x$ later), **Merkle trees** (one digest that commits to millions of
items, used in version control and certificate transparency logs; see the last exercise) and
password storage, which needs deliberately *slow* hashes such as PBKDF2, scrypt or Argon2 (sec-310).
:::

:::warning Common mistakes
1. **Using MD5 or SHA-1 where collisions matter.** Both have practical collisions. Use SHA-256,
   SHA-3 or BLAKE2.
2. **Building a MAC as $H(k \,\|\, m)$.** Merkle–Damgård hashes allow length extension. Use HMAC.
3. **Comparing tags with `==`.** Use `hmac.compare_digest` to avoid timing leaks.
4. **Confusing a hash with a MAC.** Anyone can compute a hash; a published checksum protects only if
   the attacker cannot change it. A MAC needs the key.
5. **Truncating tags too far or forgetting the birthday bound.** A 64-bit digest gives only
   $2^{32}$ collision resistance. Truncated MAC tags are fine for forgery resistance up to their
   length, but don't go below about 96 bits without a good reason.
6. **Forgetting replay.** A valid tag stays valid forever; include a timestamp, counter or nonce in
   the authenticated data when freshness matters.
7. **Rolling your own.** The toy hash here is for learning; use `hashlib` and `hmac` (or a vetted
   library's higher-level API) in real systems.
:::

:::quiz Quick check
- q: "Roughly how many SHA-256 evaluations does a generic collision search need?"
  options: ["2^256", "2^128", "2^64", "256"]
  answer: B
  solution: |
    1. A generic collision search succeeds after about the square root of the number of digests, by the birthday bound.
    2. sqrt(2^256) = 2^128 (B).
    3. 2^256 (A) is the cost of a generic preimage search; 2^64 (C) would be the collision cost of a 128-bit hash; 256 (D) confuses bits with work.
- q: "Which constructions are secure MACs when H is SHA-256 and k is a random secret key? Select all that apply."
  type: multi
  options: ["H(k || m)", "HMAC-SHA256(k, m)", "H(m)", "HMAC-SHA256(k, m) truncated to 128 bits"]
  answer: [B, D]
  solution: |
    1. A, H(k || m), falls to length extension because SHA-256 is Merkle-Damgard: from H(k || m) an attacker computes H(k || m || pad || S).
    2. B, HMAC, is the standard secure MAC.
    3. C uses no key, so anyone can compute a valid "tag".
    4. D: truncating HMAC to 128 bits leaves forgery probability about 2^-128 per try, still secure.
    5. So **B and D**.
- q: "Why must MAC verification use a constant-time comparison?"
  options: ["To make verification faster", "So that timing does not reveal how many leading bytes of a guessed tag are correct", "Because == does not work on bytes", "To prevent length-extension attacks"]
  answer: B
  solution: |
    1. An early-exit comparison takes longer the more leading bytes match.
    2. An attacker can measure that and build a valid tag byte by byte (B).
    3. A is wrong (it is not about speed), C is false (== works on bytes), D is a different problem solved by HMAC's structure.
- q: "In a group of q = 2^20 random 40-bit values, about how likely is a collision?"
  options: ["About 2^-20", "About 39%", "About 99.99%", "Exactly 50%"]
  answer: B
  solution: |
    1. N = 2^40, q = 2^20, so q^2 / (2N) = 2^40 / 2^41 = 1/2.
    2. Collision probability is about 1 - e^(-1/2), roughly 0.39 (B).
    3. A treats it like a single preimage attempt; C would need q several times larger; D would need q about 1.18 * 2^20.
:::

## Exercises

:::exercise [easy] Short fingerprints
Write `fingerprint(data)` that returns the first 16 hexadecimal characters of the SHA-256 digest of
the bytes `data`, in groups of four separated by colons, like `2cf2:4dba:5fb0:a30e`.

```python starter
import hashlib

def fingerprint(data):
    pass
```

```python tests
assert fingerprint(b"hello") == "2cf2:4dba:5fb0:a30e", fingerprint(b"hello")
assert fingerprint(b"") == "e3b0:c442:98fc:1c14"
assert len(fingerprint(b"x" * 1000)) == 19
```

:::solution
```python
import hashlib

def fingerprint(data):
    h = hashlib.sha256(data).hexdigest()[:16]
    return ":".join(h[i:i + 4] for i in range(0, 16, 4))
```
Short fingerprints are for humans comparing keys or files by eye. Sixty-four bits resists a
targeted second preimage ($2^{64}$ work) but not a birthday collision ($2^{32}$), so a short
fingerprint is safe only when the attacker must match a value someone else chose.
:::
:::

:::exercise [easy] Verify a tag safely
Write `check(key, msg, tag_hex)` returning `True` exactly when `tag_hex` is the hexadecimal
HMAC-SHA256 of `msg` under `key`. Use a constant-time comparison.

```python starter
import hashlib, hmac

def check(key, msg, tag_hex):
    pass
```

```python tests
import hashlib, hmac
k = b"k" * 32
t = hmac.new(k, b"pay 10", hashlib.sha256).hexdigest()
assert check(k, b"pay 10", t) is True
assert check(k, b"pay 100", t) is False
assert check(b"j" * 32, b"pay 10", t) is False
assert check(k, b"pay 10", t[:-1]) is False
assert check(k, b"pay 10", t.upper()) is False, "compare the exact hex string"
```

:::solution
```python
import hashlib, hmac

def check(key, msg, tag_hex):
    expected = hmac.new(key, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, tag_hex)
```
`compare_digest` returns `False` for different lengths too, so a truncated tag fails. Always
recompute the tag on exactly the bytes received and compare; never "decode" a tag.
:::
:::

:::exercise [medium] The exact birthday probability
Write `collision_probability(q, N)` returning the exact probability that $q$ values drawn uniformly
from $N$ possibilities contain a repeat. Then use it to answer: how many people are needed for a
shared birthday to be more likely than not ($N = 365$)?

```python starter
def collision_probability(q, N):
    pass
```

```python tests
assert collision_probability(0, 365) == 0 and collision_probability(1, 365) == 0
assert abs(collision_probability(2, 365) - 1 / 365) < 1e-12
assert abs(collision_probability(23, 365) - 0.5072972) < 1e-6
assert collision_probability(22, 365) < 0.5 < collision_probability(23, 365)
assert collision_probability(366, 365) == 1, "pigeonhole"
import math
q, N = 2**16, 2**32
assert abs(collision_probability(q, N) - (1 - math.exp(-q * (q - 1) / (2 * N)))) < 1e-4
```

:::hint
The probability that all are distinct is $\prod_{i=1}^{q-1} (1 - i/N)$. If $q > N$, the pigeonhole
principle (math-220) says a repeat is certain.
:::

:::solution
```python
def collision_probability(q, N):
    if q > N:
        return 1
    distinct = 1.0
    for i in range(1, q):
        distinct *= 1 - i / N
    return 1 - distinct
```
The answer for birthdays is 23. With $q = 2^{16}$ and $N = 2^{32}$ the exact value (about 0.39) matches
the exponential approximation to four decimal places; this is why "about $2^{n/2}$" is the rule of
thumb for $n$-bit digests.
:::
:::

:::exercise [medium] Find a collision in a truncated hash
Write `collide(bits)` returning two **different** byte strings whose SHA-256 digests agree in their
first `bits` bits (`bits` is a multiple of 4, at most 40). It should take about $2^{\text{bits}/2}$
hash evaluations.

```python starter
import hashlib

def collide(bits):
    pass
```

```python tests
import hashlib
for bits in [8, 16, 24, 32]:
    a, b = collide(bits)
    assert a != b
    ha, hb = hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest()
    assert ha[:bits // 4] == hb[:bits // 4], (bits, ha, hb)
```

:::hint
Keep a dictionary from truncated digest (the first `bits // 4` hex characters) to the input that
produced it. Hash `b"0"`, `b"1"`, `b"2"`, ... until a truncated digest is already in the dictionary.
:::

:::solution
```python
import hashlib

def collide(bits):
    seen = {}
    i = 0
    while True:
        x = str(i).encode()
        d = hashlib.sha256(x).hexdigest()[:bits // 4]
        if d in seen:
            return seen[d], x
        seen[d] = x
        i += 1
```
Each new input is compared against all earlier ones at once through the dictionary, which is
exactly the birthday situation: about $1.18 \times 2^{\text{bits}/2}$ tries, so 32 bits take
around 77,000 hashes and 40 bits about 1.2 million. Every extra 2 bits of digest doubles the work.
:::
:::

:::exercise [hard] Length extension in general
Using the toy Merkle–Damgård hash from the worked example (copied in the starter), write
`extend(tag, original, key_len, suffix)` returning `(forged_message, forged_tag)` such that
`forged_tag == toy_hash(key + forged_message)` for the unknown key of length `key_len`, where `tag
== toy_hash(key + original)` and `forged_message` ends with `suffix`.

```python starter
import hashlib

def F(key, i, half):
    return hashlib.sha256(key + bytes([i]) + half).digest()[:4]
def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))
def E(key, block):
    L, R = block[:4], block[4:]
    for i in range(8):
        L, R = R, xor(L, F(key, i, R))
    return L + R
IV = bytes.fromhex("0123456789abcdef")
def md_pad(n):
    return b"\x80" + b"\x00" * ((-(n + 9)) % 8) + (8 * n).to_bytes(8, "big")
def compress(h, block):
    return xor(E(block, h), h)
def toy_hash(m, state=IV, already=0):
    data = m + md_pad(already + len(m))
    for i in range(0, len(data), 8):
        state = compress(state, data[i:i + 8])
    return state

def extend(tag, original, key_len, suffix):
    pass
```

```python tests
import secrets
for key_len in [1, 7, 8, 16, 23]:
    key = secrets.token_bytes(key_len)
    for original in [b"", b"comment=hi", b"exactly16bytes!!"]:
        t = toy_hash(key + original)
        fm, ft = extend(t, original, key_len, b";admin=1")
        assert fm.startswith(original) and fm.endswith(b";admin=1")
        assert ft == toy_hash(key + fm), (key_len, original)
```

:::hint
The forged message is `original + md_pad(key_len + len(original)) + suffix`. To hash the suffix,
start from `state=tag` and pass `already` = the number of bytes the service hashed before the suffix
(key, original and glue).
:::

:::solution
```python
import hashlib

def F(key, i, half):
    return hashlib.sha256(key + bytes([i]) + half).digest()[:4]
def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))
def E(key, block):
    L, R = block[:4], block[4:]
    for i in range(8):
        L, R = R, xor(L, F(key, i, R))
    return L + R
IV = bytes.fromhex("0123456789abcdef")
def md_pad(n):
    return b"\x80" + b"\x00" * ((-(n + 9)) % 8) + (8 * n).to_bytes(8, "big")
def compress(h, block):
    return xor(E(block, h), h)
def toy_hash(m, state=IV, already=0):
    data = m + md_pad(already + len(m))
    for i in range(0, len(data), 8):
        state = compress(state, data[i:i + 8])
    return state

def extend(tag, original, key_len, suffix):
    glue = md_pad(key_len + len(original))
    forged = original + glue + suffix
    before = key_len + len(original) + len(glue)    # a multiple of 8
    return forged, toy_hash(suffix, state=tag, already=before)
```
After processing $k \,\|\, \text{original} \,\|\, \text{glue}$ the chain is in state `tag`, and
`before` is a whole number of blocks, so continuing over the suffix with the correct total length
in the final padding gives exactly the hash the service will compute. Only the key *length* is
needed; in practice an attacker simply tries every plausible length.
:::
:::

:::exercise [hard] Merkle-tree inclusion proofs
A **Merkle tree** commits to a list of items with one digest. Use these rules: the hash of a leaf
item $x$ is $\mathrm{SHA256}(\texttt{0x00} \,\|\, x)$; the hash of an internal node is
$\mathrm{SHA256}(\texttt{0x01} \,\|\, \text{left} \,\|\, \text{right})$; at each level, if the
number of nodes is odd, the last node is carried up unchanged. Write `merkle_root(items)`,
`merkle_proof(items, i)` (a list of `(sibling_hash, sibling_is_left)` pairs from the leaf upward,
skipping levels where node $i$ was carried up), and `verify(item, proof, root)`.

```python starter
import hashlib

def merkle_root(items):
    pass

def merkle_proof(items, i):
    pass

def verify(item, proof, root):
    pass
```

```python tests
import hashlib
items = [f"tx{i}".encode() for i in range(11)]
root = merkle_root(items)
assert merkle_root([b"a"]) == hashlib.sha256(b"\x00a").digest()
la, lb = hashlib.sha256(b"\x00a").digest(), hashlib.sha256(b"\x00b").digest()
assert merkle_root([b"a", b"b"]) == hashlib.sha256(b"\x01" + la + lb).digest()
for i, x in enumerate(items):
    p = merkle_proof(items, i)
    assert verify(x, p, root), i
    assert len(p) <= 4, "11 leaves need at most 4 levels"
    assert not verify(b"tx99", p, root), "a different item must fail"
assert not verify(items[0], merkle_proof(items, 1), root), "wrong proof must fail"
```

:::hint
Build the levels bottom-up as lists of hashes. For the proof, at each level the sibling of index
$i$ is $i \oplus 1$ (that is `i ^ 1`) if it exists; record it and whether it is on the left
(`i` odd), then move up with `i //= 2`. Verification starts from the leaf hash and combines with
each sibling on the recorded side.
:::

:::solution
```python
import hashlib

def _leaf(x):
    return hashlib.sha256(b"\x00" + x).digest()

def _node(l, r):
    return hashlib.sha256(b"\x01" + l + r).digest()

def _levels(items):
    level = [_leaf(x) for x in items]
    levels = [level]
    while len(level) > 1:
        nxt = [_node(level[j], level[j + 1]) for j in range(0, len(level) - 1, 2)]
        if len(level) % 2:
            nxt.append(level[-1])          # carry the odd node up
        level = nxt
        levels.append(level)
    return levels

def merkle_root(items):
    return _levels(items)[-1][0]

def merkle_proof(items, i):
    proof = []
    for level in _levels(items)[:-1]:
        sib = i ^ 1
        if sib < len(level):
            proof.append((level[sib], sib < i))
        i //= 2
    return proof

def verify(item, proof, root):
    h = _leaf(item)
    for sib, sib_is_left in proof:
        h = _node(sib, h) if sib_is_left else _node(h, sib)
    return h == root
```
A proof has one hash per level, so it has $O(\log n)$ hashes: about 20 for a million items. Forging
a proof for an item not in the tree would require a collision or second preimage in SHA-256. The
different prefixes `0x00` and `0x01` stop an attacker from presenting an internal node as if it were
a leaf (a real bug in early designs that duplicated odd nodes instead).
:::
:::

:::summary
- A **hash function** maps any input to an $n$-bit digest; we need **preimage**, **second-preimage** and **collision** resistance. Use SHA-256, SHA-3 or BLAKE2; MD5 and SHA-1 are broken.
- The **birthday bound**: collisions appear after about $1.18 \sqrt{N}$ random tries, so an $n$-bit hash offers at most $2^{n/2}$ collision security.
- **Merkle–Damgård** hashes chain a compression function and include the length in the padding; their digest is the internal state, enabling **length extension**, so $H(k \,\|\, m)$ is not a MAC.
- A **MAC** is secure (EUF-CMA) if no new message gets a valid tag even after chosen-message queries. Use **HMAC** and verify with `hmac.compare_digest`.
- MACs give integrity, not freshness: include timestamps or counters to stop replays.
- **Merkle trees** commit to many items with one digest and $O(\log n)$-size proofs. Toy hashes here are for learning; real systems use vetted libraries.
:::
