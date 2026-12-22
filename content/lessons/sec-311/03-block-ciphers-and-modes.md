---
title: "Block ciphers and modes"
minutes: 100
objectives:
  - "Define a block cipher and pseudorandom-permutation security, and explain confusion, diffusion and the Feistel structure"
  - "Define security against chosen-plaintext attack (IND-CPA) and prove that deterministic encryption cannot meet it"
  - "Implement ECB, CBC and CTR modes with PKCS#7 padding around a toy block cipher"
  - "Explain and carry out the ECB pattern leak and the CBC bit-flipping attack, and choose a safe mode"
---

In 2013 attackers stole the account database of a large software company: 153 million records.
The passwords were not hashed but encrypted, with the respected block cipher Triple DES. The key
was never found. It did not matter. The cipher had been used in a way (called ECB mode) that
encrypts equal 8-byte blocks to equal ciphertext blocks, and the database also held users'
password hints in plain text. Every account with the same password had the same ciphertext, so
millions of hints were pooled per ciphertext: "rhymes with assword", "1 to 6", "same as
always". Readers solved them like a giant crossword puzzle. A strong cipher had been turned into a weak system by
the *mode*. This lesson builds a block cipher, defines what security for many messages means, and
shows which modes meet it and which ones leak.

## Block ciphers as pseudorandom permutations

:::definition Block cipher
A **block cipher** with block length $n$ and key length $\ell$ is an efficient function
$E : \{0,1\}^\ell \times \{0,1\}^n \to \{0,1\}^n$ such that for each key $k$ the map
$E_k = E(k, \cdot)$ is a **permutation** of $\{0,1\}^n$ (one-to-one and onto), with an efficient
inverse $D_k = E_k^{-1}$.
:::

The **Advanced Encryption Standard** (AES, chosen in 2001 after an open competition) has $n = 128$
and keys of 128, 192 or 256 bits. Its predecessor DES had $n = 64$ and a 56-bit key, which a
purpose-built machine searched exhaustively in 56 hours in 1998: a vivid reminder of lesson 1's
first rule.

What should "a good block cipher" mean? There are $2^n!$ permutations of $n$-bit strings, an
unimaginably large number; a block cipher picks out only $2^\ell$ of them. We ask that, with a
random secret key, $E_k$ is indistinguishable from a permutation chosen uniformly at random from
*all* of them.

:::definition Pseudorandom permutation (PRP)
Give a distinguisher $A$ an **oracle**: a box that it can query with inputs $x$ and that returns
$f(x)$. In world 0, $f = E_k$ for a uniformly random key $k$. In world 1, $f$ is a uniformly random
permutation. The **PRP advantage** of $A$ is
$\bigl|\Pr[A^{E_k} = 1] - \Pr[A^{\pi} = 1]\bigr|$. $E$ is a **secure PRP** if every efficient $A$
has negligible advantage.
:::

This is the same pattern as the PRG definition of lesson 2: security means "no feasible test
tells it apart from the ideal object". Nobody can *prove* that AES is a secure PRP (that would
prove P ≠ NP and more); it is an assumption, supported by 25 years of failed attacks by the
world's best cryptanalysts.

Shannon named two properties a good cipher needs. **Confusion**: each ciphertext bit depends on
the key in a complicated, non-linear way (lesson 1's affine cipher and lesson 2's LFSR died of
linearity). **Diffusion**: changing one plaintext bit changes about half the ciphertext bits, so
patterns spread out. Real ciphers get both by repeating a simple **round** many times. AES uses a
**substitution–permutation network**: each round substitutes bytes through a non-linear table
(the S-box), shuffles and mixes them, and XORs in a round key. DES used a **Feistel network**,
which we now build, because it has a lovely property: it is invertible whatever the round function.

## A toy Feistel cipher

Split a block into left and right halves $(L, R)$. One Feistel round with **round function**
$F_i$ maps

$$
(L, R) \mapsto (R,\; L \oplus F_i(R)).
$$

:::theorem Feistel rounds are invertible
For any functions $F_i$ (not necessarily invertible), each round is a permutation, with inverse
$(L', R') \mapsto (R' \oplus F_i(L'),\; L')$.
:::

:::proof
If $(L', R') = (R, L \oplus F_i(R))$ then $R = L'$ and $L = R' \oplus F_i(R) = R' \oplus F_i(L')$.
So the given map recovers $(L, R)$ from $(L', R')$, and a composition of permutations is a
permutation. $\blacksquare$
:::

Michael Luby and Charles Rackoff proved in 1988 that if the round functions are independent
pseudorandom functions, 3 rounds give a secure PRP and 4 rounds a "strong" one (secure even when
the attacker may also query the inverse). We will build **TOY64**: 64-bit blocks, 8 rounds, with
round function "SHA-256 of key, round number and half-block, cut to 32 bits". It is slow and has
never been analysed by anyone. It is for learning only; real systems use AES from a vetted
library.

```python run
import hashlib

def F(key, i, half):                       # round function: 4 bytes -> 4 bytes
    return hashlib.sha256(key + bytes([i]) + half).digest()[:4]

def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

def toy_encrypt_block(key, block):         # TOY64: 8-byte block, 8 Feistel rounds
    L, R = block[:4], block[4:]
    for i in range(8):
        L, R = R, xor(L, F(key, i, R))
    return L + R

def toy_decrypt_block(key, block):
    L, R = block[:4], block[4:]
    for i in reversed(range(8)):
        L, R = xor(R, F(key, i, L)), L
    return L + R

key = b"sixteen byte key"
p = b"ABCDEFGH"
c = toy_encrypt_block(key, p)
print("plaintext ", p, "\nciphertext", c.hex(), "\ndecrypted ", toy_decrypt_block(key, c))

# Diffusion: flip each of the 64 plaintext bits in turn and count changed ciphertext bits
counts = []
for bit in range(64):
    p2 = bytearray(p)
    p2[bit // 8] ^= 1 << (bit % 8)
    c2 = toy_encrypt_block(key, bytes(p2))
    counts.append(sum(bin(a ^ b).count("1") for a, b in zip(c, c2)))
print("output bits changed per flipped input bit: min", min(counts), "max", max(counts),
      "average", sum(counts) / 64)
```

Every single-bit change flips, on average, about half of the 64 output bits, and never just a
few: the **avalanche effect**. With only one or two rounds it
would not happen, as you will exploit in an exercise.

## Security for many messages: IND-CPA

A block cipher encrypts one block. Real messages are long, and one key encrypts many of them. The
attacker may also influence what is encrypted (lesson 1's chosen-plaintext model). The standard
definition is a game.

:::definition Indistinguishability under chosen-plaintext attack (IND-CPA)
The challenger picks a random key $k$ and a secret bit $b$. The attacker may ask for encryptions
of any messages it likes. At some point it submits two messages $m_0, m_1$ of equal length and
receives the **challenge** $c^\ast = E_k(m_b)$; it may keep asking for encryptions afterwards.
Finally it outputs a guess $b'$. Its advantage is $\bigl|\Pr[b' = 1 \mid b = 1] - \Pr[b' = 1 \mid
b = 0]\bigr|$. The scheme is **IND-CPA secure** if every efficient attacker has negligible
advantage.
:::

This captures "learns nothing" for every property of the message at once: if the attacker could
compute *any* useful fact about the plaintext, it could choose $m_0, m_1$ differing in that fact
and win the game. It also has an immediate, surprising consequence.

:::theorem Deterministic encryption is never IND-CPA secure
If encryption is deterministic (the same key and message always give the same ciphertext), there
is an attacker with advantage 1.
:::

:::proof
The attacker picks any two different messages $m_0 \ne m_1$, asks for the encryption $c_0$ of
$m_0$, then submits $(m_0, m_1)$ and receives $c^\ast$. It outputs $b' = 0$ if $c^\ast = c_0$ and
$b' = 1$ otherwise. If $b = 0$ then $c^\ast = c_0$ always; if $b = 1$ then $c^\ast \ne c_0$, because
encryption under one key is one-to-one. So it is always right. $\blacksquare$
:::

The theorem is not a technicality. It says that a secure scheme must hide even *whether two
messages are equal*, which the 2013 password database failed to do. So a secure mode must be
randomised or stateful: it takes an extra input, an **IV** (initialisation vector) or a
**nonce**, that varies per message.

## ECB: the mode not to use

**Electronic codebook** (ECB) mode splits the message into blocks $P_1, \dots, P_t$ and encrypts
each independently: $C_i = E_k(P_i)$. It is deterministic, so by the theorem it is insecure. Worse,
it is deterministic *block by block*: equal plaintext blocks anywhere give equal ciphertext blocks.

Messages are rarely a whole number of blocks long, so we first **pad**. **PKCS#7 padding** appends
$r$ bytes each of value $r$, where $1 \le r \le$ block size, so that the total is a multiple of the
block size. A full extra block of padding is added when the message already fits exactly, so
unpadding is always unambiguous: read the last byte $r$, check that the last $r$ bytes all equal
$r$, and strip them.

:::example Seeing through ECB
**Problem.** Encrypt a small black-and-white "image" (each row is 8 bytes, `#` or `.`) with TOY64
in ECB mode, and print the ciphertext with each distinct block shown as one symbol.

**Plan.** Equal rows of the image are equal plaintext blocks, so they map to equal ciphertext
blocks. Map each distinct ciphertext block to a letter and print the grid.

**Solution.**

```python run
import hashlib, secrets

def F(key, i, half):
    return hashlib.sha256(key + bytes([i]) + half).digest()[:4]
def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))
def toy_encrypt_block(key, block):
    L, R = block[:4], block[4:]
    for i in range(8):
        L, R = R, xor(L, F(key, i, R))
    return L + R

image = ["........", "..####..", ".#....#.", "#......#", "#......#",
         ".#....#.", "..####..", "........", "...##...", "...##...", "........"]
key = secrets.token_bytes(16)
blocks = [toy_encrypt_block(key, row.encode()) for row in image]   # ECB: block by block

symbols = {}
for row, c in zip(image, blocks):
    sym = symbols.setdefault(c, "ABCDEFGHIJ"[len(symbols)])
    print(row, " -> ", c.hex(), sym * 8)
```

1. Each 8-byte row is one block, encrypted independently.
2. The rows `........` all give the same ciphertext, as do the two `.#....#.` rows, and so on.
3. Replacing each ciphertext block by a symbol redraws the picture's structure.

**Check.** The symbol column reproduces the shape of the image even though every block went
through a good cipher with a random key. A famous demonstration encrypts a bitmap of a penguin
in ECB mode: the penguin stays perfectly recognisable.
:::

## CBC and CTR: modes with an IV

**Cipher block chaining** (CBC) XORs each plaintext block with the previous ciphertext block
before encrypting it, starting from a random IV:

$$
C_0 = \mathrm{IV}, \qquad C_i = E_k(P_i \oplus C_{i-1}), \qquad P_i = D_k(C_i) \oplus C_{i-1}.
$$

The IV is sent with the ciphertext. Equal plaintext blocks now encrypt differently, and the same
message encrypts differently each time. CBC is IND-CPA secure if $E$ is a secure PRP **and the IV
is uniformly random and unpredictable** (a predictable IV, as in early versions of TLS, allowed the
2011 "BEAST" attack). Encryption is sequential, decryption can run in parallel, and messages must
be padded.

**Counter mode** (CTR) turns the block cipher into a stream cipher, lesson 2 style: the keystream
is $E_k(\text{nonce} \,\|\, 0), E_k(\text{nonce} \,\|\, 1), E_k(\text{nonce} \,\|\, 2), \dots$, and
$C_i = P_i \oplus E_k(\text{nonce} \,\|\, i)$. It needs no padding (just cut the last keystream
block), encrypts and decrypts in parallel, and only ever uses $E_k$, never $D_k$. Its security
condition is lesson 2's: **a nonce must never repeat under one key**, or it becomes a two-time pad.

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
def D(key, block):
    L, R = block[:4], block[4:]
    for i in reversed(range(8)):
        L, R = xor(R, F(key, i, L)), L
    return L + R

B = 8
def pad(m):
    r = B - len(m) % B
    return m + bytes([r]) * r
def unpad(m):
    r = m[-1]
    if not 1 <= r <= B or m[-r:] != bytes([r]) * r:
        raise ValueError("bad padding")
    return m[:-r]

def cbc_encrypt(key, m):
    iv = secrets.token_bytes(B)
    m, prev, out = pad(m), iv, [iv]
    for i in range(0, len(m), B):
        prev = E(key, xor(m[i:i + B], prev))
        out.append(prev)
    return b"".join(out)

def cbc_decrypt(key, c):
    blocks = [c[i:i + B] for i in range(0, len(c), B)]
    return unpad(b"".join(xor(D(key, blocks[i]), blocks[i - 1]) for i in range(1, len(blocks))))

def ctr(key, nonce, m):                  # encryption and decryption are the same
    ks = b"".join(E(key, nonce + i.to_bytes(4, "big")) for i in range((len(m) + B - 1) // B))
    return xor(m, ks)

key = secrets.token_bytes(16)
msg = b"YELLOW SUBMARINE" * 2
c1, c2 = cbc_encrypt(key, msg), cbc_encrypt(key, msg)
print("CBC twice, same message:", c1[:16].hex(), "vs", c2[:16].hex())
print("CBC blocks 1 and 3 differ:", c1[8:16] != c1[24:32], "->", cbc_decrypt(key, c1))
nonce = secrets.token_bytes(4)
c = ctr(key, nonce, b"no padding needed!")
print("CTR:", len(c), "bytes ->", ctr(key, nonce, c))
```

| Mode | Randomness needed | Padding | Parallel | Main pitfall |
|---|---|---|---|---|
| ECB | none | yes | yes | leaks equal blocks; never use for data |
| CBC | random, unpredictable IV | yes | decrypt only | predictable IV; padding oracles; malleable |
| CTR | unique nonce | no | yes | nonce reuse is catastrophic; malleable |

None of these modes provides **integrity**, and the next example shows why that matters.

:::example CBC bit flipping
**Problem.** A web service builds the string `comment=<user text>;admin=false;`, encrypts it with
CBC and hands you the ciphertext as a cookie. Later it decrypts the cookie and grants admin rights
if the plaintext contains `;admin=true;`. The service escapes `;` and `=` in user text, so you
cannot simply type `;admin=true;`. Become admin without the key.

**Plan.** Decryption computes $P_i = D_k(C_i) \oplus C_{i-1}$. Flipping a bit of $C_{i-1}$ flips
the same bit of $P_i$, and turns $P_{i-1}$ into garbage. So: (1) choose user text so that one whole
block of it can be sacrificed, followed by a block holding the target with harmless characters in
place of `;` and `=`; (2) flip exactly those characters through the sacrificed block's ciphertext.
The target is 12 bytes, longer than a block, but the server's own suffix starts with `;`, so if our
text ends in `true`, the server supplies the final `;` for us.

**Solution.** With 8-byte blocks and user text `AAAAAAAA?admin?true`, the plaintext blocks are

```text
P1 comment=   P2 AAAAAAAA   P3 ?admin?t   P4 rue;admi   P5 n=false;   P6 padding
```

Both `?` characters sit in $P_3$, so one edit of $C_2$ suffices.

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
def D(key, block):
    L, R = block[:4], block[4:]
    for i in reversed(range(8)):
        L, R = xor(R, F(key, i, L)), L
    return L + R
B = 8
def cbc_encrypt(key, m):
    r = B - len(m) % B
    m, prev = m + bytes([r]) * r, secrets.token_bytes(B)
    out = [prev]
    for i in range(0, len(m), B):
        prev = E(key, xor(m[i:i + B], prev))
        out.append(prev)
    return b"".join(out)
def cbc_decrypt(key, c):
    bl = [c[i:i + B] for i in range(0, len(c), B)]
    m = b"".join(xor(D(key, bl[i]), bl[i - 1]) for i in range(1, len(bl)))
    return m[:-m[-1]]

SERVER_KEY = secrets.token_bytes(16)          # the attacker never sees this
def make_cookie(text):
    text = text.replace(";", "%3B").replace("=", "%3D")
    return cbc_encrypt(SERVER_KEY, b"comment=" + text.encode() + b";admin=false;")
def is_admin(cookie):
    return b";admin=true;" in cbc_decrypt(SERVER_KEY, cookie)

# --- the attacker ---
cookie = bytearray(make_cookie("AAAAAAAA" + "?admin?true"))
print("honest cookie decrypts to", cbc_decrypt(SERVER_KEY, bytes(cookie)))
mask = xor(b"?admin?t", b";admin=t")         # which bits of P3 must flip
for j in range(B):
    cookie[2 * B + j] ^= mask[j]              # C2 is bytes 16..23 (bytes 0..7 are the IV)
forged = bytes(cookie)
print("forged cookie decrypts to", cbc_decrypt(SERVER_KEY, forged))
print("admin?", is_admin(forged))
```

1. Ask for a cookie with the carefully aligned user text; the escaping does nothing, since it
   contains no `;` or `=`.
2. Compute the XOR difference between what $P_3$ is (`?admin?t`) and what we want (`;admin=t`).
   It is non-zero only at the two `?` positions.
3. XOR that difference into $C_2$. On decryption, $P_3$ changes exactly as planned, and $P_2$
   becomes 8 bytes of garbage.

**Check.** The forged cookie decrypts to `comment=`, eight garbage bytes, then
`;admin=true;admin=false;`, which contains `;admin=true;`, so the server says yes. The cipher was
never broken; the attacker never saw the key. The service simply trusted that a ciphertext it could
decrypt must be one it had made. **Encryption without integrity lets an attacker edit plaintexts at
chosen positions**, and in CTR mode it is even easier, since no block is garbled at all.
:::

:::warning Common mistakes
1. **Using ECB for anything longer than one block.** It leaks which blocks are equal. Libraries
   that default to ECB are a trap.
2. **A fixed or predictable CBC IV.** A constant IV makes CBC deterministic for messages with equal
   first blocks; a predictable one enables chosen-plaintext attacks. Generate it with `secrets`.
3. **Reusing a CTR nonce.** The keystream repeats and $c_1 \oplus c_2 = m_1 \oplus m_2$ (lesson 2).
   With random 64-bit nonces, collisions are likely after about $2^{32}$ messages (the birthday
   bound of lesson 4).
4. **Treating encryption as integrity.** CBC and CTR are malleable, as the worked example shows.
   Use authenticated encryption (lesson 5).
5. **Revealing why decryption failed.** A server that answers "bad padding" differently from
   "bad data" is a **padding oracle**: Serge Vaudenay showed in 2002 that it lets an attacker decrypt
   any CBC ciphertext byte by byte. You will exploit one in the project.
6. **Writing your own block cipher.** TOY64 is for learning. Real systems use AES (or ChaCha20) via
   vetted libraries, in an authenticated mode.
:::

:::quiz Quick check
- q: "Why can no deterministic encryption scheme be IND-CPA secure?"
  options: ["Because block ciphers are permutations", "Because the attacker can encrypt m0 itself and compare with the challenge", "Because the key is too short", "Because padding leaks the length"]
  answer: B
  solution: |
    1. In the CPA game the attacker may request encryptions of messages of its choice.
    2. With deterministic encryption, it encrypts m0, then compares the challenge ciphertext: equal means b = 0 (B).
    3. A is true of block ciphers but is not the reason; C and D are unrelated to determinism.
- q: "Which modes leak that two plaintext blocks inside one message are equal, when used correctly with a good block cipher?"
  options: ["ECB", "CBC with a random IV", "CTR with a unique nonce", "All three"]
  answer: A
  solution: |
    1. ECB encrypts each block independently with the same key, so equal blocks give equal ciphertext blocks: it leaks.
    2. CBC XORs each block with the previous ciphertext block first, so equal blocks are almost surely encrypted differently.
    3. CTR XORs each block with a different keystream block, so equal blocks differ too.
    4. Only **ECB** leaks (A).
- q: "In CBC decryption, an attacker flips bit 5 of ciphertext block C2. What happens? Select all that apply."
  type: multi
  options: ["Bit 5 of plaintext block P3 flips", "Plaintext block P2 becomes unpredictable garbage", "Plaintext block P1 changes", "All later blocks P4, P5, ... become garbage"]
  answer: [A, B]
  solution: |
    1. P3 = D(C3) XOR C2, so flipping a bit of C2 flips the same bit of P3: A is true.
    2. P2 = D(C2) XOR C1, and D of a changed block is unrelated to D of the original, so P2 is garbage: B is true.
    3. P1 depends only on C1 and the IV, so C is false.
    4. P4 = D(C4) XOR C3 does not involve C2, so later blocks are unaffected: D is false. CBC decryption errors do not propagate.
- q: "A message of 16 bytes is padded with PKCS#7 for a block size of 8. How many padding bytes are added, and what is their value?"
  options: ["0 bytes", "8 bytes, each 0x08", "8 bytes, each 0x00", "1 byte, 0x01"]
  answer: B
  solution: |
    1. PKCS#7 always adds between 1 and B bytes, so 0 (A) is impossible.
    2. 16 is already a multiple of 8, so a full block is added: 8 bytes, each equal to 8 (B).
    3. This makes unpadding unambiguous: the last byte always says how many bytes to strip.
:::

## Exercises

:::exercise [easy] PKCS#7 padding
Write `pad(m, B)` and `unpad(m, B)`. `unpad` must raise `ValueError` if the input is empty, not a
multiple of `B`, or does not end in valid padding.

```python starter
def pad(m, B):
    pass

def unpad(m, B):
    pass
```

```python tests
assert pad(b"YELLOW SUBMARINE", 20) == b"YELLOW SUBMARINE\x04\x04\x04\x04"
assert pad(b"", 8) == b"\x08" * 8
assert pad(b"12345678", 8) == b"12345678" + b"\x08" * 8
for n in range(0, 20):
    m = bytes(range(n))
    assert unpad(pad(m, 8), 8) == m
for bad in [b"", b"ICE ICE BABY\x04\x04\x04", b"ICE ICE BABY\x05\x05\x05\x05", b"ICE ICE BABY\x01\x02\x03\x04", b"1234567\x00"]:
    try:
        unpad(bad, 4 if len(bad) % 8 else 8)
        assert False, f"{bad!r} should be rejected"
    except ValueError:
        pass
```

:::solution
```python
def pad(m, B):
    r = B - len(m) % B
    return m + bytes([r]) * r

def unpad(m, B):
    if len(m) == 0 or len(m) % B:
        raise ValueError("length is not a positive multiple of the block size")
    r = m[-1]
    if not 1 <= r <= B or m[-r:] != bytes([r]) * r:
        raise ValueError("bad padding")
    return m[:-r]
```
`len(m) % B` is 0 for an exact fit, so `r = B` and a full block is added. On unpadding, a last
byte of 0 or more than `B` is impossible, and every one of the last `r` bytes must equal `r`.
(Checking only the last byte would accept `\x01\x02\x03\x04`'s cousins and is a real bug.)
:::
:::

:::exercise [easy] Detect ECB
Write `looks_like_ecb(c, B)` returning `True` if the ciphertext `c` contains two equal `B`-byte
blocks (at block-aligned positions), which is the tell-tale sign of ECB on structured data.

```python starter
def looks_like_ecb(c, B):
    pass
```

```python tests
assert looks_like_ecb(b"ABCDEFGH12345678ABCDEFGH", 8) is True
assert looks_like_ecb(b"ABCDEFGH12345678", 8) is False
assert looks_like_ecb(b"AAAAAAAAAAAAAAAA", 16) is False, "one block only"
assert looks_like_ecb(b"xABCDEFGHABCDEFGH", 8) is False, "repeats must be block-aligned"
```

:::solution
```python
def looks_like_ecb(c, B):
    blocks = [c[i:i + B] for i in range(0, len(c), B)]
    return len(set(blocks)) < len(blocks)
```
A set keeps only distinct blocks, so it is smaller exactly when some block repeats. With a good
cipher in CBC or CTR mode, a repeat among $t$ random 128-bit blocks has probability about
$t^2 / 2^{129}$, so a repeat is overwhelming evidence of ECB.
:::
:::

:::exercise [medium] CBC mode around a given block cipher
Write `cbc_encrypt(E, m, iv, B)` and `cbc_decrypt(D, c, B)`, where `E` and `D` are functions taking
and returning one `B`-byte block (the key is built into them). Encryption pads with PKCS#7 and
returns `iv + ciphertext`; decryption takes that format and unpads (raise `ValueError` on bad
padding).

```python starter
def cbc_encrypt(E, m, iv, B):
    pass

def cbc_decrypt(D, c, B):
    pass
```

```python tests
import hashlib
def _F(k, i, h): return hashlib.sha256(k + bytes([i]) + h).digest()[:4]
def _x(a, b): return bytes(p ^ q for p, q in zip(a, b))
def E(b, k=b"k"):
    L, R = b[:4], b[4:]
    for i in range(8): L, R = R, _x(L, _F(k, i, R))
    return L + R
def D(b, k=b"k"):
    L, R = b[:4], b[4:]
    for i in reversed(range(8)): L, R = _x(R, _F(k, i, L)), L
    return L + R
iv = bytes(8)
c = cbc_encrypt(E, b"ATTACK AT DAWN, NOT AT DUSK", iv, 8)
assert c[:8] == iv and len(c) == 8 + 32
assert cbc_decrypt(D, c, 8) == b"ATTACK AT DAWN, NOT AT DUSK"
c2 = cbc_encrypt(E, b"SAMEBLK!SAMEBLK!", iv, 8)
assert c2[8:16] != c2[16:24], "equal plaintext blocks must not give equal ciphertext blocks"
assert c2[8:16] == E(_x(b"SAMEBLK!", iv)), "C1 = E(P1 xor IV)"
```

:::hint
Keep a variable `prev` that starts as the IV. Encryption: `prev = E(xor(block, prev))`. Decryption:
for each ciphertext block `cur`, plaintext is `xor(D(cur), prev)`, then `prev = cur`.
:::

:::solution
```python
def _xor(a, b):
    return bytes(p ^ q for p, q in zip(a, b))

def cbc_encrypt(E, m, iv, B):
    r = B - len(m) % B
    m = m + bytes([r]) * r
    prev, out = iv, [iv]
    for i in range(0, len(m), B):
        prev = E(_xor(m[i:i + B], prev))
        out.append(prev)
    return b"".join(out)

def cbc_decrypt(D, c, B):
    prev, out = c[:B], []
    for i in range(B, len(c), B):
        cur = c[i:i + B]
        out.append(_xor(D(cur), prev))
        prev = cur
    m = b"".join(out)
    r = m[-1] if m else 0
    if not 1 <= r <= B or m[-r:] != bytes([r]) * r:
        raise ValueError("bad padding")
    return m[:-r]
```
Chaining makes every ciphertext block depend on all earlier plaintext blocks and on the IV,
which is why repeated blocks no longer show. In real use the IV must be fresh and random for each
message; the test fixes it only to make the result checkable.
:::
:::

:::exercise [medium] Counter mode
Write `ctr(E, nonce, m, B)` that XORs `m` with the keystream `E(nonce + counter)` for counters
0, 1, 2, ..., where `nonce` has `B - 4` bytes and the counter is 4 bytes big-endian. The output has
the same length as `m` (no padding). Encryption and decryption are the same function.

```python starter
def ctr(E, nonce, m, B):
    pass
```

```python tests
import hashlib
def E(b): return hashlib.sha256(b"key" + b).digest()[:8]     # stand-in for a block cipher
n = b"\x00\x01\x02\x03"
for msg in [b"", b"x", b"exactly8", b"a message that is longer than one block"]:
    c = ctr(E, n, msg, 8)
    assert len(c) == len(msg)
    assert ctr(E, n, c, 8) == msg
assert ctr(E, n, b"\x00" * 16, 8) == E(n + bytes(4)) + E(n + b"\x00\x00\x00\x01")
```

:::solution
```python
def ctr(E, nonce, m, B):
    out = bytearray()
    for i in range(0, len(m), B):
        ks = E(nonce + (i // B).to_bytes(4, "big"))
        out += bytes(a ^ b for a, b in zip(m[i:i + B], ks))
    return bytes(out)
```
Only `E` is needed, never its inverse, which is why CTR also works with functions that are not
permutations (as in the test). `zip` cuts the last keystream block to the message length, so no
padding is needed and the ciphertext is no longer than the plaintext.
:::
:::

:::exercise [hard] Bit flipping with awkward alignment
A different service builds `userdata=<user text>;role=user;` (the prefix is 9 bytes, so it does
**not** fill whole blocks), escapes `;` and `=` in the user text, encrypts with CBC using 8-byte
blocks and a random IV prepended to the ciphertext, and grants admin rights if the plaintext
contains `;role=admin;`. Write `forge(make_cookie)` that calls `make_cookie(text)` once with text
of your choice and returns a modified cookie that decrypts to a string containing `;role=admin;`.

```python starter
def forge(make_cookie):
    pass
```

```python tests
import hashlib, secrets
def _F(k, i, h): return hashlib.sha256(k + bytes([i]) + h).digest()[:4]
def _x(a, b): return bytes(p ^ q for p, q in zip(a, b))
def _E(k, b):
    L, R = b[:4], b[4:]
    for i in range(8): L, R = R, _x(L, _F(k, i, R))
    return L + R
def _D(k, b):
    L, R = b[:4], b[4:]
    for i in reversed(range(8)): L, R = _x(R, _F(k, i, L)), L
    return L + R
for trial in range(5):
    KEY = secrets.token_bytes(16)
    calls = []
    def make_cookie(text):
        calls.append(text)
        text = text.replace(";", "%3B").replace("=", "%3D")
        m = b"userdata=" + text.encode() + b";role=user;"
        r = 8 - len(m) % 8; m += bytes([r]) * r
        prev = secrets.token_bytes(8); out = [prev]
        for i in range(0, len(m), 8):
            prev = _E(KEY, _x(m[i:i + 8], prev)); out.append(prev)
        return b"".join(out)
    c = forge(make_cookie)
    assert len(calls) == 1, "call make_cookie exactly once"
    bl = [c[i:i + 8] for i in range(0, len(c), 8)]
    plain = b"".join(_x(_D(KEY, bl[i]), bl[i - 1]) for i in range(1, len(bl)))
    assert b";role=admin;" in plain, plain
```

:::hint
`userdata=` is 9 bytes, so 7 filler bytes complete the second block. Then add a sacrificial block
of 8 bytes, then text that ends in `admin` with placeholders for `;` and `=`, so that the server's
suffix supplies the closing `;`. Write out the plaintext blocks on paper and check that both
placeholders fall in the same block. Remember that ciphertext block $C_j$ starts at byte $8j$,
because the IV occupies bytes 0 to 7.
:::

:::solution
```python
def forge(make_cookie):
    # Plaintext blocks (8 bytes each):
    #   P1 "userdata"  P2 "=AAAAAAA"  P3 "BBBBBBBB" (sacrificed)
    #   P4 "?role?ad"  P5 "min;role"  P6 "=user;" + padding
    text = "A" * 7 + "B" * 8 + "?role?admin"
    c = bytearray(make_cookie(text))
    mask = bytes(x ^ y for x, y in zip(b"?role?ad", b";role=ad"))
    for j in range(8):
        c[3 * 8 + j] ^= mask[j]       # editing C3 changes P4 and garbles P3
    return bytes(c)
```
Seven `A`s pad the 9-byte prefix to a block boundary, so our sacrificial block `BBBBBBBB` is
exactly $P_3$, and $P_4$ = `?role?ad` holds both placeholders. XORing the difference into $C_3$
(bytes 24 to 31) turns $P_4$ into `;role=ad`, and the server's suffix supplies the `;` after
`admin`. The plaintext becomes `userdata=AAAAAAA`, 8 garbage bytes, `;role=admin;role=user;`.
Alignment is the only real work: attackers simply count bytes. The defence is not better escaping
but integrity: authenticate the ciphertext (lesson 5) and reject anything you did not make.
:::
:::

:::exercise [hard] Two Feistel rounds are not a PRP
A 2-round Feistel network maps $(L_0, R_0)$ to $(L_2, R_2)$ with $L_1 = R_0$, $R_1 = L_0 \oplus
F_1(R_0)$, $L_2 = R_1$, $R_2 = L_1 \oplus F_2(R_1)$. Write `is_two_round_feistel(oracle)` that makes
two queries to `oracle` (a function on 8-byte blocks) and returns `True` if it believes the oracle
is a 2-round Feistel cipher, `False` if it believes it is a random permutation. Your distinguisher
should be right with advantage close to 1.

```python starter
def is_two_round_feistel(oracle):
    pass
```

```python tests
import hashlib, secrets
def _x(a, b): return bytes(p ^ q for p, q in zip(a, b))
def make_feistel():
    k = secrets.token_bytes(16)
    F = lambda i, h: hashlib.sha256(k + bytes([i]) + h).digest()[:4]
    def f(b):
        L, R = b[:4], b[4:]
        for i in range(2): L, R = R, _x(L, F(i, R))
        return L + R
    return f
def make_random_perm():
    table, used = {}, set()
    def f(b):
        if b not in table:
            while True:
                y = secrets.token_bytes(8)
                if y not in used: break
            table[b] = y; used.add(y)
        return table[b]
    return f
right = 0
for _ in range(200):
    right += is_two_round_feistel(make_feistel()) is True
    right += is_two_round_feistel(make_random_perm()) is False
assert right >= 396, f"only {right} of 400 correct"
```

:::hint
Query two inputs with the **same right half** $R_0$ and different left halves $L_0, L_0'$. Then
$R_1 \oplus R_1' = L_0 \oplus L_0'$, and $L_2 = R_1$. What does that say about the left halves of
the two outputs?
:::

:::solution
```python
def is_two_round_feistel(oracle):
    R = b"\x00" * 4
    y1 = oracle(b"\x00\x00\x00\x00" + R)
    y2 = oracle(b"\xff\xff\xff\xff" + R)
    diff = bytes(a ^ b for a, b in zip(y1[:4], y2[:4]))
    return diff == b"\xff\xff\xff\xff"
```
With equal $R_0$, $F_1(R_0)$ is the same in both queries, so $L_2 \oplus L_2' = R_1 \oplus R_1' =
L_0 \oplus L_0'$, which we chose to be `ff ff ff ff`. A 2-round Feistel network always passes this
test; a random permutation passes with probability about $2^{-32}$. So the advantage is
$1 - 2^{-32}$, and 2 rounds are hopeless, however good $F$ is. Luby and Rackoff showed 3 rounds
suffice against chosen-plaintext queries, which is why real Feistel ciphers use many more rounds
than the minimum: DES used 16.
:::
:::

:::summary
- A **block cipher** is a keyed permutation on $n$-bit blocks (AES: $n = 128$). Security means it is a **pseudorandom permutation**: indistinguishable from a random permutation.
- Good ciphers have **confusion** and **diffusion** (the avalanche effect), built from repeated rounds; a **Feistel** round $(L, R) \mapsto (R, L \oplus F(R))$ is invertible for any $F$.
- **IND-CPA** security: even choosing the messages, the attacker cannot tell which of two was encrypted. **Deterministic encryption can never meet it**, so modes need IVs or nonces.
- **ECB** leaks equal blocks: never use it. **CBC** needs a random, unpredictable IV and padding; **CTR** needs a never-repeated nonce and no padding.
- **PKCS#7** padding adds $r$ bytes of value $r$, $1 \le r \le B$; reveal nothing about padding errors.
- No mode here gives integrity: CBC and CTR are **malleable**. Use authenticated encryption from a vetted library; TOY64 is for learning only.
:::
