---
title: "Markov decision processes"
minutes: 100
objectives:
  - "Define a Markov decision process and check whether a state description has the Markov property"
  - "Compute discounted returns and explain the roles of episodes, discounting and absorbing states"
  - "Define state-value and action-value functions and derive the Bellman expectation equations"
  - "Evaluate a fixed policy exactly by solving a linear system, and check the answer by simulation"
  - "State the Bellman optimality equations and explain why a deterministic optimal policy exists"
---

A delivery robot stands at the edge of a loading bay. The shortest route to its goal runs along the edge of a drop; a longer
route keeps well clear of it. The floor is slippery, so the robot sometimes slides sideways instead of moving where it
intended. Which route should it take? With a dry floor the short route is obviously right. With a very wet floor it is
obviously wrong. Somewhere in between there is a crossover, and finding it requires reasoning about chains of uncertain
outcomes, each action changing the situation in which the next is taken. Bandits, from the last lesson, had no such chains:
pulling an arm never changed the machines. This lesson adds **state**, and with it the formal model behind nearly all of
reinforcement learning: the **Markov decision process**. By the end you will compute the crossover exactly.

## The agent and its environment

Reinforcement learning splits the world into an **agent**, which chooses actions, and an **environment**, everything else.
They interact in discrete time steps. At step $t$ the agent observes a **state** $S_t$, chooses an **action** $A_t$; one step
later the environment returns a **reward** $R_{t+1}$ and a new state $S_{t+1}$. The interaction produces a **trajectory**

$$
S_0, A_0, R_1, S_1, A_1, R_2, S_2, A_2, R_3, \dots
$$

A **Markov decision process** (MDP) is the tuple $(\mathcal S, \mathcal A, p, \gamma)$: a set of states, a set of actions, a
**dynamics function**

$$
p(s', r \mid s, a) = \Pr(S_{t+1} = s', R_{t+1} = r \mid S_t = s, A_t = a),
$$

and a discount factor $\gamma$ (next section). Everything else follows from $p$. Two summaries are used constantly: the
**transition probabilities** $P(s' \mid s, a) = \sum_r p(s', r \mid s, a)$ and the **expected reward**
$r(s, a) = \mathbb{E}[R_{t+1} \mid S_t = s, A_t = a]$. For a finite MDP we store them as arrays: `P[s, a, s2]` of shape
$|\mathcal S| \times |\mathcal A| \times |\mathcal S|$, each `P[s, a, :]` summing to 1, and `R[s, a]`. That is the convention
for the rest of this module.

The crucial assumption is in the conditioning. The dynamics depend only on the current state and action, not on how the
agent got there. This is the **Markov property**:

$$
\Pr(S_{t+1}, R_{t+1} \mid S_t, A_t) = \Pr(S_{t+1}, R_{t+1} \mid S_0, A_0, R_1, \dots, S_t, A_t).
$$

The Markov property is a property of the *state description*, not of the world. The position of a thrown ball is not Markov
(where it goes next depends on its velocity, which you would have to infer from past positions); position *and* velocity
together are. A single frame of a video game is not Markov if objects move; Mnih and colleagues (2015) stacked the last four
frames to make it nearly so. Good state design means putting into $S_t$ whatever summary of the past the future depends on.

:::aside When the agent cannot see the state
In a **partially observable MDP** (POMDP) the agent receives an observation $O_t$ that depends on a hidden state. The optimal
agent then acts on its **belief state**, the posterior distribution over hidden states given everything observed, which *is*
Markov but lives in a continuous space. In practice, deep RL agents approximate the belief with a recurrent network or a
transformer over recent observations (ai-300's sequence models), and much of the art lies in the choice of history to keep.
:::

## Returns, episodes and discounting

What should the agent maximise? Not the next reward, but the rewards it will collect from now on. The **return** from time $t$
is

$$
G_t = R_{t+1} + \gamma R_{t+2} + \gamma^2 R_{t+3} + \dots = \sum_{k=0}^{\infty}\gamma^k R_{t+k+1},
$$

with **discount factor** $0 \le \gamma \le 1$. Discounting has three readings: a reward $k$ steps away is worth $\gamma^k$ of
one now (economics); the process stops at each step with probability $1 - \gamma$ (a "mortality" view); and, most practically,
it keeps the infinite sum finite when rewards are bounded by $R_{\max}$: $|G_t| \le R_{\max}/(1 - \gamma)$. The quantity
$1/(1 - \gamma)$ is the **effective horizon**: with $\gamma = 0.99$ the agent cares about roughly the next 100 steps.

Some tasks break naturally into **episodes** that end in a **terminal state**: a game is won or lost, the robot reaches its
goal. Others are **continuing**: a thermostat runs for ever. One trick handles both: make a terminal state **absorbing**, a
state that loops to itself with reward 0. Then every episode is an infinite trajectory whose tail contributes nothing, and the
same formulas apply. (Undiscounted, $\gamma = 1$, is allowed only when every policy is guaranteed to terminate.)

Returns satisfy a one-line recursion that is the seed of every algorithm in this module:

$$
G_t = R_{t+1} + \gamma G_{t+1}.
$$

```python run
import numpy as np

rewards = np.array([-1, -1, -1, 10.0])        # R_1, R_2, R_3, R_4, then the episode ends
for gamma in (1.0, 0.9, 0.5, 0.0):
    G0 = sum(gamma**k * r for k, r in enumerate(rewards))
    # backward recursion: G_t = R_{t+1} + gamma * G_{t+1}, with G_T = 0
    G, Gs = 0.0, []
    for r in rewards[::-1]:
        G = r + gamma * G
        Gs.append(G)
    print(f"gamma = {gamma}: G_0 = {G0:7.3f}   all returns G_0..G_3 = {np.round(Gs[::-1], 3)}")
```

With $\gamma = 0$ the agent is **myopic**, caring only about the next reward, and sees this trajectory as a loss of 1. With
$\gamma$ near 1 it sees the goal's 10 behind the three steps of cost.

:::example Computing a return by hand
**Problem.** A game gives rewards $R_1 = 0$, $R_2 = 0$, $R_3 = 1$, $R_4 = 0$, $R_5 = 5$ and then ends. With $\gamma = 0.5$, find
$G_0$, $G_2$ and $G_4$.

**Plan.** Use the backward recursion $G_t = R_{t+1} + \gamma G_{t+1}$ starting from $G_5 = 0$.

**Solution.**

1. $G_4 = R_5 + 0.5 \cdot 0 = 5$.
2. $G_3 = R_4 + 0.5 \cdot 5 = 2.5$.
3. $G_2 = R_3 + 0.5 \cdot 2.5 = 2.25$.
4. $G_1 = R_2 + 0.5 \cdot 2.25 = 1.125$, and $G_0 = R_1 + 0.5 \cdot 1.125 = 0.5625$.

**Check.** Directly: $G_0 = 0 + 0 + 0.25 \cdot 1 + 0.125 \cdot 0 + 0.0625 \cdot 5 = 0.25 + 0.3125 = 0.5625$. The recursion
computes all returns in one backward pass, $O(T)$ instead of $O(T^2)$; you will use it in every Monte Carlo and
policy-gradient method.
:::

### Rewards say *what*, not *how*

The **reward hypothesis** states that every goal can be expressed as maximising the expected return of a scalar reward. It is
a strong claim, and using it well is a skill. The reward should say what you want achieved, not how: reward a chess agent
for winning, not for capturing pieces, or it will learn to capture pieces and lose. An agent optimises the reward you wrote,
not the one you meant, and will exploit any gap, a failure called **reward hacking** or **specification gaming**: a boat-racing
agent rewarded for hitting targets learnt to circle in a lagoon collecting the same respawning targets for ever instead of
finishing the race. The reward models of reinforcement learning from human feedback (ai-301) are attempts to learn a reward
that is hard to write down, and they are gamed in the same way.

## Policies and value functions

A **policy** $\pi(a \mid s)$ gives the probability of choosing action $a$ in state $s$. A **deterministic** policy is the special
case that puts all its probability on one action, written $\pi(s)$. For a finite MDP a policy is an array `pi[s, a]` whose rows
sum to 1.

The **state-value function** of a policy is the expected return when starting in $s$ and following $\pi$:

$$
v_\pi(s) = \mathbb{E}_\pi[G_t \mid S_t = s].
$$

The **action-value function** fixes the first action, then follows $\pi$:

$$
q_\pi(s, a) = \mathbb{E}_\pi[G_t \mid S_t = s, A_t = a].
$$

The two are linked in both directions. Averaging over the first action gives $v$ from $q$; looking one step ahead gives $q$
from $v$:

$$
v_\pi(s) = \sum_a \pi(a \mid s)\,q_\pi(s, a), \qquad
q_\pi(s, a) = r(s, a) + \gamma\sum_{s'} P(s' \mid s, a)\,v_\pi(s').
$$

A diagram helps. From a state node (open circle) the policy branches to action nodes (dots); from each action node the
environment branches to next states:

```text
            s              v_pi(s)   = average over a of q_pi(s, a), weights pi(a|s)
          / | \
         a  a  a           q_pi(s,a) = r(s,a) + gamma * average over s' of v_pi(s'), weights P(s'|s,a)
        /|  |  |\
      s' s' s' s' s'
```

Why two functions? $v$ is smaller (one number per state) but choosing an action from $v$ needs the model $P$ to look ahead;
$q$ lets you choose by $\arg\max_a q(s, a)$ with no model at all. Model-free methods (lesson 4 onwards) therefore learn $q$.

## The Bellman expectation equation

Substitute the second relation into the first, and use $G_t = R_{t+1} + \gamma G_{t+1}$:

$$
v_\pi(s) = \sum_a \pi(a \mid s)\Big[r(s, a) + \gamma\sum_{s'}P(s' \mid s, a)\,v_\pi(s')\Big].
$$

This is the **Bellman expectation equation** (after Richard Bellman, 1957): the value of a state is the expected immediate
reward plus the discounted expected value of the next state. It is one linear equation per state. Define the policy's
**transition matrix** $P_\pi[s, s'] = \sum_a \pi(a\mid s)P(s'\mid s, a)$ and **reward vector**
$r_\pi[s] = \sum_a \pi(a\mid s)r(s, a)$. Then, as vectors,

$$
\mathbf v_\pi = \mathbf r_\pi + \gamma P_\pi\mathbf v_\pi \quad\Longrightarrow\quad \mathbf v_\pi = (I - \gamma P_\pi)^{-1}\mathbf r_\pi.
$$

Is $I - \gamma P_\pi$ always invertible? $P_\pi$ is a stochastic matrix (non-negative rows summing to 1), so every eigenvalue
has modulus at most 1 and every eigenvalue of $\gamma P_\pi$ has modulus at most $\gamma < 1$. Hence 1 is not an eigenvalue of
$\gamma P_\pi$, and the inverse exists; it even has the series $\sum_k \gamma^kP_\pi^k$, which reads "expected discounted visits
to each state", exactly the definition of $v_\pi$ written as a sum. For a few thousand states, one call to a linear solver
evaluates any policy.

:::example A machine that breaks
**Problem.** A machine is healthy (H) or broken (B). In H, action *run* earns 2 and the machine stays healthy with probability
0.8, breaking with probability 0.2; action *service* earns 1 and keeps it healthy with probability 0.99. In B the only action,
*repair*, costs 1 and returns the machine to H. With $\gamma = 0.9$, evaluate the policy "run when healthy", then use $q$ to
check whether servicing once would be better.

**Plan.** Write one Bellman equation per state, solve, then compute $q_\pi(H, \text{service})$ by a one-step look-ahead.

**Solution.**

1. $v(H) = 2 + 0.9\,(0.8\,v(H) + 0.2\,v(B))$ and $v(B) = -1 + 0.9\,v(H)$.
2. Substitute the second into the first: $v(H) = 2 + 0.72\,v(H) + 0.18(-1 + 0.9\,v(H)) = 1.82 + 0.882\,v(H)$.
3. So $v(H) = 1.82/0.118 = 15.424$ and $v(B) = -1 + 0.9 \cdot 15.424 = 12.881$.
4. $q_\pi(H, \text{service}) = 1 + 0.9\,(0.99 \cdot 15.424 + 0.01 \cdot 12.881) = 14.858 < 15.424 = q_\pi(H, \text{run})$.

**Check.** The linear-algebra route gives the same numbers:

```python run
import numpy as np
P_pi = np.array([[0.8, 0.2],      # from H under "run"
                 [1.0, 0.0]])     # from B under "repair"
r_pi = np.array([2.0, -1.0])
v = np.linalg.solve(np.eye(2) - 0.9 * P_pi, r_pi)
q_service = 1 + 0.9 * (0.99 * v[0] + 0.01 * v[1])
print("v(H), v(B) =", v.round(3), "  q(H, service) =", round(q_service, 3))
```

Servicing earns less now and buys too little reliability, so under this policy's values running is better. (That alone does not
prove "run" is optimal; the next lesson's policy-improvement theorem says when such a check is enough.)
:::

### Evaluating policies on a gridworld

Now the robot. The bay is a $3 \times 5$ grid. The robot starts in the bottom-left corner and the goal is the bottom-right
corner; the three cells between them are a drop (the **cliff**). Each move costs 1; sliding into the cliff costs 100 and ends
the episode. When the robot tries to move, it goes in the intended direction with probability $1 - \text{slip}$ and slides to
each perpendicular direction with probability $\text{slip}/2$; moving into the outer wall leaves it in place. We compare two
deterministic policies: **risky** (up one row, then along the cliff edge) and **safe** (up to the top row, across, then down).

```python run
import numpy as np

ROWS, COLS = 3, 5
UP, RIGHT, DOWN, LEFT = range(4)
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]
START, GOAL = (2, 0), (2, 4)
CLIFF = {(2, 1), (2, 2), (2, 3)}
S, A = ROWS * COLS, 4

def idx(r, c):
    return r * COLS + c

def build(slip):
    P, R = np.zeros((S, A, S)), np.zeros((S, A))
    for r in range(ROWS):
        for c in range(COLS):
            s = idx(r, c)
            if (r, c) in CLIFF or (r, c) == GOAL:
                P[s, :, s] = 1.0                         # absorbing, reward 0
                continue
            for a in range(A):
                for b, prob in [(a, 1 - slip), ((a + 1) % 4, slip / 2), ((a + 3) % 4, slip / 2)]:
                    nr = min(max(r + MOVES[b][0], 0), ROWS - 1)
                    nc = min(max(c + MOVES[b][1], 0), COLS - 1)
                    P[s, a, idx(nr, nc)] += prob
                    R[s, a] += prob * (-100.0 if (nr, nc) in CLIFF else -1.0)
    return P, R

risky, safe = np.full(S, DOWN), np.full(S, DOWN)
for c in range(4):
    risky[idx(1, c)] = RIGHT                             # walk along the edge
    safe[idx(1, c)], safe[idx(0, c)] = UP, RIGHT         # climb to the top row, walk along it
risky[idx(2, 0)] = safe[idx(2, 0)] = UP

def evaluate(P, R, policy, gamma):
    P_pi, r_pi = P[np.arange(S), policy], R[np.arange(S), policy]
    return np.linalg.solve(np.eye(S) - gamma * P_pi, r_pi)

gamma = 0.99
for slip in (0.0, 0.01, 0.02, 0.05, 0.1, 0.2):
    P, R = build(slip)
    vr, vs = evaluate(P, R, risky, gamma), evaluate(P, R, safe, gamma)
    better = "risky" if vr[idx(*START)] > vs[idx(*START)] else "safe"
    print(f"slip = {slip:4.2f}: v_risky(start) = {vr[idx(*START)]:8.3f}  v_safe(start) = {vs[idx(*START)]:8.3f}  -> {better}")

# Monte Carlo check of one number: simulate the risky policy with slip = 0.1.
P, R = build(0.1)
rng = np.random.default_rng(0)
returns = []
for _ in range(4000):
    s, G, disc = idx(*START), 0.0, 1.0
    while s not in (idx(*GOAL),) and divmod(s, COLS) not in CLIFF:
        a = risky[s]
        s2 = rng.choice(S, p=P[s, a])
        G += disc * (-100.0 if divmod(s2, COLS) in CLIFF else -1.0)
        disc *= gamma
        s = s2
    returns.append(G)
print(f"Monte Carlo estimate of v_risky(start) at slip 0.1: {np.mean(returns):.2f} "
      f"+/- {1.96 * np.std(returns) / np.sqrt(len(returns)):.2f}")
```

The crossover lies between slip 0.01 and 0.02: even a 2% chance of sliding makes the edge path worse, because one slide costs
as much as a hundred steps. The Monte Carlo average of sampled returns agrees with the linear solve within its confidence
interval. That agreement is the whole idea of the next lessons: when you do not know $P$, you can still estimate values from
experience.

## Optimal policies and the Bellman optimality equation

Policies can be compared state by state: $\pi \ge \pi'$ if $v_\pi(s) \ge v_{\pi'}(s)$ for **every** state. It is not obvious that
some policy beats all others everywhere (perhaps one is better in some states and another elsewhere), but for finite MDPs with
$\gamma < 1$ it is true: there is always an **optimal policy** $\pi_*$, and moreover a deterministic one. All optimal policies
share the **optimal value functions**

$$
v_*(s) = \max_\pi v_\pi(s), \qquad q_*(s, a) = \max_\pi q_\pi(s, a).
$$

An optimal agent, after its first action, behaves optimally, so $q_*(s, a) = r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)\,v_*(s')$;
and in each state it picks the best action, so $v_*(s) = \max_a q_*(s, a)$. Combining them gives the **Bellman optimality
equations**

$$
v_*(s) = \max_a\Big[r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)\,v_*(s')\Big],\qquad
q_*(s, a) = r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)\max_{a'}q_*(s', a').
$$

The max makes them nonlinear, so no single linear solve will do; the next lesson solves them by iteration. Once you have $v_*$
(with the model) or $q_*$ (without), acting optimally is easy: be **greedy**, $\pi_*(s) = \arg\max_a q_*(s, a)$. Short-term
greed with respect to the right long-term values is long-term optimal. That is why a deterministic optimal policy always exists:
the greedy policy with respect to $q_*$ is one.

For a tiny MDP you can find $\pi_*$ by brute force: there are $|\mathcal A|^{|\mathcal S|}$ deterministic policies, and you can
evaluate each with a linear solve. A hard exercise asks you to do exactly that and to check that the winner beats all others in
*every* state simultaneously, as the theory promises. For the $3 \times 5$ cliff it would be $4^{15} \approx 10^9$ solves,
which is why the next lesson's algorithms matter.

:::note Formulating a problem as an MDP: a checklist
1. **State.** What must the agent know so that the future does not depend on the past? (Inventory level *and* outstanding orders;
   position *and* velocity.) Keep it as small as the Markov property allows.
2. **Actions.** What can the agent actually control, and at what time scale? Too fine a time step makes credit assignment hard.
3. **Reward.** What outcome do you want? Reward outcomes, not methods, and ask how an adversarial optimiser would exploit it.
4. **Discount and episodes.** What horizon matters? Is there a natural end?
5. **Dynamics.** Are they known (then plan, lesson 3), unknown but simulable (then learn from samples, lessons 4 to 6), or
   learnable from data (lesson 7)?
:::

:::warning Common mistakes
1. **A state that is not Markov.** If the right action depends on something the state omits (velocity, the last action, time
   left in the episode), every algorithm in this module may behave strangely. Add the missing information, or treat the
   problem as partially observable.
2. **Forgetting to make terminal states absorbing.** If the episode ends but your arrays let the agent keep collecting reward
   from the terminal state, values are wrong. Terminal rows should be self-loops with zero reward.
3. **Using $\gamma = 1$ when episodes may not end.** Then $I - P_\pi$ is singular and returns can be infinite. Use $\gamma < 1$
   or prove termination.
4. **Rewarding the method instead of the goal.** Shaping rewards ("+1 for moving towards the goal") can create loops the agent
   exploits. Potential-based shaping (Ng, Harada and Russell, 1999) is the safe form.
5. **Confusing $r(s, a)$ and $R_{t+1}$.** $R_{t+1}$ is a random variable; $r(s, a)$ is its expectation. In code, `R[s, a]` must be
   the *expected* reward, averaging over where the agent might land, as in the gridworld builder above.
6. **Indexing off by one in returns.** The reward that follows action $A_t$ is $R_{t+1}$, and $G_t$ starts with it.
:::

:::quiz Quick check
- q: "A self-driving simulator gives the agent only the car's current position. Why is this state not Markov?"
  options: ["The next position also depends on the current velocity, which the position alone does not determine", "Positions are continuous, and Markov states must be discrete", "The reward depends on the action", "Markov states must include the whole history"]
  answer: A
  solution: |
    1. The Markov property requires the next state's distribution to depend only on the current state and action.
    2. Two cars at the same position with different velocities move differently, so the past (which reveals velocity) still matters: **A**.
    3. B is wrong: MDPs can have continuous states. C is wrong: rewards are always allowed to depend on the action. D is wrong: the point of a Markov state is that it summarises the history, so the history is not needed.
- q: "With discount factor 0.9, an agent receives reward 0 on every step except reward 10 on the third reward, R_3. What is G_0?"
  options: ["8.1", "9", "7.29", "10"]
  answer: A
  solution: |
    1. $G_0 = R_1 + 0.9 R_2 + 0.9^2 R_3 + \dots$, so $R_3$ is discounted twice.
    2. $0.81 \times 10 = 8.1$: **A**.
    3. B discounts once (that would be $R_2$), C discounts three times (that would be $R_4$), D does not discount.
- q: "Which statements about a finite MDP with discount factor below 1 are true? Select all that apply."
  type: multi
  options: ["Some deterministic policy is optimal in every state simultaneously", "For a fixed policy, the Bellman expectation equation is a linear system with a unique solution", "The Bellman optimality equation is linear in the value function", "Acting greedily with respect to the optimal action values is an optimal policy"]
  answer: [A, B, D]
  solution: |
    1. A is a standard theorem: an optimal policy exists and can be chosen deterministic. True.
    2. B: $(I - \gamma P_\pi)\mathbf v = \mathbf r_\pi$ has a unique solution because the matrix is invertible when $\gamma < 1$. True.
    3. C is false: the max over actions makes the optimality equation nonlinear, which is why it needs iterative methods.
    4. D: the greedy policy with respect to $q_*$ attains $v_*$ in every state. True.
- q: "Why do model-free agents usually learn action values q rather than state values v?"
  options: ["Choosing an action from q needs only an argmax, while choosing from v needs the transition model to look one step ahead", "q has fewer entries than v", "v cannot be estimated from samples", "q satisfies no Bellman equation, so it is easier to learn"]
  answer: A
  solution: |
    1. To act greedily on $v$ you need $r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)v(s')$, which requires $P$.
    2. With $q$ you just take $\arg\max_a q(s, a)$: **A**.
    3. B is backwards ($q$ has $|\mathcal A|$ times more entries). C is false (Monte Carlo estimates $v$ from samples). D is false; $q$ has its own Bellman equations.
:::

## Exercises

:::exercise [easy] A discounted return
Write `discounted_return(rewards, gamma)` that returns $G_0 = \sum_k \gamma^k R_{k+1}$ for a finite list of rewards.

```python starter
def discounted_return(rewards, gamma):
    pass
```

```python tests
assert abs(discounted_return([0, 0, 1, 0, 5], 0.5) - 0.5625) < 1e-12
assert discounted_return([], 0.9) == 0
assert abs(discounted_return([1] * 200, 0.9) - (1 - 0.9**200) / 0.1) < 1e-9, "a geometric series"
assert discounted_return([3, 4], 0.0) == 3, "gamma = 0 sees only the first reward"
assert discounted_return([3, 4], 1.0) == 7
```

:::solution
```python
def discounted_return(rewards, gamma):
    G = 0.0
    for r in reversed(rewards):
        G = r + gamma * G
    return G
```
Working backwards with $G_t = R_{t+1} + \gamma G_{t+1}$ avoids computing powers of $\gamma$. A forward loop with
`sum(gamma**k * r ...)` is also correct. The third test is the geometric series $\sum_{k<200} 0.9^k = (1 - 0.9^{200})/(1 - 0.9)$.
:::
:::

:::exercise [easy] Every return in one pass
Write `all_returns(rewards, gamma)` that returns a NumPy array `G` with `G[t]` $= G_t$ for every $t = 0, \dots, T - 1$, where
`rewards[t]` is $R_{t+1}$. Use a single backward pass.

```python starter
import numpy as np

def all_returns(rewards, gamma):
    pass
```

```python tests
import numpy as np
G = all_returns([0, 0, 1, 0, 5], 0.5)
assert np.allclose(G, [0.5625, 1.125, 2.25, 2.5, 5.0])
G = all_returns([-1, -1, -1, 10], 0.9)
assert abs(G[0] - (-1 - 0.9 - 0.81 + 7.29)) < 1e-12
assert np.allclose(all_returns([2.0], 0.3), [2.0])
x = np.random.default_rng(0).normal(size=300)
G = all_returns(x, 0.97)
assert np.allclose(G[:-1], x[:-1] + 0.97 * G[1:]), "must satisfy G_t = R_{t+1} + gamma G_{t+1}"
```

:::solution
```python
import numpy as np

def all_returns(rewards, gamma):
    G = np.zeros(len(rewards))
    running = 0.0
    for t in range(len(rewards) - 1, -1, -1):
        running = rewards[t] + gamma * running
        G[t] = running
    return G
```
This is the "reward-to-go" computation used in Monte Carlo prediction (lesson 4) and REINFORCE (lesson 6). It costs $O(T)$,
whereas computing each $G_t$ from scratch would cost $O(T^2)$.
:::
:::

:::exercise [medium] Exact policy evaluation
Write `evaluate_policy(P, R, pi, gamma)` where `P` has shape `(S, A, S)`, `R` has shape `(S, A)` and `pi` has shape `(S, A)`
(a stochastic policy, rows summing to 1). Return $\mathbf v_\pi$ by solving the Bellman expectation equation as a linear system.

```python starter
import numpy as np

def evaluate_policy(P, R, pi, gamma):
    pass
```

```python tests
import numpy as np
# The machine example: states H, B; actions run/service in H, repair in B (as action 0 in B; action 1 copies it).
P = np.zeros((2, 2, 2)); R = np.zeros((2, 2))
P[0, 0] = [0.8, 0.2]; R[0, 0] = 2
P[0, 1] = [0.99, 0.01]; R[0, 1] = 1
P[1, 0] = P[1, 1] = [1.0, 0.0]; R[1, 0] = R[1, 1] = -1
v = evaluate_policy(P, R, np.array([[1.0, 0.0], [1.0, 0.0]]), 0.9)
assert np.allclose(v, [15.423729, 12.881356], atol=1e-5)
# A random MDP and policy: the Bellman residual must vanish.
rng = np.random.default_rng(1)
P = rng.random((6, 3, 6)); P /= P.sum(axis=2, keepdims=True)
R = rng.normal(size=(6, 3))
pi = rng.random((6, 3)); pi /= pi.sum(axis=1, keepdims=True)
v = evaluate_policy(P, R, pi, 0.95)
backup = (pi * (R + 0.95 * P @ v)).sum(axis=1)
assert np.allclose(v, backup), "v must satisfy the Bellman expectation equation"
```

:::hint
Build $P_\pi$ with `np.einsum("sa,sat->st", pi, P)` and $r_\pi$ with `(pi * R).sum(axis=1)`, then use `np.linalg.solve`. Note that
`P @ v` has shape `(S, A)`: entry `[s, a]` is $\sum_{s'}P(s'\mid s, a)v(s')$.
:::

:::solution
```python
import numpy as np

def evaluate_policy(P, R, pi, gamma):
    S = P.shape[0]
    P_pi = np.einsum("sa,sat->st", pi, P)      # average transitions over the policy
    r_pi = (pi * R).sum(axis=1)
    return np.linalg.solve(np.eye(S) - gamma * P_pi, r_pi)
```
The Bellman expectation equation $\mathbf v = \mathbf r_\pi + \gamma P_\pi\mathbf v$ is linear, so one solve finds the exact fixed
point. Use `solve` rather than `inv`: it is faster and more accurate. The cost is $O(S^3)$, fine up to a few thousand states;
beyond that, the iterative evaluation of lesson 3 is cheaper per sweep.
:::
:::

:::exercise [medium] From v to q and back
Write `q_from_v(P, R, v, gamma)` returning the array $q(s, a) = r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)\,v(s')$ and
`v_from_q(pi, q)` returning $v(s) = \sum_a\pi(a\mid s)q(s, a)$. The tests check that for $v = v_\pi$ the round trip returns $v_\pi$,
and that the greedy policy with respect to $q_\pi$ is no worse than $\pi$.

```python starter
import numpy as np

def q_from_v(P, R, v, gamma):
    pass

def v_from_q(pi, q):
    pass
```

```python tests
import numpy as np
def _eval(P, R, pi, g):
    S = P.shape[0]
    return np.linalg.solve(np.eye(S) - g * np.einsum("sa,sat->st", pi, P), (pi * R).sum(1))
rng = np.random.default_rng(2)
P = rng.random((5, 4, 5)); P /= P.sum(axis=2, keepdims=True)
R = rng.normal(size=(5, 4))
pi = np.full((5, 4), 0.25)
v = _eval(P, R, pi, 0.9)
q = q_from_v(P, R, v, 0.9)
assert q.shape == (5, 4)
assert np.allclose(v_from_q(pi, q), v), "averaging q_pi over pi must give v_pi"
greedy = np.eye(4)[q.argmax(axis=1)]
v_new = _eval(P, R, greedy, 0.9)
assert np.all(v_new >= v - 1e-9), "the greedy policy w.r.t. q_pi is at least as good everywhere"
```

:::hint
`P @ v` has shape `(S, A)`: entry `[s, a]` is $\sum_{s'}P(s'\mid s, a)\,v(s')$, so `q_from_v` is one line. For `v_from_q`, multiply
`pi` and `q` elementwise and sum over the action axis.
:::

:::solution
```python
import numpy as np

def q_from_v(P, R, v, gamma):
    return R + gamma * P @ v          # (S, A, S) @ (S,) -> (S, A)

def v_from_q(pi, q):
    return (pi * q).sum(axis=1)
```
`P @ v` contracts the last axis of `P` with `v`, giving the expected next-state value for every state-action pair. The last test
previews the **policy improvement theorem** of lesson 3: acting greedily with respect to a policy's own action values can never
make any state worse. Repeating "evaluate, then act greedily" is policy iteration.
:::
:::

:::exercise [hard] Build a slippery gridworld
Write `make_gridworld(rows, cols, walls, terminals, slip, step_reward)` returning `(P, R)` with the conventions of this lesson:
state $s = r \cdot \text{cols} + c$; actions 0 = up, 1 = right, 2 = down, 3 = left; the intended move happens with probability
$1 - \text{slip}$ and each perpendicular move with probability $\text{slip}/2$; moving off the grid or into a wall cell leaves the
agent where it is. `walls` is a set of `(r, c)` cells; wall cells themselves should be absorbing with reward 0 (they are
unreachable). `terminals` is a dict mapping `(r, c)` to the reward received **on entering** that cell; terminal cells are
absorbing with reward 0. Every other move earns `step_reward`. `R[s, a]` must be the expected reward.

```python starter
import numpy as np

def make_gridworld(rows, cols, walls, terminals, slip, step_reward):
    pass
```

```python tests
import numpy as np
P, R = make_gridworld(3, 4, {(1, 1)}, {(0, 3): 1.0, (1, 3): -1.0}, 0.2, -0.04)
assert P.shape == (12, 4, 12) and R.shape == (12, 4)
assert np.allclose(P.sum(axis=2), 1), "every row must be a distribution"
s = lambda r, c: r * 4 + c
assert P[s(0, 3), 2, s(0, 3)] == 1 and R[s(0, 3)].sum() == 0, "terminals are absorbing with no reward"
# From (0, 0) moving right: 0.8 to (0, 1); slips up (bump, stay) 0.1 and down 0.1 to (1, 0).
assert np.isclose(P[s(0, 0), 1, s(0, 1)], 0.8)
assert np.isclose(P[s(0, 0), 1, s(0, 0)], 0.1)
assert np.isclose(P[s(0, 0), 1, s(1, 0)], 0.1)
# From (1, 0) moving right runs into the wall at (1, 1): stays with probability 0.8.
assert np.isclose(P[s(1, 0), 1, s(1, 0)], 0.8)
# From (0, 2) moving right: 0.8 into the +1 terminal, 0.1 stays (up is off-grid), 0.1 down to (1, 2).
assert np.isclose(R[s(0, 2), 1], 0.8 * 1.0 + 0.2 * -0.04)
# From (2, 3) moving up enters the -1 terminal with probability 0.8.
assert np.isclose(R[s(2, 3), 0], 0.8 * -1.0 + 0.2 * -0.04)
```

:::hint
Loop over cells and actions. For each of the three outcomes `(direction, probability)`, compute the target cell, replace it by
the current cell if it is off-grid or a wall, then add the probability to `P` and `probability * reward` to `R`, where the
reward is `terminals[target]` if the target is terminal, else `step_reward`. Use `(a + 1) % 4` and `(a + 3) % 4` for the
perpendicular directions.
:::

:::solution
```python
import numpy as np

def make_gridworld(rows, cols, walls, terminals, slip, step_reward):
    moves = [(-1, 0), (0, 1), (1, 0), (0, -1)]
    S = rows * cols
    P, R = np.zeros((S, 4, S)), np.zeros((S, 4))
    for r in range(rows):
        for c in range(cols):
            s = r * cols + c
            if (r, c) in walls or (r, c) in terminals:
                P[s, :, s] = 1.0
                continue
            for a in range(4):
                for b, prob in [(a, 1 - slip), ((a + 1) % 4, slip / 2), ((a + 3) % 4, slip / 2)]:
                    nr, nc = r + moves[b][0], c + moves[b][1]
                    if not (0 <= nr < rows and 0 <= nc < cols) or (nr, nc) in walls:
                        nr, nc = r, c
                    P[s, a, nr * cols + nc] += prob
                    R[s, a] += prob * terminals.get((nr, nc), step_reward)
    return P, R
```
This is the classic $4 \times 3$ world of Russell and Norvig with its wall at $(1, 1)$ and its $+1$ and $-1$ exits. Using `+=`
matters: two outcomes can land in the same cell (two bumps both leave you in place), and their probabilities must add. Storing the
*expected* reward in `R[s, a]` is what lets the Bellman equations use $r(s, a)$ directly.
:::
:::

:::exercise [hard] Optimal policy by brute force
Write `brute_force_optimal(P, R, gamma)` that evaluates **every** deterministic policy of a small MDP by a linear solve and returns
`(policy, v)` for a policy whose value is at least as large as every other policy's value **in every state**. If no single
policy dominated everywhere, that would contradict the theory, so raise an error in that case. Use `itertools.product`.

```python starter
import itertools
import numpy as np

def brute_force_optimal(P, R, gamma):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
for trial in range(3):
    P = rng.random((5, 3, 5)) ** 3; P /= P.sum(axis=2, keepdims=True)
    R = rng.normal(size=(5, 3))
    pol, v = brute_force_optimal(P, R, 0.9)
    assert len(pol) == 5
    q = R + 0.9 * P @ v
    assert np.allclose(v, q.max(axis=1)), "v* must satisfy the Bellman optimality equation"
    assert np.all(q[np.arange(5), pol] >= q.max(axis=1) - 1e-9), "the optimal policy is greedy w.r.t. q*"
```

:::hint
For each `pol` in `itertools.product(range(A), repeat=S)`, build `P_pi = P[np.arange(S), pol]` and `r_pi = R[np.arange(S), pol]`,
solve, and keep the elementwise best values seen so far as well as the policy with the largest **sum** of values. At the end,
check that this policy's values equal the elementwise maximum.
:::

:::solution
```python
import itertools
import numpy as np

def brute_force_optimal(P, R, gamma):
    S, A = R.shape
    best_pol, best_v, best_sum = None, None, -np.inf
    envelope = np.full(S, -np.inf)            # elementwise max over all policies
    for pol in itertools.product(range(A), repeat=S):
        pol = np.array(pol)
        v = np.linalg.solve(np.eye(S) - gamma * P[np.arange(S), pol], R[np.arange(S), pol])
        envelope = np.maximum(envelope, v)
        if v.sum() > best_sum:
            best_pol, best_v, best_sum = pol, v, v.sum()
    if not np.allclose(best_v, envelope):
        raise RuntimeError("no policy dominates in every state")
    return best_pol, best_v
```
Here $3^5 = 243$ policies take a fraction of a second; the count grows as $|\mathcal A|^{|\mathcal S|}$, hopeless beyond toy
problems. The envelope check confirms the existence theorem on each instance: the best policy in one state is the best in all.
The tests then confirm that $v_*$ satisfies the Bellman optimality equation and that the optimal policy is greedy with respect to
$q_*$. Lesson 3 finds the same answer in polynomial time.
:::
:::

:::summary
- An **MDP** is states, actions, dynamics $p(s', r\mid s, a)$ and a discount $\gamma$; finite MDPs are stored as arrays `P[s, a, s']` and `R[s, a]` (expected reward).
- The **Markov property** belongs to the state description: put into the state whatever the future depends on.
- The **return** $G_t = \sum_k\gamma^kR_{t+k+1}$ obeys $G_t = R_{t+1} + \gamma G_{t+1}$; absorbing terminal states let episodic and continuing tasks share one formalism, and $1/(1 - \gamma)$ is the effective horizon.
- **Value functions** $v_\pi$ and $q_\pi$ are expected returns; $v_\pi = \sum_a\pi q_\pi$ and $q_\pi = r + \gamma Pv_\pi$.
- The **Bellman expectation equation** is linear: $\mathbf v_\pi = (I - \gamma P_\pi)^{-1}\mathbf r_\pi$, which evaluates any policy exactly, and Monte Carlo averages of returns agree with it.
- The **Bellman optimality equations** replace the average over actions by a max; a deterministic optimal policy exists and is greedy with respect to $q_*$. Rewards should state goals, not methods, or the agent will game them.
:::
