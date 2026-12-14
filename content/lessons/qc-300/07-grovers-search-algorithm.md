---
title: "Grover's search algorithm"
minutes: 95
objectives:
  - "State the unstructured search problem and its classical query cost"
  - "Build Grover's iteration from a phase oracle and the diffusion operator, and explain diffusion as inversion about the mean"
  - "Derive the two-dimensional rotation picture and the success probability $\\sin^2((2k+1)\\theta)$"
  - "Choose the optimal number of iterations, about $(\\pi/4)\\sqrt{N/M}$, and explain over-rotation"
  - "Simulate Grover's algorithm efficiently and judge honestly what its quadratic speedup buys"
---

A list has a million unsorted entries and exactly one of them is the one you want. All you can do is
point at an entry and ask "is it this one?". A classical computer needs, on average, half a million
questions, and in the worst case 999,999. A quantum computer running **Grover's algorithm** asks
about **785**. Better still, a theorem says no quantum algorithm can do fundamentally better. But
Grover's algorithm has a strange property no classical search has: if you keep going past 785
questions, your chance of success **goes down**, and after about 1,571 it is nearly zero. This
lesson explains both facts with one picture: a vector rotating in a plane.

## Unstructured search

:::definition Unstructured search
Given oracle access to $f:\{0, 1, \dots, N-1\}\to\{0, 1\}$, with $N = 2^n$, find an $x$ with $f(x) = 1$.
Inputs with $f(x) = 1$ are **marked** (or "solutions"); let $M$ be their number. "Unstructured" means
we may assume nothing about $f$ beyond the oracle: no sorting, no smoothness, no algebraic pattern.
:::

Classically, every query checks one input. With $M = 1$, an algorithm that makes $q$ queries finds
the marked item with probability at most about $q/N$, so constant success probability needs
$\Theta(N)$ queries. That is the baseline.

Many hard problems look like this from the outside. Finding a satisfying assignment of a Boolean
formula with $n$ variables is a search over $N = 2^n$ assignments, where $f$ checks one assignment
quickly. Grover's algorithm turns any such brute-force search into one with about $\sqrt N$ oracle
calls.

As in lesson 6, the oracle is used in **phase** form (via kickback with a $|{-}\rangle$ ancilla, or built
directly):

$$
O_f|x\rangle = (-1)^{f(x)}|x\rangle, \qquad\text{equivalently}\qquad O_f = I - 2\sum_{w\ \text{marked}}|w\rangle\langle w| .
$$

## Grover's iteration

Start in the uniform superposition $|s\rangle = H^{\otimes n}|0^n\rangle = \frac{1}{\sqrt N}\sum_x|x\rangle$.
Then repeat the **Grover iteration** $G = D\,O_f$ some number $k$ of times, and measure:

$$
D = 2|s\rangle\langle s| - I = H^{\otimes n}\big(2|0^n\rangle\langle0^n| - I\big)H^{\otimes n}.
$$

$D$ is called the **diffusion operator**. The second form shows how to build it: Hadamards, a
conditional phase flip of every basis state except $|0^n\rangle$, Hadamards. (It equals the first form
because $H^{\otimes n}$ is its own inverse and maps $|0^n\rangle$ to $|s\rangle$.)

```text
             ┌──────────────── repeat k times ────────────────┐
 |0>^n ─[H^n]─┤ O_f ├──[H^n]──[ 2|0><0| - I ]──[H^n]──┤ ... ├── [M]══ x
             └─ oracle ┘ └────────── diffusion D ──────────┘
```

What does $D$ do to amplitudes? Let $|\psi\rangle = \sum_x a_x|x\rangle$ and let
$\bar a = \frac1N\sum_x a_x$ be the **mean amplitude**. Then $\langle s|\psi\rangle = \sqrt N\,\bar a$, so
$2|s\rangle\langle s|\psi\rangle = 2\sqrt N\,\bar a\cdot\frac{1}{\sqrt N}\sum_x|x\rangle = \sum_x 2\bar a\,|x\rangle$, and

$$
\boxed{\;D:\quad a_x \longmapsto 2\bar a - a_x\;}
$$

Each amplitude is reflected about the mean: **inversion about the mean**. Now watch one iteration.
At the start every amplitude is $1/\sqrt N$. The oracle flips the sign of the marked amplitude, which
drags the mean down slightly, to just below $1/\sqrt N$. Inversion about the mean then sends the
unmarked amplitudes to just below $1/\sqrt N$ and the marked amplitude, which sat far *below* the mean
at $-1/\sqrt N$, to about $3/\sqrt N$, far *above* it. Each iteration repeats the trick, pumping
amplitude into the marked item by roughly $2/\sqrt N$ per round. After about $\sqrt N$ rounds it holds
almost all the probability.

```python run
import numpy as np

def grover_amplitudes(n, marked, k):
    N = 2 ** n
    a = np.full(N, 1 / np.sqrt(N))              # |s>
    signs = np.ones(N); signs[list(marked)] = -1
    history = [a.copy()]
    for _ in range(k):
        a = signs * a                           # oracle
        a = 2 * a.mean() - a                    # diffusion: inversion about the mean
        history.append(a.copy())
    return history

n, w = 4, 11
for k, a in enumerate(grover_amplitudes(n, [w], 4)):
    bar = "#" * int(round(40 * a[w] ** 2))
    print(f"after {k} iterations: marked amp {a[w]:+.4f}, others {a[0]:+.4f}, "
          f"P(marked) = {a[w]**2:.4f} {bar}")
```

For $N = 16$ the success probability climbs $0.06 \to 0.47 \to 0.91 \to 0.96$, then *falls* to $0.58$
at the fourth iteration. To understand both the climb and the fall, look at the geometry.

## The two-dimensional picture

Split the basis states into marked and unmarked and define two orthonormal states:

$$
|\beta\rangle = \frac{1}{\sqrt M}\sum_{x\ \text{marked}}|x\rangle, \qquad
|\alpha\rangle = \frac{1}{\sqrt{N-M}}\sum_{x\ \text{unmarked}}|x\rangle .
$$

The starting state lies in their span:

$$
|s\rangle = \sqrt{\tfrac{N-M}{N}}\,|\alpha\rangle + \sqrt{\tfrac{M}{N}}\,|\beta\rangle = \cos\theta\,|\alpha\rangle + \sin\theta\,|\beta\rangle,
\qquad \sin\theta = \sqrt{\tfrac{M}{N}} .
$$

So $|s\rangle$ is a unit vector at angle $\theta$ above the "unmarked" axis in the real plane spanned by
$|\alpha\rangle$ and $|\beta\rangle$. Both pieces of the Grover iteration map this plane into itself, and
both are **reflections** in it:

* $O_f$ flips the sign of every marked amplitude: $a|\alpha\rangle + b|\beta\rangle \mapsto a|\alpha\rangle - b|\beta\rangle$.
  That is the **reflection about the $|\alpha\rangle$ axis**.
* $D = 2|s\rangle\langle s| - I$ keeps $|s\rangle$ and negates anything orthogonal to it: the **reflection
  about the line through $|s\rangle$**.

:::theorem Two reflections make a rotation
In a plane, reflecting about a line at angle $\phi_1$ and then about a line at angle $\phi_2$ is the
rotation by $2(\phi_2 - \phi_1)$.
:::

:::proof
The reflection about the line at angle $\phi$ is $R_\phi = \begin{pmatrix}\cos2\phi & \sin2\phi\\ \sin2\phi & -\cos2\phi\end{pmatrix}$
(it fixes $(\cos\phi, \sin\phi)$ and negates $(-\sin\phi, \cos\phi)$; check both). Multiplying,

$$
R_{\phi_2}R_{\phi_1} = \begin{pmatrix}\cos2\phi_2\cos2\phi_1 + \sin2\phi_2\sin2\phi_1 & \cos2\phi_2\sin2\phi_1 - \sin2\phi_2\cos2\phi_1\\
\sin2\phi_2\cos2\phi_1 - \cos2\phi_2\sin2\phi_1 & \sin2\phi_2\sin2\phi_1 + \cos2\phi_2\cos2\phi_1\end{pmatrix}
= \begin{pmatrix}\cos2\Delta & -\sin2\Delta\\ \sin2\Delta & \cos2\Delta\end{pmatrix},
$$

with $\Delta = \phi_2 - \phi_1$, by the angle-difference formulas. That is the rotation by $2\Delta$. $\blacksquare$
:::

The oracle reflects about the line at angle $0$ (the $|\alpha\rangle$ axis) and the diffusion about the
line at angle $\theta$ (through $|s\rangle$). So **each Grover iteration rotates the state by $2\theta$
towards $|\beta\rangle$**:

```text
   |beta> (marked)
      ^
      |        . G^2|s>  at angle 5 theta
      |      .
      |    .   G|s>      at angle 3 theta
      |  .   .
      | .  .   |s>       at angle theta
      |. .  .
      +-------------------->  |alpha> (unmarked)
   each step:  reflect about |alpha> (oracle), then about |s> (diffusion)  =  rotate by 2 theta
```

After $k$ iterations the state is at angle $(2k+1)\theta$:

$$
G^k|s\rangle = \cos\big((2k+1)\theta\big)|\alpha\rangle + \sin\big((2k+1)\theta\big)|\beta\rangle,
\qquad
\boxed{\;P_k(\text{marked}) = \sin^2\big((2k+1)\theta\big)\;}
$$

since measuring the state gives a marked $x$ with probability equal to the squared $|\beta\rangle$
component (spread equally over the $M$ marked items).

## How many iterations?

We want $(2k+1)\theta \approx \pi/2$, that is $k \approx \frac{\pi}{4\theta} - \frac12$. For $M \ll N$,
$\theta \approx \sin\theta = \sqrt{M/N}$, so

$$
k_{\text{opt}} \approx \frac{\pi}{4}\sqrt{\frac{N}{M}} .
$$

The number of iterations must be an integer. A safe, standard choice is $k^* = \left\lfloor\frac{\pi}{4\theta}\right\rfloor$.

:::theorem Success probability at the chosen count
With $k^* = \lfloor\pi/(4\theta)\rfloor$, the success probability is at least $\cos^2\theta = 1 - M/N$.
:::

:::proof
Write $\frac{\pi}{4\theta} = k^* + r$ with $0 \le r < 1$. Then $(2k^* + 1)\theta = \frac{\pi}{2} - 2r\theta + \theta = \frac\pi2 + (1 - 2r)\theta$,
and $|1 - 2r| \le 1$, so the final angle is within $\theta$ of $\pi/2$. Hence
$\sin^2((2k^*+1)\theta) \ge \sin^2(\frac\pi2 - \theta) = \cos^2\theta = 1 - \frac MN$. $\blacksquare$
:::

| $N$ | $\theta$ (rad) | $\frac{\pi}{4\theta}$ | $k^*$ | $P_{k^*}$ | classical average ($N/2$) |
|---|---|---|---|---|---|
| 4 | 0.5236 | 1.50 | 1 | 1.000000 | 2 |
| 16 | 0.2527 | 3.11 | 3 | 0.961319 | 8 |
| 64 | 0.1253 | 6.27 | 6 | 0.996586 | 32 |
| 1,024 | 0.03126 | 25.13 | 25 | 0.999461 | 512 |
| $2^{20}$ | 0.000977 | 804.25 | 804 | 0.99999976 | 524,288 |

($M = 1$ throughout.) For $N = 4$, $\sin\theta = \frac12$ so $\theta = \pi/6$ exactly, and one iteration
lands precisely on $|\beta\rangle$: Grover finds one item out of four with certainty after a single query,
where a classical search needs 2.25 queries on average.

## Over-rotation, and not knowing M

The rotation does not stop at $|\beta\rangle$. Keep iterating and the state rotates **past** the marked
axis, towards $-|\alpha\rangle$, and the success probability falls. It is periodic in $k$ with period about
$\pi/(2\theta) \approx \frac{\pi}{2}\sqrt N$: for $N = 64$ it peaks at $k = 6$ ($0.9966$), is essentially zero at
$k = 12$ ($0.0001$) and peaks again at $k = 18$ ($0.9943$).

```python run
import numpy as np
import matplotlib.pyplot as plt

N = 64
theta = np.arcsin(1 / np.sqrt(N))
ks = np.arange(0, 26)
p = np.sin((2 * ks + 1) * theta) ** 2
for k in [0, 3, 6, 9, 12, 15, 18, 24]:
    print(f"k = {k:2d}: P(success) = {p[k]:.4f}")

plt.figure(figsize=(6, 3))
plt.plot(ks, p, "o-", label="Grover, N = 64")
plt.plot(ks, np.minimum(1, (ks + 1) / N), "s--", label="classical, k+1 guesses")
plt.axvline(np.pi / (4 * theta) - 0.5, color="gray", lw=0.8, ls=":")
plt.xlabel("iterations k (oracle queries)")
plt.ylabel("probability of success")
plt.legend()
plt.tight_layout()
plt.show()
```

This is unlike classical search, where more work never hurts. It has two practical consequences.

* **You must know (roughly) how many marked items there are**, because $k_{\text{opt}}$ depends on $M$. With
  $M = 4$ marked items out of $N = 1024$ the right count is about 12, not 25; running 25 iterations would
  rotate by about $50\theta \approx 3.1$ rad and leave you near the bottom of the next trough
  (success probability under 1%).
* **If $M$ is unknown**, there are two remedies. **Randomised iteration counts** (the BBHT algorithm, after
  Boyer, Brassard, Høyer and Tapp): pick $k$ uniformly at random below a bound $K$; averaged over $k$ the
  success probability is at least $\frac14$ once $K \ge 1/\sin 2\theta$, and growing $K$ geometrically
  finds a marked item with $O(\sqrt{N/M})$ expected queries without knowing $M$ (final exercise).
  Or **quantum counting**: estimate $\theta$, hence $M$, with phase estimation (next module), because
  $G$ is a rotation whose eigenvalues are $e^{\pm 2i\theta}$.

With **many** marked items Grover gets easier, not harder: $\theta$ grows and $k_{\text{opt}}$ shrinks like
$\sqrt{N/M}$. When $M = N/4$, $\theta = \pi/6$ and one iteration is exact. When $M > N/2$, $\theta > \pi/4$
and $k^* = 0$: just measure $|s\rangle$, which already succeeds with probability $M/N > \frac12$.

## How good is a quadratic speedup?

:::theorem Optimality (Bennett, Bernstein, Brassard, Vazirani 1997)
Any quantum algorithm that finds a marked item among $N$ with constant success probability, using
oracle access only, needs $\Omega(\sqrt N)$ queries. Grover's algorithm is optimal up to a constant;
in fact Zalka showed the constant $\frac{\pi}{4}$ is optimal too.
:::

The intuition: each query can move amplitude onto the marked item only by an amount of order
$1/\sqrt N$ (the oracle changes a state only in the marked component, which is small for a typical state),
so building amplitude of order 1 takes order $\sqrt N$ queries. The proof is a "hybrid argument";
see Nielsen and Chuang, section 6.6, or Aaronson's lecture notes.

So, for unstructured problems, **quantum computers give a quadratic speedup, not an exponential one**.
That has sober consequences.

* For NP-complete problems by brute force, $2^n$ becomes $2^{n/2}$: still exponential. Quantum computers are
  not believed to solve NP-complete problems efficiently.
* The speedup is in *queries*. Each quantum query runs the classical checker as a reversible circuit on an
  error-corrected machine, which today costs many orders of magnitude more time than a classical
  evaluation. Analyses suggest that quadratic speedups pay off in practice only for very long-running
  problems.
* Yet the idea is general and important: **amplitude amplification** boosts the success probability of
  *any* quantum algorithm from $p$ to near 1 using $O(1/\sqrt p)$ repetitions, instead of the $O(1/p)$ of
  classical repetition. It appears inside many other algorithms.

## Your simulator, step 7: Grover at scale

Inversion about the mean makes Grover cheap to simulate: each iteration is $O(N)$ work with two vector
operations, so 20 qubits (a million amplitudes) take milliseconds per iteration. The gate-level diffusion
$H^{\otimes n}(2|0\rangle\langle0| - I)H^{\otimes n}$ gives exactly the same result, as this check shows.

```python run
import numpy as np

def hadamard_all(state, n):
    H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    psi = state.reshape([2] * n)
    for k in range(n):
        psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def diffusion_mean(a):
    return 2 * a.mean() - a

def diffusion_gates(a, n):
    b = hadamard_all(a, n)
    b = -b
    b[0] = -b[0]                  # 2|0><0| - I: keep |0...0>, flip all others
    return hadamard_all(b, n)

def grover(n, marked, k=None):
    N = 2 ** n
    M = len(marked)
    theta = np.arcsin(np.sqrt(M / N))
    if k is None:
        k = int(np.floor(np.pi / (4 * theta)))
    signs = np.ones(N); signs[list(marked)] = -1
    a = np.full(N, 1 / np.sqrt(N))
    for _ in range(k):
        a = diffusion_mean(signs * a)
    return a, k

rng = np.random.default_rng(0)
v = rng.normal(size=32)
print("gate-level diffusion == inversion about the mean:", np.allclose(diffusion_gates(v, 5), diffusion_mean(v)))

for n in (4, 8, 12, 16, 20):
    a, k = grover(n, marked=[12345 % 2 ** n])
    p = a[12345 % 2 ** n] ** 2
    print(f"n = {n:2d}: N = {2**n:>9,d}, iterations = {k:4d}, P(marked) = {p:.6f}, "
          f"sin^2 formula = {np.sin((2*k+1)*np.arcsin(2**(-n/2)))**2:.6f}")

marked = [3, 100, 777, 901]
a, k = grover(10, marked)
print(f"\n4 marked of 1024: k = {k}, total P(marked) = {np.sum(a[marked]**2):.4f}")
a_bad, _ = grover(10, marked, k=25)
print(f"same search with the single-item count k = 25: P(marked) = {np.sum(a_bad[marked]**2):.4f}  (over-rotated!)")
```

:::example Grover on four items, by hand
**Problem.** $N = 4$ ($n = 2$) with the single marked item $w = 2$ (that is $|10\rangle$). Trace the
amplitudes through one Grover iteration, and then through a second.

**Plan.** Use the oracle (flip the sign of entry 2) and inversion about the mean.

**Solution.**

1. Start: $a = (\frac12, \frac12, \frac12, \frac12)$.
2. Oracle: $(\frac12, \frac12, -\frac12, \frac12)$. Mean: $\bar a = \frac14(\frac12 + \frac12 - \frac12 + \frac12) = \frac14$.
3. Diffusion, $a_x \mapsto 2\bar a - a_x = \frac12 - a_x$: $(0, 0, 1, 0)$. The state is exactly $|10\rangle$:
   measurement finds $w$ with probability 1.
4. A second iteration. Oracle: $(0, 0, -1, 0)$. Mean $-\frac14$. Diffusion $a_x \mapsto -\frac12 - a_x$:
   $(-\frac12, -\frac12, \frac12, -\frac12)$. Success probability back down to $\frac14$.

**Check.** Geometry: $\sin\theta = \sqrt{1/4}$, so $\theta = 30°$. One iteration reaches $3\theta = 90°$
(certain); two reach $5\theta = 150°$, where $\sin^2 150° = \frac14$. ✓ The second iteration over-rotated.
:::

:::example Planning a search over a million items
**Problem.** A search space has $N = 2^{20} = 1\,048\,576$ items. (1) With one marked item, how many
iterations should you run, and what is the success probability? (2) If you are told there are between
1 and 4 marked items but not how many, what goes wrong if you plan for $M = 1$ and in fact $M = 4$?

**Plan.** Compute $\theta = \arcsin\sqrt{M/N}$, $k^* = \lfloor\pi/(4\theta)\rfloor$, and $P = \sin^2((2k+1)\theta)$.

**Solution.**

1. $M = 1$: $\theta = \arcsin(2^{-10}) \approx 9.7656\times10^{-4}$ rad. $\frac{\pi}{4\theta} \approx 804.25$, so $k^* = 804$.
   $P = \sin^2(1609\,\theta) \approx 0.9999998$. Compare $(\pi/4)\sqrt N = 804.2$: the approximation is excellent.
2. $M = 4$: $\theta \approx \arcsin(2^{-9}) \approx 1.9531\times10^{-3}$ rad, twice as large. Running the planned 804 iterations rotates
   to $(2\cdot804 + 1)\theta \approx 3.1426$ rad, almost exactly $\pi$: the state is back near $-|\alpha\rangle$,
   and $P = \sin^2(3.1426) \approx 10^{-6}$. The search fails almost surely.
3. The right count for $M = 4$ is $k^* = \lfloor\pi/(4\theta)\rfloor = 402$, with $P \approx 0.999998$.

**Check.** Doubling $\theta$ halves the optimal count; running the old count does two quarter-turns, i.e.
a half-turn. When $M$ is uncertain, use randomised iteration counts (exercise 8) or quantum counting.

```python run
import numpy as np
N = 2 ** 20
for M, k in [(1, 804), (4, 804), (4, 402)]:
    th = np.arcsin(np.sqrt(M / N))
    print(f"M = {M}, k = {k}: angle = {(2*k+1)*th:.4f} rad, P(success) = {np.sin((2*k+1)*th)**2:.7f}")
```
:::

:::warning Common mistakes
1. **Iterating "as long as you can afford".** Grover's success probability oscillates. Run $\lfloor\pi/(4\theta)\rfloor$ iterations, not more.
2. **Using $\sqrt N$ instead of $\frac{\pi}{4}\sqrt N$**, or forgetting to divide by $\sqrt M$. Both put you far from the peak.
3. **Implementing diffusion as $I - 2|s\rangle\langle s|$ and then worrying.** That is $-D$, which differs by a global phase $-1$ per iteration: harmless for the final probabilities. (Many circuits flip only $|0^n\rangle$ instead of everything else, which gives exactly this.) Mixing the two *within* a controlled version would not be harmless.
4. **Thinking Grover solves NP-complete problems efficiently.** It turns $2^n$ into $2^{n/2}$, which is still exponential, and BBBV says no black-box quantum method does better.
5. **Building the $N\times N$ diffusion matrix in a simulator.** Inversion about the mean, `2 * a.mean() - a`, is the same operator at $O(N)$ cost.
6. **Forgetting that $\theta$ comes from an arcsine.** For large $M/N$ the small-angle approximation $\theta \approx \sqrt{M/N}$ is poor; use `np.arcsin`.
:::

:::quiz Quick check
- q: 'About how many Grover iterations are optimal for one marked item among $N = 10^6$?'
  options: ['About 1,000', 'About 785', 'About 500,000', 'About 20']
  answer: B
  solution: |
    1. $k_{\text{opt}} \approx \frac{\pi}{4}\sqrt{N/M} = \frac{\pi}{4}\cdot1000 \approx 785.4$, and $\lfloor\pi/(4\theta)\rfloor = 785$.
    2. **B**. 1,000 is $\sqrt N$ without the $\pi/4$ factor and would over-rotate (to an angle of about $2000\theta \approx 2.0$ rad, success probability about $0.83$); 500,000 is the classical average; 20 is $\log_2 N$, the cost of a *sorted* search.
- q: 'Inversion about the mean is applied to the amplitudes $(0.5, 0.5, -0.5, 0.5)$. What is the result?'
  options: ['$(0, 0, 1, 0)$', '$(0.5, 0.5, 0.5, 0.5)$', '$(-0.5, -0.5, 0.5, -0.5)$', '$(0, 0, -1, 0)$']
  answer: A
  solution: |
    1. Mean $\bar a = (0.5 + 0.5 - 0.5 + 0.5)/4 = 0.25$.
    2. $a_x \mapsto 2\bar a - a_x = 0.5 - a_x$: $(0, 0, 1, 0)$. **A**.
    3. B ignores the diffusion and undoes the oracle; C is $-a$; D has the sign of the marked amplitude wrong.
- q: 'Which statements about Grover''s algorithm are true? Select all that apply.'
  type: multi
  options:
    - 'Each iteration rotates the state by $2\theta$ in the plane of $|\alpha\rangle$ and $|\beta\rangle$, where $\sin\theta = \sqrt{M/N}$.'
    - 'Running more iterations than optimal can lower the success probability.'
    - 'It solves unstructured search with $O(\log N)$ queries.'
    - 'No quantum algorithm can solve unstructured search with $o(\sqrt N)$ queries.'
    - 'With $M$ marked items the optimal number of iterations grows like $\sqrt{NM}$.'
  answer: [A, B, D]
  solution: |
    1. A: the oracle and diffusion are reflections about lines at angles $0$ and $\theta$; their product is a rotation by $2\theta$.
    2. B: true; the success probability $\sin^2((2k+1)\theta)$ oscillates (over-rotation).
    3. C: false; Grover needs $\Theta(\sqrt N)$ queries.
    4. D: true; this is the BBBV lower bound.
    5. E: false; it is $\frac\pi4\sqrt{N/M}$, which *shrinks* as $M$ grows.
    6. Correct set: **A, B and D**.
- q: 'For $N = 16$ and $M = 4$ marked items, how many iterations give certain success?'
  options: ['0', '1', '2', '3']
  answer: B
  solution: |
    1. $\sin\theta = \sqrt{4/16} = \frac12$, so $\theta = \pi/6$.
    2. One iteration reaches $3\theta = \pi/2$: $P = \sin^2(\pi/2) = 1$. **B**.
    3. With 0 iterations $P = 1/4$; with 2, $\sin^2(5\pi/6) = 1/4$; with 3, $\sin^2(7\pi/6) = 1/4$.
:::

## Exercises

:::exercise [easy] Four items again
For $N = 4$ and the marked item $w = 3$, compute the amplitudes after one and after two Grover
iterations using inversion about the mean, and give both success probabilities. Then check your answers
against $\sin^2((2k+1)\theta)$.

:::solution
1. Start $(\frac12, \frac12, \frac12, \frac12)$. Oracle: $(\frac12, \frac12, \frac12, -\frac12)$, mean $\frac14$.
   Diffusion $a\mapsto\frac12 - a$: $(0, 0, 0, 1)$. $P_1 = 1$.
2. Oracle: $(0, 0, 0, -1)$, mean $-\frac14$. Diffusion $a\mapsto -\frac12 - a$: $(-\frac12, -\frac12, -\frac12, \frac12)$. $P_2 = \frac14$.
3. Formula: $\theta = \arcsin\frac12 = \frac\pi6$. $P_1 = \sin^2\frac\pi2 = 1$, $P_2 = \sin^2\frac{5\pi}{6} = \frac14$. ✓

Which item is marked makes no difference: the algorithm treats all items symmetrically, which is why
the analysis only needs $M$ and $N$.
:::
:::

:::exercise [easy] Inversion about the mean
Write `diffusion(a)` that applies $D = 2|s\rangle\langle s| - I$ to a state vector `a` (real or complex)
in $O(N)$ time.

```python starter
import numpy as np

def diffusion(a):
    # your code here
    pass
```
```python tests
import numpy as np
assert np.allclose(diffusion(np.array([0.5, 0.5, -0.5, 0.5])), [0, 0, 1, 0])
N = 8
s = np.ones(N) / np.sqrt(N)
D = 2 * np.outer(s, s) - np.eye(N)
rng = np.random.default_rng(1)
for _ in range(10):
    v = rng.normal(size=N) + 1j * rng.normal(size=N)
    assert np.allclose(diffusion(v), D @ v), "must equal (2|s><s| - I) v"
assert np.allclose(diffusion(s), s), "D leaves |s> unchanged"
w = np.zeros(N); w[0], w[1] = 1, -1
assert np.allclose(diffusion(w), -w), "D negates vectors orthogonal to |s>"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def diffusion(a):
    a = np.asarray(a)
    return 2 * a.mean() - a
```
$\langle s|a\rangle = \frac{1}{\sqrt N}\sum_x a_x = \sqrt N\,\bar a$, so $2|s\rangle\langle s|a\rangle$ has every entry equal to
$2\bar a$. Note that `mean` of a complex array is complex, which is right: no conjugation is involved
because $|s\rangle$ is real. The tests confirm the two defining properties of a reflection about $|s\rangle$:
it fixes $|s\rangle$ and negates its orthogonal complement.
:::
:::

:::exercise [medium] Planning the run
Write `optimal_iterations(N, M)` returning $\lfloor\pi/(4\theta)\rfloor$ with $\theta = \arcsin\sqrt{M/N}$, and
`success_probability(N, M, k)` returning $\sin^2((2k+1)\theta)$.

```python starter
import numpy as np

def optimal_iterations(N, M=1):
    pass

def success_probability(N, M, k):
    pass
```
```python tests
import numpy as np
assert optimal_iterations(4) == 1
assert optimal_iterations(16) == 3
assert optimal_iterations(1024) == 25
assert optimal_iterations(2 ** 20) == 804
assert optimal_iterations(1024, 4) == 12
assert optimal_iterations(16, 4) == 1
assert optimal_iterations(100, 80) == 0, "if most items are marked, just measure"
assert np.isclose(success_probability(4, 1, 1), 1.0)
assert np.isclose(success_probability(64, 1, 12), np.sin(25 * np.arcsin(1/8)) ** 2)
for N in (8, 100, 4096, 10 ** 6):
    for M in (1, 2, 7):
        k = optimal_iterations(N, M)
        assert success_probability(N, M, k) >= 1 - M / N - 1e-12, "the floor rule guarantees at least 1 - M/N"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def optimal_iterations(N, M=1):
    theta = np.arcsin(np.sqrt(M / N))
    return int(np.floor(np.pi / (4 * theta)))

def success_probability(N, M, k):
    theta = np.arcsin(np.sqrt(M / N))
    return float(np.sin((2 * k + 1) * theta) ** 2)
```
The floor rule lands the final angle within $\theta$ of $\pi/2$ (proved in the lesson), so the success
probability is at least $\cos^2\theta = 1 - M/N$. For $N = 100$, $M = 80$: $\theta \approx 1.107 > \pi/4$, so
$\pi/(4\theta) < 1$ and the rule says zero iterations: measuring $|s\rangle$ already succeeds 80% of the time,
while one iteration would rotate to $3\theta \approx 3.3$ rad and succeed only about 3% of the time.
:::
:::

:::exercise [medium] A Grover simulator
Write `grover_state(n, marked, k)` returning the state vector after $k$ Grover iterations on $n$
qubits with the given list of marked indices, starting from $|s\rangle$. Use a sign vector for the oracle
and inversion about the mean for the diffusion.

```python starter
import numpy as np

def grover_state(n, marked, k):
    # your code here
    pass
```
```python tests
import numpy as np
psi = grover_state(2, [2], 1)
assert np.allclose(psi, [0, 0, 1, 0])
for n, marked in [(5, [7]), (8, [0, 255]), (10, [3, 100, 777, 901]), (12, [4000])]:
    N, M = 2 ** n, len(marked)
    th = np.arcsin(np.sqrt(M / N))
    for k in (0, 1, 3, int(np.pi / (4 * th))):
        psi = grover_state(n, marked, k)
        assert np.isclose(np.linalg.norm(psi), 1), "the state must stay normalised"
        p = np.sum(np.abs(psi[marked]) ** 2)
        assert np.isclose(p, np.sin((2 * k + 1) * th) ** 2), f"n={n}, k={k}: P = {p}"
        assert np.allclose(psi[marked], psi[marked][0]), "marked amplitudes stay equal"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def grover_state(n, marked, k):
    N = 2 ** n
    signs = np.ones(N)
    signs[list(marked)] = -1
    a = np.full(N, 1 / np.sqrt(N))
    for _ in range(k):
        a = signs * a              # oracle O_f
        a = 2 * a.mean() - a       # diffusion D
    return a
```
Every iteration is two $O(N)$ vector operations, so 12 qubits take microseconds and 25 qubits are
still comfortable on a laptop. The tests confirm the geometric prediction exactly: the total marked
probability is $\sin^2((2k+1)\theta)$, shared equally among the marked items (the state never leaves the
plane of $|\alpha\rangle$ and $|\beta\rangle$, in which all marked amplitudes are equal).
:::
:::

:::exercise [medium] The diffusion operator, three ways
Prove that $H^{\otimes n}(2|0^n\rangle\langle0^n| - I)H^{\otimes n} = 2|s\rangle\langle s| - I$, that this operator is
unitary, and that it acts on amplitudes as $a_x \mapsto 2\bar a - a_x$.

:::solution
1. $H^{\otimes n}$ is unitary and Hermitian, so $H^{\otimes n}H^{\otimes n} = I$. Then
   $H^{\otimes n}(2|0^n\rangle\langle0^n| - I)H^{\otimes n} = 2\,(H^{\otimes n}|0^n\rangle)(\langle0^n|H^{\otimes n}) - H^{\otimes n}H^{\otimes n} = 2|s\rangle\langle s| - I$,
   using $H^{\otimes n}|0^n\rangle = |s\rangle$ and, taking the dagger, $\langle0^n|H^{\otimes n} = \langle s|$.
2. Unitarity: $D$ is Hermitian, and $D^2 = 4|s\rangle\langle s|s\rangle\langle s| - 4|s\rangle\langle s| + I = I$ since $\langle s|s\rangle = 1$.
   So $D^\dagger D = D^2 = I$. (Every reflection is its own inverse.)
3. Amplitudes: $\langle x|D|\psi\rangle = 2\langle x|s\rangle\langle s|\psi\rangle - a_x = 2\cdot\frac{1}{\sqrt N}\cdot\frac{1}{\sqrt N}\sum_y a_y - a_x = 2\bar a - a_x$.

The first form tells you how to build $D$ from gates (the middle operator is a multi-controlled phase
flip, $O(n)$ gates with ancillas); the third tells you how to simulate it in $O(N)$.
:::
:::

:::exercise [hard] The rotation, from scratch
Without quoting the theorem on reflections, show directly that in the basis $\{|\alpha\rangle, |\beta\rangle\}$ the
Grover iteration is
$G = \begin{pmatrix}\cos2\theta & -\sin2\theta\\ \sin2\theta & \cos2\theta\end{pmatrix}$, and deduce the formula for
$G^k|s\rangle$ and the success probability. Then explain why the state never leaves this plane.

:::hint
Write $|s\rangle = (\cos\theta, \sin\theta)^T$. Then $O_f = \mathrm{diag}(1, -1)$ and $D = 2|s\rangle\langle s| - I$ is a
$2\times2$ matrix you can write down with double-angle formulas.
:::

:::solution
1. In the basis $(|\alpha\rangle, |\beta\rangle)$, $O_f = \begin{pmatrix}1&0\\0&-1\end{pmatrix}$ (it negates the marked component).
2. $2|s\rangle\langle s| - I = \begin{pmatrix}2\cos^2\theta - 1 & 2\cos\theta\sin\theta\\ 2\cos\theta\sin\theta & 2\sin^2\theta - 1\end{pmatrix} = \begin{pmatrix}\cos2\theta & \sin2\theta\\ \sin2\theta & -\cos2\theta\end{pmatrix}$.
3. $G = DO_f = \begin{pmatrix}\cos2\theta & \sin2\theta\\ \sin2\theta & -\cos2\theta\end{pmatrix}\begin{pmatrix}1&0\\0&-1\end{pmatrix} = \begin{pmatrix}\cos2\theta & -\sin2\theta\\ \sin2\theta & \cos2\theta\end{pmatrix}$: the rotation by $2\theta$.
4. Rotations compose by adding angles, so $G^k$ is the rotation by $2k\theta$, and
   $G^k|s\rangle = (\cos((2k+1)\theta), \sin((2k+1)\theta))^T$. The probability of measuring a marked item is
   the squared $|\beta\rangle$ component: $\sin^2((2k+1)\theta)$.
5. Staying in the plane: $O_f$ maps $|\alpha\rangle \mapsto |\alpha\rangle$ and $|\beta\rangle \mapsto -|\beta\rangle$ (marked and unmarked
   amplitudes are each uniform, and the oracle respects that). $D$ maps any vector $v$ to $2\langle s|v\rangle|s\rangle - v$,
   a combination of $|s\rangle$ and $v$; if $v$ is in the plane so is the result. Starting from $|s\rangle$ in the plane,
   every iterate stays there. The other $N - 2$ dimensions of the Hilbert space are never touched, which is why
   an $N$-dimensional algorithm has a 2-dimensional analysis.
:::
:::

:::exercise [hard] Diffusion from gates, and a harmless sign
Implement the diffusion the way a circuit does it, in two variants:
* `diffusion_plus(a, n)`: $H^{\otimes n}$, then $2|0^n\rangle\langle0^n| - I$ (keep $|0^n\rangle$, negate all other amplitudes), then $H^{\otimes n}$;
* `diffusion_minus(a, n)`: $H^{\otimes n}$, then $I - 2|0^n\rangle\langle0^n|$ (negate only $|0^n\rangle$, the cheaper circuit), then $H^{\otimes n}$.

Show (the tests check it) that the first equals inversion about the mean, the second equals its negative,
and that full Grover runs with either give identical success probabilities.

```python starter
import numpy as np

def hadamard_all(state, n):
    H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    psi = np.asarray(state).reshape([2] * n)
    for k in range(n):
        psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def diffusion_plus(a, n):
    pass

def diffusion_minus(a, n):
    pass
```
```python tests
import numpy as np
rng = np.random.default_rng(2)
for n in (1, 3, 6):
    v = rng.normal(size=2**n) + 1j * rng.normal(size=2**n)
    assert np.allclose(diffusion_plus(v, n), 2 * v.mean() - v)
    assert np.allclose(diffusion_minus(v, n), -(2 * v.mean() - v))
n, w = 7, 50
signs = np.ones(2**n); signs[w] = -1
a = b = np.full(2**n, 2 ** (-n / 2))
for k in range(8):
    a = diffusion_plus(signs * a, n)
    b = diffusion_minus(signs * b, n)
    assert np.isclose(abs(a[w]) ** 2, abs(b[w]) ** 2), "probabilities must agree at every step"
    assert np.allclose(b, (-1) ** (k + 1) * a), "the states differ by a global sign (-1)^k"
print("All tests passed!")
```

:::solution
```python
import numpy as np

def hadamard_all(state, n):
    H = np.array([[1, 1], [1, -1]]) / np.sqrt(2)
    psi = np.asarray(state).reshape([2] * n)
    for k in range(n):
        psi = np.moveaxis(np.tensordot(H, psi, axes=([1], [k])), 0, k)
    return psi.reshape(-1)

def diffusion_plus(a, n):
    b = hadamard_all(a, n).astype(complex)
    b[1:] = -b[1:]                # 2|0><0| - I
    return hadamard_all(b, n)

def diffusion_minus(a, n):
    b = hadamard_all(a, n).astype(complex)
    b[0] = -b[0]                  # I - 2|0><0|
    return hadamard_all(b, n)
```
$I - 2|0^n\rangle\langle0^n| = -(2|0^n\rangle\langle0^n| - I)$, so the second variant is exactly $-D$. Each Grover iteration then
picks up a factor $-1$, a global phase that changes no probability: after $k$ iterations the states differ by
$(-1)^k$. Real circuits use the cheaper variant (a single multi-controlled $Z$ sandwiched between $X$ gates
on every qubit). The sign would matter only if the whole Grover iteration were itself controlled by
another qubit, as in quantum counting, where it shifts the phases that phase estimation measures.
:::
:::

:::exercise [hard] Searching without knowing M
When $M$ is unknown, BBHT choose the iteration count $k$ uniformly at random from $\{0, 1, \dots, K-1\}$.
Write `average_success(N, M, K)` returning the exact average success probability
$\bar P_K = \frac1K\sum_{k=0}^{K-1}\sin^2((2k+1)\theta)$. The tests check it against the closed form
$\bar P_K = \frac12 - \frac{\sin(4K\theta)}{4K\sin(2\theta)}$ and verify BBHT's lemma: $\bar P_K \ge \frac14$ whenever
$K \ge 1/\sin(2\theta)$. Then explain how this gives a search algorithm for unknown $M$.

```python starter
import numpy as np

def average_success(N, M, K):
    # your code here
    pass
```
```python tests
import numpy as np
for N, M, K in [(1024, 1, 100), (1024, 3, 40), (4096, 17, 9), (2**16, 5, 300)]:
    th = np.arcsin(np.sqrt(M / N))
    closed = 0.5 - np.sin(4 * K * th) / (4 * K * np.sin(2 * th))
    assert np.isclose(average_success(N, M, K), closed), f"{(N, M, K)}"
rng = np.random.default_rng(6)
for _ in range(300):
    n = int(rng.integers(4, 21)); N = 2 ** n
    M = int(rng.integers(1, max(2, N // 4)))
    th = np.arcsin(np.sqrt(M / N))
    K = int(np.ceil(1 / np.sin(2 * th))) + int(rng.integers(0, 50))
    assert average_success(N, M, K) >= 0.25 - 1e-12, f"lemma fails at N={N}, M={M}, K={K}"
print("All tests passed!")
```

:::hint
Vectorise: `k = np.arange(K)`, then take the mean of `np.sin((2 * k + 1) * theta) ** 2`. For the closed
form, write $\sin^2 x = \frac{1 - \cos 2x}{2}$ and sum the cosines with the identity
$\sum_{k=0}^{K-1}\cos((2k+1)\phi) = \frac{\sin(2K\phi)}{2\sin\phi}$, with $\phi = 2\theta$.
:::

:::solution
```python
import numpy as np

def average_success(N, M, K):
    theta = np.arcsin(np.sqrt(M / N))
    k = np.arange(K)
    return float(np.mean(np.sin((2 * k + 1) * theta) ** 2))
```
**The closed form.** $\sin^2((2k+1)\theta) = \frac12 - \frac12\cos((2k+1)2\theta)$, and
$\sum_{k=0}^{K-1}\cos((2k+1)\phi) = \frac{\sin(2K\phi)}{2\sin\phi}$ (telescope $2\sin\phi\cos((2k+1)\phi) = \sin((2k+2)\phi) - \sin(2k\phi)$).
With $\phi = 2\theta$: $\bar P_K = \frac12 - \frac{\sin(4K\theta)}{4K\sin 2\theta}$.

**The lemma.** If $K \ge 1/\sin 2\theta$ then $\left|\frac{\sin(4K\theta)}{4K\sin2\theta}\right| \le \frac{1}{4K\sin2\theta} \le \frac14$, so $\bar P_K \ge \frac14$.

**The algorithm (BBHT).** Start with $K = 1$. Repeatedly pick $k$ at random below $K$, run $k$ Grover iterations,
measure, and check the result with one classical oracle call; if it is not marked, multiply $K$ by a constant
$\lambda$ between 1 and $\frac43$ (say $\frac65$) and try again. Once $K$ passes $1/\sin2\theta \approx \frac12\sqrt{N/M}$ each round
succeeds with probability at least $\frac14$, and the geometric growth means the total number of queries is
dominated by the last few rounds: $O(\sqrt{N/M})$ expected queries, the same order as if $M$ were known.
(If no item is marked, stop after $K$ exceeds $\sqrt N$ and report "none", with a small error probability.)
:::
:::

:::summary
- **Unstructured search** over $N$ items with $M$ marked needs $\Theta(N/M)$ classical queries; Grover needs about $\frac\pi4\sqrt{N/M}$.
- One iteration is $G = D\,O_f$: the phase oracle flips marked amplitudes, and the **diffusion** $D = 2|s\rangle\langle s| - I = H^{\otimes n}(2|0\rangle\langle0| - I)H^{\otimes n}$ inverts every amplitude about the mean.
- **Geometry**: in the plane of $|\alpha\rangle$ (unmarked) and $|\beta\rangle$ (marked), $O_f$ and $D$ are reflections, so $G$ rotates by $2\theta$ with $\sin\theta = \sqrt{M/N}$; $P_k = \sin^2((2k+1)\theta)$.
- Run $k^* = \lfloor\pi/(4\theta)\rfloor$ iterations for success probability at least $1 - M/N$. For $N = 4$, $M = 1$ one iteration is exact.
- **Over-rotation**: more iterations can make things worse; you need $M$ (or randomised counts, or quantum counting).
- The speedup is **quadratic and optimal** (BBBV): impressive in principle, sobering for NP-complete problems; the idea generalises as **amplitude amplification**.
- Simulate with a sign vector and `2 * a.mean() - a`: $O(N)$ per iteration, which is the core of this module's project.
:::
