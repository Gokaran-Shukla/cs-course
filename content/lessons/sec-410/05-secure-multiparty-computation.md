---
title: "Secure multiparty computation"
minutes: 120
objectives:
  - "Define secure computation with the real/ideal paradigm and distinguish semi-honest from malicious adversaries"
  - "Share secrets additively and with Shamir's scheme, and prove that too few shares reveal nothing"
  - "Compute sums locally and products with Beaver triples, and explain why multiplication needs interaction"
  - "Garble a gate and run a simple oblivious transfer, the two ingredients of Yao's two-party protocol"
  - "Explain how malicious security is added (verifiable sharing, MACs) and what MPC does not protect"
---

Five hospitals want to know the average length of stay for a rare condition. None may share patient records with the
others, and no outside party is trusted with all of them. Two rich people want to know who is richer without revealing
their wealth; Andrew Yao posed this "millionaires' problem" in 1982. In 2008 Danish sugar-beet farmers and their only
buyer ran a real auction to set contract prices in which nobody, not even the auctioneer, saw individual bids: the bids
were secret-shared among three servers that computed the market-clearing price together. These are instances of one
question: **can several parties compute a function of their private inputs so that each learns the output and nothing
else, as if a perfectly trustworthy party had done the computation for them?** Remarkably, the answer is yes for every
function. This lesson builds the tools that make it true and runs them on small examples.

## What "secure" means: the ideal world

Parties $P_1, \dots, P_n$ hold inputs $x_1, \dots, x_n$ and want $y = f(x_1, \dots, x_n)$.

:::definition Secure computation (real/ideal paradigm)
In the **ideal world**, every party sends its input to an incorruptible **trusted party**, which computes $y$ and returns
it. In the **real world**, the parties run a protocol $\Pi$ among themselves. $\Pi$ **securely computes** $f$ if for every
adversary $A$ that corrupts a set of parties in the real world there is a **simulator** $S$ that corrupts the same parties
in the ideal world such that the joint distribution of the honest parties' outputs and the adversary's view is
indistinguishable in the two worlds.
:::

This is the simulation paradigm of lessons 2 and 4 applied to protocols. It captures **privacy** (whatever the adversary
learns, the simulator learns from the corrupted inputs and $y$ alone) and **correctness** (honest parties get the right
$y$) in one statement. Two points deserve emphasis. First, the output *is* revealed: if $f$ is the average of two salaries,
each party learns the other's salary from the average and its own. MPC protects the *computation*, not the function, and
combining it with differential privacy (lesson 3) protects the output too. Second, the guarantee depends on the
**adversary model**:

| Model | Corrupted parties... | Typical cost |
|---|---|---|
| **Semi-honest** (honest-but-curious) | follow the protocol but try to learn from what they see | cheapest; the basis of all protocols |
| **Malicious** (active) | deviate arbitrarily: wrong inputs, wrong messages, aborting | extra checks: MACs, zero-knowledge proofs, cut-and-choose |
| **Covert** | may cheat but are caught with a fixed probability | between the two |

and on how many parties are corrupted. With an **honest majority** ($t < n/2$ corruptions) every function can be computed
with **information-theoretic** security, needing no hardness assumption at all (Ben-Or, Goldwasser and Wigderson; Chaum,
Crépeau and Damgård; both 1988). With a **dishonest majority**, including the two-party case, security needs computational
assumptions, and fairness (everyone gets the output or nobody does) is impossible in general.

## Additive secret sharing and secure sums

The simplest tool is to split a number into random pieces. Work modulo a prime $p$.

:::definition Additive secret sharing
To **share** $x \in \mathbb{Z}_p$ among $n$ parties, pick $x_1, \dots, x_{n-1}$ uniformly at random and set
$x_n = x - (x_1 + \dots + x_{n-1}) \bmod p$. Party $i$ gets **share** $x_i$; we write $[x]$ for the sharing. Reconstruction
is $x = \sum_i x_i \bmod p$.
:::

:::theorem Any $n - 1$ shares are independent of the secret
For every $x$ and every set $T$ of $n - 1$ parties, the shares held by $T$ are uniformly distributed on $\mathbb{Z}_p^{n-1}$.
:::

:::proof
If $T$ omits party $n$, its shares $x_1, \dots, x_{n-1}$ are uniform by construction. If $T$ omits party $j < n$, the map
$(x_1, \dots, x_{n-1}) \mapsto (x_1, \dots, x_{j-1}, x_{j+1}, \dots, x_{n-1}, x_n)$ with $x_n = x - \sum_{i<n} x_i$ is a bijection
of $\mathbb{Z}_p^{n-1}$ for each fixed $x$ (given the other coordinates, $x_n$ determines $x_j$ uniquely). A bijection maps the
uniform distribution to the uniform distribution. Either way the view of $T$ does not depend on $x$. $\blacksquare$
:::

Sharing is **linear**: if each party adds its shares of $x$ and $y$, the results are shares of $x + y$; multiplying shares
by a public constant gives shares of the product. So any **linear** function can be computed with no communication beyond
sharing the inputs and opening the output.

:::example A secure average salary
**Problem.** Five employees want their average salary without revealing individual salaries to each other.

**Plan.** Each person shares their salary into five additive shares and sends one to each colleague (including keeping one).
Each person adds up the shares they received, which gives a share of the total, and publishes it. Everyone adds the
published values and divides by 5.

**Solution.**

```python run
import random
p = 2**61 - 1                      # a Mersenne prime, larger than any total we will compute
rng = random.Random(7)
salaries = [4200, 5100, 3900, 6100, 4700]
n = len(salaries)

def share(x, n):
    parts = [rng.randrange(p) for _ in range(n - 1)]
    return parts + [(x - sum(parts)) % p]

# Row i holds the shares that party i sends out; column j is what party j receives.
matrix = [share(s, n) for s in salaries]
received = [[matrix[i][j] for i in range(n)] for j in range(n)]
print("what party 0 receives (looks random):", received[0][:3], "...")
published = [sum(col) % p for col in received]          # each party's share of the total
total = sum(published) % p
print("total:", total, "  average:", total / n, "  check:", sum(salaries) / n)
```

1. Each party sees one share of every other party's salary: by the theorem, these are uniform and reveal nothing.
2. The published values are shares of the total; any four of them are again uniform, so they reveal only the total.
3. The total is 24,000 and the average 4,800.

**Check.** Even four colluding employees learn only what the output and their own inputs imply: the fifth salary,
$24{,}000$ minus their four. That is a property of the *function* "average of five", not a weakness of the protocol.
:::

## Shamir secret sharing and thresholds

Additive sharing needs *all* $n$ shares to reconstruct, so one party going offline loses the secret. Adi Shamir's 1979
scheme sets a **threshold**: any $t + 1$ shares reconstruct, and any $t$ reveal nothing.

:::definition Shamir secret sharing
To share $s \in \mathbb{Z}_p$ with threshold $t$ among $n \le p - 1$ parties, pick a random polynomial
$f(X) = s + a_1X + \dots + a_tX^t$ of degree at most $t$ with $f(0) = s$, and give party $i$ the point $(i, f(i))$.
:::

Reconstruction uses **Lagrange interpolation**: from $t + 1$ points $(x_j, y_j)$, the unique polynomial of degree at most $t$
through them satisfies
$$f(0) = \sum_j y_j \lambda_j, \qquad \lambda_j = \prod_{m \ne j} \frac{x_m}{x_m - x_j} \pmod p.$$

:::theorem Shamir sharing is perfectly private
For any $t$ distinct nonzero points $x_1, \dots, x_t$ and any secret $s$, the shares $f(x_1), \dots, f(x_t)$ are uniform on
$\mathbb{Z}_p^t$.
:::

:::proof
Fix $s$. The map from the random coefficients $(a_1, \dots, a_t) \in \mathbb{Z}_p^t$ to the shares $(f(x_1), \dots, f(x_t))$ is
linear plus a constant: $f(x_i) = s + \sum_k a_k x_i^k$. Its matrix $(x_i^k)_{i,k}$ is $\mathrm{diag}(x_1,\dots,x_t)$ times a
Vandermonde matrix, invertible because the $x_i$ are distinct and nonzero. So the map is a bijection of
$\mathbb{Z}_p^t$, and uniform coefficients give uniform shares, whatever $s$ is. Equivalently: for every candidate secret $s'$
there is exactly one polynomial of degree at most $t$ through $(0, s')$ and the $t$ given points. $\blacksquare$
:::

```python run
import random
p = 2**31 - 1
rng = random.Random(1)

def shamir_share(s, t, n):
    coeffs = [s] + [rng.randrange(p) for _ in range(t)]
    f = lambda x: sum(c * pow(x, k, p) for k, c in enumerate(coeffs)) % p
    return [(i, f(i)) for i in range(1, n + 1)]

def lagrange_at_zero(points):
    total = 0
    for j, (xj, yj) in enumerate(points):
        lam = 1
        for m, (xm, _) in enumerate(points):
            if m != j:
                lam = lam * xm % p * pow(xm - xj, -1, p) % p
        total = (total + yj * lam) % p
    return total

shares = shamir_share(123456, t=2, n=5)
print("shares:", shares)
print("from parties 1,2,3:", lagrange_at_zero(shares[:3]))
print("from parties 2,4,5:", lagrange_at_zero([shares[1], shares[3], shares[4]]))
print("from only 2 parties (wrong, as it must be):", lagrange_at_zero(shares[:2]))
a, b = shamir_share(1000, 2, 5), shamir_share(234, 2, 5)
summed = [(x, (ya + yb) % p) for (x, ya), (_, yb) in zip(a, b)]
print("adding shares pointwise gives a sharing of 1234:", lagrange_at_zero(summed[2:]))
```

Shamir sharing is used directly for key backup (split a master key among five officers, any three can recover it) and in
**threshold cryptography**: a signing key is shared so that $t + 1$ servers can sign together, using the linearity of
Lagrange interpolation "in the exponent", while no $t$ servers can sign or learn the key.

## Multiplication: Beaver triples

Linear operations are free. Multiplication is where the work is. If $[x]$ and $[y]$ are Shamir sharings of degree $t$, the
pointwise products lie on $f_x f_y$, a polynomial of degree $2t$: still a valid sharing of $xy$ if $2t < n$, but the degree
doubles with every multiplication, so the **BGW** protocol re-shares the product to reduce the degree, which needs an honest
majority. With additive shares, local products are not shares of anything useful at all. A widely used alternative is
Donald Beaver's 1991 trick of **multiplication triples**, prepared in advance.

:::definition Beaver multiplication
A **multiplication triple** is a sharing $([a], [b], [c])$ of uniformly random $a, b$ with $c = ab$. To multiply $[x]$ and $[y]$:

1. Compute $[d] = [x] - [a]$ and $[e] = [y] - [b]$ locally, and **open** $d$ and $e$ (everyone publishes their shares).
2. Compute locally $[z] = [c] + d[b] + e[a] + de$, where the public constant $de$ is added by one designated party.
:::

**Correctness.** $c + db + ea + de = ab + (x - a)b + (y - b)a + (x - a)(y - b) = xy$, by expanding: the $ab$, $-ab$, $-ab$ and
$+ab$ terms cancel, as do $xb$ with $-xb$ and $ya$ with $-ya$, leaving $xy$.

**Privacy.** The opened values $d = x - a$ and $e = y - b$ are one-time-pad encryptions of $x$ and $y$ with the uniform keys $a$ and
$b$, so they are uniform and reveal nothing, provided each triple is used **once**.

The protocol splits into a **preprocessing (offline) phase**, independent of the inputs, that produces many triples (using
homomorphic encryption or oblivious transfer, or, in a simple setting, a trusted dealer), and a fast **online phase** that
uses one triple and one round of opening per multiplication. This is the architecture of the SPDZ family of protocols
(Damgård, Pastro, Smart and Zakarias, 2012) and of most practical MPC frameworks.

:::example A secure dot product
**Problem.** Three parties hold additive shares of two vectors $x$ and $y$ of length 4 (for example, private feature weights
and private feature values). Compute shares of $x \cdot y$ using triples from a dealer, and check the result.

**Plan.** Multiply coordinate by coordinate with one Beaver triple each, then add the four product sharings locally.

**Solution.**

```python run
import random
p = 2**61 - 1
rng = random.Random(3)
N = 3

def share(v):
    parts = [rng.randrange(p) for _ in range(N - 1)]
    return parts + [(v - sum(parts)) % p]

def open_(sh):
    return sum(sh) % p

def dealer_triple():
    a, b = rng.randrange(p), rng.randrange(p)
    return share(a), share(b), share(a * b % p)

def beaver_mul(xs, ys):
    A, B, C = dealer_triple()
    d = open_([(xi - ai) % p for xi, ai in zip(xs, A)])      # public, uniformly random
    e = open_([(yi - bi) % p for yi, bi in zip(ys, B)])
    z = [(C[i] + d * B[i] + e * A[i]) % p for i in range(N)]
    z[0] = (z[0] + d * e) % p                               # one party adds the public constant
    return z

x, y = [3, 1, 4, 1], [5, 9, 2, 6]
X, Y = [share(v) for v in x], [share(v) for v in y]
products = [beaver_mul(X[k], Y[k]) for k in range(4)]
dot_shares = [sum(prod[i] for prod in products) % p for i in range(N)]
print("shares of the dot product:", dot_shares)
print("opened:", open_(dot_shares), "  expected:", sum(a * b for a, b in zip(x, y)))
```

1. Each coordinate product costs one triple and the opening of two masked values.
2. The four product sharings are added locally: addition is free.
3. Only the final sum is opened.

**Check.** $3 \cdot 5 + 1 \cdot 9 + 4 \cdot 2 + 1 \cdot 6 = 38$, and the protocol outputs 38. The multiplicative depth of a
circuit, not its size, determines the number of rounds, because all multiplications at the same depth open their values
together. Fixed-point arithmetic, comparisons and divisions are built from these steps with extra tricks (bit
decomposition, truncation protocols), which is why non-linear functions are expensive in MPC.
:::

## Two parties: oblivious transfer and garbled circuits

With two parties there is no honest majority, so information-theoretic tricks fail. Yao's approach (1986) uses two tools.

**Oblivious transfer (OT).** A sender has two messages $m_0, m_1$; a receiver has a choice bit $c$. After a **1-out-of-2 OT**,
the receiver learns $m_c$ and nothing about $m_{1-c}$; the sender learns nothing about $c$. OT is **complete**: Joe Kilian
showed in 1988 that it suffices for secure computation of any function. Here is the "simplest OT" of Tung Chou and
Claudio Orlandi (2015), semi-honest version, in the toy group of lesson 4:

```python run
import hashlib, random
p, q, g = 2039, 1019, 4                       # toy group; real OT uses an elliptic curve
rng = random.Random(11)

def kdf(elem):                                # derive a one-byte pad from a group element (toy)
    return hashlib.sha256(str(elem).encode()).digest()[0]

m0, m1 = 0x5A, 0xC3                           # the sender's two secret bytes
for choice in (0, 1):
    a = rng.randrange(1, q); A = pow(g, a, p)                 # sender -> receiver: A
    b = rng.randrange(q)
    B = pow(g, b, p) if choice == 0 else A * pow(g, b, p) % p # receiver -> sender: B (hides the choice)
    k0 = kdf(pow(B, a, p))                                    # sender derives two keys
    k1 = kdf(pow(B * pow(A, -1, p) % p, a, p))
    e0, e1 = m0 ^ k0, m1 ^ k1                                 # sender -> receiver: both encryptions
    kc = kdf(pow(A, b, p))                                    # receiver can derive only one key
    got = (e0 if choice == 0 else e1) ^ kc
    print("choice", choice, "-> receiver learns %#x" % got)
```

The receiver's key is $g^{ab}$, which equals the sender's $k_0$ when $c = 0$ ($B^a = g^{ab}$) and $k_1$ when $c = 1$
($(B/A)^a = g^{ab}$). The other key needs $g^{a(b \mp a)}$, which by the Diffie–Hellman assumption the receiver cannot compute.
The sender sees $B$, which is a uniformly random group element in both cases, so $c$ is hidden perfectly.

**Garbled circuits.** One party, the **garbler**, writes the function as a Boolean circuit and picks two random **labels**
$W_w^0, W_w^1$ for every wire $w$, standing for 0 and 1. For each gate it builds a **garbled table**: for each of the four input
combinations, the output label encrypted under the two input labels. The other party, the **evaluator**, gets the labels of
the garbler's inputs directly, gets the labels of its own inputs by OT (so the garbler does not learn them), and then
evaluates gate by gate. At each gate it holds exactly one label per input wire, can decrypt exactly one row, and learns the
output label without knowing which bit it stands for. Only the final output labels are decoded.

```python run
import hashlib, random
rng = random.Random(5)

def H(k1, k2):
    return hashlib.sha256(k1 + k2).digest()           # 32 bytes

def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

W = {(w, v): rng.randbytes(16) for w in "abz" for v in (0, 1)}    # wire labels
table = [xor(H(W["a", va], W["b", vb]), W["z", va & vb] + bytes(16))
         for va in (0, 1) for vb in (0, 1)]
rng.shuffle(table)                                    # hide which row is which

def evaluate(la, lb):
    for row in table:
        plain = xor(row, H(la, lb))
        if plain[16:] == bytes(16):                   # the zero tag marks the one valid row
            return plain[:16]

decode = {W["z", 0]: 0, W["z", 1]: 1}                 # given to the evaluator for output wires only
for va in (0, 1):
    for vb in (0, 1):
        print(va, "AND", vb, "=", decode[evaluate(W["a", va], W["b", vb])])
```

Optimisations make this practical: **point-and-permute** (a bit on each label tells the evaluator which row to decrypt),
**free-XOR** (Kolesnikov and Schneider: XOR gates cost nothing when all labels differ by a global secret offset) and
**half-gates** (Zahur, Rosulek and Evans: two ciphertexts per AND gate). With hardware AES, modern implementations evaluate
millions of gates per second; the cost is dominated by communication, about 32 bytes per AND gate.

## Malicious adversaries and practice

Everything above assumed parties follow the protocol. A malicious party can send a wrong share, use an inconsistent input,
or garble the wrong circuit. Standard defences:

* **Verifiable secret sharing (VSS).** In Paul Feldman's scheme (1987) the dealer publishes commitments $C_k = g^{a_k}$ to the
  coefficients of its polynomial; party $i$ checks its share with $g^{f(i)} = \prod_k C_k^{\,i^k}$. A dealer cannot hand out
  inconsistent shares undetected. (You will implement it in the exercises.)
* **Information-theoretic MACs.** SPDZ shares a global key $\alpha$ and, alongside every value $x$, a sharing of $\alpha x$. Any
  tampering with an opened value is detected with probability $1 - 1/p$ when the MACs are checked.
* **Cut-and-choose and authenticated garbling** for garbled circuits: the evaluator checks that circuits were garbled correctly.
* **Zero-knowledge proofs** (lesson 4) that each message was computed correctly.

MPC is deployed for threshold key management (wallets and certificate authorities whose signing keys never exist in one
place), **private set intersection** (finding common contacts or matching records without revealing the rest), privacy-preserving
advertising measurement and auctions. Frameworks such as MP-SPDZ and EMP-toolkit compile high-level programs into protocols.
The engineering trade-offs are communication versus rounds, preprocessing versus online cost, and the adversary model.

:::warning Common mistakes
1. **Thinking MPC hides the output.** The output, and everything it implies together with a party's own input, is revealed by
   design. Choose functions carefully and add differential privacy when outputs are published.
2. **Reusing a Beaver triple.** Two openings $x - a$ and $x' - a$ reveal $x - x'$. Every triple is single-use, like a one-time pad.
3. **Arithmetic overflow.** Shares live in $\mathbb{Z}_p$; if the true result can exceed $p$ it wraps around silently. Choose $p$
   larger than any intermediate value, or handle negative numbers with a signed encoding.
4. **Assuming semi-honest security is enough.** If a party can benefit from deviating (an auction, a negotiation), use a protocol
   with malicious or at least covert security.
5. **Forgetting input validity.** Even a maliciously secure protocol computes $f$ on whatever input a cheater *chooses*; it cannot
   stop a party lying about its salary. Range checks on inputs must be part of $f$.
6. **Non-random or reused sharing randomness.** Shares made with a predictable generator are not uniform, and the privacy proofs no
   longer apply.
:::

:::quiz Quick check
- q: "A secret is Shamir-shared with threshold t = 2 among 5 parties. Which sets of parties can reconstruct it? Select all that apply."
  type: multi
  options: ["Any 2 parties", "Any 3 parties", "All 5 parties", "Parties 1 and 5 only, since they hold the extreme points"]
  answer: [B, C]
  solution: |
    1. The polynomial has degree at most 2, so 3 points determine it: any 3 parties reconstruct (B), and so do all 5 (C).
    2. Any 2 points are consistent with every possible secret (perfect privacy), so A is wrong.
    3. No pair is special; D is wrong for the same reason.
- q: "In Beaver multiplication the parties open d = x - a and e = y - b. Why does this reveal nothing about x and y?"
  options: ["Because d and e are encrypted with a public key", "Because a and b are uniformly random and used once, so d and e are one-time-pad encryptions", "Because d and e are opened only to one party", "Because x and y are always zero in the preprocessing phase"]
  answer: B
  solution: |
    1. $a$ is uniform in $\mathbb{Z}_p$ and independent of $x$, so $x - a$ is uniform whatever $x$ is: a one-time pad. The same holds for $e$.
    2. So **B**. Reuse would break it, exactly as with a reused pad.
    3. A is wrong (no encryption scheme is involved); C is wrong (they are opened to everyone); D is meaningless.
- q: "Three parties add their additive shares of x and y locally. What do they now hold?"
  options: ["Shares of x + y", "Shares of x * y", "The value x + y in the clear", "Nothing useful: they must interact first"]
  answer: A
  solution: |
    1. $(x_1 + y_1) + (x_2 + y_2) + (x_3 + y_3) = x + y$ modulo $p$, so the local sums are additive shares of $x + y$: **A**.
    2. Products need interaction (Beaver triples), so B is wrong; the value is still hidden, so C is wrong; D ignores linearity.
- q: "In a garbled AND gate, why can the evaluator not learn the gate's truth table?"
  options: ["It holds one label per input wire, can decrypt only one row, and labels do not reveal which bit they stand for", "The garbled table is encrypted with the evaluator's public key", "The evaluator never sees the garbled table", "AND gates are evaluated by the garbler, not the evaluator"]
  answer: A
  solution: |
    1. Each wire label is random and its meaning (0 or 1) is known only to the garbler; the rows are shuffled.
    2. With one label per input the evaluator can decrypt exactly one row, getting one output label of unknown meaning: **A**.
    3. B, C and D describe protocols that do not exist here: the evaluator does receive the table and does evaluate every gate.
:::

## Exercises

:::exercise [easy] Additive shares
Write `share(x, n, p, rng)` returning a list of `n` additive shares of `x` modulo `p` (using `rng.randrange`), and
`reconstruct(shares, p)`.

```python starter
def share(x, n, p, rng):
    # your code here
    pass

def reconstruct(shares, p):
    # your code here
    pass
```

```python tests
import random
rng = random.Random(1)
p = 101
for x in [0, 1, 57, 100]:
    for n in [2, 3, 7]:
        s = share(x, n, p, rng)
        assert len(s) == n and all(0 <= v < p for v in s)
        assert reconstruct(s, p) == x
# the last share alone is uniform: count its values over many sharings of the same secret
from collections import Counter
cnt = Counter(share(42, 3, p, rng)[-1] for _ in range(20200))
assert len(cnt) == p and max(cnt.values()) < 290 and min(cnt.values()) > 120, "shares should look uniform"
```

:::solution
```python
def share(x, n, p, rng):
    parts = [rng.randrange(p) for _ in range(n - 1)]
    return parts + [(x - sum(parts)) % p]

def reconstruct(shares, p):
    return sum(shares) % p
```
The first $n - 1$ shares are uniform by construction, and the last one is the secret minus a uniform value, hence uniform
too; this is the theorem's bijection argument. Reconstruction is just the sum modulo $p$.
:::
:::

:::exercise [easy] Interpolate at zero
Write `lagrange_at_zero(points, p)` that returns $f(0)$ for the unique polynomial of degree less than `len(points)` through
the given `(x, y)` points, modulo the prime `p`.

```python starter
def lagrange_at_zero(points, p):
    # your code here
    pass
```

```python tests
p = 97
f = lambda x: (13 + 5 * x + 60 * x * x) % p
pts = [(x, f(x)) for x in (1, 2, 3, 4, 5)]
assert lagrange_at_zero(pts[:3], p) == 13
assert lagrange_at_zero([pts[0], pts[2], pts[4]], p) == 13
assert lagrange_at_zero(pts, p) == 13, "extra points on the same polynomial change nothing"
assert lagrange_at_zero([(1, 5), (2, 9)], p) == 1, "line through (1,5) and (2,9) meets the axis at 1"
```

:::solution
```python
def lagrange_at_zero(points, p):
    total = 0
    for j, (xj, yj) in enumerate(points):
        lam = 1
        for m, (xm, _) in enumerate(points):
            if m != j:
                lam = lam * xm % p * pow(xm - xj, -1, p) % p
        total = (total + yj * lam) % p
    return total
```
The Lagrange basis polynomial $\ell_j(X) = \prod_{m \ne j} (X - x_m)/(x_j - x_m)$ is 1 at $x_j$ and 0 at the other points. At $X = 0$
it equals $\prod_{m\ne j} x_m/(x_m - x_j)$, the coefficient $\lambda_j$. Division is multiplication by an inverse modulo the prime.
:::
:::

:::exercise [medium] Threshold sharing with homomorphic sums
Write `shamir_share(s, t, n, p, rng)` returning the list of points `(i, f(i))` for `i = 1..n`, and `add_shares(a, b, p)` that
adds two sharings pointwise. Use `lagrange_at_zero` from the previous exercise (it is included in the tests).

```python starter
def shamir_share(s, t, n, p, rng):
    # your code here
    pass

def add_shares(a, b, p):
    # your code here
    pass
```

```python tests
import random, itertools
def lagrange_at_zero(points, p):
    total = 0
    for j, (xj, yj) in enumerate(points):
        lam = 1
        for m, (xm, _) in enumerate(points):
            if m != j:
                lam = lam * xm % p * pow(xm - xj, -1, p) % p
        total = (total + yj * lam) % p
    return total
rng = random.Random(2)
p = 2**31 - 1
sh = shamir_share(777, 2, 5, p, rng)
assert [x for x, _ in sh] == [1, 2, 3, 4, 5]
for subset in itertools.combinations(sh, 3):
    assert lagrange_at_zero(list(subset), p) == 777, "every 3 shares must reconstruct"
other = shamir_share(1000, 2, 5, p, rng)
assert lagrange_at_zero(add_shares(sh, other, p)[1:4], p) == 1777
sh2 = shamir_share(777, 2, 5, p, rng)
assert sh2 != sh, "fresh randomness for every sharing"
```

:::solution
```python
def shamir_share(s, t, n, p, rng):
    coeffs = [s % p] + [rng.randrange(p) for _ in range(t)]
    def f(x):
        return sum(c * pow(x, k, p) for k, c in enumerate(coeffs)) % p
    return [(i, f(i)) for i in range(1, n + 1)]

def add_shares(a, b, p):
    return [(x, (ya + yb) % p) for (x, ya), (_, yb) in zip(a, b)]
```
The sum of two polynomials of degree at most $t$ has degree at most $t$ and its constant term is the sum of the secrets, so the
pointwise sums are a valid threshold sharing of $s_1 + s_2$. Points are never at $x = 0$, which would hand out the secret itself.
:::
:::

:::exercise [medium] Beaver multiplication
Write `beaver_mul(xs, ys, triple, p)` that takes additive shares `xs` and `ys` (lists of the same length) and a triple
`(A, B, C)` of share lists with $c = ab$, and returns shares of $xy$. Also return the two opened values so the tests can check
they are masked: return `(z_shares, d, e)`.

```python starter
def beaver_mul(xs, ys, triple, p):
    # your code here
    pass
```

```python tests
import random
rng = random.Random(3)
p = 2**61 - 1
def share(v, n):
    parts = [rng.randrange(p) for _ in range(n - 1)]
    return parts + [(v - sum(parts)) % p]
for x, y, n in [(6, 7, 3), (123456789, 987654321, 4), (0, 55, 2), (p - 1, 2, 5)]:
    a, b = rng.randrange(p), rng.randrange(p)
    triple = (share(a, n), share(b, n), share(a * b % p, n))
    z, d, e = beaver_mul(share(x, n), share(y, n), triple, p)
    assert len(z) == n and sum(z) % p == x * y % p, f"wrong product for {x}*{y}"
    assert d == (x - a) % p and e == (y - b) % p, "opened values must be x-a and y-b"
```

:::hint
Open $d$ and $e$ by summing everyone's shares of $x - a$ and $y - b$. Then party $i$ computes $c_i + d\,b_i + e\,a_i$, and exactly
one party adds $de$.
:::

:::solution
```python
def beaver_mul(xs, ys, triple, p):
    A, B, C = triple
    n = len(xs)
    d = sum((xs[i] - A[i]) for i in range(n)) % p
    e = sum((ys[i] - B[i]) for i in range(n)) % p
    z = [(C[i] + d * B[i] + e * A[i]) % p for i in range(n)]
    z[0] = (z[0] + d * e) % p
    return z, d, e
```
Summing the outputs gives $c + db + ea + de = xy$ (expand and cancel). If every party added $de$, the result would be off by
$(n-1)de$, the most common bug in implementations. The opened $d$ and $e$ are uniform because $a$ and $b$ are, so the
communication reveals nothing about $x$ and $y$.
:::
:::

:::exercise [hard] Garble an AND gate
Write `garble_and(rng)` that returns `(labels, table)`: `labels` maps `("a", v)`, `("b", v)`, `("z", v)` for `v` in `(0, 1)` to random
16-byte strings, and `table` is a shuffled list of four 32-byte rows, row = $H(W_a, W_b) \oplus (W_z \,\|\, 0^{16})$ with
`H(k1, k2) = sha256(k1 + k2)`. Then write `evaluate(table, la, lb)` returning the output label or `None` if no row decrypts.

```python starter
import hashlib

def H(k1, k2):
    return hashlib.sha256(k1 + k2).digest()

def garble_and(rng):
    # your code here
    pass

def evaluate(table, la, lb):
    # your code here
    pass
```

```python tests
import random
rng = random.Random(8)
labels, table = garble_and(rng)
assert len(table) == 4 and all(len(r) == 32 for r in table)
assert len({labels[k] for k in labels}) == 6 and all(len(v) == 16 for v in labels.values())
for va in (0, 1):
    for vb in (0, 1):
        assert evaluate(table, labels["a", va], labels["b", vb]) == labels["z", va & vb]
assert evaluate(table, labels["a", 0], bytes(16)) is None, "a wrong label must not decrypt any row"
orders = set()
for seed in range(20):
    lab, tab = garble_and(random.Random(seed))
    rows = {}
    for va in (0, 1):
        for vb in (0, 1):
            pad = H(lab["a", va], lab["b", vb])
            rows[(va, vb)] = next(i for i, r in enumerate(tab) if bytes(x ^ y for x, y in zip(r, pad))[16:] == bytes(16))
    orders.add(tuple(rows[k] for k in sorted(rows)))
assert len(orders) > 5, "rows must be shuffled, or their position reveals the inputs"
```

:::hint
Build the four rows in order $(0,0), (0,1), (1,0), (1,1)$, then `rng.shuffle` them. To evaluate, XOR each row with
$H(\ell_a, \ell_b)$ and accept the row whose last 16 bytes are zero.
:::

:::solution
```python
import hashlib

def H(k1, k2):
    return hashlib.sha256(k1 + k2).digest()

def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

def garble_and(rng):
    labels = {(w, v): rng.randbytes(16) for w in "abz" for v in (0, 1)}
    table = [xor(H(labels["a", va], labels["b", vb]), labels["z", va & vb] + bytes(16))
             for va in (0, 1) for vb in (0, 1)]
    rng.shuffle(table)
    return labels, table

def evaluate(table, la, lb):
    pad = H(la, lb)
    for row in table:
        plain = xor(row, pad)
        if plain[16:] == bytes(16):
            return plain[:16]
    return None
```
Each row is a one-time-pad encryption of an output label under a key derived from one pair of input labels. Holding one
label per input wire, the evaluator can strip exactly one pad; for the other three rows the "decryption" is random and the
zero tag fails except with probability $2^{-128}$. Shuffling hides which row corresponds to which inputs (point-and-permute
achieves the same without trial decryption). The output label is meaningless to the evaluator unless it is an output wire whose
decoding table it was given.
:::
:::

:::exercise [hard] Feldman verifiable secret sharing
In the group $p = 2039$, $q = 1019$, $g = 4$, a dealer shares $s \in \mathbb{Z}_q$ with a polynomial $f$ of degree $t$ over $\mathbb{Z}_q$.
Write `commit(coeffs)` returning the list $C_k = g^{a_k} \bmod p$ and `verify_share(i, share, commitments)` that checks
$g^{\text{share}} = \prod_k C_k^{\,i^k} \pmod p$.

```python starter
p, q, g = 2039, 1019, 4

def commit(coeffs):
    # your code here
    pass

def verify_share(i, share, commitments):
    # your code here
    pass
```

```python tests
import random
rng = random.Random(9)
for _ in range(5):
    t = rng.randrange(1, 4)
    coeffs = [rng.randrange(q) for _ in range(t + 1)]
    f = lambda x: sum(c * pow(x, k, q) for k, c in enumerate(coeffs)) % q
    C = commit(coeffs)
    assert len(C) == t + 1 and C[0] == pow(g, coeffs[0], p)
    for i in range(1, 7):
        assert verify_share(i, f(i), C), "honest share must verify"
        assert not verify_share(i, (f(i) + 1) % q, C), "a tampered share must be caught"
```

:::hint
The exponent arithmetic is modulo $q$ because $g$ has order $q$, so you may reduce $i^k$ modulo $q$ before exponentiating.
:::

:::solution
```python
p, q, g = 2039, 1019, 4

def commit(coeffs):
    return [pow(g, a % q, p) for a in coeffs]

def verify_share(i, share, commitments):
    rhs = 1
    for k, Ck in enumerate(commitments):
        rhs = rhs * pow(Ck, pow(i, k, q), p) % p
    return pow(g, share % q, p) == rhs
```
$\prod_k C_k^{i^k} = g^{\sum_k a_k i^k} = g^{f(i)}$, so an honest share passes, and any other value in $\mathbb{Z}_q$ fails because $g$
has order $q$ (distinct exponents give distinct powers). All parties check against the same public commitments, so a dealer
cannot give two parties shares on different polynomials. The price is that $C_0 = g^s$ is public: secrecy is now computational
(it relies on discrete logarithms). Torben Pedersen's 1991 variant uses Pedersen commitments (lesson 4) to keep secrecy
perfect.
:::
:::

:::summary
- **Secure computation** means the real protocol is as good as an ideal **trusted party**: the adversary learns only the corrupted parties' inputs and the output. Security depends on the model (**semi-honest** or **malicious**) and the corruption threshold.
- **Additive sharing**: any $n - 1$ shares are uniform. **Shamir sharing**: any $t$ points are uniform, any $t + 1$ reconstruct by Lagrange interpolation. Both are linear, so sums are free.
- Multiplication needs interaction: **Beaver triples** open the masked values $x - a$ and $y - b$ and combine $c + db + ea + de$; triples are single-use and prepared offline.
- **Oblivious transfer** lets a receiver pick one of two messages secretly; **garbled circuits** encrypt gate tables under random wire labels; together they give Yao's two-party protocol.
- **Verifiable secret sharing**, MACs on shares and zero-knowledge proofs upgrade protocols to malicious security.
- MPC hides inputs, not outputs: combine it with differential privacy when results are released.
:::
