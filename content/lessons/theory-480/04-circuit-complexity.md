---
title: "Circuit complexity"
minutes: 150
objectives:
  - "Define Boolean circuits, circuit families, size and depth, and the class P/poly, and relate P/poly to advice"
  - "Prove Shannon's counting lower bound: almost every function needs circuits of size about $2^n/n$"
  - "Prove the Karp-Lipton theorem: if NP has polynomial-size circuits then $\\mathsf{PH} = \\Sigma_2^p$"
  - "Prove that parity is not in $\\mathsf{AC}^0$ with the Razborov-Smolensky polynomial method"
  - "Compute formula-size lower bounds (Khrapchenko) and describe the state of the art in circuit lower bounds"
---

A chip that solves SAT for formulas of a fixed size is just a Boolean circuit: a fixed network of AND, OR and NOT gates. If $\mathsf{P} = \mathsf{NP}$,
such chips of polynomial size exist for every size; so to prove $\mathsf{P} \ne \mathsf{NP}$ it would be enough to show that **some**
problem in NP needs circuits of superpolynomial size. Circuits are attractive because they are finite, combinatorial objects with no
clocks, tapes or encodings to worry about. And we know that *almost every* Boolean function needs exponentially large circuits.
Yet the best lower bound proved for any explicit function in NP, on general circuits, is just above $3n$ gates. This lesson explains
both facts: the counting argument that gives hardness for free, the clever arguments that work for restricted circuits, and the gap
between them, which leads to the barriers of lesson 7.

## Circuits and P/poly

:::definition Boolean circuit
A **Boolean circuit** on inputs $x_1, \ldots, x_n$ is a directed acyclic graph whose sources are the inputs (and possibly constants)
and whose other nodes, the **gates**, are labelled AND or OR (fan-in 2) or NOT (fan-in 1); one gate is the **output**. Its **size** is
the number of gates and its **depth** the length of the longest path from an input to the output. A **formula** is a circuit in which
every gate has fan-out 1 (a tree); its size is usually measured by the number of **leaves**.
:::

A circuit computes a function $\{0,1\}^n \to \{0,1\}$, so for a language $L$ we need a **family** $(C_n)_{n \ge 0}$, one circuit per
input length. $\mathsf{SIZE}(s(n))$ is the class of languages with circuit families of size $O(s(n))$, and

$$
\mathsf{P/poly} = \bigcup_k \mathsf{SIZE}(n^k).
$$

Equivalently, $\mathsf{P/poly}$ is the class of languages decided by a polynomial-time machine that receives, besides $x$, an **advice**
string $a_{|x|}$ of polynomial length that depends only on $|x|$. (A circuit is advice: its description; conversely a polynomial-time
machine with fixed advice unrolls into a circuit.)

Two facts frame the class:

* **$\mathsf{P} \subseteq \mathsf{P/poly}$.** A machine running in time $t(n)$ has a $t \times t$ tableau, and each cell depends only on
  three cells of the row above through a fixed finite function, a constant-size circuit. Stacking them gives a circuit of size
  $O(t(n)^2)$. This is the same construction as Cook-Levin in theory-281.
* **$\mathsf{P/poly}$ contains undecidable languages.** Let $U = \{1^n : \text{the } n\text{-th Turing machine halts}\}$. For each $n$ the
  circuit $C_n$ is either the AND of the inputs or the constant $0$, depending on one bit of advice that no algorithm can compute.
  Circuit families are **non-uniform**: nothing requires $C_n$ to be computable from $n$.

So a superpolynomial circuit lower bound for an NP problem would prove $\mathsf{P} \ne \mathsf{NP}$ (indeed $\mathsf{NP} \not\subseteq \mathsf{P/poly}$, which is
stronger), and the non-uniformity is a feature: it lets the proof ignore how machines work and focus on combinatorics.

```python run
# A circuit as a list of gates; gate i may use inputs x0..x{n-1} and earlier gates g0..g{i-1}.
def evaluate(n, gates, x):
    vals = list(x)
    for op, *args in gates:
        a = [vals[i] for i in args]
        vals.append({"AND": lambda: a[0] & a[1], "OR": lambda: a[0] | a[1], "NOT": lambda: 1 - a[0]}[op]())
    return vals[-1]

# XOR of x0, x1 from AND/OR/NOT: (x0 OR x1) AND NOT (x0 AND x1); indices: inputs 0,1 then gates 2,3,...
xor = [("OR", 0, 1), ("AND", 0, 1), ("NOT", 3), ("AND", 2, 4)]
for x in [(0, 0), (0, 1), (1, 0), (1, 1)]:
    print(x, "->", evaluate(2, xor, x))
print("size", len(xor), "gates; parity of n bits by chaining: about 4(n-1) gates")
```

## Most functions are hard: Shannon's counting argument

:::theorem Shannon (1949)
For every large $n$, there is a function $f : \{0,1\}^n \to \{0,1\}$ that is not computed by any circuit of size $2^n/(10n)$. In fact
almost every function has this property.
:::

:::proof
Count circuits. A circuit of size $s$ is described by listing, for each gate, its type (3 choices) and its at most two inputs, each
among the $n$ inputs and $s$ gates. So there are at most
$$
\left(3 (n+s)^2\right)^s
$$
circuits of size $s$ (overcounting is harmless), and each computes one function. With $s = 2^n/(10n)$ and $n$ large, $n + s \le 2s$,
so the count is at most $(12 s^2)^s = 2^{s(2\log s + \log 12)} \le 2^{s \cdot 2.1 n} = 2^{0.21 \cdot 2^n}$, using $\log s < n$. There
are $2^{2^n}$ functions on $n$ bits, so the fraction computable by circuits of size $s$ is at most
$2^{0.21 \cdot 2^n - 2^n} = 2^{-0.79 \cdot 2^n}$, which is tiny. $\blacksquare$
:::

The bound is essentially tight: Lupanov (1958) showed every function has circuits of size $(1 + o(1))\, 2^n/n$. So the circuit
complexity of a random function is about $2^n/n$. Here is the count made concrete:

```python run
from math import log2
print("  n   circuits of size s are fewer than functions as long as s <     2^n/n")
for n in [4, 8, 12, 16, 20, 30]:
    s = 1
    while s * log2(3 * (n + s) ** 2) < 2 ** n:      # log2(number of circuits) < log2(number of functions)
        s += 1
    print(f"{n:3}   {s:>40,}   {2**n / n:>14,.0f}")
```

For 30 inputs, some function needs more than twenty million gates. The frustrating part is the word *some*: the argument is
**non-constructive**. It does not hand you a function in NP, or even in EXP, that is hard. Diagonalisation gets partway: Kannan
(1982) showed that for each fixed $k$, $\Sigma_2^p$ contains a language outside $\mathsf{SIZE}(n^k)$. But the smallest natural class known
to contain a language with no polynomial-size circuits at all is far above NP (Buhrman, Fortnow and Thierauf showed it for
$\mathsf{MA}_{\mathsf{EXP}}$, an exponential-time version of the interactive class MA of lesson 5), and it is open even whether
$\mathsf{NEXP} \subseteq \mathsf{P/poly}$.

## Karp-Lipton: small circuits for NP would collapse PH

If proving $\mathsf{NP} \not\subseteq \mathsf{P/poly}$ is hard, how confident should we be that it is true? The Karp-Lipton theorem says that
the alternative would collapse the polynomial hierarchy, which lesson 2 argued is unlikely.

:::theorem Karp-Lipton (1980)
If $\mathsf{NP} \subseteq \mathsf{P/poly}$, then $\Pi_2^p = \Sigma_2^p$, and hence $\mathsf{PH} = \Sigma_2^p$.
:::

:::proof
It suffices to show $\Pi_2\mathsf{SAT} \in \Sigma_2^p$. An instance is $\forall y\, \exists z\; \phi(y, z)$ (with $x$ built into $\phi$).

*Step 1: circuits that find witnesses.* Since SAT has polynomial-size circuits, so does the **search** problem: by self-reducibility
(lesson 3's exercise), $n$ copies of a SAT circuit, each fixing one more variable, give a polynomial-size circuit $W$ that, on a
satisfiable formula of size $m$, outputs a satisfying assignment. Applying this to the formulas $\phi(y, \cdot)$ (all of the same
size), there is a polynomial-size circuit $C$ such that for every $y$: if $\exists z\, \phi(y, z)$ then $\phi(y, C(y)) = 1$.

*Step 2: guess the circuit.* Claim:
$$
\forall y\, \exists z\; \phi(y, z) \iff \exists C \;\; \forall y \;\; \phi(y, C(y)) = 1,
$$
where $C$ ranges over circuits of the polynomial size from step 1. ($\Leftarrow$) Take $z = C(y)$. ($\Rightarrow$) The circuit of step
1 works. The right-hand side is $\exists\forall$ with a polynomial-time check, a $\Sigma_2^p$ statement.

So $\Pi_2^p \subseteq \Sigma_2^p$, hence $\Sigma_2^p = \Pi_2^p$ (complements), and the collapse theorem gives $\mathsf{PH} = \Sigma_2^p$. $\blacksquare$
:::

The trick is that a circuit is a **short object that answers exponentially many questions**: guessing it once replaces the inner
$\exists$ for every $y$ at the same time. Combined with Adleman's $\mathsf{BPP} \subseteq \mathsf{P/poly}$ (lesson 3), Karp-Lipton shows that
$\mathsf{NP} \subseteq \mathsf{BPP}$ would also collapse PH (exercise 4).

## Constant depth: parity is not in AC⁰

General circuits resist us, so researchers restricted them. $\mathsf{AC}^0$ is the class of languages with circuit families of
**constant depth** and polynomial size, where AND and OR gates may have **unbounded** fan-in. AC⁰ is a model of what can be computed
in constant time by polynomially many processors. Adding two numbers is in AC⁰ (carry-lookahead); what about the parity of $n$ bits?

:::example Parity in depth 2 needs exponential size
**Problem.** Show that any DNF (an OR of ANDs, a depth-2 circuit) for $\mathrm{PARITY}_n$ has at least $2^{n-1}$ terms.

**Plan.** Show that every term of the DNF must mention all $n$ variables.

**Solution.**

1. Each term $T$ in a DNF for $f$ is an implicant: whenever $T$ is true, $f$ is true.
2. Suppose $T$ does not mention $x_i$. Take an input $a$ with $T(a) = 1$ (a term is satisfiable unless it contains a contradiction,
   in which case it can be deleted). Flipping $x_i$ keeps $T$ true but flips the parity, so $T$ would be true at an input where
   parity is 0. Contradiction.
3. So every term fixes all $n$ variables and is true at exactly one input. Parity has $2^{n-1}$ inputs with value 1, so at least
   $2^{n-1}$ terms are needed.

**Check.** Lesson 2's MIN-DNF program found 4 terms for parity on 3 variables, which is $2^{3-1}$, and the same argument applied to CNFs
gives $2^{n-1}$ clauses.
:::

Deeper circuits can do better (depth $d$ allows size about $2^{n^{1/(d-1)}}$), but never polynomial size:

:::theorem Parity is not in AC⁰ (Furst, Saxe and Sipser 1984; Ajtai 1983; Yao 1985; Håstad 1986)
Every depth-$d$ circuit with unbounded fan-in AND, OR and NOT gates computing $\mathrm{PARITY}_n$ has size $2^{\Omega(n^{1/(d-1)})}$.
:::

Håstad's proof uses random restrictions (the **switching lemma**). Here is the beautifully algebraic proof of a slightly weaker
bound, $2^{\Omega(n^{1/(2d)})}$, by Razborov (1987) and Smolensky (1987). It works over the field $\mathbb{F}_3$ and has two halves.

**Half 1: AC⁰ circuits are close to low-degree polynomials.** Represent bits as $0, 1 \in \mathbb{F}_3$. NOT is $1 - x$, degree-preserving.
An OR of $k$ inputs has degree $k$ as an exact polynomial, too high, but it has a random low-degree **approximation**: pick random
subsets $S_1, \ldots, S_\ell \subseteq [k]$ and set

$$
\tilde{p}(x) = 1 - \prod_{j=1}^{\ell} \Big(1 - \big(\textstyle\sum_{i \in S_j} x_i\big)^2\Big) \qquad \text{(degree } 2\ell\text{)}.
$$

If $x = 0$, every sum is $0$ and $\tilde{p}(x) = 0$, correct. If $x \ne 0$, a random subset sum is nonzero with probability at least $1/2$
(pair each subset with the one that toggles a fixed $i$ having $x_i = 1$: the two sums differ by $1$, so at most one is $0$); a
nonzero element of $\mathbb{F}_3$ squares to $1$, the corresponding factor is $0$, and $\tilde{p}(x) = 1$. So for every fixed $x$,
$\Pr[\tilde{p}(x) \ne \mathrm{OR}(x)] \le 2^{-\ell}$. AND is handled by De Morgan. Replacing every gate of a depth-$d$, size-$s$ circuit
by such an approximation gives a random polynomial of degree $(2\ell)^d$ that is wrong on each fixed input with probability at most
$s\, 2^{-\ell}$; so some fixed polynomial $p$ of degree $(2\ell)^d$ agrees with the circuit on at least $(1 - s 2^{-\ell})\, 2^n$
inputs.

```python run
import random
rng = random.Random(0)

def or_approx(x, subsets):
    prod = 1
    for S in subsets:
        s = sum(x[i] for i in S) % 3
        prod = prod * (1 - s * s) % 3
    return (1 - prod) % 3

k, trials = 50, 20000
for l in [1, 2, 4, 6, 8]:
    wrong = 0
    for _ in range(trials):
        x = [rng.randint(0, 1) for _ in range(k)]
        subsets = [[i for i in range(k) if rng.random() < 0.5] for _ in range(l)]
        wrong += or_approx(x, subsets) != (1 if any(x) else 0)
    print(f"l = {l}: degree {2*l:2}, error rate {wrong/trials:.5f}  (bound 2^-l = {2**-l:.5f})")
```

**Half 2: parity is far from every low-degree polynomial.** Switch to the $\pm 1$ representation $y_i = 1 - 2x_i$, so that parity becomes
the product $y_1 y_2 \cdots y_n$ (this change of variables does not change degrees). Suppose a polynomial $q$ of degree at most $\sqrt n$
agrees with $\prod y_i$ on a set $G \subseteq \{\pm 1\}^n$. Any function $f : G \to \mathbb{F}_3$ is a multilinear polynomial; in each
monomial $\prod_{i \in T} y_i$ with $|T| > n/2$, use $y_i^2 = 1$ on $G$ to write
$$
\prod_{i \in T} y_i = \Big(\prod_{i=1}^{n} y_i\Big) \prod_{i \notin T} y_i = q(y) \prod_{i \notin T} y_i \quad \text{on } G,
$$
which has degree at most $\sqrt n + n/2$. So every one of the $3^{|G|}$ functions on $G$ is a polynomial of degree at most
$n/2 + \sqrt n$, and there are only $3^{M}$ such polynomials, where $M = \sum_{i \le n/2 + \sqrt n} \binom{n}{i} \le 0.99 \cdot 2^n$ for
large $n$ (the binomial distribution has mean $n/2$ and standard deviation $\sqrt n/2$, so $n/2 + \sqrt n$ is two standard
deviations above the mean, and the tail beyond it holds about $2\%$ of the inputs).
Hence $|G| \le 0.99 \cdot 2^n$.

**Combining.** Choose $\ell = n^{1/(2d)}/2$ so that $(2\ell)^d = \sqrt n$. Then $(1 - s 2^{-\ell}) 2^n \le |G| \le 0.99 \cdot 2^n$, so
$s \ge 0.01 \cdot 2^{\ell} = 2^{\Omega(n^{1/(2d)})}$. $\blacksquare$

The same method shows that $\mathsf{AC}^0[3]$ (AC⁰ with mod-3 gates) cannot compute parity, and more generally that $\mathsf{AC}^0[p]$
cannot compute $\mathrm{MOD}_q$ for distinct primes $p, q$. For $\mathsf{AC}^0[6]$ (mod-6 gates) the polynomial method breaks down, and
for decades nobody could show even that $\mathsf{NEXP} \not\subseteq \mathsf{ACC}^0$, until Williams (2011) proved it with a new method
that turns **faster satisfiability algorithms** for a circuit class into lower bounds against it.

## Formulas, monotone circuits and the state of the art

**Formula size.** Khrapchenko's bound (1971) is a clean combinatorial lower bound for De Morgan formulas (AND, OR over literals). Let
$A = f^{-1}(1)$, $B = f^{-1}(0)$, and $E$ the set of pairs $(a, b) \in A \times B$ that differ in exactly one bit. Then

$$
L(f) \ge \frac{|E|^2}{|A|\,|B|}.
$$

:::example Khrapchenko for parity and for majority
**Problem.** Use Khrapchenko's bound to lower-bound the formula size of $\mathrm{PARITY}_n$ and of $\mathrm{MAJ}_3$ (true when at least two
of three bits are 1).

**Plan.** Count $A$, $B$ and the boundary edges $E$ of the cube between them.

**Solution.**

1. Parity: $|A| = |B| = 2^{n-1}$. Every $a \in A$ has $n$ neighbours, and flipping one bit changes the parity, so all $n$ are in $B$:
   $|E| = n 2^{n-1}$. The bound is $n^2 2^{2n-2} / 2^{2n-2} = n^2$.
2. Majority of 3: $A = \{110, 101, 011, 111\}$, $|A| = |B| = 4$. A weight-2 point has two neighbours of weight 1 (in $B$) and one of
   weight 3 (in $A$), contributing 2 each, so 6 in all; $111$ has no neighbour in $B$. So $|E| = 6$ and the bound is $36/16 = 2.25$,
   i.e. at least 3 leaves.

**Check.** For parity the bound $n^2$ is tight when $n$ is a power of 2 (build $x \oplus y$ from two copies each of $x$ and $y$ and
recurse on halves: $L(n) = 4 L(n/2)$). For majority it is weak: the true answer, found by the search below, is 5, from
$x_1(x_2 \lor x_3) \lor x_2 x_3$.
:::

The best formula lower bound for an explicit function is $n^{3 - o(1)}$ (Andreev's function, Håstad 1998, with
later refinements).

Small cases can be settled by exhaustive search: the minimum formula size of every function of 3 variables, by dynamic programming
over truth tables.

```python run
from itertools import product

def min_formula_sizes(n):
    """Minimum number of leaves of a De Morgan formula for every function of n variables (truth table as an int)."""
    pts = list(product((0, 1), repeat=n))
    full = (1 << len(pts)) - 1
    best, by_size = {}, {1: set()}
    for i in range(n):
        t = sum(1 << k for k, x in enumerate(pts) if x[i])
        for lit in (t, full ^ t):
            best[lit] = 1
            by_size[1].add(lit)
    s = 1
    while len(best) < 2 ** len(pts):
        s += 1
        new = set()
        for a in range(1, s // 2 + 1):
            for f in by_size.get(a, ()):
                for g in by_size.get(s - a, ()):
                    for h in (f & g, f | g):
                        if h not in best:
                            new.add(h)
        for h in new:
            best[h] = s
        by_size[s] = new
    return best, pts

best, pts = min_formula_sizes(3)
table = lambda f: sum(1 << k for k, x in enumerate(pts) if f(x))
print("parity of 3 :", best[table(lambda x: sum(x) % 2)], "leaves (Khrapchenko bound: 9)")
print("majority of 3:", best[table(lambda x: sum(x) >= 2)], "leaves")
print("hardest function of 3 variables:", max(best.values()), "leaves")
```

Parity of 3 needs 10 leaves, one more than Khrapchenko's bound of 9: the bound is good but not always exact.

**Monotone circuits** (AND and OR only) compute only monotone functions, and here strong bounds exist: Razborov (1985) proved that
$k$-CLIQUE needs monotone circuits of superpolynomial size, later improved to exponential (Alon and Boppana 1987), using the
**approximation method**. Since CLIQUE is NP-complete, why is this not a proof that $\mathsf{P} \ne \mathsf{NP}$? Because NOT gates can
help exponentially: Tardos showed a monotone function in P that needs exponential monotone circuits.

Here is the state of affairs, in one table.

| Model | Best lower bound for an explicit function | Who |
|---|---|---|
| General circuits (fan-in 2) | just above $3n$ | Blum 1984 ($3n$), recent small improvements |
| De Morgan formulas | $n^{3 - o(1)}$ | Andreev, Håstad, Tal |
| Monotone circuits | $2^{\Omega(n^{c})}$ for CLIQUE-type functions | Razborov; Alon-Boppana |
| $\mathsf{AC}^0$ | $2^{\Omega(n^{1/(d-1)})}$ for parity | Håstad |
| $\mathsf{AC}^0[p]$, $p$ prime | exponential for $\mathrm{MOD}_q$ | Razborov, Smolensky |
| $\mathsf{ACC}^0$ | $\mathsf{NEXP} \not\subseteq \mathsf{ACC}^0$, later $\mathsf{NQP} \not\subseteq \mathsf{ACC}^0$ | Williams; Murray-Williams |
| $\mathsf{TC}^0$ (threshold gates) | barely superlinear wires for depth $d$ | Impagliazzo, Paturi, Saks |

Every row stops far short of "NP needs superpolynomial general circuits". Lesson 7 explains why the methods that worked in the lower
rows (random restrictions, the polynomial method, approximation) **cannot** work for the top row, assuming widely believed
cryptographic conjectures.

:::warning Common mistakes
1. **Forgetting non-uniformity.** P/poly is not a "time class": it contains undecidable unary languages. $\mathsf{P} \subseteq \mathsf{P/poly}$
   but not conversely.
2. **Reading Shannon's theorem as a lower bound for a specific function.** It says most functions are hard; it names none.
3. **Concluding $\mathsf{P} \ne \mathsf{NP}$ from monotone lower bounds.** NOT gates can save exponentially; monotone bounds say nothing about
   general circuits for CLIQUE.
4. **Confusing circuit size and formula size.** A formula cannot reuse a subresult, so formulas can be much larger (parity has linear
   circuits but quadratic formulas).
5. **Using the wrong field in the polynomial method.** Over $\mathbb{F}_2$ parity is a degree-1 polynomial, so the argument must use a field
   of a different characteristic, such as $\mathbb{F}_3$.
6. **Thinking Karp-Lipton proves $\mathsf{NP} \not\subseteq \mathsf{P/poly}$.** It proves an implication; the conclusion
   $\mathsf{PH} = \Sigma_2^p$ is only believed false.
:::

:::quiz Quick check
- q: 'Why does P/poly contain an undecidable language?'
  options: ['Each input length gets its own circuit, chosen with no requirement that it be computable from the length', 'Circuits can have exponentially many gates', 'Circuits can loop forever', 'Because P contains undecidable languages']
  answer: A
  solution: |
    1. For a unary language there is one input per length, so one bit of advice per length decides it, whatever the language.
    2. Taking $\{1^n : M_n \text{ halts}\}$ gives an undecidable language with trivial circuits: **A**.
    3. B is false for P/poly (size is polynomial), C is impossible (circuits are acyclic), D is false.
- q: 'Shannon counting: roughly how many circuits of size $s$ are there on $n$ inputs?'
  options: ['$2^{O(s \log (n+s))}$', '$2^{2^n}$', '$s^2$', '$2^{s}$ exactly']
  answer: A
  solution: |
    1. Each of $s$ gates picks a type and two inputs among $n + s$ wires: at most $(3(n+s)^2)^s = 2^{O(s \log(n+s))}$: **A**.
    2. B is the number of functions, which is what we compare against. C and D are far too small or incorrect.
- q: 'In the Razborov-Smolensky proof, why is the OR approximation built from squares of subset sums over $\mathbb{F}_3$?'
  options: ['In $\mathbb{F}_3$, every nonzero element squares to 1, turning "sum is nonzero" into the value 1', 'Because squares make the degree smaller', 'Because parity is a square', 'Because over $\mathbb{F}_3$ subset sums are never zero']
  answer: A
  solution: |
    1. $1^2 = 2^2 = 1$ in $\mathbb{F}_3$, so $s^2 = 1$ exactly when $s \ne 0$: **A**.
    2. Squaring doubles the degree (B is wrong); D is wrong, subset sums can be 0, which is the source of the error probability; C is meaningless.
- q: 'Which of these are proved? Select all that apply.'
  type: multi
  options: ['Parity is not in $\mathsf{AC}^0$', '$\mathsf{NP} \not\subseteq \mathsf{P/poly}$', 'If $\mathsf{NP} \subseteq \mathsf{P/poly}$ then $\mathsf{PH} = \Sigma_2^p$', 'CLIQUE needs superpolynomial monotone circuits', '$\mathsf{NEXP} \not\subseteq \mathsf{P/poly}$']
  answer: [A, C, D]
  solution: |
    1. A: Furst-Saxe-Sipser, Ajtai, Håstad. C: Karp-Lipton. D: Razborov.
    2. B and E are open; E is not even known, although $\mathsf{NEXP} \not\subseteq \mathsf{ACC}^0$ is.
    3. So **A, C, D**.
:::

## Exercises

:::exercise [easy] Evaluate a circuit
Circuits are lists of gates `(op, i, j)` or `("NOT", i)`, where indices `0..n-1` are the inputs and index `n + t` is gate `t`. Write
`evaluate(n, gates, x)` returning the value of the last gate, and `size_and_depth(n, gates)` returning `(size, depth)`, where inputs
have depth 0 and a gate has depth one more than its deepest argument.

```python starter
def evaluate(n, gates, x):
    pass

def size_and_depth(n, gates):
    pass
```

```python tests
xor = [("OR", 0, 1), ("AND", 0, 1), ("NOT", 3), ("AND", 2, 4)]
assert [evaluate(2, xor, x) for x in [(0, 0), (0, 1), (1, 0), (1, 1)]] == [0, 1, 1, 0]
assert size_and_depth(2, xor) == (4, 3)
maj = [("AND", 0, 1), ("AND", 1, 2), ("AND", 0, 2), ("OR", 3, 4), ("OR", 6, 5)]
from itertools import product
for x in product((0, 1), repeat=3):
    assert evaluate(3, maj, x) == (1 if sum(x) >= 2 else 0)
assert size_and_depth(3, maj) == (5, 3)
assert size_and_depth(1, [("NOT", 0)]) == (1, 1)
```

:::solution
```python
def evaluate(n, gates, x):
    vals = list(x)
    for g in gates:
        if g[0] == "NOT":
            vals.append(1 - vals[g[1]])
        elif g[0] == "AND":
            vals.append(vals[g[1]] & vals[g[2]])
        else:
            vals.append(vals[g[1]] | vals[g[2]])
    return vals[-1]

def size_and_depth(n, gates):
    depth = [0] * n
    for g in gates:
        depth.append(1 + max(depth[i] for i in g[1:]))
    return len(gates), depth[-1]
```
Because every gate only refers to earlier wires, a single left-to-right pass evaluates the circuit (it is already in topological
order). Depth is computed the same way, as a longest path in the DAG.
:::
:::

:::exercise [easy] Advice and uniformity
(a) Show that every unary language $L \subseteq \{1\}^*$ is in $\mathsf{P/poly}$. (b) Explain why this does not contradict
$\mathsf{P} \subsetneq \mathsf{EXP}$ or the undecidability of the halting problem.

:::solution
(a) For each $n$, let $C_n$ output $1$ on $1^n$ iff $1^n \in L$: if $1^n \in L$, $C_n$ is the AND of its inputs (size $n - 1$), and
otherwise it is the constant $0$ (for instance $x_1 \land \lnot x_1$). The family has linear size, so $L \in \mathsf{SIZE}(n)$.

(b) $\mathsf{P/poly}$ is a **non-uniform** class: the circuits exist, but nothing says they can be built by an algorithm. The time hierarchy
and the halting problem concern **uniform** computation, a single machine working for all lengths. So undecidable languages in $\mathsf{P/poly}$
contradict neither. This is exactly why $\mathsf{NP} \not\subseteq \mathsf{P/poly}$ is a *stronger* statement than $\mathsf{P} \ne \mathsf{NP}$.
:::
:::

:::exercise [medium] Khrapchenko's bound
Write `khrapchenko(f, n)` returning the value $|E|^2 / (|A|\,|B|)$ for a function `f` on $n$-tuples of bits, where $A = f^{-1}(1)$,
$B = f^{-1}(0)$ and $E$ is the set of pairs $(a, b) \in A \times B$ at Hamming distance 1. Return `0` if $A$ or $B$ is empty.

```python starter
from itertools import product

def khrapchenko(f, n):
    pass
```

```python tests
from fractions import Fraction
for n in range(1, 7):
    assert khrapchenko(lambda x: sum(x) % 2, n) == n * n, "parity gives n^2"
assert khrapchenko(lambda x: all(x), 3) == Fraction(9, 7)
assert khrapchenko(lambda x: True, 4) == 0
assert khrapchenko(lambda x: x[0], 5) == 1
assert khrapchenko(lambda x: sum(x) >= 2, 3) == Fraction(36, 16)
```

:::hint
Loop over the points of $A$; for each, flip each bit in turn and count the neighbours in $B$. Use `fractions.Fraction` so the answer is
exact.
:::

:::solution
```python
from itertools import product
from fractions import Fraction

def khrapchenko(f, n):
    pts = list(product((0, 1), repeat=n))
    A = [x for x in pts if f(x)]
    B = [x for x in pts if not f(x)]
    if not A or not B:
        return 0
    E = 0
    for a in A:
        for i in range(n):
            b = a[:i] + (1 - a[i],) + a[i + 1:]
            if not f(b):
                E += 1
    return Fraction(E * E, len(A) * len(B))
```
For parity every one of the $n$ neighbours of a point has the other value, so $|E| = n 2^{n-1}$ and the bound is
$n^2 2^{2n-2}/2^{2n-2} = n^2$. For AND it is $n^2/(2^n - 1)$, below 1 and useless, because AND has a few "sensitive" points only. The
measure rewards functions that are sensitive everywhere, which is why it suits parity.
:::
:::

:::exercise [medium] NP in BPP collapses PH
Prove that if $\mathsf{NP} \subseteq \mathsf{BPP}$ then $\mathsf{PH} = \Sigma_2^p$.

:::solution
1. By Adleman's theorem (lesson 3), $\mathsf{BPP} \subseteq \mathsf{P/poly}$. So the hypothesis gives $\mathsf{NP} \subseteq \mathsf{P/poly}$.
2. By Karp-Lipton, $\mathsf{NP} \subseteq \mathsf{P/poly}$ implies $\mathsf{PH} = \Sigma_2^p$.

(With more work the conclusion improves: lesson 3's hard exercise gives $\mathsf{NP} = \mathsf{RP}$, and one can show the hierarchy then
collapses to BPP itself.) The point is that a fast randomised algorithm for SAT is considered nearly as unlikely as a deterministic
one, because it would also collapse PH.
:::
:::

:::exercise [hard] Minimum formula sizes by dynamic programming
Write `min_formula_sizes(n)` returning `(best, pts)`, where `pts = list(product((0,1), repeat=n))` and `best` maps every truth
table (an int whose bit `k` is the value at `pts[k]`) to the minimum number of leaves of a De Morgan formula computing it. Leaves are
literals $x_i$ or $\lnot x_i$; internal nodes are binary AND and OR. Constants need 2 leaves ($x_1 \land \lnot x_1$).

```python starter
from itertools import product

def min_formula_sizes(n):
    pass
```

```python tests
from itertools import product
best, pts = min_formula_sizes(2)
tt = lambda f, pts: sum(1 << k for k, x in enumerate(pts) if f(x))
assert len(best) == 16
assert best[tt(lambda x: x[0] ^ x[1], pts)] == 4
assert best[tt(lambda x: x[0] and x[1], pts)] == 2
assert best[0] == 2 and best[15] == 2
best, pts = min_formula_sizes(3)
assert len(best) == 256
assert best[tt(lambda x: sum(x) % 2, pts)] == 10
assert best[tt(lambda x: sum(x) >= 2, pts)] == 5
assert max(best.values()) == 10
assert best[tt(lambda x: x[2] == 0, pts)] == 1
```

:::hint
Process sizes in increasing order. A formula with $s$ leaves is an AND or OR of formulas with $a$ and $s - a$ leaves. Keep, for each
size, the set of truth tables first reached at that size; combine all pairs of sets whose sizes add to $s$. Bitwise `&` and `|` on the
integer truth tables are AND and OR of the functions. Stop when all $2^{2^n}$ tables have been reached.
:::

:::solution
```python
from itertools import product

def min_formula_sizes(n):
    pts = list(product((0, 1), repeat=n))
    full = (1 << len(pts)) - 1
    best, by_size = {}, {1: set()}
    for i in range(n):
        t = sum(1 << k for k, x in enumerate(pts) if x[i])
        for lit in (t, full ^ t):
            best[lit] = 1
            by_size[1].add(lit)
    s = 1
    while len(best) < 2 ** len(pts):
        s += 1
        new = set()
        for a in range(1, s // 2 + 1):
            for f in by_size.get(a, ()):
                for g in by_size.get(s - a, ()):
                    for h in (f & g, f | g):
                        if h not in best:
                            new.add(h)
        for h in new:
            best[h] = s
        by_size[s] = new
    return best, pts
```
Correctness is by induction on size: the root of a minimum formula with $s \ge 2$ leaves is AND or OR of two subformulas with $a$ and
$s-a$ leaves, each of which may be replaced by a minimum formula for its own function without increasing the size, so the function
appears at size $s$ once all smaller sizes are complete. Negations are not needed at internal nodes because De Morgan's laws push
them to the leaves without changing the leaf count. For 3 variables the hardest functions (parity and its complement) need 10 leaves.
:::
:::

:::exercise [hard] Parity is far from low-degree polynomials
Let $q \in \mathbb{F}_3[y_1, \ldots, y_n]$ have degree at most $\sqrt n$, and let $G = \{y \in \{\pm 1\}^n : q(y) = y_1 y_2 \cdots y_n\}$. Prove
that $|G| \le \sum_{i=0}^{\lfloor n/2 + \sqrt n \rfloor} \binom{n}{i}$, and compute (numerically, in Python if you like) this bound as a
fraction of $2^n$ for $n = 100, 400, 1600$.

:::hint
Count functions $G \to \mathbb{F}_3$ in two ways. Every such function is a multilinear polynomial; reduce the degree of each high-degree
monomial using $y_i^2 = 1$ and the identity $\prod_{i \in T} y_i = (\prod_{i} y_i)(\prod_{i \notin T} y_i)$.
:::

:::solution
1. Every function $f : \{\pm 1\}^n \to \mathbb{F}_3$, and in particular every function on $G$ (extend it arbitrarily), is a **multilinear**
   polynomial: interpolate using the indicator $\prod_i (1 + a_i y_i)/2$ of each point $a$ (2 is invertible in $\mathbb{F}_3$), and use
   $y_i^2 = 1$ to reduce exponents.
2. On $G$, replace each monomial $\prod_{i \in T} y_i$ with $|T| > n/2$ by $q(y) \prod_{i \notin T} y_i$, valid on $G$ because $q(y) =
   \prod_i y_i$ there and $y_i^2 = 1$. The new term has degree at most $\sqrt n + (n - |T|) < \sqrt n + n/2$.
3. So, as functions on $G$, every $f : G \to \mathbb{F}_3$ equals a linear combination of monomials of degree at most $n/2 + \sqrt n$, after
   multilinearising (which never increases degree). There are $M = \sum_{i \le n/2 + \sqrt n} \binom{n}{i}$ such monomials, hence at most
   $3^M$ such combinations.
4. There are $3^{|G|}$ functions $G \to \mathbb{F}_3$, all of which arise, so $3^{|G|} \le 3^M$, i.e. $|G| \le M$.

Numerically:

```python
from math import comb, isqrt
for n in [100, 400, 1600]:
    M = sum(comb(n, i) for i in range(n // 2 + isqrt(n) + 1))
    print(n, M / 2 ** n)
```

This gives about $0.98$ for each $n$ (the binomial distribution has standard deviation $\sqrt n/2$, so $n/2 + \sqrt n$ is two standard
deviations above the mean, and the Gaussian tail beyond 2 is about $2.3\%$). So a polynomial of degree $\sqrt n$ disagrees with parity
on at least about $2\%$ of all inputs, which is the second half of the Razborov-Smolensky proof.
:::
:::

:::summary
- A **circuit family** gives one circuit per input length; $\mathsf{P/poly} = \bigcup_k \mathsf{SIZE}(n^k)$ is polynomial time with advice, contains P, and is non-uniform (it contains undecidable unary languages).
- **Shannon**: counting circuits shows almost every function needs size about $2^n/n$ (Lupanov: this is tight), but gives no explicit hard function.
- **Karp-Lipton**: if $\mathsf{NP} \subseteq \mathsf{P/poly}$ then $\mathsf{PH} = \Sigma_2^p$, by guessing a witness-finding circuit once.
- **Parity is not in AC⁰**: random low-degree approximations of OR over $\mathbb{F}_3$ (Razborov-Smolensky) plus the fact that parity disagrees with every degree-$\sqrt n$ polynomial on a constant fraction of inputs; Håstad's switching lemma gives the optimal $2^{\Omega(n^{1/(d-1)})}$.
- **Khrapchenko** gives $n^2$ formula size for parity; monotone circuits for CLIQUE need exponential size (Razborov); Williams proved $\mathsf{NEXP} \not\subseteq \mathsf{ACC}^0$.
- For general circuits the best explicit lower bound is just above $3n$: the gap between counting and construction is the heart of the lower-bound problem.
:::
