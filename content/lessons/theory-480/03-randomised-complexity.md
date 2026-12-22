---
title: "Randomised complexity"
minutes: 150
objectives:
  - "Define probabilistic Turing machines and the classes RP, coRP, ZPP, BPP and PP, and relate them"
  - "Amplify success probabilities, using Chernoff bounds for two-sided error"
  - "Prove the Schwartz-Zippel lemma and use it for polynomial identity testing and perfect matchings"
  - "Prove that BPP is in P/poly (Adleman) and in $\\Sigma_2^p \\cap \\Pi_2^p$ (Sipser-Gács-Lautemann)"
  - "Explain derandomisation and its connection to circuit lower bounds"
---

You are given two $1000 \times 1000$ matrices $A$ and $B$ and a claimed product $C$. Multiplying $A$ by $B$ to check takes about
$10^9$ operations. Instead pick a random vector $r$ of 0s and 1s and compare $A(Br)$ with $Cr$: three matrix-vector products, about
$3 \times 10^6$ operations. If $C$ is right the two always agree; if $C$ is wrong they disagree with probability at least $1/2$, and
twenty repetitions push the chance of being fooled below one in a million. This is **Freivalds' algorithm** (1977), and it raises the
question of this lesson: what can coin flips buy a polynomial-time machine? The surprising answer, after forty years of research,
is probably *nothing essential*, and the reason why connects randomness to circuit lower bounds.

## Probabilistic machines and their classes

A **probabilistic Turing machine** (PTM) is a Turing machine that, at each step, may flip a fair coin and choose its next move by
the result. Equivalently, it is a deterministic machine $M(x, r)$ that receives, besides its input $x$, a string $r$ of uniformly
random bits. For a polynomial-time PTM, $|r|$ is polynomial in $|x|$, and $\Pr_r[M(x, r) = 1]$ is its **acceptance probability**.

:::definition Randomised classes
For a polynomial-time PTM $M$ and a language $L$:

| Class | $x \in L$ | $x \notin L$ | Name |
|---|---|---|---|
| $\mathsf{RP}$ | $\Pr[\text{accept}] \ge 1/2$ | $\Pr[\text{accept}] = 0$ | one-sided error (Monte Carlo) |
| $\mathsf{coRP}$ | $\Pr[\text{accept}] = 1$ | $\Pr[\text{accept}] \le 1/2$ | one-sided error, other side |
| $\mathsf{BPP}$ | $\Pr[\text{accept}] \ge 2/3$ | $\Pr[\text{accept}] \le 1/3$ | bounded two-sided error |
| $\mathsf{PP}$ | $\Pr[\text{accept}] > 1/2$ | $\Pr[\text{accept}] \le 1/2$ | unbounded error |

$\mathsf{ZPP}$ is the class of languages decided with **zero error** by a PTM whose **expected** running time is polynomial (Las Vegas).
:::

Freivalds' check decides "$AB \ne C$" in RP (it never claims a difference that is not there). The **polynomial identity** problem
below is in coRP. Randomised quicksort is the standard Las Vegas algorithm: always right, fast on average.

The constants $1/2$, $2/3$ and $1/3$ are arbitrary, as the next section shows, with one exception: PP's threshold has no gap, so its
error cannot be reduced, and PP turns out to be enormous (it contains NP: accept with probability just over $1/2$ if a random
assignment satisfies the formula, and otherwise flip a coin weighted a hair below $1/2$). The known relations are

$$
\mathsf{P} \subseteq \mathsf{ZPP} = \mathsf{RP} \cap \mathsf{coRP}, \qquad \mathsf{RP} \subseteq \mathsf{NP}, \qquad
\mathsf{RP} \cup \mathsf{coRP} \subseteq \mathsf{BPP} \subseteq \Sigma_2^p \cap \Pi_2^p, \qquad \mathsf{NP} \cup \mathsf{BPP} \subseteq \mathsf{PP} \subseteq \mathsf{PSPACE}.
$$

$\mathsf{RP} \subseteq \mathsf{NP}$ because an accepting random string is a certificate. It is **open** whether $\mathsf{BPP} \subseteq \mathsf{NP}$.

## Amplification

For **one-sided** error, repetition is enough: run an RP algorithm $k$ times and accept if any run accepts. A NO instance is never
accepted; a YES instance is missed with probability at most $2^{-k}$.

For **two-sided** error, take the majority of $k$ independent runs. If each run is correct with probability $p = 1/2 + \varepsilon$,
the number of correct runs $S$ is a sum of independent indicators with mean $pk$, and the majority is wrong only if
$S \le k/2$, a deviation of $\varepsilon k$ below the mean. Hoeffding's inequality from math-420 gives

$$
\Pr[\text{majority wrong}] \le \Pr\!\left[S - pk \le -\varepsilon k\right] \le e^{-2\varepsilon^2 k}.
$$

So $k = O(\log(1/\delta)/\varepsilon^2)$ repetitions reduce the error to $\delta$. With $\varepsilon = 1/\mathrm{poly}(n)$ and
$\delta = 2^{-\mathrm{poly}(n)}$ the number of runs stays polynomial: **any** gap of $1/\mathrm{poly}$ can be stretched to error
exponentially small. This is why the definition's $2/3$ does not matter.

```python run
from math import exp
from scipy.stats import binom

p = 0.6                                  # each run is right with probability 1/2 + 0.1
for k in [1, 11, 51, 101, 301, 1001]:
    exact = binom.cdf(k // 2, k, p)      # P[at most k/2 runs are right]  (k odd, so no ties)
    print(f"k = {k:5}: majority wrong with prob {exact:.2e}   Hoeffding bound {exp(-2 * 0.1**2 * k):.2e}")
```

The bound is loose by a constant factor in the exponent, but it has the right shape: error falls exponentially in $k$.

## Polynomial identity testing

The flagship problem of randomised algorithms is **polynomial identity testing** (PIT): given an arithmetic circuit (or formula)
computing a polynomial $p(x_1, \ldots, x_n)$, is $p$ identically zero? Expanding into monomials can take exponential time
($\prod_{i=1}^n (x_i + y_i)$ has $2^n$ monomials). Evaluating at a random point is fast.

:::theorem Schwartz-Zippel lemma (Schwartz 1980; Zippel 1979; DeMillo and Lipton 1978)
Let $p \in \mathbb{F}[x_1, \ldots, x_n]$ be a nonzero polynomial of total degree $d$ over a field $\mathbb{F}$, and let
$S \subseteq \mathbb{F}$ be finite. If $r_1, \ldots, r_n$ are chosen independently and uniformly from $S$, then
$$
\Pr[p(r_1, \ldots, r_n) = 0] \le \frac{d}{|S|}.
$$
:::

:::proof
Induction on $n$. For $n = 1$, a nonzero polynomial of degree $d$ has at most $d$ roots, so the probability is at most $d/|S|$.

For $n > 1$, write $p$ as a polynomial in $x_1$ with coefficients in the other variables:
$p = \sum_{i=0}^{k} x_1^{i}\, q_i(x_2, \ldots, x_n)$, where $k$ is the largest power of $x_1$ that appears, so $q_k \ne 0$ and
$\deg q_k \le d - k$. Let $A$ be the event $q_k(r_2, \ldots, r_n) = 0$. By induction, $\Pr[A] \le (d-k)/|S|$. If $A$ does not
happen, then $p(x_1, r_2, \ldots, r_n)$ is a nonzero univariate polynomial of degree $k$ in $x_1$, so
$\Pr[p(r) = 0 \mid \lnot A] \le k/|S|$. Therefore
$$
\Pr[p(r) = 0] \le \Pr[A] + \Pr[p(r) = 0 \mid \lnot A] \le \frac{d-k}{|S|} + \frac{k}{|S|} = \frac{d}{|S|}. \qquad \blacksquare
$$
:::

So PIT is in coRP: evaluate at a random point of $S^n$ with $|S| \ge 2d$; a nonzero polynomial survives with probability at least
$1/2$. (For circuits, intermediate numbers can have exponentially many bits; the fix is to compute modulo a random prime, which
keeps everything polynomial.) Whether PIT has a **deterministic** polynomial-time algorithm is one of the central open problems in
the field, for reasons explained at the end of the lesson.

:::example Checking a matrix product (Freivalds)
**Problem.** Given $n \times n$ matrices $A$, $B$, $C$, decide whether $AB = C$ in $O(n^2)$ time per trial, with one-sided error.

**Plan.** Compare $A(Br)$ with $Cr$ for a random 0/1 vector $r$; bound the error by a one-line Schwartz-Zippel style argument.

**Solution.**

1. If $AB = C$ the products agree for every $r$.
2. If $D = AB - C \ne 0$, some entry $d_{ij} \ne 0$. Then $(Dr)_i = d_{ij} r_j + (\text{terms not involving } r_j)$. Fix all other
   coordinates of $r$; at most one of the two values of $r_j$ makes $(Dr)_i = 0$. So $\Pr[Dr = 0] \le 1/2$.
3. With $k$ trials, a wrong $C$ is accepted with probability at most $2^{-k}$.

```python run
import numpy as np
rng = np.random.default_rng(0)

def freivalds(A, B, C, k=20):
    n = A.shape[0]
    for _ in range(k):
        r = rng.integers(0, 2, size=n)
        if not np.array_equal(A @ (B @ r), C @ r):
            return False            # certainly AB != C
    return True                     # AB == C with probability >= 1 - 2**-k

n = 300
A = rng.integers(-5, 6, size=(n, n))
B = rng.integers(-5, 6, size=(n, n))
C = A @ B
print("correct product accepted:", freivalds(A, B, C))
C_bad = C.copy(); C_bad[123, 45] += 1           # one wrong entry among 90,000
print("one wrong entry accepted:", freivalds(A, B, C_bad))
single = np.mean([not np.array_equal(A @ (B @ r), C_bad @ r)
                  for r in rng.integers(0, 2, size=(2000, n))])
print(f"one trial catches the error with frequency {single:.3f} (theory: exactly 0.5 here)")
```

**Check.** With a single wrong entry, $(Dr)$ is nonzero exactly when $r_{45} = 1$, so one trial catches it with probability
exactly $1/2$, matching the experiment and showing the bound is tight.
:::

:::example Perfect matchings by determinants
**Problem.** Decide whether a bipartite graph with $n$ left and $n$ right vertices has a perfect matching, using PIT.

**Plan.** Use the **Edmonds matrix** $X$ with $X_{ij} = x_{ij}$ (a fresh variable) if $\{i, j\}$ is an edge and $0$ otherwise.

**Solution.**

1. $\det X = \sum_{\sigma} \mathrm{sgn}(\sigma) \prod_i X_{i \sigma(i)}$. A permutation contributes a nonzero monomial exactly when
   every pair $(i, \sigma(i))$ is an edge, that is, when $\sigma$ is a perfect matching.
2. Different matchings give **different** monomials (each monomial records its edges), so nothing cancels: $\det X \not\equiv 0$
   iff a perfect matching exists.
3. $\det X$ has degree $n$. Substitute random values from $\{1, \ldots, p-1\}$ modulo a prime $p \approx 2^{31}$ and compute the
   determinant by Gaussian elimination in $O(n^3)$. Error at most $n/(p-1)$ per trial, one-sided.

```python run
import random
from itertools import permutations

P = 2**31 - 1                                    # a prime

def det_mod(M, p=P):
    M = [row[:] for row in M]
    n, det = len(M), 1
    for c in range(n):
        piv = next((r for r in range(c, n) if M[r][c] % p), None)
        if piv is None:
            return 0
        if piv != c:
            M[c], M[piv] = M[piv], M[c]
            det = -det
        det = det * M[c][c] % p
        inv = pow(M[c][c], p - 2, p)             # inverse modulo a prime (Fermat)
        for r in range(c + 1, n):
            f = M[r][c] * inv % p
            if f:
                M[r] = [(a - f * b) % p for a, b in zip(M[r], M[c])]
    return det % p

def has_perfect_matching(adj, rng):
    X = [[rng.randrange(1, P) if e else 0 for e in row] for row in adj]
    return det_mod(X) != 0

rng = random.Random(4)
agree = 0
for trial in range(300):
    n = rng.randint(1, 7)
    q = rng.random()
    adj = [[1 if rng.random() < q else 0 for _ in range(n)] for _ in range(n)]
    truth = any(all(adj[i][s[i]] for i in range(n)) for s in permutations(range(n)))
    agree += has_perfect_matching(adj, rng) == truth
print(f"agrees with brute force on {agree} of 300 random graphs")
```

**Check.** All 300 agree; the chance of even one error is at most $300 \cdot 7/(2^{31}-2)$, about $10^{-6}$. This algebraic view
leads to fast **parallel** matching algorithms (Mulmuley, Vazirani and Vazirani's isolation lemma), and derandomising it is still
partly open.
:::

## Where BPP sits

Two theorems pin BPP down from above, without any assumption.

:::theorem Adleman (1978): $\mathsf{BPP} \subseteq \mathsf{P/poly}$
Every language in BPP has polynomial-size circuits (lesson 4 defines $\mathsf{P/poly}$: polynomial-time computation with a
polynomial-length **advice** string that depends only on the input length).
:::

:::proof
Amplify the BPP machine $M$ so that for every $x$ of length $n$, $\Pr_r[M(x, r) \text{ is wrong}] < 2^{-n}$, using $m = \mathrm{poly}(n)$
random bits. By the union bound over the $2^n$ inputs of length $n$,
$$
\Pr_r[\exists x \in \{0,1\}^n : M(x, r) \text{ is wrong}] < 2^n \cdot 2^{-n} = 1 .
$$
So some single string $r_n$ is correct for **every** input of length $n$. Use $r_n$ as the advice for length $n$. $\blacksquare$
:::

The proof shows randomness can be replaced by one good string per length, but does not tell us how to find it: it is a
*non-uniform* derandomisation.

:::theorem Sipser-Gács-Lautemann (1983): $\mathsf{BPP} \subseteq \Sigma_2^p \cap \Pi_2^p$
:::

:::proof
Let $L \in \mathsf{BPP}$, amplified so that $M$ uses $m$ random bits and errs with probability at most $2^{-n}$ (with $m$ polynomial
and $n$ large enough that $m < 2^n$ ). For an input $x$, let $A_x = \{r \in \{0,1\}^m : M(x, r) = 1\}$. Then $|A_x| \ge (1 - 2^{-n})2^m$
if $x \in L$ and $|A_x| \le 2^{-n} 2^m$ if $x \notin L$. For $s \in \{0,1\}^m$, the **shift** $A_x \oplus s = \{r \oplus s : r \in A_x\}$
has the same size as $A_x$. Let $k = \lceil m/n \rceil + 1$. We claim
$$
x \in L \iff \exists s_1, \ldots, s_k \in \{0,1\}^m \;\; \forall r \in \{0,1\}^m \;\; \bigvee_{i=1}^{k} M(x, r \oplus s_i) = 1,
$$
that is, iff $k$ shifts of $A_x$ cover the whole cube.

*If $x \notin L$:* any $k$ shifts cover at most $k \cdot 2^{-n} 2^m < 2^m$ points (since $k < 2^n$ for large $n$), so some $r$ is
uncovered and the right side is false.

*If $x \in L$:* choose the shifts at random. For a fixed $r$, $r \oplus s_i$ is uniform, so
$\Pr[r \oplus s_i \notin A_x] \le 2^{-n}$, independently for each $i$; thus $\Pr[r \text{ uncovered}] \le 2^{-nk}$. By the union bound,
$\Pr[\text{some } r \text{ uncovered}] \le 2^m \cdot 2^{-nk} < 1$ because $nk > m$. So some choice of shifts covers everything, and
the right side is true.

The right side is a $\Sigma_2^p$ predicate (the inner OR is a polynomial-time check), so $\mathsf{BPP} \subseteq \Sigma_2^p$. BPP is closed
under complement (flip the answer), so $\mathsf{BPP} = \mathsf{coBPP} \subseteq \mathsf{co}\Sigma_2^p = \Pi_2^p$. $\blacksquare$
:::

You can watch the covering argument on a 12-bit cube: a set of density 95% is covered by a few random shifts, while a set of
density 5% cannot be covered by fewer than 20 shifts, whatever they are.

```python run
import random
m = 12
N = 2 ** m
rng = random.Random(1)
big = {r for r in range(N) if rng.random() < 0.95}       # like A_x for x in L
small = {r for r in range(N) if rng.random() < 0.05}     # like A_x for x not in L

def covers(A, shifts):
    return all(any((r ^ s) in A for s in shifts) for r in range(N))

for name, A in [("density 0.95", big), ("density 0.05", small)]:
    found = None
    for k in range(1, 9):
        if any(covers(A, [rng.randrange(N) for _ in range(k)]) for _ in range(40)):
            found = k
            break
    bound = N / len(A)
    print(f"{name}: smallest k found with random shifts = {found};  any cover needs k >= {bound:.1f}")
```

## Derandomisation: is BPP = P?

For decades the evidence has pointed one way. Problems once known only in BPP or RP have fallen to deterministic algorithms, most
famously **PRIMES**, which was in coRP by the Miller-Rabin and Solovay-Strassen tests and was put in P by Agrawal, Kayal and Saxena
in 2002. And there is a deep reason, the **hardness versus randomness** paradigm: randomness can be replaced by the output of a
**pseudorandom generator**, a deterministic function that stretches $O(\log n)$ truly random bits into $n$ bits that no small circuit
can tell apart from random. Then a BPP algorithm can be run on all $\mathrm{poly}(n)$ seeds and the majority taken, deterministically.

:::theorem Impagliazzo and Wigderson (1997)
If some language in $\mathsf{E} = \mathsf{TIME}(2^{O(n)})$ requires circuits of size $2^{\Omega(n)}$, then $\mathsf{BPP} = \mathsf{P}$.
:::

The generator is built from the hard function (by Nisan and Wigderson's construction): the harder the function, the better it fools
small circuits. Conversely, Kabanets and Impagliazzo (2004) showed that a deterministic polynomial-time algorithm for PIT would imply
circuit lower bounds that nobody can currently prove (either NEXP lacks polynomial-size Boolean circuits, or the permanent lacks
polynomial-size arithmetic circuits). So **derandomisation and lower bounds are two faces of one problem**, which is the subject of the
next lesson. The consensus conjecture is $\mathsf{BPP} = \mathsf{P}$; what is actually known is far weaker: it is not even known that
$\mathsf{BPP} \ne \mathsf{NEXP}$.

:::warning Common mistakes
1. **Treating the $2/3$ in BPP as essential.** Any constant (or $1/\mathrm{poly}$) gap above $1/2$ gives the same class, by
   amplification. But "$> 1/2$" with no gap gives PP, a far bigger class.
2. **Amplifying two-sided error with "accept if any run accepts".** That works only for one-sided error; for BPP take the majority.
3. **Forgetting independence.** Chernoff and Hoeffding bounds need independent runs; reusing the same random string does nothing.
4. **Picking $S$ too small in Schwartz-Zippel.** The bound is $d/|S|$: evaluating a degree-$n$ polynomial at points from $\{0, 1\}$ is
   useless ($x_1 x_2 - x_1 x_2^2$ vanishes on all of $\{0,1\}^2$).
5. **Reading Adleman's theorem as $\mathsf{BPP} = \mathsf{P}$.** It gives circuits, with advice that exists but is not known to be
   computable efficiently.
6. **Believing $\mathsf{BPP} \subseteq \mathsf{NP}$ is known.** It is open (it follows from $\mathsf{BPP} = \mathsf{P}$); what is known is
   $\mathsf{BPP} \subseteq \Sigma_2^p$.
:::

:::quiz Quick check
- q: 'A randomised algorithm for $L$ never accepts $x \notin L$ and accepts $x \in L$ with probability at least $1/3$. Which class does this show $L$ is in?'
  options: ['$\mathsf{RP}$', '$\mathsf{coRP}$', '$\mathsf{ZPP}$', 'Only $\mathsf{PP}$']
  answer: A
  solution: |
    1. Errors happen only on YES instances: this is one-sided error of RP type.
    2. Two repetitions with "accept if either accepts" raise $1/3$ to $1 - (2/3)^2 = 5/9 \ge 1/2$, matching the definition: **A**.
    3. coRP has the error on the other side; ZPP needs zero error; PP is true but far from the best answer.
- q: 'A nonzero polynomial of total degree 10 in 5 variables is evaluated at a uniformly random point of $\{1, \ldots, 100\}^5$ over the rationals. What does Schwartz-Zippel guarantee?'
  options: ['It is zero with probability at most $0.1$', 'It is zero with probability at most $0.5$', 'It is never zero', 'It is zero with probability at most $10^{-10}$']
  answer: A
  solution: |
    1. The bound is $d/|S| = 10/100 = 0.1$: **A**.
    2. B is a weaker but true bound; C is false (polynomials do have roots in the box); D confuses the bound with $|S|^{-d}$ or similar.
- q: 'Which inclusions are proved theorems? Select all that apply.'
  type: multi
  options: ['$\mathsf{BPP} \subseteq \mathsf{P/poly}$', '$\mathsf{BPP} \subseteq \Sigma_2^p$', '$\mathsf{BPP} \subseteq \mathsf{NP}$', '$\mathsf{NP} \subseteq \mathsf{PP}$', '$\mathsf{BPP} = \mathsf{P}$']
  answer: [A, B, D]
  solution: |
    1. A is Adleman's theorem; B is Sipser-Gács-Lautemann; D holds because PP can accept with probability just above $1/2$ when a random certificate works.
    2. C and E are open (E is conjectured and implies C).
    3. So **A, B, D**.
- q: 'In the Lautemann proof, why can a small set $A_x$ (density at most $2^{-n}$) not be covered by $k$ shifts?'
  options: ['Each shift has the same size as $A_x$, so $k$ shifts cover at most $k 2^{-n} 2^m < 2^m$ points', 'Because shifts of small sets overlap', 'Because $M$ rejects every $r$', 'Because the shifts are chosen at random']
  answer: A
  solution: |
    1. XOR with a fixed $s$ is a bijection, so $|A_x \oplus s| = |A_x|$.
    2. The union of $k$ shifts has at most $k|A_x| \le k 2^{-n} 2^m$ points, less than $2^m$ when $k < 2^n$: **A**.
    3. The argument is a counting bound that holds for *every* choice of shifts, so D is wrong; B and C are not the reason.
:::

## Exercises

:::exercise [easy] Majority vote
Write `majority_vote(algorithm, x, k, rng)` that calls `algorithm(x, rng)` (which returns `True` or `False`) exactly `k` times, `k`
odd, and returns the majority answer. Then write `one_sided(algorithm, x, k, rng)` that returns `True` if **any** of `k` calls
returns `True`.

```python starter
def majority_vote(algorithm, x, k, rng):
    pass

def one_sided(algorithm, x, k, rng):
    pass
```

```python tests
import random
calls = []
def noisy(x, rng):
    calls.append(1)
    correct = (x % 2 == 0)
    return correct if rng.random() < 0.7 else not correct
rng = random.Random(0)
wrong = sum(majority_vote(noisy, x, 41, rng) != (x % 2 == 0) for x in range(400))
assert wrong <= 4, f"majority of 41 runs should almost never be wrong, got {wrong}"
calls.clear(); majority_vote(noisy, 2, 7, rng); assert len(calls) == 7, "call exactly k times"
def rp_alg(x, rng):
    return x > 0 and rng.random() < 0.5
assert not any(one_sided(rp_alg, 0, 30, rng) for _ in range(50))
assert sum(one_sided(rp_alg, 5, 30, rng) for _ in range(200)) == 200
```

:::solution
```python
def majority_vote(algorithm, x, k, rng):
    yes = sum(1 for _ in range(k) if algorithm(x, rng))
    return yes > k // 2

def one_sided(algorithm, x, k, rng):
    results = [algorithm(x, rng) for _ in range(k)]
    return any(results)
```
With each run right with probability $0.7$ ($\varepsilon = 0.2$), Hoeffding bounds the majority's error by $e^{-2 \cdot 0.04 \cdot 41} \approx 0.04$,
and the exact value is much smaller, which is why the test allows only 4 errors in 400. `one_sided` is correct for RP-type
algorithms: a NO instance can never produce `True`, and a YES instance is missed with probability $2^{-30}$.
:::
:::

:::exercise [easy] Classify the algorithm
For each algorithm, name the smallest class among ZPP, RP, coRP, BPP that it shows its problem to be in.

1. Freivalds' test, viewed as deciding $\{(A, B, C) : AB = C\}$.
2. The Miller-Rabin test, which always says "prime" for primes and says "composite" for a composite with probability at least $3/4$, viewed as deciding PRIMES.
3. Randomised quicksort used to decide "is the median of this list at least $t$?".
4. PIT by evaluation at a random point, deciding "is $p \equiv 0$?".
5. An algorithm that is wrong with probability at most $1/4$ on every input, in both directions.

:::solution
1. **coRP**: on YES instances ($AB = C$) it always accepts; on NO instances it accepts with probability at most $1/2$.
2. **coRP** for PRIMES (primes are always accepted); equivalently COMPOSITES is in RP. (PRIMES is now known to be in P.)
3. **ZPP**: the answer is always correct; only the running time is random, with polynomial expectation.
4. **coRP**: a zero polynomial always evaluates to $0$ (accepted); a nonzero one is accepted with probability at most $d/|S| \le 1/2$.
5. **BPP**: two-sided bounded error.
:::
:::

:::exercise [medium] Freivalds, implemented
Write `freivalds(A, B, C, k, rng)` for square integer matrices given as lists of lists, using $O(k n^2)$ arithmetic operations (no
matrix-matrix product). Return `False` as soon as a trial shows $AB \ne C$.

```python starter
def freivalds(A, B, C, k, rng):
    pass
```

```python tests
import random
rng = random.Random(1)
def matmul(A, B):
    n = len(A)
    return [[sum(A[i][t] * B[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
for trial in range(40):
    n = rng.randint(1, 12)
    A = [[rng.randint(-9, 9) for _ in range(n)] for _ in range(n)]
    B = [[rng.randint(-9, 9) for _ in range(n)] for _ in range(n)]
    C = matmul(A, B)
    assert freivalds(A, B, C, 10, rng) is True
    i, j = rng.randrange(n), rng.randrange(n)
    C[i][j] += rng.choice([-3, -1, 1, 2])
    assert freivalds(A, B, C, 30, rng) is False
```

:::hint
Compute `Br` as a vector, then `A(Br)`, then `Cr`, each in $O(n^2)$. Draw `r` with `rng.randint(0, 1)` for each coordinate.
:::

:::solution
```python
def freivalds(A, B, C, k, rng):
    n = len(A)
    def mv(M, v):
        return [sum(M[i][t] * v[t] for t in range(n)) for i in range(n)]
    for _ in range(k):
        r = [rng.randint(0, 1) for _ in range(n)]
        if mv(A, mv(B, r)) != mv(C, r):
            return False
    return True
```
Each trial does three matrix-vector products, $3n^2$ multiplications. A wrong $C$ survives one trial with probability at most $1/2$
(the argument in the worked example), so 30 trials let it through with probability at most $2^{-30}$, and the tests are
reliable. Note the asymmetry: `False` is always correct, `True` might not be.
:::
:::

:::exercise [medium] ZPP = RP ∩ coRP
Prove that $\mathsf{ZPP} = \mathsf{RP} \cap \mathsf{coRP}$.

:::hint
($\subseteq$) Stop a Las Vegas machine after twice its expected time and use Markov's inequality. ($\supseteq$) Run the RP and the coRP
algorithm alternately until one of them gives an answer that it can only give when it is correct.
:::

:::solution
($\subseteq$) Let $M$ decide $L$ with zero error in expected time $t(n)$. Run $M$ for $2t(n)$ steps; if it has halted, output its
answer, otherwise **reject**. By Markov's inequality, $\Pr[\text{time} > 2t(n)] \le 1/2$. On $x \notin L$ we never accept (the answer
is either $M$'s correct "reject" or our default reject): one-sided error with $\Pr[\text{accept} \mid x \in L] \ge 1/2$. So
$L \in \mathsf{RP}$. Defaulting to **accept** instead shows $L \in \mathsf{coRP}$.

($\supseteq$) Let $R$ be an RP machine and $C$ a coRP machine for $L$. Repeat: run $R$; if it accepts, accept (RP machines never
accept NO instances, so this is correct). Run $C$; if it rejects, reject (coRP machines never reject YES instances). The answer is
always correct. Each round, if $x \in L$, $R$ accepts with probability $\ge 1/2$; if $x \notin L$, $C$ rejects with probability
$\ge 1/2$. So the number of rounds is geometric with success probability at least $1/2$, expectation at most 2, and the expected
time is polynomial. So $L \in \mathsf{ZPP}$.
:::
:::

:::exercise [hard] Perfect matchings in general graphs
Tutte's theorem generalises the Edmonds matrix to non-bipartite graphs: for a graph on vertices $0, \ldots, n-1$, the **Tutte
matrix** has $T_{ij} = x_{ij}$, $T_{ji} = -x_{ij}$ for each edge $\{i, j\}$ with $i < j$, and $0$ elsewhere; $\det T \not\equiv 0$ iff the
graph has a perfect matching. Write `has_pm_general(n, edges, rng, trials)` using random values modulo the prime $p = 2^{31}-1$.

```python starter
P = 2**31 - 1

def det_mod(M, p=P):
    M = [row[:] for row in M]
    n, det = len(M), 1
    for c in range(n):
        piv = next((r for r in range(c, n) if M[r][c] % p), None)
        if piv is None:
            return 0
        if piv != c:
            M[c], M[piv] = M[piv], M[c]
            det = -det
        det = det * M[c][c] % p
        inv = pow(M[c][c], p - 2, p)
        for r in range(c + 1, n):
            f = M[r][c] * inv % p
            if f:
                M[r] = [(a - f * b) % p for a, b in zip(M[r], M[c])]
    return det % p

def has_pm_general(n, edges, rng, trials=3):
    pass
```

```python tests
import random
import networkx as nx
rng = random.Random(11)
for t in range(150):
    n = rng.randint(0, 9)
    q = rng.random()
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if rng.random() < q]
    G = nx.Graph(); G.add_nodes_from(range(n)); G.add_edges_from(edges)
    truth = len(nx.max_weight_matching(G, maxcardinality=True)) * 2 == n
    assert has_pm_general(n, edges, rng) == truth, (n, edges)
assert has_pm_general(3, [(0, 1), (1, 2), (0, 2)], rng) is False, "a triangle has no perfect matching"
assert has_pm_general(0, [], rng) is True, "the empty graph has the empty perfect matching"
```

:::hint
Fill an $n \times n$ zero matrix; for each edge draw one random value $v$ and set `T[i][j] = v`, `T[j][i] = (-v) % P`. The determinant
of a $0 \times 0$ matrix is $1$ (the loop does nothing). Return `True` as soon as one trial gives a nonzero determinant.
:::

:::solution
```python
P = 2**31 - 1

def det_mod(M, p=P):
    M = [row[:] for row in M]
    n, det = len(M), 1
    for c in range(n):
        piv = next((r for r in range(c, n) if M[r][c] % p), None)
        if piv is None:
            return 0
        if piv != c:
            M[c], M[piv] = M[piv], M[c]
            det = -det
        det = det * M[c][c] % p
        inv = pow(M[c][c], p - 2, p)
        for r in range(c + 1, n):
            f = M[r][c] * inv % p
            if f:
                M[r] = [(a - f * b) % p for a, b in zip(M[r], M[c])]
    return det % p

def has_pm_general(n, edges, rng, trials=3):
    for _ in range(trials):
        T = [[0] * n for _ in range(n)]
        for i, j in edges:
            v = rng.randrange(1, P)
            T[i][j] = v
            T[j][i] = (-v) % P
        if det_mod(T) != 0:
            return True
    return False
```
$\det T$ is a polynomial of degree $n$ in the edge variables, nonzero exactly when a perfect matching exists (Tutte). If it is zero,
every evaluation gives $0$ and we correctly answer `False`; if not, Schwartz-Zippel says a random evaluation vanishes with probability
at most $n/(p-1) < 10^{-8}$, so three trials essentially never err. This one-sided algorithm is simpler than Edmonds' deterministic
blossom algorithm, and its parallel version was the first fast parallel matching algorithm.
:::
:::

:::exercise [hard] If NP ⊆ BPP then NP = RP
Prove Ko's theorem: if $\mathsf{NP} \subseteq \mathsf{BPP}$ then $\mathsf{NP} = \mathsf{RP}$.

:::hint
$\mathsf{RP} \subseteq \mathsf{NP}$ always. For the other direction it is enough to put SAT in RP. A BPP algorithm for SAT may say "yes"
wrongly, so do not trust its "yes": use it to *build* a satisfying assignment one variable at a time (self-reducibility), and accept only
if the assignment you built really satisfies the formula.
:::

:::solution
$\mathsf{RP} \subseteq \mathsf{NP}$ holds unconditionally (an accepting random string is a certificate). For the converse, since SAT is
NP-complete and RP is closed under polynomial-time reductions, it suffices to show $\mathsf{SAT} \in \mathsf{RP}$.

Let $B$ be a BPP algorithm for SAT, amplified so that on formulas of size at most $s$ its error is at most $2^{-s}$ (polynomially many
repetitions, by Chernoff). On input $\phi(x_1, \ldots, x_n)$ of size $s$:

1. For $i = 1, \ldots, n$: ask $B$ whether $\phi[x_1 = a_1, \ldots, x_{i-1} = a_{i-1}, x_i = 1]$ is satisfiable. If yes, set $a_i = 1$,
   otherwise $a_i = 0$. (Substituting constants does not increase the size.)
2. Accept iff $\phi(a_1, \ldots, a_n) = 1$, checked directly.

*No false acceptances.* If $\phi$ is unsatisfiable, no assignment satisfies it, so step 2 rejects with certainty.

*YES instances.* If $\phi$ is satisfiable and all $n$ answers of $B$ are correct, the invariant "the current partial assignment
extends to a satisfying one" holds after every step (if setting $x_i = 1$ keeps it extendable, $B$ says yes; otherwise setting
$x_i = 0$ must keep it extendable), so the final assignment satisfies $\phi$. By the union bound, all answers are correct with
probability at least $1 - n 2^{-s} \ge 1/2$.

So SAT is in RP, and $\mathsf{NP} = \mathsf{RP}$. The key move, using the unreliable oracle only to *search* and then checking the
result, converts two-sided error into one-sided error, and it works for any self-reducible problem.
:::
:::

:::summary
- A **probabilistic TM** reads random bits; RP and coRP have one-sided error, BPP bounded two-sided error, ZPP zero error in expected polynomial time ($\mathsf{ZPP} = \mathsf{RP} \cap \mathsf{coRP}$), and PP unbounded error.
- **Amplification**: repetition for one-sided error; majority vote with a Chernoff/Hoeffding bound, $O(\log(1/\delta)/\varepsilon^2)$ runs, for two-sided error.
- **Schwartz-Zippel**: a nonzero degree-$d$ polynomial vanishes at a random point of $S^n$ with probability at most $d/|S|$, putting PIT in coRP and giving algebraic tests for matrix products and perfect matchings.
- **Adleman**: $\mathsf{BPP} \subseteq \mathsf{P/poly}$ via one good random string per length. **Sipser-Gács-Lautemann**: $\mathsf{BPP} \subseteq \Sigma_2^p \cap \Pi_2^p$ via covering the cube with a few shifts.
- **Hardness versus randomness**: exponential circuit lower bounds for E imply $\mathsf{BPP} = \mathsf{P}$ (Impagliazzo-Wigderson), and derandomising PIT implies new circuit lower bounds (Kabanets-Impagliazzo). The conjecture is $\mathsf{BPP} = \mathsf{P}$.
:::
