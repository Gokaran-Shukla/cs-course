---
title: "Authentication and passwords"
minutes: 85
objectives:
  - "Distinguish identification, authentication and authorisation, and the three kinds of authentication factor"
  - "Explain why passwords must be stored with a unique salt and a deliberately slow hash, and implement salted PBKDF2 storage and verification"
  - "Estimate an attacker's cracking speed, and design defences against online guessing and credential stuffing"
  - "Implement one-time codes (HOTP and TOTP), explain why they are phishable, and describe what passkeys add"
  - "Manage sessions safely after login, and avoid timing leaks in comparisons"
---

In 2012 a large professional networking site lost its password database, and millions of
password hashes appeared on a public forum. The site had stored each password as a plain,
unsalted SHA-1 hash. Within days, most of the hashes had been reversed into the original
passwords, and those passwords were then tried against people's email and banking accounts.
The hashing had not been *broken*; SHA-1 did exactly what it was designed to do, which was to
be fast. That was the problem. This lesson explains how to store passwords so that a stolen
database is close to useless, how to stop attackers guessing at the login page, and how
second factors and passkeys change the picture. You will implement the core pieces yourself,
with Python's `hashlib`, `hmac` and `secrets` modules.

## Who are you, and how do you prove it?

Three words are often confused:

* **Identification**: claiming an identity ("I am alice").
* **Authentication**: proving the claim ("...and here is alice's password").
* **Authorisation**: deciding what the proven identity may do ("alice may edit marks for
  course CS101"). Lesson 6 is about this.

Authentication evidence comes in three kinds of **factor**:

| Factor | Examples | Typical weakness |
|---|---|---|
| Something you **know** | password, PIN | guessed, reused, phished, leaked |
| Something you **have** | phone app generating codes, security key, smart card | lost or stolen; codes can be relayed |
| Something you **are** | fingerprint, face | cannot be changed if copied; usually only unlocks a local device |

**Multi-factor authentication (MFA)** combines factors of *different* kinds, so stealing one
is not enough. Two passwords are still one factor.

A server that checks passwords must store *something* to check them against. It must never
store the passwords themselves, because databases leak: through SQL injection (lesson 4),
stolen backups, careless logging, or insiders. And because people reuse passwords, a leak from
your site becomes an attack on every other site your users use. The goal of password storage
is therefore: **even with a full copy of the database, the attacker should learn as few
passwords as possible, as slowly as possible.**

## Hashing, and why fast hashing fails

A **cryptographic hash function** such as SHA-256 maps any input to a fixed-size **digest**
(32 bytes for SHA-256). It is **one-way** (from the digest you cannot compute the input except
by guessing inputs and hashing them) and **collision-resistant** (you cannot find two inputs
with the same digest). The cryptography module (sec-311) treats these properties properly.

Storing `sha256(password)` instead of the password looks like it solves the problem: the
server can check a login by hashing what the user typed, and the stored value cannot be
reversed. But "cannot be reversed" only means "must be guessed", and guessing is exactly what
attackers do. People choose passwords from a small, predictable set (dictionary words, names,
keyboard patterns, previously leaked passwords), and SHA-256 is *fast*: a single modern
graphics card computes on the order of ten billion SHA-256 hashes per second. Here is a
**dictionary attack** on a small, made-up leak:

```python run
import hashlib

def sha256_hex(s):
    return hashlib.sha256(s.encode()).hexdigest()

# A leaked table of unsalted hashes (built here from made-up users and passwords).
real = {"alice": "sunshine", "bob": "Tr0ub4dor&3", "carol": "letmein",
        "dave": "sunshine", "erin": "correct horse battery staple"}
leak = {user: sha256_hex(pw) for user, pw in real.items()}

# The attacker's wordlist: common passwords and simple variations.
words = ["123456", "password", "letmein", "sunshine", "qwerty", "dragon", "monkey"]
guesses = words + [w.capitalize() for w in words] + [w + "1" for w in words]

lookup = {sha256_hex(g): g for g in guesses}          # hash every guess ONCE
for user, h in leak.items():
    print(f"{user:<6} {lookup.get(h, '(not cracked)')}")

print("\nusers sharing a hash:",
      [u for u in leak if list(leak.values()).count(leak[u]) > 1])
```

Two weaknesses are visible:

1. **Precomputation.** The attacker hashed each guess *once* and then looked up every user.
   With billions of guesses, that table can be built before any leak happens, and reused
   against every leak (huge versions, compressed with a clever time-memory trade-off, are
   called **rainbow tables**).
2. **Identical passwords give identical hashes.** Alice and Dave both chose `sunshine`, and
   the leak shows it even before cracking.

## Salt: one random value per password

A **salt** is a random value, different for every stored password, that is hashed together
with it: store `(salt, H(salt + password))`. The salt is not secret; it sits in the database
next to the hash. Its job is to make every password's hash *unique*:

* the same password with different salts gives different hashes, so shared passwords no
  longer show, and
* a precomputed table is useless: the attacker must redo the work for *each salt*, that is,
  for each user separately.

Salts should be generated with a **cryptographically secure random number generator** (in
Python, the `secrets` module, not `random`) and be at least 16 bytes long.

```python run
import hashlib, secrets

def salted_hash(password, salt):
    return hashlib.sha256(salt + password.encode()).hexdigest()

for user in ["alice", "dave"]:
    salt = secrets.token_bytes(16)
    print(f"{user:<6} salt={salt.hex()[:16]}...  hash={salted_hash('sunshine', salt)[:24]}...")
```

Salting multiplies the attacker's work by the number of users. But for *one* targeted user,
the attacker can still try ten billion guesses per second against that user's salt. The second
half of the defence is to make each guess expensive.

## Slow hashes: PBKDF2, bcrypt, scrypt and Argon2

A **password hashing function** (or **key-derivation function**) is deliberately slow, with a
tunable **work factor**. If checking one password costs the server 50 milliseconds, users do
not notice, but an attacker's guessing rate falls by a factor of millions. The main choices:

| Function | Year | Idea | Notes |
|---|---|---|---|
| **PBKDF2** | 2000 | apply HMAC thousands of times in a chain | in every standard library; but cheap to run on GPUs |
| **bcrypt** | 1999 | an expensive key schedule from the Blowfish cipher | widely used; 72-byte input limit |
| **scrypt** | 2009 | needs a lot of **memory** as well as time | memory is costly to parallelise on GPUs and custom chips |
| **Argon2id** | 2015 | memory-hard, tunable time, memory and parallelism | winner of the Password Hashing Competition; the usual recommendation for new systems |

The OWASP Password Storage Cheat Sheet currently recommends Argon2id, or PBKDF2-HMAC-SHA256
with hundreds of thousands of iterations where only PBKDF2 is available.

**PBKDF2** (Password-Based Key Derivation Function 2, defined in RFC 8018) is simple enough to
write yourself, which makes it a good way to see what "slow" means. It uses **HMAC**, a keyed
hash built from two nested SHA-256 calls (in sec-311 you will see why it is built that way).
For each 32-byte output block it computes

$$
U_1 = \mathrm{HMAC}(P, S \,\|\, \text{block number}), \quad
U_j = \mathrm{HMAC}(P, U_{j-1}), \quad
T = U_1 \oplus U_2 \oplus \cdots \oplus U_c ,
$$

where $P$ is the password, $S$ the salt and $c$ the iteration count. Every iteration depends on
the previous one, so the work cannot be skipped or parallelised within one guess.

```python run
import hashlib, time

def pbkdf2_sha256(password, salt, iterations, dklen=32):
    """PBKDF2-HMAC-SHA256 in pure Python (RFC 8018)."""
    key = password if len(password) <= 64 else hashlib.sha256(password).digest()
    key = key.ljust(64, b"\0")
    inner = hashlib.sha256(bytes(k ^ 0x36 for k in key))   # HMAC's inner and outer keys,
    outer = hashlib.sha256(bytes(k ^ 0x5C for k in key))   # hashed once and then copied

    def prf(msg):
        i = inner.copy(); i.update(msg)
        o = outer.copy(); o.update(i.digest())
        return o.digest()

    out, block = b"", 1
    while len(out) < dklen:
        u = prf(salt + block.to_bytes(4, "big"))
        t = int.from_bytes(u, "big")
        for _ in range(iterations - 1):
            u = prf(u)
            t ^= int.from_bytes(u, "big")
        out += t.to_bytes(32, "big")
        block += 1
    return out[:dklen]

salt = b"0123456789abcdef"
mine = pbkdf2_sha256(b"sunshine", salt, 1000)
if hasattr(hashlib, "pbkdf2_hmac"):                       # cross-check with the library
    print("matches hashlib.pbkdf2_hmac:", mine == hashlib.pbkdf2_hmac("sha256", b"sunshine", salt, 1000))

for iterations in (1, 1_000, 20_000):
    start = time.perf_counter()
    pbkdf2_sha256(b"sunshine", salt, iterations)
    ms = (time.perf_counter() - start) * 1000
    print(f"{iterations:>6} iterations: {ms:8.2f} ms per guess")
```

In real code you call the library: `hashlib.pbkdf2_hmac("sha256", password, salt, 600_000)`
in Python, or an Argon2 library. The pure-Python version above is about the same algorithm,
just slower, which here is a feature: you can *feel* the iterations.

:::example How much does the slow hash buy?
**Problem.** An attacker has a leaked database of 1 million users and a GPU that computes
$10^{10}$ SHA-256 hashes per second. Each user's password is drawn from a list of the
$10^8$ most popular passwords. How long does it take to try the whole list against all users
(a) with unsalted SHA-256, (b) with salted SHA-256, (c) with salted PBKDF2-HMAC-SHA256 at
600,000 iterations (each iteration costs 2 SHA-256 computations)?

**Plan.** Count hash computations, divide by the rate.

**Solution.**

```python run
rate = 1e10                    # SHA-256 per second
guesses = 1e8                  # candidate passwords
users = 1e6

unsalted = guesses                              # one table serves every user
salted = guesses * users                        # per-user work
pbkdf2 = guesses * users * 600_000 * 2          # and each guess costs 1.2 million hashes

year = 365 * 24 * 3600
for name, work in [("unsalted SHA-256", unsalted), ("salted SHA-256", salted),
                   ("salted PBKDF2, 600k", pbkdf2)]:
    secs = work / rate
    print(f"{name:<22} {secs:12.3g} s  = {secs / year:10.3g} years")

print(f"per user, PBKDF2: {guesses * 600_000 * 2 / rate / 3600:.1f} hours")
```

1. Unsalted: $10^8$ hashes, 0.01 seconds, for *every* user at once.
2. Salted: $10^{14}$ hashes, about 2.8 hours. Salt alone helps against mass cracking, but
   not much.
3. Salted PBKDF2: $1.2 \times 10^{20}$ hashes, about 380 years for everyone; or about 3.3
   hours per targeted user to exhaust the list.

**Check.** Even with the slow hash, one targeted user with a popular password falls in hours.
Slow hashing buys time and protects the many; it cannot save a password that is on the
attacker's list. That is why the next section is about *which* passwords to allow.
:::

### Storing and upgrading

Store the algorithm and parameters with each hash, so that you can raise the work factor later
without breaking old accounts. A common format is a single string:

```text
pbkdf2_sha256$600000$9f2c1a7e5b3d48c0a1e2f3d4c5b6a798$5e0f...c41b
  algorithm   iterations      salt (hex)                  hash (hex)
```

On each successful login the server knows the plaintext for a moment, so it can check whether
the stored parameters are below today's standard and, if so, re-hash and save. You will write
`hash_password` and `verify_password` in the exercises.

## Comparing secrets without leaking them

When verifying, the server compares the computed hash with the stored one. A natural
comparison stops at the first byte that differs. That makes the comparison take slightly longer
when more leading bytes match, and timing differences of even a few nanoseconds can be measured
statistically over a network. For a password hash this leaks little (the attacker would need
to find inputs whose *hashes* match a prefix), but for secrets compared directly, such as API
tokens, CSRF tokens (lesson 4) or MAC tags, it is a classic **timing side channel**. Here is a
model in which "time" is the number of characters compared:

```python run
import string

SECRET = "k7q2"
ALPHABET = string.ascii_lowercase + string.digits

def leaky_equals(a, b):
    steps = 0
    for x, y in zip(a, b):
        steps += 1
        if x != y:
            return False, steps
    return len(a) == len(b), steps

# An attacker who can only observe (result, time) recovers the token one character at a time.
known = ""
for position in range(len(SECRET)):
    pad = "_" * (len(SECRET) - position - 1)
    # pick the character that made the comparison run longest (or succeed, at the end)
    best = max(ALPHABET, key=lambda c: leaky_equals(known + c + pad, SECRET)[::-1])
    known += best
    print("learned so far:", known)
print("correct?", leaky_equals(known, SECRET)[0],
      "after at most", len(SECRET) * len(ALPHABET), "queries instead of", len(ALPHABET) ** 4)
```

The defence is a **constant-time comparison** that always examines every byte, such as Python's
`hmac.compare_digest` or `secrets.compare_digest`. You will write one in the exercises.

## Online attacks, password policy and sessions

A stolen database allows **offline** guessing, limited only by the attacker's hardware.
Without the database, an attacker can still guess **online**, through the login page. Three
variants:

* **Brute force** against one account: many passwords, one user.
* **Password spraying**: a few very common passwords, many users (it avoids per-account
  lockouts).
* **Credential stuffing**: replaying username and password pairs leaked from *other* sites,
  betting on reuse. It is the most successful of the three.

Defences: **rate limiting** (slow down repeated failures per account and per source address,
with growing delays); **temporary lockout** (but beware: if three wrong passwords lock an
account, anyone can lock anyone out, which is a denial of service); checking new passwords
against lists of **known-breached passwords**; detecting unusual logins; and, most effective,
**MFA**.

Password rules have also changed. NIST's *Digital Identity Guidelines* (Special Publication
800-63B), the most influential public guidance, recommend:

* a minimum length (at least 8 characters, and longer when the password is the only factor;
  the latest revision asks for 15) and allowing long passwords (at least 64 characters),
  including spaces and any characters;
* rejecting passwords found in breach lists or dictionaries;
* **not** imposing composition rules ("one capital, one digit, one symbol"), which produce
  `Password1!`, and **not** forcing periodic changes, which produce `Summer2026!` followed by
  `Autumn2026!`; change passwords when there is evidence of compromise;
* allowing paste, so password managers work.

The reason is entropy. A password chosen **uniformly at random** from an alphabet of $N$
symbols with length $L$ has $L \log_2 N$ bits of **entropy**, and an attacker needs about half
of $2^{L \log_2 N}$ guesses on average. Human-chosen passwords have far less entropy than their
length suggests, because humans do not choose uniformly. A random four-word passphrase from a
7,776-word list (the "diceware" method) has $4 \log_2 7776 \approx 51.7$ bits: easier to
remember than `x7#Qp!2m` (8 symbols from about 94, $\approx 52.4$ bits), and about as strong.

### After login: sessions

HTTP is stateless (net-250), so after a successful login the server issues a **session
identifier**: a long random token, stored server-side and sent to the browser in a cookie.
Every later request carries it. The session token is now as powerful as the password, so:

* generate it with `secrets.token_urlsafe(32)` (256 bits), never from a counter, time or user id;
* send it only in a cookie marked `Secure` (HTTPS only), `HttpOnly` (no JavaScript access,
  lesson 4) and `SameSite=Lax` or `Strict` (CSRF, lesson 4);
* issue a **new** identifier at login (otherwise an attacker who planted a known session id in
  the victim's browser before login inherits the logged-in session: **session fixation**);
* expire sessions after inactivity and on logout, server-side, not just by deleting the cookie.

## Second factors: one-time codes, and why passkeys are better

The most common second factor is a **time-based one-time password (TOTP)**, the six-digit code
in an authenticator app. The server and the app share a secret key $K$ (exchanged once,
usually by scanning a QR code). Both compute

$$
\text{counter} = \left\lfloor \frac{\text{Unix time}}{30} \right\rfloor, \qquad
\text{code} = \text{Truncate}\big(\mathrm{HMAC\text{-}SHA1}(K, \text{counter})\big) \bmod 10^6 .
$$

The counter-based version, **HOTP** (RFC 4226), is the same with a counter that increments on
each use; TOTP (RFC 6238) simply uses time as the counter. "Truncate" picks 4 bytes of the HMAC
at an offset given by the last byte's low 4 bits, and clears the top bit.

:::example Implementing and checking TOTP
**Problem.** Implement HOTP and TOTP and check them against the published test vectors:
with the ASCII key `12345678901234567890`, HOTP with counter 0 gives `755224` (RFC 4226), and
8-digit TOTP at Unix time 59 gives `94287082` (RFC 6238).

**Plan.** Follow the definition: HMAC-SHA1 of the 8-byte big-endian counter, dynamic
truncation, modulo $10^{\text{digits}}$, zero-padded.

**Solution.**

```python run
import hmac, hashlib

def hotp(key, counter, digits=6):
    mac = hmac.new(key, counter.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F                                   # low 4 bits of the last byte
    code = int.from_bytes(mac[offset:offset + 4], "big") & 0x7FFFFFFF
    return str(code % 10 ** digits).zfill(digits)

def totp(key, unix_time, step=30, digits=6):
    return hotp(key, unix_time // step, digits)

key = b"12345678901234567890"
print("HOTP(0)     =", hotp(key, 0), " expected 755224")
print("TOTP(t=59)  =", totp(key, 59, digits=8), " expected 94287082")
print("codes for t = 0, 29, 30:", totp(key, 0), totp(key, 29), totp(key, 30))
```

1. `hmac.new(key, counter, sha1)` gives a 20-byte MAC.
2. The last byte's low nibble chooses where to read 4 bytes; masking with `0x7FFFFFFF` avoids
   sign problems in other languages.
3. Reducing modulo $10^6$ and padding with zeros gives the code.

**Check.** Both test vectors match. Times 0 and 29 fall in the same 30-second step and give
the same code; time 30 starts a new step. A real server accepts the current step and usually
one step either side, to tolerate clock drift, and refuses a code that has already been used.
:::

TOTP stops credential stuffing and password guessing cold, because a leaked password alone
no longer works. But it does **not** stop **phishing**: a fake login page can ask for the code
too, and relay it to the real site within its 30-second window. (Recall lesson 1's attack
tree, where this relay was the remaining cheap branch.)

**Passkeys** (the **WebAuthn** and **FIDO2** standards) close that gap. The user's device holds
a private key per site, and the site stores only the matching public key, so a database leak
reveals nothing usable. To log in, the site sends a random **challenge**; the device signs it,
together with the **origin** the browser is actually talking to. A look-alike phishing site
has a different origin, so the signature it relays is useless to the real site. The device
typically unlocks the key with a fingerprint or PIN, which never leaves the device. Public-key
signatures are explained in the cryptography module.

:::warning Common mistakes
1. **Fast or unsalted hashes.** `md5(password)`, `sha256(password)` and even
   `sha256(salt + password)` are all far too fast. Use Argon2id, scrypt, bcrypt or PBKDF2 with
   a high work factor.
2. **Encrypting passwords.** Encryption is reversible by whoever has the key, and the key
   usually sits on the same server. You never need the password back, only to check it.
3. **A global salt** (one "pepper" for everyone) instead of a unique per-user salt. A secret
   pepper stored *outside* the database is a fine *extra* layer, never a replacement.
4. **`random` for secrets.** Python's `random` is predictable from its outputs. Use `secrets`.
5. **`==` on secrets.** Use `hmac.compare_digest` for tokens and MACs.
6. **Lockout as the only defence.** Hard lockouts let attackers lock users out. Use growing
   delays, per-source limits and MFA.
7. **Telling attackers which half was wrong.** "Unknown user" versus "wrong password" lets
   them list valid accounts. Say "incorrect username or password".
:::

:::quiz Quick check
- q: "What is the main purpose of a per-user salt?"
  options: ["To keep the password secret if the hash is leaked", "To make identical passwords hash differently and make precomputed tables useless", "To make each hash computation slower", "To encrypt the password so it can be recovered"]
  answer: B
  solution: |
    1. A salt is random per user and stored next to the hash; it is not secret.
    2. Hashing it with the password makes every stored hash unique, so equal passwords no longer stand out, and a table precomputed for one salt (or none) does not apply to others.
    3. A overstates it: a weak password is still guessable. C is the job of the slow hash's work factor. D is wrong: hashing is not encryption and cannot be reversed.
- q: "A server stores `sha256(salt + password)` with a 16-byte random salt per user. What is still wrong?"
  options: ["Nothing; this is best practice", "The salt should be secret", "SHA-256 is fast, so each targeted user can still be attacked at billions of guesses per second", "SHA-256 is broken and can be reversed"]
  answer: C
  solution: |
    1. Salting is correct and the salt need not be secret (B is wrong).
    2. But SHA-256 is designed to be fast, so an attacker focusing on one user can still test billions of candidate passwords per second.
    3. A password hash must be deliberately slow (and ideally memory-hard). D is false: SHA-256 is not reversible; the danger is guessing, not reversal.
- q: "Why can a TOTP code be phished while a passkey login cannot?"
  options: ["TOTP codes are too short", "The passkey's signature covers the origin the browser is talking to, so a relayed signature from a fake site is rejected", "Passkeys use longer passwords", "TOTP uses SHA-1"]
  answer: B
  solution: |
    1. A TOTP code is just a number valid for about 30 seconds anywhere; a fake site can ask for it and forward it.
    2. A passkey signs a challenge together with the origin, so the real site sees the phishing site's origin and rejects the signature.
    3. A and D are not the reason (the codes are not guessable in 30 seconds, and HMAC-SHA1 is still sound here); C is wrong because passkeys involve no password at all.
- q: "Which of these follow current NIST guidance for passwords? Select all that apply."
  type: multi
  options: ["Reject passwords that appear in lists of breached passwords", "Force every user to change their password every 90 days", "Require at least one digit, one capital and one symbol", "Allow long passphrases with spaces, and allow pasting"]
  answer: [A, D]
  solution: |
    1. A: checking against breach lists is recommended.
    2. B: periodic forced changes are discouraged; change on evidence of compromise.
    3. C: composition rules are discouraged because they produce predictable patterns.
    4. D: long passphrases and pasting (for password managers) are encouraged.
:::

## Exercises

:::exercise [easy] Entropy of random passwords
Write `entropy_bits(length, alphabet_size)` returning $L \log_2 N$, and `stronger(a, b)`
where `a` and `b` are `(length, alphabet_size)` pairs: return `"a"`, `"b"` or `"equal"`
(compare with a tolerance of 1e-9).

```python starter
import math

def entropy_bits(length, alphabet_size):
    pass

def stronger(a, b):
    pass
```

```python tests
import math
assert math.isclose(entropy_bits(8, 94), 8 * math.log2(94))
assert math.isclose(entropy_bits(4, 7776), 4 * math.log2(7776))
assert stronger((4, 7776), (8, 94)) == "b"
assert stronger((5, 7776), (8, 94)) == "a"
assert stronger((16, 2), (4, 16)) == "equal"
```

:::solution
```python
import math

def entropy_bits(length, alphabet_size):
    return length * math.log2(alphabet_size)

def stronger(a, b):
    ea, eb = entropy_bits(*a), entropy_bits(*b)
    if math.isclose(ea, eb, abs_tol=1e-9):
        return "equal"
    return "a" if ea > eb else "b"
```
Four diceware words (51.7 bits) are slightly weaker than 8 random printable characters
(52.4 bits), but five words (64.6 bits) are much stronger and still memorable. The formula
only holds for passwords chosen *uniformly at random*; for human-chosen passwords it
overestimates wildly.
:::
:::

:::exercise [easy] Spot shared passwords
Given a leak `{user: unsalted_hash}`, write `shared(leak)` returning a sorted list of sorted
lists of users who share a hash (groups of 2 or more only). This is exactly the information
salting removes.

```python starter
def shared(leak):
    pass
```

```python tests
leak = {"alice": "aa", "bob": "bb", "carol": "aa", "dave": "cc", "erin": "bb", "frank": "aa"}
assert shared(leak) == [["alice", "carol", "frank"], ["bob", "erin"]], shared(leak)
assert shared({"x": "1", "y": "2"}) == []
assert shared({}) == []
```

:::solution
```python
from collections import defaultdict

def shared(leak):
    groups = defaultdict(list)
    for user, h in leak.items():
        groups[h].append(user)
    return sorted(sorted(users) for users in groups.values() if len(users) > 1)
```
An attacker who cracks one member of a group cracks them all, and a large group almost
certainly means a very common password, worth attacking first. With unique salts every hash
differs and this grouping finds nothing.
:::
:::

:::exercise [medium] Hash and verify
Using `pbkdf2_sha256` from the lesson (included in the starter), write
`hash_password(password, iterations=1000, salt=None)` that returns a string
`pbkdf2_sha256$<iterations>$<salt hex>$<hash hex>` (with a fresh 16-byte salt from `secrets`
when none is given), and `verify_password(password, stored)` that parses the string, recomputes
the hash with the stored salt and iterations, and compares with `hmac.compare_digest`.
(Real systems use far more iterations; the tests use few so they run quickly.)

```python starter
import hashlib, hmac, secrets

def pbkdf2_sha256(password, salt, iterations, dklen=32):
    key = password if len(password) <= 64 else hashlib.sha256(password).digest()
    key = key.ljust(64, b"\0")
    inner = hashlib.sha256(bytes(k ^ 0x36 for k in key))
    outer = hashlib.sha256(bytes(k ^ 0x5C for k in key))
    def prf(msg):
        i = inner.copy(); i.update(msg)
        o = outer.copy(); o.update(i.digest())
        return o.digest()
    out, block = b"", 1
    while len(out) < dklen:
        u = prf(salt + block.to_bytes(4, "big")); t = int.from_bytes(u, "big")
        for _ in range(iterations - 1):
            u = prf(u); t ^= int.from_bytes(u, "big")
        out += t.to_bytes(32, "big"); block += 1
    return out[:dklen]

def hash_password(password, iterations=1000, salt=None):
    pass

def verify_password(password, stored):
    pass
```

```python tests
s = hash_password("sunshine")
parts = s.split("$")
assert parts[0] == "pbkdf2_sha256" and parts[1] == "1000" and len(parts) == 4, s
assert len(bytes.fromhex(parts[2])) == 16, "16-byte salt"
assert verify_password("sunshine", s) and not verify_password("Sunshine", s)
assert hash_password("sunshine") != s, "fresh salt each time"
fixed = hash_password("pw", iterations=2, salt=b"saltsaltsaltsalt")
assert fixed == "pbkdf2_sha256$2$" + b"saltsaltsaltsalt".hex() + "$" + pbkdf2_sha256(b"pw", b"saltsaltsaltsalt", 2).hex()
assert verify_password("pw", fixed)
assert verify_password("pässwörd", hash_password("pässwörd")), "non-ASCII passwords: encode as UTF-8"
```

:::hint
Encode the password with `.encode("utf-8")`. For verification, `algorithm, iters, salt_hex,
hash_hex = stored.split("$")`, then `bytes.fromhex`. Compare bytes with bytes.
:::

:::solution
```python
import hashlib, hmac, secrets

def pbkdf2_sha256(password, salt, iterations, dklen=32):
    key = password if len(password) <= 64 else hashlib.sha256(password).digest()
    key = key.ljust(64, b"\0")
    inner = hashlib.sha256(bytes(k ^ 0x36 for k in key))
    outer = hashlib.sha256(bytes(k ^ 0x5C for k in key))
    def prf(msg):
        i = inner.copy(); i.update(msg)
        o = outer.copy(); o.update(i.digest())
        return o.digest()
    out, block = b"", 1
    while len(out) < dklen:
        u = prf(salt + block.to_bytes(4, "big")); t = int.from_bytes(u, "big")
        for _ in range(iterations - 1):
            u = prf(u); t ^= int.from_bytes(u, "big")
        out += t.to_bytes(32, "big"); block += 1
    return out[:dklen]

def hash_password(password, iterations=1000, salt=None):
    if salt is None:
        salt = secrets.token_bytes(16)
    digest = pbkdf2_sha256(password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"

def verify_password(password, stored):
    algorithm, iters, salt_hex, hash_hex = stored.split("$")
    if algorithm != "pbkdf2_sha256":
        raise ValueError(f"unknown algorithm {algorithm}")
    candidate = pbkdf2_sha256(password.encode("utf-8"), bytes.fromhex(salt_hex), int(iters))
    return hmac.compare_digest(candidate, bytes.fromhex(hash_hex))
```
Everything needed to verify (algorithm, work factor, salt) travels with the hash, so the
work factor can be raised for new passwords while old ones still verify. Checking the
algorithm name instead of assuming it prevents a downgrade to some weaker scheme.
:::
:::

:::exercise [medium] Constant-time equality
Write `constant_time_equals(a, b)` for two `bytes` values that returns whether they are equal,
examining every byte of `a` whatever happens (no early `return` inside the loop). If the
lengths differ, return `False`, but still loop over `a`.

```python starter
def constant_time_equals(a, b):
    pass
```

```python tests
assert constant_time_equals(b"abc", b"abc")
assert not constant_time_equals(b"abc", b"abd")
assert not constant_time_equals(b"abc", b"xbc")
assert not constant_time_equals(b"abc", b"ab")
assert not constant_time_equals(b"", b"a")
assert constant_time_equals(b"", b"")
assert constant_time_equals(bytes(range(256)), bytes(range(256)))
```

:::hint
Accumulate differences with bitwise OR: `diff |= x ^ y` is 0 only if every pair of bytes is
equal. For unequal lengths, compare `a` against itself (so the loop still runs) but remember
that the answer must be `False`.
:::

:::solution
```python
def constant_time_equals(a, b):
    result = len(a) ^ len(b)                 # non-zero if the lengths differ
    other = b if len(a) == len(b) else a     # same-length partner for the loop
    for x, y in zip(a, other):
        result |= x ^ y
    return result == 0
```
`x ^ y` is zero exactly when two bytes are equal, and OR-ing all differences together never
"forgets" one, so the loop never needs to stop early. Real implementations (such as
`hmac.compare_digest`) are written in C, because in Python the interpreter's own timing noise is
large; but the structure is the same. Length is usually not secret (hash and token lengths are
public), so leaking it is acceptable.
:::
:::

:::exercise [hard] Throttling login attempts
Write a class `Throttle` that slows down password guessing for each account:

* `allowed(user, now)` returns `True` if the user may attempt a login at time `now` (seconds).
* `record(user, now, success)` records an attempt. A success clears the user's failures. After
  the $f$-th consecutive failure, the next attempt is allowed only at
  `now + delay(f)`, where `delay(f) = 0` for $f < 3$ and `min(2 ** (f - 3), 3600)` otherwise.

```python starter
class Throttle:
    pass
```

```python tests
t = Throttle()
assert t.allowed("alice", 0)
t.record("alice", 0, False); t.record("alice", 1, False)
assert t.allowed("alice", 1), "two failures: no delay yet"
t.record("alice", 2, False)                    # 3rd failure: delay 1 s
assert not t.allowed("alice", 2.5) and t.allowed("alice", 3)
t.record("alice", 3, False)                    # 4th: delay 2 s
assert not t.allowed("alice", 4.9) and t.allowed("alice", 5)
assert t.allowed("bob", 4), "other accounts are unaffected"
t.record("alice", 5, True)
assert t.allowed("alice", 5), "success resets"
for i in range(40):
    t.record("carol", 0, False)
assert not t.allowed("carol", 3599) and t.allowed("carol", 3600), "delay is capped at one hour"
```

:::hint
Keep two dictionaries: consecutive failures per user and the earliest time of the next allowed
attempt. In `record`, update the failure count first, then compute the delay from the new count.
:::

:::solution
```python
class Throttle:
    def __init__(self):
        self.failures = {}
        self.next_ok = {}

    @staticmethod
    def delay(f):
        return 0 if f < 3 else min(2 ** (f - 3), 3600)

    def allowed(self, user, now):
        return now >= self.next_ok.get(user, 0)

    def record(self, user, now, success):
        if success:
            self.failures.pop(user, None)
            self.next_ok.pop(user, None)
            return
        f = self.failures.get(user, 0) + 1
        self.failures[user] = f
        self.next_ok[user] = now + self.delay(f)
```
Exponential backoff costs a real user who mistypes twice nothing, but caps a guesser at a few
thousand attempts per day per account, while never locking the account completely (which an
attacker could abuse for denial of service). A real system adds a second throttle per source
address to slow password spraying, which spreads guesses across many accounts.
:::
:::

:::exercise [hard] Verifying TOTP with drift and replay protection
Using `hotp` from the lesson, write `verify_totp(key, code, now, last_step, window=1)` that
accepts the code if it matches the TOTP for any step in
`now // 30 - window ... now // 30 + window` that is **greater than** `last_step` (the step of
the last accepted code for this user, or `-1`). Return `(True, step)` for the matched step or
`(False, last_step)`. Codes are 6 digits; compare in constant time.

```python starter
import hmac, hashlib

def hotp(key, counter, digits=6):
    mac = hmac.new(key, counter.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    code = int.from_bytes(mac[offset:offset + 4], "big") & 0x7FFFFFFF
    return str(code % 10 ** digits).zfill(digits)

def verify_totp(key, code, now, last_step, window=1):
    pass
```

```python tests
K = b"12345678901234567890"
now = 1_700_000_000
step = now // 30
assert verify_totp(K, hotp(K, step), now, -1) == (True, step)
assert verify_totp(K, hotp(K, step - 1), now, -1) == (True, step - 1), "one step of clock drift"
assert verify_totp(K, hotp(K, step + 1), now, -1) == (True, step + 1)
assert verify_totp(K, hotp(K, step - 2), now, -1) == (False, -1), "outside the window"
assert verify_totp(K, hotp(K, step), now, step) == (False, step), "replay of a used code"
assert verify_totp(K, hotp(K, step + 1), now, step) == (True, step + 1)
assert verify_totp(K, "12345", now, -1) == (False, -1), "wrong length"
```

:::hint
Loop over `range(current - window, current + window + 1)`, skip steps `<= last_step`, and use
`hmac.compare_digest(hotp(key, s), code)`. Return on the first match.
:::

:::solution
```python
import hmac, hashlib

def hotp(key, counter, digits=6):
    mac = hmac.new(key, counter.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    code = int.from_bytes(mac[offset:offset + 4], "big") & 0x7FFFFFFF
    return str(code % 10 ** digits).zfill(digits)

def verify_totp(key, code, now, last_step, window=1):
    current = now // 30
    for s in range(current - window, current + window + 1):
        if s <= last_step:
            continue
        if hmac.compare_digest(hotp(key, s), code):
            return True, s
    return False, last_step
```
The window tolerates phones whose clocks are a little off, at the cost of accepting three codes
instead of one. Remembering the last accepted step makes each code single-use: an attacker who
shoulder-surfs or relays a code cannot use it a second time, and an older code inside the
window is refused once a newer one has been used. The server must also rate-limit code guesses:
with three valid codes out of a million, unlimited guessing would succeed in about 330,000
tries.
:::
:::

:::summary
- **Identification** claims an identity, **authentication** proves it, **authorisation** decides what it may do. Factors are something you know, have or are; **MFA** combines different kinds.
- Never store passwords, or reversibly encrypted passwords. Store a **unique random salt** and a **slow, tunable password hash** (Argon2id, scrypt, bcrypt, or PBKDF2 with a high iteration count), with the parameters alongside so you can upgrade.
- Fast hashes fall to **dictionary attacks** at billions of guesses per second; salts stop precomputation and hide shared passwords; work factors make each guess expensive. Nothing saves a password on the attacker's list, so reject breached passwords.
- Compare secrets in **constant time** (`hmac.compare_digest`) to avoid timing leaks.
- Online attacks (brute force, spraying, **credential stuffing**) need rate limiting with backoff, breach checks and MFA. Follow NIST SP 800-63B: length over composition rules, no forced periodic changes.
- After login, use long random **session tokens** in `Secure`, `HttpOnly`, `SameSite` cookies, renewed at login and expired server-side.
- **TOTP** codes (HMAC of a time counter) stop password reuse but can be phished; **passkeys** (WebAuthn) sign an origin-bound challenge and resist phishing.
:::
