---
title: "Planning a research programme"
minutes: 110
objectives:
  - "Describe a research programme as a tree from a vision to aims, projects and papers, and explain why programmes compound"
  - "Schedule a multi-year plan as a dependency graph and find its critical path and slack"
  - "Model uncertain durations with three-point estimates and Monte Carlo simulation, and budget for the planning fallacy"
  - "Use Little's law to size a pipeline of projects and keep work in every phase"
  - "Lay out the doctoral and postdoctoral years against the deadlines that matter, working backwards"
---

Ask a researcher with ten productive years behind them what they work on, and you rarely
hear a list of papers. You hear one sentence ("I make storage systems that adapt to their
workloads") followed by three or four threads, each of which has produced several papers,
and each of which made the next one easier. Ask a struggling researcher the same question
and you often get the list: eight papers on eight unrelated things, each started from
scratch. The difference is a **research programme**: a deliberate, multi-year plan in which
problems feed each other. This lesson is about building one and running it: how to
structure it, schedule it, survive the fact that everything takes longer than planned, keep
a steady flow of results, and fit it to the hard deadlines of a doctorate, a postdoc and a
job search.

## A programme, not a list of papers

A **research programme** is a set of related questions pursued over years, organised so
that answering one makes the next cheaper or more valuable. It has a structure you can
draw as a tree:

```text
vision     "storage systems that learn their workload, safely"
 ├─ aim 1  understand: where do fixed heuristics lose, and by how much?
 │   ├─ project 1a  oracle study on 12 workloads            -> paper
 │   └─ project 1b  a trace collection others can reuse     -> dataset + paper
 ├─ aim 2  build: learned components with guarantees
 │   ├─ project 2a  learned admission with a fallback        -> paper
 │   └─ project 2b  learned compression per block            -> paper
 └─ aim 3  explain: a theory of when learning beats heuristics
     └─ project 3a  bounds from the oracle gap               -> paper, thesis chapter
```

The **vision** is a sentence that will still be true in ten years. **Aims** are three or
four directions, each able to survive the failure of the others. **Projects** are the
units you actually schedule; each should be one rung of the ladder from the previous lesson.

Three properties distinguish a programme from a list:

- **Compounding.** Tools, datasets and understanding built for one project are reused by
  the next. The trace collection in 1b makes 2a, 2b and 3a cheaper; that is why it is
  worth doing even though it is not glamorous. Hamming put it as *knowledge and
  productivity are like compound interest*: small advantages, reinvested, grow
  exponentially.
- **Robustness.** Aims rest on different assumptions, so one failed bet does not sink
  everything (the portfolio idea from res-400, applied to *assumptions*).
- **A story.** Each paper can say how it advances the vision, which makes your work
  memorable to readers, reviewers and hiring panels. A list of papers forces each to be
  judged alone.

:::tip Write the one sentence first
Before you plan anything, write the vision sentence and show it to three people. If they
cannot repeat it back, or each repeats a different thing, it is not yet a vision. The
sentence will change; having one to change is what matters.
:::

## Dependencies and the critical path

Projects depend on each other: you cannot run study 2 until the simulator exists and the
traces are collected. Write the plan as a **dependency graph** (a directed acyclic graph,
or DAG): one node per task, with its estimated duration, and an edge from each task to
every task that needs it. Project managers have scheduled such graphs since the late
1950s with the **critical path method** (CPM):

1. **Forward pass.** In topological order, each task's **earliest start** is the latest
   earliest-finish among its prerequisites; its **earliest finish** adds its duration.
   The largest earliest finish is the shortest possible total time $T$.
2. **Backward pass.** In reverse order, each task's **latest finish** is the earliest
   latest-start among the tasks that need it (or $T$ if none do); its **latest start**
   subtracts its duration.
3. **Slack** (or float) is latest start minus earliest start: how long a task can slip
   without delaying the end. Tasks with zero slack form the **critical path**.

```python run
import networkx as nx

tasks = {   # name: (months, prerequisites)
    "map literature":  (2, []),
    "build simulator": (4, ["map literature"]),
    "study 1":         (3, ["build simulator"]),
    "paper 1":         (2, ["study 1"]),
    "collect traces":  (6, ["map literature"]),
    "study 2":         (4, ["build simulator", "collect traces"]),
    "paper 2":         (2, ["study 2"]),
    "theory of when":  (5, ["study 1"]),
    "study 3":         (4, ["study 2", "theory of when"]),
    "paper 3":         (3, ["study 3"]),
    "write thesis":    (4, ["paper 1", "paper 2", "paper 3"]),
}
G = nx.DiGraph()
for t, (d, pre) in tasks.items():
    G.add_node(t)
    G.add_edges_from((p, t) for p in pre)

order = list(nx.topological_sort(G))
es, ef = {}, {}
for t in order:                                   # forward pass
    es[t] = max((ef[p] for p in G.predecessors(t)), default=0)
    ef[t] = es[t] + tasks[t][0]
T = max(ef.values())
ls, lf = {}, {}
for t in reversed(order):                         # backward pass
    lf[t] = min((ls[s] for s in G.successors(t)), default=T)
    ls[t] = lf[t] - tasks[t][0]

print(f"{'task':16s} start finish slack")
for t in sorted(order, key=lambda t: es[t]):
    flag = "  <- critical" if ls[t] == es[t] else ""
    print(f"{t:16s} {es[t]:5d} {ef[t]:6d} {ls[t] - es[t]:5d}{flag}")
print("shortest possible plan:", T, "months")
```

The plan says 25 months. The critical path runs through the literature map, the
simulator, study 1, the theory, study 3, paper 3 and the thesis. Two facts matter for how
you work:

- **Slack is where flexibility lives.** Paper 1 has 10 months of slack: you can write it
  whenever the critical work is blocked (waiting for compute, waiting for a collaborator).
  Trace collection has only 2: start it early.
- **Speeding up non-critical work does not help.** Polishing paper 2 for an extra month
  changes nothing; a month lost on the simulator delays everything. When you choose what to
  work on today, a critical task usually wins.

:::example Where would one extra month of help go?
**Problem.** A collaborator offers one month of work. Which task should they take on to
shorten the plan the most?

**Plan.** Only critical tasks can shorten $T$. Try shortening each task by one month and
recompute the total.

**Solution.**

```python run
import networkx as nx

tasks = {
    "map literature":  (2, []), "build simulator": (4, ["map literature"]),
    "study 1": (3, ["build simulator"]), "paper 1": (2, ["study 1"]),
    "collect traces": (6, ["map literature"]),
    "study 2": (4, ["build simulator", "collect traces"]), "paper 2": (2, ["study 2"]),
    "theory of when": (5, ["study 1"]), "study 3": (4, ["study 2", "theory of when"]),
    "paper 3": (3, ["study 3"]), "write thesis": (4, ["paper 1", "paper 2", "paper 3"]),
}

def total_time(tasks):
    G = nx.DiGraph()
    for t, (d, pre) in tasks.items():
        G.add_node(t)
        G.add_edges_from((p, t) for p in pre)
    ef = {}
    for t in nx.topological_sort(G):
        ef[t] = max((ef[p] for p in G.predecessors(t)), default=0) + tasks[t][0]
    return max(ef.values())

base = total_time(tasks)
for t, (d, pre) in tasks.items():
    shorter = dict(tasks)
    shorter[t] = (d - 1, pre)
    gain = base - total_time(shorter)
    if gain:
        print(f"one month off {t:16s} saves {gain} month")
print("no gain from any other task; baseline", base)
```

1. Shortening any of the seven critical tasks saves one month.
2. Shortening a task with slack (paper 1, paper 2, trace collection, study 2) saves nothing.
3. Among the critical tasks, pick the one where help is most *effective*: a collaborator
   new to the project can probably speed up the simulator or study 3 (engineering and
   experiments) more than the theory or the thesis.

**Check.** After the simulator shrinks to 3 months, study 1, the theory and study 3 all move
one month earlier, but trace collection still finishes at month 8 and study 2 at month 12,
so the path through the traces *loses* slack (from 2 months to 1) without yet becoming
critical. Shorten the simulator by a second month and the trace path becomes critical too;
a third month would gain nothing, because study 3 would then wait for study 2. Critical
paths move when you change the plan, so recompute rather than assume.
:::

## Durations are uncertain

The 25-month plan assumes every estimate is right. They will not be. People estimating
their own tasks are systematically optimistic, even when they know their past tasks ran
late: Roger Buehler, Dale Griffin and Michael Ross named and measured this in *Exploring
the "planning fallacy": Why people underestimate their task completion times* (1994). The
cognitive scientist Douglas Hofstadter put it as a joke law in *Gödel, Escher, Bach*
(1979): *it always takes longer than you expect, even when you take into account
Hofstadter's law*.

Two tools help.

**Three-point estimates.** For each task give an optimistic $a$, most likely $m$ and
pessimistic $b$ duration. The PERT method (from the same era as CPM) approximates the mean
and standard deviation as

$$ \mu \approx \frac{a + 4m + b}{6}, \qquad \sigma \approx \frac{b - a}{6}. $$

Because $b$ is usually much further from $m$ than $a$ is, the mean lands above the most
likely value, building in some of the optimism you would otherwise forget.

**Monte Carlo simulation.** Draw a random duration for every task, run the forward pass,
record the finish time, and repeat thousands of times. The result is a distribution of
finish dates, from which you can read the probability of meeting a deadline. The key
effect it reveals is **merge bias**: when several paths meet (the thesis needs all three
papers), the finish is the *maximum* of their arrival times, and the expected maximum of
uncertain quantities is larger than the maximum of their expectations.

```python run
import numpy as np, networkx as nx

tasks = {
    "map literature":  (2, []), "build simulator": (4, ["map literature"]),
    "study 1": (3, ["build simulator"]), "paper 1": (2, ["study 1"]),
    "collect traces": (6, ["map literature"]),
    "study 2": (4, ["build simulator", "collect traces"]), "paper 2": (2, ["study 2"]),
    "theory of when": (5, ["study 1"]), "study 3": (4, ["study 2", "theory of when"]),
    "paper 3": (3, ["study 3"]), "write thesis": (4, ["paper 1", "paper 2", "paper 3"]),
}
G = nx.DiGraph()
for t, (d, pre) in tasks.items():
    G.add_node(t)
    G.add_edges_from((p, t) for p in pre)
order = list(nx.topological_sort(G))
preds = {t: list(G.predecessors(t)) for t in order}

rng = np.random.default_rng(1)
N = 20_000
# each task takes its estimate times a right-skewed factor: median about 1.1, sometimes 2
factor = rng.lognormal(mean=0.1, sigma=0.35, size=(N, len(order)))
finish = np.zeros(N)
for k in range(N):
    ef = {}
    for i, t in enumerate(order):
        ef[t] = max((ef[p] for p in preds[t]), default=0) + tasks[t][0] * factor[k, i]
    finish[k] = max(ef.values())

print("deterministic plan: 25 months")
print(f"P(done within 25 months) = {np.mean(finish <= 25):.2f}")
print(f"median {np.median(finish):.1f}, 80th percentile {np.percentile(finish, 80):.1f}, "
      f"95th percentile {np.percentile(finish, 95):.1f} months")
print(f"P(done within 36 months) = {np.mean(finish <= 36):.2f}")
```

Under a modest model of overruns, the "25-month" plan finishes on time less than one time
in ten; its median is about 30 months, and you need about 37 months to be 95% safe. This
is not pessimism; it is arithmetic. The practical rule is: **plan with the median, promise
the 80th percentile, and keep the 95th as your hard limit**. For a doctorate that must
finish in four years, a plan whose critical path is about 30 months is roughly right.

:::aside Reference-class forecasting
Instead of estimating a task from its details (the "inside view"), look at how long
similar tasks actually took (the "outside view"): your last three papers, your group's
last five theses. Daniel Kahneman and Amos Tversky argued for this correction in
*Intuitive Prediction: Biases and Corrective Procedures* (1979), and Bent Flyvbjerg later
built **reference-class forecasting** on it for large projects. Keep a log of your own
estimates and actual durations; after a year you will have your own reference class and
your own overrun factor.
:::

## A pipeline of projects

A programme produces results steadily only if work exists in every phase at once:
something being explored, something being run, something being written, something under
review. If you work on one project at a time, you will have long silences (while the one
paper is under review) followed by bursts.

**Little's law**, from queueing theory, makes this quantitative. For any stable system,

$$ L = \lambda\, W, $$

where $L$ is the average number of items in the system, $\lambda$ the average rate at which
they complete and $W$ the average time each spends inside. It holds whatever the
distributions; John Little proved it in *A Proof for the Queuing Formula L = λW* (1961). For
research: if each paper takes on average $W = 14$ months from first idea to acceptance
(including a rejection and resubmission), and you want $\lambda = 3$ papers per year, then
you need

$$ L = \frac{3}{12} \times 14 = 3.5 $$

projects **in flight at all times**. With one at a time you will publish about
$12/14 \approx 0.86$ per year, however hard you work.

```python run
import numpy as np

rng = np.random.default_rng(3)
months, rate = 240, 0.25            # new projects start at 0.25 per month = 3 per year
projects = []
for m in range(months):
    for _ in range(rng.poisson(rate)):
        projects.append((m, rng.lognormal(np.log(13), 0.3)))   # (start, duration in months)

# measure from year 5 onwards, once the pipeline has filled
inflight = [sum(1 for s, d in projects if s <= m < s + d) for m in range(60, months)]
done = [s + d for s, d in projects if 60 <= s + d < months]
lam = len(done) / (months - 60)                 # completions per month
W = np.mean([d for _, d in projects])           # months per project
print(f"measured: {np.mean(inflight):.2f} projects in flight on average")
print(f"Little's law: lambda x W = {lam:.3f}/month x {W:.1f} months = {lam * W:.2f}")
print(f"throughput: {12 * lam:.1f} papers per year")
```

The simulated average and $\lambda W$ agree to within noise. Two consequences for planning:

- **To publish more, either start more or finish faster.** Shortening $W$ (smaller rungs,
  less polishing of non-critical work, earlier submission) raises throughput without
  raising the load $L$ that you have to hold in your head.
- **Stagger phases.** Three projects all in the writing phase at once compete for the same
  scarce resource, your focused writing time. Plan starts so that, at any moment, one
  project is exploring, one running experiments and one being written up.

:::warning Work in progress has a cost
Little's law also warns against starting too much. Each project in flight costs attention,
context switches and meetings. Beyond a point, adding projects raises $W$ for all of them,
and throughput falls. Most researchers find their limit at three to five active projects
including those led by students; if yours keep stalling, finish or drop one before
starting another.
:::

## The doctorate and postdoc years

A programme has to fit the clock of a career. The deadlines that matter are fixed and
often a year earlier than you would guess, so plan **backwards** from them.

| Stage | Typical length | What the plan must deliver |
|---|---|---|
| Doctorate, early | first year or so | one feasible first project to completion; a literature map; tools and habits |
| Doctorate, middle | the next 18 months to 2 years | a coherent line of 2 to 4 papers; a proposal or qualifying milestone if your programme has one |
| Doctorate, final year | last 12 months | the last study, the thesis, the defence, and applications for what comes next |
| Postdoc | usually 1 to 3 years per position | papers that show **independence**; a research statement; first proposals; some supervision experience |
| Independent position, first years | 3 to 6 years to a major review | a funded programme, students who succeed, a visible line of work |

Work backwards from the next transition. Applications for postdoctoral positions,
fellowships and faculty posts typically close **9 to 15 months** before the start date.
They are judged on papers that are published, accepted or at least publicly available as
preprints *at the time of application*, plus letters from people who know your work. So if
your doctorate ends in month 48, the papers that will carry your application must be
public by about month 36, which means their studies must be *finished* by about month 30.
The Monte Carlo lesson applies: put a key paper's submission on the plan at month 24, not
36.

The postdoc deserves special care because it is short. A two-year position leaves about
twelve months before the next round of applications. A useful split: a **continuation**
project that uses your doctoral strengths and will produce a paper within the first year,
plus an **independence** project that is clearly yours and will produce at least a preprint
by the time you apply, plus a share in the host group's work that teaches you something new.

:::example Working backwards from a fellowship deadline
**Problem.** You are 14 months into a two-year postdoc, which ends in month 24. A fellowship
that would start in month 24 closes at month 15 (so applications are due in a month), and
the next round closes at month 27, too late to start before your contract ends. Your
independence project's first study is half done: about 3 months of work left, then 2
months to write. What should you do?

**Plan.** Compute when the evidence you need will exist under a realistic overrun, then
compare with the two deadlines, and look for the bridge between them.

**Solution.**

1. The independence study plus writing is 5 months of estimated work; with a median
   overrun factor of about 1.1 to 1.2, a preprint lands around month 20, after the month-15
   deadline.
2. So the month-15 application must be built from what exists now: doctoral papers,
   continuation work, and a **preliminary result** from the half-done study, shown as a
   figure in the proposal with an honest description.
3. Apply now anyway; first applications teach you the format and often score better on
   resubmission. In parallel, ask your host about a short extension to month 30, which
   would let the month-27 round count, with the preprint in hand.

**Check.** The plan has a fallback at each step (apply now; extend; apply again), and the
critical evidence (the preprint) is on the plan at month 20 with three months of slack
before the month-27 round, rather than right on the deadline.
:::

## Keeping a plan alive

A plan written once and never read is decoration. Three light habits keep it useful:

- **A weekly review** (30 minutes): what moved, what is blocked, which critical task comes
  first next week. Block **long, uninterrupted time** for the hard work; Cal Newport's book
  *Deep Work* (2016) argues that the ability to concentrate for hours on demanding work is
  both rare and valuable, and research depends on it.
- **A research log**: dated notes of what you tried, what happened and what you think it
  means. It is your memory, your reference class for future estimates, and the raw material
  for writing.
- **A quarterly programme review**: redraw the tree, update the probabilities, apply your
  kill thresholds, and decide what to start next. This is where the programme bends towards
  what you have learned, which is the point of having one.

:::warning Common mistakes
1. **A plan made of papers, not questions.** If you cannot say what each project teaches
   the next, you have a list, not a programme.
2. **Planning with optimistic point estimates.** A deterministic plan is nearly always
   late; plan with the median and promise the 80th percentile.
3. **Ignoring merge bias.** A task that waits for three uncertain inputs is later than any
   one of them suggests; put such merges as late as you can, or remove dependencies.
4. **Speeding up non-critical work.** Effort on tasks with slack feels productive but moves
   nothing; check the critical path before choosing the day's work.
5. **One project at a time.** Little's law guarantees long gaps; keep several projects in
   different phases, but not so many that each stalls.
6. **Forgetting the application clock.** Evidence must be public months before the
   deadline that it supports; plan backwards from each transition.
:::

:::quiz Quick check
- q: "Task X has an earliest start of month 6 and a latest start of month 9. What happens if it starts at month 8?"
  options: ["The whole plan is delayed by 2 months", "Nothing: it uses 2 of its 3 months of slack", "The plan finishes 2 months early", "X becomes critical and the plan is delayed by 1 month"]
  answer: B
  solution: |
    1. Slack = latest start − earliest start = 9 − 6 = 3 months.
    2. Starting at month 8 uses 2 months of it, leaving 1, so the end date does not move: **B**.
    3. A would only happen if X had no slack. C is impossible: delaying a task cannot finish earlier. D is wrong because X still has 1 month of slack.
- q: "A three-point estimate gives a = 2, m = 3, b = 10 months. What is the PERT mean?"
  options: ["3 months", "4 months", "5 months", "6 months"]
  answer: B
  solution: |
    1. $\mu = (a + 4m + b)/6 = (2 + 12 + 10)/6 = 24/6 = 4$ months: **B**.
    2. A is the most likely value, which ignores the long pessimistic tail. C is the midpoint of 2 and 10 minus 1, and D is the plain average of a and b; neither is the PERT formula.
- q: "You want 4 papers per year and each takes 15 months from idea to acceptance. On average, how many should be in flight?"
  options: ["4", "5", "15", "0.27"]
  answer: B
  solution: |
    1. Little's law: $L = \lambda W$, with $\lambda = 4/12$ per month and $W = 15$ months.
    2. $L = (4/12) \times 15 = 5$: **B**.
    3. A confuses rate with load; C is the duration; D inverts the formula.
- q: "Which of these are true of the Monte Carlo schedule in the lesson? Select all that apply."
  type: multi
  options: ["The deterministic 25-month plan is met less than 10% of the time", "Merge points make the finish later than the sum of median durations along any single path suggests", "Making every task's factor exactly 1 would make the plan finish in 25 months every time", "Monte Carlo removes the uncertainty in the plan"]
  answer: [A, B, C]
  solution: |
    1. A: the simulation printed a probability of about 0.09 for 25 months.
    2. B: at merges the finish is a maximum of uncertain arrival times, and the expected maximum exceeds the maximum of expectations (merge bias).
    3. C: with factor 1 the simulation reduces to the deterministic forward pass, which gives 25.
    4. D is false: simulation describes uncertainty; it does not remove it.
:::

## Exercises

:::exercise [easy] PERT estimates
Write `pert(a, m, b)` returning `(mean, sd)` rounded to 2 decimal places, using the PERT
formulas. Raise `ValueError` unless `a <= m <= b`.

```python starter
def pert(a, m, b):
    # your code here
    pass
```

```python tests
assert pert(2, 3, 10) == (4.0, 1.33)
assert pert(4, 4, 4) == (4.0, 0.0), "no uncertainty"
assert pert(1, 2, 3) == (2.0, 0.33)
try:
    pert(5, 3, 10)
    assert False, "a > m should raise"
except ValueError:
    pass
```

:::solution
```python
def pert(a, m, b):
    if not (a <= m <= b):
        raise ValueError("need a <= m <= b")
    return round((a + 4 * m + b) / 6, 2), round((b - a) / 6, 2)
```
The weight of 4 on the most likely value makes the estimate stable, while the
pessimistic value pulls the mean up when the tail is long, as in `pert(2, 3, 10)`.
Rejecting inconsistent inputs catches the common slip of swapping the order of the three
values.
:::
:::

:::exercise [easy] Projects in flight
Write `in_flight(papers_per_year, months_each)` returning the average number of projects
that must be in progress, by Little's law, rounded to 2 places. Then write
`papers_per_year(in_progress, months_each)` returning the throughput, also rounded to 2.

```python starter
def in_flight(papers_per_year, months_each):
    # your code here
    pass

def papers_per_year(in_progress, months_each):
    # your code here
    pass
```

```python tests
assert in_flight(3, 14) == 3.5
assert in_flight(4, 15) == 5.0
assert papers_per_year(1, 14) == 0.86, "one project at a time"
assert papers_per_year(3.5, 14) == 3.0
```

:::solution
```python
def in_flight(papers_per_year, months_each):
    return round(papers_per_year / 12 * months_each, 2)

def papers_per_year(in_progress, months_each):
    return round(in_progress / months_each * 12, 2)
```
Both are $L = \lambda W$ solved for a different unknown. Converting the rate to the same
time unit as $W$ (per month) is the only trap.
:::
:::

:::exercise [medium] Earliest finish times
Write `earliest_finish(tasks)` where `tasks` maps a name to `(duration, [prerequisites])`.
Return a dictionary name → earliest finish time. Raise `ValueError` if a prerequisite is
unknown or if the dependencies contain a cycle. Use only the standard library.

```python starter
def earliest_finish(tasks):
    # your code here
    pass
```

```python tests
t = {"a": (2, []), "b": (3, ["a"]), "c": (1, ["a"]), "d": (2, ["b", "c"])}
assert earliest_finish(t) == {"a": 2, "b": 5, "c": 3, "d": 7}
assert earliest_finish({"x": (4, [])}) == {"x": 4}
for bad in ({"a": (1, ["b"]), "b": (1, ["a"])}, {"a": (1, ["zzz"])}):
    try:
        earliest_finish(bad)
        assert False, f"should raise for {bad}"
    except ValueError:
        pass
```

:::hint
Kahn's algorithm: count each task's unfinished prerequisites, start with the tasks that
have none, and each time you finish a task, decrement the counts of tasks that need it.
If you process fewer tasks than exist, there is a cycle.
:::

:::solution
```python
from collections import deque

def earliest_finish(tasks):
    for t, (_, pre) in tasks.items():
        for p in pre:
            if p not in tasks:
                raise ValueError(f"unknown prerequisite {p!r} of {t!r}")
    need = {t: len(pre) for t, (_, pre) in tasks.items()}
    users = {t: [] for t in tasks}
    for t, (_, pre) in tasks.items():
        for p in pre:
            users[p].append(t)
    ready = deque(t for t, n in need.items() if n == 0)
    ef = {}
    while ready:
        t = ready.popleft()
        d, pre = tasks[t]
        ef[t] = max((ef[p] for p in pre), default=0) + d
        for u in users[t]:
            need[u] -= 1
            if need[u] == 0:
                ready.append(u)
    if len(ef) != len(tasks):
        raise ValueError("dependency cycle")
    return ef
```
A task enters the queue only when all its prerequisites are finished, so their earliest
finish times are known when we need them. Tasks on a cycle never reach a count of zero,
which is how the final length check detects cycles.
:::
:::

:::exercise [medium] The critical path
Write `critical(tasks)` returning `(T, names)`: the shortest total time and the sorted list
of tasks with zero slack. You may use your `earliest_finish` idea or `networkx`.

```python starter
def critical(tasks):
    # your code here
    pass
```

```python tests
t = {"a": (2, []), "b": (3, ["a"]), "c": (1, ["a"]), "d": (2, ["b", "c"])}
assert critical(t) == (7, ["a", "b", "d"])
plan = {"lit": (2, []), "sim": (4, ["lit"]), "s1": (3, ["sim"]), "p1": (2, ["s1"]),
        "traces": (6, ["lit"]), "s2": (4, ["sim", "traces"]), "p2": (2, ["s2"]),
        "theory": (5, ["s1"]), "s3": (4, ["s2", "theory"]), "p3": (3, ["s3"]),
        "thesis": (4, ["p1", "p2", "p3"])}
assert critical(plan) == (25, ["lit", "p3", "s1", "s3", "sim", "theory", "thesis"])
assert critical({"x": (1, []), "y": (1, [])}) == (1, ["x", "y"]), "two independent tasks are both critical"
```

:::hint
After the forward pass, do a backward pass in reverse topological order: a task's latest
finish is the minimum latest start of the tasks that use it, or $T$ if none do.
:::

:::solution
```python
import networkx as nx

def critical(tasks):
    G = nx.DiGraph()
    for t, (d, pre) in tasks.items():
        G.add_node(t)
        G.add_edges_from((p, t) for p in pre)
    order = list(nx.topological_sort(G))
    es, ef = {}, {}
    for t in order:
        es[t] = max((ef[p] for p in G.predecessors(t)), default=0)
        ef[t] = es[t] + tasks[t][0]
    T = max(ef.values())
    ls = {}
    for t in reversed(order):
        lf = min((ls[s] for s in G.successors(t)), default=T)
        ls[t] = lf - tasks[t][0]
    return T, sorted(t for t in order if ls[t] == es[t])
```
The forward pass gives the earliest times and $T$; the backward pass, starting every
sink at $T$, gives the latest times. Equality of earliest and latest start means zero slack.
In the third test, both tasks finish at $T = 1$ with nothing to wait for, so neither can
slip: both are critical.
:::
:::

:::exercise [hard] Probability of meeting a deadline
Write `p_on_time(tasks, deadline, sigma, n=20000, seed=0)` that simulates `n` plans. In each,
every task's duration is its estimate times an independent factor drawn from a lognormal
distribution with $\mu = 0$ and the given `sigma` (so the median factor is 1). Return the
fraction of simulated plans that finish at or before `deadline`, rounded to 3 places. With
`sigma == 0` the result must be exactly 1.0 or 0.0.

```python starter
import numpy as np

def p_on_time(tasks, deadline, sigma, n=20000, seed=0):
    # your code here
    pass
```

```python tests
t = {"a": (2, []), "b": (3, ["a"]), "c": (1, ["a"]), "d": (2, ["b", "c"])}
assert p_on_time(t, 7, 0.0) == 1.0
assert p_on_time(t, 6.9, 0.0) == 0.0
p = p_on_time({"x": (10, [])}, 10, 0.3)
assert abs(p - 0.5) < 0.02, f"a single task meets its median estimate half the time, got {p}"
two = p_on_time({"x": (10, []), "y": (10, [])}, 10, 0.3)
assert abs(two - 0.25) < 0.02, f"merge bias: two independent parallel tasks, both on time about 1/4, got {two}"
q = p_on_time(t, 7, 0.3)
assert 0.3 < q < 0.5, f"merges make the deterministic plan unlikely, got {q}"
```

:::hint
Find a topological order once. Draw all factors at once with
`rng.lognormal(0, sigma, size=(n, len(order)))`, then for each simulation do the forward
pass. A vectorised version keeps an array of finish times per task across all `n` runs:
`ef[t] = np.maximum.reduce([ef[p] for p in pre]) + d * factor[:, i]`.
:::

:::solution
```python
import numpy as np
import networkx as nx

def p_on_time(tasks, deadline, sigma, n=20000, seed=0):
    G = nx.DiGraph()
    for t, (d, pre) in tasks.items():
        G.add_node(t)
        G.add_edges_from((p, t) for p in pre)
    order = list(nx.topological_sort(G))
    rng = np.random.default_rng(seed)
    factor = rng.lognormal(0.0, sigma, size=(n, len(order)))
    ef = {}
    for i, t in enumerate(order):
        d, pre = tasks[t]
        start = np.zeros(n)
        for p in pre:
            start = np.maximum(start, ef[p])
        ef[t] = start + d * factor[:, i]
    finish = np.zeros(n)
    for t in order:
        finish = np.maximum(finish, ef[t])
    return round(float(np.mean(finish <= deadline + 1e-9)), 3)
```
Vectorising across simulations makes 20,000 runs instant. The tests show merge bias in
its purest form: one task meets its median estimate half the time, but a step that waits
for two independent such tasks is on time only a quarter of the time, although each
estimate is unbiased. The small tolerance `1e-9` makes the `sigma == 0` case exact despite
floating-point sums.
:::
:::

:::exercise [hard] Draft a three-year programme
You are starting a three-year postdoctoral fellowship. Choose a field you know (or the
learned-storage example from this lesson) and write: (a) a vision sentence; (b) three aims,
each resting on a different assumption, with the assumption named; (c) for each aim, one or
two projects with a duration estimate as $(a, m, b)$ months; (d) the dependency graph in
words and the critical path; (e) a backward plan from an application deadline 26 months
in, saying which results must be public by then; (f) two pre-committed decision points
where you would drop or reshape an aim.

:::hint
Make aim 1 a measurement or understanding aim that produces something reusable early (a
dataset, a tool, an oracle study). It de-risks the others and gives you a result to show
by month 12.
:::

:::solution
A model answer, abbreviated.

**(a) Vision.** *Storage systems that learn their workload without ever being worse than
the heuristic they replace.*

**(b) Aims and their assumptions.**
1. *Measure the gap.* Assumes fixed heuristics leave substantial room on real workloads.
2. *Safe learned components.* Assumes a learned policy plus a fallback can capture that room
   without large overheads.
3. *Theory of when.* Assumes the oracle gap can be predicted from cheap workload statistics.

**(c) Projects (a, m, b in months).**
- 1a oracle study on 12 workloads (2, 3, 6); 1b open trace collection (3, 4, 8).
- 2a learned admission with fallback (4, 6, 10); 2b learned per-block compression (4, 6, 12).
- 3a predicting the oracle gap from workload statistics (3, 5, 10).

**(d) Dependencies.** 1a needs the traces from 1b only for its last six workloads, so it
starts at once with public traces. 2a and 2b need 1a's gap results (where to aim). 3a needs
1a and at least one of 2a or 2b. Critical path: 1a → 2a → 3a → final write-up, about 3 + 6
+ 5 + 2 = 16 months at the most-likely values; with PERT means and overruns, plan for 20 to
22.

**(e) Backwards from month 26.** Applications are judged on public work. By month 22:
1a as a preprint (planned month 5 with large slack), 1b released with a short paper (month 9),
and 2a as a preprint (planned month 14, 80th percentile month 18). 3a can appear in the
application as a research plan with preliminary results.

**(f) Decision points.** Month 4: if the oracle gains less than 5% on most workloads, drop
aim 2's compression project and redirect to measurement (why are heuristics so good?), which
is itself publishable. Month 12: if 2a's fallback costs more than half of the gain, reshape
aim 2 around cheaper guarantees (for example, offline verification) before starting 2b.

The structure matters more than the topic: aims with different assumptions, a reusable
early output, a critical path you can name, evidence timed to the application clock, and
exits decided in advance.
:::
:::

:::summary
- A **research programme** is a tree (vision, aims, projects, papers) whose parts **compound**, rest on **different assumptions**, and tell **one story**.
- Schedule it as a **dependency graph**: a forward and a backward pass give earliest and latest times, **slack**, and the **critical path**; only critical work shortens the plan.
- Estimates are optimistic (the **planning fallacy**); use **three-point (PERT) estimates** and **Monte Carlo** simulation, watch for **merge bias**, plan with the median and promise the 80th percentile.
- **Little's law**, $L = \lambda W$: throughput needs several projects in flight, staggered across phases; shortening $W$ beats starting more.
- Plan **backwards** from career transitions: applications close 9 to 15 months before start dates and are judged on public work, so key results must be out a year or more ahead.
- Keep the plan alive with a weekly review, a research log and a quarterly programme review where you apply your exit thresholds.
:::
