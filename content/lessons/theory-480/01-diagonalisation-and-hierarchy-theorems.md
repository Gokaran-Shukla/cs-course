---
title: "Diagonalisation and hierarchy theorems"
minutes: 150
objectives:
  - "Explain diagonalisation as a proof technique and why it needs efficient universal simulation"
  - "Prove the deterministic time and space hierarchy theorems, including the role of constructibility"
  - "Prove a nondeterministic time hierarchy by lazy diagonalisation"
  - "Use padding to transfer equalities between classes upwards, and combine it with hierarchies to get separations"
  - "Say what diagonalisation has achieved (and what it has not) in the map of complexity classes"
---

Is there a problem that can be solved in $n^3$ steps but not in $n^2$? It sounds like a question with an obvious answer, and
yet nobody can name a *natural* problem for which it has been proved: every lower bound of the form "this concrete problem needs
more than $n^2$ steps on a multitape Turing machine" is either unknown or very hard. What we *can* prove is that such a problem
**exists**, because we can build one on purpose, by a construction going back to Cantor: list all the fast machines and make a
problem that disagrees with every one of them. This lesson turns that idea into the hierarchy theorems, the only unconditional
separations of the main complexity classes we have, and ends with the question of what the method can and cannot prove.

You met the statements of the time and space hierarchy theorems at the end of theory-281. Here you prove them properly, extend
them to nondeterminism, and learn the companion technique of **padding**.

## Diagonalisation, from Cantor to complexity

Cantor's argument shows that no list $f_0, f_1, f_2, \ldots$ of functions $\mathbb{N} \to \{0,1\}$ contains every such function:
the function $d(i) = 1 - f_i(i)$ differs from $f_i$ at the point $i$, for every $i$. Turing applied it to programs: list all
Turing machines $M_0, M_1, \ldots$ and let $D$ on input $\langle M \rangle$ do the opposite of $M$ on $\langle M \rangle$. If $D$ were
some machine $M_j$, then $D$ on $\langle M_j \rangle$ would have to both accept and reject. Since $D$ can be *built* from a
universal machine whenever the simulation finishes, the only way out is that the simulation does not always finish: the halting
problem is undecidable.

Complexity theory adds a **budget**. To separate $\mathsf{TIME}(g)$ from $\mathsf{TIME}(f)$ you build a machine $D$ that

1. runs within time $f$, so its language is in $\mathsf{TIME}(f)$, and
2. disagrees with every machine that runs within time $g$, so its language is not in $\mathsf{TIME}(g)$.

To do the opposite of $M$, $D$ has to *simulate* $M$, so everything hinges on two engineering facts:

* **Efficient universal simulation.** There is a universal Turing machine $U$ that simulates $t$ steps of any machine $M$ in
  $c_M\, t \log t$ steps, where $c_M$ depends on $M$ (its number of tapes, states and symbols) but not on the input
  (Hennie and Stearns, 1966). For space the overhead is only a constant factor: $s$ cells of $M$ become $c_M\, s$ cells of $U$.
* **A clock.** $D$ must stop the simulation when its budget runs out, so it must be able to *compute its own budget* within the
  budget.

:::definition Constructible functions
A function $f : \mathbb{N} \to \mathbb{N}$ with $f(n) \ge n$ is **time-constructible** if the map $1^n \mapsto$ the binary
representation of $f(n)$ is computable in time $O(f(n))$. A function $f(n) \ge \log n$ is **space-constructible** if
$1^n \mapsto f(n)$ is computable in space $O(f(n))$.
:::

All the functions you would ever write down are constructible: $n^k$, $n \log n$, $2^n$, $n^{\log n}$, $2^{2^n}$. The condition
rules out pathological functions, and it is genuinely needed: Borodin's **gap theorem** (1972) says that for every computable
$r(n) \ge n$ there is a computable (but not constructible) $f$ with $\mathsf{TIME}(f(n)) = \mathsf{TIME}(r(f(n)))$, for instance
$\mathsf{TIME}(f) = \mathsf{TIME}(2^{f})$. Without a clock, there can be enormous empty gaps in the hierarchy.

Here is diagonalisation with a budget in miniature. A "machine" is a Python generator that `yield`s once per step and finally
returns its answer, so a simulator can count steps and stop early. The diagonal machine $D$ reads its input $x$ as the name of
machine number $x \bmod k$ (every machine is named by infinitely many inputs, which plays the role of padding), runs it for
$4x$ steps, and does the opposite.

```python run
def linear_parity(x):          # about x steps
    bit = False
    for _ in range(x):
        bit = not bit
        yield
    return bit

def quadratic(x):              # about x*x steps
    count = 0
    for i in range(x):
        for j in range(x):
            count += 1
            yield
    return count % 3 == 0

def constant_yes(x):           # 1 step
    yield
    return True

def log_steps(x):              # about log2(x) steps
    while x > 1:
        x //= 2
        yield
    return True

MACHINES = [linear_parity, quadratic, constant_yes, log_steps]

def simulate(machine, x, budget):
    """Run machine on x for at most budget steps. Return (answer, steps); answer None means 'out of time'."""
    gen = machine(x)
    steps = 0
    try:
        while steps < budget:
            next(gen)
            steps += 1
    except StopIteration as stop:
        return stop.value, steps
    return None, budget

def D(x):
    M = MACHINES[x % len(MACHINES)]
    answer, _ = simulate(M, x, budget=4 * x)
    return True if answer is None else not answer      # out of time: answer anything (accept)

for i, M in enumerate(MACHINES):
    xs = [x for x in range(8, 400) if x % len(MACHINES) == i]
    agree = sum(D(x) == simulate(M, x, 10**7)[0] for x in xs)
    print(f"{M.__name__:14} agrees with D on {agree:3} of the {len(xs)} inputs that name it")
```

$D$ disagrees with the three machines that finish within its budget on *every* input that names them, but the quadratic machine
escapes: the simulation runs out of time, $D$ answers "accept" blindly, and that answer happens to agree with the quadratic machine
whenever $x$ is a multiple of 3. A diagonal machine only defeats machines that are faster than its own clock. That is the whole
content of a hierarchy theorem.

## The deterministic time hierarchy theorem

:::theorem Time hierarchy theorem (Hartmanis and Stearns, 1965)
If $f$ is time-constructible and $g(n) \log g(n) = o(f(n))$, then $\mathsf{TIME}(g(n)) \subsetneq \mathsf{TIME}(f(n))$.
:::

:::proof
Fix an encoding in which every string $x$ names a machine $M_x$, and every machine is named by infinitely many strings (for
instance, $x = \langle M \rangle 1 0^k$ names $M$ for every $k$; strings of the wrong form name a fixed machine that rejects).
Define the machine $D$:

> On input $x$ of length $n$: compute $f(n)$ and start a binary counter at $f(n)$. Run the universal machine $U$ on
> $(\langle M_x \rangle, x)$, decrementing the counter after every step of $D$. If the counter reaches $0$, reject. If $U$ finishes
> first and $M_x$ accepted $x$, reject; if $M_x$ rejected, accept.

**$D$ runs in time $O(f)$.** Computing $f(n)$ takes $O(f(n))$ steps by constructibility, and the clocked simulation is cut off
after $f(n)$ steps. (Keeping the counter next to the simulated head costs only a constant factor per step with a standard
"carry the counter along" trick, which is one place the extra tape of $U$ is used.) So $L(D) \in \mathsf{TIME}(f(n))$.

**$L(D) \notin \mathsf{TIME}(g(n))$.** Suppose a machine $M$ decides $L(D)$ in time $g(n)$. Simulating $M$ on an input of length
$n$ costs $U$ at most $c_M\, g(n) \log g(n)$ steps. Since $g \log g = o(f)$, there is an $N$ with
$c_M\, g(n) \log g(n) < f(n)$ for all $n \ge N$. Pick a name $x$ of $M$ with $|x| \ge N$ (there are infinitely many). On $x$, the
simulation finishes before the clock runs out, so $D(x) = \lnot M(x)$, contradicting $L(M) = L(D)$. $\blacksquare$
:::

Two details carry the proof. The constant $c_M$ can be enormous, so the theorem needs every machine to have names that are
**arbitrarily long**: that is what the padding $1 0^k$ in the encoding provides. And the $\log g$ factor is the price of the
universal simulation; with a better simulation the gap shrinks (for a fixed number of tapes, Fürer showed that almost no gap is
needed), but the $\log$ factor is the clean general statement.

Consequences, each with a one-line check:

| Separation | Why |
|---|---|
| $\mathsf{TIME}(n^a) \subsetneq \mathsf{TIME}(n^b)$ for $1 \le a < b$ | $n^a \log n^a = o(n^b)$ |
| $\mathsf{P} \subsetneq \mathsf{EXP}$ | $\mathsf{P} \subseteq \mathsf{TIME}(2^n) \subsetneq \mathsf{TIME}(2^{2n}) \subseteq \mathsf{EXP}$ |
| $\mathsf{EXP} \subsetneq \mathsf{2EXP}$ | the same argument one exponential up |
| no EXP-complete problem is in P | if one were, every EXP problem would reduce to it, giving $\mathsf{EXP} = \mathsf{P}$ |

The last row is worth stressing: problems such as deciding the winner of generalised chess are EXP-complete, so they **provably**
need exponential time, and this is one of the very few unconditional lower bounds for natural problems.

:::example Separating $n^2$ from $n^3$, and one step finer
**Problem.** Show that $\mathsf{TIME}(n^2) \subsetneq \mathsf{TIME}(n^3)$ and that $\mathsf{TIME}(n^2) \subsetneq \mathsf{TIME}(n^{2}\log^2 n)$.
Does the theorem separate $\mathsf{TIME}(n^2)$ from $\mathsf{TIME}(n^2 \log n)$?

**Plan.** Check the hypothesis $g \log g = o(f)$ with $g = n^2$.

**Solution.**

1. $g(n) \log g(n) = n^2 \log (n^2) = 2 n^2 \log n$.
2. For $f = n^3$: $2n^2 \log n / n^3 = 2 \log n / n \to 0$. So the hypothesis holds and $n^3$ is time-constructible: separated.
3. For $f = n^2 \log^2 n$: $2 n^2 \log n / (n^2 \log^2 n) = 2 / \log n \to 0$. Separated.
4. For $f = n^2 \log n$: the ratio is $2 n^2 \log n / (n^2 \log n) = 2$, which does not tend to $0$. The theorem as stated does
   **not** apply.

**Check.** The theorem is silent in case 4, which is not the same as the classes being equal; it only means this proof does not
reach that far. Tighter simulations for a fixed number of tapes do separate such close bounds.
:::

## The space hierarchy theorem

Space simulation has only constant overhead, so the space hierarchy is tighter.

:::theorem Space hierarchy theorem (Stearns, Hartmanis and Lewis, 1965)
If $f$ is space-constructible and $g(n) = o(f(n))$, then $\mathsf{SPACE}(g(n)) \subsetneq \mathsf{SPACE}(f(n))$.
:::

:::proof
$D$ on input $x$ of length $n$:

1. Compute $f(n)$ and mark off $f(n)$ cells of work tape. If any later stage tries to leave the marked region, reject.
2. Simulate $M_x$ on $x$, keeping a step counter of $f(n)$ bits; if the counter overflows (more than $2^{f(n)}$ steps), reject.
3. If $M_x$ accepts, reject; if it rejects, accept.

$D$ uses $O(f(n))$ space by construction, and it always halts because of the counter. Now suppose $M$ decides $L(D)$ in space
$g(n)$. Simulating $M$ costs $d_M\, g(n)$ cells for a constant $d_M$ (to encode $M$'s alphabet), and $M$, being a decider using
$g(n)$ space, runs for at most $2^{e_M\, g(n)}$ steps before halting (it cannot repeat a configuration, as in theory-281). Because
$g = o(f)$, for all large $n$ both $d_M g(n) \le f(n)$ and $e_M g(n) \le f(n)$. On a long enough name $x$ of $M$, the simulation
completes inside the marked region and before the counter overflows, so $D(x) = \lnot M(x)$: a contradiction. $\blacksquare$
:::

The step counter is the space version of the clock: without it, $D$ could loop forever on a machine that loops forever within
its space. Note where $f(n) \ge \log n$ is used: the counter has to be able to count past the number of head positions on the
input, which is $n$.

Combined with Savitch's theorem ($\mathsf{NSPACE}(s) \subseteq \mathsf{SPACE}(s^2)$) the space hierarchy gives

$$
\mathsf{NL} \subseteq \mathsf{SPACE}(\log^2 n) \subsetneq \mathsf{SPACE}(n) \subseteq \mathsf{PSPACE} \subsetneq \mathsf{EXPSPACE}.
$$

## Nondeterministic time: lazy diagonalisation

Try to copy the proof for $\mathsf{NTIME}$. The diagonal machine must *do the opposite* of a nondeterministic machine $M$, that is,
accept exactly when **every** branch of $M$ rejects. A nondeterministic machine cannot check "every branch rejects" in roughly
the same time; doing it deterministically costs $2^{O(g)}$ steps. Flipping is the expensive operation, so the idea is to flip
**rarely**: copy $M$ cheaply almost everywhere, and flip only once, on an input so long that exponential time in the *old* length
is cheap in the *new* one. This is **lazy diagonalisation**.

:::theorem Nondeterministic time hierarchy (Cook 1972; Seiferas, Fischer and Meyer 1978; Žák 1983)
If $f$ is time-constructible and $g(n+1) = o(f(n))$, then $\mathsf{NTIME}(g(n)) \subsetneq \mathsf{NTIME}(f(n))$.
In particular $\mathsf{NTIME}(n) \subsetneq \mathsf{NTIME}(n^{1.5})$ and $\mathsf{NTIME}(n^a) \subsetneq \mathsf{NTIME}(n^b)$ for $1 \le a < b$.
:::

:::proof
We prove $\mathsf{NTIME}(n) \subsetneq \mathsf{NTIME}(n^{1.5})$; the general case is the same with other numbers. Work with unary
inputs $1^n$. Define a fast-growing sequence $f(1) = 2$, $f(i+1) = 2^{f(i)^{1.2}}$; the intervals $(f(i), f(i+1)]$ partition the
lengths, and the $i$-th interval is reserved for diagonalising against $M_i$ (with the usual convention that every machine
appears as infinitely many $M_i$). Define $D$ on $1^n$ with $f(i) < n \le f(i+1)$:

* **Copy step.** If $n < f(i+1)$: nondeterministically simulate $M_i$ on $1^{n+1}$ for $n^{1.1}$ steps and give its answer
  (reject if it has not finished).
* **Flip step.** If $n = f(i+1)$: deterministically run $M_i$ on $1^{f(i)+1}$ along **all** branches of length
  $(f(i)+1)^{1.1}$, and accept if and only if all of them reject.

*Time.* The copy step takes $O(n^{1.1}) \subseteq O(n^{1.5})$ nondeterministic time. The flip step takes
$2^{O((f(i)+1)^{1.1})}$ deterministic time, and since $n = f(i+1) = 2^{f(i)^{1.2}}$, this is $n^{o(1)}$ for large $i$, well inside
$n^{1.5}$. So $L(D) \in \mathsf{NTIME}(n^{1.5})$.

*Diagonalisation.* Suppose $M$ decides $L(D)$ in time $cn$. For large $n$, simulating $cn$ steps of $M$ fits into $n^{1.1}$ steps,
so for a large enough index $i$ with $M_i = M$, every simulation in the $i$-th interval runs to completion. Then on that interval
$M_i(1^n) = D(1^n)$ for every $n$ (since $M_i$ decides $L(D)$), and the copy step gives $D(1^n) = M_i(1^{n+1})$. Chain them:

$$
M_i(1^{f(i)+1}) = D(1^{f(i)+1}) = M_i(1^{f(i)+2}) = D(1^{f(i)+2}) = \cdots = M_i(1^{f(i+1)}) = D(1^{f(i+1)}).
$$

But the flip step says $D(1^{f(i+1)}) = \lnot M_i(1^{f(i)+1})$. So $M_i(1^{f(i)+1}) = \lnot M_i(1^{f(i)+1})$, a contradiction.
$\blacksquare$
:::

The proof never finds *where* $D$ and $M_i$ differ: it only shows that they cannot agree on the whole interval. You can watch the
chain break with any candidate "machine":

```python run
F = [2, 4, 16, 65536]          # toy boundaries: f(i+1) = 2**f(i)

def D_on_interval(M, i, n):
    lo, hi = F[i], F[i + 1]
    assert lo < n <= hi
    if n < hi:
        return M(n + 1)            # copy step: cheap
    return not M(lo + 1)           # flip step: the one expensive move

for name, M in [("multiples of 3", lambda n: n % 3 == 0),
                ("always accept", lambda n: True),
                ("primes", lambda n: n > 1 and all(n % d for d in range(2, n)))]:
    diffs = [n for n in range(F[1] + 1, F[2] + 1) if M(n) != D_on_interval(M, 1, n)]
    print(f"{name:15}: D and M differ at lengths {diffs}")
```

"Always accept" differs from $D$ only at the very last length, where $D$ flips: a machine that agreed with the copy step
everywhere has to lose at the flip. That single disagreement is all the proof needs.

## Padding: pushing collapses upwards

Hierarchy theorems separate classes of the *same kind* (time against time). **Padding** relates different classes by blowing up
the input. If $L$ is a language and $p$ a function, the **padded** language is
$L_p = \{ x \# 1^{p(|x|) - |x|} : x \in L \}$. A machine for $L_p$ gets an input of length $p(|x|)$, so an algorithm for $L$ that
takes time $T(|x|)$ looks, measured against the longer input, like a much faster algorithm.

:::example If P = NP then EXP = NEXP
**Problem.** Prove that $\mathsf{P} = \mathsf{NP}$ implies $\mathsf{EXP} = \mathsf{NEXP}$.

**Plan.** Take $L \in \mathsf{NEXP}$, pad it until it lands in $\mathsf{NP}$, use the hypothesis to move it to $\mathsf{P}$, then
strip the padding to land in $\mathsf{EXP}$.

**Solution.**

1. Let $L \in \mathsf{NTIME}(2^{n^c})$, decided by a nondeterministic machine $N$.
2. Define $L' = \{ x \# 1^{2^{|x|^c}} : x \in L \}$. On input $y$, a machine for $L'$ checks that $y$ has the right form (time
   $O(|y|)$, using constructibility of $2^{n^c}$) and runs $N$ on $x$. That takes $2^{|x|^c} \le |y|$ steps, so
   $L' \in \mathsf{NTIME}(O(|y|)) \subseteq \mathsf{NP}$.
3. By hypothesis $L' \in \mathsf{P}$: some deterministic machine $M'$ decides it in time $|y|^k$.
4. To decide $L$ on input $x$: write down $y = x \# 1^{2^{|x|^c}}$ (time $2^{O(|x|^c)}$) and run $M'$ on it (time
   $(2^{|x|^c})^k = 2^{k |x|^c}$). Total $2^{O(|x|^c)}$, so $L \in \mathsf{EXP}$.

**Check.** Every step is deterministic after step 3, and the time is exponential in $|x|$, as required. The contrapositive is the
useful form: **if $\mathsf{EXP} \ne \mathsf{NEXP}$ then $\mathsf{P} \ne \mathsf{NP}$**. Separations travel downwards, collapses
travel upwards.
:::

The same pattern shows, for example, that $\mathsf{L} = \mathsf{NL}$ would imply
$\mathsf{NSPACE}(s) = \mathsf{SPACE}(s)$ for every space-constructible $s \ge \log n$, removing the square from Savitch's
theorem. Padding combined with a hierarchy theorem gives separations between classes that look incomparable; exercise 6 proves
$\mathsf{P} \ne \mathsf{SPACE}(n)$ that way, without knowing which one is bigger.

## What diagonalisation achieves, and its limits

Here is the map with the separations that diagonalisation proves (solid) and the open inclusions (all believed strict).

```text
  L ⊆ NL ⊆ P ⊆ NP ⊆ PH ⊆ PSPACE ⊆ EXP ⊆ NEXP ⊆ EXPSPACE
  └───────────── ≠ ────────────┘                          space hierarchy + Savitch
            └──────────────── ≠ ─────────┘                time hierarchy
                 └──────────────── ≠ ─────────┘           nondeterministic time hierarchy
                             └──────────────── ≠ ────────────┘  space hierarchy
```

Each bracket says "the two ends differ", so at least one inclusion inside it is strict, but not which one.

Diagonalisation is also the engine of **Ladner's theorem** (1975): if $\mathsf{P} \ne \mathsf{NP}$, there are problems in $\mathsf{NP}$
that are neither in $\mathsf{P}$ nor NP-complete. The proof pads SAT by an amount $n^{H(n)}$, where $H(n)$ is defined by a slow
diagonal search: $H(n)$ is the least $i$ such that machine $M_i$ correctly decides the padded language on all inputs of length up
to $\log n$ within time $i\,|x|^i$. If the padded language were in $\mathsf{P}$, $H$ would be bounded, the padding polynomial, and
SAT would be in $\mathsf{P}$; if it were NP-complete, $H$ would be unbounded, the padding superpolynomial, and a reduction from SAT
would shrink instances so much that SAT would again be in $\mathsf{P}$. Candidates for natural intermediate problems are graph
isomorphism and factoring, but for neither is it known.

Why has diagonalisation not separated $\mathsf{P}$ from $\mathsf{NP}$? Every argument in this lesson treats machines as black
boxes that can be *simulated*: it would work just as well if every machine had access to the same **oracle**, an extra black box
answering questions about a fixed language. Lesson 7 shows that there are oracles relative to which $\mathsf{P} = \mathsf{NP}$ and
others relative to which $\mathsf{P} \ne \mathsf{NP}$, so no argument that is indifferent to oracles can settle the question.
That is the first of the three barriers.

:::warning Common mistakes
1. **Forgetting constructibility.** The hierarchy theorems are false for arbitrary computable bounds (the gap theorem). Always
   check that $f$ can be computed within $f$.
2. **Dropping the $\log$ factor in the time hierarchy.** $g = o(f)$ is enough for space, not for time as stated:
   $\mathsf{TIME}(n^2)$ versus $\mathsf{TIME}(n^2 \log n)$ is not covered.
3. **Naming each machine only once.** The constant $c_M$ in the simulation can be huge; the proof needs names of every machine on
   arbitrarily long inputs. Padding the encoding fixes this.
4. **Flipping a nondeterministic machine in nondeterministic time.** No cheap way to complement an NTIME machine is known (a
   general one would give $\mathsf{NP} = \mathsf{coNP}$). The NTIME hierarchy needs lazy diagonalisation.
5. **Reading a separation of the ends as a separation of a particular inclusion.** $\mathsf{P} \ne \mathsf{EXP}$ does not say
   $\mathsf{P} \ne \mathsf{NP}$.
6. **Pushing padding the wrong way.** Padding transfers *equalities upwards* ($\mathsf{P} = \mathsf{NP} \Rightarrow \mathsf{EXP} = \mathsf{NEXP}$)
   and hence *separations downwards*. It does not show that $\mathsf{EXP} = \mathsf{NEXP}$ implies $\mathsf{P} = \mathsf{NP}$.
:::

:::quiz Quick check
- q: 'Which separation follows directly from the deterministic time hierarchy theorem?'
  options: ['$\mathsf{TIME}(n^{2}) \subsetneq \mathsf{TIME}(n^{2.01})$', '$\mathsf{TIME}(n^2) \subsetneq \mathsf{TIME}(2n^2)$', '$\mathsf{P} \subsetneq \mathsf{NP}$', '$\mathsf{TIME}(n^2) \subsetneq \mathsf{TIME}(n^2 \log n)$']
  answer: A
  solution: |
    1. The hypothesis is $g \log g = o(f)$ with $f$ time-constructible.
    2. A: $2 n^2 \log n / n^{2.01} = 2 \log n / n^{0.01} \to 0$, so it applies.
    3. B: $2n^2$ is only a constant factor more, and $\mathsf{TIME}$ classes are defined up to constants, so they are equal.
    4. C is a famous open problem; D fails the $\log$ condition (the ratio tends to 2).
    5. So **A**.
- q: 'Why does the diagonal machine in the time hierarchy proof need every machine to have infinitely many names?'
  options: ['Because the simulation overhead $c_M$ can be large, so $D$ only beats $M$ on long enough names', 'Because some machines do not halt', 'Because the universal machine needs two tapes', 'Because $f$ must be time-constructible']
  answer: A
  solution: |
    1. $D$ beats $M$ only on names $x$ with $c_M\, g(|x|) \log g(|x|) < f(|x|)$, which holds for all large $|x|$ but maybe not for short ones.
    2. So $D$ needs a long name of $M$, and padding the encoding provides one: **A**.
    3. B is handled by the clock, C and D are true facts but unrelated to this requirement.
- q: 'In the lazy diagonalisation proof, which step is done deterministically by brute force?'
  options: ['The flip at the right end of each interval', 'The copy step $D(1^n) = M_i(1^{n+1})$', 'Computing $f(i)$', 'Every step']
  answer: A
  solution: |
    1. The copy step simulates $M_i$ nondeterministically, which costs about the same as $M_i$ itself.
    2. The flip needs "all branches reject", which is done by trying every branch: exponential in $f(i)$, but the input there has length $f(i+1) = 2^{f(i)^{1.2}}$, so it is cheap relative to the input.
    3. So **A**.
- q: 'Which statements are proved theorems? Select all that apply.'
  type: multi
  options: ['$\mathsf{NL} \ne \mathsf{PSPACE}$', '$\mathsf{NP} \ne \mathsf{NEXP}$', '$\mathsf{P} \ne \mathsf{PSPACE}$', '$\mathsf{EXP} \ne \mathsf{P}$', 'If $\mathsf{EXP} \ne \mathsf{NEXP}$ then $\mathsf{P} \ne \mathsf{NP}$']
  answer: [A, B, D, E]
  solution: |
    1. A: Savitch puts NL in $\mathsf{SPACE}(\log^2 n)$, and the space hierarchy separates that from PSPACE.
    2. B: the nondeterministic time hierarchy: $\mathsf{NP} \subseteq \mathsf{NTIME}(2^n) \subsetneq \mathsf{NTIME}(2^{2n}) \subseteq \mathsf{NEXP}$.
    3. C is open (it would follow from $\mathsf{P} \ne \mathsf{NP}$).
    4. D: the time hierarchy theorem.
    5. E: the contrapositive of the padding argument.
    6. So **A, B, D, E**.
:::

## Exercises

:::exercise [easy] The diagonal of a table
A finite "list of languages" is given as a table: `table[i][j]` is `1` if language $i$ contains string $j$, else `0`
(square, $k \times k$). Write `diagonal(table)` returning the list `d` with `d[i] = 1 - table[i][i]`, and
`differs_everywhere(table, d)` returning `True` if `d` differs from every row in at least one position.

```python starter
def diagonal(table):
    pass

def differs_everywhere(table, d):
    pass
```

```python tests
import random
random.seed(3)
for k in range(1, 9):
    t = [[random.randint(0, 1) for _ in range(k)] for _ in range(k)]
    d = diagonal(t)
    assert len(d) == k and all(x in (0, 1) for x in d)
    assert all(d[i] != t[i][i] for i in range(k)), "d[i] must differ from table[i][i]"
    assert differs_everywhere(t, d)
assert differs_everywhere([[0, 1], [1, 0]], [0, 1]) is False, "[0,1] equals row 0"
```

:::solution
```python
def diagonal(table):
    return [1 - table[i][i] for i in range(len(table))]

def differs_everywhere(table, d):
    return all(any(row[j] != d[j] for j in range(len(d))) for row in table)
```
`diagonal` flips the $i$-th entry of the $i$-th row, so row $i$ and `d` differ at column $i$: that is the entire proof that
`d` is not a row. `differs_everywhere` checks the conclusion directly, and the last test shows that an arbitrary vector need not
differ from every row; the diagonal one always does.
:::
:::

:::exercise [easy] Which separations follow?
For each pair, say whether the hierarchy theorems of this lesson (with Savitch where needed) prove the strict inclusion, and why.

1. $\mathsf{TIME}(n) \subsetneq \mathsf{TIME}(n^{1.5})$
2. $\mathsf{SPACE}(n^2) \subsetneq \mathsf{SPACE}(n^2 \log n)$
3. $\mathsf{TIME}(n^2) \subsetneq \mathsf{TIME}(n^2 \log n)$
4. $\mathsf{NTIME}(n^2) \subsetneq \mathsf{NTIME}(n^3)$
5. $\mathsf{P} \subsetneq \mathsf{TIME}(n^{\log n})$

:::solution
1. **Yes**: $n \log n = o(n^{1.5})$.
2. **Yes**: the space hierarchy only needs $n^2 = o(n^2 \log n)$.
3. **Not by this theorem**: $g \log g = 2 n^2 \log n$ is not $o(n^2 \log n)$.
4. **Yes**: the nondeterministic hierarchy needs $g(n+1) = (n+1)^2 = o(n^3)$.
5. **Yes**: for every $k$, $n^k \le n^{(\log n)/2}$ once $\log n \ge 2k$, so $\mathsf{P} \subseteq \mathsf{TIME}(n^{(\log n)/2})$
   (time classes ignore finitely many lengths). And $g = n^{(\log n)/2}$ gives
   $g \log g = n^{(\log n)/2} \cdot \tfrac{1}{2}\log^2 n = o(n^{\log n})$, with $n^{\log n}$ time-constructible.
:::
:::

:::exercise [medium] A clocked simulator
Machines are Python generators that `yield` once per step and `return` their answer (as in the lesson). Write
`run_clocked(machine, x, budget)` that returns `(answer, steps)` if the machine finishes within `budget` steps and `(None, budget)`
otherwise. Then write `diagonal_answer(machines, x, budget)`: it picks `machines[x % len(machines)]`, runs it with the clock, and
returns the opposite answer, or `False` if the clock ran out.

```python starter
def run_clocked(machine, x, budget):
    pass

def diagonal_answer(machines, x, budget):
    pass
```

```python tests
def fast(x):
    for _ in range(x):
        yield
    return x % 2 == 0

def instant(x):
    return True
    yield                     # makes this function a generator that finishes in 0 steps

def forever(x):
    while True:
        yield

assert run_clocked(fast, 10, 100) == (True, 10)
assert run_clocked(fast, 10, 10) == (True, 10), "exactly 10 steps fits a budget of 10"
assert run_clocked(fast, 11, 10) == (None, 10)
assert run_clocked(instant, 5, 0) == (True, 0)
assert run_clocked(forever, 3, 50) == (None, 50)
ms = [fast, instant, forever]
for x in range(30):
    out = diagonal_answer(ms, x, 4 * x)
    if x % 3 == 0:
        assert out == (x % 2 != 0)
    elif x % 3 == 1:
        assert out is False
    else:
        assert out is False, "clock ran out: answer False"
```

:::hint
Call `next(gen)` in a loop while counting; `StopIteration` carries the return value in its `.value`. Be careful with the
off-by-one: a machine that takes exactly `budget` steps should finish, so after `budget` calls to `next` you must try one more call
to see whether it returns. One way is to call `next` up to `budget + 1` times and treat the last call as "only allowed to finish".
:::

:::solution
```python
def run_clocked(machine, x, budget):
    gen = machine(x)
    steps = 0
    try:
        while True:
            next(gen)               # either performs a step or raises StopIteration
            steps += 1
            if steps > budget:
                return (None, budget)
    except StopIteration as stop:
        return (stop.value, steps)

def diagonal_answer(machines, x, budget):
    answer, _ = run_clocked(machines[x % len(machines)], x, budget)
    if answer is None:
        return False
    return not answer
```
A machine that finishes after exactly `budget` steps performs `budget` yields and then raises `StopIteration` on the next call,
so it is reported as finished with `steps == budget`. A machine that yields a `budget + 1`-th time has overrun the clock. This
off-by-one matters in real proofs only up to constants, but in code it is the difference between passing and failing. The
diagonal answer is the negation of the simulated answer, exactly as in the hierarchy proof, and an arbitrary fixed answer when the
clock runs out.
:::
:::

:::exercise [medium] Separations from Savitch and the space hierarchy
Prove that $\mathsf{NL} \subsetneq \mathsf{PSPACE}$ and $\mathsf{PSPACE} \subsetneq \mathsf{EXPSPACE}$. Then deduce that at
least one of the inclusions $\mathsf{NL} \subseteq \mathsf{P} \subseteq \mathsf{NP} \subseteq \mathsf{PSPACE}$ is strict.

:::hint
Savitch's theorem moves NL into a deterministic space class. Then find a space-constructible $f$ that sits strictly between and
apply the hierarchy.
:::

:::solution
1. Savitch: $\mathsf{NL} = \mathsf{NSPACE}(\log n) \subseteq \mathsf{SPACE}(\log^2 n)$.
2. Space hierarchy with $g = \log^2 n$, $f = n$ (space-constructible, and $\log^2 n = o(n)$):
   $\mathsf{SPACE}(\log^2 n) \subsetneq \mathsf{SPACE}(n) \subseteq \mathsf{PSPACE}$. So $\mathsf{NL} \subsetneq \mathsf{PSPACE}$.
3. Every $L \in \mathsf{PSPACE}$ lies in $\mathsf{SPACE}(n^k)$ for some $k$, and $n^k = o(2^n)$, so
   $\mathsf{PSPACE} \subseteq \mathsf{SPACE}(2^n)$. The hierarchy with $g = 2^n$, $f = 2^{2n}$ gives
   $\mathsf{SPACE}(2^n) \subsetneq \mathsf{SPACE}(2^{2n}) \subseteq \mathsf{EXPSPACE}$.
4. If all three inclusions $\mathsf{NL} \subseteq \mathsf{P} \subseteq \mathsf{NP} \subseteq \mathsf{PSPACE}$ were equalities,
   then $\mathsf{NL} = \mathsf{PSPACE}$, contradicting step 2. So at least one is strict, though nobody knows which.
:::
:::

:::exercise [hard] Lazy diagonalisation, executed
Implement the toy version of the NTIME hierarchy proof. `F` is a list of increasing boundaries. A "machine" is a function
`M(n) -> bool` on lengths. Write `D(M, i, n)` defined for `F[i] < n <= F[i+1]` by the copy and flip rules of the lesson, and
`find_disagreement(M, i)` that returns the **smallest** `n` in `(F[i], F[i+1]]` with `M(n) != D(M, i, n)`. The proof guarantees one
exists; your function should `raise AssertionError` if it does not.

```python starter
F = [2, 4, 16, 300]

def D(M, i, n):
    pass

def find_disagreement(M, i):
    pass
```

```python tests
import random
assert D(lambda n: True, 1, 16) is False
assert D(lambda n: n == 6, 1, 5) is True
assert find_disagreement(lambda n: True, 1) == 16
assert find_disagreement(lambda n: n % 2 == 0, 1) == 5
random.seed(7)
for trial in range(200):
    i = random.choice([0, 1, 2])
    table = {n: random.random() < 0.5 for n in range(F[i] + 1, F[i + 1] + 2)}
    M = table.__getitem__
    n = find_disagreement(M, i)
    assert F[i] < n <= F[i + 1] and M(n) != D(M, i, n)
    assert all(M(m) == D(M, i, m) for m in range(F[i] + 1, n))
```

:::hint
`D(M, i, n)` is `M(n + 1)` if `n < F[i+1]`, and `not M(F[i] + 1)` if `n == F[i+1]`. For `find_disagreement`, scan the interval in
increasing order. Before you write the assertion, reread the chain of equalities in the proof: why can the scan never reach the
end of the interval without finding a difference?
:::

:::solution
```python
F = [2, 4, 16, 300]

def D(M, i, n):
    lo, hi = F[i], F[i + 1]
    assert lo < n <= hi, "n outside the i-th interval"
    if n < hi:
        return M(n + 1)
    return not M(lo + 1)

def find_disagreement(M, i):
    for n in range(F[i] + 1, F[i + 1] + 1):
        if M(n) != D(M, i, n):
            return n
    raise AssertionError("no disagreement: impossible by the lazy diagonalisation argument")
```
If $M$ agreed with $D$ at every length $n$ in the interval, the copy rule would give
$M(n) = D(n) = M(n+1)$ for all $n < F[i+1]$, so $M$ would be constant on the interval, equal to $M(F[i]+1)$; but at the right end
$D(F[i+1]) = \lnot M(F[i]+1) = \lnot M(F[i+1])$, contradicting agreement there. So the `raise` is unreachable, and the tests,
which try hundreds of random machines, never trigger it. Notice that for "always accept" the only disagreement is at the flip.
:::
:::

:::exercise [hard] P is not SPACE(n)
Prove that $\mathsf{P} \ne \mathsf{SPACE}(n)$ (Book, 1974). Remarkably, the proof does not tell you whether either class contains
the other.

:::hint
Suppose $\mathsf{P} = \mathsf{SPACE}(n)$. Take $L \in \mathsf{SPACE}(n^2)$ and pad it to $L' = \{x \# 1^{|x|^2 - |x|}\}$. Where does
$L'$ live? Note that $\mathsf{P}$ is closed under the "unpadding" reduction $x \mapsto x\#1^{|x|^2 - |x|}$, but $\mathsf{SPACE}(n)$
is not closed under polynomial-time reductions that blow the length up.
:::

:::solution
Suppose, for contradiction, that $\mathsf{P} = \mathsf{SPACE}(n)$.

1. Let $L \in \mathsf{SPACE}(n^2)$ be arbitrary, and let $L' = \{ x \# 1^{|x|^2 - |x|} : x \in L \}$. Inputs of $L'$ have length
   $m = |x|^2 + 1$, and checking the form and running the $\mathsf{SPACE}(n^2)$ machine on $x$ uses $O(|x|^2) = O(m)$ space. So
   $L' \in \mathsf{SPACE}(n) = \mathsf{P}$.
2. $L$ reduces to $L'$ by the polynomial-time map $x \mapsto x \# 1^{|x|^2 - |x|}$, and $\mathsf{P}$ is closed under
   polynomial-time reductions. So $L \in \mathsf{P} = \mathsf{SPACE}(n)$.
3. Since $L$ was arbitrary, $\mathsf{SPACE}(n^2) \subseteq \mathsf{SPACE}(n)$, contradicting the space hierarchy theorem
   ($n = o(n^2)$).

So $\mathsf{P} \ne \mathsf{SPACE}(n)$. The proof exploits a structural difference (closure under polynomial-time reductions), not a
resource count, which is why it says nothing about which class is larger: it is still open whether
$\mathsf{P} \subseteq \mathsf{SPACE}(n)$, $\mathsf{SPACE}(n) \subseteq \mathsf{P}$, or neither.
:::
:::

:::summary
- **Diagonalisation with a budget**: a machine $D$ that runs within $f$ and does the opposite of every machine that runs within $g$, which needs a universal simulation and a **clock**.
- **Time hierarchy**: $g \log g = o(f)$ and $f$ time-constructible give $\mathsf{TIME}(g) \subsetneq \mathsf{TIME}(f)$; the $\log$ is the simulation overhead. Hence $\mathsf{P} \ne \mathsf{EXP}$ and EXP-complete problems are provably not in P.
- **Space hierarchy**: $g = o(f)$ suffices, because space simulation has constant overhead; a step counter keeps $D$ halting. With Savitch: $\mathsf{NL} \ne \mathsf{PSPACE} \ne \mathsf{EXPSPACE}$.
- **Constructibility is essential**: the gap theorem gives empty gaps for non-constructible bounds.
- **Lazy diagonalisation** proves the nondeterministic time hierarchy: copy cheaply along an interval, flip once at the far end by brute force.
- **Padding** transfers equalities upwards and separations downwards ($\mathsf{EXP} \ne \mathsf{NEXP} \Rightarrow \mathsf{P} \ne \mathsf{NP}$), and with a hierarchy gives results like $\mathsf{P} \ne \mathsf{SPACE}(n)$.
- Diagonalisation treats machines as black boxes, so it **relativises**, which is why it cannot by itself settle $\mathsf{P}$ versus $\mathsf{NP}$ (lesson 7).
:::
