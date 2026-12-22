---
title: "Algorithmic game theory"
minutes: 180
objectives:
  - "Explain why computing a Nash equilibrium is PPAD-complete, what is known about approximate equilibria, and how zero-sum games differ"
  - "Prove that no-regret dynamics converge to equilibrium in zero-sum games and to coarse correlated equilibria in general"
  - "Prove the 4/3 price-of-anarchy bound for selfish routing with linear latencies, and explain smoothness arguments"
  - "Prove truthfulness of the second-price auction, derive Myerson's optimal reserve price, and prove a prophet inequality"
  - "State open problems in equilibrium computation, mechanism design and fair division, with concrete leads"
---

Every time you open a navigation app at rush hour, millions of drivers are each choosing the route
that is fastest *for them*. Every time you load a web page with adverts, an auction among
advertisers runs in milliseconds. Neither system has a central planner choosing the socially best
outcome: the outcome emerges from self-interested agents. Three questions follow, and each is now a
research area. *Can the outcome be computed?* (Is finding an equilibrium tractable?) *How bad can
it be?* (The **price of anarchy**.) *Can we design the rules so that self-interest produces good
outcomes?* (**Mechanism design**.) **Algorithmic game theory** answers them with the tools of this
course: complexity classes, approximation ratios, online learning and LP duality. This lesson proves
one central theorem from each strand, runs the ideas in code, and lists what remains open.

## Equilibria and the complexity of finding them

A **bimatrix game** has payoff matrices $A, B \in \mathbb{R}^{m \times n}$: if the row player plays
$i$ and the column player $j$, they receive $A_{ij}$ and $B_{ij}$. A **mixed strategy** is a
probability vector $x \in \Delta_m$ (or $y \in \Delta_n$). A pair $(x, y)$ is a **Nash equilibrium**
if neither player gains by deviating:
$$x^\top A y \ge e_i^\top A y \ \ \forall i, \qquad x^\top B y \ge x^\top B e_j \ \ \forall j.$$
Nash (1950) proved that every finite game has one, by Brouwer's fixed-point theorem. The proof is
not constructive, and that is the heart of the complexity question.

**Zero-sum games are easy.** If $B = -A$, von Neumann's minimax theorem says $\max_x\min_y x^\top A
y = \min_y\max_x x^\top Ay$, and an equilibrium is the solution of a linear program, found in
polynomial time (**proved**).

**General games are PPAD-complete.** The class **PPAD** (Papadimitriou, "On the complexity of the
parity argument and other inefficient proofs of existence", 1994) contains search problems whose
solutions are guaranteed by a parity argument on a directed graph of exponential size given by a
circuit: if a vertex has an unbalanced degree, another one must too. **Proved:** finding a Nash
equilibrium is PPAD-complete for three or more players (Daskalakis, Goldberg and Papadimitriou, "The
complexity of computing a Nash equilibrium", 2006/2009) and already for two players (Chen, Deng and
Teng, "Settling the complexity of computing two-player Nash equilibria", 2006/2009). PPAD-hardness is
not NP-hardness: a Nash equilibrium always exists, so the decision problem is trivial, and NP-hardness
of a total search problem would imply NP = coNP. It is evidence of intractability of a different kind,
supported by the fact that PPAD contains Brouwer fixed points and other problems that have resisted
polynomial algorithms for decades.

**Approximate equilibria.** An **$\varepsilon$-Nash equilibrium** (payoffs in $[0, 1]$) is one where no
deviation gains more than $\varepsilon$. Lipton, Markakis and Mehta ("Playing large games using simple
strategies", 2003) showed that one exists with supports of size $O(\log n/\varepsilon^2)$, giving an
$n^{O(\log n/\varepsilon^2)}$ algorithm. Rubinstein ("Settling the complexity of computing approximate
two-player Nash equilibria", 2016) proved this quasi-polynomial time is essentially necessary for
small constant $\varepsilon$, assuming an exponential-time hypothesis for PPAD. The best
polynomial-time guarantee is around $\varepsilon \approx 1/3$ (Tsaknakis and Spirakis, 2007, reached
0.3393; Deligkas, Fasoulakis and Markakis, 2022, reached $1/3$). **Open:** the smallest constant
$\varepsilon$ achievable in polynomial time.

For two players, equilibria can be found exactly by **support enumeration**: guess the supports, then
solve the linear **indifference equations** (every strategy in a player's support earns the same
payoff against the opponent's mix). In a **nondegenerate** game the supports have equal size, so the
equations are square.

```python run
import numpy as np
from itertools import combinations

def support_enumeration(A, B):
    m, n = A.shape
    eqs = []
    for k in range(1, min(m, n) + 1):
        for I in combinations(range(m), k):
            for J in combinations(range(n), k):
                # column mix y on J makes row player indifferent on I (and sums to 1)
                My = np.vstack([A[np.ix_(I, J)] - A[np.ix_(I[:1], J)], np.ones(k)])
                Mx = np.vstack([(B[np.ix_(I, J)] - B[np.ix_(I, J[:1])]).T, np.ones(k)])
                rhs = np.zeros(k + 1); rhs[-1] = 1
                try:
                    y = np.linalg.lstsq(My, rhs, rcond=None)[0]
                    x = np.linalg.lstsq(Mx, rhs, rcond=None)[0]
                except np.linalg.LinAlgError:
                    continue
                if min(x) < -1e-9 or min(y) < -1e-9:
                    continue
                X = np.zeros(m); X[list(I)] = x
                Y = np.zeros(n); Y[list(J)] = y
                if (np.allclose(My @ y, rhs) and np.allclose(Mx @ x, rhs)
                        and (A @ Y).max() <= X @ A @ Y + 1e-9 and (X @ B).max() <= X @ B @ Y + 1e-9):
                    eqs.append((X.round(4), Y.round(4)))
    return eqs

# "Battle of the sexes": two pure equilibria and one mixed
A = np.array([[3.0, 0.0], [0.0, 2.0]])
B = np.array([[2.0, 0.0], [0.0, 3.0]])
for X, Y in support_enumeration(A, B):
    print("row", X, " column", Y)
```

There are three equilibria, an odd number. That is no accident: for nondegenerate bimatrix games the
number of equilibria is always odd (**proved**, a consequence of the Lemke–Howson algorithm's path
structure, 1964). The Lemke–Howson algorithm follows such a path, which is exactly a PPAD argument;
Savani and von Stengel ("Hard-to-solve bimatrix games", 2006) built games where every such path is
exponentially long.

## Learning dynamics and no regret

If equilibria are hard to compute, do players ever reach them? A cleaner question: what do simple
learning rules converge to? In the **Hedge** (multiplicative weights) algorithm, a player keeps
weights $w_i$ on its actions, plays $x_t \propto w$, observes the payoff vector $u_t \in [0, 1]^m$ and
updates $w_i \leftarrow w_i e^{\eta u_{t,i}}$. Its **regret** after $T$ rounds,
$$R_T = \max_i \sum_{t=1}^T u_{t,i} - \sum_{t=1}^T x_t^\top u_t,$$
is at most $O(\sqrt{T\log m})$ against *any* sequence of payoff vectors (the standard analysis, with
$\eta = \sqrt{8\ln m/T}$). The game-theoretic payoff is the following.

:::theorem No-regret dynamics solve zero-sum games (Freund and Schapire, 1999)
If both players of a zero-sum game with payoffs in $[0, 1]$ have regret at most $R_T$ after $T$
rounds, then the average strategies $(\bar x, \bar y)$ form a $2R_T/T$-approximate Nash equilibrium.
:::

:::proof
Let $v_t = x_t^\top A y_t$. The row player maximises $x^\top Ay$, so its regret bound reads
$\max_i (A\bar y)_i \cdot T - \sum_t v_t \le R_T$. The column player minimises, so its bound reads
$\sum_t v_t - \min_j (\bar x^\top A)_j\cdot T \le R_T$. Adding,
$$\max_i (A\bar y)_i - \min_j (\bar x^\top A)_j \le 2R_T/T.$$
The left side is the sum of what each player could gain by deviating from $(\bar x, \bar y)$: the
row player's best response earns $\max_i (A\bar y)_i$, and the column player's best response holds
the row player to $\min_j(\bar x^\top A)_j$, while $\min_j(\bar x^\top A)_j \le \bar x^\top A\bar y \le
\max_i(A\bar y)_i$. So each player's gain from deviating is at most $2R_T/T$. As a corollary,
$\min_j(\bar x^\top A)_j$ and $\max_i(A\bar y)_i$ squeeze together, which proves the minimax theorem.
$\blacksquare$
:::

```python run
import numpy as np

A = np.array([[0.5, 0.0, 1.0],          # rock-paper-scissors, payoffs rescaled to [0, 1]
              [1.0, 0.5, 0.0],
              [0.0, 1.0, 0.5]])
A = A + np.array([[0.0, 0.05, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]])   # a small asymmetry

def hedge_play(A, T):
    m, n = A.shape
    eta = np.sqrt(8 * np.log(max(m, n)) / T)
    wr, wc = np.zeros(m), np.zeros(n)            # log-weights
    xs, ys = np.zeros(m), np.zeros(n)
    for t in range(T):
        x = np.exp(wr - wr.max()); x /= x.sum()
        y = np.exp(wc - wc.max()); y /= y.sum()
        xs += x; ys += y
        wr += eta * (A @ y)                      # row player maximises
        wc += eta * (1 - x @ A)                  # column player minimises
    return xs / T, ys / T

for T in [100, 1000, 10000]:
    x, y = hedge_play(A, T)
    gap = (A @ y).max() - (x @ A).min()
    print(f"T = {T:5}: avg row {np.round(x, 3)}, avg col {np.round(y, 3)}, duality gap {gap:.4f}")
```

The gap shrinks as $T$ grows, always within the theorem's $O(\sqrt{\log m/T})$ bound. In **general** games, the same
argument shows that the empirical distribution of play under no-regret dynamics converges to a
**coarse correlated equilibrium** (CCE): a distribution over action profiles from which no player
wants to deviate *before* seeing their recommended action. CCEs are a convex set found by LP, and,
perhaps surprisingly, they are what no-regret learning (and hence, plausibly, real automated
bidders) actually reach. Hart and Mas-Colell ("A simple adaptive procedure leading to correlated
equilibrium", 2000) obtained correlated equilibria via swap regret. A recent line asks how fast:
Syrgkanis, Agarwal, Luo and Schapire ("Fast convergence of regularized learning in games", 2015)
and Daskalakis, Fishelson and Golowich ("Near-optimal no-regret learning in general games", 2021)
showed that when *all* players use optimistic Hedge, each player's regret is only
$O(\mathrm{polylog}\,T)$ instead of $\sqrt T$ (**proved**).

## The price of anarchy

The **price of anarchy** (PoA) of a class of games is the worst ratio between the social cost of an
equilibrium and the optimal social cost (Koutsoupias and Papadimitriou, "Worst-case equilibria",
1999). The cleanest setting is **nonatomic selfish routing**: a continuum of drivers, total demand $r$
from $s$ to $t$, each edge $e$ with a latency function $\ell_e(x)$ of its flow $x$. A flow is an
**equilibrium** (Wardrop) if every used path has minimum latency. The social cost is $C(f) =
\sum_e \ell_e(f_e)f_e$, the total travel time.

**Pigou's example.** Two parallel links from $s$ to $t$ with $\ell_1(x) = x$ and $\ell_2(x) = 1$,
demand 1. At equilibrium everyone uses link 1 (its latency is at most 1), for cost 1. The optimum
splits the flow in half: cost $\frac12\cdot\frac12 + \frac12\cdot 1 = \frac34$. The ratio is $\frac43$.

:::theorem PoA of selfish routing with affine latencies (Roughgarden and Tardos, 2002)
If every latency is affine, $\ell_e(x) = a_ex + b_e$ with $a_e, b_e \ge 0$, then every equilibrium
flow $f$ and every feasible flow $f^*$ satisfy $C(f) \le \frac43 C(f^*)$. Pigou's example shows the
bound is tight.
:::

:::proof
*Variational inequality.* At an equilibrium, every driver uses a shortest path with respect to the
latencies $\ell_e(f_e)$. Rerouting the whole demand along the paths of $f^*$ cannot lower anyone's
latency, so
$$\sum_e \ell_e(f_e)f_e \le \sum_e \ell_e(f_e)f^*_e.$$
(Both sides are the total latency of $r$ units of traffic routed by $f$ and by $f^*$, priced at the
*fixed* latencies $\ell_e(f_e)$; equilibrium traffic uses only minimum-latency paths.)

*A pointwise bound.* For each edge, $a_ef_ef^*_e \le a_e(f^*_e)^2 + \frac14a_ef_e^2$, because the
difference is $a_e(f^*_e - f_e/2)^2 \ge 0$. Adding $b_ef^*_e$ to both sides,
$$\ell_e(f_e)f^*_e \le \ell_e(f^*_e)f^*_e + \tfrac14 a_ef_e^2 \le \ell_e(f^*_e)f^*_e + \tfrac14\ell_e(f_e)f_e.$$

*Combine.* Summing over edges, $C(f) \le \sum_e\ell_e(f_e)f^*_e \le C(f^*) + \frac14C(f)$, so
$\frac34 C(f) \le C(f^*)$. $\blacksquare$
:::

Remarkably, the bound does not depend on the network: Pigou's two-link example is already the worst
case. This **independence of network topology** (Roughgarden, 2003) holds for any class of latency
functions. Roughgarden ("Intrinsic robustness of the price of anarchy", 2009) abstracted the proof
into **smoothness**: a game is $(\lambda, \mu)$-smooth if $\sum_i C_i(s^*_i, s_{-i}) \le \lambda C(s^*)
+ \mu C(s)$ for all profiles, and then every equilibrium, and even every CCE reached by no-regret
learners, has cost at most $\frac{\lambda}{1-\mu}$ times optimal. Our proof showed $(1,
\frac14)$-smoothness.

:::example Braess's paradox
**Problem.** Network: $s \to v$ with latency $x$, $s \to w$ with latency 1, $v \to t$ with latency 1,
$w \to t$ with latency $x$; demand 1. Compute the equilibrium cost, then add a free edge $v \to w$
(latency 0) and recompute.

**Plan.** Use symmetry before the new edge; after it, check which path is a best response for
everyone.

**Solution.**

1. Without the new edge, the two paths $s v t$ and $s w t$ are symmetric, so equilibrium splits $\frac12$
   each: every driver's latency is $\frac12 + 1 = \frac32$. Cost $\frac32$.
2. With $v \to w$ free, the path $s v w t$ has latency $f_{sv} + 0 + f_{wt} \le 1 + 1 = 2$, and it is
   never worse than either old path, since $f_{sv} \le 1$ and $f_{wt} \le 1$. At equilibrium everyone
   takes it: $f_{sv} = f_{wt} = 1$ and every latency is 2. Cost 2.
3. The optimum with the new edge is still $\frac32$ (ignore the edge).

```python run
def cost(paths):
    # paths: flows on (s-v-t, s-w-t, s-v-w-t); edge flows from path flows
    a, b, c = paths
    f_sv, f_wt = a + c, b + c
    lat = {"svt": f_sv + 1, "swt": 1 + f_wt, "svwt": f_sv + 0 + f_wt}
    return a * lat["svt"] + b * lat["swt"] + c * lat["svwt"], lat

print("before the new edge, cost:", cost((0.5, 0.5, 0.0))[0])
print("after, equilibrium, latencies:", cost((0.0, 0.0, 1.0))[1], "cost:", cost((0.0, 0.0, 1.0))[0])
print("after, optimum (cost, a%, c%):", min((cost((a / 100, (100 - a - c) / 100, c / 100))[0], a, c)
                                  for a in range(101) for c in range(101 - a)))
```

**Check.** Adding a free road raised everyone's travel time from $\frac32$ to 2, a ratio of
$\frac43$: Braess's network (1968) attains the Roughgarden–Tardos bound. Cities have observed the
reverse effect when closing roads.
:::

## Mechanism design: auctions, reserves and prophets

In **mechanism design** we choose the rules. A seller has one item; bidder $i$ has a private value
$v_i$. A mechanism asks for bids $b_i$, picks a winner and charges a price. It is **truthful**
(dominant-strategy incentive compatible) if bidding $b_i = v_i$ maximises each bidder's utility
$v_i - \text{price}$ (if winning) whatever the others bid.

:::theorem The second-price auction is truthful (Vickrey, 1961)
Give the item to the highest bidder and charge the second-highest bid. Bidding one's true value is a
dominant strategy.
:::

:::proof
Fix the others' bids and let $p = \max_{j \ne i} b_j$. Bidder $i$ wins iff $b_i > p$ (ties broken
arbitrarily) and then pays $p$, which does not depend on $b_i$. So $i$'s utility is $v_i - p$ if it
wins and 0 otherwise. Bidding $v_i$ wins exactly when $v_i - p > 0$, i.e. exactly when winning is
profitable, which is the best possible outcome for every value of $p$. $\blacksquare$
:::

The **VCG mechanism** (Vickrey, 1961; Clarke, 1971; Groves, 1973) generalises this to any social
choice problem: choose the welfare-maximising outcome and charge each agent the harm it imposes on
the others. It is truthful and welfare-optimal, but it needs the optimum to be computed exactly,
which clashes with NP-hardness; Nisan and Ronen ("Algorithmic mechanism design", 1999) founded the
algorithmic study of that tension.

**Revenue.** What maximises the seller's *expected revenue* when values are drawn independently from
known distributions $F_i$ with densities $f_i$? Myerson ("Optimal auction design", 1981) answered
completely for one item: define the **virtual value** $\varphi_i(v) = v - \frac{1 - F_i(v)}{f_i(v)}$.
Then the expected revenue of any truthful mechanism equals its expected *virtual* welfare, so the
optimal mechanism gives the item to the bidder with the highest virtual value, provided it is
positive. For i.i.d. regular values this is a second-price auction with **reserve price**
$r = \varphi^{-1}(0)$. For values uniform on $[0, 1]$, $\varphi(v) = v - (1 - v) = 2v - 1$, so the
reserve is $\frac12$.

```python run
import numpy as np

rng = np.random.default_rng(0)
n_bidders, trials = 2, 200_000
V = rng.random((trials, n_bidders))
top = np.sort(V, axis=1)
first, second = top[:, -1], top[:, -2]
for r in [0.0, 0.3, 0.5, 0.7]:
    price = np.where(first >= r, np.maximum(second, r), 0.0)   # second price with reserve r
    print(f"reserve {r:.1f}: expected revenue {price.mean():.4f}")
print("theory: no reserve 1/3 = 0.3333, optimal reserve 1/2 gives 5/12 =", round(5 / 12, 4))
```

With two uniform bidders the optimal reserve raises revenue from $\frac13$ to $\frac5{12}$, a 25%
gain.
Bulow and Klemperer ("Auctions versus negotiations", 1996) showed the complementary fact that
recruiting *one more bidder* with no reserve beats the optimal reserve (**proved**, for i.i.d.
regular values). With **several items** optimal auctions become wild (randomised, non-monotone);
Hart and Nisan ("Approximate revenue maximization with multiple items", 2012) and Babaioff,
Immorlica, Lucier and Weinberg ("A simple and approximately optimal mechanism for an additive
buyer", 2014) showed that simple mechanisms (sell items separately, or sell the grand bundle,
whichever is better) get a constant fraction, and Daskalakis, Deckelbaum and Tzamos ("Strong duality
for a multiple-good monopolist", 2017) characterised the optimum through optimal transport.

:::example Myerson's reserve for exponential values
**Problem.** A single bidder's value is exponentially distributed with rate $\lambda$ (mean $1/\lambda$).
What take-it-or-leave-it price maximises expected revenue, and does it agree with Myerson's virtual value?

**Plan.** Compute revenue $p \cdot \Pr[v \ge p]$ directly and maximise it; then compute $\varphi$ and its zero.

**Solution.**

1. $\Pr[v \ge p] = e^{-\lambda p}$, so revenue is $R(p) = pe^{-\lambda p}$ and $R'(p) = e^{-\lambda p}(1 -
   \lambda p)$, which vanishes at $p = 1/\lambda$. Revenue there is $\frac{1}{\lambda e}$.
2. Myerson: $F(v) = 1 - e^{-\lambda v}$ and $f(v) = \lambda e^{-\lambda v}$, so $\frac{1 - F(v)}{f(v)} =
   \frac1\lambda$ and $\varphi(v) = v - \frac1\lambda$. Its zero is $v = 1/\lambda$: the same price.
3. With one bidder, "second price with reserve $r$" is just a posted price $r$, so the two answers must agree.

```python run
import numpy as np

lam = 2.0
v = np.random.default_rng(1).exponential(1 / lam, size=400_000)
for p in [0.25, 0.4, 0.5, 0.6, 0.8]:
    print(f"price {p:.2f}: simulated revenue {np.mean(p * (v >= p)):.4f},"
          f" formula {p * np.exp(-lam * p):.4f}")
print("optimum 1/lambda = 0.5, revenue 1/(lambda e) =", round(1 / (lam * np.e), 4))
```

**Check.** The simulated revenue peaks at $p = 0.5 = 1/\lambda$ with value about $0.184 = 1/(2e)$. The
exponential distribution is regular ($\varphi$ is increasing), so Myerson's theorem applies, and with
several i.i.d. exponential bidders the optimal auction is second price with reserve equal to the mean.
:::

**Prophet inequalities** connect auctions to online algorithms. Values $X_1, \dots, X_n$ with known
independent distributions arrive one at a time; you may stop and take the current value, or move on
for ever. A prophet who sees everything gets $\mathbb{E}[\max_i X_i]$.

:::theorem A single threshold gets half the prophet's value (Krengel and Sucheston, 1977; Samuel-Cahn, 1984)
With threshold $\tau = \frac12\mathbb{E}[\max_i X_i]$, accepting the first $X_i \ge \tau$ earns at least
$\frac12\mathbb{E}[\max_i X_i]$. The factor $\frac12$ is optimal.
:::

:::proof
Let $q$ be the probability that some $X_i \ge \tau$, so that the rule accepts something. Write the
reward as $\tau$ for accepting plus the excess $(X_i - \tau)$ of the accepted value. The first part
contributes $q\tau$. Value $X_i$ is accepted when $X_i \ge \tau$ and no earlier value exceeded
$\tau$; the latter event has probability at least $1 - q$ and is independent of $X_i$, so the excess
part contributes at least $(1 - q)\sum_i\mathbb{E}[(X_i - \tau)^+] \ge (1-q)\,\mathbb{E}[(\max_i X_i -
\tau)^+] \ge (1-q)(\mathbb{E}[\max_i X_i] - \tau)$. With $\tau = \frac12\mathbb{E}[\max]$ both parts give
$\tau$ times their probabilities: total $\ge q\tau + (1-q)\tau = \tau$. For optimality, take $X_1 = 1$
and $X_2 = 1/\delta$ with probability $\delta$, else 0: every stopping rule earns at most about 1,
while the prophet earns about 2. $\blacksquare$
:::

Read as mechanism design, the threshold is a **posted price**: offer the item at price $\tau$ to buyers
in order, and the first who values it more buys. Posted prices are truthful and simple, and prophet
inequalities say they lose at most a factor 2 of welfare. Kleinberg and Weinberg ("Matroid prophet
inequalities", 2012) extended this to matroid constraints; for i.i.d. values the optimal constant for
single thresholds is about 0.745 (Correa, Foncea, Hoeksma, Oosterwijk and Vredeveld, "Posted price
mechanisms for a random stream of customers", 2017).

## Fair division and other frontiers

When there is no money, **fair division** asks how to split goods among agents. With indivisible
goods, envy-freeness is impossible (one good, two agents), so relaxations are studied. An allocation
is **EFX** (envy-free up to any good) if no agent $i$ envies agent $j$'s bundle after removing *any*
single good from it. EFX was introduced by Caragiannis, Kurokawa, Moulin, Procaccia, Shah and Wang
("The unreasonable fairness of maximum Nash welfare", 2016).

* **Proved:** EFX allocations exist for two agents with general monotone valuations and for any number
  of agents with identical valuations (Plaut and Roughgarden, "Almost envy-freeness with general
  valuations", 2018), and for three agents with additive valuations (Chaudhury, Garg and Mehlhorn,
  "EFX exists for three agents", 2020).
* **Open:** existence for four or more agents with additive valuations, widely called the most
  important open problem in fair division. In some restricted variants (EFX *orientations*, where goods
  are edges of a graph) non-existence has been shown.
* **Proved, but with huge bounds:** a bounded envy-free cake-cutting protocol for any number of agents
  exists (Aziz and Mackenzie, "A discrete and bounded envy-free cake cutting protocol for any number of
  agents", 2016), with a query bound that is a tower of exponentials; the right bound is **open**.

Other active frontiers: the complexity class **CLS** of gradient-descent-like problems was shown
equal to PPAD $\cap$ PLS (Fearnley, Goldberg, Hollender and Savani, "The complexity of gradient
descent: CLS = PPAD $\cap$ PLS", 2021), which classified finding approximate stationary points of
smooth functions; the communication complexity of approximate Nash equilibria (Babichenko and
Rubinstein, 2017); and mechanisms that use predictions (lesson 3), where the goal is a truthful
mechanism that is near-optimal when the predictions are accurate.

## Open problems and leads

| Question | Status | A concrete lead |
|---|---|---|
| Smallest $\varepsilon$ for $\varepsilon$-Nash in bimatrix games in polynomial time | open (best about $1/3$) | Implement the Tsaknakis–Spirakis descent and search small random games for instances where it stalls above $0.3$; a family of hard instances would be a contribution. |
| EFX existence for 4 agents, additive valuations | open | Write an exhaustive or SAT-based search over small instances (4 agents, 7–9 goods); read the three-agent proof's "champion" and envy-graph arguments first. |
| Simple near-optimal multi-item auctions beyond additive buyers | partly proved | Run the "max of separate and bundle" mechanism against the LP-computed optimum for small discrete distributions to conjecture constants. |
| Fast convergence of learning dynamics to Nash (not just CCE) in classes of general-sum games | open | Measure optimistic Hedge's last-iterate behaviour on random potential games versus random general games. |
| Tight bounds for envy-free cake cutting | open: tower upper bound, $\Omega(n^2)$ lower | Formalise a restricted protocol class and prove a better lower bound there. |
| Price of anarchy of learning outcomes in auctions with predictions or budgets | open, active | Extend the smoothness framework to autobidders with budget constraints; simulate first-price auctions with pacing bidders. |

:::warning Common mistakes
1. **Calling Nash equilibrium "NP-hard".** It is PPAD-complete; the decision version "does an
   equilibrium exist?" is trivial. NP-hardness appears only for equilibria with extra properties
   (for example, "is there an equilibrium with welfare at least $k$?").
2. **Confusing equilibrium concepts.** Nash $\subseteq$ correlated $\subseteq$ coarse correlated. No-regret
   learning gives CCE in general games, Nash only in special classes such as zero-sum games.
3. **Forgetting what the price of anarchy compares.** It is equilibrium cost over *optimal* cost, worst
   case over instances; it says nothing about how equilibria are reached.
4. **"Truthful" for the wrong solution concept.** Dominant-strategy truthfulness (second price) is
   stronger than Bayesian truthfulness (Myerson's mechanism for independent values is both, but many
   multi-item mechanisms are only Bayesian).
5. **Using a reserve price without the regularity assumption.** Myerson's "second price with
   monopoly reserve" is optimal for i.i.d. *regular* values; irregular distributions need ironing.
6. **Overstating prophet inequalities.** The factor $\frac12$ is for adversarial order with known
   independent distributions; random order or i.i.d. values allow better constants.
:::

:::quiz Quick check
- q: "Why is finding a Nash equilibrium of a bimatrix game not believed to be NP-hard?"
  options: ["Because an equilibrium always exists, and NP-hardness of such a total search problem would imply NP = coNP", "Because it is solvable by linear programming", "Because it is in P", "Because PPAD is larger than NP"]
  answer: A
  solution: |
    1. Nash's theorem guarantees existence, so the problem is a total search problem (in TFNP).
    2. If a TFNP problem were NP-hard, a nondeterministic machine could verify "no" answers to SAT through it, giving NP = coNP.
    3. So **A**. B holds only for zero-sum games; C is not known (and believed false); D is false: PPAD is a subclass of TFNP.
- q: "In the Freund-Schapire theorem, each player has regret 30 after $T = 10{,}000$ rounds. What does the theorem guarantee about the average strategies?"
  options: ["They form a 0.006-approximate Nash equilibrium", "They form a 0.003-approximate Nash equilibrium", "They are an exact equilibrium", "Nothing, unless the game is symmetric"]
  answer: A
  solution: |
    1. The guarantee is $2R_T/T = 2 \cdot 30/10000 = 0.006$: **A**.
    2. B forgets the factor 2 (the two players' regrets add); C needs zero regret; D is wrong because the theorem holds for every zero-sum game.
- q: "In Pigou's example, suppose link 2 has latency 0.8 instead of 1 (link 1 still $\\ell_1(x) = x$, demand 1). What is the equilibrium cost?"
  options: ["0.8", "1", "0.75", "0.64"]
  answer: A
  solution: |
    1. At equilibrium, link 1 carries flow $x$ with latency $x$; drivers move to link 2 once $x > 0.8$.
    2. So $x = 0.8$ on link 1 and $0.2$ on link 2, and every driver's latency is $0.8$.
    3. Cost $= 1 \times 0.8 = 0.8$: **A**. B assumes everyone stays on link 1; C is the old optimum; D is $0.8^2$, the cost on link 1 alone.
- q: "Which statements are proved? Select all that apply."
  type: multi
  options: ["Every equilibrium of nonatomic routing with affine latencies costs at most 4/3 of the optimum", "EFX allocations exist for any number of agents with additive valuations", "The second-price auction is truthful", "Two-player Nash equilibrium is PPAD-complete"]
  answer: [A, C, D]
  solution: |
    1. A: Roughgarden and Tardos (2002).
    2. B: open for four or more agents; proved for three (Chaudhury, Garg and Mehlhorn, 2020).
    3. C: Vickrey (1961); the price does not depend on the winner's own bid.
    4. D: Chen, Deng and Teng (2006/2009).
    5. So **A, C and D**.
:::

## Exercises

:::exercise [easy] Pure equilibria
Write `pure_nash(A, B)` returning the sorted list of all pairs `(i, j)` that are pure Nash equilibria
of the bimatrix game with payoff lists of lists `A` (row player) and `B` (column player).

```python starter
def pure_nash(A, B):
    # your code here
    pass
```

```python tests
A = [[3, 0], [5, 1]]; B = [[3, 5], [0, 1]]                # prisoner's dilemma
assert pure_nash(A, B) == [(1, 1)]
A = [[1, -1], [-1, 1]]; B = [[-1, 1], [1, -1]]            # matching pennies
assert pure_nash(A, B) == []
A = [[3, 0], [0, 2]]; B = [[2, 0], [0, 3]]
assert pure_nash(A, B) == [(0, 0), (1, 1)]
A = [[1, 1], [1, 1]]; B = [[0, 0], [0, 0]]
assert pure_nash(A, B) == [(0, 0), (0, 1), (1, 0), (1, 1)]
```

:::solution
```python
def pure_nash(A, B):
    m, n = len(A), len(A[0])
    out = []
    for i in range(m):
        for j in range(n):
            row_best = all(A[i][j] >= A[k][j] for k in range(m))
            col_best = all(B[i][j] >= B[i][l] for l in range(n))
            if row_best and col_best:
                out.append((i, j))
    return out
```
A pure profile is an equilibrium when each action is a best response to the other: $i$ maximises
column $j$ of $A$, and $j$ maximises row $i$ of $B$. Ties count as best responses, which is why the
constant game has four equilibria. Matching pennies has none in pure strategies, which is why Nash's
theorem needs mixed strategies.
:::
:::

:::exercise [easy] Second-price auctions and truthfulness
Write `second_price(bids)` returning `(winner, price)`: the index of the highest bid (lowest index
on ties) and the highest bid among the others (0 if there is only one bidder). Then the tests check
truthfulness by brute force.

```python starter
def second_price(bids):
    # your code here
    pass
```

```python tests
import random
assert second_price([3, 7, 5]) == (1, 5)
assert second_price([4]) == (0, 0)
assert second_price([6, 6, 1]) == (0, 6)
def utility(i, v, bids):
    w, p = second_price(bids)
    return v - p if w == i else 0
r = random.Random(0)
for _ in range(300):
    n = r.randint(1, 4)
    others = [r.randint(0, 10) for _ in range(n - 1)]
    v = r.randint(0, 10)
    truthful = utility(0, v, [v] + others)
    for b in range(0, 12):
        assert utility(0, v, [b] + others) <= truthful, (v, b, others)
```

:::solution
```python
def second_price(bids):
    winner = max(range(len(bids)), key=lambda i: (bids[i], -i))
    others = [b for i, b in enumerate(bids) if i != winner]
    return winner, (max(others) if others else 0)
```
The key `(bids[i], -i)` picks the highest bid and, among equal bids, the lowest index. The brute-force
test is the theorem in miniature: with the others' bids fixed, no deviation $b$ ever beats bidding
$v$, including the tie cases, because the price never depends on the winner's own bid.
:::
:::

:::exercise [medium] Hedge in a zero-sum game
Write `hedge_zero_sum(A, T)` for a payoff matrix with entries in $[0, 1]$ (row player maximises). Both
players run Hedge with $\eta = \sqrt{8\ln k/T}$ ($k$ = their number of actions) on full payoff
vectors: the row player's payoff vector is $Ay_t$, the column player's is $1 - x_t^\top A$. Return
the average strategies `(xbar, ybar)` as NumPy arrays.

```python starter
import numpy as np

def hedge_zero_sum(A, T):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.optimize import linprog
def value(A):
    m, n = A.shape     # max v s.t. x^T A >= v, x in simplex
    c = np.zeros(m + 1); c[-1] = -1
    A_ub = np.hstack([-A.T, np.ones((n, 1))]); b_ub = np.zeros(n)
    A_eq = np.zeros((1, m + 1)); A_eq[0, :m] = 1
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[1], bounds=[(0, None)] * m + [(None, None)])
    return -res.fun
rng = np.random.default_rng(1)
for _ in range(5):
    A = rng.random((4, 5))
    x, y = hedge_zero_sum(A, 4000)
    assert np.isclose(x.sum(), 1) and np.isclose(y.sum(), 1) and x.min() >= 0 and y.min() >= 0
    gap = (A @ y).max() - (x @ A).min()
    assert gap < 0.08, gap
    v = value(A)
    assert (x @ A).min() - 1e-9 <= v <= (A @ y).max() + 1e-9
```

:::hint
Keep log-weights to avoid overflow: `x = exp(w - w.max()); x /= x.sum()`. Accumulate `x` and `y`
before updating, and update both players with the strategies of the same round.
:::

:::solution
```python
import numpy as np

def hedge_zero_sum(A, T):
    A = np.asarray(A, float)
    m, n = A.shape
    er, ec = np.sqrt(8 * np.log(m) / T), np.sqrt(8 * np.log(n) / T)
    wr, wc = np.zeros(m), np.zeros(n)
    sx, sy = np.zeros(m), np.zeros(n)
    for _ in range(T):
        x = np.exp(wr - wr.max()); x /= x.sum()
        y = np.exp(wc - wc.max()); y /= y.sum()
        sx += x; sy += y
        wr += er * (A @ y)
        wc += ec * (1 - x @ A)
    return sx / T, sy / T
```
Hedge's regret is at most $\sqrt{T\ln k/2}$, so by the Freund–Schapire theorem the duality gap of the
averages is at most about $2\sqrt{\ln 5/(2 \cdot 4000)} \approx 0.028$. The last assertion checks the
sandwich from the proof: the game's value (computed by LP) lies between what $\bar x$ guarantees and
what $\bar y$ concedes.
:::
:::

:::exercise [medium] The prophet's threshold
Write `threshold_reward(samplers, tau, trials, rng)` returning the average reward of the rule "accept
the first value at least `tau`" (reward 0 if none), where `samplers` is a list of functions
`s(rng)` drawing $X_1, X_2, \dots$ in order, and `prophet(samplers, trials, rng)` returning the average
of $\max_i X_i$. The tests check the half-the-prophet guarantee with $\tau = \frac12\mathbb{E}[\max]$.

```python starter
def threshold_reward(samplers, tau, trials, rng):
    pass

def prophet(samplers, trials, rng):
    pass
```

```python tests
import random
r = random.Random(2)
families = [
    [lambda g: g.random() for _ in range(5)],
    [lambda g: 1.0, lambda g: 20.0 if g.random() < 0.05 else 0.0],
    [lambda g, k=k: g.expovariate(1 / (k + 1)) for k in range(6)],
    [lambda g: g.choice([0, 0, 0, 10]) for _ in range(3)] + [lambda g: 2.0],
]
for S in families:
    E = prophet(S, 40000, r)
    got = threshold_reward(S, E / 2, 40000, r)
    assert got >= 0.5 * E * 0.97, (got, E)
assert abs(prophet([lambda g: 1.0, lambda g: 3.0], 10, r) - 3.0) < 1e-12
assert threshold_reward([lambda g: 1.0, lambda g: 3.0], 2.0, 10, r) == 3.0
```

:::hint
For one trial, draw the values in order and return the first one that reaches `tau`. Draw fresh
values for every trial; the prophet and the threshold rule do not need to share samples.
:::

:::solution
```python
def threshold_reward(samplers, tau, trials, rng):
    total = 0.0
    for _ in range(trials):
        for s in samplers:
            x = s(rng)
            if x >= tau:
                total += x
                break
    return total / trials

def prophet(samplers, trials, rng):
    return sum(max(s(rng) for s in samplers) for _ in range(trials)) / trials
```
The second family is the tightness example: a sure 1 followed by a rare 20. The prophet earns about
$1 \cdot 0.95 + 20 \cdot 0.05 = 1.95$, the threshold $0.975$ accepts the sure 1, and no rule can do
much better than about 1 there. The 3% slack in the test absorbs sampling error.
:::
:::

:::exercise [hard] Support enumeration and the odd number of equilibria
Write `all_equilibria(A, B)` for a nondegenerate bimatrix game (NumPy arrays), returning a list of
all Nash equilibria `(x, y)` as NumPy arrays, by enumerating pairs of supports of equal size and
solving the indifference equations. The tests verify equilibrium conditions and the odd count.

```python starter
import numpy as np
from itertools import combinations

def all_equilibria(A, B):
    # your code here
    pass
```

```python tests
import numpy as np
def is_ne(A, B, x, y, tol=1e-7):
    return (A @ y).max() <= x @ A @ y + tol and (x @ B).max() <= x @ B @ y + tol
rng = np.random.default_rng(3)
for _ in range(25):
    m, n = rng.integers(2, 5, size=2)
    A, B = rng.random((m, n)), rng.random((m, n))
    eqs = all_equilibria(A, B)
    assert len(eqs) % 2 == 1, f"nondegenerate games have an odd number of equilibria, got {len(eqs)}"
    for x, y in eqs:
        assert np.isclose(x.sum(), 1) and np.isclose(y.sum(), 1) and x.min() >= -1e-9 and y.min() >= -1e-9
        assert is_ne(A, B, x, y)
A = np.array([[0.0, 1.0], [1.0, 0.0]]); B = 1 - A                # matching pennies
(x, y), = all_equilibria(A, B)
assert np.allclose(x, [0.5, 0.5]) and np.allclose(y, [0.5, 0.5])
```

:::hint
For supports $I, J$ of size $k$, the column mix $y$ on $J$ must satisfy $\sum_{j \in J} (A_{ij} -
A_{i_0 j})y_j = 0$ for $i \in I$ and $\sum_j y_j = 1$: a $(k+1) \times k$ system whose first row is
all zeros; drop it and use `np.linalg.solve` on the remaining square system. Reject if the system is
singular, a probability is negative, or some action outside the support does strictly better.
:::

:::solution
```python
import numpy as np
from itertools import combinations

def all_equilibria(A, B):
    A, B = np.asarray(A, float), np.asarray(B, float)
    m, n = A.shape
    out = []
    for k in range(1, min(m, n) + 1):
        for I in combinations(range(m), k):
            for J in combinations(range(n), k):
                # y on J: rows i in I[1:] indifferent with I[0]; plus sum(y) = 1
                My = np.vstack([A[np.ix_(I[1:], J)] - A[np.ix_(I[:1], J)], np.ones((1, k))])
                Mx = np.vstack([(B[np.ix_(I, J[1:])] - B[np.ix_(I, J[:1])]).T, np.ones((1, k))])
                rhs = np.zeros(k); rhs[-1] = 1
                try:
                    yJ = np.linalg.solve(My, rhs)
                    xI = np.linalg.solve(Mx, rhs)
                except np.linalg.LinAlgError:
                    continue
                if yJ.min() < -1e-12 or xI.min() < -1e-12:
                    continue
                x = np.zeros(m); x[list(I)] = xI
                y = np.zeros(n); y[list(J)] = yJ
                if (A @ y).max() <= x @ A @ y + 1e-9 and (x @ B).max() <= x @ B @ y + 1e-9:
                    out.append((x, y))
    return out
```
In a nondegenerate game every equilibrium has supports of equal size and a unique solution of these
square systems, so enumeration finds each equilibrium exactly once. The cost is exponential (about
$\binom{m}{k}\binom{n}{k}$ systems), consistent with PPAD-hardness; Lemke–Howson is usually faster but
also exponential in the worst case. The odd count is Shapley's index theorem in action: random games
are nondegenerate with probability 1, and the test never sees an even number.
:::
:::

:::exercise [hard] Price of anarchy on parallel links
Demand $r$ is split over parallel links with latencies $\ell_i(x) = a_ix + b_i$ ($a_i, b_i \ge 0$; at
most one link may have $a_i = 0$). Write `equilibrium(a, b, r)` returning the Wardrop flow (all used
links have equal latency $L$, unused links have $b_i \ge L$) and `optimum(a, b, r)` returning the flow
minimising $\sum_i x_i\ell_i(x_i)$. Hint for the second: the optimum is an equilibrium for the
**marginal cost** latencies $2a_ix + b_i$.

```python starter
def equilibrium(a, b, r):
    pass

def optimum(a, b, r):
    pass
```

```python tests
import random
def cost(a, b, x):
    return sum(xi * (ai * xi + bi) for ai, bi, xi in zip(a, b, x))
x = equilibrium([1, 0], [0, 1], 1.0)
assert abs(x[0] - 1) < 1e-6 and abs(x[1]) < 1e-6, x
y = optimum([1, 0], [0, 1], 1.0)
assert abs(y[0] - 0.5) < 1e-6, y
assert abs(cost([1, 0], [0, 1], x) / cost([1, 0], [0, 1], y) - 4 / 3) < 1e-5, "Pigou"
r = random.Random(4)
for _ in range(200):
    k = r.randint(1, 5)
    a = [r.uniform(0.1, 3) for _ in range(k)]
    if r.random() < 0.3:
        a[r.randrange(k)] = 0.0
    b = [r.uniform(0, 3) for _ in range(k)]
    d = r.uniform(0.1, 5)
    x, y = equilibrium(a, b, d), optimum(a, b, d)
    assert abs(sum(x) - d) < 1e-6 and abs(sum(y) - d) < 1e-6 and min(x + y) >= -1e-9
    lat = [ai * xi + bi for ai, bi, xi in zip(a, b, x)]
    L = min(lat)
    assert all(lt <= L + 1e-6 or xi < 1e-9 for lt, xi in zip(lat, x)), "used links must be fastest"
    assert cost(a, b, y) <= cost(a, b, x) + 1e-6
    assert cost(a, b, x) <= 4 / 3 * cost(a, b, y) + 1e-6, "Roughgarden-Tardos"
```

:::hint
For a level $L$, the variable links carry $\sum_{a_i > 0}\max(0, (L - b_i)/a_i)$, which increases in
$L$. Binary search the smallest $L$ at which this reaches $r$; but if the constant link ($a_i = 0$)
has $b_i$ below that level, stop at $L = b_i$ and send the remainder over the constant link.
:::

:::solution
```python
def equilibrium(a, b, r):
    k = len(a)
    def var_flow(L):
        return [max(0.0, (L - b[i]) / a[i]) if a[i] > 0 else 0.0 for i in range(k)]
    lo, hi = min(b), max(b) + r * max(a) + 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if sum(var_flow(mid)) >= r:
            hi = mid
        else:
            lo = mid
    L = hi
    const = [i for i in range(k) if a[i] == 0]
    if const and b[const[0]] < L:
        L = b[const[0]]
        x = var_flow(L)
        x[const[0]] = r - sum(x)
        return x
    x = var_flow(L)
    s = sum(x)
    return [xi * r / s for xi in x]

def optimum(a, b, r):
    return equilibrium([2 * ai for ai in a], b, r)
```
At level $L$, a variable link carries the flow at which its latency equals $L$, so equal latencies on
used links hold by construction, and links with $b_i \ge L$ carry nothing. The constant link caps the
common latency at its $b_i$ and absorbs the excess. The optimum works because the marginal cost of
$x\ell(x) = ax^2 + bx$ is $2ax + b$: at the optimum all used links have equal marginal cost (the KKT
conditions), which is a Wardrop equilibrium for those modified latencies (Beckmann, McGuire and
Winsten, 1956). The random tests confirm the $\frac43$ theorem on hundreds of instances; Pigou's
instance attains it exactly.
:::
:::

:::summary
- Nash equilibria always exist but are PPAD-complete to find, even for two players; zero-sum games are solved by linear programming, and approximate equilibria need quasi-polynomial time under an ETH for PPAD.
- No-regret learning (Hedge) reaches a $2R_T/T$-approximate equilibrium in zero-sum games and coarse correlated equilibria in general games; optimistic dynamics improve regret to polylogarithmic.
- Selfish routing with affine latencies has price of anarchy exactly $\frac43$, proved by a variational inequality plus a pointwise bound; smoothness extends such bounds to learning outcomes.
- Second-price auctions and VCG are truthful; Myerson's virtual values give optimal single-item auctions (reserve $\frac12$ for uniform values), and a threshold at $\frac12\mathbb{E}[\max]$ wins half the prophet's value, which makes posted prices near-optimal.
- Fair division has a famous open problem (EFX for four or more additive agents), and cake cutting's bounded protocols have astronomically large bounds.
- Open directions include the best polynomial-time approximate Nash, simple multi-item auctions, last-iterate convergence of learning, and incentives in systems with automated bidders and predictions.
:::
