---
title: "Finding and organising the literature"
minutes: 90
objectives:
  - "Model a body of research as a citation graph and query it with networkx"
  - "Find related work systematically by backward and forward snowballing"
  - "Rank and relate papers with citation counts, PageRank, co-citation and bibliographic coupling, and know the limits of each"
  - "Plan a reading order that respects prerequisites"
  - "Organise sources in a synthesis matrix and write a literature review organised by themes"
---

You have found one paper that is exactly on your topic. Its reference list has forty
entries, and a scholarly search engine says three hundred later papers cite it. Somewhere
in those 340 papers are the ten you must know, the one that already did your idea, and the
gap you could fill. Reading them all is impossible; searching with keywords alone misses
papers that use different words for the same thing. This lesson treats the literature as
what it is, a **graph** of papers connected by citations, and gives you systematic ways to
explore it, rank it, plan your reading and, finally, turn what you read into a literature
review that makes an argument.

## The literature is a graph

A **citation graph** has one node per paper and a directed edge $A \to B$ when paper $A$
cites paper $B$. Because papers usually cite only earlier work, edges mostly point back in
time, and the graph is nearly a **directed acyclic graph** (DAG). (Not quite: two preprints
can cite each other, which creates a cycle. We will handle that later.)

Two numbers describe a paper's place in the graph:

* its **out-degree**, the number of papers it cites (its reference list), and
* its **in-degree**, the number of papers that cite it (its **citation count**).

Here is a small synthetic field of fourteen papers, which the rest of the lesson explores.
The data are made up, but the shape (a few early foundational papers, a burst of follow-up
work, recent papers citing recent papers) is typical.

```python run
import networkx as nx

year = {"P01": 2012, "P02": 2013, "P03": 2014, "P04": 2015, "P05": 2016,
        "P06": 2016, "P07": 2017, "P08": 2018, "P09": 2018, "P10": 2019,
        "P11": 2020, "P12": 2021, "P13": 2022, "P14": 2023}
cites = {                                  # paper -> the papers it cites
    "P03": ["P01", "P02"],        "P04": ["P01", "P03"],
    "P05": ["P03", "P04"],        "P06": ["P01", "P02"],
    "P07": ["P04", "P05", "P06"], "P08": ["P05", "P07"],
    "P09": ["P03", "P06", "P07"], "P10": ["P07", "P08", "P09"],
    "P11": ["P05", "P07", "P10"], "P12": ["P08", "P10", "P11"],
    "P13": ["P07", "P11", "P12"], "P14": ["P09", "P10", "P12", "P13"],
}

G = nx.DiGraph()
for p, y in year.items():
    G.add_node(p, year=y)
for p, refs in cites.items():
    for r in refs:
        G.add_edge(p, r)                   # p cites r

print(G.number_of_nodes(), "papers,", G.number_of_edges(), "citations")
print("acyclic?", nx.is_directed_acyclic_graph(G))
for p in sorted(G, key=lambda p: (-G.in_degree(p), p))[:5]:
    print(f"{p} ({G.nodes[p]['year']}): cited {G.in_degree(p)} times, cites {G.out_degree(p)}")
```

In networkx, `G.successors(p)` gives the papers that `p` cites and `G.predecessors(p)`
gives the papers that cite `p`. Keep the direction straight: it is the most common source
of bugs in citation code.

## Snowballing: following the edges

**Keyword search** (typing terms into a scholarly search engine, a preprint server or a
bibliography database such as DBLP) is the usual way to find a starting set. Its weakness is
vocabulary: the same idea is called "learned index", "learned data structure" and
"model-based search" in different communities. Following citations does not depend on words.

**Snowballing** (a name popularised for software engineering research by Claes Wohlin's
2014 guidelines) grows a set of papers from a few **seed** papers:

* **Backward snowballing** follows a paper's reference list: what did it build on? In
  the graph, follow *successors*.
* **Forward snowballing** follows the papers that cite it: what came after? In the graph,
  follow *predecessors*. Scholarly search engines list "cited by" for this purpose.

You repeat for a few rounds, screening each new paper (with a first pass, as in the
previous lesson) before following its edges. Screening matters: without it, the set grows
until it is most of the field.

```python run
import networkx as nx
# Rebuild the 14-paper field from the first code block (each block runs on its own)
EDGES = ("03-01 03-02 04-01 04-03 05-03 05-04 06-01 06-02 07-04 07-05 07-06 08-05 08-07 "
         "09-03 09-06 09-07 10-07 10-08 10-09 11-05 11-07 11-10 12-08 12-10 12-11 "
         "13-07 13-11 13-12 14-09 14-10 14-12 14-13")
G = nx.DiGraph(("P" + a, "P" + b) for a, b in (e.split("-") for e in EDGES.split()))
YEARS = [2012, 2013, 2014, 2015, 2016, 2016, 2017, 2018, 2018, 2019, 2020, 2021, 2022, 2023]
nx.set_node_attributes(G, {f"P{i:02d}": y for i, y in enumerate(YEARS, 1)}, "year")

def snowball(G, seeds, depth, direction):
    """Papers reachable from the seeds in at most `depth` steps (seeds excluded)."""
    found, frontier = set(seeds), set(seeds)
    for _ in range(depth):
        new = set()
        for p in frontier:
            nbrs = G.successors(p) if direction == "backward" else G.predecessors(p)
            new |= set(nbrs)
        new -= found
        found |= new
        frontier = new
    return sorted(found - set(seeds))

print("backward, 1 round:", snowball(G, ["P10"], 1, "backward"))
print("backward, 2 rounds:", snowball(G, ["P10"], 2, "backward"))
print("forward, 1 round:", snowball(G, ["P10"], 1, "forward"))
print("forward, 2 rounds:", snowball(G, ["P10"], 2, "forward"))
```

From seed P10, one backward round finds its three references; a second finds the four
papers they build on. Forward, P10 is cited by P11, P12 and P14, and a second round adds
P13. This is a **breadth-first search** limited to a few levels, with a "found" set so no
paper is visited twice.

:::example Building a candidate set from one seed
**Problem.** You have found P10 and want a candidate reading list for the whole topic.
How many rounds of snowballing do you need before nothing new appears?

**Plan.** Snowball in *both* directions at once (follow successors and predecessors), and
count how many papers each round adds. Stop when a round adds nothing; this is called
**saturation**.

**Solution.**

```python run
import networkx as nx
# Rebuild the 14-paper field from the first code block (each block runs on its own)
EDGES = ("03-01 03-02 04-01 04-03 05-03 05-04 06-01 06-02 07-04 07-05 07-06 08-05 08-07 "
         "09-03 09-06 09-07 10-07 10-08 10-09 11-05 11-07 11-10 12-08 12-10 12-11 "
         "13-07 13-11 13-12 14-09 14-10 14-12 14-13")
G = nx.DiGraph(("P" + a, "P" + b) for a, b in (e.split("-") for e in EDGES.split()))
YEARS = [2012, 2013, 2014, 2015, 2016, 2016, 2017, 2018, 2018, 2019, 2020, 2021, 2022, 2023]
nx.set_node_attributes(G, {f"P{i:02d}": y for i, y in enumerate(YEARS, 1)}, "year")

def snowball_both(G, seed):
    found, frontier, r = {seed}, {seed}, 0
    while frontier:
        r += 1
        new = set()
        for p in frontier:
            new |= set(G.successors(p)) | set(G.predecessors(p))
        new -= found
        print(f"round {r}: {len(new)} new papers {sorted(new)}")
        found |= new
        frontier = new
    return found

total = snowball_both(G, "P10")
print("total found:", len(total), "of", G.number_of_nodes())
```

1. Round 1 adds P10's references and citers (six papers).
2. Round 2 adds the next layer (five papers).
3. Round 3 adds the two founding papers, P01 and P02.
4. Round 4 adds nothing new, so the set has **saturated**.

**Check.** In this small, well-connected field, three rounds reach all fourteen papers. In a real
field the set would keep growing, which is why you screen each paper before following its
edges, and why you stop following edges from papers that fail the screen. Saturation in a
*screened* snowball is a good sign that you have found the core of a topic.
:::

## Ranking papers: counts, rates and PageRank

Once you have a candidate set you need to rank it. Three common measures:

| Measure | Definition | Favours | Blind spot |
|---|---|---|---|
| **Citation count** | in-degree | old, foundational papers | recent papers have had no time to be cited |
| **Citations per year** | in-degree ÷ years since publication | papers attracting attention now | noisy for very recent papers |
| **PageRank** | a citation from an important paper counts for more | papers that important work builds on | still measures attention, not correctness |

**PageRank** (Brin and Page, 1998) imagines a reader who starts at a random paper, follows a
random reference with probability $\alpha$ (usually 0.85), and otherwise jumps to a random
paper. A paper's score is the long-run fraction of time the reader spends on it. In
symbols, with $N$ papers and $\mathrm{out}(q)$ the number of references of $q$,

$$ PR(p) = \frac{1-\alpha}{N} + \alpha \sum_{q \text{ cites } p} \frac{PR(q)}{\mathrm{out}(q)}, $$

with a small correction for papers that cite nothing.

```python run
import networkx as nx
# Rebuild the 14-paper field from the first code block (each block runs on its own)
EDGES = ("03-01 03-02 04-01 04-03 05-03 05-04 06-01 06-02 07-04 07-05 07-06 08-05 08-07 "
         "09-03 09-06 09-07 10-07 10-08 10-09 11-05 11-07 11-10 12-08 12-10 12-11 "
         "13-07 13-11 13-12 14-09 14-10 14-12 14-13")
G = nx.DiGraph(("P" + a, "P" + b) for a, b in (e.split("-") for e in EDGES.split()))
YEARS = [2012, 2013, 2014, 2015, 2016, 2016, 2017, 2018, 2018, 2019, 2020, 2021, 2022, 2023]
nx.set_node_attributes(G, {f"P{i:02d}": y for i, y in enumerate(YEARS, 1)}, "year")

pr = nx.pagerank(G, alpha=0.85)
now = 2024
rate = {p: G.in_degree(p) / max(1, now - G.nodes[p]["year"]) for p in G}

print("paper  year  cites  per-year  PageRank")
for p in sorted(G, key=lambda p: -pr[p]):
    print(f"{p}   {G.nodes[p]['year']}  {G.in_degree(p):5d}  {rate[p]:8.2f}  {pr[p]:8.3f}")
```

The three measures disagree. PageRank puts P01 first, ahead of P07, which has more
citations: the papers that cite P01 are themselves the base of everything else, so their
"votes" carry weight. Citations per year favours P07 (cited five times in seven years) and
lifts P12 (only two citations, but in three years) far above its PageRank, which is low
simply because few papers have had time to build on it.

:::warning Citation metrics are not quality
Citations measure **attention**, and attention has many causes: a paper can be cited
because it is wrong, because it is a convenient survey, because its authors are well
known, or because it is the standard dataset. Citation rates also differ hugely between
fields (a good theory paper may gather a fraction of the citations of a good machine
learning paper). Use the numbers to decide what to *look at*, never as a verdict on what
is *good*.
:::

## Finding neighbours: co-citation and bibliographic coupling

Two classic measures say how related two papers are, without reading them:

* **Co-citation** (Henry Small, 1973): the number of papers that cite *both*. If many
  later authors cite A and B together, readers think of them as related. It looks
  **forward** in time and can change as new papers appear.
* **Bibliographic coupling** (M. M. Kessler, 1963): the number of references A and B
  *share*. Two papers that build on the same work are probably about similar things. It
  looks **backward** and is fixed once both papers are published, so it works even for
  brand-new papers.

```python run
import networkx as nx
# Rebuild the 14-paper field from the first code block (each block runs on its own)
EDGES = ("03-01 03-02 04-01 04-03 05-03 05-04 06-01 06-02 07-04 07-05 07-06 08-05 08-07 "
         "09-03 09-06 09-07 10-07 10-08 10-09 11-05 11-07 11-10 12-08 12-10 12-11 "
         "13-07 13-11 13-12 14-09 14-10 14-12 14-13")
G = nx.DiGraph(("P" + a, "P" + b) for a, b in (e.split("-") for e in EDGES.split()))
YEARS = [2012, 2013, 2014, 2015, 2016, 2016, 2017, 2018, 2018, 2019, 2020, 2021, 2022, 2023]
nx.set_node_attributes(G, {f"P{i:02d}": y for i, y in enumerate(YEARS, 1)}, "year")

from itertools import combinations

def cocitation(G, a, b):
    return len(set(G.predecessors(a)) & set(G.predecessors(b)))

def coupling(G, a, b):
    return len(set(G.successors(a)) & set(G.successors(b)))

pairs = list(combinations(sorted(G), 2))
top_co = sorted(pairs, key=lambda ab: -cocitation(G, *ab))[:3]
top_bc = sorted(pairs, key=lambda ab: -coupling(G, *ab))[:3]
print("most co-cited:", [(a, b, cocitation(G, a, b)) for a, b in top_co])
print("most coupled: ", [(a, b, coupling(G, a, b)) for a, b in top_bc])
```

P01 and P02 are co-cited by two papers (they are the two founding papers); P03 and P06 share
two references (both build directly on P01 and P02). Many "related papers" features in
literature tools combine exactly these two signals with text similarity.

## Planning a reading order

Suppose P09 is the paper closest to your project. To understand it properly you need the
papers it builds on, and the papers *they* build on. Those are P09's **ancestors** in the
reading sense: in the graph, all nodes reachable by following references, which networkx
calls `descendants` (because the edges point from citer to cited).

A sensible reading order has two properties:

1. **Prerequisites first.** Read a paper only after the papers it cites (within your list).
   That is a **topological order** of the graph with edges reversed.
2. **Most relevant first** among the papers whose prerequisites are done, so that if you
   run out of time you have read what matters most.

Kahn's algorithm for topological sorting does both if you keep the "ready" papers in a
priority queue:

```python run
import networkx as nx
# Rebuild the 14-paper field from the first code block (each block runs on its own)
EDGES = ("03-01 03-02 04-01 04-03 05-03 05-04 06-01 06-02 07-04 07-05 07-06 08-05 08-07 "
         "09-03 09-06 09-07 10-07 10-08 10-09 11-05 11-07 11-10 12-08 12-10 12-11 "
         "13-07 13-11 13-12 14-09 14-10 14-12 14-13")
G = nx.DiGraph(("P" + a, "P" + b) for a, b in (e.split("-") for e in EDGES.split()))
YEARS = [2012, 2013, 2014, 2015, 2016, 2016, 2017, 2018, 2018, 2019, 2020, 2021, 2022, 2023]
nx.set_node_attributes(G, {f"P{i:02d}": y for i, y in enumerate(YEARS, 1)}, "year")

import heapq

relevance = {"P01": 0.3, "P02": 0.6, "P03": 0.4, "P04": 0.2, "P05": 0.5, "P06": 0.9,
             "P07": 0.8, "P08": 0.3, "P09": 0.95, "P10": 0.7, "P11": 0.4, "P12": 0.6,
             "P13": 0.5, "P14": 0.9}

def reading_plan(G, priority):
    waiting = {p: G.out_degree(p) for p in G}           # unread references
    ready = [(-priority[p], p) for p in G if waiting[p] == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        _, p = heapq.heappop(ready)                     # most relevant ready paper
        order.append(p)
        for citer in G.predecessors(p):                 # p was a prerequisite of citer
            waiting[citer] -= 1
            if waiting[citer] == 0:
                heapq.heappush(ready, (-priority[citer], citer))
    return order

needed = nx.descendants(G, "P09") | {"P09"}
print("to understand P09, read:", reading_plan(G.subgraph(needed), relevance))
```

Eight papers, in an order where each one's references come first, and where P06 (highly
relevant) jumps ahead of P03 as soon as it is allowed. Notice that this is *not* simply
sorting by year: P02 comes before P01 because it is more relevant and neither depends on
the other.

:::aside When the graph has cycles
If two preprints cite each other, Kahn's algorithm stalls: each waits for the other. The fix
is to collapse each **strongly connected component** (a set of papers that can all reach
each other along citations) into one node, giving the **condensation**, which is always a
DAG. Read each component's papers together, then carry on. networkx provides
`nx.condensation(G)`, whose nodes carry a `members` attribute. You will implement this in
the last coding exercise.
:::

## From a pile of papers to a literature review

A **literature review** (the "related work" section of a paper, a chapter of a thesis, or a
stand-alone survey) is not a list of summaries. A list reads "Smith did X. Jones did Y. Lee
did Z." A review makes an **argument**: here are the main approaches, here is how they
compare, here is what none of them does, and that gap is why the present work exists.

The tool that gets you from notes to argument is a **synthesis matrix**: one row per paper,
one column per aspect you care about. Reading down a column shows you the field's choices
on that aspect; the columns become the themes of your review.

:::example From a synthesis matrix to a themed paragraph
**Problem.** You have read six papers on learned cache admission (all fictional). Write a
paragraph of related work that is organised by theme and ends with the gap.

**Plan.** Build the matrix, group the papers by approach, look for an aspect where every
group shares a weakness, and write one sentence per theme plus a gap sentence.

**Solution.**

```python run
import pandas as pd

m = pd.DataFrame([
    ("Ares 2017",  "heuristic", "frequency sketch",   "offline", "3 web traces",   "no learning"),
    ("Brook 2019", "learned",   "logistic regression", "offline", "1 CDN trace",    "retraining cost"),
    ("Cole 2020",  "learned",   "neural network",     "offline", "2 CDN traces",   "slow inference"),
    ("Dunn 2021",  "heuristic", "admission threshold", "online", "5 traces",       "fixed threshold"),
    ("Eyre 2022",  "learned",   "boosted trees",      "offline", "3 CDN traces",   "drift"),
    ("Fox 2023",   "learned",   "bandit",             "online",  "synthetic only", "no real traces"),
], columns=["paper", "approach", "model", "training", "data", "limitation"])

print(m.to_string(index=False))
print()
print(m.groupby(["approach", "training"])["paper"].apply(list))
```

1. **Themes.** Two approaches (heuristic, learned); within learned, offline versus online
   training.
2. **Pattern.** Every *learned* method evaluated on real traces trains offline; the only
   online learned method (Fox 2023) was evaluated on synthetic data only.
3. **Gap.** No learned admission policy has been shown to adapt online on real production
   traces.
4. **Paragraph.**

> *Cache admission policies are either hand-designed or learned. Heuristic policies, from
> frequency sketches [Ares 2017] to adaptive thresholds [Dunn 2021], are cheap and adapt
> online but cannot exploit richer request features. Learned policies use such features
> with logistic regression [Brook 2019], neural networks [Cole 2020] or boosted trees
> [Eyre 2022], and reduce origin traffic further, but all are trained offline, so they
> must be retrained as popularity drifts; Eyre et al. report accuracy falling within days.
> The one online learned policy [Fox 2023] was evaluated only on synthetic workloads. No
> existing work, therefore, shows a learned policy that trains online and holds up on
> production traces, which is the question this paper addresses.*

**Check.** Every sentence compares or groups papers; no sentence describes one paper in
isolation; and the last sentence follows from the evidence in the matrix. That is the
difference between a review and a list.
:::

### Systematic reviews

When the review must be complete and reproducible (a survey paper, a thesis chapter, or
any claim that "no prior work does X"), use a **systematic literature review**. Its key
idea is a written **protocol**, fixed before you search: the research questions, the
search strings and where you run them, **inclusion and exclusion criteria** (for example,
"peer-reviewed, 2015 or later, evaluates on real traces"), and what you extract from each
paper. Barbara Kitchenham's guidelines adapted the method from medicine to software
engineering, and many reviews report their numbers as a **PRISMA flow diagram**: records
found, duplicates removed, screened on title and abstract, assessed in full text, included.

Duplicate removal is the first step, and simple normalisation catches most duplicates
between search engines:

```python run
import re

records = [
    "Sieve: Online Learned Cache Admission",
    "SIEVE: online learned cache admission.",
    "A Survey of Cache Replacement Policies",
    "Sieve -- Online Learned Cache Admission",
    "Learning Cache Admission Online",
]
def norm(t):
    return re.sub(r"[^a-z0-9 ]", "", t.lower()).split()

unique = {}
for t in records:
    unique.setdefault(" ".join(norm(t)), t)
print(f"identified: {len(records)}, after removing duplicates: {len(unique)}")
for t in unique.values():
    print(" ", t)
```

Keep everything in a **reference manager** (Zotero and JabRef are free; BibTeX is the
standard format for LaTeX papers), with one citation key per paper, your reading-log notes
attached, and tags for the themes in your synthesis matrix. Then writing the review is
mostly sorting notes you already have.

:::warning Common mistakes
1. **Getting the edge direction backwards.** In a citation graph $A \to B$ means "A cites
   B". Backward snowballing follows successors; "cited by" means predecessors. Test your
   code on one paper whose references you know.
2. **Snowballing without screening.** Following every edge from every paper floods you
   with papers. Do a first pass and follow edges only from papers that pass.
3. **Relying on keyword search alone.** Different communities use different words.
   Combine keywords with backward and forward snowballing from good seeds.
4. **Ranking by raw citation count.** It favours old papers and popular fields. Look at
   citations per year and at PageRank, and remember all three measure attention.
5. **Writing a list instead of a review.** If every sentence starts with an author's name,
   rewrite by theme. A review compares, groups and ends with the gap.
6. **Claiming "no prior work" from an informal search.** Such a claim needs a systematic
   search you can describe, or a softer phrasing ("we are not aware of...").
:::

:::quiz Quick check
- q: "In a citation graph with an edge from A to B meaning \"A cites B\", which networkx call gives the papers that cite P?"
  options: ["`G.successors(P)`", "`G.predecessors(P)`", "`G.out_degree(P)`", "`nx.descendants(G, P)`"]
  answer: B
  solution: |
    1. An edge Q → P means Q cites P, so the papers citing P are those with an edge *into* P.
    2. Nodes with an edge into P are P's **predecessors**: **B**.
    3. A gives the papers P cites (its references); C is a count of references, not papers citing P; D gives everything P cites directly or indirectly.
- q: "Papers A and B share 4 references and are cited together by 1 later paper. Which statements are true? Select all that apply."
  type: multi
  options: ["Their bibliographic coupling is 4", "Their co-citation count is 4", "Their co-citation count is 1", "Their bibliographic coupling can grow as new papers are published"]
  answer: [A, C]
  solution: |
    1. Bibliographic coupling counts shared references: 4, so A is true.
    2. Co-citation counts papers citing both: 1, so C is true and B is false.
    3. A paper's references are fixed at publication, so coupling cannot grow later; D is false. It is co-citation that can grow.
- q: "Why does a topological order of the reversed citation graph make a sensible reading order?"
  options: ["It puts the most-cited papers first", "It puts each paper after every paper it cites", "It sorts papers by publication year", "It reads the newest papers first"]
  answer: B
  solution: |
    1. Reversing the edges makes them point from cited to citer, so a topological order lists each paper before the papers that cite it.
    2. Equivalently, every paper comes after all the papers it cites: its prerequisites. That is **B**.
    3. A is a ranking, not an ordering by dependency. C is close in practice but not the same (same-year papers and mutual citations break it). D is the opposite of what we want.
- q: "Which of these belong in a systematic review protocol, written before searching? Select all that apply."
  type: multi
  options: ["Search strings and where they will be run", "Inclusion and exclusion criteria", "The conclusion the review will reach", "What data to extract from each paper"]
  answer: [A, B, D]
  solution: |
    1. A protocol fixes how papers are found (A), which are kept (B) and what is recorded from each (D), so that the review is reproducible.
    2. C is wrong: deciding the conclusion in advance is exactly the bias a protocol is meant to prevent.
:::

## Exercises

:::exercise [easy] References and citers
Write `refs_and_citers(G, p)` returning a tuple of two sorted lists: the papers `p` cites,
and the papers that cite `p`. Edges mean "cites".

```python starter
import networkx as nx

def refs_and_citers(G, p):
    # your code here
    pass
```

```python tests
import networkx as nx
G = nx.DiGraph([("C", "A"), ("C", "B"), ("D", "C"), ("E", "C"), ("E", "A")])
assert refs_and_citers(G, "C") == (["A", "B"], ["D", "E"])
assert refs_and_citers(G, "A") == ([], ["C", "E"])
assert refs_and_citers(G, "E") == (["A", "C"], [])
```

:::solution
```python
import networkx as nx

def refs_and_citers(G, p):
    return sorted(G.successors(p)), sorted(G.predecessors(p))
```
Successors are what `p` points to (its references); predecessors point to `p` (its
citers). Sorting makes the result deterministic, which also makes it testable.
:::
:::

:::exercise [easy] Citations per year
Each node of `G` has a `year` attribute. Write `citations_per_year(G, now)` returning a
dictionary paper → citations per year, where the age is `now - year` but at least 1 (so a
paper published this year is not divided by zero).

```python starter
def citations_per_year(G, now):
    # your code here
    pass
```

```python tests
import networkx as nx
G = nx.DiGraph()
G.add_node("A", year=2014); G.add_node("B", year=2020); G.add_node("C", year=2024)
G.add_edges_from([("B", "A"), ("C", "A"), ("C", "B")])
r = citations_per_year(G, 2024)
assert abs(r["A"] - 0.2) < 1e-9, "2 citations over 10 years"
assert abs(r["B"] - 0.25) < 1e-9, "1 citation over 4 years"
assert r["C"] == 0, "no citations yet, and age is clamped to 1"
```

:::solution
```python
def citations_per_year(G, now):
    return {p: G.in_degree(p) / max(1, now - G.nodes[p]["year"]) for p in G}
```
`max(1, ...)` clamps the age, avoiding division by zero for this year's papers. Even so,
a rate for a very young paper is based on tiny counts and is noisy; treat it with care.
:::
:::

:::exercise [medium] Snowballing
Write `snowball(G, seeds, depth, direction)` returning the sorted list of papers reachable
from any seed in at most `depth` steps, not including the seeds. `direction` is
`"backward"` (follow references) or `"forward"` (follow citers); anything else raises
`ValueError`.

```python starter
def snowball(G, seeds, depth, direction):
    # your code here
    pass
```

```python tests
import networkx as nx
G = nx.DiGraph([("B", "A"), ("C", "B"), ("D", "C"), ("E", "C"), ("E", "A")])
assert snowball(G, ["C"], 1, "backward") == ["B"]
assert snowball(G, ["C"], 2, "backward") == ["A", "B"]
assert snowball(G, ["A"], 1, "forward") == ["B", "E"]
assert snowball(G, ["A"], 5, "forward") == ["B", "C", "D", "E"]
assert snowball(G, ["A", "B"], 1, "forward") == ["C", "E"], "seeds are never in the result"
assert snowball(G, ["C"], 0, "backward") == []
try:
    snowball(G, ["C"], 1, "sideways")
    assert False, "should raise ValueError"
except ValueError:
    pass
```

:::hint
Keep a `found` set (seeds included) and a `frontier` set. Each round, collect the
neighbours of the frontier, remove anything already found, and make the remainder the new
frontier. Check `direction` before the loop.
:::

:::solution
```python
def snowball(G, seeds, depth, direction):
    if direction not in ("backward", "forward"):
        raise ValueError("direction must be 'backward' or 'forward'")
    step = G.successors if direction == "backward" else G.predecessors
    found, frontier = set(seeds), set(seeds)
    for _ in range(depth):
        new = set()
        for p in frontier:
            new |= set(step(p))
        new -= found
        found |= new
        frontier = new
    return sorted(found - set(seeds))
```
This is a level-limited breadth-first search. Choosing the neighbour function once
(`step`) keeps the loop free of repeated `if` tests, and removing `found` papers each round
guarantees each paper is expanded at most once.
:::
:::

:::exercise [medium] Most co-cited partner
Write `most_cocited(G, p)` returning a tuple `(q, n)`: the paper `q != p` that is co-cited
with `p` most often, and that count. Break ties by the smallest paper id. If no paper is
co-cited with `p`, return `(None, 0)`.

```python starter
def most_cocited(G, p):
    # your code here
    pass
```

```python tests
import networkx as nx
G = nx.DiGraph([("X", "A"), ("X", "B"), ("Y", "A"), ("Y", "B"), ("Y", "C"),
                ("Z", "A"), ("Z", "C"), ("W", "D")])
assert most_cocited(G, "A") == ("B", 2), "A and B are cited together by X and Y; A and C also by Y and Z, so the tie goes to B"
assert most_cocited(G, "C") == ("A", 2)
assert most_cocited(G, "D") == (None, 0)
```

:::hint
For each citer of `p`, every other paper it cites is co-cited with `p` once. Count with a
`collections.Counter`, then pick the maximum with a key of `(-count, id)`.
:::

:::solution
```python
from collections import Counter

def most_cocited(G, p):
    counts = Counter()
    for citer in G.predecessors(p):
        for q in G.successors(citer):
            if q != p:
                counts[q] += 1
    if not counts:
        return (None, 0)
    q = min(counts, key=lambda q: (-counts[q], q))
    return (q, counts[q])
```
Rather than testing every pair of papers, we walk only the papers that cite `p` and look at
their other references. That is far cheaper on a real graph with millions of papers, where
most papers are never co-cited with `p` at all.
:::
:::

:::exercise [hard] A reading order that survives cycles
Write `reading_order(G, priority)` for a citation graph that may contain cycles (preprints
citing each other). Return a list of all papers such that:

* if `a` cites `b` and they are in different strongly connected components, `b` comes
  before `a`;
* the papers of one strongly connected component appear together, sorted by id;
* whenever several components are ready (all components they cite are already read),
  the next one is the component with the highest maximum `priority`, ties broken by the
  smallest id in the component.

```python starter
import networkx as nx

def reading_order(G, priority):
    # your code here
    pass
```

```python tests
import networkx as nx
G = nx.DiGraph([("X", "Y"), ("Y", "X"), ("Z", "X")])
G.add_node("W")
pri = {"X": 0.5, "Y": 0.2, "Z": 0.9, "W": 0.6}
assert reading_order(G, pri) == ["W", "X", "Y", "Z"], "W (0.6) beats the X-Y group (0.5); Z must wait for X"

H = nx.DiGraph([("C", "A"), ("C", "B"), ("D", "C")])
assert reading_order(H, {"A": 0.1, "B": 0.9, "C": 0.5, "D": 0.5}) == ["B", "A", "C", "D"]

K = nx.DiGraph([("A", "B"), ("B", "C"), ("C", "A"), ("D", "A")])
assert reading_order(K, {"A": 0, "B": 0, "C": 0, "D": 1}) == ["A", "B", "C", "D"], "D must wait for the cycle even though it has the top priority"
```

:::hint
`C = nx.condensation(G)` gives a DAG whose nodes are integers, with
`C.nodes[c]["members"]` the set of papers in component `c`, and an edge `c1 -> c2` whenever
some paper in `c1` cites one in `c2`. Then run the priority version of Kahn's algorithm
from the lesson on `C`, with the heap key `(-max priority, smallest id)`.
:::

:::solution
```python
import heapq
import networkx as nx

def reading_order(G, priority):
    C = nx.condensation(G)
    members = {c: sorted(C.nodes[c]["members"]) for c in C}
    key = {c: (-max(priority[p] for p in members[c]), members[c][0]) for c in C}
    waiting = {c: C.out_degree(c) for c in C}
    ready = [(key[c], c) for c in C if waiting[c] == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        _, c = heapq.heappop(ready)
        order.extend(members[c])
        for citer in C.predecessors(c):
            waiting[citer] -= 1
            if waiting[citer] == 0:
                heapq.heappush(ready, (key[citer], citer))
    return order
```
Collapsing each strongly connected component removes every cycle, because any cycle lies
inside one component. The condensation is therefore a DAG, and the lesson's algorithm
applies unchanged at the level of components. Precomputing each component's key keeps the
heap entries small and comparable; the component number in the tuple is only reached when
two keys are equal, which cannot happen here because the smallest ids differ.
:::
:::

:::exercise [hard] Write a themed related-work paragraph
Here is a synthesis matrix for five (fictional) papers on energy-efficient scheduling for
mobile phones. Write a related-work paragraph of 120 to 180 words, organised by theme, that
ends with a gap your own work could fill. Every sentence should compare or group papers.

| Paper | Approach | Measured on | Energy metric | Limitation |
|---|---|---|---|---|
| Grey 2018 | frequency scaling, rule-based | 2 phones | whole-device power meter | ignores the screen |
| Hale 2019 | frequency scaling, learned | simulator | modelled power | not validated on hardware |
| Ince 2020 | task batching | 1 phone, 12 apps | whole-device power meter | single phone |
| Jory 2021 | task batching + deferral | 5 phones | per-component estimates | delays notifications |
| Kerr 2022 | learned scheduling | simulator | modelled power | not validated on hardware |

:::hint
Group by approach (frequency scaling, batching, learned methods). Then look down the
"Measured on" column: what do the learned methods have in common?
:::

:::solution
A model answer (about 150 words):

> *Work on saving energy in mobile scheduling follows two lines. The first scales processor
> frequency, with hand-written rules [Grey 2018] or a learned policy [Hale 2019]; the
> second batches background tasks [Ince 2020], optionally deferring them to idle periods
> [Jory 2021]. Rule-based and batching approaches have been measured on real devices with
> power meters, though often on one or two phones, and deferral trades energy for delayed
> notifications. Learned approaches, for frequency scaling [Hale 2019] and for scheduling as
> a whole [Kerr 2022], report the largest savings, but both evaluate only in simulation with
> modelled power, so their gains have not been confirmed on hardware where the screen and
> radios dominate. It therefore remains open whether learned scheduling policies deliver
> their simulated savings on real phones, which we test across five devices with
> whole-device power measurement.*

Why this works: the paragraph is organised by approach, not by paper; each limitation is
stated as a *pattern* across papers; and the gap follows directly from the "Measured on"
column. A weaker answer would summarise the five rows one by one and add the gap as an
afterthought.
:::
:::

:::summary
- The literature is a **citation graph**: $A \to B$ means A cites B. References are successors; citers are predecessors.
- **Backward** and **forward snowballing** from good seed papers find related work that keyword search misses; screen each paper before following its edges, and stop at saturation.
- **Citation counts**, **citations per year** and **PageRank** rank papers differently; all measure attention, not quality.
- **Co-citation** (cited together) and **bibliographic coupling** (shared references) measure how related two papers are without reading them.
- A good **reading order** is a topological order (prerequisites first) that picks the most relevant ready paper next; collapse cycles into strongly connected components first.
- A **literature review** is an argument organised by themes, built from a **synthesis matrix**, ending in the gap. A **systematic review** fixes its protocol (searches, inclusion criteria, extraction) before searching.
:::
