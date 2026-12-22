---
title: "Bandits and exploration"
minutes: 100
objectives:
  - "State the multi-armed bandit problem and define action values, regret and the exploration-exploitation trade-off"
  - "Estimate action values incrementally, with sample averages or constant step sizes, and explain when each is right"
  - "Implement and compare epsilon-greedy, optimistic initialisation, UCB1 and Thompson sampling"
  - "Derive the UCB1 bonus from Hoeffding's inequality and relate regret to the Lai-Robbins lower bound"
  - "Derive the gradient-bandit update as stochastic gradient ascent, the seed of every policy-gradient method"
---

You run an online shop and have five designs for the home page. Each visitor sees one design and either buys or does not.
You want as many sales as possible, but you do not know which design is best. Every visitor you send to a weak design is a
lost sale; every visitor you *do not* send to a design you are unsure about is lost information that might have revealed a
better one. Should the next visitor see the design that has done best so far, or one you know less about? The same question
faces a doctor allocating patients in an adaptive trial, a recommender choosing which article to show, and a child deciding
whether to order the usual pizza or try the new place. This tension, the **exploration-exploitation trade-off**, is the
first thing that makes reinforcement learning different from supervised learning: nobody tells you the right answer, you only
learn the reward of the action you actually took. This lesson studies it in its purest form, where there are no states and
no long-term consequences, only repeated choices.

## The k-armed bandit problem

The name comes from slot machines, nicknamed "one-armed bandits". Imagine a row of $k$ of them, each paying out from its
own unknown distribution. At each time step $t = 1, 2, \dots, T$ you pull one **arm** (choose an **action**) $A_t$ and receive
a **reward** $R_t$ drawn from that arm's distribution. Your goal is to maximise the total reward $\sum_t R_t$.

The **action value** of arm $a$ is its expected reward,

$$
q_*(a) = \mathbb{E}[R_t \mid A_t = a].
$$

If you knew $q_*$ you would always pull the best arm, with value $\mu^* = \max_a q_*(a)$. You do not, so you keep an
**estimate** $Q_t(a)$. The arm with the largest estimate is the **greedy** action. Choosing it is **exploiting** what you know;
choosing anything else is **exploring**, which costs reward now but improves your estimates for later.

How do we score a strategy? The standard measure is **regret**: the reward you lost compared with an oracle that always pulls
the best arm,

$$
L_T = T\mu^* - \mathbb{E}\Big[\sum_{t=1}^T R_t\Big].
$$

Write $\Delta_a = \mu^* - q_*(a)$ for the **gap** of arm $a$ and $N_T(a)$ for the number of times it was pulled in $T$ steps.
Since $\mathbb{E}[R_t \mid A_t = a] = q_*(a)$, regroup the sum by arm:

$$
L_T = \sum_a \mathbb{E}[N_T(a)]\,\mu^* - \sum_a \mathbb{E}[N_T(a)]\,q_*(a) = \sum_a \Delta_a\,\mathbb{E}[N_T(a)].
$$

This **regret decomposition** says that regret is the expected number of pulls of each bad arm, weighted by how bad it is.
A good algorithm pulls bad arms rarely, and very bad arms even more rarely. Two simple strategies fail in opposite ways:

| Strategy | What goes wrong | Regret |
|---|---|---|
| Always greedy | an unlucky first reward can make the best arm look bad forever | linear in $T$ (with positive probability it never finds the best arm) |
| Explore with fixed probability $\varepsilon$ | keeps pulling arms it already knows are bad | linear in $T$: about $\varepsilon T \cdot \overline{\Delta}$ |
| UCB, Thompson sampling | explore less as certainty grows | logarithmic in $T$ |

Logarithmic regret is the best possible, as we shall see. Reaching it requires exploring *in proportion to uncertainty*.

## Estimating action values incrementally

The natural estimate is the **sample average**: the mean of the rewards received from arm $a$ so far. You do not need to store
every reward. If $Q_n$ is the average of the first $n - 1$ rewards from an arm, and $R_n$ is the $n$-th,

$$
Q_{n+1} = \frac{1}{n}\sum_{i=1}^n R_i = \frac{1}{n}\Big(R_n + (n - 1)Q_n\Big) = Q_n + \frac{1}{n}\big(R_n - Q_n\big).
$$

This shape appears everywhere in reinforcement learning, so learn it by heart:

$$
\text{new estimate} \leftarrow \text{old estimate} + \text{step size}\times\big(\text{target} - \text{old estimate}\big).
$$

The bracket is an **error**, and the update moves the estimate a fraction of the way towards the target. Every method in this
module, from TD learning to deep Q-networks, is this line with a cleverer target.

With step size $1/n$, each reward ends up with equal weight. That is right when the arm's distribution never changes. If it
drifts (a **nonstationary** problem: tastes change, machines wear), old rewards are misleading and you want recent ones to
count more. A **constant step size** $\alpha \in (0, 1]$ does exactly that. Unrolling $Q_{n+1} = Q_n + \alpha(R_n - Q_n)$:

$$
Q_{n+1} = (1 - \alpha)^n Q_1 + \sum_{i=1}^n \alpha(1 - \alpha)^{n - i} R_i.
$$

The weights $(1 - \alpha)^n + \sum_i \alpha(1 - \alpha)^{n-i}$ sum to 1, and they decay geometrically into the past: an
**exponential recency-weighted average**. The price is that the estimate never settles; it keeps jittering with variance
about $\alpha\sigma^2/(2 - \alpha)$. Stochastic approximation theory (Robbins and Monro, 1951) says a step-size sequence
$\alpha_n$ gives convergence with probability 1 when

$$
\sum_n \alpha_n = \infty \quad\text{(steps big enough to overcome any start)}, \qquad \sum_n \alpha_n^2 < \infty \quad\text{(noise eventually averaged out)}.
$$

$\alpha_n = 1/n$ satisfies both; a constant $\alpha$ fails the second, which is precisely why it can keep tracking a moving target.

```python run
import numpy as np

rng = np.random.default_rng(0)

# 1. Stationary arm: the incremental update gives exactly the sample mean.
rewards = rng.normal(1.0, 1.0, size=1000)
q, n = 0.0, 0
for r in rewards:
    n += 1
    q += (r - q) / n
print(f"incremental mean = {q:.6f}   np.mean = {rewards.mean():.6f}")

# 2. Nonstationary arm: the true value takes a random walk.
true, q_avg, q_const, n = 0.0, 0.0, 0.0, 0
err_avg, err_const = [], []
for t in range(5000):
    true += rng.normal(0, 0.05)              # the arm drifts
    r = true + rng.normal(0, 1.0)
    n += 1
    q_avg += (r - q_avg) / n                 # sample average
    q_const += 0.1 * (r - q_const)           # constant step size
    if t >= 2500:
        err_avg.append(abs(q_avg - true))
        err_const.append(abs(q_const - true))
print(f"mean tracking error, sample average : {np.mean(err_avg):.3f}")
print(f"mean tracking error, alpha = 0.1    : {np.mean(err_const):.3f}")
```

The sample average is anchored to the distant past and falls far behind the drifting truth; the constant step size follows it.

:::example An incremental update by hand
**Problem.** An arm has paid $R_1 = 3$, $R_2 = 5$, $R_3 = 1$. Starting from $Q_1 = 0$, compute $Q_4$ with (a) step size
$1/n$ and (b) constant $\alpha = 0.5$. What weight does $R_1$ get in each?

**Plan.** Apply $Q_{n+1} = Q_n + \alpha_n(R_n - Q_n)$ three times, then read the weights off the unrolled formula.

**Solution.**

1. Sample average: $Q_2 = 0 + 1(3 - 0) = 3$; $Q_3 = 3 + \tfrac12(5 - 3) = 4$; $Q_4 = 4 + \tfrac13(1 - 4) = 3$. That is
   $(3 + 5 + 1)/3 = 3$, as it should be. With $\alpha_1 = 1$ the initial value $Q_1$ is forgotten immediately.
2. Constant $\alpha = 0.5$: $Q_2 = 0 + 0.5(3 - 0) = 1.5$; $Q_3 = 1.5 + 0.5(5 - 1.5) = 3.25$; $Q_4 = 3.25 + 0.5(1 - 3.25) = 2.125$.
3. Weights with $\alpha = 0.5$, $n = 3$: $Q_1$ gets $(0.5)^3 = 0.125$; $R_1$ gets $0.5 \cdot 0.5^2 = 0.125$; $R_2$ gets $0.25$; $R_3$ gets $0.5$.

**Check.** $0.125 \cdot 0 + 0.125 \cdot 3 + 0.25 \cdot 5 + 0.5 \cdot 1 = 0.375 + 1.25 + 0.5 = 2.125$. The weights sum to 1.
With a constant step size the initial guess $Q_1$ keeps some weight forever (it fades geometrically): the estimate is
**biased** by its starting point, a fact exploited by the next section and repaired in a hard exercise.
:::

## Epsilon-greedy and optimistic initial values

The simplest way to explore is **$\varepsilon$-greedy**: with probability $1 - \varepsilon$ take the greedy action, otherwise
pick an arm uniformly at random. Every arm is then tried infinitely often, so every $Q_t(a) \to q_*(a)$; the cost is that
even at the end a fraction $\varepsilon$ of pulls are wasted.

The classic way to compare methods is the **10-armed testbed** of Sutton and Barto: each problem draws $q_*(a) \sim
\mathcal{N}(0, 1)$ for ten arms, rewards are $\mathcal{N}(q_*(a), 1)$, and we average over many problems. The code runs all
problems at once as rows of an array, which keeps it fast.

```python run
import numpy as np
import matplotlib.pyplot as plt

def testbed(eps, q0=0.0, alpha=None, runs=1000, steps=1000, k=10, seed=0):
    rng = np.random.default_rng(seed)
    q_star = rng.normal(0, 1, (runs, k))         # one bandit problem per row
    best = q_star.argmax(axis=1)
    Q = np.full((runs, k), q0)
    N = np.zeros((runs, k))
    rows = np.arange(runs)
    avg_reward, pct_optimal = np.zeros(steps), np.zeros(steps)
    for t in range(steps):
        greedy = np.argmax(Q + 1e-9 * rng.random((runs, k)), axis=1)   # random tie-breaking
        explore = rng.random(runs) < eps
        a = np.where(explore, rng.integers(0, k, runs), greedy)
        r = rng.normal(q_star[rows, a], 1.0)
        N[rows, a] += 1
        step = 1.0 / N[rows, a] if alpha is None else alpha
        Q[rows, a] += step * (r - Q[rows, a])
        avg_reward[t], pct_optimal[t] = r.mean(), (a == best).mean()
    return avg_reward, pct_optimal

settings = {"greedy": dict(eps=0.0), "eps=0.01": dict(eps=0.01), "eps=0.1": dict(eps=0.1),
            "optimistic Q1=5, greedy": dict(eps=0.0, q0=5.0, alpha=0.1)}
fig, ax = plt.subplots(1, 2, figsize=(10, 3.5))
for name, kw in settings.items():
    r, opt = testbed(**kw)
    print(f"{name:24s} reward (last 200) = {r[-200:].mean():.3f}   optimal action (last 200) = {opt[-200:].mean():.1%}")
    ax[0].plot(np.convolve(r, np.ones(20) / 20, "valid"), label=name)
    ax[1].plot(np.convolve(opt, np.ones(20) / 20, "valid"), label=name)
ax[0].set_xlabel("step"); ax[0].set_ylabel("average reward")
ax[1].set_xlabel("step"); ax[1].set_ylabel("fraction optimal action"); ax[1].legend(fontsize=8)
plt.tight_layout(); plt.show()
```

Read the printout row by row. Pure greedy settles quickly and then stops improving: in many problems an unlucky early sample
locked it onto a suboptimal arm. $\varepsilon = 0.1$ learns fastest but can never exceed about 91% optimal actions
($0.9 + 0.1/10$), since one pull in ten is random. $\varepsilon = 0.01$ is still behind at step 1,000, but its ceiling is
99.1%, so it overtakes in the long run.

The last row uses a different trick: **optimistic initial values**. Starting every estimate at $Q_1 = 5$, far above any
plausible reward, makes every arm disappointing when first tried, so a greedy agent cycles through all of them before its
estimates come down to earth. Optimism drives exploration with no randomness at all. It works only at the start, though: once
the estimates are realistic it stops exploring, so it is no help when the problem drifts. The principle behind it,
**optimism in the face of uncertainty**, is the one the next method makes precise.

## Upper confidence bounds

$\varepsilon$-greedy explores blindly: it is as likely to try an arm it has pulled 1,000 times and knows to be poor as one it
has pulled twice. Better: prefer arms whose value is *uncertain* and *might* be high. Act greedily with respect to an
optimistic but plausible value, an **upper confidence bound** on $q_*(a)$.

Where does the bound come from? For rewards in $[0, 1]$, **Hoeffding's inequality** bounds how far a sample mean of $n$
independent draws can overshoot or undershoot its expectation:

$$
\Pr\big(q_*(a) \ge Q(a) + u\big) \le e^{-2nu^2}.
$$

Choose the failure probability to shrink with time, say $t^{-4}$, so that over the whole run the bounds almost never fail.
Solving $e^{-2nu^2} = t^{-4}$ for $u$ gives $u = \sqrt{2\ln t / n}$. That is **UCB1** (Auer, Cesa-Bianchi and Fischer, 2002):

$$
A_t = \arg\max_a \left[\,Q_t(a) + \sqrt{\frac{2\ln t}{N_t(a)}}\,\right],
$$

with every arm pulled once first (an arm with $N_t(a) = 0$ has an infinite bound). The bonus shrinks as an arm is pulled
($N$ grows) and grows slowly for arms that are neglected ($\ln t$ grows), so no arm is abandoned for ever but bad arms are
revisited only rarely. A careful analysis gives

$$
L_T \le \sum_{a:\,\Delta_a > 0} \frac{8\ln T}{\Delta_a} + \Big(1 + \frac{\pi^2}{3}\Big)\sum_a \Delta_a,
$$

logarithmic in $T$. Can anyone do better than logarithmic? No: Lai and Robbins (1985) proved that any algorithm that is good
on every problem must satisfy

$$
\liminf_{T\to\infty}\frac{L_T}{\ln T} \ge \sum_{a:\,\Delta_a > 0}\frac{\Delta_a}{\mathrm{KL}\big(q_*(a)\,\|\,\mu^*\big)},
$$

where for Bernoulli arms $\mathrm{KL}(p\,\|\,q) = p\ln\frac{p}{q} + (1 - p)\ln\frac{1 - p}{1 - q}$. Hard problems are those
where bad arms look statistically similar to the best one.

:::example UCB1 by hand
**Problem.** At step $t = 10$ a three-armed UCB1 agent has $Q = (0.6, 0.5, 0.8)$ from $N = (5, 3, 2)$ pulls. Which arm does it
pull next? Which arm would greedy pull?

**Plan.** Compute each bonus $\sqrt{2\ln 10 / N(a)}$ and add it to $Q(a)$.

**Solution.**

1. $2\ln 10 = 4.605$.
2. Bonuses: $\sqrt{4.605/5} = 0.960$, $\sqrt{4.605/3} = 1.239$, $\sqrt{4.605/2} = 1.517$.
3. Indices: $0.6 + 0.960 = 1.560$, $0.5 + 1.239 = 1.739$, $0.8 + 1.517 = 2.317$. UCB1 pulls **arm 3**.
4. Greedy also picks arm 3 here. Now suppose arm 3 had $Q = 0.3$: its index would be $1.817$, still the largest, so UCB1
   would pull it although it looks worst. With only two samples, a true value as high as $1.8$ cannot be ruled out.

**Check.** Run the same numbers:

```python run
import numpy as np
Q, N, t = np.array([0.6, 0.5, 0.8]), np.array([5, 3, 2]), 10
for q3 in (0.8, 0.3):
    Q[2] = q3
    idx = Q + np.sqrt(2 * np.log(t) / N)
    print(f"Q3 = {q3}: indices = {idx.round(3)} -> UCB1 pulls arm {idx.argmax() + 1}, greedy pulls arm {Q.argmax() + 1}")
```
:::

## Thompson sampling

The oldest bandit algorithm is also one of the best. Thompson (1933) proposed: keep a Bayesian **posterior** distribution over
each arm's value, draw one sample from each posterior, and pull the arm whose sample is largest. An arm is thus chosen with
exactly the probability that it is the best, given what you have seen: **probability matching**. Uncertain arms have wide
posteriors and sometimes produce large samples, so they get explored; arms known to be poor have narrow posteriors centred
low, and are almost never chosen.

For rewards that are 0 or 1 (a sale or not) with unknown probability $p_a$, a $\mathrm{Beta}(1, 1)$ (uniform) prior is
conjugate: after $s_a$ successes and $f_a$ failures the posterior is $\mathrm{Beta}(1 + s_a, 1 + f_a)$. The whole algorithm
is three lines. The comparison below measures **pseudo-regret** $\sum_t \Delta_{A_t}$ (the expected loss given the actions
chosen), averaged over 100 runs, against the Lai-Robbins rate. (It runs 20,000 steps, so give it a few seconds.)

```python run
import numpy as np

p = np.array([0.30, 0.45, 0.50, 0.55, 0.60])      # true success probabilities (unknown to the agent)
k, runs, T = len(p), 100, 20000
gaps = p.max() - p
rows = np.arange(runs)

def run(algo, seed=1):
    rng = np.random.default_rng(seed)
    S, F = np.zeros((runs, k)), np.zeros((runs, k))   # successes and failures per arm
    regret = np.zeros(T)
    for t in range(T):
        N = S + F
        if algo == "eps-greedy":
            Q = S / np.maximum(N, 1)
            a = np.where(rng.random(runs) < 0.1, rng.integers(0, k, runs),
                         np.argmax(Q + 1e-9 * rng.random((runs, k)), axis=1))
        elif algo == "UCB1":
            if t < k:
                a = np.full(runs, t)                  # pull each arm once
            else:
                a = np.argmax(S / N + np.sqrt(2 * np.log(t + 1) / N), axis=1)
        else:                                         # Thompson sampling
            a = np.argmax(rng.beta(S + 1, F + 1), axis=1)
        r = rng.random(runs) < p[a]
        S[rows, a] += r
        F[rows, a] += ~r
        regret[t] = gaps[a].mean()
    return np.cumsum(regret)

def kl(x, y):
    return x * np.log(x / y) + (1 - x) * np.log((1 - x) / (1 - y))
lr_const = sum(gaps[i] / kl(p[i], p.max()) for i in range(k) if gaps[i] > 0)

for algo in ["eps-greedy", "UCB1", "Thompson"]:
    L = run(algo)
    slope = (L[-1] - L[-5001]) / 5000                 # regret added per step near the end
    print(f"{algo:10s} regret at T=1000: {L[999]:6.1f}   T=5000: {L[4999]:6.1f}   "
          f"T=20000: {L[-1]:6.1f}   recent regret per step: {slope:.4f}")
print(f"Lai-Robbins asymptotic rate: {lr_const:.1f} * ln T  (= {lr_const * np.log(T):.1f} at T={T})")
```

Look at the last column first. $\varepsilon$-greedy's regret per step has settled at a constant, $0.1 \times$ the average gap
$= 0.012$, and will stay there for ever: its regret is a straight line. UCB1's total is still the larger at $T = 20{,}000$,
because its constant 2 inside the square root is conservative and makes it explore heavily early on, but its regret per step
is already lower and keeps falling like $\ln T / T$, so the curves must cross. Thompson sampling, which adapts to the actual
shape of the posterior rather than to a worst-case bound, is far ahead of both; Agrawal and Goyal (2012) proved that it
attains the Lai-Robbins rate for Bernoulli arms. (That lower bound is asymptotic, so at moderate $T$ a good algorithm can sit
below the curve $c\ln T$; compare growth rates, not single numbers.)

## Gradient bandits: learning preferences instead of values

All the methods so far learn values and derive actions from them. A different family learns a **preference** $H_t(a)$ for
each arm and acts by a softmax, the **policy**

$$
\pi_t(a) = \frac{e^{H_t(a)}}{\sum_b e^{H_t(b)}}.
$$

Only differences in preference matter, so this works even when we have no idea of the scale of rewards. How should the
preferences change? Do gradient ascent on the expected reward $J(H) = \sum_x \pi(x)\,q_*(x)$. Using the softmax derivative
$\partial\pi(x)/\partial H(a) = \pi(x)\big(\mathbb{1}[a = x] - \pi(a)\big)$,

$$
\frac{\partial J}{\partial H(a)} = \sum_x q_*(x)\,\pi(x)\big(\mathbb{1}[a = x] - \pi(a)\big)
= \sum_x \big(q_*(x) - B\big)\,\pi(x)\big(\mathbb{1}[a = x] - \pi(a)\big)
$$

for any constant $B$, since $\sum_x \pi(x)(\mathbb{1}[a = x] - \pi(a)) = \pi(a) - \pi(a) = 0$. The right-hand side is an
expectation over $x \sim \pi$, and replacing $q_*(A_t)$ by the observed $R_t$ keeps it unbiased. One sample gives the
stochastic update

$$
H_{t+1}(a) = H_t(a) + \alpha\,(R_t - \bar R_t)\big(\mathbb{1}[a = A_t] - \pi_t(a)\big)\quad\text{for all } a,
$$

where the **baseline** $\bar R_t$ is the running average reward. If the reward beats the baseline, the chosen arm's
preference goes up and all others go down; if it falls short, the reverse. The baseline does not change the expected
update, but it can hugely reduce its variance. Watch what happens when every true value is shifted up by 4, so all rewards
are positive:

```python run
import numpy as np

def gradient_bandit(alpha, baseline, runs=500, steps=1000, k=10, seed=0):
    rng = np.random.default_rng(seed)
    q_star = rng.normal(4.0, 1.0, (runs, k))          # all values around +4
    best = q_star.argmax(axis=1)
    H = np.zeros((runs, k))
    rbar = np.zeros(runs)
    rows = np.arange(runs)
    opt = np.zeros(steps)
    for t in range(steps):
        pi = np.exp(H - H.max(axis=1, keepdims=True))
        pi /= pi.sum(axis=1, keepdims=True)
        a = (rng.random((runs, 1)) < pi.cumsum(axis=1)).argmax(axis=1)   # sample from pi
        r = rng.normal(q_star[rows, a], 1.0)
        if baseline:
            rbar += (r - rbar) / (t + 1)
        onehot = np.zeros((runs, k)); onehot[rows, a] = 1.0
        H += alpha * (r - rbar)[:, None] * (onehot - pi)
        opt[t] = (a == best).mean()
    return opt

for alpha in (0.1, 0.4):
    for b in (True, False):
        opt = gradient_bandit(alpha, b)
        print(f"alpha={alpha}  baseline={str(b):5s}  optimal action, last 200 steps: {opt[-200:].mean():.1%}")
```

Without a baseline every reward is positive, so every chosen arm gets reinforced; only the *relative* sizes of the
reinforcements separate good arms from bad, and learning is slow and noisy. This **log-derivative** trick, an unbiased
gradient from samples, plus a baseline to cut variance, is exactly how the REINFORCE and actor-critic methods of lesson 6
train policies in full reinforcement-learning problems.

:::aside Beyond the basic bandit
- **Contextual bandits** see a feature vector $\mathbf{x}_t$ (who the visitor is) before choosing, and learn $q_*(\mathbf{x}, a)$.
  LinUCB (Li, Chu, Langford and Schapire, 2010) puts an upper confidence bound on a linear model; it powers many
  news-recommendation and advertising systems. Contextual bandits sit between bandits and full RL: actions still have no
  effect on future contexts.
- **Adversarial bandits** drop the assumption that rewards come from fixed distributions. EXP3 (Auer and colleagues, 2002) keeps
  exponential weights and gets regret $O(\sqrt{Tk\ln k})$ against any sequence.
- **Best-arm identification** asks a different question: not "earn while learning" but "find the best arm with as few pulls as
  possible", as in a clinical trial that only needs a verdict.
- **Bayes-optimal exploration.** Gittins (1979) showed that, for discounted rewards with independent arms and known priors, the
  optimal policy pulls the arm with the largest **Gittins index**, computable for each arm separately: a rare case where the
  exploration problem has an exact solution.
:::

:::warning Common mistakes
1. **Breaking ties by index.** `np.argmax` returns the *first* maximum. At the start, when all estimates are equal, a greedy agent
   then always tries arm 0 first and may never leave it. Break ties at random (add tiny noise, or pick among `np.flatnonzero(Q == Q.max())`).
2. **Dividing by zero in UCB.** An unpulled arm has $N = 0$; treat its bound as infinite and pull every arm once before using the formula.
3. **Using sample averages on a drifting problem.** With step size $1/n$ the estimate stops moving; use a constant $\alpha$ when the world changes.
4. **Never reducing exploration.** A fixed $\varepsilon$ guarantees linear regret. Decay it, or use a method whose exploration shrinks with uncertainty.
5. **Judging an algorithm on one run.** Bandit learning curves are extremely noisy. Average over hundreds of independent problems and seeds before comparing, and compare growth rates, not single numbers.
6. **Confusing estimated and true values when evaluating.** Regret is measured with the *true* $q_*$; an agent's own $Q$ can be badly wrong, especially for arms it rarely pulls.
:::

:::quiz Quick check
- q: "A greedy agent with all estimates initialised to 0 tries arm 1 first and receives reward 0.2. All rewards are positive. What happens next?"
  options: ["It pulls arm 1 for ever, because its estimate 0.2 beats every untried arm's 0", "It tries every arm once, then picks the best", "It explores at random until the estimates converge", "It switches to the arm with the largest variance"]
  answer: A
  solution: |
    1. After one pull, $Q(1) = 0.2$ and every other $Q(a) = 0$.
    2. Greedy takes the largest estimate, arm 1, and keeps receiving positive rewards, so $Q(1)$ stays positive and above 0.
    3. The other arms are never tried: **A**. This is why pure greedy has linear regret.
    4. B describes optimistic initialisation or UCB, C describes epsilon-greedy, and D is not a rule any of these methods use.
- q: "With a constant step size of 0.5 and an initial estimate of 0, an arm returns rewards 2 and then 4. What is the estimate after both updates?"
  options: ["3", "2.5", "2", "1.5"]
  answer: B
  solution: |
    1. First update: $0 + 0.5(2 - 0) = 1$.
    2. Second update: $1 + 0.5(4 - 1) = 2.5$: **B**.
    3. A is the sample average (step size $1/n$), which would forget the initial 0. C and D come from applying only one update or halving the wrong quantity.
- q: "Which algorithms achieve regret that grows only logarithmically in T on a stationary Bernoulli bandit? Select all that apply."
  type: multi
  options: ["UCB1", "Thompson sampling with Beta priors", "Epsilon-greedy with a fixed epsilon of 0.1", "Pure greedy with sample averages"]
  answer: [A, B]
  solution: |
    1. UCB1 has a regret bound of order $\sum_a \ln T/\Delta_a$: logarithmic. A is correct.
    2. Thompson sampling matches the Lai-Robbins lower bound for Bernoulli arms: logarithmic. B is correct.
    3. A fixed epsilon wastes a fraction $\varepsilon$ of all pulls on random arms for ever, so regret grows linearly. C is wrong.
    4. Greedy can lock onto a bad arm with positive probability and then loses a constant amount per step: linear regret. D is wrong.
- q: "In the gradient-bandit update, what does subtracting the baseline from the reward achieve?"
  options: ["It leaves the expected update unchanged and reduces its variance", "It makes the update an unbiased estimate, which it otherwise is not", "It normalises the preferences so that they sum to 1", "It turns the update into UCB"]
  answer: A
  solution: |
    1. The derivation showed that any constant $B$ can be subtracted because $\sum_x \pi(x)(\mathbb{1}[a = x] - \pi(a)) = 0$, so the expected update is the same gradient with or without it.
    2. With all rewards positive and no baseline, every chosen arm is pushed up; the baseline centres the signal, cutting the variance: **A**.
    3. B is wrong: the update is unbiased either way. C is wrong: the softmax, not the baseline, normalises probabilities. D is unrelated.
:::

## Exercises

:::exercise [easy] One incremental update
Write `update(q, n, r)` that takes the current sample-average estimate `q` of an arm, the number `n` of rewards it already
averages, and a new reward `r`, and returns the new pair `(q, n)`. Do not store past rewards.

```python starter
def update(q, n, r):
    pass
```

```python tests
q, n = 0.0, 0
for r in [3, 5, 1, 7]:
    q, n = update(q, n, r)
assert n == 4, "n should count the rewards seen"
assert abs(q - 4.0) < 1e-12, "the average of 3, 5, 1, 7 is 4"
q, n = update(10.0, 0, 2.0)
assert abs(q - 2.0) < 1e-12, "with n = 0 the old estimate must be forgotten entirely"
import random
random.seed(0)
xs = [random.gauss(0, 1) for _ in range(500)]
q, n = 0.0, 0
for x in xs:
    q, n = update(q, n, x)
assert abs(q - sum(xs) / len(xs)) < 1e-9
```

:::solution
```python
def update(q, n, r):
    n = n + 1
    return q + (r - q) / n, n
```
The new estimate is the old one plus $1/n$ of the error, where $n$ now counts the new reward too. With $n = 1$ the step
size is 1, so the estimate jumps to the first reward and any initial value is forgotten. This needs $O(1)$ memory per arm
whatever the number of pulls.
:::
:::

:::exercise [easy] Epsilon-greedy with fair tie-breaking
Write `epsilon_greedy(Q, eps, rng)` that returns an arm index: with probability `eps` a uniformly random arm, otherwise an
arm with the largest estimate, choosing **uniformly at random among ties**. `rng` is a `numpy.random.Generator`.

```python starter
import numpy as np

def epsilon_greedy(Q, eps, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
Q = np.array([0.1, 0.9, 0.3])
assert all(epsilon_greedy(Q, 0.0, rng) == 1 for _ in range(200)), "eps = 0 must be greedy"
ties = np.array([1.0, 0.0, 1.0, 1.0])
picks = [epsilon_greedy(ties, 0.0, rng) for _ in range(3000)]
counts = np.bincount(picks, minlength=4)
assert counts[1] == 0, "arm 1 is never greedy"
assert all(800 < c < 1200 for c in counts[[0, 2, 3]]), f"ties must be broken uniformly, got {counts}"
picks = [epsilon_greedy(Q, 1.0, rng) for _ in range(3000)]
assert all(800 < c < 1200 for c in np.bincount(picks, minlength=3)), "eps = 1 must be uniform"
picks = np.array([epsilon_greedy(Q, 0.3, rng) for _ in range(6000)])
assert abs((picks == 1).mean() - (0.7 + 0.1)) < 0.03, "greedy arm should be chosen with probability 1 - eps + eps/k"
```

:::solution
```python
import numpy as np

def epsilon_greedy(Q, eps, rng):
    if rng.random() < eps:
        return int(rng.integers(len(Q)))
    best = np.flatnonzero(Q == Q.max())
    return int(rng.choice(best))
```
`np.flatnonzero(Q == Q.max())` lists every arm that attains the maximum, and `rng.choice` picks one of them uniformly.
Note that the greedy arm is chosen with probability $1 - \varepsilon + \varepsilon/k$, not $1 - \varepsilon$, since a random
pick can also land on it; the last test checks exactly this.
:::
:::

:::exercise [medium] The UCB1 rule
Write `ucb1_action(Q, N, t)` for the UCB1 algorithm: if some arm has `N[a] == 0`, return the lowest-index such arm; otherwise
return $\arg\max_a\,Q(a) + \sqrt{2\ln t / N(a)}$. Then use it in `run_ucb1(p, T, seed)`, which plays a Bernoulli bandit with
success probabilities `p` for `T` steps (step numbers $t = 1, \dots, T$) and returns the array of pull counts.

```python starter
import numpy as np

def ucb1_action(Q, N, t):
    pass

def run_ucb1(p, T, seed):
    rng = np.random.default_rng(seed)
    # keep Q (sample averages) and N (counts); return N at the end
    pass
```

```python tests
import numpy as np
assert ucb1_action(np.array([0.5, 0.2, 0.0]), np.array([3, 1, 0]), 5) == 2, "untried arm first"
assert ucb1_action(np.array([0.6, 0.5, 0.8]), np.array([5, 3, 2]), 10) == 2
assert ucb1_action(np.array([0.6, 0.5, 0.3]), np.array([5, 3, 2]), 10) == 2, "the uncertain arm wins"
assert ucb1_action(np.array([0.9, 0.1]), np.array([500, 500]), 1000) == 0
N = run_ucb1([0.2, 0.5, 0.7], 3000, seed=0)
assert N.sum() == 3000 and N.min() >= 1
assert N[2] > 0.75 * 3000, f"the best arm should dominate, got {N}"
assert N[0] < N[1], "the worse arm should be pulled less"
```

:::hint
Use `np.flatnonzero(N == 0)` for untried arms. In `run_ucb1`, after receiving reward `r` from arm `a`, update
`N[a] += 1` and then `Q[a] += (r - Q[a]) / N[a]`.
:::

:::solution
```python
import numpy as np

def ucb1_action(Q, N, t):
    untried = np.flatnonzero(N == 0)
    if len(untried) > 0:
        return int(untried[0])
    return int(np.argmax(Q + np.sqrt(2 * np.log(t) / N)))

def run_ucb1(p, T, seed):
    rng = np.random.default_rng(seed)
    p = np.asarray(p)
    Q = np.zeros(len(p))
    N = np.zeros(len(p), dtype=int)
    for t in range(1, T + 1):
        a = ucb1_action(Q, N, t)
        r = float(rng.random() < p[a])
        N[a] += 1
        Q[a] += (r - Q[a]) / N[a]
    return N
```
The bonus $\sqrt{2\ln t/N(a)}$ is the Hoeffding half-width chosen so that the bound fails with probability about $t^{-4}$. The
third test is the essence of UCB: an arm whose estimate is the lowest is still chosen when it has been sampled so little that
its true value could be the highest. The worst arm (gap 0.5) is pulled less than the middle one (gap 0.2), as the regret
bound's $1/\Delta_a$ dependence predicts.
:::
:::

:::exercise [medium] Thompson sampling for Bernoulli arms
Write `thompson(p, T, seed)` that runs Thompson sampling with $\mathrm{Beta}(1, 1)$ priors on a Bernoulli bandit with success
probabilities `p` for `T` steps, and returns `(counts, successes)`: integer arrays of pulls and of rewards equal to 1, per arm.

```python starter
import numpy as np

def thompson(p, T, seed):
    rng = np.random.default_rng(seed)
    pass
```

```python tests
import numpy as np
counts, succ = thompson([0.2, 0.5, 0.6], 3000, seed=1)
assert counts.sum() == 3000
assert np.all(succ <= counts)
assert counts[2] > 0.7 * 3000, f"best arm should get most pulls, got {counts}"
counts, succ = thompson([0.9, 0.1], 500, seed=2)
assert counts[0] > 450
emp = succ[0] / counts[0]
assert abs(emp - 0.9) < 0.05, "the estimate of the best arm should be accurate"
```

:::hint
Keep `s` and `f` arrays. Each step: `theta = rng.beta(s + 1, f + 1)`, `a = argmax(theta)`, draw `r = rng.random() < p[a]`,
then increment `s[a]` or `f[a]`.
:::

:::solution
```python
import numpy as np

def thompson(p, T, seed):
    rng = np.random.default_rng(seed)
    p = np.asarray(p)
    s = np.zeros(len(p), dtype=int)
    f = np.zeros(len(p), dtype=int)
    for _ in range(T):
        theta = rng.beta(s + 1, f + 1)      # one posterior sample per arm
        a = int(np.argmax(theta))
        if rng.random() < p[a]:
            s[a] += 1
        else:
            f[a] += 1
    return s + f, s
```
The posterior after $s$ successes and $f$ failures under a uniform prior is $\mathrm{Beta}(1 + s, 1 + f)$, by conjugacy.
Sampling once from each posterior and taking the argmax chooses each arm with the posterior probability that it is the best.
Ties among continuous samples have probability zero, so plain `argmax` is fine here.
:::
:::

:::exercise [hard] A gradient bandit
Write `gradient_bandit(means, T, alpha, use_baseline, seed)` that runs the gradient-bandit algorithm on arms with Gaussian
rewards $\mathcal{N}(\text{means}[a], 1)$ for `T` steps, starting from zero preferences. With `use_baseline` the baseline is
the running average of all rewards so far, **including** the current one; otherwise it is 0. Return `(actions, pi)`: the
array of chosen actions and the final policy.

```python starter
import numpy as np

def gradient_bandit(means, T, alpha, use_baseline, seed):
    rng = np.random.default_rng(seed)
    pass
```

```python tests
import numpy as np
means = [4.2, 4.0, 3.5, 4.9, 3.9]
acts, pi = gradient_bandit(means, 2000, 0.1, True, seed=0)
assert len(acts) == 2000 and abs(pi.sum() - 1) < 1e-9 and np.all(pi > 0)
assert (acts[-500:] == 3).mean() > 0.6, "with a baseline the best arm should dominate late on"
assert pi.argmax() == 3
with_b = np.mean([(gradient_bandit(means, 1000, 0.1, True, s)[0][-300:] == 3).mean() for s in range(5)])
without = np.mean([(gradient_bandit(means, 1000, 0.1, False, s)[0][-300:] == 3).mean() for s in range(5)])
assert with_b > without, f"the baseline should help here ({with_b:.2f} vs {without:.2f})"
```

:::hint
Compute the softmax with the maximum subtracted for stability, sample with `rng.choice(k, p=pi)`, update the baseline before
the preferences, and update **every** preference: `H += alpha * (r - rbar) * (onehot - pi)`.
:::

:::solution
```python
import numpy as np

def gradient_bandit(means, T, alpha, use_baseline, seed):
    rng = np.random.default_rng(seed)
    means = np.asarray(means, dtype=float)
    k = len(means)
    H = np.zeros(k)
    rbar = 0.0
    acts = np.empty(T, dtype=int)
    for t in range(T):
        pi = np.exp(H - H.max())
        pi /= pi.sum()
        a = rng.choice(k, p=pi)
        r = rng.normal(means[a], 1.0)
        if use_baseline:
            rbar += (r - rbar) / (t + 1)
        onehot = np.zeros(k); onehot[a] = 1.0
        H += alpha * (r - rbar) * (onehot - pi)
        acts[t] = a
    pi = np.exp(H - H.max())
    return acts, pi / pi.sum()
```
The update is one sample of $\nabla_H \mathbb{E}[R]$: the term $(\mathbb{1}[a = A_t] - \pi(a))$ is $\partial\ln\pi(A_t)/\partial H(a)$,
the **score function**. With rewards near 4 and no baseline, each step pushes the chosen arm up by roughly $0.4(1 - \pi)$
whichever arm it is, and only small differences between arms survive the noise. The baseline turns the signal into "better or
worse than usual", which is what discriminates arms. Lesson 6 uses the same identity with states added.
:::
:::

:::exercise [hard] A constant step size without initial bias
A constant step size leaves weight $(1 - \alpha)^n$ on the arbitrary initial estimate. Sutton and Barto suggest a fix: keep a
trace $o_0 = 0$, $o_n = o_{n-1} + \alpha(1 - o_{n-1})$, and use the step size $\beta_n = \alpha / o_n$. Write
`unbiased_estimates(rewards, alpha, q1)` that returns the list of estimates $Q_2, Q_3, \dots, Q_{n+1}$ after each reward,
starting from `q1`. Then show (in the tests) that the result does not depend on `q1` and equals a normalised exponential
recency-weighted average of the rewards.

```python starter
def unbiased_estimates(rewards, alpha, q1):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
R = rng.normal(2.0, 1.0, size=50)
a = unbiased_estimates(R, 0.2, q1=0.0)
b = unbiased_estimates(R, 0.2, q1=100.0)
assert len(a) == 50
assert np.allclose(a, b), "the initial estimate must have no influence"
assert abs(a[0] - R[0]) < 1e-12, "beta_1 = 1, so Q_2 equals the first reward"
for n in (1, 5, 50):
    w = 0.8 ** np.arange(n - 1, -1, -1)          # weights (1 - alpha)^(n - i)
    assert abs(a[n - 1] - (w @ R[:n]) / w.sum()) < 1e-9, "should be a normalised recency-weighted average"
c = unbiased_estimates(R, 1.0, q1=5.0)
assert np.allclose(c, R), "alpha = 1 tracks the last reward"
```

:::hint
Loop over the rewards, updating `o` first, then `q += (alpha / o) * (r - q)`. For the proof that `q1` drops out, look at the
first step: $o_1 = \alpha$, so $\beta_1 = 1$.
:::

:::solution
```python
def unbiased_estimates(rewards, alpha, q1):
    q, o, out = q1, 0.0, []
    for r in rewards:
        o = o + alpha * (1 - o)
        q = q + (alpha / o) * (r - q)
        out.append(q)
    return out
```
**Why it works.** By induction $o_n = 1 - (1 - \alpha)^n$. At $n = 1$, $\beta_1 = 1$ so $Q_2 = R_1$ and $Q_1$ is wiped out.
Suppose $Q_n = \sum_{i<n} w_i R_i / \sum_{i<n} w_i$ with $w_i = (1 - \alpha)^{n-1-i}$ and $\sum_{i<n} w_i = o_{n-1}/\alpha$.
Then $Q_{n+1} = (1 - \beta_n)Q_n + \beta_n R_n$ with $\beta_n = \alpha/o_n$, and $1 - \beta_n = (1 - \alpha)\,o_{n-1}/o_n$, which
multiplies every old weight by $(1 - \alpha)$ and renormalises. So $Q_{n+1}$ is the recency-weighted average with weights summing
to 1 and no trace of $Q_1$. As $n \to \infty$, $o_n \to 1$ and $\beta_n \to \alpha$: the method becomes an ordinary
constant-step tracker, but without the start-up bias that optimistic initialisation deliberately exploits.
:::
:::

:::summary
- A **k-armed bandit** is repeated choice among actions with unknown reward distributions; you see only the reward of the action you take, so you must trade **exploration** against **exploitation**.
- **Regret** $L_T = \sum_a \Delta_a\,\mathbb{E}[N_T(a)]$ measures the cost of learning; greedy and fixed-$\varepsilon$ strategies have linear regret, and the Lai-Robbins bound shows $\Theta(\ln T)$ is the best possible.
- Every estimate in RL has the form **old + step size × (target − old)**: step size $1/n$ gives sample averages, a constant $\alpha$ gives an exponential recency-weighted average that tracks nonstationary problems.
- **Optimism in the face of uncertainty** drives smart exploration: optimistic initial values are a crude form, **UCB1** adds the Hoeffding bonus $\sqrt{2\ln t/N(a)}$ and achieves logarithmic regret.
- **Thompson sampling** samples from Bayesian posteriors and acts greedily on the sample; with Beta-Bernoulli posteriors it is three lines of code and asymptotically optimal.
- **Gradient bandits** learn softmax preferences by stochastic gradient ascent with the score $\mathbb{1}[a = A_t] - \pi(a)$; a **baseline** leaves the gradient unbiased but cuts its variance, the core idea of policy-gradient methods.
:::
