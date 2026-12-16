---
title: "Randomised algorithms"
minutes: 90
objectives:
  - "Distinguish Las Vegas from Monte Carlo algorithms and analyse expected running time over an algorithm's own random choices"
  - "Prove that randomised quickselect runs in expected linear time"
  - "Verify matrix products with Freivalds' algorithm and bound its error"
  - "Analyse Karger's contraction algorithm for minimum cuts and amplify success probabilities by repetition"
---

You have just multiplied two $3{,}000 \times 3{,}000$ matrices on a cluster, and a colleague
sends you their result $C$. Is $AB = C$? Recomputing the product takes $2.7 \times 10^{10}$
multiplications. Here is a better plan: pick a random vector $r$ of 0s and 1s, and compare
$A(Br)$ with $Cr$. That is three matrix-vector products, about $2.7 \times 10^7$
multiplications, a thousand times faster. If the answers differ, $C$ is certainly wrong. If
they agree, $C$ is right *with probability at least one half*; repeat twenty times and
the chance of being fooled is below one in a million. This is Freivalds' algorithm (1977),
and it is typical of this lesson: by tossing coins, an algorithm can be simpler, faster or
both, while its errors stay under precise mathematical control. You will meet three more:
a selection algorithm, a minimum-cut algorithm that never looks at a flow, and a primality
test that secures most of the internet's key exchanges.

## Las Vegas and Monte Carlo

A **randomised algorithm** is allowed to make random choices (in Python, calls to the
`random` module) while it runs. Its behaviour on a fixed input is then a random variable.
There are two kinds of guarantee.

* A **Las Vegas** algorithm always returns a correct answer, but its *running time* is
  random. We bound its **expected running time**. Quicksort with random pivots (dsa-231
  lesson 2) is the classic example: always sorted, expected $2n \ln n$ comparisons.
* A **Monte Carlo** algorithm runs within a fixed time bound, but its *answer* may be wrong
  with some small probability. We bound its **error probability**. Freivalds' check is one:
  it may say "correct" for a wrong product.

A Monte Carlo algorithm for a yes/no question has **one-sided error** if one of its answers
is always right (Freivalds' "different" is never wrong) and **two-sided error** if both
answers can be wrong.

The crucial point is *where the randomness lives*. The probability is over the algorithm's
own coin flips, and the guarantee holds **for every input**. This is different from
**average-case analysis**, which assumes the inputs are random. Deterministic quicksort
with the first element as pivot is fast "on average" but takes quadratic time on sorted
input, and an adversary can always supply sorted input. Random pivots cannot be anticipated:
no input is bad. That is why randomised algorithms are the standard defence against
adversarial inputs, as lesson 6 shows for hash tables.

The two kinds convert into each other:

* **Las Vegas to Monte Carlo.** Run the algorithm for $2\,E[T]$ steps and give up if it has
  not finished. By **Markov's inequality** (math-222 lesson 5),
  $\Pr[T \ge 2\,E[T]] \le 1/2$, so this fails with probability at most $1/2$.
* **Monte Carlo to Las Vegas.** If you can *check* an answer quickly, repeat until the check
  passes. If each try succeeds with probability $p$, the number of tries is geometric
  (math-222 lesson 4) with expectation $1/p$.

## Expected linear-time selection

The **selection problem** asks for the $k$-th smallest of $n$ numbers (the median, when
$k = \lfloor n/2 \rfloor$). Sorting gives $O(n \log n)$; **quickselect** (Tony Hoare, 1961)
does better. Pick a pivot uniformly at random, partition into the elements smaller than,
equal to and larger than it, and recurse into the *one* part that contains the answer.

```python run
import random

def quickselect(a, k, rng=random):
    """The k-th smallest element of a (k = 0 is the minimum). Expected O(n)."""
    comparisons = 0
    while True:
        pivot = rng.choice(a)
        smaller = [x for x in a if x < pivot]
        equal = [x for x in a if x == pivot]
        larger = [x for x in a if x > pivot]
        comparisons += len(a)                  # one comparison per element, roughly
        if k < len(smaller):
            a = smaller
        elif k < len(smaller) + len(equal):
            return pivot, comparisons
        else:
            k -= len(smaller) + len(equal)
            a = larger

rng = random.Random(1)
data = [rng.randint(0, 10**6) for _ in range(100_001)]
median, comps = quickselect(data, len(data) // 2, rng)
print("median:", median, " check:", sorted(data)[len(data) // 2])
print("elements examined: %d = %.2f n" % (comps, comps / len(data)))
```

In the worst case every pivot is the largest element and the work is quadratic. But that
needs a long run of very unlucky coin flips.

:::theorem Quickselect runs in expected linear time
On any input of $n$ elements, randomised quickselect examines at most $8n$ elements in
expectation.
:::

:::proof
Call a pivot **good** if it lies in the middle half of the current list, so at least a
quarter of the elements are smaller and at least a quarter larger. Then whichever part we
recurse into has at most $\frac34$ of the current size. A uniformly random pivot is good
with probability at least $\frac12$.

Say the algorithm is in **phase** $j$ while the current size is in
$\big((\frac34)^{j+1} n, (\frac34)^j n\big]$. A good pivot ends the phase, so the number of
pivots chosen in phase $j$ is at most a geometric random variable with success probability
$\frac12$, which has expectation 2. Each pivot in phase $j$ examines at most $(\frac34)^j n$
elements. By linearity of expectation (math-222 lesson 3),
$$E[\text{elements examined}] \le \sum_{j \ge 0} 2 \left(\tfrac34\right)^j n
= 2n \cdot \frac{1}{1 - 3/4} = 8n.$$
:::

A more careful indicator-variable count, like the one for quicksort in dsa-231, gives about
$2(1 + \ln 2)n \approx 3.4n$ comparisons for the median on average. The run above examined
about $2.2n$ elements; single runs vary around that average, and none comes near the
worst case. (There is also a
*deterministic* linear-time algorithm, the "median of medians" of Blum, Floyd, Pratt, Rivest
and Tarjan, 1973, but its constant is much larger, which is why libraries randomise.)

## Fingerprinting: Freivalds' algorithm

Monte Carlo algorithms shine at **verification**: checking an answer is often much easier
than computing it. Let $A$, $B$, $C$ be $n \times n$ matrices. **Freivalds' algorithm**
picks a vector $r \in \{0, 1\}^n$ uniformly at random and reports "equal" if
$A(Br) = Cr$, "different" otherwise. Each product of a matrix with a vector costs $O(n^2)$.

:::theorem Freivalds' error bound
If $AB = C$, the algorithm always reports "equal". If $AB \ne C$, it reports "equal" with
probability at most $\frac12$.
:::

:::proof
Let $D = AB - C$. If $D = 0$ then $Dr = 0$ for every $r$, so it reports "equal". Otherwise
some entry $d_{ij} \ne 0$. Look at entry $i$ of $Dr$:
$$(Dr)_i = d_{ij} r_j + \underbrace{\textstyle\sum_{k \ne j} d_{ik} r_k}_{S}.$$
$S$ depends only on the other coordinates of $r$, which are independent of $r_j$. Fix them,
and hence $S$. Then $(Dr)_i = 0$ requires $r_j = -S / d_{ij}$, a single value, and $r_j$ is
0 or 1 with probability $\frac12$ each, so at most one of the two choices gives zero.
Hence $\Pr[(Dr)_i = 0] \le \frac12$, and reporting "equal" needs $Dr = 0$, which is at
least as unlikely.
:::

Running $t$ independent trials and reporting "equal" only if all agree has error at most
$2^{-t}$, in $O(tn^2)$ time.

:::example Catching one wrong entry in a million
**Problem.** $A$ and $B$ are random $300 \times 300$ integer matrices and $C$ is their
product with **one** entry changed by 1. How often does a single Freivalds trial notice?
How about 20 trials?

**Plan.** Use integer numpy arrays so arithmetic is exact. Run many single trials and
count detections; then run the 20-trial version.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(7)
n = 300
A = rng.integers(-50, 50, size=(n, n))
B = rng.integers(-50, 50, size=(n, n))
C = A @ B
C_bad = C.copy()
C_bad[123, 45] += 1                     # one wrong entry among 90,000

def freivalds(A, B, C, trials, rng):
    for _ in range(trials):
        r = rng.integers(0, 2, size=A.shape[1])
        if not np.array_equal(A @ (B @ r), C @ r):
            return False                # certainly different
    return True                         # probably equal

print("correct C accepted (20 trials):", freivalds(A, B, C, 20, rng))
caught = sum(not freivalds(A, B, C_bad, 1, rng) for _ in range(2000))
print("single trials that caught the error: %d of 2000 = %.3f" % (caught, caught / 2000))
print("wrong C accepted (20 trials):", freivalds(A, B, C_bad, 20, rng))
```

1. With $D = AB - C_{\text{bad}}$, the only non-zero entry is $d_{123,45} = -1$, so
   $Dr = 0$ exactly when $r_{45} = 0$: probability exactly $\frac12$.
2. The experiment catches the error in about half the single trials, matching the bound
   with equality: the bound is tight.
3. With 20 trials the chance of accepting the wrong $C$ is $2^{-20} < 10^{-6}$.

**Check.** The correct product is always accepted (one-sided error), and the measured
detection rate is close to $0.5$, as the proof predicts for a single wrong entry.
:::

The same idea checks polynomial identities: to test whether two polynomials of degree $d$
are equal, evaluate both at a random point of a large field; by the
**Schwartz-Zippel lemma** they agree by accident with probability at most $d/|F|$. You used
the one-variable case in lesson 3 to bound Rabin-Karp's collisions.

## Karger's minimum cut

A **global minimum cut** of an undirected graph is a smallest set of edges whose removal
disconnects it, with no source or sink specified. Network reliability asks for exactly this.
With lesson 1 you could fix a vertex $s$ and run max flow to every other $t$, $n - 1$ flow
computations. David Karger's 1993 algorithm is startlingly simpler:

1. While more than two vertices remain, pick an edge uniformly at random and **contract**
   it: merge its two endpoints into one vertex, keep all other edges (parallel edges are
   allowed), and delete the edges that became loops.
2. When two vertices remain, the edges between them form a cut. Return it.

Contracting edges in a uniformly random order is the same as running Kruskal's algorithm
(dsa-232 lesson 6) with random edge weights and stopping at two components, so union-find
does all the work:

```python run
import random

def karger_once(n, edges, rng):
    """One run of the contraction algorithm. Returns the size of the cut found."""
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    order = edges[:]
    rng.shuffle(order)                       # random contraction order
    components = n
    for u, v in order:
        if components == 2:
            break
        ru, rv = find(u), find(v)
        if ru != rv:                         # skipping loops keeps the choice uniform
            parent[ru] = rv
            components -= 1
    return sum(1 for u, v in edges if find(u) != find(v))

# two 5-cliques joined by two edges: the minimum cut has size 2
edges = [(i, j) for i in range(5) for j in range(i + 1, 5)]
edges += [(i, j) for i in range(5, 10) for j in range(i + 1, 10)]
edges += [(0, 5), (1, 6)]
rng = random.Random(3)
results = [karger_once(10, edges, rng) for _ in range(2000)]
print("cuts found:", sorted(set(results)))
print("fraction of runs that found the minimum: %.3f" % (results.count(2) / len(results)))
print("guaranteed at least 2/(n(n-1)) = %.3f" % (2 / (10 * 9)))
```

Why would random contraction find a *minimum* cut? Because a minimum cut has few edges,
and a random edge is unlikely to be one of them.

:::theorem Karger's success probability
Let $G$ be a connected graph on $n$ vertices and $C$ a particular minimum cut. One run of
the contraction algorithm returns exactly $C$ with probability at least
$\dfrac{2}{n(n-1)} = 1 \big/ \binom{n}{2}$.
:::

:::proof
Let $k = |C|$. Every vertex has degree at least $k$, or the edges around it would be a
smaller cut; so the graph has $m \ge nk/2$ edges. The algorithm returns $C$ if it never
contracts an edge of $C$. The first contraction picks an edge of $C$ with probability
$k/m \le k/(nk/2) = 2/n$.

Contraction never creates new cuts: a cut of the contracted graph is a cut of the original.
So after some contractions avoiding $C$, the graph with $i$ vertices still has minimum cut
$k$ and contains $C$, and the same argument gives probability at most $2/i$ of hitting $C$
next. Multiplying the conditional probabilities of avoiding $C$ at every step,
$$\Pr[\text{return } C] \ge \prod_{i=3}^{n} \left(1 - \frac{2}{i}\right)
= \prod_{i=3}^{n} \frac{i-2}{i}
= \frac{1 \cdot 2 \cdots (n-2)}{3 \cdot 4 \cdots n} = \frac{2}{n(n-1)}.$$
:::

Two lovely consequences. First, since the events "returns $C$" for different minimum cuts
$C$ are disjoint, their probabilities add to at most 1: **a graph has at most $\binom{n}{2}$
minimum cuts**, a purely combinatorial fact proved with probability. Second, the success
probability, though small, can be **amplified**.

:::example How many runs do we need?
**Problem.** For a graph on $n = 50$ vertices, how many independent runs of Karger's
algorithm (keeping the smallest cut found) guarantee failure probability at most
$1/n = 0.02$? Check the result empirically on the two-clique graph and against networkx's
deterministic Stoer-Wagner algorithm.

**Plan.** Each run succeeds with probability $p \ge 2/(n(n-1))$. Use
$1 - p \le e^{-p}$ to bound the probability that $T$ runs all fail.

**Solution.**

1. All $T$ runs fail with probability $(1 - p)^T \le e^{-pT}$.
2. With $T = \binom{n}{2} \ln n$ runs, $pT \ge \ln n$, so failure is at most $e^{-\ln n} = 1/n$.
3. For $n = 50$: $T = 1225 \times \ln 50 \approx 1225 \times 3.91 \approx 4{,}793$ runs.
4. Each run is near-linear with union-find, so the total is about $O(n^2 m \log n)$.

```python run
import math, random
import networkx as nx

def karger_once(n, edges, rng):
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    order = edges[:]
    rng.shuffle(order)
    components = n
    for u, v in order:
        if components == 2:
            break
        ru, rv = find(u), find(v)
        if ru != rv:
            parent[ru] = rv
            components -= 1
    return sum(1 for u, v in edges if find(u) != find(v))

n = 50
print("runs for failure <= 1/n:", math.ceil(math.comb(n, 2) * math.log(n)))

# a random graph built from two dense halves with a few links between them
rng = random.Random(11)
edges = [(u, v) for u in range(n) for v in range(u + 1, n)
         if (u < 25) == (v < 25) and rng.random() < 0.5]
edges += [(rng.randrange(25), rng.randrange(25, 50)) for _ in range(3)]
G = nx.Graph()
G.add_nodes_from(range(n))
G.add_edges_from(edges, weight=1)
print("Stoer-Wagner minimum cut:", nx.stoer_wagner(G)[0])
best = min(karger_once(n, edges, rng) for _ in range(300))
print("best of 300 Karger runs:", best)
```

**Check.** In practice far fewer runs are needed than the worst-case bound (300 here
suffice easily), because real graphs rarely make the bound tight; the bound is what you
can *promise* for every graph. Karger and Stein (1996) improved the idea by contracting only
down to about $n/\sqrt2$ vertices and recursing twice, which raises the success probability
to $\Omega(1/\log n)$ and gives $O(n^2 \log^3 n)$ time overall.
:::

## Amplification and concentration

The two examples show the general recipe for **amplification** by independent repetition.

**One-sided error.** If each run is correct with probability at least $p$ and you can tell
which answer to trust (the smaller cut, or any "different" from Freivalds), then $t$ runs
all fail with probability at most $(1-p)^t \le e^{-pt}$. To reach failure probability
$\delta$, take $t = \lceil \ln(1/\delta) / p \rceil$ runs.

**Two-sided error.** If each run gives the right yes/no answer with probability at least
$\frac12 + \varepsilon$, take a **majority vote** of $t$ runs. Let $X$ be the number of
correct runs, a sum of independent indicators with mean $\mu \ge (\frac12 + \varepsilon)t$.
The majority is wrong only if $X \le t/2$. Chebyshev's inequality would give a bound that
shrinks like $1/t$; much better is the **Chernoff bound**: for a sum $X$ of independent
0/1 random variables with mean $\mu$ and any $0 < \delta < 1$,
$$\Pr[X \le (1 - \delta)\mu] \le e^{-\delta^2 \mu / 2}.$$
Applying it with $(1-\delta)\mu = t/2$ shows the majority errs with probability
$e^{-\Omega(\varepsilon^2 t)}$: the error falls **exponentially** in the number of runs.
Concretely, $t = O(\log(1/\delta)/\varepsilon^2)$ runs bring the error below $\delta$.

```python run
import random, math

def noisy_answer(rng, p_correct=0.6):         # a two-sided-error "algorithm"
    return rng.random() < p_correct           # True means "answered correctly"

rng = random.Random(0)
for t in [1, 11, 51, 101, 201]:
    trials = 4000
    wrong = sum(sum(noisy_answer(rng) for _ in range(t)) <= t // 2 for _ in range(trials))
    print(f"t = {t:3d}: majority wrong in {wrong / trials:.4f} of trials")
```

With each run right only 60% of the time, a vote of 201 runs is almost never wrong. This is
the reason a Monte Carlo algorithm with *any* fixed advantage over guessing is as good as a
correct one in practice, and why complexity theorists treat the class **BPP** of problems
with such algorithms as "efficiently solvable" (theory-280).

:::aside Going deeper: primality, and whether randomness is needed at all
Deciding whether a 2,048-bit number is prime is a daily task for cryptographic key
generation. The **Miller-Rabin test** (Gary Miller, 1976; Michael Rabin, 1980) is a Monte
Carlo algorithm with one-sided error: a prime always passes, and a composite passes one
round with probability at most $\frac14$. It is the hard exercise below. In 2002 Agrawal,
Kayal and Saxena (**AKS**) found a deterministic polynomial-time primality test, but it is
far slower, so practice still uses Miller-Rabin. AKS is part of a broader pattern:
**derandomisation** results suggest, and many researchers conjecture, that $\text{BPP} =
\text{P}$, that is, every efficient randomised algorithm can be made deterministic with
polynomial slow-down. Even if so, the randomised algorithms are usually simpler and faster.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Confusing average case with expected time.** "Expected $O(n)$" for quickselect holds
   for *every* input, over the coin flips. "Average $O(n \log n)$" for first-element
   quicksort holds only over random inputs, and fails on sorted ones.
2. **Reusing the same random choices.** Amplification needs *independent* runs. Re-seeding
   the generator with the same seed each run repeats the same mistake every time.
3. **Trusting the wrong side of one-sided error.** Freivalds' "different" is certain; its
   "equal" is only probable. Karger's smallest cut is an *upper* bound on the minimum cut.
4. **Floating-point fingerprints.** Freivalds with floats compares numbers that carry
   rounding error; use exact integers, a modulus, or a tolerance chosen with care.
5. **Forgetting the dependence on $n$.** Karger's single-run probability is
   $\Theta(1/n^2)$, so a constant number of runs is not enough; you need $\Theta(n^2 \log n)$
   for a high-probability guarantee.
6. **Predictable randomness in adversarial settings.** A fixed seed, or Python's `random`
   when the attacker can observe outputs, lets an adversary predict your choices. Use the
   `secrets` module for cryptographic purposes.
:::

:::quiz Quick check
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["Randomised quicksort is a Las Vegas algorithm", "Freivalds' algorithm has one-sided error", "Karger's algorithm, run once, always returns a minimum cut", "A Las Vegas algorithm with expected time $T$ can be stopped after $2T$ steps to give a Monte Carlo algorithm that fails with probability at most $1/2$"]
  answer: [A, B, D]
  solution: |
    1. A: quicksort always sorts correctly; only its running time is random.
    2. B: if $AB = C$, Freivalds always says "equal", so one of its two answers is never wrong.
    3. C is false: one run finds a particular minimum cut only with probability at least $2/(n(n-1))$.
    4. D is Markov's inequality: $\Pr[T \ge 2E[T]] \le 1/2$.
    5. So the answer is **A, B and D**.
- q: "Freivalds' check has error at most $1/2$ per trial. How many independent trials guarantee error at most $1/1000$?"
  options: ["3", "10", "500", "1000"]
  answer: B
  solution: |
    1. With $t$ trials the error is at most $2^{-t}$.
    2. $2^{-9} = 1/512 > 1/1000$ but $2^{-10} = 1/1024 < 1/1000$.
    3. So **10** trials: **B**. A gives $1/8$; C and D work but are far more than needed.
- q: "In the proof of Karger's bound, why does the graph have at least $nk/2$ edges when its minimum cut is $k$?"
  options: ["Every vertex has degree at least $k$, and the degrees sum to $2m$", "Every edge lies in some minimum cut", "The graph is complete", "Contraction doubles the number of edges"]
  answer: A
  solution: |
    1. The edges around a single vertex form a cut, so each degree is at least the minimum cut $k$.
    2. The sum of degrees is $2m$ (each edge has two ends), so $2m \ge nk$: **A**.
    3. B and C are false in general; D is false: contraction only removes edges (the loops).
- q: "Quickselect calls a pivot good if it lies in the middle half. Why is the expected number of pivots per phase at most 2?"
  options: ["A random pivot is good with probability at least 1/2, and the waiting time for a success with probability 1/2 has expectation 2", "Each phase halves the list", "There are only two pivots per phase by definition", "Bad pivots are skipped"]
  answer: A
  solution: |
    1. Half the elements lie in the middle half, so a uniform pivot is good with probability at least $1/2$, and a good pivot ends the phase.
    2. The number of tries until the first success is geometric, with expectation $1/p \le 2$: **A**.
    3. B is wrong (a good pivot shrinks the list to at most 3/4); C and D are not how the algorithm works.
:::

## Exercises

:::exercise [easy] Freivalds' check
Write `freivalds(A, B, C, trials=20)` for square matrices given as lists of lists of
integers. Return `False` as soon as a random 0/1 vector shows $A(Br) \ne Cr$, and `True` if
all trials agree. Use plain Python (no numpy) and the `random` module.

```python starter
import random

def freivalds(A, B, C, trials=20):
    pass
```

```python tests
import random
random.seed(1)
A = [[1, 2], [3, 4]]
B = [[5, 6], [7, 8]]
C = [[19, 22], [43, 50]]
assert freivalds(A, B, C) is True
assert freivalds(A, B, [[19, 22], [43, 51]]) is False
assert freivalds(A, B, [[0, 0], [0, 0]]) is False
n = 40
A = [[random.randint(-9, 9) for _ in range(n)] for _ in range(n)]
B = [[random.randint(-9, 9) for _ in range(n)] for _ in range(n)]
C = [[sum(A[i][k] * B[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
assert freivalds(A, B, C) is True, "a correct product is always accepted"
C[17][3] += 1
assert freivalds(A, B, C) is False, "missed a wrong entry (chance below one in a million)"
```

:::solution
```python
import random

def freivalds(A, B, C, trials=20):
    n = len(A)
    def mat_vec(M, v):
        return [sum(M[i][k] * v[k] for k in range(n)) for i in range(n)]
    for _ in range(trials):
        r = [random.randint(0, 1) for _ in range(n)]
        if mat_vec(A, mat_vec(B, r)) != mat_vec(C, r):
            return False
    return True
```
Computing $B r$ first and then $A(Br)$ keeps every step a matrix-vector product, $O(n^2)$,
never forming $AB$. A correct product is always accepted; a wrong one survives each trial
with probability at most $1/2$, so 20 trials leave it at most $2^{-20}$.
:::
:::

:::exercise [easy] How many repetitions?
A one-sided-error algorithm succeeds with probability `p` per independent run. Write
`repetitions_needed(p, delta)` returning the smallest whole number $t$ with
$(1 - p)^t \le \delta$, for $0 < p \le 1$ and $0 < \delta < 1$.

```python starter
def repetitions_needed(p, delta):
    pass
```

```python tests
assert repetitions_needed(0.5, 0.001) == 10
assert repetitions_needed(0.1, 0.01) == 44
assert repetitions_needed(1.0, 0.5) == 1, "a sure success needs one run"
assert repetitions_needed(0.5, 0.5) == 1
assert repetitions_needed(0.5, 0.49) == 2
```

:::solution
```python
def repetitions_needed(p, delta):
    t, fail = 0, 1.0
    while fail > delta:
        fail *= (1 - p)
        t += 1
    return t
```
The probability that all $t$ runs fail is $(1-p)^t$, so we multiply until it drops to
$\delta$. A closed form is $t = \lceil \ln \delta / \ln(1 - p) \rceil$, but rounding errors
in floating-point logarithms can make it off by one exactly at the boundary (as in
$p = 0.5$, $\delta = 0.5$), so the loop is the safer way to compute it. For $p = 0.1$:
$0.9^{43} \approx 0.0108 > 0.01$ and $0.9^{44} \approx 0.0097$, so 44.
:::
:::

:::exercise [medium] Quickselect
Write `quickselect(a, k)` returning the `k`-th smallest element of the list `a` (with
`k = 0` the minimum) in expected linear time, using random pivots. Do not sort the list.
It must cope with many repeated values.

```python starter
import random

def quickselect(a, k):
    pass
```

```python tests
import random
rng = random.Random(4)
for _ in range(500):
    a = [rng.randint(0, 20) for _ in range(rng.randint(1, 40))]
    k = rng.randrange(len(a))
    assert quickselect(a, k) == sorted(a)[k], (a, k)
big = [rng.random() for _ in range(100_000)]
assert quickselect(big, 50_000) == sorted(big)[50_000]
same = [7] * 50_000
assert quickselect(same, 25_000) == 7, "all equal values must not cause quadratic time"
```

:::hint
Partition into three lists, smaller, equal and larger than the pivot, as in the lesson. The
equal list is what makes repeated values safe: if `k` falls inside it, you are done.
:::

:::solution
```python
import random

def quickselect(a, k):
    while True:
        pivot = random.choice(a)
        smaller = [x for x in a if x < pivot]
        equal_count = sum(1 for x in a if x == pivot)
        if k < len(smaller):
            a = smaller
        elif k < len(smaller) + equal_count:
            return pivot
        else:
            k -= len(smaller) + equal_count
            a = [x for x in a if x > pivot]
```
The answer is in `smaller` exactly when `k < len(smaller)`; it *is* the pivot if `k` lands
among the copies of the pivot; otherwise it is in `larger`, with `k` reduced by the number
of elements skipped. By the phase argument the expected
work is at most $8n$. Counting equal elements separately is essential: with a two-way
partition, a list of 50,000 equal values would shrink by only one element per round.
:::
:::

:::exercise [medium] Reservoir sampling
You are reading a stream of unknown length (too long to store) and must keep a uniformly
random sample of `k` items. Write `reservoir_sample(stream, k)` that reads the iterable once
and returns a list of `k` items (or all items if there are fewer), such that every
`k`-subset is equally likely. Use the `random` module.

```python starter
import random

def reservoir_sample(stream, k):
    pass
```

```python tests
import random
from collections import Counter
random.seed(5)
assert sorted(reservoir_sample(range(3), 5)) == [0, 1, 2], "fewer items than k"
s = reservoir_sample((x * x for x in range(1000)), 10)
assert len(s) == 10 and len(set(s)) == 10 and all(int(v ** 0.5) ** 2 == v for v in s)
counts = Counter()
for _ in range(20000):
    counts.update(reservoir_sample(range(5), 2))
for item in range(5):
    assert abs(counts[item] - 8000) < 400, ("each item should appear in 40% of samples", counts)
```

:::hint
Keep the first `k` items. For the item with index `i` (counting from 0) with `i >= k`, pick
`j = random.randint(0, i)`; if `j < k`, replace slot `j` with the new item. Prove by
induction that after reading `i + 1` items each one is in the reservoir with probability
`k / (i + 1)`.
:::

:::solution
```python
import random

def reservoir_sample(stream, k):
    reservoir = []
    for i, item in enumerate(stream):
        if i < k:
            reservoir.append(item)
        else:
            j = random.randint(0, i)        # uniform over 0..i inclusive
            if j < k:
                reservoir[j] = item
    return reservoir
```
**Invariant:** after reading $i + 1$ items, each is in the reservoir with probability
$k/(i+1)$. The new item enters with probability $k/(i+1)$. An old item was in with
probability $k/i$ and stays unless the new item replaces *its* slot, probability
$\frac{k}{i+1} \cdot \frac1k = \frac{1}{i+1}$; so it is in with probability
$\frac{k}{i} \cdot \frac{i}{i+1} = \frac{k}{i+1}$. (A symmetry argument extends this from
single items to whole $k$-subsets.) This is **Algorithm R**, credited to Alan Waterman and
analysed by Jeffrey Vitter in 1985; it needs $O(k)$ memory however long the stream is.
:::
:::

:::exercise [hard] Karger with amplification
Write `karger_min_cut(n, edges, runs)` for a connected undirected graph on `0 .. n - 1`
(edges are pairs, possibly repeated). Run the contraction algorithm `runs` times with
union-find and return the smallest cut size found. The tests use $\binom{n}{2}\lceil\ln n\rceil$
runs and compare with Stoer-Wagner.

```python starter
import random

def karger_min_cut(n, edges, runs):
    pass
```

```python tests
import random, math
import networkx as nx
random.seed(2)
tri = [(0, 1), (1, 2), (2, 0)]
assert karger_min_cut(3, tri, 10) == 2
assert karger_min_cut(2, [(0, 1), (0, 1), (0, 1)], 1) == 3, "parallel edges all cross"
rng = random.Random(8)
for _ in range(25):
    n = rng.randint(3, 9)
    G = nx.gnp_random_graph(n, 0.5, seed=rng.randrange(10**6))
    if not nx.is_connected(G):
        continue
    E = list(G.edges())
    runs = math.comb(n, 2) * math.ceil(math.log(n))
    nx.set_edge_attributes(G, 1, "weight")
    assert karger_min_cut(n, E, runs) == nx.stoer_wagner(G)[0], E
```

:::hint
One run: shuffle a copy of the edge list, then union endpoints in that order, skipping
edges whose ends are already in one set, until two sets remain. The cut size is the number
of original edges whose endpoints lie in different sets. Take the minimum over the runs.
:::

:::solution
```python
import random

def karger_min_cut(n, edges, runs):
    best = float("inf")
    for _ in range(runs):
        parent = list(range(n))
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        order = edges[:]
        random.shuffle(order)
        components = n
        for u, v in order:
            if components == 2:
                break
            ru, rv = find(u), find(v)
            if ru != rv:
                parent[ru] = rv
                components -= 1
        cut = sum(1 for u, v in edges if find(u) != find(v))
        best = min(best, cut)
    return best
```
Processing a random permutation and skipping loops picks, at every step, a uniformly random
edge among those that are not loops, exactly the contraction rule. Each run finds a given
minimum cut with probability at least $1/\binom{n}{2}$, so $\binom{n}{2}\ln n$ runs miss it
with probability at most $1/n$. Every run returns a genuine cut, so the minimum over runs is
never below the true minimum: the error is one-sided.
:::
:::

:::exercise [hard] Miller-Rabin primality test
Write `is_probable_prime(n, rounds=20)`. Handle $n < 2$ and small primes directly. Otherwise
write $n - 1 = 2^r d$ with $d$ odd, and for each round pick a random base $a$ in
$[2, n-2]$: compute $x = a^d \bmod n$; if $x$ is 1 or $n - 1$ the round passes; otherwise
square $x$ up to $r - 1$ times, passing if it ever becomes $n - 1$; if not, $n$ is composite.
The tests compare with `sympy.isprime`, including Carmichael numbers, which fool the simpler
Fermat test.

```python starter
import random

def is_probable_prime(n, rounds=20):
    pass
```

```python tests
import random
from sympy import isprime
random.seed(3)
for n in range(-5, 3000):
    assert is_probable_prime(n) == isprime(n), n
for c in [561, 1105, 1729, 2465, 2821, 6601, 8911, 41041, 825265, 321197185]:
    assert not is_probable_prime(c), f"{c} is a Carmichael number, not a prime"
assert is_probable_prime(2**61 - 1) and is_probable_prime(2**127 - 1)
assert not is_probable_prime((2**61 - 1) * (2**31 - 1))
rng = random.Random(4)
for _ in range(300):
    n = rng.randrange(10**12, 10**15)
    assert is_probable_prime(n) == isprime(n), n
```

:::hint
Python's `pow(a, d, n)` computes $a^d \bmod n$ quickly. The reasoning: if $n$ is prime,
$a^{n-1} \equiv 1$ (Fermat), and the only square roots of 1 modulo a prime are $\pm 1$, so the
sequence $a^d, a^{2d}, \dots, a^{2^r d}$ must either start at 1 or pass through $-1$.
:::

:::solution
```python
import random

def is_probable_prime(n, rounds=20):
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(rounds):
        a = random.randrange(2, n - 1)
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False               # a witness: n is certainly composite
    return True                        # probably prime
```
For a prime $n$, Fermat's little theorem gives $a^{n-1} \equiv 1$, and since the only square
roots of 1 modulo a prime are $1$ and $-1$, repeatedly square-rooting $a^{n-1}$ must hit $-1$
or reach $a^d \equiv 1$: a prime passes every round. Rabin proved that for an odd composite
$n$, at most a quarter of the bases pass, so 20 rounds leave an error of at most
$4^{-20} \approx 10^{-12}$. Carmichael numbers satisfy $a^{n-1} \equiv 1$ for every base coprime
to $n$, which fools the plain Fermat test, but they still have non-trivial square roots of 1,
which Miller-Rabin detects. Trial division by small primes first handles tiny $n$ and makes
`randrange(2, n - 1)` valid.
:::
:::

:::summary
- **Las Vegas** algorithms are always correct with random running time; **Monte Carlo** algorithms have fixed time and a small error probability, one-sided or two-sided. Probabilities are over the algorithm's coins, for every input.
- **Quickselect** with random pivots finds the $k$-th smallest in expected $O(n)$ time (at most $8n$ by the phase argument); randomised quicksort takes expected $2n \ln n$ comparisons.
- **Freivalds** checks $AB = C$ in $O(n^2)$ per trial with error at most $1/2$; it is one-sided and tight. Polynomial fingerprints (Schwartz-Zippel) generalise it.
- **Karger's contraction** finds a given minimum cut with probability at least $2/(n(n-1))$; so there are at most $\binom{n}{2}$ minimum cuts, and $\binom{n}{2}\ln n$ runs fail with probability at most $1/n$.
- **Amplification**: $t$ runs of a one-sided algorithm fail with probability at most $e^{-pt}$; a majority vote of a two-sided one errs with probability $e^{-\Omega(\varepsilon^2 t)}$ by the **Chernoff bound**.
- **Miller-Rabin** tests primality with error at most $4^{-t}$ after $t$ rounds and is used in practice for cryptographic key generation.
:::
