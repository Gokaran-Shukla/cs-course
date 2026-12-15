---
title: "Number theory and modular arithmetic"
minutes: 90
objectives:
  - "Use the division algorithm and compute remainders correctly, including for negative numbers in Python"
  - "Compute greatest common divisors with Euclid's algorithm, and Bézout coefficients with the extended algorithm"
  - "Calculate in modular arithmetic, including fast modular exponentiation"
  - "Decide when a modular inverse exists, compute it, and solve linear congruences and systems with the Chinese remainder theorem"
  - "State and use Fermat's little theorem and Euler's theorem, and explain why RSA decryption works"
---

Every time your browser shows a padlock, it has just done arithmetic with numbers hundreds of digits
long, such as raising a 600-digit number to a 600-digit power, and kept only the remainder on
division by a third 600-digit number. Written out in full, that power would have more digits than
there are atoms in the universe, yet your phone does it in a millisecond. How? And why does the
result let two strangers share a secret over a network that anyone can listen to? The answers come
from **number theory**, the study of the integers, which for two thousand years was admired as the
purest mathematics with no practical use at all. This lesson builds the tools, divisibility, gcds,
modular arithmetic, inverses and Fermat's theorem, and at the end you will see exactly why the RSA
cryptosystem, which you build in this module's project, works.

## Division, remainders and primes

You know that $17 = 3 \cdot 5 + 2$: 17 divided by 5 is 3, remainder 2. This holds for every integer,
negative ones included.

:::theorem The division algorithm
For all integers $a$ and $b$ with $b > 0$, there are unique integers $q$ (the **quotient**) and $r$ (the
**remainder**) with

$$a = qb + r \quad \text{and} \quad 0 \le r < b.$$

We write $r = a \bmod b$.
:::

:::proof
*Existence.* Let $q = \lfloor a/b \rfloor$, the largest integer with $qb \le a$, and $r = a - qb$. Then
$r \ge 0$, and $r < b$ because otherwise $(q + 1)b \le a$, contradicting the choice of $q$.
*Uniqueness.* If $a = qb + r = q'b + r'$ with both remainders in $[0, b)$, then $b(q - q') = r' - r$. The
right side lies strictly between $-b$ and $b$ and is a multiple of $b$, so it is 0. Hence $r = r'$ and
$q = q'$. $\blacksquare$
:::

Python's `//` and `%` follow this theorem exactly when the divisor is positive: `a // b` is
$\lfloor a/b \rfloor$ and `a % b` is always in `range(b)`. Many other languages (C, Java, JavaScript)
instead round the quotient towards zero, so their `-7 % 3` is `-1`. Number theory needs the
remainder in $[0, b)$, so in those languages you write `((a % b) + b) % b`.

```python run
for a in [17, -17, 0, 5]:
    q, r = a // 5, a % 5
    print(f"{a:>4} = {q:>3} * 5 + {r}", "  check:", q * 5 + r == a)
print("divmod(-7, 3) =", divmod(-7, 3))
```

Recall (math-120, lesson 4) that $a$ **divides** $b$, written $a \mid b$, when $b = ak$ for an integer $k$;
equivalently, for $a > 0$, when $b \bmod a = 0$. A **prime** is an integer $p \ge 2$ whose only positive
divisors are 1 and $p$; an integer $n \ge 2$ that is not prime is **composite**. Math-120 proved, by
strong induction, that every integer $n \ge 2$ is a product of primes, and, by contradiction, that
there are infinitely many primes. The **fundamental theorem of arithmetic** adds that the
factorisation is **unique** apart from the order of the factors: $360 = 2^3 \cdot 3^2 \cdot 5$ and in no
other way. Uniqueness is harder than it looks, and we prove it in the section on Bézout's identity.

To list all primes up to $N$, the **sieve of Eratosthenes** crosses out the multiples of each prime in
turn; whatever survives is prime. Only primes up to $\sqrt N$ need to sieve, because a composite
$n \le N$ has a prime factor at most $\sqrt n$ (if both factors of $n = ab$ exceeded $\sqrt n$, then
$ab > n$).

```python run
def primes_up_to(N):
    is_prime = [True] * (N + 1)
    is_prime[0:2] = [False, False]
    p = 2
    while p * p <= N:
        if is_prime[p]:
            for multiple in range(p * p, N + 1, p):
                is_prime[multiple] = False
        p += 1
    return [n for n in range(N + 1) if is_prime[n]]

print(primes_up_to(60))
print("primes below a million:", len(primes_up_to(10**6)))
```

## Greatest common divisors and Euclid's algorithm

The **greatest common divisor** $\gcd(a, b)$ of integers $a, b$, not both zero, is the largest integer
dividing both; by convention $\gcd(0, 0) = 0$. If $\gcd(a, b) = 1$, the numbers are **coprime**. Two
fractions reduce to lowest terms by dividing by the gcd, and, as you will see, the gcd decides
whether division is possible in modular arithmetic.

You could find the gcd by factorising both numbers, but factorising large numbers is believed to be
very hard: RSA's security rests on it. Euclid's algorithm, about 2,300 years old, avoids factorising
altogether. It rests on one lemma.

:::theorem Lemma
For integers $a$ and $b > 0$: $\gcd(a, b) = \gcd(b, a \bmod b)$.
:::

:::proof
Let $r = a \bmod b = a - qb$. If $d$ divides $a$ and $b$, it divides $a - qb = r$. Conversely, if $d$
divides $b$ and $r$, it divides $qb + r = a$. So the pairs $(a, b)$ and $(b, r)$ have exactly the same
common divisors, and therefore the same greatest one. $\blacksquare$
:::

**Euclid's algorithm** applies the lemma until the second number is 0, and then uses
$\gcd(g, 0) = g$:

```python run
def gcd(a, b):
    while b != 0:
        print(f"  gcd({a}, {b})")
        a, b = b, a % b
    return a

print("gcd(1071, 462) =", gcd(1071, 462))
print("gcd(89, 55) =", gcd(89, 55))
```

The remainders strictly decrease and stay non-negative, so the loop ends. How fast? The second run
above shows the worst case: consecutive **Fibonacci numbers** (lesson 4), where every quotient is 1 and
the numbers shrink as slowly as possible. **Lamé's theorem** (1844) makes this precise: the number of
division steps is at most five times the number of decimal digits of the smaller number. Since
$F_n \approx \varphi^n/\sqrt5$, the number of steps grows only logarithmically: a gcd of two 600-digit
numbers takes at most about 3,000 steps, usually far fewer. Two more facts: every common divisor of $a$
and $b$ divides $\gcd(a, b)$ (it survives every step of the algorithm), and the **least common
multiple** is $\operatorname{lcm}(a, b) = ab/\gcd(a, b)$ for positive $a, b$. Python provides
`math.gcd` and `math.lcm`.

## Bézout's identity and the extended algorithm

Run Euclid's algorithm backwards and something remarkable appears: the gcd is a combination of the
original numbers.

:::theorem Bézout's identity
For all integers $a, b$ there are integers $x, y$ with $ax + by = \gcd(a, b)$.
:::

The **extended Euclidean algorithm** finds $x$ and $y$ along the way. Keep every number in the
algorithm written as a combination of $a$ and $b$. At the start, $a = a \cdot 1 + b \cdot 0$ and
$b = a \cdot 0 + b \cdot 1$. Each new remainder is $r = (\text{previous}) - q \cdot (\text{current})$,
so its coefficients are obtained from the previous two by the same subtraction. When the remainder
reaches 0, the last non-zero one is the gcd, together with its coefficients. Because every step
produces integer coefficients, this is also the proof of Bézout's identity.

```python run
def ext_gcd(a, b):
    """Return (g, x, y) with a*x + b*y == g == gcd(a, b)."""
    old_r, r = a, b
    old_x, x = 1, 0
    old_y, y = 0, 1
    while r != 0:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_x, x = x, old_x - q * x
        old_y, y = y, old_y - q * y
    return old_r, old_x, old_y

g, x, y = ext_gcd(1071, 462)
print(f"gcd = {g} = 1071*({x}) + 462*({y}) = {1071 * x + 462 * y}")
```

:::example Bézout coefficients by hand
**Problem.** Find $\gcd(252, 198)$ and integers $x, y$ with $252x + 198y = \gcd(252, 198)$.

**Plan.** Run Euclid's algorithm, writing each remainder as a combination of 252 and 198.

**Solution.**

| step | division | remainder as a combination |
|---|---|---|
| start | | $252 = 252(1) + 198(0)$, $198 = 252(0) + 198(1)$ |
| 1 | $252 = 1 \cdot 198 + 54$ | $54 = 252(1) + 198(-1)$ |
| 2 | $198 = 3 \cdot 54 + 36$ | $36 = 198 - 3 \cdot 54 = 252(-3) + 198(4)$ |
| 3 | $54 = 1 \cdot 36 + 18$ | $18 = 54 - 36 = 252(4) + 198(-5)$ |
| 4 | $36 = 2 \cdot 18 + 0$ | stop: the gcd is the last non-zero remainder |

1. The last non-zero remainder is $\gcd(252, 198) = 18$.
2. Its row gives $x = 4$, $y = -5$.

```python run
def ext_gcd(a, b):
    old_r, r, old_x, x, old_y, y = a, b, 1, 0, 0, 1
    while r:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_x, x = x, old_x - q * x
        old_y, y = y, old_y - q * y
    return old_r, old_x, old_y

print(ext_gcd(252, 198), 252 * 4 + 198 * (-5))
```

**Check.** $252 \cdot 4 - 198 \cdot 5 = 1008 - 990 = 18$, and the code agrees. The coefficients are not
unique: adding $198/18 = 11$ to $x$ and subtracting $252/18 = 14$ from $y$ gives another pair,
$252 \cdot 15 + 198 \cdot (-19) = 18$.
:::

Bézout's identity is the key to uniqueness of factorisation.

:::theorem Euclid's lemma
If a prime $p$ divides a product $ab$, then $p \mid a$ or $p \mid b$.
:::

:::proof
Suppose $p \mid ab$ but $p \nmid a$. The only positive divisors of $p$ are 1 and $p$, so
$\gcd(p, a) = 1$, and by Bézout $px + ay = 1$ for some integers $x, y$. Multiply by $b$:
$pbx + (ab)y = b$. Both terms on the left are multiples of $p$, so $p \mid b$. $\blacksquare$
:::

Uniqueness of prime factorisation now follows. Suppose some number had two different factorisations,
and take the smallest such number $n = p_1 p_2 \cdots p_k = q_1 q_2 \cdots q_m$. The prime $p_1$ divides
the product of the $q$'s, so by Euclid's lemma (applied repeatedly) it divides some $q_j$, and since
$q_j$ is prime, $p_1 = q_j$. Cancelling it gives a smaller number with two different factorisations,
contradicting the choice of $n$. $\blacksquare$ (The lemma really needs $p$ prime: $6 \mid 4 \cdot 9$,
but $6$ divides neither 4 nor 9.)

## Modular arithmetic

Lesson 5 proved that **congruence modulo $n$**, $a \equiv b \pmod n$ when $n \mid (a - b)$, is an
equivalence relation whose classes are the $n$ residue classes $[0], [1], \dots, [n-1]$. Equivalently,
$a \equiv b \pmod n$ exactly when $a \bmod n = b \bmod n$. The set of classes is written
$\mathbb{Z}_n$ (or $\mathbb{Z}/n\mathbb{Z}$), and you can calculate with it as with ordinary numbers,
thanks to this theorem:

:::theorem Congruence respects addition and multiplication
If $a \equiv a' \pmod n$ and $b \equiv b' \pmod n$, then $a + b \equiv a' + b'$ and
$ab \equiv a'b' \pmod n$.
:::

:::proof
$(a + b) - (a' + b') = (a - a') + (b - b')$, a sum of two multiples of $n$. For products, add and
subtract $ab'$: $ab - a'b' = a(b - b') + b'(a - a')$, again a sum of multiples of $n$. $\blacksquare$
:::

In practice this means: **reduce as early and as often as you like**. To find the last digit of
$2^{100}$, work modulo 10 and keep only last digits at every step. Clock arithmetic, days of the week,
hash tables (`hash(key) % size`), check digits on ISBNs and bank cards, and the wrap-around arithmetic
of fixed-width integers in hardware (modulo $2^{32}$ or $2^{64}$) are all modular arithmetic.

The theorem also turns a slow power into a fast one. To compute $a^e \bmod m$, multiplying by $a$ a
total of $e$ times is hopeless when $e$ has 600 digits. **Fast exponentiation** (also called
**square-and-multiply**) uses the binary digits of $e$, exactly like the matrix powers of lesson 4:
$a^{13} = a^{8} \cdot a^{4} \cdot a^{1}$ because $13 = 1101_2$, and $a, a^2, a^4, a^8, \dots$ come from
repeated squaring, each reduced modulo $m$ so the numbers never grow beyond $m^2$.

```python run
def mod_pow(a, e, m):
    result = 1
    a %= m
    while e > 0:
        if e & 1:                    # this binary digit of e is 1
            result = result * a % m
        a = a * a % m                # a, a^2, a^4, a^8, ... (mod m)
        e >>= 1
    return result

print(mod_pow(2, 100, 10), pow(2, 100) % 10)
big_m = 2**521 - 1                    # a prime with 157 digits
x = mod_pow(3, big_m - 1, big_m)
print("3^(m-1) mod m =", x, "  same as pow:", x == pow(3, big_m - 1, big_m))
```

The loop runs once per binary digit of $e$, with at most two multiplications each time, so it does
$O(\log e)$ multiplications: at most about 2,000 for a 300-digit exponent (which has about 1,000 bits),
instead of a number of multiplications with 300 digits.
Python's built-in `pow(a, e, m)` does the same thing, faster.

:::example The last two digits of $7^{2026}$
**Problem.** Find $7^{2026} \bmod 100$, by hand, and check with Python.

**Plan.** Look for a small power of 7 that is $\equiv 1 \pmod{100}$; then most of the exponent
disappears.

**Solution.**

1. $7^2 = 49$ and $7^4 = 49^2 = 2401 \equiv 1 \pmod{100}$.
2. $2026 = 4 \cdot 506 + 2$, so $7^{2026} = (7^4)^{506} \cdot 7^2$.
3. By the theorem, we may replace $7^4$ by 1: $7^{2026} \equiv 1^{506} \cdot 49 = 49 \pmod{100}$.

```python run
print(pow(7, 2026, 100))
print(str(7**2026)[-2:], "(from all", len(str(7**2026)), "digits)")
```

**Check.** Python agrees, both with fast exponentiation and by computing all 1,713 digits. Finding a
power that is 1 is the trick that Euler's theorem, at the end of the lesson, makes systematic.
:::

## Inverses, linear congruences and the Chinese remainder theorem

In $\mathbb{Z}_n$ you can add, subtract and multiply. Can you divide? Dividing by $a$ means
multiplying by an **inverse**: a number $x$ with $ax \equiv 1 \pmod n$, written $a^{-1} \bmod n$.
Modulo 7, $3 \cdot 5 = 15 \equiv 1$, so $3^{-1} \equiv 5$. Modulo 12, the number 4 has no inverse: $4x$
is always one of $0, 4, 8$ modulo 12, never 1.

:::theorem Modular inverses
$a$ has an inverse modulo $n$ if and only if $\gcd(a, n) = 1$. The inverse is then unique modulo $n$,
and the extended Euclidean algorithm finds it.
:::

:::proof
If $\gcd(a, n) = 1$, Bézout gives $ax + ny = 1$, so $ax \equiv 1 \pmod n$. Conversely, if
$ax \equiv 1$ then $ax - 1 = ny$ for some $y$, so $ax - ny = 1$, and any common divisor of $a$ and $n$
divides 1. If $x$ and $x'$ are both inverses, then $x \equiv x(ax') = (xa)x' \equiv x' \pmod n$.
$\blacksquare$
:::

So when $p$ is prime, **every** non-zero element of $\mathbb{Z}_p$ has an inverse: $\mathbb{Z}_p$ is a
**field**, in which you can add, subtract, multiply and divide (except by 0) as with rational numbers.
Finite fields underlie error-correcting codes, elliptic-curve cryptography and secret sharing. In
Python 3.8 and later, `pow(a, -1, n)` computes an inverse, raising `ValueError` when none exists.

A **linear congruence** $ax \equiv b \pmod n$ is solved like an equation. If $\gcd(a, n) = 1$, multiply
both sides by $a^{-1}$: the unique solution is $x \equiv a^{-1}b$. For example $3x \equiv 4 \pmod 7$
gives $x \equiv 5 \cdot 4 = 20 \equiv 6$. (Check: $18 \equiv 4$.) If $g = \gcd(a, n) > 1$, there are
solutions only when $g \mid b$, and then exactly $g$ of them modulo $n$; you will prove this in the
exercises.

Now suppose you know a number's remainders modulo several numbers. Around the 4th century, the Chinese
mathematician Sun Zi asked: *a number leaves remainder 2 when counted in threes, 3 when counted in
fives and 2 when counted in sevens; what is it?*

:::theorem Chinese remainder theorem (CRT)
If $n_1, \dots, n_k$ are pairwise coprime and $N = n_1 n_2 \cdots n_k$, then for any integers
$a_1, \dots, a_k$ the system $x \equiv a_i \pmod{n_i}$ ($i = 1, \dots, k$) has exactly one solution
modulo $N$.
:::

:::proof
*Existence.* Let $N_i = N/n_i$, the product of the other moduli. It is coprime to $n_i$, so it has an
inverse $M_i$ modulo $n_i$. Put $x = \sum_i a_i N_i M_i$. Modulo $n_j$, every term with $i \ne j$ is 0
(since $n_j \mid N_i$), and the $j$-th term is $a_j \cdot N_j M_j \equiv a_j \cdot 1$. *Uniqueness.* If $x$
and $x'$ both solve the system, every $n_i$ divides $x - x'$; the $n_i$ are pairwise coprime, so (by
unique factorisation) their product $N$ divides $x - x'$. $\blacksquare$
:::

:::example Sun Zi's puzzle
**Problem.** Solve $x \equiv 2 \pmod 3$, $x \equiv 3 \pmod 5$, $x \equiv 2 \pmod 7$.

**Plan.** Use the construction in the proof with $N = 105$.

**Solution.**

1. $N_1 = 35$, and $35 \equiv 2 \pmod 3$, whose inverse is $M_1 = 2$ (since $2 \cdot 2 = 4 \equiv 1$).
2. $N_2 = 21 \equiv 1 \pmod 5$, so $M_2 = 1$.
3. $N_3 = 15 \equiv 1 \pmod 7$, so $M_3 = 1$.
4. $x = 2 \cdot 35 \cdot 2 + 3 \cdot 21 \cdot 1 + 2 \cdot 15 \cdot 1 = 140 + 63 + 30 = 233 \equiv 23 \pmod{105}$.

```python run
moduli, residues = [3, 5, 7], [2, 3, 2]
N = 3 * 5 * 7
x = sum(a * (N // n) * pow(N // n, -1, n) for a, n in zip(residues, moduli)) % N
print("x =", x, " remainders:", [x % n for n in moduli])
print("brute force:", [y for y in range(N) if all(y % n == a for a, n in zip(residues, moduli))])
```

**Check.** $23 = 7 \cdot 3 + 2 = 4 \cdot 5 + 3 = 3 \cdot 7 + 2$, and the brute force finds no other
solution below 105, as the theorem promises. The CRT is also a speed-up: a computation modulo a large
$N = pq$ can be split into two computations modulo the smaller $p$ and $q$ and recombined. Real RSA
implementations decrypt this way, up to about four times faster.
:::

## Fermat, Euler and why RSA works

Compute $a^{p-1} \bmod p$ for a prime $p$ and see what happens:

```python run
for p in [5, 7, 11, 13]:
    print(p, [pow(a, p - 1, p) for a in range(1, p)])
print("n = 15 (not prime):", [pow(a, 14, 15) for a in range(1, 15)])
```

:::theorem Fermat's little theorem
If $p$ is prime and $p \nmid a$, then $a^{p-1} \equiv 1 \pmod p$.
:::

:::proof
Consider the $p - 1$ numbers $a \cdot 1, a \cdot 2, \dots, a \cdot (p-1)$ modulo $p$. None is 0 (by
Euclid's lemma, $p$ divides neither $a$ nor any $k < p$), and no two are equal: $ak \equiv aj$ implies
$k \equiv j$ after multiplying by $a^{-1}$. So they are the numbers $1, 2, \dots, p - 1$ in some order,
and the two lists have the same product modulo $p$:

$$a^{p-1} \cdot (p-1)! \equiv (p-1)! \pmod p.$$

Since $(p-1)!$ is coprime to $p$, multiply by its inverse to get $a^{p-1} \equiv 1$. $\blacksquare$
:::

The same proof works for any modulus $n$ if you use only the residues coprime to $n$. There are
$\varphi(n)$ of them, where **Euler's totient** $\varphi(n)$ counts the integers in $\{1, \dots, n\}$
coprime to $n$; lesson 3 found $\varphi(n) = n\prod_{p \mid n}(1 - 1/p)$ by inclusion-exclusion. For a
prime, $\varphi(p) = p - 1$; for two different primes, $\varphi(pq) = (p-1)(q-1)$.

:::theorem Euler's theorem
If $\gcd(a, n) = 1$, then $a^{\varphi(n)} \equiv 1 \pmod n$.
:::

In the worked example, $\varphi(100) = 100 \cdot \frac12 \cdot \frac45 = 40$, so Euler guarantees
$7^{40} \equiv 1 \pmod{100}$ (7 happens to do better, with $7^4 \equiv 1$). In general, exponents can be
reduced modulo $\varphi(n)$ when the base is coprime to $n$.

Fermat's theorem also gives a fast test that a number is **not** prime: if $a^{n-1} \not\equiv 1
\pmod n$ for some $a$ coprime to $n$, then $n$ is composite, though we have found no factor. The
output for $n = 15$ above shows this. The converse fails, though: some composite numbers pass for
every $a$ coprime to them. These **Carmichael numbers** begin $561 = 3 \cdot 11 \cdot 17$, $1105$,
$1729$, and there are infinitely many (Alford, Granville and Pomerance, 1994). The **Miller–Rabin
test**, which you will use in the project, strengthens Fermat's test so that every composite number
fails for at least three quarters of the possible bases; repeating it with 40 random bases makes a
mistake less likely than a hardware fault.

Now everything is in place for **RSA** (Rivest, Shamir and Adleman, 1977):

1. Choose two large primes $p \ne q$ and let $n = pq$, so $\varphi(n) = (p-1)(q-1)$.
2. Choose $e$ coprime to $\varphi(n)$ (commonly $e = 65537$) and compute $d = e^{-1} \bmod \varphi(n)$
   with the extended Euclidean algorithm.
3. The **public key** is $(n, e)$; the **private key** is $d$. To encrypt a message $m$ with
   $0 \le m < n$, compute $c = m^e \bmod n$; to decrypt, compute $c^d \bmod n$.

Why does decryption give $m$ back? Because $ed \equiv 1 \pmod{\varphi(n)}$, we have
$ed = 1 + k\varphi(n)$ for some integer $k \ge 0$. If $\gcd(m, n) = 1$, Euler's theorem gives

$$c^d \equiv m^{ed} = m \cdot \left(m^{\varphi(n)}\right)^k \equiv m \cdot 1^k = m \pmod n.$$

(The rare case $\gcd(m, n) > 1$ works too, by applying Fermat modulo $p$ and $q$ separately and
combining with the CRT; that is part of the project.) Everyone can encrypt with $(n, e)$, but
computing $d$ seems to require $\varphi(n)$, and finding $\varphi(n)$ from $n$ is as hard as factorising
$n$, for which no fast classical algorithm is known.

```python run
p, q = 61, 53                      # toy primes: real keys use primes of 1,000+ bits
n, phi = p * q, (p - 1) * (q - 1)
e = 17
d = pow(e, -1, phi)
m = 65
c = pow(m, e, n)
print(f"n = {n}, phi = {phi}, e = {e}, d = {d}")
print(f"message {m} -> ciphertext {c} -> decrypted {pow(c, d, n)}")
print("every message decrypts correctly:", all(pow(pow(x, e, n), d, n) == x for x in range(n)))
```

:::warning Common mistakes
1. **Negative remainders.** In Python `-7 % 3` is `2`, but in C, Java and JavaScript it is `-1`. When
   translating number-theory code, normalise with `((a % n) + n) % n`.
2. **Dividing in modular arithmetic.** $6 \equiv 18 \pmod{12}$ does not give $1 \equiv 3$ after
   "dividing by 6". You may only cancel a factor that is coprime to the modulus, by multiplying by its
   inverse.
3. **Computing `a ** e % m` for large `e`.** Python will try to build the whole power first, which
   may take forever or run out of memory. Use `pow(a, e, m)`, which reduces at every step.
4. **Using Fermat's theorem without its hypothesis.** $a^{p-1} \equiv 1$ needs $p$ prime **and**
   $p \nmid a$; Euler's theorem needs $\gcd(a, n) = 1$. Reducing an exponent modulo $p$ instead of
   $p - 1$ (or $\varphi(n)$) is a very common slip.
5. **Trusting a single Fermat test.** Passing $2^{n-1} \equiv 1 \pmod n$ does not prove that $n$ is
   prime: $341 = 11 \cdot 31$ passes for $a = 2$, and Carmichael numbers pass for every coprime base.
6. **Applying the CRT to moduli that are not coprime.** $x \equiv 1 \pmod 4$ and $x \equiv 2 \pmod 6$
   has no solution at all ($x$ would be both odd and even). Check the gcds first.
:::

:::quiz Quick check
- q: |
    What is $\gcd(84, 36)$, and which Python expression computes $-17 \bmod 5$ in the sense of this lesson?
  options:
    - "12, and `-17 % 5`, which is 3"
    - "12, and `-17 % 5`, which is -2"
    - "6, and `-17 % 5`, which is 3"
    - "4, and `abs(-17) % 5`, which is 2"
  answer: A
  solution: |
    1. Euclid: $\gcd(84, 36) = \gcd(36, 12) = \gcd(12, 0) = 12$.
    2. The division algorithm gives $-17 = (-4) \cdot 5 + 3$ with $0 \le 3 < 5$, so $-17 \bmod 5 = 3$, and Python's `%` returns exactly this for a positive divisor: **A**.
    3. B gives C's or Java's answer, not Python's. C has the wrong gcd (6 divides both but is not the largest). D has the wrong gcd, and `abs(-17) % 5` computes $17 \bmod 5 = 2$, which is a different residue class.
- q: |
    Which numbers have an inverse modulo 12? Select all that apply.
  type: multi
  options: ["5", "7", "9", "11", "4"]
  answer: [A, B, D]
  solution: |
    1. $a$ is invertible modulo 12 exactly when $\gcd(a, 12) = 1$.
    2. $\gcd(5, 12) = \gcd(7, 12) = \gcd(11, 12) = 1$: invertible. (In fact each is its own inverse: $25, 49, 121$ are all $\equiv 1 \pmod{12}$.)
    3. $\gcd(9, 12) = 3$ and $\gcd(4, 12) = 4$: not invertible.
    4. So **A, B and D**.
- q: |
    What is $2^{100} \bmod 7$?
  options: ["2", "1", "4", "0"]
  answer: A
  solution: |
    1. $2^3 = 8 \equiv 1 \pmod 7$.
    2. $100 = 3 \cdot 33 + 1$, so $2^{100} = (2^3)^{33} \cdot 2 \equiv 1 \cdot 2 = 2$: **A**.
    3. B would need $3 \mid 100$. C is $2^2$, from an off-by-one in the exponent. D is impossible: 7 is prime and does not divide a power of 2.
    4. Fermat gives $2^6 \equiv 1$, which also works ($100 = 6 \cdot 16 + 4$, and $2^4 = 16 \equiv 2$), but the smaller cycle of length 3 is quicker.
- q: |
    In a toy RSA key with $p = 5$, $q = 11$ and $e = 3$, what is the private exponent $d$?
  options: ["27", "3", "37", "7"]
  answer: A
  solution: |
    1. $n = 55$ and $\varphi(n) = 4 \cdot 10 = 40$.
    2. $d = 3^{-1} \bmod 40$: $3 \cdot 27 = 81 = 2 \cdot 40 + 1$, so $d = 27$: **A**.
    3. B: $3 \cdot 3 = 9 \not\equiv 1$. C: $3 \cdot 37 = 111 \equiv 31 \pmod{40}$; 37 is the inverse modulo $n = 55$, a classic mistake ($3 \cdot 37 = 111 = 2 \cdot 55 + 1$). D: $21 \not\equiv 1$.
- q: |
    Which statements are true? Select all that apply.
  type: multi
  options:
    - "If $p$ is prime, every non-zero element of $\\mathbb{Z}_p$ has an inverse."
    - "If $a^{n-1} \\equiv 1 \\pmod n$ for $a = 2$, then $n$ is prime."
    - "Euclid's algorithm needs the prime factorisations of its inputs."
    - "The system $x \\equiv 1 \\pmod 4$, $x \\equiv 3 \\pmod 9$ has exactly one solution modulo 36."
  answer: [A, D]
  solution: |
    1. A: for $0 < a < p$, $\gcd(a, p) = 1$, so an inverse exists. True.
    2. B: false; $341 = 11 \cdot 31$ satisfies $2^{340} \equiv 1 \pmod{341}$.
    3. C: false; the algorithm only takes remainders, which is why it is fast even when factorising is not.
    4. D: 4 and 9 are coprime, so the CRT gives exactly one solution modulo 36 (it is 21). True.
    5. So **A and D**.
:::

## Exercises

:::exercise [easy] Euclid's algorithm
Write `gcd(a, b)` for non-negative integers, using Euclid's algorithm (not `math.gcd`). Return 0 when
both are 0.

```python starter
def gcd(a, b):
    pass
```

```python tests
import math, random
assert gcd(1071, 462) == 21
assert gcd(0, 5) == 5 and gcd(5, 0) == 5 and gcd(0, 0) == 0
assert gcd(17, 31) == 1
random.seed(0)
for _ in range(500):
    a, b = random.randrange(10**12), random.randrange(10**12)
    assert gcd(a, b) == math.gcd(a, b)
assert gcd(2**200 * 3, 2**150 * 9) == 2**150 * 3
```

:::solution
```python
def gcd(a, b):
    while b:
        a, b = b, a % b
    return a
```
Each step replaces $(a, b)$ by $(b, a \bmod b)$, which has the same gcd by the lemma; when $b = 0$,
$\gcd(a, 0) = a$. If $a < b$, the first step just swaps them ($a \bmod b = a$). With $a = b = 0$ the loop
never runs and 0 is returned, matching the convention.
:::
:::

:::exercise [easy] Fast modular exponentiation
Write `mod_pow(a, e, m)` computing $a^e \bmod m$ for $e \ge 0$ and $m \ge 1$ by square-and-multiply,
without using `pow` or `**`.

```python starter
def mod_pow(a, e, m):
    pass
```

```python tests
import random
assert mod_pow(2, 10, 1000) == 24
assert mod_pow(7, 2026, 100) == 49
assert mod_pow(5, 0, 7) == 1 and mod_pow(5, 0, 1) == 0, "anything mod 1 is 0"
assert mod_pow(-3, 3, 10) == 3, "(-27) mod 10 = 3"
random.seed(4)
for _ in range(300):
    a, e, m = random.randrange(-10**9, 10**9), random.randrange(10**30), random.randrange(1, 10**20)
    assert mod_pow(a, e, m) == pow(a, e, m)
M = 2**127 - 1
assert mod_pow(3, M - 1, M) == 1, "Fermat for the prime 2^127 - 1"
```

:::hint
Keep `result = 1 % m`. While `e > 0`: if the lowest bit of `e` is 1, multiply `result` by `a` (mod `m`);
then square `a` (mod `m`) and shift `e` right by one bit.
:::

:::solution
```python
def mod_pow(a, e, m):
    result = 1 % m
    a %= m
    while e > 0:
        if e & 1:
            result = result * a % m
        a = a * a % m
        e >>= 1
    return result
```
At every step, `result * a**e` (mod $m$) equals the original $a^e$ (mod $m$): this **loop invariant**
holds at the start and is preserved by both branches, and when $e = 0$ it says `result` is the answer.
Starting from `1 % m` handles $m = 1$, where every residue is 0. Reducing `a` first makes a negative
base positive. The loop runs once per bit of $e$, so even $e \approx 10^{30}$ takes about 100 steps.
:::
:::

:::exercise [medium] Extended Euclid
Write `ext_gcd(a, b)` returning a tuple `(g, x, y)` with `g == gcd(a, b)` and `a * x + b * y == g`, for
non-negative integers `a`, `b`.

```python starter
def ext_gcd(a, b):
    pass
```

```python tests
import math, random
for a, b in [(252, 198), (1071, 462), (17, 5), (5, 17), (0, 9), (9, 0), (1, 1)]:
    g, x, y = ext_gcd(a, b)
    assert g == math.gcd(a, b) and a * x + b * y == g, (a, b, g, x, y)
random.seed(1)
for _ in range(500):
    a, b = random.randrange(10**15), random.randrange(10**15)
    g, x, y = ext_gcd(a, b)
    assert g == math.gcd(a, b) and a * x + b * y == g
```

:::hint
Keep two rows, `(old_r, old_x, old_y)` and `(r, x, y)`, each satisfying `a*x + b*y == r`. Start with
`(a, 1, 0)` and `(b, 0, 1)`. Each step computes `q = old_r // r` and replaces the pair of rows by
`(r, x, y)` and `(old_r - q*r, old_x - q*x, old_y - q*y)`.
:::

:::solution
```python
def ext_gcd(a, b):
    old_r, r = a, b
    old_x, x = 1, 0
    old_y, y = 0, 1
    while r != 0:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_x, x = x, old_x - q * x
        old_y, y = y, old_y - q * y
    return old_r, old_x, old_y
```
The invariant is that both rows satisfy $ax + by = r$. It holds at the start ($a \cdot 1 + b \cdot 0 = a$
and $a \cdot 0 + b \cdot 1 = b$), and a new row is the old row minus $q$ times the current one, so it
holds for the new row too, because the equation is linear. The $r$ column is exactly Euclid's
algorithm, so when it reaches 0 the previous row holds the gcd with its Bézout coefficients. A
recursive version is also common: `ext_gcd(b, a % b)` returns $(g, x', y')$ and then
$(g, y', x' - (a // b)\,y')$ works for $(a, b)$.
:::
:::

:::exercise [medium] Modular inverse
Write `mod_inverse(a, n)` returning the $x$ in `range(n)` with $ax \equiv 1 \pmod n$, for $n \ge 2$, or
raising `ValueError` if there is none. Use the extended Euclidean algorithm, not `pow(a, -1, n)`.

```python starter
def mod_inverse(a, n):
    pass
```

```python tests
import math, random
assert mod_inverse(3, 7) == 5
assert mod_inverse(17, 3120) == 2753, "the toy RSA key"
assert mod_inverse(-3, 7) == 2, "-3 = 4 (mod 7), and 4 * 2 = 8 = 1"
for bad in [(4, 12), (0, 5), (6, 9)]:
    try:
        mod_inverse(*bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad}: no inverse, expected ValueError")
random.seed(2)
for _ in range(300):
    n = random.randrange(2, 10**12)
    a = random.randrange(-10**12, 10**12)
    if math.gcd(a, n) == 1:
        x = mod_inverse(a, n)
        assert 0 <= x < n and (a * x) % n == 1
```

:::hint
Reduce `a` modulo `n` first. Then `ext_gcd(a, n)` gives `g, x, y` with `a*x + n*y == g`. If `g != 1`
there is no inverse; otherwise `x % n` is the answer.
:::

:::solution
```python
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
        raise ValueError(f"{a} has no inverse modulo {n} (gcd is {g})")
    return x % n
```
This is the theorem's proof turned into code: Bézout gives $ax + ny = 1$, and reading it modulo $n$
gives $ax \equiv 1$. The coefficient $x$ may be negative, so `x % n` moves it into `range(n)`. Reducing
`a` first handles negative inputs. Raising an exception rather than returning a special value means a
caller cannot accidentally use a non-existent inverse, which in cryptographic code could be a
security bug.
:::
:::

:::exercise [medium] The Chinese remainder theorem
Write `crt(residues, moduli)` for pairwise coprime moduli, returning the unique `x` with
`0 <= x < N` (where `N` is the product of the moduli) and `x % n_i == a_i % n_i` for every `i`.
You may use `pow(b, -1, n)` for inverses.

```python starter
def crt(residues, moduli):
    pass
```

```python tests
import random, math
assert crt([2, 3, 2], [3, 5, 7]) == 23, "Sun Zi"
assert crt([1, 3], [4, 9]) == 21
assert crt([5], [11]) == 5
assert crt([-1, -1], [5, 7]) == 34
random.seed(8)
for _ in range(100):
    ms = []
    while len(ms) < 4:
        m = random.randrange(2, 1000)
        if all(math.gcd(m, x) == 1 for x in ms):
            ms.append(m)
    rs = [random.randrange(-10**6, 10**6) for _ in ms]
    x = crt(rs, ms)
    assert 0 <= x < math.prod(ms)
    assert all((x - r) % m == 0 for r, m in zip(rs, ms))
```

:::hint
Follow the proof: `N = math.prod(moduli)`; for each modulus `n` with residue `a`, add
`a * (N // n) * pow(N // n, -1, n)`; reduce the total modulo `N`. Alternatively, combine two
congruences at a time.
:::

:::solution
```python
import math

def crt(residues, moduli):
    N = math.prod(moduli)
    x = 0
    for a, n in zip(residues, moduli):
        Ni = N // n
        x += a * Ni * pow(Ni, -1, n)
    return x % N
```
Modulo $n_j$, every term except the $j$-th vanishes, because $N_i = N/n_i$ is a multiple of $n_j$ for
$i \ne j$, and the $j$-th term is $a_j N_j N_j^{-1} \equiv a_j$. The inverse $N_j^{-1} \bmod n_j$ exists
because $N_j$ is a product of moduli coprime to $n_j$. Reducing modulo $N$ at the end picks the unique
representative in `range(N)`. Negative residues need no special care, because the final `% N` and the
congruences ignore multiples of the moduli.
:::
:::

:::exercise [hard] Solving any linear congruence
Write `solve_congruence(a, b, n)` returning the sorted list of **all** $x$ in `range(n)` with
$ax \equiv b \pmod n$ (possibly empty), for $n \ge 1$. It must be fast for $n$ around $10^{18}$ when
$\gcd(a, n)$ is small, so do not try every $x$. Then explain why there are either 0 or $\gcd(a, n)$
solutions.

```python starter
def solve_congruence(a, b, n):
    pass
```

```python tests
import random
def brute(a, b, n):
    return [x for x in range(n) if (a * x - b) % n == 0]
assert solve_congruence(3, 4, 7) == [6]
assert solve_congruence(4, 2, 12) == []
assert solve_congruence(4, 8, 12) == [2, 5, 8, 11]
assert solve_congruence(0, 0, 5) == [0, 1, 2, 3, 4]
assert solve_congruence(0, 3, 5) == []
random.seed(3)
for _ in range(400):
    n = random.randint(1, 60)
    a, b = random.randint(-100, 100), random.randint(-100, 100)
    assert solve_congruence(a, b, n) == brute(a, b, n), (a, b, n)
big = 10**18 + 9
assert solve_congruence(123456789, 987654321, big) == [x for x in [pow(123456789, -1, big) * 987654321 % big]]
```

:::hint
Let $g = \gcd(a, n)$. If $g \nmid b$ there are no solutions (the left side is always a multiple of $g$
modulo $n$). Otherwise divide everything by $g$: $\frac{a}{g}x \equiv \frac{b}{g} \pmod{\frac{n}{g}}$, where
now $\frac{a}{g}$ is invertible. That gives one solution $x_0$ modulo $n/g$; list $x_0 + k\frac{n}{g}$ for
$k = 0, \dots, g - 1$. Treat $a \equiv 0$ separately, or note that $\gcd(0, n) = n$.
:::

:::solution
```python
import math

def solve_congruence(a, b, n):
    a, b = a % n, b % n
    g = math.gcd(a, n)            # gcd(0, n) = n
    if b % g != 0:
        return []
    a2, b2, n2 = a // g, b // g, n // g
    x0 = (b2 * pow(a2, -1, n2)) % n2 if n2 > 1 else 0
    return sorted(x0 + k * n2 for k in range(g))
```
**Why 0 or $g$ solutions.** If $ax \equiv b \pmod n$ then $b = ax - ny$ for some $y$, and $g$ divides
$ax - ny$, so $g \mid b$ is necessary. When $g \mid b$, the congruence $ax \equiv b \pmod n$ is
equivalent to $\frac{a}{g}x \equiv \frac{b}{g} \pmod{\frac{n}{g}}$ (divide the equation $ax - b = nk$ by
$g$). There $\gcd(\frac{a}{g}, \frac{n}{g}) = 1$, so the solution is unique modulo $n/g$: a single class
$x_0$. That class splits into exactly $g$ classes modulo $n$, namely $x_0, x_0 + n/g, \dots,
x_0 + (g-1)n/g$. When $n/g = 1$ (for example $a \equiv 0$ and $b \equiv 0$), every $x$ is a solution and
`pow` is not needed. The work is one gcd, one inverse and $g$ additions.
:::
:::

:::exercise [hard] Carmichael numbers
A **Carmichael number** is a composite $n$ with $a^{n-1} \equiv 1 \pmod n$ for every $a$ coprime to $n$.
Testing that definition directly for every $n$ up to $10^5$ is far too slow. Instead use **Korselt's
criterion**: a composite $n$ is a Carmichael number if and only if it is **squarefree** (no prime
divides it twice) and $p - 1 \mid n - 1$ for every prime $p \mid n$. Write `carmichael_numbers(limit)`
returning the sorted list of Carmichael numbers below `limit`.

```python starter
def carmichael_numbers(limit):
    pass
```

```python tests
import math
C = carmichael_numbers(10**4)
assert C == [561, 1105, 1729, 2465, 2821, 6601, 8911], C
for n in C[:3]:
    assert all(pow(a, n - 1, n) == 1 for a in range(1, n) if math.gcd(a, n) == 1), f"{n} passes Fermat for every coprime base"
    assert any(n % p == 0 for p in range(2, n)), f"{n} is composite"
assert len(carmichael_numbers(10**5)) == 16
assert carmichael_numbers(561) == [] and carmichael_numbers(562) == [561]
```

:::hint
Build a table `spf` of the **smallest prime factor** of every number below `limit` with a sieve. Then
factorise each `n` by repeatedly dividing by `spf[n]`: this gives its primes quickly. Reject `n` if it
is prime, if some prime appears twice, or if some `(n - 1) % (p - 1) != 0`.
:::

:::solution
```python
def carmichael_numbers(limit):
    spf = list(range(limit))              # smallest prime factor
    p = 2
    while p * p < limit:
        if spf[p] == p:                   # p is prime
            for m in range(p * p, limit, p):
                if spf[m] == m:
                    spf[m] = p
        p += 1
    result = []
    for n in range(3, limit, 2):          # Carmichael numbers are odd
        if spf[n] == n:
            continue                      # prime
        m, primes, ok = n, [], True
        while m > 1:
            p = spf[m]
            m //= p
            if m % p == 0:                # p divides n twice: not squarefree
                ok = False
                break
            primes.append(p)
        if ok and all((n - 1) % (p - 1) == 0 for p in primes):
            result.append(n)
    return result
```
Why Korselt's criterion is enough in one direction: if $n = p_1 \cdots p_k$ is squarefree and each
$p_i - 1$ divides $n - 1$, take $a$ coprime to $n$. By Fermat, $a^{p_i - 1} \equiv 1 \pmod{p_i}$, so
$a^{n-1} = (a^{p_i-1})^{(n-1)/(p_i-1)} \equiv 1 \pmod{p_i}$ for each $i$, and by the CRT (the $p_i$ are
different primes, so coprime) $a^{n-1} \equiv 1 \pmod n$. The other direction needs a little group
theory (a primitive root modulo each $p_i$). Only odd $n$ are searched because an even $n > 2$ fails:
$n - 1$ is odd, but $p - 1$ is even for every odd prime factor $p$, and $n$ must have one, since $n$ is
squarefree and composite. The tests check the first three numbers against the definition directly.
:::
:::

:::summary
- The **division algorithm**: $a = qb + r$ with $0 \le r < b$; Python's `//` and `%` follow it for $b > 0$, unlike C and Java for negative $a$.
- **Euclid's algorithm** uses $\gcd(a, b) = \gcd(b, a \bmod b)$ and takes $O(\log)$ steps (worst case: consecutive Fibonacci numbers). The **extended** algorithm finds **Bézout** coefficients $ax + by = \gcd(a, b)$, which prove **Euclid's lemma** and unique prime factorisation.
- **Congruence modulo $n$** respects $+$ and $\times$, so reduce early and often; **square-and-multiply** computes $a^e \bmod m$ in $O(\log e)$ multiplications (`pow(a, e, m)`).
- $a$ has an **inverse** modulo $n$ exactly when $\gcd(a, n) = 1$ (`pow(a, -1, n)`); so $\mathbb{Z}_p$ is a field. $ax \equiv b \pmod n$ has 0 or $\gcd(a, n)$ solutions.
- The **Chinese remainder theorem**: congruences modulo pairwise coprime $n_i$ have one solution modulo $\prod n_i$, built from inverses.
- **Fermat**: $a^{p-1} \equiv 1 \pmod p$; **Euler**: $a^{\varphi(n)} \equiv 1 \pmod n$ for $\gcd(a, n) = 1$. They power fast probable-prime tests (beware Carmichael numbers) and prove that **RSA** decryption $c^d$, with $d = e^{-1} \bmod \varphi(n)$, recovers $m$.
:::
