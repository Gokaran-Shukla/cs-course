---
title: "Open problems seminar"
minutes: 180
objectives:
  - "Read a STOC, FOCS or SODA paper efficiently and extract its model, main theorem, key idea and open questions"
  - "Label claims precisely as proved, conditional, conjectured, open or refuted, and explain how each kind of evidence is weighed"
  - "Work through a famous recent resolution (the sensitivity theorem) in full, and verify its key lemma computationally"
  - "Use small-case computation to explore a conjecture and to search for counterexamples"
  - "Turn an open problem into a project plan with special cases, partial results and a write-up"
---

In July 2019 Hao Huang posted a six-page paper, "Induced subgraphs of hypercubes and a proof of the
Sensitivity Conjecture" (published in the *Annals of Mathematics*, 2019). The conjecture, posed by
Nisan and Szegedy in 1992, had resisted thirty years of attacks by experts in Boolean functions,
complexity and combinatorics. The proof fits on two pages and uses a $16 \times 16$ idea that you
can check on a laptop. In the other direction, in 2023 Bubeck, Coester and Rabani published "The
randomized $k$-server conjecture is false!", ending a conjecture that had guided online algorithms
since the 1990s. Open problems really do get solved, sometimes by short arguments and sometimes by
counterexamples that nobody expected. This final lesson is a seminar: how to read the research
literature, how to label what you read, one complete modern proof, how computers help, a map of open
problems across the module, and a method for turning one of them into your project.

## Reading a research paper

The main venues for theoretical computer science are the annual conferences **STOC** (Symposium on
Theory of Computing), **FOCS** (Foundations of Computer Science), **SODA** (Symposium on Discrete
Algorithms), **ICALP**, **CCC** (Computational Complexity Conference), **ITCS**, **ESA** and
**APPROX/RANDOM**, with journal versions often years later. Nearly every paper first appears on the
**arXiv** preprint server or, for complexity, on **ECCC** (the Electronic Colloquium on Computational
Complexity). Conference papers are short, dense and written for experts; reading one well is a skill.

A widely used method is S. Keshav's three passes ("How to read a paper", 2007), adapted here to
theory papers:

1. **First pass (10 minutes).** Title, abstract, introduction, the statements of the main theorems,
   and the "techniques" or "overview" section. Answer: *what model, what problem, what bound, compared
   with what?* Write the main theorem in one line with every parameter.
2. **Second pass (1 to 2 hours).** Read the technical overview properly and the proof of the simplest
   main result. Draw the dependency graph of lemmas. Identify the **one new idea**: in most papers
   there is exactly one, surrounded by standard machinery.
3. **Third pass (days).** Re-derive the key lemma yourself, check a small case by hand or by computer,
   and try to break each assumption: which hypotheses are used where, and what happens without them?

Always read the **open problems** section (often at the end of the introduction or the paper). Authors
list what they could not do, and these lists are the best source of research problems.

:::definition The status vocabulary
* **Proved (theorem):** a complete proof is published and accepted by experts.
* **Proved conditionally:** a theorem of the form "if hypothesis $H$ then $X$", with $H$ unproved (SETH,
  3SUM, the Unique Games Conjecture, P $\ne$ NP).
* **Conjectured:** a precise statement that experts believe and state explicitly, with evidence but no
  proof.
* **Open:** a precise question with no consensus on the answer.
* **Refuted:** a conjecture for which a counterexample or disproof is published.
* **Heuristic or experimental evidence:** computations, special cases or analogies supporting a claim;
  never a proof.
:::

Two habits make your own writing trustworthy. First, state the status in the sentence ("conditional on
SETH, no algorithm..." rather than "no algorithm..."). Second, give the parameters: "testable" without
the dependence on $\varepsilon$, or "near-linear" without saying whether polylogarithmic or $m^{o(1)}$
factors are hidden, hides exactly the information a reader needs.

## Case study: the sensitivity theorem

For $f: \{0,1\}^n \to \{0,1\}$ and an input $x$, let $x^{(i)}$ be $x$ with bit $i$ flipped.

* The **sensitivity** $s(f, x)$ is the number of $i$ with $f(x^{(i)}) \ne f(x)$, and $s(f) =
  \max_x s(f, x)$.
* The **block sensitivity** $\mathrm{bs}(f, x)$ is the largest number of *disjoint* blocks $B \subseteq
  [n]$ such that flipping all bits of $B$ changes $f(x)$; $\mathrm{bs}(f) = \max_x \mathrm{bs}(f, x)$.
* The **degree** $\deg(f)$ is the degree of the unique multilinear real polynomial equal to $f$ on
  $\{0,1\}^n$.

Block sensitivity is polynomially related to degree, decision-tree complexity, certificate complexity
and quantum query complexity: all are within polynomial factors of each other (Nisan, 1991; Nisan and
Szegedy, "On the degree of Boolean functions as real polynomials", 1992; Beals, Buhrman, Cleve, Mosca
and de Wolf, 1998). Sensitivity was the odd one out: $s(f) \le \mathrm{bs}(f)$ is trivial, but there are
functions with $\mathrm{bs}(f) = \Omega(s(f)^2)$ (Rubinstein, 1995), and no polynomial upper bound was
known. The **Sensitivity Conjecture** said $\mathrm{bs}(f) \le \mathrm{poly}(s(f))$.

Gotsman and Linial ("The equivalence of two problems on the cube", 1992) reduced it to a graph question
about the **hypercube** $Q_n$ (vertices $\{0,1\}^n$, edges between strings differing in one bit).

:::theorem Huang's theorem (2019)
Every induced subgraph of $Q_n$ on $2^{n-1} + 1$ vertices has a vertex of degree at least $\sqrt n$.
:::

The bound $2^{n-1}+1$ is the smallest possible: one side of the bipartition of $Q_n$ (even-weight strings)
has $2^{n-1}$ vertices and no edges at all.

:::proof
Define signed matrices recursively:
$$A_1 = \begin{pmatrix} 0 & 1 \\ 1 & 0\end{pmatrix}, \qquad A_n = \begin{pmatrix} A_{n-1} & I \\ I &
-A_{n-1}\end{pmatrix}.$$
By induction, $A_n$ is symmetric, its non-zero entries are $\pm 1$ exactly at the edges of $Q_n$ (the
two diagonal blocks are the two subcubes, the identity blocks are the edges between them), and
$$A_n^2 = \begin{pmatrix} A_{n-1}^2 + I & A_{n-1} - A_{n-1} \\ A_{n-1} - A_{n-1} & A_{n-1}^2 +
I\end{pmatrix} = nI.$$
So every eigenvalue of $A_n$ is $\pm\sqrt n$, and since the trace is 0, each occurs $2^{n-1}$ times.

Let $H$ be the induced subgraph on a set $S$ of $2^{n-1}+1$ vertices, and $A_H$ the principal
submatrix of $A_n$ on $S$. By **Cauchy's interlacing theorem**, the largest eigenvalue of a principal
submatrix of size $m$ is at least the $(N - m + 1)$-th largest eigenvalue of the whole $N \times N$
matrix; here $N - m + 1 = 2^{n-1}$, so $\lambda_1(A_H) \ge \lambda_{2^{n-1}}(A_n) = \sqrt n$.
On the other hand, for an eigenvector $v$ of $A_H$ with eigenvalue $\lambda_1$ and $|v_u|$ maximal,
$$\lambda_1|v_u| = \Bigl|\sum_{w} (A_H)_{uw} v_w\Bigr| \le \sum_{w \sim u} |v_w| \le \deg_H(u)\,|v_u|.$$
So $\deg_H(u) \ge \lambda_1 \ge \sqrt n$. $\blacksquare$
:::

:::theorem Consequence: the Sensitivity Conjecture
For every Boolean function, $s(f) \ge \sqrt{\deg(f)}$, and hence $\mathrm{bs}(f) \le
O(\deg(f)^2) \le O(s(f)^4)$.
:::

:::proof
First suppose $\deg(f) = n$. Let $g(x) = f(x) \oplus (x_1 \oplus \dots \oplus x_n)$. The top
coefficient of $f$ is non-zero iff $g$ is unbalanced (in $\pm1$ notation it is $\mathbb{E}[(-1)^{g(x)}]$
up to sign and scaling), so one of the sets $g^{-1}(0)$, $g^{-1}(1)$ has at least $2^{n-1}+1$ points.
By Huang's theorem it contains $x$ with at least $\sqrt n$ neighbours $y$ in the same set. For such $y$,
$g(y) = g(x)$ but the parity flips, so $f(y) \ne f(x)$: $x$ is sensitive to at least $\sqrt n$ bits. If
$\deg(f) = d < n$, pick a monomial of degree $d$ and fix the other $n - d$ variables to 0: the restriction
has degree $d$ (no other monomial survives that contains all $d$ of these variables), and its sensitivity
is at most $s(f)$. The bound on $\mathrm{bs}$ uses $\mathrm{bs}(f) \le 2\deg(f)^2$ (Nisan and Szegedy).
$\blacksquare$
:::

```python run
import numpy as np
from itertools import combinations

def huang(n):
    A = np.array([[0, 1], [1, 0]])
    for _ in range(n - 1):
        I = np.eye(len(A), dtype=int)
        A = np.block([[A, I], [I, -A]])
    return A

for n in range(1, 6):
    A = huang(n)
    N = 2 ** n
    is_cube = all((A[x, y] != 0) == (bin(x ^ y).count("1") == 1) for x in range(N) for y in range(N))
    print(f"n = {n}: A^2 = nI? {np.array_equal(A @ A, n * np.eye(N, dtype=int))}, "
          f"supported on hypercube edges? {is_cube}, eigenvalues {sorted(set(float(v) for v in np.round(np.linalg.eigvalsh(A), 6)))}")

# interlacing in action: random induced subgraphs on 2^(n-1)+1 vertices of Q_6
rng = np.random.default_rng(0)
n, N = 6, 64
A = huang(n)
worst = N
for _ in range(2000):
    S = rng.choice(N, size=N // 2 + 1, replace=False)
    H = A[np.ix_(S, S)]
    max_deg = int(np.abs(H).sum(axis=1).max())
    lam = np.linalg.eigvalsh(H).max()
    assert lam >= np.sqrt(n) - 1e-9 and max_deg >= lam - 1e-9
    worst = min(worst, max_deg)
print(f"Q_6, 2000 random sets of 33 vertices: smallest max degree seen {worst} >= sqrt(6) = {np.sqrt(6):.3f}")
```

**What is still open.** Huang's bound $\deg(f) \le s(f)^2$ is tight up to lower-order terms: the
induced subgraphs of Chung, Füredi, Graham and Seymour (below) translate, through Gotsman and Linial's
equivalence, into functions of full degree $n$ with sensitivity about $\sqrt n$. But the relation between sensitivity and *block* sensitivity is not settled:
the best separation is quadratic (Rubinstein's function, improved in constants since), while the upper
bound $\mathrm{bs}(f) \le O(s(f)^4)$ is quartic. **Open:** is $\mathrm{bs}(f) \le O(s(f)^2)$? Likewise
the best known **induced subgraph** constructions (Chung, Füredi, Graham and Seymour, 1988) have maximum
degree $\lceil\sqrt n\,\rceil + 1$, so Huang's bound is tight up to the additive constant; the exact
value for each $n$ is a nice computational question (exercise 5).

## Conjectures that fell, and what they teach

Refutations are as instructive as proofs. Three recent ones:

* **The randomised $k$-server conjecture.** Since the 1990s it was believed that every metric space
  admits an $O(\log k)$-competitive randomised algorithm for $k$-server (deterministic: the
  **$k$-server conjecture** says $k$-competitive, still open; the work function algorithm is
  $(2k-1)$-competitive by Koutsoupias and Papadimitriou, 1995). Bubeck, Coester and Rabani (2023) built
  metric spaces where every randomised algorithm is $\Omega(\log^2 k)$-competitive (**refuted**). Lesson:
  a conjecture supported by many special cases (trees, uniform metrics) can fail on cleverly layered
  examples.
* **The Hirsch conjecture.** It said a $d$-dimensional polytope with $n$ facets has graph diameter at
  most $n - d$, which would have been encouraging for the simplex method. Santos ("A counterexample to
  the Hirsch conjecture", 2012) found a 43-dimensional counterexample (**refuted**). The **polynomial
  Hirsch conjecture** (diameter $\mathrm{poly}(n, d)$) is **open**, as is whether any pivot rule makes
  the simplex method polynomial, and whether linear programming has a **strongly polynomial** algorithm
  (Smale's ninth problem).
* **Log-rank-type conjectures.** In communication complexity, the
  **log-rank conjecture** (Lovász and Saks, 1988) says deterministic communication is
  $\mathrm{polylog}(\mathrm{rank})$; it is **open**, but Lovett ("Communication is bounded by root of
  rank", 2014) proved $O(\sqrt{\mathrm{rank}}\log\mathrm{rank})$ and Sudakov and Tomon (2023) removed the
  logarithm. Meanwhile a randomised analogue (the log-approximate-rank conjecture) was **refuted** by
  Chattopadhyay, Mande and Sherif (2019).

And three recent jumps on old problems, each from a new technique:

* **Union-closed sets.** Frankl's conjecture (1979): in every finite union-closed family of sets
  (other than $\{\emptyset\}$) some element lies in at least half the sets. **Open**, but Gilmer ("A
  constant lower bound for the union-closed sets conjecture", 2022) proved a constant fraction using an
  entropy argument from information theory, and within weeks several groups (Alweiss, Huang and Sellke;
  Chase and Lovett; Sawin) pushed the constant to about $0.38$.
* **Sunflowers.** Alweiss, Lovett, Wu and Zhang ("Improved bounds for the sunflower lemma", 2020)
  improved Erdős and Rado's 1960 bound from $k!\,(p-1)^k$ to about $(p\log k)^k$ using spread
  (pseudorandom) families; the same "spread" idea then proved the **Kahn–Kalai conjecture** on
  thresholds of random graphs (Park and Pham, "A proof of the Kahn–Kalai conjecture", 2022/2024).
* **Three-term progressions.** Kelley and Meka ("Strong bounds for 3-progressions", 2023) showed that a
  subset of $\{1, \dots, N\}$ with no 3-term arithmetic progression has size at most $N/2^{\Omega((\log
  N)^{1/12})}$, close to Behrend's 1946 construction of size $N/2^{O(\sqrt{\log N})}$. The techniques
  (almost-periodicity and spread) came from TCS and fed straight back into combinatorial matrix
  multiplication (lesson 1). The exact exponent is **open**.

The common thread: **cross-fertilisation**. Entropy, spectral graph theory and pseudorandomness, all
standard TCS tools, broke problems that had been attacked within a single field for decades.

## Computation as a research instrument

Computers cannot prove most theorems, but they generate conjectures, test them, and find
counterexamples. A typical workflow:

1. **Compute small cases exactly** (exhaustive search, branch and bound, SAT or integer programming
   solvers).
2. **Look for patterns** in the numbers, and check them against existing sequences (the On-Line
   Encyclopedia of Integer Sequences is the standard reference, found by name).
3. **Stress-test conjectured inequalities** on random and structured instances, including adversarial
   local search that tries to *maximise* a violation.
4. **Extract the structure** of extremal examples; a proof often follows the structure.

:::example Exact values of $r_3(N)$
**Problem.** Let $r_3(N)$ be the largest size of a subset of $\{1, \dots, N\}$ with no three-term
arithmetic progression $a, a + d, a + 2d$ ($d > 0$). Compute $r_3(N)$ for $N \le 30$ and compare the
density $r_3(N)/N$ with what Kelley–Meka and Behrend predict.

**Plan.** Backtracking over $1, 2, \dots, N$ in order: when adding $x$ (the largest element so far),
check whether $2b - x$ is already chosen for some chosen $b$; prune when even taking every remaining
number cannot beat the best found.

**Solution.**

```python run
def r3(N):
    best = [0]
    chosen, present = [], [False] * (N + 2)
    def ok(x):
        return not any(present[2 * b - x] for b in chosen if 1 <= 2 * b - x < b)
    def search(x):
        if len(chosen) + (N - x + 1) <= best[0]:
            return                                   # cannot beat the best
        if x > N:
            best[0] = len(chosen); return
        if ok(x):
            chosen.append(x); present[x] = True
            search(x + 1)
            chosen.pop(); present[x] = False
        search(x + 1)
    search(1)
    return best[0]

vals = [r3(N) for N in range(1, 31)]
print("r3(N), N = 1..30:", vals)
for N in [10, 20, 30]:
    print(f"N = {N}: density r3(N)/N = {vals[N - 1] / N:.3f}")
```

1. The pruning bound makes the search feasible: most branches die early.
2. The values grow slowly: $r_3(30) = 12$, and the density keeps falling.

**Check.** For $N \le 20$ the values can be confirmed by brute force over all subsets (it takes a
minute); the backtracking agrees. These small values are far too small to *see* the asymptotics: Behrend's
construction only beats simple constructions for astronomically large $N$. This is a common trap:
small cases suggest conjectures, but asymptotic statements need proofs.
:::

:::example Sensitivity versus degree, exhaustively
**Problem.** Verify $s(f) \ge \sqrt{\deg(f)}$ for all 256 Boolean functions on 3 variables, and find
the functions where it is tightest.

**Plan.** Compute degree by the Möbius transform: the coefficient of monomial $\prod_{i \in S}x_i$ is
$c_S = \sum_{T \subseteq S}(-1)^{|S| - |T|}f(T)$, where $f(T)$ is $f$ at the indicator vector of $T$.

**Solution.**

```python run
import math

def sensitivity(f, n):
    return max(sum(f[x] != f[x ^ (1 << i)] for i in range(n)) for x in range(2 ** n))

def degree(f, n):
    c = list(f)
    for i in range(n):                         # in-place Moebius transform over subsets
        for S in range(2 ** n):
            if S >> i & 1:
                c[S] -= c[S ^ (1 << i)]
    return max((bin(S).count("1") for S in range(2 ** n) if c[S] != 0), default=0)

n = 3
tight = []
for code in range(2 ** (2 ** n)):
    f = [(code >> x) & 1 for x in range(2 ** n)]
    s, d = sensitivity(f, n), degree(f, n)
    assert s >= math.sqrt(d)
    if d > 0 and s * s == d:
        tight.append((code, s, d))
print("all 256 functions satisfy s >= sqrt(deg)")
print("functions with s^2 = deg:", tight[:6], "... total", len(tight))
```

**Check.** The tight cases on 3 variables are those with $s = \deg = 1$ (dictators and their
negations), because $\sqrt 2$ and $\sqrt 3$ are not integers; tightness with $\deg = s^2 > 1$ needs
$n \ge 4$. This is a reminder that small $n$ can hide the real extremal behaviour.
:::

## A map of open problems

The table collects open problems from the whole module and beyond. "Lead" means a concrete first step
for a project, not a promise that it will work.

| Area | Problem | Status | A concrete lead |
|---|---|---|---|
| Fine-grained | Is SETH related to the 3SUM or APSP hypotheses? | open | Lesson 1's table; find a problem hard under two hypotheses at once. |
| Fine-grained | Subquadratic (in $m$) diameter approximation trade-offs | partly proved | Backurs et al. (2018); compute ratios on small graphs to conjecture tight bounds. |
| Graphs | Max flow in $O(m\,\mathrm{polylog}\,n)$; practical almost-linear flow | open | Implement a static-tree $\ell_1$-IPM step (project guide, lesson 2). |
| Graphs | Directed SSSP in $O(m)$ comparison-addition time | open | Experiment with the 2025 frontier-reduction recursion. |
| Learning-augmented | Learnability and error measures for caching on real traces | open | Lesson 3's simulator on public storage or CDN traces. |
| Sublinear | Triangle-freeness testing: quasi-polynomial versus tower | open | Removal-lemma bounds; computational search for graphs with few triangles but far from triangle-free. |
| Sublinear | Adaptive monotonicity testing: $n^{1/3}$ versus $\sqrt n$ | open | Implement the hard instances for small $n$ and test adaptive strategies. |
| Game theory | EFX for 4 additive agents | open | SAT-based exhaustive search on 4 agents and 7 to 9 goods. |
| Game theory | Best polynomial-time $\varepsilon$ for approximate Nash | open (about $1/3$) | Find hard instances for descent methods. |
| Boolean functions | $\mathrm{bs}(f) \le O(s(f)^2)$? | open | Search for functions with $\mathrm{bs}/s^2$ large on 6 to 10 variables by local search (exercise 4 gives the tools). |
| Data structures | Dynamic optimality of splay trees (Sleator and Tarjan, 1985) | conjectured | Tango trees are $O(\log\log n)$-competitive (Demaine, Harmon, Iacono and Pătraşcu, 2004); simulate splay against the "greedy" geometric algorithm on structured sequences. |
| Approximation | Metric TSP: improve $1.5 - 10^{-36}$ (Karlin, Klein and Oveis Gharan, 2021) meaningfully; the integrality gap of the subtour LP ($\frac43$ conjectured) | conjectured / open | Compute the subtour LP gap on small instances (dsa-430's project code) and look for families approaching $\frac43$. |
| Complexity | Unique Games Conjecture | conjectured; the 2-to-2 variant proved (Khot, Minzer and Safra, 2018, with Dinur and Kindler) | Read the survey by Khot, "On the Unique Games Conjecture" (2010), then the 2-to-2 overview. |
| Complexity | Graph isomorphism in P | open; quasi-polynomial time proved (Babai, 2016) | Study why group-theoretic recursion stops at quasi-polynomial; individual-refinement lower bounds (Weisfeiler–Leman). |
| Algebraic | $\omega = 2$ for matrix multiplication; deterministic polynomial identity testing | open | Laser-method limits papers (Ambainis, Filmus and Le Gall, 2015) explain why current methods cannot reach 2. |

## From open problem to project

Very few first projects solve a famous problem; nearly all good ones make **partial progress** that is
publishable or at least presentable. The standard moves, roughly in order of difficulty:

1. **Survey and reproduce.** Write the cleanest available proof of the best known result, and reproduce
   its key lemma computationally. This alone often reveals gaps or simplifications.
2. **Special cases.** Restrict the input (planar graphs, bounded degree, two agents, $n \le 10$), the
   model (non-adaptive, comparison-based, one-pass) or the parameter regime.
3. **Conditional results.** Prove "if hypothesis $H$ then $X$", or a fine-grained reduction showing your
   problem is as hard as a known one.
4. **Barriers for a technique.** Show that a family of methods (a class of LP relaxations, a kind of
   tester, the laser method) cannot go beyond some bound. Such results tell everyone where *not* to look.
5. **Computational evidence and counterexamples.** Exact values for small cases, extremal examples,
   or a counterexample to a stronger conjecture.
6. **Improvement of a constant or exponent.** Small improvements on central problems (such as the TSP's
   $10^{-36}$) are valued when the technique is new.

Before investing weeks: search the arXiv and the proceedings for the last three years under several
phrasings, read the most recent paper's open-problems section, and (ideally) ask someone working in the
area whether the question is still open. Keep a research log: what you tried, why it failed, and the
smallest example that broke it. A write-up of partial progress has a fixed shape: the problem and its
status with citations, what was known, your result labelled precisely, its proof or evidence, and what
remains open. The project guide for this module asks for exactly that.

:::warning Common mistakes
1. **Mislabelling status.** Writing "it is known that X" for a conjecture, or "it is open" for something
   settled last year. Check the latest papers, not textbooks.
2. **Mistaking small-case evidence for asymptotics.** Patterns for $n \le 10$ often break; Behrend-type
   phenomena appear only at sizes no computer reaches.
3. **Choosing a problem by fame alone.** P vs NP is a bad first project; a well-chosen special case of a
   recent open question is a good one.
4. **Skipping the literature search.** Many "new" results are in a paper from two years ago under a
   different name. Search by the problem's mathematical content, not just its name.
5. **Over-trusting a single proof sketch.** Lesson-level sketches (including some in this module) omit
   hard details; cite the paper, not the sketch.
6. **Never writing down failures.** A clear record of approaches that fail, and why, is the most useful
   thing you can bring to a discussion with an expert.
:::

:::quiz Quick check
- q: 'Which status describes "the 2-to-2 games conjecture" after 2018?'
  options: ["Proved", "Refuted", "Open", "Proved conditionally on the Unique Games Conjecture"]
  answer: A
  solution: |
    1. Khot, Minzer and Safra, building on work with Dinur and Kindler, proved the 2-to-2 theorem (with imperfect completeness) in 2018.
    2. So its status is **proved**: **A**.
    3. B is wrong: nothing was refuted. C was correct before 2018. D reverses the logic: 2-to-2 is a step towards Unique Games, not a consequence of it.
- q: "In Huang's proof, why does a principal submatrix of $A_n$ on $2^{n-1}+1$ vertices have an eigenvalue at least $\\sqrt n$?"
  options: ["By Cauchy interlacing, since $A_n$ has $2^{n-1}$ eigenvalues equal to $\\sqrt n$", "Because every entry is $\\pm 1$", "Because the hypercube is bipartite", "Because the trace of $A_n$ is 0"]
  answer: A
  solution: |
    1. $A_n^2 = nI$ and trace 0 give eigenvalue $\sqrt n$ with multiplicity $2^{n-1}$.
    2. Interlacing: a principal submatrix of size $m$ of an $N \times N$ symmetric matrix has largest eigenvalue at least $\lambda_{N-m+1}$; with $m = 2^{n-1}+1$ that is $\lambda_{2^{n-1}} = \sqrt n$: **A**.
    3. B, C and D are true facts but none gives the eigenvalue bound by itself.
- q: "Which statements are refuted conjectures? Select all that apply."
  type: multi
  options: ["The Hirsch conjecture", "The randomised $k$-server conjecture ($O(\\log k)$ on every metric)", "The sensitivity conjecture", "The log-rank conjecture"]
  answer: [A, B]
  solution: |
    1. A: Santos's counterexample (2012).
    2. B: Bubeck, Coester and Rabani (2023).
    3. C was proved by Huang (2019), not refuted.
    4. D is open (only a randomised variant, the log-approximate-rank conjecture, was refuted).
    5. So **A and B**.
- q: "A student computes $r_3(N)$ for $N \\le 40$, sees that $r_3(N)/N$ is about $0.35$ and conjectures $r_3(N) \\ge 0.3N$ for all $N$. What is wrong?"
  options: ["Roth's theorem (and Kelley-Meka) says $r_3(N)/N \\to 0$, so the conjecture is false for large $N$", "Nothing; small cases are convincing", "$r_3(N)$ is not monotone", "The density should be computed with $N^2$ in the denominator"]
  answer: A
  solution: |
    1. Roth (1953) proved $r_3(N) = o(N)$, and Kelley and Meka (2023) gave much stronger bounds.
    2. So the density tends to 0 and the conjecture fails for large enough $N$: **A**.
    3. B is the trap this lesson warns about; C is false ($r_3$ is non-decreasing); D is meaningless.
:::

## Exercises

:::exercise [easy] Huang's matrices
Write `huang(n)` returning the $2^n \times 2^n$ NumPy integer matrix $A_n$ defined by $A_1 =
\begin{pmatrix}0&1\\1&0\end{pmatrix}$ and $A_n = \begin{pmatrix}A_{n-1} & I\\ I & -A_{n-1}\end{pmatrix}$.

```python starter
import numpy as np

def huang(n):
    # your code here
    pass
```

```python tests
import numpy as np
for n in range(1, 7):
    A = huang(n)
    N = 2 ** n
    assert A.shape == (N, N) and np.array_equal(A, A.T)
    assert np.array_equal(A @ A, n * np.eye(N, dtype=int)), f"A_{n}^2 should be {n} I"
    for x in range(N):
        for y in range(N):
            assert (A[x, y] != 0) == (bin(x ^ y).count("1") == 1)
```

:::solution
```python
import numpy as np

def huang(n):
    A = np.array([[0, 1], [1, 0]])
    for _ in range(n - 1):
        I = np.eye(len(A), dtype=int)
        A = np.block([[A, I], [I, -A]])
    return A
```
Index $x$ in the upper half has top bit 0 and in the lower half top bit 1; the identity blocks join
$x$ to $x$ with the top bit flipped, which are exactly the hypercube edges in the new direction.
Squaring the block matrix gives $A_{n-1}^2 + I = nI$ on the diagonal blocks and $A_{n-1} - A_{n-1} =
0$ off the diagonal: the minus sign is the whole trick.
:::
:::

:::exercise [easy] Label the claims
Return a dictionary `STATUS` mapping each key to `"proved"`, `"refuted"` or `"open"` (as of this
lesson):

- `"maxflow_almost_linear"`: max flow with polynomially bounded integer capacities in $m^{1+o(1)}$ time.
- `"randomized_k_server"`: an $O(\log k)$-competitive randomised $k$-server algorithm on every metric.
- `"efx_4_additive"`: EFX allocations exist for 4 agents with additive valuations.
- `"sensitivity"`: $\mathrm{bs}(f) \le \mathrm{poly}(s(f))$.
- `"hirsch"`: every $d$-polytope with $n$ facets has diameter at most $n - d$.
- `"omega_2"`: $\omega = 2$.
- `"gi_quasipoly"`: graph isomorphism in quasi-polynomial time.
- `"seth"`: the Strong Exponential Time Hypothesis.

```python starter
STATUS = {
    # your answers here
}
```

```python tests
want = {"maxflow_almost_linear": "proved", "randomized_k_server": "refuted", "efx_4_additive": "open",
        "sensitivity": "proved", "hirsch": "refuted", "omega_2": "open", "gi_quasipoly": "proved",
        "seth": "open"}
assert set(STATUS) == set(want), "answer every key"
for k in want:
    assert STATUS[k] == want[k], f"{k}: not {STATUS[k]}"
```

:::solution
```python
STATUS = {
    "maxflow_almost_linear": "proved",    # Chen, Kyng, Liu, Peng, Probst Gutenberg, Sachdeva 2022
    "randomized_k_server": "refuted",     # Bubeck, Coester, Rabani 2023
    "efx_4_additive": "open",             # proved only up to 3 agents (2020)
    "sensitivity": "proved",              # Huang 2019
    "hirsch": "refuted",                  # Santos 2012
    "omega_2": "open",                    # best bound about 2.371
    "gi_quasipoly": "proved",             # Babai 2016
    "seth": "open",                       # a hypothesis, neither proved nor refuted
}
```
Note that SETH is "open" even though many results are *conditional on* it: a hypothesis is a tool for
proving conditional theorems, and its own status is unresolved. Keep comments like these with every
status claim in your own notes, so you can re-check them later.
:::
:::

:::exercise [medium] Sensitivity and degree
Write `sensitivity(f, n)` and `degree(f, n)` for $f$ given as a list of $2^n$ bits (index $x$ = input
with binary digits $x$). Degree is the largest $|S|$ with non-zero Möbius coefficient $c_S =
\sum_{T \subseteq S}(-1)^{|S|-|T|}f(T)$.

```python starter
def sensitivity(f, n):
    pass

def degree(f, n):
    pass
```

```python tests
import math, random
assert sensitivity([0, 0, 0, 1], 2) == 2 and degree([0, 0, 0, 1], 2) == 2      # AND
assert sensitivity([0, 1, 1, 0], 2) == 2 and degree([0, 1, 1, 0], 2) == 2      # XOR: 0/1 degree is 2
assert degree([1] * 8, 3) == 0 and sensitivity([1] * 8, 3) == 0
OR4 = [int(x > 0) for x in range(16)]
assert sensitivity(OR4, 4) == 4 and degree(OR4, 4) == 4
r = random.Random(0)
for n in [3, 4, 5]:
    for _ in range(300):
        f = [r.randrange(2) for _ in range(2 ** n)]
        assert sensitivity(f, n) >= math.sqrt(degree(f, n)) - 1e-12
```

:::hint
For sensitivity, loop over all $x$ and count $i$ with `f[x] != f[x ^ (1 << i)]`. For the Möbius
transform, for each bit $i$ and each $S$ containing $i$, subtract `c[S ^ (1 << i)]` from `c[S]`.
:::

:::solution
```python
def sensitivity(f, n):
    return max(sum(f[x] != f[x ^ (1 << i)] for i in range(n)) for x in range(2 ** n))

def degree(f, n):
    c = list(f)
    for i in range(n):
        for S in range(2 ** n):
            if S >> i & 1:
                c[S] -= c[S ^ (1 << i)]
    return max((bin(S).count("1") for S in range(2 ** n) if c[S] != 0), default=0)
```
The transform processes one variable at a time, like a fast Fourier transform, in $O(n2^n)$ steps.
XOR has degree 2 as a real polynomial over $\{0,1\}$: $x_1 + x_2 - 2x_1x_2$. The random tests are
Huang's theorem in miniature; a counterexample here would have been front-page news.
:::
:::

:::exercise [medium] Block sensitivity by brute force
Write `block_sensitivity(f, n)`: for each $x$, find the largest number of pairwise disjoint non-empty
blocks $B \subseteq [n]$ (as bitmasks) with $f(x \oplus B) \ne f(x)$, and return the maximum over $x$.
Use the fact that it suffices to consider **minimal** sensitive blocks.

```python starter
def block_sensitivity(f, n):
    # your code here
    pass
```

```python tests
import random
def sens(f, n):
    return max(sum(f[x] != f[x ^ (1 << i)] for i in range(n)) for x in range(2 ** n))
assert block_sensitivity([0, 0, 0, 1], 2) == 2
assert block_sensitivity([0, 1, 1, 0], 2) == 2
# a function with bs > s: OR of two ANDs of two variables, on 4 bits
f = [int((x & 3) == 3 or (x & 12) == 12) for x in range(16)]
assert sens(f, 4) == 2 and block_sensitivity(f, 4) == 2
g = [int(bin(x).count("1") in (2, 3)) for x in range(16)]
assert block_sensitivity(g, 4) >= sens(g, 4)
r = random.Random(1)
for n in [3, 4]:
    for _ in range(200):
        f = [r.randrange(2) for _ in range(2 ** n)]
        s, bs = sens(f, n), block_sensitivity(f, n)
        assert s <= bs <= n
```

:::hint
For a fixed $x$, list all sensitive blocks, keep the minimal ones (no proper sub-block is sensitive),
then find a maximum family of pairwise disjoint ones by recursion: take the smallest unused element's
options, or skip it. With $n \le 4$ there are at most 15 blocks.
:::

:::solution
```python
def block_sensitivity(f, n):
    N = 2 ** n
    best = 0
    for x in range(N):
        sens = [B for B in range(1, N) if f[x ^ B] != f[x]]
        minimal = [B for B in sens if not any(C != B and C & B == C for C in sens)]
        def pack(avail, used):
            options = [B for B in avail if B & used == 0]
            if not options:
                return 0
            B = options[0]
            rest = options[1:]
            return max(1 + pack(rest, used | B), pack(rest, used))
        best = max(best, pack(minimal, 0))
    return best
```
Replacing a sensitive block by a minimal sensitive sub-block keeps the family disjoint, so restricting
to minimal blocks loses nothing and shrinks the search. The recursion tries, for each candidate block,
taking it or not: exponential, but tiny for $n \le 4$. For larger $n$ this is a maximum set packing
problem, which is where local search or an ILP solver comes in for the open problem on $\mathrm{bs}$
versus $s^2$.
:::
:::

:::exercise [hard] Huang's bound, exactly, for small n
Write `min_max_degree(n)` returning the minimum, over all sets $S$ of $2^{n-1}+1$ vertices of $Q_n$,
of the maximum degree of the induced subgraph on $S$. Exhaustive search is fine for $n \le 4$ (there
are $\binom{16}{9} = 11440$ sets for $n = 4$).

```python starter
def min_max_degree(n):
    # your code here
    pass
```

```python tests
import math
vals = {n: min_max_degree(n) for n in [1, 2, 3, 4]}
for n, v in vals.items():
    assert v >= math.sqrt(n), (n, v)
assert vals[1] == 1 and vals[2] == 2 and vals[3] == 2 and vals[4] == 2, vals
```

:::hint
Use `itertools.combinations(range(2 ** n), 2 ** (n - 1) + 1)`. For each set, compute each member's
number of neighbours `x ^ (1 << i)` inside the set. Stop early if you ever find the lower bound
$\lceil\sqrt n\rceil$, since nothing can beat it.
:::

:::solution
```python
import math
from itertools import combinations

def min_max_degree(n):
    N = 2 ** n
    floor_bound = math.ceil(math.sqrt(n))
    best = n
    for S in combinations(range(N), N // 2 + 1):
        s = set(S)
        md = max(sum((x ^ (1 << i)) in s for i in range(n)) for x in S)
        if md < best:
            best = md
            if best == floor_bound:
                break
    return best
```
For $n = 1, 2, 3, 4$ the answers $1, 2, 2, 2$ equal $\lceil\sqrt n\rceil$, so Huang's bound is
exactly tight there. In general the Chung–Füredi–Graham–Seymour construction gives $\lceil\sqrt
n\rceil + 1$, so the exact answer is $\lceil\sqrt n\rceil$ or one more; deciding which, for each $n$,
is a concrete small open-ended question. For $n = 5$ the exhaustive search is already about $3 \times
10^8$ sets, so you need symmetry reduction or a SAT/ILP formulation: a good mini-project.
:::
:::

:::exercise [hard] Three-term progressions, exactly
Write `r3(N)` returning the largest size of a subset of $\{1, \dots, N\}$ with no three-term arithmetic
progression, by backtracking with pruning. It should handle $N = 24$ in a few seconds.

```python starter
def r3(N):
    # your code here
    pass
```

```python tests
from itertools import combinations
def brute(N):
    for k in range(N, 0, -1):
        for S in combinations(range(1, N + 1), k):
            s = set(S)
            if not any((a + c) % 2 == 0 and (a + c) // 2 in s for a, c in combinations(S, 2)):
                return k
    return 0
for N in range(1, 13):
    assert r3(N) == brute(N), N
vals = [r3(N) for N in range(1, 25)]
assert vals[19] == 9 and vals[23] == 10, vals
assert all(vals[i] <= vals[i + 1] <= vals[i] + 1 for i in range(len(vals) - 1)), "grows by at most 1"
for a in range(1, 12):
    for b in range(1, 25 - a):
        assert vals[a + b - 1] <= vals[a - 1] + vals[b - 1], "subadditivity"
```

:::hint
Decide the numbers $1, 2, \dots, N$ in order. When you add $x$, it is the largest chosen number, so the
only progressions it can complete are $(2b - x, b, x)$ with $b$ chosen and $1 \le 2b - x < b$. Prune
when the chosen count plus the numbers left cannot beat the best so far.
:::

:::solution
```python
def r3(N):
    best = [0]
    chosen, present = [], [False] * (N + 2)
    def ok(x):
        return not any(present[2 * b - x] for b in chosen if 1 <= 2 * b - x < b)
    def search(x):
        if len(chosen) + (N - x + 1) <= best[0]:
            return
        if x > N:
            best[0] = len(chosen)
            return
        if ok(x):
            chosen.append(x); present[x] = True
            search(x + 1)
            chosen.pop(); present[x] = False
        search(x + 1)
    search(1)
    return best[0]
```
Each 3-AP is checked exactly once, at its largest element. The tests confirm two structural facts that
are easy to prove: $r_3(N+1) \le r_3(N) + 1$ (remove the largest element), and subadditivity $r_3(a +
b) \le r_3(a) + r_3(b)$ (split $\{1, \dots, a+b\}$ into two intervals, each a translate of a smaller
problem). Subadditivity and Fekete's lemma give that $r_3(N)/N$ converges, and Roth's theorem says the
limit is 0. Computing further (the values are known to $N$ in the low hundreds with much cleverer
search) is a classic exercise in algorithm engineering.
:::
:::

:::summary
- Research results live in STOC, FOCS, SODA and related proceedings and on the arXiv and ECCC; read them in passes, extract the model, main theorem and the one new idea, and mine the open-problems sections.
- Label every claim as proved, conditional, conjectured, open or refuted, with its parameters; most errors in research discussions are mislabelled statuses.
- Huang's 2019 proof of the Sensitivity Conjecture uses a signed hypercube matrix with $A_n^2 = nI$ and Cauchy interlacing to show that $2^{n-1}+1$ vertices of $Q_n$ induce a vertex of degree at least $\sqrt n$, giving $s(f) \ge \sqrt{\deg f}$.
- Conjectures fall too (randomised $k$-server, Hirsch), and old problems move when techniques cross fields (entropy for union-closed sets, spread families for sunflowers and Kahn–Kalai, Kelley–Meka for 3-progressions).
- Computation generates and tests conjectures and finds counterexamples, but small cases can mislead about asymptotics.
- Good projects make partial progress: special cases, conditional results, barriers for techniques, computational evidence, or a cleaner proof, written up with precise status labels.
:::
