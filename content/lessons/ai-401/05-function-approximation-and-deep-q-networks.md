---
title: "Function approximation and deep Q-networks"
minutes: 115
objectives:
  - "Derive gradient Monte Carlo and semi-gradient TD for parameterised value functions, and explain why TD is only a semi-gradient"
  - "Design linear features (state aggregation, polynomial and Fourier bases, tile coding) and solve for the TD fixed point with LSTD"
  - "Train a control agent with semi-gradient SARSA and tile coding on a continuous task"
  - "Explain the deadly triad and demonstrate divergence on Baird's counterexample"
  - "Build a deep Q-network from scratch with experience replay, a target network and double-DQN targets, and diagnose its failures"
---

A Q-table for backgammon would need a row for each of about $10^{20}$ positions; one for a game played from screen pixels would
need a row for every possible image. Worse than the memory is the experience: a table learns nothing about a state until it has
visited that very state, and most states will never be visited even once. What we want is **generalisation**: having learnt that
one position is good, the agent should guess that similar positions are good too. The tool is the one you met throughout ai-300:
replace the table by a parameterised function, $\hat v(s, \mathbf w)$ or $\hat q(s, a, \mathbf w)$, and fit it by gradient descent.
Doing this naively breaks the guarantees of the last two lessons, sometimes spectacularly, and the story of deep reinforcement
learning is largely the story of making it work anyway. In 2015 Mnih and colleagues trained a single convolutional network to play
49 classic arcade video games (the Arcade Learning Environment of Bellemare and colleagues) from raw pixels, with one set of hyperparameters: the **deep Q-network** (DQN). By the end of this lesson you will
have built one.

## From tables to functions: gradient MC and semi-gradient TD

Fix a policy $\pi$ and approximate $v_\pi$ by $\hat v(s, \mathbf w)$, with many fewer weights than states. Changing one weight
now changes the value of many states, so we cannot make every state right; we must say which errors matter. The standard
objective is the **mean squared value error**,

$$
\overline{\mathrm{VE}}(\mathbf w) = \sum_s \mu(s)\,\big[v_\pi(s) - \hat v(s, \mathbf w)\big]^2,
$$

where $\mu$ is the **on-policy distribution**, the fraction of time spent in each state when following $\pi$. Errors in states you
rarely visit matter less.

Stochastic gradient descent on $\overline{\mathrm{VE}}$ needs $v_\pi(S_t)$, which we do not have. Any unbiased sample of it, a
target $U_t$, gives an unbiased gradient estimate:

$$
\mathbf w \leftarrow \mathbf w + \alpha\,\big[U_t - \hat v(S_t, \mathbf w)\big]\,\nabla_{\mathbf w}\hat v(S_t, \mathbf w).
$$

With $U_t = G_t$ this is **gradient Monte Carlo**, a true SGD method that converges to a local minimum of $\overline{\mathrm{VE}}$
under the usual step-size conditions. With the TD target $U_t = R_{t+1} + \gamma\hat v(S_{t+1}, \mathbf w)$ it is
**semi-gradient TD(0)**:

$$
\mathbf w \leftarrow \mathbf w + \alpha\,\delta_t\,\nabla_{\mathbf w}\hat v(S_t, \mathbf w),
\qquad \delta_t = R_{t+1} + \gamma\hat v(S_{t+1}, \mathbf w) - \hat v(S_t, \mathbf w).
$$

Why "semi"? The target itself depends on $\mathbf w$, and the update ignores that dependence: it differentiates the prediction but
treats the target as a constant. It is not the gradient of any objective (the "true gradient" of the TD error squared, which also
differentiates the target, gives the **residual-gradient** method, which converges but to worse solutions and needs two independent
samples of the next state). Semi-gradient TD learns faster and online, and with linear functions it is well behaved on-policy, but
we lose the clean SGD guarantee, and the price shows up later in this lesson.

With a table, $\hat v(s, \mathbf w) = w_s$, the gradient is the indicator of state $s$, and both updates reduce exactly to the
tabular methods of lesson 4. Function approximation is a generalisation, not a replacement.

## Linear methods and features

The most studied case is **linear** function approximation: a **feature vector** $\mathbf x(s) \in \mathbb R^d$ describes each
state, and $\hat v(s, \mathbf w) = \mathbf w^\top\mathbf x(s)$, so $\nabla_{\mathbf w}\hat v = \mathbf x(s)$. The quality of the
answer then depends almost entirely on the features. Common choices for a state given by numbers in a box:

| Features | Idea | Notes |
|---|---|---|
| **State aggregation** | group states; one weight per group | piecewise-constant values |
| **Polynomial** | $1, s, s^2, \dots$ and products | poor beyond a few dimensions |
| **Fourier basis** | $\cos(\pi\,\mathbf c^\top\mathbf s)$ for integer vectors $\mathbf c$ (Konidaris, Osentoski and Thomas, 2011) | smooth, simple, works well in low dimension |
| **Radial basis functions** | $\exp(-\lVert\mathbf s - \mathbf c_i\rVert^2/2\sigma^2)$ around centres | smooth local generalisation |
| **Tile coding** | several overlapping grids, offset from each other; one binary feature per tile | sparse, fast, the workhorse of classic RL |

For linear semi-gradient TD there is a precise theory. In expectation the update is
$\mathbf w \leftarrow \mathbf w + \alpha(\mathbf b - A\mathbf w)$ with

$$
A = \mathbb E\big[\mathbf x_t(\mathbf x_t - \gamma\mathbf x_{t+1})^\top\big],\qquad \mathbf b = \mathbb E[R_{t+1}\mathbf x_t].
$$

If it converges, it converges to the **TD fixed point** $\mathbf w_{\mathrm{TD}} = A^{-1}\mathbf b$. On-policy, $A$ is positive
definite (Tsitsiklis and Van Roy, 1997), so it does converge, and the answer is within a bounded factor of the best possible linear
fit:

$$
\overline{\mathrm{VE}}(\mathbf w_{\mathrm{TD}}) \le \frac{1}{1 - \gamma}\,\min_{\mathbf w}\overline{\mathrm{VE}}(\mathbf w).
$$

The factor can be large when $\gamma$ is close to 1: bootstrapping from a biased estimate compounds its bias. Monte Carlo finds the
minimum itself, but slowly. Since $A$ and $\mathbf b$ are expectations, you can also estimate them from data and solve directly: that
is **least-squares TD** (LSTD; Bradtke and Barto, 1996), data-efficient and free of step sizes, at $O(d^2)$ memory.

The test below uses a 100-state random walk: from each state the agent jumps 1 to 10 states left or right at random; jumping off
the left end gives $-1$, off the right end $+1$. We compare state aggregation (10 groups of 10) and a 6-term Fourier basis, each
trained by gradient MC and by semi-gradient TD, against the exact values from a linear solve.

```python run
import numpy as np

N, JUMP = 100, 10
# exact values by solving the Bellman equation (gamma = 1, episodic)
P, r = np.zeros((N, N)), np.zeros(N)
for s in range(N):
    for j in list(range(-JUMP, 0)) + list(range(1, JUMP + 1)):
        s2 = s + j
        if s2 < 0:
            r[s] -= 1 / (2 * JUMP)
        elif s2 >= N:
            r[s] += 1 / (2 * JUMP)
        else:
            P[s, s2] += 1 / (2 * JUMP)
v_true = np.linalg.solve(np.eye(N) - P, r)

def features(kind):
    if kind == "aggregation":
        X = np.zeros((N, 10)); X[np.arange(N), np.arange(N) // 10] = 1.0
    else:                                       # Fourier basis on s scaled to [0, 1]
        x = np.arange(N) / (N - 1)
        X = np.cos(np.pi * np.outer(x, np.arange(6)))
    return X

def episodes(rng, n):
    for _ in range(n):
        s, traj = N // 2, []
        while True:
            j = rng.integers(1, JUMP + 1) * (1 if rng.random() < 0.5 else -1)
            s2 = s + j
            if s2 < 0 or s2 >= N:
                traj.append((s, -1.0 if s2 < 0 else 1.0, None)); break
            traj.append((s, 0.0, s2)); s = s2
        yield traj

def train(kind, method, alpha, n_episodes=1000, seed=0):
    X = features(kind); w = np.zeros(X.shape[1]); visits = np.zeros(N)
    for traj in episodes(np.random.default_rng(seed), n_episodes):
        if method == "TD":
            for s, rew, s2 in traj:
                target = rew + (0.0 if s2 is None else X[s2] @ w)
                w += alpha * (target - X[s] @ w) * X[s]
                visits[s] += 1
        else:
            G = traj[-1][1]                    # gamma = 1: every return equals the final reward
            for s, _, _ in traj:
                w += alpha * (G - X[s] @ w) * X[s]
                visits[s] += 1
    mu = visits / visits.sum()
    return np.sqrt(mu @ (X @ w - v_true) ** 2)

def best_fit(kind):                             # the best the features can do (weighted least squares)
    X, visits = features(kind), np.zeros(N)
    for traj in episodes(np.random.default_rng(99), 2000):
        for s, _, _ in traj:
            visits[s] += 1
    mu = visits / visits.sum()
    w = np.linalg.solve(X.T @ (mu[:, None] * X), X.T @ (mu * v_true))
    return np.sqrt(mu @ (X @ w - v_true) ** 2)

for kind, a_mc, a_td in (("aggregation", 0.005, 0.02), ("fourier", 0.001, 0.005)):
    print(f"{kind:12s} best possible {best_fit(kind):.3f}   gradient MC {train(kind, 'MC', a_mc):.3f}   "
          f"semi-gradient TD {train(kind, 'TD', a_td):.3f}")
```

Read the first column first: it is the **representation error**, the best any algorithm could do with these features, found by
weighted least squares against the true values. Aggregation can only draw a staircase and is stuck above 0.05; six Fourier terms can
follow the smooth S-shaped value function almost exactly. The learners sit above that floor because constant step sizes leave the
weights jittering, and Monte Carlo jitters most: every return here is $\pm 1$, a very noisy target, while TD's target averages over
the next state's estimate. Try other step sizes, more episodes, more groups or more Fourier terms.

:::example A semi-gradient TD update by hand
**Problem.** Features $\mathbf x(s) = (1, 0.5)$ and $\mathbf x(s') = (1, 1)$, weights $\mathbf w = (0.2, 0.4)$, $\gamma = 0.9$,
$\alpha = 0.1$. The agent moves from $s$ to $s'$ with reward 1. Apply one semi-gradient TD(0) update and compute the new
values of $s$ and $s'$.

**Plan.** $\hat v(s) = \mathbf w^\top\mathbf x(s)$; $\delta = r + \gamma\hat v(s') - \hat v(s)$; $\mathbf w \mathrel{+}= \alpha\delta\mathbf x(s)$.

**Solution.**

1. $\hat v(s) = 0.2 + 0.2 = 0.4$; $\hat v(s') = 0.2 + 0.4 = 0.6$.
2. $\delta = 1 + 0.9 \cdot 0.6 - 0.4 = 1.14$.
3. $\mathbf w \leftarrow (0.2, 0.4) + 0.1 \cdot 1.14 \cdot (1, 0.5) = (0.314, 0.457)$.
4. New values: $\hat v(s) = 0.314 + 0.2285 = 0.5425$ and $\hat v(s') = 0.314 + 0.457 = 0.771$.

**Check.** The update aimed at $s$, but $\hat v(s')$ rose too, from 0.6 to 0.771, because the states share features. That is
generalisation, and it is also why the target moved: the next time this transition is used, the TD target is larger. Chasing a
target that moves with your own weights is what "semi-gradient" means, and why bootstrapping with function approximation needs care.
:::

## Control with function approximation: tile coding on Mountain Car

For control, approximate action values $\hat q(s, a, \mathbf w)$ and use the SARSA target: **episodic semi-gradient SARSA**,

$$
\mathbf w \leftarrow \mathbf w + \alpha\big[R_{t+1} + \gamma\hat q(S_{t+1}, A_{t+1}, \mathbf w) - \hat q(S_t, A_t, \mathbf w)\big]\nabla_{\mathbf w}\hat q(S_t, A_t, \mathbf w).
$$

The classic test is **Mountain Car** (Moore, 1990): an underpowered car in a valley must reach the top of the right-hand hill. Its
engine is too weak to drive straight up, so it must first back up the left slope to build momentum: the reward ($-1$ per step until
the goal) gives no hint of this, which makes exploration hard. The state is position $x \in [-1.2, 0.5]$ and velocity
$\dot x \in [-0.07, 0.07]$; the actions are full reverse, coast and full throttle; the dynamics are
$\dot x \leftarrow \operatorname{clip}(\dot x + 0.001(a - 1) - 0.0025\cos 3x)$, $x \leftarrow x + \dot x$.

**Tile coding** covers the state space with $n$ grids (**tilings**), each offset by a fraction of a tile. A state activates exactly
one tile per tiling, so $\mathbf x(s)$ is a binary vector with $n$ ones, and $\hat q$ is a sum of $n$ weights. Nearby states share
many tiles and generalise to each other; distant ones share none. Using step size $\alpha/n$ makes one update move the value of the
visited state by a fraction $\alpha$ of the error. Exploration here needs no $\varepsilon$: weights start at 0 while true values are
negative, so the agent is optimistic (lesson 1) and keeps trying actions that have not yet disappointed it.

```python run
import numpy as np

def car_step(x, v, a):
    v = min(max(v + 0.001 * (a - 1) - 0.0025 * np.cos(3 * x), -0.07), 0.07)
    x = x + v
    if x < -1.2:
        x, v = -1.2, 0.0
    return x, v, x >= 0.5

N_TILINGS, TILES = 8, 8
def active_tiles(x, v):
    fx = (x + 1.2) / 1.7 * TILES                 # position in tile units
    fv = (v + 0.07) / 0.14 * TILES
    idx = []
    for t in range(N_TILINGS):
        ox, ov = t / N_TILINGS, (3 * t / N_TILINGS) % 1    # asymmetric offsets
        idx.append(t * (TILES + 1) ** 2 + int(fx + ox) * (TILES + 1) + int(fv + ov))
    return idx

def train(episodes=100, alpha=0.5, seed=0):
    rng = np.random.default_rng(seed)
    w = np.zeros((3, N_TILINGS * (TILES + 1) ** 2))
    step = alpha / N_TILINGS
    lengths = []
    def act(f):
        q = w[:, f].sum(axis=1)
        return int(rng.choice(np.flatnonzero(q == q.max())))
    for ep in range(episodes):
        x, v = rng.uniform(-0.6, -0.4), 0.0
        f = active_tiles(x, v); a = act(f)
        for t in range(1, 10_001):
            x, v, done = car_step(x, v, a)
            if done:
                w[a, f] += step * (-1.0 - w[a, f].sum())
                break
            f2 = active_tiles(x, v); a2 = act(f2)
            w[a, f] += step * (-1.0 + w[a2, f2].sum() - w[a, f].sum())
            f, a = f2, a2
        lengths.append(t)
    return lengths, w

lengths, w = train()
print("steps to the goal, episodes 1-5:   ", lengths[:5])
print("steps to the goal, episodes 96-100:", lengths[-5:])
xs = np.linspace(-1.2, 0.49, 7)
print("learnt cost-to-go -max_a q at zero velocity:",
      np.round([-w[:, active_tiles(x, 0.0)].sum(axis=1).max() for x in xs], 0))
```

The first episodes take over a thousand steps of flailing; after a hundred episodes the car swings back and forth and reaches the
top in about 150. The tile-coded table has only $3 \times 8 \times 81 = 1944$ weights for a continuous state space.

:::example Which tiles does a point activate?
**Problem.** On the interval $[0, 1]$, use 2 tilings of 4 tiles each (tile width 0.25). The second tiling is shifted left by half a
tile (0.125). Which tile of each tiling contains $x = 0.30$, and which contains $x = 0.40$? How many features do the two points share?

**Plan.** Tile index in tiling $t$ is $\lfloor x/0.25 + t/2\rfloor$ (shifting the tiling left by $t/2$ tiles is the same as shifting
the point right).

**Solution.**

1. $x = 0.30$: $0.30/0.25 = 1.2$. Tiling 0: $\lfloor 1.2\rfloor = 1$. Tiling 1: $\lfloor 1.7\rfloor = 1$.
2. $x = 0.40$: $0.40/0.25 = 1.6$. Tiling 0: $\lfloor 1.6\rfloor = 1$. Tiling 1: $\lfloor 2.1\rfloor = 2$.
3. They share tile 1 of tiling 0 only: one of their two active features.

**Check.** Points 0.10 apart share one tiling out of two; points 0.01 apart would almost always share both; points more than 0.25
apart share none. The tile width sets the *breadth* of generalisation, and the number of tilings sets its *resolution*: with $n$
tilings, the value function can change in steps of $0.25/n$.
:::

## The deadly triad

Everything so far was on-policy. Q-learning is off-policy, so the natural next step is "Q-learning with a function approximator".
Sometimes it diverges: the weights grow without bound, even though the problem is trivial. Sutton and Barto name the cause the
**deadly triad**: instability can arise whenever all three of these are combined, and is guaranteed not to with any two.

1. **Function approximation** (generalising across states),
2. **bootstrapping** (TD targets built from current estimates),
3. **off-policy training** (updating on a distribution of states other than the target policy's own).

Baird (1995) gave a seven-state counterexample. Six "upper" states each have value $2w_i + w_8$, and a seventh has value
$w_7 + 2w_8$. All rewards are zero, so the true value function is zero, which the features represent exactly with
$\mathbf w = \mathbf 0$. The target policy always moves to state 7; the behaviour policy visits all states uniformly. Running the
*expected* semi-gradient TD update over the uniform state distribution (no sampling noise at all) still diverges:

```python run
import numpy as np

X = np.zeros((7, 8))
for i in range(6):
    X[i, i], X[i, 7] = 2.0, 1.0
X[6, 6], X[6, 7] = 1.0, 2.0
gamma, alpha = 0.99, 0.01

def run(X, sweeps=1000):
    w = np.ones(X.shape[1]); w[min(6, X.shape[1] - 1)] = 10.0
    norms = []
    for k in range(sweeps):
        v = X @ w
        delta = gamma * v[6] - v            # target policy: every state moves to state 7, reward 0
        w = w + alpha / 7 * X.T @ delta      # expected update, uniform (off-policy) state weighting
        norms.append(np.linalg.norm(w))
    return norms

n = run(X)
print("Baird features, ||w|| after 1, 100, 500, 1000 sweeps:", [round(float(n[i]), 1) for i in (0, 99, 499, 999)])

def spectral_radius(X):
    """The expected update is linear, w <- M w; it converges iff every eigenvalue of M has modulus < 1."""
    d = X.shape[1]
    target = np.zeros((7, d)); target[:, :] = gamma * X[6]          # every state's target is gamma * v(state 7)
    M = np.eye(d) + alpha / 7 * X.T @ (target - X)
    return np.abs(np.linalg.eigvals(M)).max()
print(f"spectral radius of the update: Baird features {spectral_radius(X):.6f}, "
      f"tabular features {spectral_radius(np.eye(7)):.6f}")
```

Because the expected update is linear, $\mathbf w \leftarrow M\mathbf w$, its fate is decided by the eigenvalues of $M$: with
Baird's features one has modulus above 1, so the weights grow exponentially from almost any start; with tabular features (no
generalisation) all are below 1 and the weights converge to the true answer, zero (slowly, since $1 - \gamma$ is small). With Baird's features, raising $w_8$ to reduce the
error in state 7 raises all six upper states too, and since the update weights those six states by the off-policy distribution
while their own TD targets all point at state 7, the corrections keep overshooting. Remedies include gradient-TD methods that
descend a true objective (GTD2 and TDC, Sutton and colleagues, 2009), emphatic TD, and, in deep RL, a set of engineering
stabilisers: the subject of the next section.

## Deep Q-networks

DQN is Q-learning with a neural network $\hat q(s, \cdot\,; \theta)$ that outputs one value per action, trained by minimising

$$
L(\theta) = \mathbb E_{(s, a, r, s', d)\sim\mathcal D}\Big[\ell\Big(\underbrace{r + \gamma(1 - d)\max_{a'}\hat q(s', a'; \theta^-)}_{y} - \hat q(s, a; \theta)\Big)\Big].
$$

It has all three triad ingredients, and two ideas made it stable enough to work:

- **Experience replay** (Lin, 1992). Store transitions $(s, a, r, s', d)$ in a large buffer $\mathcal D$ and train on random
  mini-batches from it. This breaks the strong correlation between consecutive transitions (SGD assumes roughly independent samples),
  reuses each transition many times, and averages over many past behaviours, smoothing the data distribution.
- **A target network** $\theta^-$, a copy of $\theta$ refreshed only every $C$ steps (or updated slowly, $\theta^- \leftarrow
  \tau\theta + (1 - \tau)\theta^-$). The target $y$ then stays still for a while, so each phase of training is ordinary supervised
  regression, instead of a dog chasing its own tail.

Smaller details matter too: the **Huber loss** $\ell$ (quadratic for small errors, linear for large ones, so one huge TD error cannot
produce a huge gradient), an $\varepsilon$ that decays from 1 to a small floor, $(1 - d)$ so that terminal transitions are not
bootstrapped, and, on the arcade games, reward clipping and stacks of four frames to restore the Markov property (lesson 2).

**Double DQN** (van Hasselt, Guez and Silver, 2016) carries lesson 4's fix over: select the next action with the online network and
evaluate it with the target network,

$$
y = r + \gamma(1 - d)\,\hat q\big(s', \arg\max_{a'}\hat q(s', a'; \theta);\ \theta^-\big),
$$

which sharply reduces the overestimation that plain DQN suffers.

Below is a complete DQN in NumPy, with the two-layer ReLU network and Adam optimiser of ai-300 written out. The task is an
$8 \times 8$ room split by a wall with a single gap at the left; the input is the agent's $(row, column)$ scaled to $[-1, 1]$, so the
network must generalise across positions, and the value function is not smooth (cells just above and below the wall are far apart).
Episodes start in a random cell and are truncated after 100 steps. Training takes 6,000 environment steps; give it a few seconds.

```python run
import numpy as np
from collections import deque

N, GOAL = 8, (7, 7)
WALL = {(3, c) for c in range(1, N)}                  # gap at column 0
MOVES = [(-1, 0), (0, 1), (1, 0), (0, -1)]

def step(s, a):
    r, c = s[0] + MOVES[a][0], s[1] + MOVES[a][1]
    if not (0 <= r < N and 0 <= c < N) or (r, c) in WALL:
        r, c = s
    return (r, c), -1.0, (r, c) == GOAL

def feat(s):
    return np.array([s[0], s[1]]) / (N - 1) * 2 - 1

class MLP:
    """Fully connected ReLU network with a hand-written backward pass and Adam."""
    def __init__(self, sizes, rng):
        self.W = [rng.normal(0, np.sqrt(2 / m), (m, n)) for m, n in zip(sizes[:-1], sizes[1:])]
        self.b = [np.zeros(n) for n in sizes[1:]]
        self.m = [np.zeros_like(p) for p in self.W + self.b]
        self.v = [np.zeros_like(p) for p in self.W + self.b]
        self.t = 0
    def forward(self, x):
        self.h = [x]
        for i, (W, b) in enumerate(zip(self.W, self.b)):
            x = x @ W + b
            if i < len(self.W) - 1:
                x = np.maximum(x, 0)
            self.h.append(x)
        return x
    def backward(self, g):                            # g = dLoss/dOutput
        gW, gb = [], []
        for i in range(len(self.W) - 1, -1, -1):
            gW.insert(0, self.h[i].T @ g); gb.insert(0, g.sum(axis=0))
            if i > 0:
                g = (g @ self.W[i].T) * (self.h[i] > 0)
        return gW + gb
    def adam(self, grads, lr=1e-3, b1=0.9, b2=0.999):
        self.t += 1
        for p, g, m, v in zip(self.W + self.b, grads, self.m, self.v):
            m *= b1; m += (1 - b1) * g
            v *= b2; v += (1 - b2) * g * g
            p -= lr * (m / (1 - b1**self.t)) / (np.sqrt(v / (1 - b2**self.t)) + 1e-8)
    def load(self, other):
        self.W = [w.copy() for w in other.W]; self.b = [b.copy() for b in other.b]

def shortest():                                       # BFS distances, for evaluation only
    d, q = {GOAL: 0}, deque([GOAL])
    while q:
        s = q.popleft()
        for dr, dc in MOVES:
            n = (s[0] + dr, s[1] + dc)
            if 0 <= n[0] < N and 0 <= n[1] < N and n not in WALL and n not in d:
                d[n] = d[s] + 1; q.append(n)
    return d
DIST = shortest()
STARTS = [s for s in DIST if s != GOAL]

def evaluate(net):
    solved, extra = 0, 0
    for s0 in STARTS:
        s = s0
        for t in range(1, 101):
            s, _, done = step(s, int(net.forward(feat(s)[None])[0].argmax()))
            if done:
                break
        if done:
            solved += 1; extra += t - DIST[s0]
    return solved / len(STARTS), extra

def dqn(total_steps=6000, gamma=0.95, batch=64, target_every=250, seed=1):
    rng = np.random.default_rng(seed)
    net, target = MLP([2, 64, 64, 4], rng), MLP([2, 64, 64, 4], rng)
    target.load(net)
    cap = 10_000                                      # replay buffer as preallocated arrays
    S, A, Rw, S2, D = np.zeros((cap, 2)), np.zeros(cap, int), np.zeros(cap), np.zeros((cap, 2)), np.zeros(cap)
    n, t_ep = 0, 0
    s = STARTS[rng.integers(len(STARTS))]
    rows = np.arange(batch)
    for t in range(1, total_steps + 1):
        eps = max(0.05, 1 - t / (0.5 * total_steps))  # linear decay to 0.05
        a = int(rng.integers(4)) if rng.random() < eps else int(net.forward(feat(s)[None])[0].argmax())
        s2, r, done = step(s, a)
        i = n % cap
        S[i], A[i], Rw[i], S2[i], D[i] = feat(s), a, r, feat(s2), done
        n += 1; t_ep += 1
        s = s2
        if done or t_ep == 100:                       # termination or truncation
            s, t_ep = STARTS[rng.integers(len(STARTS))], 0
        if n >= 200:
            idx = rng.integers(0, min(n, cap), batch)
            a_next = net.forward(S2[idx]).argmax(axis=1)              # double DQN: online net selects...
            q_next = target.forward(S2[idx])[rows, a_next]            # ...target net evaluates
            y = Rw[idx] + gamma * (1 - D[idx]) * q_next
            q = net.forward(S[idx])
            err = q[rows, A[idx]] - y
            g = np.zeros_like(q)
            g[rows, A[idx]] = np.clip(err, -1, 1) / batch             # gradient of the Huber loss
            net.adam(net.backward(g))
        if t % target_every == 0:
            target.load(net)
        if t % 1500 == 0:
            frac, extra = evaluate(net)
            print(f"step {t:5d}  eps={eps:.2f}  greedy policy reaches the goal from {frac:.0%} of cells, "
                  f"{extra} extra steps in total")
    return net

net = dqn()
grid = np.full((N, N), " ")
for s in STARTS:
    grid[s] = "^>v<"[int(net.forward(feat(s)[None])[0].argmax())]
for s in WALL: grid[s] = "#"
grid[GOAL] = "G"
print("\n".join("".join(row) for row in grid))
```

By the end the greedy policy routes every cell through the gap with no wasted steps, from a network that never saw a table. Change
`seed` and you will find that some runs need longer: deep RL results vary a lot between seeds, which is why papers (and your project)
must report several.

:::example DQN and double-DQN targets by hand
**Problem.** One sampled transition has $r = -1$, $d = 0$, $\gamma = 0.9$. For the next state the online network outputs
$\hat q(s', \cdot\,; \theta) = (2.0, 3.5, 1.0)$ and the target network $\hat q(s', \cdot\,; \theta^-) = (2.5, 1.5, 3.0)$. Compute the
DQN and double-DQN targets.

**Plan.** DQN maximises the target network's outputs; double DQN takes the argmax of the online network and reads that action's value
from the target network.

**Solution.**

1. DQN: $\max(2.5, 1.5, 3.0) = 3.0$, so $y = -1 + 0.9 \cdot 3.0 = 1.7$.
2. Double DQN: the online network's best action is action 2 (value 3.5); the target network values it at 1.5, so
   $y = -1 + 0.9 \cdot 1.5 = 0.35$.

**Check.** The two networks disagree about which action is best, a sign that at least one is wrong. DQN takes the most optimistic
number anywhere; double DQN takes an action someone believes in and asks the other network for a second opinion, which gives a
smaller target. If $d = 1$ both targets would be just $r = -1$.
:::

:::aside Rainbow and what came after
Hessel and colleagues (2018) combined six improvements in one agent, **Rainbow**: double DQN; **prioritised replay** (sample
transitions with large TD error more often; Schaul and colleagues, 2016); **dueling networks** (separate value and advantage
streams, $\hat q = \hat v + \hat a - \operatorname{mean}\hat a$; Wang and colleagues, 2016); **n-step returns** (lesson 4);
**distributional RL** (learn the whole distribution of returns, not its mean; Bellemare, Dabney and Munos, 2017); and **noisy
networks** for exploration. Each helps; together they reach DQN's final arcade-game score with a fraction of the data. For continuous
actions, where $\max_{a'}$ is not a lookup, the actor-critic methods of the next lesson take over.
:::

### Diagnosing a deep Q-learning agent

| Symptom | Likely cause | What to try |
|---|---|---|
| Q-values grow without bound | divergence from the triad; target net updated too often; terminal states bootstrapped | slower target updates, check `(1 - done)`, smaller learning rate, double DQN |
| Q-values far above any achievable return | maximisation bias | double DQN; compare with Monte Carlo returns of the greedy policy |
| Return rises then collapses | catastrophic forgetting as the buffer fills with good-policy data | larger buffer, lower learning rate, keep some exploration |
| No learning at all | reward never seen (exploration), wrong sign, inputs unscaled | log the rewards of random play, normalise inputs, check one transition by hand |
| Works on one seed only | ordinary variance | run 5 or more seeds and report means and spread |

Always log the average predicted $Q$, the TD error, the episode return of the greedy policy (evaluated separately with
$\varepsilon \approx 0$), and the fraction of exploratory actions.

:::warning Common mistakes
1. **Backpropagating through the target.** The target $y$ must be a constant in the loss. In an autodiff framework compute it
   without gradients (or from a separate target network); in NumPy, simply do not differentiate it.
2. **Updating every action's output.** Only the output of the action actually taken has a target; the loss gradient for the other
   outputs is zero. Filling them with targets computed from the network itself biases learning.
3. **Forgetting `(1 - done)`, or applying it to truncations.** Terminal transitions must not bootstrap; time-limit truncations must.
4. **Sampling the replay buffer before it holds enough data.** Early mini-batches of near-identical transitions overfit. Wait for a
   warm-up of a few hundred or thousand transitions.
5. **Unscaled inputs.** Raw positions in the hundreds or pixel values in $[0, 255]$ saturate or explode a network. Scale to about $[-1, 1]$.
6. **Assuming convergence guarantees.** None of the tabular guarantees survive the deadly triad. Monitor for divergence.
:::

:::quiz Quick check
- q: "Why is TD(0) with function approximation called a semi-gradient method?"
  options: ["It differentiates the prediction but treats the bootstrapped target as a constant, although the target depends on the weights", "It uses only half of the gradient to stay stable", "It needs two independent samples of the next state", "It computes the gradient of the mean squared value error exactly"]
  answer: A
  solution: |
    1. The target $R + \gamma\hat v(S', \mathbf w)$ depends on $\mathbf w$, but the update uses only $\nabla\hat v(S, \mathbf w)$, ignoring the target's dependence: **A**.
    2. B is not what the name means. C describes the residual-gradient method, which differentiates the target too. D describes gradient Monte Carlo (in expectation), not TD.
- q: "With 8 tilings, how many components of a tile-coding feature vector are 1 for any state?"
  options: ["8", "1", "64", "It depends on the state"]
  answer: A
  solution: |
    1. Each tiling partitions the space, so every state lies in exactly one tile of each tiling.
    2. With 8 tilings exactly 8 features are active: **A**. That is why the step size is often written as $\alpha/8$.
    3. B would be a single grid; C confuses the number of tiles per tiling with active features; D is false for tile coding.
- q: "Which combinations can lead to divergence according to the deadly triad? Select all that apply."
  type: multi
  options: ["Linear function approximation, bootstrapping and off-policy updates together", "Q-learning with a deep network trained on a replay buffer", "Tabular Q-learning", "On-policy gradient Monte Carlo with linear features"]
  answer: [A, B]
  solution: |
    1. A has all three ingredients: Baird's counterexample is exactly this case.
    2. B: Q-learning bootstraps and is off-policy, and a network approximates; replay data is also off-policy. DQN's target networks and replay reduce but do not remove the danger.
    3. C has no function approximation: tabular Q-learning converges.
    4. D has neither bootstrapping nor off-policy training; gradient MC is true SGD.
- q: "In double DQN, which network chooses the next action and which evaluates it?"
  options: ["The online network chooses, the target network evaluates", "The target network chooses and evaluates", "The online network chooses and evaluates", "The target network chooses, the online network evaluates"]
  answer: A
  solution: |
    1. Double DQN uses $\arg\max_{a'}\hat q(s', a'; \theta)$ from the online network, evaluated as $\hat q(s', \cdot; \theta^-)$ with the target network: **A**.
    2. B is ordinary DQN. C would bootstrap from the network being trained and reintroduce the moving-target problem. D reverses the roles and loses the benefit of the stable target.
:::

## Exercises

:::exercise [easy] Linear semi-gradient TD(0)
Write `linear_td0(w, x, r, x2, done, alpha, gamma)` that applies one semi-gradient TD(0) update to the weight vector `w` (a NumPy
array, updated in place) for linear values $\hat v = \mathbf w^\top\mathbf x$, and returns the TD error. `x` and `x2` are the feature
vectors of the current and next state.

```python starter
import numpy as np

def linear_td0(w, x, r, x2, done, alpha, gamma):
    pass
```

```python tests
import numpy as np
w = np.array([0.2, 0.4])
d = linear_td0(w, np.array([1, 0.5]), 1.0, np.array([1, 1.0]), False, 0.1, 0.9)
assert np.isclose(d, 1.14) and np.allclose(w, [0.314, 0.457])
w = np.zeros(3)
d = linear_td0(w, np.eye(3)[1], 2.0, np.eye(3)[2], True, 0.5, 0.9)
assert np.allclose(w, [0, 1.0, 0]) and d == 2.0, "terminal: no bootstrap; one-hot features give the tabular update"
```

:::solution
```python
import numpy as np

def linear_td0(w, x, r, x2, done, alpha, gamma):
    target = r + (0.0 if done else gamma * w @ x2)
    delta = target - w @ x
    w += alpha * delta * x
    return delta
```
The gradient of $\mathbf w^\top\mathbf x$ with respect to $\mathbf w$ is $\mathbf x$, so the update moves the weights along the
features of the state being updated. With one-hot features this is exactly tabular TD(0). The first test is this lesson's worked
example.
:::
:::

:::exercise [easy] The Huber loss
Write `huber(e, k=1.0)` returning the elementwise Huber loss ($\tfrac12e^2$ if $|e| \le k$, else $k(|e| - \tfrac12k)$) and
`huber_grad(e, k=1.0)` returning its derivative with respect to `e`, for NumPy arrays.

```python starter
import numpy as np

def huber(e, k=1.0):
    pass

def huber_grad(e, k=1.0):
    pass
```

```python tests
import numpy as np
e = np.array([-3.0, -1.0, -0.5, 0.0, 0.5, 2.0])
assert np.allclose(huber(e), [2.5, 0.5, 0.125, 0, 0.125, 1.5])
assert np.allclose(huber_grad(e), [-1, -1, -0.5, 0, 0.5, 1])
h = 1e-6
assert np.allclose((huber(e + h) - huber(e - h)) / (2 * h), huber_grad(e), atol=1e-5), "derivative must match"
assert np.allclose(huber(np.array([4.0]), k=2.0), [6.0])
```

:::solution
```python
import numpy as np

def huber(e, k=1.0):
    a = np.abs(e)
    return np.where(a <= k, 0.5 * e**2, k * (a - 0.5 * k))

def huber_grad(e, k=1.0):
    return np.clip(e, -k, k)
```
The two pieces meet with equal value and slope at $|e| = k$, so the loss is smooth. Its gradient is the error clipped to
$[-k, k]$: small errors are treated as in least squares, but a single huge TD error, common early in training, cannot dominate an
update. That is why the DQN code above computes `np.clip(err, -1, 1)`.
:::
:::

:::exercise [medium] Tile coding in two dimensions
Write `tile_indices(x, y, n_tilings, tiles, low, high)` for a point in the box `low = (xmin, ymin)`, `high = (xmax, ymax)`. Each
tiling is a `tiles x tiles` grid covering the box, extended by one tile so that offsets never fall off the edge; tiling `t` is
shifted by `t / n_tilings` of a tile in $x$ and by `(3 * t / n_tilings) % 1` of a tile in $y$. Return a list of `n_tilings`
distinct integer feature indices in `range(n_tilings * (tiles + 1) ** 2)`.

```python starter
def tile_indices(x, y, n_tilings, tiles, low, high):
    pass
```

```python tests
import numpy as np
lo, hi = (-1.2, -0.07), (0.5, 0.07)
f = tile_indices(-0.5, 0.0, 8, 8, lo, hi)
assert len(f) == 8 and len(set(f)) == 8
assert all(0 <= i < 8 * 81 for i in f)
assert all(i // 81 == t for t, i in enumerate(f)), "tiling t owns the block [t*81, (t+1)*81)"
near = tile_indices(-0.49, 0.001, 8, 8, lo, hi)
far = tile_indices(0.3, -0.06, 8, 8, lo, hi)
assert len(set(f) & set(near)) >= 5, "nearby points share most tiles"
assert len(set(f) & set(far)) == 0, "distant points share none"
assert tile_indices(0.5, 0.07, 8, 8, lo, hi)[-1] < 8 * 81, "the top corner stays in range"
```

:::hint
Scale each coordinate to tile units: `fx = (x - xmin) / (xmax - xmin) * tiles`. For tiling `t`, the column is `int(fx + ox)` and the
row `int(fy + oy)` with the two offsets; then the index is `t * (tiles + 1) ** 2 + col * (tiles + 1) + row`.
:::

:::solution
```python
def tile_indices(x, y, n_tilings, tiles, low, high):
    fx = (x - low[0]) / (high[0] - low[0]) * tiles
    fy = (y - low[1]) / (high[1] - low[1]) * tiles
    out = []
    for t in range(n_tilings):
        ox, oy = t / n_tilings, (3 * t / n_tilings) % 1
        col, row = int(fx + ox), int(fy + oy)
        out.append(t * (tiles + 1) ** 2 + col * (tiles + 1) + row)
    return out
```
Each tiling owns its own block of $(\text{tiles} + 1)^2$ indices, so features never collide. The extra row and column absorb the
offsets: at the top corner `fx = tiles` and `ox < 1`, so `col <= tiles`. Offsetting by different fractions in $x$ and $y$
(displacement $(1, 3)$) avoids the diagonal artefacts that uniform offsets create (Miller and Glanz, 1996, recommend the first odd
integers). Large problems use **hashing** into a fixed-size table instead of a block per tiling.
:::
:::

:::exercise [medium] A replay buffer
Write a class `Replay(capacity, obs_dim, seed)` with `add(s, a, r, s2, done)` and `sample(batch)` returning a tuple of NumPy arrays
`(S, A, R, S2, D)`. Store transitions in preallocated arrays, overwrite the oldest when full (a circular buffer), and sample indices
uniformly with replacement from the filled part. Give it `__len__`.

```python starter
import numpy as np

class Replay:
    def __init__(self, capacity, obs_dim, seed=0):
        pass
```

```python tests
import numpy as np
buf = Replay(5, 2, seed=0)
assert len(buf) == 0
for i in range(3):
    buf.add([i, i], i % 2, float(i), [i + 1, i + 1], i == 2)
assert len(buf) == 3
S, A, R, S2, D = buf.sample(100)
assert S.shape == (100, 2) and A.shape == (100,) and D.dtype == bool
assert set(R.tolist()) <= {0.0, 1.0, 2.0}, "only filled slots may be sampled"
for i in range(3, 12):
    buf.add([i, i], 0, float(i), [i + 1, i + 1], False)
assert len(buf) == 5
_, _, R, _, _ = buf.sample(500)
assert set(R.tolist()) == {7.0, 8.0, 9.0, 10.0, 11.0}, "the oldest transitions are overwritten"
S, _, _, S2, _ = buf.sample(50)
assert np.allclose(S2 - S, 1), "each stored next state is one more than its state"
```

:::hint
Keep `self.n` (total added) and write at `self.n % capacity`. The filled size is `min(self.n, capacity)`; sample with
`self.rng.integers(0, size, batch)`.
:::

:::solution
```python
import numpy as np

class Replay:
    def __init__(self, capacity, obs_dim, seed=0):
        self.cap = capacity
        self.S = np.zeros((capacity, obs_dim)); self.S2 = np.zeros((capacity, obs_dim))
        self.A = np.zeros(capacity, dtype=int); self.R = np.zeros(capacity)
        self.D = np.zeros(capacity, dtype=bool)
        self.n = 0
        self.rng = np.random.default_rng(seed)

    def add(self, s, a, r, s2, done):
        i = self.n % self.cap
        self.S[i], self.A[i], self.R[i], self.S2[i], self.D[i] = s, a, r, s2, done
        self.n += 1

    def __len__(self):
        return min(self.n, self.cap)

    def sample(self, batch):
        idx = self.rng.integers(0, len(self), batch)
        return self.S[idx], self.A[idx], self.R[idx], self.S2[idx], self.D[idx]
```
Preallocated arrays make sampling a single fancy-indexing operation, far faster than a Python list of tuples. The circular write
means memory is fixed and old experience from early, poor policies is gradually forgotten. Storing `done` as a boolean and turning it
into `1 - done` in the target is the usual convention.
:::
:::

:::exercise [hard] DQN and double-DQN targets for a batch
Write `dqn_targets(r, done, q_next_online, q_next_target, gamma, double)` where `r` and `done` have shape `(B,)` and the two `q_next`
arrays have shape `(B, A)`: the online and target networks' outputs at the next states. Return the targets $y$ of shape `(B,)` for DQN
(`double=False`) or double DQN (`double=True`). Then write `td_loss_grad(q, a, y)` that, for the online outputs `q` of shape `(B, A)`
at the current states and taken actions `a`, returns the gradient of the mean Huber loss (with $k = 1$) with respect to `q`.

```python starter
import numpy as np

def dqn_targets(r, done, q_next_online, q_next_target, gamma, double):
    pass

def td_loss_grad(q, a, y):
    pass
```

```python tests
import numpy as np
r = np.array([-1.0, 0.0]); done = np.array([False, True])
qo = np.array([[2.0, 3.5, 1.0], [9.0, 9.0, 9.0]])
qt = np.array([[2.5, 1.5, 3.0], [7.0, 7.0, 7.0]])
assert np.allclose(dqn_targets(r, done, qo, qt, 0.9, False), [1.7, 0.0])
assert np.allclose(dqn_targets(r, done, qo, qt, 0.9, True), [0.35, 0.0])
q = np.array([[1.0, 5.0, 0.0], [0.0, 0.2, 0.0]])
g = td_loss_grad(q, np.array([1, 1]), np.array([2.0, 0.0]))
assert np.allclose(g, [[0, 0.5, 0], [0, 0.1, 0]]), "error 3 is clipped to 1, error 0.2 is kept; divide by B = 2"
rng = np.random.default_rng(0)
q = rng.normal(size=(4, 3)); a = rng.integers(0, 3, 4); y = rng.normal(size=4) * 3
def loss(q):
    e = q[np.arange(4), a] - y
    return np.mean(np.where(np.abs(e) <= 1, 0.5 * e**2, np.abs(e) - 0.5))
num = np.zeros_like(q)
for i in range(4):
    for j in range(3):
        d = np.zeros_like(q); d[i, j] = 1e-6
        num[i, j] = (loss(q + d) - loss(q - d)) / 2e-6
assert np.allclose(num, td_loss_grad(q, a, y), atol=1e-6), "must match a numerical gradient"
```

:::hint
For double DQN, `a_star = q_next_online.argmax(axis=1)` and the bootstrap value is `q_next_target[np.arange(B), a_star]`. For the
gradient, only the entries `q[i, a[i]]` get a nonzero value, equal to `clip(q[i, a[i]] - y[i], -1, 1) / B`.
:::

:::solution
```python
import numpy as np

def dqn_targets(r, done, q_next_online, q_next_target, gamma, double):
    B = len(r)
    if double:
        a_star = q_next_online.argmax(axis=1)
        boot = q_next_target[np.arange(B), a_star]
    else:
        boot = q_next_target.max(axis=1)
    return r + gamma * (1.0 - done) * boot

def td_loss_grad(q, a, y):
    B = len(y)
    g = np.zeros_like(q)
    rows = np.arange(B)
    g[rows, a] = np.clip(q[rows, a] - y, -1.0, 1.0) / B
    return g
```
The targets are constants: they depend on the next states only, through networks that are not being differentiated. The gradient is
nonzero only for the actions actually taken, because the loss only compares those outputs with targets. Feeding this gradient into the
network's backward pass is exactly the training step of the DQN code above. The numerical check confirms both the clipping and the
division by the batch size.
:::
:::

:::exercise [hard] Least-squares TD
Write `lstd(transitions, features, gamma, reg=1e-6)` that estimates the TD fixed point directly. `transitions` is a list of
`(s, r, s2)` with `s2 = None` for a terminal transition; `features(s)` returns a NumPy vector. Build
$A = \sum_t \mathbf x_t(\mathbf x_t - \gamma\mathbf x_{t+1})^\top$ (with $\mathbf x_{t+1} = \mathbf 0$ at termination) and
$\mathbf b = \sum_t r_t\mathbf x_t$, and return $\mathbf w = (A + \text{reg}\,I)^{-1}\mathbf b$. The tests check that with one-hot
features LSTD returns the **certainty-equivalence** values: the exact values of the empirical MDP estimated from the same data.

```python starter
import numpy as np

def lstd(transitions, features, gamma, reg=1e-6):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
data = []
for _ in range(40):
    s = 2
    while True:
        s2 = s + (1 if rng.random() < 0.6 else -1)
        if s2 < 0 or s2 > 4:
            data.append((s, 1.0 if s2 > 4 else 0.0, None)); break
        data.append((s, 0.0, s2)); s = s2
onehot = lambda s: np.eye(5)[s]
w = lstd(data, onehot, 0.9)
# certainty equivalence: empirical transition matrix and mean rewards
C = np.zeros((5, 5)); Rs = np.zeros(5); n = np.zeros(5)
for s, r, s2 in data:
    n[s] += 1; Rs[s] += r
    if s2 is not None:
        C[s, s2] += 1
P_hat = C / n[:, None]; r_hat = Rs / n
v_ce = np.linalg.solve(np.eye(5) - 0.9 * P_hat, r_hat)
assert np.allclose(w, v_ce, atol=1e-4), (w, v_ce)
w2 = lstd(data, lambda s: np.array([1.0, s / 4]), 0.9)
assert w2.shape == (2,) and w2[1] > 0, "with linear features, value should increase towards the rewarding end"
```

:::hint
Accumulate `A += np.outer(x, x - gamma * x2)` and `b += r * x`, with `x2 = np.zeros_like(x)` when `s2 is None`, then
`np.linalg.solve(A + reg * np.eye(d), b)`.
:::

:::solution
```python
import numpy as np

def lstd(transitions, features, gamma, reg=1e-6):
    d = len(features(transitions[0][0]))
    A = np.zeros((d, d)); b = np.zeros(d)
    for s, r, s2 in transitions:
        x = features(s)
        x2 = np.zeros(d) if s2 is None else features(s2)
        A += np.outer(x, x - gamma * x2)
        b += r * x
    return np.linalg.solve(A + reg * np.eye(d), b)
```
Semi-gradient TD's expected update is $\alpha(\mathbf b - A\mathbf w)$, so its fixed point solves $A\mathbf w = \mathbf b$; LSTD forms
sample estimates of $A$ and $\mathbf b$ and solves once, with no step size and no waiting. With one-hot features the equation for
state $s$ reads $n_s w_s - \gamma\sum_{s'}C_{ss'}w_{s'} = \sum r$, which, divided by the visit count $n_s$, is the Bellman equation
of the empirical MDP: LSTD and batch TD both converge to the certainty-equivalence estimate described in lesson 4. The cost is
$O(d^2)$ per transition and $O(d^3)$ for the solve, fine for hundreds of features and impractical for a neural network's millions.
:::
:::

:::summary
- **Function approximation** replaces tables by $\hat v(s, \mathbf w)$ or $\hat q(s, a, \mathbf w)$ so that experience generalises; the objective is the $\mu$-weighted value error.
- **Gradient Monte Carlo** is true SGD; **semi-gradient TD** treats its bootstrapped target as constant, learns faster, and with linear features on-policy converges to the **TD fixed point** $A^{-1}\mathbf b$, which **LSTD** computes directly.
- **Features** decide what can be learnt: state aggregation, polynomial and Fourier bases, RBFs and **tile coding** (sparse, overlapping grids); semi-gradient SARSA with tile coding solves Mountain Car.
- The **deadly triad**, function approximation plus bootstrapping plus off-policy training, can diverge even with exact expected updates, as Baird's counterexample shows.
- **DQN** stabilises deep Q-learning with **experience replay**, a **target network**, the Huber loss and $\varepsilon$ decay; **double DQN** decouples action selection from evaluation to curb overestimation.
- Deep RL is fragile: log $Q$-values, TD errors and greedy returns, check terminal handling, and always compare several seeds.
:::
