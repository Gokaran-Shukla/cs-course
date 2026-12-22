---
title: "Evaluating language models"
minutes: 100
objectives:
  - "Choose between perplexity, benchmarks, human preference and model-graded evaluation for a given question"
  - "Score multiple-choice and generation tasks correctly, including length normalisation, F1 and the unbiased pass@k estimator"
  - "Put error bars on results and decide whether a difference between two models is real"
  - "Turn pairwise comparisons into ratings, and control the biases of human and model judges"
  - "Detect test-set contamination and measure calibration"
---

A new model is announced: 71.2% on a famous benchmark, up from 69.8% for its rival. Is it better? Perhaps. The benchmark has 1,000
questions, so a 1.4-point gap is 14 questions, about the size of the random noise. The score may depend on whether answers were scored
by letter or by full text, on the exact wording of the prompt, on whether the questions leaked into the training data, and on whether
the benchmark measures anything the users of the model care about. Evaluation is the least glamorous part of building language models
and the part where most mistakes are made, including by experts. This lesson teaches the main kinds of evaluation, how to score each
one correctly, and how to tell a real improvement from noise.

## What are you measuring?

There are four broad families of evaluation, each answering a different question.

| Family | Examples | Answers | Weakness |
|---|---|---|---|
| **Intrinsic** | held-out loss, perplexity, bits per byte | how well does the model predict text like this? | weakly tied to usefulness |
| **Benchmarks** | multiple-choice knowledge tests, maths word problems with numeric answers, code with unit tests | can it do these specific tasks? | saturation, contamination, narrow |
| **Human preference** | side-by-side comparisons, ratings | do people prefer its answers? | slow, costly, noisy, biased towards style |
| **Model-graded** | a strong model judges outputs against a rubric | scalable approximation of human judgement | inherits the judge's biases |

Good practice combines them and starts from the question you actually need answered. A pretraining team tracks loss and a few
cheap benchmarks every few thousand steps to catch regressions; a product team runs evaluations built from real user tasks; a safety
team runs targeted tests for dangerous capabilities and failure modes. Whatever you measure, three rules always apply: evaluate on
data the model has not trained on, fix the protocol (prompt, decoding settings, scoring) before you look at results, and report
uncertainty.

## Multiple choice by likelihood

Many benchmarks are multiple choice. There are two ways to ask a language model for its answer.

1. **Generate a letter.** Show the question and the options labelled A to D, ask for the letter, and parse the reply. Simple, and how
   people would take the test, but weaker models often fail to follow the format at all.
2. **Compare likelihoods.** For each option $o$, compute $\log p(o \mid \text{question})$, the sum of the log-probabilities of the
   option's tokens given the question, and pick the largest. No parsing, and it works even for base models.

The likelihood method has a trap: longer options have more tokens, and every token adds a negative log-probability, so long answers
are penalised. Common fixes divide by the number of tokens (or of characters or bytes, which is fairer across tokenisers), or
subtract the option's log-probability given only a neutral prompt such as "Answer:", which removes the bias towards options that are
simply common phrases. Different papers use different conventions, so scores reported under different conventions cannot be compared.

:::example The same model, two answers
**Problem.** A model is asked "What do plants mainly absorb from the air for photosynthesis?" with four options. Its per-token
log-probabilities for each option are given below. Which option is chosen by total log-probability, by mean per token, and by mean
per character?

**Plan.** Sum, then normalise by token count and by character count.

**Solution.**

```python run
import numpy as np

options = {
    "oxygen":                       [-1.9],
    "nitrogen":                     [-2.6],
    "carbon dioxide":               [-1.1, -0.9],
    "carbon dioxide and sunlight":  [-1.1, -0.9, -1.5, -0.4],
}
print(f"{'option':30s} {'total':>7s} {'per token':>10s} {'per char':>9s}")
scores = {}
for opt, lps in options.items():
    total = sum(lps)
    scores[opt] = (total, total / len(lps), total / len(opt))
    print(f"{opt:30s} {total:7.2f} {total / len(lps):10.3f} {total / len(opt):9.3f}")
for i, name in enumerate(["total", "per token", "per character"]):
    print(f"chosen by {name:13s}: {max(scores, key=lambda o: scores[o][i])}")
```

1. By total log-probability, the single-token answer "oxygen" ($-1.9$) beats "carbon dioxide" ($-2.0$), only because it is one token.
2. Per token, the long distractor wins ($-3.9/4 = -0.975$ against $-2.0/2 = -1.0$): its last two tokens are cheap, because once the
   model has written "carbon dioxide", "and sunlight" is a likely continuation.
3. Per character, "carbon dioxide" wins narrowly ($-2.0/14 = -0.1429$ against $-3.9/27 = -0.1444$).

**Check.** The correct answer is "carbon dioxide", chosen by only one of the three rules; each normalisation has its own bias. This is
why evaluation suites state their scoring rule precisely, and why the lettered format (which sidesteps length entirely) is used for
strong instruction-tuned models.
:::

## Generation tasks

When the answer is free text, scoring needs a rule.

* **Exact match** after **normalisation**: lower-case, strip punctuation, articles and extra spaces, and extract the final answer (for
  maths, the number after "The answer is"). Strict, and fair when the answer is short and well defined.
* **Token F1**: treat prediction and reference as bags of words, with precision $P$ = shared words over predicted words and recall
  $R$ = shared words over reference words, and score $F_1 = 2PR/(P + R)$. It gives partial credit for answers that are nearly right.
  Reading-comprehension benchmarks report both.
* **Overlap metrics** such as BLEU (translation) and ROUGE (summarisation) count shared $n$-grams with a reference. They are cheap but
  correlate poorly with quality for open-ended text, where many different outputs are equally good.
* **Execution**: for code, run the program against unit tests. This is the most objective of all, as long as the tests are good.

For code, a model may need several attempts. **pass@$k$** is the probability that at least one of $k$ samples passes. Estimating it by
drawing exactly $k$ samples per problem is noisy, so Chen and colleagues (2021) draw $n \ge k$ samples, count the $c$ correct ones, and
use the **unbiased estimator**
$$
\widehat{\text{pass@}k} = 1 - \frac{\binom{n - c}{k}}{\binom{n}{k}},
$$
the probability that a random subset of $k$ of the $n$ samples contains at least one correct one (one minus the probability that all
$k$ come from the $n - c$ failures). Averaged over problems, it is an unbiased estimate of pass@$k$. The tempting shortcut
$1 - (1 - c/n)^k$ is biased: it is the right formula for the true pass rate, but plugging in the noisy $c/n$ and raising to a power does
not give an unbiased result.

```python run
from math import comb
import numpy as np

def pass_at_k(n, c, k):
    if n - c < k:
        return 1.0
    return 1 - comb(n - c, k) / comb(n, k)

rng = np.random.default_rng(0)
true_p, n, k, problems = 0.1, 20, 5, 20000                # a problem solved 10% of the time
cs = rng.binomial(n, true_p, problems)
print("true pass@5:              ", round(1 - (1 - true_p) ** k, 4))
print("unbiased estimator (mean):", round(np.mean([pass_at_k(n, c, k) for c in cs]), 4))
print("plug-in 1-(1-c/n)^k (mean):", round(np.mean(1 - (1 - cs / n) ** k), 4))
```

## Is the difference real?

A benchmark score is an average over a finite sample of questions, so it has sampling error. For accuracy $\hat p$ on $n$ independent
questions, the **standard error** is $\sqrt{\hat p(1 - \hat p)/n}$ and an approximate 95% confidence interval is $\hat p \pm 1.96$ standard
errors. At $\hat p = 0.7$ and $n = 1000$ the standard error is 1.4 points: the interval runs from about 67% to 73%.

Comparing two models on the *same* questions is more precise than comparing two separate intervals, because both models find the same
questions easy or hard. Look at the per-question difference $d_i = a_i - b_i$ (each $a_i, b_i \in \{0, 1\}$): its mean is the accuracy
gap, and its standard error, $\operatorname{sd}(d)/\sqrt n$, is usually much smaller than the unpaired one. Only questions where the models
disagree carry information; McNemar's test is the classic formalisation. A **paired bootstrap** makes the same comparison without
formulas: resample questions with replacement many times, recompute the gap each time, and read off the interval.

:::example 71.2% against 69.8%
**Problem.** Two models answer the same 1,000 questions. Model A gets 712 right and model B 698. Is A better? Simulate per-question
results in which the models agree on most questions, then compute the unpaired and paired standard errors and a bootstrap interval for
the gap.

**Plan.** Suppose both models answer 660 questions correctly and 250 wrongly, A alone gets 52 right and B alone 38. Build these
per-question results in a random order, then compare the unpaired and paired intervals.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
a = np.array([1] * 660 + [0] * 250 + [1] * 52 + [0] * 38)      # model A
b = np.array([1] * 660 + [0] * 250 + [0] * 52 + [1] * 38)      # model B
order = rng.permutation(len(a)); a, b = a[order], b[order]
n = len(a)
gap = a.mean() - b.mean()
se_a, se_b = (np.sqrt(x.mean() * (1 - x.mean()) / n) for x in (a, b))
se_unpaired = np.sqrt(se_a ** 2 + se_b ** 2)
d = a - b
se_paired = d.std(ddof=1) / np.sqrt(n)
print(f"A {a.mean():.3f} +- {1.96 * se_a:.3f},  B {b.mean():.3f} +- {1.96 * se_b:.3f}")
print(f"gap {gap:+.3f};  95% interval half-width: unpaired {1.96 * se_unpaired:.3f}, paired {1.96 * se_paired:.3f}")
print("questions where the models disagree:", int((d != 0).sum()))
boot = [d[rng.integers(0, n, n)].mean() for _ in range(5000)]
lo, hi = np.percentile(boot, [2.5, 97.5])
print(f"paired bootstrap 95% interval for the gap: [{lo:+.3f}, {hi:+.3f}]")
mcnemar = (52 - 38) ** 2 / (52 + 38)
print(f"McNemar statistic {mcnemar:.2f} (significant at 5% only above 3.84)")
```

1. Each model's own interval is about $\pm 2.8$ points wide, and the two intervals overlap almost entirely.
2. Only the 90 questions where the models disagree carry information about the gap, so the paired interval is much narrower,
   about $\pm 1.9$ points instead of $\pm 4.0$.
3. Even so, the paired interval for the 1.4-point gap still includes zero, and McNemar's test agrees: 52 against 38 disagreements is
   quite consistent with two equally good models.

**Check.** The bootstrap interval agrees closely with the paired formula. With the same 1.4-point gap but, say, 5,000 questions,
the interval would exclude zero. Note also what the interval does *not* cover: the choice of
prompt, the scoring rule and the benchmark itself. Changing the prompt format often moves scores by more than this sampling error, so
a careful report shows results across several prompts too.
:::

## Pairwise comparisons, ratings and judges

For open-ended tasks there is often no reference answer. People (or a judge model) instead compare two responses to the same prompt and
pick the better one. Many comparisons between many models turn into **ratings** through the same Bradley-Terry model used for reward
models in lesson 6: each model $i$ has a strength $\theta_i$ and
$$
P(i \text{ beats } j) = \frac{e^{\theta_i}}{e^{\theta_i} + e^{\theta_j}} = \sigma(\theta_i - \theta_j).
$$
Chess's **Elo** system is an online version of the same idea, with ratings on a scale of $400/\ln 10$ points per unit of $\theta$.
Public leaderboards built on crowd-sourced head-to-head votes fit exactly this model. The maximum-likelihood strengths can be found with
a simple **minorise-maximise** iteration (Hunter, 2004): with $w_i$ the total wins of $i$ and $n_{ij}$ the number of games between $i$
and $j$, repeat
$$
\pi_i \leftarrow \frac{w_i}{\sum_{j \neq i} n_{ij}/(\pi_i + \pi_j)},\qquad \text{then normalise},
$$
where $\pi_i = e^{\theta_i}$.

Judges, human or model, have systematic biases that must be designed around:

* **Position bias**: preferring whichever response is shown first (or second). Show every pair in both orders and count a win only if
  it is consistent, or average the two.
* **Verbosity bias**: preferring longer answers regardless of quality. Control for length, or report length alongside win rate.
* **Self-preference**: a model judging its own outputs favourably. Use a judge from a different model family where possible.
* **Style over substance**: confident, well-formatted wrong answers beat hesitant right ones. Rubrics with reference answers help.

A model judge should itself be validated: measure its agreement with careful human judgements on a sample before trusting it at scale.

```python run
import numpy as np

rng = np.random.default_rng(0)
true_theta = np.array([1.2, 0.8, 0.5, 0.0, -0.6])            # five models
names = ["A", "B", "C", "D", "E"]
k = len(true_theta)
wins = np.zeros((k, k))                                       # wins[i, j] = games i won against j
for _ in range(3000):
    i, j = rng.choice(k, 2, replace=False)
    if rng.random() < 1 / (1 + np.exp(-(true_theta[i] - true_theta[j]))):
        wins[i, j] += 1
    else:
        wins[j, i] += 1

games = wins + wins.T
pi = np.ones(k)
for _ in range(200):                                          # minorise-maximise updates
    pi = wins.sum(1) / (games / (pi[:, None] + pi[None, :])).sum(1)
    pi /= np.exp(np.log(pi).mean())                           # fix the arbitrary scale
theta = np.log(pi)
print("fitted strengths:", [round(float(t), 2) for t in theta])
print("true strengths:  ", [round(float(t), 2) for t in true_theta - true_theta.mean()])
print("as Elo ratings around 1000:", {n: int(round(1000 + 400 / np.log(10) * t)) for n, t in zip(names, theta)})
```

## Contamination, calibration and other traps

**Contamination.** If benchmark questions (or their answers) appear in the training data, scores measure memory, not ability. Because
pretraining corpora are scraped from the web, and benchmarks are published on the web, contamination is common. The usual check looks
for long $n$-gram overlaps (the GPT-3 paper used 13-grams) between each test item and the training corpus, and reports scores on the
clean subset separately. Better still are test sets written after the training data was collected, or kept private. Signs of
contamination include much better performance on the original wording of questions than on paraphrases, and the ability to complete a
question's text verbatim.

**Calibration.** A model is **calibrated** if, among the answers it gives with confidence 0.8, about 80% are right. Group predictions into
bins by confidence and compare the average confidence with the accuracy in each bin; the **expected calibration error** is the
size-weighted average gap,
$$
\mathrm{ECE} = \sum_b \frac{|B_b|}{n}\,\big|\operatorname{acc}(B_b) - \operatorname{conf}(B_b)\big| .
$$
Pretrained models are often well calibrated on multiple-choice questions; preference tuning tends to make them overconfident
(a known side effect, reported for instance in the GPT-4 technical report). Calibration matters whenever a system decides when to trust
the model or when to abstain.

**Goodhart and saturation.** Once a benchmark becomes a target, models (and their developers) optimise for it, and it stops measuring
what it was built for. Popular benchmarks saturate, sometimes within a year or two, and are replaced by harder ones. Scores near the
ceiling are often limited by errors in the benchmark itself: a few per cent of the "correct" answers in widely used test sets are wrong.

**Sensitivity.** Small changes (the number of few-shot examples, their order, the letter format, a trailing space) can move scores by
several points. Fix and report the full protocol, and where possible average over prompt variations.

:::warning Common mistakes
1. **Reporting a single number without an interval.** On a few hundred questions, differences of several points can be noise. Give
   standard errors and use paired comparisons.
2. **Comparing scores computed with different protocols.** Few-shot versus zero-shot, letter versus likelihood scoring, and different
   normalisations produce different numbers for the same model.
3. **Evaluating on contaminated data.** Check $n$-gram overlap with the training data, or use held-out, recent or private test sets.
4. **Tuning on the test set.** Choosing prompts, checkpoints or hyperparameters by test score makes the test a training set. Use a
   separate validation set.
5. **Using the plug-in $1 - (1 - c/n)^k$ for pass@$k$.** It is biased; use the combinatorial estimator.
6. **Trusting a model judge without checking it.** Measure agreement with humans, swap response order, and watch for length and
   self-preference effects.
7. **Treating perplexity as quality.** Lower perplexity does not mean more helpful, more truthful or safer, especially after
   alignment training, which often raises perplexity on ordinary text.
:::

:::quiz Quick check
- q: "A model is sampled $n = 10$ times on a coding problem and $c = 2$ samples pass. What is the unbiased estimate of pass@1?"
  options: ["0.2", "0.1", "0.36", "1.0"]
  answer: A
  solution: |
    1. pass@1 $= 1 - \binom{8}{1}/\binom{10}{1} = 1 - 8/10 = 0.2$: **A**.
    2. For $k = 1$ the estimator is simply the fraction of correct samples, $c/n$.
    3. B halves it for no reason; C is $1 - 0.8^2$, a pass@2-style calculation; D would require every sample to pass.
- q: "A model scores 60% on 400 independent questions. What is the approximate 95% confidence interval?"
  options: ["About 55% to 65%", "About 59% to 61%", "About 50% to 70%", "About 58% to 62%"]
  answer: A
  solution: |
    1. Standard error $= \sqrt{0.6 \times 0.4/400} = \sqrt{0.0006} \approx 0.0245$.
    2. $1.96 \times 0.0245 \approx 0.048$, so the interval is about 55.2% to 64.8%: **A**.
    3. B and D are far too narrow; C is about twice too wide.
- q: "Why is a paired comparison of two models on the same questions more precise than comparing their separate confidence intervals?"
  options: ["Both models tend to succeed and fail on the same questions, so the per-question differences vary much less than the scores", "Pairing doubles the number of questions", "Paired tests assume the models are identical", "Separate intervals are always too narrow"]
  answer: A
  solution: |
    1. Most of the variation in each model's score comes from question difficulty, which both share.
    2. The differences $a_i - b_i$ cancel that shared part, so their standard error is smaller: **A**.
    3. B is false; C is false (the test asks whether they differ); D is false (separate intervals are too *wide* for judging the gap, because they ignore the correlation).
- q: "Which practices reduce bias when a model judges pairs of responses? Select all that apply."
  type: multi
  options: ["Presenting each pair in both orders", "Checking agreement with human judgements on a sample", "Always showing the longer response first", "Using a judge from a different model family than the models being compared"]
  answer: [A, B, D]
  solution: |
    1. A counters position bias.
    2. B validates the judge before relying on it.
    3. C makes position and verbosity biases worse by confounding them.
    4. D reduces self-preference.
:::

## Exercises

:::exercise [easy] The pass@k estimator
Write `pass_at_k(n, c, k)` returning $1 - \binom{n - c}{k}/\binom{n}{k}$ (and 1.0 when fewer than $k$ samples failed).

```python starter
from math import comb

def pass_at_k(n, c, k):
    pass
```

```python tests
assert abs(pass_at_k(10, 2, 1) - 0.2) < 1e-12
assert pass_at_k(10, 0, 5) == 0.0
assert pass_at_k(10, 8, 5) == 1.0, "only 2 failures: any 5 samples include a pass"
assert abs(pass_at_k(20, 3, 5) - (1 - 6188 / 15504)) < 1e-12
assert pass_at_k(100, 10, 10) > pass_at_k(100, 10, 1)
```

:::solution
```python
from math import comb

def pass_at_k(n, c, k):
    if n - c < k:
        return 1.0
    return 1 - comb(n - c, k) / comb(n, k)
```
$\binom{n - c}{k}/\binom{n}{k}$ is the probability that $k$ samples drawn without replacement from the $n$ are all failures. For large $n$
the binomials can be huge; Python's integers are exact, and NumPy implementations use the equivalent product
$\prod_{i=n-c+1}^{n}(1 - k/i)$ for stability.
:::
:::

:::exercise [easy] A confidence interval
Write `accuracy_ci(results, z=1.96)` for a list or array of 0/1 outcomes, returning `(acc, low, high)` with the normal-approximation
interval $\hat p \pm z\sqrt{\hat p(1 - \hat p)/n}$, clipped to $[0, 1]$.

```python starter
import numpy as np

def accuracy_ci(results, z=1.96):
    pass
```

```python tests
import numpy as np
acc, lo, hi = accuracy_ci([1] * 60 + [0] * 40)
assert acc == 0.6 and np.isclose(hi - acc, 1.96 * np.sqrt(0.24 / 100))
acc, lo, hi = accuracy_ci([1] * 600 + [0] * 400)
assert np.isclose(hi - lo, 2 * 1.96 * np.sqrt(0.24 / 1000)), "10x more questions, sqrt(10) narrower"
assert accuracy_ci([1, 1, 1]) == (1.0, 1.0, 1.0)
assert accuracy_ci([0, 1])[1] >= 0.0
```

:::solution
```python
import numpy as np

def accuracy_ci(results, z=1.96):
    r = np.asarray(results, dtype=float)
    p = r.mean()
    half = z * np.sqrt(p * (1 - p) / len(r))
    return float(p), float(max(0.0, p - half)), float(min(1.0, p + half))
```
The interval shrinks like $1/\sqrt n$: four times the questions halve it. The normal approximation is poor for very small $n$ or accuracies
near 0 or 1 (as the third test shows, it collapses to a point); the Wilson interval is the usual remedy.
:::
:::

:::exercise [medium] Token F1
Write `normalise(s)` (lower-case; replace every character that is not a letter, digit or space by a space; drop the words `a`, `an` and
`the`; return the list of remaining words) and `token_f1(pred, gold)` computing F1 over word *multisets* (a word counts as many times as
it appears in both). If either side is empty after normalisation, return 1.0 if both are empty and 0.0 otherwise.

```python starter
from collections import Counter

def normalise(s):
    pass

def token_f1(pred, gold):
    pass
```

```python tests
assert normalise("The Eiffel Tower, in Paris!") == ["eiffel", "tower", "in", "paris"]
assert token_f1("Paris", "paris") == 1.0
assert abs(token_f1("in Paris, France", "Paris") - 0.5) < 1e-12, "precision 1/3, recall 1"
assert token_f1("London", "Paris") == 0.0
assert abs(token_f1("the cat the cat", "cat cat dog") - 0.8) < 1e-12, "multiset overlap of 2"
assert token_f1("the", "a") == 1.0 and token_f1("the", "cat") == 0.0
```

:::hint
`Counter(p) & Counter(g)` keeps each word with the smaller of its two counts; the sum of its values is the overlap. Then
precision = overlap / len(p), recall = overlap / len(g).
:::

:::solution
```python
from collections import Counter

def normalise(s):
    s = "".join(ch if ch.isalnum() or ch == " " else " " for ch in s.lower())
    return [w for w in s.split() if w not in {"a", "an", "the"}]

def token_f1(pred, gold):
    p, g = normalise(pred), normalise(gold)
    if not p or not g:
        return float(p == g)
    overlap = sum((Counter(p) & Counter(g)).values())
    if overlap == 0:
        return 0.0
    precision, recall = overlap / len(p), overlap / len(g)
    return 2 * precision * recall / (precision + recall)
```
Normalisation keeps the metric from punishing harmless differences (capitals, punctuation, articles); multiset overlap stops a
prediction from earning credit by repeating a correct word. F1, the harmonic mean, is low unless both precision and recall are high,
so padding an answer with extra words costs points.
:::
:::

:::exercise [medium] Expected calibration error
Write `ece(conf, correct, bins=10)`: split $[0, 1]$ into `bins` equal intervals (the last one including 1.0), assign each prediction to
the bin of its confidence, and return $\sum_b \frac{|B_b|}{n}\,|\operatorname{acc}(B_b) - \operatorname{conf}(B_b)|$ over non-empty bins.

```python starter
import numpy as np

def ece(conf, correct, bins=10):
    pass
```

```python tests
import numpy as np
assert ece([0.9] * 10, [1] * 9 + [0]) < 1e-12, "90% confident, 90% right: perfectly calibrated"
assert abs(ece([0.9] * 10, [1] * 5 + [0] * 5) - 0.4) < 1e-12
assert abs(ece([0.25, 0.25, 0.95, 0.95], [0, 1, 1, 1]) - (0.5 * 0.25 + 0.5 * 0.05)) < 1e-12
assert ece([1.0, 1.0], [1, 1]) < 1e-12, "confidence 1.0 goes in the last bin"
rng = np.random.default_rng(0)
c = rng.random(100000); y = rng.random(100000) < c
assert ece(c, y) < 0.01, "outcomes drawn at the stated confidence are calibrated"
```

:::hint
`idx = np.minimum((conf * bins).astype(int), bins - 1)` puts each confidence in a bin. Then loop over bins with `idx == b`.
:::

:::solution
```python
import numpy as np

def ece(conf, correct, bins=10):
    conf = np.asarray(conf, dtype=float)
    correct = np.asarray(correct, dtype=float)
    idx = np.minimum((conf * bins).astype(int), bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(total)
```
Each bin contributes its gap between accuracy and average confidence, weighted by how many predictions fall in it. ECE depends on the
number of bins and can hide over- and under-confidence that cancel within a bin, so reliability diagrams (accuracy against confidence
per bin) are usually shown alongside it.
:::
:::

:::exercise [medium] Choosing a multiple-choice answer
Write `mc_choice(option_logprobs, options, rule)` where `option_logprobs` is a list of lists of per-token log-probabilities (one list per
option) and `options` the option strings. `rule` is `"total"`, `"per_token"` or `"per_char"`. Return the index of the chosen option
(the first one in case of a tie).

```python starter
def mc_choice(option_logprobs, options, rule):
    pass
```

```python tests
lps = [[-1.9], [-2.6], [-1.1, -0.9], [-1.1, -0.9, -1.5, -0.4]]
opts = ["oxygen", "nitrogen", "carbon dioxide", "carbon dioxide and sunlight"]
assert mc_choice(lps, opts, "total") == 0
assert mc_choice(lps, opts, "per_token") == 3
assert mc_choice(lps, opts, "per_char") == 2
assert mc_choice([[-1.0], [-1.0]], ["x", "y"], "total") == 0, "ties go to the first option"
```

:::solution
```python
def mc_choice(option_logprobs, options, rule):
    def score(i):
        total = sum(option_logprobs[i])
        if rule == "total":
            return total
        if rule == "per_token":
            return total / len(option_logprobs[i])
        if rule == "per_char":
            return total / len(options[i])
        raise ValueError(rule)
    return max(range(len(options)), key=score)
```
`max` returns the first maximal element, which gives the tie rule. The three rules disagree on the lesson's example, which is the
point: a reported accuracy means little without its scoring rule.
:::
:::

:::exercise [hard] Ratings from pairwise wins
Write `bt_ratings(wins, iters=500)` where `wins[i][j]` is the number of times model `i` beat model `j` (a square array with zeros on the
diagonal). Fit Bradley-Terry strengths $\theta$ with the minorise-maximise iteration of the lesson and return them shifted to have mean
zero. Assume every model has at least one win and one loss.

```python starter
import numpy as np

def bt_ratings(wins, iters=500):
    pass
```

```python tests
import numpy as np
w = np.array([[0, 3], [1, 0]])
th = bt_ratings(w)
assert np.isclose(th[0] - th[1], np.log(3)), "3 wins to 1: odds 3, so a gap of ln 3"
assert np.isclose(th.mean(), 0)
rng = np.random.default_rng(1)
true = np.array([1.0, 0.3, 0.0, -1.3])
W = np.zeros((4, 4))
for _ in range(20000):
    i, j = rng.choice(4, 2, replace=False)
    if rng.random() < 1 / (1 + np.exp(true[j] - true[i])):
        W[i, j] += 1
    else:
        W[j, i] += 1
est = bt_ratings(W)
assert np.allclose(est, true - true.mean(), atol=0.06), est
games = W + W.T
P = 1 / (1 + np.exp(est[None, :] - est[:, None]))
assert np.allclose((games * P).sum(1), W.sum(1), atol=1e-3), "at the maximum, expected wins equal actual wins"
```

:::hint
Keep `pi = np.ones(k)`. Each iteration: `pi = wins.sum(1) / (games / (pi[:, None] + pi[None, :])).sum(1)` where
`games = wins + wins.T` (the diagonal of `games` is zero, so it contributes nothing), then renormalise `pi`. Return
`log(pi) - mean(log(pi))`.
:::

:::solution
```python
import numpy as np

def bt_ratings(wins, iters=500):
    W = np.asarray(wins, dtype=float)
    games = W + W.T
    pi = np.ones(len(W))
    for _ in range(iters):
        pi = W.sum(axis=1) / (games / (pi[:, None] + pi[None, :])).sum(axis=1)
        pi /= np.exp(np.log(pi).mean())
    theta = np.log(pi)
    return theta - theta.mean()
```
Each update is the exact maximiser of a lower bound on the log-likelihood that touches it at the current point, so the likelihood never
decreases; that is the minorise-maximise principle. The last test checks the maximum-likelihood condition: each model's expected number
of wins under the fitted strengths equals its actual number. Ratings are defined only up to a constant, hence the centring.
:::
:::

:::exercise [hard] A paired bootstrap
Write `paired_bootstrap(a, b, n_boot, rng)` for per-question 0/1 results `a` and `b` of two models on the same questions. Return
`(gap, low, high)`: the accuracy gap `mean(a) - mean(b)` and the 2.5th and 97.5th percentiles of the gap over `n_boot` resamples of the
questions with replacement (the same resampled indices for both models).

```python starter
import numpy as np

def paired_bootstrap(a, b, n_boot, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
same = rng.integers(0, 2, 500)
g, lo, hi = paired_bootstrap(same, same, 1000, rng)
assert g == 0 and lo == 0 and hi == 0, "identical results: no uncertainty about a zero gap"
a = rng.integers(0, 2, 2000)
b = a.copy(); flip = rng.choice(2000, 100, replace=False); b[flip] = 0
g, lo, hi = paired_bootstrap(a, b, 2000, rng)
assert np.isclose(g, a.mean() - b.mean()) and 0 < lo < g < hi, "a clear improvement excludes zero"
x, y = rng.integers(0, 2, 300), rng.integers(0, 2, 300)
g, lo, hi = paired_bootstrap(x, y, 2000, rng)
se = (x - y).std(ddof=1) / np.sqrt(300)
assert abs((hi - lo) - 2 * 1.96 * se) < 0.02, "agrees with the paired normal approximation"
```

:::hint
Draw `idx = rng.integers(0, n, size=(n_boot, n))` once; then `d = a - b` and the bootstrap gaps are `d[idx].mean(axis=1)`. Use
`np.percentile(..., [2.5, 97.5])`.
:::

:::solution
```python
import numpy as np

def paired_bootstrap(a, b, n_boot, rng):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    n = len(d)
    idx = rng.integers(0, n, size=(n_boot, n))
    gaps = d[idx].mean(axis=1)
    lo, hi = np.percentile(gaps, [2.5, 97.5])
    return float(d.mean()), float(lo), float(hi)
```
Resampling *questions*, with both models' answers kept together, preserves the correlation between the models; resampling the two
models' results independently would throw that away and give an interval as wide as the unpaired one. In the second test, B differs
from A only by losing up to 100 questions A got right, so every resample shows a positive gap, and the interval excludes zero even
though the overall accuracies differ by only a few points.
:::
:::

:::summary
- Evaluation families answer different questions: **intrinsic** loss, **benchmarks**, **human preference** and **model-graded**
  judgements; evaluate on unseen data with a fixed protocol and report uncertainty.
- Multiple choice by likelihood depends on **normalisation** (total, per token, per character); letter scoring avoids length effects.
- Free-text tasks use normalised **exact match**, **token F1**, overlap metrics or **execution**; estimate **pass@$k$** with
  $1 - \binom{n-c}{k}/\binom{n}{k}$, not the biased plug-in.
- Accuracy has standard error $\sqrt{p(1-p)/n}$; compare models with **paired** differences or a **paired bootstrap**.
- **Bradley-Terry**/Elo ratings turn pairwise wins into strengths; control judges' **position**, **verbosity** and **self-preference**
  biases and validate model judges against people.
- Check **contamination** with $n$-gram overlap, measure **calibration** with ECE, and remember that benchmarks saturate and become targets.
:::
