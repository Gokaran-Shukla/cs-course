---
title: "Usability testing"
minutes: 95
objectives:
  - "Plan and moderate a usability test with realistic tasks and the think-aloud method"
  - "Explain the problem-discovery model behind 'test with five users', and its limits"
  - "Turn observations into a prioritised list of problems with severity ratings"
  - "Analyse small-sample usability data: completion-rate intervals, geometric-mean times, SUS scores and paired comparisons"
  - "Analyse an A/B test with a two-proportion z-test, size it in advance, and explain why peeking breaks it"
---

A team redesigned the checkout of an online shop. In the design review everyone agreed it was
cleaner, and the old one had been criticised for years, so they shipped it. Sales dropped by 3%
the following week. When they finally sat five customers in front of the new checkout, four of the
five stopped at the same place: the new design had moved the "Continue" button below a long list of
delivery options, off the bottom of most laptop screens, and people thought the page had no next
step. An hour of watching would have caught it before launch. This lesson teaches you to run that
hour well, to make honest sense of the small numbers it produces, and, when you do have thousands
of users, to run an experiment that tells you whether a change really helped.

## Running a test

A **usability test** puts representative people in front of a design, asks them to do realistic
tasks, and observes what happens. It is the central method of HCI because it measures behaviour
(lesson 2's "do", not "say") on the design itself, prototype or product.

Tests come in two flavours. A **formative** test happens during design and aims to *find problems*
so you can fix them: small samples, rich observation, rapid iteration. A **summative** test aims to
*measure* a finished design, often against a target or a competitor: larger samples, careful
metrics. Most of the tests you will run are formative.

A test needs a short **test plan**:

1. **Goals**: what you want to learn ("Can first-time customers complete checkout? Where do they
   hesitate?").
2. **Participants**: who, how many, how recruited (lesson 2's screener applies).
3. **Tasks**: realistic **scenarios** with a clear end point and a success criterion.
4. **Metrics**: what you will record (success, time, errors, ratings, observations).
5. **Logistics**: in person or remote, **moderated** (a facilitator present) or **unmoderated**
   (participants follow written instructions while software records them), recording, consent.

Writing tasks is a skill. A task should state a goal in the participant's terms and must not give
away the answer:

| Weak task | Problem | Better task |
|---|---|---|
| Click "Export" and choose CSV. | names the controls: tests reading, not finding | You want to open your contacts in a spreadsheet. Get them out of the app. |
| Explore the settings. | no goal, no end point | You'd like the app to stop sending you emails on weekends. Set that up. |
| Buy something. | vague; no success criterion | Buy the cheapest pair of black running shoes in size 42 and have them delivered to your home. |

During the session, ask people to **think aloud**: to say what they are looking for, what they
expect and what puzzles them, as they work. Thinking aloud turns invisible confusion into words
you can act on. The facilitator's job is mostly silence. Do not help, do not explain, do not
defend the design. If the participant falls quiet, prompt neutrally ("What are you thinking
now?"); if they ask "Should I click this?", answer with a question ("What do you think will
happen?"). Help only when someone is completely stuck, and then record the task as failed.

Always **pilot** the test with one person first. You will find a confusing task, a missing
screen, or a session that takes twice as long as planned.

## How many participants? The five-user rule and its limits

Jakob Nielsen and Thomas Landauer (1993) modelled usability testing as problem discovery. If each
problem is found by any one participant with probability $L$, then $n$ participants together find
a proportion

$$
\text{found}(n) = 1 - (1 - L)^n
$$

of the problems: the same formula as lesson 2's chance of meeting a need. Across the projects they
studied, $L$ averaged about 0.31, which gives a famous curve:

```python run
L = 0.31
for n in (1, 2, 3, 5, 8, 10, 15):
    found = 1 - (1 - L) ** n
    print(f"{n:2d} users: {found:5.1%}  " + "#" * round(found * 40))
```

Five users find about 85% of the problems; the next ten add little. Hence the advice: test with
about five users, fix what you found, then test the new version with another five. Three small
rounds beat one big one, because each round tests the fixes and uncovers problems that the first
problems were hiding.

The rule is often misquoted, so be precise about its limits:

* **$L$ varies.** 0.31 was an average. For a complex system with diverse users, or for problems
  that only some people hit, $L$ can be 0.1 or less, and five users find under half.
* **It is per user group.** Five novices and five experts are two tests.
* **It is for finding problems, not measuring.** Five people cannot tell you a reliable completion
  rate or average time; the intervals later in this lesson show how wide those are.

You can estimate $L$ for your own study from a **problem-by-participant matrix**: one row per
problem, one column per participant, 1 where that participant hit that problem.

```python run
import numpy as np

# rows: problems found; columns: participants P1..P5 (1 = hit the problem)
M = np.array([
    [1, 1, 1, 1, 0],   # Continue button below the fold
    [1, 0, 1, 0, 0],   # promo-code box looks mandatory
    [0, 1, 0, 0, 1],   # delivery dates unclear
    [1, 0, 0, 0, 0],   # back button loses the basket
    [0, 0, 0, 1, 0],   # card error message too vague
    [1, 1, 0, 1, 1],   # postcode format rejected
])
L_hat = M.mean()
print(f"estimated L = {L_hat:.2f}")
print(f"problems seen by only one person: {(M.sum(axis=1) == 1).sum()} of {len(M)}")
print(f"if L = {L_hat:.2f}, five users find about {1 - (1 - L_hat) ** 5:.0%} of the problems that exist")
```

This simple estimate is biased upwards for small studies, because problems that nobody found are
missing from the matrix. James Lewis published corrections; for planning, a rule of thumb is that
if many problems were seen by only one person, plenty remain undiscovered.

## From observations to prioritised problems

After the sessions, merge everyone's notes into one list of **usability problems**. Each problem
gets a clear description (what happened, where, why you think it happened), how many participants
hit it, and a **severity rating**. A common scale, also from Nielsen:

| Severity | Meaning |
|---|---|
| 0 | not a usability problem |
| 1 | cosmetic: fix if there is time |
| 2 | minor: low priority |
| 3 | major: important to fix |
| 4 | catastrophe: must fix before release |

Severity combines **frequency** (how many hit it), **impact** (how bad it is when it happens: a
moment's hesitation, or abandoning the task) and **persistence** (does it happen once, or every
time). A problem that stops one person in five from buying is more severe than a cosmetic glitch
that everyone notices.

```python run
import pandas as pd

problems = pd.DataFrame({
    "problem": ["Continue below the fold", "Promo box looks mandatory", "Delivery dates unclear",
                "Back button loses basket", "Vague card error", "Postcode format rejected"],
    "hit_by":   [4, 2, 2, 1, 1, 4],
    "of":       [5, 5, 5, 5, 5, 5],
    "severity": [4, 2, 2, 4, 3, 3],
})
problems["share"] = problems["hit_by"] / problems["of"]
problems["priority"] = problems["severity"] * problems["share"]
print(problems.sort_values(["severity", "share"], ascending=False).to_string(index=False))
```

The product `severity × share` is a rough tie-breaker, not a law: "back button loses the basket"
was seen once but is catastrophic when it happens, so it belongs near the top whatever the formula
says. Report problems with evidence (quotes, short clips, counts) and, for each, a suggested fix.
Include what worked well too, so that it is not "fixed" by accident.

## Measuring: success, time and satisfaction

Formative tests are mostly about problems, but you will also want numbers, and small samples need
care. Jeff Sauro and James Lewis's book *Quantifying the User Experience* is the standard guide;
here are its three core recipes.

**Completion rate.** If 6 of 8 people completed a task, the observed rate is 75%, but the true rate
for your population could be much lower or higher. For small samples, the usual textbook interval
behaves badly; the **adjusted Wald** interval (also called Agresti–Coull) works well. With $x$
successes in $n$ trials and $z = 1.96$ for 95% confidence:

$$
\hat p_{adj} = \frac{x + z^2/2}{n + z^2}, \qquad
\hat p_{adj} \pm z\sqrt{\frac{\hat p_{adj}(1 - \hat p_{adj})}{n + z^2}}
$$

**Time on task.** Task times are **skewed**: most people take a similar time, a few take much
longer (look at the 120 s below). The arithmetic mean is dragged up by the slow few. For small
samples, the **geometric mean** (the mean of the logarithms, transformed back) estimates the middle
better, and a confidence interval computed on log times and transformed back respects the skew.
Usually only successful attempts are timed.

```python run
import numpy as np
from scipy import stats

def adjusted_wald(x, n, conf=0.95):
    z = stats.norm.ppf(1 - (1 - conf) / 2)
    p = (x + z**2 / 2) / (n + z**2)
    half = z * np.sqrt(p * (1 - p) / (n + z**2))
    return max(0.0, p - half), min(1.0, p + half)

def geo_mean_ci(times, conf=0.95):
    logs = np.log(times)
    m, se = logs.mean(), logs.std(ddof=1) / np.sqrt(len(logs))
    t = stats.t.ppf(1 - (1 - conf) / 2, len(logs) - 1)
    return np.exp(m), np.exp(m - t * se), np.exp(m + t * se)

lo, hi = adjusted_wald(6, 8)
print(f"completion 6/8 = 75%, 95% interval {lo:.0%} to {hi:.0%}")

times = np.array([34, 41, 52, 38, 120, 45, 61, 39])
gm, glo, ghi = geo_mean_ci(times)
print(f"arithmetic mean {times.mean():.1f} s, median {np.median(times):.1f} s")
print(f"geometric mean {gm:.1f} s, 95% interval {glo:.1f} to {ghi:.1f} s")
```

The completion interval runs from about 40% to 94%: eight people cannot pin the rate down, which is
exactly why formative tests focus on problems. If a stakeholder needs a rate within ±10%, the same
formula tells you that you need roughly 70 participants.

**Satisfaction.** The most widely used questionnaire is the **System Usability Scale** (SUS),
designed by John Brooke in 1986: ten statements, alternately positive and negative, each rated
from 1 (strongly disagree) to 5 (strongly agree). Scoring: for odd-numbered (positive) items take
the response minus 1; for even-numbered (negative) items take 5 minus the response; add the ten
contributions and multiply by 2.5. The result is between 0 and 100, but it is **not a percentage**.
Across many published studies the average SUS score is about 68, so a score of 68 is "average", not
"68% usable".

```python run
def sus(responses):
    assert len(responses) == 10 and all(1 <= r <= 5 for r in responses)
    total = sum((r - 1) if i % 2 == 0 else (5 - r) for i, r in enumerate(responses))
    return total * 2.5

participants = {
    "P1": [4, 2, 4, 1, 4, 2, 5, 2, 4, 2],
    "P2": [3, 3, 4, 2, 3, 2, 4, 3, 3, 2],
    "P3": [5, 1, 5, 1, 5, 1, 5, 1, 5, 1],
    "P4": [2, 4, 3, 3, 2, 4, 3, 4, 2, 3],
}
scores = {p: sus(r) for p, r in participants.items()}
print(scores, "mean", sum(scores.values()) / len(scores))
```

Note `i % 2 == 0` picks items 1, 3, 5, 7 and 9, because Python counts from 0: the off-by-one
trap in SUS scoring.

## Comparing two designs

To show that a redesign is better, test both. There are two basic designs of experiment:

* **Within-subjects**: every participant uses *both* versions. Differences between people (some are
  simply faster) cancel out, so you need fewer participants. The risk is **order effects**: people
  learn the task on the first version and do better on the second whichever it is. The fix is
  **counterbalancing**: half the participants use A first, half use B first.
* **Between-subjects**: each participant uses *one* version. No order effects, but you need more
  people because individual differences add noise.

For within-subjects task times, analyse the **differences of log times** per person with a paired
t-test. The back-transformed mean difference is the **ratio of geometric means**: "the new design
takes 77% as long", which is easier to communicate than a p-value.

:::example Is the new checkout faster?
**Problem.** Eight participants did the same checkout task on the old and new design
(counterbalanced). Times in seconds are below. Is the new design faster, and by how much?

**Plan.** Take logs, compute each person's difference (new − old), run a paired t-test, and give a
95% interval for the ratio of geometric means.

**Solution.**

1. Work on logs because times are skewed and because differences of logs are ratios.
2. Run `scipy.stats.ttest_rel` on the logs.
3. Back-transform the mean difference and its interval with `exp`.

```python run
import numpy as np
from scipy import stats

old = np.array([95, 120, 78, 150, 88, 102, 135, 110])
new = np.array([70,  85, 72,  98, 80,  75, 101,  90])

d = np.log(new) - np.log(old)
res = stats.ttest_rel(np.log(new), np.log(old))
se = d.std(ddof=1) / np.sqrt(len(d))
t = stats.t.ppf(0.975, len(d) - 1)
ratio, lo, hi = np.exp(d.mean()), np.exp(d.mean() - t * se), np.exp(d.mean() + t * se)

print(f"every participant faster on new? {bool((new < old).all())}")
print(f"t = {res.statistic:.2f}, p = {res.pvalue:.4f}")
print(f"new takes {ratio:.0%} of the old time (95% CI {lo:.0%} to {hi:.0%})")
```

**Check.** All eight were faster, $p \approx 0.0006$, and the new design takes about 77% of the old
time, somewhere between 70% and 86% with 95% confidence: a saving of roughly a quarter. The interval
is the most useful line to report. Two cautions: eight people from one recruitment pool support a
claim about *that kind* of person, and a faster checkout is only better if the completion rate did
not fall.
:::

The p-value answers a narrow question: if the designs were truly identical, how surprising would a
difference this large be? It does not say how big or important the difference is (the interval
does), and $p > 0.05$ does not prove the designs are equal: small tests often lack the power to show
real differences.

## A/B testing at scale

When a product has many users, you can compare designs on live traffic. In an **A/B test**, each
visitor is randomly assigned to version A (the **control**, usually the current design) or B (the
**treatment**), and you compare a pre-chosen **primary metric**, such as the share of visitors who
complete a purchase (the **conversion rate**). Randomisation is what makes the comparison fair:
it balances everything else, including things you never thought of.

For conversion rates, the standard analysis is the **two-proportion z-test**. With $x_A$ of $n_A$
and $x_B$ of $n_B$ converting, and the pooled rate $\hat p = (x_A + x_B)/(n_A + n_B)$:

$$
z = \frac{\hat p_B - \hat p_A}{\sqrt{\hat p(1-\hat p)\left(\frac{1}{n_A} + \frac{1}{n_B}\right)}}
$$

and the two-sided p-value is $2(1 - \Phi(|z|))$, where $\Phi$ is the standard normal cumulative
distribution. Here it is in JavaScript, as you might run it in an experiment dashboard. The normal
distribution is computed with a classic polynomial approximation of the error function (from
Abramowitz and Stegun's *Handbook of Mathematical Functions*), accurate to about $10^{-7}$:

```javascript run
function erf(x) {
  const s = Math.sign(x); x = Math.abs(x);
  const t = 1 / (1 + 0.3275911 * x);
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return s * y;
}
const normCdf = (z) => 0.5 * (1 + erf(z / Math.SQRT2));

function abTest(xA, nA, xB, nB) {
  const pA = xA / nA, pB = xB / nB;
  const pooled = (xA + xB) / (nA + nB);
  const z = (pB - pA) / Math.sqrt(pooled * (1 - pooled) * (1 / nA + 1 / nB));
  const p = 2 * (1 - normCdf(Math.abs(z)));
  const se = Math.sqrt(pA * (1 - pA) / nA + pB * (1 - pB) / nB);   // unpooled, for the interval
  return { pA, pB, lift: (pB - pA) / pA, z, p, ci: [pB - pA - 1.96 * se, pB - pA + 1.96 * se] };
}

const r = abTest(480, 12000, 552, 12000);
console.log(`A ${(r.pA * 100).toFixed(2)}%  B ${(r.pB * 100).toFixed(2)}%  relative lift ${(r.lift * 100).toFixed(1)}%`);
console.log(`z = ${r.z.toFixed(2)}, p = ${r.p.toFixed(4)}`);
console.log(`difference 95% CI: ${(r.ci[0] * 100).toFixed(2)} to ${(r.ci[1] * 100).toFixed(2)} percentage points`);
```

B converts at 4.6% against 4.0%, $p \approx 0.022$, and the interval for the difference runs from
about 0.09 to 1.1 percentage points. The effect is probably real, but it could be anything from tiny
to large: honest reporting gives the interval, not just "B wins by 15%".

**Decide the sample size before you start.** To detect a change from $p_1$ to $p_2$ with
significance level $\alpha$ and **power** $1 - \beta$ (the chance of detecting the change if it is
real), each group needs approximately

$$
n = \frac{(z_{1-\alpha/2} + z_{1-\beta})^2\,\big(p_1(1-p_1) + p_2(1-p_2)\big)}{(p_1 - p_2)^2}.
$$

Detecting 4.0% → 4.6% with $\alpha = 0.05$ and 80% power needs about 18,000 visitors per group;
4.0% → 4.4% needs about 39,000. Small effects on small rates need a lot of traffic.

:::example Why you must not peek
**Problem.** A team checks their A/B dashboard every day and stops the test as soon as $p < 0.05$.
Show by simulation what this does to the false-positive rate when A and B are in fact identical (an
"A/A test").

**Plan.** Simulate 2,000 A/A tests with a true rate of 5% in both groups, look after every 100
visitors per group up to 5,000, and count how many tests *ever* show $p < 0.05$ at some look,
compared with testing only once at the end.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(1)
sims, looks, step, rate = 2000, 50, 100, 0.05

a = rng.binomial(step, rate, size=(sims, looks)).cumsum(axis=1)   # conversions so far, group A
b = rng.binomial(step, rate, size=(sims, looks)).cumsum(axis=1)   # group B, same true rate
n = np.arange(1, looks + 1) * step                                # visitors per group at each look

pooled = (a + b) / (2 * n)
se = np.sqrt(pooled * (1 - pooled) * 2 / n)
z = np.abs(b - a) / n / np.where(se == 0, 1, se)
significant = z > 1.96

print(f"false positives if you test once at the end: {significant[:, -1].mean():.1%}")
print(f"false positives if you stop at the first p < 0.05: {significant.any(axis=1).mean():.1%}")
```

**Check.** Testing once gives the promised 5% (within simulation noise). Stopping at the first
"significant" look gives around 30%: with 50 chances, chance fluctuations cross the line far more
often. Fix the sample size in advance and analyse once, or use methods designed for continuous
monitoring (sequential tests), which adjust the threshold for the number of looks.
:::

A/B tests have further traps: the **novelty effect** (a change gets clicks just because it is new),
testing many metrics and reporting whichever is significant (the same problem as peeking, in a
different direction), and optimising a metric that is not the goal (more clicks on "Subscribe" is
not more happy subscribers). And because A/B tests are experiments on people, the same ethics apply:
do not test changes you would be ashamed to explain to the people in them.

:::warning Common mistakes
1. **Leading the participant.** Tasks that name the controls ("click Export"), or a facilitator who
   helps, explains or nods, destroy the test. Write goals, then stay quiet.
2. **Testing once, at the end.** Small, early, repeated tests find more and cost less than one big
   test of a finished product.
3. **Quoting a rate from five people.** "80% completed it" from 4 of 5 has an interval of roughly 36%
   to 98%. Report intervals, or report problems instead of rates.
4. **Averaging skewed times with the mean.** Use the geometric mean (or median) and log-scale
   intervals.
5. **Mis-scoring SUS.** Odd items are $r - 1$, even items $5 - r$, times 2.5; and SUS is not a
   percentage.
6. **Ignoring order effects.** In within-subjects tests, counterbalance which design comes first.
7. **Peeking and stopping early** in A/B tests, or choosing the metric after seeing the data. Both
   inflate false positives far beyond 5%.
:::

:::quiz Quick check
- q: "With the Nielsen–Landauer model and L = 0.31, roughly what share of problems do 3 users find?"
  options: ["31%", "67%", "93%", "85%"]
  answer: B
  solution: |
    1. found(n) = 1 − (1 − L)^n = 1 − 0.69^3.
    2. 0.69^3 = 0.3285, so found = 0.6715, about **67%** (B).
    3. A is one user; D is five users; C wrongly adds 3 × 31%.
- q: "A participant answers 4 to every one of the ten SUS items. What is their SUS score?"
  options: ["80", "50", "75", "40"]
  answer: B
  solution: |
    1. Odd items (positive) contribute r − 1 = 3 each: 5 × 3 = 15.
    2. Even items (negative) contribute 5 − r = 1 each: 5 × 1 = 5.
    3. Total 20, times 2.5 = **50** (B). Answering "agree" to everything, positive and negative, is neutral overall, which is why SUS alternates its items.
- q: "Which are reasons to analyse task times on a log scale? Select all that apply."
  type: multi
  options: ["Task times are usually right-skewed", "Differences of logs become ratios such as 'takes 77% as long'", "Logs remove the need for any participants", "A few very slow participants then dominate less"]
  answer: [A, B, D]
  solution: |
    1. A: times are bounded below and have a long right tail; logs make them closer to symmetric.
    2. B: log(new) − log(old) = log(new/old), so averages of differences back-transform to ratios.
    3. D: on a log scale an outlier is pulled in, so it influences the mean less.
    4. C is nonsense: no transformation replaces data.
    5. So the answer is **A, B and D**.
- q: "An A/B test shows p = 0.03 after the team checked the results every day and stopped at the first p below 0.05. What is the best interpretation?"
  options: ["There is a 97% chance that B is better", "The result is reliable because p < 0.05", "The false-positive rate is much higher than 5%, so the result is weak evidence", "The effect size is 3%"]
  answer: C
  solution: |
    1. Stopping at the first significant look gives many chances to cross the threshold by luck, inflating false positives (around 30% in the lesson's simulation).
    2. So the nominal p = 0.03 overstates the evidence: **C**.
    3. A misreads a p-value as the probability that the hypothesis is true; B ignores the peeking; D confuses the p-value with the size of the effect.
- q: "In a within-subjects test of designs A and B, every participant uses A first and then B. B comes out faster. What is the main problem?"
  options: ["Too few participants", "Order effect: people may simply have learnt the task on A", "Between-subjects tests are always better", "Nothing; within-subjects designs have no weaknesses"]
  answer: B
  solution: |
    1. With a fixed order, practice from the first attempt helps the second, whatever its design.
    2. B's advantage could be entirely learning: an **order effect** (B).
    3. Counterbalancing (half A first, half B first) fixes it. A may also be true but is not the main flaw; C and D are overstatements.
:::

## Exercises

:::exercise [easy] Score a SUS questionnaire
Write `sus(responses)` that returns the SUS score for a list of ten responses (each 1 to 5). Raise a
`ValueError` if there are not exactly ten responses or any is out of range.

```python starter
def sus(responses):
    # your code here
    pass
```

```python tests
assert sus([5, 1, 5, 1, 5, 1, 5, 1, 5, 1]) == 100.0, "the best possible answers give 100"
assert sus([1, 5, 1, 5, 1, 5, 1, 5, 1, 5]) == 0.0, "the worst give 0"
assert sus([3] * 10) == 50.0, "all neutral gives 50"
assert sus([4, 2, 4, 1, 4, 2, 5, 2, 4, 2]) == 80.0
for bad in ([3] * 9, [3] * 9 + [6]):
    try:
        sus(bad)
        assert False, f"{bad} should raise ValueError"
    except ValueError:
        pass
```

:::solution
```python
def sus(responses):
    if len(responses) != 10 or any(not 1 <= r <= 5 for r in responses):
        raise ValueError("SUS needs ten responses from 1 to 5")
    total = 0
    for i, r in enumerate(responses):
        total += (r - 1) if i % 2 == 0 else (5 - r)   # index 0 is item 1, a positive item
    return total * 2.5
```
Index 0 holds item 1, which is odd-numbered and positive, so even *indices* use `r - 1`. Getting
this backwards is the most common SUS bug: the test with all-best answers catches it, since it would
give 0 instead of 100.
:::
:::

:::exercise [easy] Problems found (JavaScript)
Write `found(n, L)` that returns the proportion of problems found by `n` users, and
`usersNeeded(target, L)` that returns the smallest number of users for which `found` reaches
`target`.

```javascript starter
function found(n, L) {
  // your code here
}

function usersNeeded(target, L) {
  // your code here
}
```

```javascript tests
{
  assert(Math.abs(found(5, 0.31) - 0.8436) < 1e-4, "five users at L = 0.31 find about 84%");
  assert(found(0, 0.31) === 0, "no users find nothing");
  assert(usersNeeded(0.85, 0.31) === 6, "85% needs 6 users at L = 0.31 (5 give 84.4%)");
  assert(usersNeeded(0.8, 0.31) === 5);
  assert(usersNeeded(0.9, 0.1) === 22, "rare problems need many users");
}
```

:::solution
```javascript
function found(n, L) {
  return 1 - (1 - L) ** n;
}

function usersNeeded(target, L) {
  let n = 0;
  while (found(n, L) < target) n++;
  return n;
}
```
Note the second test: strictly, five users find 84.4%, so "five users find 85%" is a rounded
slogan. With rare problems ($L = 0.1$), reaching 90% takes 22 users, which is why one round of five
is never the whole story.
:::
:::

:::exercise [medium] Adjusted Wald interval
Write `adjusted_wald(x, n, z=1.96)` that returns `(low, high)` for a completion rate of `x` successes
in `n` attempts, clipped to `[0, 1]`.

```python starter
import math

def adjusted_wald(x, n, z=1.96):
    # your code here
    pass
```

```python tests
lo, hi = adjusted_wald(6, 8)
assert abs(lo - 0.401) < 0.002 and abs(hi - 0.937) < 0.002, f"6/8 should give about 0.401 to 0.937, got {lo:.3f} to {hi:.3f}"
lo, hi = adjusted_wald(5, 5)
assert hi == 1.0 and 0.5 < lo < 0.6, f"5/5 is clipped at 1, low about 0.52; got {lo:.3f}, {hi:.3f}"
lo, hi = adjusted_wald(0, 10)
assert lo == 0.0 and 0.25 < hi < 0.35, "0/10 still allows a rate up to about 31%"
lo, hi = adjusted_wald(500, 1000)
assert hi - lo < 0.07, "big samples give narrow intervals"
```

:::hint
Compute `p = (x + z*z/2) / (n + z*z)`, then the half-width `z * sqrt(p*(1-p)/(n + z*z))`. Clip with
`max(0.0, ...)` and `min(1.0, ...)`.
:::

:::solution
```python
import math

def adjusted_wald(x, n, z=1.96):
    n_adj = n + z * z
    p = (x + z * z / 2) / n_adj
    half = z * math.sqrt(p * (1 - p) / n_adj)
    return max(0.0, p - half), min(1.0, p + half)
```
Adding $z^2/2 \approx 2$ successes and $z^2 \approx 4$ trials pulls the estimate towards 50%, which is
what makes the interval behave sensibly at small $n$: the textbook interval for 5/5 would be
$1 \pm 0$, absurdly claiming certainty from five people. Here, 5/5 still allows a true rate as low as
about 52%.
:::
:::

:::exercise [medium] Geometric mean with an interval
Write `geo_summary(times, conf=0.95)` that returns a dict with `"geo_mean"`, `"low"` and `"high"`
(the confidence interval computed on log times with the t distribution and transformed back), using
numpy and scipy.

```python starter
import numpy as np
from scipy import stats

def geo_summary(times, conf=0.95):
    # your code here
    pass
```

```python tests
r = geo_summary([34, 41, 52, 38, 120, 45, 61, 39])
assert abs(r["geo_mean"] - 49.39) < 0.01, r
assert abs(r["low"] - 35.23) < 0.01 and abs(r["high"] - 69.23) < 0.01, r
s = geo_summary([10, 10, 10, 10])
assert abs(s["geo_mean"] - 10) < 1e-9 and abs(s["low"] - 10) < 1e-9, "no spread, no interval width"
w90 = geo_summary([20, 30, 40, 50], 0.90)
w95 = geo_summary([20, 30, 40, 50], 0.95)
assert w95["high"] - w95["low"] > w90["high"] - w90["low"], "95% intervals are wider than 90%"
```

:::hint
Take `np.log` of the times, then the mean and the standard error `std(ddof=1) / sqrt(n)`. The t value
is `stats.t.ppf(1 - (1 - conf) / 2, n - 1)`. Transform the mean and both ends with `np.exp`.
:::

:::solution
```python
import numpy as np
from scipy import stats

def geo_summary(times, conf=0.95):
    logs = np.log(np.asarray(times, dtype=float))
    m = logs.mean()
    se = logs.std(ddof=1) / np.sqrt(len(logs))
    t = stats.t.ppf(1 - (1 - conf) / 2, len(logs) - 1)
    return {"geo_mean": float(np.exp(m)), "low": float(np.exp(m - t * se)), "high": float(np.exp(m + t * se))}
```
The interval is **asymmetric** on the original scale (35 to 69 around 49): it stretches further
upwards, matching the long right tail of task times. `ddof=1` gives the sample standard deviation,
which the t interval needs.
:::
:::

:::exercise [hard] An A/B test report (JavaScript)
Write `abReport(xA, nA, xB, nB)` that returns `{ z, p, significant, ci }`: the pooled two-proportion
z statistic, the two-sided p-value, whether `p < 0.05`, and the 95% interval `[low, high]` for
`pB - pA` using the unpooled standard error. The starter gives you `normCdf`.

```javascript starter
function erf(x) {
  const s = Math.sign(x); x = Math.abs(x);
  const t = 1 / (1 + 0.3275911 * x);
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return s * y;
}
const normCdf = (z) => 0.5 * (1 + erf(z / Math.SQRT2));

function abReport(xA, nA, xB, nB) {
  // your code here
}
```

```javascript tests
{
  const r = abReport(480, 12000, 552, 12000);
  assert(Math.abs(r.z - 2.291) < 0.001, "z should be about 2.291, got " + r.z);
  assert(Math.abs(r.p - 0.02196) < 0.0002, "p should be about 0.022, got " + r.p);
  assert(r.significant === true, "p < 0.05");
  assert(Math.abs(r.ci[0] - 0.000868) < 0.00001 && Math.abs(r.ci[1] - 0.011132) < 0.00001, "CI " + r.ci);
  const same = abReport(100, 2000, 100, 2000);
  assert(same.z === 0 && Math.abs(same.p - 1) < 1e-6 && same.significant === false, "identical groups");
  const worse = abReport(300, 5000, 240, 5000);
  assert(worse.z < 0 && worse.ci[1] < 0, "B worse than A gives negative z and an interval below 0");
}
```

:::hint
Pooled rate `(xA + xB) / (nA + nB)`; `z = (pB - pA) / sqrt(pooled*(1-pooled)*(1/nA + 1/nB))`;
`p = 2 * (1 - normCdf(Math.abs(z)))`. For the interval use
`sqrt(pA*(1-pA)/nA + pB*(1-pB)/nB)` and 1.96.
:::

:::solution
```javascript
function erf(x) {
  const s = Math.sign(x); x = Math.abs(x);
  const t = 1 / (1 + 0.3275911 * x);
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return s * y;
}
const normCdf = (z) => 0.5 * (1 + erf(z / Math.SQRT2));

function abReport(xA, nA, xB, nB) {
  const pA = xA / nA, pB = xB / nB;
  const pooled = (xA + xB) / (nA + nB);
  const z = (pB - pA) / Math.sqrt(pooled * (1 - pooled) * (1 / nA + 1 / nB));
  const p = 2 * (1 - normCdf(Math.abs(z)));
  const se = Math.sqrt(pA * (1 - pA) / nA + pB * (1 - pB) / nB);
  const d = pB - pA;
  return { z, p, significant: p < 0.05, ci: [d - 1.96 * se, d + 1.96 * se] };
}
```
The test statistic uses the **pooled** rate because, under the null hypothesis that A and B are the
same, the best estimate of the common rate combines both groups. The interval describes the actual
difference, so it uses each group's own rate. The two can disagree very slightly near the 5%
boundary; in a report, lead with the interval.
:::
:::

:::exercise [hard] Plan an A/B test
Write `sample_size(p1, p2, alpha=0.05, power=0.8)` that returns the visitors needed **per group**
(rounded up) by the lesson's formula, and `days_needed(p1, p2, daily_visitors)` that returns the
whole number of days needed if all `daily_visitors` are split equally between the two groups.

```python starter
import math
from scipy import stats

def sample_size(p1, p2, alpha=0.05, power=0.8):
    # your code here
    pass

def days_needed(p1, p2, daily_visitors):
    # your code here
    pass
```

```python tests
assert sample_size(0.04, 0.046) == 17940, sample_size(0.04, 0.046)
assert sample_size(0.04, 0.044) == 39473
assert sample_size(0.10, 0.20) < sample_size(0.10, 0.12), "bigger effects need fewer people"
assert sample_size(0.04, 0.046, power=0.9) > sample_size(0.04, 0.046), "more power needs more people"
assert days_needed(0.04, 0.046, 3000) == 12, "2 * 17940 / 3000 = 11.96, so 12 days"
```

:::hint
$z_{1-\alpha/2}$ is `stats.norm.ppf(1 - alpha/2)` and $z_{1-\beta}$ is `stats.norm.ppf(power)`. Use
`math.ceil` for both answers.
:::

:::solution
```python
import math
from scipy import stats

def sample_size(p1, p2, alpha=0.05, power=0.8):
    za = stats.norm.ppf(1 - alpha / 2)
    zb = stats.norm.ppf(power)
    var = p1 * (1 - p1) + p2 * (1 - p2)
    return math.ceil((za + zb) ** 2 * var / (p1 - p2) ** 2)

def days_needed(p1, p2, daily_visitors):
    return math.ceil(2 * sample_size(p1, p2) / daily_visitors)
```
The effect size appears **squared** in the denominator, so halving the change you want to detect
roughly quadruples the sample. In practice, also run the test for whole weeks, even if the
arithmetic says 12 days, because behaviour differs between weekdays and weekends.
:::
:::

:::summary
- A **usability test** observes representative people doing realistic tasks, ideally while **thinking aloud**; write tasks as goals that do not name controls, stay neutral, and **pilot** first.
- The **Nielsen–Landauer model**, $1 - (1-L)^n$, explains "test with five users" for *finding* problems: iterate small tests, per user group, and remember that $L$ varies.
- Merge observations into a list of **problems with severity ratings** (frequency, impact, persistence) and suggested fixes; report what works too.
- Small-sample metrics need intervals: **adjusted Wald** for completion rates, **geometric means** with log-scale intervals for times, correctly scored **SUS** (average about 68, not a percentage).
- Compare designs **within-subjects** (counterbalanced, paired t-test on log times, report the ratio and its interval) or **between-subjects**.
- **A/B tests** randomise live traffic; analyse conversion with a **two-proportion z-test** and an interval, size the test in advance, and never stop at the first significant peek.
:::
