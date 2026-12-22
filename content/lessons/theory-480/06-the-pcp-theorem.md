---
title: "The PCP theorem"
minutes: 170
objectives:
  - "Define probabilistically checkable proofs and the classes $\\mathsf{PCP}[r(n), q(n)]$, and state the PCP theorem"
  - "Prove that the PCP theorem is equivalent to the NP-hardness of a gap version of constraint satisfaction"
  - "Prove the soundness of the Blum-Luby-Rubinfeld linearity test with Fourier analysis over $\\mathbb{F}_2^n$"
  - "Build and analyse the exponential-size Hadamard PCP for NP, and outline how the full theorem is proved"
  - "Derive hardness-of-approximation results (MAX-3SAT, CLIQUE) and explain the Unique Games Conjecture"
---

A referee receives a 300-page proof of a famous conjecture. Checking every line will take a year. Is there a way to write proofs so
that the referee can read just **three randomly chosen bits** of the proof and, if it is wrong anywhere, catch it with probability at
least $1/2$? It sounds absurd: a single false step on page 217 should be invisible to someone who reads three bits. Yet the **PCP
theorem**, one of the deepest results of theoretical computer science, says exactly this: every NP statement has a proof format,
only polynomially longer than the usual certificate, in which a verifier using $O(\log n)$ random bits and reading $O(1)$ bits of the
proof can detect any error with constant probability. Its most important consequence has nothing to do with referees: it shows that for
many optimisation problems, even finding an **approximately** optimal solution is NP-hard.

## Probabilistically checkable proofs

:::definition PCP verifier
A **$(r(n), q(n))$-PCP verifier** for a language $L$ is a probabilistic polynomial-time machine $V$ that, on input $x$ of length $n$ and
with **random access** to a proof string $\pi$, uses at most $r(n)$ random bits, reads at most $q(n)$ positions of $\pi$ (chosen from $x$
and the random bits, non-adaptively), and satisfies

* **Completeness:** if $x \in L$, some proof $\pi$ makes $V$ accept with probability 1.
* **Soundness:** if $x \notin L$, then for **every** $\pi$, $V$ accepts with probability at most $1/2$.

$\mathsf{PCP}[r(n), q(n)]$ is the class of languages with such verifiers.
:::

The proof length is implicitly bounded by $q(n) 2^{r(n)}$, the number of positions $V$ could ever read. Some sanity checks:

* $\mathsf{PCP}[0, \mathrm{poly}(n)] = \mathsf{NP}$: with no randomness, $V$ reads a polynomial-size proof deterministically.
* $\mathsf{PCP}[\mathrm{poly}(n), 0] = \mathsf{coRP}$: no proof at all, one-sided randomness.
* $\mathsf{PCP}[r(n), q(n)] \subseteq \mathsf{NTIME}(2^{O(r(n))} q(n))$: guess the at most $q 2^r$ relevant bits of $\pi$, then run $V$ on all
  $2^{r}$ random strings and accept iff all accept (exercise 4). In particular $\mathsf{PCP}[O(\log n), O(1)] \subseteq \mathsf{NP}$.

:::theorem The PCP theorem (Arora and Safra; Arora, Lund, Motwani, Sudan and Szegedy, 1992)
$$
\mathsf{NP} = \mathsf{PCP}[O(\log n), O(1)].
$$
:::

The interesting inclusion is $\mathsf{NP} \subseteq \mathsf{PCP}[O(\log n), O(1)]$: every NP language has proofs of polynomial length that can be
checked by reading a **constant** number of bits. Håstad (2001) later showed that 3 bits suffice, with soundness $1/2 + \varepsilon$ and
completeness $1 - \varepsilon$, and with the verifier's test being a single linear equation mod 2 on the three bits. The proof is
robust in a strong sense: a wrong NP statement has no "proof" that survives local inspection; errors are spread everywhere.

## PCPs are hardness of approximation

The PCP theorem has an equivalent combinatorial form. A **$q$-CSP** instance (constraint satisfaction problem) is a set of $n$ Boolean
variables and $m$ constraints, each a Boolean function of at most $q$ of the variables. $\mathrm{val}(\phi)$ is the largest fraction of
constraints satisfied by any assignment. For $\rho < 1$, $\mathrm{GAP}\text{-}q\mathrm{CSP}_\rho$ is the **promise problem** of distinguishing
$\mathrm{val}(\phi) = 1$ from $\mathrm{val}(\phi) < \rho$.

:::theorem PCP theorem, gap form
There are constants $q$ and $\rho < 1$ such that $\mathrm{GAP}\text{-}q\mathrm{CSP}_\rho$ is NP-hard. Equivalently, there is a polynomial-time
reduction $f$ from 3SAT to $q$-CSP with: $\phi$ satisfiable $\Rightarrow \mathrm{val}(f(\phi)) = 1$; $\phi$ unsatisfiable $\Rightarrow \mathrm{val}(f(\phi)) < \rho$.
:::

:::proof
(PCP $\Rightarrow$ gap.) Let 3SAT have a verifier using $r = c \log n$ random bits and $q$ queries. Given a formula $\phi$, introduce one
variable for each of the $\le q 2^r = \mathrm{poly}(n)$ proof positions, and for each random string $\rho' \in \{0,1\}^r$ one constraint
$C_{\rho'}$ on the $q$ positions $V$ reads with that randomness, true exactly when $V$ accepts. This is computable in polynomial time
($n^c$ random strings, each simulated in polynomial time). If $\phi$ is satisfiable, the correct proof satisfies every constraint. If
not, every assignment (= proof) satisfies at most half of the constraints, since $V$ accepts with probability at most $1/2$. So
$\mathrm{val} \le 1/2 < \rho$ for $\rho = 3/4$ (any $\rho > 1/2$ works).

(Gap $\Rightarrow$ PCP.) Given $L \in \mathsf{NP}$, reduce to 3SAT and then to a $q$-CSP instance $\psi$ with $m$ constraints. The proof is an
assignment to $\psi$'s variables. The verifier picks a random constraint ($\log m = O(\log n)$ random bits), reads its $q$ variables, and
accepts iff it is satisfied. YES instances: accept with probability 1. NO instances: accept with probability $\mathrm{val}(\psi) < \rho$; repeating
a constant number $k$ of times with $\rho^k \le 1/2$ gives soundness $1/2$ with $kq$ queries and $O(k \log n)$ random bits. $\blacksquare$
:::

So the PCP theorem says: it is NP-hard to tell a fully satisfiable CSP from one where at most a $\rho$ fraction of constraints can be
satisfied. That is a **hardness of approximation** result. Every $q$-CSP constraint can be written as a small 3CNF (with auxiliary
variables), so the gap transfers to MAX-3SAT: there is $\varepsilon > 0$ such that, unless $\mathsf{P} = \mathsf{NP}$, no polynomial-time algorithm
can find an assignment satisfying a $(1 - \varepsilon)$ fraction of clauses of a satisfiable 3CNF, or more precisely approximate
MAX-3SAT within ratio $1 - \varepsilon$.

How good is "good enough"? A **random** assignment satisfies each clause with three distinct variables with probability $7/8$, so in
expectation $7/8$ of all clauses; by the method of conditional expectations this is deterministic. Håstad's 3-bit PCP shows this is
**optimal**: for every $\varepsilon > 0$, approximating MAX-3SAT within $7/8 + \varepsilon$ is NP-hard.

```python run
import random
rng = random.Random(0)
n, m = 60, 600
clauses = [tuple(rng.choice([1, -1]) * v for v in rng.sample(range(1, n + 1), 3)) for _ in range(m)]

def frac_sat(assign):
    return sum(any((assign[abs(l)] == 1) == (l > 0) for l in c) for c in clauses) / m

samples = [frac_sat({v: rng.randint(0, 1) for v in range(1, n + 1)}) for _ in range(300)]
print(f"random assignments: mean {sum(samples)/len(samples):.4f} (theory 7/8 = {7/8:.4f})")

# method of conditional expectations: fix variables one by one, never letting the expectation drop
def expected(partial):
    total = 0.0
    for c in clauses:
        free, sat = 0, False
        for l in c:
            v = abs(l)
            if v in partial:
                sat |= (partial[v] == 1) == (l > 0)
            else:
                free += 1
        total += 1.0 if sat else 1 - 0.5 ** free
    return total / m

partial = {}
for v in range(1, n + 1):
    partial[v] = max((0, 1), key=lambda b: expected({**partial, v: b}))
print(f"conditional expectations, deterministic: {frac_sat(partial):.4f} (guaranteed >= 7/8)")
```

:::warning Approximation versus exact solution
"Approximating within $7/8 + \varepsilon$ is NP-hard" means: a polynomial-time algorithm that, on **every** instance, returns an assignment
within that factor of optimal would give $\mathsf{P} = \mathsf{NP}$. It says nothing about typical or random instances (random 3SAT instances
like the one above are satisfiable to about $7/8$ plus a little by simple local search), and nothing about exponential-time algorithms.
:::

## Linearity testing

The first building block of PCPs is a test that a huge table, $f : \mathbb{F}_2^n \to \mathbb{F}_2$, is (close to) a **linear** function
$\chi_a(x) = a \cdot x = \sum_i a_i x_i \bmod 2$, using a constant number of queries. The truth table of $\chi_a$, listed over all
$x \in \mathbb{F}_2^n$, is the **Hadamard encoding** of $a \in \mathbb{F}_2^n$: a codeword of length $2^n$ in which any two distinct codewords
differ in exactly half the positions.

:::definition BLR test (Blum, Luby and Rubinfeld, 1990)
Pick $x, y \in \mathbb{F}_2^n$ uniformly at random; query $f(x)$, $f(y)$, $f(x + y)$; accept iff $f(x) + f(y) = f(x + y)$.
:::

Linear functions always pass. Say $f$ is **$\delta$-close** to $g$ if they differ on at most a $\delta$ fraction of inputs.

:::theorem BLR soundness
If $f$ passes the BLR test with probability at least $1 - \delta$, then $f$ is $\delta$-close to some linear function.
:::

:::proof
Use **Fourier analysis over $\mathbb{F}_2^n$**. Switch to $\pm 1$ values: $F(x) = (-1)^{f(x)}$ and $\chi_S(x) = (-1)^{\sum_{i \in S} x_i}$ for
$S \subseteq [n]$. The $2^n$ characters $\chi_S$ are orthonormal under $\langle G, H \rangle = \mathbb{E}_x[G(x) H(x)]$, so
$F = \sum_S \hat F(S) \chi_S$ with $\hat F(S) = \langle F, \chi_S \rangle$, and **Parseval** gives $\sum_S \hat F(S)^2 = \mathbb{E}[F^2] = 1$.

The test accepts iff $F(x) F(y) F(x+y) = 1$, so
$$
\Pr[\text{accept}] = \tfrac12 + \tfrac12\, \mathbb{E}_{x,y}[F(x) F(y) F(x+y)].
$$
Expand all three factors and use $\chi_S(x+y) = \chi_S(x)\chi_S(y)$:
$$
\mathbb{E}_{x,y}[F(x)F(y)F(x+y)] = \sum_{S,T,U} \hat F(S)\hat F(T)\hat F(U)\, \mathbb{E}_x[\chi_S(x)\chi_U(x)]\, \mathbb{E}_y[\chi_T(y)\chi_U(y)] = \sum_S \hat F(S)^3,
$$
since the expectations are 1 when $S = U = T$ and 0 otherwise. Now $\sum_S \hat F(S)^3 \le \max_S \hat F(S) \cdot \sum_S \hat F(S)^2 = \max_S \hat F(S)$.
So $1 - \delta \le \frac12 + \frac12 \max_S \hat F(S)$, i.e. some $S$ has $\hat F(S) \ge 1 - 2\delta$. Finally
$\hat F(S) = \Pr[f = \chi_S] - \Pr[f \ne \chi_S] = 1 - 2 \Pr[f \ne \chi_S]$, so $\Pr_x[f(x) \ne \chi_S(x)] \le \delta$. $\blacksquare$
:::

Fourier analysis turns a probability about triples into a sum over coefficients, and Parseval caps that sum. You can check the formula
$\Pr[\text{accept}] = \frac12 + \frac12 \sum_S \hat F(S)^3$ numerically with a fast Walsh-Hadamard transform, on linear functions with a
fraction $\delta$ of their table corrupted:

```python run
import numpy as np
rng = np.random.default_rng(1)

def walsh_hadamard(F):
    """Fourier coefficients of F: {0,1}^n -> {+1,-1}, given as an array of length 2^n."""
    a = F.astype(float).copy()
    h = 1
    while h < len(a):
        for i in range(0, len(a), 2 * h):
            x, y = a[i:i + h].copy(), a[i + h:i + 2 * h].copy()
            a[i:i + h], a[i + h:i + 2 * h] = x + y, x - y
        h *= 2
    return a / len(a)

n = 10
N = 2 ** n
xs = np.arange(N)
a = 0b1011001101
lin = np.array([bin(a & x).count("1") % 2 for x in xs])          # the linear function chi_a
for delta in [0.0, 0.05, 0.1, 0.2, 0.3]:
    f = lin.copy()
    flip = rng.choice(N, size=int(delta * N), replace=False)
    f[flip] ^= 1
    F = 1 - 2 * f
    coeffs = walsh_hadamard(F)
    formula = 0.5 + 0.5 * np.sum(coeffs ** 3)
    x, y = rng.integers(0, N, 20000), rng.integers(0, N, 20000)
    empirical = np.mean((f[x] ^ f[y]) == f[x ^ y])
    print(f"corrupted {delta:4.2f}: accept {empirical:.3f} (Fourier formula {formula:.3f}); "
          f"largest coefficient {coeffs.max():.2f} = 1 - 2*{delta}")
```

The test also comes with **local decoding**: if $f$ is $\delta$-close to $\chi_a$ with $\delta < 1/4$, then for any $x$, the value
$f(x + r) + f(r)$ for random $r$ equals $\chi_a(x)$ with probability at least $1 - 2\delta$, because both queried points are uniformly
distributed and each is wrong with probability at most $\delta$. So even a corrupted Hadamard codeword can be read correctly at any point,
with two queries. This is **self-correction**.

## An exponential-size PCP for NP

Linearity testing already gives a striking result: $\mathsf{NP} \subseteq \mathsf{PCP}[\mathrm{poly}(n), O(1)]$. The proof format is wasteful
(exponentially long), but the verifier reads only a constant number of bits. Use the NP-complete problem **QUADEQ**: given $m$ quadratic
equations over $\mathbb{F}_2$, $\sum_{i,j} A^{(k)}_{ij} u_i u_j = b_k$ for $k = 1, \ldots, m$, is there a solution $u \in \mathbb{F}_2^n$?
(Every 3SAT instance becomes such a system with auxiliary variables.)

Write $u \otimes u \in \mathbb{F}_2^{n^2}$ for the vector of all products $u_i u_j$. Each equation is **linear** in $u \otimes u$:
$\langle A^{(k)}, u \otimes u \rangle = b_k$. The proof consists of two tables:

$$
f = \text{Hadamard}(u) \;\;(\text{length } 2^n), \qquad g = \text{Hadamard}(u \otimes u) \;\;(\text{length } 2^{n^2}).
$$

The verifier runs three tests, each with self-correction (every query to $f$ or $g$ at a point $z$ is made as $f(z + s) + f(s)$ for
fresh random $s$):

1. **Linearity.** BLR on $f$ and on $g$. If either is far from linear, reject with constant probability. Otherwise $f \approx \chi_a$ and
   $g \approx \chi_B$ for some $a \in \mathbb{F}_2^n$, $B \in \mathbb{F}_2^{n^2}$.
2. **Tensor consistency.** Pick random $r, r'$; check $f(r) f(r') = g(r \otimes r')$. If $B = a \otimes a$ this always holds, since
   $(a \cdot r)(a \cdot r') = \langle a \otimes a, r \otimes r' \rangle$. If $B \ne a \otimes a$, write both as $n \times n$ matrices; then
   $r^{\mathsf T} (a a^{\mathsf T}) r' \ne r^{\mathsf T} B r'$ with probability at least $1/4$ (a nonzero matrix $M$ has $r^{\mathsf T} M \ne 0$ with
   probability at least $1/2$, and then $r^{\mathsf T} M r' \ne 0$ with probability $1/2$).
3. **Satisfiability.** Pick a random subset $Z$ of the equations and check the single linear equation
   $g\big(\sum_{k \in Z} A^{(k)}\big) = \sum_{k \in Z} b_k$. If $a$ violates some equation $k_0$, then including or excluding $k_0$ flips the
   truth of the summed equation, so a random subset catches it with probability $1/2$.

Each test uses $O(1)$ queries and $O(n^2 + m)$ random bits. If the system is unsatisfiable, then for every proof either some table is far
from linear, or the decoded $a$, $B$ are inconsistent, or $a$ violates an equation, and in each case some test rejects with constant
probability.

```python run
import random

def to_int(bits):
    v = 0
    for b in bits:
        v = (v << 1) | b
    return v

def to_bits(v, n):
    return [(v >> (n - 1 - i)) & 1 for i in range(n)]

def hadamard(u):
    return [sum(a * b for a, b in zip(u, to_bits(x, len(u)))) % 2 for x in range(2 ** len(u))]

def tensor(u, w):
    return [a * b for a in u for b in w]

def verifier(f, g, n, A, b, rng):
    N, M = n, n * n
    for table, k in ((f, N), (g, M)):                                    # 1. linearity
        x, y = rng.randrange(2 ** k), rng.randrange(2 ** k)
        if table[x] ^ table[y] != table[x ^ y]:
            return False
    r, r2 = rng.randrange(2 ** N), rng.randrange(2 ** N)                 # 2. tensor consistency
    s1, s2, s3 = rng.randrange(2 ** N), rng.randrange(2 ** N), rng.randrange(2 ** M)
    fr, fr2 = f[r ^ s1] ^ f[s1], f[r2 ^ s2] ^ f[s2]                       #    (self-corrected reads)
    if fr * fr2 != g[to_int(tensor(to_bits(r, N), to_bits(r2, N))) ^ s3] ^ g[s3]:
        return False
    comb, rhs = [0] * M, 0                                               # 3. random combination of equations
    for Ak, bk in zip(A, b):
        if rng.random() < 0.5:
            comb, rhs = [c ^ a for c, a in zip(comb, Ak)], rhs ^ bk
    s4 = rng.randrange(2 ** M)
    return g[to_int(comb) ^ s4] ^ g[s4] == rhs

rng = random.Random(0)
n, u = 3, [1, 0, 1]
A = [[rng.randint(0, 1) for _ in range(n * n)] for _ in range(4)]
b = [sum(a * c for a, c in zip(Ak, tensor(u, u))) % 2 for Ak in A]      # equations that u satisfies

def rate(f, g, trials=3000):
    return sum(verifier(f, g, n, A, b, rng) for _ in range(trials)) / trials

print("honest proof for the solution u:      ", rate(hadamard(u), hadamard(tensor(u, u))))
wrong = [1, 1, 0]
print("valid-looking proof for a non-solution:", rate(hadamard(wrong), hadamard(tensor(wrong, wrong))))
print("g is linear but not a tensor:          ", rate(hadamard(u), hadamard([rng.randint(0, 1) for _ in range(9)])))
print("both tables random garbage:            ", rate([rng.randint(0, 1) for _ in range(8)], [rng.randint(0, 1) for _ in range(512)]))
```

Every cheating proof is rejected with constant probability per run, so a constant number of runs drives soundness below $1/2$.

## From exponential to polynomial: how the PCP theorem is proved

The Hadamard PCP uses $\mathrm{poly}(n)$ random bits because the codeword has length $2^{n^2}$. The full theorem needs proofs of
polynomial length, which means **codes with better rate** that still allow local testing and decoding. Two routes are known.

* **The algebraic route** (Arora-Safra, ALMSS, 1992). Replace the Hadamard code (degree-1 polynomials over $\mathbb{F}_2$) by **low-degree
  polynomials** over larger fields (Reed-Muller codes), which have polynomial length and are locally testable by restricting to random
  lines (the **low-degree test**). Sum-check from lesson 5 reappears to verify the arithmetised formula. The resulting verifier reads
  $\mathrm{polylog}(n)$ bits; **proof composition** then recursively replaces the verifier's check by a smaller PCP, until the number of
  queries is constant, with the Hadamard PCP as the innermost layer.
* **The combinatorial route** (Dinur, 2007). View a $2$-CSP as a **constraint graph** whose edges are constraints. Start from the trivial
  gap $1/m$ (an unsatisfiable instance has at least one violated constraint) and **amplify** it: make the graph an expander, then replace
  each vertex's value by its opinion about all vertices within distance $t$ (graph **powering**), which multiplies the unsatisfied fraction
  by about $t$ at the cost of a larger alphabet. Then **reduce the alphabet** back to constant size by composing with a constant-size PCP
  (such as the Hadamard one). Each round doubles the gap and keeps the size linear, so $O(\log m)$ rounds take the gap from $1/m$ to a
  constant with only polynomial blow-up.

Both routes are long; the textbook of Arora and Barak gives Dinur's proof in full in about thirty pages.

## Hardness of approximation

The PCP theorem is the starting point for a whole map of approximation thresholds.

:::example Clique cannot be approximated within factor 2
**Problem.** Show that, unless $\mathsf{P} = \mathsf{NP}$, no polynomial-time algorithm approximates the maximum clique within a factor 2.

**Plan.** The **FGLSS reduction** (Feige, Goldwasser, Lovász, Safra and Szegedy, 1991): turn a PCP verifier into a graph whose cliques are
consistent sets of accepting views.

**Solution.**

1. Take a PCP verifier for 3SAT with $r = O(\log n)$ random bits, $q = O(1)$ queries, completeness 1, soundness $1/2$.
2. Vertices: pairs $(\rho, a)$ where $\rho \in \{0,1\}^r$ and $a \in \{0,1\}^q$ is an answer pattern on which $V$ **accepts** with randomness
   $\rho$. There are at most $2^{r + q} = \mathrm{poly}(n)$ vertices.
3. Edges: join $(\rho, a)$ and $(\rho', a')$ if $\rho \ne \rho'$ and the two views are **consistent** (any position queried by both gets the
   same bit).
4. A proof $\pi$ gives a clique: one vertex for each $\rho$ on which $V^\pi$ accepts. Conversely, a clique has at most one vertex per $\rho$,
   its views are consistent, so they extend to a proof $\pi$ that is accepted on all those $\rho$. So the maximum clique size is exactly
   $2^r \cdot \max_\pi \Pr[V^\pi \text{ accepts}]$.
5. Satisfiable $\phi$: clique number $2^r$. Unsatisfiable $\phi$: at most $2^r / 2$. An algorithm approximating clique within a factor 2
   would tell the two apart, deciding 3SAT.

**Check.** The construction is polynomial because $r = O(\log n)$: this is where the logarithmic randomness of the PCP theorem is
essential. Repeating the verifier $k$ times gives soundness $2^{-k}$ and gap $2^k$; with randomness-efficient repetition (walks on
expanders) one gets hardness within $n^{\varepsilon}$, and Håstad and Zuckerman pushed it to $n^{1 - \varepsilon}$, essentially the trivial
bound.
:::

| Problem | Best polynomial-time approximation | NP-hard to approximate within |
|---|---|---|
| MAX-3SAT | $7/8$ (random assignment) | $7/8 + \varepsilon$ (Håstad) |
| MAX-3LIN mod 2 | $1/2$ | $1/2 + \varepsilon$ (Håstad) |
| CLIQUE | $n/\mathrm{polylog}(n)$ | $n^{1 - \varepsilon}$ (Håstad, Zuckerman) |
| SET COVER | $\ln n$ (greedy) | $(1 - \varepsilon) \ln n$ (Feige; Dinur and Steurer) |
| VERTEX COVER | 2 | $\sqrt 2 - \varepsilon$ (Khot, Minzer, Safra); $2 - \varepsilon$ under UGC |
| MAX-CUT | $0.878$ (Goemans-Williamson) | $16/17 + \varepsilon$; $0.878 + \varepsilon$ under UGC |

The last two rows mention the **Unique Games Conjecture** (Khot, 2002): for every $\varepsilon > 0$ there is an alphabet size $k$ such that,
for 2-variable constraints that are **permutations** (each value of one variable allows exactly one value of the other), it is NP-hard to
tell instances with value $\ge 1 - \varepsilon$ from instances with value $\le \varepsilon$. If true, it pins down the exact approximation
threshold of many problems, often matching a semidefinite-programming algorithm, as for MAX-CUT (Khot, Kindler, Mossel and O'Donnell). The
2-to-2 Games Theorem (Khot, Minzer and Safra, 2018) proved a weaker version and gave the $\sqrt 2$ bound for vertex cover. Whether UGC holds is
one of the central open questions of the area.

:::example A BLR calculation
**Problem.** Let $f = \mathrm{MAJ}_3 : \mathbb{F}_2^3 \to \mathbb{F}_2$. Compute the exact BLR acceptance probability and the distance from $f$ to
the nearest linear function, and check the theorem.

**Plan.** Compute the Fourier coefficients of $F = (-1)^f$ and use $\Pr[\text{accept}] = \frac12 + \frac12 \sum_S \hat F(S)^3$.

**Solution.**

1. $F(x) = -1$ when at least two bits are 1. As a polynomial in $y_i = (-1)^{x_i}$, majority is
   $\frac12 (y_1 + y_2 + y_3) - \frac12 y_1 y_2 y_3$, so $\hat F(\{i\}) = \frac12$ for each $i$, $\hat F(\{1,2,3\}) = -\frac12$, others 0. Parseval:
   $3 \cdot \frac14 + \frac14 = 1$. ✓
2. $\sum_S \hat F(S)^3 = 3 \cdot \frac18 - \frac18 = \frac14$, so $\Pr[\text{accept}] = \frac12 + \frac18 = \frac58$.
3. The largest coefficient is $\frac12$, at $\chi_{\{i\}}(x) = x_i$, so the distance from $f$ to the dictator $x_i$ is $(1 - \frac12)/2 = \frac14$.

**Check.** The theorem says: acceptance $1 - \delta = 5/8$, so $\delta = 3/8$, and $f$ must be $3/8$-close to a linear function. It is
$1/4$-close, consistent. Indeed majority differs from $x_1$ exactly on $011$ and $100$: 2 of 8 points.
:::

:::warning Common mistakes
1. **Thinking the PCP verifier reads a constant number of bits of the usual certificate.** It reads a constant number of bits of a
   specially **encoded** proof, polynomially longer, in which errors are spread out.
2. **Forgetting that soundness is against every proof.** A PCP verifier must reject *all* strings for a false statement, including ones
   that are wrong in a single position of a correct-looking proof.
3. **Confusing the two inclusions.** $\mathsf{PCP}[O(\log n), O(1)] \subseteq \mathsf{NP}$ is easy; the theorem is the other direction.
4. **Reading "NP-hard to approximate" as "hard on typical instances".** It is a worst-case statement.
5. **Getting the BLR conclusion backwards.** Passing with probability $1 - \delta$ implies $\delta$-closeness; being close to linear
   implies passing with probability at least $1 - 3\delta$ (union bound over the three queries), not $1 - \delta$.
6. **Treating the Unique Games Conjecture as a theorem.** Results "under UGC" are conditional.
:::

:::quiz Quick check
- q: 'Which inclusion is the easy direction of the PCP theorem?'
  options: ['$\mathsf{PCP}[O(\log n), O(1)] \subseteq \mathsf{NP}$', '$\mathsf{NP} \subseteq \mathsf{PCP}[O(\log n), O(1)]$', '$\mathsf{NP} \subseteq \mathsf{PCP}[\mathrm{poly}(n), O(1)]$', 'Both directions are equally hard']
  answer: A
  solution: |
    1. With $O(\log n)$ random bits there are polynomially many random strings and polynomially many relevant proof positions; an NP machine guesses those bits and checks all random strings: **A**.
    2. B is the deep direction; C is the Hadamard PCP, which needs linearity testing but is much easier than B.
- q: 'A function $f$ passes the BLR test with probability $0.9$. What follows?'
  options: ['$f$ agrees with some linear function on at least $90\%$ of inputs', '$f$ is linear', '$f$ agrees with some linear function on at least $80\%$ of inputs, but not necessarily $90\%$', 'Nothing']
  answer: A
  solution: |
    1. $1 - \delta = 0.9$ gives $\delta = 0.1$; the theorem says $f$ is $0.1$-close to a linear function, i.e. agrees on at least $90\%$: **A**.
    2. B is too strong (corrupted linear functions also pass with high probability). C is a weaker true statement, but the theorem gives the stronger one, so "not necessarily 90%" is wrong.
- q: 'In the FGLSS reduction, why must the PCP use only $O(\log n)$ random bits?'
  options: ['The graph has a vertex for each random string and accepting view, so $2^r$ must be polynomial', 'To keep soundness at $1/2$', 'Because cliques are hard to find', 'To make the queries non-adaptive']
  answer: A
  solution: |
    1. The vertex set has size up to $2^{r+q}$; the reduction must run in polynomial time, so $r = O(\log n)$ and $q = O(1)$ (or $O(\log n)$): **A**.
    2. B, C and D are not the reason the randomness must be small.
- q: 'Which statements are proved theorems (not conditional on conjectures)? Select all that apply.'
  type: multi
  options: ['Approximating MAX-3SAT within $7/8 + \varepsilon$ is NP-hard', 'Approximating MAX-CUT within $0.879$ is NP-hard', 'A random assignment satisfies $7/8$ of the clauses of a 3CNF in expectation', 'There is a 3-query PCP for NP with soundness close to $1/2$']
  answer: [A, C, D]
  solution: |
    1. A and D are Håstad's results; C is linearity of expectation (each clause with three distinct variables fails with probability $1/8$).
    2. B is only known under the Unique Games Conjecture; unconditionally, the known NP-hardness threshold for MAX-CUT is $16/17$.
    3. So **A, C, D**.
:::

## Exercises

:::exercise [easy] Fourier coefficients
Write `fourier(f, n)` taking a function `f` on integers $0 \ldots 2^n - 1$ (bit $i$ of the integer is $x_i$) with values in $\{0, 1\}$, and
returning the list of $2^n$ Fourier coefficients $\hat F(S) = \mathbb{E}_x[(-1)^{f(x)} (-1)^{|S \cap x|}]$, where the subset $S$ is also
encoded as an integer and $|S \cap x|$ is the number of 1 bits of `S & x`.

```python starter
def fourier(f, n):
    pass
```

```python tests
import random
for n in range(1, 7):
    for a in range(2 ** n):
        co = fourier(lambda x: bin(a & x).count("1") % 2, n)
        assert abs(co[a] - 1) < 1e-12 and all(abs(c) < 1e-12 for s, c in enumerate(co) if s != a), "a character has one coefficient"
rng = random.Random(0)
for n in range(1, 7):
    table = [rng.randint(0, 1) for _ in range(2 ** n)]
    co = fourier(table.__getitem__, n)
    assert abs(sum(c * c for c in co) - 1) < 1e-9, "Parseval"
maj = fourier(lambda x: 1 if bin(x).count("1") >= 2 else 0, 3)
assert [round(c, 6) for c in maj] == [0, 0.5, 0.5, 0, 0.5, 0, 0, -0.5]
```

:::solution
```python
def fourier(f, n):
    N = 2 ** n
    out = []
    for S in range(N):
        total = 0
        for x in range(N):
            total += (-1) ** (f(x) + bin(S & x).count("1"))
        out.append(total / N)
    return out
```
This is the definition evaluated directly, $O(4^n)$ work; the fast Walsh-Hadamard transform in the lesson does the same in $O(n 2^n)$.
The tests check the two facts the BLR proof relies on: characters are orthonormal (a character's only nonzero coefficient is at its own
index) and Parseval ($\sum \hat F^2 = 1$). The majority test reproduces the worked example, with the subset $\{1,2,3\}$ at index 7.
:::
:::

:::exercise [easy] What the theorem gives
(a) Using the gap form of the PCP theorem with $q$ and $\rho$, explain why there is a constant $\varepsilon > 0$ such that approximating
MAX-3SAT within $1 - \varepsilon$ is NP-hard. You may use that every Boolean function of $q$ variables can be written as a 3CNF with at most
$c_q$ clauses using auxiliary variables. (b) Why does the random assignment not contradict this?

:::solution
(a) Reduce 3SAT to $q$-CSP with the gap: satisfiable instances have value 1, unsatisfiable ones value $< \rho$. Replace each constraint by
its 3CNF of at most $c_q$ clauses (pad to exactly $c_q$ with repeated clauses). Satisfiable: all clauses satisfiable. Unsatisfiable: in
any assignment at least a $1 - \rho$ fraction of constraints is violated, and each violated constraint has at least one false clause, so at
least a $(1 - \rho)/c_q$ fraction of clauses is false. With $\varepsilon = (1 - \rho)/c_q$, an approximation within $1 - \varepsilon$ would
distinguish the cases and decide 3SAT.

(b) The random assignment achieves $7/8$, and $1 - \varepsilon$ is (much) larger than $7/8$ for the $\varepsilon$ obtained this way. There
is no contradiction: the theorem says getting *close to 1* is hard; Håstad sharpened it to say that anything above $7/8$ is hard.
:::
:::

:::exercise [medium] BLR, exactly
Write `blr_accept(f, n)`: the exact probability that the BLR test accepts the table `f` (a list of $2^n$ bits indexed by integers, with
addition being XOR), by enumerating all pairs $(x, y)$. Then write `blr_by_fourier(f, n)` computing $\frac12 + \frac12 \sum_S \hat F(S)^3$, and
check they agree.

```python starter
def blr_accept(f, n):
    pass

def blr_by_fourier(f, n):
    pass
```

```python tests
import random
rng = random.Random(3)
for n in range(1, 7):
    for t in range(5):
        f = [rng.randint(0, 1) for _ in range(2 ** n)]
        a, b = blr_accept(f, n), blr_by_fourier(f, n)
        assert abs(a - b) < 1e-9, (a, b)
lin = [bin(5 & x).count("1") % 2 for x in range(16)]
assert blr_accept(lin, 4) == 1
maj = [1 if bin(x).count("1") >= 2 else 0 for x in range(8)]
assert abs(blr_accept(maj, 3) - 5 / 8) < 1e-12
```

:::hint
For `blr_by_fourier`, compute each $\hat F(S)$ as in the previous exercise (with `f[x]` instead of `f(x)`), cube, sum, then apply the
formula.
:::

:::solution
```python
def blr_accept(f, n):
    N = 2 ** n
    ok = sum(1 for x in range(N) for y in range(N) if f[x] ^ f[y] == f[x ^ y])
    return ok / (N * N)

def blr_by_fourier(f, n):
    N = 2 ** n
    total = 0.0
    for S in range(N):
        c = sum((-1) ** (f[x] + bin(S & x).count("1")) for x in range(N)) / N
        total += c ** 3
    return 0.5 + 0.5 * total
```
Agreement on random tables confirms the identity $\mathbb{E}[F(x)F(y)F(x+y)] = \sum_S \hat F(S)^3$, the heart of the soundness proof. A linear
table passes with probability 1; majority passes with probability $5/8$, as in the worked example.
:::
:::

:::exercise [medium] PCP with logarithmic randomness is in NP
Prove that $\mathsf{PCP}[O(\log n), O(1)] \subseteq \mathsf{NP}$, and more generally $\mathsf{PCP}[r(n), q(n)] \subseteq \mathsf{NTIME}(2^{O(r(n))} q(n) \cdot \mathrm{poly}(n))$.

:::solution
Let $V$ use $r(n)$ random bits and $q(n)$ queries. For each random string $\rho \in \{0,1\}^{r}$, the positions $V$ reads are determined
by $x$ and $\rho$ (non-adaptive queries), so the set $P$ of positions ever read has size at most $q 2^r$. An NP machine:

1. Computes $P$ by simulating $V$'s query generation for every $\rho$ (time $2^r \cdot \mathrm{poly}(n)$).
2. Guesses a bit $\pi_i$ for each $i \in P$ (at most $q 2^r$ guesses).
3. For every $\rho$, runs $V$ with randomness $\rho$ on the guessed bits; accepts iff $V$ accepts for **all** $\rho$.

If $x \in L$, the correct proof makes $V$ accept on every $\rho$ (completeness 1), so a guess succeeds. If $x \notin L$, every proof is
rejected on at least half of the $\rho$, so every guess fails. Running time $2^{O(r)} q \cdot \mathrm{poly}(n)$, which is polynomial when
$r = O(\log n)$ and $q = O(1)$. (Note that completeness 1 matters here; with imperfect completeness, accept iff the fraction of accepting
$\rho$ exceeds the threshold, which works just as well since the machine can count.)
:::
:::

:::exercise [hard] Self-correcting a Hadamard codeword
A table `f` of length $2^n$ is the Hadamard encoding of an unknown $a$ (i.e. `f[x]` $= a \cdot x \bmod 2$) with some entries flipped. Write
`self_correct(f, x, rng, k)` that returns the majority, over $k$ independent random $r$, of `f[x ^ r] ^ f[r]`, and `decode(f, n, rng, k)` that
recovers $a$ by self-correcting at the unit vectors $e_i$ (bit $i$ of $a$ is $\chi_a(e_i)$). Use the convention that bit $i$ of the integer is
`(x >> i) & 1`, and return $a$ as an integer.

```python starter
def self_correct(f, x, rng, k=31):
    pass

def decode(f, n, rng, k=31):
    pass
```

```python tests
import random
rng = random.Random(4)
for n in [4, 8, 10]:
    for trial in range(5):
        a = rng.randrange(2 ** n)
        f = [bin(a & x).count("1") % 2 for x in range(2 ** n)]
        for i in rng.sample(range(2 ** n), int(0.1 * 2 ** n)):
            f[i] ^= 1                                      # corrupt 10% of the codeword
        assert decode(f, n, rng) == a, f"failed to decode n={n}"
        x = rng.randrange(2 ** n)
        assert self_correct(f, x, rng, 61) == bin(a & x).count("1") % 2
```

:::hint
For a uniformly random $r$, both $x \oplus r$ and $r$ are uniform, so each is a corrupted position with probability $\delta$; the two-query
estimate is right with probability at least $1 - 2\delta = 0.8$ here. Majority over $k$ trials is then wrong with probability at most
$e^{-2 (0.3)^2 k}$ by Hoeffding. For `decode`, the unit vector $e_i$ is the integer `1 << i`.
:::

:::solution
```python
def self_correct(f, x, rng, k=31):
    N = len(f)
    votes = 0
    for _ in range(k):
        r = rng.randrange(N)
        votes += f[x ^ r] ^ f[r]
    return 1 if votes > k // 2 else 0

def decode(f, n, rng, k=31):
    a = 0
    for i in range(n):
        if self_correct(f, 1 << i, rng, k):
            a |= 1 << i
    return a
```
Linearity gives $\chi_a(x) = \chi_a(x \oplus r) \oplus \chi_a(r)$ for every $r$, so the estimate is correct whenever neither of the two queried
positions is corrupted, which by the union bound happens with probability at least $1 - 2\delta$. The point is that the *specific* position
$x$ may be corrupted, but self-correction never reads it: it reads two uniformly random positions. This is exactly what lets the Hadamard PCP
query the tables at structured points like $r \otimes r'$ or $\sum_k A^{(k)}$, which a cheating prover could otherwise target.
:::
:::

:::exercise [hard] FGLSS, executed
Implement the FGLSS graph for a toy verifier and check the clique identity. A verifier is given as a list of **views**: for each random
string $\rho$ (its index in the list), a tuple of queried positions and a predicate on the answers. Write `fglss(views)` returning
`(vertices, edges)`, with vertices `(rho, answers)` for accepting answer tuples and edges between consistent views with different `rho`.
Then write `max_accept(views, proof_len)` computing $\max_\pi \Pr[\text{accept}]$ by brute force over proofs, and check that the maximum
clique has size `len(views) * max_accept(...)`.

```python starter
from itertools import product

def fglss(views):
    pass

def max_accept(views, proof_len):
    pass
```

```python tests
import random
import networkx as nx
from itertools import product
rng = random.Random(6)
for trial in range(25):
    L = rng.randint(2, 5)
    views = []
    for rho in range(rng.randint(2, 7)):
        pos = tuple(sorted(rng.sample(range(L), 2)))
        acc = {ans for ans in product((0, 1), repeat=2) if rng.random() < 0.5}
        views.append((pos, lambda ans, acc=acc: ans in acc))
    V, E = fglss(views)
    G = nx.Graph(); G.add_nodes_from(V); G.add_edges_from(E)
    omega = max((len(c) for c in nx.find_cliques(G)), default=0)
    assert abs(omega - len(views) * max_accept(views, L)) < 1e-9, (omega, max_accept(views, L))
```

:::hint
Two views $(\rho, a)$ and $(\rho', a')$ are consistent if for every position appearing in both query tuples, the corresponding answers are
equal. Build a dictionary from position to answer for each view. For `max_accept`, loop over all $2^{L}$ proofs and count the $\rho$ whose
predicate accepts the proof's bits at that view's positions.
:::

:::solution
```python
from itertools import product

def fglss(views):
    vertices = []
    for rho, (pos, pred) in enumerate(views):
        for ans in product((0, 1), repeat=len(pos)):
            if pred(ans):
                vertices.append((rho, ans))
    def consistent(u, v):
        (r1, a1), (r2, a2) = u, v
        d1 = dict(zip(views[r1][0], a1))
        return all(d1.get(p, b) == b for p, b in zip(views[r2][0], a2))
    edges = [(u, v) for i, u in enumerate(vertices) for v in vertices[i + 1:]
             if u[0] != v[0] and consistent(u, v)]
    return vertices, edges

def max_accept(views, proof_len):
    best = 0
    for pi in product((0, 1), repeat=proof_len):
        acc = sum(pred(tuple(pi[p] for p in pos)) for pos, pred in views)
        best = max(best, acc)
    return best / len(views)
```
A clique contains at most one vertex per $\rho$ (same-$\rho$ vertices are never adjacent) and its views are pairwise consistent, so they
patch together into one proof accepted on all those $\rho$; conversely a proof gives a clique of its accepting views. Hence
$\omega(G) = |\text{views}| \cdot \max_\pi \Pr[\text{accept}]$, which the test confirms by computing both sides. With a PCP of soundness $1/2$,
the clique number is either $2^r$ or at most $2^{r-1}$: a factor-2 gap.
:::
:::

:::summary
- A **PCP verifier** uses $r$ random bits and reads $q$ positions of a proof; completeness 1, soundness $1/2$. The **PCP theorem**: $\mathsf{NP} = \mathsf{PCP}[O(\log n), O(1)]$; Håstad: 3 queries suffice.
- The theorem is **equivalent** to NP-hardness of $\mathrm{GAP}\text{-}q\mathrm{CSP}_\rho$: constraints are the verifier's tests, assignments are proofs. Hence MAX-3SAT has no PTAS unless $\mathsf{P} = \mathsf{NP}$, and $7/8$ is the exact threshold.
- **BLR linearity testing**: passing with probability $1 - \delta$ implies $\delta$-closeness to a linear function, by $\Pr[\text{accept}] = \frac12 + \frac12 \sum_S \hat F(S)^3$ and Parseval. **Self-correction** reads a near-codeword anywhere with two random queries.
- The **Hadamard PCP** (linearity, tensor consistency, random combination of equations) puts NP in $\mathsf{PCP}[\mathrm{poly}, O(1)]$; the full theorem needs low-degree codes and composition (algebraic) or gap amplification by powering (Dinur).
- **FGLSS** turns PCPs into clique gaps; thresholds are known for MAX-3SAT, MAX-3LIN, CLIQUE and SET COVER; the **Unique Games Conjecture** would settle VERTEX COVER and MAX-CUT.
:::
