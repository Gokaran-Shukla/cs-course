---
title: "How to read a paper"
minutes: 80
objectives:
  - "Explain why a research paper is read in several passes rather than front to back"
  - "Carry out a first pass in ten minutes and answer the five Cs"
  - "Use a second and third pass to judge whether a paper's claims follow from its evidence"
  - "Check a quantitative claim yourself, for example a reported average speedup"
  - "Plan how deeply to read each paper on a list within a fixed time budget"
---

Your new supervisor hands you a list of forty papers and says, "Read these, then we'll talk
about a project in two weeks." A careful, line-by-line reading of one paper, checking the
maths and thinking about every experiment, takes a beginner four to five hours. Forty papers
at that rate is 160 to 200 hours: more than four full working weeks, with nothing left over
for thinking. Yet experienced researchers get through such a list in days and come out of it
knowing which three papers matter. They are not faster readers. They read *differently*: in
passes, deciding after each pass whether the paper deserves another. This lesson teaches that
method and the habits around it.

## A paper is not a textbook

A textbook is written to teach. A **research paper** is written to *convince*: to persuade
expert reviewers that a new idea is correct, new and worth knowing. That shapes everything
about it. The most important material (what the authors claim and why it matters) is packed
into the first page and the last; the middle holds the evidence, much of which you only need
if you doubt the claim or want to build on it.

So reading a paper front to back, giving every paragraph equal attention, is a poor
strategy. It spends hours on detail before you know whether the paper is relevant, and it
makes you passive: you follow the authors' argument instead of testing it.

The standard alternative is the **three-pass method**, set out by S. Keshav in a short
and much-read note, *How to Read a Paper* (2007). Each **pass** reads the paper again with a
different goal and a deeper level of detail:

| Pass | Time (rough) | Goal | You come away with |
|---|---|---|---|
| First | 5 to 10 minutes | the bird's-eye view | what kind of paper it is and whether to go on |
| Second | up to an hour | the content, not the details | the main argument and evidence, which you could explain to a colleague |
| Third | 1 to 5 hours | full understanding | every assumption, a critique, ideas for your own work |

Most papers you meet get only a first pass. Some get a second. A handful each month, the
ones at the heart of your own research, get a third. Deciding which is which is itself a
research skill.

Here is where a typical computer science paper spends its words, and what a first pass
reads:

```python run
# Word counts of a typical 10-page systems paper (a made-up but realistic example)
paper = {
    "Title": 12, "Abstract": 180, "1 Introduction": 950, "2 Background": 700,
    "3 Design": 2100, "4 Implementation": 800, "5 Evaluation": 2300,
    "6 Related work": 900, "7 Conclusion": 250, "References": 1400,
}
first_pass = ["Title", "Abstract", "1 Introduction", "7 Conclusion"]

total = sum(paper.values())
fp = sum(paper[s] for s in first_pass)
print(f"Whole paper: {total} words")
print(f"First pass reads {fp} words carefully ({100 * fp / total:.0f}%), plus every heading")

careful_wpm = 100   # careful reading of dense technical prose, words per minute
print(f"Reading everything carefully: about {total / careful_wpm / 60:.1f} hours")
print(f"Reading the first-pass parts: about {fp / careful_wpm:.0f} minutes")
```

About a seventh of the text carries most of the information you need to decide whether
to read further. (And the 1.6 hours for reading everything is only *reading*: the four to
five hours of a deep read go mostly on thinking and checking.)

## The first pass: five Cs in ten minutes

In the first pass you:

1. Read the **title**, the **abstract** and the **introduction** carefully.
2. Read the section and subsection **headings**, and nothing else in the body.
3. Glance at any mathematics, only to see what kind of tools are used (probability?
   graph theory? type systems?).
4. Read the **conclusion**.
5. Glance through the **references**, ticking off those you already know.

Then you should be able to answer Keshav's **five Cs**:

| C | Question |
|---|---|
| **Category** | What type of paper is it? A new system, a measurement study, an algorithm with proofs, a survey, a negative result, a benchmark? |
| **Context** | Which other papers is it related to? What theory or prior systems does it build on? |
| **Correctness** | Do the assumptions *look* valid? (You cannot check much yet, but some assumptions are visibly shaky.) |
| **Contributions** | What do the authors claim is new? Usually stated as a list near the end of the introduction. |
| **Clarity** | Is it well written? |

Write the five answers down, two lines each. That habit turns ten minutes of skimming into
a record you can search months later.

:::example A first pass on an abstract
**Problem.** Here is the abstract of a (fictional) paper. Do the five Cs as far as the
abstract allows.

> *Content delivery networks cache popular objects near users, but deciding which objects
> to admit into a cache is hard when popularity changes quickly. We present Sieve, an
> admission policy that trains a small gradient-boosted model online on features of recent
> requests. Sieve needs no offline training and adds under 2 microseconds per request. On
> production traces from three content delivery networks, Sieve reduces the bytes fetched
> from the origin by 9 to 17% compared with the best of five existing policies, and by up
> to 31% during flash crowds. We release our simulator and anonymised traces.*

**Plan.** Go through the five Cs in order, quoting the abstract as evidence and marking
what the abstract cannot tell us.

**Solution.**

1. *Category:* a new system component (an algorithm plus a working implementation) with an
   empirical evaluation on real traces. Not a theory paper: no guarantees are claimed.
2. *Context:* caching and cache admission ("five existing policies"); online learning
   ("gradient-boosted model online"). The references would tell us *which* five policies,
   which matters a lot (see Correctness).
3. *Correctness:* two things to check later. First, "the best of five existing policies"
   could be a weak set of baselines; we need to know whether recent learned policies are
   among them. Second, "9 to 17%" is a range over three traces; we want to see variance
   and how the model's hyperparameters were chosen.
4. *Contributions:* (a) the policy, (b) the claim that it needs no offline training and is
   cheap per request, (c) the evaluation on production traces, (d) the released simulator
   and traces.
5. *Clarity:* the abstract is concrete, with numbers and a clear problem statement: a good
   sign.

**Check.** Could we now decide whether to read further? Yes: if you work on caching, this
needs a second pass, and you already know the two questions to take into it.
:::

:::tip Read the introduction's last paragraphs closely
Many computer science papers end the introduction with a bulleted list of contributions,
often with a pointer to the section that supports each one. That list is the paper's
contract with you. Every later pass checks whether the contract was kept.
:::

## The second pass: the argument and its evidence

The second pass reads the whole paper but skips the hardest details, such as proofs and
long derivations. Your goals:

* **Look hard at the figures, tables and diagrams.** Are the axes labelled? Are there
  error bars, and what do they mean? Is the baseline sensible? Is the vertical axis cut so
  that a 3% difference looks like a doubling? Much of a paper's evidence lives in its
  figures, and bad figures are often where weak results hide.
* **Mark the references you have not read** that seem central. They become your next
  reading (the next lesson turns this into a method).
* **Write a summary** of the main argument in your own words, in five or six sentences,
  as if explaining it to a colleague. If you cannot, the paper is unclear, or the topic is
  new to you, or you were tired. Each calls for a different response: put it aside, read
  background material first, or try again tomorrow.

A useful way to hold yourself to this is a **reading log**: one record per paper, with the
same fields every time. Here is a minimal version you can keep as a spreadsheet, a plain
text file or a reference manager's notes field.

```python run
log_entry = {
    "key": "sieve2026",
    "passes": 2,
    "category": "system + trace-driven evaluation",
    "claim": "online learned admission beats 5 heuristics by 9-17% origin bytes",
    "evidence": "3 production traces; Fig. 6 main result; no variance shown",
    "doubts": ["are learned baselines missing?", "hyperparameters tuned on test traces?"],
    "to_read": ["admission via TinyLFU", "the flash-crowd measurement study in ref [14]"],
    "use_for_me": "their trace replayer could test my eviction idea",
}
for field, value in log_entry.items():
    print(f"{field:>11}: {value}")
```

The two fields people skip are the most valuable: **doubts** (where the argument might
fail) and **use for me** (why this paper matters to *your* work). They are what you will
want to remember in six months.

## The third pass: rebuild it in your head

The third pass is where you understand a paper well enough to critique it, extend it or
reproduce it. Keshav's description is to **virtually re-implement** the paper: assume the
same problem and the same assumptions, and work out how *you* would solve it, then compare
with what the authors did. Every place where your version differs is either an insight of
theirs you missed, or a weakness in theirs.

In practice the third pass means:

* Working through every derivation and proof with pen and paper.
* Asking, for each design choice, "why this and not the obvious alternative?"
* Listing the **implicit assumptions**: workload, scale, hardware, data distribution, what
  counts as success.
* **Recomputing the numbers** in the evaluation where you can, from the tables given.
* Listing the experiments that are *missing*, the ones you would demand as a reviewer.

The last two points deserve practice, because papers summarise results in ways that can
mislead, often without anyone intending it.

:::example Checking an "average speedup" claim
**Problem.** A paper's abstract says "our compiler pass makes programs **2.4× faster on
average**". Its results table gives the speedup on each of five benchmarks (new time
divided into old time): 1.10, 1.05, 0.95, 1.02 and 8.0. Is the claim fair?

**Plan.** Recompute the average several ways. Speedups are ratios, so the right summary
is the **geometric mean**, $\left(\prod_i s_i\right)^{1/n}$, not the arithmetic mean: the
arithmetic mean of ratios is dominated by large values and is not symmetric (a 2× speedup
and a 2× slowdown average to 1.25, not 1). Also count how many benchmarks got *slower*.

**Solution.**

```python run
import statistics as st

speedups = {"parse": 1.10, "sort": 1.05, "graph": 0.95, "json": 1.02, "matmul": 8.0}
s = list(speedups.values())

print(f"arithmetic mean: {st.mean(s):.2f}x")
print(f"geometric mean:  {st.geometric_mean(s):.2f}x")
print(f"median:          {st.median(s):.2f}x")
print("slower on:", [b for b, v in speedups.items() if v < 1])

without_best = [v for b, v in speedups.items() if b != "matmul"]
print(f"geometric mean without matmul: {st.geometric_mean(without_best):.2f}x")
```

1. The arithmetic mean is 2.42, so the abstract's "2.4×" came from the arithmetic mean.
2. The geometric mean is 1.55: still a speedup, but much smaller.
3. The median is 1.05: the *typical* program gains 5%.
4. One benchmark (`graph`) got slower, which the abstract does not mention.
5. Without `matmul` the geometric mean is about 1.03. Almost the whole effect comes from
   one benchmark.

**Check.** The honest summary is "a large speedup on matrix multiplication, a few percent
elsewhere, and a small slowdown on one benchmark". That is still potentially a good paper,
if it explains *why* matmul benefits. But the abstract's claim does not follow from the
table, and as a reader you would now go and read the matmul section very carefully.
:::

## Triage: how deep should you read each paper?

Back to the forty-paper list. The three-pass method gives you a way to budget time: every
paper gets a first pass, the most relevant get a second, and only a few get a third.
Because the passes build on each other, reading a paper to the third pass costs the time of
all three. With rough planning figures of 10, 60 and 240 minutes, the cumulative costs are:

| Read to | Cumulative minutes |
|---|---|
| first pass | 10 |
| second pass | 70 |
| third pass | 310 |

After the first passes you know enough to score each paper's relevance to your project.
Then spend the rest of the budget greedily: second passes for the papers above a relevance
threshold, most relevant first, and then third passes from the top down:

```python run
FIRST, SECOND, THIRD = 10, 60, 240      # minutes for each pass

papers = {   # relevance to your project, judged after the first pass (0 to 1)
    "A": 0.95, "B": 0.40, "C": 0.85, "D": 0.10, "E": 0.70,
    "F": 0.20, "G": 0.90, "H": 0.30, "I": 0.55, "J": 0.05,
}
budget = 12 * 60                        # twelve hours
THRESHOLD = 0.5                         # only these deserve a second pass

depth = {p: 1 for p in papers}          # everyone gets a first pass
left = budget - FIRST * len(papers)
ranked = sorted(papers, key=papers.get, reverse=True)

for p in ranked:                        # second passes, most relevant first
    if papers[p] >= THRESHOLD and left >= SECOND:
        depth[p] = 2
        left -= SECOND
for p in ranked:                        # third passes for the very top
    if depth[p] == 2 and left >= THIRD:
        depth[p] = 3
        left -= THIRD

for p in ranked:
    print(f"{p}: relevance {papers[p]:.2f} -> read to pass {depth[p]}")
print("minutes left over:", left)
```

With twelve hours you can give every paper a first pass, the five papers scoring at least
0.5 a second pass, and the top paper a third, with 80 minutes to spare. Without the
threshold, the greedy loop would happily spend an hour on paper J, which you already
judged nearly irrelevant. Changing the budget, the threshold or the scores changes the
plan, which is the point: you are making the trade-off deliberately rather than by default.

:::aside Is a greedy plan the best plan?
The greedy plan spends second passes before third passes, which favours breadth. That is
usually right early in a project, when you are mapping a field. Later, when you know your
problem, one deep reading of the closest paper is often worth more than five shallow ones,
and you might reserve the third pass first. You could model this as a **knapsack problem**
(choose depths to maximise total value within a time budget), but the value of a reading
is uncertain, and the real gain is in being explicit about the choice.
:::

:::warning Common mistakes
1. **Reading front to back on the first go.** You spend an hour inside a proof before you
   know whether the paper matters. Do the first pass first, always.
2. **Believing the abstract.** The abstract is the authors' best case. Treat each claim as
   a hypothesis that the body must support, as in the speedup example.
3. **Skipping the figures in the second pass.** Figures carry most of the evidence. Check
   axes, baselines, error bars and what is *not* plotted.
4. **Not writing anything down.** A paper read without notes is mostly forgotten within a
   month. Keep a reading log with the same fields every time.
5. **Confusing "I don't understand it" with "it's wrong".** If the second pass fails,
   first ask whether you lack background. Read one survey or textbook chapter, then retry.
6. **Third-passing everything.** Deep reading is expensive. Most papers deserve ten
   minutes; save your hours for the few that are central to your work.
:::

:::quiz Quick check
- q: "In the first pass of the three-pass method, which parts do you read carefully?"
  options: ["Every section, quickly", "Title, abstract, introduction, headings and conclusion", "Only the evaluation section", "The proofs, to check correctness early"]
  answer: B
  solution: |
    1. The first pass is a 5 to 10 minute bird's-eye view.
    2. It reads the title, abstract and introduction carefully, reads the headings, glances at the maths and references, and reads the conclusion.
    3. A reads everything (too much); C and D are second- and third-pass work.
    4. So the answer is **B**.
- q: "A paper reports speedups of 4.0 and 0.25 on two benchmarks. What is the geometric-mean speedup?"
  options: ["2.125", "1.0", "0.5", "4.0"]
  answer: B
  solution: |
    1. The geometric mean of two numbers is the square root of their product.
    2. 4.0 × 0.25 = 1.0, and the square root of 1.0 is 1.0.
    3. So the program is, on balance, neither faster nor slower: **1.0**.
    4. A (2.125) is the arithmetic mean, which misleadingly suggests a doubling; C and D are not means of these values.
- q: "Which of these belong to Keshav's five Cs? Select all that apply."
  type: multi
  options: ["Category", "Citations", "Contributions", "Correctness", "Code"]
  answer: [A, C, D]
  solution: |
    1. The five Cs are Category, Context, Correctness, Contributions and Clarity.
    2. A, C and D are on the list.
    3. B (citations) and E (code) are not; citation counts are not a judgement you make from a first pass, and code availability is something to note but not one of the five Cs.
- q: "Using planning figures of 10, 60 and 240 minutes per pass, how long does it take to read three papers to the second pass and one to the third pass?"
  options: ["220 minutes", "310 minutes", "520 minutes", "490 minutes"]
  answer: C
  solution: |
    1. A paper read to the second pass costs 10 + 60 = 70 minutes; three of them cost 210.
    2. A paper read to the third pass costs 10 + 60 + 240 = 310 minutes.
    3. Total: 210 + 310 = **520 minutes**.
    4. A forgets the first-pass time and the third paper's earlier passes; B is only the third-pass paper; D adds the passes wrongly.
:::

## Exercises

:::exercise [easy] Cost of a reading plan
Write `reading_hours(depths)` where `depths` is a list of pass depths (1, 2 or 3), one per
paper. Use the cumulative costs from the lesson (10, 70 and 310 minutes) and return the
total in **hours** as a float.

```python starter
def reading_hours(depths):
    # your code here
    pass
```

```python tests
assert abs(reading_hours([1]) - 10/60) < 1e-9
assert abs(reading_hours([3]) - 310/60) < 1e-9
assert abs(reading_hours([2, 2, 2, 3]) - 520/60) < 1e-9, "three second passes and one third pass is 520 minutes"
assert reading_hours([]) == 0
assert abs(reading_hours([1] * 40) - 40 * 10 / 60) < 1e-9
```

:::solution
```python
def reading_hours(depths):
    cost = {1: 10, 2: 70, 3: 310}       # cumulative minutes
    return sum(cost[d] for d in depths) / 60
```
Storing the *cumulative* costs in a dictionary avoids adding up the passes each time, and
makes the assumption (passes build on each other) explicit in one place.
:::
:::

:::exercise [easy] Five Cs from an abstract
Do a first pass on this (fictional) abstract: write two lines for each of the five Cs, and
mark at least one question you would carry into the second pass.

> *Static type checkers for Python catch many bugs, but developers often ignore their
> warnings. We study 1,200 open-source Python projects that use a type checker and find
> that 61% of reported type errors are suppressed rather than fixed. Interviews with 18
> developers suggest three causes: false positives from untyped libraries, unclear error
> messages, and time pressure. We propose four design guidelines for type-error messages
> and show in a controlled study with 40 participants that messages following them halve
> the time to fix an error.*

:::solution
A model answer (yours may differ in wording):

* **Category:** an empirical study (repository mining plus interviews) followed by a
  design proposal tested in a controlled user study. Mixed methods; no new tool as such.
* **Context:** static typing for Python, developer behaviour around tool warnings,
  human factors of error messages. Likely builds on studies of compiler error messages.
* **Correctness:** questions to check: how is "suppressed rather than fixed" detected
  (comments like `# type: ignore`? how are false matches excluded)? Are 18 interviewees
  representative? In the user study, were the old and new messages for the *same* errors,
  and were participants randomly assigned?
* **Contributions:** (1) a measurement of how often type errors are suppressed;
  (2) three causes from interviews; (3) four guidelines; (4) a controlled study showing
  a halving of fix time.
* **Clarity:** clear and quantitative; the claims are specific enough to test.
* **Question for the second pass:** what exactly was measured as "time to fix", and what
  are the spread and statistical test behind "halve"?

The point is not the exact wording but that each C is answered from evidence in the text,
and that doubts are written down as concrete questions.
:::
:::

:::exercise [medium] Summarise speedups honestly
Write `summarise_speedups(s)` that takes a dictionary of benchmark → speedup and returns
a dictionary with keys `"arith"`, `"geo"`, `"median"` (floats) and `"slower"` (a sorted
list of the benchmarks whose speedup is below 1).

```python starter
def summarise_speedups(s):
    # your code here
    pass
```

```python tests
r = summarise_speedups({"parse": 1.10, "sort": 1.05, "graph": 0.95, "json": 1.02, "matmul": 8.0})
assert abs(r["arith"] - 2.424) < 1e-9
assert abs(r["geo"] - 1.5498) < 1e-3, f"geometric mean should be about 1.55, got {r['geo']}"
assert abs(r["median"] - 1.05) < 1e-9
assert r["slower"] == ["graph"]
r2 = summarise_speedups({"a": 4.0, "b": 0.25})
assert abs(r2["geo"] - 1.0) < 1e-9 and r2["slower"] == ["b"]
assert summarise_speedups({"x": 2.0})["slower"] == []
```

:::hint
`statistics.geometric_mean` and `statistics.median` exist. Or compute the geometric mean
as `exp(mean(log(s)))`, which also avoids overflow on long lists.
:::

:::solution
```python
import math
import statistics as st

def summarise_speedups(s):
    vals = list(s.values())
    return {
        "arith": sum(vals) / len(vals),
        "geo": math.exp(sum(math.log(v) for v in vals) / len(vals)),
        "median": st.median(vals),
        "slower": sorted(b for b, v in s.items() if v < 1),
    }
```
The geometric mean is the mean in log space, transformed back. That is why it treats a 4×
speedup and a 4× slowdown (0.25) as cancelling, which is what you want for ratios.
:::
:::

:::exercise [medium] Plan a reading budget
Write `plan(papers, budget)` that returns a dictionary paper → depth (1, 2 or 3), following
the lesson's rule: every paper gets a first pass (10 minutes); then, from the most relevant
down, give second passes (60 more minutes each) to papers whose relevance is at least
`threshold`, while the budget allows; then, again from the most relevant down, give third
passes (240 more) to papers that already have a second pass, while the budget allows.
Break ties in relevance by paper name, alphabetically.
If the budget cannot cover all first passes, raise `ValueError`.

```python starter
def plan(papers, budget, threshold=0.5):
    # papers: dict name -> relevance; budget: minutes
    pass
```

```python tests
p = {"A": 0.95, "B": 0.40, "C": 0.85, "D": 0.10, "E": 0.70,
     "F": 0.20, "G": 0.90, "H": 0.30, "I": 0.55, "J": 0.05}
r = plan(p, 12 * 60)
assert r["A"] == 3, "A is the most relevant, so it gets the one third pass"
assert sum(1 for v in r.values() if v >= 2) == 5, "five papers score at least 0.5"
assert r["D"] == 1 and r["J"] == 1
assert plan({"x": 1.0, "y": 0.5}, 20) == {"x": 1, "y": 1}
assert plan({"x": 0.5, "y": 0.5}, 80) == {"x": 2, "y": 1}, "ties broken alphabetically"
assert plan({"x": 0.4}, 100) == {"x": 1}, "below the threshold: no second pass"
assert plan({"x": 0.4}, 100, threshold=0.3) == {"x": 2}
try:
    plan({"x": 1, "y": 1}, 15)
    assert False, "should raise ValueError"
except ValueError:
    pass
```

:::hint
Sort with a key of `(-relevance, name)` so that higher relevance comes first and names
break ties. Then two loops over the sorted list, as in the lesson's code.
:::

:::solution
```python
def plan(papers, budget, threshold=0.5):
    FIRST, SECOND, THIRD = 10, 60, 240
    left = budget - FIRST * len(papers)
    if left < 0:
        raise ValueError("budget does not cover a first pass of every paper")
    depth = {p: 1 for p in papers}
    ranked = sorted(papers, key=lambda p: (-papers[p], p))
    for p in ranked:
        if papers[p] >= threshold and left >= SECOND:
            depth[p] = 2
            left -= SECOND
    for p in ranked:
        if depth[p] == 2 and left >= THIRD:
            depth[p] = 3
            left -= THIRD
    return depth
```
The sort key `(-relevance, name)` sorts by relevance descending, then by name ascending,
in one go. Raising an error for an impossible budget is better than silently skipping
first passes, which would hide papers you never looked at.
:::
:::

:::exercise [hard] Which benchmark carries the result?
A claim that rests on one benchmark is fragile. Write `leave_one_out(s)` which takes a
dictionary benchmark → speedup (at least two entries) and returns a tuple
`(name, geo_without)`: the benchmark whose removal changes the geometric mean the most (in
absolute value), and the geometric mean of the remaining speedups. Break ties by name.

```python starter
def leave_one_out(s):
    # your code here
    pass
```

```python tests
name, g = leave_one_out({"parse": 1.10, "sort": 1.05, "graph": 0.95, "json": 1.02, "matmul": 8.0})
assert name == "matmul"
assert abs(g - 1.0284) < 1e-3, f"without matmul the geomean is about 1.03, got {g}"
name2, g2 = leave_one_out({"a": 2.0, "b": 2.0, "c": 0.5})
assert name2 == "c" and abs(g2 - 2.0) < 1e-9
name3, _ = leave_one_out({"b": 2.0, "a": 0.5})
assert name3 == "a", "a and b change the geomean equally, so the tie goes to 'a'"
```

:::hint
Compute the full geometric mean once. For each benchmark, compute the geometric mean of the
others and the absolute change. Keep the best with a key like `(-change, name)`. Working
with logarithms makes "the mean without one item" cheap: subtract that item's log from the
total and divide by $n-1$.
:::

:::solution
```python
import math

def leave_one_out(s):
    logs = {b: math.log(v) for b, v in s.items()}
    total = sum(logs.values())
    n = len(s)
    full = math.exp(total / n)
    best = None
    for b in sorted(s):
        g = math.exp((total - logs[b]) / (n - 1))
        key = (-abs(g - full), b)
        if best is None or key < best[0]:
            best = (key, b, g)
    return best[1], best[2]
```
In log space the geometric mean is an ordinary mean, so removing one item is a subtraction:
the whole check runs in $O(n)$. This **sensitivity analysis** is exactly what a careful
third pass does by hand. If removing one benchmark wipes out the effect, the paper's real
claim is about that benchmark, and the text should say so.
:::
:::

:::exercise [hard] A third-pass critique
Here is a summary of a (fictional) paper. Write a third-pass critique: list at least four
implicit assumptions and at least three missing experiments, and say which single
experiment you would ask for first, and why.

> *The paper proposes a new garbage collector for a managed language runtime. It divides
> the heap into regions and collects the regions with the most garbage first, using a
> predictor trained on allocation-site history. On eight benchmarks from a standard suite,
> run on one 16-core server with a 4 GB heap, pause times fall by 40% on average compared
> with the runtime's default collector, with throughput within 2%. The predictor's model
> was tuned on the same eight benchmarks.*

:::hint
Think about: workload (are these benchmarks like real programs?), scale (heap size, core
count), the training set overlapping the test set, which baseline was used, which
statistic "pause time" means (mean? 99th percentile?), and variance between runs.
:::

:::solution
A model answer.

**Implicit assumptions.**

1. *Allocation-site history predicts garbage.* The method assumes past behaviour at an
   allocation site predicts future survival. Programs with phase changes may break this.
2. *The eight benchmarks represent real workloads.* Standard suites are often small and
   short-running; long-running services with large heaps may behave differently.
3. *One machine and one heap size are representative.* A 4 GB heap on 16 cores says
   little about 64 GB heaps or 2-core containers, where the predictor's overhead matters
   more.
4. *The default collector is the right baseline.* Production users often choose a
   low-pause collector instead; beating the default may not beat the best alternative.
5. *Average pause time is the right metric.* Users of low-latency systems care about tail
   pauses (99th percentile and maximum), which an average can hide.

**Missing experiments.**

1. Evaluate on benchmarks **not** used to tune the predictor (held-out benchmarks), or
   use cross-validation across the eight.
2. Compare against the runtime's other low-pause collectors, not only the default.
3. Report tail pauses (99th, 99.9th percentile, maximum) and variance over repeated runs,
   with confidence intervals.
4. Vary heap size and core count, and measure the predictor's own CPU and memory cost.

**First experiment to ask for.** The held-out evaluation. Tuning on the test set means the
40% may be partly overfitting; if the gain largely survives on unseen benchmarks, the main
claim stands, and the other experiments refine it. If it does not survive, nothing else
matters. A good critique orders its requests by how much each could change the conclusion.
:::
:::

:::summary
- A research paper is written to convince, not to teach, so read it in **passes**, deciding after each whether it deserves the next.
- **First pass** (5 to 10 minutes): title, abstract, introduction, headings, conclusion, a glance at references; answer the **five Cs**: category, context, correctness, contributions, clarity.
- **Second pass** (up to an hour): the argument and its evidence; scrutinise figures, mark references to read, write a short summary in your own words.
- **Third pass** (hours): virtually re-implement the paper, list assumptions, recompute numbers, and list missing experiments.
- Check quantitative claims yourself: speedups and other ratios are summarised by the **geometric mean**; look for results carried by one benchmark.
- Budget reading deliberately: everyone gets a first pass, the most relevant a second, a few a third. Keep a **reading log** with the same fields, including doubts and why it matters to you.
:::
