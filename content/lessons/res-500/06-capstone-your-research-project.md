---
title: "Capstone: your research project"
minutes: 120
objectives:
  - "Run the whole research cycle once, end to end: question, literature, hypotheses, pre-registration, study, analysis, paper, review, revision and talk"
  - "Carry out a small pre-registered computational study with paired runs, intervals and a decision rule fixed in advance"
  - "Report a mixed result honestly, separating confirmatory from exploratory findings"
  - "Act on peer review from both sides: write a useful review and a point-by-point response"
  - "Turn the capstone into the start of a research career: a talk, a research statement and the next projects"
---

Everything in this track has been a part. You can read a paper in three passes, map a
literature, choose and scope a problem, form rival hypotheses, design an experiment that
can fail, benchmark fairly, analyse noisy results, make them reproducible, write and
present them, review others' work, plan a programme, write a proposal, supervise and
collaborate, and do all of it with integrity. Research is all of these at once, in an
order that loops back on itself. This capstone lesson walks through one complete,
small research project from question to talk, with every step done for real in code you can
run, so that you have seen the whole cycle before you do it yourself in the module project.
The study is deliberately modest. The point is the *shape* of the work, including the part
most tutorials skip: the result does not come out the way the hypothesis said.

## The cycle

```text
   choose a problem (L1) ──> map the literature (L1, res-400) ──> rival hypotheses (L1)
          ^                                                              │
          │                                                              v
   next questions <── talk (res-400) <── revise (this lesson) <── plan & pre-register (L2, res-401)
                                              ^                          │
                                              │                          v
                    review from peers <── write (res-400) <── run & analyse (res-401)
```

Each arrow is a place where research projects die quietly: a problem never pinned down, a
study run before its analysis was decided, a paper written around the result instead of the
question, reviews answered defensively. The rest of this lesson takes one project round the
loop once, then shows you how to keep going round.

## Step 1: a question, a gap and rival hypotheses

**The question.** Caches decide what to keep. **LRU** (least recently used) evicts the item
not used for the longest time; **LFU** (least frequently used) evicts the item used least
often. Textbooks say LFU does well when popularity is stable and skewed, and LRU when
popularity shifts. *How large is LFU's advantage on stable, skewed workloads, and how does
it depend on the skew?*

**The literature map**, briefly (res-400 and lesson 1). The classic analyses assume the
**independent reference model** (IRM), where each request is drawn independently from a fixed
popularity distribution; under IRM, keeping the most popular items is optimal, so LFU is
close to the best possible. Many measurement studies find web and storage popularity roughly
**Zipf-distributed**: the item of rank $i$ is requested with probability proportional to
$i^{-s}$, where the **skew** $s$ is often between 0.6 and 1.2 (Lee Breslau and colleagues,
*Web Caching and Zipf-like Distributions: Evidence and Implications*, 1999). Practical
systems use hybrids (Nimrod Megiddo and Dharmendra Modha's *ARC: A Self-Tuning, Low Overhead
Replacement Cache*, 2003, balances recency and frequency) precisely because neither pure
policy wins everywhere.

**Rival hypotheses** (lesson 1):

- **H1 (frequency pays):** on IRM Zipf workloads with a small cache, LFU's hit rate beats
  LRU's by at least 2 percentage points at every skew in the realistic range.
- **H2 (monotone):** the advantage grows with the skew, because skewed workloads have more
  stable "hot" sets for LFU to learn.
- **H0 (no meaningful difference):** the two policies are within 2 points of each other.

H2 is plausible but not obvious: at very high skew a handful of items receive most
requests, and *both* policies may keep them, which would shrink the gap. Writing that doubt
down now, before any data, is what makes it a real test.

## Step 2: pre-register, then run

The pre-registration (res-401) fixes every fork in the garden before walking it: the
workloads, the cache, the number of runs, the metric, the analysis and the decision rule.
Here it is as data, so the analysis code can read it, and nobody can quietly change it later.

```python run
import numpy as np
from collections import OrderedDict
from scipy import stats

PREREG = {
    "date": "written before any run",
    "items": 5000, "requests": 10_000, "cache": 50,
    "skews": [0.6, 0.9, 1.2],          # realistic range from the literature
    "seeds": 8,                        # per skew; pilot sd ~0.007 -> CI half-width ~0.006
    "metric": "hit rate, LFU minus LRU, paired on the same request stream",
    "min_effect": 0.02,                # 2 percentage points: smaller is not worth a policy change
    "rule": "per skew: supported if 95% CI lower bound > 0 and mean >= min_effect; "
            "refuted if CI upper bound < min_effect; else inconclusive",
    "H2 test": "mean difference strictly increasing across the three skews",
}

def zipf_requests(n_items, n_req, s, rng):
    p = np.arange(1, n_items + 1, dtype=float) ** -s
    p /= p.sum()
    names = rng.permutation(n_items)               # popularity rank -> item id
    return names[rng.choice(n_items, size=n_req, p=p)]

def lru_hits(reqs, cap):
    cache, hits = OrderedDict(), 0
    for x in reqs:
        if x in cache:
            hits += 1
            cache.move_to_end(x)
        else:
            if len(cache) >= cap:
                cache.popitem(last=False)          # evict the least recently used
            cache[x] = True
    return hits

def lfu_hits(reqs, cap):
    freq, last, hits = {}, {}, 0
    for t, x in enumerate(reqs):
        if x in freq:
            hits += 1
            freq[x] += 1
        else:
            if len(freq) >= cap:                   # evict least frequent, then least recent
                victim = min(freq, key=lambda k: (freq[k], last[k]))
                del freq[victim], last[victim]
            freq[x] = 1
        last[x] = t
    return hits

results = {}
for s in PREREG["skews"]:
    diffs = []
    for seed in range(PREREG["seeds"]):
        rng = np.random.default_rng([2026, seed, int(s * 10)])   # one stream per (seed, skew)
        reqs = zipf_requests(PREREG["items"], PREREG["requests"], s, rng)
        diffs.append((lfu_hits(reqs, PREREG["cache"]) - lru_hits(reqs, PREREG["cache"])) / len(reqs))
    results[s] = np.array(diffs)

def verdict(d, min_effect):
    m, se = d.mean(), d.std(ddof=1) / np.sqrt(len(d))
    t = stats.t.ppf(0.975, len(d) - 1)
    lo, hi = m - t * se, m + t * se
    if lo > 0 and m >= min_effect:
        v = "supported"
    elif hi < min_effect:
        v = "refuted"
    else:
        v = "inconclusive"
    return m, lo, hi, v

print("skew  LFU - LRU hit rate   95% CI              H1 verdict")
means = []
for s, d in results.items():
    m, lo, hi, v = verdict(d, PREREG["min_effect"])
    means.append(m)
    print(f"{s:4.1f}  {m:+.4f}            [{lo:+.4f}, {hi:+.4f}]   {v}")
print("H2 (strictly increasing):", all(a < b for a, b in zip(means, means[1:])))
```

Two design choices deserve attention. The comparison is **paired**: both policies see
exactly the same request stream, so the noise from the workload cancels in the difference
(res-401, blocking and pairing). And the seeds are derived from the skew and the run
number, so every number can be regenerated exactly (res-401, reproducibility).

## Step 3: report what happened, not what you hoped

The confirmatory result is mixed:

- **H1 is supported** at every skew: LFU beats LRU by about 5, 11 and 8 percentage points,
  with intervals well clear of the 2-point threshold.
- **H2 is not supported**: the advantage rises from skew 0.6 to 0.9 and then *falls* at
  1.2.

This is the moment where integrity is tested quietly. The tempting moves are to drop the
1.2 workload ("unrealistic"), to report only the 0.6 to 0.9 trend, or to rewrite the
introduction as though a peak at 0.9 had been predicted (HARKing, lesson 5). The honest move
is to report H2 as not supported, and then, **clearly labelled as exploratory**, to
investigate why.

:::example An exploratory follow-up
**Problem.** Why does LFU's advantage shrink at high skew? Lesson 1's habit says: write
rival explanations, then find a cheap observation that separates them.

**Plan.** Rival explanations: (a) at high skew both policies keep the hot items, so there is
less to gain (a *ceiling*); (b) LFU makes more mistakes at high skew. Under (a), both hit
rates rise towards the best possible and the gap to that best shrinks for both; under (b),
LFU falls further below the best. Compute the **optimal** hit rate for IRM (cache the 50 most
popular items, which is computable because we know the distribution) and compare.

**Solution.**

```python run
import numpy as np
from collections import OrderedDict

def zipf_p(n_items, s):
    p = np.arange(1, n_items + 1, dtype=float) ** -s
    return p / p.sum()

def lru_rate(reqs, cap):
    cache, hits = OrderedDict(), 0
    for x in reqs:
        if x in cache:
            hits += 1; cache.move_to_end(x)
        else:
            if len(cache) >= cap:
                cache.popitem(last=False)
            cache[x] = True
    return hits / len(reqs)

def lfu_rate(reqs, cap):
    freq, last, hits = {}, {}, 0
    for t, x in enumerate(reqs):
        if x in freq:
            hits += 1; freq[x] += 1
        else:
            if len(freq) >= cap:
                v = min(freq, key=lambda k: (freq[k], last[k]))
                del freq[v], last[v]
            freq[x] = 1
        last[x] = t
    return hits / len(reqs)

N, R, C = 5000, 10_000, 50
print("skew  optimal  LFU    LRU    LFU gap to optimal  LRU gap to optimal")
for s in [0.6, 0.9, 1.2]:
    p = zipf_p(N, s)
    best = p[:C].sum()                      # IRM optimum: keep the C most popular items
    lfu, lru = [], []
    for seed in range(4):
        rng = np.random.default_rng([7, seed, int(s * 10)])
        reqs = rng.choice(N, size=R, p=p)   # item id = popularity rank (no relabelling needed here)
        lfu.append(lfu_rate(reqs, C)); lru.append(lru_rate(reqs, C))
    lf, lr = np.mean(lfu), np.mean(lru)
    print(f"{s:4.1f}  {best:6.3f}  {lf:.3f}  {lr:.3f}  {best - lf:18.3f}  {best - lr:18.3f}")
```

1. The optimal hit rate climbs steeply with skew (from about 0.14 to about 0.71 of all requests).
2. LFU's gap to the optimum shrinks as skew grows; it does not fall behind (against
   explanation b).
3. LRU's gap to the optimum is largest at moderate skew and shrinks at high skew, where the
   hot items are requested so often that even LRU rarely evicts them (supporting a).

**Check.** The picture is consistent with a ceiling: at high skew, recency alone already
identifies most of the hot set, so frequency adds less. This is an *exploratory* explanation,
found after seeing the data. The paper should present it as a hypothesis for future work, and
a follow-up study should test it with its own pre-registration (for example, predicting the
skew at which the advantage peaks for other cache sizes).
:::

:::warning The obvious reviewer objection
Our workloads are IRM by construction: popularity never changes and there is no temporal
locality. That is exactly the setting where LFU is known to be strong, so H1 being supported
is partly built in. A careful paper says this in its threats-to-validity section and, better,
adds a workload where popularity shifts (the hot set changes every few thousand requests),
where LRU should recover. If you do not raise this yourself, your reviewers will.
:::

Testing the objection takes a few lines: keep the same Zipf skew, but give the popularity
ranks to a fresh random set of items every `period` requests, so the hot set moves.

```python run
import numpy as np
from collections import OrderedDict

def lru_hits(reqs, cap):
    cache, hits = OrderedDict(), 0
    for x in reqs:
        if x in cache:
            hits += 1; cache.move_to_end(x)
        else:
            if len(cache) >= cap:
                cache.popitem(last=False)
            cache[x] = True
    return hits

def lfu_hits(reqs, cap):
    freq, last, hits = {}, {}, 0
    for t, x in enumerate(reqs):
        if x in freq:
            hits += 1; freq[x] += 1
        else:
            if len(freq) >= cap:
                v = min(freq, key=lambda k: (freq[k], last[k]))
                del freq[v], last[v]
            freq[x] = 1
        last[x] = t
    return hits

def shifting_requests(n_items, n_req, s, period, rng):
    p = np.arange(1, n_items + 1, dtype=float) ** -s
    p /= p.sum()
    parts = []
    for start in range(0, n_req, period):
        names = rng.permutation(n_items)          # a new hot set for this phase
        parts.append(names[rng.choice(n_items, size=min(period, n_req - start), p=p)])
    return np.concatenate(parts)

for period in [1000, 2000, 5000, 10_000]:
    d = []
    for seed in range(8):
        reqs = shifting_requests(5000, 10_000, 0.9, period, np.random.default_rng([99, seed]))
        d.append((lfu_hits(reqs, 50) - lru_hits(reqs, 50)) / len(reqs))
    print(f"hot set changes every {period:6d} requests: LFU - LRU = {np.mean(d):+.3f}")
```

When the hot set changes every 1,000 or 2,000 requests, LRU wins by roughly 8 to 13 points:
LFU keeps yesterday's favourites, whose counts take a long time to fall behind. At 5,000
the two are level, and with no change in 10,000 requests we are back to the stationary
result. The claim must therefore be
scoped to stationary popularity, and this experiment belongs in the paper.

## Step 4: write it, from the pipeline

Write the paper around the **question and its answer**, not the order you did things in
(res-400). For a small study like this, a workshop paper of four pages:

```text
Title     How much does frequency help? LFU versus LRU across Zipf skew
Abstract  problem · what we did · H1 result with numbers · H2 not supported · the ceiling, as exploratory
1 Intro   the recency/frequency trade-off; the question; contributions (3 bullets)
2 Related IRM analyses, Zipf measurements, hybrid policies
3 Method  workloads, policies, pre-registered analysis (cite the dated pre-registration)
4 Results Table 1 (confirmatory), Figure 1 (advantage vs skew with CIs)
5 Explore the ceiling analysis, labelled exploratory
6 Threats IRM workloads; one cache size; synthetic traces
7 Concl.  what a practitioner should take away
```

Every number in the paper should come from code, never be typed by hand (res-401). A tiny
step towards that: generate the results table directly from the results.

```python run
import numpy as np
from scipy import stats

# the per-run differences printed by the study above (to 4 places); in a real pipeline
# the study writes them to a results file and this step reads that file
results = {0.6: [0.0429, 0.0584, 0.0462, 0.0437, 0.0442, 0.0449, 0.0598, 0.0513],
           0.9: [0.1149, 0.1107, 0.1107, 0.1099, 0.1132, 0.1118, 0.1112, 0.1056],
           1.2: [0.0802, 0.0742, 0.0843, 0.0812, 0.0818, 0.0774, 0.0735, 0.0788]}

def ci(d, conf=0.95):
    d = np.asarray(d)
    m, se = d.mean(), d.std(ddof=1) / np.sqrt(len(d))
    t = stats.t.ppf((1 + conf) / 2, len(d) - 1)
    return m, m - t * se, m + t * se

lines = ["| Zipf skew | LFU − LRU (points) | 95% CI | runs |", "|---|---|---|---|"]
for s, d in results.items():
    m, lo, hi = ci(d)
    lines.append(f"| {s} | {100 * m:+.1f} | [{100 * lo:+.1f}, {100 * hi:+.1f}] | {len(d)} |")
table = "\n".join(lines)
print(table)
```

The output is a Markdown table ready to paste, or the same function can write LaTeX. When a
reviewer asks for a ninth seed, you rerun one command and every number in the paper updates
together.

## Step 5: review from both sides

**As a reviewer** of a colleague's capstone, use res-400's structure: summarise the claim in
your own words, list the strengths, then the weaknesses in order of importance, each with what
would fix it, and finish with clear questions. The most useful reviews of small studies
usually ask about the **scope of the claim** (does the evidence support the generality of the
title?), the **baselines** (is the comparison fair?), and the **threats** the authors did not
mention.

**As an author**, reviews are data (lesson 3). Triage them before you write a word of
response:

| Type | Example | What to do |
|---|---|---|
| **Must fix** | "IRM workloads favour LFU by construction." | do the work: add a shifting-popularity workload |
| **Clarify** | "How were seeds chosen?" | rewrite the text so no one can misread it again; quote the change |
| **Disagree** | "Use hit ratio by bytes, not by requests." | explain politely, with evidence, why your choice fits the question; offer the alternative in an appendix if cheap |
| **Out of scope** | "Evaluate on a production system." | thank them, explain the scope, add it to future work |

The **response letter** answers every comment, in order, quoting it, saying what changed and
where. A good response is specific, never defensive, and makes the reviewer's job easy: they
should be able to check each change in a minute. Phrases like "we thank the reviewer for this
insightful comment" add nothing; the change you made is the thanks.

```python run
comments = [
    ("R1.1", "must fix", "IRM workloads favour LFU by construction; add a non-stationary workload."),
    ("R1.2", "clarify",  "How were the random seeds chosen?"),
    ("R2.1", "disagree", "Byte hit ratio would be more relevant than request hit ratio."),
    ("R2.2", "out of scope", "An evaluation on a production cache would strengthen the paper."),
]
responses = {
    "R1.1": ("We added a workload whose hot set changes every 2,000 requests. LRU now beats "
             "LFU by about 8 points; we revised the title and abstract to state the IRM scope.", "Sec. 4.3, Table 2"),
    "R1.2": ("Seeds are derived from the run number and skew; the rule is now stated, and the "
             "pre-registration is cited.", "Sec. 3"),
    "R2.1": ("All items have equal size in our workloads, so the two ratios coincide; we say "
             "this explicitly and note byte ratio as future work for variable sizes.", "Sec. 3, Sec. 7"),
}

missing = [cid for cid, _, _ in comments if cid not in responses]
for cid, kind, text in comments:
    print(f"{cid} ({kind}): {text}")
    if cid in responses:
        reply, where = responses[cid]
        print(f"   Response: {reply} [{where}]")
    print()
print("UNANSWERED:", missing if missing else "none")
```

The tracker refuses to let a comment go unanswered: R2.2 is flagged, and needs at least a
sentence explaining the scope. Notice also what R1.1's response does: the new workload
*changed the conclusion's scope*, and the response says so plainly. Revisions that narrow a
claim honestly are a sign of a good paper, not a weak one.

## Step 6: present it, then keep going

A capstone is finished when someone else has understood it. Prepare three versions
(res-400 covers the craft):

- **A one-minute pitch**: the question, the answer, why it matters. *"Textbooks say frequency
  beats recency when popularity is skewed. We measured how much: 5 to 11 points on realistic
  skews, but the advantage peaks at moderate skew, because at high skew recency already finds
  the hot items. And it reverses as soon as popularity shifts."*
- **A twelve-minute talk**: one slide for the question, one for the method, one figure per
  result, one for the threats, one for the take-away. Rehearse it aloud, timed, twice.
- **A poster or a one-page summary**, built around Figure 1, for people who will spend two
  minutes on it.

Then turn the capstone outwards, into the start of a career:

- **The next three questions.** Every good study ends with more questions than it started
  with. Here: does the peak skew depend on cache size? Can a hybrid policy predict when
  frequency stops paying? What happens with real traces? Place them on the feasibility–
  interest map, and you have the beginning of a programme (lesson 2).
- **A research statement**: one to three pages for applications, saying what you have done,
  what you will do next, and why the two belong together. Structure it like a specific aims
  page (lesson 3): the big problem, your contributions so far as evidence, two or three
  future directions, and why you are the person to pursue them.
- **A record**: release the code and data with a licence (lesson 5), post a preprint, and
  add the work to your CV with the talk and the review you wrote for a peer.

Hamming ended *You and Your Research* by saying that what matters is not luck but the habit
of working on important problems, with a reasonable attack, and keeping at it. The habits are
what this track has tried to give you. The capstone project is where you use them all at once.

:::warning Common mistakes
1. **Running before registering.** Once you have seen results, every analysis choice is a
   fork; write the pre-registration first, even for a small study.
2. **Unpaired comparisons.** Running each policy on different random streams throws away
   the easiest variance reduction there is.
3. **Hiding the half that failed.** A mixed result reported honestly is publishable and
   credible; a trimmed one is neither.
4. **Presenting exploration as confirmation.** Label the follow-up exploratory and propose
   how to test it.
5. **Ignoring the obvious objection.** If your setup favours your hypothesis by
   construction, say so and test outside it.
6. **Defensive responses.** Answer every comment, specifically, with the change and its
   location; narrowing a claim is a strength.
7. **Stopping at the paper.** A study that nobody hears about, and that leads to no next
   question, is unfinished.
:::

:::quiz Quick check
- q: "Why does the study compare LFU and LRU on the same request stream for each run?"
  options: ["To save computation", "So the workload's randomness cancels in the paired difference, reducing noise", "Because LFU needs the stream to be identical", "To make the policies' hit rates equal"]
  answer: B
  solution: |
    1. Each request stream has its own luck: some streams are easier to cache than others.
    2. Running both policies on the same stream and taking the difference removes that shared variation: pairing, **B**.
    3. A is a side benefit, not the reason; C and D are false.
- q: "The pre-registered H2 said the advantage increases with skew; the data show it rises then falls. What should the paper do?"
  options: ["Drop the highest skew as unrealistic", "Report H2 as not supported, then investigate the peak in a section labelled exploratory", "Rewrite H2 as predicting a peak", "Run more seeds until H2 is supported"]
  answer: B
  solution: |
    1. The pre-registration fixed the test; the result is that H2 is not supported.
    2. Investigating why is valuable, but it is exploratory and must be labelled so: **B**.
    3. A is selective reporting; C is HARKing; D is optional stopping with a desired answer in mind.
- q: "Which belong in a good response to reviewers? Select all that apply."
  type: multi
  options: ["Every comment quoted and answered, in order", "The location of each change in the revised paper", "A firm refusal of every request for more experiments", "A polite, evidence-based explanation where you disagree"]
  answer: [A, B, D]
  solution: |
    1. A and B make each change easy for the reviewer to check.
    2. D: disagreement is legitimate when explained with evidence.
    3. C is defensive; many requests improve the paper, and refusing all of them usually leads to rejection.
    4. So **A, B and D**.
- q: "Under the independent reference model with fixed popularities, which cache contents maximise the expected hit rate?"
  options: ["The most recently requested items", "The most popular items", "A random sample of items", "The least popular items, to spread the load"]
  answer: B
  solution: |
    1. Under IRM each request is independent with fixed probabilities, so the chance that the next request hits the cache is the sum of the probabilities of the cached items.
    2. That sum is largest for the most popular items: **B**.
    3. Recency (A) only helps through its correlation with popularity; C and D are worse by construction.
:::

## Exercises

:::exercise [easy] Count LRU hits
Write `lru_hits(requests, capacity)` returning the number of hits of an LRU cache of the given
capacity on the list of requests. With capacity 0 nothing is ever cached.

```python starter
from collections import OrderedDict

def lru_hits(requests, capacity):
    # your code here
    pass
```

```python tests
assert lru_hits(["a", "b", "a", "c", "a", "b"], 2) == 2, "a hits twice; b was evicted by c"
assert lru_hits([1, 2, 3, 1, 2, 3], 2) == 0, "the classic LRU worst case: a loop one larger than the cache"
assert lru_hits([1, 2, 3, 1, 2, 3], 3) == 3
assert lru_hits([1, 1, 1], 0) == 0
assert lru_hits([], 5) == 0
```

:::solution
```python
from collections import OrderedDict

def lru_hits(requests, capacity):
    if capacity <= 0:
        return 0
    cache, hits = OrderedDict(), 0
    for x in requests:
        if x in cache:
            hits += 1
            cache.move_to_end(x)
        else:
            if len(cache) >= capacity:
                cache.popitem(last=False)
            cache[x] = True
    return hits
```
An `OrderedDict` keeps items in order of last use: `move_to_end` marks a hit as most recent,
and `popitem(last=False)` removes the least recent. The second test shows LRU's weakness:
a cyclic scan just larger than the cache misses every time, a classic case where
frequency or a different policy helps.
:::
:::

:::exercise [easy] Write the abstract
Using only the results in this lesson (H1 supported at three skews with advantages of about
5, 11 and 8 points; H2 not supported; the ceiling explanation as exploratory; the IRM threat),
write a five-sentence abstract: context, question, method, results with numbers, and the
take-away with its limits.

:::solution
A model abstract:

*Cache replacement policies trade off recency against frequency, and the common advice is
that frequency wins when popularity is skewed. We ask how large the advantage of LFU over LRU
is on stable Zipf-distributed workloads, and how it depends on skew. In a pre-registered
simulation with paired runs on 5,000 items and a cache of 50, we compared both policies at
skews of 0.6, 0.9 and 1.2. LFU's hit rate exceeded LRU's by 5, 11 and 8 percentage points
respectively, all with 95% confidence intervals well above our 2-point threshold, but the
advantage did not grow monotonically with skew as we had hypothesised; an exploratory
analysis suggests that at high skew recency alone captures most of the hot set. These results
hold for workloads with fixed popularity, which favour frequency by construction; with shifting
popularity the advantage can reverse.*

Each sentence has one job, the numbers are in the abstract, the failed hypothesis is stated
plainly, and the last sentence bounds the claim, which pre-empts the most likely reviewer
objection.
:::
:::

:::exercise [medium] Count LFU hits
Write `lfu_hits(requests, capacity)`. On a miss with a full cache, evict the item with the
lowest frequency **since it entered the cache**; break ties by evicting the one used least
recently. A newly inserted item has frequency 1. Capacity 0 caches nothing.

```python starter
def lfu_hits(requests, capacity):
    # your code here
    pass
```

```python tests
assert lfu_hits(["a", "a", "b", "c", "a", "b"], 2) == 2, "a is kept (freq 2); b and c fight for the other slot"
assert lfu_hits([1, 2, 3, 1, 2, 3], 2) == 0
assert lfu_hits(["x", "y", "x", "y", "z", "x", "y"], 2) == 3, "z evicts x (equal counts, x less recent), then x evicts z"
assert lfu_hits([1, 1, 1], 0) == 0
assert lfu_hits(["p", "q", "p", "r", "q"], 2) == 1, "q (freq 1, older) is evicted for r; q then misses"
```

:::hint
Keep two dictionaries for the items in the cache: `freq[x]` and `last[x]` (the time of last
use). On eviction, `min(freq, key=lambda k: (freq[k], last[k]))` picks the least frequent,
then the least recent. Delete evicted items from both, so a returning item starts again at 1.
:::

:::solution
```python
def lfu_hits(requests, capacity):
    if capacity <= 0:
        return 0
    freq, last, hits = {}, {}, 0
    for t, x in enumerate(requests):
        if x in freq:
            hits += 1
            freq[x] += 1
        else:
            if len(freq) >= capacity:
                victim = min(freq, key=lambda k: (freq[k], last[k]))
                del freq[victim]
                del last[victim]
            freq[x] = 1
        last[x] = t
    return hits
```
Counting frequency only while an item is cached ("in-cache LFU") is the common practical
version; "perfect LFU" remembers counts for evicted items too, at a memory cost. The scan in
`min` is linear in the capacity, fine for small caches; production LFU uses frequency lists
to evict in constant time.
:::
:::

:::exercise [medium] A bootstrap interval for paired differences
Write `bootstrap_ci(diffs, n_boot=10000, conf=0.95, seed=0)` returning a percentile bootstrap
interval `(lo, hi)` for the mean of the paired differences: resample the differences with
replacement `n_boot` times, compute each resample's mean, and take the
$(1-\text{conf})/2$ and $(1+\text{conf})/2$ quantiles. Round both ends to 4 places.

```python starter
import numpy as np

def bootstrap_ci(diffs, n_boot=10000, conf=0.95, seed=0):
    # your code here
    pass
```

```python tests
lo, hi = bootstrap_ci([0.05, 0.05, 0.05])
assert lo == hi == 0.05, "no variation, no uncertainty"
d = [0.0429, 0.0584, 0.0462, 0.0437, 0.0442, 0.0449, 0.0598, 0.0513]
lo, hi = bootstrap_ci(d)
assert lo < np.mean(d) < hi
assert 0.043 < lo < 0.0465 and 0.052 < hi < 0.055, (lo, hi)
lo90, hi90 = bootstrap_ci(d, conf=0.90)
assert hi90 - lo90 < hi - lo, "a 90% interval is narrower"
```

:::hint
`idx = rng.integers(0, n, size=(n_boot, n))` gives all resamples at once; `d[idx].mean(axis=1)`
gives their means; `np.quantile(means, [a, b])` gives the ends.
:::

:::solution
```python
import numpy as np

def bootstrap_ci(diffs, n_boot=10000, conf=0.95, seed=0):
    d = np.asarray(diffs, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    means = d[idx].mean(axis=1)
    lo, hi = np.quantile(means, [(1 - conf) / 2, (1 + conf) / 2])
    return round(float(lo), 4), round(float(hi), 4)
```
Resampling the *differences* (not each policy's hit rates separately) keeps the pairing, so
the interval reflects the reduced noise of the paired design. With only eight runs, the
percentile bootstrap is a little too narrow; res-401's BCa interval or the t-interval used in
the lesson are better choices at small $n$, and the two should roughly agree, as they do here.
:::
:::

:::exercise [medium] Track the response to reviews
Write `response_letter(comments, responses)` where `comments` is a list of
`(id, kind, text)` and `responses` maps an id to `(reply, location)`. Return a tuple
`(letter, missing)`: `letter` is a string with, for each comment in order, the line
`"{id} ({kind}): {text}"` followed (if answered) by `"Response: {reply} [{location}]"`,
lines joined by `"\n"`; `missing` is the list of unanswered ids in order. Raise `ValueError`
if `responses` contains an id that is not a comment (a reply to nothing is a sign of a
mix-up).

```python starter
def response_letter(comments, responses):
    # your code here
    pass
```

```python tests
c = [("R1.1", "must fix", "Add a shifting workload."), ("R1.2", "clarify", "Seeds?"),
     ("R2.1", "out of scope", "Production cache?")]
r = {"R1.1": ("Added; LRU now wins there.", "Sec. 4.3"), "R1.2": ("Rule stated.", "Sec. 3")}
letter, missing = response_letter(c, r)
assert missing == ["R2.1"]
assert letter.split("\n") == [
    "R1.1 (must fix): Add a shifting workload.", "Response: Added; LRU now wins there. [Sec. 4.3]",
    "R1.2 (clarify): Seeds?", "Response: Rule stated. [Sec. 3]",
    "R2.1 (out of scope): Production cache?"]
try:
    response_letter(c, {"R9.9": ("?", "?")})
    assert False, "unknown ids must be rejected"
except ValueError:
    pass
assert response_letter([], {}) == ("", [])
```

:::solution
```python
def response_letter(comments, responses):
    ids = {cid for cid, _, _ in comments}
    extra = set(responses) - ids
    if extra:
        raise ValueError(f"responses to unknown comments: {sorted(extra)}")
    lines, missing = [], []
    for cid, kind, text in comments:
        lines.append(f"{cid} ({kind}): {text}")
        if cid in responses:
            reply, where = responses[cid]
            lines.append(f"Response: {reply} [{where}]")
        else:
            missing.append(cid)
    return "\n".join(lines), missing
```
Two checks in opposite directions: every comment needs a response, and every response must
belong to a comment. Both mistakes happen in real revisions with many reviewers, and both
annoy editors; a tiny tool that catches them is worth having.
:::
:::

:::exercise [hard] A pre-registered decision rule
Write `decide(diffs, min_effect, conf=0.95)` implementing the lesson's rule. Compute the mean
of the paired differences and a two-sided `conf` t-interval. Return a tuple
`(verdict, mean, lo, hi)` with the three numbers rounded to 4 places, where the verdict is
`"supported"` if `lo > 0` and `mean >= min_effect`, `"refuted"` if `hi < min_effect`, and
`"inconclusive"` otherwise. With fewer than 2 differences, return `("inconclusive", None,
None, None)`.

```python starter
import numpy as np
from scipy import stats

def decide(diffs, min_effect, conf=0.95):
    # your code here
    pass
```

```python tests
d = [0.0429, 0.0584, 0.0462, 0.0437, 0.0442, 0.0449, 0.0598, 0.0513]
v, m, lo, hi = decide(d, 0.02)
assert v == "supported" and m == 0.0489, (v, m)
assert abs(lo - 0.0432) < 1e-4 and abs(hi - 0.0546) < 1e-4, (lo, hi)
assert decide([0.001, -0.002, 0.003, 0.0, 0.001], 0.02)[0] == "refuted", "small effect, tight interval"
assert decide([0.05, -0.04, 0.06, -0.03], 0.02)[0] == "inconclusive", "too noisy to tell"
assert decide([0.012, 0.011, 0.013, 0.012], 0.02)[0] == "refuted", "real but below the minimum that matters"
assert decide([0.03], 0.02) == ("inconclusive", None, None, None)
```

:::hint
`se = d.std(ddof=1) / sqrt(n)` and `t = stats.t.ppf((1 + conf) / 2, n - 1)`. Note the
fourth test: an effect can be clearly non-zero and still too small to matter, and the rule
calls that refuted because the whole interval lies below the minimum effect.
:::

:::solution
```python
import numpy as np
from scipy import stats

def decide(diffs, min_effect, conf=0.95):
    d = np.asarray(diffs, dtype=float)
    n = len(d)
    if n < 2:
        return ("inconclusive", None, None, None)
    m = d.mean()
    se = d.std(ddof=1) / np.sqrt(n)
    t = stats.t.ppf((1 + conf) / 2, n - 1)
    lo, hi = m - t * se, m + t * se
    if lo > 0 and m >= min_effect:
        verdict = "supported"
    elif hi < min_effect:
        verdict = "refuted"
    else:
        verdict = "inconclusive"
    return (verdict, round(float(m), 4), round(float(lo), 4), round(float(hi), 4))
```
The rule has three outcomes, not two, because "not significant" is not the same as "no
effect": the third test is inconclusive (the interval spans both 0 and the minimum effect),
while the second and fourth are refuted because the data rule out any effect large enough to
matter. Fixing `min_effect` in advance is what stops it being chosen after the fact to suit
the result. The order of checks matters too: when the interval sits entirely above zero but
also entirely below the minimum effect, the mean is below the minimum, so the first branch
fails and the second applies.
:::
:::

:::exercise [hard] Answer three reviews
Write a response letter (under 400 words) to these three comments on the LFU/LRU paper, using
the triage table. Decide for each whether it is must-fix, clarify, disagree or out of scope,
and say what you would change.

1. *"The title claims LFU beats LRU on skewed workloads, but all workloads have fixed
   popularity. The claim is far too general."*
2. *"Eight seeds per skew seems very few. Why not 100?"*
3. *"The exploratory ceiling explanation is the most interesting part of the paper and should
   be the main contribution."*

:::hint
Comment 2 has a quantitative answer from the pre-registration (the interval half-width you
planned for). Comment 3 is a compliment with a trap: promoting an exploratory finding to the
main claim would be HARKing.
:::

:::solution
A model response:

*We thank the reviewers. Changes are marked in the revised paper; section numbers refer to it.*

**R1 (must fix).** *"The title claims LFU beats LRU on skewed workloads, but all workloads
have fixed popularity."* We agree. We retitled the paper "How much does frequency help? LFU
versus LRU on stationary Zipf workloads", stated the scope in the abstract and introduction,
and added a workload whose hot set changes every 2,000 requests (Sec. 4.3, Table 2). There,
LRU beats LFU by about 8 points, which we now report as a boundary of our claim.

**R2 (clarify).** *"Eight seeds per skew seems very few."* The number was fixed in the
pre-registration by a pilot: with a standard deviation of about 0.007, eight paired runs give
a 95% interval half-width of about 0.006, three times smaller than our 2-point minimum effect,
which is the precision the decision needs. The intervals in Table 1 confirm this. We added this
justification to Sec. 3.

**R3 (disagree, politely).** *"The ceiling explanation should be the main contribution."* We
are glad the reviewer finds it interesting, and we agree it is promising. However, it was found
after seeing the data, so presenting it as our main, confirmed result would overstate the
evidence. We kept it in Sec. 5 as exploratory, sharpened its prediction (the peak skew should
move with cache size), and describe in Sec. 7 the pre-registered study that would test it.

Each response quotes the comment, states the decision and points to the change. The second
answer uses numbers from the pre-registration instead of asserting that eight is enough, and
the third declines a flattering suggestion for an integrity reason, while still acting on it.
:::
:::

:::summary
- Research is a **cycle**: problem, literature, rival hypotheses, plan and **pre-registration**, study, analysis, paper, review, revision, talk, next questions.
- A small study done properly has a **paired design**, regenerable seeds, a **decision rule fixed in advance** with a minimum meaningful effect, and intervals for every number.
- Report **mixed results honestly**: a hypothesis not supported stays not supported; investigate surprises in a clearly **exploratory** section and propose how to test them.
- Raise the **obvious objection** yourself (here, workloads that favour one side by construction) and test outside it.
- Generate tables and figures from the pipeline; review others with the res-400 structure; **triage** reviews and answer every comment specifically, narrowing claims where the evidence requires.
- Finish outward: a pitch, a talk and a poster; released code and data; the **next three questions**; and a **research statement** that ties what you did to what you will do.
:::
