---
title: "Time complexity, P and NP"
minutes: 110
objectives:
  - "Measure the running time of a Turing machine and explain how it depends on the model and on the encoding of the input"
  - "Define the class P and show that problems such as PATH and RELPRIME are in it"
  - "Define NP with polynomial-time verifiers and with nondeterministic machines, and prove the two definitions agree"
  - "Write verifiers for CLIQUE, HAMPATH and SUBSET-SUM, and explain why a fast verifier does not obviously give a fast solver"
  - "State the P versus NP question and the meaning of coNP"
---

Checking a completed sudoku takes a minute: run along each row, column and box. *Solving* a hard one can take an
hour. Checking that a route visits every city exactly once is a glance at the list; *finding* such a route among
50 cities by trying them all would outlast the universe. Is solving really harder than checking, or have we just
not found the clever algorithms yet? That is the **P versus NP** question, the most famous open problem in computer
science, with a million-dollar prize from the Clay Mathematics Institute attached. Lessons 1 to 4 asked what can be
computed at all. From now on every problem is decidable, and the question is how much **time** it takes.

## Measuring time

:::definition Running time, TIME
Let $M$ be a deterministic TM that halts on every input. Its **running time** (or **time complexity**) is the function
$t : \mathbb{N} \to \mathbb{N}$ where $t(n)$ is the largest number of steps $M$ takes on any input of length $n$
(the **worst case**). We say $M$ runs in time $t(n)$. For a function $t$, the **time complexity class**

$$
\mathsf{TIME}(t(n)) = \{L : L \text{ is decided by an } O(t(n)) \text{ time Turing machine}\}.
$$
:::

As in dsa-230 and dsa-231, we use $O$-notation and care about growth, not constants. Here is the machine for
$\{0^k1^k\}$ from lesson 1's exercise, with its steps counted on the worst inputs of each length (balanced strings,
which it must check fully):

```python run
def run_tm(tm, w, max_steps=10**7):
    tape, head, q, steps = dict(enumerate(w)), 0, tm["start"], 0
    while q not in ("accept", "reject") and steps < max_steps:
        m = tm["delta"].get((q, tape.get(head, "_")))
        if m is None:
            q = "reject"; break
        q, tape[head], d = m
        head = max(0, head + (1 if d == "R" else -1)); steps += 1
    return q, steps

zero_one = {"start": "q0", "delta": {
    ("q0", "_"): ("accept", "_", "R"), ("q0", "0"): ("q1", "X", "R"), ("q0", "Y"): ("q3", "Y", "R"),
    ("q1", "0"): ("q1", "0", "R"), ("q1", "Y"): ("q1", "Y", "R"), ("q1", "1"): ("q2", "Y", "L"),
    ("q2", "0"): ("q2", "0", "L"), ("q2", "Y"): ("q2", "Y", "L"), ("q2", "X"): ("q0", "X", "R"),
    ("q3", "Y"): ("q3", "Y", "R"), ("q3", "_"): ("accept", "_", "R")}}

prev = None
for n in [16, 32, 64, 128, 256, 512]:
    out, steps = run_tm(zero_one, "0" * (n // 2) + "1" * (n // 2))
    ratio = f"  ratio to previous: {steps / prev:.2f}" if prev else ""
    print(f"n = {n:4}  steps = {steps:7}{ratio}")
    prev = steps
```

Doubling $n$ multiplies the steps by about 4, the signature of $\Theta(n^2)$: each round crosses off one pair and walks
across the string. So $\{0^k1^k\} \in \mathsf{TIME}(n^2)$. A cleverer one-tape machine that repeatedly crosses off
**every other** `0` and `1` (checking parities, as in lesson 1's powers-of-two machine) uses $O(n \log n)$ steps, and
it is known that no one-tape machine can do better for this language. A **two-tape** machine copies the `0`s to the
second tape and matches them against the `1`s in $O(n)$ steps.

So, unlike decidability, running time **depends on the model**. But not by much: lesson 1 showed a $t(n)$-time
multi-tape machine has an $O(t(n)^2)$-time single-tape equivalent. Every reasonable deterministic model (multi-tape
TMs, random-access machines, your laptop running Python) simulates every other with at most a **polynomial**
slowdown. That is the extended Church-Turing thesis of lesson 2, and it is the reason for the next definition.

## The class P

:::definition P
$$
\mathsf{P} = \bigcup_{k \ge 1} \mathsf{TIME}(n^k),
$$
the class of languages decidable in polynomial time on a deterministic single-tape Turing machine.
:::

Why polynomial? Three reasons:

1. **Robustness.** P is the same for every reasonable deterministic model, because they simulate each other with
   polynomial slowdown, and a polynomial of a polynomial is a polynomial. So we may use high-level descriptions and
   count "stages", as long as there are polynomially many stages and each takes polynomial time.
2. **Closure.** Running one polynomial-time algorithm on the output of another, or a polynomial number of times in a
   loop, stays polynomial.
3. **Practice.** The gap between polynomial and exponential is the gap between feasible and infeasible. An $n^3$
   algorithm on a million items is slow but possible; a $2^n$ one is hopeless at $n = 100$. Polynomials with huge
   exponents are rare in practice, and the discovery of a polynomial algorithm is usually followed by improvements.

### Encodings matter

Time is measured in the **length of the input**, so the encoding counts. Numbers must be written in a **reasonable**
encoding: binary (or any base $\ge 2$), not unary. In unary the number $N$ has length $N$; in binary it has length
about $\log_2 N$. An algorithm doing $N$ steps is polynomial in the unary length but **exponential** in the binary
length, since $N = 2^{\log_2 N}$. You met this in dsa-231 lesson 6: the $O(nW)$ knapsack algorithm is
**pseudo-polynomial**, polynomial in the value $W$ but exponential in its number of bits. Graphs are encoded by lists
of vertices and edges or by adjacency matrices; these lengths are polynomially related, so either is fine.

### Problems in P

$\mathit{PATH} = \{\langle G, s, t \rangle : G$ is a directed graph with a path from $s$ to $t\}$ is in P: breadth-first
search marks each vertex at most once and examines each edge at most once, $O(n + m)$ high-level steps, each polynomial.
The brute-force method (try all sequences of vertices) is exponential: there can be $n!$ simple paths. Many problems
in P are like this: brute force is exponential, and a polynomial algorithm needs a real idea.

$A_{\mathsf{CFG}}$ is in P: the CYK algorithm, dynamic programming over all substrings, runs in $O(n^3)$ for a fixed
grammar. And every regular and context-free language is in P.

:::example $\mathit{RELPRIME} \in \mathsf{P}$
**Problem.** Show that $\mathit{RELPRIME} = \{\langle x, y \rangle : x, y \ge 1 \text{ and } \gcd(x, y) = 1\}$ is in P,
with $x$ and $y$ in binary.

**Plan.** Trying every possible common divisor from 2 up to $\min(x, y)$ takes about $x$ steps, which is exponential in
the input length $\log_2 x + \log_2 y$. Euclid's algorithm is fast, but we must **prove** it takes polynomially many
iterations.

**Solution.**

1. Euclid's algorithm: while $y \ne 0$, replace $(x, y)$ by $(y, x \bmod y)$. Then $x = \gcd$. Accept if it is 1.
2. **Claim:** after two iterations, $x$ has at least halved. After one iteration $x > y$ (since $x \bmod y < y$).
   Consider an iteration starting with $x > y$, producing $x \bmod y$. If $y \le x/2$ then $x \bmod y < y \le x/2$. If
   $y > x/2$ then $x \bmod y = x - y < x/2$. Either way the new value $x \bmod y$, which becomes the first number two
   iterations later, is less than $x/2$.
3. So the number of iterations is at most $2\log_2 x + 2$, which is $O(n)$ for input length $n$. Each iteration is one
   division of $n$-bit numbers, polynomial time (school long division is $O(n^2)$).
4. Total: polynomial. So $\mathit{RELPRIME} \in \mathsf{P}$.

```python run
import random

def euclid_steps(x, y):
    steps = 0
    while y:
        x, y = y, x % y
        steps += 1
    return x, steps

rng = random.Random(0)
for bits in [16, 64, 256, 1024]:
    worst = max(euclid_steps(rng.getrandbits(bits) | 1, rng.getrandbits(bits) | 1)[1] for _ in range(200))
    print(f"{bits:5}-bit numbers: at most {worst:4} iterations in 200 trials (bound 2*bits + 2 = {2 * bits + 2})")

def fib(k):
    a, b = 0, 1
    for _ in range(k):
        a, b = b, a + b
    return a
print("consecutive Fibonacci numbers, the worst case:", euclid_steps(fib(91), fib(90)), "for", fib(91).bit_length(), "bits")
```

**Check.** Random inputs need far fewer iterations than the bound. The true worst case is consecutive Fibonacci numbers
(Lamé's theorem, 1844): 63-bit numbers need 89 iterations, comfortably under $2 \cdot 63 + 2$.
:::

What about deciding whether a number is **prime**? Trial division up to $\sqrt{N}$ is exponential in the number of
bits. For a long time PRIMES was a famous example of a problem not known to be in P. In 2002 Manindra Agrawal, Neeraj
Kayal and Nitin Saxena (then two undergraduates and their adviser at IIT Kanpur) proved that **PRIMES is in P**, with
the AKS algorithm. In practice, randomised tests such as Miller-Rabin are used.

## NP: problems with checkable solutions

Many problems that resist polynomial algorithms share a feature: a solution, once found, is easy to check.

* $\mathit{HAMPATH} = \{\langle G, s, t \rangle :$ the directed graph $G$ has a **Hamiltonian path** from $s$ to $t\}$, a
  path that visits every vertex exactly once.
* $\mathit{CLIQUE} = \{\langle G, k \rangle :$ the undirected graph $G$ has a **$k$-clique**$\}$, a set of $k$ vertices
  every two of which are joined by an edge.
* $\mathit{SUBSET\text{-}SUM} = \{\langle S, t \rangle :$ some sub-collection of the multiset $S$ of positive integers adds
  up to $t\}$.
* $\mathit{COMPOSITES} = \{\langle x \rangle : x = pq$ for integers $p, q > 1\}$.

For each, nobody knows a polynomial algorithm (except COMPOSITES, now known to be in P by AKS). But for each, if the
answer is yes, a short **certificate** proves it: the path, the clique, the subset, a factor.

:::definition Verifier, NP
A **verifier** for a language $A$ is an algorithm $V$ such that

$$
A = \{w : V \text{ accepts } \langle w, c \rangle \text{ for some string } c\}.
$$

The string $c$ is a **certificate** (or **witness**) for $w$. A **polynomial-time verifier** runs in time polynomial in
$|w|$ (so only certificates of polynomial length matter). **NP** is the class of languages that have polynomial-time
verifiers.
:::

Note the asymmetry: for $w \in A$ some certificate makes $V$ accept; for $w \notin A$, **no** certificate does. A
verifier never has to be convinced that the answer is no.

:::example Verifiers, and brute force from verifiers
**Problem.** Write polynomial-time verifiers for SUBSET-SUM and CLIQUE, and turn the SUBSET-SUM verifier into a
(slow) decider.

**Plan.** A certificate for SUBSET-SUM is a list of positions; for CLIQUE, a list of $k$ vertices. A decider can try
every possible certificate.

**Solution.**

1. `verify_subset_sum`: check the positions are distinct and valid, then add the numbers. Linear time.
2. `verify_clique`: check there are $k$ distinct vertices of $G$ and test all $\binom{k}{2}$ pairs for edges. Polynomial.
3. `decide_subset_sum`: try every subset of positions as a certificate. There are $2^n$ of them, so this is exponential.

```python run
from itertools import combinations
import time, random

def verify_subset_sum(S, t, cert):
    return len(set(cert)) == len(cert) and all(0 <= i < len(S) for i in cert) and sum(S[i] for i in cert) == t

def verify_clique(vertices, edges, k, cert):
    E = {frozenset(e) for e in edges}
    return (len(set(cert)) == k and set(cert) <= set(vertices)
            and all(frozenset((u, v)) in E for u, v in combinations(cert, 2)))

def decide_subset_sum(S, t):
    for r in range(len(S) + 1):
        for cert in combinations(range(len(S)), r):     # every possible certificate
            if verify_subset_sum(S, t, cert):
                return True, cert
    return False, None

print(verify_subset_sum([4, 11, 16, 21, 27], 25, [0, 3]), verify_subset_sum([4, 11, 16, 21, 27], 25, [1, 2]))
V, E = range(5), [(0, 1), (0, 2), (1, 2), (2, 3), (3, 4), (1, 3)]
print(verify_clique(V, E, 3, [0, 1, 2]), verify_clique(V, E, 3, [1, 2, 4]))
print(decide_subset_sum([4, 11, 16, 21, 27], 25))

rng = random.Random(1)
for n in [12, 14, 16, 18]:
    S = [rng.randrange(10**6, 2 * 10**6) for _ in range(n)]
    start = time.perf_counter()
    decide_subset_sum(S, 1)                              # impossible target: every subset is tried
    print(f"n = {n}: {time.perf_counter() - start:.3f} s")
```

**Check.** $4 + 21 = 25$ is accepted and $11 + 16 = 27$ is not; $\{0, 1, 2\}$ is a triangle and $\{1, 2, 4\}$ is not.
The brute-force decider's time roughly quadruples each time $n$ grows by 2: exponential, $2^n$ certificates.
:::

### Nondeterministic time

NP was first defined with nondeterministic machines; that is where the N comes from. The running time of a
nondeterministic decider $N$ is the largest number of steps on **any branch** of its computation on any input of length
$n$, and $\mathsf{NTIME}(t(n))$ is the class of languages decided by $O(t(n))$-time nondeterministic TMs.

:::theorem
A language is in NP if and only if it is decided by some nondeterministic polynomial-time Turing machine. That is,
$\mathsf{NP} = \bigcup_k \mathsf{NTIME}(n^k)$.
:::

:::proof
($\Rightarrow$) Let $V$ be a verifier for $A$ running in time $n^k$. Build $N$ = "On input $w$ of length $n$:
nondeterministically write down a string $c$ of length at most $n^k$; run $V$ on $\langle w, c \rangle$ and accept if
it accepts." Some branch guesses a good certificate exactly when $w \in A$, and every branch takes $O(n^k)$ steps to
guess plus $O(n^k)$ to verify.

($\Leftarrow$) Let $N$ decide $A$ in nondeterministic time $n^k$, with at most $b$ choices per step. Build $V$ = "On
input $\langle w, c \rangle$: treat $c$ as a sequence of choices $c_1 c_2 \cdots$, each in $\{1, \ldots, b\}$; simulate
$N$ on $w$ for at most $n^k$ steps, taking choice $c_i$ at step $i$; accept if this branch accepts." The certificate is
the description of an accepting branch, of length $O(n^k)$, and $V$ runs in polynomial time. $V$ accepts some
$\langle w, c \rangle$ exactly when some branch of $N$ accepts $w$.
:::

Lesson 1 simulated an NTM deterministically by exploring its tree. If every branch has length at most $t(n)$ and each
node has at most $b$ children, there are at most $b^{t(n)}$ branches, so

$$
\mathsf{NTIME}(t(n)) \subseteq \mathsf{TIME}\big(2^{O(t(n))}\big), \qquad \text{and so} \qquad \mathsf{P} \subseteq \mathsf{NP} \subseteq \mathsf{EXPTIME} = \bigcup_k \mathsf{TIME}\big(2^{n^k}\big).
$$

($\mathsf{P} \subseteq \mathsf{NP}$ because a deterministic machine is a nondeterministic one with one choice per step;
or, with verifiers, ignore the certificate.)

## P versus NP

$$
\mathsf{P} \overset{?}{=} \mathsf{NP}
$$

If P = NP, then every problem whose solutions can be checked quickly can also be solved quickly. Finding proofs of
theorems (a proof is a certificate that a checker verifies), designing optimal circuits, breaking almost all public-key
cryptography, and a great deal of scheduling, routing and protein-folding would become easy. Most researchers believe
P $\ne$ NP: decades of effort have found no polynomial algorithm for any of the thousands of NP-complete problems of the
next two lessons, and it seems intuitively that creating should be harder than checking. But no proof is known, and
there are theorems showing that several natural proof techniques (relativisation, natural proofs, algebrisation)
cannot settle it.

```text
     If P != NP (the common belief)              If P = NP

   +--------------------------------+       +-------------------+
   |  NP                            |       |                   |
   |   +-------------+  +---------+ |       |    P = NP         |
   |   |      P      |  |NP-      | |       |                   |
   |   | PATH,       |  |complete | |       |                   |
   |   | RELPRIME,   |  | SAT,    | |       +-------------------+
   |   | PRIMES      |  | CLIQUE  | |
   |   +-------------+  +---------+ |
   |    (factoring: in NP, not known in P, not believed NP-complete)
   +--------------------------------+
```

### coNP

The complement of a problem in NP is not obviously in NP. $\overline{\mathit{HAMPATH}}$ asks whether a graph has
**no** Hamiltonian path; what short certificate could prove that? Nobody knows one.
**coNP** $= \{\overline{A} : A \in \mathsf{NP}\}$, the class of languages whose **no**-instances have short certificates.
Examples: $\mathit{TAUTOLOGY}$ (is a Boolean formula true under every assignment?) and $\overline{\mathit{CLIQUE}}$. P is
closed under complement (swap accept and reject), so $\mathsf{P} \subseteq \mathsf{NP} \cap \mathsf{coNP}$. Whether
NP = coNP is also open; if NP $\ne$ coNP, then P $\ne$ NP. Factoring (as the decision problem "does $N$ have a factor
below $m$?") is in $\mathsf{NP} \cap \mathsf{coNP}$: the prime factorisation is a certificate for both yes and no,
since primality is checkable in polynomial time.

:::warning Common mistakes
1. **"NP means not polynomial."** NP stands for **nondeterministic polynomial**. Every problem in P is in NP.
   Whether NP contains problems outside P is exactly the open question.
2. **Measuring in the value instead of the length.** An algorithm that loops $N$ times on the number $N$ is exponential
   in the input length $\log_2 N$. Trial division and the $O(nW)$ knapsack algorithm are not polynomial-time.
3. **Asking the verifier to handle no-instances with a certificate.** For $w \notin A$ the verifier must reject every
   certificate; it never receives proof of a "no". That asymmetry is why coNP is a different class.
4. **Forgetting the certificate must be short.** Certificates must have length polynomial in $|w|$ (the verifier only
   has polynomial time to read them). "The certificate is the whole computation tree" is not allowed.
5. **Thinking hardness is shown by one slow algorithm.** That brute force takes $2^n$ time says nothing about whether a
   clever algorithm exists; PATH and PRIMES both have exponential brute force and are in P.
6. **Counting a step of a high-level algorithm as one TM step without checking.** Adding two $n$-bit numbers takes
   $O(n)$ steps, not 1. Polynomial-time analyses must make sure each stage is polynomial in the input length.
:::

:::quiz Quick check
- q: "A program decides whether a number $N$, given in binary, is prime by trying every divisor up to $\\sqrt{N}$. As a function of the input length $n \\approx \\log_2 N$, its running time is about:"
  options: ['$2^{n/2}$, exponential', '$n^{1/2}$, polynomial', '$n$, linear', '$\log n$, logarithmic']
  answer: A
  solution: |
    1. It tries about $\sqrt{N}$ divisors.
    2. With $N \approx 2^n$, $\sqrt{N} \approx 2^{n/2}$.
    3. So the running time is exponential in the input length: **A**. B, C and D measure in the wrong quantity, confusing the value $N$ with the length $n$.
- q: "Which of these problems are known to be in P? Select all that apply."
  type: multi
  options: ["PATH", "RELPRIME", "PRIMES", "HAMPATH", "$A_{\\mathsf{CFG}}$"]
  answer: [A, B, C, E]
  solution: |
    1. PATH: breadth-first search, polynomial.
    2. RELPRIME: Euclid's algorithm, $O(n)$ iterations.
    3. PRIMES: the AKS algorithm (2002).
    4. HAMPATH: in NP, but no polynomial algorithm is known (it is NP-complete, lesson 7).
    5. $A_{\mathsf{CFG}}$: the CYK algorithm, $O(n^3)$.
    6. So **A, B, C and E**.
- q: "Which is a valid certificate for $\\langle G, k \\rangle \\in \\mathit{CLIQUE}$ that a polynomial-time verifier can check?"
  options: ["A list of $k$ vertices of $G$, all pairwise adjacent", "The number $k$", "A list of all cliques of $G$", "A proof that $G$ has no $(k+1)$-clique"]
  answer: A
  solution: |
    1. The verifier must be convinced, in polynomial time, that a $k$-clique exists.
    2. A list of $k$ vertices can be checked with $\binom{k}{2}$ edge tests: **A**.
    3. B gives no information. C could be exponentially long. D is irrelevant to whether a $k$-clique exists.
- q: 'Which statements are known to be true? Select all that apply.'
  type: multi
  options: ['$\mathsf{P} \subseteq \mathsf{NP}$', '$\mathsf{NP} \subseteq \mathsf{EXPTIME}$', '$\mathsf{P} \ne \mathsf{NP}$', '$\mathsf{P} \subseteq \mathsf{NP} \cap \mathsf{coNP}$', '$\mathsf{NP} = \mathsf{coNP}$']
  answer: [A, B, D]
  solution: |
    1. A: a polynomial-time decider is a verifier that ignores its certificate.
    2. B: simulate all $2^{O(n^k)}$ branches (or certificates).
    3. C: open (believed true, but unproved).
    4. D: P is closed under complement, so $\mathsf{P} \subseteq \mathsf{coNP}$ as well as $\mathsf{NP}$.
    5. E: open (believed false).
    6. So **A, B and D**.
:::

## Exercises

:::exercise [easy] A clique verifier
Write `verify_clique(n, edges, k, cert)` for graphs with vertices $0, \ldots, n-1$ given as a list of undirected edges.
Accept exactly when `cert` is a list of $k$ distinct vertices of the graph, every two of which are adjacent.

```python starter
def verify_clique(n, edges, k, cert):
    pass
```

```python tests
E = [(0, 1), (1, 2), (0, 2), (2, 3), (3, 4), (2, 4), (1, 3)]
assert verify_clique(5, E, 3, [0, 1, 2])
assert verify_clique(5, E, 3, [2, 3, 4])
assert verify_clique(5, E, 4, [0, 1, 2, 3]) is False      # 0-3 missing
assert verify_clique(5, E, 3, [0, 1, 1]) is False          # not distinct
assert verify_clique(5, E, 3, [0, 1]) is False             # wrong size
assert verify_clique(5, E, 2, [3, 7]) is False             # 7 is not a vertex
assert verify_clique(5, E, 1, [4]) and verify_clique(5, E, 0, [])
```

:::solution
```python
from itertools import combinations

def verify_clique(n, edges, k, cert):
    E = {frozenset(e) for e in edges}
    if len(cert) != k or len(set(cert)) != k or not all(0 <= v < n for v in cert):
        return False
    return all(frozenset((u, v)) in E for u, v in combinations(cert, 2))
```
The verifier checks the size, distinctness and range of the certificate, then the $\binom{k}{2} \le n^2$ pairs, each in
constant expected time with a set: polynomial in the input size. Checking that the certificate is well formed matters:
without the distinctness test, `[0, 1, 1]` would pass as a "3-clique".
:::
:::

:::exercise [easy] Polynomial or not?
For each running time, given as a function of the input length $n$, say whether it is polynomial. Then, for the last two
items, express the running time in terms of $n$.

1. $n^{100}$
2. $2^{\sqrt{n}}$
3. $n^{\log_2 n}$
4. $1000\, n \log n$
5. An algorithm on a graph with $v$ vertices given as an adjacency matrix (so $n = v^2$) that takes $v^3$ steps.
6. An algorithm that takes $N^2$ steps on a number $N$ written in binary.

:::solution
1. **Polynomial**, though impractical: $n^{100}$ is $O(n^k)$ with $k = 100$.
2. **Not polynomial**: $2^{\sqrt{n}}$ grows faster than every $n^k$ (it is "subexponential", but superpolynomial).
3. **Not polynomial**: the exponent $\log_2 n$ is not a constant. This is "quasi-polynomial".
4. **Polynomial**: $O(n^2)$, in fact $O(n \log n)$.
5. **Polynomial**: $v = \sqrt{n}$, so $v^3 = n^{3/2}$.
6. **Not polynomial**: $N \approx 2^n$, so $N^2 \approx 4^n$. The input length is the number of bits, not the value.
:::
:::

:::exercise [medium] Hamiltonian paths: verifier and brute force
Write `verify_hampath(n, edges, s, t, cert)` for a directed graph on vertices $0, \ldots, n-1$ (edges are pairs
`(u, v)` meaning $u \to v$): accept if `cert` lists every vertex exactly once, starts at `s`, ends at `t`, and each
consecutive pair is an edge. Then write `decide_hampath(n, edges, s, t)` that tries every possible certificate.

```python starter
def verify_hampath(n, edges, s, t, cert):
    pass

def decide_hampath(n, edges, s, t):
    pass
```

```python tests
import random
E = [(0, 1), (1, 2), (2, 3), (0, 2), (2, 1), (1, 3)]
assert verify_hampath(4, E, 0, 3, [0, 2, 1, 3])
assert verify_hampath(4, E, 0, 3, [0, 1, 2, 3])
assert not verify_hampath(4, E, 0, 3, [0, 1, 3])            # misses vertex 2
assert not verify_hampath(4, E, 0, 3, [0, 3, 1, 2])         # 0 -> 3 is not an edge
assert not verify_hampath(4, E, 1, 3, [0, 1, 2, 3])         # wrong start
assert decide_hampath(4, E, 0, 3) and not decide_hampath(4, E, 3, 0)
def dp(n, edges, s, t):                                     # an independent check (Held-Karp style)
    adj = {(u, v) for u, v in edges}
    reach = {(1 << s, s)}
    for _ in range(n - 1):
        reach = {(m | 1 << v, v) for (m, u) in reach for v in range(n) if not m >> v & 1 and (u, v) in adj}
    return ((1 << n) - 1, t) in reach
rng = random.Random(2)
for trial in range(150):
    n = rng.randint(1, 6)
    edges = [(u, v) for u in range(n) for v in range(n) if u != v and rng.random() < 0.4]
    s, t = rng.randrange(n), rng.randrange(n)
    assert decide_hampath(n, edges, s, t) == dp(n, edges, s, t), (n, edges, s, t)
```

:::hint
`itertools.permutations(range(n))` generates every ordering of the vertices: each is a candidate certificate. Check
`len(cert) == n` and `set(cert) == set(range(n))` in the verifier.
:::

:::solution
```python
from itertools import permutations

def verify_hampath(n, edges, s, t, cert):
    E = set(edges)
    return (len(cert) == n and set(cert) == set(range(n)) and cert[0] == s and cert[-1] == t
            and all((cert[i], cert[i + 1]) in E for i in range(n - 1)))

def decide_hampath(n, edges, s, t):
    return any(verify_hampath(n, edges, s, t, list(p)) for p in permutations(range(n)))
```
The verifier is linear in the size of the certificate plus the graph. The decider tries $n!$ orderings, which is far
worse than exponential: at $n = 20$ it is already $2.4 \times 10^{18}$. (The test's independent checker is the
Held-Karp style dynamic programme over subsets, $O(2^n n^2)$: still exponential, but much better than $n!$.) The gap
between checking one certificate and searching all of them is the whole P versus NP question.
:::
:::

:::exercise [medium] Pseudo-polynomial subset sum
Write `subset_sum_dp(S, t)` that decides SUBSET-SUM with dynamic programming over the achievable sums (as in dsa-231
lesson 6) and returns `(answer, work)`, where `work` is the number of times your inner loop body runs. Then answer: is
this a polynomial-time algorithm? Use the test's printout to explain.

```python starter
def subset_sum_dp(S, t):
    pass
```

```python tests
from itertools import combinations
import random
rng = random.Random(8)
for trial in range(200):
    S = [rng.randint(1, 30) for _ in range(rng.randint(0, 7))]
    t = rng.randint(0, 80)
    brute = any(sum(c) == t for r in range(len(S) + 1) for c in combinations(S, r))
    assert subset_sum_dp(S, t)[0] == brute, (S, t)
for bits in [6, 8, 10, 12, 14]:
    S = [2**bits - 1 - 2 * i for i in range(5)]           # five odd numbers of the given size
    t = sum(S) // 2
    print(f"{bits}-bit numbers, t = {t}: answer {subset_sum_dp(S, t)[0]}, work = {subset_sum_dp(S, t)[1]}")
```

:::solution
```python
def subset_sum_dp(S, t):
    reachable = [True] + [False] * t        # reachable[x]: some sub-collection sums to x
    work = 0
    for a in S:
        for x in range(t, a - 1, -1):       # backwards, so each number is used at most once
            work += 1
            if reachable[x - a]:
                reachable[x] = True
    return reachable[t], work
```
The work is about $|S| \cdot t$. In the printout the list always has five numbers, and each extra 2 bits per
number multiplies the work by about 4: with $k$-bit numbers, $t \approx 2^k$, so the work doubles with every extra bit,
even though the input only grows by five characters. The algorithm is polynomial in the **value** $t$ but exponential
in its **length** $\log_2 t$: pseudo-polynomial, not polynomial. This is why SUBSET-SUM can be NP-complete (lesson 7) and still easy when the numbers are small.
:::
:::

:::exercise [hard] P is closed under star
If $A \in \mathsf{P}$, is $A^* \in \mathsf{P}$? Trying every way to split $w$ into pieces takes exponential time (there
are $2^{n-1}$ ways). Write `star_decider(in_A, w)` that decides whether $w \in A^*$ using $O(n^2)$ calls to the decider
`in_A`, and returns `(answer, calls)`.

```python starter
def star_decider(in_A, w):
    pass
```

```python tests
from functools import lru_cache
def brute(in_A, w):
    if w == "":
        return True
    return any(in_A(w[:i]) and brute(in_A, w[i:]) for i in range(1, len(w) + 1))
tests = [
    (lambda x: x in {"ab", "aba", "b"}, ["", "ab", "abab", "abaab", "aab", "abba", "bbb", "abaabab"]),
    (lambda x: len(x) > 0 and x == x[::-1] and len(x) % 2 == 0, ["", "aa", "abba", "aabb", "ab", "aaa", "abbaaa"]),
    (lambda x: x.count("a") == 2, ["", "aa", "aba", "abab", "a", "aaa", "baab"]),
]
for in_A, words in tests:
    for w in words:
        ans, calls = star_decider(in_A, w)
        assert ans == brute(in_A, w), f"wrong on {w!r}"
        n = len(w)
        assert calls <= n * (n + 1) // 2, f"{calls} calls on a string of length {n}"
```

:::hint
Dynamic programming: let `ok[i]` mean "the prefix `w[:i]` is in $A^*$". Then `ok[0]` is true, and `ok[j]` is true if
some `i < j` has `ok[i]` and `w[i:j]` in $A$.
:::

:::solution
```python
def star_decider(in_A, w):
    n = len(w)
    ok = [True] + [False] * n
    calls = 0
    for j in range(1, n + 1):
        for i in range(j):
            if ok[i]:
                calls += 1
                if in_A(w[i:j]):
                    ok[j] = True
                    break
    return ok[n], calls
```
`ok[j]` says whether the first $j$ characters split into pieces from $A$. The last piece is some `w[i:j]`, and the rest,
`w[:i]`, must itself split, which is `ok[i]`. There are at most $\binom{n+1}{2}$ pairs $(i, j)$, so at most that many
calls, each polynomial in $n$; the whole algorithm is polynomial. Dynamic programming replaces the $2^{n-1}$ splittings
by $O(n^2)$ subproblems, a typical way to show membership in P. (It is the same idea as word-break problems in
interviews.)
:::
:::

:::exercise [hard] NP is closed under concatenation
If $A, B \in \mathsf{NP}$, then $AB = \{xy : x \in A, y \in B\} \in \mathsf{NP}$. Prove it by building the verifier: write
`concat_verifier(VA, VB)` that returns a verifier `V(w, cert)` for $AB$, given verifiers `VA(x, c)` and `VB(y, c)`. Design
the certificate yourself. The tests use $A$ = binary strings (no leading zeros) whose value is composite, certified by a
factor, and $B$ = binary strings whose value is a perfect square, certified by the square root.

```python starter
def concat_verifier(VA, VB):
    pass
```

```python tests
def VA(x, c):           # x is a composite number in binary; c is a nontrivial factor
    return x != "" and x[0] == "1" and isinstance(c, int) and 1 < c < int(x, 2) and int(x, 2) % c == 0
def VB(y, c):           # y is a perfect square in binary; c is its square root
    return y != "" and (y == "0" or y[0] == "1") and isinstance(c, int) and c * c == int(y, 2)
in_A = lambda x: x != "" and x[0] == "1" and any(int(x, 2) % c == 0 for c in range(2, int(x, 2)))
in_B = lambda y: y != "" and (y == "0" or y[0] == "1") and any(c * c == int(y, 2) for c in range(int(y, 2) + 1))
V = concat_verifier(VA, VB)
from itertools import product
for n in range(1, 9):
    for t in product("01", repeat=n):
        w = "".join(t)
        truth = any(in_A(w[:i]) and in_B(w[i:]) for i in range(1, n))
        if truth:   # some certificate must work: find one the natural way
            i = next(i for i in range(1, n) if in_A(w[:i]) and in_B(w[i:]))
            x, y = w[:i], w[i:]
            ca = next(c for c in range(2, int(x, 2)) if int(x, 2) % c == 0)
            cb = next(c for c in range(int(y, 2) + 1) if c * c == int(y, 2))
            assert V(w, (i, ca, cb)), f"should accept {w} with split {i}"
        for i in range(0, n + 1):
            for ca in range(0, 8):
                for cb in range(0, 8):
                    if V(w, (i, ca, cb)):
                        assert truth, f"accepted {w!r} with a bad certificate {(i, ca, cb)}"
```

:::hint
A certificate for $w \in AB$ must say where to split $w$, and include a certificate for each half. Check that the split
point is a valid index before using it, and reject certificates of the wrong shape.
:::

:::solution
```python
def concat_verifier(VA, VB):
    def V(w, cert):
        if not (isinstance(cert, tuple) and len(cert) == 3 and isinstance(cert[0], int)):
            return False
        i, ca, cb = cert
        if not 0 <= i <= len(w):
            return False
        return VA(w[:i], ca) and VB(w[i:], cb)
    return V
```
The certificate is $(i, c_A, c_B)$: the split point and certificates for the two halves. Its length is
$O(\log n) + |c_A| + |c_B|$, polynomial because $c_A$ and $c_B$ are. The verifier runs `VA` and `VB` once each, on strings
no longer than $w$, so it is polynomial too. If $w \in AB$, the true split and the halves' certificates make it accept;
if it accepts some certificate, then $w[:i] \in A$ and $w[i:] \in B$, so $w \in AB$. With verifiers, closure proofs for
NP are usually this short: **guess the extra structure, then check it**.
:::
:::

:::summary
- The **running time** of a decider is its worst-case number of steps as a function of the input length $n$; $\mathsf{TIME}(t(n))$ collects the languages decided in $O(t(n))$ time. Running time depends on the model, but reasonable deterministic models differ only polynomially.
- $\mathsf{P} = \bigcup_k \mathsf{TIME}(n^k)$: robust, closed under composition, and the standard formalisation of "efficiently solvable". PATH, RELPRIME (Euclid), $A_{\mathsf{CFG}}$ (CYK) and PRIMES (AKS) are in P.
- Measure in the **length** of a reasonable encoding: numbers in binary. Algorithms polynomial in the value (trial division, $O(nW)$ knapsack) are exponential in the length.
- **NP** is the class of languages with **polynomial-time verifiers** (short, checkable certificates for yes-instances); equivalently, $\mathsf{NP} = \bigcup_k \mathsf{NTIME}(n^k)$. CLIQUE, HAMPATH and SUBSET-SUM are in NP.
- $\mathsf{P} \subseteq \mathsf{NP} \subseteq \mathsf{EXPTIME}$. Whether **P = NP** is open; most believe not. **coNP** contains the complements of NP languages; $\mathsf{P} \subseteq \mathsf{NP} \cap \mathsf{coNP}$.
:::
