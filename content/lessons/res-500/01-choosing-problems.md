---
title: "Choosing problems"
minutes: 110
objectives:
  - "Explain what changes when you choose problems for yourself rather than receive them, and test an idea for taste, leverage and independence"
  - "Map a field from its citation graph to find topics that are growing and pairs of topics that rarely talk to each other"
  - "Turn a gap into competing, falsifiable hypotheses with predictions that tell them apart"
  - "Choose the first experiment by its expected information gain per week"
  - "Decide in advance when to persist and when to quit, using a simple Bayesian model of repeated failure"
---

In your first research projects someone usually handed you the question. Your adviser had
a hunch, a dataset and a deadline, and your job was to make it work. At some point that
stops. A fellowship application asks for *your* research agenda; a postdoc interview asks
what you will do that your adviser would not; a new faculty member has a lab, a budget and
no one to say what to work on. The previous module (res-400, *Finding good problems*) gave
you the vocabulary: importance, feasibility, novelty, fit and testability, the
feasibility–interest map, the Heilmeier questions and portfolios. This lesson is about the
harder, later skill: finding problems that are *yours*, seeing where a field is going from
its structure, turning a gap into hypotheses sharp enough to fail, choosing the experiment
that teaches you most, and knowing when to stop.

## From good problems to your problems

A problem can be important, feasible and novel and still be a poor choice *for you*. When
you choose for yourself, three further questions matter.

**Taste** is the ability to tell, before the work is done, which results would matter. It
is learned, mostly by reading the history of your field and asking why some papers
lasted and others vanished. Two habits build it quickly. First, for every paper you
admire, write one sentence on *why it mattered*: it opened a door, it killed a bad idea,
it made something a thousand times cheaper. Second, keep a list of results that
*surprised* you; surprise is where your current model of the field is wrong, and your
model being wrong is where problems are.

**Leverage** asks how much you gain per unit of effort, compared with anyone else. You
have leverage when you hold something unusual: a dataset, an instrument, a skill from
another field, access to practitioners, a tool you built. Richard Hamming, in *You and
Your Research* (1986), observed that people who kept their office doors open heard about
problems others did not; the modern version is that people who build tools, talk to users
and cross fields see problems first. A problem where you have no leverage is a race
against people who do.

**Independence** is the test that matters most at the transition from student to
researcher: *would this problem exist in your career if your adviser vanished tomorrow?*
A fellowship or hiring panel reads your plans looking for this. It does not mean breaking
with your past work; the best independent agendas usually grow out of it, but in a
direction the old group is not going.

| Question | A weak answer | A strong answer |
|---|---|---|
| Why does it matter? | "No one has done it." | "If it works, every system of type X can drop step Y." |
| Why you? | "I am interested in it." | "I built the only open tracer that records Z." |
| Why now? | "It is a hot topic." | "Hardware W made the old impossibility argument obsolete in 2023." |
| Why is it yours? | "My adviser suggested it." | "It follows from my thesis result, in a direction my old group is not pursuing." |

:::note Weinberg's advice to students
The physicist Steven Weinberg's short essay *Four golden lessons* (2003) gives advice that
transfers to any field: no one knows everything, and you do not need to; aim for the
**messes**, where the field is confused, because that is where creative work is possible;
forgive yourself for wasting time, because much research time is wasted by nature; and
learn the history of your subject, so you know which problems mattered. The second point
is the opposite of an instinct many students have, to wait until a field is tidy before
entering it.
:::

## Mapping a field from its citation graph

The previous module treated the literature as a graph to *read* (snowballing, PageRank,
co-citation). At this level you use the same graph to *see the shape of a field*: which
topics exist, which are growing, and which pairs of topics rarely cite each other. A pair
of large, active topics that hardly talk is a **structural hole**: a place where ideas from
one side have not yet been tried on the other. The sociologist Ronald Burt's book
*Structural Holes: The Social Structure of Competition* (1992) introduced the term for
social networks, and it transfers well to literatures.

Real maps are built from bibliographic databases. Here we generate a synthetic field of four
topics, where each new paper cites earlier ones, mostly within its own topic and
preferentially well-cited papers (so the graph has the skewed, "rich get richer" shape real
citation graphs have). One pair of topics has been built to almost never cite each other.

```python run
import numpy as np, networkx as nx
from collections import Counter

rng = np.random.default_rng(7)
topics = ["caching", "learned indexes", "compression", "GPU kernels"]
start = {"caching": 2008, "learned indexes": 2018, "compression": 2008, "GPU kernels": 2012}

G = nx.DiGraph()          # edge u -> v means "paper u cites paper v"
pid = 0
for year in range(2008, 2026):
    for t in topics:
        if year < start[t]:
            continue
        growth = 3 if t == "learned indexes" else 1
        for _ in range(int(3 + 0.4 * (year - start[t]) * growth)):
            G.add_node(pid, year=year, topic=t)
            older = [p for p in G if G.nodes[p]["year"] < year]
            if older:
                w = []
                for p in older:
                    tp = G.nodes[p]["topic"]
                    affinity = 1.0 if tp == t else 0.08
                    if {tp, t} == {"learned indexes", "compression"}:
                        affinity = 0.005               # the hidden structural hole
                    w.append(affinity * (1 + G.in_degree(p)))
                w = np.array(w) / sum(w)
                for q in rng.choice(older, size=min(8, len(older)), replace=False, p=w):
                    G.add_edge(pid, int(q))
            pid += 1

topic = nx.get_node_attributes(G, "topic")
year = nx.get_node_attributes(G, "year")
print(G.number_of_nodes(), "papers,", G.number_of_edges(), "citations")
print("papers per topic:", dict(Counter(topic.values())))
```

Real databases do not label each paper's topic. **Community detection** recovers groups of
densely connected papers; the Louvain method (Blondel and colleagues, *Fast unfolding of
communities in large networks*, 2008) is the usual first choice. We check that it recovers
the hidden topics:

```python run
import numpy as np, networkx as nx
from collections import Counter
from networkx.algorithms.community import louvain_communities

# (rebuild the same synthetic field so this block runs on its own)
rng = np.random.default_rng(7)
topics = ["caching", "learned indexes", "compression", "GPU kernels"]
start = {"caching": 2008, "learned indexes": 2018, "compression": 2008, "GPU kernels": 2012}
G = nx.DiGraph(); pid = 0
for year in range(2008, 2026):
    for t in topics:
        if year < start[t]:
            continue
        for _ in range(int(3 + 0.4 * (year - start[t]) * (3 if t == "learned indexes" else 1))):
            G.add_node(pid, year=year, topic=t)
            older = [p for p in G if G.nodes[p]["year"] < year]
            if older:
                w = [(1.0 if G.nodes[p]["topic"] == t else
                      0.005 if {G.nodes[p]["topic"], t} == {"learned indexes", "compression"} else 0.08)
                     * (1 + G.in_degree(p)) for p in older]
                w = np.array(w) / sum(w)
                for q in rng.choice(older, size=min(8, len(older)), replace=False, p=w):
                    G.add_edge(pid, int(q))
            pid += 1
topic = nx.get_node_attributes(G, "topic")

for i, c in enumerate(sorted(louvain_communities(G.to_undirected(), seed=1), key=len, reverse=True)):
    print(f"community {i}: {len(c):3d} papers, labels {Counter(topic[p] for p in c).most_common(2)}")
```

Each community is almost pure, so on this graph the structure alone finds the topics. On
real data the match is rougher, and you name each community by reading its most cited
papers.

Now the two measurements that matter for choosing problems. **Growth**: compare the number
of papers in the last three years with the three before. **Cross-citation**: for each pair
of topics, compare the observed citations between them with what you would **expect** if
citations ignored topic. If topic $a$ makes $\text{out}_a$ citations and topic $b$ receives
$\text{in}_b$, of $E$ citations in all, then by chance

$$ \mathbb{E}[n_{a\to b}] = \frac{\text{out}_a \cdot \text{in}_b}{E}, \qquad
   \text{ratio}_{ab} = \frac{n_{a\to b} + n_{b \to a}}{\mathbb{E}[n_{a\to b}] + \mathbb{E}[n_{b\to a}]}. $$

A ratio near 1 means the two topics cite each other as much as chance predicts; a ratio
near 0 means a wall between them.

:::example Finding a structural hole
**Problem.** In the synthetic field, which pair of topics is the most promising place to
look for a transfer of ideas?

**Plan.** Compute growth for each topic and the observed-to-expected ratio for each pair.
A good candidate pairs two **active** topics (both growing, both large) with a **very low**
ratio. A low ratio between a dead topic and anything is not an opportunity; it is a
graveyard.

**Solution.**

```python run
import numpy as np, networkx as nx, itertools
from collections import Counter

rng = np.random.default_rng(7)
topics = ["caching", "learned indexes", "compression", "GPU kernels"]
start = {"caching": 2008, "learned indexes": 2018, "compression": 2008, "GPU kernels": 2012}
G = nx.DiGraph(); pid = 0
for year in range(2008, 2026):
    for t in topics:
        if year < start[t]:
            continue
        for _ in range(int(3 + 0.4 * (year - start[t]) * (3 if t == "learned indexes" else 1))):
            G.add_node(pid, year=year, topic=t)
            older = [p for p in G if G.nodes[p]["year"] < year]
            if older:
                w = [(1.0 if G.nodes[p]["topic"] == t else
                      0.005 if {G.nodes[p]["topic"], t} == {"learned indexes", "compression"} else 0.08)
                     * (1 + G.in_degree(p)) for p in older]
                w = np.array(w) / sum(w)
                for q in rng.choice(older, size=min(8, len(older)), replace=False, p=w):
                    G.add_edge(pid, int(q))
            pid += 1
topic = nx.get_node_attributes(G, "topic"); year = nx.get_node_attributes(G, "year")

print("growth (2023-25 vs 2020-22):")
for t in topics:
    recent = sum(1 for p in G if topic[p] == t and year[p] >= 2023)
    before = sum(1 for p in G if topic[p] == t and 2020 <= year[p] < 2023)
    print(f"  {t:16s} {before:3d} -> {recent:3d}  x{recent / before:.2f}")

obs = Counter((topic[u], topic[v]) for u, v in G.edges)
out = Counter(topic[u] for u, _ in G.edges)
inn = Counter(topic[v] for _, v in G.edges)
E = G.number_of_edges()
print("\ncross-citation, observed / expected:")
rows = []
for a, b in itertools.combinations(topics, 2):
    o = obs[(a, b)] + obs[(b, a)]
    e = (out[a] * inn[b] + out[b] * inn[a]) / E
    rows.append((o / e, a, b, o, e))
for r, a, b, o, e in sorted(rows):
    print(f"  {a:16s} {b:16s} {o:4d} vs {e:6.1f}  ratio {r:.3f}")
```

1. Every topic is growing, and learned indexes fastest (about x1.7 in three years).
2. Most pairs have ratios between 0.3 and 0.8: topics cite themselves more than chance,
   which is normal.
3. Learned indexes and compression stand out at about 0.05: ten citations where chance
   predicts about 220. Both are large and active.

**Check.** This is a *lead*, not a result. Before you treat it as a problem, read the ten
papers that do cross the wall: they may show that the transfer was tried and failed for a
good reason. If they do not, a question such as *"can a learned model of the data
distribution, as used by learned indexes, choose compression schemes per block?"* has the
marks of a good problem: two active communities, few people who know both, and a clear
first experiment.
:::

:::aside Bursts and sleeping beauties
Two more signals are worth knowing. A **burst** is a sudden rise in how often a term or
paper is cited, a sign that a field has found something; Jon Kleinberg's *Bursty and
Hierarchical Structure in Streams* (2002) gives the standard detector. A **sleeping beauty**
is a paper ignored for years and then suddenly cited heavily, usually because a new
capability made it relevant (Ke, Ferrara, Radicchi and Flammini, *Defining and identifying
Sleeping Beauties in science*, 2015). Old papers that are waking up are a good place to
look for problems whose time has come.
:::

## From a gap to hypotheses

A gap is not yet a problem, and a problem is not yet a study. The bridge is a
**hypothesis**: a definite, testable statement about how the world is, which makes
**predictions** that could turn out false. "Learned models could help compression" is a
hope; "on blocks whose value distribution is predictable from the previous block, a model
that selects the encoding per block reduces size by at least 10% at equal decode speed" is
a hypothesis, because a measurement could show it to be false.

A hypothesis is **falsifiable** when some possible observation would contradict it. Karl
Popper's *The Logic of Scientific Discovery* (1959 in English) made falsifiability the mark
of an empirical claim. In practice you want more than falsifiability: you want hypotheses
that **compete**. John Platt's essay *Strong Inference* (1964) argued that fields move
fastest when researchers routinely:

1. devise **alternative hypotheses** for an observation;
2. devise a **crucial experiment** whose possible outcomes exclude one or more of them;
3. carry it out cleanly; and
4. repeat, refining the hypotheses that survive.

The key word is *alternative*. A single favourite hypothesis invites confirmation bias:
every result seems to fit it. With three rivals on the table, you are forced to ask which
result would tell them apart.

:::definition Hypothesis, prediction, crucial experiment
- A **hypothesis** states a mechanism or relationship ("accuracy drops because the input
  distribution drifts").
- A **prediction** is what the hypothesis says you will observe in a specific experiment
  ("retraining weekly recovers most of the lost accuracy").
- A **crucial experiment** is one where rival hypotheses predict *different* outcomes, so
  the result shifts belief between them.
:::

Suppose you deploy a learned cache-admission model and its hit rate decays over a month.
Three rivals explain it:

| Hypothesis | Mechanism | Prediction for "retrain weekly" | Prediction for "double the data" |
|---|---|---|---|
| H1 drift | the request distribution changes | large gain | small gain |
| H2 too little data | the model is under-trained | small gain | large gain |
| H3 weak features | the inputs cannot predict reuse | small gain | small gain |

Both experiments are informative, but neither separates all three: a small gain from
retraining is consistent with H2 *and* H3. That is the normal situation, and it is why you
want a way to *compare* experiments before you run them.

## Choosing the first experiment: information per week

Treat your uncertainty as probabilities. Put a **prior** $P(H_i)$ on each hypothesis
(an honest guess). For an experiment with outcomes $o$, write the **likelihood** $P(o \mid
H_i)$: how probable each outcome is if $H_i$ were true. After seeing $o$, Bayes' rule gives
the **posterior**

$$ P(H_i \mid o) = \frac{P(o \mid H_i)\,P(H_i)}{\sum_k P(o \mid H_k)\,P(H_k)}. $$

How uncertain you are is measured by **entropy**, in bits:
$H(P) = -\sum_i P(H_i)\log_2 P(H_i)$. Three equally likely hypotheses have entropy
$\log_2 3 \approx 1.58$ bits; certainty has entropy 0. The **expected information gain**
(EIG) of an experiment is how much it is expected to reduce entropy, averaged over its
possible outcomes:

$$ \text{EIG} = H(\text{prior}) - \sum_o P(o)\, H(\text{posterior} \mid o),
   \qquad P(o) = \sum_i P(o \mid H_i) P(H_i). $$

An experiment with two outcomes can never yield more than 1 bit; one with three outcomes
can yield up to $\log_2 3$. Divide by its cost and you can rank experiments by **bits per
week**. This idea, choosing experiments to maximise expected information, is **Bayesian
experimental design**; Dennis Lindley's *On a Measure of the Information Provided by an
Experiment* (1956) is the classic source.

:::example Which experiment first?
**Problem.** You hold priors H1 drift 0.40, H2 too little data 0.35, H3 weak features 0.25.
Four candidate experiments, with your honest likelihoods and costs:

1. *Retrain weekly vs monthly* (2 weeks).
2. *Double the training data* (6 weeks, because the data must be collected).
3. *Oracle features*: give the model the true future reuse distance as an input (3 weeks).
   If even that barely helps, the features are not the problem.
4. *Learning curves by week*: plot the model's accuracy on each week of held-out data as a
   function of when it was trained (1 week, using existing logs). Drift predicts accuracy
   that *rises then falls* with the age of the training data; too little data predicts a
   curve that keeps *rising* as more weeks are added; weak features predict a *flat*,
   low curve.

Which should you run first?

**Plan.** Compute EIG and bits per week for each.

**Solution.**

```python run
import numpy as np

def entropy(p):
    p = np.asarray(p, float)
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())

prior = np.array([0.40, 0.35, 0.25])       # H1 drift, H2 data, H3 features
experiments = {   # name: (outcomes, P(outcome | H) with one row per hypothesis, weeks)
    "retrain weekly vs monthly": (["big", "small"], [[0.85, 0.15], [0.30, 0.70], [0.20, 0.80]], 2),
    "double the training data":  (["big", "small"], [[0.30, 0.70], [0.80, 0.20], [0.30, 0.70]], 6),
    "oracle features":           (["big", "small"], [[0.25, 0.75], [0.30, 0.70], [0.90, 0.10]], 3),
    "learning curves by week":   (["rise-fall", "flat", "rise"],
                                  [[0.8, 0.1, 0.1], [0.1, 0.2, 0.7], [0.1, 0.7, 0.2]], 1),
}

print(f"prior entropy: {entropy(prior):.3f} bits\n")
for name, (outcomes, L, weeks) in experiments.items():
    L = np.array(L)
    p_out = prior @ L                       # P(o) for each outcome
    expected_h = 0.0
    for j, o in enumerate(outcomes):
        post = prior * L[:, j] / p_out[j]
        expected_h += p_out[j] * entropy(post)
    eig = entropy(prior) - expected_h
    print(f"{name:27s} EIG {eig:.3f} bits   {weeks} wk   {eig / weeks:.3f} bits/week")
```

1. The cheap learning-curve study gives the most information (about 0.51 bits) *and* is the
   cheapest, so it wins by a factor of four per week.
2. Among the classic interventions, retraining weekly is best per week; doubling the data
   is informative but slow.
3. The oracle experiment mainly tests H3, the least likely hypothesis, so it is worth less
   now; it might be the right *second* experiment.

**Check.** The winner has three outcomes, each favoured by a different hypothesis: that is
what a crucial experiment looks like. EIG is never negative and never exceeds
$\log_2(\text{number of outcomes})$; all four values respect that. The likelihoods are
judgements, and you should see how the ranking changes if they move: if it flips under
small changes, either experiment is a reasonable first step.
:::

The lesson generalises beyond the numbers: **measure before you intervene**. Cheap
observational studies of an existing system (logs, learning curves, profiles) often
separate hypotheses better than expensive interventions, because they show *how* the system
fails, not just *whether* one fix helps.

## Scoping, persistence and quitting

A good problem comes in sizes. Write it as a **ladder of questions**, from the smallest
result worth sharing to the largest you can imagine:

```text
rung 4  thesis / programme   "a theory of when learned components beat fixed heuristics in storage systems"
rung 3  strong paper         "learned per-block compression that adapts online, evaluated on 12 workloads"
rung 2  workshop paper       "an oracle study: how much could per-block selection gain on 12 workloads?"
rung 1  internal note        "per-block value distributions are predictable from the previous block"
```

Each rung should be **publishable or decisive on its own**, and each should make the next
one cheaper. Rung 1 can kill the whole ladder in two weeks; that is a feature.

Then comes the hardest judgement in research: **when to stop**. Two biases pull in
opposite directions. The **sunk-cost fallacy** keeps you on a dead project because of what
you have already spent; impatience makes you abandon a good one in the confusing middle
(Alon's "cloud"). A small model helps you think. Suppose your prior that an idea can work
is $p_0$, and if it can work, each serious attempt succeeds with probability $q$. After
$n$ failed attempts,

$$ p_n = \frac{p_0 (1-q)^n}{p_0 (1-q)^n + (1 - p_0)}. $$

```python run
p0, q = 0.5, 0.3          # 50% prior that the idea can work; 30% per attempt if it can
for n in range(0, 11):
    pn = p0 * (1 - q) ** n / (p0 * (1 - q) ** n + (1 - p0))
    bar = "#" * int(40 * pn)
    print(f"after {n:2d} failures: P(idea can work) = {pn:.2f} {bar}")
```

Two lessons fall out. First, belief should fall steadily with each honest failure, not
stay flat because you are attached, and not collapse after one bad week. Second, the rate
depends on $q$: if each attempt is a weak test (small $q$), failures tell you little, and
the cure is to design **stronger attempts**, not more of them. Decide your threshold in
advance ("below 0.15, I switch to the backup project") and write it down next to the kill
criterion from res-400.

Scooping deserves a word too. Finding that someone has just published your idea feels like
failure; usually it is evidence that the problem was good. Read their paper closely, ask
what they did *not* do (other workloads, a theory, a negative case), and move to the next
rung of your ladder. Only an exact duplicate with nothing left to add is a reason to stop.

:::warning Common mistakes
1. **Confusing a topic with a problem.** "Learned compression" is a topic. A problem has a
   question, a way to answer it and a result that could be wrong.
2. **One hypothesis only.** Without rivals every result seems to confirm your favourite.
   Write down at least two others before your first experiment.
3. **Reading a gap as an opportunity without checking why it exists.** A low
   cross-citation ratio may mean the transfer was tried and failed, or that the two
   communities answer different questions. Read the papers that cross the wall.
4. **Choosing experiments by how impressive they look.** The best first experiment is
   often a cheap observational one with several outcomes that rivals predict differently.
5. **No pre-committed exit.** Without a written threshold, the sunk-cost fallacy decides
   for you. Decide when you will stop before you are tired and attached.
6. **Mistaking weak tests for strong evidence.** Ten failures of an attempt that could not
   have succeeded tell you nothing; design attempts with a high chance of working *if the
   idea is right*.
:::

:::quiz Quick check
- q: "In a citation graph, two large, growing topics cite each other at 5% of the rate expected by chance. What is the best next step?"
  options: ["Start building a method that combines them immediately", "Read the few papers that do cite across the gap, to see whether the transfer was tried and why it stopped", "Ignore it: a low ratio means the topics are unrelated", "Count the gap as a result and write it up"]
  answer: B
  solution: |
    1. A low observed/expected ratio is a lead: it shows the two communities rarely interact.
    2. It does not say why. The transfer might have been tried and failed, or the topics might answer different questions.
    3. The papers that do cross the gap are the cheapest evidence, so reading them comes first: **B**.
    4. A skips the check; C over-interprets the ratio; D treats a lead as a result.
- q: "Three hypotheses are equally likely. An experiment has two possible outcomes. What is the largest expected information gain it can give?"
  options: ["1 bit", "1.58 bits", "0.5 bits", "3 bits"]
  answer: A
  solution: |
    1. Expected information gain equals the mutual information between the outcome and the hypothesis.
    2. It cannot exceed the entropy of the outcome, which for two outcomes is at most $\log_2 2 = 1$ bit: **A**.
    3. 1.58 bits is the whole prior entropy; removing all of it would need at least three outcomes. 0.5 and 3 bits are not bounds that follow from anything.
- q: "Which of these are hypotheses in the lesson's sense (definite, testable claims that could be shown false)? Select all that apply."
  type: multi
  options: ["Machine learning could be useful for compression.", "On predictable blocks, per-block encoding selection cuts size by at least 10% at equal decode speed.", "Hit rate decays because the request distribution changes, so weekly retraining recovers most of the loss.", "Our system is better."]
  answer: [B, C]
  solution: |
    1. B names a population (predictable blocks), a quantity (size), a threshold (10%) and a condition (equal decode speed): a measurement could refute it.
    2. C states a mechanism and a prediction that could fail.
    3. A is a hope: no observation could show it false. D has no quantity, comparison or condition.
    4. So the answer is **B and C**.
- q: "Prior 0.5 that an idea can work; if it can, each attempt succeeds with probability 0.5. After two honest failures, what is the probability the idea can work?"
  options: ["0.25", "0.2", "0.5", "0.125"]
  answer: B
  solution: |
    1. $p_0(1-q)^2 = 0.5 \times 0.25 = 0.125$.
    2. Divide by $0.125 + (1 - 0.5) = 0.625$: $0.125 / 0.625 = 0.2$, so **B**.
    3. A is $(1-q)^2$ without the prior; C ignores the evidence; D forgets to normalise.
:::

## Exercises

:::exercise [easy] Entropy in bits
Write `entropy(ps)` returning the entropy in bits of a probability distribution given as a
list. Terms with probability 0 contribute 0. Round to 4 decimal places.

```python starter
import math

def entropy(ps):
    # your code here
    pass
```

```python tests
assert entropy([0.5, 0.5]) == 1.0
assert entropy([1.0, 0.0, 0.0]) == 0.0, "certainty has zero entropy; skip the zeros"
assert entropy([0.25] * 4) == 2.0
assert entropy([1/3, 1/3, 1/3]) == 1.585
assert entropy([0.4, 0.35, 0.25]) == 1.5589
```

:::solution
```python
import math

def entropy(ps):
    return round(-sum(p * math.log2(p) for p in ps if p > 0), 4)
```
The limit of $p \log p$ as $p \to 0$ is 0, so skipping zero terms is not a hack; it is the
definition. Note that `-0.0` rounds to `-0.0`, which compares equal to `0.0`, so the
certainty test passes.
:::
:::

:::exercise [easy] Sharpen three claims
Rewrite each vague claim as a hypothesis with (a) a population or setting, (b) a measurable
quantity and a threshold, and (c) one observation that would refute it.

1. "Static types make programs more reliable."
2. "Our scheduler is good for interactive workloads."
3. "Large language models understand code."

:::solution
A model answer (many others are fine):

1. *Among open-source projects that migrated a module from an untyped to a statically typed
   language, the number of bug-fix commits per thousand lines in that module falls by at
   least 20% in the year after migration, compared with unmigrated modules of similar size
   and age in the same projects.* Refuted by: no difference, or an increase, in a
   pre-registered comparison of matched modules.
2. *Under a mix of one interactive task and eight batch tasks on four cores, our scheduler
   keeps the 99th-percentile response time of the interactive task below 20 ms, while the
   default scheduler exceeds 50 ms.* Refuted by: a 99th percentile above 20 ms in the same
   setting.
3. *On programs the model has not seen, it predicts the printed output of short
   deterministic functions at least as accurately when the variable names are replaced by
   random strings as when they are meaningful.* (If it "understands" semantics rather
   than matching surface patterns, renaming should not hurt.) Refuted by: a large drop in
   accuracy after renaming.

Each version names who or what is studied, what is measured and how much difference
counts. The third shows a useful trick: when a word like "understand" is vague, replace it
with a prediction that distinguishes it from a rival explanation (surface pattern matching).
:::
:::

:::exercise [medium] Bayes' rule over hypotheses
Write `posterior(prior, likelihoods)` where `prior` is a list of probabilities and
`likelihoods` is a list of $P(o \mid H_i)$ for the observed outcome. Return the posterior
as a list rounded to 4 decimal places. If the outcome has probability 0 under every
hypothesis, raise `ValueError`.

```python starter
def posterior(prior, likelihoods):
    # your code here
    pass
```

```python tests
assert posterior([0.5, 0.5], [0.8, 0.2]) == [0.8, 0.2]
assert posterior([0.4, 0.35, 0.25], [0.85, 0.3, 0.2]) == [0.6869, 0.2121, 0.101]
assert posterior([0.2, 0.8], [1.0, 0.0]) == [1.0, 0.0], "an outcome impossible under H2 rules it out"
try:
    posterior([0.5, 0.5], [0, 0])
    assert False, "should raise ValueError"
except ValueError:
    pass
```

:::solution
```python
def posterior(prior, likelihoods):
    joint = [p * l for p, l in zip(prior, likelihoods)]
    total = sum(joint)
    if total == 0:
        raise ValueError("observed outcome is impossible under every hypothesis")
    return [round(j / total, 4) for j in joint]
```
The numerator is the **joint** probability of hypothesis and outcome; dividing by their
sum (the probability of the outcome) normalises. An outcome impossible under all
hypotheses means your hypothesis set is incomplete: in research that is an important
discovery, not an error to hide, which is why the function refuses to return a number.
:::
:::

:::exercise [medium] Cross-citation ratios
Write `gap_ratios(edges, topic)` where `edges` is a list of `(citing, cited)` paper ids and
`topic` maps each id to a topic. For every unordered pair of **different** topics that
appear in `topic`, return the observed-to-expected ratio defined in the lesson, as a
dictionary keyed by `tuple(sorted((a, b)))`, rounded to 3 places. If the expected count is
0, the ratio is `None`.

```python starter
from collections import Counter
from itertools import combinations

def gap_ratios(edges, topic):
    # your code here
    pass
```

```python tests
topic = {1: "A", 2: "A", 3: "B", 4: "B", 5: "C"}
edges = [(2, 1), (4, 3), (3, 1), (4, 2), (5, 1), (5, 3)]
r = gap_ratios(edges, topic)
assert set(r) == {("A", "B"), ("A", "C"), ("B", "C")}
assert r[("A", "B")] == 0.857, r
assert r[("A", "C")] == 0.75, r
assert r[("B", "C")] == 1.5, r
assert gap_ratios([(1, 2)], {1: "A", 2: "A", 3: "Z"})[("A", "Z")] is None, "Z makes and receives no citations"
```

:::hint
Count citations by `(topic of citing, topic of cited)`, plus the total out-citations of
each topic and in-citations of each topic. For a pair $(a,b)$ the expected count is
$(\text{out}_a\,\text{in}_b + \text{out}_b\,\text{in}_a)/E$.
:::

:::solution
```python
from collections import Counter
from itertools import combinations

def gap_ratios(edges, topic):
    obs = Counter((topic[u], topic[v]) for u, v in edges)
    out = Counter(topic[u] for u, _ in edges)
    inn = Counter(topic[v] for _, v in edges)
    E = len(edges)
    result = {}
    for a, b in combinations(sorted(set(topic.values())), 2):
        o = obs[(a, b)] + obs[(b, a)]
        e = (out[a] * inn[b] + out[b] * inn[a]) / E if E else 0
        result[(a, b)] = round(o / e, 3) if e else None
    return result
```
Iterating over `combinations` of the **sorted** topic names produces each unordered pair
once, already as a sorted tuple. Check the test by hand, slowly, because counts in your
head are easy to get wrong. The citing papers are 2 (A), 4 (B), 3 (B), 4 (B), 5 (C) and
5 (C), so A makes 1 citation, B makes 3 and C makes 2. The cited papers are 1, 3, 1, 2, 1, 3,
so A receives 4, B receives 2 and C receives 0. For A–B the observed count is 2 (3→1 and
4→2) and the expected count is $(1\cdot2 + 3\cdot4)/6 = 2.33$, a ratio of 0.857. For B–C,
observed 1 (5→3), expected $(3\cdot0 + 2\cdot2)/6 = 0.67$, ratio 1.5. Papers in topic C
cite only, and are never cited: the asymmetry is why the expected count needs both
directions.
:::
:::

:::exercise [medium] How many failures before you switch?
Write `failures_before_switch(p0, q, threshold)` returning the smallest number of failed
attempts $n \ge 0$ after which $p_n$ (from the lesson) is **strictly below** `threshold`.
If `q` is 0, failures carry no information: return `None` unless `p0` is already below the
threshold (then 0).

```python starter
def failures_before_switch(p0, q, threshold):
    # your code here
    pass
```

```python tests
assert failures_before_switch(0.5, 0.3, 0.15) == 5
assert failures_before_switch(0.5, 0.5, 0.25) == 2
assert failures_before_switch(0.1, 0.3, 0.15) == 0, "already below the threshold"
assert failures_before_switch(0.5, 0.0, 0.15) is None, "weak tests never move belief"
assert failures_before_switch(0.9, 0.1, 0.15) == 38
```

:::hint
Loop $n = 0, 1, 2, \dots$, computing $p_n$, and stop at the first value below the threshold.
Handle `q == 0` first, or the loop never ends.
:::

:::solution
```python
def failures_before_switch(p0, q, threshold):
    if p0 < threshold:
        return 0
    if q == 0:
        return None
    n = 0
    while True:
        n += 1
        a = p0 * (1 - q) ** n
        if a / (a + 1 - p0) < threshold:
            return n
```
With $p_0 = 0.5$ and $q = 0.3$, belief passes 0.15 after five failures. With an
optimistic prior of 0.9 and weak attempts ($q = 0.1$) it takes 38: optimism plus weak tests
is the recipe for years on a dead project. The model's practical advice is to raise $q$,
designing attempts that would very probably work if the idea were right.
:::
:::

:::exercise [hard] Expected information gain
Write `eig(prior, L)` where `prior` is a list of $m$ probabilities and `L` is an $m \times k$
list of lists with `L[i][j]` $= P(o_j \mid H_i)$. Return the expected information gain in
bits, rounded to 4 places. Outcomes with $P(o_j) = 0$ contribute nothing. Then write
`best_first(prior, experiments)` where `experiments` maps a name to `(L, cost)`, returning
the name with the highest EIG per unit cost (ties broken by the alphabetically smaller name).

```python starter
import math

def eig(prior, L):
    # your code here
    pass

def best_first(prior, experiments):
    # your code here
    pass
```

```python tests
prior = [0.4, 0.35, 0.25]
assert eig(prior, [[0.85, 0.15], [0.3, 0.7], [0.2, 0.8]]) == 0.2671
assert eig(prior, [[0.8, 0.1, 0.1], [0.1, 0.2, 0.7], [0.1, 0.7, 0.2]]) == 0.5123
assert eig([0.5, 0.5], [[0.5, 0.5], [0.5, 0.5]]) == 0.0, "an outcome that ignores the hypothesis teaches nothing"
assert eig([0.5, 0.5], [[1, 0], [0, 1]]) == 1.0, "a perfect binary test gives one bit"
assert eig([0.5, 0.5], [[1, 0, 0], [0, 1, 0]]) == 1.0, "an impossible outcome adds nothing"
ex = {"curves": ([[0.8, 0.1, 0.1], [0.1, 0.2, 0.7], [0.1, 0.7, 0.2]], 1),
      "retrain": ([[0.85, 0.15], [0.3, 0.7], [0.2, 0.8]], 2),
      "oracle": ([[0.25, 0.75], [0.3, 0.7], [0.9, 0.1]], 3)}
assert best_first(prior, ex) == "curves"
ex["curves"] = (ex["curves"][0], 10)
assert best_first(prior, ex) == "retrain"
```

:::hint
Compute $P(o_j) = \sum_i P(H_i) L_{ij}$. For each outcome with $P(o_j) > 0$, the posterior
is $P(H_i) L_{ij} / P(o_j)$; add $P(o_j)$ times its entropy. EIG is the prior entropy minus
that sum. Round only at the end.
:::

:::solution
```python
import math

def _h(ps):
    return -sum(p * math.log2(p) for p in ps if p > 0)

def eig(prior, L):
    m, k = len(prior), len(L[0])
    expected = 0.0
    for j in range(k):
        pj = sum(prior[i] * L[i][j] for i in range(m))
        if pj == 0:
            continue
        post = [prior[i] * L[i][j] / pj for i in range(m)]
        expected += pj * _h(post)
    return round(_h(prior) - expected, 4)

def best_first(prior, experiments):
    scored = [(-eig(prior, L) / cost, name) for name, (L, cost) in experiments.items()]
    return min(scored)[1]
```
EIG equals the **mutual information** between hypothesis and outcome, which is why it is
zero when the likelihood rows are identical (the outcome does not depend on the hypothesis)
and at most the entropy of the outcome. Sorting by negative score and then by name gives
the required tie-break with a single `min`. Making the learning-curve study ten weeks long
drops it below retraining: cost matters as much as information.
:::
:::

:::exercise [hard] Strong inference on a gap
Take the structural hole from the worked example (learned indexes and compression rarely
cite each other). Write: (a) a one-sentence problem statement that passes the "why you, why
now" test for a fictional researcher of your choosing; (b) three competing hypotheses about
what would happen if a learned model of the data distribution chose a compression scheme
per block; (c) one crucial experiment with at least three possible outcomes, stating which
outcome each hypothesis predicts; (d) your priors and a rough judgement of the
likelihoods, and which outcome would make you abandon the idea.

:::hint
Good rivals usually differ in *where the benefit comes from* (or where it is lost): the
model predicts well and it pays; it predicts well but the overhead of switching schemes
eats the gain; it cannot predict better than a simple heuristic.
:::

:::solution
A model answer.

**(a) Problem.** *A researcher who built learned indexes during their doctorate, and has
since worked on a columnar database, asks: can the distribution models that learned indexes
already fit be reused to pick a compression scheme for each block, and when does that beat
the fixed heuristics databases use today?* Why them: they own both halves of the tool chain.
Why now: learned-index models are now cheap enough to fit per block.

**(b) Rivals.**
- **H1 useful prediction.** Per-block distributions are predictable, and choosing the
  scheme per block cuts size by 10% or more at equal decode speed.
- **H2 overhead dominates.** Prediction is good, but switching schemes block by block costs
  metadata and branch mispredictions that cancel the gain.
- **H3 heuristic suffices.** A one-line heuristic (look at the previous block's min, max
  and number of distinct values) chooses as well as the model.

**(c) Crucial experiment.** On 12 public columnar datasets, compare three choosers against
the best *single* scheme per column: an **oracle** that picks the best scheme for each block
with hindsight, the simple heuristic, and the model. Record size and decode time.
Outcomes:
1. *Oracle gains little (under 5%).* Predicted by H2-like worlds where blocks are similar,
   and it kills all three: there is no room.
2. *Oracle gains a lot; heuristic gets most of it.* Predicted by H3.
3. *Oracle gains a lot; model gets clearly more than the heuristic.* Predicted by H1.
4. *Oracle gains a lot in size but decode time rises.* Predicted by H2.

**(d) Priors and exit.** Priors H1 0.3, H2 0.3, H3 0.4 (simple heuristics often win in
systems). Outcome 3 is likely under H1 (0.7) and unlikely otherwise (0.1); outcome 2 is
likely under H3 (0.7). Abandon if outcome 1 occurs (no room), or if outcome 2 occurs and a
second dataset family repeats it. Run the oracle part first: it is a week of work and
decides whether the rest is worth doing.
:::
:::

:::summary
- Choosing for yourself adds three questions to res-400's five: **taste** (which results will matter), **leverage** (what you hold that others do not) and **independence** (would the problem be yours without your adviser).
- A citation graph shows a field's shape: **communities** are topics, **growth** shows momentum, and an observed-to-expected cross-citation ratio near 0 between two active topics marks a **structural hole** worth investigating, not yet a result.
- Turn a gap into **competing, falsifiable hypotheses** (Platt's strong inference) and look for a **crucial experiment** whose outcomes the rivals predict differently.
- Rank experiments by **expected information gain** per unit cost; cheap observational studies with several outcomes often win. Measure before you intervene.
- Scope a problem as a **ladder of rungs**, each publishable or decisive on its own.
- Belief should fall steadily with honest failures ($p_n$ formula); weak tests teach little, so design strong attempts and **pre-commit an exit threshold**.
:::
