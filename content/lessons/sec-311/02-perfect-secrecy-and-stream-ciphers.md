---
title: "Perfect secrecy and stream ciphers"
minutes: 95
objectives:
  - "State Shannon's definition of perfect secrecy and prove that the one-time pad achieves it"
  - "Prove that perfect secrecy needs at least as many keys as messages, and explain the practical cost"
  - "Break a two-time pad by crib dragging, and explain why the pad gives no integrity"
  - "Define a pseudorandom generator and distinguishing advantage, and build a stream cipher from one"
  - "Explain why linear generators such as LFSRs are insecure, and recover an LFSR from its output"
---

During the Second World War the Soviet Union protected its diplomatic and intelligence messages
with the one cipher that is provably unbreakable: the one-time pad. Under wartime pressure,
however, some pages of key material were printed twice. American codebreakers in a programme
later called Venona noticed, and over the following decades they partly decrypted nearly 3,000
messages, exposing spies inside the atomic bomb project. Nothing was wrong with the mathematics
of the pad. One rule had been broken: *one-time*. This lesson proves why the pad is perfect, why
perfection is so expensive, what happens when you cut the corner, and how every practical
stream cipher tries to get most of the benefit at a tiny fraction of the cost.

## What does "learns nothing" mean?

Lesson 1 said a secure cipher should make ciphertexts look like noise. In 1949 Claude Shannon
made this precise using probability (math-222). Treat the message $M$ as a random variable with
some distribution, chosen by the world (the attacker may even know it: perhaps "attack" is far
likelier than "retreat"). The key $K$ is uniform on $\mathcal{K}$ and independent of $M$. The
ciphertext $C = E_K(M)$ is then also a random variable.

:::definition Perfect secrecy (Shannon, 1949)
A cipher is **perfectly secret** if for every distribution of $M$, every message $m$ and every
ciphertext $c$ with $\Pr[C = c] > 0$:

$$
\Pr[M = m \mid C = c] = \Pr[M = m].
$$

Seeing the ciphertext does not change the attacker's beliefs about the message at all.
:::

An equivalent form is easier to check, because it does not mention the message distribution:

:::theorem Perfect indistinguishability
A cipher is perfectly secret if and only if for all messages $m_0, m_1$ and every ciphertext $c$,

$$
\Pr_K[E_K(m_0) = c] = \Pr_K[E_K(m_1) = c].
$$
:::

:::proof
($\Leftarrow$) Suppose the condition holds and write $q_c = \Pr_K[E_K(m) = c]$, which by
assumption is the same for every $m$. Because $K$ is independent of $M$,
$\Pr[C = c \mid M = m] = q_c$, and so $\Pr[C = c] = \sum_{m'} \Pr[M = m'] \, q_c = q_c$. By Bayes'
rule,

$$
\Pr[M = m \mid C = c] = \frac{\Pr[C = c \mid M = m] \Pr[M = m]}{\Pr[C = c]} = \frac{q_c \Pr[M = m]}{q_c} = \Pr[M = m].
$$

($\Rightarrow$) Take $M$ uniform on $\{m_0, m_1\}$. If $\Pr[C = c] > 0$, perfect secrecy and
Bayes give $\Pr[C = c \mid M = m_b] = \Pr[C = c]$ for both $b$, so the two probabilities are
equal; if $\Pr[C = c] = 0$ both are 0. $\blacksquare$
:::

In words: whatever two messages the attacker picks, the ciphertext is *distributed identically*
in both cases, so no test on the ciphertext can tell which was sent. This "indistinguishability"
view is the one modern cryptography generalises, and you will see it again for pseudorandom
generators below and for block ciphers in lesson 3.

## The one-time pad

Work with bit strings of length $n$ and write $\oplus$ for **exclusive or** (XOR): bitwise
addition modulo 2, so $0 \oplus 0 = 1 \oplus 1 = 0$ and $0 \oplus 1 = 1 \oplus 0 = 1$. XOR is
associative and commutative, $x \oplus x = 0$ and $x \oplus 0 = x$.

:::definition One-time pad (Vernam, 1917)
$\mathcal{M} = \mathcal{K} = \mathcal{C} = \{0,1\}^n$. Choose $K$ uniformly from $\{0,1\}^n$.
Encrypt by $E_k(m) = m \oplus k$ and decrypt by $D_k(c) = c \oplus k$.
:::

Correctness is one line: $(m \oplus k) \oplus k = m \oplus (k \oplus k) = m \oplus 0 = m$.

:::theorem
The one-time pad is perfectly secret.
:::

:::proof
Fix any $m$ and $c$ in $\{0,1\}^n$. Then $E_K(m) = c$ exactly when $K = m \oplus c$, a single
key, so $\Pr_K[E_K(m) = c] = 2^{-n}$. This does not depend on $m$, so by the theorem above the
pad is perfectly secret. $\blacksquare$
:::

In Python, bytes are lists of 8-bit numbers, and `^` is XOR. The `secrets` module draws from the
operating system's cryptographic random number generator; never use `random` for keys, because
its Mersenne Twister generator is predictable from its output.

```python run
import secrets

def xor(a: bytes, b: bytes) -> bytes:
    assert len(a) == len(b), "the pad must be as long as the message"
    return bytes(x ^ y for x, y in zip(a, b))

m = b"MEET AT NOON"
k = secrets.token_bytes(len(m))         # a fresh, uniformly random pad
c = xor(m, k)
print("key       ", k.hex())
print("ciphertext", c.hex())
print("decrypted ", xor(c, k))

# Perfect secrecy in action: for ANY other message of the same length there is a key
# that "decrypts" c to it. The ciphertext alone cannot rule anything out.
fake = b"RUN AWAY NOW"
k_fake = xor(c, fake)
print("with key", k_fake.hex(), "c decrypts to", xor(c, k_fake))
```

The last lines are the heart of it. Every plaintext of the right length is consistent with the
ciphertext, under exactly one key, and all keys are equally likely. So the ciphertext carries no
information about *which* plaintext was sent. (It does reveal the *length*; perfect secrecy is
defined for messages of one fixed length.)

## The price of perfection

Why not use the pad for everything? Shannon proved that its cost is unavoidable.

:::theorem Shannon's key-length theorem
If a cipher is perfectly secret then $|\mathcal{K}| \ge |\mathcal{M}|$.
:::

:::proof
Suppose $|\mathcal{K}| < |\mathcal{M}|$. Take $M$ uniform on $\mathcal{M}$ and pick any ciphertext
$c$ with $\Pr[C = c] > 0$. Let $\mathcal{D} = \{ D_k(c) : k \in \mathcal{K} \}$ be the set of
messages that $c$ could decrypt to. Then $|\mathcal{D}| \le |\mathcal{K}| < |\mathcal{M}|$, so some
message $m^\ast$ is not in $\mathcal{D}$. By correctness, no key encrypts $m^\ast$ to $c$, so
$\Pr[M = m^\ast \mid C = c] = 0 \ne 1/|\mathcal{M}| = \Pr[M = m^\ast]$. This contradicts perfect
secrecy. $\blacksquare$
:::

For $n$-bit messages, perfect secrecy needs at least $n$ bits of key, used for that message only.
Sharing a gigabyte of truly random key in advance, and destroying each part after use, was
possible for embassies with diplomatic couriers, but not for a billion people shopping online.

The pad has a second weakness that no amount of key fixes: it gives **no integrity**. Flipping
bit $i$ of the ciphertext flips bit $i$ of the plaintext, and the receiver cannot tell. An attacker
who knows (or guesses) the plaintext can change it to anything of the same length.

```python run
import secrets

def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

m = b"PAY ALICE 0100 DOLLARS"
k = secrets.token_bytes(len(m))
c = xor(m, k)

# The attacker does not know k, but guesses the message format.
known = b"PAY ALICE 0100 DOLLARS"
wanted = b"PAY ALICE 9900 DOLLARS"
c_forged = xor(c, xor(known, wanted))      # flip exactly the bits that differ
print(xor(c_forged, k))                    # the receiver decrypts...
```

This property is called **malleability**. It is why lesson 4 adds message authentication codes
and lesson 5 combines them with encryption.

## Using a pad twice

If the same key encrypts two messages, it cancels out:

$$
c_1 \oplus c_2 = (m_1 \oplus k) \oplus (m_2 \oplus k) = m_1 \oplus m_2 .
$$

The attacker now holds the XOR of two plaintexts, with no key in the way. Natural language is so
redundant that $m_1 \oplus m_2$ usually determines both messages. Two tricks do most of the work:

* **Crib dragging.** Guess a word likely to appear in one message (a **crib**, such as ` the `),
  XOR it into $m_1 \oplus m_2$ at every position, and look for positions where the result is
  readable text: that is a fragment of the other message.
* **Spaces.** In ASCII, a space is `0x20`, and XORing a letter with `0x20` flips its case. So
  where $m_1 \oplus m_2$ contains a letter, one message probably had a space there.

:::example Crib dragging a two-time pad
**Problem.** Two messages of 36 bytes were encrypted with the same pad. You have both ciphertexts.
Recover as much as you can.

**Plan.** Compute $x = c_1 \oplus c_2 = m_1 \oplus m_2$. Drag the crib ` the ` along $x$ and keep
positions where the XOR gives printable lower-case text or spaces. Then extend the fragments.

**Solution.**

```python run
import secrets

def xor(a, b):
    return bytes(p ^ q for p, q in zip(a, b))

m1 = b"meet me by the north gate after dark"
m2 = b"the password tonight is the old song"
k = secrets.token_bytes(36)
c1, c2 = xor(m1, k), xor(m2, k)          # the mistake: k used twice

x = xor(c1, c2)                           # = m1 XOR m2; the key is gone
crib = b" the "
for pos in range(len(x) - len(crib) + 1):
    piece = xor(x[pos:pos + len(crib)], crib)
    if all(ch == 32 or 97 <= ch <= 122 for ch in piece):
        print(f"position {pos:2d}: other message has {piece!r}")
```

1. At each position, if one message contains ` the ` there, the other message's bytes appear.
2. Readable output marks the likely positions; nonsense positions are filtered out.
3. Each hit gives a fragment of *one* message and tells you the other message has ` the ` at
   the same place. Guessing how the fragments continue (a new, longer crib) extends both
   messages at once, which is how Venona's analysts worked, by hand.

**Check.** The output does not depend on the random key at all. The two true positions of
` the ` (10 in `m1`, 23 in `m2`) both appear, revealing `rd to` from `m2` (part of
`password tonight`) and `te af` from `m1` (part of `gate after`). Position 27 is a false
positive: `foas ` happens to be lower-case letters by chance. Longer cribs remove such hits. Because the
key never appears, it does not matter how random it was: the pad's security is gone the moment
it is reused.
:::

## Pseudorandom generators and stream ciphers

Shannon's theorem says we cannot have perfect secrecy with short keys. The modern escape is to
weaken the attacker, not the definition: assume the attacker runs an **efficient** algorithm
(polynomial time in a security parameter) and allow them a **negligible** chance of success, one
that shrinks faster than $1/\text{poly}$, such as $2^{-128}$.

:::definition Pseudorandom generator and advantage
A **pseudorandom generator** (PRG) is an efficient deterministic function
$G : \{0,1\}^s \to \{0,1\}^n$ with $n > s$. A **distinguisher** is an algorithm $A$ that reads an
$n$-bit string and outputs 0 or 1. Its **advantage** against $G$ is

$$
\mathrm{Adv}(A) = \Bigl| \Pr_{S \leftarrow \{0,1\}^s}[A(G(S)) = 1] - \Pr_{R \leftarrow \{0,1\}^n}[A(R) = 1] \Bigr| .
$$

$G$ is **secure** if every efficient distinguisher has negligible advantage.
:::

A secure PRG's output cannot be told apart from true randomness by any feasible test.
(Statistical tests such as "about half the bits are 1" are just particular distinguishers.)

A **stream cipher** uses a short key $k$ to generate a long **keystream** $G(k)$ and XORs it with
the message, exactly like a pad: $E_k(m) = m \oplus G(k)$. It is not perfectly secret (it cannot
be, by Shannon), but if $G$ is secure, any attacker who could learn something about $m$ from
$m \oplus G(k)$ could be turned into a distinguisher for $G$: feed it either $G(k)$ or a truly
random pad and see whether it succeeds. This argument, a **reduction**, is the shape of nearly
every security proof in modern cryptography.

To encrypt many messages with one key without making a two-time pad, the generator also takes a
**nonce** ("number used once"), sent in the clear: the keystream is $G(k, \text{nonce})$, and the
nonce must never repeat under the same key. The stream cipher **ChaCha20** works this way, as
does AES in counter mode (lesson 3). Here is a toy generator built from the SHA-256 hash function
(lesson 4) in counter mode. It illustrates the structure only.

```python run
import hashlib, secrets

def keystream(key: bytes, nonce: bytes, n: int) -> bytes:
    """TOY generator for learning: SHA-256(key || nonce || counter), block after block.
    Real systems use a vetted stream cipher such as ChaCha20 from a vetted library."""
    out = b""
    counter = 0
    while len(out) < n:
        out += hashlib.sha256(key + nonce + counter.to_bytes(8, "big")).digest()
        counter += 1
    return out[:n]

def encrypt(key, nonce, m):
    return bytes(a ^ b for a, b in zip(m, keystream(key, nonce, len(m))))

key = secrets.token_bytes(32)                 # 256-bit key, shared in advance
for msg in [b"first message", b"second message, a bit longer"]:
    nonce = secrets.token_bytes(12)           # fresh for every message
    c = encrypt(key, nonce, msg)
    print(nonce.hex(), c.hex(), encrypt(key, nonce, c))   # decryption = encryption
```

A 32-byte key now protects as many messages as we like, provided the nonces never repeat.
Repeat one, and you have a two-time pad again.

## Linear generators: random-looking is not enough

For decades a popular generator in hardware was the **linear feedback shift register** (LFSR): an
$n$-bit register $s_0, \dots, s_{n-1}$. At each step it outputs $s_0$, computes a feedback bit as
the XOR of the bits at some **tap** positions, shifts left and appends the feedback bit. The
output sequence obeys a linear recurrence over $\mathbb{F}_2$ (arithmetic modulo 2):

$$
s_{t+n} = \bigoplus_{i \in T} s_{t+i} \qquad \text{for all } t \ge 0 .
$$

With well-chosen taps (a *primitive* feedback polynomial) an $n$-bit LFSR cycles through all
$2^n - 1$ non-zero states, and its output passes simple statistical tests beautifully: balanced
bits, balanced runs. Yet it is useless as a cryptographic generator, because it is **linear**.

```python run
def lfsr(state, taps, nbits):
    s = list(state)
    out = []
    for _ in range(nbits):
        out.append(s[0])
        fb = 0
        for t in taps:
            fb ^= s[t]
        s = s[1:] + [fb]
    return out

state = [1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 0, 1, 1, 0, 1]   # 16-bit secret state
taps = [0, 2, 3, 5]                                          # s_{t+16} = s_t ^ s_{t+2} ^ s_{t+3} ^ s_{t+5}
bits = lfsr(state, taps, 200_000)
print("fraction of ones:", sum(bits) / len(bits))
period = next(p for p in range(1, 2**16) if bits[p:p + 16] == bits[:16])
print("period:", period, "  2^16 - 1 =", 2**16 - 1)
```

:::example Predicting an LFSR from known plaintext
**Problem.** A message is encrypted by XOR with the output of a 16-bit LFSR whose taps are public
(Kerckhoffs) but whose initial state is the key. The attacker knows the first 2 bytes of plaintext
(a file header, say). Decrypt the rest.

**Plan.** Known plaintext XOR ciphertext gives the first 16 keystream bits. But the first $n$
output bits of this LFSR *are* its initial state. So the attacker now has the key.

**Solution.**

```python run
import secrets

def lfsr(state, taps, nbits):
    s, out = list(state), []
    for _ in range(nbits):
        out.append(s[0])
        fb = 0
        for t in taps:
            fb ^= s[t]
        s = s[1:] + [fb]
    return out

def to_bits(data):
    return [(byte >> (7 - i)) & 1 for byte in data for i in range(8)]

def from_bits(bits):
    return bytes(int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8))

taps = [0, 2, 3, 5]
key = [secrets.randbelow(2) for _ in range(16)]
key[0] = 1                                                  # avoid the all-zero state
m = b"%PDF-1.7 secret report: the merger closes on Friday"
c = [a ^ b for a, b in zip(to_bits(m), lfsr(key, taps, 8 * len(m)))]

# Attacker: knows taps, knows that files start with "%P"
known_ks = [a ^ b for a, b in zip(c[:16], to_bits(b"%P"))]  # 16 keystream bits = the state
recovered = from_bits([a ^ b for a, b in zip(c, lfsr(known_ks, taps, len(c)))])
print(recovered)
```

1. XOR the known 16 plaintext bits into the ciphertext to get 16 keystream bits.
2. These are $s_0, \dots, s_{15}$, the initial state.
3. Run the LFSR forward from that state and decrypt everything.

**Check.** The whole message comes out. Even if the taps were secret, $2n$ output bits would
reveal them by solving a linear system over $\mathbb{F}_2$ (the last exercise), and the
**Berlekamp–Massey algorithm** finds the shortest LFSR generating any sequence from about twice
its length in bits. Real designs combined LFSRs non-linearly (GSM's A5/1 used three, with
irregular clocking), and those too were broken. Modern stream ciphers such as ChaCha20 mix
addition, rotation and XOR so that no low-degree equations describe them.
:::

:::warning Common mistakes
1. **Reusing a pad or a nonce.** Any repeat turns the cipher into a two-time pad, and
   $c_1 \oplus c_2 = m_1 \oplus m_2$ leaks both messages. Generate nonces randomly with enough bits
   (96 or more) or with a counter that is never reset.
2. **Using `random` for keys.** Python's `random` is a Mersenne Twister: 624 outputs of 32 bits
   determine all later ones. Use `secrets` (or `os.urandom`) for anything secret.
3. **Believing encryption gives integrity.** Stream ciphers and the pad are malleable: an attacker
   can flip chosen plaintext bits without knowing the key. Integrity needs a MAC (lessons 4–5).
4. **Calling a generator secure because it passes statistical tests.** LFSRs pass them and are
   trivially predictable. Security means *no* efficient distinguisher, including clever ones that
   solve linear equations.
5. **Using a password as a pad.** A pad must be uniformly random and as long as the message; a
   short repeated password is just the Vigenère cipher of lesson 1 on bytes.
6. **Shipping toy code.** The SHA-256 counter generator and LFSRs here are for learning. Real
   systems use ChaCha20 or AES from vetted libraries, ideally as authenticated encryption (lesson 5).
:::

:::quiz Quick check
- q: "Which conditions must hold for the one-time pad to be perfectly secret? Select all that apply."
  type: multi
  options: ["The key is chosen uniformly at random", "The key is as long as the message", "Each key is used for only one message", "The algorithm is kept secret"]
  answer: [A, B, C]
  solution: |
    1. The proof uses that every key is equally likely, so A is needed.
    2. Each message bit needs its own key bit, and Shannon's theorem shows fewer keys than messages cannot work, so B is needed.
    3. Reuse gives c1 XOR c2 = m1 XOR m2, which leaks information, so C is needed.
    4. D is not needed: the pad is perfectly secret even when everyone knows it is a pad (Kerckhoffs).
- q: 'A cipher has 2^64 keys and encrypts 128-bit messages. What can you conclude?'
  options: ["It is perfectly secret if the keys are uniform", "It cannot be perfectly secret", "It is insecure in practice", "It is a stream cipher"]
  answer: B
  solution: |
    1. Shannon's theorem needs at least as many keys as messages: 2^64 < 2^128.
    2. So it **cannot** be perfectly secret (B), and A is false.
    3. C does not follow: computational security with 2^64 keys is weak today but the conclusion "insecure" needs an attack, and many good ciphers are not perfectly secret.
    4. D does not follow from the key and message sizes.
- q: "You intercept c1 and c2 encrypted with the same stream-cipher keystream. What do you learn directly?"
  options: ["The key", "m1 XOR m2", "m1 and m2", "Nothing, the cipher is secure"]
  answer: B
  solution: |
    1. c1 XOR c2 = (m1 XOR k) XOR (m2 XOR k) = m1 XOR m2, since k XOR k = 0.
    2. So you directly learn **m1 XOR m2** (B). Recovering m1 and m2 (C) then usually follows from crib dragging, but it is not immediate.
    3. The keystream cancels, so you do not learn the key from this alone (A), and D is wrong.
- q: "A distinguisher outputs 1 with probability 0.70 on outputs of G and 0.50 on random strings. What is its advantage?"
  options: ["0.70", "0.50", "0.20", "1.20"]
  answer: C
  solution: |
    1. Advantage is |Pr[A(G(S)) = 1] - Pr[A(R) = 1]|.
    2. That is |0.70 - 0.50| = **0.20** (C).
    3. A huge advantage like this means G is badly broken; a secure PRG allows only negligible advantage.
:::

## Exercises

:::exercise [easy] XOR two byte strings
Write `xor_bytes(a, b)` returning the bytewise XOR of two `bytes` objects of equal length, and
raising `ValueError` if the lengths differ.

```python starter
def xor_bytes(a, b):
    pass
```

```python tests
assert xor_bytes(b"\x0f\xf0", b"\xff\xff") == b"\xf0\x0f"
assert xor_bytes(b"", b"") == b""
m, k = b"hello", b"\x01\x02\x03\x04\x05"
assert xor_bytes(xor_bytes(m, k), k) == m, "XOR twice with the same key undoes it"
try:
    xor_bytes(b"ab", b"abc")
    assert False, "different lengths must raise ValueError"
except ValueError:
    pass
```

:::solution
```python
def xor_bytes(a, b):
    if len(a) != len(b):
        raise ValueError("lengths differ")
    return bytes(x ^ y for x, y in zip(a, b))
```
`zip` silently stops at the shorter input, which would hide bugs such as a pad that is too short;
checking lengths first makes the mistake loud.
:::
:::

:::exercise [easy] Every message is possible
Given a one-time pad ciphertext `c` and any message `m` of the same length, write
`key_for(c, m)` that returns the key under which `c` decrypts to `m`. Then explain in a sentence
why this function is the reason the pad is perfectly secret.

```python starter
def key_for(c, m):
    pass
```

```python tests
c = bytes.fromhex("3a1f99c2004e")
for m in [b"attack", b"retire", b"\x00" * 6]:
    k = key_for(c, m)
    assert len(k) == 6
    assert bytes(x ^ y for x, y in zip(c, k)) == m
```

:::solution
```python
def key_for(c, m):
    return bytes(x ^ y for x, y in zip(c, m))
```
From $c = m \oplus k$ we get $k = c \oplus m$. For every candidate plaintext there is exactly one
key that explains the ciphertext, and all keys are equally likely, so the ciphertext gives no
reason to prefer one plaintext over another.
:::
:::

:::exercise [medium] Extend a crib
Two ciphertexts `c1`, `c2` were made with the same pad. You know that `m1` starts with
`known`. Write `recover_prefix(c1, c2, known)` returning the corresponding prefix of `m2`.

```python starter
def recover_prefix(c1, c2, known):
    pass
```

```python tests
pad = bytes(range(17, 17 + 30))
m1 = b"Dear Sir, the shipment arrives"
m2 = b"Transfer the funds to account 7"[:30]
c1 = bytes(a ^ b for a, b in zip(m1, pad))
c2 = bytes(a ^ b for a, b in zip(m2, pad))
assert recover_prefix(c1, c2, b"Dear Sir") == b"Transfer"
assert recover_prefix(c1, c2, m1) == m2
assert recover_prefix(c1, c2, b"") == b""
```

:::hint
$m_2 = c_1 \oplus c_2 \oplus m_1$, byte by byte, for as many bytes of $m_1$ as you know.
:::

:::solution
```python
def recover_prefix(c1, c2, known):
    return bytes(a ^ b ^ k for a, b, k in zip(c1, c2, known))
```
$c_1 \oplus c_2 = m_1 \oplus m_2$, so XORing in the known part of $m_1$ leaves the same part of
$m_2$. This is the step that makes crib dragging work: every correct guess about one message
reveals the other.
:::
:::

:::exercise [medium] An LFSR generator
Write `lfsr_bits(state, taps, n)` that returns the first `n` output bits of the LFSR described in
the lesson: output `s[0]`, feedback is the XOR of `s[t]` for `t` in `taps`, then shift left and
append the feedback. Do not modify the caller's `state` list.

```python starter
def lfsr_bits(state, taps, n):
    pass
```

```python tests
st = [1, 0, 0, 0]
assert lfsr_bits(st, [0, 1], 15) == [1,0,0,0,1,0,0,1,1,0,1,0,1,1,1]
assert st == [1, 0, 0, 0], "state must not be modified"
assert lfsr_bits(st, [0, 1], 30)[15:] == lfsr_bits(st, [0, 1], 15), "period 15 = 2^4 - 1"
assert lfsr_bits([0, 0, 0], [0, 2], 5) == [0] * 5, "the all-zero state is stuck"
assert lfsr_bits([1, 1], [0], 0) == []
```

:::solution
```python
def lfsr_bits(state, taps, n):
    s = list(state)               # a copy, so the caller's list is untouched
    out = []
    for _ in range(n):
        out.append(s[0])
        fb = 0
        for t in taps:
            fb ^= s[t]
        s = s[1:] + [fb]
    return out
```
With taps $\{0, 1\}$ the recurrence is $s_{t+4} = s_t \oplus s_{t+1}$, which corresponds to the
primitive polynomial $x^4 + x + 1$, so the period is the maximum $2^4 - 1 = 15$.
:::
:::

:::exercise [hard] Measure a distinguisher's advantage exactly
A careless designer builds a "PRG" $G : \{0,1\}^{s} \to \{0,1\}^{s+1}$ by appending the XOR
(parity) of the seed bits: $G(x) = x \,\|\, (x_1 \oplus \dots \oplus x_s)$. Write
`advantage(s)` that computes, by enumerating every seed and every $(s+1)$-bit string, the exact
advantage of the distinguisher "output 1 if the last bit equals the parity of the others". Return
a `float`.

```python starter
from itertools import product

def advantage(s):
    pass
```

```python tests
for s in range(1, 9):
    a = advantage(s)
    assert abs(a - 0.5) < 1e-12, f"s = {s}: expected 0.5, got {a}"
```

:::hint
On $G$'s outputs the test always says 1. On uniformly random $(s+1)$-bit strings, the last bit is
an independent fair coin, so the test says 1 half the time. Your code should confirm this by
counting, not by assuming it.
:::

:::solution
```python
from itertools import product

def advantage(s):
    def test(bits):
        parity = 0
        for b in bits[:-1]:
            parity ^= b
        return 1 if bits[-1] == parity else 0

    seeds = list(product([0, 1], repeat=s))
    p_prg = sum(test(list(x) + [sum(x) % 2]) for x in seeds) / len(seeds)
    strings = list(product([0, 1], repeat=s + 1))
    p_rand = sum(test(list(r)) for r in strings) / len(strings)
    return abs(p_prg - p_rand)
```
$\Pr[A(G(S)) = 1] = 1$ and $\Pr[A(R) = 1] = 1/2$, so the advantage is $1/2$ for every $s$: not
negligible, so $G$ is broken. Any output bit that is a *linear* function of the others gives a
distinguisher like this, which is the same weakness that sinks the LFSR.
:::
:::

:::exercise [hard] Recover secret LFSR taps
An $n$-bit LFSR with **secret** taps and secret state produced the bits `out` (at least $2n$ of
them). Write `find_taps(out, n)` returning a sorted list of tap positions $T$ such that
$s_{t+n} = \bigoplus_{i \in T} s_{t+i}$ for all $t$ covered by `out`. Solve the $n$ equations for
$t = 0, \dots, n-1$ by Gaussian elimination modulo 2.

```python starter
def find_taps(out, n):
    pass
```

```python tests
def gen(state, taps, k):
    s, o = list(state), []
    for _ in range(k):
        o.append(s[0]); fb = 0
        for t in taps: fb ^= s[t]
        s = s[1:] + [fb]
    return o

for n, taps, state in [(4, [0, 1], [1, 0, 0, 0]),
                       (8, [0, 2, 3, 4], [1, 0, 1, 1, 0, 0, 1, 0]),
                       (16, [0, 2, 3, 5], [1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 0, 1, 1, 0, 1])]:
    out = gen(state, taps, 2 * n)
    got = find_taps(out, n)
    more = gen(state, taps, 300)
    pred = gen(out[:n], got, 300)
    assert pred == more, f"taps {got} do not reproduce the {n}-bit LFSR"
```

:::hint
Unknowns $a_0, \dots, a_{n-1} \in \{0,1\}$ with $a_i = 1$ when $i$ is a tap. Equation $t$ says
$\sum_i a_i \, s_{t+i} \equiv s_{t+n} \pmod 2$. Build the augmented matrix with rows
`out[t:t+n] + [out[t+n]]` and eliminate: pick a pivot row with a 1 in the current column, swap it
up, and XOR it into every other row with a 1 in that column.
:::

:::solution
```python
def find_taps(out, n):
    rows = [out[t:t + n] + [out[t + n]] for t in range(n)]
    pivot_cols = []
    r = 0
    for col in range(n):
        p = next((i for i in range(r, n) if rows[i][col]), None)
        if p is None:
            continue                     # free variable: leave it 0
        rows[r], rows[p] = rows[p], rows[r]
        for i in range(n):
            if i != r and rows[i][col]:
                rows[i] = [x ^ y for x, y in zip(rows[i], rows[r])]
        pivot_cols.append(col)
        r += 1
    a = [0] * n
    for i, col in enumerate(pivot_cols):
        a[col] = rows[i][n]
    return sorted(i for i in range(n) if a[i])
```
The feedback rule is linear over $\mathbb{F}_2$, so $2n$ consecutive output bits give $n$ linear
equations in the $n$ unknown tap bits. Gauss–Jordan elimination modulo 2 (where subtraction is
XOR) solves them in $O(n^3)$ bit operations: for a 128-bit LFSR, a few million operations, instant.
Then the first $n$ bits give the state, as in the worked example. Linearity is fatal.
:::
:::

:::summary
- **Perfect secrecy** (Shannon): $\Pr[M = m \mid C = c] = \Pr[M = m]$; equivalently, the ciphertext distribution is the same for every message.
- The **one-time pad** $c = m \oplus k$ with a uniform, message-length, never-reused key is perfectly secret: every plaintext is consistent with the ciphertext under exactly one key.
- Perfect secrecy needs $|\mathcal{K}| \ge |\mathcal{M}|$, and the pad is **malleable**: it gives no integrity at all.
- Reusing a pad gives $c_1 \oplus c_2 = m_1 \oplus m_2$, which **crib dragging** unravels.
- A **PRG** stretches a short seed; it is secure when every efficient distinguisher has negligible **advantage**. A stream cipher XORs the keystream $G(k, \text{nonce})$ with the message, and nonces must never repeat.
- **LFSRs** pass statistical tests but are linear, so a few known bits reveal state and taps. All code here is for learning; real systems use vetted ciphers such as ChaCha20 or AES from vetted libraries.
:::
