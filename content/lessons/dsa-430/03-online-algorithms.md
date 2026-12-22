---
title: "Online algorithms"
minutes: 105
objectives:
  - "Define the competitive ratio and explain the roles of the offline optimum and the adversary"
  - "Solve ski rental optimally among deterministic algorithms and prove the matching lower bound"
  - "Prove that LRU is k-competitive, that no deterministic paging algorithm does better, and that randomised marking is O(log k)-competitive"
  - "Use a potential function to prove that move-to-front is 2-competitive for list update"
---

Your laptop's processor has a cache that holds a few thousand blocks of memory. Every time a
program touches a block that is not in the cache, the processor stalls for hundreds of
cycles while it fetches it, and it must evict some other block to make room. Which one? The
right answer depends on which blocks the program will touch *next*, and the processor cannot
see the future. This is the shape of an **online problem**: requests arrive one at a time,
each must be answered immediately and irrevocably, and the input is revealed only as you go.
Caches, ride-hailing dispatch, ad allocation, load balancing on servers and stock trading are
all online. This lesson asks how to measure an algorithm that must act without knowing the
future, and proves some of the most elegant results in algorithms about it.

## Competitive analysis

An **online algorithm** receives a request sequence $\sigma = \sigma_1 \sigma_2 \dots$ and
must serve $\sigma_t$ before seeing $\sigma_{t+1}$. An **offline algorithm** sees all of
$\sigma$ in advance. Write $\mathrm{ALG}(\sigma)$ for the online algorithm's cost and
$\mathrm{OPT}(\sigma)$ for the optimal offline cost.

A deterministic online algorithm is **$c$-competitive** if there is a constant $b$ such that
for every request sequence
$$\mathrm{ALG}(\sigma) \le c \cdot \mathrm{OPT}(\sigma) + b.$$
The least such $c$ is its **competitive ratio**. (If $b = 0$ is possible, the algorithm is
**strictly** $c$-competitive.) This is the online analogue of an approximation ratio, but the
reason we lose is different: not lack of computing time, but lack of *information*. An
online algorithm may run in exponential time and still be far from optimal.

It helps to think of an **adversary** who knows your algorithm and builds the worst sequence
for it. For a deterministic algorithm, the adversary can simulate you, so it knows your
state exactly. For a **randomised** algorithm we use the **oblivious adversary**: it knows
your algorithm but not your coin flips, and must fix $\sigma$ in advance. A randomised
algorithm is $c$-competitive if $\mathbb{E}[\mathrm{ALG}(\sigma)] \le c\,\mathrm{OPT}(\sigma) +
b$ for every $\sigma$. As you will see, randomness can help enormously, precisely because the
adversary cannot predict you.

## Ski rental: the simplest online problem

You are on a ski holiday of unknown length. Renting skis costs 1 per day; buying costs $B$
(an integer). Each morning you learn only that today you ski again. When should you buy?
If you knew the number of days $d$, you would pay $\mathrm{OPT}(d) = \min(d, B)$.

The **break-even** algorithm rents for $B - 1$ days and buys on day $B$.

:::theorem Break-even is optimal among deterministic algorithms
Break-even is $(2 - \tfrac1B)$-competitive, and no deterministic algorithm has a smaller
competitive ratio.
:::

:::proof
*Upper bound.* If $d < B$, break-even only rents and pays $d = \mathrm{OPT}$. If $d \ge B$, it
pays $(B - 1) + B = 2B - 1$ while $\mathrm{OPT} = B$, a ratio of $2 - 1/B$.

*Lower bound.* A deterministic algorithm is described by the day $j$ on which it buys (or
never, which is unboundedly bad as $d$ grows). The adversary ends the season on day $j$, right
after the purchase. The algorithm pays $(j - 1) + B$ and $\mathrm{OPT} = \min(j, B)$. If $j \le
B$ the ratio is $1 + \frac{B-1}{j} \ge 1 + \frac{B-1}{B} = 2 - \frac1B$. If $j > B$ the ratio is
$\frac{j - 1 + B}{B} \ge \frac{2B}{B} = 2$. $\blacksquare$
:::

This "rent or buy" pattern is everywhere: whether to spin or block on a lock, keep a disk
spinning or power it down, keep a cloud server or release it, use a TCP connection or close
it. A randomised algorithm that buys on day $j$ with probability proportional to
$(1 - 1/B)^{B - j}$ achieves $\frac{e}{e-1} \approx 1.58$ against an oblivious adversary
(Karlin, Manasse, McGeoch and Owicki), and that is optimal.

```python run
def break_even_cost(B, d):
    return d if d < B else (B - 1) + B

def ratio_of_buying_on(j, B, horizon=200):
    """Worst ratio over season lengths d for the rule 'buy on day j'."""
    worst = 0
    for d in range(1, horizon):
        cost = d if d < j else (j - 1) + B
        worst = max(worst, cost / min(d, B))
    return worst

B = 10
print("break-even worst ratio:", max(break_even_cost(B, d) / min(d, B) for d in range(1, 200)))
for j in [1, 5, 9, 10, 11, 20]:
    print(f"buy on day {j:2d}: worst ratio {ratio_of_buying_on(j, B):.3f}")
```

Every choice of $j$ other than $B$ is worse, exactly as the proof says.

## Paging: the offline optimum and LRU

In **paging**, a fast memory (the cache) holds $k$ pages; requests are pages; a request for a
page not in the cache is a **fault** (cost 1) and the page must be loaded, evicting another if
the cache is full. Requests for cached pages cost 0.

Offline, the problem is solved exactly by **Belady's rule** (1966), often called **FIF**
(furthest in future): on a fault, evict the cached page whose next request is furthest away
(or never). Its optimality has an exchange proof: given any optimal schedule that agrees with
FIF for the first $t$ steps and differs at step $t + 1$, you can modify it to also agree at
step $t+1$ without increasing the number of faults. FIF is our $\mathrm{OPT}$.

Online, common rules are **LRU** (evict the least recently used page), **FIFO** (evict the page
loaded longest ago) and **LFU** (least frequently used). To analyse them, cut the sequence into
**phases**: phase 1 starts at the first request and each phase is the longest stretch
containing at most $k$ distinct pages. So each phase (except perhaps the last) contains exactly
$k$ distinct pages, and the first request of the next phase is a $(k+1)$-th.

:::theorem LRU is $k$-competitive (Sleator and Tarjan, 1985)
For every sequence, $\mathrm{LRU}(\sigma) \le k \cdot \mathrm{OPT}(\sigma) + k$.
:::

:::proof
*LRU faults at most $k$ times per phase.* Once a page $p$ is requested in a phase, it stays
in the cache for the rest of that phase: to evict $p$, LRU would need $k$ *other* distinct
pages to be requested after $p$'s last request, giving $k + 1$ distinct pages in the phase,
which is impossible. So each of the $k$ distinct pages of a phase causes at most one fault.

*OPT faults at least once per phase boundary.* Let $p$ be the first request of phase $i$.
Consider the window from just after that request up to and including the first request of
phase $i+1$. Phase $i$ contains $k$ distinct pages, and the first request of phase $i+1$ is a
new one, so the window contains $k$ distinct pages different from $p$. Right after serving
$p$, OPT has $p$ in its cache plus at most $k - 1$ other pages, so at least one of those $k$
pages is missing and OPT faults inside the window. The windows of different phases are
disjoint, so with $P$ phases, $\mathrm{OPT} \ge P - 1$.

Combining, $\mathrm{LRU} \le kP \le k(\mathrm{OPT} + 1)$. $\blacksquare$
:::

The same proof works for FIFO and for any **marking**-style algorithm that never evicts a page
requested in the current phase.

:::theorem No deterministic algorithm beats $k$
For every deterministic paging algorithm $A$ and every $n$, there is a sequence of length $n$
over $k + 1$ pages with $A(\sigma) = n$ (after the cache fills) and $\mathrm{OPT}(\sigma) \le
n/k + k$.
:::

:::proof
With $k + 1$ pages and a cache of size $k$, exactly one page is always missing from $A$'s full
cache. The adversary always requests it, so $A$ faults on every request. For OPT use FIF: when
it faults on a request at time $t$, its cache then holds every page except the requested one;
it evicts the page $q$ whose next request is furthest. Every other cached page is requested
before $q$ is (or never again), so the next fault, which can only be a request for $q$, comes
after at least $k - 1$ requests to the other pages, at time $t + k$ or later. So after the
first $k$ cold faults, FIF faults at most once every $k$ requests. $\blacksquare$
:::

So $k$ is the right answer for deterministic paging: LRU is optimal in the competitive sense.
In practice LRU does far better than $k$ times optimal because real programs have
**locality of reference**; competitive analysis deliberately ignores that, which is both its
strength (no assumptions) and its weakness (it cannot tell LRU from FIFO, though LRU is usually
better).

```python run
from collections import OrderedDict

def lru_faults(seq, k):
    cache, faults = OrderedDict(), 0
    for p in seq:
        if p in cache:
            cache.move_to_end(p)
        else:
            faults += 1
            if len(cache) == k:
                cache.popitem(last=False)     # least recently used is first
            cache[p] = True
    return faults

def opt_faults(seq, k):                       # Belady's furthest-in-future
    cache, faults = set(), 0
    for t, p in enumerate(seq):
        if p in cache:
            continue
        faults += 1
        if len(cache) == k:
            def next_use(q):
                for s in range(t + 1, len(seq)):
                    if seq[s] == q:
                        return s
                return float("inf")
            cache.remove(max(cache, key=next_use))
        cache.add(p)
    return faults

k = 4
cyclic = [i % (k + 1) for i in range(200)]    # the adversary's sequence against LRU
print("cyclic over k+1 pages: LRU", lru_faults(cyclic, k), " OPT", opt_faults(cyclic, k))
import random
rng = random.Random(0)
local = [rng.choice(range(6)) if rng.random() < 0.9 else rng.choice(range(6, 40)) for _ in range(200)]
print("sequence with locality: LRU", lru_faults(local, k), " OPT", opt_faults(local, k))
```

:::example LRU against OPT by hand
**Problem.** Cache size $k = 3$, sequence `a b c d a b e a b c d e`. Count the faults of LRU
and of FIF, and check the theorem.

**Plan.** Trace both caches step by step; split into phases for the bound.

**Solution.**

1. LRU: `a b c` fault (cold). `d` evicts `a`. `a` evicts `b`. `b` evicts `c`. `e` evicts `d`.
   `a`, `b` hit. `c` evicts `e`. `d` evicts `a`. `e` evicts `b`. Faults: 3 + 4 + 3 = **10**.
2. FIF: `a b c` fault. `d`: next uses are `a`@5, `b`@6, `c`@10 (1-based), evict `c`.
   `a b` hit. `e`: cache `a b d`, next uses `a`@8, `b`@9, `d`@11, evict `d`. `a b` hit.
   `c`: cache `a b e`, `a` and `b` are never used again, evict `a`. `d`: evict `b`. `e` hit.
   Faults: 3 + 1 + 1 + 1 + 1 = **7**.
3. Phases of at most 3 distinct pages: `a b c` | `d a b` | `e a b` | `c d e`. Four phases,
   so the theorem says $\mathrm{LRU} \le 3 \cdot 7 + 3$ and also $\mathrm{LRU} \le 3 \cdot 4
   = 12$.

```python run
from collections import OrderedDict

def lru_faults(seq, k):
    cache, faults = OrderedDict(), 0
    for p in seq:
        if p in cache:
            cache.move_to_end(p)
        else:
            faults += 1
            if len(cache) == k:
                cache.popitem(last=False)
            cache[p] = True
    return faults

def opt_faults(seq, k):
    cache, faults = set(), 0
    for t, p in enumerate(seq):
        if p not in cache:
            faults += 1
            if len(cache) == k:
                nxt = {q: next((s for s in range(t + 1, len(seq)) if seq[s] == q), 10**9)
                       for q in cache}
                cache.remove(max(cache, key=nxt.get))
            cache.add(p)
    return faults

seq = "a b c d a b e a b c d e".split()
print("LRU:", lru_faults(seq, 3), " OPT:", opt_faults(seq, 3))
```

**Check.** The code agrees: 10 and 7. LRU's ratio here is about 1.4, nowhere near the worst
case 3.
:::

## Randomised paging: the marking algorithm

The adversary's trick against LRU was to request exactly the page LRU just evicted. If the
algorithm evicts a *random* page, the oblivious adversary cannot know which one is missing.

The **randomised marking algorithm** keeps a mark bit per cached page. At the start of each
phase all marks are cleared. A requested page is marked. On a fault, evict a page chosen
uniformly at random among the *unmarked* cached pages; if every cached page is marked, a new
phase begins: clear all marks first. (These phases coincide with the phases defined above.)

:::theorem Marking is $2H_k$-competitive (Fiat, Karp, Luby, McGeoch, Sleator and Young, 1991)
For every sequence, $\mathbb{E}[\mathrm{MARK}(\sigma)] \le 2H_k\,\mathrm{OPT}(\sigma) + O(k)$,
where $H_k = 1 + \frac12 + \dots + \frac1k \approx \ln k$.
:::

:::proof
Call a page requested in phase $i$ **new** if it was not requested in phase $i - 1$, and
**old** otherwise. Let $m_i$ be the number of new pages in phase $i$.

*Cost of marking in phase $i$.* At the start of the phase the cache holds exactly the $k$ pages
of phase $i - 1$. Each new page faults once: at most $m_i$. Now consider the old pages in the
order of their first request in phase $i$, and look at the $j$-th one, $q$. Until then, the
evictions in this phase were uniform choices among unmarked old pages; at most $m_i$ old pages
are missing from the cache at that moment (each new page displaced one old page, and an
evicted old page that comes back displaces another, which keeps the count unchanged). By
symmetry of the uniform choices, the missing ones are spread evenly over the $k - j + 1$ old
pages not yet requested in this phase. So $\Pr[q \text{ missing}] \le \frac{m_i}{k - j + 1}$.
Summing over $j = 1, \dots, k - m_i$:
$$\mathbb{E}[\text{faults in phase } i] \le m_i + m_i\sum_{j=1}^{k - m_i}\frac1{k - j + 1} =
m_i\bigl(1 + H_k - H_{m_i}\bigr) \le m_i H_k.$$

*Cost of OPT.* Phases $i - 1$ and $i$ together request at least $k + m_i$ distinct pages, but
OPT's cache holds only $k$; so OPT faults at least $m_i$ times during the two phases. Summing
over all $i$ counts each phase at most twice: $\mathrm{OPT} \ge \frac12\sum_i m_i$ (up to
the first phase, which costs at most $k$).

Together: $\mathbb{E}[\mathrm{MARK}] \le H_k \sum_i m_i \le 2H_k\,\mathrm{OPT} + O(k)$.
$\blacksquare$
:::

For $k = 1000$, that is about $15$ instead of $1000$. The same authors proved that no randomised
algorithm beats $H_k$ against an oblivious adversary, and later algorithms (McGeoch and Sleator;
Achlioptas, Chrobak and Noga) achieve exactly $H_k$. The lower bound uses **Yao's principle**:
the best randomised algorithm against the worst input is no better than the best deterministic
algorithm against the worst *distribution* of inputs; here, uniformly random requests over $k +
1$ pages.

```python run
import random

def marking_faults(seq, k, rng):
    cache, marked, faults = set(), set(), 0
    for p in seq:
        if p not in cache:
            faults += 1
            if len(cache) == k:
                if not (cache - marked):        # every page marked: new phase
                    marked.clear()
                cache.remove(rng.choice(sorted(cache - marked)))
            cache.add(p)
        marked.add(p)
    return faults

k, n = 8, 4000
seq = [i % (k + 1) for i in range(n)]           # LRU's nightmare
rng = random.Random(1)
avg = sum(marking_faults(seq, k, rng) for _ in range(20)) / 20
H = sum(1 / i for i in range(1, k + 1))
print(f"LRU faults: {n},  marking (average): {avg:.0f},  OPT about n/k = {n // k}")
print(f"marking / OPT ~ {avg / (n / k):.2f},  2*H_k = {2 * H:.2f}")
```

## List update and potential functions

In the **list update** problem you keep $n$ items in a linked list. Accessing the item at
position $i$ (counting from 1) costs $i$. After an access you may move the accessed item
forward for free (a **free exchange**); swapping any other adjacent pair costs 1 (a **paid
exchange**). **Move-to-front** (MTF) moves every accessed item to the front. The analysis
introduces the most important tool of online and amortised analysis: the **potential
function**.

:::theorem MTF is 2-competitive (Sleator and Tarjan, 1985)
For every algorithm $A$ starting from the same list, and every sequence of $m$ accesses,
$\mathrm{MTF}(\sigma) \le 2\,A(\sigma) - m$.
:::

:::proof
Let the potential $\Phi$ be the number of **inversions** between MTF's list and $A$'s list:
pairs of items ordered one way in one list and the other way in the other. Initially $\Phi =
0$, and always $\Phi \ge 0$. We show that for each access the **amortised cost**
$\mathrm{MTF}_t + \Delta\Phi_t$ is at most $2A_t - 1$, where $A_t$ is $A$'s cost at step $t$;
summing then gives $\mathrm{MTF} \le \mathrm{MTF} + \Phi_{\text{end}} \le 2A - m$.

Consider an access to $x$. Among the items in front of $x$ in MTF's list, let $k$ be the number
also in front of $x$ in $A$'s list, and $\ell$ the number behind $x$ in $A$'s list. MTF pays
$k + \ell + 1$. Moving $x$ to the front creates at most $k$ new inversions (with the $k$ items it
jumps that stay ahead of it in $A$) and removes $\ell$ (the ones already behind it in $A$).
$A$ pays at least $k + 1$, since $x$ has $k$ items in front of it in $A$'s list. So
$$\mathrm{MTF}_t + \Delta\Phi_t \le (k + \ell + 1) + k - \ell = 2k + 1 \le 2A_t - 1.$$
Free exchanges by $A$ move $x$ forward, which can only remove inversions with $x$ now at the
front of MTF's list. Each paid exchange by $A$ costs $A$ one unit and raises $\Phi$ by at most
one, keeping the inequality. $\blacksquare$
:::

Without the potential, MTF's individual steps can be terrible (accessing the last item costs
$n$); the potential "saves up" credit when MTF's list is close to the optimal one and spends it
when they diverge. Strategies like "transpose" (swap the accessed item one place forward) and
"frequency count" are not constant-competitive; MTF's analysis is why self-organising lists and
the move-to-front transform (used in the bzip2 compressor) work so well.

:::example Potential bookkeeping on a small list
**Problem.** Items `a b c` in both lists. $A$ is the static list `a b c` (never changes). Access
`c`, then `c` again. Check the amortised inequality at each step.

**Plan.** Track MTF's list, $\Phi$ and both costs.

**Solution.**

1. Access `c`: MTF pays 3 and moves to `c a b`. $A$ pays 3. Inversions between `c a b` and
   `a b c`: pairs (c,a) and (c,b) are reversed, so $\Phi = 2$, $\Delta\Phi = 2$. Amortised
   $3 + 2 = 5 \le 2 \cdot 3 - 1 = 5$. Tight. (Here $k = 2$, $\ell = 0$.)
2. Access `c` again: MTF pays 1, list unchanged, $\Delta\Phi = 0$. $A$ pays 3. Amortised $1
   \le 5$.
3. Totals: MTF $= 4$, $A = 6$, and $4 \le 2 \cdot 6 - 2 = 10$.

**Check.** In step 2 MTF was much cheaper than $A$ and used none of its saved potential; if
$A$ were the better list (say the sequence switched to accessing `a`), the 2 units of potential
would pay for MTF's extra cost.
:::

:::aside Going deeper: online matching and learning-augmented algorithms
In **online bipartite matching**, vertices on one side arrive one by one with their edges and
must be matched immediately (think of ad slots arriving and advertisers waiting). Greedy is
$\tfrac12$-competitive; the **Ranking** algorithm of Karp, Vazirani and Vazirani (1990), which
fixes a random order on the offline side and matches each arrival to the highest-ranked free
neighbour, achieves $1 - 1/e$, which is optimal. Buchbinder and Naor's *online primal-dual
method* extends the previous lesson's ideas to online covering and packing. A current research
direction asks what happens if the algorithm gets *predictions* of the future from a machine
learning model: Lykouris and Vassilvitskii showed how to make paging near-optimal when
predictions are good while staying $O(\log k)$-competitive when they are bad. Level 5's
dsa-530 lesson "Learning-augmented algorithms" continues the story; Borodin and El-Yaniv's
*Online Computation and Competitive Analysis* is the classic book.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Comparing with the wrong benchmark.** The competitive ratio compares with the *offline
   optimum on the same sequence*, not with the best online algorithm. "LRU is 2 times worse
   than FIFO here" is not a competitive statement.
2. **Letting the oblivious adversary see your coins.** Against an adaptive adversary that sees
   your random choices, randomisation does not help paging at all; the $O(\log k)$ result needs
   the adversary to fix the sequence in advance.
3. **Forgetting the additive constant.** LRU faults $k$ times on the first $k$ distinct pages
   while OPT may fault $k$ times too; the $+b$ absorbs such start-up effects. Strict
   competitiveness ($b = 0$) is a stronger claim.
4. **Mis-defining phases.** A phase is a maximal stretch with at most $k$ *distinct* pages, not
   $k$ *requests*. Repeated requests to the same page stay in the same phase.
5. **Implementing Belady wrongly.** Evict the page whose *next* request is furthest, treating
   "never again" as infinitely far; the page used least often in the future is not the same
   thing.
6. **Potential function slips.** The potential must start at a value you can bound (here 0,
   because both lists start equal) and stay non-negative; otherwise summing amortised costs
   does not bound the real cost.
:::


:::quiz Quick check
- q: "Buying skis costs $B = 20$; renting costs 1 per day. Break-even rents for 19 days and buys on day 20. What is its worst-case ratio?"
  options: ["$1.95$", "$2$", "$1.5$", "$e/(e-1)$"]
  answer: A
  solution: |
    1. If the season lasts 20 days or more, break-even pays $19 + 20 = 39$ while OPT pays 20.
    2. The ratio is $39/20 = 1.95 = 2 - 1/20$: **A**.
    3. B is the limit as $B \to \infty$; C is not a bound for this problem; D is the optimal *randomised* ratio.
- q: "With cache size $k = 3$, how many phases does the sequence `a b a c b d a d e` have?"
  options: ["2", "3", "4", "9"]
  answer: A
  solution: |
    1. Phase 1 is the longest prefix with at most 3 distinct pages: `a b a c b` (pages a, b, c). The next request, `d`, would be a fourth.
    2. Phase 2 starts at `d`: `d a d e` has pages d, a, e, still at most 3, and the sequence ends.
    3. So there are **2** phases: **A**. B and C count too many (perhaps by starting a phase at every fault); D counts requests, not phases.
- q: "Why can no deterministic paging algorithm be better than $k$-competitive?"
  options: ["With $k+1$ pages the adversary always requests the one page missing from its cache, while OPT faults about once per $k$ requests", "Because LRU is $k$-competitive", "Because OPT must fault on every request", "Because the cache starts empty"]
  answer: A
  solution: |
    1. A deterministic algorithm's cache is predictable, so the adversary can always request the missing page, forcing a fault every time.
    2. Belady's rule on the same sequence faults at most once per $k$ requests, giving ratio about $k$: **A**.
    3. B is an upper bound for one algorithm, not a lower bound for all; C is false (OPT faults rarely); D only affects the additive constant.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["Randomised marking is $O(\\log k)$-competitive against an oblivious adversary", "Move-to-front costs at most twice any list-update algorithm (starting from the same list), minus the number of accesses", "Belady's furthest-in-future rule is an online algorithm", "Ski rental's best deterministic ratio approaches 2 as $B$ grows"]
  answer: [A, B, D]
  solution: |
    1. A: marking is $2H_k$-competitive and $H_k = O(\log k)$.
    2. B: the Sleator–Tarjan theorem $\mathrm{MTF} \le 2A - m$.
    3. C is false: Belady needs the future, so it is offline; we use it as OPT.
    4. D: $2 - 1/B \to 2$.
    5. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Buying on day j
A deterministic ski-rental rule rents until day $j - 1$ and buys on day $j$. Write
`worst_ratio(j, B)` returning its worst-case ratio over all season lengths $d \ge 1$ as a
`Fraction`. Then confirm numerically that $j = B$ minimises it.

```python starter
from fractions import Fraction

def worst_ratio(j, B):
    # your code here
    pass
```

```python tests
from fractions import Fraction
def _brute(j, B):
    return max(Fraction(d if d < j else j - 1 + B, min(d, B)) for d in range(1, 4 * (j + B)))
for B in range(1, 12):
    for j in range(1, 3 * B + 2):
        assert worst_ratio(j, B) == _brute(j, B), (j, B)
    assert min(range(1, 3 * B + 2), key=lambda j: worst_ratio(j, B)) == B
    assert worst_ratio(B, B) == 2 - Fraction(1, B)
```

:::solution
```python
from fractions import Fraction

def worst_ratio(j, B):
    return Fraction(j - 1 + B, min(j, B))
```
Seasons shorter than $j$ cost the same as OPT whenever $j \le B$, and cost $d/B < (j - 1 +
B)/B$ for $B \le d < j$ when $j > B$. Seasons of length $d \ge j$ all cost $j - 1 + B$, while
OPT is smallest at $d = j$. So the worst case is $d = j$, the day of purchase, which is exactly
the adversary of the lower-bound proof.
:::
:::

:::exercise [easy] LRU
Write `lru_faults(seq, k)` returning the number of faults of LRU with a cache of size `k`
starting empty.

```python starter
def lru_faults(seq, k):
    # your code here
    pass
```

```python tests
assert lru_faults("a b c d a b e a b c d e".split(), 3) == 10
assert lru_faults([1, 2, 1, 2, 1, 2], 2) == 2
assert lru_faults([1, 2, 3, 1, 2, 3], 2) == 6, "cyclic over k+1 pages: every request faults"
assert lru_faults([], 4) == 0
assert lru_faults([7] * 10, 1) == 1
```

:::solution
```python
from collections import OrderedDict

def lru_faults(seq, k):
    cache, faults = OrderedDict(), 0
    for p in seq:
        if p in cache:
            cache.move_to_end(p)
        else:
            faults += 1
            if len(cache) == k:
                cache.popitem(last=False)
            cache[p] = True
    return faults
```
An `OrderedDict` keeps pages in recency order: `move_to_end` on a hit, `popitem(last=False)`
removes the least recently used. Each request is $O(1)$, which is how real LRU caches (a hash
map plus a doubly linked list) are built.
:::
:::

:::exercise [medium] Belady's algorithm, checked exhaustively
Write `opt_faults(seq, k)` implementing furthest-in-future. The tests compare it with an
exhaustive search over all eviction choices.

```python starter
def opt_faults(seq, k):
    # your code here
    pass
```

```python tests
import random
def _exhaustive(seq, k):
    states = {frozenset(): 0}
    for p in seq:
        new = {}
        for S, c in states.items():
            if p in S:
                opts = [(S, c)]
            elif len(S) < k:
                opts = [(S | {p}, c + 1)]
            else:
                opts = [((S - {q}) | {p}, c + 1) for q in S]
            for T, d in opts:
                if d < new.get(T, 10**9):
                    new[T] = d
        states = new
    return min(states.values())
r = random.Random(4)
for _ in range(150):
    k = r.randint(1, 3)
    seq = [r.randint(0, 4) for _ in range(r.randint(0, 14))]
    assert opt_faults(seq, k) == _exhaustive(seq, k), (seq, k)
```

:::hint
On a fault with a full cache, compute for each cached page the index of its next request
after the current position (infinity if none) and evict the maximum.
:::

:::solution
```python
def opt_faults(seq, k):
    cache, faults = set(), 0
    for t, p in enumerate(seq):
        if p in cache:
            continue
        faults += 1
        if len(cache) == k:
            def next_use(q):
                for s in range(t + 1, len(seq)):
                    if seq[s] == q:
                        return s
                return float("inf")
            cache.remove(max(cache, key=next_use))
        cache.add(p)
    return faults
```
The exhaustive search keeps, for every possible cache content, the fewest faults reaching it;
it only loads pages on faults (**demand paging**), which loses nothing because any algorithm can
be converted to a demand-paging one with no more faults. Agreement on hundreds of random
sequences is strong evidence for the exchange argument. For long sequences, precompute next-use
indices with one backward scan to get $O(n \log k)$.
:::
:::

:::exercise [medium] The adversary
Write `adversary(make_alg, k, n)` that builds a sequence of length `n` over pages
`0, ..., k` on which a deterministic paging algorithm faults on *every* request. `make_alg(k)`
returns an object with a method `request(page)` (which serves the request and returns `True`
on a fault) and an attribute `cache` (the set of cached pages). Simulate the algorithm as you
generate.

```python starter
def adversary(make_alg, k, n):
    # your code here
    pass
```

```python tests
from collections import OrderedDict
class LRU:
    def __init__(self, k): self.k, self.od = k, OrderedDict()
    @property
    def cache(self): return set(self.od)
    def request(self, p):
        if p in self.od:
            self.od.move_to_end(p); return False
        if len(self.od) == self.k: self.od.popitem(last=False)
        self.od[p] = True; return True
class FIFO(LRU):
    def request(self, p):
        if p in self.od: return False
        if len(self.od) == self.k: self.od.popitem(last=False)
        self.od[p] = True; return True
class LowestFirst(LRU):            # evicts the smallest page number
    def request(self, p):
        if p in self.od: return False
        if len(self.od) == self.k: del self.od[min(self.od)]
        self.od[p] = True; return True
def _opt(seq, k):
    cache, f = set(), 0
    for t, p in enumerate(seq):
        if p in cache: continue
        f += 1
        if len(cache) == k:
            nxt = {q: next((s for s in range(t + 1, len(seq)) if seq[s] == q), 10**9) for q in cache}
            cache.remove(max(cache, key=nxt.get))
        cache.add(p)
    return f
for Alg in (LRU, FIFO, LowestFirst):
    for k in (1, 2, 3, 5):
        seq = adversary(Alg, k, 120)
        assert len(seq) == 120 and set(seq) <= set(range(k + 1))
        a = Alg(k)
        assert all(a.request(p) for p in seq), f"{Alg.__name__} k={k}: some request hit"
        assert _opt(seq, k) <= 120 / k + k, "OPT should fault about once per k requests"
```

:::hint
Keep one live instance of the algorithm. At each step pick a page in `range(k + 1)` that is
not in its cache (one always exists), append it and feed it to the algorithm.
:::

:::solution
```python
def adversary(make_alg, k, n):
    alg = make_alg(k)
    seq = []
    for _ in range(n):
        p = min(q for q in range(k + 1) if q not in alg.cache)
        seq.append(p)
        alg.request(p)
    return seq
```
Because the algorithm is deterministic, a fresh copy fed the same sequence goes through the same
states, so the tests' replay faults every time. This is exactly why randomisation helps: if the
algorithm flips coins, the adversary cannot know which page is missing.
:::
:::

:::exercise [hard] Move-to-front versus static lists
Write `mtf_cost(initial, seq)` returning the total access cost of move-to-front (access at
position $i$ costs $i$, counting from 1) starting from list `initial`. The tests check the
Sleator–Tarjan bound against two static lists, including the best static list, using the
potential at the start.

```python starter
def mtf_cost(initial, seq):
    # your code here
    pass
```

```python tests
import random
from collections import Counter
def _static(order, seq):
    pos = {x: i + 1 for i, x in enumerate(order)}
    return sum(pos[x] for x in seq)
def _inversions(a, b):
    pb = {x: i for i, x in enumerate(b)}
    return sum(1 for i in range(len(a)) for j in range(i + 1, len(a)) if pb[a[i]] > pb[a[j]])
assert mtf_cost(["a", "b", "c"], ["c", "c"]) == 4
r = random.Random(6)
for _ in range(100):
    n = r.randint(1, 7)
    init = list(range(n)); r.shuffle(init)
    seq = [r.choice([r.randint(0, n - 1), 0]) for _ in range(r.randint(1, 40))]
    m = len(seq)
    mtf = mtf_cost(init, seq)
    assert mtf <= 2 * _static(init, seq) - m, "bound against the same starting list"
    cnt = Counter(seq)
    best = sorted(range(n), key=lambda x: -cnt[x])        # optimal static order
    assert mtf <= 2 * _static(best, seq) - m + _inversions(init, best), "bound with initial potential"
```

:::hint
Use a Python list; `lst.index(x) + 1` is the cost, then `lst.insert(0, lst.pop(i))`. For the
theory: with a different starting list, the potential starts at the number of inversions
between the two lists, and that number appears as an additive term.
:::

:::solution
```python
def mtf_cost(initial, seq):
    lst = list(initial)
    cost = 0
    for x in seq:
        i = lst.index(x)
        cost += i + 1
        lst.insert(0, lst.pop(i))
    return cost
```
A static list is an algorithm that never moves anything, so the theorem applies to it. Against
the static list sorted by decreasing frequency (the best static list), the lists may start
differently; summing the amortised inequality gives $\mathrm{MTF} \le 2A - m + \Phi_0 -
\Phi_{\text{end}} \le 2A - m + \Phi_0$, with $\Phi_0$ the initial number of inversions. The
running time is $O(n)$ per access with a Python list, which is fine for teaching; real
implementations of the move-to-front transform use cleverer structures.
:::
:::

:::exercise [hard] The marking algorithm
Write `marking_faults(seq, k, rng)` implementing randomised marking (use `rng.choice` on a
*sorted* list of unmarked cached pages, so runs are reproducible). The tests check that it never
faults more than $k$ times per phase, and that its average is within the $2H_k$ bound.

```python starter
def marking_faults(seq, k, rng):
    # your code here
    pass
```

```python tests
import random
def _phases(seq, k):
    count, seen = 0, set()
    for p in seq:
        if p not in seen and len(seen) == k:
            seen = set()
        if not seen:
            count += 1
        seen.add(p)
    return count
def _opt(seq, k):
    cache, f = set(), 0
    for t, p in enumerate(seq):
        if p in cache: continue
        f += 1
        if len(cache) == k:
            nxt = {q: next((s for s in range(t + 1, len(seq)) if seq[s] == q), 10**9) for q in cache}
            cache.remove(max(cache, key=nxt.get))
        cache.add(p)
    return f
r = random.Random(13)
for _ in range(40):
    k = r.randint(1, 5)
    seq = [r.randint(0, k + r.randint(0, 3)) for _ in range(r.randint(1, 80))]
    f = marking_faults(seq, k, random.Random(r.random()))
    assert _opt(seq, k) <= f <= k * _phases(seq, k), "faults must lie between OPT and k per phase"
k = 6
seq = [i % (k + 1) for i in range(1400)]
H = sum(1 / i for i in range(1, k + 1))
avg = sum(marking_faults(seq, k, random.Random(s)) for s in range(10)) / 10
assert avg <= 2 * H * _opt(seq, k) + k, f"average {avg} above 2 H_k OPT + k"
assert avg < 0.6 * len(seq), "marking should fault far less than LRU on the cyclic sequence"
```

:::hint
Keep `cache` and `marked` as sets. On a fault with a full cache: if every cached page is
marked, clear the marks (a new phase starts); then evict a random unmarked page. Mark every
requested page, hit or miss.
:::

:::solution
```python
def marking_faults(seq, k, rng):
    cache, marked, faults = set(), set(), 0
    for p in seq:
        if p not in cache:
            faults += 1
            if len(cache) == k:
                if not (cache - marked):
                    marked.clear()
                cache.remove(rng.choice(sorted(cache - marked)))
            cache.add(p)
        marked.add(p)
    return faults
```
A page marked in the current phase is never evicted, so each of the phase's $k$ distinct pages
faults at most once: the deterministic bound $k$ per phase that every marking algorithm
shares. The randomness only decides *which* unmarked page goes, and that is what defeats the
oblivious adversary: on the cyclic sequence over $k + 1$ pages LRU faults on every request,
while marking faults about $H_k$ times per phase of roughly $k$ requests.
:::
:::

:::summary
- Online algorithms answer requests without seeing the future; the competitive ratio compares their cost with the offline optimum on the same sequence: $\mathrm{ALG} \le c\cdot\mathrm{OPT} + b$.
- Ski rental: break-even is $(2 - 1/B)$-competitive and optimal among deterministic rules; randomisation improves it to $e/(e-1)$.
- Paging: Belady's furthest-in-future is the offline optimum; LRU and FIFO are $k$-competitive by a phase argument, and no deterministic algorithm beats $k$.
- Randomised marking is $2H_k = O(\log k)$-competitive against an oblivious adversary, and $H_k$ is optimal for randomised algorithms (Yao's principle).
- Potential functions turn step-by-step costs into amortised costs; with inversions as the potential, move-to-front costs at most $2A - m$ for any list-update algorithm $A$.
- Competitive analysis is assumption-free and therefore pessimistic; it explains *why* algorithms are robust, not how they perform on typical inputs.
:::
