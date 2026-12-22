---
title: "The probabilistic method"
minutes: 120
objectives:
  - "Prove the existence of combinatorial objects by showing a random object has the property with positive probability"
  - "Use the expectation argument, and turn it into algorithms by repetition or by the method of conditional expectations"
  - "Apply the alteration (sample-and-repair) method"
  - "Use the second moment method to locate thresholds in random graphs"
  - "State the Lovász Local Lemma and run the Moser-Tardos algorithm that makes it constructive"
---

Colour every edge of the complete graph on $n$ vertices red or blue. Must there be $k$ vertices
whose edges all have the same colour? For $k = 3$ you are forced to make a one-coloured triangle
as soon as $n = 6$; this is the party puzzle "among six people, three are mutual friends or three
are mutual strangers". In 1947 Paul Erdős showed that for $n$ up to about $2^{k/2}$ you can
avoid one-coloured $K_k$'s. His proof does not build the colouring. It shows that a colouring
chosen **at random** works with positive probability, so a good one must exist. More than seventy-five
years later, nobody can write down an explicit colouring that comes close to this size. This lesson is
about that style of argument, the **probabilistic method**: to show that an object with a
property exists, define a probability space of objects and show the property holds with
probability greater than zero. It is a proof technique, and, surprisingly often, an algorithm.

## Existence by counting: Ramsey numbers

The **Ramsey number** $R(k, k)$ is the smallest $n$ such that every red/blue colouring of the
edges of $K_n$ contains a **monochromatic** (one-coloured) copy of $K_k$. Frank Ramsey proved in
1930 that it is finite, and Erdős and Szekeres (1935) showed $R(k,k) \le \binom{2k-2}{k-1} < 4^k$.

:::theorem Erdős's lower bound (1947)
If $\binom{n}{k} 2^{1 - \binom{k}{2}} < 1$, then $R(k,k) > n$. Consequently
$R(k,k) > \lfloor 2^{k/2} \rfloor$ for all $k \ge 3$.
:::

:::proof
Colour each edge of $K_n$ red or blue independently with probability $\tfrac12$ each. For a
$k$-set $S$ of vertices let $A_S$ be the event that all $\binom k2$ edges inside $S$ have one colour.
There are two colours, so $\Pr[A_S] = 2 \cdot 2^{-\binom k2}$. By the union bound,
$$\Pr\Big[\bigcup_S A_S\Big] \le \binom nk 2^{1-\binom k2} < 1.$$
So with positive probability no $A_S$ occurs, and since the probability space is finite, some
colouring has no monochromatic $K_k$. Thus $R(k,k) > n$.

For the consequence, take $n = \lfloor 2^{k/2}\rfloor$. Then $\binom nk \le n^k/k! \le 2^{k^2/2}/k!$ and
$$\binom nk 2^{1-\binom k2} \le \frac{2^{k^2/2}\,2^{1 - k^2/2 + k/2}}{k!} = \frac{2^{1+k/2}}{k!} < 1$$
for $k \ge 3$, since $3! = 6 > 2^{2.5} \approx 5.66$ and the ratio $k!/2^{1+k/2}$ grows with $k$.
:::

Two remarks frame the whole lesson. First, the proof is **non-constructive**: it gives no way to
find the colouring except trying random ones, and checking one colouring takes $\binom nk$ steps,
exponential in $k$. Second, the gap is still open: the lower bound is $2^{k/2}$, and the upper bound,
after decades at essentially $4^k$, was improved only in 2023 by Campos, Griffiths, Morris and
Sahasrabudhe to $(4-\varepsilon)^k$ for a small constant $\varepsilon > 0$. Explicit constructions, even
the best ones from the theory of randomness extractors, are far smaller than $2^{k/2}$.

```python run
from math import comb, floor

def erdos_bound(k):
    """Largest n with C(n,k) * 2^(1 - C(k,2)) < 1, i.e. R(k,k) > n."""
    n = k
    while comb(n + 1, k) * 2 < 2 ** comb(k, 2):   # exact integer arithmetic
        n += 1
    return n

for k in [3, 4, 5, 6, 8, 10, 15, 20]:
    print(f"k = {k:2d}: R(k,k) > {erdos_bound(k):6d}    floor(2^(k/2)) = {floor(2 ** (k / 2)):5d}")
```

For $k = 3, 4$ the bound is weak (the true values are $R(3,3) = 6$ and $R(4,4) = 18$), but its growth
rate is the best known.

## The expectation argument

A random variable cannot always be below its mean. So:

:::important The expectation principle
If $X$ is a random variable with $\mathbb{E}[X] \ge c$, then $\Pr[X \ge c] > 0$: some outcome has
$X \ge c$. Likewise, $\mathbb{E}[X] \le c$ implies $\Pr[X \le c] > 0$.
:::

Combined with **linearity of expectation**, which needs no independence (math-222), this
gives one-line existence proofs.

:::theorem Large cuts and satisfiable formulas
1. Every graph with $m$ edges has a cut (a partition of the vertices into two sides) crossed by at
   least $m/2$ edges.
2. Every 3-CNF formula with $m$ clauses, each on three distinct variables, has an assignment
   satisfying at least $7m/8$ clauses. In particular, every such formula with at most 7 clauses is
   satisfiable.
:::

:::proof
1. Put each vertex on a side by an independent fair coin. An edge is cut when its ends land on
   different sides, with probability $\tfrac12$. By linearity, the expected number of cut edges is
   $m/2$, so some cut has at least $m/2$ edges.
2. Set each variable true or false by a fair coin. A clause on three distinct variables is false
   only if all three literals are false, with probability $\tfrac18$. So the expected number of
   satisfied clauses is $7m/8$. With $m \le 7$ clauses, $7m/8 > m - 1$, and the number satisfied is
   an integer, so some assignment satisfies all $m$.
:::

The constant $7/8$ is remarkable: Johan Håstad proved in 2001 that for any $\varepsilon > 0$ it is
NP-hard to find an assignment satisfying a $(7/8 + \varepsilon)$ fraction of the clauses of a
satisfiable 3-CNF formula. The trivial random assignment is the best polynomial-time algorithm
possible, unless P = NP.

## From existence to algorithms

An existence proof by expectation can usually be made into an algorithm in one of two ways.

**Repetition (Las Vegas).** If a random object is good with probability at least $q$, sampling until
success takes $1/q$ tries in expectation. The expectation argument says the probability is positive,
but how large? For max cut, let $C$ be the cut size and $q = \Pr[C \ge m/2]$. On the complementary
event, $C$ is an integer below $m/2$, so $C \le m/2 - \tfrac12$. Hence
$$\frac m2 = \mathbb{E}[C] \le (1 - q)\Big(\frac m2 - \frac12\Big) + q\,m,$$
which rearranges to $q \ge 1/(m+1)$. So at most $m + 1$ tries are needed in expectation.

**The method of conditional expectations.** Fix the random choices one at a time, each time choosing
the value that does not decrease the **conditional expectation** of the objective given the choices
made so far. Because $\mathbb{E}[X \mid \text{past}]$ is the average of the two conditional
expectations for the next coin, one of them is at least as large, so the conditional expectation
never drops. At the end every choice is fixed and the "expectation" is the actual value, which is
therefore at least the original $\mathbb{E}[X]$. This works whenever the conditional expectations can
be computed efficiently. It is the simplest form of **derandomisation**.

For max cut, conditioning on the sides of the vertices placed so far, the expected cut equals the
edges already cut plus half of the edges not yet decided. Placing vertex $v$ only decides the edges
from $v$ to placed vertices, so the rule is: put $v$ on the side opposite the majority of its
placed neighbours. That is the familiar greedy algorithm, now with a proof that it cuts at least
half the edges.

:::example MAX-3SAT, derandomised
**Problem.** Given a 3-CNF formula with $m$ clauses on distinct variables, find, deterministically,
an assignment satisfying at least $7m/8$ clauses.

**Plan.** Use the method of conditional expectations. For a partial assignment, the conditional
expected number of satisfied clauses is a sum over clauses: a clause already satisfied contributes
1; a clause not yet satisfied with $u$ unset literals contributes $1 - 2^{-u}$ (and 0 if $u = 0$).

**Solution.**

1. Write `cond_exp(clauses, assignment)` computing that sum. Literals are non-zero integers: $+i$
   is $x_i$, $-i$ is $\lnot x_i$ (the DIMACS convention used by SAT solvers).
2. For $i = 1, \dots, n$, try $x_i = $ true and false and keep the one with the larger conditional
   expectation.
3. Check the final count against $7m/8$, on random formulas.

```python run
import random

def cond_exp(clauses, assign):
    total = 0.0
    for c in clauses:
        unset, sat = 0, False
        for lit in c:
            v = assign.get(abs(lit))
            if v is None:
                unset += 1
            elif v == (lit > 0):
                sat = True
                break
        total += 1.0 if sat else 1.0 - 0.5 ** unset if unset else 0.0
    return total

def derandomised_max3sat(clauses, n):
    assign = {}
    for i in range(1, n + 1):
        assign[i] = True
        e_true = cond_exp(clauses, assign)
        assign[i] = False
        e_false = cond_exp(clauses, assign)
        assign[i] = e_true >= e_false
    return assign

rng = random.Random(4)
for n, m in [(10, 60), (30, 200), (50, 400)]:
    clauses = [tuple(v * rng.choice((1, -1)) for v in rng.sample(range(1, n + 1), 3)) for _ in range(m)]
    a = derandomised_max3sat(clauses, n)
    sat = cond_exp(clauses, a)                 # all variables set, so this counts satisfied clauses
    print(f"n={n:2d} m={m:3d}: satisfied {int(sat)} of {m}; 7m/8 = {7 * m / 8:.1f}")
```

**Check.** Every run satisfies at least $7m/8$ clauses, as the proof guarantees, and usually more.
Each call of `cond_exp` scans all $m$ clauses, so this version takes $O(nm)$ time; updating
only the clauses that contain $x_i$ at step $i$ brings it down to $O(n + m)$.
:::

## Alteration: sample, then repair

Sometimes a random object is almost good, with a few defects that can be removed afterwards. This
is the **alteration** (or deletion) method.

:::theorem Independent sets by deletion
A graph with $n$ vertices and average degree $d \ge 1$ has an independent set of size at least
$n/(2d)$.
:::

:::proof
The graph has $m = nd/2$ edges. Keep each vertex independently with probability $p$. Let $X$ be the
number of kept vertices and $Y$ the number of edges with both ends kept: $\mathbb{E}[X] = np$ and
$\mathbb{E}[Y] = mp^2 = ndp^2/2$. Deleting one endpoint of each such edge leaves an independent set
of size at least $X - Y$, and
$$\mathbb{E}[X - Y] = np - \frac{nd}{2}p^2.$$
Choosing $p = 1/d \le 1$ gives $n/(2d)$, and some outcome achieves at least the expectation.
:::

A sharper bound, the **Caro-Wei theorem**, says there is an independent set of size at least
$\sum_v 1/(d(v) + 1)$, which is at least $n/(d+1)$ by convexity. Its probabilistic proof orders the
vertices by a uniformly random permutation and keeps every vertex that comes before all its
neighbours: vertex $v$ is first among itself and its $d(v)$ neighbours with probability
$1/(d(v)+1)$, and the kept set is independent. You will derandomise it in an exercise.

Alteration also proves that graphs of large girth and large chromatic number exist (Erdős, 1959):
sample a random graph with slightly too many edges, then delete a vertex from each short cycle. The
argument is in chapter 3 of Alon and Spencer's *The Probabilistic Method*, the standard reference
for this whole lesson.

## The second moment method

The expectation argument shows that some outcome has $X \ge \mathbb{E}X$. To show that $X > 0$ with
probability close to 1, the mean is not enough: a variable can have a huge mean and still be 0
almost always. The variance closes the gap.

:::theorem The second moment method
If $X \ge 0$ has finite variance and $\mathbb{E}[X] > 0$, then
$$\Pr[X = 0] \le \frac{\operatorname{Var}(X)}{\mathbb{E}[X]^2}
\qquad\text{and, sharper,}\qquad
\Pr[X > 0] \ge \frac{\mathbb{E}[X]^2}{\mathbb{E}[X^2]}.$$
:::

:::proof
The first is Chebyshev: $X = 0$ implies $|X - \mathbb{E}X| \ge \mathbb{E}X$. For the second, by the
Cauchy-Schwarz inequality,
$\mathbb{E}[X]^2 = \mathbb{E}[X\,\mathbf{1}\{X > 0\}]^2 \le \mathbb{E}[X^2]\,\Pr[X > 0]$.
:::

Together with the **first moment method**, $\Pr[X > 0] \le \mathbb{E}[X]$ for integer $X \ge 0$
(Markov), this locates **thresholds**: the edge probability at which a random graph suddenly acquires
a property.

The **Erdős-Rényi random graph** $G(n, p)$ has $n$ vertices and includes each of the $\binom n2$
possible edges independently with probability $p$.

:::example When do triangles appear?
**Problem.** Show that $G(n, p)$ has a triangle with probability tending to 0 if $np \to 0$, and
tending to 1 if $np \to \infty$. Then look at $p = c/n$ by simulation.

**Plan.** Let $X$ count triangles, $X = \sum_T \mathbf{1}_T$ over the $\binom n3$ vertex triples.
Use the first moment for the lower regime and the second moment for the upper one.

**Solution.**

1. $\mathbb{E}[X] = \binom n3 p^3 \le (np)^3/6$. If $np \to 0$ then $\Pr[X > 0] \le \mathbb{E}[X] \to 0$.
2. For the variance, $\operatorname{Var}(X) = \sum_{T, T'} \operatorname{Cov}(\mathbf 1_T, \mathbf 1_{T'})$.
   Triangles sharing no edge use disjoint edge sets, so they are independent and their covariance is 0.
   For $T = T'$ the term is at most $p^3$. Pairs sharing exactly one edge (two vertices) number
   $\binom n3 \cdot 3(n-3)$, and each has covariance at most $\mathbb{E}[\mathbf 1_T \mathbf 1_{T'}] = p^5$.
3. So $\operatorname{Var}(X) \le \mathbb{E}[X] + 3(n-3)\binom n3 p^5$, and
   $$\frac{\operatorname{Var}(X)}{\mathbb{E}[X]^2} \le \frac{1}{\mathbb{E}[X]} + \frac{3(n-3)}{\binom n3 p}
   = O\Big(\frac{1}{(np)^3}\Big) + O\Big(\frac{1}{n^2 p}\Big),$$
   which tends to 0 when $np \to \infty$. So $\Pr[X = 0] \to 0$.
4. At $p = c/n$ the count is approximately Poisson with mean $c^3/6$, so
   $\Pr[\text{no triangle}] \approx e^{-c^3/6}$. Simulate to compare.

```python run
import numpy as np

def has_triangle(n, p, rng):
    A = np.triu(rng.random((n, n)) < p, 1)
    A = A | A.T                              # boolean adjacency matrix
    u, v = np.nonzero(np.triu(A, 1))         # the edges
    return bool(np.any(A[u] & A[v]))         # does some edge have a common neighbour?

rng = np.random.default_rng(0)
n, trials = 200, 300
print("  c    simulated P[no triangle]   exp(-c^3/6)")
for c in [0.5, 1.0, 1.5, 2.0, 3.0]:
    none = np.mean([not has_triangle(n, c / n, rng) for _ in range(trials)])
    print(f"{c:4.1f}        {none:.3f}                {np.exp(-c ** 3 / 6):.3f}")
```

**Check.** The simulated probabilities track $e^{-c^3/6}$ closely, falling from about 0.98 at $c = 0.5$
to about 0.01 at $c = 3$. The transition happens on the scale $p = \Theta(1/n)$, as the two moment
arguments predicted: $1/n$ is the **threshold** for triangles.
:::

The same two arguments, with more bookkeeping, find the thresholds for every fixed subgraph and for
connectivity ($p = \ln n / n$); they also show that the maximum load in lesson 1's balls-in-bins
problem really is of order $\log n/\log\log n$.

## The Lovász Local Lemma

The union bound needs the bad events' probabilities to sum to less than 1. Independence gives
another route: if the bad events are independent and each has probability below 1, avoiding all of
them has positive (if tiny) probability. The **Lovász Local Lemma** (LLL) interpolates: it allows
many bad events, provided each depends on only a few others.

:::theorem Lovász Local Lemma, symmetric form (Erdős and Lovász, 1975)
Let $A_1, \dots, A_m$ be events with $\Pr[A_i] \le p$ for all $i$, such that each $A_i$ is mutually
independent of all but at most $d$ of the other events. If $e\,p\,(d+1) \le 1$, then
$\Pr\big[\bigcap_i \overline{A_i}\big] > 0$.
:::

The number of events $m$ does not appear. For a $k$-CNF formula in which every clause has $k$ distinct
variables, the bad event "clause $C$ is false" has probability $2^{-k}$ under a uniform random
assignment, and it depends only on the clauses that share a variable with $C$. So:

:::theorem Satisfiability from the LLL
A $k$-CNF formula in which every clause shares variables with at most $d$ other clauses, where
$e\,2^{-k}(d+1) \le 1$, is satisfiable.
:::

For years the LLL was purely existential, since the probability it guarantees can be exponentially
small. In 2010 Robin Moser and Gábor Tardos found a startlingly simple algorithm: start from a random
assignment; while some clause is false, pick one and **resample** its variables with fresh coins. They
proved that, under the LLL condition, the expected total number of resamplings is at most $m/d$.

```python run
import random

def moser_tardos(clauses, n, rng, max_steps=10**6):
    x = [None] + [rng.random() < 0.5 for _ in range(n)]
    is_false = lambda c: all(x[abs(l)] != (l > 0) for l in c)
    steps = 0
    while steps < max_steps:
        bad = [c for c in clauses if is_false(c)]
        if not bad:
            return x, steps
        for v in rng.choice(bad):              # resample one violated clause
            x[abs(v)] = rng.random() < 0.5
        steps += 1
    raise RuntimeError("no solution found")

# A 5-CNF in which each variable occurs in at most 3 clauses, so each clause meets
# at most 5 * 2 = 10 others, and e * 2^-5 * 11 = 0.93 <= 1: the LLL applies.
rng = random.Random(1)
n, k, r = 300, 5, 3
load = [0] * (n + 1)
clauses = []
while True:
    avail = [v for v in range(1, n + 1) if load[v] < r]
    if len(avail) < k:
        break
    vs = rng.sample(avail, k)
    for v in vs:
        load[v] += 1
    clauses.append(tuple(v * rng.choice((1, -1)) for v in vs))
x, steps = moser_tardos(clauses, n, rng)
print(len(clauses), "clauses; satisfied after", steps, "resamplings")
print("all clauses true:", all(any(x[abs(l)] == (l > 0) for l in c) for c in clauses))
```

:::aside Going deeper: why resampling terminates
Moser and Tardos's proof builds, for each resampling step, a **witness tree** recording which earlier
resamplings could have influenced it, and shows that a given tree appears with probability at most the
product of the event probabilities on it. Summing over trees, a branching-process count bounded by the
LLL condition, gives the expected number of steps. The **entropy compression** argument, popularised by
Terence Tao, explains the same fact information-theoretically: if the algorithm ran for long, its log of
resampled clauses would compress the random bits it used, which is impossible. Both are worth reading;
the algorithmic LLL is now a standard tool for scheduling, colouring and routing problems.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Positive probability is not high probability.** The Ramsey proof gives probability just above 0
   when the union bound is nearly 1. To turn existence into a fast algorithm you must also bound the
   success probability from below, as we did for max cut.
2. **Using the first moment to prove existence.** $\mathbb{E}[X] \to \infty$ does **not** imply
   $\Pr[X > 0] \to 1$; the mean may come from rare outcomes with huge $X$. That is exactly why the
   second moment is needed.
3. **Miscounting dependencies in the LLL.** $d$ counts the events an event is *not* independent of.
   Two clauses that share a variable are dependent even if one has $x$ and the other $\lnot x$.
   Pairwise independence is not enough; the condition is mutual independence from the rest.
4. **Forgetting the distinct-variables assumption.** A "3-clause" like $(x \lor x \lor y)$ is false
   with probability $\tfrac14$, not $\tfrac18$, and the $7/8$ guarantee fails for it.
5. **Computing a conditional expectation wrongly.** Once any literal of a clause is true, the clause
   contributes 1 whatever its unset literals are; scoring it $1 - 2^{-u}$ undercounts, and the greedy
   choice can then lower the true conditional expectation. Write the cases out and test them.
:::

:::quiz Quick check
- q: "A graph has 21 edges. What does the expectation argument guarantee about its maximum cut?"
  options: ["At least 11 edges are cut by some partition", "At least 10.5, so at least 10", "Exactly 21 edges can be cut", "Nothing, because the graph might not be bipartite"]
  answer: A
  solution: |
    1. A random partition cuts each edge with probability 1/2, so the expected cut is 21/2 = 10.5.
    2. Some partition cuts at least 10.5 edges, and cut sizes are integers, so at least **11**: **A**.
    3. B forgets the integrality step; C is true only for bipartite graphs; D is wrong because the argument works for every graph.
- q: "For which statement is the second moment method (rather than the first) needed?"
  options: ["$G(n, p)$ contains a triangle with probability tending to 1 when $np \\to \\infty$", "$G(n, p)$ is triangle-free with probability tending to 1 when $np \\to 0$", "Every graph has a cut of size $m/2$", "$R(k,k) > 2^{k/2}$"]
  answer: A
  solution: |
    1. To show $X > 0$ with high probability we need $\mathrm{Var}(X)/\mathbb{E}[X]^2 \to 0$: the second moment method. That is **A**.
    2. B needs only $\Pr[X > 0] \le \mathbb{E}[X] \to 0$, the first moment method.
    3. C uses the expectation argument, and D uses a union bound.
- q: "In the symmetric Lovász Local Lemma for a $k$-CNF formula, which condition guarantees satisfiability?"
  options:
    - '$e\,2^{-k}(d+1) \le 1$, where $d$ bounds how many other clauses each clause shares a variable with'
    - '$m\,2^{-k} < 1$, where $m$ is the number of clauses'
    - 'Every variable appears in at most $k$ clauses'
    - 'The clauses are pairwise independent'
  answer: A
  solution: |
    1. Each bad event (a false clause) has probability $p = 2^{-k}$ and depends on at most $d$ others, so $e p (d+1) \le 1$ is the LLL condition: **A**.
    2. B is the union-bound condition, which also suffices but depends on $m$; it is not the local lemma.
    3. C gives $d \le k(k-1)$, which meets the LLL condition only for large enough $k$ (it fails for $k = 3$), so it is not the general condition; D is not the hypothesis of the LLL.
- q: "Which of these are standard ways to turn a probabilistic existence proof into an algorithm? Select all that apply."
  type: multi
  options: ["Repeat the random experiment, after bounding the success probability below", "The method of conditional expectations", "The Moser-Tardos resampling algorithm, for LLL arguments", "Take the expected object, which always has the property"]
  answer: [A, B, C]
  solution: |
    1. A is the Las Vegas route; it needs a lower bound on the success probability (for max cut, $1/(m+1)$).
    2. B fixes choices one at a time without lowering the conditional expectation.
    3. C makes the local lemma constructive.
    4. D is not meaningful: there is no "expected graph" with the property in general; the expectation is a number, not an object.
:::

## Exercises

:::exercise [easy] Erdős's Ramsey bound
Write `erdos_n(k)` returning the largest $n$ with $\binom nk 2^{1-\binom k2} < 1$. Use exact integer
arithmetic (Python's `math.comb`), not floats.

```python starter
from math import comb

def erdos_n(k):
    pass
```

```python tests
from math import comb, floor
assert erdos_n(3) == 3 and erdos_n(4) == 6, (erdos_n(3), erdos_n(4))
for k in range(3, 26):
    n = erdos_n(k)
    assert comb(n, k) * 2 < 2 ** comb(k, 2), "bound must hold at n"
    assert comb(n + 1, k) * 2 >= 2 ** comb(k, 2), "n must be the largest"
    assert n >= floor(2 ** (k / 2)), "the corollary R(k,k) > 2^(k/2)"
```

:::solution
```python
from math import comb

def erdos_n(k):
    n = k - 1
    while comb(n + 1, k) * 2 < 2 ** comb(k, 2):
        n += 1
    return n
```
The condition $\binom nk 2^{1-\binom k2} < 1$ is the same as $2\binom nk < 2^{\binom k2}$, which is an
exact integer comparison. $\binom nk$ increases with $n$ (for $n \ge k$), so we walk up until the next
value fails. For $k = 3$ the bound gives $R(3,3) > 3$, while the truth is 6: the union bound is crude
for small $k$, but the method gives the best known growth rate.
:::
:::

:::exercise [easy] A Las Vegas max cut
Write `half_cut(n, edges, rng)` that repeatedly assigns each vertex a random side (0 or 1) with
`rng.random() < 0.5`, until the partition cuts at least half the edges, and returns the list of
sides. The analysis above guarantees an expected number of tries of at most $m + 1$.

```python starter
import random

def half_cut(n, edges, rng):
    pass
```

```python tests
import random
rng = random.Random(3)
for trial in range(20):
    n = rng.randint(2, 25)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.4]
    side = half_cut(n, edges, rng)
    assert len(side) == n
    cut = sum(side[u] != side[v] for u, v in edges)
    assert 2 * cut >= len(edges), "the cut must contain at least half the edges"
```

:::solution
```python
import random

def half_cut(n, edges, rng):
    while True:
        side = [int(rng.random() < 0.5) for _ in range(n)]
        cut = sum(side[u] != side[v] for u, v in edges)
        if 2 * cut >= len(edges):
            return side
```
Each try succeeds with probability at least $1/(m+1)$, by the inequality
$m/2 = \mathbb{E}[C] \le (1-q)(m/2 - 1/2) + qm$. In practice the cut size is concentrated around $m/2$
and succeeds about half the time, so the loop ends after a couple of tries. Comparing `2 * cut` with
`len(edges)` avoids fractions.
:::
:::

:::exercise [medium] Greedy cut by conditional expectations
Write `greedy_cut(n, edges)` that places vertices $0, 1, \dots, n-1$ in order, putting each on the side
that cuts more of its edges to already-placed vertices (ties to side 0). Prove it cuts at least
$m/2$ edges, and check it.

```python starter
def greedy_cut(n, edges):
    pass
```

```python tests
import random
rng = random.Random(5)
for trial in range(30):
    n = rng.randint(1, 40)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < rng.random()]
    side = greedy_cut(n, edges)
    cut = sum(side[u] != side[v] for u, v in edges)
    assert 2 * cut >= len(edges), (n, len(edges), cut)
assert greedy_cut(3, [(0, 1), (1, 2), (0, 2)]) in ([0, 1, 0], [0, 1, 1]), "a triangle"
```

:::hint
Build an adjacency list. For vertex $v$, count its placed neighbours on side 0 and on side 1, and put $v$
on the less crowded side. For the proof, write the conditional expectation of the cut as "edges already
decided and cut" plus "half the undecided edges".
:::

:::solution
```python
def greedy_cut(n, edges):
    adj = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    side = [None] * n
    for v in range(n):
        on0 = sum(1 for w in adj[v] if side[w] == 0)
        on1 = sum(1 for w in adj[v] if side[w] == 1)
        side[v] = 1 if on0 > on1 else 0
    return side
```
**Proof.** After placing a set $P$ of vertices with the rest random, the conditional expected cut is
$\text{cut}(P) + \tfrac12 \cdot \#\{\text{edges with an end outside } P\}$. Placing $v$ decides its $a$ edges
to placed neighbours: choosing the side opposite the majority cuts at least $a/2$ of them, so the
conditional expectation does not drop. It starts at $m/2$ and ends at the actual cut. Equivalently:
each edge is decided exactly once, when its later endpoint is placed, and at least half of the edges
decided at each step are cut.
:::
:::

:::exercise [medium] The Caro-Wei bound, deterministically
Write `min_degree_greedy(n, edges)` returning an independent set built by repeatedly choosing a
vertex of minimum degree in the remaining graph, adding it to the set, and deleting it and its
neighbours. Prove that the result has size at least $\sum_v 1/(d(v) + 1)$, with degrees in the original
graph, and check it.

```python starter
def min_degree_greedy(n, edges):
    pass
```

```python tests
import random
rng = random.Random(11)
for trial in range(30):
    n = rng.randint(1, 50)
    edges = {(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.2}
    I = min_degree_greedy(n, list(edges))
    assert len(set(I)) == len(I)
    assert all((u, v) not in edges and (v, u) not in edges for u in I for v in I if u != v), "not independent"
    deg = [0] * n
    for u, v in edges:
        deg[u] += 1; deg[v] += 1
    assert len(I) >= sum(1 / (d + 1) for d in deg) - 1e-9, "Caro-Wei bound"
```

:::hint
Keep a set of remaining vertices and their neighbour sets. For the proof, give each original vertex
weight $1/(d(v)+1)$ and show that each greedy step removes total weight at most 1, using the current
degrees and the fact that degrees only fall as vertices are deleted.
:::

:::solution
```python
def min_degree_greedy(n, edges):
    nbrs = {v: set() for v in range(n)}
    for u, v in edges:
        nbrs[u].add(v)
        nbrs[v].add(u)
    alive = set(range(n))
    chosen = []
    while alive:
        v = min(alive, key=lambda x: (len(nbrs[x] & alive), x))
        chosen.append(v)
        alive -= nbrs[v] | {v}
    return chosen
```
**Proof.** Let $d'(u)$ be degrees in the current remaining graph, so $d'(u) \le d(u)$ and
$1/(d(u)+1) \le 1/(d'(u)+1)$. A step picks $v$ of minimum current degree $\delta = d'(v)$ and removes
$v$ and its $\delta$ neighbours, each of current degree at least $\delta$. The removed vertices have
total weight $\sum 1/(d(u)+1) \le \sum 1/(d'(u)+1) \le (\delta + 1)\cdot\frac1{\delta+1} = 1$. Every
vertex is removed in some step, so the number of steps, which is $|I|$, is at least the total weight
$\sum_v 1/(d(v)+1)$. This derandomises the random-permutation proof.
:::
:::

:::exercise [hard] Exact triangle moments
For $G(n, p)$ and $X$ the number of triangles, derive $\mathbb{E}[X^2]$ by classifying ordered pairs of
vertex triples by how many vertices they share (3, 2, 1 or 0). Write `triangle_moments(n, p)` returning
`(EX, EX2)` exactly. The tests compare it with a brute-force enumeration of all graphs on 5 vertices and
check the Paley-Zygmund bound $\Pr[X > 0] \ge \mathbb{E}[X]^2/\mathbb{E}[X^2]$.

```python starter
from math import comb

def triangle_moments(n, p):
    pass
```

```python tests
import itertools
from math import comb

def brute(n, p):
    pairs = list(itertools.combinations(range(n), 2))
    triples = list(itertools.combinations(range(n), 3))
    EX = EX2 = P_pos = 0.0
    for mask in range(1 << len(pairs)):
        E = {pairs[i] for i in range(len(pairs)) if mask >> i & 1}
        w = p ** len(E) * (1 - p) ** (len(pairs) - len(E))
        X = sum((a, b) in E and (a, c) in E and (b, c) in E for a, b, c in triples)
        EX += w * X; EX2 += w * X * X; P_pos += w * (X > 0)
    return EX, EX2, P_pos

for n, p in [(4, 0.5), (5, 0.3), (5, 0.7)]:
    EX, EX2 = triangle_moments(n, p)
    bEX, bEX2, ppos = brute(n, p)
    assert abs(EX - bEX) < 1e-9 and abs(EX2 - bEX2) < 1e-9, (n, p, EX, bEX, EX2, bEX2)
    assert EX ** 2 / EX2 <= ppos + 1e-12, "Paley-Zygmund"
EX, EX2 = triangle_moments(1000, 0.01)
assert abs(EX - comb(1000, 3) * 1e-6) < 1e-6
```

:::hint
A pair sharing 3 vertices is one triangle: probability $p^3$. Sharing 2 vertices means one common edge
and 5 edges in total: $p^5$; for a fixed $T$ there are $3(n-3)$ such $T'$. Sharing 1 vertex or none, the
two triangles have 6 distinct edges: $p^6$, and there are $3\binom{n-3}{2}$ and $\binom{n-3}{3}$ such
$T'$ respectively.
:::

:::solution
```python
from math import comb

def triangle_moments(n, p):
    t = comb(n, 3)
    EX = t * p ** 3
    EX2 = t * (p ** 3 + 3 * (n - 3) * p ** 5
               + (3 * comb(n - 3, 2) + comb(n - 3, 3)) * p ** 6)
    return EX, EX2
```
$X^2 = \sum_{T, T'} \mathbf 1_T \mathbf 1_{T'}$, and $\mathbb{E}[\mathbf 1_T\mathbf 1_{T'}] = p^{|E(T)\cup E(T')|}$.
Two triples sharing exactly two vertices share exactly one edge, so the union has 5 edges; sharing at
most one vertex, they share no edge, so the union has 6. Counting partners for a fixed $T$:
$1$, $3(n-3)$, $3\binom{n-3}2$ and $\binom{n-3}3$, which sum to $\binom n3$, a useful check. The brute-force
enumeration over all $2^{10}$ graphs on 5 vertices confirms the formula exactly, and the Paley-Zygmund
bound sits below the true $\Pr[X > 0]$, as the Cauchy-Schwarz proof promises.
:::
:::

:::exercise [hard] Hypergraph 2-colouring with Moser-Tardos
A $k$-uniform hypergraph is a list of edges, each a set of $k$ vertices. It is **2-colourable** (has
**property B**) if the vertices can be coloured red/blue with no monochromatic edge. Show with the LLL
that if every edge meets at most $d$ other edges and $e\,2^{1-k}(d+1) \le 1$, a 2-colouring exists. Then
write `two_colour(n, edges, rng)` that finds one with Moser-Tardos resampling and returns a list of
colours (0/1) for vertices $0..n-1$.

```python starter
import random

def two_colour(n, edges, rng):
    pass
```

```python tests
import random, math
rng = random.Random(8)
for trial in range(5):
    n, k, r = 400, 8, 6
    load = [0] * n
    edges = []
    while True:
        avail = [v for v in range(n) if load[v] < r]
        if len(avail) < k:
            break
        e = rng.sample(avail, k)
        for v in e:
            load[v] += 1
        edges.append(e)
    d = k * (r - 1)
    assert math.e * 2 ** (1 - k) * (d + 1) <= 1, "instance satisfies the LLL condition"
    col = two_colour(n, edges, rng)
    assert len(col) == n
    assert all(len({col[v] for v in e}) == 2 for e in edges), "an edge is monochromatic"
```

:::hint
The bad event for edge $e$ is "all $k$ vertices get the same colour", with probability $2 \cdot 2^{-k}$.
It is determined by the colours of $e$'s vertices, so it is mutually independent of all edges disjoint
from $e$. For the algorithm, mirror the Moser-Tardos code for $k$-SAT above.
:::

:::solution
**Existence.** Colour uniformly at random. $\Pr[A_e] = 2^{1-k} =: p$, and $A_e$ is mutually independent
of the events of edges disjoint from $e$, so $d$ is as given; $e\,p\,(d+1) \le 1$ is the LLL condition.

```python
import random

def two_colour(n, edges, rng):
    col = [int(rng.random() < 0.5) for _ in range(n)]
    def mono(e):
        return len({col[v] for v in e}) == 1
    while True:
        bad = [e for e in edges if mono(e)]
        if not bad:
            return col
        for v in rng.choice(bad):
            col[v] = int(rng.random() < 0.5)
```
In the test, each vertex lies in at most $r = 6$ edges, so an edge meets at most $k(r-1) = 40$ others,
and $e \cdot 2^{-7} \cdot 41 \approx 0.87 \le 1$. Moser and Tardos guarantee an expected number of
resamplings of at most about $m/d$; in practice the first random colouring has only a handful of
monochromatic edges and a few resamplings fix them. Rescanning all edges each step is $O(mk)$ per step;
a real implementation keeps a set of violated edges and updates only the edges touching resampled
vertices.
:::
:::

:::summary
- The **probabilistic method** proves existence by showing that a random object has the property with **positive probability**.
- **Union bound**: if the bad events' probabilities sum to less than 1, all can be avoided; this gives Erdős's $R(k,k) > 2^{k/2}$.
- **Expectation argument**: some outcome is at least the mean; with linearity this gives cuts of size $m/2$ and 3-SAT assignments satisfying $7m/8$ of the clauses.
- Existence becomes an algorithm by **repetition** (bound the success probability below) or by the **method of conditional expectations** (derandomisation).
- **Alteration**: sample an almost-good object and repair its defects; it gives independent sets of size $n/(2d)$, and Caro-Wei sharpens it to $\sum_v 1/(d(v)+1)$.
- **Second moment method**: $\Pr[X = 0] \le \operatorname{Var}X/(\mathbb{E}X)^2$; together with the first moment it locates thresholds, such as $p = 1/n$ for triangles in $G(n,p)$.
- The **Lovász Local Lemma** handles many rare, locally dependent bad events ($e\,p\,(d+1) \le 1$), and **Moser-Tardos resampling** finds the promised object efficiently.
:::
