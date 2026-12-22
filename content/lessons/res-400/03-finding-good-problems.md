---
title: "Finding good problems"
minutes: 85
objectives:
  - "Judge a research problem by importance, feasibility, novelty, fit and testability"
  - "Place candidate problems on a feasibility–interest map and match them to your stage"
  - "Generate candidate problems from limitations, anomalies, new capabilities and transfers between fields"
  - "Stress-test an idea with the Heilmeier questions and a kill criterion"
  - "Reason about risk with a portfolio of projects, and relate problem choice to research career paths"
---

Two students start a doctorate on the same day, equally able. Three years later one has a
thesis taking shape and the other has a drawer of half-finished experiments. The difference
is rarely talent or hours. It is usually the problems they chose: one picked a problem that
mattered, could be attacked with the tools at hand, and would show within weeks whether it
was working; the other picked something vast and vague, or neat but pointless, and only
discovered it slowly. Choosing problems is the least taught and most consequential skill in
research. This lesson makes it explicit: what makes a problem good, where good problems come
from, how to test one cheaply, and how to manage the risk that most ideas fail.

## What makes a problem good

A **research problem** is a question whose answer is not known, that you could answer with
work, and whose answer would change what someone believes or does. Five properties matter:

| Property | The question to ask |
|---|---|
| **Importance** | If it works, who cares, and how much would change? |
| **Feasibility** | Can *you*, with your skills, data, compute and time, make real progress? |
| **Novelty** | Has it been done? (The previous lesson's search answers this.) |
| **Fit** | Does it use your particular strengths, and does it lead somewhere you want to go? |
| **Testability** | How will you know, quickly, whether it is working? |

Richard Hamming, in his 1986 talk *You and Your Research*, describes asking colleagues what
the important problems of their field were, and then why they were not working on them.
His point was not that everyone should chase the biggest problems. A problem is important,
he argued, only when there is also a **reasonable attack**: a plausible way in. Time travel
is important and has no attack; that makes it a poor research problem today. Most good
problems sit where importance meets a newly possible attack.

**Testability** is the property beginners forget. A problem where you will not know for a
year whether your approach works is dangerous, because you cannot correct course. Good
problems come with an early experiment that would tell you something: the **minimal
experiment**.

## The feasibility–interest map

Uri Alon's essay *How to Choose a Good Scientific Problem* (2009) draws problems on two
axes: **feasibility** (how likely and how quickly you will succeed) and **interest** (how
much the answer would advance knowledge). The map has four regions:

```text
 interest
   high |  long-term: hard and     |  ideal: interesting and
        |  important; for when you |  doable (rare; check it
        |  have a track record     |  has not been done!)
        |--------------------------+--------------------------
   low  |  avoid: hard and         |  first project: easy,
        |  unimportant             |  modest; builds skills
        +-----------------------------------------------------
                 low                         high   feasibility
```

Alon's advice is that the right region depends on your stage. A new student's first project
should be **highly feasible**, even if its interest is modest: it teaches the tools, builds
confidence and produces a first result. Long-term, high-interest problems come later, when
you can afford a long period without results. He also warns that research rarely goes
straight from question A to answer B. You usually wander into a confusing middle he calls
**the cloud**, where nothing works, and sometimes come out at a different and better
question C. Knowing that the cloud is normal makes it easier to stay in it long enough.

```python run
import matplotlib.pyplot as plt

candidates = {   # (feasibility, interest), your own honest estimates from 0 to 1
    "faster JSON parser":        (0.9, 0.3),
    "learned cache admission":   (0.7, 0.7),
    "provably optimal caching":  (0.2, 0.9),
    "rename variables with AI":  (0.8, 0.2),
    "new consensus protocol":    (0.3, 0.6),
    "port tool to new language": (0.4, 0.1),
}

def region(f, i):
    if f >= 0.5 and i >= 0.5: return "ideal"
    if f >= 0.5:              return "first project"
    if i >= 0.5:              return "long-term"
    return "avoid"

fig, ax = plt.subplots(figsize=(6, 5))
for name, (f, i) in candidates.items():
    ax.scatter(f, i, s=60)
    ax.annotate(name, (f, i), textcoords="offset points", xytext=(5, 5), fontsize=9)
    print(f"{name:27s} feasibility {f:.1f}  interest {i:.1f}  -> {region(f, i)}")
ax.axhline(0.5, color="grey", lw=1); ax.axvline(0.5, color="grey", lw=1)
ax.set_xlim(0, 1.05); ax.set_ylim(0, 1.05)
ax.set_xlabel("feasibility"); ax.set_ylabel("interest")
ax.set_title("Candidate problems on the feasibility–interest map")
plt.show()
```

The numbers are guesses, and that is fine. Writing them down forces you to compare
candidates honestly, and to notice when a favourite idea is actually in the "avoid" corner.

## Where good problems come from

Good problems rarely arrive as flashes of inspiration. They come from habits:

1. **Limitations and future work.** Papers state their own weaknesses near the end. A
   limitation that recurs across several papers is a gap the field has noticed but not
   closed.
2. **Anomalies.** A result that does not fit (a benchmark where the new method is slower,
   a measurement that contradicts a model) often hides a deeper problem. Keep a list of
   things that surprised you.
3. **New capabilities.** A new kind of hardware, dataset, scale or technique makes old,
   once-infeasible problems feasible. Ask: what did people give up on ten years ago that
   is now within reach?
4. **Transfers between fields.** Ideas move: compiler techniques into databases, control
   theory into congestion control, statistics into program analysis. Knowing two fields
   well is a reliable source of problems neither field has seen.
5. **Questioning an assumption.** Find a sentence that every paper in an area takes for
   granted ("the workload is read-mostly", "the network is reliable") and ask what happens
   when it is false.
6. **Practitioners' pain.** Problems that cost real people time or money are important by
   definition; talk to them.
7. **Failed reproductions.** If a published result does not reproduce, explaining why is
   often a paper in itself (the next module, res-401, is about this).

The first source can be partly automated. This code scans the conclusions of a few
(fictional) papers for sentences about limitations and future work, then counts which
topics recur:

```python run
import re
from collections import Counter

conclusions = {
    "Brook 2019": "Our model must be retrained offline each week. Future work could "
                  "explore online training. Results hold on one CDN trace.",
    "Cole 2020":  "Inference latency limits deployment on edge servers. A limitation is "
                  "that training is offline and costly.",
    "Eyre 2022":  "We observed accuracy drift within days. Future work should handle drift "
                  "without offline retraining.",
    "Fox 2023":   "Our bandit adapts online. A limitation is that we used synthetic traces only.",
}
cue = re.compile(r"\b(limitation|future work|must be|limits|only)\b", re.I)
topics = ["offline", "online", "drift", "latency", "synthetic", "one cdn trace"]

hits = Counter()
for paper, text in conclusions.items():
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if cue.search(sentence):
            found = [t for t in topics if t in sentence.lower()]
            hits.update(found)
            print(f"{paper}: {sentence}  {found}")
print()
print("recurring:", hits.most_common(3))
```

"Offline" training recurs as a limitation in three of four papers, while the one online
method lacks real traces. That is the same gap the previous lesson found with a synthesis
matrix, reached from a different direction, which is reassuring.

## Testing a problem before you commit

Before investing months, put the idea through two cheap tests.

**The Heilmeier questions.** George Heilmeier, who directed a large research funding
programme in the 1970s, required every proposal to answer a short list of questions, now
called the **Heilmeier Catechism**:

1. What are you trying to do? Say it with absolutely no jargon.
2. How is it done today, and what are the limits of current practice?
3. What is new in your approach, and why do you think it will succeed?
4. Who cares? If you succeed, what difference will it make?
5. What are the risks?
6. How much will it cost? How long will it take?
7. What are the mid-term and final "exams" to check for success?

Question 1 is the hardest and the most useful: if you cannot state the problem without
jargon, you probably do not yet know what it is. Question 7 is testability again.

**The kill criterion.** Design the smallest experiment that could show the idea is wrong,
and decide in advance what result would make you stop. For example: "If an oracle
admission policy, which knows the future, reduces origin traffic by less than 5% on our
traces, then no learned policy can do much better, and we drop the project." An **oracle**
or **upper-bound** experiment like this is one of the best early tests, because it measures
the room for improvement before you build anything.

:::example Scoring candidates with a weighted matrix
**Problem.** You have three candidate problems for your next project and keep changing your
mind. Make the comparison explicit.

**Plan.** Score each candidate from 1 to 5 on the five properties, choose weights that
reflect your situation (early in a PhD, feasibility and testability weigh more), and compute
a weighted score. Then look at *why* the winner wins.

**Solution.**

```python run
import pandas as pd

scores = pd.DataFrame({
    "importance":  [4, 5, 2],
    "feasibility": [4, 2, 5],
    "novelty":     [3, 4, 2],
    "fit":         [4, 3, 3],
    "testability": [5, 2, 5],
}, index=["online learned admission", "provably optimal caching", "faster JSON parser"])

weights = pd.Series({"importance": 0.25, "feasibility": 0.25, "novelty": 0.15,
                     "fit": 0.15, "testability": 0.20})

total = (scores * weights).sum(axis=1).sort_values(ascending=False)
print(total.round(2))
print()
print("weakest property of each:")
print(scores.idxmin(axis=1))
```

1. Online learned admission scores highest (4.05), although it is the outright best on
   only one property (fit): it wins because it has no serious weakness. Its lowest score is
   novelty, so the literature search deserves extra care.
2. The JSON parser comes second (3.5): very feasible and testable, but low on importance
   and novelty.
3. Provably optimal caching is the most important but comes last (3.2), dragged down by
   feasibility and testability, which early in a PhD is a real risk.

**Check.** Change the weights to those of an established researcher (importance 0.4,
feasibility 0.1) and rerun: the ranking may change, and that is the point. The matrix does
not decide for you; it shows which assumption your decision rests on.
:::

## Risk and portfolios

Most research ideas fail, and that is not a problem as long as you plan for it. Treat your
projects as a **portfolio**: if project $i$ succeeds independently with probability $p_i$,
then

$$ P(\text{at least one success}) = 1 - \prod_i (1 - p_i), \qquad
   \mathbb{E}[\text{payoff}] = \sum_i p_i \, v_i , $$

where $v_i$ is the value of project $i$ if it succeeds (in made-up units, say "papers").
A single long shot has a high chance of producing nothing; a mix of safe and risky projects
keeps the expected value while making a total wipe-out unlikely.

:::example A three-year portfolio
**Problem.** You have 36 months. Four possible projects (with your honest estimates):

| Project | $p$ success | value if it works | months |
|---|---|---|---|
| safe A | 0.8 | 1 | 8 |
| safe B | 0.7 | 1 | 8 |
| medium | 0.4 | 3 | 14 |
| moonshot | 0.1 | 10 | 24 |

Compare three plans that fit in 36 months.

**Plan.** For each plan compute the expected value and the chance of at least one success,
then simulate many three-year periods to see the whole distribution of outcomes.

**Solution.**

```python run
import numpy as np

projects = {"safe A": (0.8, 1, 8), "safe B": (0.7, 1, 8),
            "medium": (0.4, 3, 14), "moonshot": (0.1, 10, 24)}
plans = {"all-in moonshot": ["moonshot"],
         "safe + medium":   ["safe A", "safe B", "medium"],
         "safe + moonshot": ["safe A", "moonshot"]}

rng = np.random.default_rng(0)
for name, plan in plans.items():
    p = np.array([projects[x][0] for x in plan])
    v = np.array([projects[x][1] for x in plan])
    months = sum(projects[x][2] for x in plan)
    ev = (p * v).sum()
    p_any = 1 - np.prod(1 - p)
    outcomes = ((rng.random((100_000, len(plan))) < p) * v).sum(axis=1)
    print(f"{name:16s} {months:2d} months  E[value]={ev:.2f}  "
          f"P(something works)={p_any:.2f}  P(nothing)={np.mean(outcomes == 0):.2f}")
```

1. All-in on the moonshot: expected value 1.0, but a 90% chance of three years with nothing.
2. Safe projects plus a medium one: expected value 2.7, and only about a 4% chance of
   nothing.
3. One safe project plus the moonshot: expected value 1.8, and about an 18% chance of
   nothing, but a 1-in-10 chance of a big result.

**Check.** The formulas and the simulation agree (the simulated "nothing" rate matches
$\prod(1-p_i)$). The best plan depends on what you need: a doctorate needs something to
show, so plan 2 or 3; an established researcher with a secure position can afford more
moonshots. Remember the estimates are guesses; the value of the exercise is the comparison,
not the decimals.
:::

:::aside Independence is an assumption
The formula $1-\prod(1-p_i)$ assumes the projects fail independently. If all your projects
depend on the same dataset, tool or idea, one failure takes them all down together, and the
real chance of nothing is much higher. Diversify the *assumptions* your projects rest on,
not just their titles.
:::

## Problems and research careers

The problems that are right for you depend on where you work and what that setting rewards.
A brief map of the main paths in computer science research:

| Path | Typical problems | What counts as success | Notes |
|---|---|---|---|
| **Doctoral student** | one coherent line of 3 to 5 related papers | a thesis and the skills to do research alone | choose feasible first projects; an adviser's area shapes yours |
| **Postdoctoral researcher** | building your own agenda next to a group's | papers that show independence | short contracts, usually 1 to 3 years; a bridge, not a destination |
| **Faculty member** | long-horizon problems pursued through students | papers, funding, students who succeed, teaching | you choose problems that can sustain several theses |
| **Industry research lab** | problems tied to products, scale or data you cannot get elsewhere | impact on products, papers, patents | access to scale; publication policies vary between labs |
| **Research engineer / applied scientist** | making research work in real systems | working systems and measurable improvements | rewards engineering depth; often the route by which research reaches users |
| **Start-up** | turning one research result into a product | customers and revenue | narrows to one problem, chosen for market not for novelty |
| **Government, standards and policy roles** | evaluation, standards, security, public-interest questions | trusted advice and standards that are adopted | values rigour and neutrality over novelty |

None of these is the "real" research career. They differ in time horizon (a faculty
member can spend five years on a problem; a product team often cannot), in what is
valued (novelty, impact, reliability) and in who chooses the problem. When you pick a
problem, ask which of these settings it would thrive in, and whether that is a setting you
want to be in.

:::warning Common mistakes
1. **Starting with a solution.** "I want to apply deep learning to X" is a method looking
   for a problem. Start from the question; pick the method that answers it.
2. **A problem too big to test.** If the first informative result is a year away, cut the
   problem down until something can be learned in weeks.
3. **Skipping the novelty search.** Months spent rediscovering a known result is the most
   painful failure in research. Search systematically before you commit.
4. **Ignoring the upper bound.** Build the oracle experiment first: if even perfect
   knowledge gains little, no clever method will gain much.
5. **All eggs in one basket.** A single high-risk project, especially early, often ends with
   nothing to show. Keep a portfolio with at least one feasible project.
6. **Mistaking the cloud for failure.** A confusing middle period is normal. Decide in
   advance (with a kill criterion) when you would really stop, and otherwise keep going.
:::

:::quiz Quick check
- q: "According to Uri Alon's advice, which kind of problem suits a new student's first project best?"
  options: ["Hard and very interesting", "Easy and of modest interest", "Hard and of modest interest", "Any problem, as long as it is novel"]
  answer: B
  solution: |
    1. Alon argues that a first project should be highly feasible, so that the student learns the tools and gets a first result.
    2. That is the easy, modest-interest region: **B**.
    3. A suits someone with a track record who can survive a long time without results; C is the region to avoid; D ignores feasibility, which is the main risk early on.
- q: "Three independent projects each succeed with probability 0.5. What is the chance that at least one succeeds?"
  options: ["0.5", "0.875", "1.5", "0.125"]
  answer: B
  solution: |
    1. The chance that all three fail is 0.5 × 0.5 × 0.5 = 0.125.
    2. So the chance of at least one success is 1 − 0.125 = **0.875**.
    3. A ignores the extra projects; C adds probabilities, which cannot exceed 1; D is the chance that all fail.
- q: "Which of these are questions from the Heilmeier Catechism? Select all that apply."
  type: multi
  options: ["What are you trying to do, with no jargon?", "How many citations will the paper get?", "Who cares, and what difference will it make?", "What are the mid-term and final exams to check for success?"]
  answer: [A, C, D]
  solution: |
    1. The catechism asks what you are trying to do without jargon (A), who cares and what difference it makes (C), and what the mid-term and final exams are (D), among others.
    2. B is not on the list: it asks about attention, not about whether the work succeeds or matters.
- q: "What is the main purpose of an oracle (upper-bound) experiment early in a project?"
  options: ["To produce the main result of the paper", "To measure how much room for improvement exists before building a method", "To compare against prior work", "To tune hyperparameters"]
  answer: B
  solution: |
    1. An oracle uses information no real method could have (for example, the future requests).
    2. Its result bounds what any real method can achieve, so it shows whether the problem has enough room for improvement: **B**.
    3. It is a test of the problem, not a result (A), not a baseline comparison (C) and not tuning (D).
:::

## Exercises

:::exercise [easy] Which region?
Write `region(f, i)` returning `"ideal"`, `"first project"`, `"long-term"` or `"avoid"` as
in the lesson, where a value of 0.5 or more counts as high.

```python starter
def region(f, i):
    # your code here
    pass
```

```python tests
assert region(0.9, 0.9) == "ideal"
assert region(0.9, 0.1) == "first project"
assert region(0.1, 0.9) == "long-term"
assert region(0.1, 0.1) == "avoid"
assert region(0.5, 0.5) == "ideal", "0.5 counts as high"
assert region(0.49, 0.5) == "long-term"
```

:::solution
```python
def region(f, i):
    if f >= 0.5 and i >= 0.5:
        return "ideal"
    if f >= 0.5:
        return "first project"
    if i >= 0.5:
        return "long-term"
    return "avoid"
```
Testing the "both high" case first means each later test only has to check one axis.
The boundary tests (0.5 and 0.49) pin down whether "high" includes the threshold; always
test boundaries in code that classifies.
:::
:::

:::exercise [easy] Answer the Heilmeier questions
Choose this (fictional) idea: *"Use the history of a student's mistakes in an online
programming course to choose the next exercise automatically."* Answer the seven Heilmeier
questions in one or two sentences each. Make question 1 jargon-free and question 7
concrete.

:::solution
A model answer:

1. **What are you trying to do?** Pick the next practice exercise for each learner, based on
   the mistakes they have made so far, so they spend time on what they have not mastered.
2. **How is it done today?** Most courses give everyone the same fixed sequence; some
   adaptive systems use only right/wrong scores, ignoring *what kind* of mistake was made.
3. **What is new, and why will it work?** Classifying mistakes (off-by-one, wrong loop
   condition, type confusion) gives a richer signal than scores; similar signals have
   helped in intelligent tutoring research on other subjects.
4. **Who cares?** Learners (less time wasted), teachers (fewer students stuck), and course
   designers (data on which concepts are hard).
5. **Risks.** Mistake classification may be inaccurate; learners may game the system; gains
   may be too small to measure in one term.
6. **Cost and time.** About six months: two for the mistake classifier on existing course
   logs, one to build the selector, three for a study over one course run.
7. **Mid-term and final exams.** Mid-term: the classifier agrees with human labels on at
   least 80% of 500 sampled mistakes. Final: in a randomised comparison, learners using the
   selector reach the same post-test score with at least 20% fewer exercises.

Notice how question 7 turns a vague hope into two numbers that could fail. That is what
makes the project testable.
:::
:::

:::exercise [medium] Portfolio arithmetic
Write `portfolio(ps, values)` returning a tuple `(expected_value, p_any)`: the expected
total value and the probability that at least one project succeeds, assuming independence.

```python starter
def portfolio(ps, values):
    # your code here
    pass
```

```python tests
ev, pa = portfolio([0.8, 0.7, 0.4], [1, 1, 3])
assert abs(ev - 2.7) < 1e-9
assert abs(pa - 0.964) < 1e-9, f"1 - 0.2*0.3*0.6 = 0.964, got {pa}"
ev, pa = portfolio([0.1], [10])
assert abs(ev - 1.0) < 1e-9 and abs(pa - 0.1) < 1e-9
assert portfolio([], []) == (0, 0), "no projects: nothing expected, no chance of success"
```

:::solution
```python
def portfolio(ps, values):
    ev = sum(p * v for p, v in zip(ps, values))
    p_none = 1
    for p in ps:
        p_none *= (1 - p)
    return ev, 1 - p_none
```
Expected values add up whether or not the projects are independent (linearity of
expectation). The probability of "at least one" does **not**: the product of failure
probabilities is only valid for independent projects, which is the assumption to question.
:::
:::

:::exercise [medium] Rank problems by weighted score
Write `rank_problems(scores, weights)` where `scores` maps a problem name to a dictionary of
criterion → score, and `weights` maps criterion → weight (not necessarily summing to 1).
Normalise the weights to sum to 1, compute each problem's weighted score, and return a list
of `(name, score)` tuples, highest first, ties broken by name. Scores should be rounded to
3 decimal places.

```python starter
def rank_problems(scores, weights):
    # your code here
    pass
```

```python tests
s = {"A": {"imp": 4, "feas": 2}, "B": {"imp": 2, "feas": 5}, "C": {"imp": 3, "feas": 3}}
assert rank_problems(s, {"imp": 1, "feas": 1}) == [("B", 3.5), ("A", 3.0), ("C", 3.0)]
assert rank_problems(s, {"imp": 3, "feas": 1}) == [("A", 3.5), ("C", 3.0), ("B", 2.75)]
assert rank_problems(s, {"imp": 2, "feas": 2}) == rank_problems(s, {"imp": 1, "feas": 1}), "only the ratio of weights matters"
```

:::hint
Divide each weight by `sum(weights.values())`. Sort with `key=lambda t: (-t[1], t[0])`.
:::

:::solution
```python
def rank_problems(scores, weights):
    total = sum(weights.values())
    w = {c: x / total for c, x in weights.items()}
    ranked = [(name, round(sum(w[c] * crit[c] for c in w), 3))
              for name, crit in scores.items()]
    return sorted(ranked, key=lambda t: (-t[1], t[0]))
```
Normalising the weights makes scores comparable on the original 1 to 5 scale, and makes
the ranking depend only on the *ratio* of weights, as the third test checks. Rounding
before sorting stops tiny floating-point differences from breaking ties unpredictably.
:::
:::

:::exercise [hard] The best portfolio within a time budget
Write `best_portfolio(projects, months, min_p)` where `projects` maps a name to
`(p, value, months)`. Choose a set of **distinct** projects whose total months is at most
`months` and whose chance of at least one success is at least `min_p`, maximising expected
value. Return a sorted list of names. Ties in expected value go to the plan with fewer
total months, then to the alphabetically smaller sorted list. If no set qualifies (not even
the empty set, which has chance 0), return `None`.

```python starter
def best_portfolio(projects, months, min_p):
    # your code here
    pass
```

```python tests
P = {"safe A": (0.8, 1, 8), "safe B": (0.7, 1, 8),
     "medium": (0.4, 3, 14), "moonshot": (0.1, 10, 24)}
assert best_portfolio(P, 36, 0.0) == ["medium", "safe A", "safe B"], "highest expected value that fits in 36 months"
assert best_portfolio(P, 24, 0.0) == ["medium", "safe A"], "2.0 beats the moonshot alone (1.0) and both safe projects (1.5)"
assert best_portfolio(P, 24, 0.95) is None, "no set of at most 24 months reaches 95%"
assert best_portfolio(P, 16, 0.9) == ["safe A", "safe B"]
assert best_portfolio({"x": (0.5, 2, 5), "y": (0.5, 2, 3)}, 6, 0.0) == ["y"], "equal value: fewer months wins"
```

:::hint
With a handful of projects you can try every subset: `itertools.combinations` for each size
from 0 to n. For each subset check the two constraints, then compare candidates with a key
such as `(-expected_value, total_months, sorted_names)`, keeping the smallest. Round the
expected value (say to 9 places) so floating-point noise does not break ties.
:::

:::solution
```python
from itertools import combinations

def best_portfolio(projects, months, min_p):
    names = sorted(projects)
    best = None
    for k in range(len(names) + 1):
        for combo in combinations(names, k):
            m = sum(projects[n][2] for n in combo)
            if m > months:
                continue
            p_none = 1.0
            for n in combo:
                p_none *= 1 - projects[n][0]
            if 1 - p_none < min_p:
                continue
            ev = round(sum(projects[n][0] * projects[n][1] for n in combo), 9)
            key = (-ev, m, list(combo))
            if best is None or key < best:
                best = key
    return None if best is None else best[2]
```
This is a **knapsack problem** with an extra constraint, solved by brute force: $2^n$
subsets, fine for the handful of projects anyone actually juggles. Building every
combination from the sorted names means each `combo` is already sorted, so the third part
of the key is the alphabetical tie-break. The $p=0.95$ test shows the constraint biting: in
24 months the best you can do is $1-0.2\cdot0.3 = 0.94$ with both safe projects.
:::
:::

:::exercise [hard] From an interest to research questions
You are interested in "making code review faster". That is a topic, not a problem. Turn it
into three concrete research questions of different kinds (for example one measurement
question, one design question, one evaluation question). For each, give: the question in
one sentence, the minimal experiment, a kill criterion, and where it sits on the
feasibility–interest map. Finish by saying which you would start with, and why.

:::hint
A good research question names a population, a quantity and a comparison. "Can AI help
code review?" does not; "Does X reduce Y for Z compared with W?" does.
:::

:::solution
A model answer.

1. **Measurement.** *Where does the time go between opening a code review and merging it,
   in large open-source projects?*
   Minimal experiment: mine timestamps from the review history of 20 projects and split the
   time into waiting-for-reviewer, reviewing and waiting-for-author.
   Kill criterion: if the data do not record enough events to separate these phases for at
   least half of the reviews, stop and choose another data source.
   Map: high feasibility, moderate interest: a good first project.
2. **Design.** *Does ordering the changed files by an estimate of their risk, instead of
   alphabetically, let reviewers find seeded defects sooner?*
   Minimal experiment: a lab study with 12 developers reviewing 4 changes with seeded
   defects, in both orders.
   Kill criterion: if a perfect (oracle) ordering, which puts the defective file first, does
   not cut the time to find defects by at least 20%, no estimate will; drop it.
   Map: medium feasibility, medium to high interest.
3. **Evaluation.** *Do automatically generated review comments change the number of defects
   that reach production in a team's codebase over six months?*
   Minimal experiment: a field deployment in one team, comparing the defect rate with the
   previous six months and with a similar team without the tool.
   Kill criterion: if fewer than 20% of generated comments are acted on in the first month,
   the tool is not being used, and the outcome cannot be attributed to it.
   Map: low feasibility (access, time, confounders), high interest: a long-term project.

**Start with 1.** It is feasible within weeks, needs no tool, and its answer tells you
whether questions 2 and 3 target the right phase: if most time is spent *waiting* rather
than *reviewing*, faster reviewing barely matters, and the real problem is scheduling.
Measurement first is often the right order, because it can redirect everything after it.
:::
:::

:::summary
- A good problem is **important**, **feasible** for you, **novel**, a good **fit**, and **testable** soon; importance needs a "reasonable attack" (Hamming).
- The **feasibility–interest map** (Alon) matches problems to your stage: feasible first projects early, long-term problems later; expect a confusing "cloud" in the middle.
- Problems come from **limitations**, **anomalies**, **new capabilities**, **transfers between fields**, **questioned assumptions**, practitioners' pain and failed reproductions.
- Test ideas cheaply: the **Heilmeier questions**, a **minimal experiment**, an **oracle upper bound** and a **kill criterion** decided in advance.
- Manage risk as a **portfolio**: $P(\ge1) = 1-\prod(1-p_i)$ for independent projects; diversify the assumptions your projects rest on.
- Research careers (doctorate, postdoc, faculty, industry lab, research engineering, start-up, government and standards) reward different problems; choose ones that fit where you are and where you want to go.
:::
