---
title: "Bayesian networks"
minutes: 85
objectives:
  - "Answer queries from a full joint distribution by summing out and normalising, and explain why the full joint does not scale"
  - "Define a Bayesian network as a directed acyclic graph with conditional probability tables, and compute any joint probability from it"
  - "Compute exact posterior probabilities by enumeration, and explain the structures chain, fork and collider, including explaining away"
  - "Estimate posteriors by rejection sampling and likelihood weighting, and say when each works well"
  - "Read conditional independence from a network with the Markov blanket and d-separation"
---

You are at a conference abroad. Your house has a burglar alarm that is fairly reliable at
detecting burglaries, but is sometimes set off by minor earthquakes. Two neighbours, John and
Mary, have promised to call you if they hear it. John always calls when he hears the alarm but
sometimes mistakes the telephone for it; Mary likes loud music and sometimes misses it. Now both
John and Mary have called. How worried should you be? Logic, from the last lesson, can only say
"maybe": nothing here is certain. What you need is the *probability* of a burglary given the
calls, and an agent that can compute it, update it when a news report mentions an earthquake, and
do the same for a medical diagnosis with hundreds of symptoms. This example comes from Judea Pearl,
whose **Bayesian networks**, introduced in the 1980s, made reasoning under uncertainty practical
and earned him the 2011 Turing Award. By the end of this lesson you will compute the answer (it is
about 28%) three different ways.

## From the full joint distribution to inference

From math-222 you know the language of probability: **random variables**, **events**, conditional
probability $P(a \mid b) = P(a \land b) / P(b)$ and Bayes' rule. An agent that is uncertain about
$n$ Boolean variables could, in principle, store the **full joint distribution**: the probability
of each of the $2^n$ combinations of values. Every question it could ask is then answered by
adding up the right entries.

Here is the full joint distribution for a dentist's world with three variables: $\mathit{Toothache}$,
$\mathit{Cavity}$, and $\mathit{Catch}$ (the dentist's steel probe catches in the tooth), from
Russell and Norvig:

| | toothache, catch | toothache, ¬catch | ¬toothache, catch | ¬toothache, ¬catch |
|---|---|---|---|---|
| **cavity** | 0.108 | 0.012 | 0.072 | 0.008 |
| **¬cavity** | 0.016 | 0.064 | 0.144 | 0.576 |

To find $P(\mathit{Cavity} \mid \mathit{toothache})$:

1. Keep the entries consistent with the **evidence** ($\mathit{toothache}$ true).
2. **Sum out** (or **marginalise**) the **hidden** variables, those neither queried nor observed
   (here $\mathit{Catch}$): $P(\mathit{cavity}, \mathit{toothache}) = 0.108 + 0.012 = 0.12$ and
   $P(\lnot\mathit{cavity}, \mathit{toothache}) = 0.016 + 0.064 = 0.08$.
3. **Normalise** so the results add up to 1: divide by $0.12 + 0.08 = 0.2$, giving
   $\langle 0.6, 0.4 \rangle$.

The normalising constant is $1/P(\mathit{toothache})$, but notice that you never needed to compute
$P(\mathit{toothache})$ separately: it is just the sum of the unnormalised answers. We write this
$\mathbf{P}(X \mid e) = \alpha\, \mathbf{P}(X, e) = \alpha \sum_y \mathbf{P}(X, e, y)$, where
$\alpha$ is whatever constant makes the vector sum to 1.

```python run
import numpy as np

# joint[cavity, toothache, catch], index 0 = true, 1 = false
joint = np.array([[[0.108, 0.012], [0.072, 0.008]],
                  [[0.016, 0.064], [0.144, 0.576]]])
print("total probability:", joint.sum())

unnormalised = joint[:, 0, :].sum(axis=1)          # toothache = true, sum out catch
print("P(Cavity, toothache) =", unnormalised)
print("P(Cavity | toothache) =", unnormalised / unnormalised.sum())

unnormalised = joint[:, 0, 0]                       # toothache and catch both true
print("P(Cavity | toothache, catch) =", unnormalised / unnormalised.sum())
```

This works, but it cannot scale. With $n$ Boolean variables the table has $2^n - 1$ free numbers:
a modest medical model with 40 variables needs a million million of them, far too many to store,
to sum, or to estimate from data. The way out is **independence**. Two variables are
**independent** if $P(X, Y) = P(X)\,P(Y)$; then their joint factorises into two small tables.
Full independence is rare in an interesting domain, but **conditional independence** is everywhere:
$X$ and $Y$ are conditionally independent given $Z$ if $P(X, Y \mid Z) = P(X \mid Z)\,P(Y \mid Z)$.
In the dentist's world, a toothache and the probe catching are both caused by a cavity, but once you
know whether there is a cavity, one tells you nothing more about the other. You can check this in
the table: $P(\mathit{toothache}, \mathit{catch} \mid \mathit{cavity}) = 0.108/0.2 = 0.54$, which
equals $P(\mathit{toothache} \mid \mathit{cavity})\,P(\mathit{catch} \mid \mathit{cavity}) = 0.6 \times 0.9$.

## Bayesian networks

A **Bayesian network** (also **belief network** or **Bayes net**) captures conditional
independence with a graph:

- Each node is a random variable.
- Directed edges form a **directed acyclic graph (DAG)**; an edge $X \to Y$ means $X$ is a
  **parent** of $Y$, usually because $X$ directly influences $Y$.
- Each node $X_i$ has a **conditional probability table (CPT)** giving
  $P(X_i \mid \mathit{Parents}(X_i))$ for every combination of the parents' values.

The burglary story becomes this network:

```text
   Burglary   P(b) = 0.001             Earthquake   P(e) = 0.002
         \                            /
          v                          v
                  Alarm
         B    E  | P(a | B, E)
         t    t  |  0.95
         t    f  |  0.94
         f    t  |  0.29
         f    f  |  0.001
          /                          \
         v                            v
   JohnCalls                     MaryCalls
   A | P(j | A)                  A | P(m | A)
   t |  0.90                     t |  0.70
   f |  0.05                     f |  0.01
```

The meaning of the network is a single equation: the full joint distribution is the product of the
local conditional probabilities,

$$P(x_1, \dots, x_n) = \prod_{i=1}^{n} P\big(x_i \mid \mathit{parents}(X_i)\big).$$

This follows from the **chain rule** $P(x_1, \dots, x_n) = \prod_i P(x_i \mid x_{i-1}, \dots, x_1)$
together with the assumption the network encodes: each variable is conditionally independent of its
other predecessors given its parents. For example, the probability that the alarm sounds, both
neighbours call, and there is neither a burglary nor an earthquake is

$$P(j, m, a, \lnot b, \lnot e) = P(j \mid a)\,P(m \mid a)\,P(a \mid \lnot b, \lnot e)\,P(\lnot b)\,P(\lnot e)
= 0.90 \times 0.70 \times 0.001 \times 0.999 \times 0.998 \approx 0.000628.$$

**Compactness.** A Boolean node with $k$ parents needs $2^k$ numbers. The burglary network needs
$1 + 1 + 4 + 2 + 2 = 10$, instead of $2^5 - 1 = 31$ for the full joint. For $n$ variables with at
most $k$ parents each, the network needs at most $n 2^k$ numbers rather than $2^n$: linear rather
than exponential in $n$. A network for diagnosing liver disorders with dozens of variables, or the
large networks used in genetics, would be impossible to write down as a joint table.

**Building a network.** Choose an order of the variables, ideally causes before effects. For each
variable, choose as parents a minimal set of earlier variables that make it conditionally
independent of the rest of the earlier ones, and fill in its CPT. A causal order gives a sparse
network with numbers that experts can estimate (how likely is an alarm given an earthquake?). A
poor order (say MaryCalls, JohnCalls, Earthquake, Burglary, Alarm) still yields a correct network,
but with more edges and with diagnostic probabilities such as $P(\mathit{earthquake} \mid
\mathit{burglary}, \mathit{alarm})$ that nobody can estimate well.

## Exact inference by enumeration

A query asks for $\mathbf{P}(X \mid \mathbf{e})$: the distribution of a query variable $X$ given
observed evidence $\mathbf{e}$, summing over the hidden variables $\mathbf{y}$. Combining the
recipe of the first section with the product formula gives **inference by enumeration**:

$$\mathbf{P}(X \mid \mathbf{e}) = \alpha \sum_{\mathbf{y}} \prod_i P(x_i \mid \mathit{parents}(X_i)).$$

```python run
from itertools import product

# each variable: (parents, CPT mapping parent values -> P(variable = True)); listed in topological order
BURGLARY = {
    "B": ([], {(): 0.001}),
    "E": ([], {(): 0.002}),
    "A": (["B", "E"], {(True, True): 0.95, (True, False): 0.94,
                       (False, True): 0.29, (False, False): 0.001}),
    "J": (["A"], {(True,): 0.90, (False,): 0.05}),
    "M": (["A"], {(True,): 0.70, (False,): 0.01}),
}

def prob(net, var, value, assignment):
    parents, cpt = net[var]
    p_true = cpt[tuple(assignment[p] for p in parents)]
    return p_true if value else 1 - p_true

def joint(net, assignment):
    result = 1.0
    for var in net:
        result *= prob(net, var, assignment[var], assignment)
    return result

def enumeration_ask(net, query, evidence):
    hidden = [v for v in net if v != query and v not in evidence]
    totals = {}
    for q in (True, False):
        totals[q] = 0.0
        for values in product([True, False], repeat=len(hidden)):
            assignment = {**evidence, query: q, **dict(zip(hidden, values))}
            totals[q] += joint(net, assignment)
    z = totals[True] + totals[False]
    return totals[True] / z

print("P(j, m, a, ~b, ~e) =", round(joint(BURGLARY, {"J": True, "M": True, "A": True,
                                                    "B": False, "E": False}), 6))
print("P(Burglary | john, mary calls) =", round(enumeration_ask(BURGLARY, "B", {"J": True, "M": True}), 4))
print("P(Burglary | john calls)       =", round(enumeration_ask(BURGLARY, "B", {"J": True}), 4))
print("P(Alarm | john, mary calls)    =", round(enumeration_ask(BURGLARY, "A", {"J": True, "M": True}), 4))
```

:::example How worried should you be?
**Problem.** Compute $P(\mathit{burglary} \mid j, m)$ by hand, and explain why it is so low when
both neighbours have called.

**Plan.** Enumerate the hidden variables $E$ and $A$ for each value of $B$, then normalise.

**Solution.**

1. For $b$ (burglary): $P(b)\sum_{e}P(e)\sum_{a}P(a \mid b, e)P(j \mid a)P(m \mid a)$. With
   $P(j \mid a)P(m \mid a) = 0.63$ and $P(j \mid \lnot a)P(m \mid \lnot a) = 0.0005$:
   - $e$: $0.002\,[0.95 \times 0.63 + 0.05 \times 0.0005] = 0.002 \times 0.598525$,
   - $\lnot e$: $0.998\,[0.94 \times 0.63 + 0.06 \times 0.0005] = 0.998 \times 0.59223$,
   - total $\approx 0.001197 + 0.591046 = 0.592243$, times $P(b) = 0.001$: $0.000592$.
2. For $\lnot b$: with $P(a \mid \lnot b, e) = 0.29$ and $P(a \mid \lnot b, \lnot e) = 0.001$,
   - $e$: $0.002\,[0.29 \times 0.63 + 0.71 \times 0.0005] \approx 0.000366$,
   - $\lnot e$: $0.998\,[0.001 \times 0.63 + 0.999 \times 0.0005] \approx 0.001127$,
   - total $0.001493$, times $P(\lnot b) = 0.999$: $0.001492$.
3. Normalise: $0.000592 / (0.000592 + 0.001492) \approx 0.284$.

**Check.** The program agrees: about 28%. Why so low? Burglaries are rare (1 in 1,000), and the
alarm has false triggers: an alarm with no burglary or earthquake still happens once in a thousand
days, and when it does both neighbours call with probability 0.63. The two explanations, "burglary"
and "false alarm", have similar prior weights, so the calls raise the probability of a burglary from
0.1% to 28%, a 280-fold increase, without making it likely. This is the base-rate effect from
math-222, now computed automatically through a chain of causes. If only John calls, the probability
is just 1.6%: John's calls are cheap evidence, because he also calls when the phone rings.
:::

Enumeration is a depth-first sum with $O(2^n)$ time, the same as summing the full joint, though
only $O(n)$ memory. It recomputes the same products many times. **Variable elimination** avoids
this by summing out hidden variables one at a time and storing the intermediate tables, called
**factors**, a form of dynamic programming. For networks that are **polytrees** (at most one
undirected path between any two nodes), variable elimination runs in time linear in the size of the
network. In general exact inference is NP-hard (it can encode satisfiability), so large networks
need approximate methods.

## Independence in the network: chains, forks and colliders

The edges of a Bayesian network tell you which variables can influence each other's probabilities.
Every path is built from three kinds of connection:

| Connection | Shape | Are $X$ and $Y$ dependent? | Given $Z$? |
|---|---|---|---|
| **Chain** | $X \to Z \to Y$ (Burglary → Alarm → JohnCalls) | yes | **no**: $Z$ blocks the path |
| **Fork** (common cause) | $X \leftarrow Z \to Y$ (JohnCalls ← Alarm → MaryCalls) | yes | **no**: $Z$ blocks the path |
| **Collider** (common effect) | $X \to Z \leftarrow Y$ (Burglary → Alarm ← Earthquake) | **no** | **yes**: observing $Z$ (or a descendant) opens the path |

The collider is the surprising one. Burglaries and earthquakes are independent: knowing there was
an earthquake does not make a burglary more or less likely. But once you know the alarm went off,
they become dependent: learning that there *was* an earthquake makes a burglary *less* likely,
because the earthquake already explains the alarm. This is called **explaining away**.

```python run
from itertools import product

BURGLARY = {
    "B": ([], {(): 0.001}),
    "E": ([], {(): 0.002}),
    "A": (["B", "E"], {(True, True): 0.95, (True, False): 0.94,
                       (False, True): 0.29, (False, False): 0.001}),
    "J": (["A"], {(True,): 0.90, (False,): 0.05}),
    "M": (["A"], {(True,): 0.70, (False,): 0.01}),
}

def ask(net, query, evidence):
    hidden = [v for v in net if v != query and v not in evidence]
    totals = {True: 0.0, False: 0.0}
    for q in (True, False):
        for values in product([True, False], repeat=len(hidden)):
            a = {**evidence, query: q, **dict(zip(hidden, values))}
            p = 1.0
            for var, (parents, cpt) in net.items():
                pt = cpt[tuple(a[x] for x in parents)]
                p *= pt if a[var] else 1 - pt
            totals[q] += p
    return totals[True] / (totals[True] + totals[False])

print("P(burglary)                       =", ask(BURGLARY, "B", {}))
print("P(burglary | earthquake)          =", ask(BURGLARY, "B", {"E": True}))
print("P(burglary | alarm)               =", round(ask(BURGLARY, "B", {"A": True}), 4))
print("P(burglary | alarm, earthquake)   =", round(ask(BURGLARY, "B", {"A": True, "E": True}), 4))
print()
print("P(mary calls)                     =", round(ask(BURGLARY, "M", {}), 4))
print("P(mary calls | john calls)        =", round(ask(BURGLARY, "M", {"J": True}), 4))
print("P(mary calls | john calls, alarm) =", round(ask(BURGLARY, "M", {"J": True, "A": True}), 4))
print("P(mary calls | alarm)             =", round(ask(BURGLARY, "M", {"A": True}), 4))
```

The first two lines show Burglary and Earthquake are independent (0.001 either way). Given the
alarm, a burglary is 37% likely, but adding the earthquake drops it to 0.3%: explained away. The
last four lines show the fork: John's call makes Mary's call more than three times as likely
(0.04 against about 0.012, because it suggests the alarm went off), but once the alarm is known,
John's call adds nothing: 0.7 with or without it.

These rules combine into a graphical test called **d-separation**: two variables are independent
given evidence $Z$ if *every* undirected path between them is **blocked**, where a path is blocked
if it contains a chain or fork whose middle node is in $Z$, or a collider whose middle node is *not*
in $Z$ and has no descendant in $Z$. A useful special case is the **Markov blanket** of a node: its
parents, its children and its children's other parents. A node is conditionally independent of
every other node in the network given its Markov blanket, which is why sampling methods only ever
need to look at a node's blanket.

## Approximate inference by sampling

When exact inference is too expensive, estimate the probabilities by simulation, just as you
estimated probabilities in math-222 by Monte Carlo. **Prior sampling** generates complete samples
from the network: visit the variables in topological order and draw each from its CPT given the
already-sampled parents. The fraction of samples with some property estimates its probability, and
by the law of large numbers the estimate converges to the truth.

**Rejection sampling** answers a query $P(X \mid \mathbf{e})$ by generating prior samples, throwing
away those that disagree with the evidence, and counting $X$ among the rest. It is simple and
unbiased, but wasteful when the evidence is unlikely: if $P(\mathbf{e}) = 0.002$, it rejects 998 of
every 1,000 samples.

**Likelihood weighting** fixes the evidence variables to their observed values instead of sampling
them, and compensates by giving each sample a **weight**: the product of the probabilities of the
evidence values given their parents. Samples that make the evidence likely count more. Every sample
is used, but if the evidence sits downstream of rare events (as the calls do here), most weights are
tiny and a few samples dominate.

```python run
import numpy as np

def burglary_estimates(seed, N=1_000_000):
    rng = np.random.default_rng(seed)
    # prior sampling, vectorised: one array entry per sample, in topological order
    B = rng.random(N) < 0.001
    E = rng.random(N) < 0.002
    A = rng.random(N) < np.where(B, np.where(E, 0.95, 0.94), np.where(E, 0.29, 0.001))
    J = rng.random(N) < np.where(A, 0.90, 0.05)
    M = rng.random(N) < np.where(A, 0.70, 0.01)
    keep = J & M                                         # rejection sampling
    rejection = B[keep].mean()
    # likelihood weighting: J and M are fixed to True; weight = P(j | A) P(m | A)
    w = np.where(A, 0.90, 0.05) * np.where(A, 0.70, 0.01)
    weighting = (w * B).sum() / w.sum()
    return keep.sum(), rejection, weighting

print("exact answer: 0.2842")
for seed in range(3):
    kept, rej, lw = burglary_estimates(seed)
    print(f"seed {seed}: rejection kept {kept} of 1,000,000 samples -> {rej:.4f};"
          f"  likelihood weighting -> {lw:.4f}")
```

Both estimators land near the exact 0.284, but rejection sampling kept only about 2,100 of a million
samples, because both neighbours call on only about 0.2% of days. For networks with many evidence
variables, both methods degrade, and the method of choice is **Markov chain Monte Carlo (MCMC)**,
such as **Gibbs sampling**: start from any state consistent with the evidence, and repeatedly
resample one non-evidence variable from its distribution given its Markov blanket. The sequence of
states is a Markov chain whose long-run distribution is the posterior.

:::aside Where Bayesian networks are used
Bayesian networks and their relatives are everywhere uncertainty must be reasoned about explicitly.
**Naive Bayes** classifiers, such as the spam filter of math-222, are the simplest Bayes net: one
class node with every feature as a child. **Hidden Markov models** and **dynamic Bayesian
networks** unroll a network over time for speech recognition, robot localisation and tracking.
Medical diagnosis systems (Pathfinder, for lymph-node diseases, in the late 1980s, was one of the
first to match expert pathologists), fault diagnosis in printers and spacecraft, genetics (linkage
analysis is inference in a pedigree network) and the **causal inference** of Pearl's later work
(which asks what happens if you *intervene*, not just observe) all build on the ideas of this
lesson. **Probabilistic programming** languages let you write a generative model as a program and
get the sampling machinery for free.
:::

:::warning Common mistakes
1. **Reading edges only as causes.** Edges encode conditional independence; a causal order gives
   compact, understandable networks, but a network built in another order can be equally correct.
   And a missing edge is a strong claim: it asserts an independence.
2. **Forgetting to normalise.** Enumeration computes $P(X, \mathbf{e})$; divide by the sum over the
   values of $X$ to get $P(X \mid \mathbf{e})$. Unnormalised numbers like 0.000592 are not answers.
3. **Assuming independent causes stay independent.** Burglary and Earthquake are independent, but
   not once the alarm (or a call, a descendant of the alarm) is observed. Observing a common effect
   *creates* dependence.
4. **Using `1 - p` for the wrong value.** A CPT row gives $P(X = \text{true} \mid \text{parents})$;
   the probability of false is one minus it. Mixing these up silently gives plausible-looking but
   wrong answers; always check that a computed distribution sums to 1.
5. **Sampling out of order.** Prior sampling must visit parents before children (topological
   order), or the CPT lookups use unsampled values.
6. **Trusting rejection sampling with rare evidence.** The estimate is unbiased, but if only a
   handful of samples survive, its error is huge. Count how many samples were kept.
:::

:::quiz Quick check
- q: "A Bayesian network over 6 Boolean variables has nodes with 0, 0, 1, 2, 2 and 3 parents. How many numbers do its CPTs contain?"
  options: ["16", "19", "63", "12"]
  answer: B
  solution: |
    1. A Boolean node with $k$ parents needs one number per combination of parent values: $2^k$.
    2. Sum: $2^0 + 2^0 + 2^1 + 2^2 + 2^2 + 2^3 = 1 + 1 + 2 + 4 + 4 + 8 = 19$: **B**.
    3. 63 is $2^6 - 1$, the size of the full joint distribution. 12 and 16 come from adding the parent counts or other slips.
- q: "In the burglary network, which pairs are independent when **nothing** is observed? Select all that apply."
  type: multi
  options: ["Burglary and Earthquake", "JohnCalls and MaryCalls", "Burglary and MaryCalls", "Earthquake and JohnCalls"]
  answer: [A]
  solution: |
    1. Burglary → Alarm ← Earthquake is a collider; with Alarm and its descendants unobserved, the path is blocked, so A is independent.
    2. JohnCalls ← Alarm → MaryCalls is a fork with an unobserved middle: open, so B is dependent.
    3. Burglary → Alarm → MaryCalls is a chain with an unobserved middle: open, so C is dependent.
    4. Earthquake → Alarm → JohnCalls is likewise an open chain, so D is dependent.
    5. Only **A**.
- q: "The alarm is known to have gone off. Then you learn there was an earthquake. What happens to the probability of a burglary?"
  options: ["It goes up, because more evidence of trouble has arrived", "It goes down, because the earthquake explains the alarm", "It stays the same, because Burglary and Earthquake are independent", "It becomes exactly zero"]
  answer: B
  solution: |
    1. Given the alarm (a common effect), Burglary and Earthquake become dependent.
    2. The earthquake is an alternative explanation of the alarm, so burglary is **explained away**: its probability falls from about 0.37 to about 0.003. Answer **B**.
    3. C confuses marginal independence with conditional independence; D is wrong because a burglary during an earthquake is still possible.
- q: "Why does likelihood weighting use every sample while rejection sampling does not?"
  options: ["It fixes evidence variables to their observed values and weights each sample by the likelihood of the evidence", "It samples variables in reverse topological order", "It only works when the evidence is very likely", "It uses Gibbs sampling inside"]
  answer: A
  solution: |
    1. Rejection sampling draws evidence variables like any other and discards samples that disagree.
    2. Likelihood weighting never samples the evidence: it sets it, so no sample disagrees, and corrects the bias with a weight $\prod P(e_i \mid \text{parents})$: **A**.
    3. B is false (both use topological order); C is false (it helps most when evidence is *un*likely); D describes MCMC, a different method.
:::

## Exercises

:::exercise [easy] One entry of the joint
Write `joint_probability(net, assignment)` for networks in the lesson's format: `net` maps each
variable, in topological order, to `(parents, cpt)`, where `cpt` maps a tuple of parent values to
the probability that the variable is `True`. `assignment` gives a value to every variable.

```python starter
def joint_probability(net, assignment):
    # your code here
    pass
```

```python tests
NET = {
    "B": ([], {(): 0.001}), "E": ([], {(): 0.002}),
    "A": (["B", "E"], {(True, True): 0.95, (True, False): 0.94, (False, True): 0.29, (False, False): 0.001}),
    "J": (["A"], {(True,): 0.90, (False,): 0.05}), "M": (["A"], {(True,): 0.70, (False,): 0.01}),
}
p = joint_probability(NET, {"B": False, "E": False, "A": True, "J": True, "M": True})
assert abs(p - 0.000628) < 1e-6, p
q = joint_probability(NET, {"B": False, "E": False, "A": False, "J": False, "M": False})
assert abs(q - 0.999 * 0.998 * 0.999 * 0.95 * 0.99) < 1e-12
from itertools import product
total = sum(joint_probability(NET, dict(zip("BEAJM", v))) for v in product([True, False], repeat=5))
assert abs(total - 1) < 1e-12, "the joint must sum to 1"
```

:::solution
```python
def joint_probability(net, assignment):
    result = 1.0
    for var, (parents, cpt) in net.items():
        p_true = cpt[tuple(assignment[p] for p in parents)]
        result *= p_true if assignment[var] else 1 - p_true
    return result
```
This is the defining equation of a Bayesian network, $P(x_1, \dots, x_n) = \prod_i P(x_i \mid
\mathit{parents}(X_i))$. The last test checks that the 32 entries sum to 1, which is guaranteed
when every CPT row is a proper distribution: a good sanity check for any network you build.
:::
:::

:::exercise [easy] Counting parameters
Write `count_parameters(parents)`, where `parents` maps each Boolean variable to the list of its
parents. Return a pair: the number of CPT entries the network needs, and the number of free
parameters in the full joint distribution over the same variables ($2^n - 1$).

```python starter
def count_parameters(parents):
    # your code here
    pass
```

```python tests
burglary = {"B": [], "E": [], "A": ["B", "E"], "J": ["A"], "M": ["A"]}
assert count_parameters(burglary) == (10, 31)
naive_bayes = {"Spam": [], **{f"w{i}": ["Spam"] for i in range(20)}}
assert count_parameters(naive_bayes) == (41, 2**21 - 1)
assert count_parameters({"X": []}) == (1, 1)
```

:::solution
```python
def count_parameters(parents):
    network = sum(2 ** len(p) for p in parents.values())
    full = 2 ** len(parents) - 1
    return network, full
```
A Boolean node with $k$ parents needs one probability for each of the $2^k$ parent combinations
(the probability of `False` is one minus it). The naive Bayes spam model with 20 words needs 41
numbers instead of over two million, and adding a word adds two numbers rather than doubling the
table. That difference is why naive Bayes can be learnt from modest amounts of data.
:::
:::

:::exercise [medium] Inference by enumeration
Write `enumeration_ask(net, query, evidence)` returning $P(\text{query} = \text{True} \mid
\text{evidence})$ for a network in the lesson's format. `evidence` maps observed variables to
values.

```python starter
from itertools import product

def enumeration_ask(net, query, evidence):
    # your code here
    pass
```

```python tests
NET = {
    "B": ([], {(): 0.001}), "E": ([], {(): 0.002}),
    "A": (["B", "E"], {(True, True): 0.95, (True, False): 0.94, (False, True): 0.29, (False, False): 0.001}),
    "J": (["A"], {(True,): 0.90, (False,): 0.05}), "M": (["A"], {(True,): 0.70, (False,): 0.01}),
}
assert abs(enumeration_ask(NET, "B", {"J": True, "M": True}) - 0.284172) < 1e-5
assert abs(enumeration_ask(NET, "B", {}) - 0.001) < 1e-12
assert abs(enumeration_ask(NET, "E", {"A": True}) - 0.231009) < 1e-5
assert abs(enumeration_ask(NET, "J", {"B": True}) - 0.849017) < 1e-5, enumeration_ask(NET, "J", {"B": True})
SPRINKLER = {
    "C": ([], {(): 0.5}), "S": (["C"], {(True,): 0.1, (False,): 0.5}),
    "R": (["C"], {(True,): 0.8, (False,): 0.2}),
    "W": (["S", "R"], {(True, True): 0.99, (True, False): 0.90, (False, True): 0.90, (False, False): 0.0}),
}
assert abs(enumeration_ask(SPRINKLER, "R", {"W": True}) - 0.707928) < 1e-5
```

:::hint
List the hidden variables. For each value of the query, sum `joint_probability` over every
combination of hidden values (use `itertools.product`), then divide the `True` total by the sum of
both totals.
:::

:::solution
```python
from itertools import product

def enumeration_ask(net, query, evidence):
    def joint(a):
        result = 1.0
        for var, (parents, cpt) in net.items():
            p = cpt[tuple(a[x] for x in parents)]
            result *= p if a[var] else 1 - p
        return result

    hidden = [v for v in net if v != query and v not in evidence]
    totals = {}
    for q in (True, False):
        totals[q] = sum(joint({**evidence, query: q, **dict(zip(hidden, values))})
                        for values in product([True, False], repeat=len(hidden)))
    return totals[True] / (totals[True] + totals[False])
```
The query $P(\mathit{john} \mid \mathit{burglary})$ runs in the causal direction:
$0.94 \times 0.90 + 0.06 \times 0.05$ (for no earthquake) mixed with $0.95 \times 0.90 + 0.05
\times 0.05$ (earthquake), about 0.849. The same function answers diagnostic, causal and mixed
queries; the network does not care which direction you reason in.
:::
:::

:::exercise [medium] Rejection sampling
Write `rejection_sampling(net, query, evidence, n, rng)` that draws `n` prior samples (visiting
variables in the order of `net`, using `rng.random()` for each draw), rejects those inconsistent
with the evidence, and returns the fraction of the remaining samples in which `query` is `True`.
Return `None` if every sample is rejected.

```python starter
import random

def rejection_sampling(net, query, evidence, n, rng):
    # your code here
    pass
```

```python tests
import random
SPRINKLER = {
    "C": ([], {(): 0.5}), "S": (["C"], {(True,): 0.1, (False,): 0.5}),
    "R": (["C"], {(True,): 0.8, (False,): 0.2}),
    "W": (["S", "R"], {(True, True): 0.99, (True, False): 0.90, (False, True): 0.90, (False, False): 0.0}),
}
est = rejection_sampling(SPRINKLER, "R", {"S": True}, 20000, random.Random(1))
assert abs(est - 0.3) < 0.03, est
est = rejection_sampling(SPRINKLER, "R", {"W": True}, 20000, random.Random(2))
assert abs(est - 0.708) < 0.03, est
est = rejection_sampling(SPRINKLER, "C", {}, 20000, random.Random(3))
assert abs(est - 0.5) < 0.03, est
assert rejection_sampling(SPRINKLER, "R", {"S": False, "R": False, "W": True}, 500, random.Random(4)) is None, \
    "wet grass with no sprinkler and no rain is impossible"
```

:::hint
Write `prior_sample(net, rng)` that builds a dictionary, setting each variable to
`rng.random() < p_true`, where `p_true` comes from its CPT row for the parents already sampled.
:::

:::solution
```python
import random

def rejection_sampling(net, query, evidence, n, rng):
    def prior_sample():
        sample = {}
        for var, (parents, cpt) in net.items():
            p_true = cpt[tuple(sample[p] for p in parents)]
            sample[var] = rng.random() < p_true
        return sample

    kept = hits = 0
    for _ in range(n):
        s = prior_sample()
        if all(s[v] == val for v, val in evidence.items()):
            kept += 1
            hits += s[query]
    return hits / kept if kept else None
```
`P(Rain | sprinkler)` is exactly 0.3: of the samples where the sprinkler is on (30% of them),
about 30% also have rain. The estimate's standard error is about
$\sqrt{0.3 \times 0.7 / 6000} \approx 0.006$, so the tolerance of 0.03 is comfortable. Booleans add
as 0 and 1, so `hits += s[query]` counts the `True` cases. The last test asks about impossible
evidence ($P(\mathbf{e}) = 0$), where every sample is rejected; a well-behaved function reports
that rather than dividing by zero.
:::
:::

:::exercise [hard] Likelihood weighting
Write `likelihood_weighting(net, query, evidence, n, rng)`. For each of `n` samples, visit the
variables in order: an evidence variable is set to its observed value and the sample's weight is
multiplied by the probability of that value given its parents; any other variable is sampled with
`rng.random()`. Return the weighted fraction of samples with `query` true.

```python starter
import random

def likelihood_weighting(net, query, evidence, n, rng):
    # your code here
    pass
```

```python tests
import random
SPRINKLER = {
    "C": ([], {(): 0.5}), "S": (["C"], {(True,): 0.1, (False,): 0.5}),
    "R": (["C"], {(True,): 0.8, (False,): 0.2}),
    "W": (["S", "R"], {(True, True): 0.99, (True, False): 0.90, (False, True): 0.90, (False, False): 0.0}),
}
est = likelihood_weighting(SPRINKLER, "R", {"S": True, "W": True}, 20000, random.Random(5))
assert abs(est - 0.3204) < 0.03, est
est = likelihood_weighting(SPRINKLER, "C", {"S": True}, 20000, random.Random(6))
assert abs(est - 1 / 6) < 0.03, est
est = likelihood_weighting(SPRINKLER, "S", {"C": True, "R": True}, 20000, random.Random(7))
assert abs(est - 0.1) < 0.02, "with evidence only on S's ancestors and siblings, S keeps its CPT value"
```

:::hint
Keep `weight = 1.0` per sample. For an evidence variable, look up `p_true` from its CPT row and
multiply the weight by `p_true` or `1 - p_true` depending on the observed value. Accumulate the
weights of samples where the query is true, and the total weight.
:::

:::solution
```python
import random

def likelihood_weighting(net, query, evidence, n, rng):
    weight_true = total = 0.0
    for _ in range(n):
        sample, weight = {}, 1.0
        for var, (parents, cpt) in net.items():
            p_true = cpt[tuple(sample[p] for p in parents)]
            if var in evidence:
                sample[var] = evidence[var]
                weight *= p_true if evidence[var] else 1 - p_true
            else:
                sample[var] = rng.random() < p_true
        total += weight
        if sample[query]:
            weight_true += weight
    return weight_true / total
```
For $P(\mathit{Cloudy} \mid \mathit{sprinkler})$: cloudy samples get weight $0.1$ and clear ones
$0.5$, each about half the time, so the estimate is $0.05 / (0.05 + 0.25) = 1/6$, exactly Bayes'
rule. Likelihood weighting is consistent (it converges to the right answer), but notice that
evidence only influences the sampling of variables *after* it in the order: the weights do all the
correcting for evidence on later variables, and if those weights are mostly tiny, few samples carry
the estimate.
:::
:::

:::exercise [hard] d-separation
Write `d_separated(parents, x, y, z)`: `parents` maps every node of a DAG to its list of parents,
`x` and `y` are nodes, and `z` is a set of observed nodes. Return `True` if `x` and `y` are
d-separated (hence conditionally independent) given `z`.

```python starter
def d_separated(parents, x, y, z):
    # your code here
    pass
```

```python tests
burglary = {"B": [], "E": [], "A": ["B", "E"], "J": ["A"], "M": ["A"]}
assert d_separated(burglary, "B", "E", set()) is True, "collider, unobserved"
assert d_separated(burglary, "B", "E", {"A"}) is False, "explaining away"
assert d_separated(burglary, "B", "E", {"J"}) is False, "observing a descendant of the collider also opens it"
assert d_separated(burglary, "J", "M", set()) is False, "fork, unobserved"
assert d_separated(burglary, "J", "M", {"A"}) is True, "fork, observed"
assert d_separated(burglary, "B", "J", {"A"}) is True, "chain, observed"
assert d_separated(burglary, "B", "M", {"J"}) is False
chain = {"X": [], "Y": ["X"], "Z": ["Y"], "W": ["Z"]}
assert d_separated(chain, "X", "W", {"Z"}) is True
assert d_separated(chain, "X", "W", set()) is False
```

:::hint
Use the "reachability" algorithm (Koller and Friedman, *Probabilistic Graphical Models*). First
compute the set of nodes that are in `z` or have a descendant in `z` (the ancestors of `z`, plus `z`).
Then search over pairs `(node, direction)`, where `"up"` means you arrived from a child and
`"down"` from a parent, starting from `(x, "up")`. Arriving `"up"` at an unobserved node, you may
go up to its parents and down to its children. Arriving `"down"`: if the node is unobserved you may
continue down to its children; if the node is in the ancestor set (an activated collider) you may
go up to its parents. `y` is d-separated from `x` if it is never reached at an unobserved node.
:::

:::solution
```python
def d_separated(parents, x, y, z):
    children = {n: [] for n in parents}
    for n, ps in parents.items():
        for p in ps:
            children[p].append(n)

    # nodes that are observed or have an observed descendant
    ancestors_of_z = set()
    stack = list(z)
    while stack:
        n = stack.pop()
        if n not in ancestors_of_z:
            ancestors_of_z.add(n)
            stack.extend(parents[n])

    visited, reachable = set(), set()
    stack = [(x, "up")]
    while stack:
        node, direction = stack.pop()
        if (node, direction) in visited:
            continue
        visited.add((node, direction))
        if node not in z:
            reachable.add(node)
        if direction == "up" and node not in z:
            stack.extend((p, "up") for p in parents[node])
            stack.extend((c, "down") for c in children[node])
        elif direction == "down":
            if node not in z:
                stack.extend((c, "down") for c in children[node])
            if node in ancestors_of_z:
                stack.extend((p, "up") for p in parents[node])
    return y not in reachable
```
The direction records how the path entered a node, which decides what kind of connection the node
forms. Entering from a child and leaving to a parent or another child is a chain or a fork through
the node, open only if the node is unobserved. Entering from a parent and leaving to a child is a
chain, again open only if unobserved. Entering from a parent and leaving to another parent is a
**collider**, open only if the node or one of its descendants is observed, which is exactly the
ancestor set. The search visits each (node, direction) pair once, so it runs in time linear in the
size of the graph. This is the test behind the table of chains, forks and colliders, applied to
every path at once.
:::
:::

:::summary
- Any query can be answered from the **full joint distribution** by selecting the evidence, **summing out** hidden variables and **normalising**, but the table has $2^n$ entries.
- A **Bayesian network** is a DAG with a **CPT** at each node; it represents the joint as $\prod_i P(x_i \mid \mathit{parents}(X_i))$, needing about $n 2^k$ numbers instead of $2^n$.
- **Inference by enumeration** gives exact posteriors (both neighbours calling raises the probability of a burglary to about 28%); variable elimination saves repeated work, but exact inference is NP-hard in general.
- **Chains** and **forks** are blocked by observing the middle node; **colliders** are blocked unless the middle node or a descendant is observed, which produces **explaining away**. **d-separation** and the **Markov blanket** read independence off the graph.
- **Rejection sampling** discards samples that contradict the evidence; **likelihood weighting** fixes the evidence and weights samples; MCMC methods such as **Gibbs sampling** handle large networks with much evidence.
:::
