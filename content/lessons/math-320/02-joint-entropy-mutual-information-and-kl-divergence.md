---
title: "Joint entropy, mutual information and KL divergence"
minutes: 100
objectives:
  - "Compute joint and conditional entropy and prove the chain rule $H(X,Y) = H(X) + H(Y \\mid X)$"
  - "Define KL divergence, prove Gibbs' inequality $D(p\\,\\|\\,q) \\ge 0$, and interpret it as the cost of using the wrong model"
  - "Compute mutual information in several equivalent ways and explain why it is zero exactly for independent variables"
  - "State and prove the data-processing inequality"
  - "Estimate mutual information from samples and recognise its upward bias"
---

A spam filter sees thousands of words. Which ones are worth looking at? The word "the" appears in
spam and in ordinary mail alike, so knowing it is there tells you almost nothing about the label.
The word "unsubscribe" is far more telling. We want a number that says how much one variable
(a word's presence) tells us about another (spam or not), that does not care whether the
relationship is linear, and that is measured in the same currency as entropy. That number is the
**mutual information**. To build it we need entropy for pairs of variables, and a way to measure
how far one distribution is from another: the **Kullback–Leibler divergence**, the quantity that
sits underneath the cross-entropy loss of nearly every classifier you will train.

## Joint and conditional entropy

Two random variables $X$ and $Y$ with joint mass function $p(x, y)$ form a single variable, the
pair $(X, Y)$, so their **joint entropy** is just the entropy of the pair:
$$ H(X, Y) = -\sum_{x, y} p(x, y) \log_2 p(x, y). $$

If you learn that $Y = y$, the remaining uncertainty about $X$ is the entropy of the conditional
distribution $p(x \mid y)$, written $H(X \mid Y = y)$. Averaging over $y$ gives the **conditional
entropy**:
$$ H(X \mid Y) = \sum_y p(y)\, H(X \mid Y = y) = -\sum_{x, y} p(x, y) \log_2 p(x \mid y)
   = E\!\left[\log_2 \frac{1}{p(X \mid Y)}\right]. $$

:::theorem Chain rule for entropy
$$ H(X, Y) = H(X) + H(Y \mid X) = H(Y) + H(X \mid Y). $$
More generally, $H(X_1, \dots, X_n) = \sum_{i=1}^n H(X_i \mid X_1, \dots, X_{i-1})$.
:::

:::proof
Since $p(x, y) = p(x)\,p(y \mid x)$, taking $-\log_2$ gives
$-\log_2 p(X, Y) = -\log_2 p(X) - \log_2 p(Y \mid X)$. Take expectations of both sides: the left is
$H(X, Y)$, the right is $H(X) + H(Y \mid X)$. The second form swaps the roles of $X$ and $Y$, and
the $n$-variable form follows from $p(x_1, \dots, x_n) = \prod_i p(x_i \mid x_1, \dots, x_{i-1})$
in exactly the same way. $\blacksquare$
:::

In words: the uncertainty of the pair is the uncertainty of the first, plus what is left of the
second once you know the first. The grouping rule of lesson 1 is the special case where $X$ is
the answer to the question "is it outcome 1?".

:::example A joint distribution from Cover and Thomas
**Problem.** $X$ and $Y$ each take values 1 to 4 with joint distribution below (rows are $y$,
columns are $x$). Find $H(X)$, $H(Y)$, $H(X, Y)$, $H(X \mid Y)$ and $H(Y \mid X)$.

| | $x=1$ | $x=2$ | $x=3$ | $x=4$ |
|---|---|---|---|---|
| $y=1$ | 1/8 | 1/16 | 1/32 | 1/32 |
| $y=2$ | 1/16 | 1/8 | 1/32 | 1/32 |
| $y=3$ | 1/16 | 1/16 | 1/16 | 1/16 |
| $y=4$ | 1/4 | 0 | 0 | 0 |

**Plan.** Get the marginals by summing columns and rows, compute the three entropies directly,
then use the chain rule for the conditional ones.

**Solution.**

1. Column sums: $p(x) = (\tfrac12, \tfrac14, \tfrac18, \tfrac18)$, so $H(X) = 1.75$ bits (the
   weather station again).
2. Row sums: each row sums to $\tfrac14$, so $H(Y) = \log_2 4 = 2$ bits.
3. The table has entries $\tfrac14$ (once), $\tfrac18$ (twice), $\tfrac1{16}$ (six times) and
   $\tfrac1{32}$ (four times), so
   $H(X, Y) = \tfrac14\cdot2 + 2\cdot\tfrac18\cdot3 + 6\cdot\tfrac1{16}\cdot4 + 4\cdot\tfrac1{32}\cdot5
   = 0.5 + 0.75 + 1.5 + 0.625 = 3.375$ bits.
4. Chain rule: $H(X \mid Y) = H(X, Y) - H(Y) = 1.375$ bits and
   $H(Y \mid X) = H(X, Y) - H(X) = 1.625$ bits.

**Check.** Directly: given $y = 4$ the value of $X$ is certain (0 bits), given $y = 3$ it is uniform
(2 bits), and given $y = 1$ or $y = 2$ it has distribution $(\tfrac12, \tfrac14, \tfrac18, \tfrac18)$
(1.75 bits). Averaging with weight $\tfrac14$ each: $\tfrac14(1.75 + 1.75 + 2 + 0) = 1.375$. Note
that $H(X \mid Y) \ne H(Y \mid X)$: conditional entropy is not symmetric.

```python run
import numpy as np

P = np.array([[1/8, 1/16, 1/32, 1/32],
              [1/16, 1/8, 1/32, 1/32],
              [1/16, 1/16, 1/16, 1/16],
              [1/4, 0, 0, 0]])            # rows: y, columns: x

def H(p):
    p = np.asarray(p, dtype=float).ravel()
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())

px, py = P.sum(axis=0), P.sum(axis=1)
print("H(X)   =", H(px))
print("H(Y)   =", H(py))
print("H(X,Y) =", H(P))
print("H(X|Y) =", H(P) - H(py), " directly:", sum(py[j] * H(P[j] / py[j]) for j in range(4)))
print("H(Y|X) =", H(P) - H(px))
```
:::

## Relative entropy: the cost of the wrong model

Suppose the true distribution is $p$ but you believe it is $q$. You design your code (or your
predictions) for $q$, so you pay $-\log_2 q(x)$ bits for outcome $x$. Your average cost is the
**cross-entropy**
$$ H(p, q) = -\sum_x p(x) \log_2 q(x). $$
The extra cost over the best possible, $H(p)$, is the **relative entropy** or
**Kullback–Leibler (KL) divergence**:

:::definition KL divergence
$$ D(p \,\|\, q) = \sum_x p(x) \log_2 \frac{p(x)}{q(x)} = H(p, q) - H(p), $$
with the conventions $0 \log \frac{0}{q} = 0$ and $p \log \frac{p}{0} = +\infty$ for $p > 0$.
:::

The key fact is that the wrong model can never help.

:::theorem Gibbs' inequality
$D(p \,\|\, q) \ge 0$, with equality if and only if $p = q$.
:::

:::proof
We use the elementary inequality $\ln t \le t - 1$ for $t > 0$, with equality only at $t = 1$
(the line $t - 1$ is the tangent to the concave $\ln t$ at $t = 1$). Let $S$ be the support of $p$.
If $q(x) = 0$ for some $x \in S$, then $D = \infty$ and there is nothing to prove. Otherwise
$$ -D(p \,\|\, q) \ln 2 = \sum_{x \in S} p(x) \ln \frac{q(x)}{p(x)}
   \le \sum_{x \in S} p(x) \left(\frac{q(x)}{p(x)} - 1\right)
   = \sum_{x \in S} q(x) - \sum_{x \in S} p(x) \le 1 - 1 = 0. $$
Equality needs $q(x)/p(x) = 1$ on $S$ (equality in $\ln t \le t-1$), which forces $q = p$. $\blacksquare$
:::

Gibbs' inequality is the engine behind almost every inequality in this module. Three warnings about
$D$:

* It is **not symmetric**: in general $D(p \,\|\, q) \ne D(q \,\|\, p)$, so it is not a distance.
* It is **infinite** whenever $q$ gives zero probability to something $p$ can produce. A model that
  says "impossible" about an event that happens pays an unbounded price. This is why language
  models never assign probability exactly zero to any token.
* $H(p, q) = H(p) + D(p \,\|\, q)$. When you train a classifier by minimising the **cross-entropy
  loss** (the average of $-\log q_\theta(y \mid x)$ over the data), $H(p)$ does not depend on the
  parameters $\theta$, so you are minimising the KL divergence from the data's distribution to the
  model's. **Maximum likelihood is KL minimisation.**

```python run
import numpy as np

def kl(p, q):
    p, q = np.asarray(p, float), np.asarray(q, float)
    m = p > 0
    if np.any(q[m] == 0):
        return float("inf")
    return float((p[m] * np.log2(p[m] / q[m])).sum())

p, q = [0.5, 0.5], [0.75, 0.25]
print("D(p||q) =", round(kl(p, q), 4))
print("D(q||p) =", round(kl(q, p), 4), " (not symmetric)")
print("D(p||p) =", kl(p, p))
print("D([0.5,0.5] || [1,0]) =", kl([0.5, 0.5], [1, 0]))
```

:::example A weather code in the wrong climate
**Problem.** The weather station of lesson 1 used the code `0, 10, 110, 111` for sunny, cloudy,
rain and snow, designed for $p = (\tfrac12, \tfrac14, \tfrac18, \tfrac18)$. The station is moved to
a mountain where the weather is $q = (\tfrac18, \tfrac18, \tfrac14, \tfrac12)$. How many bits a day
does the old code now cost, and how does that split into entropy and penalty?

**Plan.** The average length is $\sum q(x)\ell(x)$. Since $\ell(x) = -\log_2 p(x)$ exactly, this is
the cross-entropy $H(q, p) = H(q) + D(q \,\|\, p)$.

**Solution.**

1. Average length: $\tfrac18\cdot1 + \tfrac18\cdot2 + \tfrac14\cdot3 + \tfrac12\cdot3 = 2.625$ bits.
2. Entropy of the new climate: $q$ is a reordering of $p$, so $H(q) = 1.75$ bits.
3. Penalty: $D(q \,\|\, p) = \tfrac18\log_2 \tfrac{1/8}{1/2} + \tfrac18\log_2\tfrac{1/8}{1/4}
   + \tfrac14\log_2\tfrac{1/4}{1/8} + \tfrac12\log_2\tfrac{1/2}{1/8}
   = -\tfrac14 - \tfrac18 + \tfrac14 + 1 = 0.875$ bits.
4. Indeed $1.75 + 0.875 = 2.625$.

**Check.** The mismatched code is now *worse than the naive 2-bit code*. A code redesigned for $q$
(give snow the 1-bit word) would get back to 1.75 bits. The KL divergence is exactly the price of
believing the wrong distribution.
:::

## Mutual information

How much does knowing $Y$ reduce uncertainty about $X$? The answer is the drop from $H(X)$ to
$H(X \mid Y)$.

:::definition Mutual information
$$ I(X; Y) = H(X) - H(X \mid Y). $$
:::

Using the chain rule, $H(X \mid Y) = H(X, Y) - H(Y)$, so
$$ I(X; Y) = H(X) + H(Y) - H(X, Y) = H(Y) - H(Y \mid X). $$
The last form shows that mutual information is **symmetric**: $Y$ tells you exactly as much about
$X$ as $X$ tells you about $Y$. There is also a KL form, which is the key to its properties:
$$ I(X; Y) = \sum_{x, y} p(x, y) \log_2 \frac{p(x, y)}{p(x)\,p(y)} = D\big(p(x, y) \,\|\, p(x)p(y)\big). $$
(To check it, split the logarithm as $\log_2 p(x, y) - \log_2 p(x) - \log_2 p(y)$ and take
expectations: you get $-H(X, Y) + H(X) + H(Y)$.) So mutual information measures how far the joint
distribution is from what it would be if $X$ and $Y$ were independent.

:::theorem Properties of mutual information
1. $I(X; Y) \ge 0$, with equality if and only if $X$ and $Y$ are independent.
2. **Conditioning reduces entropy:** $H(X \mid Y) \le H(X)$, with equality iff $X, Y$ are independent.
3. $I(X; X) = H(X)$, and $I(X; Y) \le \min(H(X), H(Y))$.
:::

:::proof
(1) is Gibbs' inequality applied to the KL form; equality holds iff $p(x, y) = p(x)p(y)$ for all
$x, y$, which is the definition of independence. (2) is (1) rearranged. (3) $H(X \mid X) = 0$, so
$I(X; X) = H(X)$; and $I(X; Y) = H(X) - H(X \mid Y) \le H(X)$ because conditional entropy is
non-negative, similarly for $Y$. $\blacksquare$
:::

A caution on (2): it holds **on average**. A particular observation can increase uncertainty. In
the table above, $H(X) = 1.75$ bits but $H(X \mid Y = 3) = 2$ bits: learning $y = 3$ makes $X$
*less* predictable. Averaged over $y$, though, $H(X \mid Y) = 1.375 < 1.75$, and
$I(X; Y) = 0.375$ bits.

The relationships fit an informal diagram (the areas are not to scale, and the picture breaks down
for three or more variables, where an "overlap" can be negative):

```text
   +-------------- H(X,Y) -----------------+
   |                                       |
   (    H(X|Y)    [  I(X;Y)  ]   H(Y|X)    )
   \______ H(X) ______________/
                  \________ H(Y) _________/
```

Unlike correlation, mutual information sees **any** dependence. If $X$ is uniform on
$\{-1, 0, 1\}$ and $Y = X^2$, the correlation is exactly 0, but $Y$ reveals whether $X = 0$:
$I(X; Y) = H(Y) = h(\tfrac13) \approx 0.918$ bits.

:::example How much does a noisy bit tell you?
**Problem.** A bit $X$ is sent through a wire that flips it with probability $\varepsilon = 0.1$,
giving $Y$. If $X$ is a fair bit, how much information does $Y$ carry about $X$?

**Plan.** Use $I = H(Y) - H(Y \mid X)$; the second term is easy because, whatever $X$ is, $Y$ is
"$X$ flipped with probability 0.1".

**Solution.**

1. Given $X = x$, $Y$ equals $x$ with probability 0.9 and the other bit with probability 0.1, so
   $H(Y \mid X = x) = h(0.1)$ for both $x$, and $H(Y \mid X) = h(0.1) \approx 0.469$ bits.
2. With a fair input, $Y$ is also fair (each output can arise in two symmetric ways), so $H(Y) = 1$.
3. $I(X; Y) = 1 - h(0.1) \approx 0.531$ bits.

**Check.** A noise-free wire gives 1 bit; a wire that flips half the time gives $1 - h(0.5) = 0$.
So 10% noise destroys almost half the information. Lesson 5 shows that $1 - h(\varepsilon)$ is the
**capacity** of this channel: the most information per use that any code can push through it.

```python run
import numpy as np
def h(e): return 0.0 if e in (0, 1) else -e*np.log2(e) - (1-e)*np.log2(1-e)
for eps in [0.0, 0.01, 0.05, 0.1, 0.2, 0.5]:
    print(f"flip probability {eps:4}:  I(X;Y) = {1 - h(eps):.3f} bits")
```
:::

## Chains of processing: the data-processing inequality

Conditional mutual information is defined just as you would expect,
$I(X; Y \mid Z) = H(X \mid Z) - H(X \mid Y, Z)$, and mutual information obeys its own chain rule
(proved by applying the entropy chain rule to both terms):
$$ I(X; Y, Z) = I(X; Z) + I(X; Y \mid Z) = I(X; Y) + I(X; Z \mid Y). $$

Three variables form a **Markov chain** $X \to Y \to Z$ if $Z$ depends on $X$ only through $Y$:
$p(z \mid x, y) = p(z \mid y)$. Think of $X$ as the world, $Y$ as a measurement, and $Z$ as any
processing of the measurement: a rounding, a summary statistic, a neural-network layer.

:::theorem Data-processing inequality
If $X \to Y \to Z$ is a Markov chain, then $I(X; Z) \le I(X; Y)$.
:::

:::proof
Expand $I(X; Y, Z)$ with the chain rule in both orders:
$$ I(X; Z) + I(X; Y \mid Z) = I(X; Y) + I(X; Z \mid Y). $$
The Markov property says $X$ and $Z$ are independent given $Y$, so $I(X; Z \mid Y) = 0$. Hence
$I(X; Z) = I(X; Y) - I(X; Y \mid Z) \le I(X; Y)$, because conditional mutual information is
non-negative (it is an average of ordinary mutual informations, one for each value of $Z$). $\blacksquare$
:::

**No processing of data can create information about its source.** Cleverness can make information
*easier to use*, but it cannot add to it. A statistic $T(Y)$ is called **sufficient** for $X$ when
equality holds: it keeps everything $Y$ knew about $X$.

One more inequality from this family will be needed in lesson 5. If you guess $X$ from $Y$ with an
estimator $\hat X = g(Y)$ and error probability $P_e = P(\hat X \ne X)$, then **Fano's inequality**
says
$$ H(X \mid Y) \le h(P_e) + P_e \log_2 (|\mathcal{X}| - 1). $$
So if the remaining uncertainty $H(X \mid Y)$ is large, no estimator can have a small error rate.
(Proof idea: introduce the error indicator $E$ and expand $H(E, X \mid Y)$ with the chain rule in two
ways; see Cover and Thomas, section 2.10.)

## Estimating mutual information from data

Given paired samples $(x_i, y_i)$, the plug-in estimate builds a contingency table of counts,
divides by $N$ and applies $H(\hat X) + H(\hat Y) - H(\hat X, \hat Y)$. It has the opposite bias to
the entropy estimate of lesson 1: the joint entropy is underestimated *more* than the marginals,
so $\hat I$ is **biased upward**. Even for independent variables it is positive, with a first-order
bias of about
$$ \frac{(K_X - 1)(K_Y - 1)}{2N \ln 2} \text{ bits.} $$
A robust practical check is a **permutation baseline**: shuffle the $y$ values to destroy any
dependence, recompute $\hat I$ many times, and compare your real estimate with that null
distribution.

```python run
import numpy as np
rng = np.random.default_rng(42)

def mi_plugin(x, y):
    xs, xi = np.unique(x, return_inverse=True)
    ys, yi = np.unique(y, return_inverse=True)
    C = np.zeros((len(xs), len(ys)))
    np.add.at(C, (xi, yi), 1)
    P = C / C.sum()
    px, py = P.sum(1, keepdims=True), P.sum(0, keepdims=True)
    m = P > 0
    return float((P[m] * np.log2(P[m] / (px @ py)[m])).sum())

N = 200
x = rng.integers(0, 4, N)
y_indep = rng.integers(0, 4, N)
y_dep = np.where(rng.random(N) < 0.3, x, rng.integers(0, 4, N))   # copies x 30% of the time

print(f"independent: I_hat = {mi_plugin(x, y_indep):.4f} bits (predicted bias {9/(2*N*np.log(2)):.4f})")
print(f"dependent  : I_hat = {mi_plugin(x, y_dep):.4f} bits")
null = [mi_plugin(x, rng.permutation(y_dep)) for _ in range(500)]
print(f"shuffled baseline: mean {np.mean(null):.4f}, 99th percentile {np.quantile(null, 0.99):.4f}")
```

The dependent pair's estimate (about 0.17 bits) sits far above the 99th percentile of the shuffled
values (about 0.07), so the dependence is real. The independent pair's estimate (about 0.05) is the
size of the bias: noise, not signal. For continuous variables,
binning is crude; the **Kraskov–Stögbauer–Grassberger** (KSG) estimator, based on nearest-neighbour
distances, is the usual choice, and neural estimators such as MINE use a variational bound on the KL
divergence.

:::warning Common mistakes
- **Treating KL as a distance.** It is not symmetric and does not obey the triangle inequality.
  Always say which way round: $D(p \,\|\, q)$ weights the log-ratio by $p$.
- **Ignoring zeros in $q$.** If $q(x) = 0$ where $p(x) > 0$, then $D(p \,\|\, q) = \infty$, not
  "large". Smoothing (adding a small count to every cell) is the usual cure in practice.
- **Believing that every observation reduces uncertainty.** $H(X \mid Y = y)$ can exceed $H(X)$; only
  the average $H(X \mid Y)$ is guaranteed to be at most $H(X)$.
- **Confusing $H(X \mid Y)$ with $H(Y \mid X)$.** They are different in general; the chain rule links
  each to $H(X, Y)$ through the *other* marginal.
- **Reading a small positive $\hat I$ as dependence.** Plug-in mutual information is biased upward;
  compare with a shuffled baseline before claiming anything.
- **Using correlation as if it were mutual information.** Zero correlation does not mean
  independence; zero mutual information does.
:::

:::quiz Quick check
- q: 'For the Cover and Thomas table, $H(X,Y) = 3.375$ and $H(X) = 1.75$. What is $H(Y \mid X)$?'
  options: ['1.375 bits', '1.625 bits', '5.125 bits', '0.375 bits']
  answer: B
  solution: |
    1. Chain rule: $H(X,Y) = H(X) + H(Y \mid X)$.
    2. So $H(Y \mid X) = 3.375 - 1.75 = 1.625$ bits: answer **B**.
    3. A is $H(X \mid Y)$, which uses $H(Y) = 2$ instead. C adds instead of subtracting. D is the mutual information.
- q: 'Which statements about $D(p\,\|\,q)$ are always true? Select all that apply.'
  type: multi
  options: ['$D(p\,\|\,q) \ge 0$', '$D(p\,\|\,q) = D(q\,\|\,p)$', '$D(p\,\|\,q) = H(p,q) - H(p)$', '$D(p\,\|\,q)$ is finite whenever both are probability distributions']
  answer: [A, C]
  solution: |
    1. A is Gibbs' inequality.
    2. B is false: for $p = (\tfrac12,\tfrac12)$ and $q = (\tfrac34,\tfrac14)$ the two directions give 0.208 and 0.189 bits.
    3. C is the definition rearranged: cross-entropy minus entropy.
    4. D is false: if $q(x) = 0$ where $p(x) > 0$ the divergence is infinite.
- q: '$X$ is uniform on $\{-1, 0, 1\}$ and $Y = X^2$. Which is true?'
  options: ['$X$ and $Y$ are uncorrelated and independent', '$X$ and $Y$ are uncorrelated but $I(X;Y) > 0$', '$X$ and $Y$ are correlated and $I(X;Y) = 0$', '$I(X;Y) = H(X)$']
  answer: B
  solution: |
    1. $E[XY] = E[X^3] = 0$ and $E[X] = 0$, so the covariance is 0: uncorrelated.
    2. But $Y$ tells you whether $X = 0$, so they are dependent: $I(X;Y) = H(Y) = h(1/3) \approx 0.918$ bits, which is positive. Answer **B**.
    3. D is false: $H(X) = \log_2 3 \approx 1.585$, and $Y$ cannot tell $-1$ from $1$.
- q: 'In a Markov chain $X \to Y \to Z$ with $I(X;Y) = 0.8$ bits, which value of $I(X;Z)$ is impossible?'
  options: ['0 bits', '0.5 bits', '0.8 bits', '0.9 bits']
  answer: D
  solution: |
    1. The data-processing inequality says $I(X;Z) \le I(X;Y) = 0.8$.
    2. So 0.9 bits is impossible: answer **D**.
    3. 0 happens if $Z$ throws everything away, and 0.8 if $Z$ is a sufficient statistic (for example $Z = Y$).
:::

## Exercises

:::exercise [easy] KL divergence
Write `kl(p, q)` returning $D(p \,\|\, q)$ in bits. Return `float('inf')` when $q$ is zero somewhere
that $p$ is not; terms with $p(x) = 0$ contribute 0.

```python starter
import numpy as np

def kl(p, q):
    pass
```

```python tests
import math
assert abs(kl([0.5, 0.5], [0.75, 0.25]) - 0.20751874963942185) < 1e-12
assert abs(kl([0.75, 0.25], [0.5, 0.5]) - 0.18872187554086717) < 1e-12
assert kl([0.3, 0.7], [0.3, 0.7]) == 0
assert kl([0.5, 0.5], [1.0, 0.0]) == math.inf, "q = 0 where p > 0 gives infinity"
assert abs(kl([1.0, 0.0], [0.5, 0.5]) - 1) < 1e-12, "p = 0 terms contribute nothing"
```

:::solution
```python
import numpy as np

def kl(p, q):
    p, q = np.asarray(p, float), np.asarray(q, float)
    m = p > 0
    if np.any(q[m] == 0):
        return float("inf")
    return float((p[m] * np.log2(p[m] / q[m])).sum())
```
Restricting to the support of $p$ handles $0 \log(0/q) = 0$; checking $q$ on that support catches the
infinite case before any division by zero. The last test, $D((1,0) \,\|\, (\tfrac12,\tfrac12)) = 1$,
says a code designed for a fair coin wastes one bit per symbol on a source that is always heads.
:::
:::

:::exercise [easy] Cross-entropy loss
A classifier outputs probabilities `q` for three classes, and the true distribution of labels is
`p`. Write `cross_entropy(p, q)` in bits and check numerically that it equals $H(p) + D(p \,\|\, q)$.
(You may assume $q > 0$ everywhere.)

```python starter
import numpy as np

def cross_entropy(p, q):
    pass
```

```python tests
import numpy as np
p = np.array([0.7, 0.2, 0.1]); q = np.array([0.5, 0.3, 0.2])
Hp = -(p * np.log2(p)).sum(); D = (p * np.log2(p / q)).sum()
assert abs(cross_entropy(p, q) - (Hp + D)) < 1e-12, "H(p,q) = H(p) + D(p||q)"
assert abs(cross_entropy(p, p) - Hp) < 1e-12, "the best model gives H(p)"
assert abs(cross_entropy([1, 0, 0], [0.5, 0.25, 0.25]) - 1) < 1e-12, "one-hot label: -log2 q[true]"
```

:::solution
```python
import numpy as np

def cross_entropy(p, q):
    p, q = np.asarray(p, float), np.asarray(q, float)
    m = p > 0
    return float(-(p[m] * np.log2(q[m])).sum())
```
With a one-hot label (the usual case in training), cross-entropy is simply $-\log_2 q(\text{true
class})$: the surprise the model feels at the right answer. Averaging that over a data set and
minimising it is maximum likelihood, and since $H(p)$ is fixed, it minimises $D(p \,\|\, q)$.
Deep-learning libraries use nats (natural log), which only rescales the loss by $\ln 2$.
:::
:::

:::exercise [medium] Everything from a joint table
Write `info_table(P)` that takes a joint probability matrix `P` with rows indexed by $y$ and columns
by $x$, and returns a dictionary with keys `"HX"`, `"HY"`, `"HXY"`, `"HX_given_Y"`, `"HY_given_X"`
and `"I"`, all in bits.

```python starter
import numpy as np

def info_table(P):
    pass
```

```python tests
import numpy as np
P = np.array([[1/8, 1/16, 1/32, 1/32], [1/16, 1/8, 1/32, 1/32],
              [1/16, 1/16, 1/16, 1/16], [1/4, 0, 0, 0]])
r = info_table(P)
expect = {"HX": 1.75, "HY": 2.0, "HXY": 3.375, "HX_given_Y": 1.375, "HY_given_X": 1.625, "I": 0.375}
for k, v in expect.items():
    assert abs(r[k] - v) < 1e-12, f"{k} should be {v}, got {r[k]}"
r2 = info_table(np.outer([0.2, 0.8], [0.5, 0.3, 0.2]))
assert abs(r2["I"]) < 1e-12, "independent variables have zero mutual information"
```

:::hint
Marginals: `P.sum(axis=0)` gives $p(x)$ (sum over rows), `P.sum(axis=1)` gives $p(y)$. Then use the
chain rule for the conditional entropies and $I = H(X) + H(Y) - H(X, Y)$.
:::

:::solution
```python
import numpy as np

def info_table(P):
    P = np.asarray(P, float)
    def H(p):
        p = p.ravel(); p = p[p > 0]
        return float(-(p * np.log2(p)).sum())
    HX, HY, HXY = H(P.sum(axis=0)), H(P.sum(axis=1)), H(P)
    return {"HX": HX, "HY": HY, "HXY": HXY,
            "HX_given_Y": HXY - HY, "HY_given_X": HXY - HX,
            "I": HX + HY - HXY}
```
Everything follows from three entropies and the chain rule. For an outer product
$p(x, y) = p(x)p(y)$ the joint entropy is the sum of the marginals, so $I = 0$: independence in
action. (Tiny negative values like $-10^{-16}$ can appear from rounding; that is why the test allows
$10^{-12}$.)
:::
:::

:::exercise [medium] A biased bit through a noisy wire
A bit $X$ with $P(X = 1) = a$ passes through a wire that flips it with probability $e$. Show that
$I(X; Y) = h(a(1-e) + (1-a)e) - h(e)$, then write `bsc_mi(a, e)` that computes it.

```python starter
import math

def bsc_mi(a, e):
    pass
```

```python tests
assert abs(bsc_mi(0.5, 0.1) - 0.5310044064107188) < 1e-12
assert abs(bsc_mi(0.3, 0.1) - 0.45582311138374887) < 1e-12
assert abs(bsc_mi(0.5, 0.5)) < 1e-12, "a wire that flips half the time carries nothing"
assert abs(bsc_mi(0.0, 0.2)) < 1e-12, "a constant input carries nothing"
assert all(bsc_mi(a, 0.1) <= bsc_mi(0.5, 0.1) + 1e-12 for a in [0.1, 0.2, 0.4, 0.6, 0.9]), "a fair input is best"
```

:::hint
Use $I = H(Y) - H(Y \mid X)$. Whatever $X$ is, the noise is a coin with bias $e$, so
$H(Y \mid X) = h(e)$. For $H(Y)$, find $P(Y = 1)$ by the law of total probability.
:::

:::solution
*Derivation.* Given $X = x$, $Y$ is $x$ with probability $1-e$, so $H(Y \mid X = x) = h(e)$ for both
values and $H(Y \mid X) = h(e)$. By total probability $P(Y = 1) = a(1-e) + (1-a)e$, so
$H(Y) = h(a(1-e) + (1-a)e)$. Subtract.

```python
import math

def bsc_mi(a, e):
    def h(q):
        return 0.0 if q <= 0 or q >= 1 else -q*math.log2(q) - (1-q)*math.log2(1-q)
    return h(a * (1 - e) + (1 - a) * e) - h(e)
```
Only $H(Y)$ depends on the input, and $h$ is largest at $\tfrac12$; $P(Y=1) = \tfrac12$ when $a = \tfrac12$.
So a fair input maximises the information, giving $1 - h(e)$. That maximisation over input
distributions is exactly the definition of channel capacity in lesson 5.
:::
:::

:::exercise [hard] Checking the data-processing inequality
A **channel** from $X$ to $Y$ can be written as a matrix `W` with `W[x, y]` $= p(y \mid x)$ (each row
sums to 1). Write `mi_channel(px, W)` returning $I(X; Y)$ in bits for input distribution `px`. The
tests then build random chains $X \to Y \to Z$ (with matrices `A` then `B`, so $Z$'s channel from $X$
is `A @ B`) and check the data-processing inequality.

```python starter
import numpy as np

def mi_channel(px, W):
    pass
```

```python tests
import numpy as np
assert abs(mi_channel(np.array([0.5, 0.5]), np.array([[0.9, 0.1], [0.1, 0.9]])) - 0.5310044064107188) < 1e-12
assert abs(mi_channel(np.array([0.2, 0.8]), np.eye(2)) - 0.7219280948873623) < 1e-12, "noiseless: I = H(X)"
rng = np.random.default_rng(3)
for _ in range(200):
    px = rng.dirichlet(np.ones(4))
    A = rng.dirichlet(np.ones(5), size=4)       # X (4 values) -> Y (5 values)
    B = rng.dirichlet(np.ones(3), size=5)       # Y (5 values) -> Z (3 values)
    assert mi_channel(px, A @ B) <= mi_channel(px, A) + 1e-12, "data-processing inequality violated"
```

:::hint
The joint distribution is `P = px[:, None] * W`, and the output distribution is `py = px @ W`.
Then $I = \sum P \log_2 \frac{P}{p(x)p(y)}$ over the entries where `P > 0`. Why is `A @ B` the right
channel from $X$ to $Z$? Because $p(z \mid x) = \sum_y p(y \mid x)p(z \mid y)$ for a Markov chain.
:::

:::solution
```python
import numpy as np

def mi_channel(px, W):
    px = np.asarray(px, float); W = np.asarray(W, float)
    P = px[:, None] * W               # p(x, y) = p(x) p(y | x)
    py = px @ W                        # p(y)
    Q = px[:, None] * py[None, :]      # p(x) p(y)
    m = P > 0
    return float((P[m] * np.log2(P[m] / Q[m])).sum())
```
This is the KL form $I = D(p(x,y) \,\|\, p(x)p(y))$. In a Markov chain $p(z \mid x, y) = p(z \mid y)$,
so summing over $y$ gives $p(z \mid x) = \sum_y A_{xy}B_{yz} = (AB)_{xz}$: chaining channels
multiplies their matrices. The 200 random trials never find $I(X;Z) > I(X;Y)$, as the theorem
promises; random checks like this are a good habit before trying to prove a conjecture, and a single
counterexample would kill it.
:::
:::

:::exercise [hard] Mutual information with a significance check
Write `mi_test(x, y, n_shuffles, rng)` that returns a pair `(mi, p_value)`: the plug-in mutual
information of the integer arrays `x` and `y` in bits, and the fraction of `n_shuffles` random
permutations of `y` whose plug-in mutual information is **at least** `mi`. Use only the generator
`rng` you are given.

```python starter
import numpy as np

def mi_test(x, y, n_shuffles, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
x = rng.integers(0, 3, 300)
y = rng.integers(0, 3, 300)
mi, p = mi_test(x, y, 300, rng)
assert 0 <= mi < 0.05, f"independent data should give a small estimate, got {mi}"
assert p > 0.01, "independent data should not look significant"
y2 = (x + (rng.random(300) < 0.2)) % 3
mi2, p2 = mi_test(x, y2, 300, rng)
assert mi2 > 0.5, "strongly dependent data should give a large estimate"
assert p2 == 0, "no shuffle should match strongly dependent data"
mi3, _ = mi_test(np.array([0, 1, 0, 1]), np.array([0, 1, 0, 1]), 10, rng)
assert abs(mi3 - 1) < 1e-12, "y = x with a fair bit gives 1 bit"
```

:::hint
Write a helper that builds the contingency table with `np.unique(..., return_inverse=True)` and
`np.add.at`, as in the lesson. Then loop `n_shuffles` times over `rng.permutation(y)`.
:::

:::solution
```python
import numpy as np

def mi_test(x, y, n_shuffles, rng):
    def mi(a, b):
        _, ai = np.unique(a, return_inverse=True)
        _, bi = np.unique(b, return_inverse=True)
        C = np.zeros((ai.max() + 1, bi.max() + 1))
        np.add.at(C, (ai, bi), 1)
        P = C / C.sum()
        Q = P.sum(1, keepdims=True) @ P.sum(0, keepdims=True)
        m = P > 0
        return float((P[m] * np.log2(P[m] / Q[m])).sum())
    observed = mi(x, y)
    null = np.array([mi(x, rng.permutation(y)) for _ in range(n_shuffles)])
    return observed, float((null >= observed).mean())
```
Shuffling `y` keeps both marginal distributions exactly but breaks any link between $x$ and $y$, so
the shuffled estimates show how large the plug-in bias alone can make $\hat I$. With 3 symbols each
and 300 samples, the bias is about $4/(600 \ln 2) \approx 0.01$ bits. In the dependent case $y$
equals $x$ 80% of the time and $x+1$ otherwise, so $I = \log_2 3 - h(0.2) \approx 0.86$ bits, far
outside the null. (A careful version reports $(1 + \#\{\text{null} \ge \text{observed}\})/(1 + n)$ so that the
$p$-value is never exactly 0; the simple fraction is fine for this exercise.)
:::
:::

:::summary
- **Joint entropy** $H(X,Y)$ is the entropy of the pair; **conditional entropy** $H(X \mid Y)$ averages the entropy of $X$ given each value of $Y$.
- **Chain rule:** $H(X,Y) = H(X) + H(Y \mid X)$, and in general $H(X_1,\dots,X_n) = \sum_i H(X_i \mid X_{<i})$.
- **KL divergence** $D(p\,\|\,q) = \sum p\log_2(p/q) = H(p,q) - H(p)$ is the extra cost of using model $q$ when the truth is $p$. **Gibbs' inequality:** $D \ge 0$, equal to 0 only if $p = q$. It is asymmetric and can be infinite.
- Minimising **cross-entropy loss** is maximum likelihood, which minimises $D(\text{data}\,\|\,\text{model})$.
- **Mutual information** $I(X;Y) = H(X) - H(X\mid Y) = H(X)+H(Y)-H(X,Y) = D(p(x,y)\,\|\,p(x)p(y))$ is symmetric, non-negative, and zero exactly for independent variables; it detects non-linear dependence that correlation misses.
- **Data-processing inequality:** for $X \to Y \to Z$, $I(X;Z) \le I(X;Y)$. Processing cannot create information. **Fano's inequality** links $H(X \mid Y)$ to the best possible error rate.
- Plug-in MI is **biased upward**; compare against a shuffled (permutation) baseline.
:::
