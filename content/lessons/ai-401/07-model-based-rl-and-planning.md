---
title: "Model-based RL and planning"
minutes: 110
objectives:
  - "Distinguish distribution and sample models, learn a model from experience, and plan with it by certainty equivalence"
  - "Implement Dyna-Q and explain how simulated experience multiplies the value of real experience"
  - "Implement Monte Carlo tree search with UCT and relate it to bandits and game-tree search"
  - "Control a continuous system by model-predictive control with the cross-entropy method, using a learnt model"
  - "Explain model bias and compounding errors, and the main ideas of modern model-based agents"
---

A model-free agent learning to balance a pole may need hundreds of thousands of falls. A child learning to ride a bicycle falls a
few dozen times. Part of the difference is that the child **imagines**: having learnt roughly how the bicycle responds to a lean or
a turn of the handlebars, they can think through what *would* happen without trying it. In reinforcement learning, that internal
picture of how the world responds is a **model**, and using it to improve behaviour without acting is **planning**. Dynamic
programming (lesson 3) was planning with a perfect, given model. This lesson learns models from experience and plans with them,
in the background (Dyna), at decision time (Monte Carlo tree search) and continuously (model-predictive control), and asks the
question that decides whether any of it works: what happens when the model is wrong? These ideas are behind some of the best-known
results in the field, from game-playing agents that plan with a learnt model to robots that learn to walk in an hour.

## Models, and learning them

A **model** is anything an agent can use to predict how the environment will respond to its actions. Two kinds:

- A **distribution model** gives the probabilities of all outcomes: $\hat P(s'\mid s, a)$ and $\hat r(s, a)$. DP needs this kind.
- A **sample model** produces one plausible outcome when asked: given $(s, a)$, it returns a sampled $(r, s')$. A simulator is a
  sample model; so is a neural network that predicts the next state plus noise. Sample models are easier to build and are all that
  sampling methods (TD learning, Monte Carlo, tree search) need.

For a finite MDP the obvious way to learn a distribution model is by counting. If $(s, a)$ has been tried $n(s, a)$ times and led to
$s'$ in $n(s, a, s')$ of them,

$$
\hat P(s'\mid s, a) = \frac{n(s, a, s')}{n(s, a)},\qquad \hat r(s, a) = \frac{1}{n(s, a)}\sum_{i} r_i,
$$

the **maximum-likelihood** estimates. Planning with them as though they were true is **certainty equivalence**. For continuous
states, learning the model is a supervised regression problem: predict $s_{t+1}$ (or the change $s_{t+1} - s_t$, usually easier)
from $(s_t, a_t)$, with any tool from ai-201 and ai-300.

Why bother? Because one real transition, stored in a model, can be reused by a planner over and over, and because the model
**generalises**: what it learns about one state-action pair informs predictions everywhere it is used. The experiment below collects
a fixed budget of random transitions in lesson 2's slippery bay, then compares three uses of the very same data: certainty-equivalence
planning (estimate $\hat P, \hat r$, then value iteration), Q-learning that uses each transition once, as an online learner would,
and Q-learning replayed over the data 50 times.

```python run
import numpy as np

ROWS, COLS, SLIP, GAMMA = 3, 5, 0.1, 0.99
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]
START, GOAL, CLIFF = (2, 0), (2, 4), {(2, 1), (2, 2), (2, 3)}
S, A = ROWS * COLS, 4
TERMINAL = {r * COLS + c for (r, c) in CLIFF | {GOAL}}
P, R = np.zeros((S, A, S)), np.zeros((S, A))
for r in range(ROWS):
    for c in range(COLS):
        s = r * COLS + c
        if s in TERMINAL:
            P[s, :, s] = 1.0
            continue
        for a in range(A):
            for b, prob in [(a, 1 - SLIP), ((a + 1) % 4, SLIP / 2), ((a + 3) % 4, SLIP / 2)]:
                nr = min(max(r + MOVES[b][0], 0), ROWS - 1)
                nc = min(max(c + MOVES[b][1], 0), COLS - 1)
                P[s, a, nr * COLS + nc] += prob
                R[s, a] += prob * (-100.0 if (nr, nc) in CLIFF else -1.0)

def value_iteration(P, R, sweeps=2000):
    v = np.zeros(S)
    for _ in range(sweeps):
        v = (R + GAMMA * P @ v).max(axis=1)
    return (R + GAMMA * P @ v).argmax(axis=1)

def true_value(policy):
    idx = np.arange(S)
    return np.linalg.solve(np.eye(S) - GAMMA * P[idx, policy], R[idx, policy])[START[0] * COLS + START[1]]

def collect(n, rng):                    # random (s, a) pairs, one sampled outcome each
    data = []
    for _ in range(n):
        s = int(rng.choice([x for x in range(S) if x not in TERMINAL]))
        a = int(rng.integers(A))
        s2 = int(rng.choice(S, p=P[s, a]))
        r = -100.0 if s2 in TERMINAL and s2 != GOAL[0] * COLS + GOAL[1] else -1.0
        data.append((s, a, r, s2))
    return data

def certainty_equivalence(data):
    n = np.zeros((S, A)); counts = np.zeros((S, A, S)); rsum = np.zeros((S, A))
    for s, a, r, s2 in data:
        n[s, a] += 1; counts[s, a, s2] += 1; rsum[s, a] += r
    P_hat = np.where(n[..., None] > 0, counts / np.maximum(n, 1)[..., None], 0.0)
    P_hat[n == 0] = np.eye(S)[np.nonzero(n == 0)[0]]     # untried pairs: assume nothing happens
    R_hat = rsum / np.maximum(n, 1)
    for t in TERMINAL:
        P_hat[t] = 0.0; P_hat[t, :, t] = 1.0; R_hat[t] = 0.0
    return value_iteration(P_hat, R_hat)

def q_learning_replay(data, passes=200, alpha=0.1):
    Q = np.zeros((S, A))
    for _ in range(passes):
        for s, a, r, s2 in data:
            boot = 0.0 if s2 in TERMINAL else GAMMA * Q[s2].max()
            Q[s, a] += alpha * (r + boot - Q[s, a])
    return Q.argmax(axis=1)

optimal = true_value(value_iteration(P, R))
rng = np.random.default_rng(0)
print(f"optimal value of the start state: {optimal:.2f}   (-100 means the policy never reaches an exit)")
for n in (300, 1000, 3000):
    ce = np.mean([true_value(certainty_equivalence(collect(n, rng))) for _ in range(3)])
    q1 = np.mean([true_value(q_learning_replay(collect(n, rng), passes=1)) for _ in range(3)])
    q50 = np.mean([true_value(q_learning_replay(collect(n, rng), passes=50)) for _ in range(3)])
    print(f"{n:5d} transitions: certainty equivalence {ce:8.2f}   Q-learning, each used once {q1:8.2f}   "
          f"Q-learning, 50 replay passes {q50:8.2f}")
```

Using each transition once, Q-learning learns little: one update per sample propagates information one step and then the sample is
gone. Reusing the data helps enormously, and the model-based agent does it most thoroughly: by 3,000 transitions (about 60 tries of each
state-action pair) it has found the optimal policy, which neither Q-learner has. (With three runs per row the averages are noisy;
rerun with other seeds.) Replayed Q-learning is closely related (lesson 4 showed that batch TD converges towards the
certainty-equivalence answer) but gets there slowly and depends on its step size and number of passes; building the model and
planning extracts what the data says in one solve. With fewer transitions (try 100) every method fails,
and the model-based one fails in an instructive way: pairs never tried default to harmless self-loops with reward 0, which look
*better* than the true $-1$ per step, so the planner can choose to stand still for ever. Unexplored actions need deliberate treatment.

:::example A model from counts, and one planning update
**Problem.** From state $s$, action $a$ was tried 4 times: it led to $s_1$ with reward 0 three times and to $s_2$ with reward $-4$
once. Current estimates are $\max_{a'}Q(s_1, a') = 10$ and $\max_{a'}Q(s_2, a') = 2$, with $\gamma = 0.9$. Give $\hat P$ and $\hat r$
for $(s, a)$, the certainty-equivalence backup for $Q(s, a)$, and the Q-learning update a Dyna agent would make if its sample model
returned $(r, s') = (-4, s_2)$, with $\alpha = 0.5$ and $Q(s, a) = 6$.

**Plan.** Normalise the counts, average the rewards, then apply the expected backup and the sampled backup.

**Solution.**

1. $\hat P(s_1\mid s, a) = 3/4$, $\hat P(s_2\mid s, a) = 1/4$; $\hat r(s, a) = (0 + 0 + 0 - 4)/4 = -1$.
2. Expected backup: $Q(s, a) = -1 + 0.9\,(0.75 \cdot 10 + 0.25 \cdot 2) = -1 + 0.9 \cdot 8 = 6.2$.
3. Sampled update: target $= -4 + 0.9 \cdot 2 = -2.2$, so $Q(s, a) \leftarrow 6 + 0.5(-2.2 - 6) = 1.9$.

**Check.** One sampled planning update can move far from the expected backup, just as one real transition can; averaged over many
samples (three of four return $s_1$, with target 9), sampled updates centre on 6.2. A deterministic environment has no such noise,
which is why Dyna's simple "remember the last outcome" model works perfectly there.
:::

## Dyna: learning, planning and acting together

Sutton's **Dyna** architecture (1990) runs three processes in one loop. **Acting** produces real experience. That experience feeds
**direct RL** (an ordinary Q-learning update) and **model learning**. Then the model generates **simulated experience**, and the same
Q-learning update is applied to it: that is **planning**. In **Dyna-Q** the model simply remembers, for each state-action pair seen,
the last reward and next state, which is exact in a deterministic world.

```text
Dyna-Q
loop for each real step:
    A <- eps-greedy(Q, S);  take A, observe R, S'
    Q(S, A) <- Q(S, A) + alpha [R + gamma max_a Q(S', a) - Q(S, A)]     (direct RL)
    Model(S, A) <- (R, S')                                              (model learning)
    repeat n times:                                                     (planning)
        s, a <- a previously observed state and action, chosen at random
        r, s' <- Model(s, a)
        Q(s, a) <- Q(s, a) + alpha [r + gamma max_a' Q(s', a') - Q(s, a)]
    S <- S'
```

Planning steps cost computation but no interaction. Here is Sutton and Barto's maze: a $6 \times 9$ grid with internal walls, reward
1 on reaching the goal and 0 otherwise, $\gamma = 0.95$, $\alpha = 0.1$, $\varepsilon = 0.1$:

```python run
import numpy as np

ROWS, COLS = 6, 9
WALLS = {(1, 2), (2, 2), (3, 2), (4, 5), (0, 7), (1, 7), (2, 7)}
START, GOAL = (2, 0), (0, 8)
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]

def step(s, a):
    r, c = s[0] + MOVES[a][0], s[1] + MOVES[a][1]
    if not (0 <= r < ROWS and 0 <= c < COLS) or (r, c) in WALLS:
        r, c = s
    return (r, c), (1.0 if (r, c) == GOAL else 0.0), (r, c) == GOAL

def dyna_q(n_plan, episodes=40, alpha=0.1, gamma=0.95, eps=0.1, seed=0):
    rng = np.random.default_rng(seed)
    Q = np.zeros((ROWS, COLS, 4))
    model = {}
    steps_per_episode = []
    for ep in range(episodes):
        s, steps, done = START, 0, False
        while not done:
            if rng.random() < eps:
                a = int(rng.integers(4))
            else:
                a = int(rng.choice(np.flatnonzero(Q[s] == Q[s].max())))
            s2, r, done = step(s, a)
            Q[s][a] += alpha * (r + (0.0 if done else gamma * Q[s2].max()) - Q[s][a])
            model[(s, a)] = (r, s2, done)
            keys = list(model)
            for _ in range(n_plan):
                ps, pa = keys[rng.integers(len(keys))]
                pr, ps2, pdone = model[(ps, pa)]
                Q[ps][pa] += alpha * (pr + (0.0 if pdone else gamma * Q[ps2].max()) - Q[ps][pa])
            s, steps = s2, steps + 1
        steps_per_episode.append(steps)
    return np.array(steps_per_episode)

for n in (0, 5, 50):
    runs = np.array([dyna_q(n, seed=k) for k in range(3)])
    m = runs.mean(axis=0)
    print(f"n = {n:2d} planning steps: steps per episode for episodes 1-5: {m[:5].astype(int)}, "
          f"episodes 31-40 average: {m[30:].mean():.1f}")
print("shortest possible path: 14 steps")
```

The first episode is a random walk whatever $n$ is, since nothing is known yet. But from the second episode on, the agent with 50
planning steps per real step behaves almost optimally, while plain Q-learning ($n = 0$) needs dozens of episodes: each real step of
plain Q-learning propagates the goal's value back one state, while planning propagates it back along the whole remembered path. The
real-experience cost of learning falls by an order of magnitude, paid for in computation.

**When the world changes.** A remembered model can become wrong: a door opens or closes. If a shorter path appears in a place the
agent no longer visits, nothing in its experience will reveal it. **Dyna-Q+** adds a bonus $\kappa\sqrt{\tau}$ to the reward of
simulated transitions not tried for $\tau$ real steps, an exploration bonus for staleness that encourages the agent to re-check old
assumptions. **Prioritised sweeping** (Moore and Atkeson, 1993) makes planning smarter: rather than replaying random remembered
transitions, it keeps a priority queue of state-action pairs whose values are likely to change (because a successor's value just
changed a lot) and backs up the most urgent first, working backwards from where the news is. A hard exercise implements it.

## Decision-time planning: Monte Carlo tree search

Dyna plans in the background, improving a value table for all states. The alternative is to plan **at decision time**, for the
current state only: look ahead from here, decide, act, and throw the look-ahead away. ai-200's minimax search did this for games,
with a hand-written evaluation at the leaves. **Monte Carlo tree search** (MCTS; Coulom, 2006; Kocsis and Szepesvári, 2006)
replaces the evaluation function by random play-outs and grows an asymmetric tree towards the promising lines. Each **simulation**
has four phases:

1. **Selection.** From the root, repeatedly pick a child by a tree policy until reaching a node with untried actions. **UCT** uses
   lesson 1's UCB1, treating each node's choice as a bandit:
   $$
   \arg\max_a\Big[\frac{W(s, a)}{N(s, a)} + c\sqrt{\frac{\ln N(s)}{N(s, a)}}\Big],
   $$
   with $W$ the total value of simulations through that child and $N$ the visit counts.
2. **Expansion.** Add one new child for an untried action.
3. **Simulation (rollout).** From the new node, play to the end with a fast default policy, often uniformly random.
4. **Backup.** Add the outcome to $W$ and 1 to $N$ along the path (in two-player games, from the point of view of the player who
   moved at each node).

After the simulations, play the root action with the **most visits** (more robust than the highest mean). UCT's estimates converge to
the minimax values as the number of simulations grows, but its strength is anytime behaviour: it spends its simulations where the
decision is close. Here is MCTS playing tic-tac-toe, against a random player and against itself:

```python run
import numpy as np

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

def winner(b):
    for i, j, k in LINES:
        if b[i] != 0 and b[i] == b[j] == b[k]:
            return b[i]
    return 0 if 0 in b else 2          # 2 = draw; 0 = game continues

class Node:
    def __init__(self, board, player):
        self.board, self.player = board, player        # player = who moves next (1 or -1)
        self.children, self.N, self.W = {}, 0, 0.0      # W from the view of the player who moved INTO this node
        self.untried = [i for i in range(9) if board[i] == 0]

def mcts(board, player, n_sims, rng, c=1.4):
    root = Node(tuple(board), player)
    for _ in range(n_sims):
        node, path = root, [root]
        while not node.untried and node.children:                       # 1. selection (UCT)
            node = max(node.children.values(),
                       key=lambda ch: ch.W / ch.N + c * np.sqrt(np.log(node.N) / ch.N))
            path.append(node)
        if node.untried and winner(node.board) == 0:                   # 2. expansion
            m = node.untried.pop(int(rng.integers(len(node.untried))))
            b = list(node.board); b[m] = node.player
            child = Node(tuple(b), -node.player)
            node.children[m] = child
            node = child; path.append(node)
        b, p = list(node.board), node.player                           # 3. random rollout
        while winner(b) == 0:
            moves = [i for i in range(9) if b[i] == 0]
            b[moves[int(rng.integers(len(moves)))]] = p
            p = -p
        w = winner(b)
        for nd in path:                                                # 4. backup
            nd.N += 1
            mover = -nd.player                                         # the player who moved into nd
            nd.W += 0.5 if w == 2 else (1.0 if w == mover else 0.0)
    return max(root.children, key=lambda m: root.children[m].N)

def play(x_agent, o_agent, rng, sims=200):
    b, p = [0] * 9, 1
    while winner(b) == 0:
        agent = x_agent if p == 1 else o_agent
        if agent == "random":
            moves = [i for i in range(9) if b[i] == 0]
            m = moves[int(rng.integers(len(moves)))]
        else:
            m = mcts(b, p, sims, rng)
        b[m] = p; p = -p
    return winner(b)

rng = np.random.default_rng(0)
for x, o, sims, games in (("mcts", "random", 200, 10), ("random", "mcts", 200, 10),
                          ("mcts", "mcts", 200, 10), ("mcts", "mcts", 1000, 5)):
    results = [play(x, o, rng, sims) for _ in range(games)]
    print(f"X = {x:6s} O = {o:6s} ({sims:4d} simulations): X wins {results.count(1)}, O wins {results.count(-1)}, "
          f"draws {results.count(2)}")
```

MCTS never loses to random play. Against itself with 200 simulations per move it usually draws but still makes the occasional
mistake; with 1,000 simulations every game is a draw, the result of perfect tic-tac-toe, found with no evaluation function and no
knowledge of the game beyond its rules. **AlphaGo** and **AlphaZero** (Silver and colleagues, 2016 and 2018) replaced the random
rollout by a learnt value network and biased the selection with a learnt policy network (the PUCT rule), then trained both networks on
the search's own output: MCTS as a policy-improvement operator, the GPI loop of lesson 3 again. **MuZero** (Schrittwieser and
colleagues, 2020) went further and learnt the model too, planning in a learnt latent space without ever being told the rules.

:::example UCT selection by hand
**Problem.** A node has been visited $N = 20$ times. Its three children have $(W, N) = (6, 10)$, $(4, 6)$ and $(1, 4)$. With
$c = 1.4$, which child does UCT select?

**Plan.** Score $= W/N + 1.4\sqrt{\ln 20/N}$, with $\ln 20 = 2.996$.

**Solution.**

1. Child 1: $0.6 + 1.4\sqrt{0.2996} = 0.6 + 0.766 = 1.366$.
2. Child 2: $0.667 + 1.4\sqrt{0.4993} = 0.667 + 0.989 = 1.656$.
3. Child 3: $0.25 + 1.4\sqrt{0.749} = 0.25 + 1.212 = 1.462$.
4. UCT selects **child 2**.

**Check.** Child 1 has the best-looking total but the most visits; child 2's mean is the highest and it is less explored, so it wins.
Child 3 has a poor mean but its large bonus keeps it competitive: after a few more visits to the others, it will be tried again. The
constant $c$ trades exploitation against exploration exactly as in lesson 1.
:::

## Model-predictive control with a learnt model

For continuous states and actions, a popular form of decision-time planning is **model-predictive control** (MPC): at every step,
optimise a sequence of actions over a short horizon $H$ using the model, execute only the *first* action, observe the real next state,
and re-plan. Re-planning every step corrects for model errors and disturbances, the same feedback idea as a thermostat.

The optimiser need not be clever. **Random shooting** samples many action sequences, simulates each with the model and keeps the best.
The **cross-entropy method** (CEM; Rubinstein, 1999) iterates: sample sequences from a Gaussian, keep the best few (the **elites**),
refit the Gaussian to them, repeat. Both use only forward simulation of the model, so they work with any model, including neural
networks, and run in parallel across samples.

The test is the pendulum swing-up: a pendulum hangs down ($\theta = \pi$) and must be swung up and balanced at $\theta = 0$. The motor
is too weak (torque at most 2) to lift it directly, so the controller must pump energy by swinging back and forth, a non-obvious plan.
The dynamics are $\dot\theta \leftarrow \dot\theta + (15\sin\theta + 3u)\,\Delta t$, $\theta \leftarrow \theta + \dot\theta\,\Delta t$
with $\Delta t = 0.05$, and the cost per step is $\theta^2 + 0.1\dot\theta^2 + 0.001u^2$ (angle wrapped to $[-\pi, \pi]$). First we
plan with the true model; then we **learn** the model by least squares from 300 random transitions and plan with that instead.

```python run
import numpy as np

DT, MAXU, MAXV = 0.05, 2.0, 8.0

def true_model(th, thd, u):
    u = np.clip(u, -MAXU, MAXU)
    thd = np.clip(thd + (15.0 * np.sin(th) + 3.0 * u) * DT, -MAXV, MAXV)
    return th + thd * DT, thd

def wrap(th):
    return (th + np.pi) % (2 * np.pi) - np.pi

def cost(th, thd, u):
    return wrap(th) ** 2 + 0.1 * thd ** 2 + 0.001 * u ** 2

def cem(state, model, rng, mean, H=25, N=200, iters=4, n_elite=20):
    std = np.full(H, MAXU)
    for _ in range(iters):
        U = np.clip(mean + std * rng.normal(size=(N, H)), -MAXU, MAXU)
        th, thd, total = np.full(N, state[0]), np.full(N, state[1]), np.zeros(N)
        for t in range(H):                                   # simulate all N sequences at once
            th, thd = model(th, thd, U[:, t])
            total += cost(th, thd, U[:, t])
        elite = U[np.argsort(total)[:n_elite]]
        mean, std = elite.mean(axis=0), elite.std(axis=0) + 1e-3
    return mean

def mpc_episode(model, steps=150, seed=0):
    rng = np.random.default_rng(seed)
    th, thd, plan, costs = np.pi, 0.0, np.zeros(25), []
    for t in range(steps):
        plan = cem((th, thd), model, rng, np.append(plan[1:], 0.0))   # warm start from the last plan
        u = plan[0]                                                    # execute only the first action
        costs.append(cost(th, thd, u))
        th, thd = true_model(th, thd, u)                               # the REAL system moves
    return np.array(costs), wrap(th), thd

costs, th, thd = mpc_episode(true_model)
print(f"true model : total cost {costs.sum():6.1f}, final angle {th:+.3f}, final velocity {thd:+.3f}")
print("  cost per step, every 10 steps:", costs[::10].round(2))

# learn the velocity update  thd' = w0 sin(th) + w1 thd + w2 u  by least squares from random data
rng = np.random.default_rng(1)
X, Y = [], []
for k in range(300):
    if k % 50 == 0:
        th, thd = rng.uniform(-np.pi, np.pi), rng.uniform(-1, 1)     # a few short random episodes
    u = rng.uniform(-MAXU, MAXU)
    th2, thd2 = true_model(th, thd, u)
    X.append([np.sin(th), thd, u]); Y.append(thd2)
    th, thd = th2, thd2
w = np.linalg.lstsq(np.array(X), np.array(Y), rcond=None)[0]
print("learnt coefficients:", w.round(4), "  true:", [15 * DT, 1.0, 3 * DT])

def learnt_model(th, thd, u):
    u = np.clip(u, -MAXU, MAXU)
    thd = np.clip(w[0] * np.sin(th) + w[1] * thd + w[2] * u, -MAXV, MAXV)
    return th + thd * DT, thd

costs, th, thd = mpc_episode(learnt_model)
print(f"learnt model: total cost {costs.sum():6.1f}, final angle {th:+.3f}, final velocity {thd:+.3f}")
```

With the true model, CEM-based MPC discovers the pumping strategy and balances the pendulum upright within about three seconds of
simulated time, with no learning at all. With a model fitted to 300 random transitions (15 seconds of random flailing) it does just
as well, because the regression features were chosen to match the physics. A model-free learner would need far more experience
to discover the swing. This is the promise of model-based RL: **sample efficiency**.

:::aside Where model-based RL goes wrong, and modern answers
The catch is **model bias**. A planner is an optimiser, and optimisers exploit errors: if the model wrongly predicts that some
action sequence is wonderful, the planner will find it. Errors also **compound** over a rollout: a one-step error of $\varepsilon$
can grow geometrically with the horizon when the dynamics are unstable, so long imagined rollouts drift into fantasy. Modern
methods attack both problems.

- **Uncertainty-aware models.** PILCO (Deisenroth and Rasmussen, 2011) used Gaussian processes and planned through their
  uncertainty, learning cart-pole swing-up from seconds of data. PETS (Chua, Calandra, McAllister and Levine, 2018) uses an
  **ensemble** of probabilistic networks with CEM-based MPC; disagreement among ensemble members flags states the model does not know.
- **Short rollouts.** MBPO (Janner, Fu, Zhang and Levine, 2019) branches only short model rollouts from real states and feeds them
  to an off-policy learner (soft actor-critic): Dyna, with the horizon chosen to keep compounding error small.
- **Latent world models.** World Models (Ha and Schmidhuber, 2018) and the Dreamer agents (Hafner and colleagues, 2020 onwards)
  learn a compact latent dynamics model from images and train an actor-critic entirely in imagination.
- **Value-equivalent models.** MuZero's model is trained only to predict rewards, values and policies, not observations: it needs
  to be right only about what matters for planning.
:::

:::warning Common mistakes
1. **Trusting the model where it has no data.** An untried $(s, a)$ has no evidence at all; a learnt network will still answer
   confidently. Treat unvisited pairs pessimistically or optimistically on purpose (optimism drives exploration), never by accident.
2. **Planning too far ahead with an imperfect model.** Long horizons amplify errors. Keep rollouts short, re-plan often, and measure
   multi-step prediction error, not just one-step error.
3. **Executing the whole plan.** MPC executes only the first action and re-plans; following an open-loop plan to the end throws away
   the feedback that makes it robust.
4. **Forgetting the model can go stale.** In a changing environment, a remembered model keeps "proving" an old route. Use exploration
   bonuses for stale transitions (Dyna-Q+) or forget old data.
5. **Comparing sample efficiency without counting computation.** Dyna with 50 planning steps uses 51 updates per real step. Report
   both real interactions and compute when comparing methods.
6. **Choosing the most valuable MCTS child instead of the most visited.** A child with few visits can have a lucky high mean; the
   visit count is the more reliable signal of what the search believes.
:::

:::quiz Quick check
- q: "What is the difference between a distribution model and a sample model?"
  options: ["A distribution model gives the probabilities of all outcomes; a sample model returns one sampled outcome", "A distribution model is learnt, a sample model is given", "A sample model can only be used for deterministic environments", "A distribution model predicts rewards only"]
  answer: A
  solution: |
    1. Distribution models provide $\hat P(s'\mid s, a)$ and $\hat r(s, a)$, which DP needs; sample models produce one $(r, s')$ per query, like a simulator: **A**.
    2. B is false: either kind can be learnt or given. C is false: simulators of stochastic systems are sample models. D is false.
- q: "In Dyna-Q, what is a planning step?"
  options: ["A Q-learning update applied to a transition generated by the model", "A full sweep of value iteration", "A real step in the environment chosen greedily", "An update of the model from a real transition"]
  answer: A
  solution: |
    1. Dyna-Q picks a previously seen state-action pair, asks the model for $(r, s')$ and applies the same Q-learning update as for real experience: **A**.
    2. B would be DP on the whole model, far more expensive per step. C is acting, D is model learning: the other two processes of the Dyna loop.
- q: "Which statements about Monte Carlo tree search with UCT are true? Select all that apply."
  type: multi
  options: ["Each node's choice of child is treated as a bandit problem solved with an upper confidence bound", "It needs a hand-written evaluation function for leaf positions", "It grows the tree asymmetrically, towards promising lines", "The final move is usually the root child with the most visits"]
  answer: [A, C, D]
  solution: |
    1. A is true: UCT applies UCB1 at every node.
    2. B is false: random rollouts replace the evaluation function (learnt value networks can replace rollouts, as in AlphaZero, but none is required).
    3. C is true: simulations concentrate where UCB sends them.
    4. D is true: visit counts are the robust choice.
- q: "Model-predictive control re-plans at every step and executes only the first action. Why?"
  options: ["Feedback from the real state corrects model errors and disturbances before they accumulate", "It reduces the computation per step", "The optimiser cannot produce more than one action", "It guarantees the plan is globally optimal"]
  answer: A
  solution: |
    1. After each real step, the plan restarts from the actual state, so prediction errors are corrected immediately rather than compounding over the whole horizon: **A**.
    2. B is false: re-planning every step costs more computation. C is false: CEM produces a whole sequence. D is false: CEM is a local stochastic optimiser with no global guarantee.
:::

## Exercises

:::exercise [easy] A model from counts
Write `estimate_model(transitions, S, A)` where `transitions` is a list of `(s, a, r, s2)`. Return `(P_hat, R_hat, N)` with
`P_hat[s, a, s2]` the empirical transition frequencies, `R_hat[s, a]` the mean reward and `N[s, a]` the counts. For pairs never tried,
set `P_hat[s, a, s] = 1` (assume nothing happens) and `R_hat[s, a] = 0`.

```python starter
import numpy as np

def estimate_model(transitions, S, A):
    pass
```

```python tests
import numpy as np
data = [(0, 1, 0.0, 1), (0, 1, 0.0, 1), (0, 1, 0.0, 1), (0, 1, -4.0, 2), (1, 0, 2.0, 0)]
P, R, N = estimate_model(data, 3, 2)
assert np.allclose(P[0, 1], [0, 0.75, 0.25]) and np.isclose(R[0, 1], -1.0) and N[0, 1] == 4
assert np.allclose(P[1, 0], [1, 0, 0]) and R[1, 0] == 2.0
assert np.allclose(P[2, 1], [0, 0, 1]) and R[2, 1] == 0 and N[2, 1] == 0, "untried: self-loop, zero reward"
assert np.allclose(P.sum(axis=2), 1)
```

:::solution
```python
import numpy as np

def estimate_model(transitions, S, A):
    N = np.zeros((S, A)); C = np.zeros((S, A, S)); Rsum = np.zeros((S, A))
    for s, a, r, s2 in transitions:
        N[s, a] += 1; C[s, a, s2] += 1; Rsum[s, a] += r
    P = np.zeros((S, A, S))
    for s in range(S):
        for a in range(A):
            if N[s, a] > 0:
                P[s, a] = C[s, a] / N[s, a]
            else:
                P[s, a, s] = 1.0
    R = np.divide(Rsum, N, out=np.zeros((S, A)), where=N > 0)
    return P, R, N
```
These are the maximum-likelihood estimates: counts normalised per state-action pair. Untried pairs need some default so that `P_hat`
is a valid model; a self-loop with zero reward is neutral. Returning `N` lets a planner treat poorly estimated pairs differently, for
example with an optimism bonus that shrinks like $1/\sqrt{N}$, the idea behind model-based exploration algorithms such as R-max and UCRL.
:::
:::

:::exercise [easy] UCT selection
Write `uct_select(W, N, parent_N, c)` that returns the index of the child UCT selects: any child with `N[i] == 0` first (the
lowest index), otherwise the argmax of `W[i] / N[i] + c * sqrt(ln(parent_N) / N[i])`.

```python starter
import numpy as np

def uct_select(W, N, parent_N, c):
    pass
```

```python tests
import numpy as np
assert uct_select(np.array([6.0, 4.0, 1.0]), np.array([10, 6, 4]), 20, 1.4) == 1
assert uct_select(np.array([6.0, 4.0, 0.0]), np.array([10, 6, 0]), 16, 1.4) == 2, "unvisited first"
assert uct_select(np.array([6.0, 4.0, 1.0]), np.array([10, 6, 4]), 20, 0.0) == 1, "c = 0 is greedy on the mean"
assert uct_select(np.array([9.0, 0.0]), np.array([10, 1]), 11, 5.0) == 1, "large c favours the unexplored child"
```

:::solution
```python
import numpy as np

def uct_select(W, N, parent_N, c):
    W, N = np.asarray(W, float), np.asarray(N, float)
    unvisited = np.flatnonzero(N == 0)
    if len(unvisited):
        return int(unvisited[0])
    return int(np.argmax(W / N + c * np.sqrt(np.log(parent_N) / N)))
```
This is UCB1 from lesson 1 with the parent's visit count playing the role of time. The first test is the worked example. With $c = 0$
the search is greedy and can lock onto a lucky early line; with large $c$ it spreads simulations almost uniformly.
:::
:::

:::exercise [medium] Dyna-Q on a corridor maze
Using the maze of this lesson (the `step` function, `START`, `GOAL` and constants are given in the starter), write
`dyna_q(n_plan, episodes, seed)` that runs Dyna-Q with $\alpha = 0.1$, $\gamma = 0.95$, $\varepsilon = 0.1$ (random tie-breaking) and
returns the array of steps per episode. Planning updates choose uniformly among the remembered state-action pairs.

```python starter
import numpy as np

ROWS, COLS = 6, 9
WALLS = {(1, 2), (2, 2), (3, 2), (4, 5), (0, 7), (1, 7), (2, 7)}
START, GOAL = (2, 0), (0, 8)
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]

def step(s, a):
    r, c = s[0] + MOVES[a][0], s[1] + MOVES[a][1]
    if not (0 <= r < ROWS and 0 <= c < COLS) or (r, c) in WALLS:
        r, c = s
    return (r, c), (1.0 if (r, c) == GOAL else 0.0), (r, c) == GOAL

def dyna_q(n_plan, episodes, seed):
    rng = np.random.default_rng(seed)
    pass
```

```python tests
import numpy as np
a = dyna_q(0, 20, seed=0)
b = dyna_q(20, 20, seed=0)
assert len(a) == 20 and len(b) == 20
assert b[1:].sum() < 0.5 * a[1:].sum(), "planning should need far fewer real steps after the first episode"
assert np.mean(b[-5:]) < 20, "with planning the agent should be near the 14-step optimum"
```

:::hint
Keep `model = {}` mapping `(s, a)` to `(r, s2, done)`. After each real update, convert `model` to a list of keys and perform `n_plan`
updates on randomly chosen keys, each exactly like a real Q-learning update.
:::

:::solution
```python
import numpy as np

ROWS, COLS = 6, 9
WALLS = {(1, 2), (2, 2), (3, 2), (4, 5), (0, 7), (1, 7), (2, 7)}
START, GOAL = (2, 0), (0, 8)
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]

def step(s, a):
    r, c = s[0] + MOVES[a][0], s[1] + MOVES[a][1]
    if not (0 <= r < ROWS and 0 <= c < COLS) or (r, c) in WALLS:
        r, c = s
    return (r, c), (1.0 if (r, c) == GOAL else 0.0), (r, c) == GOAL

def dyna_q(n_plan, episodes, seed):
    rng = np.random.default_rng(seed)
    alpha, gamma, eps = 0.1, 0.95, 0.1
    Q = np.zeros((ROWS, COLS, 4))
    model, out = {}, []
    def update(s, a, r, s2, done):
        Q[s][a] += alpha * (r + (0.0 if done else gamma * Q[s2].max()) - Q[s][a])
    for _ in range(episodes):
        s, steps, done = START, 0, False
        while not done:
            if rng.random() < eps:
                a = int(rng.integers(4))
            else:
                a = int(rng.choice(np.flatnonzero(Q[s] == Q[s].max())))
            s2, r, done = step(s, a)
            update(s, a, r, s2, done)
            model[(s, a)] = (r, s2, done)
            keys = list(model)
            for _ in range(n_plan):
                ps, pa = keys[rng.integers(len(keys))]
                update(ps, pa, *model[(ps, pa)])
            s, steps = s2, steps + 1
        out.append(steps)
    return np.array(out)
```
Planning and direct RL share one update function: Dyna's insight is that simulated experience is used exactly like real experience.
In a deterministic maze, the "last outcome" model is exact, so planning cannot mislead the agent; with stochastic transitions the model
should store all outcomes (or counts) and sample from them.
:::
:::

:::exercise [medium] Certainty-equivalence planning
Write `ce_policy(transitions, S, A, gamma, terminals)` that estimates a model from the transitions (as in the first exercise),
forces every state in `terminals` to be absorbing with zero reward, runs value iteration to convergence (changes below $10^{-10}$), and
returns the greedy policy. The tests generate data from a known MDP and check that with plenty of data the policy is optimal.

```python starter
import numpy as np

def ce_policy(transitions, S, A, gamma, terminals):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
S, A = 6, 2
P = np.zeros((S, A, S)); R = np.zeros((S, A))
for s in range(5):                       # a chain: action 1 moves right (0.8) or stays; action 0 moves left
    P[s, 1, s + 1] = 0.8; P[s, 1, s] = 0.2; R[s, 1] = -1.0
    P[s, 0, max(s - 1, 0)] = 1.0; R[s, 0] = -1.0
P[5, :, 5] = 1.0                         # goal is terminal
data = []
for _ in range(2000):
    s, a = int(rng.integers(5)), int(rng.integers(2))
    s2 = int(rng.choice(S, p=P[s, a]))
    data.append((s, a, R[s, a], s2))
pol = ce_policy(data, S, A, 0.95, {5})
assert np.all(pol[:5] == 1), f"should always move right, got {pol}"
few = [(0, 1, -1.0, 1), (1, 1, -1.0, 2)]
pol = ce_policy(few, S, A, 0.95, {5})
assert len(pol) == S
```

:::hint
Build `P_hat`, `R_hat` with counts (untried pairs self-loop with zero reward), overwrite terminal rows, then loop
`v_new = (R_hat + gamma * P_hat @ v).max(axis=1)` until the change is tiny, and return the argmax of the final backup.
:::

:::solution
```python
import numpy as np

def ce_policy(transitions, S, A, gamma, terminals):
    N = np.zeros((S, A)); C = np.zeros((S, A, S)); Rsum = np.zeros((S, A))
    for s, a, r, s2 in transitions:
        N[s, a] += 1; C[s, a, s2] += 1; Rsum[s, a] += r
    P = np.zeros((S, A, S)); R = np.divide(Rsum, N, out=np.zeros((S, A)), where=N > 0)
    for s in range(S):
        for a in range(A):
            if N[s, a] > 0:
                P[s, a] = C[s, a] / N[s, a]
            else:
                P[s, a, s] = 1.0
    for t in terminals:
        P[t] = 0.0; P[t, :, t] = 1.0; R[t] = 0.0
    v = np.zeros(S)
    while True:
        v_new = (R + gamma * P @ v).max(axis=1)
        if np.abs(v_new - v).max() < 1e-10:
            break
        v = v_new
    return (R + gamma * P @ v).argmax(axis=1)
```
This is the simplest complete model-based agent: count, then plan as if the counts were the truth. Notice what the second test
hides: with only two transitions, untried actions look like harmless self-loops with zero reward, which here are *better* than the
true $-1$ per step, so the planner happily chooses them. Unexplored pairs need deliberate treatment, which is exactly what optimism
bonuses in algorithms such as R-max provide.
:::
:::

:::exercise [hard] MCTS solves Nim
In **Nim**, players alternately remove one or more objects from a single heap; whoever takes the last object wins. Represent a
position as a tuple of heap sizes. Write `mcts_move(heaps, n_sims, seed, c=1.4)` that runs UCT from the given position (the player to
move is "us") with uniformly random rollouts, and returns the most-visited move as a pair `(heap_index, amount)`. Theory says a
position is lost for the player to move exactly when the XOR of the heap sizes is 0; the tests check that MCTS finds a move to such a
position.

```python starter
import numpy as np

def legal_moves(heaps):
    return [(i, k) for i, h in enumerate(heaps) for k in range(1, h + 1)]

def apply(heaps, move):
    i, k = move
    return heaps[:i] + (heaps[i] - k,) + heaps[i + 1:]

def mcts_move(heaps, n_sims, seed, c=1.4):
    rng = np.random.default_rng(seed)
    pass
```

```python tests
from functools import reduce
xor = lambda h: reduce(lambda a, b: a ^ b, h, 0)
m = mcts_move((3, 4, 5), 3000, seed=0)
assert m == (0, 2), f"the unique winning move from (3, 4, 5) takes 2 from the first heap, got {m}"
m = mcts_move((1, 2, 4), 2000, seed=1)
assert xor(apply((1, 2, 4), m)) == 0, f"must leave a zero-XOR position, got {m}"
assert mcts_move((0, 5, 0), 200, seed=2) == (1, 5), "take everything and win"
```

:::hint
Store per node: `children` (dict move -> node), `untried` moves, `N` and `W`, where `W` counts wins for the player who moved *into* the
node. In the rollout, alternate random moves until all heaps are empty; the player who made the last move wins. During backup, flip
the winner's perspective at each level: a node's `W` increases when the player who moved into it is the eventual winner.
:::

:::solution
```python
import numpy as np

def legal_moves(heaps):
    return [(i, k) for i, h in enumerate(heaps) for k in range(1, h + 1)]

def apply(heaps, move):
    i, k = move
    return heaps[:i] + (heaps[i] - k,) + heaps[i + 1:]

class _Node:
    def __init__(self, heaps, to_move):
        self.heaps, self.to_move = heaps, to_move          # to_move: 0 = us, 1 = opponent
        self.children, self.N, self.W = {}, 0, 0.0
        self.untried = legal_moves(heaps)

def mcts_move(heaps, n_sims, seed, c=1.4):
    rng = np.random.default_rng(seed)
    root = _Node(tuple(heaps), 0)
    for _ in range(n_sims):
        node, path = root, [root]
        while not node.untried and node.children:          # selection
            node = max(node.children.values(),
                       key=lambda ch: ch.W / ch.N + c * np.sqrt(np.log(node.N) / ch.N))
            path.append(node)
        if node.untried:                                   # expansion
            mv = node.untried.pop(int(rng.integers(len(node.untried))))
            child = _Node(apply(node.heaps, mv), 1 - node.to_move)
            node.children[mv] = child
            node = child; path.append(node)
        h, p = node.heaps, node.to_move                    # rollout
        if sum(h) == 0:
            winner = 1 - p                                 # the player who just moved took the last object
        else:
            while sum(h) > 0:
                moves = legal_moves(h)
                h = apply(h, moves[int(rng.integers(len(moves)))])
                p = 1 - p
            winner = 1 - p
        for nd in path:                                    # backup
            nd.N += 1
            if winner == 1 - nd.to_move:                   # the player who moved into nd won
                nd.W += 1
    return max(root.children, key=lambda m: root.children[m].N)
```
The bookkeeping that trips people up is perspective: each node stores wins for the player who moved *into* it, so that its parent,
choosing among children, maximises its own win rate. From $(3, 4, 5)$ only one of the twelve moves wins against perfect play, and
random rollouts are poor judges at first, but UCT concentrates simulations under the moves that keep winning, and the tree eventually
proves the value. Changing $c$ or the simulation budget shows the trade-off between breadth and depth.
:::
:::

:::exercise [hard] Learn a linear model, then plan with CEM
A cart on a frictionless track has state $(x, v)$ and force input $u \in [-1, 1]$; its true (unknown) dynamics are
$x' = x + 0.1v$, $v' = v + 0.1u$. Write `fit_linear_model(transitions)` that fits $s' = A s + B u$ by least squares from a list of
`(s, u, s2)` (with `s`, `s2` arrays of length 2) and returns `(A, B)` with shapes `(2, 2)` and `(2,)`. Then write
`cem_control(A, B, s0, steps, seed)` that runs MPC from `s0` on the **true** system for `steps` steps, planning each step with CEM on the
**learnt** model (horizon 15, 100 samples, 10 elites, 4 iterations, starting each step with standard deviation 1) to minimise $\sum_t x_t^2 + 0.1v_t^2 + 0.01u_t^2$, and
returns the final true state.

```python starter
import numpy as np

def fit_linear_model(transitions):
    pass

def cem_control(A, B, s0, steps, seed):
    rng = np.random.default_rng(seed)
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
data, s = [], np.zeros(2)
for k in range(200):
    u = rng.uniform(-1, 1)
    s2 = np.array([s[0] + 0.1 * s[1], s[1] + 0.1 * u])
    data.append((s.copy(), u, s2)); s = s2
A, B = fit_linear_model(data)
assert np.allclose(A, [[1, 0.1], [0, 1]], atol=1e-8) and np.allclose(B, [0, 0.1], atol=1e-8)
final = cem_control(A, B, np.array([1.0, 0.0]), 80, seed=0)
assert abs(final[0]) < 0.1 and abs(final[1]) < 0.2, f"the cart should come to rest near 0, got {final}"
```

:::hint
Stack rows $[x, v, u]$ into a design matrix $Z$ and solve `np.linalg.lstsq(Z, S2)` for a $3 \times 2$ matrix $\Theta$; then
$A = \Theta_{:2}^\top$ and $B = \Theta_{2}$. For CEM, keep a mean action sequence (warm-started by shifting the previous plan), sample
`mean + std * noise`, clip to $[-1, 1]$, roll all samples through the learnt model at once (states of shape `(N, 2)`), and refit
mean and standard deviation to the 10 lowest-cost sequences.
:::

:::solution
```python
import numpy as np

def fit_linear_model(transitions):
    Z = np.array([[*s, u] for s, u, _ in transitions])
    S2 = np.array([s2 for _, _, s2 in transitions])
    Theta = np.linalg.lstsq(Z, S2, rcond=None)[0]           # shape (3, 2)
    return Theta[:2].T, Theta[2]

def cem_control(A, B, s0, steps, seed):
    rng = np.random.default_rng(seed)
    H, N, n_elite, iters = 15, 100, 10, 4
    s, mean = np.array(s0, float), np.zeros(H)
    for _ in range(steps):
        std = np.ones(H)
        for _ in range(iters):
            U = np.clip(mean + std * rng.normal(size=(N, H)), -1, 1)
            X = np.tile(s, (N, 1)); cost = np.zeros(N)
            for t in range(H):
                X = X @ A.T + np.outer(U[:, t], B)            # learnt model, all samples at once
                cost += X[:, 0] ** 2 + 0.1 * X[:, 1] ** 2 + 0.01 * U[:, t] ** 2
            elite = U[np.argsort(cost)[:n_elite]]
            mean, std = elite.mean(axis=0), elite.std(axis=0) + 1e-3
        u = mean[0]
        s = np.array([s[0] + 0.1 * s[1], s[1] + 0.1 * u])     # the TRUE system moves
        mean = np.append(mean[1:], 0.0)                       # warm start
    return s
```
Because the true dynamics are linear, least squares recovers them exactly from any data that excites both state variables and the
input; with noise or nonlinearity it would give the best linear fit, and the MPC loop's re-planning would absorb the remaining error.
For this linear-quadratic problem the optimal controller is also available in closed form (the linear-quadratic regulator), a good
check on CEM's answer; the point of CEM is that the same code works unchanged with a neural-network model and any cost.
:::
:::

:::summary
- A **model** predicts how the environment responds; **distribution models** give probabilities, **sample models** give one outcome. Tabular models are learnt by counting; continuous ones by regression.
- **Certainty equivalence** plans with the estimated model as if it were true; it squeezes far more out of a small dataset than model-free updates, but treats unexplored actions however its defaults say.
- **Dyna-Q** interleaves acting, direct RL, model learning and planning; each simulated update is an ordinary Q-learning update, and planning cuts the real experience needed by an order of magnitude. Dyna-Q+ and prioritised sweeping handle stale models and focus computation.
- **Monte Carlo tree search** plans at decision time: UCT applies UCB1 at every node, random rollouts replace evaluation functions, and learnt networks (AlphaZero, MuZero) make it superhuman.
- **Model-predictive control** re-plans a short horizon every step with an optimiser such as **CEM** and executes only the first action; with a learnt model it swings up a pendulum from seconds of data.
- The central risk is **model bias**: planners exploit model errors and errors compound over long rollouts. Ensembles, short rollouts, uncertainty and value-equivalent models are the modern answers.
:::
