---
title: "Policy gradients and actor-critic"
minutes: 115
objectives:
  - "Explain when learning a parameterised policy directly beats learning values, including stochastic optimal policies and continuous actions"
  - "Derive the policy gradient theorem with the log-derivative trick, and the score functions of softmax and Gaussian policies"
  - "Implement REINFORCE, prove that a baseline leaves the gradient unbiased, and measure the variance it removes"
  - "Implement actor-critic methods with TD errors and generalised advantage estimation"
  - "Derive the PPO clipped objective and explain how it keeps policy updates in a trust region"
---

Here is a corridor with three cells and an exit on the right. Every step costs 1. In the first and third cells, "right" moves right;
in the middle cell the controls are reversed, so "right" moves *left*. The catch: the agent's sensors cannot tell the cells apart,
so whatever it does, it must do the same thing everywhere. A value-based agent such as Q-learning ends up with a deterministic
policy, "always right" or "always left", and both are disastrous: always right bounces between the first two cells for ever,
always left never leaves the first cell. The best policy is to **flip a biased coin**, going right with probability about 0.59.
No greedy policy derived from action values can represent that, but a policy that is itself a learnable probability distribution
can. This lesson learns policies directly, by gradient ascent on expected return. The same methods handle continuous actions such
as torques and steering angles, where "take the max over actions" is itself an optimisation problem, and their descendant PPO is
the algorithm used to fine-tune large language models from human feedback (ai-301).

## Learning policies directly

A **parameterised policy** $\pi_\theta(a \mid s)$ gives action probabilities as a differentiable function of parameters
$\boldsymbol\theta$. The goal is to maximise the **performance** $J(\boldsymbol\theta) = \mathbb E_{\pi_\theta}[G_0]$, the
expected return from the start, by **gradient ascent**: $\boldsymbol\theta \leftarrow \boldsymbol\theta + \alpha\,\widehat{\nabla J}$.
Two parameterisations cover most uses:

- **Softmax in action preferences** for discrete actions: a preference $h(s, a, \boldsymbol\theta)$ for each action, for instance
  linear $h = \boldsymbol\theta^\top\mathbf x(s, a)$ or the outputs of a network, and
  $\pi(a \mid s) = e^{h(s, a)}/\sum_b e^{h(s, b)}$. This is lesson 1's gradient bandit with states.
- **Gaussian** for continuous actions: $a \sim \mathcal N(\mu_\theta(s), \sigma_\theta(s)^2)$, with mean and (log) standard
  deviation produced by a network.

Why do this instead of learning $q_*$? The policy can be **stochastic** when that is optimal (partial observability, as in the
corridor, or games such as rock-paper-scissors); it changes **smoothly** with $\boldsymbol\theta$, whereas an $\varepsilon$-greedy
policy can flip abruptly when two action values cross; it handles **continuous actions** naturally; and the policy is sometimes
simply a simpler function than the value function. The cost is that gradient estimates are noisy and learning can be slow, which
most of this lesson works to fix.

Here is the corridor, solved exactly. With one parameter $p = \pi(\text{right})$ shared by all cells, each value is a linear
equation (lesson 2), so $J(p) = v_p(\text{start})$ can be computed for every $p$:

```python run
import numpy as np

def corridor_values(p):
    # cells 0, 1, 2; exit after cell 2. In cell 1 the actions are reversed.
    # v0 = -1 + p v1 + (1-p) v0;  v1 = -1 + p v0 + (1-p) v2;  v2 = -1 + p * 0 + (1-p) v1
    A = np.array([[p, -p, 0.0], [-p, 1.0, -(1 - p)], [0.0, -(1 - p), 1.0]])
    return np.linalg.solve(A, -np.ones(3))

ps = np.linspace(0.05, 0.95, 901)
J = np.array([corridor_values(p)[0] for p in ps])
print(f"best p(right) = {ps[J.argmax()]:.3f} with J = {J.max():.3f}   (theory: 2 - sqrt 2 = {2 - np.sqrt(2):.3f})")
for p in (0.1, 0.3, 0.5, 0.7, 0.9):
    print(f"p = {p}: J = {corridor_values(p)[0]:8.2f}")
```

The optimum is $p = 2 - \sqrt 2 \approx 0.586$ with $J \approx -11.66$, and the curve falls off steeply towards either deterministic
extreme (at $p = 0$ or $1$ the episode never ends). Later we let REINFORCE find this optimum from experience alone.

## The policy gradient theorem

How can we differentiate $J$ when it depends on $\boldsymbol\theta$ through the distribution of states the agent visits, a
distribution shaped by the unknown dynamics? Write $J$ as an expectation over **trajectories**
$\tau = (S_0, A_0, R_1, S_1, \dots)$, whose probability is

$$
p_\theta(\tau) = p(S_0)\prod_{t}\pi_\theta(A_t \mid S_t)\,p(S_{t+1}, R_{t+1} \mid S_t, A_t),
$$

so $J(\boldsymbol\theta) = \sum_\tau p_\theta(\tau)\,G(\tau)$ with $G(\tau)$ the trajectory's return. The **log-derivative trick**
$\nabla p = p\,\nabla\ln p$ turns the gradient of a probability into an expectation:

$$
\nabla J = \sum_\tau G(\tau)\,\nabla p_\theta(\tau) = \sum_\tau p_\theta(\tau)\,G(\tau)\,\nabla\ln p_\theta(\tau)
= \mathbb E_\tau\big[G(\tau)\,\nabla\ln p_\theta(\tau)\big].
$$

Now the key step: $\ln p_\theta(\tau)$ is a sum, and the dynamics terms do not depend on $\boldsymbol\theta$, so their gradients
vanish:

$$
\nabla\ln p_\theta(\tau) = \sum_t\nabla\ln\pi_\theta(A_t \mid S_t).
$$

**The model has disappeared.** We can estimate the gradient from sampled trajectories without knowing $p$. One more refinement:
an action cannot affect rewards that came before it. For $k \le t$, $\mathbb E[R_k\,\nabla\ln\pi_\theta(A_t\mid S_t)] = 0$, because
conditioned on the history up to $S_t$, $R_k$ is fixed and

$$
\mathbb E_{A_t\sim\pi}\big[\nabla\ln\pi_\theta(A_t\mid S_t)\big] = \sum_a\pi_\theta(a\mid S_t)\frac{\nabla\pi_\theta(a\mid S_t)}{\pi_\theta(a\mid S_t)} = \nabla\sum_a\pi_\theta(a\mid S_t) = \nabla 1 = 0.
$$

Dropping those terms leaves the **reward-to-go** form of the **policy gradient theorem**:

$$
\nabla J(\boldsymbol\theta) = \mathbb E_{\pi_\theta}\Big[\sum_t G_t\,\nabla\ln\pi_\theta(A_t \mid S_t)\Big].
$$

Since $\mathbb E[G_t \mid S_t, A_t] = q_\pi(S_t, A_t)$, the same result can be written over states, as in Sutton, McAllester, Singh
and Mansour (2000): $\nabla J \propto \sum_s\mu(s)\sum_a q_\pi(s, a)\,\nabla\pi_\theta(a\mid s)$. Read it as: push up the
log-probability of each action in proportion to how good it turned out to be.

The vector $\nabla\ln\pi_\theta(a\mid s)$ is the **score function**. For the two parameterisations above:

$$
\text{softmax-linear: }\ \nabla\ln\pi(a\mid s) = \mathbf x(s, a) - \sum_b\pi(b\mid s)\,\mathbf x(s, b);
\qquad
\text{Gaussian: }\ \frac{\partial\ln\pi}{\partial\mu} = \frac{a - \mu}{\sigma^2},\quad \frac{\partial\ln\pi}{\partial\ln\sigma} = \frac{(a - \mu)^2}{\sigma^2} - 1.
$$

The softmax score is "the features of the action taken, minus the average features": positive in the direction of the chosen action.
The Gaussian score pulls the mean towards actions that did well and widens or narrows the distribution depending on whether the
good actions were far from or close to the mean.

:::note Discounting in policy gradients
With $\gamma < 1$ the exact gradient of the discounted objective carries an extra factor $\gamma^t$ on the term for time $t$. Almost
every implementation drops it, which gives a biased gradient (Thomas, 2014) that in practice behaves well: it treats $\gamma$ as a
variance-reduction device rather than part of the objective. The code in this lesson follows common practice.
:::

## REINFORCE and baselines

Replacing the expectation by one sampled episode gives **REINFORCE** (Williams, 1992):

```text
REINFORCE
repeat:
    generate an episode S_0, A_0, R_1, ..., S_{T-1}, A_{T-1}, R_T  following pi_theta
    for t = 0 .. T-1:
        G_t <- sum_{k=t+1}^{T} gamma^{k-t-1} R_k
        theta <- theta + alpha * (G_t - b(S_t)) * grad ln pi_theta(A_t | S_t)
```

The **baseline** $b(s)$ can be any function of the state (not of the action). It does not change the expected gradient, by the
same identity as before: $\mathbb E_{A\sim\pi}[b(s)\nabla\ln\pi(A\mid s)] = b(s)\cdot 0 = 0$. It can change the *variance* a lot.
Without a baseline, if every return is positive (as in CartPole, where each surviving step earns $+1$), every action ever taken is
reinforced; good and bad actions are distinguished only by *how much* they are reinforced, and the signal drowns in noise. With a
baseline near $v_\pi(s)$, $G_t - b(S_t)$ estimates the **advantage** $A_\pi(s, a) = q_\pi(s, a) - v_\pi(s)$: positive for
better-than-usual actions, negative for worse.

Back to the corridor. One parameter per action with the softmax (so $p = \sigma(\theta_R - \theta_L)$); REINFORCE with and
without a baseline (a running average of returns), from $p = 0.05$:

```python run
import numpy as np

def run_corridor(theta, rng):
    p = 1 / (1 + np.exp(-(theta[0] - theta[1])))          # probability of "right"
    s, acts, T = 0, [], 0
    while s < 3 and T < 1000:
        a = 0 if rng.random() < p else 1                     # 0 = right, 1 = left
        move = 1 if a == 0 else -1
        if s == 1:
            move = -move                                     # reversed controls in the middle cell
        s = max(s + move, 0)
        acts.append(a); T += 1
    return acts, p

def reinforce(episodes, alpha, baseline, seed):
    rng = np.random.default_rng(seed)
    theta = np.array([-1.47, 1.47])                          # p(right) = 0.05 at the start
    b = 0.0
    for ep in range(episodes):
        acts, p = run_corridor(theta, rng)
        T = len(acts)
        for t, a in enumerate(acts):
            G = -(T - t)                                     # reward-to-go: one -1 per remaining step
            pi = np.array([p, 1 - p])
            score = np.eye(2)[a] - pi                        # softmax score
            theta += alpha * (G - b) * score
        if baseline:
            b += 0.05 * (-T - b)                             # running average of returns from the start
    return 1 / (1 + np.exp(-(theta[0] - theta[1])))

for baseline in (False, True):
    finals = [reinforce(1000, 2**-12, baseline, seed) for seed in range(10)]
    print(f"baseline={baseline!s:5s}: final p(right) over 10 runs: mean {np.mean(finals):.3f}, "
          f"spread {np.std(finals):.3f}   (optimum 0.586)")
```

Both versions climb from 0.05 towards the optimum from experience alone. (Using the start-state average as the baseline for every
time step is crude, since later states have shorter futures; the actor-critic below uses a state-dependent baseline instead.)

How much variance does a good baseline remove? On CartPole (the cart-and-pole balancing task of Barto, Sutton and Anderson, 1983,
simulated below from its equations of motion), we fix a policy and estimate the gradient from 300 independent episodes, once with
raw returns and once with a baseline equal to the average return-to-go at each time step:

```python run
import numpy as np

def cartpole_step(s, a):
    x, xd, th, thd = s
    force = 10.0 if a == 1 else -10.0
    ct, st = np.cos(th), np.sin(th)
    temp = (force + 0.05 * thd**2 * st) / 1.1                 # total mass 1.1, pole mass x half-length = 0.05
    thacc = (9.8 * st - ct * temp) / (0.5 * (4 / 3 - 0.1 * ct**2 / 1.1))
    xacc = temp - 0.05 * thacc * ct / 1.1
    s = (x + 0.02 * xd, xd + 0.02 * xacc, th + 0.02 * thd, thd + 0.02 * thacc)
    return s, abs(s[0]) > 2.4 or abs(s[2]) > 0.2095              # fails beyond 2.4 m or 12 degrees

def episode(theta, rng, cap=500):
    s, X, A = tuple(rng.uniform(-0.05, 0.05, 4)), [], []
    for t in range(cap):
        x = np.array([*s, 1.0])
        h = theta @ x
        p1 = 1 / (1 + np.exp(-(h[1] - h[0])))
        a = int(rng.random() < p1)
        X.append(x); A.append(a)
        s, done = cartpole_step(s, a)
        if done:
            break
    return np.array(X), np.array(A)

rng = np.random.default_rng(0)
theta = np.array([[0, 0, 0, 0, 0], [0.0, 1.0, 5.0, 1.5, 0.0]])  # a mediocre fixed policy
eps = [episode(theta, rng) for _ in range(300)]
Tmax = max(len(A) for _, A in eps)
avg_togo = np.zeros(Tmax); cnt = np.zeros(Tmax)
for X, A in eps:
    T = len(A); avg_togo[:T] += np.arange(T, 0, -1); cnt[:T] += 1
avg_togo /= np.maximum(cnt, 1)

def grads(use_baseline):
    out = []
    for X, A in eps:
        T = len(A)
        G = np.arange(T, 0, -1).astype(float)                # gamma = 1: reward-to-go is the steps left
        if use_baseline:
            G = G - avg_togo[:T]
        H = X @ theta.T
        P = np.exp(H - H.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
        D = np.eye(2)[A] - P                                 # score w.r.t. each action's preference
        out.append(((D * G[:, None]).T @ X).ravel())
    return np.array(out)

print("average episode length:", np.mean([len(A) for _, A in eps]).round(1))
for b in (False, True):
    g = grads(b)
    print(f"baseline={b!s:5s}: mean gradient (action-1 weights) {g.mean(0)[5:].round(1)}  "
          f"total variance {g.var(0).sum():10.0f}")
```

The mean gradients agree (up to sampling noise), as the theory promises, but the total variance roughly halves: with the baseline,
one episode's gradient estimate is worth about two without it. This baseline depends only on the time step; a learnt state-value
baseline, the critic of the next section, knows *which* states are dangerous and removes more. Finally, REINFORCE with a per-batch baseline (returns
standardised within each batch of 5 episodes) actually learning CartPole with a linear softmax policy:

```python run
import numpy as np

def cartpole_step(s, a):
    x, xd, th, thd = s
    force = 10.0 if a == 1 else -10.0
    ct, st = np.cos(th), np.sin(th)
    temp = (force + 0.05 * thd**2 * st) / 1.1
    thacc = (9.8 * st - ct * temp) / (0.5 * (4 / 3 - 0.1 * ct**2 / 1.1))
    xacc = temp - 0.05 * thacc * ct / 1.1
    s = (x + 0.02 * xd, xd + 0.02 * xacc, th + 0.02 * thd, thd + 0.02 * thacc)
    return s, abs(s[0]) > 2.4 or abs(s[2]) > 0.2095

def episode(theta, rng, cap=500):
    s, X, A = tuple(rng.uniform(-0.05, 0.05, 4)), [], []
    for t in range(cap):
        x = np.array([*s, 1.0])
        h = theta @ x
        a = int(rng.random() < 1 / (1 + np.exp(-(h[1] - h[0]))))
        X.append(x); A.append(a)
        s, done = cartpole_step(s, a)
        if done:
            break
    return np.array(X), np.array(A)

def reinforce(iters=60, batch=5, lr=0.1, gamma=0.99, seed=0):
    rng = np.random.default_rng(seed)
    theta = np.zeros((2, 5))
    lengths = []
    for it in range(iters):
        data = []
        for _ in range(batch):
            X, A = episode(theta, rng)
            G = np.zeros(len(A)); run = 0.0
            for t in range(len(A) - 1, -1, -1):
                run = 1.0 + gamma * run; G[t] = run
            data.append((X, A, G)); lengths.append(len(A))
        allG = np.concatenate([G for _, _, G in data])
        m, sd = allG.mean(), allG.std() + 1e-8
        grad = np.zeros_like(theta)
        for X, A, G in data:
            H = X @ theta.T
            P = np.exp(H - H.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
            grad += ((np.eye(2)[A] - P) * ((G - m) / sd)[:, None]).T @ X
        theta += lr * grad / batch
    return np.array(lengths)

L = reinforce()
print("mean episode length (steps balanced) per block of 50 episodes:",
      [int(L[i:i + 50].mean()) for i in range(0, 300, 50)])
```

The pole stays up for about 20 steps under the initial random policy and for a couple of hundred after 300 episodes. A linear
policy over raw state can do better than this, but REINFORCE gets there slowly: each episode is used for one small gradient step and
then thrown away. The rest of the lesson attacks that inefficiency.

:::example A REINFORCE update by hand
**Problem.** A softmax-linear policy has two actions with features $\mathbf x(s, \text{L}) = (1, 0)$, $\mathbf x(s, \text{R}) = (0, 1)$
and $\boldsymbol\theta = (0, 0)$. In state $s$ the agent took R and the return-to-go was $G = 5$; the baseline is $b(s) = 3$. With
$\alpha = 0.1$, what is the update, and what is $\pi(\text{R}\mid s)$ afterwards?

**Plan.** Score $= \mathbf x(s, \text{R}) - \sum_b\pi(b\mid s)\mathbf x(s, b)$; update $= \alpha(G - b)\cdot$ score.

**Solution.**

1. With $\boldsymbol\theta = 0$ both preferences are 0, so $\pi = (0.5, 0.5)$.
2. Score $= (0, 1) - (0.5 \cdot (1, 0) + 0.5 \cdot (0, 1)) = (-0.5, 0.5)$.
3. Update $= 0.1 \cdot (5 - 3) \cdot (-0.5, 0.5) = (-0.1, 0.1)$, so $\boldsymbol\theta = (-0.1, 0.1)$.
4. $\pi(\text{R}\mid s) = e^{0.1}/(e^{0.1} + e^{-0.1}) = 1/(1 + e^{-0.2}) = 0.550$.

**Check.** The return beat the baseline, so R became more likely. Had $G$ been 1 (below the baseline of 3), the same score times
$-2$ would have made R *less* likely. Without the baseline the step would have been $0.5 \cdot (-0.5, 0.5)$: 2.5 times larger,
always in R's favour whatever the return, because returns here are always positive.
:::

## Actor-critic methods

REINFORCE waits for the end of an episode and uses the full, noisy return. Lesson 4 taught a better trick: bootstrap. Learn a
**critic** $\hat v(s, \mathbf w)$ by TD, and let the **actor** $\pi_\theta$ use the TD error as its reinforcement signal:

$$
\delta_t = R_{t+1} + \gamma\hat v(S_{t+1}, \mathbf w) - \hat v(S_t, \mathbf w),\qquad
\mathbf w \leftarrow \mathbf w + \alpha_w\,\delta_t\,\nabla\hat v(S_t, \mathbf w),\qquad
\boldsymbol\theta \leftarrow \boldsymbol\theta + \alpha_\theta\,\delta_t\,\nabla\ln\pi_\theta(A_t\mid S_t).
$$

If the critic were exact, $\mathbb E[\delta_t \mid S_t, A_t] = q_\pi(S_t, A_t) - v_\pi(S_t)$, the advantage, so $\delta_t$ is an
advantage estimate with a state-dependent baseline built in. It is biased when the critic is wrong but has far lower variance, and
it allows learning at every step, even in continuing tasks. This **one-step actor-critic** is GPI again (lesson 3): the critic
evaluates, the actor improves.

Here it is on lesson 4's cliff-walking grid, with a tabular softmax actor and a tabular critic. Unlike SARSA with a fixed
$\varepsilon$, the actor's own policy sharpens as it learns, so exploration fades by itself:

```python run
import numpy as np

ROWS, COLS = 4, 12
START, GOAL = (3, 0), (3, 11)
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]

def step(s, a):
    r = min(max(s[0] + MOVES[a][0], 0), ROWS - 1)
    c = min(max(s[1] + MOVES[a][1], 0), COLS - 1)
    if r == 3 and 1 <= c <= 10:
        return START, -100.0, False
    return (r, c), -1.0, (r, c) == GOAL

def actor_critic(episodes=500, a_actor=0.1, a_critic=0.5, seed=0):
    rng = np.random.default_rng(seed)
    H = np.zeros((ROWS, COLS, 4))          # actor: action preferences
    V = np.zeros((ROWS, COLS))             # critic: state values
    totals = []
    for ep in range(episodes):
        s, total = START, 0.0
        for t in range(1000):
            p = np.exp(H[s] - H[s].max()); p /= p.sum()
            a = rng.choice(4, p=p)
            s2, r, done = step(s, a)
            total += r
            delta = r + (0.0 if done else V[s2]) - V[s]      # TD error (gamma = 1)
            V[s] += a_critic * delta                        # critic: TD(0)
            score = -p; score[a] += 1.0
            H[s] += a_actor * delta * score                 # actor: policy-gradient step
            s = s2
            if done:
                break
        totals.append(total)
    return np.array(totals), H

totals, H = actor_critic()
print("average reward per episode, blocks of 100:", [int(totals[i:i + 100].mean()) for i in range(0, 500, 100)])
grid = [["." for _ in range(COLS)] for _ in range(ROWS)]
for c in range(1, 11): grid[3][c] = "#"
s = START
for _ in range(50):
    grid[s[0]][s[1]] = "*"
    s, _, done = step(s, int(H[s].argmax()))
    if done: break
grid[3][11] = "G"
print("\n".join("".join(row) for row in grid))
p_start = np.exp(H[START] - H[START].max()); p_start /= p_start.sum()
print("policy at the start cell (up, right, down, left):", p_start.round(3))
```

The actor-critic settles on a safe route and then, because its policy has become nearly deterministic, earns close to that route's
reward ($-17$) while still learning, better than SARSA's $\varepsilon$-greedy agent in lesson 4.

### Generalised advantage estimation

Between the one-step TD error (low variance, biased by the critic) and the Monte Carlo advantage $G_t - \hat v(S_t)$ (unbiased, high
variance) lie the $n$-step advantages of lesson 4. **Generalised advantage estimation** (GAE; Schulman, Moritz, Levine, Jordan and
Abbeel, 2016) takes their exponentially weighted average, which telescopes into a discounted sum of TD errors:

$$
\hat A_t^{\mathrm{GAE}(\gamma, \lambda)} = \sum_{l=0}^{\infty}(\gamma\lambda)^l\,\delta_{t+l}
= \delta_t + \gamma\lambda\,\hat A_{t+1}.
$$

$\lambda = 0$ gives $\delta_t$; $\lambda = 1$ gives $G_t - \hat v(S_t)$. Values around $\lambda = 0.95$ work well in practice. GAE is
computed with one backward pass over a batch of experience, like returns, and the critic is regressed onto $\hat A_t + \hat v(S_t)$
(the $\lambda$-return).

:::example GAE by hand
**Problem.** Three steps with rewards $(1, 1, 1)$, critic values $\hat v(S_0..S_2) = (2.0, 1.5, 1.0)$, and the episode terminates
after the third step. With $\gamma = 1$ and $\lambda = 0.5$, compute the TD errors and the GAE advantages.

**Plan.** $\delta_t = r_t + \gamma\hat v(S_{t+1}) - \hat v(S_t)$ with $\hat v(\text{terminal}) = 0$, then the backward recursion.

**Solution.**

1. $\delta_0 = 1 + 1.5 - 2.0 = 0.5$; $\delta_1 = 1 + 1.0 - 1.5 = 0.5$; $\delta_2 = 1 + 0 - 1.0 = 0$.
2. $\hat A_2 = 0$; $\hat A_1 = 0.5 + 0.5 \cdot 0 = 0.5$; $\hat A_0 = 0.5 + 0.5 \cdot 0.5 = 0.75$.

**Check.** With $\lambda = 1$: $\hat A_0 = 0.5 + 0.5 + 0 = 1.0$, which equals $G_0 - \hat v(S_0) = 3 - 2$, the Monte Carlo advantage. With
$\lambda = 0$: $\hat A_0 = \delta_0 = 0.5$. GAE with $\lambda = 0.5$ sits between them, trusting the critic more than Monte Carlo does.
:::

## Trust regions and PPO

The remaining inefficiency is that each batch of experience is used for a single gradient step. Why not take many steps on the same
batch? Because the batch was collected by the old policy, and the gradient formula assumes the data comes from the current one.
Worse, policy gradient steps are steps in *parameter* space, and a small change of parameters can make a large change in behaviour:
one overly large step can collapse the policy, after which it collects bad data and never recovers.

The fix starts with **importance sampling**. To evaluate a new policy $\pi_\theta$ on data from $\pi_{\text{old}}$, reweight each
sample by the probability ratio $r_t(\boldsymbol\theta) = \pi_\theta(A_t\mid S_t)/\pi_{\text{old}}(A_t\mid S_t)$, giving the
**surrogate objective**

$$
L(\boldsymbol\theta) = \mathbb E_t\big[r_t(\boldsymbol\theta)\,\hat A_t\big],
$$

whose gradient at $\boldsymbol\theta = \boldsymbol\theta_{\text{old}}$ is exactly the policy gradient (since
$\nabla r_t = r_t\nabla\ln\pi_\theta$ and $r_t = 1$ there). The surrogate is a good approximation only while the new policy stays
close to the old one, because the advantages were estimated under the old policy and the state distribution has not been
reweighted. **TRPO** (Schulman, Levine, Abbeel, Jordan and Moritz, 2015) maximises it subject to a bound on the average KL divergence
between old and new policies, a **trust region**, solved with a natural-gradient step (Kakade, 2001) and a line search.
**PPO** (Schulman, Wolski, Dhariwal, Radford and Klimov, 2017) gets most of the benefit with a first-order trick, the **clipped
objective**:

$$
L^{\mathrm{CLIP}}(\boldsymbol\theta) = \mathbb E_t\Big[\min\big(r_t(\boldsymbol\theta)\hat A_t,\ \operatorname{clip}(r_t(\boldsymbol\theta), 1 - \epsilon, 1 + \epsilon)\,\hat A_t\big)\Big],
\qquad\epsilon \approx 0.2.
$$

Read it case by case. If $\hat A_t > 0$ (a good action) the objective increases with $r_t$, but only until $r_t = 1 + \epsilon$;
beyond that it is flat, so there is no incentive to make the action much more likely than before. If $\hat A_t < 0$ it is flat below
$1 - \epsilon$. The $\min$ makes it a pessimistic bound: clipping can only remove an improvement, never add one. In gradient terms, a
sample contributes $r_t\hat A_t\nabla\ln\pi_\theta$ unless its ratio has already moved past the clip boundary in the direction its
advantage favours, in which case it contributes nothing. That is what makes it safe to run **several epochs** of mini-batch ascent on
each batch. A full PPO iteration:

```text
PPO (one iteration)
collect a batch of T steps with pi_old (several episodes or parallel environments)
compute advantages A_t with GAE(gamma, lambda) and value targets A_t + V(S_t)
normalise advantages over the batch
for K epochs, over mini-batches:
    ascend   L_CLIP(theta)  - c1 * (V(S_t) - target_t)^2  + c2 * entropy(pi_theta(.|S_t))
pi_old <- pi_theta
```

The entropy bonus keeps the policy from collapsing too early to a deterministic one. The comparison below runs PPO on CartPole with
the linear softmax actor, a critic with quadratic features fitted by least squares, GAE, and an aggressive 30 epochs per batch with a
large step size, once with clipping and once without. Both see exactly the same number of episodes.

```python run
import numpy as np

def cartpole_step(s, a):
    x, xd, th, thd = s
    force = 10.0 if a == 1 else -10.0
    ct, st = np.cos(th), np.sin(th)
    temp = (force + 0.05 * thd**2 * st) / 1.1
    thacc = (9.8 * st - ct * temp) / (0.5 * (4 / 3 - 0.1 * ct**2 / 1.1))
    xacc = temp - 0.05 * thacc * ct / 1.1
    s = (x + 0.02 * xd, xd + 0.02 * xacc, th + 0.02 * thd, thd + 0.02 * thacc)
    return s, abs(s[0]) > 2.4 or abs(s[2]) > 0.2095

def episode(theta, rng, cap=500):
    s, X, A = tuple(rng.uniform(-0.05, 0.05, 4)), [], []
    for t in range(cap):
        x = np.array([*s, 1.0])
        h = theta @ x
        a = int(rng.random() < 1 / (1 + np.exp(-(h[1] - h[0]))))
        X.append(x); A.append(a)
        s, done = cartpole_step(s, a)
        if done:
            break
    return np.array(X), np.array(A), done

def softmax_rows(H):
    P = np.exp(H - H.max(1, keepdims=True)); return P / P.sum(1, keepdims=True)

def ppo(clip, iters=30, batch=10, lr=2.0, epochs=30, gamma=0.99, lam=0.95, seed=0):
    rng = np.random.default_rng(seed)
    theta, wv = np.zeros((2, 5)), np.zeros(9)
    vfeat = lambda X: np.hstack([X, X[:, :4] ** 2])          # critic features
    lengths = []
    for it in range(iters):
        Xs, As, advs, rets = [], [], [], []
        for _ in range(batch):
            X, A, done = episode(theta, rng)
            lengths.append(len(A))
            v = vfeat(X) @ wv
            v_next = np.append(v[1:], 0.0 if done else v[-1])  # bootstrap if truncated at the cap
            delta = 1.0 + gamma * v_next - v
            adv, run = np.zeros(len(A)), 0.0
            for t in range(len(A) - 1, -1, -1):              # GAE backward pass
                run = delta[t] + gamma * lam * run; adv[t] = run
            Xs.append(X); As.append(A); advs.append(adv); rets.append(adv + v)
        X, A = np.vstack(Xs), np.concatenate(As)
        adv, ret = np.concatenate(advs), np.concatenate(rets)
        adv = (adv - adv.mean()) / (adv.std() + 1e-8)
        rows = np.arange(len(A))
        p_old = softmax_rows(X @ theta.T)[rows, A]
        for _ in range(epochs):
            P = softmax_rows(X @ theta.T)
            ratio = P[rows, A] / p_old
            clipped = ((ratio > 1 + clip) & (adv > 0)) | ((ratio < 1 - clip) & (adv < 0))
            coef = ratio * adv * ~clipped                     # gradient weight of each sample
            theta += lr * ((np.eye(2)[A] - P) * coef[:, None]).T @ X / len(A)
        wv = np.linalg.lstsq(vfeat(X), ret, rcond=None)[0]   # refit the critic
    return np.array(lengths)

for clip, name in ((0.2, "PPO, clip 0.2"), (np.inf, "no clipping  ")):
    runs = np.array([ppo(clip, seed=s) for s in range(3)])
    print(f"{name}: mean episode length per block of 50 episodes:",
          [int(runs[:, i:i + 50].mean()) for i in range(0, 300, 50)])
```

With the same data and the same reckless optimiser settings, the clipped version improves steadily while the unclipped one lurches
and often falls back: taking thirty steps on one batch without a trust region over-fits that batch and breaks the policy. Compare
both with the REINFORCE curve above, which used one step per batch.

:::aside Beyond PPO
- **Deterministic policy gradients.** For continuous actions, DDPG (Lillicrap and colleagues, 2016) and TD3 (Fujimoto, van Hoof and
  Meger, 2018) learn a deterministic actor $\mu_\theta(s)$ by ascending a learnt $\hat q(s, \mu_\theta(s))$, with DQN-style replay and
  target networks; TD3 adds lesson 4's double-estimator idea.
- **Maximum-entropy RL.** Soft actor-critic (SAC; Haarnoja, Zhou, Abbeel and Levine, 2018) maximises reward plus policy entropy,
  giving robust exploration and strong sample efficiency off-policy; it is a default choice for robot control.
- **RL for language models.** RLHF fine-tunes a language model with PPO against a learnt reward model, with a KL penalty to the
  original model as the trust region (ai-301). Group-relative methods such as GRPO drop the critic and use the average reward of
  several samples for the same prompt as the baseline: the baseline idea of this lesson, applied at scale.
:::

:::warning Common mistakes
1. **Getting the sign wrong.** Policy gradient methods *ascend* $J$. If you feed the expression into a minimiser, minimise $-J$
   (for PPO, minimise $-L^{\mathrm{CLIP}}$). A sign error makes the agent learn to fail, often very efficiently.
2. **Using a baseline that depends on the action.** $b(s)$ keeps the gradient unbiased; $b(s, a)$ in general does not. Critics
   used as baselines must be state-value functions.
3. **Backpropagating into the advantage.** Advantages (and PPO's old probabilities) are constants in the actor's loss. Detach them.
4. **Forgetting to normalise advantages, or normalising returns per episode.** Normalise over the whole batch; per-episode
   normalisation erases the difference between good and bad episodes.
5. **Treating truncated episodes as failures.** In CartPole with a 500-step cap, reaching the cap is success; bootstrap from the
   critic there rather than treating it as termination.
6. **Learning rates tuned for supervised learning.** Policy gradients are noisy and their data shifts as the policy changes. Watch
   the KL divergence between consecutive policies and the policy entropy; a collapsing entropy or a KL spike signals a step that was too large.
:::

:::quiz Quick check
- q: "In the derivation of the policy gradient, why does the environment's transition model disappear?"
  options: ["The log of the trajectory probability is a sum, and the transition terms do not depend on the policy parameters", "The transition model is assumed deterministic", "The baseline cancels it", "Importance sampling removes it"]
  answer: A
  solution: |
    1. $\ln p_\theta(\tau) = \ln p(S_0) + \sum_t\ln\pi_\theta(A_t\mid S_t) + \sum_t\ln p(S_{t+1}, R_{t+1}\mid S_t, A_t)$.
    2. Only the policy terms depend on $\boldsymbol\theta$, so the gradient of the others is zero: **A**.
    3. B is not assumed. C and D are later refinements that play no part in removing the model.
- q: "With a softmax policy, pi = (0.25, 0.75) over actions with one-hot features, the agent takes action 0. What is the score with respect to the two preferences?"
  options: ["(0.75, -0.75)", "(1, 0)", "(0.25, 0.75)", "(-0.25, 0.25)"]
  answer: A
  solution: |
    1. The score is $\mathbf x(s, a) - \sum_b\pi(b)\mathbf x(s, b) = (1, 0) - (0.25, 0.75) = (0.75, -0.75)$: **A**.
    2. B forgets to subtract the average features. C is the policy itself. D is the score of action 1, $(0, 1) - (0.25, 0.75)$, not of the action taken.
- q: "Which statements about baselines and critics are true? Select all that apply."
  type: multi
  options: ["Subtracting a state-dependent baseline leaves the expected policy gradient unchanged", "The TD error of an exact critic has expectation equal to the advantage of the action taken", "A good baseline reduces the variance of the gradient estimate", "GAE with lambda = 1 uses only the one-step TD error"]
  answer: [A, B, C]
  solution: |
    1. A: $\mathbb E_{A\sim\pi}[b(s)\nabla\ln\pi(A\mid s)] = b(s)\nabla\sum_a\pi(a\mid s) = 0$. True.
    2. B: $\mathbb E[R + \gamma v_\pi(S') \mid s, a] - v_\pi(s) = q_\pi(s, a) - v_\pi(s)$. True.
    3. C: that is the purpose of a baseline, as the CartPole measurement showed. True.
    4. D is false: $\lambda = 1$ gives the Monte Carlo advantage $G_t - \hat v(S_t)$; $\lambda = 0$ gives the one-step TD error.
- q: "In PPO, a sample has positive advantage and its probability ratio is already 1.35, with epsilon = 0.2. What does it contribute to the gradient of the clipped objective?"
  options: ["Nothing: the objective is flat in theta for that sample", "Its usual term r A grad ln pi", "A term pushing the ratio back down towards 1.2", "A term scaled by 1.2 instead of 1.35"]
  answer: A
  solution: |
    1. For $\hat A > 0$, $\min(r\hat A, \operatorname{clip}(r, 0.8, 1.2)\hat A) = 1.2\hat A$ when $r = 1.35$.
    2. That is a constant, so its gradient is zero: **A**. The sample has already been "used up".
    3. B ignores the clip. C is wrong: clipping removes the incentive to increase $r$ but adds no force to decrease it. D confuses the value of the objective with its gradient.
:::

## Exercises

:::exercise [easy] The softmax-linear score
Write `softmax_score(theta, X, a)` where `X` has shape `(A, d)` (row `b` is $\mathbf x(s, b)$), `theta` has shape `(d,)` and `a` is
the action taken. Return $\nabla_\theta\ln\pi(a\mid s) = \mathbf x(s, a) - \sum_b\pi(b\mid s)\mathbf x(s, b)$ for the policy
$\pi(b\mid s)\propto e^{\boldsymbol\theta^\top\mathbf x(s, b)}$.

```python starter
import numpy as np

def softmax_score(theta, X, a):
    pass
```

```python tests
import numpy as np
X = np.eye(2)
assert np.allclose(softmax_score(np.zeros(2), X, 1), [-0.5, 0.5])
rng = np.random.default_rng(0)
X = rng.normal(size=(4, 3)); th = rng.normal(size=3)
def logpi(th, a):
    h = X @ th; return h[a] - np.log(np.exp(h).sum())
for a in range(4):
    num = np.array([(logpi(th + e, a) - logpi(th - e, a)) / 2e-6 for e in np.eye(3) * 1e-6])
    assert np.allclose(softmax_score(th, X, a), num, atol=1e-6), "must match a numerical gradient"
h = X @ th; p = np.exp(h) / np.exp(h).sum()
assert np.allclose(sum(p[a] * softmax_score(th, X, a) for a in range(4)), 0, atol=1e-12), "the expected score is zero"
```

:::solution
```python
import numpy as np

def softmax_score(theta, X, a):
    h = X @ theta
    p = np.exp(h - h.max())
    p /= p.sum()
    return X[a] - p @ X
```
$\ln\pi(a\mid s) = \boldsymbol\theta^\top\mathbf x(s, a) - \ln\sum_b e^{\boldsymbol\theta^\top\mathbf x(s, b)}$; differentiating the log-sum-exp
gives the $\pi$-weighted average of the features. The last test checks the identity $\mathbb E_{a\sim\pi}[\nabla\ln\pi(a\mid s)] = 0$, the
fact behind both reward-to-go and baselines.
:::
:::

:::exercise [easy] The Gaussian score
For a Gaussian policy with mean `mu` and standard deviation `sigma = exp(log_sigma)`, write `gaussian_score(a, mu, log_sigma)`
returning the pair $(\partial\ln\pi/\partial\mu,\ \partial\ln\pi/\partial\log\sigma)$ for an action `a`. Work elementwise on arrays.

```python starter
import numpy as np

def gaussian_score(a, mu, log_sigma):
    pass
```

```python tests
import numpy as np
dmu, dls = gaussian_score(3.0, 1.0, np.log(2.0))
assert np.isclose(dmu, 0.5) and np.isclose(dls, 0.0), "a is exactly one sigma away"
def logpdf(a, mu, ls):
    s = np.exp(ls); return -0.5 * ((a - mu) / s) ** 2 - ls - 0.5 * np.log(2 * np.pi)
a, mu, ls = np.array([0.3, -1.0, 2.5]), np.array([0.0, 0.5, 2.0]), np.array([-0.5, 0.2, 0.0])
dmu, dls = gaussian_score(a, mu, ls)
h = 1e-6
assert np.allclose(dmu, (logpdf(a, mu + h, ls) - logpdf(a, mu - h, ls)) / (2 * h), atol=1e-5)
assert np.allclose(dls, (logpdf(a, mu, ls + h) - logpdf(a, mu, ls - h)) / (2 * h), atol=1e-5)
```

:::solution
```python
import numpy as np

def gaussian_score(a, mu, log_sigma):
    sigma = np.exp(log_sigma)
    z = (a - mu) / sigma
    return z / sigma, z**2 - 1
```
$\ln\pi = -\tfrac12 z^2 - \log\sigma - \tfrac12\ln 2\pi$ with $z = (a - \mu)/\sigma$. Differentiating in $\mu$ gives $z/\sigma$; in $\log\sigma$,
$z^2 - 1$. So a good action far from the mean ($|z| > 1$) widens the distribution, and a good action near the mean narrows it.
Parameterising by $\log\sigma$ keeps $\sigma$ positive without constraints.
:::
:::

:::exercise [medium] Generalised advantage estimation
Write `gae(rewards, values, last_value, done, gamma, lam)` for one trajectory segment of length $T$: `values[t]` is
$\hat v(S_t)$, `last_value` is $\hat v(S_T)$ (ignored if `done` is true, meaning the segment ended in a terminal state). Return
`(advantages, returns)` where `returns = advantages + values`.

```python starter
import numpy as np

def gae(rewards, values, last_value, done, gamma, lam):
    pass
```

```python tests
import numpy as np
adv, ret = gae([1, 1, 1], [2.0, 1.5, 1.0], 123.0, True, 1.0, 0.5)
assert np.allclose(adv, [0.75, 0.5, 0.0]) and np.allclose(ret, adv + np.array([2.0, 1.5, 1.0]))
rng = np.random.default_rng(0)
r, v = rng.normal(size=8), rng.normal(size=8)
a0, _ = gae(r, v, 0.7, False, 0.9, 0.0)
td = r + 0.9 * np.append(v[1:], 0.7) - v
assert np.allclose(a0, td), "lambda = 0 gives the TD errors"
a1, ret1 = gae(r, v, 0.7, False, 0.9, 1.0)
G = np.zeros(8); run = 0.7
for t in range(7, -1, -1):
    run = r[t] + 0.9 * run; G[t] = run
assert np.allclose(ret1, G), "lambda = 1 gives Monte Carlo returns (bootstrapped at the end)"
```

:::hint
Append the bootstrap value: `v_next = values[1:] + [0 or last_value]`, compute all TD errors, then run
`run = delta[t] + gamma * lam * run` backwards from the last step.
:::

:::solution
```python
import numpy as np

def gae(rewards, values, last_value, done, gamma, lam):
    rewards, values = np.asarray(rewards, float), np.asarray(values, float)
    v_next = np.append(values[1:], 0.0 if done else last_value)
    delta = rewards + gamma * v_next - values
    adv = np.zeros(len(rewards))
    run = 0.0
    for t in range(len(rewards) - 1, -1, -1):
        run = delta[t] + gamma * lam * run
        adv[t] = run
    return adv, adv + values
```
The recursion $\hat A_t = \delta_t + \gamma\lambda\hat A_{t+1}$ sums TD errors with weights $(\gamma\lambda)^l$. With $\lambda = 1$ the sum
telescopes: $\sum_l\gamma^l\delta_{t+l} = G_t - \hat v(S_t)$ (with the final bootstrap), so the returns are exactly the discounted
returns. The `done` flag implements this lesson's warning: bootstrap from `last_value` when a segment is cut off, but not after a
true terminal state.
:::
:::

:::exercise [medium] The short corridor, exactly
Write `corridor_J(p)` returning $v_p(\text{start})$ for the short corridor (three cells, exit after the third, step reward $-1$,
reversed controls in the middle cell, "right" with probability `p` everywhere), and `best_p()` returning the maximising $p$ to
within $10^{-3}$ (search a fine grid or use `scipy.optimize.minimize_scalar`). Then write `numerical_gradient(p)`, the derivative
$dJ/dp$ by central differences.

```python starter
import numpy as np

def corridor_J(p):
    pass

def best_p():
    pass

def numerical_gradient(p, h=1e-6):
    pass
```

```python tests
import numpy as np
assert np.isclose(corridor_J(0.5), -12.0)
assert abs(best_p() - (2 - np.sqrt(2))) < 1e-3
assert abs(corridor_J(best_p()) - (-(6 + 4 * np.sqrt(2)))) < 1e-4
assert numerical_gradient(0.3) > 0 and numerical_gradient(0.8) < 0
assert abs(numerical_gradient(2 - np.sqrt(2))) < 1e-3, "zero gradient at the optimum"
```

:::hint
The Bellman equations are $v_0 = -1 + p\,v_1 + (1 - p)\,v_0$, $v_1 = -1 + p\,v_0 + (1 - p)\,v_2$, $v_2 = -1 + (1 - p)\,v_1$. Move every
$v$ to the left side and solve the $3 \times 3$ system.
:::

:::solution
```python
import numpy as np

def corridor_J(p):
    A = np.array([[p, -p, 0.0], [-p, 1.0, -(1 - p)], [0.0, -(1 - p), 1.0]])
    return np.linalg.solve(A, -np.ones(3))[0]

def best_p():
    from scipy.optimize import minimize_scalar
    return minimize_scalar(lambda p: -corridor_J(p), bounds=(0.01, 0.99), method="bounded",
                           options={"xatol": 1e-8}).x

def numerical_gradient(p, h=1e-6):
    return (corridor_J(p + h) - corridor_J(p - h)) / (2 * h)
```
A fine grid search works too, but the bounded scalar minimiser (a golden-section search with parabolic steps) is faster and more
precise. Solving the system symbolically gives $J(p) = -\dfrac{2(2 - p)}{p(1 - p)}$; setting $dJ/dp = 0$ gives $p^2 - 4p + 2 = 0$, so
$p = 2 - \sqrt 2$ and $J = -(6 + 4\sqrt 2) \approx -11.66$. At $p = 0.5$, $J = -2 \cdot 1.5/0.25 = -12$. REINFORCE climbs exactly this gradient, but sees it
only through noisy samples. With $p = 0.5$, $J = -1.5/0.25 = -12$.
:::
:::

:::exercise [hard] The PPO clipped surrogate and its gradient
Write `ppo_clip(logp_new, logp_old, adv, eps)` returning `(L, g)`: the mean clipped surrogate
$L = \frac1N\sum_i\min(r_i A_i, \operatorname{clip}(r_i, 1 - \epsilon, 1 + \epsilon)A_i)$ with $r_i = e^{\text{logp\_new}_i - \text{logp\_old}_i}$,
and its gradient `g` with respect to `logp_new` (an array of the same shape). Where the clipped term is active, the gradient is zero.

```python starter
import numpy as np

def ppo_clip(logp_new, logp_old, adv, eps):
    pass
```

```python tests
import numpy as np
L, g = ppo_clip(np.log([1.35]), np.log([1.0]), np.array([2.0]), 0.2)
assert np.isclose(L, 2.4) and np.isclose(g[0], 0.0), "positive advantage beyond 1 + eps: flat"
L, g = ppo_clip(np.log([1.35]), np.log([1.0]), np.array([-2.0]), 0.2)
assert np.isclose(L, -2.7) and np.isclose(g[0], -2.7), "negative advantage, ratio too high: still penalised"
rng = np.random.default_rng(0)
lo = rng.normal(size=20); ln = lo + rng.normal(0, 0.3, 20); A = rng.normal(size=20)
L, g = ppo_clip(ln, lo, A, 0.2)
for i in range(20):
    e = np.zeros(20); e[i] = 1e-7
    num = (ppo_clip(ln + e, lo, A, 0.2)[0] - ppo_clip(ln - e, lo, A, 0.2)[0]) / 2e-7
    assert abs(num - g[i]) < 1e-5, f"gradient mismatch at {i}"
L1, g1 = ppo_clip(lo, lo, A, 0.2)
assert np.allclose(g1, A / 20), "at the old policy the gradient is the vanilla policy gradient (wrt log-probs)"
```

:::hint
Compute `r = np.exp(logp_new - logp_old)`, the unclipped term `r * adv` and the clipped term `np.clip(r, 1-eps, 1+eps) * adv`. The
`min` selects the unclipped term exactly where `r * adv <= clipped * adv`; there the derivative with respect to `logp_new` is
`r * adv` (because $dr/d\log p = r$); elsewhere it is 0. Divide by $N$.
:::

:::solution
```python
import numpy as np

def ppo_clip(logp_new, logp_old, adv, eps):
    r = np.exp(logp_new - logp_old)
    unclipped = r * adv
    clipped = np.clip(r, 1 - eps, 1 + eps) * adv
    N = len(adv)
    L = np.minimum(unclipped, clipped).mean()
    use_unclipped = unclipped <= clipped
    g = np.where(use_unclipped, r * adv, 0.0) / N
    return L, g
```
The derivative of $r = e^{\log\pi_{\text{new}} - \log\pi_{\text{old}}}$ with respect to $\log\pi_{\text{new}}$ is $r$, so an unclipped sample contributes
$rA/N$; chaining with $\nabla_\theta\log\pi_\theta$ gives the usual importance-weighted policy gradient. Where the clipped term is smaller, it
is constant in $\theta$ (the ratio is outside $[1 - \epsilon, 1 + \epsilon]$ in the direction the advantage favours), so the sample
contributes nothing. The second test shows the asymmetry: a bad action whose probability has *grown* is not clipped, because the
pessimistic minimum keeps the full penalty. At $r = 1$ the gradient reduces to the vanilla policy gradient.
:::
:::

:::exercise [hard] A Gaussian policy learns a controller
A one-step continuous control problem: the state $s$ is uniform on $[-1, 1]$, the agent outputs a real action $a$, and the reward is
$-(a - 2s)^2$. The policy is Gaussian with mean $\mu = w\,s$ and standard deviation $\sigma = e^{\ell}$. Write
`gaussian_reinforce(iterations, batch, lr, seed)` that starts from $w = 0$, $\ell = 0$ and, each iteration, samples `batch` states and
actions, computes advantages as rewards minus the batch mean reward, and ascends the REINFORCE gradient in both $w$ and $\ell$
(averaged over the batch). Return the final `(w, sigma)`.

```python starter
import numpy as np

def gaussian_reinforce(iterations, batch, lr, seed):
    rng = np.random.default_rng(seed)
    w, log_sigma = 0.0, 0.0
    # your code here
    return w, np.exp(log_sigma)
```

```python tests
import numpy as np
for seed in range(3):
    w, sigma = gaussian_reinforce(400, 16, 0.05, seed)
    assert abs(w - 2.0) < 0.1, f"the mean should learn the controller a = 2s, got w = {w:.3f}"
    assert sigma < 0.3, f"exploration should shrink as the policy improves, got sigma = {sigma:.3f}"
w, sigma = gaussian_reinforce(0, 16, 0.05, 0)
assert w == 0 and sigma == 1
```

:::hint
With $z = (a - \mu)/\sigma$, the score for $w$ is $(z/\sigma)\,s$ (chain rule through $\mu = ws$) and for $\ell$ it is $z^2 - 1$. The
gradient estimate for $w$ is `np.mean(adv * z / sigma * s)`.
:::

:::solution
```python
import numpy as np

def gaussian_reinforce(iterations, batch, lr, seed):
    rng = np.random.default_rng(seed)
    w, log_sigma = 0.0, 0.0
    for _ in range(iterations):
        s = rng.uniform(-1, 1, batch)
        sigma = np.exp(log_sigma)
        a = w * s + sigma * rng.normal(size=batch)
        r = -(a - 2 * s) ** 2
        adv = r - r.mean()                       # batch-mean baseline
        z = (a - w * s) / sigma
        w += lr * np.mean(adv * z / sigma * s)
        log_sigma += lr * np.mean(adv * (z**2 - 1))
    return w, np.exp(log_sigma)
```
The mean is pulled towards actions that scored above average, and for this reward the best action is $2s$, so $w \to 2$. The standard
deviation shrinks because, once the mean is right, actions near it score best, and the $\log\sigma$ score $z^2 - 1$ is negative for them.
Notice that the steps get noisier as $\sigma$ shrinks (the $1/\sigma$ factor in the score): this is why practical algorithms bound
$\sigma$ from below or add an entropy bonus. Replacing $w s$ by a neural network's output is the whole of Gaussian-policy deep RL.
:::
:::

:::summary
- **Policy-gradient methods** optimise a parameterised policy $\pi_\theta$ directly; they represent stochastic optimal policies (the short corridor's $p = 2 - \sqrt2$) and continuous actions naturally.
- The **policy gradient theorem**: $\nabla J = \mathbb E[\sum_t G_t\nabla\ln\pi_\theta(A_t\mid S_t)]$; the log-derivative trick removes the dynamics, and causality lets each action use only its reward-to-go.
- **REINFORCE** samples this gradient from whole episodes; a state-dependent **baseline** leaves it unbiased and can cut its variance several-fold.
- **Actor-critic** methods use a learnt critic's TD error as an advantage estimate; **GAE** interpolates between TD ($\lambda = 0$) and Monte Carlo ($\lambda = 1$) advantages.
- **Trust-region** methods keep each update small in policy space: TRPO bounds the KL divergence, and **PPO** clips the importance ratio so that many epochs on one batch are safe.
- Policy-gradient training is noisy: get the sign right, detach advantages, normalise them per batch, and monitor entropy and KL between successive policies.
:::
