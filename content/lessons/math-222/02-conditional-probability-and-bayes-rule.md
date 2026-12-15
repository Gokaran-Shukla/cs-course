---
title: "Conditional probability and Bayes' rule"
minutes: 80
objectives:
  - "Compute conditional probabilities and use the multiplication rule and probability trees"
  - "Split a hard probability into cases with the law of total probability"
  - "Apply Bayes' rule and explain the base-rate fallacy with natural frequencies"
  - "Test events for independence and tell independence apart from disjointness"
  - "Update beliefs on several pieces of evidence, as a naive Bayes spam filter does"
---

A bank's fraud detector catches 99% of fraudulent card payments and wrongly flags only 1% of
honest ones. Fraud is rare: about 1 payment in 1,000. Your payment has just been flagged. How
likely is it that it really is fraud? Most people, including many doctors faced with the same
question about a medical test, answer "about 99%". The correct answer is about **9%**. The gap
between those two numbers is the subject of this lesson: how the probability of an event
changes when you learn something, and why getting the direction of the condition right matters
so much. The tool that fixes it, Bayes' rule, also powers spam filters, speech recognisers and
much of modern machine learning.

## Conditional probability

Learning that an event $B$ has happened shrinks the world of possibilities to $B$. The
**conditional probability** of $A$ given $B$ measures how much of that smaller world $A$
occupies:

$$
P(A \mid B) = \frac{P(A \cap B)}{P(B)}, \qquad \text{defined when } P(B) > 0.
$$

Read the bar $\mid$ as "given". $P(A)$ is the **unconditional** (or prior) probability;
$P(A \mid B)$ is the probability **after** learning $B$.

With equally likely outcomes the formula becomes a count inside $B$:
$P(A \mid B) = |A \cap B| / |B|$. For example, roll two dice and suppose you are told the sum is
8. Of the five outcomes $(2,6), (3,5), (4,4), (5,3), (6,2)$, exactly one is a double, so
$P(\text{double} \mid \text{sum} = 8) = 1/5$, although $P(\text{double}) = 6/36 = 1/6$.

```python run
from itertools import product
from fractions import Fraction

omega = list(product(range(1, 7), repeat=2))

def P(event, given=lambda w: True):
    inside = [w for w in omega if given(w)]                 # the shrunken world
    return Fraction(sum(1 for w in inside if event(w)), len(inside))

double = lambda w: w[0] == w[1]
sum8 = lambda w: w[0] + w[1] == 8
print("P(double)           =", P(double))
print("P(double | sum = 8) =", P(double, sum8))
print("P(sum = 8 | double) =", P(sum8, double))
```

The last two lines show that $P(A \mid B)$ and $P(B \mid A)$ are different numbers
($1/5$ and $1/6$ here). Confusing them is the most expensive mistake in this whole subject.

## The multiplication rule and probability trees

Rearranging the definition gives the **multiplication rule**:

$$
P(A \cap B) = P(B)\,P(A \mid B) = P(A)\,P(B \mid A).
$$

For several events it chains: $P(A_1 \cap A_2 \cap A_3) = P(A_1)\,P(A_2 \mid A_1)\,P(A_3 \mid A_1 \cap A_2)$.
This is natural for experiments that happen in stages. Draw two cards without replacement: the
chance that both are aces is

$$
P(\text{1st ace}) \cdot P(\text{2nd ace} \mid \text{1st ace}) = \frac{4}{52} \cdot \frac{3}{51} = \frac{1}{221}.
$$

A **probability tree** draws the stages: each branch is labelled with a conditional probability,
the probability of a path is the product along it, and the probability of an event is the sum
over the paths that lead to it.

```text
                    ace (4/52) ----- ace (3/51)      -> 4/52 * 3/51  = 12/2652
                  /             \--- not ace (48/51) -> 4/52 * 48/51 = 192/2652
   first card --<
                  \                 ace (4/51)       -> 48/52 * 4/51 = 192/2652
                    not ace (48/52)-not ace (47/51)  -> 48/52 * 47/51 = 2256/2652
```

The four leaves add up to $2652/2652 = 1$, a quick check that the tree is complete.

## The law of total probability

Often $P(A)$ is hard to see directly but easy once you know which "case" you are in. If the
events $B_1, \dots, B_k$ form a **partition** of $\Omega$ (they are disjoint and their union is
$\Omega$), then

$$
P(A) = \sum_{i=1}^{k} P(A \mid B_i)\,P(B_i).
$$

This is the **law of total probability**. It is just the tree read off: $A$ happens along one
path per case, and each path has probability $P(B_i)P(A \mid B_i)$. In the card tree, the second
card is an ace with probability $\tfrac{12 + 192}{2652} = \tfrac{4}{52}$: by symmetry the second
card is no more or less likely to be an ace than the first, even though it was dealt "after".

:::example Which machine made the faulty part?
**Problem.** A factory has three machines. Machine A makes 50% of the parts, B makes 30% and C
makes 20%. Their defect rates are 1%, 2% and 3%. What fraction of all parts is defective? If a
part is defective, what is the probability that machine C made it?

**Plan.** The machines partition the parts, so use total probability for the first question.
The second reverses the condition: we know $P(\text{defective} \mid C)$ but want
$P(C \mid \text{defective})$. Use the definition of conditional probability.

**Solution.**

1. $P(D) = 0.01 \cdot 0.5 + 0.02 \cdot 0.3 + 0.03 \cdot 0.2 = 0.005 + 0.006 + 0.006 = 0.017$.
2. $P(C \mid D) = \dfrac{P(C \cap D)}{P(D)} = \dfrac{0.03 \cdot 0.2}{0.017} = \dfrac{0.006}{0.017} \approx 0.353$.
3. Similarly $P(A \mid D) = 0.005/0.017 \approx 0.294$ and $P(B \mid D) \approx 0.353$.

```python run
shares = {"A": 0.5, "B": 0.3, "C": 0.2}
rates = {"A": 0.01, "B": 0.02, "C": 0.03}

p_def = sum(shares[m] * rates[m] for m in shares)           # law of total probability
print("P(defective) =", round(p_def, 4))
for m in shares:
    print(f"P({m} | defective) = {shares[m] * rates[m] / p_def:.3f}")
```

**Check.** The three posterior probabilities add up to 1, as they must, since a defective part
was made by exactly one machine. Machine C makes only 20% of parts but 35% of the defects,
because its defect rate is three times A's.
:::

## Bayes' rule

Step 2 of the example is an instance of **Bayes' rule**, named after the Reverend Thomas Bayes
(published in 1763). Combine the multiplication rule with the law of total probability:

$$
P(B \mid A) = \frac{P(A \mid B)\,P(B)}{P(A)} = \frac{P(A \mid B)\,P(B)}{P(A \mid B)\,P(B) + P(A \mid B^c)\,P(B^c)}.
$$

Each piece has a name you will meet again in lesson 7 and in machine learning:

| Term | Name | In the fraud example |
|---|---|---|
| $P(B)$ | **prior**: belief before the evidence | $P(\text{fraud}) = 0.001$ |
| $P(A \mid B)$ | **likelihood**: how well $B$ explains the evidence | $P(\text{flag} \mid \text{fraud}) = 0.99$ |
| $P(A)$ | **evidence** (normalising constant) | $P(\text{flag})$ |
| $P(B \mid A)$ | **posterior**: belief after the evidence | $P(\text{fraud} \mid \text{flag})$ |

:::example The flagged payment
**Problem.** Fraud occurs in 0.1% of payments. The detector flags 99% of frauds
(its **sensitivity** or **true positive rate**) and 1% of honest payments (its
**false positive rate**). A payment is flagged. What is $P(\text{fraud} \mid \text{flag})$?

**Plan.** Bayes' rule with $B = $ fraud and $A = $ flag. Then check the answer with **natural
frequencies**: imagine a concrete population and count people instead of multiplying decimals.

**Solution.**

1. Numerator: $P(\text{flag} \mid \text{fraud})P(\text{fraud}) = 0.99 \times 0.001 = 0.00099$.
2. Honest payments flagged: $P(\text{flag} \mid \text{honest})P(\text{honest}) = 0.01 \times 0.999 = 0.00999$.
3. Evidence: $P(\text{flag}) = 0.00099 + 0.00999 = 0.01098$.
4. Posterior: $0.00099 / 0.01098 \approx 0.090$.

**Check with natural frequencies.** Take 100,000 payments. About 100 are fraud, and 99 of those
are flagged. Of the 99,900 honest payments, 1% means 999 are flagged. So 1,098 payments are
flagged and only 99 of them are fraud: $99/1098 \approx 9.0\%$.

```text
100,000 payments
 ├── 100 fraud ──────── 99 flagged,    1 missed
 └── 99,900 honest ─── 999 flagged, 98,901 cleared
                       -----
                     1,098 flagged, of which 99 are fraud  ->  9.0%
```

The detector is excellent, yet most flags are false alarms, because honest payments outnumber
frauds 999 to 1. Ignoring the prior is called the **base-rate fallacy**.
:::

A simulation makes the same point without any formula:

```python run
import numpy as np

rng = np.random.default_rng(42)
n = 1_000_000
fraud = rng.random(n) < 0.001                       # True for about 0.1% of payments
flag = np.where(fraud, rng.random(n) < 0.99,        # frauds flagged with prob 0.99
                       rng.random(n) < 0.01)        # honest flagged with prob 0.01

print("payments flagged:", flag.sum())
print("estimated P(fraud | flag):", round(fraud[flag].mean(), 4))
print("estimated P(flag | fraud):", round(flag[fraud].mean(), 4))
```

`fraud[flag]` keeps only the flagged payments: that is conditioning, done with a Boolean mask.

## Independence

Events $A$ and $B$ are **independent** if learning one tells you nothing about the other:
$P(A \mid B) = P(A)$. The symmetric form, which also works when $P(B) = 0$, is the definition:

$$
A, B \text{ independent} \iff P(A \cap B) = P(A)\,P(B).
$$

Some independence comes from the physics of the experiment (separate coin tosses). Some is a
coincidence of numbers that you can only find by checking. For two dice, "the sum is 7" and "the
first die shows 6" are independent ($1/36 = 1/6 \cdot 1/6$): whatever the first die shows, exactly
one value of the second gives 7. But "the sum is 8" and "the first die shows 6" are not
($1/36 \ne 5/36 \cdot 1/6$), because a first die of 1 makes a sum of 8 impossible.

**Disjoint is not independent.** If $A$ and $B$ are disjoint and both have positive probability,
then $P(A \cap B) = 0 \ne P(A)P(B)$: knowing $A$ happened tells you for certain that $B$ did not.
Disjoint events are as *dependent* as events can be.

For more than two events, **mutual independence** requires the product rule for every
sub-collection: $P(A \cap B) = P(A)P(B)$, $P(A \cap C) = P(A)P(C)$, $P(B \cap C) = P(B)P(C)$
**and** $P(A \cap B \cap C) = P(A)P(B)P(C)$. Pairwise independence is not enough:

```python run
from itertools import product
from fractions import Fraction

omega = list(product("HT", repeat=2))              # two fair coins
P = lambda e: Fraction(sum(1 for w in omega if e(w)), len(omega))
A = lambda w: w[0] == "H"                         # first coin heads
B = lambda w: w[1] == "H"                         # second coin heads
C = lambda w: w[0] == w[1]                        # the coins agree

print("P(A and B) =", P(lambda w: A(w) and B(w)), " P(A)P(B) =", P(A) * P(B))
print("P(A and C) =", P(lambda w: A(w) and C(w)), " P(A)P(C) =", P(A) * P(C))
print("P(B and C) =", P(lambda w: B(w) and C(w)), " P(B)P(C) =", P(B) * P(C))
print("P(A,B,C)   =", P(lambda w: A(w) and B(w) and C(w)), " product =", P(A) * P(B) * P(C))
```

Each pair is independent, but once you know $A$ and $B$, you know $C$ for certain. This matters
in computing: a hash family that is only "pairwise independent" gives guarantees about pairs of
keys and none about triples.

Events can also be **conditionally independent** given $C$: $P(A \cap B \mid C) = P(A \mid C)P(B \mid C)$.
Two flags from two different detectors on the same payment are plausibly independent *given*
whether the payment is fraud, but not unconditionally, since both are more likely when it is.

## Updating on more evidence

Bayes' rule can be applied again and again: today's posterior is tomorrow's prior. Suppose the
flagged payment goes through a second, independent detector with the same error rates, and it
is flagged again. Assuming the two flags are conditionally independent given fraud or honesty,
start from the prior $0.0902$:

$$
P(\text{fraud} \mid \text{2 flags}) = \frac{0.99 \times 0.0902}{0.99 \times 0.0902 + 0.01 \times 0.9098} \approx 0.908.
$$

Two flags take you from 0.1% to 91%. Applying the rule in one go with the likelihood
$0.99^2$ against $0.01^2$ gives the same answer, as it must.

A **naive Bayes classifier** uses exactly this idea with many pieces of evidence. To decide if an
email is spam, it treats each word as evidence and assumes (naively) that words are
conditionally independent given the class:

$$
P(\text{spam} \mid w_1, \dots, w_n) \propto P(\text{spam}) \prod_{i=1}^{n} P(w_i \mid \text{spam}).
$$

The symbol $\propto$ means "proportional to": compute the same product for "not spam" and
normalise so the two add to 1. With hundreds of words the product underflows to 0 in floating
point, so real implementations add **logarithms** of the probabilities instead. You will build one
in an exercise.

:::example Monty Hall
**Problem.** On a game show a car is behind one of three doors and goats are behind the others.
You pick door 1. The host, who knows where the car is, always opens a different door that hides
a goat, say door 3, and offers you a switch to door 2. Should you switch?

**Plan.** Condition on where the car is (law of total probability), then check by simulation.

**Solution.**

1. With probability $1/3$ the car is behind door 1. Then switching loses.
2. With probability $2/3$ the car is behind one of the other two doors. The host must open the
   other goat door, so the remaining closed door hides the car and switching wins.
3. So $P(\text{win} \mid \text{switch}) = 2/3$ and $P(\text{win} \mid \text{stay}) = 1/3$.

```python run
import numpy as np

rng = np.random.default_rng(1)
games = 100_000
car = rng.integers(0, 3, games)
pick = rng.integers(0, 3, games)
# the host opens a goat door that is not your pick; switching wins exactly when pick != car
print("P(win | stay)   ~", (pick == car).mean())
print("P(win | switch) ~", (pick != car).mean())
```

**Check.** The simulation gives about $0.33$ and $0.67$. The key is the host's knowledge: he
never reveals the car, so his choice carries information. If he opened a door at random and it
happened to show a goat, the two closed doors would be equally likely (try it as an extension).
:::

:::warning Common mistakes
1. **Swapping the condition.** $P(\text{flag} \mid \text{fraud}) = 0.99$ does not mean
   $P(\text{fraud} \mid \text{flag}) = 0.99$. In court this is the **prosecutor's fallacy**:
   "the chance of this DNA match if he were innocent is 1 in a million" is not "the chance he
   is innocent is 1 in a million".
2. **Ignoring the base rate.** Always ask how common the thing is before the evidence. Natural
   frequencies (imagine 100,000 cases) make the prior impossible to forget.
3. **Confusing disjoint with independent.** Disjoint events with positive probabilities are
   never independent.
4. **Assuming independence because it is convenient.** Server failures in the same data centre,
   words in the same email and repeated tests on the same patient are often dependent. Say when
   you assume independence and ask whether it is plausible.
5. **Conditioning on an event of probability zero** with the formula $P(A \cap B)/P(B)$. It is
   undefined; continuous variables need densities instead (lesson 3).
:::

:::quiz Quick check
- q: "Two dice are rolled and you are told that at least one shows a 6. What is the probability that both show 6?"
  options: ['$1/36$', '$1/11$', '$1/6$', '$1/2$']
  answer: B
  solution: |
    1. The condition "at least one 6" contains $36 - 25 = 11$ equally likely ordered pairs.
    2. Only one of them, (6,6), has both dice showing 6.
    3. So the answer is **1/11**. A is the unconditional probability; C is the answer to "given that the *first* die is 6", a different condition containing only 6 outcomes.
- q: 'A test for a disease with prevalence 2% has sensitivity 90% and false positive rate 10%. Roughly what is $P(\text{disease} \mid \text{positive})$?'
  options: ['$90\%$', '$50\%$', '$16\%$', '$2\%$']
  answer: C
  solution: |
    1. In 1,000 people: 20 have the disease and 18 of them test positive.
    2. Of the 980 healthy people, 10% (98) test positive.
    3. So $18/(18 + 98) = 18/116 \approx 0.155$, about **16%**. A swaps the condition (it is the sensitivity); D is the prior, ignoring the evidence.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ['If $A$ and $B$ are disjoint with positive probabilities, they are not independent.', '$P(A \mid B) = P(B \mid A)$ always.', 'If $A$ and $B$ are independent, $P(A \mid B) = P(A)$ when $P(B) > 0$.', 'Pairwise independent events are always mutually independent.']
  answer: [A, C]
  solution: |
    1. A: disjoint means $P(A \cap B) = 0$, but $P(A)P(B) > 0$, so the product rule fails. True.
    2. B: false; by Bayes $P(A \mid B) = P(B \mid A)P(A)/P(B)$, equal only when $P(A) = P(B)$.
    3. C: true; divide $P(A \cap B) = P(A)P(B)$ by $P(B)$.
    4. D: false; the two-coin example (first heads, second heads, coins agree) is pairwise but not mutually independent.
- q: "In the factory example, what is $P(D)$ if machine C's defect rate rises from 3% to 8%?"
  options: ['$0.017$', '$0.027$', '$0.110$', '$0.080$']
  answer: B
  solution: |
    1. Law of total probability: $0.5 \times 0.01 + 0.3 \times 0.02 + 0.2 \times 0.08$.
    2. That is $0.005 + 0.006 + 0.016 = 0.027$, answer **B**.
    3. A is the old value; C adds the rates without weighting by the shares; D is C's own rate, which is a conditional probability, not the overall one.
:::

## Exercises

:::exercise [easy] Conditioning on dice
Write `cond(event, given)` that returns $P(\text{event} \mid \text{given})$ as an exact `Fraction` for two fair
dice, where `event` and `given` are functions that take an outcome `(a, b)` and return `True` or
`False`.

```python starter
from fractions import Fraction
from itertools import product

omega = list(product(range(1, 7), repeat=2))

def cond(event, given):
    pass
```

```python tests
from fractions import Fraction
assert cond(lambda w: w[0] + w[1] == 7, lambda w: w[0] == 6) == Fraction(1, 6)
assert cond(lambda w: w[0] == w[1], lambda w: w[0] + w[1] == 8) == Fraction(1, 5)
assert cond(lambda w: w[0] == 6, lambda w: w[0] + w[1] == 11) == Fraction(1, 2)
assert cond(lambda w: w == (6, 6), lambda w: 6 in w) == Fraction(1, 11)
```

:::solution
```python
from fractions import Fraction
from itertools import product

omega = list(product(range(1, 7), repeat=2))

def cond(event, given):
    inside = [w for w in omega if given(w)]
    return Fraction(sum(1 for w in inside if event(w)), len(inside))
```
With equally likely outcomes, $P(A \mid B) = |A \cap B|/|B|$: restrict to the outcomes in $B$
and count those also in $A$. A sum of 11 comes from $(5,6)$ or $(6,5)$, so the first die is 6 in
exactly half of them.
:::
:::

:::exercise [easy] Independent or not?
Write `independent(A, B)` that takes two sets of outcomes of two dice (subsets of the 36 ordered
pairs) and returns `True` exactly when $P(A \cap B) = P(A)P(B)$. Use exact fractions, not floats.

```python starter
from fractions import Fraction
from itertools import product

omega = set(product(range(1, 7), repeat=2))

def independent(A, B):
    pass
```

```python tests
first_even = {w for w in omega if w[0] % 2 == 0}
second_even = {w for w in omega if w[1] % 2 == 0}
sum7 = {w for w in omega if sum(w) == 7}
sum8 = {w for w in omega if sum(w) == 8}
first6 = {w for w in omega if w[0] == 6}
assert independent(first_even, second_even)
assert independent(sum7, first6), "sum 7 and first die 6 are independent"
assert not independent(sum8, first6), "sum 8 and first die 6 are not"
assert not independent(first6, omega - first6), "disjoint events are dependent"
```

:::solution
```python
from fractions import Fraction
from itertools import product

omega = set(product(range(1, 7), repeat=2))

def independent(A, B):
    P = lambda E: Fraction(len(E), len(omega))
    return P(A & B) == P(A) * P(B)
```
Fractions matter here. Floating-point arithmetic rounds, so two products that are equal in
exact arithmetic can differ in the last binary digit (try `0.1 * 3 == 0.3`, which is `False`).
A float version could then wrongly report dependence; with `Fraction` the comparison is exact.
:::
:::

:::exercise [medium] A Bayes calculator
Write `posterior(prior, tpr, fpr)` that returns $P(H \mid \text{positive})$ for a hypothesis with
prior probability `prior`, true positive rate `tpr` $= P(\text{pos} \mid H)$ and false positive rate
`fpr` $= P(\text{pos} \mid \text{not } H)$. Then write `after_k_positives(prior, tpr, fpr, k)` that
applies the update `k` times, assuming the tests are conditionally independent.

```python starter
def posterior(prior, tpr, fpr):
    pass

def after_k_positives(prior, tpr, fpr, k):
    pass
```

```python tests
assert abs(posterior(0.001, 0.99, 0.01) - 0.0901639) < 1e-6
assert abs(posterior(0.02, 0.9, 0.1) - 18 / 116) < 1e-12
assert abs(after_k_positives(0.001, 0.99, 0.01, 2) - 0.9075) < 1e-4
assert after_k_positives(0.3, 0.8, 0.2, 0) == 0.3, "zero tests leave the prior unchanged"
assert posterior(0.5, 0.7, 0.7) == 0.5, "a test that ignores H carries no information"
```

:::hint
`after_k_positives` is a loop: set `p = prior`, then `p = posterior(p, tpr, fpr)` `k` times.
:::

:::solution
```python
def posterior(prior, tpr, fpr):
    num = tpr * prior
    return num / (num + fpr * (1 - prior))

def after_k_positives(prior, tpr, fpr, k):
    p = prior
    for _ in range(k):
        p = posterior(p, tpr, fpr)
    return p
```
The denominator is the law of total probability for $P(\text{pos})$. When `tpr == fpr` the
likelihood is the same under both hypotheses, so the posterior equals the prior: evidence is
informative only when it is more likely under one hypothesis than the other. The ratio
`tpr / fpr` (99 for the fraud detector) is called the **likelihood ratio**.
:::
:::

:::exercise [medium] Where did the defect come from?
Write `source_posteriors(shares, rates)` that takes two lists of equal length (the share of
production of each machine and its defect rate) and returns a list of
$P(\text{machine } i \mid \text{defective})$.

```python starter
def source_posteriors(shares, rates):
    pass
```

```python tests
post = source_posteriors([0.5, 0.3, 0.2], [0.01, 0.02, 0.03])
assert len(post) == 3
assert abs(sum(post) - 1) < 1e-12, "posteriors must add up to 1"
assert abs(post[2] - 0.006 / 0.017) < 1e-12
assert abs(post[0] - 0.005 / 0.017) < 1e-12
eq = source_posteriors([0.25] * 4, [0.1, 0.1, 0.1, 0.1])
assert all(abs(p - 0.25) < 1e-12 for p in eq), "equal rates leave the shares unchanged"
```

:::hint
Compute the joint probabilities `shares[i] * rates[i]` first; their sum is $P(\text{defective})$.
:::

:::solution
```python
def source_posteriors(shares, rates):
    joint = [s * r for s, r in zip(shares, rates)]
    total = sum(joint)                      # law of total probability
    return [j / total for j in joint]
```
Bayes' rule over a partition is always "multiply prior by likelihood, then normalise". The
normalising constant is the same for every machine, which is why you can compare machines by
the products alone.
:::
:::

:::exercise [hard] Monty Hall with many doors
There are `n` doors, one car. You pick a door at random. The host, who knows where the car is,
opens `k` doors that are neither yours nor the car's (so $1 \le k \le n - 2$). You then switch to
one of the other unopened doors, chosen at random. Write `p_switch_win(n, k)`, the exact
probability (as a `Fraction`) that switching wins, and `simulate(n, k, games, seed)` that estimates
it.

```python starter
from fractions import Fraction
import numpy as np

def p_switch_win(n, k):
    pass

def simulate(n, k, games, seed):
    rng = np.random.default_rng(seed)
    pass
```

```python tests
from fractions import Fraction
assert p_switch_win(3, 1) == Fraction(2, 3)
assert p_switch_win(10, 8) == Fraction(9, 10)
assert p_switch_win(10, 1) == Fraction(9, 80)
est = simulate(5, 2, 40000, seed=0)
assert abs(est - float(p_switch_win(5, 2))) < 0.015, f"simulation {est} far from exact"
```

:::hint
Condition on whether your first pick was the car. If it was (probability $1/n$), switching loses.
If not, the car is among the $n - k - 1$ doors you might switch to, each equally likely to be
chosen. For the simulation you do not need to model which doors the host opens: only whether
your first pick was right and which of the $n - k - 1$ remaining doors you choose.
:::

:::solution
```python
from fractions import Fraction
import numpy as np

def p_switch_win(n, k):
    return Fraction(n - 1, n) * Fraction(1, n - k - 1)

def simulate(n, k, games, seed):
    rng = np.random.default_rng(seed)
    first_right = rng.integers(0, n, games) == 0          # your pick is the car w.p. 1/n
    choice = rng.integers(0, n - k - 1, games)            # which remaining door you take
    wins = (~first_right) & (choice == 0)                 # door 0 of the remaining = the car
    return float(wins.mean())
```
By the law of total probability, $P(\text{win}) = \frac1n \cdot 0 + \frac{n-1}{n}\cdot\frac{1}{n-k-1}$.
When the host opens all but one ($k = n - 2$) this is $(n-1)/n$, a huge advantage; with $k = 1$
and many doors switching still beats staying ($\tfrac{n-1}{n(n-2)} > \tfrac1n$ for $n \ge 3$), just
by less. The simulation uses the fact that, given your pick was wrong, the car is equally likely
to be any of the remaining unopened doors.
:::
:::

:::exercise [hard] A tiny naive Bayes spam filter
Write `train(docs, labels)` and `classify(model, doc)`. Each document is a string of lower-case
words; labels are `"spam"` or `"ham"`. Use **Laplace smoothing**: for each class $c$ and word $w$
in the vocabulary $V$ of the training set,

$$
P(w \mid c) = \frac{\text{count}(w, c) + 1}{\text{total words in } c + |V|}.
$$

Priors are the fractions of training documents in each class. `classify` returns the class with
the larger $\log P(c) + \sum_i \log P(w_i \mid c)$, ignoring words not in $V$.

```python starter
import math
from collections import Counter

def train(docs, labels):
    # return whatever you need, e.g. a dict with priors, word counts, totals and the vocabulary
    pass

def classify(model, doc):
    pass
```

```python tests
docs = ["win cash now", "cheap pills win", "win a prize now", "meeting at noon",
        "lunch at noon", "project meeting notes", "cash prize claim now"]
labels = ["spam", "spam", "spam", "ham", "ham", "ham", "spam"]
m = train(docs, labels)
assert classify(m, "win cash") == "spam"
assert classify(m, "meeting notes") == "ham"
assert classify(m, "noon lunch") == "ham"
assert classify(m, "claim your prize") == "spam", "unknown words like 'your' are ignored"
```

:::hint
Store, per class, a `Counter` of words and the total word count. Laplace smoothing adds 1 to
every count so a word never seen in one class does not force its probability, and the whole
product, to zero.
:::

:::solution
```python
import math
from collections import Counter

def train(docs, labels):
    counts = {c: Counter() for c in set(labels)}
    for d, c in zip(docs, labels):
        counts[c].update(d.split())
    vocab = set().union(*counts.values())
    priors = {c: labels.count(c) / len(labels) for c in counts}
    totals = {c: sum(counts[c].values()) for c in counts}
    return {"counts": counts, "vocab": vocab, "priors": priors, "totals": totals}

def classify(model, doc):
    V = len(model["vocab"])
    best, best_score = None, -math.inf
    for c in model["priors"]:
        score = math.log(model["priors"][c])
        for w in doc.split():
            if w in model["vocab"]:
                score += math.log((model["counts"][c][w] + 1) / (model["totals"][c] + V))
        if score > best_score:
            best, best_score = c, score
    return best
```
The score is the logarithm of prior times likelihood. The evidence $P(\text{doc})$ is the same for
both classes, so it can be dropped when you only need the larger posterior. Logarithms turn the
product into a sum, avoiding underflow. Without smoothing, "noon" (never seen in spam) would give
spam probability exactly 0 for any email containing it, however spammy the rest.
:::
:::

:::summary
- $P(A \mid B) = P(A \cap B)/P(B)$ is the probability of $A$ in the world shrunk to $B$; it is usually **not** equal to $P(B \mid A)$.
- The **multiplication rule** $P(A \cap B) = P(B)P(A \mid B)$ underlies probability trees; the **law of total probability** $P(A) = \sum_i P(A \mid B_i)P(B_i)$ splits a problem into cases.
- **Bayes' rule**: posterior $\propto$ likelihood $\times$ prior, normalised by the evidence. Ignoring the prior is the **base-rate fallacy**; natural frequencies make the calculation intuitive.
- $A$ and $B$ are **independent** when $P(A \cap B) = P(A)P(B)$. Disjoint events are dependent; pairwise independence does not imply mutual independence.
- Posteriors can be updated one piece of evidence at a time; **naive Bayes** assumes conditional independence of features and works with log-probabilities and smoothing.
- A Boolean mask such as `fraud[flag]` is conditioning in code: simulate to check every Bayes calculation.
:::
