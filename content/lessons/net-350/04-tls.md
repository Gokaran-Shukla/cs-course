---
title: "TLS"
minutes: 100
objectives:
  - "State what TLS guarantees (confidentiality, integrity, authentication) and against which attacker"
  - "Explain Diffie-Hellman key exchange, digital signatures and certificate chains, and why each is needed"
  - "Trace the TLS 1.3 handshake message by message, and derive its keys with HKDF"
  - "Explain how records are protected, and what forward secrecy, resumption and 0-RTT mean"
  - "Use TLS correctly from code, and recognise the configuration mistakes that break it"
---

You are in a café, on its free Wi-Fi, logging in to your bank. Every packet you send passes through
the café's router, whose owner you have never met, then through a dozen networks run by companies
you have never heard of. Any of them could read your packets, change them, or pretend to be the
bank. Yet you can type your password with confidence, because of the padlock in the address bar.
That padlock is **TLS**, Transport Layer Security, which protects almost every connection on the
internet today: web pages, mail, chat, software updates, and QUIC. In this lesson you will see how a
client and a server who have never met agree on a secret key in the open, with an attacker watching,
and how the client knows it is talking to the real bank. You will run every step as a model: a
Diffie-Hellman exchange, a certificate chain, the real TLS 1.3 key schedule, and a man-in-the-middle
attack that fails.

:::warning Models, not cryptography
The code here uses tiny or deliberately simple versions of the real algorithms, so that you can see
and change every number. Its "encryption" and "signatures" would be broken in seconds. Never use
code from this page to protect anything. In real programs, use your platform's TLS library (in
Python, the `ssl` module); the last section shows how.
:::

## What TLS promises

TLS sits between TCP and the application: HTTP over TLS is **HTTPS**, on port 443. It assumes the
worst attacker: one who controls the network completely and can read, drop, change, replay and
inject packets (an **active attacker**, or **man in the middle**). Against that attacker, TLS
gives three guarantees:

* **Confidentiality**: the attacker cannot read the data.
* **Integrity**: any change to the data in transit is detected, and the connection fails.
* **Authentication**: the client knows it is talking to the server it named, not an impostor. (The
  server can also authenticate the client, as in **mutual TLS**, but on the web it usually relies on
  a password or token sent inside the protected connection instead.)

TLS does *not* hide everything. The IP addresses and ports are visible, as are the sizes and timing
of packets, and, unless an extension called Encrypted Client Hello is used, the name of the site in
the first message. And it protects data only in transit: once it reaches the server, TLS has done its
job.

The protocol has a long history. Netscape's SSL 2.0 (1995) and SSL 3.0 (1996) became TLS 1.0 (1999),
1.1 (2006) and 1.2 (2008); all versions before 1.2 are now formally deprecated, after a decade of
attacks with names like BEAST, POODLE and Lucky Thirteen. **TLS 1.3** (RFC 8446, 2018) was a clean
redesign: faster (one round trip), simpler, and with every algorithm known to be weak removed. This
lesson describes TLS 1.3.

## The building blocks

TLS combines four kinds of cryptographic tool. You do not need to know how they work inside, but you
must know what each one guarantees.

* A **hash function** such as SHA-256 maps any input to a fixed-size **digest** (32 bytes). It is
  infeasible to find two inputs with the same digest, so a digest acts as a fingerprint.
* An **HMAC** (hash-based message authentication code) mixes a secret key into a hash. Only someone
  with the key can compute a valid HMAC for a message, so it proves the message was not changed.
* **Symmetric encryption** uses one shared secret key to encrypt and decrypt. It is fast: modern
  processors encrypt gigabytes per second. TLS 1.3 uses only **AEAD** ciphers (authenticated
  encryption with associated data), which encrypt and authenticate in one step: AES-GCM and
  ChaCha20-Poly1305.
* **Public-key cryptography** uses a key pair: a **private key** kept secret and a **public key**
  given to everyone. It provides **key exchange** (two parties derive a shared secret) and **digital
  signatures** (only the private key can sign; anyone with the public key can check). It is much
  slower, so TLS uses it only during the handshake, to set up symmetric keys.

Here is an HMAC catching a change in transit:

```python run
import hmac, hashlib

key = b"a secret both ends share"
message = b"PAY 100 SAR TO ALICE"
tag = hmac.new(key, message, hashlib.sha256).digest()
print("tag:", tag.hex()[:32], "...")

tampered = b"PAY 900 SAR TO MALLORY"
for received in (message, tampered):
    ok = hmac.compare_digest(hmac.new(key, received, hashlib.sha256).digest(), tag)
    print(f"{received!r:28} authentic: {ok}")
```

Notice `hmac.compare_digest` rather than `==`: it takes the same time however many bytes match, so
an attacker cannot learn a correct tag one byte at a time by timing the comparison.

### Agreeing on a key in public: Diffie-Hellman

The client and server need a shared symmetric key, but every message between them can be read. In
1976 Whitfield Diffie and Martin Hellman published a way. Fix a large prime $p$ and a number $g$,
both public. Then:

1. The client picks a secret number $a$ and sends $A = g^a \bmod p$.
2. The server picks a secret number $b$ and sends $B = g^b \bmod p$.
3. The client computes $B^a \bmod p$, and the server computes $A^b \bmod p$.

Both get $g^{ab} \bmod p$, because $(g^b)^a = (g^a)^b$. An eavesdropper sees $p$, $g$, $A$ and $B$,
but to get the shared value they must find $a$ from $g^a \bmod p$, the **discrete logarithm
problem**, which is infeasible for well-chosen groups of 2,048 bits or more. TLS 1.3 usually uses an
elliptic-curve version, **X25519**, whose keys are just 32 bytes. And it uses a fresh $a$ and $b$ for
every connection: **ephemeral** Diffie-Hellman (DHE, or ECDHE on elliptic curves).

:::example Diffie-Hellman by hand, then at size
**Problem.** Carry out a Diffie-Hellman exchange with $p = 23$, $g = 5$, $a = 6$, $b = 15$. Then
repeat it with a 127-bit prime and random secrets, and see how an eavesdropper fares in each case.

**Plan.** Compute $A$, $B$ and the two shared values with Python's three-argument `pow`, which
computes $g^a \bmod p$ efficiently. Then try to recover $a$ by brute force.

**Solution.**

1. $A = 5^6 \bmod 23 = 15625 \bmod 23 = 8$.
2. $B = 5^{15} \bmod 23 = 19$.
3. Client: $19^6 \bmod 23 = 2$. Server: $8^{15} \bmod 23 = 2$. They agree on 2.

```python run
import random

def dh(p, g, a, b):
    A, B = pow(g, a, p), pow(g, b, p)
    return A, B, pow(B, a, p), pow(A, b, p)

A, B, s_client, s_server = dh(23, 5, 6, 15)
print(f"small: A={A} B={B} client secret={s_client} server secret={s_server}")

# the eavesdropper sees A and tries every exponent
recovered = next(x for x in range(23) if pow(5, x, 23) == A)
print("eavesdropper recovers a =", recovered, "-> shared secret", pow(B, recovered, 23))

p = 2**127 - 1            # a Mersenne prime: fine for a model, far too small for real use
g = 3
rng = random.Random(2024)
a, b = rng.randrange(2, p - 1), rng.randrange(2, p - 1)
A, B, s_client, s_server = dh(p, g, a, b)
print("\n127-bit: A =", A)
print("         B =", B)
print("agree:", s_client == s_server, "  shared secret (hex):", hex(s_client))
tries_per_second = 1e9
print(f"brute force needs ~{p / 2 / tries_per_second / 3.15e7:.1e} years at a billion tries a second")
```

**Check.** Both sides compute the same secret. With $p = 23$, the eavesdropper finds $a$ instantly
(any exponent with the right value works, not necessarily 6). With 127 bits, brute force would take
around $10^{21}$ years, although cleverer algorithms than brute force exist, which is why real
finite-field groups use 2,048 bits or more and why X25519, with no such shortcut known, is preferred.
:::

### Why key exchange alone is not enough

Diffie-Hellman defeats an eavesdropper but not an active attacker. Mallory, sitting in the middle,
can run one exchange with the client (pretending to be the server) and another with the server
(pretending to be the client), then decrypt, read and re-encrypt everything. Neither end can tell,
because neither knows whose $A$ or $B$ it received. The client needs proof that $B$ really came from
the bank. That proof is a **digital signature** made with the bank's private key, and the client
needs to know the bank's real public key. That is the job of certificates.

## Certificates and the chain of trust

An **X.509 certificate** is a signed statement: "the public key K belongs to the names in this
list, from this date to that date", signed by a **certificate authority (CA)**. Its main fields:

| Field | Example |
|---|---|
| Subject and Subject Alternative Names | `www.bank.example`, `bank.example` |
| Subject public key | the server's public key |
| Issuer | the CA that signed it |
| Validity | not before / not after (public web certificates last at most about 13 months, often 90 days) |
| Basic constraints | whether this certificate may itself sign certificates (is it a CA?) |
| Signature | the issuer's signature over all the fields above |

How does the client know the CA's public key? From another certificate, signed by another CA, and so
on, up to a **root certificate** that the client already trusts because it shipped in the operating
system or browser's **root store** (a list of a little over a hundred roots, run by organisations
that pass regular audits). A server sends its **chain**: its own **leaf** certificate plus one or
more **intermediate** CA certificates. Roots sign intermediates and are kept offline; intermediates
sign leaves.

```text
  root store (on your device)          sent by the server
 +--------------------------+     +-------------------------+     +-------------------------+
 | Root CA                  |---->| Intermediate CA         |---->| www.bank.example (leaf) |
 | key R (trusted as given) |signs| key I, signed by R      |signs| key S, signed by I      |
 +--------------------------+     +-------------------------+     +-------------------------+
```

To **validate** the chain, the client checks, for every certificate: the signature verifies with the
issuer's public key; the current time is within the validity period; every issuer is allowed to act
as a CA; the chain ends at a root in the store; and the leaf's names match the host name the client
asked for. A **wildcard** name `*.bank.example` matches exactly one extra label: `www.bank.example`,
but not `bank.example` or `a.b.bank.example`.

Two more mechanisms back this up. A CA can **revoke** a certificate whose key was stolen (via
certificate revocation lists or the OCSP protocol, both of which have well-known weaknesses). And
since 2018 Chrome, and later other browsers, have required **Certificate Transparency**: every public certificate must be recorded
in public append-only logs, so a CA that issues a certificate for your domain by mistake, or under
pressure, is caught. The free, automated CA Let's Encrypt (2015) made certificates cost nothing, and
the share of web traffic using HTTPS rose from under half to well over 90% within a few years.

Here is a working model of a chain, with toy RSA signatures. RSA's public key is a pair $(n, e)$;
signing a message computes $h^d \bmod n$ from its hash $h$, and anyone can check that raising the
signature to the power $e$ gives $h$ back.

```python run
import hashlib, json

M61, M89, M107, M127 = 2**61 - 1, 2**89 - 1, 2**107 - 1, 2**127 - 1   # known primes: toy only!

def make_key(p, q, e=65537):
    n = p * q
    return (n, e), (n, pow(e, -1, (p - 1) * (q - 1)))            # public, private

def H(data, n):
    return int.from_bytes(hashlib.sha256(data).digest(), "big") % n

def sign(priv, data):
    n, d = priv
    return pow(H(data, n), d, n)

def verify(pub, data, sig):
    n, e = pub
    return pow(sig, e, n) == H(data, n)

def tbs(cert):                      # "to be signed": every field except the signature
    return json.dumps({k: v for k, v in cert.items() if k != "sig"}, sort_keys=True).encode()

def issue(subject, names, pub, issuer, issuer_priv, is_ca, not_after=2027):
    cert = {"subject": subject, "names": names, "pub": pub, "issuer": issuer,
            "is_ca": is_ca, "not_before": 2025, "not_after": not_after}
    cert["sig"] = sign(issuer_priv, tbs(cert))
    return cert

root_pub, root_priv = make_key(M61, M89)
int_pub, int_priv = make_key(M89, M107)
srv_pub, srv_priv = make_key(M107, M127)

root = issue("Toy Root CA", [], root_pub, "Toy Root CA", root_priv, True, 2035)   # self-signed
inter = issue("Toy Issuing CA 1", [], int_pub, "Toy Root CA", root_priv, True, 2030)
leaf = issue("bank", ["www.bank.example", "bank.example"], srv_pub, "Toy Issuing CA 1", int_priv, False)

store = {root["subject"]: root}
print("leaf signed by intermediate :", verify(inter["pub"], tbs(leaf), leaf["sig"]))
print("intermediate signed by root :", verify(store["Toy Root CA"]["pub"], tbs(inter), inter["sig"]))

forged = dict(leaf, names=["www.mallory.example"])                 # change a field, keep the signature
print("forged leaf verifies        :", verify(inter["pub"], tbs(forged), forged["sig"]))
```

Changing any field of a certificate changes its hash, so the issuer's signature no longer verifies.
To forge one, Mallory would need the CA's private key. Exercise 5 asks you to write the full
validation, including dates, CA flags and name matching.

## The TLS 1.3 handshake

Now we can put the pieces together. A full TLS 1.3 handshake takes **one round trip** before the
client can send application data:

```text
Client                                                  Server

ClientHello
  + random, cipher suites, supported_versions
  + key_share (client's DH public value A)
  + server_name (SNI), ALPN ("h2", "http/1.1")
                          -------->
                                                   ServerHello
                                     + random, chosen cipher suite
                                     + key_share (server's DH public value B)
                              ---- from here on, everything is encrypted ----
                                                   {EncryptedExtensions}  (e.g. ALPN: "h2")
                                                   {Certificate}          (the chain)
                                                   {CertificateVerify}    (signature over the transcript)
                                                   {Finished}             (HMAC over the transcript)
                          <--------
{Finished}
[Application data]        <------->                [Application data]
```

Step by step:

1. **ClientHello.** The client sends a random number, the cipher suites it supports (for example
   `TLS_AES_128_GCM_SHA256`), its Diffie-Hellman public value (it *guesses* the group, almost always
   X25519), the host name it wants (**SNI**, server name indication, so one IP address can host many
   sites) and the application protocols it speaks (**ALPN**, which is how HTTP/2 is chosen).
2. **ServerHello.** The server picks a cipher suite and sends its own public value. Both sides can
   now compute the shared secret, and everything after this message is encrypted.
3. **Certificate.** The server's chain.
4. **CertificateVerify.** The server signs the **transcript hash**, a hash of every handshake message
   so far, with the private key matching its certificate. This proves that the server holds that key,
   and that it saw exactly the same messages as the client, *including the client's key share*.
   This is what defeats Mallory.
5. **Finished** (both directions). An HMAC over the transcript, with a key derived from the shared
   secret. It confirms that both sides computed the same keys and saw the same handshake, so an
   attacker cannot, for example, delete the strongest cipher suite from the ClientHello to force a
   weaker one (a **downgrade attack**).

### The key schedule

From the Diffie-Hellman secret and the transcript, TLS 1.3 derives all its keys with **HKDF**
(RFC 5869), a key-derivation function built from HMAC with two parts:

* **HKDF-Extract(salt, input)** = HMAC(salt, input): concentrates the randomness of the input into
  a uniformly random key.
* **HKDF-Expand(key, info, length)**: stretches a key into as many bytes as needed, different for
  each `info` label, by chaining HMACs.

TLS 1.3 wraps Expand as **HKDF-Expand-Label**, which builds `info` from the output length, the label
prefixed with `"tls13 "`, and a context (usually a transcript hash). The secrets form a chain:

```text
 0 ──► Extract ──► Early Secret
                      │ Derive-Secret(., "derived", "")
                      ▼
 DH secret ──► Extract ──► Handshake Secret ──► "c hs traffic", "s hs traffic"
                      │ Derive-Secret(., "derived", "")       (keys for the encrypted handshake)
                      ▼
 0 ──► Extract ──► Master Secret ──► "c ap traffic", "s ap traffic"
                                       (keys for application data)
```

The code below is the real TLS 1.3 key schedule for SHA-256, with a toy Diffie-Hellman secret. As a
check, it reproduces the early secret printed in RFC 8448, the
specification's book of worked handshake traces.

```python run
import hashlib, hmac

def hkdf_extract(salt, ikm):
    return hmac.new(salt, ikm, hashlib.sha256).digest()

def hkdf_expand(prk, info, length):
    out, block, i = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([i]), hashlib.sha256).digest()
        out += block
        i += 1
    return out[:length]

def hkdf_expand_label(secret, label, context, length):
    full = b"tls13 " + label
    info = length.to_bytes(2, "big") + bytes([len(full)]) + full + bytes([len(context)]) + context
    return hkdf_expand(secret, info, length)

def derive_secret(secret, label, transcript):
    return hkdf_expand_label(secret, label, hashlib.sha256(transcript).digest(), 32)

zeros = bytes(32)
early = hkdf_extract(zeros, zeros)
derived = derive_secret(early, b"derived", b"")
print("early secret  :", early.hex())
print("RFC 8448 says : 33ad0a1c607ec03b09e6cd9893680ce210adf300aa1f2660e1b22e10f170f92a")
print("derived       :", derived.hex()[:32], "...")

dh_secret = (2**100 + 12345).to_bytes(32, "big")          # stands in for the X25519 output
transcript = b"ClientHello..." + b"ServerHello..."         # the messages so far
hs = hkdf_extract(derived, dh_secret)
c_hs = derive_secret(hs, b"c hs traffic", transcript)
s_hs = derive_secret(hs, b"s hs traffic", transcript)
print("client handshake traffic secret:", c_hs.hex()[:32], "...")
print("server handshake traffic secret:", s_hs.hex()[:32], "...")
key, iv = hkdf_expand_label(s_hs, b"key", b"", 16), hkdf_expand_label(s_hs, b"iv", b"", 12)
print("server write key (AES-128):", key.hex(), " iv:", iv.hex())
```

Each direction gets its own key, so a message cannot be reflected back to its sender, and every
secret depends on the whole transcript so far, so the two sides end up with the same keys only if
they saw exactly the same handshake.

:::example A handshake, and a man in the middle who fails
**Problem.** Simulate a simplified TLS 1.3 handshake between a client and the bank's server: toy
Diffie-Hellman, the toy certificate from above, CertificateVerify and Finished over the transcript.
Then let Mallory replace the client's key share in transit, and see where the client notices.

**Plan.** Represent each handshake message as bytes and keep a running transcript on each side. The
server signs the transcript hash with its private key (CertificateVerify) and sends an HMAC of it
(Finished). The client recomputes the transcript itself, verifies both, and derives the same keys.

**Solution.**

```python run
import hashlib, hmac, random

# --- toy primitives from earlier in the lesson ---
P, G = 2**127 - 1, 3
M89, M107, M127 = 2**89 - 1, 2**107 - 1, 2**127 - 1
def make_key(p, q, e=65537):
    n = p * q
    return (n, e), (n, pow(e, -1, (p - 1) * (q - 1)))
def H(data, n): return int.from_bytes(hashlib.sha256(data).digest(), "big") % n
def sign(priv, data): return pow(H(data, priv[0]), priv[1], priv[0])
def verify(pub, data, sig): return pow(sig, pub[1], pub[0]) == H(data, pub[0])
def hkdf_extract(salt, ikm): return hmac.new(salt, ikm, hashlib.sha256).digest()
def hkdf_expand_label(secret, label, context, length):
    full = b"tls13 " + label
    info = length.to_bytes(2, "big") + bytes([len(full)]) + full + bytes([len(context)]) + context
    out, block, i = b"", b"", 1
    while len(out) < length:
        block = hmac.new(secret, block + info + bytes([i]), hashlib.sha256).digest()
        out, i = out + block, i + 1
    return out[:length]
def th(transcript): return hashlib.sha256(transcript).digest()   # transcript hash

def handshake_secret(dh_int):
    early = hkdf_extract(bytes(32), bytes(32))
    derived = hkdf_expand_label(early, b"derived", th(b""), 32)
    return hkdf_extract(derived, dh_int.to_bytes(16, "big"))

srv_pub, srv_priv = make_key(M107, M127)           # the bank's key pair; the client trusts srv_pub
CONTEXT = b" " * 64 + b"TLS 1.3, server CertificateVerify\x00"   # the real prefix TLS signs

def server(client_hello, rng):
    b = rng.randrange(2, P - 1)
    server_hello = b"SH|" + str(pow(G, b, P)).encode()
    A = int(client_hello.split(b"|")[1])
    hs = handshake_secret(pow(A, b, P))
    t = client_hello + server_hello
    s_hs = hkdf_expand_label(hs, b"s hs traffic", th(t), 32)
    t += b"CERT|bank"
    cert_verify = b"CV|" + str(sign(srv_priv, CONTEXT + th(t))).encode()
    t += cert_verify
    finished_key = hkdf_expand_label(s_hs, b"finished", b"", 32)
    finished = b"FIN|" + hmac.new(finished_key, th(t), hashlib.sha256).digest()
    return server_hello, cert_verify, finished

def client_check(client_hello, a, server_hello, cert_verify, finished):
    B = int(server_hello.split(b"|")[1])
    hs = handshake_secret(pow(B, a, P))
    t = client_hello + server_hello
    s_hs = hkdf_expand_label(hs, b"s hs traffic", th(t), 32)
    t += b"CERT|bank"
    sig = int(cert_verify.split(b"|")[1])
    if not verify(srv_pub, CONTEXT + th(t), sig):
        return "ABORT: CertificateVerify signature does not match my transcript"
    t += cert_verify
    finished_key = hkdf_expand_label(s_hs, b"finished", b"", 32)
    if not hmac.compare_digest(finished[4:], hmac.new(finished_key, th(t), hashlib.sha256).digest()):
        return "ABORT: Finished does not match"
    return "handshake OK, keys agreed"

rng = random.Random(1)
a = rng.randrange(2, P - 1)
client_hello = b"CH|" + str(pow(G, a, P)).encode()

print("honest network :", client_check(client_hello, a, *server(client_hello, rng)))

# Mallory swaps in her own key share so that she can compute the server's DH secret
m = rng.randrange(2, P - 1)
mallory_hello = b"CH|" + str(pow(G, m, P)).encode()
print("Mallory relays :", client_check(client_hello, a, *server(mallory_hello, rng)))
```

**Check.** On the honest network the client verifies the signature and the Finished HMAC. When
Mallory substitutes her key share, the server signs a transcript containing *her* ClientHello, while
the client's transcript contains its own, so the signature check fails and the client aborts before
sending a single byte of data. Mallory cannot fix the signature, because that needs the bank's
private key, which is exactly what the certificate chain vouches for. (In real TLS the certificate
and signature are encrypted under the handshake keys too; we left that out to keep the model short.)
:::

## Records: protecting the data

After the handshake, data travels in **TLS records**. Each record has a 5-byte header: a content
type (23, "application data", for every protected record in TLS 1.3; the real type is hidden inside
the encryption), a legacy version field always `03 03`, and a 2-byte length. The body is AEAD-
encrypted, at most 16 KiB of plaintext per record.

Each record is encrypted with a **nonce** made by XORing the per-direction IV (from the key schedule)
with a 64-bit **sequence number** that both sides count independently, starting from zero. The
sequence number is never sent. So if an attacker deletes, reorders or replays a record, the receiver
uses the wrong nonce, authentication fails, and the connection is closed. The record header is fed to
the AEAD as **associated data**: it is not encrypted, but it is authenticated, so it cannot be
changed either.

```python run
import struct

def nonce(iv, seq):
    padded = seq.to_bytes(len(iv), "big")              # 64-bit counter, left-padded to 12 bytes
    return bytes(a ^ b for a, b in zip(iv, padded))

iv = bytes.fromhex("5d313eb2671276ee13000b30")
for seq in (0, 1, 2, 255, 256):
    print(f"record {seq:3d}: nonce {nonce(iv, seq).hex()}")

header = struct.pack("!BHH", 23, 0x0303, 1234)
print("record header:", header.hex(" "), "-> type", header[0], "length", struct.unpack("!H", header[3:])[0])
```

### Forward secrecy, resumption and 0-RTT

Because the Diffie-Hellman values are ephemeral and thrown away after the handshake, recording
today's traffic and stealing the server's private key next year does not help an attacker: the key
only signs; it never encrypted anything. This property is **forward secrecy**. TLS 1.2 also allowed
"RSA key transport", where the client encrypted the session secret with the server's public key, so
one stolen key decrypted every recorded session; TLS 1.3 removed it.

A returning client can skip the certificate and signature work with **resumption**: at the end of a
handshake the server sends a **session ticket**, and next time the client offers it as a
**pre-shared key (PSK)** in its ClientHello, usually combined with a fresh Diffie-Hellman exchange
to keep forward secrecy. With a PSK, the client may even send data in its very first flight,
**0-RTT** "early data". The catch is that early data can be **replayed**: an attacker can record the
first flight and send it again, and the server cannot tell. So servers accept only requests that are
safe to repeat in 0-RTT (an idempotent `GET`, never a payment), which is lesson 3's idempotency
returning in a security role.

## Using TLS correctly

In Python, `ssl.create_default_context()` gives a context with good defaults: it loads the system's
root store, requires a valid certificate, checks the host name, and refuses old protocol versions.

```python
import socket, ssl

ctx = ssl.create_default_context()
with socket.create_connection(("example.com", 443)) as raw:
    with ctx.wrap_socket(raw, server_hostname="example.com") as tls:   # SNI + name check
        print(tls.version(), tls.cipher()[0])
        tls.sendall(b"HEAD / HTTP/1.1\r\nHost: example.com\r\nConnection: close\r\n\r\n")
        print(tls.recv(100).split(b"\r\n")[0])
```

```text
TLSv1.3 TLS_AES_256_GCM_SHA384
b'HTTP/1.1 200 OK'
```

Ask for the wrong name and the handshake fails, as it should:

```text
ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:
Hostname mismatch, certificate is not valid for 'not-example.com'.
```

(The exact cipher and wording depend on your Python and OpenSSL versions.) A server wraps its
listening socket with a context made by `ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)` and
`ctx.load_cert_chain("fullchain.pem", "privkey.pem")`; asyncio accepts the same context through the
`ssl=` argument of `start_server` and `open_connection`. Many deployments put TLS in a reverse proxy
or load balancer instead (**TLS termination**) and run plain HTTP inside the data centre, or, better,
TLS again with internal certificates.

:::warning Common mistakes
1. **Turning verification off** to silence an error: `verify=False`, `CERT_NONE`,
   `check_hostname = False`, or `curl -k` left in a script. The connection is then encrypted to
   *anyone*, including Mallory. Fix the certificate or the trust store instead.
2. **Checking the chain but not the host name.** A perfectly valid certificate for `mallory.example`
   is not a certificate for your bank.
3. **Sending only the leaf certificate.** Clients that do not already have the intermediate will
   fail. Servers should send the full chain (but not the root).
4. **Letting certificates expire.** A remarkable number of outages are expired certificates.
   Automate renewal (the ACME protocol used by Let's Encrypt) and monitor expiry dates.
5. **Allowing old versions** (TLS 1.0, 1.1) "for compatibility", which re-opens downgrade attacks.
6. **Accepting non-idempotent requests in 0-RTT early data**, which an attacker can replay.
7. **Inventing your own cryptography or protocol.** Every component on this page has subtle failure
   modes that took experts decades to find. Use a maintained TLS library.
:::

:::quiz Quick check
- q: "Which properties does a correctly configured TLS connection provide against an active network attacker? Select all that apply."
  type: multi
  options: ["Confidentiality of the data", "Detection of any change to the data", "Proof that the server holds the private key for a certificate valid for the requested name", "Hiding the size and timing of the traffic"]
  answer: [A, B, C]
  solution: |
    1. A: symmetric AEAD encryption keeps the content secret.
    2. B: the AEAD authentication tag, with sequence numbers, detects any change, deletion, reordering or replay.
    3. C: the certificate chain plus CertificateVerify authenticate the server.
    4. D is not provided: sizes and timing remain visible, which is a known source of leaks (traffic analysis).
- q: "In Diffie-Hellman with $p = 23$ and $g = 5$, the client's secret is $a = 6$ and the server sends $B = 19$. What shared secret does the client compute?"
  options: ["8", "2", "19", "6"]
  answer: B
  solution: |
    1. The client computes $B^a \bmod p = 19^6 \bmod 23$.
    2. $19 \equiv -4$, so $19^6 \equiv (-4)^6 = 4096$, and $4096 = 178 \times 23 + 2$, giving **2**.
    3. A is the client's own public value $5^6 \bmod 23 = 8$; C is $B$ itself; D is the secret exponent.
- q: "What stops a man in the middle who substitutes his own key share in the ClientHello?"
  options: ["The ClientHello is encrypted", "The server's CertificateVerify signs the transcript, which then differs from the client's transcript", "Diffie-Hellman values cannot be changed in transit", "The client checks the server's IP address"]
  answer: B
  solution: |
    1. The ClientHello is sent in the clear (A is false), and an active attacker can change any byte in transit (C is false).
    2. The server signs a hash of the transcript *it* saw, which contains the attacker's key share; the client hashes the transcript *it* sent, with its own key share. The signature does not verify, so the client aborts.
    3. IP addresses (D) prove nothing; they are easy to spoof and shared by many sites.
- q: "Why does TLS 1.3 restrict 0-RTT early data to requests that are safe to repeat?"
  options: ["Early data is not encrypted", "Early data can be replayed by an attacker, and the server cannot detect it", "Early data has no integrity protection", "0-RTT only works over UDP"]
  answer: B
  solution: |
    1. Early data is encrypted and authenticated with a key from the pre-shared key, so A and C are false.
    2. But it is sent before the server contributes any fresh randomness, so a recorded first flight can be replayed and will decrypt correctly again.
    3. So only idempotent requests are allowed in it. D is false: 0-RTT exists in TLS over TCP as well as in QUIC.
:::

## Exercises

:::exercise [easy] Diffie-Hellman in two functions
Write `dh_public(p, g, secret)` returning the public value $g^{secret} \bmod p$, and
`dh_shared(p, their_public, my_secret)` returning the shared secret.

```python starter
def dh_public(p, g, secret):
    pass

def dh_shared(p, their_public, my_secret):
    pass
```

```python tests
assert dh_public(23, 5, 6) == 8
assert dh_public(23, 5, 15) == 19
assert dh_shared(23, 19, 6) == 2 and dh_shared(23, 8, 15) == 2
p, g = 2**127 - 1, 3
a, b = 123456789123456789, 987654321987654321
assert dh_shared(p, dh_public(p, g, b), a) == dh_shared(p, dh_public(p, g, a), b)
```

:::solution
```python
def dh_public(p, g, secret):
    return pow(g, secret, p)

def dh_shared(p, their_public, my_secret):
    return pow(their_public, my_secret, p)
```
Three-argument `pow` uses **square-and-multiply**, reducing modulo $p$ after every step, so it
needs only about $2\log_2(\text{exponent})$ multiplications of numbers no bigger than $p^2$. Writing
`g ** secret % p` instead would first build a number with more digits than there are atoms in the
universe.
:::
:::

:::exercise [easy] Reading a record header
Write `parse_record_header(data)` that reads the 5-byte TLS record header at the start of `data` and
returns `(content_type, length)`, using the names `"change_cipher_spec"` (20), `"alert"` (21),
`"handshake"` (22) and `"application_data"` (23). Raise `ValueError` if fewer than 5 bytes are
given, if the type is unknown, if the version field is not `03 03` (or `03 01`, which a ClientHello
may use), or if the length is over $2^{14} + 256$ (the TLS 1.3 limit for a protected record).

```python starter
import struct

def parse_record_header(data):
    pass
```

```python tests
assert parse_record_header(bytes.fromhex("1703030134")) == ("application_data", 308)
assert parse_record_header(bytes.fromhex("16030100c4") + b"...") == ("handshake", 196)
assert parse_record_header(bytes.fromhex("1503030002")) == ("alert", 2)
for bad in (b"\x17\x03\x03", bytes.fromhex("1803030001"), bytes.fromhex("1702000001"),
            bytes.fromhex("1703034101")):
    try:
        parse_record_header(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"should reject {bad.hex()}")
assert parse_record_header(bytes.fromhex("1703034100")) == ("application_data", 2**14 + 256)
```

:::solution
```python
import struct

TYPES = {20: "change_cipher_spec", 21: "alert", 22: "handshake", 23: "application_data"}

def parse_record_header(data):
    if len(data) < 5:
        raise ValueError("need 5 bytes")
    ctype, version, length = struct.unpack("!BHH", data[:5])
    if ctype not in TYPES:
        raise ValueError(f"unknown content type {ctype}")
    if version not in (0x0303, 0x0301):
        raise ValueError(f"bad version {version:#06x}")
    if length > 2**14 + 256:
        raise ValueError("record too long")
    return TYPES[ctype], length
```
The format `"!BHH"` reads one byte and two big-endian 16-bit numbers: exactly the header layout.
Checking the length *before* reading the body is the "never trust a length from the network" rule
from net-250. The odd version field is a fossil: TLS 1.3 claims to be TLS 1.2 (`03 03`) on the
wire because too many middleboxes broke when they saw a new number, and the real version is
negotiated in an extension.
:::
:::

:::exercise [medium] HKDF from HMAC
Implement `hkdf_extract(salt, ikm)` and `hkdf_expand(prk, info, length)` with SHA-256, as defined in
RFC 5869: Extract is HMAC with the salt as key (an empty salt means 32 zero bytes); Expand computes
$T(1) = \mathrm{HMAC}(prk, info \,\|\, 01)$, $T(i) = \mathrm{HMAC}(prk, T(i-1) \,\|\, info \,\|\, i)$
and returns the first `length` bytes of $T(1) \| T(2) \| \cdots$. The tests use the RFC's own test
cases 1 and 3.

```python starter
import hashlib, hmac

def hkdf_extract(salt, ikm):
    pass

def hkdf_expand(prk, info, length):
    pass
```

```python tests
ikm = bytes([0x0b]) * 22
prk = hkdf_extract(bytes(range(13)), ikm)
assert prk.hex() == "077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5"
okm = hkdf_expand(prk, bytes(range(0xf0, 0xfa)), 42)
assert okm.hex() == ("3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                     "34007208d5b887185865")
prk3 = hkdf_extract(b"", ikm)
assert prk3.hex() == "19ef24a32c717b167f33a91d6f648bdf96596776afdb6377ac434c1c293ccb04"
assert hkdf_expand(prk3, b"", 42).hex().startswith("8da4e775a563c18f715f802a063c5a31")
assert len(hkdf_expand(prk, b"x", 100)) == 100
assert hkdf_expand(prk, b"x", 10) == hkdf_expand(prk, b"x", 50)[:10]
```

:::hint
`hmac.new(key, msg, hashlib.sha256).digest()` is one HMAC. In Expand, the counter is one byte:
`bytes([i])`, starting at 1. Keep the previous block in a variable that starts as `b""`.
:::

:::solution
```python
import hashlib, hmac

def hkdf_extract(salt, ikm):
    if not salt:
        salt = bytes(32)
    return hmac.new(salt, ikm, hashlib.sha256).digest()

def hkdf_expand(prk, info, length):
    out, block, i = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([i]), hashlib.sha256).digest()
        out += block
        i += 1
    return out[:length]
```
(HMAC pads a short key with zeros anyway, so an empty salt and 32 zero bytes give the same result;
the explicit line just follows the RFC's wording.) Extract turns input that is random but unevenly
distributed, such as a Diffie-Hellman value, into a key indistinguishable from uniform; Expand then
derives any number of independent-looking keys from it, one per label. Because each block feeds into
the next, asking for 10 bytes gives exactly the first 10 of a 50-byte output, which the last test
checks.
:::
:::

:::exercise [medium] Labels and nonces
Two small pieces of the TLS 1.3 record machinery:

1. `hkdf_label(length, label, context)` builds the `info` bytes for HKDF-Expand-Label: the output
   length as 2 bytes, then the label `b"tls13 " + label` preceded by its length in 1 byte, then the
   context preceded by its length in 1 byte.
2. `record_nonce(iv, seq)` returns the per-record nonce: the 64-bit sequence number, left-padded
   with zeros to the IV's length, XORed with the IV.

```python starter
def hkdf_label(length, label, context):
    pass

def record_nonce(iv, seq):
    pass
```

```python tests
assert hkdf_label(16, b"key", b"").hex() == "001009746c733133206b657900"
assert hkdf_label(12, b"iv", b"").hex() == "000c08746c73313320697600"
assert hkdf_label(32, b"finished", b"").hex() == "00200e746c7331332066696e697368656400"
ctx = bytes(32)
assert hkdf_label(32, b"c hs traffic", ctx)[:3] == b"\x00\x20\x12"
assert hkdf_label(32, b"c hs traffic", ctx)[-33:] == b"\x20" + ctx
iv = bytes.fromhex("5d313eb2671276ee13000b30")
assert record_nonce(iv, 0) == iv
assert record_nonce(iv, 1).hex() == "5d313eb2671276ee13000b31"
assert record_nonce(iv, 256).hex() == "5d313eb2671276ee13000a30"
assert record_nonce(bytes(12), 2**64 - 1).hex() == "00000000ffffffffffffffff"
```

:::solution
```python
def hkdf_label(length, label, context):
    full = b"tls13 " + label
    return length.to_bytes(2, "big") + bytes([len(full)]) + full + bytes([len(context)]) + context

def record_nonce(iv, seq):
    padded = seq.to_bytes(len(iv), "big")
    return bytes(a ^ b for a, b in zip(iv, padded))
```
The label structure is TLS's own length-prefixed encoding, the same idea as the framing of net-250:
every variable-length field carries its length, so two different (label, context) pairs can never
produce the same bytes. For the nonce, XOR with a counter guarantees a different nonce for every
record under the same key, which AES-GCM absolutely requires: reusing a nonce with the same key
reveals the XOR of two plaintexts and lets an attacker forge tags. A connection must therefore
change keys (TLS 1.3 has a KeyUpdate message) long before the counter could wrap.
:::
:::

:::exercise [hard] Validating a certificate chain
Using the toy RSA and certificate helpers in the starter, write
`validate(chain, hostname, now, roots)`. `chain` is a list of certificates, leaf first, as a server
sends it; `roots` maps a subject name to a trusted root certificate. Return `"ok"`, or the **first**
problem found, checking in this order:

1. For each certificate in the chain, leaf first: if `now` is outside `not_before`..`not_after`
   (inclusive), return `"expired"`.
2. For each certificate in the chain, leaf first: find its issuer (the next certificate in the chain,
   or for the last one, `roots[cert["issuer"]]`; if there is no such root, return
   `"untrusted root"`). If the issuer's `is_ca` is false, return `"not a CA"`. If the signature does
   not verify with the issuer's public key, return `"bad signature"`.
3. If the host name does not match any of the leaf's `names`, return `"name mismatch"`. A name
   `*.x.y` matches exactly one extra label in front of `x.y`. Compare case-insensitively.

```python starter
import hashlib, json

M61, M89, M107, M127 = 2**61 - 1, 2**89 - 1, 2**107 - 1, 2**127 - 1

def make_key(p, q, e=65537):
    n = p * q
    return (n, e), (n, pow(e, -1, (p - 1) * (q - 1)))

def H(data, n):
    return int.from_bytes(hashlib.sha256(data).digest(), "big") % n

def sign(priv, data):
    return pow(H(data, priv[0]), priv[1], priv[0])

def verify(pub, data, sig):
    return pow(sig, pub[1], pub[0]) == H(data, pub[0])

def tbs(cert):
    return json.dumps({k: v for k, v in cert.items() if k != "sig"}, sort_keys=True).encode()

def issue(subject, names, pub, issuer, issuer_priv, is_ca, not_before=2025, not_after=2027):
    cert = {"subject": subject, "names": names, "pub": pub, "issuer": issuer,
            "is_ca": is_ca, "not_before": not_before, "not_after": not_after}
    cert["sig"] = sign(issuer_priv, tbs(cert))
    return cert

def validate(chain, hostname, now, roots):
    pass
```

```python tests
root_pub, root_priv = make_key(M61, M89)
int_pub, int_priv = make_key(M89, M107)
srv_pub, srv_priv = make_key(M107, M127)
root = issue("Root", [], root_pub, "Root", root_priv, True, 2020, 2040)
inter = issue("Inter", [], int_pub, "Root", root_priv, True, 2024, 2030)
leaf = issue("site", ["www.bank.example", "*.api.bank.example"], srv_pub, "Inter", int_priv, False)
roots = {"Root": root}

assert validate([leaf, inter], "www.bank.example", 2026, roots) == "ok"
assert validate([leaf, inter], "WWW.Bank.Example", 2026, roots) == "ok"
assert validate([leaf, inter], "eu.api.bank.example", 2026, roots) == "ok"
assert validate([leaf, inter], "a.eu.api.bank.example", 2026, roots) == "name mismatch"
assert validate([leaf, inter], "api.bank.example", 2026, roots) == "name mismatch"
assert validate([leaf, inter], "bank.example", 2026, roots) == "name mismatch"
assert validate([leaf, inter], "www.bank.example", 2028, roots) == "expired"
assert validate([leaf, inter], "www.bank.example", 2026, {}) == "untrusted root"
assert validate([leaf], "www.bank.example", 2026, roots) == "untrusted root", "missing intermediate"
forged = dict(leaf, names=["www.mallory.example"])
assert validate([forged, inter], "www.mallory.example", 2026, roots) == "bad signature"
# a leaf certificate used as if it were a CA
evil_pub, evil_priv = make_key(M61, M127)
evil = issue("evil", ["www.other.example"], evil_pub, "site", srv_priv, False)
assert validate([evil, leaf, inter], "www.other.example", 2026, roots) == "not a CA"
```

:::hint
Do the date loop first over the whole chain. In the signature loop, use
`issuer = chain[i + 1] if i + 1 < len(chain) else roots.get(cert["issuer"])`. For names, lower-case
both sides; for a pattern starting with `*.`, split the host name at its first dot and compare the
rest with the pattern after `*.`, also requiring the first label to be non-empty.
:::

:::solution
```python
import hashlib, json

M61, M89, M107, M127 = 2**61 - 1, 2**89 - 1, 2**107 - 1, 2**127 - 1

def make_key(p, q, e=65537):
    n = p * q
    return (n, e), (n, pow(e, -1, (p - 1) * (q - 1)))

def H(data, n):
    return int.from_bytes(hashlib.sha256(data).digest(), "big") % n

def sign(priv, data):
    return pow(H(data, priv[0]), priv[1], priv[0])

def verify(pub, data, sig):
    return pow(sig, pub[1], pub[0]) == H(data, pub[0])

def tbs(cert):
    return json.dumps({k: v for k, v in cert.items() if k != "sig"}, sort_keys=True).encode()

def issue(subject, names, pub, issuer, issuer_priv, is_ca, not_before=2025, not_after=2027):
    cert = {"subject": subject, "names": names, "pub": pub, "issuer": issuer,
            "is_ca": is_ca, "not_before": not_before, "not_after": not_after}
    cert["sig"] = sign(issuer_priv, tbs(cert))
    return cert

def name_matches(pattern, host):
    pattern, host = pattern.lower(), host.lower()
    if pattern.startswith("*."):
        first, dot, rest = host.partition(".")
        return bool(first) and bool(dot) and rest == pattern[2:]
    return pattern == host

def validate(chain, hostname, now, roots):
    for cert in chain:
        if not cert["not_before"] <= now <= cert["not_after"]:
            return "expired"
    for i, cert in enumerate(chain):
        issuer = chain[i + 1] if i + 1 < len(chain) else roots.get(cert["issuer"])
        if issuer is None:
            return "untrusted root"
        if not issuer["is_ca"]:
            return "not a CA"
        if not verify(issuer["pub"], tbs(cert), cert["sig"]):
            return "bad signature"
    if not any(name_matches(n, hostname) for n in chain[0]["names"]):
        return "name mismatch"
    return "ok"
```
Each check closes a real attack. Without the CA flag check, the owner of *any* valid certificate
could sign certificates for any other site with its own key: this was a real bug, found in Internet
Explorer's certificate checking in 2002 and again in Apple's iOS in 2011 (the "basicConstraints"
bug), and the last test is exactly that attack. Without the name check, any valid certificate would do. Without dates, a stolen key from an
expired certificate would work for ever. The "missing intermediate" test shows why servers must send
the full chain. Real validators also check revocation, key usage, name constraints and path length
limits, and build paths more flexibly, since a chain may have alternative routes to different roots.
:::
:::

:::exercise [hard] A record layer that catches tampering, replay and reordering
Using the toy AEAD in the starter (a stand-in for AES-GCM), write `class RecordLayer` with
`protect(data)` and `unprotect(record)`. A protected record is the 5-byte header
(type 23, version `03 03`, length of the ciphertext) followed by `seal(key, nonce, data + b"\x17",
header)`, where the nonce is `record_nonce(iv, seq)` and `seq` counts records in this direction from
0. `unprotect` must rebuild the nonce from its own counter, open the record (with the header as
associated data), strip the final content-type byte and return the data; on any failure it raises
`ValueError`. Each side keeps its own counter, which only advances on success.

```python starter
import hashlib, hmac, struct

def _keystream(key, nonce, n):
    out, counter = b"", 0
    while len(out) < n:
        out += hmac.new(key, b"enc" + nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        counter += 1
    return out[:n]

def seal(key, nonce, plaintext, aad):
    ct = bytes(a ^ b for a, b in zip(plaintext, _keystream(key, nonce, len(plaintext))))
    tag = hmac.new(key, b"mac" + nonce + aad + ct, hashlib.sha256).digest()[:16]
    return ct + tag

def open_sealed(key, nonce, sealed, aad):
    ct, tag = sealed[:-16], sealed[-16:]
    good = hmac.new(key, b"mac" + nonce + aad + ct, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, good):
        raise ValueError("authentication failed")
    return bytes(a ^ b for a, b in zip(ct, _keystream(key, nonce, len(ct))))

def record_nonce(iv, seq):
    return bytes(a ^ b for a, b in zip(iv, seq.to_bytes(len(iv), "big")))

class RecordLayer:
    def __init__(self, key, iv):
        self.key, self.iv = key, iv
        self.send_seq = 0
        self.recv_seq = 0

    def protect(self, data):
        pass

    def unprotect(self, record):
        pass
```

```python tests
key, iv = bytes(range(16)), bytes(range(100, 112))
alice, bob = RecordLayer(key, iv), RecordLayer(key, iv)
r0, r1, r2 = alice.protect(b"GET / HTTP/1.1"), alice.protect(b"second"), alice.protect(b"")
assert r0[:3] == b"\x17\x03\x03" and struct.unpack("!H", r0[3:5])[0] == len(r0) - 5
assert len(r0) == 5 + 14 + 1 + 16, "data + content type byte + 16-byte tag"
assert b"GET" not in r0, "the data must be encrypted"
assert bob.unprotect(r0) == b"GET / HTTP/1.1"

def rejects(layer, record):
    try:
        layer.unprotect(record)
    except ValueError:
        return True
    return False

assert rejects(bob, r0), "a replayed record must fail"
assert rejects(bob, r2), "a record out of order must fail"
flipped = r1[:8] + bytes([r1[8] ^ 1]) + r1[9:]
assert rejects(bob, flipped), "a modified record must fail"
assert bob.unprotect(r1) == b"second", "failures must not advance the counter"
assert bob.unprotect(r2) == b""
assert rejects(RecordLayer(bytes(16), iv), alice.protect(b"x")), "wrong key"
```

:::hint
`protect`: build `inner = data + b"\x17"`, the header with length `len(inner) + 16`, then
`seal(self.key, record_nonce(self.iv, self.send_seq), inner, header)`, then increment the counter.
`unprotect`: split the header from the body, check the type and length, open with the nonce from
`self.recv_seq` (letting `open_sealed` raise), and only then increment the counter and strip the
last byte.
:::

:::solution
```python
import hashlib, hmac, struct

def _keystream(key, nonce, n):
    out, counter = b"", 0
    while len(out) < n:
        out += hmac.new(key, b"enc" + nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        counter += 1
    return out[:n]

def seal(key, nonce, plaintext, aad):
    ct = bytes(a ^ b for a, b in zip(plaintext, _keystream(key, nonce, len(plaintext))))
    tag = hmac.new(key, b"mac" + nonce + aad + ct, hashlib.sha256).digest()[:16]
    return ct + tag

def open_sealed(key, nonce, sealed, aad):
    ct, tag = sealed[:-16], sealed[-16:]
    good = hmac.new(key, b"mac" + nonce + aad + ct, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, good):
        raise ValueError("authentication failed")
    return bytes(a ^ b for a, b in zip(ct, _keystream(key, nonce, len(ct))))

def record_nonce(iv, seq):
    return bytes(a ^ b for a, b in zip(iv, seq.to_bytes(len(iv), "big")))

class RecordLayer:
    def __init__(self, key, iv):
        self.key, self.iv = key, iv
        self.send_seq = 0
        self.recv_seq = 0

    def protect(self, data):
        inner = data + b"\x17"                       # real content type, hidden inside
        header = struct.pack("!BHH", 23, 0x0303, len(inner) + 16)
        body = seal(self.key, record_nonce(self.iv, self.send_seq), inner, header)
        self.send_seq += 1
        return header + body

    def unprotect(self, record):
        header, body = record[:5], record[5:]
        if len(header) < 5:
            raise ValueError("short record")
        ctype, version, length = struct.unpack("!BHH", header)
        if ctype != 23 or version != 0x0303 or length != len(body) or length < 17:
            raise ValueError("bad record header")
        inner = open_sealed(self.key, record_nonce(self.iv, self.recv_seq), body, header)
        self.recv_seq += 1                           # only after successful authentication
        return inner[:-1]
```
The sender never transmits the sequence number, yet replay and reordering are caught: the receiver
opens record $i$ with nonce $i$, and a record sealed under any other nonce fails authentication.
Advancing the counter only on success matters for this exercise's tests; real TLS goes further and
closes the whole connection with an alert on the first failure, since any failure means an attack
or a bug. Putting the header in the associated data means the length field cannot be altered either.
Hiding the real content type inside the encryption is a TLS 1.3 improvement: an observer cannot even
tell a handshake message from application data once encryption starts.
:::
:::

:::summary
- TLS gives **confidentiality**, **integrity** and **authentication** against an attacker who controls the network; it does not hide addresses, sizes or timing. Use TLS 1.3 (or 1.2); older versions are deprecated.
- **Diffie-Hellman** lets two parties agree on a secret in public, but only **signatures** tied to **certificates** stop a man in the middle. Clients validate the chain to a trusted root: signatures, dates, CA flags and host name.
- The **TLS 1.3 handshake** takes one round trip: ClientHello and ServerHello exchange key shares; the server's Certificate, **CertificateVerify** (a signature over the transcript) and **Finished** (an HMAC over it) authenticate the exchange.
- **HKDF** (Extract, then Expand with labels) derives every key from the DH secret and the transcript hash, separately for each direction and phase.
- **Records** are AEAD-encrypted with a nonce from the IV and an implicit sequence number, so tampering, replay and reordering are detected.
- Ephemeral keys give **forward secrecy**; **resumption** with a PSK saves work, and **0-RTT** saves a round trip but can be replayed. Never disable verification, and never write your own crypto.
:::
