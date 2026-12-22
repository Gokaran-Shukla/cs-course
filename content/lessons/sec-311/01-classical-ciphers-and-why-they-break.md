---
title: "Classical ciphers and why they break"
minutes: 90
objectives:
  - "Define a cipher precisely, state Kerckhoffs's principle, and name the standard attack models"
  - "Implement shift, substitution, affine and Vigenère ciphers"
  - "Break shift and Vigenère ciphers automatically with frequency analysis, the chi-squared statistic and the index of coincidence"
  - "Explain why a huge key space alone does not make a cipher secure"
---

In 1586 Mary, Queen of Scots, sat imprisoned in an English country house, writing letters to
conspirators hidden in beer barrels. The letters were enciphered: each letter of the alphabet
was replaced by a symbol, and common words had symbols of their own. Mary trusted the cipher
with her life. But the barrels went through the hands of a spy, the letters were copied, and a
codebreaker named Thomas Phelippes recovered the plaintext by counting how often each symbol
appeared. The letters were used at her trial, and she was executed. The cipher had thousands
of millions of millions of possible keys, so nobody could try them all. It still fell in days.
This lesson shows you exactly how, by breaking four historical ciphers with a few lines of
Python, and draws out the lessons that shaped every modern cipher.

## The rules of the game: ciphers, goals and attackers

Before breaking anything, we need to say precisely what a cipher is and what it means for one
to be broken. Vague goals give vague (and usually false) security claims.

:::definition Cipher
A **cipher** (or **encryption scheme**) over a **message space** $\mathcal{M}$, a **key space**
$\mathcal{K}$ and a **ciphertext space** $\mathcal{C}$ is a pair of algorithms:

* **encryption** $E : \mathcal{K} \times \mathcal{M} \to \mathcal{C}$, written $c = E_k(m)$, and
* **decryption** $D : \mathcal{K} \times \mathcal{C} \to \mathcal{M}$, written $m = D_k(c)$,

together with a way of choosing a key, usually uniformly at random from $\mathcal{K}$. It must be
**correct**: $D_k(E_k(m)) = m$ for every key $k$ and every message $m$.
:::

The message $m$ is the **plaintext** and $c$ is the **ciphertext**. Encryption may also be
randomised (later lessons need that), but correctness must still hold for every random choice.

Encryption aims at **confidentiality**: an attacker who sees ciphertexts learns nothing useful
about the plaintexts. Two other goals are separate and will get their own lessons:
**integrity** (the attacker cannot change a message without being noticed) and
**authenticity** (the receiver can be sure who sent it). A cipher that hides messages perfectly
may still let an attacker flip their bits; you will do exactly that in lesson 3.

Who is the attacker, and what do they know? In 1883 the Dutch cryptographer Auguste Kerckhoffs
wrote down the rule that every modern designer follows:

:::important Kerckhoffs's principle
A cipher must stay secure even if everything about it except the key is public. The enemy
knows the system.
:::

The reasons are practical. Algorithms are built into software and hardware that the enemy can
buy, disassemble or steal; a key is a short string that is easy to change when it leaks, while
an algorithm is not. And a public algorithm can be studied by thousands of experts, so its
weaknesses are found before the enemy finds them. "Security through obscurity" usually means
"insecurity that nobody has looked at yet".

What the attacker can *do* is described by an **attack model**. The standard ones, from weakest
attacker to strongest:

| Attack model | The attacker has | Real example |
|---|---|---|
| **Ciphertext-only** (COA) | some ciphertexts | an eavesdropper on a radio link |
| **Known-plaintext** (KPA) | some plaintext–ciphertext pairs | weather reports sent at the same hour every day |
| **Chosen-plaintext** (CPA) | the encryptions of plaintexts of their choice | a web page that encrypts data the attacker typed into a form |
| **Chosen-ciphertext** (CCA) | also the decryptions of ciphertexts of their choice (except the target) | a server that reveals whether a forged ciphertext decrypted correctly |

A cipher is only as strong as the strongest attacker it resists, so modern ciphers are designed
to resist CPA and, with the help of lesson 5, CCA. Classical ciphers, as you are about to see, do
not even survive ciphertext-only attack.

## Shift ciphers and exhaustive search

Number the letters A = 0, B = 1, ..., Z = 25. The **shift cipher** (Julius Caesar used shift 3,
hence also **Caesar cipher**) has key space $\mathcal{K} = \{0, 1, \dots, 25\}$ and acts letter by
letter:

$$
E_k(m_1 m_2 \dots m_n) = c_1 c_2 \dots c_n, \qquad c_i = (m_i + k) \bmod 26, \qquad m_i = (c_i - k) \bmod 26 .
$$

This is the modular arithmetic of math-220: decryption works because $(m + k) - k \equiv m
\pmod{26}$. We will keep spaces and punctuation unchanged, which is a weakness in itself (word
lengths leak), but it makes the output readable.

```python run
def shift(text, k):
    out = []
    for ch in text.upper():
        if "A" <= ch <= "Z":
            out.append(chr((ord(ch) - 65 + k) % 26 + 65))
        else:
            out.append(ch)
    return "".join(out)

c = shift("ATTACK AT DAWN", 3)
print(c)
print(shift(c, -3))          # decryption is a shift by -k
print(shift(c, 23))          # -3 and 23 are the same modulo 26
```

With only 26 keys the attacker simply tries them all. This is **exhaustive key search** (or
**brute force**): its cost is $|\mathcal{K}|$ decryptions in the worst case and about
$|\mathcal{K}|/2$ on average.

```python run
def shift(text, k):
    return "".join(chr((ord(ch) - 65 + k) % 26 + 65) if "A" <= ch <= "Z" else ch for ch in text.upper())

c = "WKH NHB LV XQGHU WKH PDW"
for k in range(26):
    print(f"{k:2d}  {shift(c, -k)}")
```

A human spots the answer at once. A program needs a way to recognise English, which brings us
to the real weapon of classical cryptanalysis.

:::note A first lesson
The key space must be too large to search. Today "too large" means at least $2^{128}$ keys: even
a machine testing $10^{18}$ keys per second would need about $10^{13}$ years to search half of it.
But, as the next section shows, a large key space is necessary, not sufficient.
:::

## Frequency analysis and the chi-squared statistic

Letters in English are not equally common. In typical text about 12.7% of letters are E, 9.1%
are T and only 0.07% are Z. A shift cipher moves the whole histogram along by $k$ places, so the
most common ciphertext letter is probably E shifted by $k$.

To make this automatic we measure how well a candidate decryption fits English. Let $O_i$ be
the observed count of letter $i$ in a text of $N$ letters, and $E_i = N p_i$ the count expected
from English letter probabilities $p_i$. **Pearson's chi-squared statistic** (from math-222) is

$$
\chi^2 = \sum_{i=0}^{25} \frac{(O_i - E_i)^2}{E_i}.
$$

It is small when the counts look like English and large when they do not. To break a shift
cipher, decrypt with every key and keep the one with the smallest $\chi^2$.

```python run
ENGLISH = [8.2, 1.5, 2.8, 4.3, 12.7, 2.2, 2.0, 6.1, 7.0, 0.15, 0.77, 4.0, 2.4,
           6.7, 7.5, 1.9, 0.095, 6.0, 6.3, 9.1, 2.8, 0.98, 2.4, 0.15, 2.0, 0.074]
P = [x / sum(ENGLISH) for x in ENGLISH]          # probabilities summing to 1

def shift(text, k):
    return "".join(chr((ord(ch) - 65 + k) % 26 + 65) if "A" <= ch <= "Z" else ch for ch in text.upper())

def chi_squared(text):
    letters = [ord(ch) - 65 for ch in text.upper() if "A" <= ch <= "Z"]
    n = len(letters)
    counts = [0] * 26
    for x in letters:
        counts[x] += 1
    return sum((counts[i] - n * P[i]) ** 2 / (n * P[i]) for i in range(26))

def break_shift(c):
    return min(range(26), key=lambda k: chi_squared(shift(c, -k)))

c = shift("Frequency analysis was described by the Arab scholar al-Kindi in the ninth century", 11)
print(c)
k = break_shift(c)
print("best key:", k, "->", shift(c, -k))
```

The attacker needed no plaintext at all: this is a ciphertext-only attack, and it works on
messages of a few dozen letters.

:::example Which key does the statistic prefer, and how sure is it?
**Problem.** For the ciphertext `ZNKXK OY TU YAIN ZNOTM GY G YKIAXK IOVNKX` find the key, and
check that the winning key is clearly better than the runner-up.

**Plan.** Compute $\chi^2$ for all 26 decryptions, sort them, and compare the best two scores.

**Solution.**

1. Decrypt with every key and score each candidate.
2. Sort the 26 (score, key) pairs.
3. Print the top three with their plaintexts.

```python run
ENGLISH = [8.2, 1.5, 2.8, 4.3, 12.7, 2.2, 2.0, 6.1, 7.0, 0.15, 0.77, 4.0, 2.4,
           6.7, 7.5, 1.9, 0.095, 6.0, 6.3, 9.1, 2.8, 0.98, 2.4, 0.15, 2.0, 0.074]
P = [x / sum(ENGLISH) for x in ENGLISH]

def shift(text, k):
    return "".join(chr((ord(ch) - 65 + k) % 26 + 65) if "A" <= ch <= "Z" else ch for ch in text.upper())

def chi_squared(text):
    letters = [ord(ch) - 65 for ch in text if "A" <= ch <= "Z"]
    n = len(letters)
    return sum((letters.count(i) - n * P[i]) ** 2 / (n * P[i]) for i in range(26))

c = "ZNKXK OY TU YAIN ZNOTM GY G YKIAXK IOVNKX"
scores = sorted((chi_squared(shift(c, -k)), k) for k in range(26))
for s, k in scores[:3]:
    print(f"key {k:2d}  chi^2 = {s:8.1f}  {shift(c, -k)}")
```

**Check.** Key 6 gives `THERE IS NO SUCH THING AS A SECURE CIPHER` (a provocative claim this
module will refine) with $\chi^2 \approx 19$, while the runner-up scores about 78, four times
worse. Short
texts give noisy counts, so for very short messages you may need to look at the top few
candidates rather than trust the single best.
:::

## Substitution ciphers: a huge key space is not enough

The **monoalphabetic substitution cipher** replaces each letter by another according to a fixed
permutation $\pi$ of the alphabet: $c_i = \pi(m_i)$. The key is the permutation, so

$$
|\mathcal{K}| = 26! \approx 4.03 \times 10^{26} \approx 2^{88}.
$$

That is more keys than a shift cipher by a factor of $10^{25}$, far too many to search. Mary's
cipher was of this kind, with extra symbols for words. Yet it fell, because the permutation
does not change the *shape* of the histogram, only the labels. The most common ciphertext
letter is still probably E, the next probably T, and so on.

```python run
import random

text = ("IT WAS THE BEST OF TIMES IT WAS THE WORST OF TIMES IT WAS THE AGE OF WISDOM IT WAS THE "
        "AGE OF FOOLISHNESS IT WAS THE EPOCH OF BELIEF IT WAS THE EPOCH OF INCREDULITY IT WAS THE "
        "SEASON OF LIGHT IT WAS THE SEASON OF DARKNESS IT WAS THE SPRING OF HOPE IT WAS THE "
        "WINTER OF DESPAIR WE HAD EVERYTHING BEFORE US WE HAD NOTHING BEFORE US")

random.seed(1586)
alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
perm = random.sample(alphabet, 26)
key = dict(zip(alphabet, perm))
c = "".join(key.get(ch, ch) for ch in text)
print(c[:80], "...")

# Rank ciphertext letters by frequency and match them to English letters by frequency.
english_order = "ETAOINSHRDLCUMWFGYPBVKJXQZ"
counts = {ch: c.count(ch) for ch in alphabet}
cipher_order = sorted(alphabet, key=lambda ch: -counts[ch])
guess = dict(zip(cipher_order, english_order))
attempt = "".join(guess.get(ch, ch) for ch in c)
print(attempt[:80], "...")
right = sum(1 for a, b in zip(attempt, text) if a == b and a != " ")
print(f"letters right on the first guess: {right} of {sum(ch != ' ' for ch in text)}")
```

The first guess from frequencies alone gets only about a quarter of the letters right, but it
has already turned noise into a puzzle: the three-letter words that repeat again and again must
be `THE` and `WAS`, and each such insight fixes several key letters at once. Short texts never
match the textbook frequencies exactly, so ranking alone is a start, not a finish. Codebreakers use **bigram**
statistics too (TH, HE and IN are the commonest pairs in English) and patterns such as double
letters. Computers finish the job by **hill climbing**: start from the frequency guess, swap
two letters of the key, keep the swap if a bigram score improves, and repeat. A few thousand
swaps break a few hundred letters of ciphertext.

:::important The central lesson
A cipher is broken when the ciphertext leaks **structure** of the plaintext, however many keys
it has. The substitution cipher preserves letter frequencies, word lengths and repeated
patterns. A secure cipher must make ciphertexts look like random noise to anyone without the
key. Lesson 2 makes "look like random noise" precise.
:::

## The Vigenère cipher and the index of coincidence

To flatten the histogram, use several shifts in turn. The **Vigenère cipher** (16th century,
long called *le chiffre indéchiffrable*, "the indecipherable cipher") takes a keyword
$k_0 k_1 \dots k_{L-1}$ of length $L$ and shifts the $i$-th letter by $k_{i \bmod L}$:

$$
c_i = (m_i + k_{i \bmod L}) \bmod 26 .
$$

With key `LEMON`, the letter E is encrypted as P, I, Q, S or R depending on its position, so
ciphertext letter counts are much flatter than English. But the cipher has a fatal regularity:
the letters in positions $0, L, 2L, \dots$ were all shifted by the same amount. Split the
ciphertext into $L$ **columns** and each column is a shift cipher, which you already know how to
break. The only question is $L$.

To find $L$ we need a statistic that tells English-like text (one shift) apart from a mixture of
shifts. The **index of coincidence** of a text of $N$ letters with letter counts $n_0, \dots,
n_{25}$ is the probability that two letters picked at random from it (without replacement) are
the same:

$$
\mathrm{IC} = \frac{\sum_{i=0}^{25} n_i (n_i - 1)}{N (N - 1)} .
$$

For English, $\mathrm{IC} \approx \sum p_i^2 \approx 0.066$; for uniformly random letters it is
$1/26 \approx 0.038$. A shift does not change the IC (it only relabels the counts), so each
correct column has IC near 0.066, while columns for a wrong guess of $L$ mix several shifts and
score near 0.04. (William Friedman introduced this statistic in 1922.)

:::example Breaking Vigenère from ciphertext alone
**Problem.** Recover the key and the plaintext of a Vigenère ciphertext of about 500 letters,
knowing only that the key has at most 12 letters.

**Plan.** (1) For each candidate length $L$, split into $L$ columns and average their IC; take
the smallest $L$ whose average is close to English. (2) Break each column as a shift cipher with
$\chi^2$. (3) Decrypt and read.

**Solution.**

```python run
ENGLISH = [8.2, 1.5, 2.8, 4.3, 12.7, 2.2, 2.0, 6.1, 7.0, 0.15, 0.77, 4.0, 2.4,
           6.7, 7.5, 1.9, 0.095, 6.0, 6.3, 9.1, 2.8, 0.98, 2.4, 0.15, 2.0, 0.074]
P = [x / sum(ENGLISH) for x in ENGLISH]

def clean(text):
    return [ord(ch) - 65 for ch in text.upper() if "A" <= ch <= "Z"]

def vigenere(nums, key, sign=1):
    return [(x + sign * key[i % len(key)]) % 26 for i, x in enumerate(nums)]

def ic(nums):
    n = len(nums)
    return sum(nums.count(i) * (nums.count(i) - 1) for i in range(26)) / (n * (n - 1))

def chi2(nums):
    n = len(nums)
    return sum((nums.count(i) - n * P[i]) ** 2 / (n * P[i]) for i in range(26))

plain = clean("""Cryptography is the practice of protecting information by transforming it so
that only the intended reader can understand it. For most of history it was an art practised by
diplomats and soldiers, and most of the ciphers they trusted were broken by patient people with
pencils and paper. The shift towards a science began when mathematicians asked precise questions:
what exactly does the enemy know, what can the enemy do, and what would it mean for a cipher to be
secure? The answers changed the subject completely. Today the ciphers that protect your messages
are public, they have been attacked by experts for decades, and their security rests on clearly
stated assumptions about problems that nobody knows how to solve quickly.""")
secret_key = clean("KERCKHOFFS")
c = vigenere(plain, secret_key)
print("ciphertext:", "".join(chr(x + 65) for x in c[:60]), "...")
print("IC of plaintext %.4f, of ciphertext %.4f" % (ic(plain), ic(c)))

# Step 1: guess the key length from the average column IC
for L in range(1, 13):
    avg = sum(ic(c[j::L]) for j in range(L)) / L
    print(f"L = {L:2d}  average column IC = {avg:.4f}")
L = next(L for L in range(1, 13) if sum(ic(c[j::L]) for j in range(L)) / L > 0.058)

# Step 2: each column is a shift cipher
key = [min(range(26), key=lambda k: chi2([(x - k) % 26 for x in c[j::L]])) for j in range(L)]
print("key length", L, "key", "".join(chr(k + 65) for k in key))

# Step 3: decrypt
print("".join(chr(x + 65) for x in vigenere(c, key, -1))[:90], "...")
```

**Check.** The plaintext's IC is about 0.066 and the ciphertext's about 0.04, as predicted.
The column IC jumps to English levels at $L = 10$ and nowhere else in the range. (A multiple
such as 20 would also give English-like columns, which is why we take the *smallest* good
length.) Each of the ten columns has about 50 letters, enough for
$\chi^2$ to pick the right shift, and the key `KERCKHOFFS` comes out exactly.
:::

The older method of finding $L$, published by Friedrich Kasiski in 1863, looks for repeated
trigrams in the ciphertext: if the same plaintext word sits at the same key position twice, it
encrypts the same way, and the distance between the repeats is a multiple of $L$.

What made Vigenère breakable was the **reuse of a short key**. The obvious fix is a key as long
as the message, never reused. That is the one-time pad of lesson 2, and it is unbreakable in a
precise mathematical sense.

:::warning Common mistakes
1. **Treating a big key space as proof of security.** $26!$ keys did not save the substitution
   cipher. Exhaustive search is only the *least* clever attack. Security means *no* feasible
   attack works.
2. **Relying on a secret algorithm.** If your security disappears when the attacker reads your
   source code, you have violated Kerckhoffs's principle. Keep only the key secret.
3. **Forgetting Python's `%` with negative numbers.** Decryption computes $(c - k) \bmod 26$.
   In Python `(-3) % 26 == 23`, which is what you want; in C or JavaScript `-3 % 26 == -3`, a
   classic source of bugs when porting this code.
4. **Using the IC on very short texts.** With 20 letters the IC and $\chi^2$ are noisy; a wrong
   key can win. Check the top few candidates and read them.
5. **Choosing the largest key length that looks good.** Multiples of the true length also give
   English-like columns. Pick the smallest.
6. **Rolling your own cipher.** Everything in this lesson is for learning. Real systems use
   standard, vetted algorithms (AES, ChaCha20) through well-reviewed libraries, never homemade
   ciphers.
:::

:::quiz Quick check
- q: "Under Kerckhoffs's principle, what must stay secret for a cipher to be secure?"
  options: ["The encryption algorithm", "The key only", "The algorithm and the key", "The length of the plaintext"]
  answer: B
  solution: |
    1. Kerckhoffs's principle says the system must remain secure when everything except the key is public.
    2. So only the **key** must be secret (B).
    3. A and C assume the algorithm stays hidden, which the principle forbids relying on. D is wrong: most ciphers do reveal the length, and that is usually accepted.
- q: "An attacker sees the ciphertexts of messages that a web form builds from text the attacker typed. Which attack model is this?"
  options: ["Ciphertext-only", "Known-plaintext", "Chosen-plaintext", "Chosen-ciphertext"]
  answer: C
  solution: |
    1. The attacker chooses (types) the plaintext and then sees its encryption.
    2. That is a **chosen-plaintext** attack (C).
    3. It is stronger than known-plaintext (B), where the attacker cannot choose the messages, and different from chosen-ciphertext (D), which needs decryptions.
- q: "A text has index of coincidence 0.065. Which statements are reasonable? Select all that apply."
  type: multi
  options: ["It could be English plaintext", "It could be a shift-cipher encryption of English", "It is probably a Vigenère ciphertext with a long key", "It could be a substitution-cipher encryption of English"]
  answer: [A, B, D]
  solution: |
    1. English has IC about 0.066, so A is plausible.
    2. A shift or a substitution only relabels letters, so the multiset of counts and hence the IC is unchanged: B and D are plausible.
    3. Vigenère with a long key mixes many shifts and pushes the IC towards 1/26, about 0.038, so C is unlikely.
    4. The answer is **A, B and D**.
- q: "Why did the substitution cipher fall despite having about 2^88 keys?"
  options: ["Computers can try 2^88 keys quickly", "It preserves letter frequencies and patterns, so the key can be found piece by piece", "Its key is always a shift", "Its decryption is not unique"]
  answer: B
  solution: |
    1. 2^88 keys is far too many to search, so A is false.
    2. The attack never searches all keys: it uses the fact that the ciphertext histogram is the plaintext histogram with relabelled letters, and fixes the key letter by letter (B).
    3. C is false (any permutation is allowed) and D is false (a permutation is invertible).
:::

## Exercises

:::exercise [easy] A Caesar cipher that keeps case
Write `caesar(text, k)` that shifts upper-case letters within A–Z and lower-case letters within
a–z by `k` places (any integer, possibly negative or larger than 26), leaving every other
character unchanged.

```python starter
def caesar(text, k):
    # your code here
    pass
```

```python tests
assert caesar("Hello, World!", 3) == "Khoor, Zruog!", caesar("Hello, World!", 3)
assert caesar("xyz XYZ", 3) == "abc ABC", "letters must wrap round"
assert caesar(caesar("Attack at dawn 0600", 7), -7) == "Attack at dawn 0600"
assert caesar("abc", 29) == caesar("abc", 3), "a shift of 29 is a shift of 3"
assert caesar("abc", -1) == "zab"
```

:::solution
```python
def caesar(text, k):
    out = []
    for ch in text:
        if "A" <= ch <= "Z":
            out.append(chr((ord(ch) - ord("A") + k) % 26 + ord("A")))
        elif "a" <= ch <= "z":
            out.append(chr((ord(ch) - ord("a") + k) % 26 + ord("a")))
        else:
            out.append(ch)
    return "".join(out)
```
Each letter is turned into a number 0–25 by subtracting the code of `A` (or `a`), shifted
modulo 26, and turned back. Python's `%` always returns a value in 0–25 for a positive modulus,
so negative shifts and shifts above 26 both work without special cases.
:::
:::

:::exercise [easy] Letter counts
Write `letter_counts(text)` returning a list of 26 integers: how many times A, B, ..., Z occur
in `text`, ignoring case and ignoring every non-letter.

```python starter
def letter_counts(text):
    # your code here
    pass
```

```python tests
assert letter_counts("") == [0] * 26
c = letter_counts("Hello, World!")
assert c[ord("L") - 65] == 3 and c[ord("O") - 65] == 2 and c[ord("H") - 65] == 1
assert sum(c) == 10, "only the 10 letters count"
assert letter_counts("Zz") [25] == 2, "case is ignored"
```

:::solution
```python
def letter_counts(text):
    counts = [0] * 26
    for ch in text.upper():
        if "A" <= ch <= "Z":
            counts[ord(ch) - 65] += 1
    return counts
```
Upper-casing first means `z` and `Z` land in the same bucket. This histogram is the raw
material for every attack in this lesson.
:::
:::

:::exercise [medium] The affine cipher
The **affine cipher** encrypts letter $x$ as $(a x + b) \bmod 26$. Write `affine_encrypt(text, a, b)`
and `affine_decrypt(text, a, b)` for upper-case text (leave non-letters alone). Decryption is
$x = a^{-1}(y - b) \bmod 26$. Raise `ValueError` if $\gcd(a, 26) \ne 1$, because then encryption
is not one-to-one.

```python starter
from math import gcd

def affine_encrypt(text, a, b):
    pass

def affine_decrypt(text, a, b):
    pass
```

```python tests
assert affine_encrypt("AFFINE CIPHER", 5, 8) == "IHHWVC SWFRCP"
assert affine_decrypt("IHHWVC SWFRCP", 5, 8) == "AFFINE CIPHER"
for a in [1, 3, 5, 7, 9, 11, 15, 17, 19, 21, 23, 25]:
    assert affine_decrypt(affine_encrypt("THE QUICK BROWN FOX", a, 4), a, 4) == "THE QUICK BROWN FOX"
try:
    affine_encrypt("ABC", 13, 1)
    assert False, "a = 13 shares a factor with 26 and must be rejected"
except ValueError:
    pass
```

:::hint
`pow(a, -1, 26)` gives the inverse of `a` modulo 26 (math-220, lesson 7). There are
$\varphi(26) = 12$ valid values of $a$, so the key space has only $12 \times 26 = 312$ keys.
:::

:::solution
```python
from math import gcd

def _check(a):
    if gcd(a, 26) != 1:
        raise ValueError("a must be coprime to 26")

def affine_encrypt(text, a, b):
    _check(a)
    return "".join(chr((a * (ord(ch) - 65) + b) % 26 + 65) if "A" <= ch <= "Z" else ch
                   for ch in text)

def affine_decrypt(text, a, b):
    _check(a)
    a_inv = pow(a, -1, 26)
    return "".join(chr(a_inv * (ord(ch) - 65 - b) % 26 + 65) if "A" <= ch <= "Z" else ch
                   for ch in text)
```
If $\gcd(a, 26) = d > 1$ then $x$ and $x + 26/d$ encrypt to the same letter, so decryption would
be ambiguous; that is why such keys are excluded. With only 312 keys, exhaustive search plus
$\chi^2$ breaks the affine cipher instantly.
:::
:::

:::exercise [medium] Index of coincidence
Write `index_of_coincidence(text)` that ignores non-letters and case and returns
$\sum n_i(n_i - 1) / (N(N - 1))$. Return `0.0` if there are fewer than two letters.

```python starter
def index_of_coincidence(text):
    pass
```

```python tests
assert index_of_coincidence("") == 0.0 and index_of_coincidence("a") == 0.0
assert index_of_coincidence("AAAA") == 1.0, "all letters equal: IC is 1"
assert index_of_coincidence("ABCD") == 0.0, "all letters different: IC is 0"
assert abs(index_of_coincidence("AAB B") - 2 / 6) < 1e-12, "n_A = 2, n_B = 2, N = 4"
alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" * 40
assert abs(index_of_coincidence(alphabet) - 1 / 26) < 0.001
```

:::solution
```python
def index_of_coincidence(text):
    letters = [ch for ch in text.upper() if "A" <= ch <= "Z"]
    n = len(letters)
    if n < 2:
        return 0.0
    counts = {}
    for ch in letters:
        counts[ch] = counts.get(ch, 0) + 1
    return sum(k * (k - 1) for k in counts.values()) / (n * (n - 1))
```
Picking two letters without replacement, the chance both are letter $i$ is
$\frac{n_i}{N}\cdot\frac{n_i - 1}{N - 1}$; summing over $i$ gives the formula. For a long uniform
text each $n_i \approx N/26$ and the IC tends to $1/26$.
:::
:::

:::exercise [hard] A known-plaintext attack on the affine cipher
You learn that the affine ciphertext `"CZ"` encrypts the plaintext `"ET"`. Write
`affine_kpa(p1, c1, p2, c2)` that takes two plaintext letters and their ciphertext letters and
returns the key `(a, b)` with $0 \le b < 26$, or `None` if the pairs do not determine a unique
valid key.

```python starter
from math import gcd

def affine_kpa(p1, c1, p2, c2):
    pass
```

```python tests
from math import gcd
assert affine_kpa("E", "C", "T", "Z") == (5, 8), affine_kpa("E", "C", "T", "Z")
for a in [3, 5, 7, 11, 25]:
    for b in [0, 9, 17]:
        enc = lambda ch: chr((a * (ord(ch) - 65) + b) % 26 + 65)
        assert affine_kpa("A", enc("A"), "B", enc("B")) == (a, b)
assert affine_kpa("A", "C", "C", "E") is None, "a difference of 2 is not invertible mod 26"
```

:::hint
Subtract the two equations $c_1 \equiv a p_1 + b$ and $c_2 \equiv a p_2 + b \pmod{26}$ to remove
$b$: $c_1 - c_2 \equiv a(p_1 - p_2)$. This has a unique solution only if $p_1 - p_2$ is invertible
modulo 26. Then $b = c_1 - a p_1$. Finally check that $\gcd(a, 26) = 1$.
:::

:::solution
```python
from math import gcd

def affine_kpa(p1, c1, p2, c2):
    x1, y1, x2, y2 = (ord(ch) - 65 for ch in (p1, c1, p2, c2))
    d = (x1 - x2) % 26
    if gcd(d, 26) != 1:
        return None
    a = (y1 - y2) * pow(d, -1, 26) % 26
    if gcd(a, 26) != 1:
        return None
    b = (y1 - a * x1) % 26
    return (a, b)
```
Two known letters give two linear congruences in the unknowns $a, b$. Eliminating $b$ leaves
$a(p_1 - p_2) \equiv c_1 - c_2$, solved by multiplying by the inverse of $p_1 - p_2$. For E→C,
T→Z: $d = 4 - 19 \equiv 11$, $11^{-1} \equiv 19$ (since $11 \cdot 19 = 209 = 8 \cdot 26 + 1$),
$a \equiv (2 - 25) \cdot 19 \equiv 3 \cdot 19 \equiv 5$, and $b \equiv 2 - 5 \cdot 4 \equiv 8$. Every **linear** cipher falls to known plaintext like this,
which is why modern block ciphers are deliberately non-linear (lesson 3).
:::
:::

:::exercise [hard] Break Vigenère automatically
Write `break_vigenere(ciphertext, max_len=12)` returning the key as an upper-case string. The
ciphertext contains only upper-case letters. Use the column IC to find the smallest plausible key
length, then $\chi^2$ on each column. The English frequency table is given in the starter.

```python starter
ENGLISH = [8.2, 1.5, 2.8, 4.3, 12.7, 2.2, 2.0, 6.1, 7.0, 0.15, 0.77, 4.0, 2.4,
           6.7, 7.5, 1.9, 0.095, 6.0, 6.3, 9.1, 2.8, 0.98, 2.4, 0.15, 2.0, 0.074]
P = [x / sum(ENGLISH) for x in ENGLISH]

def break_vigenere(ciphertext, max_len=12):
    pass
```

```python tests
text = """It is a truth universally acknowledged, that a single man in possession of a good
fortune, must be in want of a wife. However little known the feelings or views of such a man may
be on his first entering a neighbourhood, this truth is so well fixed in the minds of the
surrounding families, that he is considered the rightful property of some one or other of their
daughters. My dear Mr Bennet, said his lady to him one day, have you heard that Netherfield Park
is let at last? Mr Bennet replied that he had not. But it is, returned she; for Mrs Long has just
been here, and she told me all about it. Mr Bennet made no answer. Do you not want to know who has
taken it? cried his wife impatiently. You want to tell me, and I have no objection to hearing it."""
nums = [ord(ch) - 65 for ch in text.upper() if "A" <= ch <= "Z"]
for key in ["LEMON", "CIPHER", "BABBAGE", "SECRETKEY"]:
    k = [ord(ch) - 65 for ch in key]
    c = "".join(chr((x + k[i % len(k)]) % 26 + 65) for i, x in enumerate(nums))
    got = break_vigenere(c)
    assert got == key, f"expected {key}, got {got}"
```

:::hint
For each $L$ from 1 upwards, compute the average IC of the columns `c[j::L]`; stop at the first
$L$ whose average exceeds about 0.058. For column $j$, try every shift $k$, undo it, and keep the
$k$ with the smallest $\chi^2$.
:::

:::solution
```python
ENGLISH = [8.2, 1.5, 2.8, 4.3, 12.7, 2.2, 2.0, 6.1, 7.0, 0.15, 0.77, 4.0, 2.4,
           6.7, 7.5, 1.9, 0.095, 6.0, 6.3, 9.1, 2.8, 0.98, 2.4, 0.15, 2.0, 0.074]
P = [x / sum(ENGLISH) for x in ENGLISH]

def _ic(nums):
    n = len(nums)
    return sum(nums.count(i) * (nums.count(i) - 1) for i in range(26)) / (n * (n - 1))

def _chi2(nums):
    n = len(nums)
    return sum((nums.count(i) - n * P[i]) ** 2 / (n * P[i]) for i in range(26))

def break_vigenere(ciphertext, max_len=12):
    c = [ord(ch) - 65 for ch in ciphertext]
    scores = {L: sum(_ic(c[j::L]) for j in range(L)) / L for L in range(1, max_len + 1)}
    good = [L for L in scores if scores[L] > 0.058]
    L = min(good) if good else max(scores, key=scores.get)
    key = ""
    for j in range(L):
        col = c[j::L]
        k = min(range(26), key=lambda s: _chi2([(x - s) % 26 for x in col]))
        key += chr(k + 65)
    return key
```
The column IC detects the right period because each correct column is a single shift of English.
Taking the smallest good $L$ avoids returning `LEMONLEMON` for `LEMON`. If no length looks
English (for a very short text), we fall back to the best-scoring length. With about 600 letters
and keys up to 9 letters, each column has at least 60 letters, plenty for $\chi^2$.
:::
:::

:::summary
- A **cipher** is a pair $(E, D)$ with $D_k(E_k(m)) = m$; its goal here is **confidentiality**, which is different from **integrity** and **authenticity**.
- **Kerckhoffs's principle**: only the key is secret. Attack models range from ciphertext-only through known- and chosen-plaintext to chosen-ciphertext.
- Shift ciphers fall to **exhaustive search**; a large key space is necessary but not sufficient.
- **Frequency analysis** with $\chi^2 = \sum (O_i - E_i)^2 / E_i$ recognises English automatically; substitution ciphers ($26! \approx 2^{88}$ keys) fall because they preserve frequencies and patterns.
- The **index of coincidence** (about 0.066 for English, 0.038 for random letters) reveals the Vigenère key length; each column is then a shift cipher.
- Classical ciphers leak **structure** and **reuse keys**. Modern ciphers must make ciphertexts look random, and all toy code here is for learning only: real systems use vetted algorithms through vetted libraries.
:::
