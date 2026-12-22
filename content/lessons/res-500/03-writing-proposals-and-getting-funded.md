---
title: "Writing proposals and getting funded"
minutes: 110
objectives:
  - "Explain what a funder is buying and how the main kinds of funding differ"
  - "Write a one-page specific aims statement with a central hypothesis and testable aims"
  - "Build a multi-year budget with raises, fringe benefits and indirect costs, and justify it"
  - "Analyse panel scores with an additive reviewer-bias model and explain why funding near the payline is partly a lottery"
  - "Plan a funding strategy: which calls to apply to, how to resubmit, and when applying is worth the time"
---

A paper reports work you have done. A proposal asks someone to pay for work you have not
done yet, on the strength of a few pages, read by a tired expert who has fifteen others to
score this week, against a payline that funds perhaps one in five. It is a different genre
with different rules, and researchers who write excellent papers often write weak
proposals because they treat them as papers about the future. This lesson teaches the
genre: what a funder is actually buying, the one page that decides most proposals, the
rest of the document, the budget, how panels score (and how noisy that is), and how to
build a funding strategy that survives rejection, which is the normal outcome.

## What a funder is buying

A proposal is a **promise plus evidence that you can keep it**. The funder buys a change in
knowledge or capability that matters to its mission, delivered by people who are likely to
deliver it, for a price that looks reasonable. Every part of the proposal serves one of
those three things: *the change*, *the people*, *the price*.

Funding comes in several forms, and each rewards a different proposal:

| Kind | Typical size and length | What it rewards |
|---|---|---|
| **Personal fellowship** | your salary and some costs, 2 to 5 years | you: your trajectory, your independence, a plausible plan |
| **Project grant** | staff, equipment, travel, 2 to 5 years | a significant, well-designed project and a team that can do it |
| **Early-career award** | a project grant reserved for new investigators | promise and a coherent programme; less preliminary data expected |
| **Seed or internal grant** | small, about a year | a pilot that will produce preliminary results for a larger proposal |
| **Industry gift or contract** | varies | relevance to the company's problems; contracts also expect deliverables |
| **Compute or infrastructure allocation** | machine time, storage | a clear technical case that the resources will be used well |
| **Large collaborative grant** | many groups, 4 to 7 years | a team whose parts need each other, and a credible management plan |

Most funders publish their **review criteria**, and they are remarkably similar: the
**significance** of the problem, the **innovation** of the approach, the **soundness of the
approach** (including risks), the **investigators'** ability to deliver, and sometimes the
**environment** and **wider impact**. Read the criteria for each call before writing a
word, and make it trivially easy for a reviewer to find your answer to each: use the
criteria's own words as headings where the format allows.

:::note Think like the reviewer
Imagine one reviewer with an evening and five proposals. They will read your first page
carefully, skim the rest looking for problems and for evidence on each criterion, and then
write a summary that must justify a score to a panel of people who have *not* read your
proposal. Your job is to write that reviewer's summary for them: the significance in one
sentence, the key idea in one sentence, the evidence that it can work in one figure.
:::

## The specific aims page

In many funding systems the single most important page is a one-page summary of the
project, often called the **specific aims** page. Even where it is not required, write one
first: it forces the whole proposal into a shape you can test on colleagues, and it often
becomes the abstract, the first page and the summary a panel member reads aloud.

A strong aims page has a standard structure, which you should follow until you have a
reason not to:

1. **The hook** (2 to 3 sentences): the important problem, in terms a broad reviewer
   cares about.
2. **The gap**: what is not known or not possible today, and why that matters.
3. **The long-term goal**: your programme's vision (lesson 2).
4. **The objective of this proposal**: the part of the goal this project will achieve.
5. **The central hypothesis**: one testable statement the project rests on, and its
   **rationale** (your preliminary evidence for it).
6. **Two to four aims**, each with a one-line title, a hypothesis or question, the approach
   in one or two sentences, and the expected outcome.
7. **The payoff**: what will be possible when the project succeeds.

Aims should be **related but not dependent**: if aim 1 fails, aims 2 and 3 must still be
fundable. A chain where each aim needs the previous one to succeed is the most common
structural flaw reviewers name, and it is the merge-bias problem from lesson 2 in another
form.

:::example Rewriting a weak aims paragraph
**Problem.** A draft says:

> *Machine learning is transforming many areas of computing. In this project we will apply
> machine learning to storage systems. Aim 1: build a learned caching system. Aim 2: use it
> to build a learned compression system. Aim 3: evaluate the systems.*

Diagnose it and rewrite it.

**Plan.** Check each element of the structure: hook, gap, goal, objective, hypothesis,
aims, payoff. Check that the aims are independent and testable.

**Solution.**

1. *Hook*: generic; "transforming many areas" could open any proposal. Replace with the
   cost of the problem.
2. *Gap and hypothesis*: missing. Why have fixed heuristics survived? What will you show?
3. *Aims*: aim 2 depends on aim 1 ("use it"), and aim 3 is not an aim but a step every aim
   needs. No aim states what will be learned.

A rewrite:

> *Every storage system relies on fixed heuristics to decide what to cache and how to
> compress, and our measurements on twelve production-like workloads show these heuristics
> leave 15 to 40% of the achievable savings unrealised. Learned policies could close this
> gap, but operators do not deploy them because a learned policy can be arbitrarily worse
> than the heuristic on workloads it has not seen. **Our long-term goal** is storage systems
> that learn their workload without ever being worse than the heuristic they replace.
> **The objective here** is to establish when learned policies help and to make them safe.
> **Our central hypothesis** is that a learned policy paired with a cheap fallback, switched
> by an online estimate of its own error, captures most of the oracle gain while never
> falling more than 2% below the heuristic; preliminary results on one cache support this.*
>
> *Aim 1. Measure the gap.* Which workloads leave the most room, and can the room be
> predicted from cheap statistics? We will run oracle studies on 30 public traces.
> *Expected outcome:* an open benchmark and a predictor of the oracle gap.
>
> *Aim 2. Safe learned caching.* We will test the fallback design on admission and
> eviction. *Expected outcome:* a policy within 2% of the heuristic in the worst case.
>
> *Aim 3. Safe learned compression.* We will test the same design on per-block encoding
> choice, a setting with different costs. *Expected outcome:* evidence on whether the
> design transfers.
>
> *Payoff:* operators will be able to adopt learned policies with a guarantee, and the
> benchmark will let others test theirs.

**Check.** Each aim can succeed or fail alone: aim 1 needs no system; aims 2 and 3 each use
the design but not each other's results. The hypothesis is falsifiable (2%, "most of the
oracle gain"). The hook states a measured cost.
:::

## The rest of the proposal

The remaining sections differ by funder, but the same pieces recur.

- **Significance and background.** Not a literature review: an argument that the gap is
  real and important, citing only what that argument needs. Your literature map (lesson 1)
  lets you say confidently that nobody has done this, and why.
- **Preliminary results.** Evidence that the central hypothesis is plausible and that you
  can do the work. One clear figure from a pilot study is worth pages of promises. This is
  why seed grants and the first rungs of your ladder matter.
- **Approach**, aim by aim: the design of each study (res-401 is your toolbox), the
  analysis, the **expected outcomes**, and **potential pitfalls and alternative
  strategies**. Reviewers know research fails; a proposal that names its risks and has a
  plan B reads as competent, while one that names none reads as naive.
- **Timeline**: a chart of aims against years, consistent with your critical path and
  honest about overruns. Reviewers check that the people and months add up.
- **Wider impact**: training, open software and data, teaching, links to practice.
  Specific, costed commitments ("we will release the benchmark under an open licence and
  run a shared task in year 2") beat general statements.
- **Data management and ethics**: what data you will create, how you will store, share and
  protect it, and which approvals you need (lesson 5).
- **Team and environment**: why this team, with these skills and resources, is the right
  one. For a fellowship, this is where you show independence and a development plan.

:::tip Write for two readers at once
Proposals are read by a **specialist** who will check every technical claim and a
**generalist** panel member who must be convinced of the significance. Put the significance
and the idea in plain language on the first page, and the technical depth in the approach.
A useful test: could an intelligent colleague from a different field explain your first
page back to you?
:::

## The budget

A budget is part of the argument. It shows that you understand what the work requires,
and a reviewer will notice both padding (equipment the project does not need) and
under-costing (one student for three ambitious aims). Most budgets are built from a few
categories:

- **Personnel**: salaries for the time each person spends on the project, rising each year
  by a planned **raise**, plus **fringe benefits** (pension, insurance and other employer
  costs) as a percentage of salary. Personnel is usually the largest item by far.
- **Student costs**: stipends and, in some systems, tuition.
- **Equipment**: items above a cost threshold that last beyond the project.
- **Compute, materials and services**: cloud credits, cluster time, participant payments,
  publication charges.
- **Travel**: conferences to present results, visits to collaborators.
- **Indirect costs** (also called **overheads** or **facilities and administration
  costs**): a percentage that the host organisation charges to cover buildings, libraries,
  administration and support. It is usually applied to a **base** of direct costs that
  excludes some items, commonly equipment and tuition. The rate and the base are set by the
  host and the funder; you look them up, you do not choose them.

Each line needs a **justification**: one or two sentences linking the cost to the work
("a postdoctoral researcher at 100% for three years leads aims 2 and 3 and supervises the
student's trace collection").

:::example A three-year budget
**Problem.** Cost a three-year project with a postdoc (starting salary 62,000, fringe 28%),
a doctoral student (stipend 32,000, fringe 10%, tuition 12,000 a year), 3% annual raises,
yearly compute 15,000, travel 6,000 and publication charges 3,000, and a 25,000 storage
server in year 1. Indirect costs are 50% of direct costs excluding equipment and tuition.
All amounts are in the funder's currency.

**Plan.** Compute each year's personnel, the base for indirect costs, the indirect costs,
and the total. Keep every assumption as a named variable, so a reviewer's question ("what
if the raise is 4%?") is a one-line change.

**Solution.**

```python run
YEARS = 3
staff = {                     # role: (year-1 salary, fringe rate)
    "postdoc":          (62_000, 0.28),
    "doctoral student": (32_000, 0.10),
}
RAISE = 0.03
TUITION = 12_000              # per year, excluded from the indirect base
OTHER = {"compute": 15_000, "travel": 6_000, "publications": 3_000}
EQUIPMENT = {1: 25_000}       # year: cost, excluded from the indirect base
INDIRECT_RATE = 0.50

grand = 0
print(f"{'year':>4} {'personnel':>10} {'other':>8} {'equip':>8} {'tuition':>8} {'indirect':>9} {'total':>9}")
for y in range(1, YEARS + 1):
    personnel = sum(s * (1 + RAISE) ** (y - 1) * (1 + f) for s, f in staff.values())
    other = sum(OTHER.values())
    equip = EQUIPMENT.get(y, 0)
    base = personnel + other                  # modified direct costs
    indirect = INDIRECT_RATE * base
    total = base + equip + TUITION + indirect
    grand += total
    print(f"{y:>4} {personnel:>10,.0f} {other:>8,} {equip:>8,} {TUITION:>8,} {indirect:>9,.0f} {total:>9,.0f}")
print(f"three-year total: {grand:,.0f}")
```

1. Personnel rises from about 114,600 to 121,500 with the raises.
2. Indirect costs are about 70,000 a year, roughly 30% of the total; equipment and tuition
   attract none.
3. The total is about 700,000.

**Check.** Year 1 personnel: $62{,}000 \times 1.28 + 32{,}000 \times 1.10 = 79{,}360 +
35{,}200 = 114{,}560$, which matches. If the call has a ceiling of 600,000, the plan must
shrink: reduce scope (two aims), not quality (one underpaid student doing everything).
:::

## How proposals are judged

Proposals are usually scored by several reviewers, then discussed by a **panel** that
produces a ranked list. The funder draws a **payline** where the money runs out. The
previous module's peer review lesson showed two problems with averaging raw scores
(reviewers use the scale differently; disagreement hides behind means) and one fix:
convert each reviewer's scores to z-scores. That fix has a weakness: it assumes each
reviewer saw a *random* sample of proposals. In practice reviewers are assigned by
expertise, so a lenient reviewer might be the expert for a weaker topic, and z-scoring
would then "correct" away real differences in quality.

A better model treats every score as the sum of the proposal's quality, the reviewer's
**bias** (leniency) and noise:

$$ y_{pr} = q_p + b_r + \varepsilon_{pr}, \qquad \sum_r b_r = 0 . $$

Fitting all $q_p$ and $b_r$ at once by **least squares** uses the overlaps between
reviewers (two reviewers who scored the same proposal reveal their relative leniency),
and the constraint fixes the overall level. It works whenever the graph linking reviewers
through shared proposals is connected. Scoring conferences and panels have used variants
of this idea; it is a two-way **additive model**, the same structure as the analysis of
variance.

```python run
import numpy as np

def panel(rng, P=60, R=12, k=3, noise=0.6):
    """Simulate one panel: true quality, reviewer bias, expertise-based assignment."""
    quality = rng.normal(0, 1, P)
    topic_p = rng.integers(0, 4, P)
    quality[topic_p == 3] -= 0.8                    # topic 3 proposals are weaker on average
    bias = np.repeat([-1.0, -0.3, 0.3, 1.0], 3)     # 3 harsh, ..., 3 lenient reviewers
    topic_r = np.array([0, 1, 2, 0, 1, 2, 3, 3, 0, 3, 3, 1])   # lenient ones know topic 3
    p_idx, r_idx, y = [], [], []
    for p in range(P):
        experts = np.flatnonzero(topic_r == topic_p[p])
        chosen = list(rng.choice(experts, size=min(k, len(experts)), replace=False))
        others = np.setdiff1d(np.arange(R), chosen)
        chosen += list(rng.choice(others, size=k - len(chosen), replace=False))
        for r in chosen:
            p_idx.append(p); r_idx.append(r)
            y.append(quality[p] + bias[r] + rng.normal(0, noise))
    return quality, np.array(p_idx), np.array(r_idx), np.array(y)

def estimates(P, R, p_idx, r_idx, y):
    raw = np.array([y[p_idx == p].mean() for p in range(P)])
    z = y.copy()
    for r in range(R):
        m = r_idx == r
        z[m] = (y[m] - y[m].mean()) / y[m].std()
    zs = np.array([z[p_idx == p].mean() for p in range(P)])
    X = np.zeros((len(y) + 1, P + R))
    X[np.arange(len(y)), p_idx] = 1
    X[np.arange(len(y)), P + r_idx] = 1
    X[-1, P:] = 1                                   # the constraint: biases sum to 0
    sol, *_ = np.linalg.lstsq(X, np.r_[y, 0], rcond=None)
    return {"raw mean": raw, "z-score": zs, "least squares": sol[:P]}

rng = np.random.default_rng(11)
P, R, TOP = 60, 12, 12                              # fund the top 20%
hits = {"raw mean": [], "z-score": [], "least squares": []}
for _ in range(300):
    q, pi, ri, y = panel(rng)
    truth = set(np.argsort(-q)[:TOP])
    for name, s in estimates(P, R, pi, ri, y).items():
        hits[name].append(len(truth & set(np.argsort(-s)[:TOP])))
for name, h in hits.items():
    print(f"{name:14s} funds on average {np.mean(h):.1f} of the true top {TOP}")
```

Over 300 simulated panels, the additive model funds the most of the truly best proposals,
z-scoring is in between and raw means do worst. But notice the ceiling: even the best
method funds only about 9 of the true top 12. With three noisy reviews each, the order of
proposals near the payline is mostly noise.

:::example The lottery near the payline
**Problem.** How does the probability of being funded depend on a proposal's true rank?

**Plan.** Simulate many panels with the additive-model ranking and, for each true rank,
count how often the proposal ends up above the payline.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(5)
P, TOP, REVIEWS, NOISE, SIMS = 60, 12, 3, 0.6, 4000
funded = np.zeros(P)
for _ in range(SIMS):
    q = np.sort(rng.normal(0, 1, P))[::-1]          # index 0 is the truly best proposal
    # each proposal's estimated quality: mean of 3 reviews after perfect bias correction
    est = q + rng.normal(0, NOISE, (REVIEWS, P)).mean(axis=0)
    funded[np.argsort(-est)[:TOP]] += 1
p = funded / SIMS
for lo, hi in [(1, 4), (5, 8), (9, 12), (13, 16), (17, 20), (21, 30), (31, 60)]:
    print(f"true rank {lo:2d}-{hi:2d}: P(funded) = {p[lo - 1:hi].mean():.2f}")
```

1. The truly best handful are funded almost always.
2. Around the payline (true ranks 9 to 16), the chance falls from about 0.6 to about 0.3:
   close to a coin toss, *even with reviewer bias perfectly removed*.
3. Proposals in the bottom half are essentially never funded.

**Check.** Making the reviews more precise (smaller `NOISE`, or more reviewers) sharpens the
curve; try `REVIEWS = 10`. Two lessons for you as an applicant: first, a rejection near the
payline says little about the work, so **resubmit**; second, the only reliable way to be
funded is to be clearly above the line, which is about significance and clarity on page one,
not polish on page twelve. Studies of real panels reach the same conclusion; for example,
Nicholas Graves, Adrian Barnett and Philip Clarke, *Funding grant proposals for scientific
research: retrospective analysis of scores by members of grant review panel* (2011), found,
by resampling the panel members' scores, that the funding decisions for many proposals
near the line were uncertain.
:::

:::aside Partial lotteries
Because rankings near the payline are so noisy, some funders now run **partial lotteries**:
panels identify proposals that are clearly fundable, fund the best few outright, and
choose among the rest at random. Advocates argue this saves reviewer time and removes the
pretence of precision; critics worry about losing judgement where it does matter. The
simulation above is the core of the argument for it.
:::

## A funding strategy

Treat funding the way lesson 2 treated projects: as a pipeline with uncertain outcomes.

- **Start small.** A seed grant or a compute allocation buys the preliminary results that
  make a large proposal credible. Fellowships are the classic route to independence; most
  have eligibility windows counted from your doctorate, so note the dates early.
- **Apply steadily, not once.** Success rates of 10 to 25% mean that the probability of at
  least one success in $n$ independent attempts is $1 - (1-p)^n$: with $p = 0.2$, five
  attempts give about 67%. Resubmissions usually do better than first attempts, because the
  reviews tell you what to fix.
- **Read reviews as data.** A **summary statement** lists strengths and weaknesses. Sort the
  weaknesses into those you can fix (unclear aims, missing pilot data), those that reflect a
  misreading (rewrite so it cannot happen again) and those that are matters of taste (decide
  whether to argue or adapt). In a resubmission, an introduction that says plainly what
  changed, point by point, is usually expected and always helps.
- **Count the cost of writing.** A large proposal can take 100 to 200 hours. Applying is
  worth it when the expected value, roughly $p \times$ the value of the award to your
  programme, beats what those hours would otherwise produce; a well-targeted call with a
  25% chance usually wins, a poorly matched one with 5% usually does not. Reusing a good
  aims page across calls lowers the cost.
- **Collaborate with intent.** Large grants reward teams whose parts need each other. Join
  one where your role is clear and recognisable, and agree on roles, budget shares and
  authorship early (lesson 4).
- **Be honest.** Promise what the budget can buy, report what happened, including what
  failed, and keep to the rules on how funds may be spent. Integrity in proposals is part
  of research integrity (lesson 5).

:::warning Common mistakes
1. **A paper about the future.** Proposals need the problem, the gap, the hypothesis and
   the payoff on page one; a slow build-up loses the reviewer.
2. **Dependent aims.** If aim 2 needs aim 1 to succeed, one failure sinks the project.
   Make aims share a hypothesis, not a pipeline.
3. **No pitfalls section.** Pretending nothing can go wrong reads as inexperience; name
   the risks and the alternatives.
4. **A budget that does not match the work.** Three aims and one student, or a server the
   approach never uses, both cost credibility.
5. **Ignoring the call.** Each call has criteria, limits and a mission; a strong proposal
   aimed at the wrong call is still rejected.
6. **Reading a rejection as a verdict.** Near the payline the outcome is largely chance;
   revise and resubmit.
:::

:::quiz Quick check
- q: "A proposal's three aims are: build a dataset, train a model on it, deploy the model. What is the main structural weakness?"
  options: ["There are too few aims", "The aims form a chain, so a failure in aim 1 or 2 sinks everything after it", "Deployment is not research", "Datasets are not fundable"]
  answer: B
  solution: |
    1. Each aim needs the previous one to succeed: a dependent chain.
    2. Reviewers look for aims that are related but can succeed or fail independently, so **B**.
    3. A: three aims is a common, reasonable number. C and D are judgements about content that depend on the call; neither is the structural problem.
- q: "Direct costs are 200,000, of which 30,000 is equipment excluded from the indirect base. The indirect rate is 50%. What is the total?"
  options: ["300,000", "285,000", "215,000", "230,000"]
  answer: B
  solution: |
    1. The base is 200,000 − 30,000 = 170,000.
    2. Indirect costs are 0.5 × 170,000 = 85,000.
    3. The total is 200,000 + 85,000 = **285,000**, so **B**.
    4. A applies the rate to equipment too; C and D add the wrong amounts.
- q: "Why can per-reviewer z-scores mislead when reviewers are assigned by expertise?"
  options: ["Because z-scores need at least ten reviews per reviewer", "Because a reviewer who happens to see mostly weak proposals has a low mean, and z-scoring removes that real difference in quality", "Because z-scores change the order of a single reviewer's scores", "They cannot mislead"]
  answer: B
  solution: |
    1. Z-scoring subtracts each reviewer's mean, assuming every reviewer saw a similar mix of proposals.
    2. With expertise-based assignment, mixes differ, so part of a reviewer's mean reflects the proposals' quality, not leniency: **B**.
    3. A is not the issue; C is false (z-scoring is a monotone transform within a reviewer); D ignores the assignment problem.
- q: "Which of these statements about funding near the payline does the simulation support? Select all that apply."
  type: multi
  options: ["Removing reviewer bias perfectly makes the ranking near the payline reliable", "More reviews per proposal sharpen the boundary between funded and not funded", "A rejection just below the payline is weak evidence that the proposal is worse than funded ones", "The truly best few proposals are funded almost always"]
  answer: [B, C, D]
  solution: |
    1. The payline simulation already assumed perfect bias correction and still showed coin-toss odds near the line, so A is false.
    2. B: averaging more reviews reduces the noise in each estimate, so the curve gets steeper.
    3. C: with near-coin-toss odds, a rejection close to the line carries little information.
    4. D: the top ranks had a funding probability close to 1.
    5. So the answer is **B, C and D**.
:::

## Exercises

:::exercise [easy] Indirect costs
Write `total_cost(direct, excluded, rate)` returning the total cost: direct costs plus
`rate` times the indirect base, where the base is `direct - excluded`. Round to the nearest
whole number. Raise `ValueError` if `excluded` exceeds `direct` or `rate` is negative.

```python starter
def total_cost(direct, excluded, rate):
    # your code here
    pass
```

```python tests
assert total_cost(200_000, 30_000, 0.5) == 285_000
assert total_cost(100_000, 0, 0.0) == 100_000
assert total_cost(150_000, 150_000, 0.6) == 150_000, "everything excluded: no indirect costs"
for args in ((10, 20, 0.5), (10, 0, -0.1)):
    try:
        total_cost(*args)
        assert False, f"should raise for {args}"
    except ValueError:
        pass
```

:::solution
```python
def total_cost(direct, excluded, rate):
    if excluded > direct or rate < 0:
        raise ValueError("invalid budget")
    return round(direct + rate * (direct - excluded))
```
The rate applies to the **base**, not to the total, which is why excluded items such as
equipment cost the funder less per unit than salaries do.
:::
:::

:::exercise [easy] Sharpen an aim
Rewrite this aim so that it states a question or hypothesis, the approach in one sentence,
and an expected outcome that could fail: *"Aim 2: Investigate the performance of
distributed training on heterogeneous clusters."*

:::solution
A model answer:

*Aim 2. Does placement that accounts for device speed remove the straggler penalty in
distributed training on mixed GPU clusters?* **Hypothesis:** on clusters mixing two device
generations, a placement that gives slower devices proportionally smaller shards reduces
time per epoch by at least 25% relative to uniform sharding, with no loss of final accuracy.
**Approach:** compare uniform and speed-aware sharding on three models and two cluster mixes,
ten runs each, reporting time per epoch and final accuracy with confidence intervals.
**Expected outcome:** a placement rule and a measured bound on the straggler penalty, or
evidence that communication, not computation, dominates (if the gain is under 5%).

"Investigate the performance" commits to nothing and could never fail. The rewrite names
the setting, the quantity, the threshold and the outcome that would refute it, and even
says what a negative result would teach.
:::
:::

:::exercise [medium] Personnel over the years
Write `personnel(salary, fringe, raise_rate, years, effort=1.0)` returning a list of yearly
costs (salary times effort, rising by `raise_rate` each year after the first, plus fringe
on top), each rounded to the nearest whole number, and the rounded total as a tuple
`(yearly_list, total)`. The total is the rounded sum of the **unrounded** yearly costs.

```python starter
def personnel(salary, fringe, raise_rate, years, effort=1.0):
    # your code here
    pass
```

```python tests
assert personnel(62_000, 0.28, 0.03, 3) == ([79360, 81741, 84193], 245294)
assert personnel(50_000, 0.0, 0.0, 2, effort=0.5) == ([25000, 25000], 50000)
assert personnel(40_000, 0.25, 0.10, 1) == ([50000], 50000)
assert personnel(40_000, 0.25, 0.10, 0) == ([], 0)
```

:::hint
Year $y$ (from 1) costs `salary * effort * (1 + raise_rate) ** (y - 1) * (1 + fringe)`.
Keep the unrounded values for the total, to avoid accumulating rounding errors.
:::

:::solution
```python
def personnel(salary, fringe, raise_rate, years, effort=1.0):
    exact = [salary * effort * (1 + raise_rate) ** (y - 1) * (1 + fringe)
             for y in range(1, years + 1)]
    return [round(c) for c in exact], round(sum(exact))
```
Summing rounded values can differ from rounding the sum by a unit or two per year; budget
offices compare totals to the last unit, so decide which convention the funder uses and
apply it consistently. Effort (the fraction of time on the project) multiplies everything,
fringe included.
:::
:::

:::exercise [medium] Fund down the ranked list
A panel's ranked list arrives with each proposal's requested amount. Write
`fund(ranked, budget)` where `ranked` is a list of `(name, amount)` from best to worst. Go
down the list; fund each proposal if its full amount fits in the remaining budget,
otherwise skip it and continue. Return the list of funded names in rank order and the
money left, as a tuple.

```python starter
def fund(ranked, budget):
    # your code here
    pass
```

```python tests
r = [("A", 500), ("B", 300), ("C", 400), ("D", 100), ("E", 50)]
assert fund(r, 1000) == (["A", "B", "D", "E"], 50), "C does not fit, D and E do"
assert fund(r, 0) == ([], 0)
assert fund(r, 10_000) == (["A", "B", "C", "D", "E"], 8650)
assert fund([("X", 200)], 199) == ([], 199)
```

:::solution
```python
def fund(ranked, budget):
    funded = []
    for name, amount in ranked:
        if amount <= budget:
            funded.append(name)
            budget -= amount
    return funded, budget
```
This greedy rule is what many funders do in practice, and it has a visible side effect:
small proposals below the payline can be funded ahead of large ones above it (D and E over
C). That is one reason to ask for what the work needs rather than the maximum allowed: a
modest, well-justified budget is easier to fit under the line.
:::
:::

:::exercise [hard] Fit reviewer biases
Write `fit_additive(reviews, iters=200)` for a list of `(proposal, reviewer, score)` tuples.
Fit $y_{pr} \approx q_p + b_r$ with $\sum_r b_r = 0$ by **alternating means**: start with all
$b_r = 0$; repeat `iters` times: set each $q_p$ to the mean of $y_{pr} - b_r$ over its
reviews; set each $b_r$ to the mean of $y_{pr} - q_p$ over its reviews; subtract the mean of
the $b_r$ from every $b_r$ and add it to every $q_p$. Return `(q, b)` as two dictionaries
with values rounded to 3 places. Use only the standard library.

```python starter
def fit_additive(reviews, iters=200):
    # your code here
    pass
```

```python tests
true_q = {"P1": 3.0, "P2": 1.0, "P3": 2.0, "P4": 0.0}
true_b = {"harsh": -1.0, "fair": 0.0, "lenient": 1.0}
pairs = [("P1", "harsh"), ("P1", "fair"), ("P2", "fair"), ("P2", "lenient"),
         ("P3", "lenient"), ("P3", "harsh"), ("P4", "lenient"), ("P4", "fair")]
reviews = [(p, r, true_q[p] + true_b[r]) for p, r in pairs]
q, b = fit_additive(reviews)
assert q == true_q, q
assert b == true_b, b
q2, b2 = fit_additive([("A", "x", 5.0), ("A", "y", 7.0), ("B", "y", 4.0)])
assert b2 == {"x": -1.0, "y": 1.0} and q2 == {"A": 6.0, "B": 3.0}, (q2, b2)
```

:::hint
Keep two dictionaries of lists: the reviews of each proposal and the reviews of each
reviewer. Each half-step is then a short loop. Adding the mean of the biases to every
quality after centring the biases keeps every fitted score $q_p + b_r$ unchanged.
:::

:::solution
```python
from collections import defaultdict

def fit_additive(reviews, iters=200):
    by_p, by_r = defaultdict(list), defaultdict(list)
    for p, r, s in reviews:
        by_p[p].append((r, s))
        by_r[r].append((p, s))
    q = {p: 0.0 for p in by_p}
    b = {r: 0.0 for r in by_r}
    for _ in range(iters):
        for p, items in by_p.items():
            q[p] = sum(s - b[r] for r, s in items) / len(items)
        for r, items in by_r.items():
            b[r] = sum(s - q[p] for p, s in items) / len(items)
        shift = sum(b.values()) / len(b)
        for r in b:
            b[r] -= shift
        for p in q:
            q[p] += shift
    return ({p: round(v, 3) + 0.0 for p, v in q.items()},
            {r: round(v, 3) + 0.0 for r, v in b.items()})
```
Alternating means is **coordinate descent** on the least-squares objective: each half-step
solves exactly for one block of unknowns with the other fixed, so the error never rises,
and on a connected design it converges to the least-squares solution. With noise-free
scores it recovers the truth exactly, which is how the test checks it. The `+ 0.0` turns
any `-0.0` into `0.0` so the dictionaries compare cleanly. In the second test, reviewer y
scored A two points above reviewer x, which, with the constraint, fixes their biases at ±1.
:::
:::

:::exercise [hard] Write a specific aims page
Write a one-page specific aims statement (400 to 550 words) for a project you would
genuinely like to do, following the seven-part structure in the lesson. Then exchange it
with a colleague and ask them to answer, without looking back at it: what is the problem,
what is the central hypothesis, what are the aims, and what changes if you succeed? Revise
until their answers match yours.

:::hint
Draft the central hypothesis first, then write aims that each test a part of it and can
fail independently. Write the hook last, when you know what it must lead to.
:::

:::solution
There is no single answer; judge your draft against this checklist, which is what a
reviewer does, consciously or not.

1. **Hook**: does the first sentence state a cost or an opportunity a non-specialist would
   care about, with a number if you have one?
2. **Gap**: is it clear what is not known or not possible, and why that blocks progress?
3. **Goal and objective**: is the long-term goal broader than this project, and is the
   objective a clear part of it?
4. **Central hypothesis**: is it one sentence, falsifiable, and supported by named
   preliminary evidence?
5. **Aims**: two to four, each with a hypothesis or question, an approach in a sentence and
   an expected outcome; none depending on another's success.
6. **Payoff**: does the last paragraph say what becomes possible, for whom?
7. **The colleague test**: did your colleague's four answers match yours? If they named a
   different problem or could not state the hypothesis, the page is not done.

The worked example's rewrite above is a model of the structure. Most first drafts fail
items 4 and 5: either there is no single hypothesis, or the aims form a chain. Fixing
those two usually fixes the page.
:::
:::

:::summary
- A proposal is a **promise plus evidence you can keep it**; funders buy a change, from people likely to deliver it, at a reasonable price, judged on published **criteria**.
- The **specific aims page** decides most proposals: hook, gap, long-term goal, objective, **central hypothesis** with rationale, two to four **independent aims** with expected outcomes, and the payoff.
- The rest supports it: significance, **preliminary results**, an approach with **pitfalls and alternatives**, an honest timeline, wider impact, data management and ethics, and the team.
- A **budget** is part of the argument: personnel with raises and **fringe**, other direct costs, equipment, and **indirect costs** applied to a defined base; justify every line.
- Panels add **reviewer bias** to noise; an **additive model** fitted by least squares corrects bias better than z-scores under expertise-based assignment, but near the **payline** funding remains close to a lottery.
- Build a **strategy**: start small, apply steadily ($1-(1-p)^n$), treat reviews as data, resubmit, weigh the hours against the expected value, and collaborate with clear roles.
:::
