---
title: "Learning-augmented algorithms"
minutes: 170
objectives:
  - "Define consistency, robustness and smoothness for algorithms that use untrusted predictions"
  - "Prove the consistency–robustness trade-off of the prediction-based ski-rental algorithm and state its optimality"
  - "Analyse search, Bloom filters and frequency sketches that use learned components"
  - "Implement prediction-based caching and explain why following the predictions blindly fails while predictive marking stays robust"
  - "Identify open problems in the area, including how predictions should be learned and measured"
---

A content-delivery network caches web pages close to its users. Competitive analysis (dsa-430,
lesson 3) says the best deterministic eviction rule is only $k$-competitive and the best
randomised one $H_k$-competitive, because an adversary can always request the page you just
evicted. Yet the operator has years of access logs and a model that predicts, quite accurately,
when each page will be requested next. With perfect predictions, Belady's rule (evict the page
requested furthest in the future) is optimal. With bad predictions it can be a disaster. Can one
algorithm be nearly optimal when the predictions are good, yet never much worse than the
classical guarantee when they are wrong? **Learning-augmented algorithms** (or **algorithms with
predictions**) make this question precise, and since Lykouris and Vassilvitskii's 2018 paper on
caching the answer has turned out to be "yes" for a surprising range of problems. This lesson
gives the definitions, proves the basic trade-offs, runs the main algorithms on synthetic data,
and maps out what is still open.

## Consistency, robustness and smoothness

An algorithm with predictions receives, alongside its input, a **prediction** $\hat y$ of some
unknown quantity $y$ (the number of skiing days, a page's next request time, a key's position).
The **prediction error** $\eta = \eta(\hat y, y)$ is a problem-specific measure, for example
$|\hat y - y|$ or a sum of such terms. For an online minimisation problem with competitive ratio
$\mathrm{ALG}/\mathrm{OPT}$, an algorithm is

* **$\alpha$-consistent** if its competitive ratio is at most $\alpha$ when $\eta = 0$;
* **$\beta$-robust** if its competitive ratio is at most $\beta$ for every prediction, however bad;
* **smooth** if its ratio degrades gracefully, as a continuous function $f(\eta)$ with
  $f(0) = \alpha$.

The ideal is $\alpha$ close to 1 (as good as an offline algorithm when the advice is right) with
$\beta$ within a constant factor of the best classical competitive ratio. The framework was set
out by Lykouris and Vassilvitskii ("Competitive caching with machine learned advice", ICML 2018)
and Purohit, Svitkina and Kumar ("Improving online algorithms via ML predictions", NeurIPS 2018);
the standard survey is Mitzenmacher and Vassilvitskii, "Algorithms with predictions", a chapter in
*Beyond the Worst-Case Analysis of Algorithms* (edited by Roughgarden, 2021).

Two points make this a research area rather than a trick:

1. **The error measure is part of the design.** A good $\eta$ is small for predictions that a
   learning algorithm can actually produce, and big enough to make the analysis go through.
   Choosing it badly makes theorems true but useless.
2. **Predictions must be learnable.** A prediction "the optimal solution" would make every
   problem trivial. Good predictions are low-dimensional and can be learned from past instances
   with few samples, a requirement that recent papers state as a PAC-learning theorem.

## Ski rental with a prediction

Recall ski rental: renting skis costs 1 per day, buying costs $b$, and you do not know the number
$x$ of days you will ski. Buying on day $b$ is 2-competitive, and no deterministic algorithm does
better. Now a forecaster predicts $\hat x$.

:::theorem Prediction-based ski rental (Purohit, Svitkina and Kumar, 2018)
Fix $\lambda \in (0, 1]$. If $\hat x \ge b$, buy at the start of day $\lceil\lambda b\rceil$;
otherwise buy at the start of day $\lceil b/\lambda\rceil$. This algorithm is
$(1+\lambda)$-consistent and $(1 + 1/\lambda)$-robust.
:::

:::proof
Write $\mathrm{OPT} = \min(x, b)$. Buying at the start of day $d$ costs $x$ if $x < d$ and
$d - 1 + b$ if $x \ge d$.

*Robustness.* Case $\hat x \ge b$, $d = \lceil\lambda b\rceil$. If $x < d$ the algorithm pays
$x = \mathrm{OPT}$. If $x \ge d$ it pays $d - 1 + b < \lambda b + b$, while $\mathrm{OPT} =
\min(x, b) \ge \min(d, b) \ge \lambda b$, so the ratio is below $(1+\lambda)/\lambda = 1 +
1/\lambda$. Case $\hat x < b$, $d = \lceil b/\lambda\rceil \ge b$. If $x \le b$ the algorithm
pays $x = \mathrm{OPT}$. If $b < x < d$ it pays $x$ against $\mathrm{OPT} = b$, and $x/b < d/b <
1/\lambda + 1/b \le 1 + 1/\lambda$. If $x \ge d$ it pays $d - 1 + b < b/\lambda + b$ against
$\mathrm{OPT} = b$, a ratio below $1 + 1/\lambda$.

*Consistency* ($\hat x = x$). If $x \ge b$, the first rule applies; since $x \ge b \ge d$ the algorithm buys and pays
$d - 1 + b < \lambda b + b$, while $\mathrm{OPT} = b$: ratio below $1 + \lambda$. If $x < b$, the second rule buys
on day $\lceil b/\lambda\rceil > x$, so it never buys and pays $x = \mathrm{OPT}$. $\blacksquare$
:::

With $\lambda = 1$ we recover the classical break-even algorithm (2-consistent, 2-robust).
Smaller $\lambda$ trusts the prediction more: $\lambda = 0.25$ gives cost within 25% of optimal on
correct predictions, at the price of being at most 5 times worse than optimal on wrong ones.
**Proved:** Wei and Zhang ("Optimal robustness-consistency trade-offs for learning-augmented
online algorithms", NeurIPS 2020) showed that, as $b \to \infty$, no deterministic algorithm can
be $(1+\lambda)$-consistent and better than $(1 + 1/\lambda)$-robust: the trade-off above is
Pareto-optimal. Randomised versions do better, with consistency and robustness linked through
$e/(e-1)$-type curves.

```python run
import math

def cost(b, d, x):
    """Buy at the start of day d (if still skiing), rent before that."""
    return x if x < d else d - 1 + b

def predicted_day(b, lam, xhat):
    return math.ceil(lam * b) if xhat >= b else math.ceil(b / lam)

b = 100
print(" lambda  consistency  robustness   (1+lam, 1+1/lam)")
for lam in [1.0, 0.5, 0.25, 0.1]:
    cons = max(cost(b, predicted_day(b, lam, x), x) / min(x, b) for x in range(1, 4 * b))
    rob = max(cost(b, predicted_day(b, lam, xh), x) / min(x, b)
              for x in range(1, 12 * b) for xh in (0, b))     # only xhat >= b matters
    print(f"{lam:6}  {cons:11.3f}  {rob:10.3f}    ({1 + lam:.2f}, {1 + 1 / lam:.2f})")
```

The measured values match the theorem up to rounding: as $\lambda$ falls, consistency improves and
robustness worsens, exactly along the curve $(1+\lambda, 1+1/\lambda)$.

:::example Choosing the trust parameter
**Problem.** A ski resort's forecaster is right about whether a season will be long ($\hat x \ge
b$) 90% of the time. With $b = 100$, which $\lambda \in \{1, 0.5, 0.25\}$ minimises the
worst-case *expected* ratio, assuming the 10% of wrong forecasts are adversarial?

**Plan.** Use the theorem's bounds: a correct forecast costs at most $1+\lambda$ times OPT, a wrong
one at most $1 + 1/\lambda$ times. Weight them $0.9$ and $0.1$.

**Solution.**

1. $\lambda = 1$: $0.9 \cdot 2 + 0.1 \cdot 2 = 2.00$.
2. $\lambda = 0.5$: $0.9 \cdot 1.5 + 0.1 \cdot 3 = 1.65$.
3. $\lambda = 0.25$: $0.9 \cdot 1.25 + 0.1 \cdot 5 = 1.625$.

**Check.** Minimising $0.9(1+\lambda) + 0.1(1 + 1/\lambda)$ by calculus gives $0.9 =
0.1/\lambda^2$, so $\lambda = 1/3$ and value $\approx 1.6$. The trade-off curve turns a prediction
*accuracy* into a *choice of trust*. (This expectation of worst-case ratios is a modelling
convenience, not a theorem from the papers; it shows how a practitioner might set $\lambda$.)
:::

## Search and data structures with learned components

The second strand began in systems. Kraska, Beutel, Chi, Dean and Polyzotis ("The case for learned
index structures", SIGMOD 2018) replaced a B-tree by a model that predicts where a key sits in a
sorted array, followed by a local search. Why is that safe?

:::theorem Search from a prediction
Let $a$ be a sorted array and $h$ a predicted position for target $t$, whose true position (the
insertion point) is $p$, with error $\eta = |h - p|$. Exponential search from $h$ (probe $h \pm 1,
\pm 2, \pm 4, \dots$ until the target is bracketed, then binary search) uses $O(\log(\eta + 2))$
comparisons, and never more than $O(\log n)$.
:::

:::proof
Suppose $p > h$ (the target lies to the right). The probes at $h + 2^i$, $i = 0, 1, 2, \dots$
stop at the first $i$ with $a[h+2^i] \ge t$ or $h + 2^i \ge n$. Since $a[h + \eta] = a[p] \ge t$,
this happens by the first $i$ with $2^i \ge \eta$, that is after at most $\lceil\log_2\eta\rceil
+ 1$ probes. The answer then lies in the bracket $(h + 2^{i-1}, h + 2^i]$, of length $2^{i-1} <
\eta$, and binary search on it takes at most $\lceil\log_2\eta\rceil + 1$ further probes. The case
$p \le h$ is symmetric. Doubling never goes past the array's ends, so the total is also $O(\log
n)$: the search is robust for free. $\blacksquare$
:::

So a learned index is *consistent* (one or two probes when the model is accurate), *smooth*
($\log\eta$) and *robust* (never worse than binary search, up to a factor 2). The interesting
questions are about the model: how much memory it needs to reach error $\eta$ on a given key
distribution, and how it copes with insertions.

```python run
import bisect, random

class Counting(list):
    probes = 0
    def __getitem__(self, i):
        Counting.probes += 1
        return list.__getitem__(self, i)

def search_from(a, t, h):
    n = len(a)
    h = min(max(h, 0), n)
    if h < n and a[h] < t:                       # target lies to the right
        lo, step = h, 1
        while h + step < n and a[h + step] < t:
            lo, step = h + step, 2 * step
        hi = min(h + step, n)
        return bisect.bisect_left(a, t, lo + 1, hi)
    lo, step = h, 1                              # target lies at h or to the left
    while h - step >= 0 and a[h - step] >= t:
        lo, step = h - step, 2 * step
    return bisect.bisect_left(a, t, max(h - step, 0), lo)

rng = random.Random(1)
a = Counting(sorted(rng.sample(range(10**7), 100_000)))
print(" error   average probes")
for err in [0, 3, 30, 300, 3000, 30000]:
    Counting.probes = 0
    for _ in range(300):
        p = rng.randrange(len(a)); t = list.__getitem__(a, p)     # not counted as a probe
        h = p + rng.randint(-err, err)
        assert search_from(a, t, h) == p
    print(f"{err:6}   {Counting.probes / 300:8.1f}")
print("plain binary search on 100000 keys: about", len(a).bit_length(), "probes")
```

The probe count grows like $2\log_2\eta$ and caps out near twice binary search's 17 probes.

**Learned Bloom filters.** A Bloom filter answers "is $x$ in the set $S$?" with no false negatives
and a false-positive rate (FPR) $\alpha$ using about $1.44\,|S|\log_2(1/\alpha)$ bits. Kraska et
al. put a classifier with score $s(x)$ in front: if $s(x) \ge \tau$, answer yes; otherwise ask a
**backup** Bloom filter that stores only the keys the classifier misses. Mitzenmacher ("A model
for learned Bloom filters and optimizing by sandwiching", NeurIPS 2018) gave the analysis. If the
classifier's false-positive rate on non-keys is $F_p$ and a fraction $F_n$ of keys falls below
$\tau$, the overall FPR is
$$ F_p + (1 - F_p)\,\alpha, $$
where the backup filter, holding $F_n|S|$ keys, achieves FPR $\alpha$. The learned filter wins
when $F_n$ is small enough that the saving on the backup exceeds the model's size. Mitzenmacher
also showed that a small ordinary filter *before* the classifier ("sandwiching") is better still,
and stressed a subtlety: the guarantee is with respect to the distribution of queries the model
was trained for, not every query sequence.

**Learned sketches.** Hsu, Indyk, Katabi and Vakilian ("Learning-based frequency estimation
algorithms", ICLR 2019) trained an oracle that predicts whether an item is a heavy hitter, gave
predicted heavy items their own exact counters, and sent everything else to a Count-Min sketch.
Collisions with heavy items cause most of Count-Min's error, so removing them reduces it sharply
on skewed (Zipfian) data, with proofs under a Zipf model. Exercise 4 builds this.

## Caching with predictions

Back to the hook. Each request at time $i$ comes with a prediction $\hat t_i$ of the next time the
same page will be requested. Let $\eta = \sum_i |\hat t_i - t_i|$, where $t_i$ is the true next
request time.

**Follow the prediction** (the "blind oracle"): on a fault, evict the cached page with the largest
predicted next request time. With $\eta = 0$ this is Belady's rule, so it is 1-consistent. It is
not robust: an adversary that reverses the predictions makes it evict exactly the page needed
next, and its ratio grows with the length of the input.

**Predictive marker** (Lykouris and Vassilvitskii, 2018) embeds the predictions inside the marking
algorithm from dsa-430. Requests are split into **phases**; a page is **marked** when requested;
on a fault, evict an *unmarked* page, and when all cached pages are marked, unmark them all and
start a new phase. Every marking algorithm faults at most $k$ times per phase, while the optimum
faults at least once per phase boundary, so every marking algorithm is $k$-competitive whatever
it evicts. Predictive marker chooses, among unmarked pages, the one with the largest predicted
next request. (The full algorithm also switches to random eviction along long "chains" of
evictions, which makes it $O(\log k)$-robust.)

:::theorem Predictive marker (Lykouris and Vassilvitskii, 2018)
Predictive marker is $O\bigl(1 + \min\bigl(\sqrt{\eta/\mathrm{OPT}}, \log k\bigr)\bigr)$-competitive.
:::

The proof charges each eviction mistake to the prediction error of the pages involved; the square
root appears because a page evicted too early can be blamed only for the gap between its predicted
and true request times. Rohatgi ("Near-optimal bounds for online caching with machine learned
advice", SODA 2020) and Wei ("Better and simpler learning-augmented online caching", APPROX 2020)
improved the dependence on $\eta$ and proved lower bounds showing it is close to optimal
(**proved**).

```python run
import random

def next_use(seq):
    nxt, last = [0] * len(seq), {}
    for i in range(len(seq) - 1, -1, -1):
        nxt[i] = last.get(seq[i], float("inf")); last[seq[i]] = i
    return nxt

def run(seq, k, pred, policy):
    """Simulate a cache of size k; return the number of faults."""
    cache, marked, faults = {}, set(), 0     # cache: page -> (last use, predicted next use)
    for i, p in enumerate(seq):
        if p not in cache:
            faults += 1
            if len(cache) == k:
                if policy == "lru":
                    victim = min(cache, key=lambda q: cache[q][0])
                elif policy == "follow":
                    victim = max(cache, key=lambda q: cache[q][1])
                else:                        # predictive marker
                    unmarked = [q for q in cache if q not in marked]
                    if not unmarked:         # every page marked: a new phase begins
                        marked = set(); unmarked = list(cache)
                    victim = max(unmarked, key=lambda q: cache[q][1])
                del cache[victim]
        cache[p] = (i, pred[i])
        marked.add(p)
    return faults

rng = random.Random(3)
seq = []
for phase in range(30):                      # shifting working sets of 8 pages out of 40
    ws = rng.sample(range(40), 8)
    seq += [rng.choice(ws) for _ in range(40)]
k = 6
truth = next_use(seq)
opt = run(seq, k, truth, "follow")          # following perfect predictions is Belady's rule
print(f"OPT (Belady) = {opt}, LRU = {run(seq, k, truth, 'lru')}")
print("   noise   follow-predictions   predictive-marker")
for sigma in [0, 5, 20, 80, 320, "reversed"]:
    if sigma == "reversed":
        pred = [-t if t != float("inf") else 0 for t in truth]
    else:
        pred = [t + rng.gauss(0, sigma) if t != float("inf") else 10**9 for t in truth]
    print(f"{sigma!s:>8} {run(seq, k, pred, 'follow'):20} {run(seq, k, pred, 'marker'):19}")
```

With accurate predictions both algorithms are close to Belady and far better than LRU. As the
noise grows, following the predictions degrades steadily, and with reversed predictions it faults
on almost every request, while predictive marker stays within the marking guarantee.

## Robustness for free, and the wider landscape

Is robustness always achievable at constant cost? For a large class of problems, yes:

* **Combining algorithms.** For metrical task systems (which include caching and $k$-server), two
  online algorithms can be combined into one whose cost is $O(1)$ times the better of the two, by
  following one until its cost exceeds a growing threshold and then switching (an idea going back
  to Fiat, Rabani and Ravid, 1994). Antoniadis, Coester, Eliáš, Polak and Simon ("Online metric
  algorithms with untrusted predictions", ICML 2020) used this to robustify any prediction-following
  algorithm: run it alongside a classical competitive algorithm and switch.
* **Primal-dual with predictions.** Bamas, Maggiori and Svensson ("The primal-dual method for
  learning augmented algorithms", NeurIPS 2020) built predictions into the online primal-dual
  method of dsa-430's lesson 2, covering set cover, ski rental and TCP acknowledgement at once.
* **Warm starts for offline algorithms.** Dinitz, Im, Lavastida, Moseley and Vassilvitskii
  ("Faster matchings via learned duals", NeurIPS 2021) started the Hungarian algorithm from
  predicted dual variables, with running time that scales with the $\ell_1$ distance between the
  predicted and optimal duals, and proved that good duals can be learned from few past instances.
* **Mechanism design with predictions.** Agrawal, Balkanski, Gkatzelis, Ou and Tan
  ("Learning-augmented mechanism design: leveraging predictions for facility location", EC 2022)
  asked for strategyproof mechanisms that are near-optimal when predictions are right; lesson 5
  explains why incentives make this harder.
* **Sorting, secretaries, scheduling.** Bai and Coester ("Sorting with predictions", NeurIPS 2023)
  sorted with $O(\sum_i \log\eta_i)$ comparisons; Antoniadis, Gouleakis, Kleer and Kolev ("Secretary
  and online matching problems with machine learned advice", NeurIPS 2020) did the same for
  secretary problems; Purohit et al.'s original paper also treated non-clairvoyant scheduling.

:::example Is robustness ever impossible to get for free?
**Problem.** Show that in ski rental, no deterministic algorithm is $1$-consistent and
$\beta$-robust for any finite $\beta$.

**Plan.** A 1-consistent algorithm must match the offline optimum whenever the prediction is
correct. Fix one prediction and compare two possible truths.

**Solution.**

1. Suppose the prediction is $\hat x = 2b$. If the truth is also $x = 2b$, then $\mathrm{OPT} = b$
   (buy at once).
2. An algorithm that buys on day $d \ge 2$ pays $d - 1 + b > b$ if $d \le 2b$, and $2b > b$ if it
   never buys during the season. So 1-consistency forces it to buy on day 1 whenever it is told
   $\hat x = 2b$.
3. Now let the prediction still be $\hat x = 2b$ but the truth be $x = 1$. The algorithm sees the
   same input as before, so it buys on day 1 and pays $b$, while $\mathrm{OPT} = 1$. The ratio is
   $b$, unbounded as $b$ grows.

**Check.** The argument used only that the algorithm's action depends on the prediction, not on
the truth. Perfect consistency forces total trust, so some robustness must always be paid for; the
Wei–Zhang theorem quantifies exactly how much.
:::

## Open problems and leads

| Question | Status | A concrete lead |
|---|---|---|
| The right error measure for each problem | open, problem by problem | For caching, compare $\eta = \sum|\hat t_i - t_i|$ with rank-based errors on real traces (the experiment above with real access logs, such as public CDN or storage traces). |
| Learnability of predictions | partly proved (matching duals, some scheduling) | Pick an online problem with a known consistent/robust algorithm and prove a sample-complexity bound for learning its prediction (the "learned duals" paper is the template). |
| Multiple or distributional predictions | open | What if you receive $m$ predictions, or a distribution? Start with ski rental and $m$ forecasts; compare with expert-advice algorithms. |
| Optimal trade-offs beyond ski rental | partly proved | Pareto-optimal consistency/robustness curves are known for ski rental and a few others; try online bipartite matching or the secretary problem with a small exhaustive search for the curve, as in exercise 6. |
| Predictions in data structures under updates | open | Learned indexes with insertions: prove a bound on re-training cost versus search cost for a simple model (piecewise linear). |
| Graph algorithms with predictions | open, active | Shortest paths and max flow with predicted potentials or flows: does a good warm start turn lesson 2's algorithms into ones whose time depends on the error? |

:::warning Common mistakes
1. **Reporting consistency without robustness.** An algorithm that is perfect with perfect
   predictions is easy (follow them). The content of a result is the robustness bound.
2. **An error measure tailored to the proof.** If $\eta$ is large for predictions any practical
   model makes, the smoothness bound is vacuous. Check $\eta$ on realistic predictions.
3. **Forgetting the model's cost.** A learned Bloom filter's memory includes the model. Compare
   total memory, not just the backup filter.
4. **Training and testing on the same distribution, then claiming worst-case guarantees.** The FPR
   of a learned filter holds for queries like the training data; adversarial queries can have any
   FPR up to the classifier's.
5. **Confusing consistency with average-case analysis.** Consistency is still a worst-case bound
   over inputs, given correct predictions; it is not an expectation over a data distribution.
6. **Ignoring rounding in small examples.** The ski-rental bounds $1+\lambda$ and $1 + 1/\lambda$
   hold up to $O(1/b)$ terms; with $b = 5$ the measured ratios can differ noticeably.
:::

:::quiz Quick check
- q: "The prediction-based ski-rental algorithm with $\\lambda = 0.2$ has which consistency and robustness?"
  options: ["1.2 and 6", "0.2 and 5", "1.2 and 5", "2 and 2"]
  answer: A
  solution: |
    1. Consistency is $1 + \lambda = 1.2$.
    2. Robustness is $1 + 1/\lambda = 1 + 5 = 6$: **A**.
    3. B gives $\lambda$ and $1/\lambda$ without the 1; C forgets the 1 in robustness; D is the classical $\lambda = 1$ algorithm.
- q: "Exponential search from a predicted position with error $\\eta = 1000$ in an array of $10^9$ keys needs roughly how many comparisons?"
  options: ["About 20", "About 30", "About 1000", "About 2"]
  answer: A
  solution: |
    1. Doubling reaches a bracket after about $\log_2 1000 \approx 10$ probes.
    2. Binary search in the bracket needs about 10 more: about **20**, option **A**.
    3. B is plain binary search on $10^9$ keys ($\log_2 10^9 \approx 30$), which ignores the prediction; C is a linear scan; D would need a perfect prediction.
- q: "Why is every marking algorithm $k$-competitive for paging, whatever page it evicts among the unmarked ones?"
  options: ["It faults at most $k$ times per phase and OPT faults at least once per phase boundary", "It never evicts a page that will be requested again", "Unmarked pages are never requested again in the same phase", "It simulates Belady's rule"]
  answer: A
  solution: |
    1. A phase contains requests to exactly $k$ distinct pages; each is faulted on at most once in the phase because it is marked afterwards and never evicted while marked.
    2. A phase plus the first request of the next involves $k+1$ distinct pages, so OPT faults at least once per such window.
    3. Hence the ratio is at most $k$: **A**. B and D describe Belady's offline rule; C is false.
- q: "Which statements are proved results? Select all that apply."
  type: multi
  options: ["For ski rental, no deterministic algorithm is $(1+\\lambda)$-consistent and better than $(1 + 1/\\lambda)$-robust as $b \\to \\infty$", "Following caching predictions blindly is $O(\\log k)$-robust", "Predictive marker is $O(1 + \\min(\\sqrt{\\eta/\\mathrm{OPT}}, \\log k))$-competitive", "A learned Bloom filter has no false negatives if the backup filter stores the keys the classifier rejects"]
  answer: [A, C, D]
  solution: |
    1. A: Wei and Zhang (2020).
    2. B: false; reversed predictions make the blind oracle fault on almost every request.
    3. C: Lykouris and Vassilvitskii (2018).
    4. D: every key either passes the classifier or is in the backup filter, which has no false negatives.
    5. So **A, C and D**.
:::

## Exercises

:::exercise [easy] Ski rental with a forecast
Write `ski_cost(b, lam, xhat, x)` returning the cost of the prediction-based algorithm (buy at the
start of day $\lceil\lambda b\rceil$ if `xhat >= b`, else at day $\lceil b/\lambda\rceil$) when
the true number of days is `x`.

```python starter
import math

def ski_cost(b, lam, xhat, x):
    # your code here
    pass
```

```python tests
assert ski_cost(10, 0.5, 12, 12) == 4 + 10, "buy on day 5: rent 4 days, then buy"
assert ski_cost(10, 0.5, 3, 3) == 3, "short season predicted correctly: never buy"
assert ski_cost(10, 0.5, 12, 4) == 4, "season ends before the buying day"
assert ski_cost(10, 0.5, 3, 50) == 19 + 10, "buy on day 20"
for b in [20, 50]:
    for lam in [1.0, 0.5, 0.25]:
        for x in range(1, 6 * b):
            opt = min(x, b)
            assert ski_cost(b, lam, x, x) <= (1 + lam) * opt + 1e-9, (b, lam, x)
            for xhat in (1, b):
                assert ski_cost(b, lam, xhat, x) <= (1 + 1 / lam) * opt + 1, (b, lam, xhat, x)
```

:::solution
```python
import math

def ski_cost(b, lam, xhat, x):
    d = math.ceil(lam * b) if xhat >= b else math.ceil(b / lam)
    return x if x < d else d - 1 + b
```
Buying at the start of day $d$ means renting on days $1, \dots, d-1$. The tests check the two
guarantees from the theorem: exact consistency $1+\lambda$, and robustness $1 + 1/\lambda$ up to
an additive 1 that absorbs the rounding of $\lceil b/\lambda\rceil$.
:::
:::

:::exercise [easy] Search from a hint
Write `search_from_hint(a, t, h)` returning `bisect_left(a, t)` (the first index whose value is
at least `t`) by exponential search outward from the hint `h`. It must probe at most $4\lceil\log_2
(|h - p| + 2)\rceil + 4$ entries, where $p$ is the answer. (The tests count probes with a list
subclass.)

```python starter
import bisect

def search_from_hint(a, t, h):
    # your code here
    pass
```

```python tests
import bisect, math, random
class Probe(list):
    count = 0
    def __getitem__(self, i):
        Probe.count += 1
        return list.__getitem__(self, i)
r = random.Random(4)
for _ in range(400):
    vals = sorted(r.sample(range(10000), r.randint(1, 3000)))
    a = Probe(vals)
    t = r.randint(-5, 10005)
    p = bisect.bisect_left(vals, t)
    h = min(max(p + r.choice([0, 1, -1, 7, -40, 900, -2000]), 0), len(vals))
    Probe.count = 0
    got = search_from_hint(a, t, h)
    assert got == p, (t, h, got, p)
    assert Probe.count <= 4 * math.ceil(math.log2(abs(h - p) + 2)) + 4, (Probe.count, abs(h - p))
```

:::hint
If `h < len(a)` and `a[h] < t`, the answer is to the right: probe `h + 1, h + 2, h + 4, ...`
until a value is at least `t` or you pass the end, then binary search between the last two
probes with `bisect.bisect_left(a, t, lo, hi)`. Otherwise the answer is at most `h`: probe
leftwards until a value is below `t`.
:::

:::solution
```python
import bisect

def search_from_hint(a, t, h):
    n = len(a)
    h = min(max(h, 0), n)
    if h < n and a[h] < t:
        lo, step = h, 1                    # invariant: a[lo] < t
        while h + step < n and a[h + step] < t:
            lo, step = h + step, 2 * step
        hi = min(h + step, n)              # a[hi] >= t, or hi == n
        return bisect.bisect_left(a, t, lo + 1, hi)
    hi, step = h, 1                        # invariant: answer <= hi
    while h - step >= 0 and a[h - step] >= t:
        hi, step = h - step, 2 * step
    lo = max(h - step, 0)                  # a[lo] < t, or lo == 0
    return bisect.bisect_left(a, t, lo, hi)
```
The doubling phase stops once the step exceeds the distance to the answer, after about
$\log_2(\eta+1)$ probes, and leaves a bracket no longer than the last step, which is at most
twice the distance; binary search on it takes about as many probes again. Every probe in
`bisect_left` goes through `__getitem__`, so the count is honest.
:::
:::

:::exercise [medium] Choosing a learned Bloom filter's threshold
A learned Bloom filter has classifier scores for the keys and for a sample of non-keys. For a
threshold $\tau$, keys with score below $\tau$ go to a backup Bloom filter. With a budget of
`bits` bits for the backup, the backup's false-positive rate is $\alpha = 2^{-\text{bits}/(1.44
n_b)}$ for $n_b > 0$ keys (and the backup is not needed if $n_b = 0$). The overall false-positive
rate is $F_p + (1 - F_p)\alpha$, where $F_p$ is the fraction of non-keys with score $\ge \tau$.
Write `best_threshold(key_scores, nonkey_scores, bits)` returning `(tau, fpr)` minimising the
FPR over all thresholds in `sorted(set(key_scores + nonkey_scores)) + [inf]`.

```python starter
def best_threshold(key_scores, nonkey_scores, bits):
    # your code here
    pass
```

```python tests
import random, math
tau, f = best_threshold([0.9, 0.8, 0.95], [0.1, 0.2, 0.3, 0.85], 100)
assert tau == 0.9, tau
assert abs(f - (0 + (1 - 0) * 2 ** (-100 / (1.44 * 1)))) < 1e-12, f
r = random.Random(5)
keys = [min(1, max(0, r.gauss(0.75, 0.15))) for _ in range(500)]
non = [min(1, max(0, r.gauss(0.3, 0.15))) for _ in range(2000)]
tau, f = best_threshold(keys, non, 2000)
def fpr(t):
    fp = sum(s >= t for s in non) / len(non)
    nb = sum(s < t for s in keys)
    a = 2 ** (-2000 / (1.44 * nb)) if nb else 0.0
    return fp + (1 - fp) * a
cands = sorted(set(keys + non)) + [math.inf]
assert abs(f - fpr(tau)) < 1e-12
assert abs(f - min(fpr(t) for t in cands)) < 1e-12
assert f < fpr(math.inf), "the learned filter should beat a plain filter here"
```

:::solution
```python
import math

def best_threshold(key_scores, nonkey_scores, bits):
    best = None
    for tau in sorted(set(key_scores + nonkey_scores)) + [math.inf]:
        fp = sum(s >= tau for s in nonkey_scores) / len(nonkey_scores)
        nb = sum(s < tau for s in key_scores)
        alpha = 2 ** (-bits / (1.44 * nb)) if nb else 0.0
        f = fp + (1 - fp) * alpha
        if best is None or f < best[1]:
            best = (tau, f)
    return best
```
A low threshold lets many non-keys through the classifier ($F_p$ large) but leaves the backup
small and accurate; a high threshold does the opposite, and $\tau = \infty$ is a plain Bloom
filter holding every key. The optimum balances the two, which is Mitzenmacher's analysis in
miniature. In the first test, $\tau = 0.9$ rejects every non-key ($F_p = 0$) and sends only the
key with score 0.8 to the backup, whose 100 bits then give $\alpha = 2^{-100/1.44}$; a plain filter
($\tau = \infty$) would spread the same bits over three keys.
:::
:::

:::exercise [medium] Count-Min with a heavy-hitter oracle
Write a class `LearnedCountMin(width, depth, heavy, seed)` that keeps **exact** counters for the
items in the set `heavy` and a Count-Min sketch (hash $((ax + b) \bmod p) \bmod w$, $p = 2^{61}-1$,
$a, b$ from `random.Random(seed)`) for all other integer items. Methods: `update(x)` and
`query(x)`.

```python starter
import random

class LearnedCountMin:
    def __init__(self, width, depth, heavy, seed=0):
        pass
    def update(self, x):
        pass
    def query(self, x):
        pass
```

```python tests
import random
from collections import Counter
r = random.Random(6)
stream = [min(int(r.paretovariate(0.9)), 5000) for _ in range(30000)]
f = Counter(stream)
heavy = {x for x, _ in f.most_common(20)}
L = LearnedCountMin(200, 1, heavy, seed=1)     # one row makes the effect easy to see
P = LearnedCountMin(200, 1, set(), seed=1)
for x in stream:
    L.update(x); P.update(x)
for x in heavy:
    assert L.query(x) == f[x], "heavy items are counted exactly"
light = [x for x in f if x not in heavy]
assert all(L.query(x) >= f[x] for x in light), "Count-Min never underestimates"
errL = sum(L.query(x) - f[x] for x in light)
errP = sum(P.query(x) - f[x] for x in light)
assert errL < 0.5 * errP, (errL, errP)
```

:::hint
Store the exact counts in a `Counter`. The sketch is a `depth x width` table of zeros plus a list
of `(a, b)` pairs, one per row.
:::

:::solution
```python
import random
from collections import Counter

class LearnedCountMin:
    P = (1 << 61) - 1
    def __init__(self, width, depth, heavy, seed=0):
        rng = random.Random(seed)
        self.w, self.heavy = width, set(heavy)
        self.exact = Counter()
        self.rows = [[0] * width for _ in range(depth)]
        self.hash = [(rng.randrange(1, self.P), rng.randrange(self.P)) for _ in range(depth)]
    def _cells(self, x):
        return [((a * x + b) % self.P) % self.w for a, b in self.hash]
    def update(self, x):
        if x in self.heavy:
            self.exact[x] += 1
            return
        for row, c in zip(self.rows, self._cells(x)):
            row[c] += 1
    def query(self, x):
        if x in self.heavy:
            return self.exact[x]
        return min(row[c] for row, c in zip(self.rows, self._cells(x)))
```
Count-Min's error for an item is the total count of other items hashed to its cells. In a
Zipfian stream most of that mass belongs to a handful of heavy items, so moving them to exact
counters removes most collisions. The plain sketch (`heavy = set()`) pays for them in every row.
The test uses a single row, where the effect is dramatic (the total overestimate drops by a
factor of about four); with three rows the minimum over rows already dodges many heavy
collisions and the gain is smaller, which is itself worth measuring. (In a fair comparison the 20
exact counters, with their keys, use memory too.)
:::
:::

:::exercise [hard] Predictive marking
Write `predictive_marker(seq, k, pred)` returning the number of faults of the marking algorithm
that, on a fault with a full cache, evicts the **unmarked** cached page with the largest
prediction `pred[i]` recorded at that page's most recent request `i` (if every cached page is
marked, first unmark all of them: a new phase). Each request marks its page.

```python starter
def predictive_marker(seq, k, pred):
    # your code here
    pass
```

```python tests
import random
def next_use(seq):
    nxt, last = [0] * len(seq), {}
    for i in range(len(seq) - 1, -1, -1):
        nxt[i] = last.get(seq[i], float("inf")); last[seq[i]] = i
    return nxt
def belady(seq, k):
    nu, cache, faults = next_use(seq), {}, 0
    for i, p in enumerate(seq):
        if p not in cache:
            faults += 1
            if len(cache) == k:
                del cache[max(cache, key=cache.get)]
        cache[p] = nu[i]
    return faults
assert predictive_marker([1, 2, 3, 1, 2, 3], 3, [0] * 6) == 3
r = random.Random(7)
for _ in range(300):
    k = r.randint(1, 5)
    seq = [r.randrange(r.randint(k + 1, 3 * k)) for _ in range(r.randint(5, 120))]
    opt = belady(seq, k)
    garbage = [r.random() for _ in seq]
    assert predictive_marker(seq, k, garbage) <= k * (opt + 1), "every marking algorithm is k-competitive"
    perfect = predictive_marker(seq, k, next_use(seq))
    assert opt <= perfect <= 2 * opt + k, (perfect, opt)     # an empirical sanity check
```

:::hint
Keep a dictionary `cache` from page to its latest prediction and a set `marked`. On a fault with a
full cache, compute the unmarked pages; if there are none, clear `marked`. Then evict the
unmarked page with the largest stored prediction. Finally store `pred[i]` for the requested page
and mark it.
:::

:::solution
```python
def predictive_marker(seq, k, pred):
    cache, marked, faults = {}, set(), 0
    for i, p in enumerate(seq):
        if p not in cache:
            faults += 1
            if len(cache) == k:
                unmarked = [q for q in cache if q not in marked]
                if not unmarked:
                    marked = set()
                    unmarked = list(cache)
                victim = max(unmarked, key=lambda q: cache[q])
                del cache[victim]
        cache[p] = pred[i]
        marked.add(p)
    return faults
```
Robustness comes from the marking structure alone: in each phase at most $k$ distinct pages are
requested and each causes at most one fault, while Belady (OPT) faults at least once for every
new phase after the first, giving at most $k(\mathrm{OPT} + 1)$ faults with *any* predictions,
as the garbage-prediction test confirms. The perfect-prediction test is only an empirical check:
predictive marker with exact predictions behaves close to Belady on random sequences, but the
simplified version here has no proved bound of that exact form (the paper's version adds random
eviction along long chains to get its $O(\log k)$ robustness).
:::
:::

:::exercise [hard] The ski-rental Pareto frontier, by brute force
Restrict to deterministic algorithms that use only whether $\hat x \ge b$: they buy on day $d_1$
when $\hat x \ge b$ and on day $d_2$ otherwise, with $1 \le d_1, d_2 \le 3b$. Write
`pareto(b)` returning the sorted list of distinct Pareto-optimal `(consistency, robustness)`
pairs, where consistency is the worst ratio over $x$ with $\hat x = x$ and robustness the worst
ratio over all $x$ and both branches, for $x = 1, \dots, 4b$. A pair is Pareto-optimal if no
other achievable pair is at least as good in both coordinates and better in one.

```python starter
def pareto(b):
    # your code here
    pass
```

```python tests
from fractions import Fraction
def cost(b, d, x):
    return x if x < d else d - 1 + b
def ratio(b, d, xs):
    return max(Fraction(cost(b, d, x), min(x, b)) for x in xs)
b = 6
P = pareto(b)
xs = range(1, 4 * b + 1)
achievable = set()
for d1 in range(1, 3 * b + 1):
    for d2 in range(1, 3 * b + 1):
        cons = max(ratio(b, d1, range(b, 4 * b + 1)), ratio(b, d2, range(1, b)))
        rob = max(ratio(b, d1, xs), ratio(b, d2, xs))
        achievable.add((cons, rob))
assert P == sorted(set(P)), "sorted and distinct"
for c, r in P:
    assert (c, r) in achievable
    assert not any(c2 <= c and r2 <= r and (c2, r2) != (c, r) for c2, r2 in achievable)
for c, r in achievable:
    assert any(c2 <= c and r2 <= r for c2, r2 in P), "every achievable pair is dominated"
assert min(P)[0] == 1, "perfect consistency is achievable (at large robustness cost)"
```

:::hint
For a single buying day $d$, the worst ratio over a range of $x$ values is one `max`. Consistency
splits by branch: days $x \ge b$ are judged with $d_1$ (and $\mathrm{OPT} = b$), days $x < b$
with $d_2$. Use `fractions.Fraction` so equal ratios compare exactly, collect all pairs, then
filter the dominated ones.
:::

:::solution
```python
from fractions import Fraction

def pareto(b):
    def cost(d, x):
        return x if x < d else d - 1 + b
    def worst(d, xs):
        return max(Fraction(cost(d, x), min(x, b)) for x in xs)
    xs = range(1, 4 * b + 1)
    pts = set()
    for d1 in range(1, 3 * b + 1):
        for d2 in range(1, 3 * b + 1):
            cons = max(worst(d1, range(b, 4 * b + 1)), worst(d2, range(1, b)))
            rob = max(worst(d1, xs), worst(d2, xs))
            pts.add((cons, rob))
    return sorted(p for p in pts
                  if not any(q[0] <= p[0] and q[1] <= p[1] and q != p for q in pts))
```
Exact fractions avoid treating $1.4999999$ and $1.5$ as different points. Printing `pareto(20)`
as floats shows the discrete version of the curve $(1+\lambda, 1+1/\lambda)$: perfect
consistency 1 is reachable (buy on day 1 when told the season is long, never buy early otherwise),
but only with robustness exactly $b$, and the frontier bends through about $(1.5, 2.73)$ and
$(1.95, 1.95)$, the discrete versions of $(1.5, 3)$ and $(2, 2)$; the gaps are the $O(1/b)$
rounding terms, which vanish as $b$ grows. This
brute-force style is how one *conjectures* optimal trade-off curves for new problems before
proving them.
:::
:::

:::summary
- Algorithms with predictions take an untrusted forecast; they are judged by consistency (ratio with perfect predictions), robustness (ratio with any predictions) and smoothness (graceful degradation in an error measure $\eta$).
- Ski rental with a prediction achieves $(1+\lambda)$-consistency and $(1+1/\lambda)$-robustness, and this deterministic trade-off is optimal (Wei and Zhang, 2020); perfect consistency forces unbounded robustness.
- Learned indexes are safe because exponential search from a predicted position costs $O(\log\eta)$ and never more than about twice binary search; learned Bloom filters and sketches trade model accuracy for memory, with analyses by Mitzenmacher and by Hsu, Indyk, Katabi and Vakilian.
- Following caching predictions blindly is consistent but not robust; embedding them in the marking algorithm (Lykouris and Vassilvitskii, 2018) keeps $O(\log k)$ robustness with ratio $O(1 + \sqrt{\eta/\mathrm{OPT}})$ when predictions are good.
- General tools: combining algorithms for metrical task systems, primal-dual with predictions, warm-started offline algorithms with learnable predictions, and mechanism design with predictions.
- Open problems centre on choosing error measures, proving learnability, handling several or distributional predictions, and extending the theory to data structures and fast graph algorithms.
:::
