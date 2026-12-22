---
title: "Temporal-difference learning"
minutes: 110
objectives:
  - "Estimate value functions from experience with Monte Carlo methods, first-visit and every-visit"
  - "Derive the TD(0) update, explain bootstrapping, and compare the bias and variance of TD and Monte Carlo targets"
  - "Implement SARSA and Q-learning and explain the on-policy/off-policy difference on the cliff-walking task"
  - "Explain maximisation bias and remove it with double Q-learning; use expected SARSA"
  - "Generalise one-step methods to n-step returns and eligibility traces"
---

Every evening you drive home, and every evening you predict how long it will take. Leaving the office you guess 30 minutes.
Ten minutes in, it starts to rain and traffic slows: you revise your guess to 40. Must you wait until you are home to learn
that your first guess was too low? Of course not: the revised guess, made with more information, is already evidence that the
first was wrong, and you can adjust it on the spot. That idea, learning a guess from a later guess, is **temporal-difference
learning**. Sutton (1988) turned it into an algorithm, and Watkins's Q-learning (1989) and Tesauro's backgammon program
TD-Gammon (1992), which learnt to play at world-champion level purely from games against itself, made it famous. DP (lesson 3)
needed a model of the world; this lesson learns the same values from experience alone.

## Monte Carlo: learning from complete episodes

When the model is unknown, the simplest idea is to use the definition $v_\pi(s) = \mathbb{E}_\pi[G_t \mid S_t = s]$ directly:
run episodes with $\pi$, record the return that followed each visit to $s$, and average. That is **Monte Carlo** (MC) prediction.
If a state appears several times in an episode, **first-visit** MC averages only the return after its first appearance;
**every-visit** MC uses them all. Both converge to $v_\pi$ as the number of visits grows (first-visit trivially, by the law of large
numbers, since its samples are independent and unbiased).

In incremental form, with the bandit update of lesson 1, every-visit MC with a constant step size is

$$
V(S_t) \leftarrow V(S_t) + \alpha\big[G_t - V(S_t)\big].
$$

The **target** $G_t$ is an unbiased sample of $v_\pi(S_t)$. Its weakness is **variance**: $G_t$ sums every random reward and
every random transition until the end of the episode, and the agent must wait until the episode ends before it can update at
all. In a long episode, or a continuing task with no end, that is a serious limitation.

MC also gives a control method. Estimate $q_\pi$ instead of $v_\pi$ (lesson 2 explained why: acting greedily needs no model),
improve the policy greedily, and keep exploring by making it **$\varepsilon$-greedy**: this is generalised policy iteration
(lesson 3) with sampled evaluation. The exploration is essential: a deterministic greedy policy would never try the actions
whose values it needs to estimate.

## TD(0): learning a guess from a guess

The Bellman equation says $v_\pi(s) = \mathbb{E}_\pi[R_{t+1} + \gamma v_\pi(S_{t+1}) \mid S_t = s]$. So $R_{t+1} + \gamma
v_\pi(S_{t+1})$ is also an unbiased sample of $v_\pi(S_t)$, and it is available one step later instead of at the end of the
episode. We do not know $v_\pi(S_{t+1})$, but we have an estimate $V(S_{t+1})$. Using it gives **TD(0)**:

$$
V(S_t) \leftarrow V(S_t) + \alpha\big[\underbrace{R_{t+1} + \gamma V(S_{t+1})}_{\text{TD target}} - V(S_t)\big],
\qquad \delta_t = R_{t+1} + \gamma V(S_{t+1}) - V(S_t).
$$

$\delta_t$ is the **TD error**: how much better or worse things turned out after one step than predicted. Updating an estimate
from another estimate is called **bootstrapping**. TD combines the sampling of MC (no model, a single next state instead of the
expectation over all of them) with the bootstrapping of DP (no waiting for the end). The three methods back up from different
places:

| Method | Target for $V(S_t)$ | Needs a model? | Bootstraps? | Waits until episode end? |
|---|---|---|---|---|
| DP | $\sum_a\pi(a\mid s)[r(s,a) + \gamma\sum_{s'}P(s'\mid s,a)V(s')]$ | yes | yes | no |
| Monte Carlo | $G_t$ | no | no | yes |
| TD(0) | $R_{t+1} + \gamma V(S_{t+1})$ | no | yes | no |

The trade-off is **bias against variance**. The TD target is biased while $V$ is wrong, but its variance is much lower: it
contains one random reward and one random transition. In practice TD usually learns faster. Here is Sutton's classic test: a
**random walk** over five states A to E, starting at C, stepping left or right with equal probability; falling off the right
end gives reward 1, the left end 0, and $\gamma = 1$. The true values are $1/6, 2/6, \dots, 5/6$, the probability of finishing
on the right.

```python run
import numpy as np

TRUE = np.arange(1, 6) / 6                      # states 1..5; 0 and 6 are terminal

def episode(rng):
    s, traj = 3, []
    while s not in (0, 6):
        s2 = s + (1 if rng.random() < 0.5 else -1)
        traj.append((s, 1.0 if s2 == 6 else 0.0, s2))
        s = s2
    return traj

def rms_curve(method, alpha, runs=100, episodes=100):
    errs = np.zeros(episodes)
    for run in range(runs):
        rng = np.random.default_rng(run)
        V = np.full(7, 0.5); V[0] = V[6] = 0.0
        for ep in range(episodes):
            traj = episode(rng)
            if method == "TD":
                for s, r, s2 in traj:                    # update after every step
                    V[s] += alpha * (r + V[s2] - V[s])
            else:
                G = 0.0
                for s, r, s2 in reversed(traj):          # update at the end, every-visit MC
                    G = r + G
                    V[s] += alpha * (G - V[s])
            errs[ep] += np.sqrt(np.mean((V[1:6] - TRUE) ** 2))
    return errs / runs

for method, alphas in [("TD", (0.05, 0.1, 0.15)), ("MC", (0.01, 0.02, 0.04))]:
    for alpha in alphas:
        e = rms_curve(method, alpha)
        print(f"{method} alpha={alpha:4.2f}: RMS error after 10, 50, 100 episodes = "
              f"{e[9]:.3f}, {e[49]:.3f}, {e[99]:.3f}")
```

For every step size tried, TD's error falls faster. The error does not reach zero with a constant step size: the estimates keep
jittering around the truth, as in lesson 1.

:::example TD and Monte Carlo updates by hand
**Problem.** With $V = (V(A), V(B)) = (0.5, 0.5)$, $\gamma = 1$ and $\alpha = 0.5$, the agent experiences one episode:
A, reward 0, B, reward 1, terminal. Update $V$ with TD(0) and with every-visit MC.

**Plan.** TD updates after each step using the current estimate of the next state; MC waits and uses the actual return.

**Solution.**

1. TD, step 1 (A to B, reward 0): $\delta = 0 + V(B) - V(A) = 0.5 - 0.5 = 0$, so $V(A)$ stays 0.5.
2. TD, step 2 (B to terminal, reward 1): $\delta = 1 + 0 - 0.5 = 0.5$, so $V(B) = 0.5 + 0.5 \cdot 0.5 = 0.75$.
3. MC: the returns are $G(A) = 0 + 1 = 1$ and $G(B) = 1$. So $V(A) = 0.5 + 0.5(1 - 0.5) = 0.75$ and $V(B) = 0.75$.

**Check.** MC credited A immediately for the reward at the end. TD did not change $V(A)$ in this episode, because when A was
updated, B's estimate gave no reason to. But B's estimate has now risen, so the *next* time the agent passes from A to B, A's
value will rise too. TD propagates information backwards one step per visit, like a DP sweep done one sample at a time.
:::

:::aside What does TD converge to?
For a fixed policy, a tabular state space and step sizes satisfying the Robbins-Monro conditions, TD(0) converges to $v_\pi$
with probability 1 (Dayan, 1992; Jaakkola, Jordan and Singh, 1994). More revealing is **batch** training: show both methods the
same finite set of episodes over and over until they converge. Batch MC converges to the average observed return from each state,
which minimises squared error on the training data. Batch TD converges to the **certainty-equivalence** estimate: the exact value
function of the maximum-likelihood MDP fitted to the data (the empirical transition frequencies and mean rewards). TD implicitly
uses the Markov structure; MC does not. When the Markov property holds this is why TD generalises better from limited data, and
when it fails, MC can be more robust.
:::

## SARSA: on-policy TD control

To control rather than predict, learn action values with the same idea. After each transition
$(S_t, A_t, R_{t+1}, S_{t+1}, A_{t+1})$, whose five letters name the algorithm, update

$$
Q(S_t, A_t) \leftarrow Q(S_t, A_t) + \alpha\big[R_{t+1} + \gamma Q(S_{t+1}, A_{t+1}) - Q(S_t, A_t)\big],
$$

where $A_{t+1}$ is the action the agent actually takes next, chosen $\varepsilon$-greedily from $Q$. **SARSA** is generalised
policy iteration with one TD evaluation step between improvements. It is **on-policy**: it estimates the value of the policy it
is following, exploration included. It converges to $q_*$ (with probability 1, in the tabular case) if every state-action pair is
visited infinitely often and the policy becomes greedy in the limit, for example with $\varepsilon_t = 1/t$: the **GLIE**
conditions (greedy in the limit with infinite exploration; Singh, Jaakkola, Littman and Szepesvári, 2000).

```text
SARSA
initialise Q(s, a) = 0 for all s, a  (and Q(terminal, .) = 0)
for each episode:
    S <- start;  A <- eps-greedy(Q, S)
    until S is terminal:
        take A, observe R, S'
        A' <- eps-greedy(Q, S')
        Q(S, A) <- Q(S, A) + alpha [R + gamma Q(S', A') - Q(S, A)]
        S, A <- S', A'
```

## Q-learning: off-policy TD control

Watkins's **Q-learning** changes one symbol. It uses the best next action in the target, whatever the agent does next:

$$
Q(S_t, A_t) \leftarrow Q(S_t, A_t) + \alpha\big[R_{t+1} + \gamma\max_{a'}Q(S_{t+1}, a') - Q(S_t, A_t)\big].
$$

Compare with the Bellman optimality equation for $q_*$: the target is a one-sample estimate of
$r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)\max_{a'}q_*(s', a')$. Q-learning is **sample-based value iteration**, and it learns
$q_*$ directly, regardless of the policy used to gather experience, as long as that policy tries every action in every state
infinitely often (Watkins and Dayan, 1992). That makes it **off-policy**: the **behaviour policy** that acts (exploratory) differs
from the **target policy** being learnt (greedy). Off-policy learning is powerful: you can learn from old data, from a human
demonstrator, or from another agent.

The difference matters on Sutton and Barto's **cliff-walking** task: a $4 \times 12$ grid, start bottom-left, goal bottom-right,
the cells between them a cliff. Each step costs 1; stepping into the cliff costs 100 and sends you back to the start. Both agents
use $\varepsilon = 0.1$ and $\alpha = 0.5$.

```python run
import numpy as np

ROWS, COLS = 4, 12
START, GOAL = (3, 0), (3, 11)
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]

def step(s, a):
    r = min(max(s[0] + MOVES[a][0], 0), ROWS - 1)
    c = min(max(s[1] + MOVES[a][1], 0), COLS - 1)
    if r == 3 and 1 <= c <= 10:
        return START, -100.0, False              # fell off: back to the start
    return (r, c), -1.0, (r, c) == GOAL

def eps_greedy(Q, s, eps, rng):
    if rng.random() < eps:
        return int(rng.integers(4))
    return int(rng.choice(np.flatnonzero(Q[s] == Q[s].max())))

def run(method, episodes=400, alpha=0.5, eps=0.1, seed=0):
    rng = np.random.default_rng(seed)
    Q = np.zeros((ROWS, COLS, 4))
    totals = []
    for ep in range(episodes):
        s, total, done = START, 0.0, False
        a = eps_greedy(Q, s, eps, rng)
        while not done:
            s2, r, done = step(s, a)
            total += r
            a2 = eps_greedy(Q, s2, eps, rng)
            if method == "SARSA":
                target = r + (0.0 if done else Q[s2][a2])
            else:
                target = r + (0.0 if done else Q[s2].max())
            Q[s][a] += alpha * (target - Q[s][a])
            s, a = s2, a2
        totals.append(total)
    return np.array(totals), Q

def greedy_path(Q):
    grid = [["." for _ in range(COLS)] for _ in range(ROWS)]
    for c in range(1, 11): grid[3][c] = "#"
    s, steps = START, 0
    while s != GOAL and steps < 50:
        grid[s[0]][s[1]] = "*"
        s, _, _ = step(s, int(Q[s].argmax())); steps += 1
    grid[GOAL[0]][GOAL[1]] = "G"
    return "\n".join("".join(row) for row in grid)

for method in ("SARSA", "Q-learning"):
    results = [run(method, seed=k) for k in range(5)]
    online = np.mean([tot[-100:].mean() for tot, _ in results])
    print(f"{method}: average reward per episode while learning (last 100 episodes) = {online:.1f}")
    print(greedy_path(results[0][1]), "\n")
```

The greedy paths tell the story. Q-learning learns the values of the *optimal* policy, which walks along the cliff edge. But the
agent actually behaves $\varepsilon$-greedily, so it sometimes steps off the edge, and its reward while learning is worse.
SARSA learns the value of the policy it actually follows, exploration included: near the edge, the occasional random step is
costly, so those states have low values, and SARSA learns a safer path well away from the edge. Neither is "right". If exploration
will continue (a robot that keeps learning in the real world), SARSA's caution is what you want; if you will switch to the
greedy policy after training, Q-learning's answer is optimal. With $\varepsilon$ decaying to 0 both converge to the optimal path.

:::example SARSA and Q-learning targets for the same transition
**Problem.** $\gamma = 0.9$, $\alpha = 0.5$, $Q(s, \text{right}) = 2$. The agent moves right, receives $-1$ and lands in $s'$ with
$Q(s', \cdot) = (\text{up}: 1,\ \text{right}: 5,\ \text{down}: -10,\ \text{left}: 0)$. Its $\varepsilon$-greedy policy then
picks the exploratory action *down*. Compute the SARSA and Q-learning updates of $Q(s, \text{right})$, and the expected SARSA
update with $\varepsilon = 0.1$.

**Plan.** Only the target differs: $Q(s', A')$ for SARSA, $\max_{a'}Q(s', a')$ for Q-learning, $\sum_{a'}\pi(a'\mid s')Q(s', a')$
for expected SARSA.

**Solution.**

1. SARSA: target $= -1 + 0.9 \cdot (-10) = -10$; $Q \leftarrow 2 + 0.5(-10 - 2) = -4$.
2. Q-learning: target $= -1 + 0.9 \cdot 5 = 3.5$; $Q \leftarrow 2 + 0.5(3.5 - 2) = 2.75$.
3. Expected SARSA: $\pi(\text{right}\mid s') = 0.9 + 0.1/4 = 0.925$ and $0.025$ for each other action, so
   $\mathbb{E}[Q(s', A')] = 0.925 \cdot 5 + 0.025(1 - 10 + 0) = 4.625 - 0.225 = 4.4$. Target $= -1 + 0.9 \cdot 4.4 = 2.96$;
   $Q \leftarrow 2 + 0.5(2.96 - 2) = 2.48$.

**Check.** One unlucky exploratory action drags SARSA's estimate far down; Q-learning ignores it; expected SARSA weights it by its
probability, giving the same expected update as SARSA but with no variance from the choice of $A'$.
:::

## Expected SARSA, maximisation bias and double Q-learning

**Expected SARSA** replaces the sampled $Q(S_{t+1}, A_{t+1})$ by its expectation under the policy:

$$
Q(S_t, A_t) \leftarrow Q(S_t, A_t) + \alpha\Big[R_{t+1} + \gamma\sum_{a'}\pi(a'\mid S_{t+1})\,Q(S_{t+1}, a') - Q(S_t, A_t)\Big].
$$

It costs a little more per step and removes a source of variance, so it tolerates larger step sizes (van Seijen, van Hasselt,
Whiteson and Wiering, 2009). If $\pi$ is greedy it *is* Q-learning, so it spans the on-policy/off-policy range.

Q-learning has a subtler flaw. Its target takes a maximum over *estimates*, and the maximum of noisy estimates is biased upwards:
if all actions are truly worth 0 but each estimate has independent noise, $\max_a Q(s, a)$ is positive on average. This
**maximisation bias** makes Q-learning overestimate, and the overestimate is copied backwards through bootstrapping. Sutton and
Barto's example: from state A, *right* ends the episode with reward 0; *left* leads (reward 0) to state B, from which ten actions
each end the episode with reward drawn from $\mathcal N(-0.1, 1)$. Going left is worth $-0.1$, so the optimal policy goes right.

**Double Q-learning** (van Hasselt, 2010) keeps two independent tables. With probability $1/2$ it updates $Q_1$ using $Q_1$ to
*select* the best next action and $Q_2$ to *evaluate* it, and otherwise the reverse:

$$
Q_1(S, A) \leftarrow Q_1(S, A) + \alpha\big[R + \gamma\,Q_2\big(S', \arg\max_{a'}Q_1(S', a')\big) - Q_1(S, A)\big].
$$

Since $Q_2$'s noise is independent of the choice made with $Q_1$, the estimate is unbiased for the chosen action (it can even
be slightly pessimistic). Behaviour uses $Q_1 + Q_2$.

```python run
import numpy as np

N_B = 10                                     # actions available in state B

def run(double, episodes=300, alpha=0.1, eps=0.1, seed=0):
    rng = np.random.default_rng(seed)
    QA = [np.zeros(2), np.zeros(2)]          # state A: action 0 = left, 1 = right
    QB = [np.zeros(N_B), np.zeros(N_B)]
    went_left = np.zeros(episodes)
    def choose(qs, n):
        q = qs[0] + qs[1] if double else qs[0]
        if rng.random() < eps:
            return int(rng.integers(n))
        return int(rng.choice(np.flatnonzero(q == q.max())))
    for ep in range(episodes):
        a = choose(QA, 2)
        went_left[ep] = (a == 0)
        i = int(rng.integers(2)) if double else 0      # which table to update
        j = 1 - i if double else 0
        if a == 1:                                     # right: terminal, reward 0
            QA[i][1] += alpha * (0.0 - QA[i][1])
            continue
        best = int(np.argmax(QB[i]))                   # left: reward 0, go to B
        QA[i][0] += alpha * (0.0 + QB[j][best] - QA[i][0])
        b = choose(QB, N_B)
        r = rng.normal(-0.1, 1.0)
        i = int(rng.integers(2)) if double else 0
        QB[i][b] += alpha * (r - QB[i][b])             # B's actions end the episode
    return went_left

for double in (False, True):
    left = np.mean([run(double, seed=k) for k in range(200)], axis=0)
    name = "double Q-learning" if double else "Q-learning       "
    print(f"{name}: P(left) in episodes 1-20 = {left[:20].mean():.2f}, 21-100 = {left[20:100].mean():.2f}, "
          f"201-300 = {left[200:].mean():.2f}   (optimal with eps = 0.1: 0.05)")
```

Q-learning is drawn left far more often, for a long time, because the maximum over ten noisy estimates in B looks attractive;
double Q-learning starts at a coin toss and drops to near the 5% floor that $\varepsilon$-exploration forces within a few dozen
episodes. The same bias, amplified by function approximation,
afflicts deep Q-networks, and its fix, double DQN, is one line in lesson 5.

## n-step returns and eligibility traces

TD(0) looks one step ahead; MC looks to the end. In between are **n-step returns**, which use $n$ real rewards and then bootstrap:

$$
G_{t:t+n} = R_{t+1} + \gamma R_{t+2} + \dots + \gamma^{n-1}R_{t+n} + \gamma^n V(S_{t+n}),
\qquad V(S_t) \leftarrow V(S_t) + \alpha\big[G_{t:t+n} - V(S_t)\big].
$$

If the episode ends before $t + n$, the return is just the actual return. $n = 1$ is TD(0); $n \ge$ the episode length is MC. The
update for $S_t$ can only be made at time $t + n$, so the algorithm keeps a short buffer. Intermediate $n$ often beats both
extremes: more real rewards reduce bias, fewer reduce variance.

Rather than picking one $n$, the **$\lambda$-return** averages all of them with geometric weights,
$G_t^\lambda = (1 - \lambda)\sum_{n\ge1}\lambda^{n-1}G_{t:t+n}$, and **TD($\lambda$)** computes the same update incrementally
with an **eligibility trace**, a short-term memory of which states were visited recently:

$$
\mathbf z_t = \gamma\lambda\,\mathbf z_{t-1} + \mathbf e_{S_t},\qquad
\mathbf V \leftarrow \mathbf V + \alpha\,\delta_t\,\mathbf z_t,
$$

where $\mathbf e_{S_t}$ is the indicator vector of the current state. One TD error now updates every recently visited state, each
in proportion to its trace. $\lambda = 0$ is TD(0); $\lambda = 1$ is (in the offline limit) MC. The same trick with action values
gives SARSA($\lambda$). The advantage estimator GAE of lesson 6 is exactly a $\lambda$-return for advantages.

:::warning Common mistakes
1. **Bootstrapping from a terminal state.** The target after the final transition is just $R_{t+1}$. If you use
   $R + \gamma\max_a Q(S_{\text{terminal}}, a)$ and that row was ever updated, values leak. Always multiply the bootstrap term by
   `(1 - done)`.
2. **Treating a time-limit cut-off as a terminal state.** If an episode stops because a step budget ran out, the true state was
   not terminal, and you should still bootstrap from it (Pardo, Tavakoli, Levdik and Kormushev, 2018). Distinguish "terminated"
   from "truncated".
3. **Using the wrong next action in SARSA.** The target must use the action that will actually be taken next. Choose $A'$
   *before* the update and then take that same $A'$; choosing a fresh action after the update makes it a different algorithm.
4. **No exploration.** Greedy TD control with zero-initialised values can lock onto the first path that reaches a goal. Keep
   $\varepsilon > 0$ (or optimism) while learning.
5. **Too large a step size.** With stochastic rewards, $\alpha = 1$ just copies the last sample. Tune $\alpha$; values like 0.1 or
   0.5 are common for tabular problems, and they interact with $\varepsilon$.
6. **Judging off-policy learners by their online reward.** Q-learning's behaviour reward includes exploration; evaluate the
   greedy policy separately, with $\varepsilon = 0$, to see what it learnt.
:::

:::quiz Quick check
- q: "Which target does TD(0) use for V(S_t)?"
  options: ["$R_{t+1} + \\gamma V(S_{t+1})$", "The full return $G_t$", "The expected one-step backup over all next states, computed with the model", "$\\max_a Q(S_{t+1}, a)$"]
  answer: A
  solution: |
    1. TD(0) samples one transition and bootstraps from the current estimate of the next state: $R_{t+1} + \gamma V(S_{t+1})$, **A**.
    2. B is the Monte Carlo target. C is the DP backup, which needs the model. D is (part of) the Q-learning target, for action values.
- q: "Why does Q-learning's greedy path on the cliff run along the edge while SARSA's does not?"
  options: ["Q-learning learns the values of the greedy policy, SARSA the values of the epsilon-greedy policy it actually follows", "SARSA uses a smaller step size", "Q-learning explores less than SARSA", "SARSA cannot represent the edge states"]
  answer: A
  solution: |
    1. Q-learning's target uses $\max_{a'}Q(S', a')$, the greedy next action, so it learns $q_*$: the edge path is optimal if you never explore.
    2. SARSA's target uses the action actually taken, so occasional random steps into the cliff lower the values near the edge, and it prefers a safer path: **A**.
    3. B, C and D are false: both use the same step size and the same epsilon-greedy behaviour, and both are tabular.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["Q-learning is off-policy: it can learn q* from data gathered by an exploratory behaviour policy", "Expected SARSA with a greedy target policy is the same update as Q-learning", "The Monte Carlo target has lower variance than the TD target", "Maximisation bias makes Q-learning tend to overestimate action values"]
  answer: [A, B, D]
  solution: |
    1. A is true: the max in the target makes the learnt values those of the greedy policy whatever the behaviour.
    2. B is true: under a greedy policy, $\sum_{a'}\pi(a'\mid s')Q(s', a') = \max_{a'}Q(s', a')$.
    3. C is false: the MC target sums all future randomness and has higher variance; TD's has lower variance but is biased.
    4. D is true: the maximum of noisy estimates is biased upwards, and bootstrapping propagates the bias.
- q: "An episode ends because a 200-step time limit is reached, not because a terminal state was entered. How should the last transition's target be formed?"
  options: ["Bootstrap from the next state as usual, because the state was not terminal", "Use only the last reward, as for a terminal state", "Discard the transition", "Use the Monte Carlo return of the whole episode"]
  answer: A
  solution: |
    1. A time limit is a property of the training procedure, not of the environment's state. The true value of the next state is not 0.
    2. So the target should still be $R + \gamma V(S')$: **A**.
    3. B treats truncation as termination, which biases values near the time limit downwards. C wastes data. D is not a TD update and still ignores what lies beyond the cut-off.
:::

## Exercises

:::exercise [easy] One TD(0) update
Write `td0_update(V, s, r, s2, done, alpha, gamma)` that applies one TD(0) update to the NumPy array `V` in place and returns the
TD error. When `done` is true, `s2` is terminal and must not be bootstrapped from.

```python starter
def td0_update(V, s, r, s2, done, alpha, gamma):
    pass
```

```python tests
import numpy as np
V = np.array([0.5, 0.5, 7.0])
d = td0_update(V, 0, 0.0, 1, False, 0.5, 1.0)
assert d == 0.0 and V[0] == 0.5
d = td0_update(V, 1, 1.0, 2, True, 0.5, 1.0)
assert d == 0.5 and V[1] == 0.75, "a terminal next state contributes nothing, whatever V[2] says"
V = np.zeros(3)
d = td0_update(V, 0, -1.0, 1, False, 0.1, 0.9)
assert abs(V[0] + 0.1) < 1e-12 and d == -1.0
```

:::solution
```python
def td0_update(V, s, r, s2, done, alpha, gamma):
    target = r + (0.0 if done else gamma * V[s2])
    delta = target - V[s]
    V[s] += alpha * delta
    return delta
```
The bootstrap term is dropped for terminal transitions: the value of a terminal state is 0 by definition, even if the array
holds something else there (here `V[2] = 7`). Returning $\delta$ is useful: it is the signal used by actor-critic methods in lesson 6.
:::
:::

:::exercise [easy] Three control targets
Write `targets(Q, r, s2, a2, done, gamma, eps)` returning a tuple `(sarsa, q_learning, expected_sarsa)` of the three TD targets for
one transition, where `Q` is an `(S, A)` array, `a2` is the next action actually chosen, and expected SARSA uses the
$\varepsilon$-greedy policy with respect to `Q` (ties at the maximum share the greedy probability equally).

```python starter
import numpy as np

def targets(Q, r, s2, a2, done, gamma, eps):
    pass
```

```python tests
import numpy as np
Q = np.array([[0, 0, 0, 0], [1.0, 5.0, -10.0, 0.0]])
t = targets(Q, -1.0, 1, 2, False, 0.9, 0.1)
assert np.allclose(t, (-10.0, 3.5, 2.96)), t
t = targets(Q, 2.0, 1, 2, True, 0.9, 0.1)
assert t == (2.0, 2.0, 2.0), "terminal transitions use the reward alone"
Q = np.array([[3.0, 3.0, 0.0]])
t = targets(Q, 0.0, 0, 2, False, 1.0, 0.3)
assert np.isclose(t[2], 0.45 * 3 + 0.45 * 3 + 0.1 * 0), "ties share the greedy probability"
assert np.isclose(t[1], 3.0) and np.isclose(t[0], 0.0)
```

:::solution
```python
import numpy as np

def targets(Q, r, s2, a2, done, gamma, eps):
    if done:
        return (r, r, r)
    q = Q[s2]
    best = np.flatnonzero(q == q.max())
    pi = np.full(len(q), eps / len(q))
    pi[best] += (1 - eps) / len(best)
    return (r + gamma * q[a2], r + gamma * q.max(), r + gamma * pi @ q)
```
The $\varepsilon$-greedy policy gives every action $\varepsilon/|\mathcal A|$ and shares the remaining $1 - \varepsilon$ among the
greedy actions. The three targets differ only in how they summarise the next state's values: a sample, the maximum, or the
expectation. These are the first case of the worked example.
:::
:::

:::exercise [medium] First-visit Monte Carlo prediction
Write `first_visit_mc(episodes, gamma, n_states)` that returns the first-visit MC estimate of $V$ as an array (0 for states never
visited). Each episode is a list of `(state, reward)` pairs, where `reward` is the reward received after leaving `state`; the
episode ends after its last pair.

```python starter
import numpy as np

def first_visit_mc(episodes, gamma, n_states):
    pass
```

```python tests
import numpy as np
eps = [[(0, 1.0), (1, 0.0), (0, 2.0)],      # state 0 visited twice
       [(1, 3.0)]]
V = first_visit_mc(eps, 1.0, 3)
assert np.isclose(V[0], 3.0), "first visit to 0 sees 1 + 0 + 2"
assert np.isclose(V[1], (2.0 + 3.0) / 2), "state 1: returns 2 and 3"
assert V[2] == 0
V = first_visit_mc(eps, 0.5, 3)
assert np.isclose(V[0], 1 + 0.5 * 0 + 0.25 * 2)
assert np.isclose(V[1], (0 + 0.5 * 2 + 3) / 2)
```

:::hint
For each episode, compute all returns with one backward pass, then walk forwards keeping a set of states already seen in that
episode; add a return to the running sum only on a state's first appearance.
:::

:::solution
```python
import numpy as np

def first_visit_mc(episodes, gamma, n_states):
    total = np.zeros(n_states)
    count = np.zeros(n_states)
    for ep in episodes:
        G, returns = 0.0, [0.0] * len(ep)
        for t in range(len(ep) - 1, -1, -1):
            G = ep[t][1] + gamma * G
            returns[t] = G
        seen = set()
        for t, (s, _) in enumerate(ep):
            if s not in seen:
                seen.add(s)
                total[s] += returns[t]
                count[s] += 1
    return np.divide(total, count, out=np.zeros(n_states), where=count > 0)
```
Returns must be computed backwards (each depends on later rewards), but first visits are found forwards. In the first episode,
state 0's second visit (return 2) is ignored by first-visit MC; every-visit MC would average 3 and 2.
:::
:::

:::exercise [medium] Q-learning on a corridor
A corridor has states 0 to 5; state 5 is the goal (terminal). Actions are 0 = left (from state 0 you stay put) and 1 = right. Each
step costs $-1$. Write `q_learning_corridor(episodes, alpha, eps, gamma, seed)` that runs tabular Q-learning with an
$\varepsilon$-greedy behaviour policy (random tie-breaking), each episode starting in state 0 and capped at 100 steps (a capped
episode is *truncated*: keep bootstrapping). Return the Q table of shape `(6, 2)`.

```python starter
import numpy as np

def q_learning_corridor(episodes, alpha, eps, gamma, seed):
    rng = np.random.default_rng(seed)
    Q = np.zeros((6, 2))
    # your code here
    return Q
```

```python tests
import numpy as np
Q = q_learning_corridor(300, 0.5, 0.2, 1.0, seed=0)
assert np.all(Q[:5].argmax(axis=1) == 1), "the greedy policy should always go right"
assert np.allclose(Q[:5, 1], [-5, -4, -3, -2, -1], atol=0.1), Q[:5, 1]
assert np.all(Q[5] == 0), "the terminal state is never updated"
Q = q_learning_corridor(300, 0.5, 1.0, 1.0, seed=1)
assert np.all(Q[:5].argmax(axis=1) == 1), "off-policy: even a uniformly random behaviour policy learns q*"
```

:::hint
Inside the episode loop: choose `a` epsilon-greedily, compute `s2 = max(s - 1, 0)` or `s + 1`, `done = (s2 == 5)`, then
`Q[s, a] += alpha * (-1 + (0 if done else gamma * Q[s2].max()) - Q[s, a])`. Stop when done or after 100 steps.
:::

:::solution
```python
import numpy as np

def q_learning_corridor(episodes, alpha, eps, gamma, seed):
    rng = np.random.default_rng(seed)
    Q = np.zeros((6, 2))
    for _ in range(episodes):
        s = 0
        for _ in range(100):
            if rng.random() < eps:
                a = int(rng.integers(2))
            else:
                a = int(rng.choice(np.flatnonzero(Q[s] == Q[s].max())))
            s2 = max(s - 1, 0) if a == 0 else s + 1
            done = s2 == 5
            target = -1.0 + (0.0 if done else gamma * Q[s2].max())
            Q[s, a] += alpha * (target - Q[s, a])
            s = s2
            if done:
                break
    return Q
```
The optimal action values for moving right are minus the number of steps to the goal: $-5, -4, \dots, -1$. The second test is
the off-policy property in action: with $\varepsilon = 1$ the agent wanders at random, yet the max in its target makes the table
converge towards $q_*$, not towards the values of random wandering. SARSA with $\varepsilon = 1$ would learn the random policy's
values instead.
:::
:::

:::exercise [hard] Double Q-learning against maximisation bias
Using the A/B example from this lesson (from A: action 1 = right ends with reward 0; action 0 = left gives reward 0 and moves
to B; in B each of `n_b` actions ends the episode with reward drawn from $\mathcal N(-0.1, 1)$), write
`left_fraction(double, runs, episodes, n_b=10, alpha=0.1, eps=0.1)` that returns an array of length `episodes` with the fraction of
runs (seeds `0 .. runs-1`) that chose left from A in each episode. Behaviour is $\varepsilon$-greedy on $Q$ (or on $Q_1 + Q_2$ for
double Q-learning) with random tie-breaking.

```python starter
import numpy as np

def left_fraction(double, runs, episodes, n_b=10, alpha=0.1, eps=0.1):
    pass
```

```python tests
import numpy as np
q = left_fraction(False, 200, 200)
d = left_fraction(True, 200, 200)
assert q.shape == (200,) and d.shape == (200,)
assert q[:50].mean() > d[:50].mean() + 0.05, f"Q-learning should prefer left early on ({q[:50].mean():.2f} vs {d[:50].mean():.2f})"
assert d[100:].mean() < 0.12, "double Q-learning should settle near the exploration floor of 0.05"
q1 = left_fraction(False, 200, 200, n_b=1)
assert q[:50].mean() > q1[:50].mean(), "with one action in B there is no maximum to bias"
```

:::hint
Store `QA` (two actions) and `QB` (`n_b` actions) for each table. In double mode, pick a table `i` at random for each update and
evaluate the next state with the *other* table at the action that `i` thinks is best. Updating B's action is a terminal
transition, so its target is just the reward.
:::

:::solution
```python
import numpy as np

def left_fraction(double, runs, episodes, n_b=10, alpha=0.1, eps=0.1):
    out = np.zeros(episodes)
    for seed in range(runs):
        rng = np.random.default_rng(seed)
        QA = [np.zeros(2), np.zeros(2)]
        QB = [np.zeros(n_b), np.zeros(n_b)]
        def choose(qs, n):
            q = qs[0] + qs[1] if double else qs[0]
            if rng.random() < eps:
                return int(rng.integers(n))
            return int(rng.choice(np.flatnonzero(q == q.max())))
        for ep in range(episodes):
            a = choose(QA, 2)
            out[ep] += (a == 0)
            i = int(rng.integers(2)) if double else 0
            j = 1 - i if double else 0
            if a == 1:
                QA[i][1] += alpha * (0.0 - QA[i][1])
                continue
            QA[i][0] += alpha * (QB[j][int(np.argmax(QB[i]))] - QA[i][0])
            b = choose(QB, n_b)
            i = int(rng.integers(2)) if double else 0
            QB[i][b] += alpha * (rng.normal(-0.1, 1.0) - QB[i][b])
    return out / runs
```
In ordinary Q-learning the target for left is $\max_b Q(B, b)$; with ten noisy estimates near $-0.1$, that maximum is positive for
a long time, so left looks better than right's 0. Double Q-learning selects with one table and evaluates with the other, whose
noise is independent of the selection, so the target is an unbiased estimate of the chosen action's value. With a single action
in B there is nothing to maximise over and the bias disappears, which the last test confirms.
:::
:::

:::exercise [hard] n-step TD prediction
Write `n_step_td(episodes, n, alpha, gamma, n_states)` that runs online $n$-step TD prediction from $V = 0$ over a list of episodes
in the format of the Monte Carlo exercise (`(state, reward)` pairs; terminal after the last pair). The value of state $S_\tau$ is
updated at time $\tau + n$ (or at the end of the episode) with $G_{\tau:\tau+n}$, using the current $V$ for the bootstrap. The tests
check that $n = 1$ reproduces TD(0) and that a large $n$ reproduces constant-$\alpha$ every-visit Monte Carlo.

```python starter
import numpy as np

def n_step_td(episodes, n, alpha, gamma, n_states):
    V = np.zeros(n_states)
    # your code here
    return V
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
episodes = []
for _ in range(30):
    s, ep = 3, []
    while s not in (0, 6):
        s2 = s + (1 if rng.random() < 0.5 else -1)
        ep.append((s, 1.0 if s2 == 6 else 0.0))
        s = s2
    episodes.append(ep)
def td0(eps, alpha, gamma):
    V = np.zeros(7)
    for ep in eps:
        for t, (s, r) in enumerate(ep):
            boot = gamma * V[ep[t + 1][0]] if t + 1 < len(ep) else 0.0
            V[s] += alpha * (r + boot - V[s])
    return V
def mc(eps, alpha, gamma):
    V = np.zeros(7)
    for ep in eps:
        G = np.zeros(len(ep)); g = 0.0
        for t in range(len(ep) - 1, -1, -1):
            g = ep[t][1] + gamma * g; G[t] = g
        for t, (s, _) in enumerate(ep):
            V[s] += alpha * (G[t] - V[s])
    return V
assert np.allclose(n_step_td(episodes, 1, 0.1, 0.9, 7), td0(episodes, 0.1, 0.9)), "n = 1 is TD(0)"
assert np.allclose(n_step_td(episodes, 1000, 0.1, 0.9, 7), mc(episodes, 0.1, 0.9)), "large n is Monte Carlo"
V3 = n_step_td(episodes, 3, 0.1, 1.0, 7)
assert V3[0] == 0 and V3[6] == 0 and 0 < V3[3] < 1
```

:::hint
Within an episode of length $T$, for $\tau = 0, 1, \dots, T - 1$ in order: sum the rewards $R_{\tau+1}, \dots, R_{\min(\tau+n, T)}$
with discounts, and if $\tau + n < T$ add $\gamma^n V(S_{\tau+n})$. Updating in this order uses exactly the values the online
algorithm would see, because the update for $S_\tau$ happens at time $\tau + n$, after all earlier updates.
:::

:::solution
```python
import numpy as np

def n_step_td(episodes, n, alpha, gamma, n_states):
    V = np.zeros(n_states)
    for ep in episodes:
        T = len(ep)
        for tau in range(T):
            G = 0.0
            for k in range(tau, min(tau + n, T)):
                G += gamma ** (k - tau) * ep[k][1]
            if tau + n < T:
                G += gamma ** n * V[ep[tau + n][0]]
            s = ep[tau][0]
            V[s] += alpha * (G - V[s])
    return V
```
The online algorithm updates $S_\tau$ at time $\tau + n$; by then exactly the updates for $S_0, \dots, S_{\tau-1}$ have happened, so
processing $\tau$ in order with the current $V$ is equivalent. With $n = 1$ the target is $R_{\tau+1} + \gamma V(S_{\tau+1})$; with
$n \ge T$ there is no bootstrap and the target is the full return. Intermediate $n$ trades the bias of bootstrapping against the
variance of long sums of rewards; on random walks, $n$ around 4 to 8 usually beats both ends.
:::
:::

:::summary
- **Monte Carlo** methods estimate values by averaging sampled returns: unbiased, model-free, but high-variance and only after episodes end.
- **TD(0)** updates towards $R_{t+1} + \gamma V(S_{t+1})$, **bootstrapping** from its own estimate; the TD error $\delta_t$ is the learning signal. TD trades a little bias for much less variance and learns online.
- **SARSA** is on-policy TD control: it learns the value of the $\varepsilon$-greedy policy it follows, and so prefers safe paths when exploration is costly.
- **Q-learning** is off-policy, sample-based value iteration: its max target learns $q_*$ from any sufficiently exploratory behaviour.
- **Expected SARSA** removes the variance of sampling $A'$; **double Q-learning** removes the **maximisation bias** of the max over noisy estimates by decoupling selection from evaluation.
- **n-step returns** and **eligibility traces** (TD($\lambda$)) interpolate between TD(0) and Monte Carlo. Never bootstrap from a true terminal state, but do bootstrap after a time-limit truncation.
:::
