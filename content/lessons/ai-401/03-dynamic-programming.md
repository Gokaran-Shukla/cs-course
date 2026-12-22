---
title: "Dynamic programming"
minutes: 105
objectives:
  - "Evaluate a policy by iterating the Bellman expectation operator, synchronously or in place"
  - "Prove that the Bellman operators are gamma-contractions and use this to bound errors and stopping times"
  - "State and prove the policy improvement theorem, and implement policy iteration"
  - "Implement value iteration with a sound stopping rule and extract a near-optimal greedy policy"
  - "Explain generalised policy iteration and why dynamic programming does not scale to large state spaces"
---

The last lesson ended with a problem: to find the best route for the robot on the slippery bay by brute force, you would have
to evaluate $4^{15}$, about a billion, policies. Yet the answer can be found in a fraction of a second, by an idea Richard
Bellman named **dynamic programming** in the 1950s: solve a big problem by repeatedly combining solutions of smaller
overlapping ones, here the values of neighbouring states. Dynamic programming (DP) needs a complete model of the MDP, which is
rare in practice. But every learning algorithm later in this module is an approximation of one of the DP algorithms in this
lesson, run on samples instead of the model. Understand these three loops (policy evaluation, policy iteration and value
iteration) and you understand the skeleton of reinforcement learning.

## Policy evaluation by iteration

Lesson 2 evaluated a policy with one linear solve, costing $O(S^3)$. There is a cheaper way per step. Define the **Bellman
expectation operator** $T_\pi$, which maps any value vector $\mathbf v$ to

$$
(T_\pi\mathbf v)(s) = \sum_a\pi(a\mid s)\Big[r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)\,v(s')\Big],
\qquad\text{or}\qquad T_\pi\mathbf v = \mathbf r_\pi + \gamma P_\pi\mathbf v.
$$

The true value $\mathbf v_\pi$ is its **fixed point**: $T_\pi\mathbf v_\pi = \mathbf v_\pi$. **Iterative policy evaluation**
starts from any $\mathbf v_0$ (zeros, say) and applies the operator repeatedly, $\mathbf v_{k+1} = T_\pi\mathbf v_k$. Each
application is a **sweep** that performs one **backup** per state: replace a state's value by the expected one-step reward plus
the discounted value of its successors. A sweep costs $O(S^2A)$ with dense arrays, and much less when each state has few
successors.

Sutton and Barto's classic example is a $4 \times 4$ grid whose top-left and bottom-right corners are terminal. Every move costs 1,
moves off the grid leave you in place, $\gamma = 1$, and the policy moves in each of the four directions with probability $1/4$.

```python run
import numpy as np

N = 4
S, A = N * N, 4
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]
P, R = np.zeros((S, A, S)), np.full((S, A), -1.0)
for s in range(S):
    if s in (0, S - 1):
        P[s, :, s], R[s] = 1.0, 0.0           # terminal, absorbing
        continue
    r, c = divmod(s, N)
    for a, (dr, dc) in enumerate(MOVES):
        nr, nc = min(max(r + dr, 0), N - 1), min(max(c + dc, 0), N - 1)
        P[s, a, nr * N + nc] = 1.0

pi = np.full((S, A), 0.25)                    # equiprobable random policy
v = np.zeros(S)
for k in range(1, 10_000):
    v_new = (pi * (R + P @ v)).sum(axis=1)    # one synchronous sweep: v <- T_pi v
    if k in (1, 2, 3):
        print(f"after sweep {k}:\n{v_new.reshape(N, N).round(1)}")
    if np.max(np.abs(v_new - v)) < 1e-6:
        break
    v = v_new
print(f"converged after {k} sweeps:\n{v_new.reshape(N, N).round(1)}")

arrows = np.array(list("^>v<"))
greedy = (R + P @ v).argmax(axis=1)
grid = arrows[greedy].reshape(N, N); grid[0, 0] = grid[-1, -1] = "T"
print("greedy policy with respect to v_random:\n" + "\n".join(" ".join(row) for row in grid))
```

The values say how many steps a random walker takes, on average, to stumble into a corner: 14 from cells next to a terminal,
22 from the far corners. Look at the last printout: acting greedily with respect to the values of a *random* policy already gives
a sensible shortest-path policy. That is the first hint of policy improvement, below.

:::example One sweep by hand
**Problem.** A corridor has states 1, 2, 3 and a terminal state 4 on the right. The policy moves right with probability 0.5 and
left with probability 0.5 (moving left from state 1 stays in state 1). Each move costs 1 and $\gamma = 1$. Starting from
$\mathbf v_0 = 0$, compute $\mathbf v_1$ and $\mathbf v_2$.

**Plan.** Apply $v_{k+1}(s) = -1 + 0.5\,v_k(\text{right}(s)) + 0.5\,v_k(\text{left}(s))$, with $v(4) = 0$ always.

**Solution.**

1. Sweep 1: every successor has $v_0 = 0$, so $v_1 = (-1, -1, -1)$.
2. Sweep 2, state 1: $-1 + 0.5\,v_1(2) + 0.5\,v_1(1) = -1 - 0.5 - 0.5 = -2$.
3. State 2: $-1 + 0.5\,v_1(3) + 0.5\,v_1(1) = -2$.
4. State 3: $-1 + 0.5\,v_1(4) + 0.5\,v_1(2) = -1 + 0 - 0.5 = -1.5$.

**Check.** $\mathbf v_2 = (-2, -2, -1.5)$. State 3, next to the exit, is already less negative: information about the terminal
state propagates backwards one step per sweep. The exact values, from solving the three linear equations, are $(-12, -10, -6)$,
which the iteration approaches over many sweeps.
:::

**In-place** (or **Gauss-Seidel**) evaluation uses each new value as soon as it is computed, within the same sweep, instead of
keeping two arrays. It also converges, usually faster, and the order in which states are swept then matters: sweeping from the
exit backwards would propagate the terminal value through the whole corridor in one sweep.

## Why it converges: contraction

Measure the distance between two value vectors by the largest difference, the **max-norm** $\|\mathbf u - \mathbf v\|_\infty =
\max_s|u(s) - v(s)|$. Then

$$
\|T_\pi\mathbf u - T_\pi\mathbf v\|_\infty = \gamma\,\|P_\pi(\mathbf u - \mathbf v)\|_\infty \le \gamma\,\|\mathbf u - \mathbf v\|_\infty,
$$

because each row of $P_\pi$ averages the entries of $\mathbf u - \mathbf v$, and an average is never larger in absolute value
than the largest entry. An operator that shrinks all distances by a factor $\gamma < 1$ is a **contraction**. Banach's
**fixed-point theorem** then says three things at once: it has exactly one fixed point; iterating it from *any* start converges
to that point; and the error shrinks geometrically,

$$
\|\mathbf v_k - \mathbf v_\pi\|_\infty \le \gamma^k\,\|\mathbf v_0 - \mathbf v_\pi\|_\infty.
$$

To cut the error by a factor $10^{-6}$ with $\gamma = 0.99$ takes $k = \ln 10^{-6}/\ln 0.99 \approx 1375$ sweeps. In general
$k \approx \ln(1/\varepsilon)/(1 - \gamma)$: long horizons are slow. (With $\gamma = 1$, as in the grid above, convergence comes
instead from the policy reaching a terminal state with probability 1, a "proper" policy.)

The **Bellman optimality operator**

$$
(T\mathbf v)(s) = \max_a\Big[r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)\,v(s')\Big]
$$

is a $\gamma$-contraction too. The key fact is that maxima cannot separate further than their arguments:
$|\max_a f(a) - \max_a g(a)| \le \max_a|f(a) - g(a)|$. (If the left maximum is attained at $a^*$, then
$\max f - \max g \le f(a^*) - g(a^*)$, and symmetrically.) Applying it state by state,

$$
|(T\mathbf u)(s) - (T\mathbf v)(s)| \le \max_a\gamma\Big|\sum_{s'}P(s'\mid s, a)(u(s') - v(s'))\Big| \le \gamma\|\mathbf u - \mathbf v\|_\infty.
$$

So $v_*$ is the unique fixed point of $T$, and iterating $T$ finds it. Let us check the contraction numerically on a random MDP:

```python run
import numpy as np

rng = np.random.default_rng(0)
S, A, gamma = 30, 4, 0.9
P = rng.random((S, A, S)); P /= P.sum(axis=2, keepdims=True)
R = rng.normal(size=(S, A))
T = lambda v: (R + gamma * P @ v).max(axis=1)        # Bellman optimality operator

ratios = []
for _ in range(1000):
    u, v = rng.normal(0, 10, S), rng.normal(0, 10, S)
    ratios.append(np.abs(T(u) - T(v)).max() / np.abs(u - v).max())
print(f"largest observed ||Tu - Tv|| / ||u - v|| over 1000 random pairs: {max(ratios):.4f}  (gamma = {gamma})")
```

## Policy improvement and policy iteration

Suppose you have evaluated $\pi$ and know $q_\pi$. In some state $s$, consider taking a different action $a$ once and then
following $\pi$. If $q_\pi(s, a) > v_\pi(s)$, deviating once is better than following $\pi$. Is it better to deviate *every*
time you reach $s$? The **policy improvement theorem** says yes, and more.

:::theorem Policy improvement
Let $\pi$ and $\pi'$ be deterministic policies with $q_\pi(s, \pi'(s)) \ge v_\pi(s)$ for every state $s$. Then
$v_{\pi'}(s) \ge v_\pi(s)$ for every state. If the first inequality is strict in some state, the second is strict there too.
:::

:::proof
Start from the hypothesis and keep expanding $q_\pi$ with one step of $\pi'$:

$$
\begin{aligned}
v_\pi(s) &\le q_\pi(s, \pi'(s)) = \mathbb{E}\big[R_{t+1} + \gamma v_\pi(S_{t+1}) \mid S_t = s, A_t = \pi'(s)\big]\\
&\le \mathbb{E}_{\pi'}\big[R_{t+1} + \gamma q_\pi(S_{t+1}, \pi'(S_{t+1})) \mid S_t = s\big]\\
&= \mathbb{E}_{\pi'}\big[R_{t+1} + \gamma R_{t+2} + \gamma^2 v_\pi(S_{t+2}) \mid S_t = s\big]\\
&\le \dots \le \mathbb{E}_{\pi'}\big[R_{t+1} + \gamma R_{t+2} + \gamma^2R_{t+3} + \dots \mid S_t = s\big] = v_{\pi'}(s).
\end{aligned}
$$

Each step applies the hypothesis in the next state reached under $\pi'$; the remainder $\gamma^k v_\pi(S_{t+k})$ vanishes as
$k\to\infty$ because values are bounded and $\gamma < 1$.
:::

The **greedy** policy $\pi'(s) = \arg\max_a q_\pi(s, a)$ satisfies the hypothesis automatically, since
$\max_a q_\pi(s, a) \ge \sum_a\pi(a\mid s)q_\pi(s, a) = v_\pi(s)$. So "act greedily with respect to your current values" never
makes anything worse. When does it stop improving? When the greedy policy is $\pi$ itself, $v_\pi(s) = \max_a q_\pi(s, a)$ for
every $s$: that is the Bellman optimality equation, so $\pi$ is optimal.

**Policy iteration** (Howard, 1960) alternates the two steps until the policy stops changing:

```text
pi <- any deterministic policy
repeat:
    v <- v_pi                                 (policy evaluation: linear solve or iteration)
    pi' <- greedy(q_pi),  q_pi = r + gamma P v    (policy improvement)
    if pi' == pi: return pi, v                (optimal)
    pi <- pi'
```

Each iteration strictly improves the policy until it is optimal, and there are finitely many deterministic policies, so policy
iteration terminates. In practice it takes remarkably few iterations, often under ten even for thousands of states. (Break ties
consistently, for example in favour of the current action, or the loop can cycle between equally good policies.) Here it is on
the slippery bay from lesson 2, now letting the algorithm choose the route.

```python run
import numpy as np

ROWS, COLS, SLIP, GAMMA = 3, 5, 0.1, 0.99
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]
START, GOAL, CLIFF = (2, 0), (2, 4), {(2, 1), (2, 2), (2, 3)}
S, A = ROWS * COLS, 4
P, R = np.zeros((S, A, S)), np.zeros((S, A))
for r in range(ROWS):
    for c in range(COLS):
        s = r * COLS + c
        if (r, c) in CLIFF or (r, c) == GOAL:
            P[s, :, s] = 1.0
            continue
        for a in range(A):
            for b, prob in [(a, 1 - SLIP), ((a + 1) % 4, SLIP / 2), ((a + 3) % 4, SLIP / 2)]:
                nr = min(max(r + MOVES[b][0], 0), ROWS - 1)
                nc = min(max(c + MOVES[b][1], 0), COLS - 1)
                P[s, a, nr * COLS + nc] += prob
                R[s, a] += prob * (-100.0 if (nr, nc) in CLIFF else -1.0)

def evaluate(policy):
    idx = np.arange(S)
    return np.linalg.solve(np.eye(S) - GAMMA * P[idx, policy], R[idx, policy])

policy = np.full(S, 1)                                # start: always move right (into the cliff!)
for it in range(1, 100):
    v = evaluate(policy)
    q = R + GAMMA * P @ v
    new = q.argmax(axis=1)
    keep = np.isclose(q[np.arange(S), policy], q.max(axis=1))
    new[keep] = policy[keep]                          # tie-break in favour of the current action
    changed = int((new != policy).sum())
    print(f"iteration {it}: v(start) = {v[START[0] * COLS + START[1]]:9.3f}   actions changed: {changed}")
    if changed == 0:
        break
    policy = new

grid = np.array(list("^>v<"))[policy].reshape(ROWS, COLS)
for (r, c) in CLIFF: grid[r, c] = "#"
grid[GOAL] = "G"
print("\n".join(" ".join(row) for row in grid))
```

Starting from a policy that walks straight into the drop, policy iteration finds the safe top-row route in four
iterations, and the values jump towards the optimum in the first two. It reproduces lesson 2's conclusion without being told
which routes to compare. Read the policy cell by cell: in the middle row every cell steps *up*, away from the edge, even the
cell at $(1, 3)$ diagonally next to the goal; only the right-hand column walks down, because there a sideways slip either bumps
the wall or moves away from the drop. Optimal policies often encode reasoning like this that you would not think to write down.

## Value iteration

Policy iteration evaluates each policy fully before improving it. That is wasteful early on, when the policy is about to change
anyway. **Value iteration** goes to the other extreme: do a single backup per state and improve immediately, which amounts to
iterating the optimality operator,

$$
v_{k+1}(s) = \max_a\Big[r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)\,v_k(s')\Big].
$$

By the contraction argument, $\mathbf v_k \to \mathbf v_*$ from any start. But when should you stop, and how good is the greedy
policy you then read off? Two bounds answer this.

1. **Distance to $v_*$ from the last change.** By the triangle inequality and contraction,
   $\|\mathbf v_{k+1} - \mathbf v_*\| \le \gamma\|\mathbf v_k - \mathbf v_*\| \le \gamma\big(\|\mathbf v_k - \mathbf v_{k+1}\| + \|\mathbf v_{k+1} - \mathbf v_*\|\big)$, so
   $$
   \|\mathbf v_{k+1} - \mathbf v_*\|_\infty \le \frac{\gamma}{1 - \gamma}\,\|\mathbf v_{k+1} - \mathbf v_k\|_\infty.
   $$
   You can measure the right-hand side, so you know how far you are from the answer you cannot see.
2. **Loss of the greedy policy.** If $\|\mathbf v - \mathbf v_*\|_\infty \le \delta$ and $\pi$ is greedy with respect to
   $\mathbf v$, then $\|\mathbf v_\pi - \mathbf v_*\|_\infty \le 2\gamma\delta/(1 - \gamma)$ (Singh and Yee, 1994). Greedy policies
   are often optimal long before the values converge, as the random-walk grid showed.

Note the factor $\gamma/(1 - \gamma)$: with $\gamma = 0.99$ a change of $10^{-4}$ per sweep still allows an error of $10^{-2}$.
A stopping rule of "changes smaller than $\theta$" must choose $\theta$ with the horizon in mind.

```python run
import numpy as np

rng = np.random.default_rng(1)
S, A = 50, 4
P = rng.random((S, A, S)) ** 4; P /= P.sum(axis=2, keepdims=True)   # a random continuing MDP
R = rng.normal(size=(S, A))

def value_iteration(gamma, theta):
    v = np.zeros(S)
    for k in range(1, 1_000_000):
        v_new = (R + gamma * P @ v).max(axis=1)
        diff = np.abs(v_new - v).max()
        v = v_new
        if diff < theta:
            return v, k, diff

for gamma in (0.9, 0.99, 0.999):
    v_star, _, _ = value_iteration(gamma, 1e-9)       # a very tight run as the reference v*
    v, k, diff = value_iteration(gamma, 1e-3)
    bound = gamma / (1 - gamma) * diff
    pi = (R + gamma * P @ v).argmax(axis=1)
    v_pi = np.linalg.solve(np.eye(S) - gamma * P[np.arange(S), pi], R[np.arange(S), pi])
    print(f"gamma = {gamma}: {k:5d} sweeps; true error {np.abs(v - v_star).max():.2e} <= bound {bound:.2e}; "
          f"greedy policy loss {np.abs(v_pi - v_star).max():.1e}")
```

On this continuing random MDP the sweep counts grow like $1/(1 - \gamma)$, tenfold for each extra 9. The bound always holds,
and here it is almost tight: the error really is $\gamma/(1-\gamma)$ times the last change, so with $\gamma = 0.999$ a change of
$10^{-3}$ still leaves an error near 1. Yet the greedy policy is already exactly optimal in every case (its loss is at the level
of rounding). On an episodic task where every sensible policy ends quickly, such as the bay above, convergence is much faster
than $1/(1-\gamma)$ suggests, because the effective contraction factor is $\gamma$ times the probability of *not* yet having
terminated.

:::example The gambler's problem
**Problem.** (Sutton and Barto, Example 4.3.) A gambler with capital $s \in \{1, \dots, 99\}$ stakes a whole number
$1 \le a \le \min(s, 100 - s)$ on a coin flip that comes up heads with probability $p_h = 0.4$. Heads wins the stake, tails loses
it. Reaching 100 pays reward 1; reaching 0 ends the game with 0. With $\gamma = 1$, find the probability of reaching 100 from each
capital under optimal play, and an optimal policy.

**Plan.** The value $v(s)$ is the probability of winning. Run in-place value iteration with
$v(s) \leftarrow \max_a\,[p_h\,v(s + a) + (1 - p_h)\,v(s - a)]$, $v(0) = 0$, $v(100) = 1$, until the largest change is tiny,
then read off a greedy stake.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

def gambler(p_h, goal=100, tol=1e-12):
    v = np.zeros(goal + 1); v[goal] = 1.0
    sweeps = 0
    while True:
        delta = 0.0
        for s in range(1, goal):                               # in-place sweep
            stakes = np.arange(1, min(s, goal - s) + 1)
            best = np.max(p_h * v[s + stakes] + (1 - p_h) * v[s - stakes])
            delta, v[s] = max(delta, abs(best - v[s])), best
        sweeps += 1
        if delta < tol:
            break
    policy = np.zeros(goal + 1, dtype=int)
    for s in range(1, goal):
        stakes = np.arange(1, min(s, goal - s) + 1)
        q = p_h * v[s + stakes] + (1 - p_h) * v[s - stakes]
        policy[s] = stakes[np.argmax(np.round(q, 9))]          # smallest stake among near-ties
    return v, policy, sweeps

v, policy, sweeps = gambler(0.4)
print(f"{sweeps} sweeps; v(25) = {v[25]:.4f}, v(50) = {v[50]:.4f}, v(75) = {v[75]:.4f}")
print("stakes at capital 1..30:", policy[1:31])
fig, ax = plt.subplots(1, 2, figsize=(10, 3.2))
ax[0].plot(v); ax[0].set_xlabel("capital"); ax[0].set_ylabel("probability of winning")
ax[1].bar(range(101), policy); ax[1].set_xlabel("capital"); ax[1].set_ylabel("stake")
plt.tight_layout(); plt.show()
```

1. Value iteration converges in a couple of dozen sweeps.
2. $v(50) = 0.4$: staking everything on one flip is optimal, and so is $v(25) = 0.4 \times 0.4 = 0.16$ (stake 25 to reach 50, then all).
3. The policy is a strange saw-tooth: at capitals that are not "round", it bets just enough to reach the next round number
   (25, 50 or 75).

**Check.** For an unfair coin, **bold play**, staking as much as is useful, is known to be optimal (Dubins and Savage, 1965), and
the values match bold play exactly: from 75, stake 25, then $v(75) = 0.4 \cdot 1 + 0.6\,v(50) = 0.64$. Optimal policies need
not be unique: many capitals have several stakes with the same value, which is why the code rounds before taking the argmax.
:::

## Generalised policy iteration and the limits of DP

Policy iteration and value iteration are two ends of a spectrum. **Modified policy iteration** does $m$ evaluation sweeps
between improvements ($m = 1$ is value iteration, $m = \infty$ is policy iteration), and **asynchronous DP** backs up states
in any order, one at a time, as long as no state is starved for ever. All are instances of **generalised policy iteration**
(GPI): two processes, evaluation (make $v$ consistent with $\pi$) and improvement (make $\pi$ greedy with respect to $v$),
interleaved at any granularity. They pull in different directions, since improving the policy makes the values out of date and
evaluating it makes the policy no longer greedy, yet together they converge to the one point where both are satisfied: the
Bellman optimality equation.

```text
          evaluation:  v -> v_pi
       ---------------------------->
   pi, v                               pi*, v*
       <----------------------------
          improvement: pi -> greedy(v)
```

Almost every RL method is GPI. Monte Carlo control and SARSA (lesson 4) estimate $q_\pi$ from samples and act $\varepsilon$-greedily;
Q-learning is sample-based value iteration; actor-critic methods (lesson 6) keep an explicit policy (the actor) and a value
estimate (the critic). The difference is that they replace the expectation $\sum_{s'}P(s'\mid s, a)(\cdot)$ by samples.

Why not just use DP? Two reasons. First, it needs the model $P$ and $r$, which you rarely have. Second, the **curse of
dimensionality** (Bellman's own phrase): the number of states grows exponentially with the number of state variables. A robot
arm with 7 joints, each discretised into 100 angles and 100 velocities, has $10^{28}$ states; backgammon has about $10^{20}$
positions. Even a single sweep is impossible. Learning from samples (lesson 4) removes the need for the model, and function
approximation (lesson 5) removes the need to visit every state.

:::aside DP as a linear program, and how fast it really is
$v_*$ is also the solution of a **linear program**: minimise $\sum_s v(s)$ subject to
$v(s) \ge r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)v(s')$ for all $s, a$. (Any feasible $v$ is an upper bound on $v_*$ in every state,
and $v_*$ itself is feasible.) So MDPs are solvable in polynomial time. Policy iteration's iteration count was long an open
question: Ye (2011) proved that for a fixed discount it is strongly polynomial, at most $O\big(\frac{SA}{1-\gamma}\log\frac{S}{1-\gamma}\big)$
iterations, while value iteration's sweep count genuinely grows like $1/(1 - \gamma)$. You can check the LP on the machine MDP of lesson 2:

```python run
import numpy as np
from scipy.optimize import linprog

gamma = 0.9
P = np.zeros((2, 2, 2)); R = np.zeros((2, 2))
P[0, 0], R[0, 0] = [0.8, 0.2], 2.0         # H, run
P[0, 1], R[0, 1] = [0.99, 0.01], 1.0       # H, service
P[1, 0] = P[1, 1] = [1.0, 0.0]; R[1] = -1  # B, repair
# constraints  r(s,a) + gamma P v - v(s) <= 0   written as  A_ub v <= b_ub
A_ub, b_ub = [], []
for s in range(2):
    for a in range(2):
        row = gamma * P[s, a].copy(); row[s] -= 1
        A_ub.append(row); b_ub.append(-R[s, a])
res = linprog(c=np.ones(2), A_ub=A_ub, b_ub=b_ub, bounds=[(None, None)] * 2)
print("v* from the linear program:", res.x.round(4))
```

The answer equals the values of "run when healthy" found in lesson 2, confirming that this policy is optimal.
:::

:::warning Common mistakes
1. **Stopping value iteration too early with a long horizon.** A change of $\theta$ per sweep can mean an error of
   $\gamma\theta/(1 - \gamma)$. Scale $\theta$ with $1 - \gamma$, or check the greedy policy instead of the values.
2. **Updating in place by accident.** `v[s] = ...` inside a sweep is Gauss-Seidel; computing a whole new vector is Jacobi. Both
   converge, but mixing them up makes your results differ from a reference implementation and your sweep counts meaningless.
3. **Policy iteration that never stops.** With ties, `argmax` can flip between equally good actions for ever. Keep the current
   action unless another is strictly better.
4. **Forgetting that terminal states must stay at their fixed value.** If a terminal state's row is not absorbing with zero
   reward, value iteration will happily "improve" it.
5. **Using $\gamma = 1$ when some policy never terminates.** Policy evaluation then diverges for that policy (for example, the
   initial "always right into the wall" policy in a maze), and policy iteration can fail. Start from a proper policy or use $\gamma < 1$.
6. **Reading too much into the values when the policy is what matters.** Values converge slowly, but the greedy policy is often
   optimal early. Measure policy changes as well as value changes.
:::

:::quiz Quick check
- q: "With gamma = 0.9, how many sweeps of iterative policy evaluation guarantee that an initial max-norm error of 100 falls below 0.01?"
  options: ["About 88", "About 10", "About 44", "About 1000"]
  answer: A
  solution: |
    1. The error after $k$ sweeps is at most $0.9^k \times 100$. We need $0.9^k \le 10^{-4}$.
    2. $k \ge \ln(10^{-4})/\ln 0.9 = 9.21/0.105 \approx 87.4$, so 88 sweeps: **A**.
    3. B ignores the factor of $10^4$ needed; C halves it; D would be the order of magnitude for $\gamma = 0.99$.
- q: "Which property makes the Bellman optimality operator a gamma-contraction despite the max?"
  options: ["The difference of two maxima is at most the maximum of the differences", "The max of a sum is the sum of the maxes", "The max operator is linear", "Transition matrices are symmetric"]
  answer: A
  solution: |
    1. The proof uses $|\max_a f(a) - \max_a g(a)| \le \max_a|f(a) - g(a)|$, which lets the max be removed at the cost of an inequality: **A**.
    2. B is false in general. C is false: max is not linear (that is why the optimality equation is nonlinear). D is false and unnecessary; only row-stochasticity is used.
- q: "Which statements about policy iteration are true? Select all that apply."
  type: multi
  options: ["Each improvement step produces a policy at least as good as the previous one in every state", "It terminates in a finite number of iterations for a finite MDP", "It needs only samples from the environment, not a model", "When the greedy policy equals the current policy, that policy satisfies the Bellman optimality equation"]
  answer: [A, B, D]
  solution: |
    1. A is the policy improvement theorem. True.
    2. B: each iteration strictly improves until optimal and there are finitely many deterministic policies. True.
    3. C is false: evaluation and the greedy step both use $P$ and $r$. Sample-based versions are lesson 4.
    4. D: $v_\pi(s) = \max_a q_\pi(s, a)$ for all $s$ is exactly the optimality equation. True.
- q: "Value iteration with gamma = 0.99 changes no value by more than 0.001 in its last sweep. What can you conclude about the distance to v* in max-norm?"
  options: ["At most 0.099", "At most 0.001", "At most 0.00099", "Nothing at all"]
  answer: A
  solution: |
    1. The bound is $\|v_{k+1} - v_*\| \le \frac{\gamma}{1-\gamma}\|v_{k+1} - v_k\| = 99 \times 0.001 = 0.099$: **A**.
    2. B and C assume the last change measures the error directly, which underestimates it by the factor $\gamma/(1 - \gamma)$. D is too pessimistic: the contraction gives a guarantee.
:::

## Exercises

:::exercise [easy] One Bellman optimality backup
Write `backup(P, R, v, gamma)` that returns `(q, v_new, greedy)`: the array $q(s, a) = r(s, a) + \gamma\sum_{s'}P(s'\mid s, a)v(s')$,
the vector $\max_a q(s, a)$, and the greedy action per state (lowest index among ties).

```python starter
import numpy as np

def backup(P, R, v, gamma):
    pass
```

```python tests
import numpy as np
P = np.zeros((2, 2, 2)); R = np.array([[1.0, 0.0], [0.0, 2.0]])
P[0, 0] = [1, 0]; P[0, 1] = [0, 1]; P[1, 0] = [1, 0]; P[1, 1] = [0, 1]
q, v_new, g = backup(P, R, np.array([10.0, 0.0]), 0.5)
assert np.allclose(q, [[6, 0], [5, 2]])
assert np.allclose(v_new, [6, 5]) and list(g) == [0, 0]
q, v_new, g = backup(P, R, np.zeros(2), 0.9)
assert list(g) == [0, 1] and np.allclose(v_new, [1, 2])
```

:::solution
```python
import numpy as np

def backup(P, R, v, gamma):
    q = R + gamma * P @ v
    return q, q.max(axis=1), q.argmax(axis=1)
```
`P @ v` contracts the next-state axis, so `q` has shape `(S, A)`. `argmax` returns the first maximiser, which is the lowest index
among ties. This one line is the whole inner loop of value iteration; Q-learning (lesson 4) replaces `P @ v` by a single sampled
next state.
:::
:::

:::exercise [easy] How many sweeps?
Write `sweeps_needed(gamma, initial_error, target)` returning the smallest integer $k \ge 0$ with
$\gamma^k \cdot \text{initial\_error} \le \text{target}$, the contraction guarantee for iterative evaluation.

```python starter
import math

def sweeps_needed(gamma, initial_error, target):
    pass
```

```python tests
assert sweeps_needed(0.9, 100, 0.01) == 88
assert sweeps_needed(0.5, 1, 1) == 0, "already good enough"
assert sweeps_needed(0.5, 8, 1) == 3
assert sweeps_needed(0.99, 1, 1e-6) == 1375
k = sweeps_needed(0.999, 1, 1e-6)
assert 13800 < k < 13820, "roughly ten times the gamma = 0.99 count"
```

:::solution
```python
import math

def sweeps_needed(gamma, initial_error, target):
    if initial_error <= target:
        return 0
    k = math.ceil(math.log(target / initial_error) / math.log(gamma))
    while gamma**k * initial_error > target:      # guard against rounding
        k += 1
    return k
```
Solving $\gamma^k e_0 \le \varepsilon$ gives $k \ge \ln(\varepsilon/e_0)/\ln\gamma$ (both logarithms are negative). Since
$\ln\gamma \approx -(1 - \gamma)$ for $\gamma$ near 1, the count is about $\ln(e_0/\varepsilon)/(1 - \gamma)$: ten times longer
horizons need ten times more sweeps.
:::
:::

:::exercise [medium] Iterative policy evaluation
Write `iterative_evaluation(P, R, pi, gamma, theta, in_place=False)` that evaluates the stochastic policy `pi` (shape `(S, A)`)
by repeated sweeps from $\mathbf v_0 = 0$, stopping when a sweep changes no value by more than `theta`. With `in_place=True`,
update states one by one in index order, using new values immediately. Return `(v, sweeps)`.

```python starter
import numpy as np

def iterative_evaluation(P, R, pi, gamma, theta, in_place=False):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
P = rng.random((8, 3, 8)); P /= P.sum(axis=2, keepdims=True)
R = rng.normal(size=(8, 3)); pi = rng.random((8, 3)); pi /= pi.sum(axis=1, keepdims=True)
exact = np.linalg.solve(np.eye(8) - 0.9 * np.einsum("sa,sat->st", pi, P), (pi * R).sum(1))
v, k = iterative_evaluation(P, R, pi, 0.9, 1e-10)
assert np.allclose(v, exact, atol=1e-8)
v2, k2 = iterative_evaluation(P, R, pi, 0.9, 1e-10, in_place=True)
assert np.allclose(v2, exact, atol=1e-8)
assert k2 <= k, "in-place sweeps should not need more sweeps here"
# corridor from the worked example: states 0,1,2 then terminal 3; left/right with probability 1/2.
P = np.zeros((4, 2, 4)); R = np.full((4, 2), -1.0)
for s in range(3):
    P[s, 0, max(s - 1, 0)] = 1; P[s, 1, s + 1] = 1
P[3, :, 3] = 1; R[3] = 0
v, _ = iterative_evaluation(P, R, np.full((4, 2), 0.5), 1.0, 1e-10)
assert np.allclose(v[:3], [-12, -10, -6], atol=1e-6)
```

:::hint
Synchronous: `v_new = (pi * (R + gamma * P @ v)).sum(axis=1)`. In place: loop `for s in range(S)` and set
`v[s] = pi[s] @ (R[s] + gamma * P[s] @ v)`, tracking the largest change.
:::

:::solution
```python
import numpy as np

def iterative_evaluation(P, R, pi, gamma, theta, in_place=False):
    S = P.shape[0]
    v = np.zeros(S)
    sweeps = 0
    while True:
        sweeps += 1
        if in_place:
            delta = 0.0
            for s in range(S):
                new = pi[s] @ (R[s] + gamma * P[s] @ v)
                delta = max(delta, abs(new - v[s]))
                v[s] = new
        else:
            v_new = (pi * (R + gamma * P @ v)).sum(axis=1)
            delta = np.abs(v_new - v).max()
            v = v_new
        if delta < theta:
            return v, sweeps
```
Both versions converge to the unique fixed point of $T_\pi$; the in-place version propagates information within a sweep and
typically needs fewer sweeps. The corridor test uses $\gamma = 1$, which converges because the random policy reaches the terminal
state with probability 1; the exact values $(-12, -10, -6)$ come from solving $v_1 = -1 + \tfrac12 v_1 + \tfrac12 v_2$,
$v_2 = -1 + \tfrac12 v_1 + \tfrac12 v_3$, $v_3 = -1 + \tfrac12 v_2$.
:::
:::

:::exercise [medium] Value iteration with a guarantee
Write `value_iteration(P, R, gamma, eps)` that runs synchronous value iteration from zeros and stops as soon as the bound
$\frac{\gamma}{1-\gamma}\|\mathbf v_{k+1} - \mathbf v_k\|_\infty$ is below `eps`. Return `(v, policy, sweeps)` with the greedy
policy with respect to the final `v`.

```python starter
import numpy as np

def value_iteration(P, R, gamma, eps):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
P = rng.random((10, 3, 10)) ** 4; P /= P.sum(axis=2, keepdims=True)
R = rng.normal(size=(10, 3))
v, pol, k = value_iteration(P, R, 0.95, 1e-6)
q = R + 0.95 * P @ v
assert np.abs(q.max(axis=1) - v).max() < 1e-6, "v must nearly satisfy the optimality equation"
v_pi = np.linalg.solve(np.eye(10) - 0.95 * P[np.arange(10), pol], R[np.arange(10), pol])
assert np.abs(v_pi - v).max() < 1e-5, "the greedy policy should be optimal"
v2, _, k2 = value_iteration(P, R, 0.95, 1e-2)
assert k2 < k and np.abs(v2 - v).max() <= 1e-2 + 1e-6, "the bound must hold"
```

:::hint
Loop: compute `v_new = (R + gamma * P @ v).max(axis=1)`, then `diff = max |v_new - v|`, set `v = v_new`, and stop when
`gamma / (1 - gamma) * diff < eps`.
:::

:::solution
```python
import numpy as np

def value_iteration(P, R, gamma, eps):
    v = np.zeros(P.shape[0])
    sweeps = 0
    while True:
        sweeps += 1
        v_new = (R + gamma * P @ v).max(axis=1)
        diff = np.abs(v_new - v).max()
        v = v_new
        if gamma / (1 - gamma) * diff < eps:
            break
    policy = (R + gamma * P @ v).argmax(axis=1)
    return v, policy, sweeps
```
The stopping rule uses the bound $\|\mathbf v_{k+1} - \mathbf v_*\| \le \frac{\gamma}{1-\gamma}\|\mathbf v_{k+1} - \mathbf v_k\|$, so
the returned values are within `eps` of $v_*$ in every state; the last test checks this against a tighter run. Without the factor
$\gamma/(1 - \gamma) = 19$ the rule would stop 19 times too early.
:::
:::

:::exercise [hard] Policy iteration
Write `policy_iteration(P, R, gamma)` that starts from the policy choosing action 0 everywhere, evaluates each policy exactly by a
linear solve, improves greedily (keeping the current action unless another is better by more than `1e-12`), and stops when the
policy is stable. Return `(policy, v, iterations)`. The tests compare it with value iteration and check that the value of the
start state never decreases.

```python starter
import numpy as np

def policy_iteration(P, R, gamma):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
for trial in range(3):
    S, A = 25, 4
    P = rng.random((S, A, S)) ** 6; P /= P.sum(axis=2, keepdims=True)
    R = rng.normal(size=(S, A))
    pol, v, it = policy_iteration(P, R, 0.97)
    w = np.zeros(S)
    for _ in range(3000):
        w = (R + 0.97 * P @ w).max(axis=1)
    assert np.allclose(v, w, atol=1e-6), "policy iteration must reach v*"
    assert it < 15, f"policy iteration should need few iterations, took {it}"
    q = R + 0.97 * P @ v
    assert np.all(q[np.arange(S), pol] >= q.max(axis=1) - 1e-9)
```

:::hint
Evaluate with `np.linalg.solve(np.eye(S) - gamma * P[idx, pol], R[idx, pol])` where `idx = np.arange(S)`. For the improvement,
compute `q`, then `new = q.argmax(axis=1)`, and wherever `q[idx, pol] >= q.max(axis=1) - 1e-12` keep the old action.
:::

:::solution
```python
import numpy as np

def policy_iteration(P, R, gamma):
    S, A = R.shape
    idx = np.arange(S)
    pol = np.zeros(S, dtype=int)
    iterations = 0
    while True:
        iterations += 1
        v = np.linalg.solve(np.eye(S) - gamma * P[idx, pol], R[idx, pol])
        q = R + gamma * P @ v
        new = q.argmax(axis=1)
        keep = q[idx, pol] >= q.max(axis=1) - 1e-12
        new[keep] = pol[keep]
        if np.array_equal(new, pol):
            return pol, v, iterations
        pol = new
```
Each iteration is one exact evaluation ($O(S^3)$) and one greedy step ($O(S^2A)$). By the policy improvement theorem the values
increase monotonically, and the loop stops exactly when the Bellman optimality equation holds. The tie-breaking rule prevents
cycling among equally good policies. Typical iteration counts are tiny compared with value iteration's sweep counts at
$\gamma = 0.97$ (hundreds): each policy-iteration step does far more work, but jumps straight to the next policy's exact values.
:::
:::

:::exercise [hard] The gambler's problem
Write `gambler(p_h, goal=100)` returning `(v, policy)` for the gambler's problem: `v` has length `goal + 1` with `v[0] = 0`,
`v[goal] = 1`, and `policy[s]` is the **smallest** optimal stake for $1 \le s < \text{goal}$ (use rounding to 9 decimals to decide
ties). Use in-place value iteration until the largest change is below $10^{-12}$.

```python starter
import numpy as np

def gambler(p_h, goal=100):
    pass
```

```python tests
import numpy as np
v, pol = gambler(0.4)
assert abs(v[50] - 0.4) < 1e-9 and abs(v[25] - 0.16) < 1e-9 and abs(v[75] - 0.64) < 1e-9
assert pol[50] == 50 and pol[25] == 25 and pol[75] == 25
assert np.all(np.diff(v) >= -1e-12), "more capital never hurts"
v, pol = gambler(0.25, goal=16)
assert abs(v[8] - 0.25) < 1e-9 and pol[8] == 8
v, pol = gambler(0.55, goal=16)
assert v[8] > 0.55, "with a favourable coin, bold play is not optimal"
assert pol[8] == 1, "timid play: bet the minimum"
```

:::hint
For each capital `s`, the stakes are `np.arange(1, min(s, goal - s) + 1)` and the action values are
`p_h * v[s + stakes] + (1 - p_h) * v[s - stakes]`. After convergence, `stakes[np.argmax(np.round(q, 9))]` picks the smallest
optimal stake.
:::

:::solution
```python
import numpy as np

def gambler(p_h, goal=100):
    v = np.zeros(goal + 1); v[goal] = 1.0
    while True:
        delta = 0.0
        for s in range(1, goal):
            stakes = np.arange(1, min(s, goal - s) + 1)
            best = np.max(p_h * v[s + stakes] + (1 - p_h) * v[s - stakes])
            delta = max(delta, abs(best - v[s]))
            v[s] = best
        if delta < 1e-12:
            break
    policy = np.zeros(goal + 1, dtype=int)
    for s in range(1, goal):
        stakes = np.arange(1, min(s, goal - s) + 1)
        q = p_h * v[s + stakes] + (1 - p_h) * v[s - stakes]
        policy[s] = stakes[np.argmax(np.round(q, 9))]
    return v, policy
```
The reward of 1 for reaching the goal is encoded by the fixed boundary value `v[goal] = 1`, so $v(s)$ is the probability of
winning. With an unfavourable coin, every flip has negative expected value, so you want as few flips as possible: bold play. With
a favourable coin the opposite holds, and betting the minimum lets the law of large numbers work for you, giving a winning
probability well above $p_h$. Rounding before `argmax` matters because many stakes tie exactly in theory but differ by
floating-point noise in practice.
:::
:::

:::summary
- **Dynamic programming** solves known MDPs by iterating Bellman operators; every RL algorithm in this module is a sample-based approximation of it.
- The Bellman expectation operator $T_\pi$ and optimality operator $T$ are **$\gamma$-contractions** in the max-norm, so iteration from any start converges geometrically to the unique fixed point, $v_\pi$ or $v_*$; sweeps needed grow like $\ln(1/\varepsilon)/(1-\gamma)$.
- The **policy improvement theorem**: acting greedily with respect to $q_\pi$ never makes any state worse; **policy iteration** alternates exact evaluation and greedy improvement and stops, optimal, in few iterations.
- **Value iteration** iterates $T$ directly; stop using $\|\mathbf v_{k+1} - \mathbf v_*\| \le \frac{\gamma}{1-\gamma}\|\mathbf v_{k+1} - \mathbf v_k\|$, and remember greedy policies are often optimal long before values converge.
- **Generalised policy iteration**, evaluation and improvement interleaved at any granularity, is the common pattern of RL; DP itself is limited by the need for a model and by the **curse of dimensionality**.
:::
