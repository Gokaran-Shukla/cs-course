---
title: "Project: RSA from scratch"
---

Every time you open a secure website, your computer uses public-key cryptography, and for forty
years the best-known public-key system has been RSA. In this project you build a complete, working
RSA library from nothing but the number theory of lesson 7: Euclid's algorithm, modular inverses,
fast exponentiation, Fermat's theorem and the Chinese remainder theorem. You will generate keys with
primes of hundreds of digits, encrypt and decrypt messages, sign them, speed up decryption with the
CRT, and prove that it all works. Build it yourself first; a reference solution is at the very end,
folded away.

:::warning This is for learning, not for protecting secrets
What you build here is **textbook RSA**. It is mathematically correct but not safe to use: real
systems add randomised padding, constant-time arithmetic and many other defences, and even small
mistakes in those make them breakable. The stretch goals show some of the attacks. For real data,
use a vetted library such as the Python package **cryptography**.
:::

## What you'll build

A Python module, `rsa.py`, and a short written proof. A session with the finished module might look
like this:

```text
>>> public, private = generate_keypair(1024)
>>> public["n"].bit_length()
1024
>>> c = encrypt(42, public)
>>> decrypt(c, private)
42
>>> blocks = encrypt_text("Meet me at noon.", public)
>>> decrypt_text(blocks, private)
'Meet me at noon.'
>>> s = sign("I owe you 10 pounds", private)
>>> verify("I owe you 10 pounds", s, public), verify("I owe you 1000 pounds", s, public)
(True, False)
```

## Specification

Use only plain Python integers and the standard library modules `secrets` (for random numbers) and,
in milestone 8 only, `hashlib`. Do **not** use `math.gcd`, `pow` with three arguments, `pow(a, -1, n)`,
`sympy` or any other ready-made number theory in `rsa.py`: writing those is the point. (You may use
them in your **tests**, to check your own functions.) Your module must provide:

1. `gcd(a, b)`, `ext_gcd(a, b)` returning `(g, x, y)` with `a*x + b*y == g`, and `mod_inverse(a, n)`
   raising `ValueError` when no inverse exists.
2. `mod_pow(a, e, m)`: $a^e \bmod m$ by square-and-multiply.
3. `is_probable_prime(n, rounds=40)`: the **Miller–Rabin** test (described in the leads). It must
   return `False` for every Carmichael number and `True` for every prime.
4. `random_prime(bits)`: a random probable prime with exactly `bits` bits.
5. `generate_keypair(bits=1024, e=65537)`: returns `(public, private)`, where `public` holds `n` and `e`,
   and `private` holds `n`, `d`, `p`, `q` and the CRT values of milestone 7. The modulus `n` must
   have exactly `bits` bits, with $p \ne q$ and $\gcd(e, \varphi(n)) = 1$.
6. `encrypt(m, public)` for integers $0 \le m < n$ (raise `ValueError` otherwise) and
   `decrypt(c, private)`.
7. `decrypt_crt(c, private)`: the same result as `decrypt`, computed with the CRT.
8. `encrypt_text(text, public)` returning a list of integers, and `decrypt_text(blocks, private)`,
   so that any Unicode string, of any length, survives the round trip.
9. `sign(message, private)` and `verify(message, signature, public)` for strings.
10. **A written proof** (a page of Markdown or LaTeX) that $(m^e)^d \equiv m \pmod n$ for **every**
    $0 \le m < n$, including the messages that share a factor with $n$.

## Leads

**First step.** Before writing any library code, do one RSA example **by hand** with tiny primes, say
$p = 5$, $q = 11$, $e = 3$: compute $n$, $\varphi(n)$ and $d$, encrypt $m = 8$ and decrypt it again.
Then build the module one milestone at a time, testing each function against Python's built-ins
before moving on. If decryption fails at the end, you will then know that the parts are right and
the bug is in how they are put together.

### Milestone 1: the arithmetic core

Write `gcd`, `ext_gcd`, `mod_inverse` and `mod_pow`, which you met in lesson 7's exercises.

:::hint
Test each against the built-in it replaces, on a few thousand random inputs: `math.gcd`,
`pow(a, -1, n)` and `pow(a, e, m)`. Include edge cases: a zero argument, `m = 1`, a negative `a` in
`mod_inverse`, and numbers with hundreds of digits. Remember that `ext_gcd` can return a negative
coefficient, so reduce it modulo `n`.
:::

### Milestone 2: the toy key

Check the classic toy example: $p = 61$, $q = 53$, $e = 17$.

:::hint
You should get $n = 3233$, $\varphi(n) = 3120$ and $d = 2753$, and the message 65 should encrypt to
2790. Then check every message $0 \le m < 3233$: they should **all** decrypt correctly, including
the multiples of 61 and 53, which already hints at milestone 10.
:::

### Milestone 3: is it prime?

Real keys need primes of 512 bits or more; trial division would take longer than the age of the
universe. Lesson 7's Fermat test is fast but fooled by Carmichael numbers. Use **Miller–Rabin**.

:::hint
Write $n - 1 = 2^s t$ with $t$ odd. For a random base $a$, compute $x = a^t \bmod n$ and then square it
up to $s - 1$ times. If $n$ is prime, the sequence $a^t, a^{2t}, \dots, a^{2^s t} = a^{n-1}$ ends in 1
(Fermat), and since the only square roots of 1 modulo a prime are $\pm 1$ (Euclid's lemma applied to
$(x - 1)(x + 1)$), either $x$ starts at 1 or the value $n - 1$ appears before the 1. If neither happens,
$a$ is a **witness** that $n$ is composite. At least three quarters of all bases are witnesses for any
odd composite $n$, so 40 rounds leave an error chance below $4^{-40}$. First divide by a few hundred
small primes: it is fast and rejects most candidates immediately.
:::

### Milestone 4: random primes

Generate random odd numbers of the right size until one passes the test.

:::hint
`secrets.randbits(k)` gives a random `k`-bit number, possibly with leading zeros. Force the top bit
(and, to make $n = pq$ come out with exactly twice as many bits, the top **two** bits) and the bottom
bit to be 1 with `|`. By the prime number theorem, about one in $\ln(2^{512}) \approx 355$ numbers near
$2^{512}$ is prime, so about one odd candidate in 177: a few hundred tests at most. Use `secrets`, not
`random`, whose output can be predicted from earlier outputs.
:::

### Milestone 5: key generation

Put it together: two primes, $n$, $\varphi(n)$ and $d$.

:::hint
Loop until $p \ne q$ and $\gcd(e, \varphi(n)) = 1$; with $e = 65537$ the second condition fails only
when $p - 1$ or $q - 1$ is a multiple of 65537 (65537 is prime), which is rare but must be handled.
Then $d$ is `mod_inverse(e, phi)`. Check: `e * d % phi == 1` and `n.bit_length() == bits`.
:::

### Milestone 6: encrypt and decrypt

Each is one line of `mod_pow`. Then test with many random messages and several key sizes.

:::hint
Reject messages outside $0 \le m < n$: a larger $m$ would come back as $m \bmod n$, silently losing
information. Time `decrypt` for 1024- and 2048-bit keys; it is slower than `encrypt` because $d$ has
about as many bits as $n$, while $e = 65537 = 2^{16} + 1$ needs only 17 squarings and 2 multiplications.
:::

### Milestone 7: faster decryption with the CRT

Compute $m_p = c^{d_p} \bmod p$ and $m_q = c^{d_q} \bmod q$, with $d_p = d \bmod (p - 1)$ and
$d_q = d \bmod (q - 1)$, and combine them.

:::hint
Why the smaller exponents are allowed: by Fermat, exponents modulo $p$ can be reduced modulo $p - 1$
(think about the case $p \mid c$ separately). To combine, you want the $m$ in `range(n)` with
$m \equiv m_p \pmod p$ and $m \equiv m_q \pmod q$. The CRT construction of lesson 7 works; a
slicker form, **Garner's formula**, is $m = m_q + q \cdot \bigl(q^{-1}(m_p - m_q) \bmod p\bigr)$.
Store $d_p$, $d_q$ and $q^{-1} \bmod p$ in the private key. Compare the speed with `decrypt`: in
pure Python expect two to four times faster.
:::

### Milestone 8: text and signatures

Convert text to numbers, split long texts into blocks smaller than $n$, and add signatures.

:::hint
`text.encode("utf-8")` gives bytes, and `int.from_bytes(b, "big")` turns bytes into an integer.
Watch out: leading zero bytes disappear in that conversion, so put a marker byte such as `b"\x01"`
in front of each block and remove it after decrypting (`m.to_bytes(length, "big")`). A block of $k$
bytes plus the marker must stay below $n$, so take $k$ a little under `n.bit_length() // 8`. For
signatures, compute a fingerprint of the message, `int.from_bytes(hashlib.sha256(...).digest(), "big")`,
reduce it modulo $n$, and "decrypt" it with the private key; anyone can check it by "encrypting"
the signature with the public key.
:::

### Milestone 9: the proof

Write out why decryption works for every message.

:::hint
Show $m^{ed} \equiv m$ modulo $p$ and modulo $q$ separately, then use the CRT (or simply that $p$ and
$q$ both divide $m^{ed} - m$, and they are different primes). Modulo $p$ there are two cases. If
$p \nmid m$, write $ed = 1 + k(p-1)(q-1)$ and use Fermat. If $p \mid m$, both sides are $0$ modulo $p$.
Your milestone 2 check over all 3233 messages is the experimental evidence; the proof covers every
key at once.
:::

## How to test

Write the tests in a separate file, `test_rsa.py`, and keep them: run them after every change.
Here, the built-ins and `sympy` are allowed, because they check your code rather than replace it.

| Test | What to check | Expected |
|---|---|---|
| Arithmetic core | `gcd`, `ext_gcd`, `mod_inverse`, `mod_pow` against `math.gcd` and `pow` on 1,000 random inputs | all equal; `mod_inverse(4, 12)` raises `ValueError` |
| Toy key | $p = 61$, $q = 53$, $e = 17$ | $d = 2753$; $65 \mapsto 2790 \mapsto 65$; all 3233 messages round-trip |
| Primality | `is_probable_prime(n)` against `sympy.isprime(n)` for 10,000 random $n$ below $10^{12}$ | always equal |
| Hard cases | Carmichael numbers 561, 1105, 1729; the base-2 pseudoprime 341; 0, 1, 2, 3, 4 | correct answers |
| Large primes | $2^{127} - 1$ and $2^{521} - 1$ (both prime); $(2^{127} - 1)(2^{89} - 1)$ | `True`, `True`, `False` |
| Key sizes | `generate_keypair(b)` for $b$ = 512, 1024, 2048 | `n.bit_length() == b`, $ed \equiv 1 \pmod{\varphi(n)}$ |
| Round trip | 100 random $m$ per key size | `decrypt(encrypt(m)) == m == decrypt_crt(encrypt(m))` |
| Shared factor | $m = p$, $m = 2q$, $m = 0$, $m = n - 1$ | all round-trip |
| Text | empty string, one character, a long text with accents and emoji, text containing `"\x00"` | exact round trip |
| Signatures | sign one message, verify it and an altered one | `True`, then `False` |
| Bad input | `encrypt(n, public)`, `encrypt(-1, public)` | `ValueError` |

The "shared factor" row is the one that catches incorrect proofs turned into incorrect code: Euler's
theorem alone does not cover these messages, but RSA still works for them. In the browser, Python
runs several times slower than on a desktop, so test with 512- and 1024-bit keys there and keep
2048-bit keys for a local machine.

## Stretch goals

* **Why textbook RSA is broken: malleability.** Show that from a ciphertext $c$ of $m$ anyone can make
  a ciphertext of $2m$ without knowing $m$ (multiply by $2^e$). Then read about **OAEP** padding
  (Bellare and Rogaway, *Optimal Asymmetric Encryption*, 1994) and explain how randomness stops this.
* **Håstad's broadcast attack.** If the same message is sent with $e = 3$ to three people with
  different moduli, the CRT recovers $m^3$ as an ordinary integer, and an integer cube root gives $m$.
  Implement it, with your own integer cube root by binary search.
* **Fermat factorisation.** If $p$ and $q$ are too close together, $n = a^2 - b^2$ with $a$ just above
  $\sqrt n$. Generate such a "bad" key and factor it in a few steps. Use `math.isqrt`.
* **Shared primes in the wild.** Two keys that accidentally share a prime are both broken by one gcd.
  Generate a hundred keys with a deliberately weak random generator, find the shared primes with your
  `gcd`, and read *Mining Your Ps and Qs* (Heninger and others, 2012), which found such keys on the
  internet.
* **Wiener's attack.** A private exponent $d$ below about $n^{1/4}$ can be recovered from $(n, e)$
  alone, using the continued fraction of $e/n$. Read Dan Boneh's survey *Twenty Years of Attacks on the
  RSA Cryptosystem* and implement it.
* **Constant time.** Square-and-multiply does an extra multiplication for each 1 bit of $d$, so its
  running time leaks information about $d$ (Paul Kocher, 1996, *Timing Attacks on Implementations of
  Diffie-Hellman, RSA, DSS, and Other Systems*). Implement the **Montgomery ladder**, which does the
  same work for every bit.

:::challenge Build your own
The same handful of ideas, gcds, inverses, fast powers and the CRT, run most of public-key
cryptography and much of computational number theory. Here are directions to take them further, from
a weekend project to open research. Each comes with a lead.

1. **Diffie–Hellman key exchange.** Two people agree on a secret over a public channel using only
   $g^a \bmod p$ (Diffie and Hellman, *New Directions in Cryptography*, 1976). *Lead:* use the 2048-bit
   prime of the MODP group 14 in RFC 3526 with $g = 2$; first milestone: two simulated parties, Alice
   and Bob, compute the same shared secret, and an eavesdropper who sees only the public values cannot
   recompute it without solving a discrete logarithm.
2. **Discrete logarithms.** Breaking Diffie–Hellman means finding $x$ from $g^x \bmod p$. *Lead:*
   implement Shanks's **baby-step giant-step** algorithm, which takes about $\sqrt p$ steps, using a
   dictionary; then read about **Pohlig–Hellman**, which is fast when $p - 1$ has only small prime
   factors, and use your CRT to combine its pieces. First milestone: solve $3^x \equiv 13 \pmod{17}$, then a
   40-bit instance.
3. **Factoring.** RSA's security is a bet that factoring is hard. *Lead:* implement **Pollard's rho**
   method (iterate $x \mapsto x^2 + 1 \bmod n$ and take gcds of differences, with Floyd's cycle
   detection) and time it on products of two primes of 20, 25 and 30 bits; then read Carl Pomerance's
   article *A Tale of Two Sieves* (1996) on the quadratic and number field sieves, which hold the
   factoring records (RSA-250, 829 bits, was factored in 2020 with the CADO-NFS software).
4. **Secret sharing.** Split a secret into $n$ shares so that any $k$ of them recover it and fewer
   reveal nothing (Adi Shamir, *How to Share a Secret*, 1979). *Lead:* choose a random polynomial of
   degree $k - 1$ over $\mathbb{Z}_p$ with the secret as its constant term, hand out its values at
   $1, \dots, n$, and recover the secret by **Lagrange interpolation** at 0, where each division is a
   multiplication by your `mod_inverse`. First milestone: a 3-of-5 scheme.
5. **Elliptic curves.** Modern systems mostly use elliptic-curve cryptography, which gets the same
   security as RSA with keys about a tenth the size. *Lead:* read the first chapter of Silverman and
   Tate's *Rational Points on Elliptic Curves*, or the chapter on elliptic curves in Jean-Philippe
   Aumasson's *Serious Cryptography*; implement point addition on $y^2 = x^3 + ax + b$ over
   $\mathbb{Z}_p$ (the slope needs `mod_inverse`), then scalar multiplication by double-and-add, which
   is square-and-multiply in disguise. First milestone: Diffie–Hellman on the curve **secp256k1**.
6. **After RSA: the quantum threat.** Peter Shor's algorithm (1994) would factor $n$ in polynomial time
   on a large quantum computer, by finding the period of $a^x \bmod n$ (a problem you can already state
   with this module's tools). The response is **post-quantum cryptography**: in 2024 NIST standardised
   **ML-KEM** (formerly Kyber, FIPS 203), built on the **learning with errors** problem. *Lead:* read
   Oded Regev's survey *The Learning with Errors Problem* and implement his toy public-key scheme that
   encrypts one bit with vectors modulo a prime $q$, using NumPy; first milestone: show that decryption
   succeeds while the noise stays below $q/4$. The quantum side is covered in this course's
   quantum computing track.
:::

## Reference solution

Only open this after you have a working module of your own, with tests. Compare the structure and
the edge cases rather than the exact code.

:::solution Show a reference solution
```python
"""Textbook RSA from scratch. For learning only: never use it to protect real data."""
import hashlib
import secrets

# ---------- number theory (lesson 7) ----------

def gcd(a, b):
    while b:
        a, b = b, a % b
    return a

def ext_gcd(a, b):
    old_r, r, old_x, x, old_y, y = a, b, 1, 0, 0, 1
    while r:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_x, x = x, old_x - q * x
        old_y, y = y, old_y - q * y
    return old_r, old_x, old_y

def mod_inverse(a, n):
    g, x, _ = ext_gcd(a % n, n)
    if g != 1:
        raise ValueError(f"{a} has no inverse modulo {n}")
    return x % n

def mod_pow(a, e, m):
    result, a = 1 % m, a % m
    while e > 0:
        if e & 1:
            result = result * a % m
        a = a * a % m
        e >>= 1
    return result

# ---------- primes ----------

SMALL_PRIMES = [p for p in range(2, 1000) if all(p % d for d in range(2, int(p**0.5) + 1))]

def is_probable_prime(n, rounds=40):
    if n < 2:
        return False
    for p in SMALL_PRIMES:                 # quick trial division
        if n % p == 0:
            return n == p
    s, t = 0, n - 1                         # n - 1 = 2^s * t with t odd
    while t % 2 == 0:
        s, t = s + 1, t // 2
    for _ in range(rounds):
        a = 2 + secrets.randbelow(n - 3)    # a random base in [2, n - 2]
        x = mod_pow(a, t, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False                    # a is a witness: n is composite
    return True

def random_prime(bits):
    while True:
        # top two bits set (so p*q has exactly 2*bits bits), bottom bit set (odd)
        n = secrets.randbits(bits) | (0b11 << (bits - 2)) | 1
        if is_probable_prime(n):
            return n

# ---------- keys, encryption, decryption ----------

def generate_keypair(bits=1024, e=65537):
    """bits is the size of n. Returns (public, private)."""
    while True:
        p = random_prime(bits // 2)
        q = random_prime(bits - bits // 2)
        phi = (p - 1) * (q - 1)
        if p != q and gcd(e, phi) == 1:
            break
    n = p * q
    d = mod_inverse(e, phi)
    public = {"n": n, "e": e}
    private = {"n": n, "d": d, "p": p, "q": q,
               "dp": d % (p - 1), "dq": d % (q - 1), "qinv": mod_inverse(q, p)}
    return public, private

def encrypt(m, public):
    if not 0 <= m < public["n"]:
        raise ValueError("message must satisfy 0 <= m < n")
    return mod_pow(m, public["e"], public["n"])

def decrypt(c, private):
    return mod_pow(c, private["d"], private["n"])

def decrypt_crt(c, private):
    p, q = private["p"], private["q"]
    mp = mod_pow(c, private["dp"], p)       # c^d mod p, with the exponent reduced mod p - 1
    mq = mod_pow(c, private["dq"], q)
    h = private["qinv"] * (mp - mq) % p      # Garner's form of the CRT
    return mq + h * q

# ---------- text ----------

def block_size(n):
    return (n.bit_length() - 1) // 8 - 1     # bytes of text per block, leaving room for a marker byte

def encrypt_text(text, public):
    data = text.encode("utf-8")
    k = block_size(public["n"])
    blocks = [data[i:i + k] for i in range(0, len(data), k)]
    return [encrypt(int.from_bytes(b"\x01" + b, "big"), public) for b in blocks]

def decrypt_text(blocks, private):
    out = b""
    for c in blocks:
        m = decrypt_crt(c, private)
        out += m.to_bytes((m.bit_length() + 7) // 8, "big")[1:]   # drop the marker byte
    return out.decode("utf-8")

# ---------- signatures ----------

def digest(message, n):
    return int.from_bytes(hashlib.sha256(message.encode("utf-8")).digest(), "big") % n

def sign(message, private):
    return decrypt_crt(digest(message, private["n"]), private)

def verify(message, signature, public):
    return 0 <= signature < public["n"] and encrypt(signature, public) == digest(message, public["n"])
```

How it fits together:

* **Milestone 1** is lesson 7's exercises, unchanged. `mod_pow` starts from `1 % m` so that $m = 1$
  works, and `mod_inverse` reduces its input first so negative numbers work.
* **Primality** first tries 168 small primes, which rejects most random odd numbers at once, and then
  runs Miller–Rabin. The `for ... else` (prog-110) returns `False` only when the inner loop never
  reached $n - 1$: that base is a witness.
* **Key generation** sets the top two bits of each prime, so each prime is at least
  $\tfrac34 \cdot 2^{b}$ and the product of two of them is at least $\tfrac{9}{16} \cdot 2^{2b} \ge 2^{2b - 1}$:
  exactly $2b$ bits. It retries in the rare case that $e$ divides $p - 1$ or $q - 1$.
* **CRT decryption** uses Garner's formula. Because $0 \le h < p$ and $0 \le m_q < q$, the result
  $m_q + hq$ lies in `range(n)`, so no final reduction is needed.
* **Text** goes through UTF-8 bytes; the marker byte `\x01` keeps leading zero bytes, and the block
  size leaves a byte of room so every block is below $n$.
* **Signatures** sign a SHA-256 fingerprint reduced modulo $n$. `verify` also rejects out-of-range
  signatures. (Real signature schemes, such as RSA-PSS, add padding here too.)

**The proof (milestone 9).** Let $ed = 1 + k(p-1)(q-1)$ with $k \ge 0$. Modulo $p$: if $p \nmid m$,
Fermat gives $m^{p-1} \equiv 1$, so $m^{ed} = m \cdot (m^{p-1})^{k(q-1)} \equiv m$; if $p \mid m$,
both $m^{ed}$ and $m$ are $\equiv 0$. So $p \mid m^{ed} - m$, and in the same way $q \mid m^{ed} - m$.
Since $p$ and $q$ are different primes, $pq = n$ divides $m^{ed} - m$ (by unique factorisation, or the
CRT), so $m^{ed} \equiv m \pmod n$ for every $m$. Since $0 \le m < n$, decryption returns exactly $m$.
$\blacksquare$
:::
