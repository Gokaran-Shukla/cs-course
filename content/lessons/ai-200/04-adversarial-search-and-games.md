---
title: "Adversarial search and games"
minutes: 80
objectives:
  - "Formulate a two-player, zero-sum, perfect-information game as states, players, actions, a terminal test and a utility function"
  - "Compute minimax values and optimal moves, and solve small games such as tic-tac-toe completely"
  - "Implement alpha-beta pruning, trace it by hand, and explain how move ordering affects how much it prunes"
  - "Build real-time players with a depth cutoff and a weighted evaluation function, and recognise the horizon effect"
  - "Extend minimax to games of chance with expectiminimax, and describe Monte Carlo tree search"
---

You are playing a game with a friend. There are 21 matches on the table; you take turns removing
one, two or three of them, and whoever takes the last match wins. You go first. How many should
you take? Unlike the puzzles of the last two lessons, there is now someone on the other side of
the table, choosing moves to make *you* lose. A plan of the form "first do this, then that" is
useless, because you do not control half of the moves. You need a **strategy**: an answer for
every reply your opponent might make. This lesson shows how a program can compute such
strategies, why the same idea let IBM's Deep Blue beat the world chess champion in 1997, and the
trick, alpha-beta pruning, that lets it look twice as far ahead for the same effort. (The answer
for the matches: take one. You will see why.)

## Games as search problems

The games in this lesson are **two-player**, **turn-taking**, **deterministic** and of
**perfect information** (both players see the whole state: chess, Go, draughts, tic-tac-toe,
Connect Four, but not poker). They are also **zero-sum**: what one player wins the other loses,
so a single number can score an outcome. We call the players **MAX** (who moves first and wants
a high score) and **MIN** (who wants a low one). A game is defined by:

- $S_0$, the **initial state**;
- $\textsc{ToMove}(s)$, the player whose turn it is in $s$;
- $\textsc{Actions}(s)$ and $\textsc{Result}(s, a)$, as in search;
- $\textsc{IsTerminal}(s)$, the **terminal test**: is the game over?
- $\textsc{Utility}(s, p)$, the final score for player $p$ in a terminal state $s$; for
  tic-tac-toe, $+1$ for a win, $-1$ for a loss and $0$ for a draw.

The states and moves form a **game tree** whose levels alternate between MAX and MIN; a level of
one player's moves is called a **ply**, so a "move" in chess (white then black) is two plies.
Game trees are big. Tic-tac-toe has 549,946 nodes in its full tree (most positions are reached by
many move orders), but only 5,478 distinct positions. Chess has an average branching factor of
about 35 and games of about 80 plies, so its tree has around $35^{80} \approx 10^{123}$ nodes.
No program will ever explore it all.

## Minimax

Define the **minimax value** of a state as the utility (for MAX) of the terminal state that is
reached if *both players play optimally* from there on:

$$
\textsc{Minimax}(s) =
\begin{cases}
\textsc{Utility}(s, \text{MAX}) & \text{if } \textsc{IsTerminal}(s) \\
\max_{a} \textsc{Minimax}(\textsc{Result}(s, a)) & \text{if } \textsc{ToMove}(s) = \text{MAX} \\
\min_{a} \textsc{Minimax}(\textsc{Result}(s, a)) & \text{if } \textsc{ToMove}(s) = \text{MIN}
\end{cases}
$$

MAX's optimal move is the action leading to the child with the highest minimax value. The
recursion is a depth-first walk of the game tree, so its time is $O(b^m)$ and its memory $O(bm)$
for branching factor $b$ and maximum depth $m$.

Tic-tac-toe is small enough to solve completely. With **memoisation** (`functools.lru_cache`,
as in dsa-231's dynamic programming), each of the 5,478 positions is evaluated once:

```python run
from functools import lru_cache

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

def winner(b):
    for i, j, k in LINES:
        if b[i] != "." and b[i] == b[j] == b[k]:
            return b[i]
    return None

def to_move(b):
    return "X" if b.count("X") == b.count("O") else "O"     # X (MAX) always starts

@lru_cache(maxsize=None)
def minimax(b):
    w = winner(b)
    if w is not None:
        return 1 if w == "X" else -1
    if "." not in b:
        return 0                                             # draw
    p = to_move(b)
    values = [minimax(b[:i] + p + b[i + 1:]) for i in range(9) if b[i] == "."]
    return max(values) if p == "X" else min(values)

def show(b):
    print("\n".join(" ".join(b[r:r + 3]) for r in (0, 3, 6)))

print("value of the empty board:", minimax("........."))
print("distinct positions evaluated:", minimax.cache_info().currsize)

b = "X.O.O...X"                  # X to move: where must X play?
show(b)
for i in range(9):
    if b[i] == ".":
        print("X plays", i, "-> value", minimax(b[:i] + "X" + b[i + 1:]))
```

The empty board has value 0: with perfect play tic-tac-toe is a draw, as every child discovers
eventually. In the second position O threatens the diagonal 2-4-6, so square 6 is forced, and it
turns out to be more than a defence: it also makes two threats at once (the column 0-3-6 and the
row 6-7-8), O can block only one, and X wins. Every other move loses. Minimax "sees" all this by
assuming MIN will always choose the reply that is worst for MAX.

:::example Solving the matches game
**Problem.** Matches: 21 on the table, each turn take 1, 2 or 3, whoever takes the last match
wins. Which positions are wins for the player to move, and what is the winning move from 21?

**Plan.** The game is symmetric, so use the **negamax** form of minimax: the value of a position
*for the player to move* is the maximum over moves of *minus* the value for the opponent. A
position with no matches left is a loss for the player to move (the opponent took the last one).

**Solution.**

1. Base case: `value(0) = -1`.
2. Recursive case: `value(n) = max(-value(n - k))` over legal `k` in 1, 2, 3.
3. Memoise and tabulate.

```python run
from functools import lru_cache

@lru_cache(maxsize=None)
def value(n):
    """+1 if the player to move can force a win with n matches left, else -1."""
    if n == 0:
        return -1
    return max(-value(n - k) for k in (1, 2, 3) if k <= n)

losing = [n for n in range(0, 30) if value(n) == -1]
print("losing positions for the player to move:", losing)
n = 21
wins = [k for k in (1, 2, 3) if k <= n and value(n - k) == -1]
print(f"from {n}, take {wins} to leave your opponent a losing position")
```

**Check.** The losing positions are exactly the multiples of 4. From a multiple of 4, whatever you
take (1 to 3), your opponent takes the rest of a group of 4 and lands on the next multiple of 4,
all the way down to 0. From 21, taking 1 leaves 20, a multiple of 4, so you win. The program
found a strategy that a mathematician would prove with this exact argument; minimax computes the
proof by exhaustion.
:::

## Alpha-beta pruning

Minimax looks at every node, but many of them cannot matter. **Alpha-beta pruning** returns
exactly the same value as minimax while skipping branches that cannot influence the decision. It
carries two numbers down the tree:

- $\alpha$: the best value MAX can already guarantee somewhere on the path to the root
  (initially $-\infty$);
- $\beta$: the best (lowest) value MIN can already guarantee on that path (initially $+\infty$).

At a MIN node, as soon as its value drops to $\alpha$ or below, MAX above will never choose it
(MAX already has something at least as good), so the remaining children are **pruned**.
Symmetrically, at a MAX node, once its value reaches $\beta$ or above, MIN will avoid it.

```text
                       MAX            value 3
           ┌────────────┼────────────┐
          MIN          MIN          MIN
          =3          <=2           =2
        ┌──┼──┐     ┌──┼──┐      ┌──┼──┐
        3 12  8     2  x  x     14  5  2
                       (4, 6 pruned)
```

This is the textbook example from Russell and Norvig. After the first MIN node, MAX knows it can
get 3, so $\alpha = 3$. At the second MIN node the first leaf is 2: MIN can force at most 2 here,
which is worse for MAX than 3, so the leaves 4 and 6 are never examined.

```python run
import math

def alphabeta(node, maximizing, alpha=-math.inf, beta=math.inf, depth=0, log=None):
    if not isinstance(node, list):                   # a leaf: its utility
        log.append(node)
        return node
    if maximizing:
        value = -math.inf
        for i, child in enumerate(node):
            value = max(value, alphabeta(child, False, alpha, beta, depth + 1, log))
            if value >= beta:
                print("  " * depth + f"MAX node: {value} >= beta={beta}, prune {node[i + 1:]}")
                return value
            alpha = max(alpha, value)
    else:
        value = math.inf
        for i, child in enumerate(node):
            value = min(value, alphabeta(child, True, alpha, beta, depth + 1, log))
            if value <= alpha:
                print("  " * depth + f"MIN node: {value} <= alpha={alpha}, prune {node[i + 1:]}")
                return value
            beta = min(beta, value)
    return value

tree = [[3, 12, 8], [2, 4, 6], [14, 5, 2]]
seen = []
print("value:", alphabeta(tree, True, log=seen))
print("leaves examined:", seen, f"({len(seen)} of 9)")
```

:::example Tracing alpha-beta by hand
**Problem.** Trace alpha-beta on the tree above and explain why the third MIN node is *not* cut
off after its first leaf.

**Plan.** Track the $[\alpha, \beta]$ window passed into each node, and compare each new value
with the window.

**Solution.**

1. Root (MAX), window $[-\infty, \infty]$. First child MIN gets $[-\infty, \infty]$.
2. First MIN node: leaf 3 sets its value to 3 and $\beta = 3$; leaves 12 and 8 do not lower it.
   It returns 3. Back at the root, $\alpha = 3$.
3. Second MIN node, window $[3, \infty]$. Leaf 2 gives value 2, and $2 \le \alpha = 3$: MAX will
   never come here, so stop. Leaves 4 and 6 are pruned. Return 2; the root keeps $\alpha = 3$.
4. Third MIN node, window $[3, \infty]$. Leaf 14: value 14, still above 3, no cut; $\beta = 14$.
   Leaf 5: value 5, above 3, no cut. Leaf 2: value 2, which is $\le \alpha$, but there is
   nothing left to prune. Return 2.
5. Root value: $\max(3, 2, 2) = 3$.

**Check.** The program prints value 3 after seeing 7 of the 9 leaves. The third MIN node could not
be cut early because its first leaves (14, then 5) were *better* than 3 for MAX: until a leaf at
or below $\alpha$ appears, the node might still be MAX's best choice. Had its children come in the
order 2, 5, 14, alpha-beta would have pruned after the first. Order matters.
:::

**How much does it save?** It depends entirely on the order in which children are examined. In
the worst order alpha-beta prunes nothing. With **perfect ordering**, best move first at every
node, Donald Knuth and Ronald Moore showed in 1975 that it examines only about $b^{m/2}$ leaves
instead of $b^m$. That is, alpha-beta can search **twice as deep** in the same time. With random
order it examines roughly $b^{3m/4}$.

```python run
import numpy as np

rng = np.random.default_rng(1)
b, d = 5, 6                                  # branching factor 5, depth 6: 15,625 leaves
leaves = rng.integers(-50, 51, size=b**d)

# true minimax value of every node, level by level (used only to order moves "perfectly")
levels = [None] * (d + 1)
levels[d] = leaves.astype(float)
for depth in range(d - 1, -1, -1):
    kids = levels[depth + 1].reshape(-1, b)
    levels[depth] = kids.max(axis=1) if depth % 2 == 0 else kids.min(axis=1)

def alphabeta(depth, index, alpha, beta, order, counter):
    if depth == d:
        counter[0] += 1
        return leaves[index]
    maximizing = depth % 2 == 0
    kids = [index * b + k for k in range(b)]
    if order == "best":
        kids.sort(key=lambda c: levels[depth + 1][c], reverse=maximizing)
    elif order == "worst":
        kids.sort(key=lambda c: levels[depth + 1][c], reverse=not maximizing)
    value = -np.inf if maximizing else np.inf
    for c in kids:
        v = alphabeta(depth + 1, c, alpha, beta, order, counter)
        if maximizing:
            value = max(value, v)
            if value >= beta: return value
            alpha = max(alpha, value)
        else:
            value = min(value, v)
            if value <= alpha: return value
            beta = min(beta, value)
    return value

print("minimax examines", b**d, "leaves; true value", levels[0][0])
for order in ("worst", "given", "best"):
    counter = [0]
    v = alphabeta(0, 0, -np.inf, np.inf, order, counter)
    print(f"alpha-beta, {order:5s} order: value {v}, leaves examined {counter[0]}")
print("Knuth-Moore minimum b^ceil(d/2) + b^floor(d/2) - 1 =", b**3 + b**3 - 1)
```

With perfect ordering alpha-beta looks at 249 leaves instead of 15,625, exactly the Knuth-Moore
minimum. Real programs cannot know the best move in advance (that is what they are computing),
but cheap guesses come close: try captures before quiet moves in chess, try the centre columns
first in Connect Four, try first the move that was best at the previous, shallower search
(**iterative deepening** again, which also makes a program ready to answer at any moment), or try
**killer moves** that caused cut-offs in sibling positions. A **transposition table**, a hash table
of positions already evaluated, plays the role of memoisation, because the same position is often
reached by different move orders.

## Real-time decisions: cutoffs and evaluation functions

Even with alpha-beta, chess cannot be searched to the end. Claude Shannon's 1950 paper
*Programming a Computer for Playing Chess* proposed the solution still used today: stop the search
at a **cutoff** depth and replace the utility of terminal states with an **evaluation function**
$\textsc{Eval}(s)$ that *estimates* the value of a non-terminal position.

$$
\textsc{H-Minimax}(s, d) =
\begin{cases}
\textsc{Eval}(s) & \text{if } \textsc{IsCutoff}(s, d) \\
\max_a \textsc{H-Minimax}(\textsc{Result}(s, a), d + 1) & \text{if MAX to move} \\
\min_a \textsc{H-Minimax}(\textsc{Result}(s, a), d + 1) & \text{if MIN to move}
\end{cases}
$$

A good evaluation function is fast and correlates strongly with the chance of winning. Most are
**weighted linear functions** of **features** of the position:

$$\textsc{Eval}(s) = w_1 f_1(s) + w_2 f_2(s) + \dots + w_n f_n(s).$$

In chess, $f_1$ might be the material difference with the classic weights pawn 1, knight 3,
bishop 3, rook 5, queen 9; other features count mobility, king safety and pawn structure. The
weights can be set by hand or **learnt** from games, as Arthur Samuel's checkers program did in
the 1950s. Terminal states must still score above any evaluation (a win is better than any
estimate), so evaluations are scaled to stay strictly between the loss and win utilities.

For tic-tac-toe, a simple feature is the number of lines still open for X minus the number still
open for O. A depth-2 search with this evaluation already plays sensibly:

```python run
import math

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

def winner(b):
    for i, j, k in LINES:
        if b[i] != "." and b[i] == b[j] == b[k]:
            return b[i]
    return None

def evaluate(b):
    open_x = sum(1 for line in LINES if all(b[i] != "O" for i in line))
    open_o = sum(1 for line in LINES if all(b[i] != "X" for i in line))
    return open_x - open_o

def h_minimax(b, depth, player):
    w = winner(b)
    if w is not None:
        return 100 if w == "X" else -100        # real wins dominate any estimate
    if "." not in b:
        return 0
    if depth == 0:
        return evaluate(b)                       # cutoff: estimate instead of searching on
    other = "O" if player == "X" else "X"
    values = [h_minimax(b[:i] + player + b[i + 1:], depth - 1, other)
              for i in range(9) if b[i] == "."]
    return max(values) if player == "X" else min(values)

empty = "........."
scores = {i: h_minimax(empty[:i] + "X" + empty[i + 1:], 1, "O") for i in range(9)}
print("depth-2 scores for X's first move:")
for r in (0, 3, 6):
    print("  ".join(f"{scores[i]:3d}" for i in range(r, r + 3)))
```

The centre scores highest, a corner next, an edge worst, which is the conventional wisdom of the
game, recovered from one feature and two plies of search.

Cutting off search creates new problems:

- **Quiescence.** Evaluating in the middle of an exchange of pieces is misleading: a position where
  you have just captured a knight looks great, unless your queen is captured next move. Good
  programs extend the search past the cutoff for "noisy" positions until they become
  **quiescent** (quiet), usually by searching only captures.
- **The horizon effect.** A program facing an unavoidable loss can push it beyond its search depth
  with delaying moves (sacrificing pawns to postpone losing a queen), and then believes it has
  avoided the loss. **Singular extensions**, which search one clearly best move more deeply, help.
- **Forward pruning.** Discarding moves that look bad without searching them (**beam search**
  keeps only the $k$ best) saves time but risks missing a brilliant sacrifice.

## Chance, and Monte Carlo tree search

In **backgammon** a roll of the dice decides which moves are legal. The game tree gains **chance
nodes** between the players' levels, whose branches are the dice outcomes with their
probabilities. **Expectiminimax** values a chance node by the **expected value** of its children
(math-222):

$$\textsc{ExpectiMinimax}(s) = \sum_{r} P(r)\, \textsc{ExpectiMinimax}(\textsc{Result}(s, r))$$

at chance nodes, and by max or min at the players' nodes as before.

```python run
def expectiminimax(node):
    kind = node[0]
    if kind == "leaf":
        return node[1]
    if kind == "max":
        return max(expectiminimax(c) for c in node[1])
    if kind == "min":
        return min(expectiminimax(c) for c in node[1])
    if kind == "chance":
        return sum(p * expectiminimax(c) for p, c in node[1])

# MAX chooses between a safe move and a gamble decided by a coin flip
safe = ("chance", [(1.0, ("leaf", 2))])
gamble = ("chance", [(0.5, ("leaf", 10)), (0.5, ("leaf", -4))])
print("safe:", expectiminimax(safe), " gamble:", expectiminimax(gamble))
print("MAX's value:", expectiminimax(("max", [safe, gamble])))
```

With chance in the game the *scale* of the evaluation matters, not just its order: changing
leaf values in a way that keeps their order (say, squaring positive values) can change the best
move, because expectations average numbers. A program that only needs to rank positions in a
deterministic game is free of this concern.

Some games resist good evaluation functions altogether. In Go the branching factor is about 250
and the value of a position depends on subtle, long-range patterns. **Monte Carlo tree search
(MCTS)** replaces the evaluation function with **playouts**: from a position, play random (or
lightly guided) moves to the end of the game many times, and use the fraction of wins as the
position's value. MCTS grows a search tree selectively, repeating four steps: **selection** (walk
down the tree choosing children that balance high win rates against being little explored, with a
formula such as UCB1), **expansion** (add a new child), **simulation** (a playout from it) and
**back-propagation** (update the win counts on the path). DeepMind's AlphaGo, which beat Lee Sedol
in 2016, combined MCTS with deep neural networks that evaluate positions and suggest moves, trained
partly by self-play: the ideas of this lesson, scaled up and joined with learning.

:::warning Common mistakes
1. **Assuming the opponent plays badly.** Minimax assumes optimal opposition. Against a weak
   opponent it may still be the safest choice, but do not "hope" in your search: a trap that only
   works if the opponent blunders is valued by minimax at its true, worse value.
2. **Getting the sign wrong in negamax.** In the negamax form each value is from the point of view
   of the player to move, so a child's value must be *negated*. Forgetting the minus sign makes
   both players help MAX.
3. **Updating $\alpha$ at a MIN node (or $\beta$ at a MAX node).** MAX nodes raise $\alpha$; MIN
   nodes lower $\beta$. Mixing them up prunes branches that matter and returns wrong values.
4. **Using the pruned value as exact.** When alpha-beta cuts off, the returned value is only a
   bound (the "$\le 2$" in the diagram). It is correct for the decision at the root, but must not
   be stored in a transposition table as an exact value without marking it as a bound.
5. **Letting the evaluation outrank real wins.** If `evaluate` can return 50 but a win is only
   worth 1, the search prefers a "nice-looking" position to an actual victory.
6. **Forgetting faster wins.** Two moves that both win have the same minimax value, so a player may
   dawdle and never finish. Prefer quicker wins by scoring a win as, say, $100 - \text{depth}$.
:::

:::quiz Quick check
- q: "In the tree `[[3, 12, 8], [2, 4, 6], [14, 5, 2]]` with MAX at the root and MIN below, what is the minimax value?"
  options: ["2", "3", "12", "14"]
  answer: B
  solution: |
    1. Each MIN node takes the minimum of its leaves: $\min(3,12,8) = 3$, $\min(2,4,6) = 2$, $\min(14,5,2) = 2$.
    2. MAX takes the maximum of those: $\max(3, 2, 2) = 3$, so the answer is **B**.
    3. 12 and 14 are what MAX would get if MIN cooperated; 2 is the value of the other two MIN nodes.
- q: "Which statements about alpha-beta pruning are true? Select all that apply."
  type: multi
  options: ["It returns the same root value as minimax", "With perfect move ordering it examines about $b^{m/2}$ leaves", "It always examines fewer leaves than minimax, whatever the order", "It needs an evaluation function to work"]
  answer: [A, B]
  solution: |
    1. A is true: pruning only skips branches that cannot change the decision.
    2. B is true: Knuth and Moore's result, so alpha-beta can search about twice as deep.
    3. C is false: in the worst ordering it may prune nothing at all.
    4. D is false: alpha-beta works on any game tree with utilities at the leaves; evaluation functions are needed only when you cut off the search.
- q: "With 14 matches left in the matches game (take 1 to 3, last match wins), how many should the player to move take?"
  options: ["1", "2", "3", "It does not matter; the position is lost"]
  answer: B
  solution: |
    1. The losing positions for the player to move are the multiples of 4.
    2. From 14, taking 2 leaves 12, a multiple of 4, for the opponent: **B**.
    3. Taking 1 leaves 13 and taking 3 leaves 11, from which the opponent can reach 12 or 8. D is wrong because 14 is not a multiple of 4.
- q: "A chess program evaluates a position right after it captures a knight, without noticing its queen can be captured next move. Which technique addresses this?"
  options: ["Quiescence search", "Transposition tables", "Expectiminimax", "Greedy best-first search"]
  answer: A
  solution: |
    1. The position is not *quiet*: a capture is pending, so a static evaluation is misleading.
    2. **Quiescence search** extends the search beyond the cutoff through such noisy positions until they settle: A.
    3. Transposition tables avoid re-evaluating repeated positions; expectiminimax handles chance; greedy best-first search is a pathfinding method. None of these fixes the problem.
:::

## Exercises

:::exercise [easy] Minimax on a tree
A game tree is given as nested lists: a number is a leaf (its utility for MAX), and a list is an
internal node whose items are its children. Levels alternate, starting with MAX at the root.
Write `minimax(node, maximizing=True)`.

```python starter
def minimax(node, maximizing=True):
    # your code here
    pass
```

```python tests
assert minimax([[3, 12, 8], [2, 4, 6], [14, 5, 2]]) == 3
assert minimax(7) == 7
assert minimax([1, 5, 2]) == 5
assert minimax([1, 5, 2], maximizing=False) == 1
assert minimax([[[1, 2], [3, 4]], [[5, 6], [7, 8]]]) == 6, minimax([[[1, 2], [3, 4]], [[5, 6], [7, 8]]])
```

:::solution
```python
def minimax(node, maximizing=True):
    if not isinstance(node, list):
        return node
    values = [minimax(child, not maximizing) for child in node]
    return max(values) if maximizing else min(values)
```
Each level flips `maximizing`. In the last test the MAX nodes at depth 2 give 2, 4, 6, 8; the MIN
nodes at depth 1 give $\min(2, 4) = 2$ and $\min(6, 8) = 6$; the root takes 6.
:::
:::

:::exercise [easy] Who won?
Write `winner(board)` for tic-tac-toe, where `board` is a 9-character string of `X`, `O` and `.`
read row by row. Return `"X"`, `"O"`, `"draw"` (full board, no winner) or `None` (game not over).

```python starter
def winner(board):
    # your code here
    pass
```

```python tests
assert winner("XXXOO....") == "X"
assert winner("XO.XO.X..") == "X", "a column"
assert winner("XXO.O.O.X") == "O", "the anti-diagonal 2-4-6"
assert winner("XOXXOOOXX") == "draw"
assert winner("X...O....") is None
assert winner(".........") is None
```

:::solution
```python
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

def winner(board):
    for i, j, k in LINES:
        if board[i] != "." and board[i] == board[j] == board[k]:
            return board[i]
    if "." not in board:
        return "draw"
    return None
```
There are exactly eight winning lines: three rows, three columns and two diagonals. Checking for
a winner *before* checking for a full board matters, because the last move can fill the board and
win at the same time.
:::
:::

:::exercise [medium] Count the pruning
Write `alphabeta(node, maximizing=True)` for the nested-list trees of the first exercise, visiting
children left to right. Return a pair `(value, leaves)`: the minimax value and the number of
leaves actually examined.

```python starter
import math

def alphabeta(node, maximizing=True):
    # your code here
    pass
```

```python tests
assert alphabeta([[3, 12, 8], [2, 4, 6], [14, 5, 2]]) == (3, 7)
assert alphabeta([[2, 5, 14], [2, 4, 6], [3, 12, 8]]) == (3, 7)
assert alphabeta([[3, 12, 8], [2, 4, 6], [2, 5, 14]]) == (3, 5), "the third MIN node is cut after its first leaf"
assert alphabeta(4) == (4, 1)
assert alphabeta([[[1, 2], [3, 4]], [[5, 6], [7, 8]]])[0] == 6
```

:::hint
Write a helper `ab(node, maximizing, alpha, beta)` that returns the value and adds to a counter
(a one-element list works well) every time it reaches a leaf. Prune with `value >= beta` at MAX
nodes and `value <= alpha` at MIN nodes.
:::

:::solution
```python
import math

def alphabeta(node, maximizing=True):
    count = [0]
    def ab(node, maximizing, alpha, beta):
        if not isinstance(node, list):
            count[0] += 1
            return node
        if maximizing:
            value = -math.inf
            for child in node:
                value = max(value, ab(child, False, alpha, beta))
                if value >= beta:
                    break
                alpha = max(alpha, value)
        else:
            value = math.inf
            for child in node:
                value = min(value, ab(child, True, alpha, beta))
                if value <= alpha:
                    break
                beta = min(beta, value)
        return value
    return ab(node, maximizing, -math.inf, math.inf), count[0]
```
In the second test the first MIN node is `[2, 5, 14]` (value 2) and the second `[2, 4, 6]` is cut
after its first leaf because $2 \le \alpha = 2$; the third gives 3, so $3 + 1 + 3 = 7$ leaves.
In the third test the best branch comes first: its three leaves give $\alpha = 3$, and then the
second and third MIN nodes are each cut after one leaf, $3 + 1 + 1 = 5$ leaves. Putting the best
move first is what makes pruning effective.
:::
:::

:::exercise [medium] Winning moves in a take-away game
Generalise the matches game. Write `winning_moves(n, moves)` that returns the sorted list of
amounts `k` in `moves` (with `k <= n`) that leave the opponent in a losing position, when taking
the last match wins. Return `[]` if the position is lost.

```python starter
from functools import lru_cache

def winning_moves(n, moves):
    # your code here
    pass
```

```python tests
assert winning_moves(21, (1, 2, 3)) == [1]
assert winning_moves(20, (1, 2, 3)) == []
assert winning_moves(9, (1, 3, 4)) == [], "with moves 1, 3, 4 the lost positions are 0, 2, 7, 9, 14, 16, ..."
assert winning_moves(10, (1, 3, 4)) == [1, 3]
assert winning_moves(5, (1, 3, 4)) == [3]
assert winning_moves(3, (2, 5)) == [2]
```

:::hint
Inside `winning_moves`, define a memoised helper `wins(m)` that is `True` when the player to move
with `m` matches can force a win: some legal `k` must make `wins(m - k)` false. Because `moves`
changes between calls, define the helper inside the function so the cache is fresh each time.
:::

:::solution
```python
from functools import lru_cache

def winning_moves(n, moves):
    @lru_cache(maxsize=None)
    def wins(m):
        return any(not wins(m - k) for k in moves if k <= m)
    return sorted(k for k in moves if k <= n and not wins(n - k))
```
`any` over an empty sequence is `False`, so a position with no legal move (such as 0, or 1 when
only 2 and 5 may be taken) is lost, which matches "whoever cannot move has lost because the
opponent took the last match". With moves 1, 3, 4 the lost positions repeat with period 7
(0, 2, 7, 9, 14, 16, ...), a pattern the program reveals without any theory. The general theory of
such games is the Sprague-Grundy theorem, which you can read about in Berlekamp, Conway and Guy's
*Winning Ways for your Mathematical Plays*.
:::
:::

:::exercise [hard] Expectiminimax
Write `expectiminimax(node)` for trees written as tuples: `("leaf", value)`,
`("max", [children])`, `("min", [children])` and `("chance", [(probability, child), ...])`.

```python starter
def expectiminimax(node):
    # your code here
    pass
```

```python tests
assert expectiminimax(("leaf", 3)) == 3
coin = ("chance", [(0.5, ("leaf", 10)), (0.5, ("leaf", -4))])
assert expectiminimax(coin) == 3
assert expectiminimax(("max", [("leaf", 2), coin])) == 3
die = ("chance", [(1 / 6, ("leaf", v)) for v in range(1, 7)])
assert abs(expectiminimax(die) - 3.5) < 1e-12
t = ("max", [("chance", [(0.9, ("min", [("leaf", 1), ("leaf", 4)])), (0.1, ("leaf", 50))]),
             ("chance", [(0.5, ("leaf", 4)), (0.5, ("min", [("leaf", 3), ("leaf", 9)]))])])
assert abs(expectiminimax(t) - 5.9) < 1e-12, expectiminimax(t)
```

:::hint
Dispatch on `node[0]`. At a chance node, return the sum of `p * expectiminimax(child)`.
:::

:::solution
```python
def expectiminimax(node):
    kind, data = node
    if kind == "leaf":
        return data
    if kind == "max":
        return max(expectiminimax(c) for c in data)
    if kind == "min":
        return min(expectiminimax(c) for c in data)
    if kind == "chance":
        return sum(p * expectiminimax(c) for p, c in data)
    raise ValueError(f"unknown node type {kind!r}")
```
In the last tree the left chance node is worth $0.9 \times 1 + 0.1 \times 50 = 5.9$ and the right
one $0.5 \times 4 + 0.5 \times 3 = 3.5$, so MAX takes the left move worth 5.9: a 10% chance of a
big win outweighs a safer but lower average. Expectiminimax maximises the *expected* utility; a
player who disliked risk would need a different utility function, not a different algorithm.
:::
:::

:::exercise [hard] A perfect tic-tac-toe player
Write `best_move(board)` that returns the index (0 to 8) of an optimal move for the player to
move (`X` if the counts of `X` and `O` are equal, otherwise `O`). Among moves with the same value,
prefer the one that wins **soonest** (or loses latest). Use minimax or alpha-beta; memoisation is
recommended.

```python starter
from functools import lru_cache

def best_move(board):
    # your code here
    pass
```

```python tests
assert best_move("XX.OO....") == 2, "X completes the top row"
assert best_move("XX.O.....") == 2
assert best_move("X.O.O...X") == 6, "X must block the diagonal 2-4-6"
assert best_move("OO.X.X..X") == 2, "O to move: win at once rather than block"
assert best_move("X........") == 4, "against a corner opening O must take the centre"
mv = best_move(".........")
assert mv in range(9)
```

:::hint
Score positions from X's point of view, with a win worth `10 - number_of_moves_played` so that
faster wins score more (and a loss worth the negative of that). Then pick the child that maximises
the score for X or minimises it for O.
:::

:::solution
```python
from functools import lru_cache

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

def _winner(b):
    for i, j, k in LINES:
        if b[i] != "." and b[i] == b[j] == b[k]:
            return b[i]
    return None

def _player(b):
    return "X" if b.count("X") == b.count("O") else "O"

@lru_cache(maxsize=None)
def _score(b):
    w = _winner(b)
    moves_played = 9 - b.count(".")
    if w == "X":
        return 10 - moves_played
    if w == "O":
        return -(10 - moves_played)
    if "." not in b:
        return 0
    p = _player(b)
    scores = [_score(b[:i] + p + b[i + 1:]) for i in range(9) if b[i] == "."]
    return max(scores) if p == "X" else min(scores)

def best_move(board):
    p = _player(board)
    options = [i for i in range(9) if board[i] == "."]
    key = lambda i: _score(board[:i] + p + board[i + 1:])
    return max(options, key=key) if p == "X" else min(options, key=key)
```
A win after more moves scores less, so among winning moves the quickest is preferred, and a player
who must lose prefers to lose late (giving the opponent the most chances to go wrong). In the
corner-opening test every reply except the centre loses against perfect play, which is a famous
fact about the game that the program rediscovers. The helpers live at module level so the cache
is shared between calls: after the first call, every later answer is almost instant.
:::
:::

:::summary
- Two-player, zero-sum, perfect-information games are search problems with an adversary: states, player to move, actions, results, a terminal test and a **utility**.
- The **minimax** value assumes both sides play optimally: MAX takes the maximum of its children's values, MIN the minimum; it solves small games (tic-tac-toe is a draw) in $O(b^m)$ time.
- **Alpha-beta pruning** keeps a window $[\alpha, \beta]$ and skips branches that cannot affect the decision; it returns the minimax value and, with good **move ordering**, examines about $b^{m/2}$ leaves, doubling the reachable depth.
- Real programs **cut off** the search and apply a fast **evaluation function**, usually a weighted sum of features; quiescence search and extensions fight the **horizon effect**, and iterative deepening plus transposition tables make search anytime and efficient.
- **Expectiminimax** adds chance nodes valued by expectation; **Monte Carlo tree search** replaces the evaluation function with random playouts and, joined with neural networks, powered AlphaGo.
:::
