---
title: "Ethics, integrity and open science"
minutes: 110
objectives:
  - "Distinguish misconduct from questionable research practices, and show by simulation how flexible analysis manufactures false positives"
  - "Apply the principles of research with people and their data, and test a dataset for k-anonymity"
  - "Handle dual-use and security research with coordinated disclosure"
  - "Practise open science: pre-registration, open data and code with licences, preprints, and honest reporting of computational cost"
  - "Deal with authorship, conflicts of interest, AI tools and errors in the published record, including your own"
---

In 2011 three psychologists, Joseph Simmons, Leif Nelson and Uri Simonsohn, published a
paper showing that listening to a particular song made people *younger*. Not feel younger:
be younger, by their reported age. The data were real and every statistical test was done
correctly. The trick was ordinary flexibility: they collected several measures, peeked at
the results as they went, and chose which analyses to report. Their paper, *False-Positive
Psychology: Undisclosed Flexibility in Data Collection and Analysis Allows Presenting
Anything as Significant*, showed that combining a few such choices, each defensible on its
own, could push the false-positive rate from 5% to over 60%. Nobody in the paper lied, yet
its headline result was false. This lesson is about that gap between not lying and being
trustworthy: research integrity, the ethics of research with people and their data,
security and dual use, the practices of open science, and what to do when the record is
wrong.

## Integrity: misconduct and the grey zone

**Research misconduct** is usually defined narrowly as **fabrication** (making up data or
results), **falsification** (manipulating materials, processes or data so the record
misrepresents the research) and **plagiarism** (presenting others' work or words as your
own), often abbreviated **FFP**. These are rare, serious and career-ending, and you already
know not to do them.

The damage done by the **grey zone** is far larger, because it is common. **Questionable
research practices** (QRPs) include:

- running many analyses and reporting the one that "worked" (**p-hacking**);
- collecting data until the result is significant, then stopping (**optional stopping**);
- measuring several outcomes and reporting only the favourable ones;
- **HARKing** (Hypothesising After the Results are Known): presenting a hypothesis
  invented after seeing the data as if it had been predicted (Norbert Kerr named it in
  *HARKing: Hypothesizing After the Results are Known*, 1998);
- dropping inconvenient data points, baselines or datasets without saying so;
- in computing: tuning your method longer than the baseline, choosing benchmarks after
  seeing which ones your method wins, reporting the best of many seeds.

A survey of over 2,000 psychologists by Leslie John, George Loewenstein and Drazen Prelec,
*Measuring the Prevalence of Questionable Research Practices With Incentives for Truth
Telling* (2012), found that many admitted to at least one such practice. Computer science
has no reason to think itself immune; res-401's lessons on baselines, test-set reuse and
the optimism of choosing the best run are about exactly these traps.

The statisticians Andrew Gelman and Eric Loken gave the most useful description of why
honest people fall into them: the **garden of forking paths** (*The garden of forking
paths: Why multiple comparisons can be a problem, even when there is no "fishing
expedition" or "p-hacking"*, 2013). Each analysis decision (which outcome, which subset,
when to stop, how to treat outliers) seems reasonable in context, and you only ever walk
one path. But the path you walked depended on the data, so your result has the
false-positive rate of all the paths you *could* have walked.

## How flexibility manufactures results

Simulation makes the danger concrete. Below, there is **no true effect**: both groups are
drawn from the same distribution. An honest analyst runs one pre-planned test on one
outcome with 20 participants per group. A flexible analyst measures three correlated
outcomes, checks after 20, 30, 40 and 50 participants per group, and stops as soon as any
outcome reaches $p < 0.05$.

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(4)
S = 4000                                    # simulated studies

def t_pvalues(x, y):
    """Two-sample t-test (pooled variance) along the last axis, vectorised."""
    n1, n2 = x.shape[-1], y.shape[-1]
    sp = ((n1 - 1) * x.var(-1, ddof=1) + (n2 - 1) * y.var(-1, ddof=1)) / (n1 + n2 - 2)
    t = (x.mean(-1) - y.mean(-1)) / np.sqrt(sp * (1 / n1 + 1 / n2))
    return 2 * stats.t.sf(np.abs(t), n1 + n2 - 2)

def outcomes(n):
    """Three outcomes per participant, correlated 0.5, with no group difference at all."""
    shared = rng.normal(size=(S, 1, n))
    return np.sqrt(0.5) * shared + np.sqrt(0.5) * rng.normal(size=(S, 3, n))

a, b = outcomes(50), outcomes(50)

honest = t_pvalues(a[:, 0, :20], b[:, 0, :20]) < 0.05
three_outcomes = (t_pvalues(a[:, :, :20], b[:, :, :20]) < 0.05).any(axis=1)
peeking = np.zeros(S, bool)
both = np.zeros(S, bool)
for n in [20, 30, 40, 50]:
    peeking |= t_pvalues(a[:, 0, :n], b[:, 0, :n]) < 0.05
    both |= (t_pvalues(a[:, :, :n], b[:, :, :n]) < 0.05).any(axis=1)

print(f"one planned test:              false-positive rate {honest.mean():.3f}")
print(f"pick the best of 3 outcomes:   false-positive rate {three_outcomes.mean():.3f}")
print(f"peek at 20, 30, 40, 50:        false-positive rate {peeking.mean():.3f}")
print(f"both kinds of flexibility:     false-positive rate {both.mean():.3f}")
```

The honest analysis is wrong about 5% of the time, as promised. Each kind of flexibility
roughly doubles that, and together they reach about one in four, five times the nominal
rate, from two choices that each sound innocent. Add a choice about outliers and a
covariate, and you reach the 60% that Simmons and colleagues reported.

:::example Spotting the forking paths in a systems paper
**Problem.** A draft reports: *"Our scheduler reduces tail latency by 18% (p = 0.03)."* The
lab notebook shows: three workloads were tried and the paper reports the one with the
largest gain; runs continued until the difference became significant; two runs with
"network hiccups" were removed; the 99th percentile was reported after the 99.9th showed
no difference. What should the paper say?

**Plan.** List each fork, decide which can be repaired by more honest reporting, and which
need new, pre-planned data.

**Solution.**

1. *Workload choice*: report all three workloads, with the gain and interval for each.
2. *Optional stopping*: the p-value is no longer valid. Either re-run with a sample size
   fixed in advance (res-401, power analysis), or use a sequential method designed for
   repeated looks.
3. *Removed runs*: report the rule for exclusion, and show the result with and without the
   two runs. If no rule existed before the data, say so.
4. *Metric choice*: report both percentiles; say that the 99.9th showed no difference.
5. Then pre-register the new run: workloads, metric, sample size, exclusion rule and the
   analysis, before collecting the data.

**Check.** After repair, the paper may show a smaller or no effect on two workloads and an
uncertain one on the third. That is a less exciting paper and a true one; and if the gain
survives a pre-registered test, it is now believable, which is worth more than the
original 18%.
:::

The cures are procedural, not moral: decide in advance (**pre-registration**), report
everything you tried (including what failed), separate **confirmatory** analyses (planned)
from **exploratory** ones (found along the way, clearly labelled, to be tested later), and
correct for multiple comparisons when you test many things (res-401).

## Research with people and their data

When research involves people, as participants, as users, or as the subjects of data, it
takes on obligations to them. The principles were set out in the *Belmont Report* (1979)
for research with human subjects, and adapted for computing in *The Menlo Report: Ethical
Principles Guiding Information and Communication Technology Research* (2012):

| Principle | Meaning | In practice |
|---|---|---|
| **Respect for persons** | people decide for themselves | **informed consent**: they know what you do and can refuse or withdraw |
| **Beneficence** | maximise benefits, minimise harms | assess risks (to participants and to others), minimise data collected |
| **Justice** | fair distribution of burdens and benefits | do not recruit only the convenient or vulnerable; share benefits |
| **Respect for law and public interest** (Menlo) | lawful, transparent, accountable | comply with terms and laws; be open about methods |

Most research organisations require **ethics review** by an independent committee before
you begin research with human participants or identifiable data. User studies, surveys,
interviews, field deployments, A/B tests on real users, and analyses of scraped social-media
data usually count. Apply early: review can take weeks, and changes to the protocol need
fresh approval.

Data about people need special care because **anonymisation is much harder than it
looks**. Removing names is not enough: combinations of ordinary attributes (age, postcode,
gender) can single people out. Latanya Sweeney estimated in *Simple Demographics Often
Identify People Uniquely* (2000) that a large majority of the United States population
was uniquely identified by postcode, gender and date of birth, and Arvind Narayanan and
Vitaly Shmatikov's *Robust De-anonymization of Large Sparse Datasets* (2008) re-identified
users of a released movie-rating dataset by matching a few of their ratings with public
reviews.

A table is **k-anonymous** (Sweeney, *k-anonymity: A Model for Protecting Privacy*, 2002)
if every combination of **quasi-identifiers** (attributes an attacker might know, like age
and postcode) is shared by at least $k$ rows. You raise $k$ by **generalising** values
(ages to bands, postcodes to prefixes) or **suppressing** them.

```python run
import numpy as np, pandas as pd

rng = np.random.default_rng(8)
n = 2000
prefixes = ["021", "100", "331", "606", "752", "941"]
zips = [p + f"{rng.integers(0, 100):02d}" for p in prefixes for _ in range(6)]
df = pd.DataFrame({
    "age": rng.integers(20, 80, n),
    "zip": rng.choice(zips, n),
    "gender": rng.choice(["F", "M", "X"], n, p=[0.49, 0.49, 0.02]),
    "condition": rng.choice(["none", "asthma", "diabetes", "depression"], n,
                            p=[0.6, 0.15, 0.15, 0.1]),
})
qi = ["age", "zip", "gender"]                  # what an attacker might know

def report(d, label):
    sizes = d.groupby(qi)["age"].transform("size")   # size of each row's group
    print(f"{label:32s} k = {sizes.min():3d}   rows alone in their group: {(sizes == 1).mean():5.1%}")

report(df, "raw age, 5-digit zip, gender")
g = df.assign(age=(df.age // 10) * 10, zip=df.zip.str[:3] + "**")
report(g, "age by decade, 3-digit zip")
g = g.assign(age=(df.age // 20) * 20)
report(g, "age by 20 years, 3-digit zip")
g = g.assign(gender="*")
report(g, "... and gender suppressed")
```

With raw values, almost two thirds of people are alone in their group, so anyone who knows
their age, postcode and gender learns their condition. Coarsening helps, but a few rows
(often the rare gender value) stay unique until gender is suppressed entirely, at a cost in
usefulness. Two limits remain. If every person in a group has the same condition, $k$-
anonymity protects no one (**l-diversity** asks for several sensitive values per group),
and generalisation offers no formal guarantee against an attacker with other data.
**Differential privacy** (Cynthia Dwork and colleagues, *Calibrating Noise to Sensitivity in
Private Data Analysis*, 2006) gives a mathematical guarantee by adding calibrated noise to
answers instead of releasing rows; it is the modern standard for publishing statistics about
people.

## Security research and dual use

Much computing research can be used for harm as well as good: a vulnerability, an attack
technique, a model that generates convincing text or images, a tool that scrapes at scale.
This is **dual use**. It is not a reason to stop doing such research, much of which makes
systems safer, but it changes how you do and publish it.

- **Coordinated vulnerability disclosure.** If you find a vulnerability in someone else's
  system, report it privately to the vendor first, agree on a deadline for a fix (90 days is
  a common default in industry practice), and publish after the fix or the deadline. Do not
  access more data than needed to demonstrate the problem, and never use it for anything
  else.
- **Testing on systems you do not own** needs permission. Scanning, probing or
  attacking live systems without authorisation can be illegal as well as unethical, even
  for research.
- **Release decisions.** For tools and models with significant misuse potential, consider
  staged release, access controls, or publishing the method without a turnkey
  implementation, and say in the paper what you considered and why.
- **Harms to third parties.** Measurement studies of real networks or platforms can burden
  or expose people who never agreed to take part; design studies to minimise this, and
  include it in your ethics review.

Many venues now ask for an **ethics statement** or a section on broader impacts and
limitations. Write it seriously: name the realistic risks of your work and what you did
about them.

## Open science

**Open science** is a set of practices that make research easier to check, reuse and build
on. They are the natural endpoint of res-401's reproducibility lesson.

- **Pre-registration**: a dated, public record of hypotheses, design and analysis plan,
  made before the data are collected. A **registered report** goes further: the journal
  reviews and accepts the plan *before* the results exist, so publication cannot depend on
  whether the result is positive.
- **Open data and code**, with a **licence** that says what others may do. Common choices:
  permissive software licences such as MIT or Apache 2.0 (reuse with attribution);
  copyleft licences such as the GPL (derived software must stay open); Creative Commons
  licences such as CC BY for text and data. Without a licence, others legally may not reuse
  your code at all.
- **FAIR data**: findable, accessible, interoperable and reusable, as set out by Mark
  Wilkinson and colleagues in *The FAIR Guiding Principles for scientific data management
  and stewardship* (2016). In practice: a persistent identifier, documented formats, a
  clear licence, and metadata a stranger can understand. Not all data can be open (people's
  data, commercial data), but most can be FAIR about what exists and how to request it.
- **Preprints and open access**: posting a version of your paper publicly so anyone can
  read it, regardless of subscriptions.
- **Reporting cost honestly**, including compute. Emma Strubell, Ananya Ganesh and Andrew
  McCallum's *Energy and Policy Considerations for Deep Learning in NLP* (2019) estimated
  the energy and carbon cost of training large language models and urged researchers to
  report training time and hardware. A rough estimate is easy:

$$ \text{energy (kWh)} = \frac{\text{devices} \times \text{watts} \times \text{hours}}{1000}
   \times \text{PUE}, \qquad \text{emissions} = \text{energy} \times \text{grid intensity}, $$

where **PUE** (power usage effectiveness) accounts for cooling and other overheads of the
data centre, and grid intensity is in kilograms of CO₂-equivalent per kWh.

:::example The full cost of a result
**Problem.** A paper's final model trains on 8 accelerators drawing 300 W each for 72 hours.
Getting there took a hyperparameter search of 60 such runs and 40 shorter debugging runs
averaging 6 hours each. The data centre's PUE is 1.2 and the grid intensity 0.4 kg CO₂e
per kWh. Estimate the energy and emissions, and say what the paper should report.

**Plan.** Compute each phase separately, then the total; compare the final run with the
whole project.

**Solution.**

```python run
def energy_kwh(devices, watts, hours, pue=1.2):
    return devices * watts * hours / 1000 * pue

GRID = 0.4    # kg CO2e per kWh
phases = {
    "final training run":    energy_kwh(8, 300, 72),
    "hyperparameter search": 60 * energy_kwh(8, 300, 72),
    "debugging runs":        40 * energy_kwh(8, 300, 6),
}
total = sum(phases.values())
for name, kwh in phases.items():
    print(f"{name:22s} {kwh:8.0f} kWh  {kwh * GRID / 1000:6.2f} t CO2e  ({kwh / total:5.1%})")
print(f"{'total':22s} {total:8.0f} kWh  {total * GRID / 1000:6.2f} t CO2e")
```

1. The final run uses about 207 kWh, roughly 83 kg CO₂e.
2. The search dominates: about 12,400 kWh, 93% of everything; debugging adds about 5%.
3. The project total is about 13,300 kWh, roughly 5.3 tonnes CO₂e.

**Check.** The paper should report the hardware, the time per run, the **number of runs in
the search** and a total estimate, not just the final run, which is under 2% of the real
cost. This also matters for fairness (res-401): a method that needed 60 tuning runs should
be compared with baselines given a similar budget.
:::

## Credit, conflicts and correcting the record

**Authorship** means accountability: every author should have contributed substantially
and be able to stand behind the paper. **Gift authorship** (adding someone who did not
contribute, for status or favour) and **ghost authorship** (leaving out someone who did, such
as a student or a paid writer) both misrepresent the work. Agree authorship early (lesson
4) and describe contributions (CRediT).

**Citations** are credit too: cite the work you built on, including competitors' and
preprints, and do not cite to flatter reviewers or pad your own counts.

**Conflicts of interest** arise when a financial or personal interest could influence, or
appear to influence, your judgement: funding from a company whose product you evaluate,
reviewing a close collaborator's paper, equity in a start-up. Most venues require you to
declare them; the rule of thumb is to declare whenever a reasonable reader would want to
know.

**AI tools** for writing, coding and analysis are increasingly common. The principles carry
over: you are responsible for everything in the paper, including text or code a tool
produced; check its claims and its citations (language models can invent references that
look real); follow each venue's disclosure policy; and never put confidential material,
such as a manuscript you are reviewing, into a tool that may store it.

**When the record is wrong.** Errors are normal; hiding them is not. If you find a mistake
in your own published work, tell your co-authors, assess whether it changes the
conclusions, and contact the editor: minor errors get a **correction** (erratum); errors
that invalidate the conclusions call for a **retraction**, which, when done voluntarily by
the authors, is increasingly recognised as an act of integrity. If you suspect an error in
someone else's work, start privately and courteously with the authors, with specific,
checkable evidence; escalate to the journal or the institution's integrity office only if
that fails or misconduct seems likely.

Simple consistency checks catch a surprising number of errors. Nick Brown and James
Heathers' **GRIM test** (*The GRIM Test: A Simple Technique Detects Numerous Anomalies in
the Reporting of Results in Psychology*, 2017) asks whether a reported mean is even
*possible*: the mean of $n$ whole-number responses must be a multiple of $1/n$, so with
$n = 28$ a mean of 5.19 is impossible (the nearest possible means are 145/28 = 5.18 and
146/28 = 5.21). An impossible mean is not proof of wrongdoing (typos and unreported
exclusions are common causes), but it is a specific, checkable question to ask.

:::warning Common mistakes
1. **Thinking integrity is only about not lying.** Undisclosed flexibility produces false
   results from honest data; pre-register and report everything you tried.
2. **Presenting exploration as confirmation.** Label exploratory findings and test them
   again before claiming them.
3. **Treating "no names" as anonymous.** Check quasi-identifiers and $k$; consider
   differential privacy for published statistics.
4. **Skipping ethics review for "just a survey" or "just scraped data".** If people or
   their data are involved, ask the committee.
5. **Publishing a vulnerability before the vendor can fix it.** Coordinate disclosure.
6. **Code without a licence.** Others cannot legally reuse it; choose a licence when you
   release.
7. **Reporting only the final run's cost.** The search usually dominates; report it.
8. **Hiding your own error.** Correct the record; it protects readers and your reputation.
:::

:::quiz Quick check
- q: "Which of these is research misconduct (fabrication, falsification or plagiarism), rather than a questionable practice?"
  options: ["Reporting the best of three workloads without mentioning the others", "Changing measured latencies in a results file so a plot looks cleaner", "Stopping data collection when p < 0.05", "Presenting a post hoc hypothesis as predicted"]
  answer: B
  solution: |
    1. Changing recorded data so the record misrepresents the research is **falsification**: misconduct, **B**.
    2. A, C and D are questionable research practices: serious, and they produce false results, but they involve selective reporting or analysis choices, not altered data.
- q: "A table has quasi-identifiers age and postcode. The smallest group sharing the same (age, postcode) has 3 rows. What is k?"
  options: ["1", "3", "The number of distinct postcodes", "It depends on the sensitive attribute"]
  answer: B
  solution: |
    1. $k$-anonymity is the size of the smallest group of rows sharing the same quasi-identifier values.
    2. The smallest group has 3 rows, so $k = 3$: **B**.
    3. D describes l-diversity, a separate property about the sensitive values within groups.
- q: "Which practices reduce the false-positive inflation shown in the simulation? Select all that apply."
  type: multi
  options: ["Fixing the sample size and the primary outcome in a pre-registration", "Reporting all outcomes measured, with a correction for multiple comparisons", "Checking the p-value after every batch and stopping when it is small", "Labelling analyses found along the way as exploratory"]
  answer: [A, B, D]
  solution: |
    1. A removes optional stopping and outcome switching.
    2. B makes the multiplicity visible and adjusts for it.
    3. D separates what was planned from what was found, so readers can weigh it.
    4. C is optional stopping itself, which inflates false positives.
    5. So **A, B and D**.
- q: "A study reports a mean of 3.47 for whole-number ratings from 15 people. Is that possible?"
  options: ["Yes", "No", "Only if ratings range from 1 to 5", "It cannot be checked without the data"]
  answer: A
  solution: |
    1. Possible means are multiples of 1/15: 52/15 = 3.4667, which rounds to 3.47.
    2. So 3.47 is possible: **A**.
    3. C adds a condition that is irrelevant here; D is false, because the GRIM test needs only the mean, n and the number of decimals.
:::

## Exercises

:::exercise [easy] Compute k
Write `k_anonymity(rows, qi)` where `rows` is a list of dictionaries and `qi` a list of
quasi-identifier keys. Return the size of the smallest group of rows sharing the same
values of all keys in `qi`, or 0 for an empty table.

```python starter
from collections import Counter

def k_anonymity(rows, qi):
    # your code here
    pass
```

```python tests
rows = [{"age": 30, "zip": "021", "cond": "a"}, {"age": 30, "zip": "021", "cond": "b"},
        {"age": 40, "zip": "100", "cond": "a"}, {"age": 40, "zip": "100", "cond": "a"},
        {"age": 40, "zip": "100", "cond": "c"}]
assert k_anonymity(rows, ["age", "zip"]) == 2
assert k_anonymity(rows, ["age"]) == 2
assert k_anonymity(rows, ["age", "zip", "cond"]) == 1
assert k_anonymity(rows, []) == 5, "no quasi-identifiers: everyone is in one group"
assert k_anonymity([], ["age"]) == 0
```

:::solution
```python
from collections import Counter

def k_anonymity(rows, qi):
    if not rows:
        return 0
    groups = Counter(tuple(r[c] for c in qi) for r in rows)
    return min(groups.values())
```
Each row's quasi-identifier values form a tuple key; counting keys gives the group sizes,
and $k$ is the smallest. With no quasi-identifiers every row has the empty tuple as its key,
so all rows form one group.
:::
:::

:::exercise [easy] Energy and emissions
Write `footprint(devices, watts, hours, runs=1, pue=1.2, grid=0.4)` returning a tuple
`(kwh, kg)`: the energy in kWh and the emissions in kg CO₂e, each rounded to 1 decimal place.

```python starter
def footprint(devices, watts, hours, runs=1, pue=1.2, grid=0.4):
    # your code here
    pass
```

```python tests
assert footprint(8, 300, 72) == (207.4, 82.9)
assert footprint(8, 300, 72, runs=60) == (12441.6, 4976.6)
assert footprint(1, 1000, 1, pue=1.0, grid=1.0) == (1.0, 1.0)
assert footprint(4, 250, 10, runs=0) == (0.0, 0.0)
```

:::solution
```python
def footprint(devices, watts, hours, runs=1, pue=1.2, grid=0.4):
    kwh = devices * watts * hours / 1000 * pue * runs
    return round(kwh, 1), round(kwh * grid, 1)
```
Watts times hours gives watt-hours; dividing by 1000 gives kWh. The PUE scales up for the
data centre's overheads, and the grid intensity converts energy to emissions. Rounding only
at the end avoids compounding rounding errors.
:::
:::

:::exercise [medium] The shortest safe postcode prefix
Write `prefix_for_k(rows, k)` where each row is a tuple `(age_band, postcode)`. Find the
**longest** postcode prefix length $L$ (from the full length down to 0) such that, after
replacing each postcode by its first $L$ characters, the table is $k$-anonymous on
`(age_band, prefix)`. Return $L$, or `None` if even $L = 0$ fails. All postcodes have the
same length.

```python starter
from collections import Counter

def prefix_for_k(rows, k):
    # your code here
    pass
```

```python tests
rows = [(30, "02139"), (30, "02138"), (30, "02141"), (30, "02140"),
        (40, "10001"), (40, "10002"), (40, "10003")]
assert prefix_for_k(rows, 1) == 5
assert prefix_for_k(rows, 2) == 4, "0213 and 0214 each hold two people in band 30"
assert prefix_for_k(rows, 3) == 3
assert prefix_for_k(rows, 4) is None, "the age-40 band has only 3 people"
```

:::hint
Loop `L` from `len(rows[0][1])` down to 0; for each, count `(age, pc[:L])` and check the
smallest count. The first `L` that works is the longest.
:::

:::solution
```python
from collections import Counter

def prefix_for_k(rows, k):
    if not rows:
        return None
    for L in range(len(rows[0][1]), -1, -1):
        groups = Counter((age, pc[:L]) for age, pc in rows)
        if min(groups.values()) >= k:
            return L
    return None
```
Shorter prefixes merge more postcodes into each group, so $k$ can only grow as $L$
shrinks; the first length that satisfies $k$ is therefore the one that keeps the most
detail. The age band limits what generalising postcodes can achieve: with only three people
in the age-40 band, no postcode treatment reaches $k = 4$, and you would have to coarsen age
too.
:::
:::

:::exercise [medium] The cost of peeking
Write `peeking_fpr(looks, sims=4000, seed=0)` that simulates `sims` studies with **no true
effect** (two groups of standard normal data, one outcome), runs a pooled two-sample t-test
at each sample size per group in `looks` (a sorted list), and counts a study as a false
positive if any look gives $p < 0.05$. Return the false-positive rate rounded to 3 places.

```python starter
import numpy as np
from scipy import stats

def peeking_fpr(looks, sims=4000, seed=0):
    # your code here
    pass
```

```python tests
one = peeking_fpr([20])
assert 0.035 < one < 0.065, f"one look should be near 0.05, got {one}"
many = peeking_fpr([10, 20, 30, 40, 50, 60, 70, 80, 90, 100])
assert 0.13 < many < 0.23, f"ten looks should inflate it a lot, got {many}"
assert peeking_fpr([20, 40], seed=1) > peeking_fpr([20], seed=1) - 0.01
```

:::hint
Draw all data at once: `rng.normal(size=(sims, max(looks)))` for each group. For each look
`n`, use `stats.ttest_ind(a[:, :n], b[:, :n], axis=1).pvalue`, and combine with `|=`.
:::

:::solution
```python
import numpy as np
from scipy import stats

def peeking_fpr(looks, sims=4000, seed=0):
    rng = np.random.default_rng(seed)
    n_max = max(looks)
    a = rng.normal(size=(sims, n_max))
    b = rng.normal(size=(sims, n_max))
    hit = np.zeros(sims, dtype=bool)
    for n in looks:
        hit |= stats.ttest_ind(a[:, :n], b[:, :n], axis=1).pvalue < 0.05
    return round(float(hit.mean()), 3)
```
Each look is another chance for noise to cross the line, and because looks share data
they are correlated, so the rate grows more slowly than $1-0.95^{m}$ but still steadily:
with ten looks it is about four times the nominal 5%. Sequential designs
(alpha-spending rules) allow planned looks while keeping the overall rate at 5%.
:::
:::

:::exercise [hard] The GRIM test
Write `grim(mean, n, decimals=2, items=1)` returning `True` if a reported mean (rounded to
`decimals` places) of `n` participants each answering `items` whole-number questions is
possible, and `False` otherwise. The true mean must be (integer total) / (n × items), and
reporting may have rounded half up or half down, so accept a total whose mean is within
half a unit of the last decimal (with a tiny tolerance for floating point).

```python starter
import math

def grim(mean, n, decimals=2, items=1):
    # your code here
    pass
```

```python tests
assert grim(5.19, 28) is False, "145/28 = 5.18 and 146/28 = 5.21"
assert grim(5.18, 28) is True
assert grim(3.47, 15) is True, "52/15 = 3.4667"
assert grim(3.45, 15) is False, "51/15 = 3.40, 52/15 = 3.47"
assert grim(2.125, 8, decimals=3) is True
assert grim(4.33, 150) is True, "with n >= 100 every 2-decimal mean is possible"
assert grim(5.19, 28, items=3) is True, "84 answers: 436/84 = 5.190"
```

:::hint
Let $N = n \times \text{items}$. Candidate totals are the integers near `mean * N`: check
`floor` and `ceil` of it (and one either side, for safety). A total $T$ is consistent if
$|T/N - \text{mean}| \le 0.5 \times 10^{-\text{decimals}} + 10^{-9}$.
:::

:::solution
```python
import math

def grim(mean, n, decimals=2, items=1):
    N = n * items
    half = 0.5 * 10 ** (-decimals) + 1e-9
    centre = mean * N
    for T in range(math.floor(centre) - 1, math.ceil(centre) + 2):
        if abs(T / N - mean) <= half:
            return True
    return False
```
Possible means of $N$ whole numbers are spaced $1/N$ apart; a reported mean is possible
only if one of them lies within rounding distance of it. When $1/N$ is smaller than the
rounding interval $10^{-\text{decimals}}$, some total always fits, which is why the test
only has power for small samples, and why multi-item scales (larger $N$) make it weaker. A
failed GRIM check is a question to ask the authors, not an accusation: the usual answers
are a typo, an unreported exclusion or a different $n$.
:::
:::

:::exercise [hard] An ethics case analysis
You plan a study of how developers react to automated code-review bots. Your design: write
a bot that posts review comments on pull requests in 500 public open-source repositories,
without telling the maintainers it is an experiment, and measure how often the comments
are accepted, ignored or rejected. Analyse the design using the four principles in the
lesson, identify at least four specific problems, and propose a revised design that keeps
the research question answerable.

:::hint
Think about who the participants are (and whether they agreed), the cost to them of your
comments, what happens if the bot is wrong, and whether the platform's terms allow it. Then
ask what observational data or opt-in designs could answer the same question.
:::

:::solution
A model answer.

**Problems.**
1. *Respect for persons*: the maintainers and contributors are research participants who
   have not consented and do not know they are being studied. Deception may sometimes be
   justified, but only with ethics approval, minimal risk and a debriefing plan, none of
   which the design has.
2. *Beneficence*: the bot consumes volunteers' time on 500 projects; wrong comments may
   introduce bugs or friction; if discovered, the deception may damage trust in research and
   in legitimate bots.
3. *Justice*: open-source maintainers bear the burden while the benefit goes to the
   researchers; small projects with few maintainers are hit hardest.
4. *Respect for law and public interest*: the platform's terms may forbid automated
   accounts posting without disclosure; projects' codes of conduct may forbid it too.
5. No ethics review is mentioned, which would be required here.

**Revised design.**
- *Observational first*: study existing, openly declared review bots already in use;
  pull request histories show which of their comments are accepted, ignored or rejected,
  with no new burden on anyone (check the platform's terms for data collection, and
  minimise personal data).
- *Opt-in field study*: invite maintainers to install a clearly labelled research bot for a
  fixed period, with informed consent, an easy way to switch it off and a debrief, and
  randomise which comment types are shown.
- *Ethics review* before either study, a data management plan, and a commitment to share
  aggregated results with participating projects.

The revised design answers a slightly narrower question (consenting projects may differ
from typical ones), which the paper should acknowledge as a limitation. That loss of
generality is the price of not using people without their agreement, and it is the right
price to pay.
:::
:::

:::summary
- **Misconduct** is fabrication, falsification and plagiarism; the larger danger is the grey zone of **questionable research practices**: p-hacking, optional stopping, selective reporting and **HARKing**.
- Flexible analysis on honest data manufactures false positives (the **garden of forking paths**); a few innocent choices can multiply the false-positive rate. Pre-register, report everything, label exploration.
- Research with people follows **respect for persons, beneficence, justice** and **respect for law**: consent, minimal harm, ethics review. Removing names is not anonymisation; check **k-anonymity**, mind **l-diversity**, and use **differential privacy** for published statistics.
- **Dual-use** and security work needs permission, minimal access, **coordinated disclosure** and thoughtful release.
- **Open science**: pre-registration and registered reports, open data and code with **licences**, **FAIR** data, preprints, and honest reporting of compute, including the search.
- Authorship means accountability; declare **conflicts of interest**; take responsibility for AI-tool output; **correct the record** when you find errors, and raise others' errors with specific, checkable evidence (such as a **GRIM** check).
:::
