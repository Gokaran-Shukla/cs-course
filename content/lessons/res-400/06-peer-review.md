---
title: "Peer review"
minutes: 90
objectives:
  - "Describe how peer review works at conferences and journals, including blinding, rebuttals and meta-review"
  - "Write a review that is specific, fair, constructive and useful to both authors and editors"
  - "Aggregate review scores, correcting for lenient and harsh reviewers and flagging disagreement"
  - "Explain, with a simulation, why peer review decisions are noisy near the acceptance threshold"
  - "Respond to reviews well, and apply the ethical rules of reviewing and research integrity"
---

In 2014 the organisers of NeurIPS (then called NIPS), one of the largest machine learning
conferences, ran an unusual experiment. About a tenth of the submissions, 166 papers, were
reviewed twice, by two independent committees that did not know about each other. The two
committees disagreed about roughly a quarter of those papers, and analyses of the data
estimated that around half of the papers accepted by one committee (about 57%, with wide
uncertainty) would have been rejected by the other. Peer review, the system that decides
what counts as published science, turned out to be close to a coin toss for papers near the
borderline. That does not make it worthless: clearly strong and clearly weak papers were
treated consistently. But it does mean that how reviews are written, combined and answered
matters a great deal. In this lesson you learn to write reviews worth reading, to combine
scores sensibly, to understand where the noise comes from, and to respond to reviews of
your own work.

## How peer review works

**Peer review** is the evaluation of a manuscript by independent experts (**referees** or
**reviewers**) before publication. In computer science, much of the most-cited work appears
at **conferences**, which review a whole batch of submissions against one deadline; other
fields rely more on **journals**, which review continuously and allow several rounds of
revision.

A typical conference process:

1. Authors submit by a deadline. Reviewers **bid** on papers they are qualified for, and
   declare **conflicts of interest** (co-authors, students, colleagues, close friends).
2. Each paper gets three or more reviewers from the **programme committee**. Each writes a
   review with a score and a **confidence** level.
3. In some venues, authors see the reviews and write a short **rebuttal** (or "author
   response") correcting misunderstandings.
4. Reviewers discuss, often led by a **meta-reviewer** or **area chair**, who writes a
   summary recommendation.
5. The programme chairs make final decisions, often with a fixed acceptance rate.

Journals add the option of **major or minor revision**: authors revise and the same
referees check the changes, sometimes over several rounds.

Who can see whom also varies:

| Model | Reviewers know authors? | Authors know reviewers? | Aim |
|---|---|---|---|
| Single-blind | yes | no | reviewers can be frank |
| Double-blind | no (as far as possible) | no | reduce bias from names and affiliations |
| Open review | yes | often yes, and reviews may be public | accountability and transparency |

Double-blind review is common in computer science conferences. It is imperfect (an expert
can often guess the authors), but studies across fields have found that hiding authors'
identities reduces the advantage of famous names, so many venues consider it worth the
effort.

## Writing a review

A review has two audiences: the **editors or chairs**, who need a clear recommendation with
reasons, and the **authors**, who need to know what to fix. A widely used structure:

1. **Summary.** Two to five sentences, in your own words, of what the paper claims and how
   it supports the claims. This shows the authors you understood the paper (and if you did
   not, they can tell where their writing failed).
2. **Strengths.** What is good and should be kept. Be specific.
3. **Weaknesses.** The main problems, ordered by how much they affect the conclusions.
   Separate **major** issues (which could change the verdict: a flawed experiment, a missing
   baseline, an unsupported claim) from **minor** ones (presentation, typos).
4. **Questions for the authors.** Things a rebuttal could clarify.
5. **Recommendation**, with a **score** and your **confidence**, and the reasons for it.

The skills from the first lesson apply directly: a review is a written third pass. Check
each claimed contribution against its evidence; recompute what you can; look for missing
experiments; and ask whether the conclusions follow. Alan Jay Smith's short article *The
Task of the Referee* (1990) remains a good checklist: is the problem real, is the work new,
is it correct, is the evaluation adequate, is it clearly presented?

**Tone.** Criticise the work, never the people. Be specific: "the evaluation is weak" helps
nobody, while "the evaluation uses only synthetic traces, so the 17% gain may not hold on
production workloads; one real trace would address this" tells the authors exactly what to
do. A good test: would you be comfortable signing the review, and saying it to the authors'
faces?

:::example Making review comments useful
**Problem.** Here are three comments from a draft review. Rewrite each to be specific,
actionable and civil.

1. *"The authors clearly do not understand caching."*
2. *"Related work is incomplete."*
3. *"The results are not convincing."*

**Plan.** For each, find the underlying concern, the evidence in the paper that raised it,
and the smallest change that would resolve it.

**Solution.**

1. The concern behind the insult is probably a technical error. Say what it is:
   *"Section 3.2 assumes that objects evicted from the cache are never requested again
   within the trace, but the trace analysis in Figure 2 shows 18% of evicted objects are
   re-requested within an hour. Please explain why the assumption still holds, or how the
   design handles re-requests."*
2. Name what is missing and why it matters: *"The paper does not discuss admission policies
   based on frequency sketches (for example TinyLFU), which address the same problem with no
   training. A comparison, or at least a discussion of why learning is needed, would
   strengthen the motivation."*
3. Say *why* they are not convincing and what would convince you: *"All results come from a
   single run per configuration, and the gains (2 to 4%) are similar in size to the
   run-to-run variation I would expect. Please report the mean and a confidence interval
   over several runs."*

**Check.** Each rewritten comment points to a location in the paper, explains the concern
and suggests a remedy. The authors can act on each, and the chair can judge how serious it
is. None of them comments on the authors as people.
:::

## Combining scores

Each paper gets several scores, and someone must turn them into decisions. The obvious
summary, the **mean score**, has two problems.

First, reviewers use the scale differently: a **lenient** reviewer gives 7s to average papers
while a **harsh** one gives 4s. A paper that happens to draw lenient reviewers looks better.
A standard correction is to **calibrate** each reviewer by converting their scores to
**z-scores**: subtract that reviewer's mean and divide by their standard deviation, so every
reviewer's scores have mean 0 and spread 1. Second, reviewers are not equally sure: a
**confidence-weighted** mean gives more weight to reviews marked as more confident.

```python run
import pandas as pd

rows = [  # paper, reviewer, score (1-10), confidence (1-5)
    ("P1", "R1", 8, 4), ("P1", "R2", 6, 3), ("P1", "R3", 7, 2),
    ("P2", "R1", 4, 4), ("P2", "R4", 7, 3), ("P2", "R5", 6, 4),
    ("P3", "R2", 3, 5), ("P3", "R3", 5, 3), ("P3", "R5", 4, 2),
    ("P4", "R1", 9, 5), ("P4", "R4", 8, 2), ("P4", "R5", 3, 4),
    ("P5", "R2", 5, 4), ("P5", "R3", 6, 4), ("P5", "R4", 9, 3),
    ("P6", "R1", 5, 3), ("P6", "R3", 4, 4), ("P6", "R4", 8, 4),
]
df = pd.DataFrame(rows, columns=["paper", "reviewer", "score", "conf"])

print("How each reviewer uses the scale:")
print(df.groupby("reviewer")["score"].agg(["mean", "std", "count"]).round(2))

by_paper = df.groupby("paper")["score"].agg(["mean", "median", "min", "max"])
by_paper["range"] = by_paper["max"] - by_paper["min"]
print("\nRaw scores per paper:")
print(by_paper.sort_values("mean", ascending=False).round(2))
```

Reviewer R4 averages 8 and R5 about 4.3: the same paper would get very different numbers from
them. Paper P4 has the widest **range** (3 to 9), a sign of real disagreement that a mean
alone hides; such papers should be **discussed**, not decided by arithmetic.

```python run
import pandas as pd

rows = [("P1", "R1", 8, 4), ("P1", "R2", 6, 3), ("P1", "R3", 7, 2),
        ("P2", "R1", 4, 4), ("P2", "R4", 7, 3), ("P2", "R5", 6, 4),
        ("P3", "R2", 3, 5), ("P3", "R3", 5, 3), ("P3", "R5", 4, 2),
        ("P4", "R1", 9, 5), ("P4", "R4", 8, 2), ("P4", "R5", 3, 4),
        ("P5", "R2", 5, 4), ("P5", "R3", 6, 4), ("P5", "R4", 9, 3),
        ("P6", "R1", 5, 3), ("P6", "R3", 4, 4), ("P6", "R4", 8, 4)]
df = pd.DataFrame(rows, columns=["paper", "reviewer", "score", "conf"])

# z-score within each reviewer (population standard deviation)
g = df.groupby("reviewer")["score"]
df["z"] = (df["score"] - g.transform("mean")) / g.transform(lambda s: s.std(ddof=0))

raw = df.groupby("paper")["score"].mean()
cal = df.groupby("paper")["z"].mean()
wcal = (df["z"] * df["conf"]).groupby(df["paper"]).sum() / df.groupby("paper")["conf"].sum()

table = pd.DataFrame({"raw mean": raw, "calibrated": cal, "calibrated + weighted": wcal})
print(table.sort_values("calibrated + weighted", ascending=False).round(2))
for col in table:
    print(f"top 3 by {col:22s}: {sorted(table[col].sort_values(ascending=False).index[:3])}")
```

The rankings change. P4 shared second place on raw mean, but after calibration its score
falls to about zero: its 8 came from R4, for whom 8 is merely average (z = 0), and its 3 was
R5's lowest score. P5 moves clearly into second place, because all three of its scores are
above the averages of the reviewers who gave them. With three papers to accept, the raw means and the
calibrated scores agree on the top three in this example, but the *order* and the margins
differ, and with a few more papers the set itself would change.

:::warning Calibration has limits
Calibration assumes each reviewer saw a similar mix of papers. A reviewer who happened to get
only strong papers looks "lenient" and is corrected downwards, unfairly. With only three or
four reviews per reviewer, the means and standard deviations are themselves noisy. Treat
calibrated scores as one input to discussion, never as an automatic verdict.
:::

## How noisy is peer review?

Why did the 2014 experiment find so much disagreement? A simple model explains it. Give
each paper a true quality $q$, and let each reviewer report $q$ plus independent noise with
standard deviation $\sigma$. Two committees each average three reviews and accept the top
25%. How often does the second committee accept the papers the first one accepted?

```python run
import numpy as np

def agreement(n=1000, reviewers=3, sigma=1.0, frac=0.25, trials=20, seed=0):
    rng = np.random.default_rng(seed)
    k = int(round(frac * n))
    overlap = []
    for _ in range(trials):
        q = rng.normal(size=n)                                        # true quality
        a = (q[:, None] + sigma * rng.normal(size=(n, reviewers))).mean(axis=1)
        b = (q[:, None] + sigma * rng.normal(size=(n, reviewers))).mean(axis=1)
        top_a = set(np.argsort(-a)[:k])
        top_b = set(np.argsort(-b)[:k])
        overlap.append(len(top_a & top_b) / k)
    return float(np.mean(overlap))

print("noise sigma   accepted by A also accepted by B")
for s in [0, 0.5, 1, 1.5, 2, 3, 100]:
    print(f"{s:10}    {agreement(sigma=s):.2f}")
```

With no noise the committees agree perfectly. When a single reviewer's noise is as large as
the spread of true quality ($\sigma = 1$), the committees share only about two-thirds of their
accepted papers; at $\sigma = 2$ they share less than half, in line with the 2014 experiment.
With huge noise the overlap falls to 25%, which is what pure chance gives when each
committee accepts a random quarter. (A repeat of the experiment at the same conference in
2021 found a similar level of inconsistency.)

Three lessons follow. First, **near the threshold, decisions are partly luck**, so a
rejection of a borderline paper says less about the paper than it feels like. Second, the
best fix is better reviews, not more arithmetic: reducing $\sigma$ (careful, expert,
specific reviews) helps more than any aggregation formula. Third, **adding reviewers helps
only slowly**: the noise of a mean of $r$ reviews falls like $\sigma/\sqrt{r}$, so halving it
needs four times as many reviewers.

## Responding to reviews

When reviews of your own paper arrive, wait a day before replying. Then:

* **Read for the concern behind each comment.** A comment that seems to miss the point
  usually means your paper failed to make the point clearly; fix the paper, not only the
  reply.
* **In a rebuttal** (short, before the decision), answer the questions that could change the
  outcome: factual misunderstandings, missing results you actually have, a claim a reviewer
  misread. Be brief, polite and specific: quote the comment, answer it, point to evidence.
  Do not argue about taste.
* **In a revision letter** (journals), list every comment with your response and exactly what
  changed and where ("Section 5.2, new Figure 7"). Reviewers who see their points taken
  seriously are much more likely to accept.
* **After a rejection**, use the reviews to improve the paper before resubmitting elsewhere.
  Resubmitting unchanged invites the same criticisms, sometimes from the same reviewers.

## Ethics and integrity

Peer review runs on trust, and research integrity more broadly runs on a few rules that
every researcher must know.

**As a reviewer:**

* **Confidentiality.** A submitted paper is confidential. Do not share it, discuss it with
  colleagues without the editor's permission, or use its unpublished ideas in your own work.
  Do not upload submissions to AI tools or online services unless the venue explicitly allows
  it; many venues forbid this because it discloses the paper.
* **Conflicts of interest.** Declare them and decline to review: recent co-authors, your
  students or advisers, close colleagues, competitors with a stake, anyone whose paper you
  cannot judge fairly.
* **Competence and honesty.** Accept only papers you can judge; state your confidence
  honestly; do not demand citations to your own work unless they are genuinely needed.
* **Timeliness.** Late reviews delay other researchers' careers.

**As an author and researcher:** the core forms of **research misconduct** are often
summarised as **FFP**:

* **Fabrication**: making up data or results.
* **Falsification**: manipulating experiments, equipment, data or analysis so that the
  record misrepresents the research (for example, quietly dropping runs that do not fit,
  or tuning on the test set and reporting it as held-out).
* **Plagiarism**: presenting others' ideas, words or results as your own.

Around these sit other serious lapses: duplicate submission, gift or ghost authorship,
citation manipulation, undisclosed conflicts of interest, and doing research on people
(user studies, surveys, data about individuals) without the required **ethics review** and
informed consent. Computer science adds its own questions: whether a system or dataset could
cause harm, how security vulnerabilities are disclosed to affected parties before
publication, and whether data were collected in a way their subjects would accept.

If you suspect misconduct in a paper you review, report it **confidentially to the editor or
programme chair**, describing what you observed, not accusing anyone. Investigating is their
job, and a fair process protects the innocent as well as exposing the guilty.

:::warning Common mistakes
1. **A summary that just copies the abstract.** Summarise in your own words; it shows what
   you understood and helps the authors see what came across.
2. **Vague or personal criticism.** "Weak evaluation" and "the authors don't understand X"
   help nobody. Point to a location, explain the concern, suggest a remedy.
3. **Mixing major and minor issues.** A typo list next to a fatal flaw buries the flaw.
   Order weaknesses by how much they affect the conclusions.
4. **Averaging away disagreement.** A paper scored 3 and 9 is not a 6; it needs discussion.
5. **Trusting raw means across reviewers.** Reviewers use scales differently; calibrate, and
   remember calibration's own limits.
6. **Breaking confidentiality.** No sharing, no reuse of ideas, no uploading submissions to
   tools the venue has not approved.
7. **An angry rebuttal.** Respond to the concern behind each comment, briefly and with
   evidence.
:::

:::quiz Quick check
- q: "In double-blind review, who is hidden from whom?"
  options: ["Reviewers are hidden from authors only", "Authors are hidden from reviewers, and reviewers from authors", "Reviewers are hidden from the programme chairs", "Nothing is hidden, but reviews are public"]
  answer: B
  solution: |
    1. In single-blind review, reviewers know the authors but not vice versa (A).
    2. Double-blind hides both directions: authors' identities from reviewers and reviewers' from authors: **B**.
    3. C does not happen (chairs assign reviewers), and D describes open review.
- q: "Reviewer R gives scores 4, 6 and 8 to three papers. What is R's z-score for the paper scored 8, using the population standard deviation?"
  options: ["About 1.22", "1.0", "2.0", "8.0"]
  answer: A
  solution: |
    1. R's mean is (4 + 6 + 8) / 3 = 6.
    2. The population variance is ((−2)² + 0² + 2²) / 3 = 8/3, so the standard deviation is √(8/3) ≈ 1.633.
    3. The z-score of 8 is (8 − 6) / 1.633 ≈ **1.22**.
    4. B would use the sample standard deviation of 2; C divides by 1; D is the raw score.
- q: "In the noise model of this lesson, what happens to the overlap between two committees' accepted sets as reviewer noise grows very large, with 25% acceptance?"
  options: ["It falls to 0", "It falls towards 25%, the overlap of random choices", "It stays at 100%", "It rises above 100%"]
  answer: B
  solution: |
    1. With huge noise, scores carry almost no information, so each committee effectively accepts a random 25%.
    2. A random 25% overlaps another independent random 25% by about 25% of its members on average.
    3. So the overlap tends to **25%** (B), not 0 (A); C holds only with no noise, and D is impossible.
- q: "Which of these are forms of research misconduct? Select all that apply."
  type: multi
  options: ["Dropping runs that contradict your hypothesis without saying so", "Reporting a negative result", "Copying paragraphs from another paper without quotation or citation", "Tuning hyperparameters on the test set and calling it a held-out evaluation"]
  answer: [A, C, D]
  solution: |
    1. A is falsification: the record no longer represents the research done.
    2. B is good practice: negative results are honest and useful.
    3. C is plagiarism.
    4. D is falsification of the evaluation: the reported result misrepresents how it was obtained.
    5. So the answer is **A, C and D**.
:::

## Exercises

:::exercise [easy] Mean scores
`reviews` is a list of tuples `(paper, reviewer, score)`. Write `mean_scores(reviews)`
returning a dictionary paper → mean score, rounded to 2 decimal places.

```python starter
def mean_scores(reviews):
    # your code here
    pass
```

```python tests
r = [("P1", "A", 8), ("P1", "B", 6), ("P2", "A", 4), ("P2", "C", 7), ("P2", "D", 6)]
assert mean_scores(r) == {"P1": 7.0, "P2": 5.67}
assert mean_scores([]) == {}
assert mean_scores([("X", "A", 5)]) == {"X": 5.0}
```

:::solution
```python
from collections import defaultdict

def mean_scores(reviews):
    scores = defaultdict(list)
    for paper, _, s in reviews:
        scores[paper].append(s)
    return {p: round(sum(v) / len(v), 2) for p, v in scores.items()}
```
Grouping into lists first, then summarising, is the same split–apply–combine pattern as
pandas' `groupby`, written by hand.
:::
:::

:::exercise [easy] Write the weaknesses section
A (fictional) paper proposes a new index for time-series databases. It claims 3× faster
range queries than the best existing index. You noticed: all experiments use one synthetic
dataset with uniformly random timestamps; the comparison uses the older index's default
settings while the new index was tuned; there is no measurement of insert speed; and two
figures have unlabelled axes. Write the "Weaknesses" section of your review: major issues
first, each specific and with a suggested remedy, then minor issues.

:::solution
A model answer:

**Major**

1. *Workload realism.* All experiments use one synthetic dataset with uniformly random
   timestamps (Section 5.1). Real time series are typically bursty and mostly arrive in
   order, which affects both indexes. Please add at least one real dataset, or a synthetic
   one with bursty, near-ordered arrivals, so readers can tell whether the 3× gain holds.
2. *Fairness of the comparison.* The new index was tuned (Section 5.2), while the baseline
   uses default settings. The gain may partly reflect tuning effort. Please tune the
   baseline with the same budget, or show that its defaults are close to its best.
3. *Missing cost.* Faster range queries often come at the cost of slower inserts or more
   memory. Please report insert throughput and index size; without them, readers cannot judge
   the trade-off.

**Minor**

4. Figures 4 and 6 have no axis labels or units.

Ordering the issues by their effect on the main claim lets the authors and the chair see
at once what matters. Each comment names a location, explains why it matters, and says what
would resolve it.
:::
:::

:::exercise [medium] Calibrate reviewers
Write `calibrate(reviews)` for tuples `(paper, reviewer, score)`. Convert each score to a
z-score within its reviewer, using that reviewer's mean and **population** standard
deviation (`statistics.pstdev`); if a reviewer's standard deviation is 0, their z-scores are
all 0. Return a dictionary paper → mean z-score, rounded to 3 decimal places.

```python starter
import statistics

def calibrate(reviews):
    # your code here
    pass
```

```python tests
r = [("P1", "lenient", 9), ("P2", "lenient", 7),
     ("P2", "harsh", 4), ("P3", "harsh", 2),
     ("P1", "flat", 5), ("P3", "flat", 5)]
c = calibrate(r)
assert c == {"P1": 0.5, "P2": 0.0, "P3": -0.5}, c
assert calibrate([("A", "x", 4), ("B", "x", 6), ("C", "x", 8)])["C"] == 1.225
```

:::hint
First collect each reviewer's scores to compute their mean and `pstdev`. Then loop over the
reviews again, computing each z-score and appending it to its paper's list.
:::

:::solution
```python
import statistics
from collections import defaultdict

def calibrate(reviews):
    by_rev = defaultdict(list)
    for _, rev, s in reviews:
        by_rev[rev].append(s)
    stats = {rev: (statistics.mean(v), statistics.pstdev(v)) for rev, v in by_rev.items()}
    zs = defaultdict(list)
    for paper, rev, s in reviews:
        m, sd = stats[rev]
        zs[paper].append(0.0 if sd == 0 else (s - m) / sd)
    return {p: round(statistics.mean(v), 3) for p, v in zs.items()}
```
In the first test, the lenient reviewer's 7 is their *lower* score (z = −1) while the
harsh reviewer's 4 is their *higher* score (z = +1), so P2, which got 7 and 4, ends at 0:
its raw mean of 5.5 hid two opposite signals. The "flat" reviewer, who gave everything 5,
carries no information and contributes 0. The guard for a zero standard deviation avoids
dividing by zero.
:::
:::

:::exercise [medium] Flag disagreements
Write `flag_disagreements(reviews, min_range)` returning the sorted list of papers whose
highest and lowest scores differ by at least `min_range`. Papers with a single review are
never flagged.

```python starter
def flag_disagreements(reviews, min_range):
    # your code here
    pass
```

```python tests
r = [("P1", "A", 8), ("P1", "B", 6), ("P4", "A", 9), ("P4", "C", 3), ("P4", "D", 8),
     ("P5", "B", 5), ("P5", "D", 9), ("P9", "C", 1)]
assert flag_disagreements(r, 4) == ["P4", "P5"]
assert flag_disagreements(r, 6) == ["P4"]
assert flag_disagreements(r, 0) == ["P1", "P4", "P5"], "a single review cannot disagree"
```

:::solution
```python
from collections import defaultdict

def flag_disagreements(reviews, min_range):
    scores = defaultdict(list)
    for paper, _, s in reviews:
        scores[paper].append(s)
    return sorted(p for p, v in scores.items()
                  if len(v) > 1 and max(v) - min(v) >= min_range)
```
The range is the simplest measure of disagreement and the one chairs actually use to pick
papers for discussion. The standard deviation would also work, but with three reviews it is
not more informative, and it is harder to explain to a committee.
:::
:::

:::exercise [medium] Write a rebuttal
One review of your (fictional) paper on a learned cache admission policy says:
*"(1) The method is just gradient boosting, which is not novel. (2) The evaluation uses only
three traces. (3) Why not compare with the frequency-sketch policy, which needs no
training?"* In fact: your contribution is training online with a feature set that adapts to
drift, which Section 3.3 describes; three traces is the number available publicly, but you
have since obtained a fourth; and you did compare with the frequency-sketch policy in
Table 4, where you beat it by 6 to 11%. Write a rebuttal of at most 150 words.

:::solution
A model answer (about 130 words):

> *We thank the reviewer for the careful reading.*
>
> *(1) Novelty. We agree gradient boosting itself is standard. Our contribution is training
> it online, with features chosen to track popularity drift, so the model needs no offline
> retraining (Section 3.3). We will make this distinction explicit in the introduction.*
>
> *(2) Traces. The three traces are all those publicly available. Since submission we have
> obtained a fourth production trace; Sieve reduces origin bytes by 12% on it, consistent
> with the others, and we will add it to Section 5.*
>
> *(3) Frequency sketch. This comparison is in Table 4: Sieve beats the frequency-sketch
> policy by 6 to 11% across traces. We will move it into the main results figure so it is
> not missed.*

Why it works: it is short and polite; it concedes the fair part of point 1 and clarifies
the actual contribution; it adds new evidence for point 2; and for point 3 it points to
the evidence without suggesting the reviewer was careless, and promises a change that
prevents other readers from missing it too.
:::
:::

:::exercise [hard] Decide with calibrated, weighted scores
Write `decide(reviews, k)` for tuples `(paper, reviewer, score, confidence)`. Calibrate
scores to z-scores within each reviewer as in the `calibrate` exercise (population
standard deviation; 0 if it is 0), compute each paper's **confidence-weighted** mean
z-score, and return the sorted list of the `k` best papers, breaking ties by paper id.

```python starter
import statistics

def decide(reviews, k):
    # your code here
    pass
```

```python tests
rows = [("P1", "R1", 8, 4), ("P1", "R2", 6, 3), ("P1", "R3", 7, 2),
        ("P2", "R1", 4, 4), ("P2", "R4", 7, 3), ("P2", "R5", 6, 4),
        ("P3", "R2", 3, 5), ("P3", "R3", 5, 3), ("P3", "R5", 4, 2),
        ("P4", "R1", 9, 5), ("P4", "R4", 8, 2), ("P4", "R5", 3, 4),
        ("P5", "R2", 5, 4), ("P5", "R3", 6, 4), ("P5", "R4", 9, 3),
        ("P6", "R1", 5, 3), ("P6", "R3", 4, 4), ("P6", "R4", 8, 4)]
assert decide(rows, 3) == ["P1", "P4", "P5"]
assert decide(rows, 2) == ["P1", "P5"], "after calibration, P5 overtakes P4"
small = [("A", "x", 9, 1), ("B", "x", 7, 1), ("A", "y", 3, 5), ("B", "y", 5, 5)]
assert decide(small, 1) == ["B"], "x prefers A, y prefers B, and y is far more confident"
assert decide([("Q", "x", 5, 1), ("P", "x", 5, 1)], 1) == ["P"], "ties go to the smaller id"
```

:::hint
Reuse the structure of `calibrate`, but keep pairs `(z, confidence)` per paper. The weighted
mean is `sum(z * c) / sum(c)`. Sort the papers with key `(-score, paper)` and take the first
`k`, then sort those ids for the answer.
:::

:::solution
```python
import statistics
from collections import defaultdict

def decide(reviews, k):
    by_rev = defaultdict(list)
    for _, rev, s, _ in reviews:
        by_rev[rev].append(s)
    stats = {r: (statistics.mean(v), statistics.pstdev(v)) for r, v in by_rev.items()}
    num, den = defaultdict(float), defaultdict(float)
    for paper, rev, s, c in reviews:
        m, sd = stats[rev]
        z = 0.0 if sd == 0 else (s - m) / sd
        num[paper] += z * c
        den[paper] += c
    score = {p: round(num[p] / den[p], 9) for p in num}
    best = sorted(score, key=lambda p: (-score[p], p))[:k]
    return sorted(best)
```
Accumulating the numerator and denominator separately avoids storing lists. Rounding to 9
places before sorting keeps floating-point noise from deciding ties. The small test shows
why confidence matters: reviewer x (confidence 1) prefers A, giving A a z-score of $+1$ and
B $-1$; reviewer y (confidence 5) prefers B, the other way round. Unweighted, A and B tie at
0 and A would win on its id; weighted, B scores $(-1\cdot1 + 1\cdot5)/6 \approx 0.67$ and A
$-0.67$. Whether that is *right* depends on whether confidence ratings are themselves
reliable, which is worth checking before a committee relies on them.
:::
:::

:::exercise [hard] Simulate review noise
Write `agreement(n, reviewers, sigma, frac, trials, seed)` implementing the lesson's noise
model: in each trial draw `n` true qualities from a standard normal; two committees each
average `reviewers` noisy scores (quality plus normal noise with standard deviation
`sigma`) and accept their top `round(frac * n)` papers. Return the mean, over trials, of the
fraction of committee A's accepted papers that committee B also accepted. Use
`numpy.random.default_rng(seed)`.

```python starter
import numpy as np

def agreement(n, reviewers, sigma, frac, trials, seed):
    # your code here
    pass
```

```python tests
assert agreement(400, 3, 0.0, 0.25, 5, 1) == 1.0, "no noise: perfect agreement"
lo = agreement(400, 3, 3.0, 0.25, 20, 1)
hi = agreement(400, 3, 0.5, 0.25, 20, 1)
assert 0 <= lo < hi <= 1, f"more noise should mean less agreement, got {lo} and {hi}"
rand = agreement(400, 3, 1000.0, 0.25, 50, 2)
assert abs(rand - 0.25) < 0.05, f"with huge noise the overlap should be near 25%, got {rand}"
more = agreement(400, 9, 1.0, 0.25, 20, 3)
fewer = agreement(400, 3, 1.0, 0.25, 20, 3)
assert more > fewer, "more reviewers per paper should help"
```

:::hint
Shape the noise as an `(n, reviewers)` array, add the quality as a column with
`q[:, None]`, and average along `axis=1`. `np.argsort(-scores)[:k]` gives the indices of the
top `k`. Convert to sets to intersect.
:::

:::solution
```python
import numpy as np

def agreement(n, reviewers, sigma, frac, trials, seed):
    rng = np.random.default_rng(seed)
    k = int(round(frac * n))
    overlaps = []
    for _ in range(trials):
        q = rng.normal(size=n)
        a = (q[:, None] + sigma * rng.normal(size=(n, reviewers))).mean(axis=1)
        b = (q[:, None] + sigma * rng.normal(size=(n, reviewers))).mean(axis=1)
        top_a = set(np.argsort(-a)[:k].tolist())
        top_b = set(np.argsort(-b)[:k].tolist())
        overlaps.append(len(top_a & top_b) / k)
    return float(np.mean(overlaps))
```
Broadcasting `q[:, None]` against an `(n, reviewers)` noise array gives every reviewer of a
paper the same true quality with independent noise. The tests check the model's three
regimes: no noise (agreement 1), overwhelming noise (agreement equal to the acceptance
rate, as for random choice), and the slow benefit of more reviewers, whose averaged noise
shrinks like $\sigma/\sqrt{r}$.
:::
:::

:::summary
- **Peer review** evaluates work through independent experts; conferences review in batches (often with **rebuttals** and **meta-reviews**), journals allow **revisions**; blinding varies (single, double, open).
- A good review has a **summary in your own words**, specific **strengths**, **weaknesses ordered by importance** with remedies, **questions**, and a reasoned **recommendation** with **confidence**. Criticise the work, never the people.
- Reviewers use scales differently: **calibrate** with per-reviewer z-scores, weight by **confidence** if useful, and **discuss** papers with wide score ranges rather than averaging them.
- Decisions near the threshold are **noisy**: a simple model with reviewer noise reproduces the low agreement seen in the 2014 two-committee experiment; better reviews reduce noise more than more arithmetic.
- **Rebuttals** answer the concern behind each comment, briefly and with evidence.
- **Ethics**: keep submissions confidential (including from unapproved AI tools), declare conflicts, and never commit **fabrication, falsification or plagiarism**; report suspected misconduct confidentially to the editor or chair.
:::
