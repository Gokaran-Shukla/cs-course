---
title: "Query optimisation"
minutes: 110
objectives:
  - "Rewrite a logical plan with relational-algebra equivalences such as predicate push-down"
  - "Estimate the cardinality of selections and joins from statistics, histograms and most-common-value lists, and explain where estimates go wrong"
  - "Combine cardinality estimates with operator costs to compare physical plans"
  - "Find the cheapest join order with Selinger-style dynamic programming over subsets"
  - "Use ANALYZE and EXPLAIN QUERY PLAN to see an optimiser change its mind"
---

A five-table query has 120 possible orders in which to join its tables, and if you also allow
"bushy" plans that join pairs of results, 1,680 plan shapes, before even choosing an algorithm
for each join. In the example later in this lesson, the best order produces about 250,000
intermediate rows, and the worst produces 155 *trillion*: the difference between a quarter of a
second and the heat death of the server. The user wrote neither; they wrote a `SELECT`. The
**query optimiser** picks a plan, in milliseconds, without running any of the candidates. It does
this by predicting how many rows each step will produce and what each step will cost. This
lesson shows how those predictions are made, how a search procedure from 1979 still finds the
best join order, and why optimisers, for all their cleverness, are still wrong surprisingly often.

## Rewriting: equivalent plans

The optimiser's first tool is algebra. Relational algebra (data-260) obeys laws that let a plan
be rewritten into an equivalent one that returns exactly the same rows. The most useful:

| Law | Statement | Why it helps |
|---|---|---|
| Selection splitting | $\sigma_{p \wedge q}(R) = \sigma_p(\sigma_q(R))$ | lets the parts of a condition move separately |
| Selection push-down | $\sigma_p(R \bowtie S) = \sigma_p(R) \bowtie S$ if $p$ mentions only $R$ | filters rows *before* the expensive join |
| Projection push-down | keep only the columns needed above | narrower rows: more per page, less memory |
| Join commutativity | $R \bowtie S = S \bowtie R$ | choose the build side, the outer side |
| Join associativity | $(R \bowtie S) \bowtie T = R \bowtie (S \bowtie T)$ | choose the join order |

**Predicate push-down** is the single most valuable rewrite. In the query

```sql
SELECT c.name, o.amount
FROM orders o JOIN customers c ON o.cust = c.id
WHERE c.city = 'Thuwal' AND o.year = 2026;
```

a literal reading joins every order with its customer and filters afterwards. Pushing
`c.city = 'Thuwal'` below the join to the `customers` scan, and `o.year = 2026` to the `orders`
scan, means the join only ever sees the rows that can survive. Other standard rewrites include
**constant folding** (`WHERE price > 10 * 12` becomes `price > 120`), removing redundant
conditions, deriving new ones (from `a = b AND b = 5`, infer `a = 5`, which might use an index
on `a`) and **subquery unnesting**, which turns a correlated `WHERE x IN (SELECT ...)`
subquery, run once per outer row, into a join that can use any join algorithm.

Rewrites like push-down are almost always beneficial, so optimisers apply them as heuristics.
The harder choices (which join order? which algorithm? which index?) depend on the data, and
need numbers.

## Estimating cardinalities

The **cardinality** of an operator is the number of rows it outputs. Every cost formula from
lesson 4 depends on cardinalities: a hash join's cost depends on the size of its inputs, which
are the outputs of the operators below. So the optimiser first estimates them, using
**statistics** collected in advance by a command such as `ANALYZE`: for each table, its row
count and page count; for each column, the **number of distinct values** (**NDV**), the minimum
and maximum, the fraction of `NULL`s, a **histogram** and a list of **most common values**.

The **selectivity** of a predicate is the fraction of rows that satisfy it, so
output rows = input rows × selectivity. The classic estimates, from IBM's System R optimiser
(Selinger and colleagues, 1979), assume values are spread **uniformly** and columns are
**independent**:

| Predicate | Estimated selectivity |
|---|---|
| `col = v` | $1 / \text{NDV}(col)$ |
| `col > v` (numeric) | $(\max - v) / (\max - \min)$ |
| `a <= col <= b` | $(b - a) / (\max - \min)$ |
| `p AND q` | $\text{sel}(p) \times \text{sel}(q)$ (independence) |
| `p OR q` | $\text{sel}(p) + \text{sel}(q) - \text{sel}(p)\,\text{sel}(q)$ |
| `NOT p` | $1 - \text{sel}(p)$ |
| `R.a = S.b` (join) | $1 / \max(\text{NDV}(R.a), \text{NDV}(S.b))$ |

The join rule says $|R \bowtie S| \approx |R|\,|S| / \max(\text{NDV}(R.a), \text{NDV}(S.b))$.
It assumes every value of the column with fewer distinct values also appears in the other
(**containment**). For a foreign key join, such as every order pointing to one of 1 million
customers, it gives $|\text{orders}| \times 1{,}000{,}000 / 1{,}000{,}000 = |\text{orders}|$:
each order joins exactly one customer. Correct.

Real data is rarely uniform. Amounts, populations, word frequencies and page views are
**skewed**: a few values are very common and most are rare. A **histogram** divides the range
into buckets and records how many rows fall in each. An **equi-width** histogram uses buckets of
equal width; an **equi-depth** (equi-height) histogram chooses bucket boundaries so that each
bucket holds the same number of rows, which puts more buckets where the data is dense. Compare
them on skewed data:

```python run
import random, bisect

random.seed(3)
# Order amounts: most orders are small, a few are huge (a skewed, Pareto-like distribution).
values = sorted(int(10 * random.paretovariate(1.2)) for _ in range(100_000))
n, lo, hi = len(values), values[0], values[-1]

def true_count(a, b):
    return bisect.bisect_right(values, b) - bisect.bisect_left(values, a)

def uniform_estimate(a, b):                    # only min, max and row count are known
    frac = (min(b, hi) - max(a, lo) + 1) / (hi - lo + 1)
    return n * max(0.0, frac)

def equi_width(buckets):
    width = (hi - lo + 1) / buckets
    counts = [0] * buckets
    for v in values:
        counts[min(int((v - lo) / width), buckets - 1)] += 1
    return [(lo + i * width, lo + (i + 1) * width, c) for i, c in enumerate(counts)]

def equi_depth(buckets):
    hist = []
    for i in range(buckets):
        chunk = values[i * n // buckets:(i + 1) * n // buckets]
        hist.append((chunk[0], chunk[-1] + 1, len(chunk)))   # [low, high) and a count
    return hist

def hist_estimate(hist, a, b):                 # assume values spread evenly inside a bucket
    total = 0.0
    for blo, bhi, count in hist:
        overlap = min(b + 1, bhi) - max(a, blo)
        if overlap > 0:
            total += count * overlap / (bhi - blo)
    return total

ew, ed = equi_width(20), equi_depth(20)
print(f"{n} rows, amounts from {lo} to {hi}")
print(f"{'predicate':28s} {'true':>7s} {'uniform':>9s} {'equi-width':>11s} {'equi-depth':>11s}")
for a, b in [(10, 12), (10, 20), (20, 50), (50, 500), (1000, 100_000)]:
    label = f"{a} <= amount <= {b}"
    print(f"{label:28s} {true_count(a, b):7d} {uniform_estimate(a, b):9.0f} "
          f"{hist_estimate(ew, a, b):11.0f} {hist_estimate(ed, a, b):11.0f}")
```

The uniform assumption is off by a factor of thousands. The equi-width histogram is little
better, because almost all the rows fall into its first bucket. The equi-depth histogram is
close wherever the data is dense, and still poor in the long tail, where one wide bucket covers
values from a few hundred to 76,000. Engines add a **most-common-values** (MCV) list for exactly
this: PostgreSQL stores the most frequent values with their exact frequencies and builds its
equi-depth histogram from the remaining values only. Equality on a common value is then exact,
and equality on any other value is estimated from what is left.

**Independence** fails even more dramatically. In a table of people, `city = 'Jeddah'` has
selectivity 1/100 and `country = 'Saudi Arabia'` has 1/10, so the optimiser estimates
`city = 'Jeddah' AND country = 'Saudi Arabia'` at 1/1,000, but the true selectivity is 1/100,
since everyone in Jeddah is in Saudi Arabia. For `city = 'Jeddah' AND country = 'Germany'` it
also estimates 1/1,000, but the truth is zero. Some systems collect **multi-column statistics**
on request (PostgreSQL's `CREATE STATISTICS`) to catch such **correlations**.

Errors also **compound**. Each join multiplies estimates, so an error of 10× in each of three
inputs can be an error of 1,000× after a few joins. Leis and colleagues tested real optimisers
on a benchmark built from the Internet Movie Database (*How Good Are Query Optimizers,
Really?*, VLDB 2015) and found estimates off by factors of thousands for queries with several
joins; they concluded that cardinality estimation, more than the cost model or the search, is
where optimisers fail.

:::example Estimating a query's cardinality
**Problem.** `orders` has 2,000,000 rows; `year` has 10 distinct values (2017–2026); `amount`
ranges from 0 to 1,000; `cust` has 100,000 distinct values. `customers` has 100,000 rows; `city`
has 50 distinct values. Estimate the rows produced by

```sql
SELECT * FROM orders o JOIN customers c ON o.cust = c.id
WHERE o.year = 2026 AND o.amount > 900 AND c.city = 'Thuwal';
```

**Plan.** Push the selections down, estimate each filtered input, then apply the join rule.

**Solution.**

1. `o.year = 2026`: selectivity $1/10$. `o.amount > 900`: $(1000 - 900)/1000 = 0.1$.
   Independence: $2{,}000{,}000 \times 0.1 \times 0.1 = 20{,}000$ orders.
2. `c.city = 'Thuwal'`: $100{,}000 / 50 = 2{,}000$ customers.
3. Join `o.cust = c.id`: `c.id` is a key, so NDV is 2,000 among the filtered customers; the
   filtered orders still reference up to 100,000 distinct customers. Selectivity
   $1/\max(100{,}000, 2{,}000)$, so $20{,}000 \times 2{,}000 / 100{,}000 = 400$ rows.

**Check.** Reason it out differently: each order has one customer, who is in Thuwal with
probability $2{,}000/100{,}000 = 1/50$, so $20{,}000 / 50 = 400$. The two agree. Both lean on
assumptions: if Thuwal customers order more than others, or big orders are more common in 2026,
the true answer could be far from 400.
:::

## From estimates to plan costs

With cardinalities in hand, the optimiser costs each candidate physical plan by adding up its
operators' costs, using formulas like those of lesson 4 (page I/Os for scans, sorts and joins)
plus a CPU term per row processed. PostgreSQL's cost model, for instance, charges
`seq_page_cost = 1.0` per sequentially read page, `random_page_cost = 4.0` per randomly read page
and small CPU costs per row and per operator call; the absolute numbers are arbitrary units, only
comparisons matter.

Two subtleties shape the search:

* **Access paths.** For each table, the candidates are a full scan and each usable index
  (data-260's leftmost-prefix rule decides which are usable). An index wins only for selective
  predicates; above a few per cent of the table, an unclustered index's random reads cost more
  than a sequential scan.
* **Interesting orders.** A plan that is not the cheapest so far may still be worth keeping if
  its output is *sorted* on a column that a later merge join, `GROUP BY` or `ORDER BY` can use,
  saving a sort. System R kept the best plan for each such order separately; so do its
  descendants.

You can watch a real optimiser use statistics. SQLite's `ANALYZE` stores, for each index, the
row count and the average number of rows per distinct key prefix in the table `sqlite_stat1`.
Without it, SQLite guesses that an equality on an indexed column is highly selective; with it,
it knows better:

```python run
import sqlite3

conn = sqlite3.connect(":memory:")
conn.executescript("""
CREATE TABLE people (id INTEGER PRIMARY KEY, country TEXT, age INTEGER);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 20000)
INSERT INTO people
SELECT i, CASE WHEN i % 100 = 0 THEN 'NZ' ELSE 'SA' END, 20 + (i / 7) % 50 FROM n;
CREATE INDEX idx_country ON people(country);
CREATE INDEX idx_age ON people(age);
""")
queries = ["SELECT COUNT(*) FROM people WHERE country = 'SA' AND age > 60",
           "SELECT COUNT(*) FROM people WHERE country = 'NZ' AND age > 60"]

def plans(label):
    print(label)
    for q in queries:
        detail = conn.execute("EXPLAIN QUERY PLAN " + q).fetchall()[0][3]
        print(f"   {q.split('WHERE ')[1]:30s} -> {detail}")

plans("Before ANALYZE:")
conn.execute("ANALYZE")
print("sqlite_stat1:", conn.execute("SELECT idx, stat FROM sqlite_stat1").fetchall())
plans("After ANALYZE:")
for q in queries:
    print(f"   true count for {q.split('WHERE ')[1]}: {conn.execute(q).fetchone()[0]}")
```

Before `ANALYZE`, SQLite prefers the equality on `country` over the range on `age`. Afterwards,
`sqlite_stat1` says `idx_country` has 20,000 rows with about 10,000 per value (only two values),
while `idx_age` has about 400 rows per value, so the range on `age` is the better path for
`'SA'`. But notice the `'NZ'` query: only 200 people live in NZ, so `idx_country` would be the
better choice there, yet SQLite plans it the same way as `'SA'`. `sqlite_stat1` stores only
*averages*, which hide skew. (SQLite builds compiled with the STAT4 option also store sample
rows, which play the role of an MCV list, and can tell the two queries apart; the planner you
are running may therefore print a different plan for `'NZ'`.)

## Choosing the join order: dynamic programming

For $n$ tables there are $n!$ **left-deep** plans (each join's right input is a base table, so a
plan is just an order) and even more **bushy** ones. Trying all of them is out of the question
for 10 or 15 tables. The System R optimiser introduced the idea that still underlies most
optimisers: **dynamic programming over subsets of tables**.

The key observation is the **principle of optimality**: the cheapest way to join a set of tables
$S$ ends with joining some table $t$ to the result of joining $S \setminus \{t\}$, and that
sub-result should itself be produced in the cheapest way (ignoring interesting orders for now).
So compute the best plan for every subset of size 1, then 2, then 3, up to all $n$, each from
the best plans of smaller subsets. That considers about $n \cdot 2^{n-1}$ (subset, last table)
pairs instead of $n!$: for 10 tables, about 5,000 instead of 3.6 million.

To keep the example small, the cost below is **$C_{out}$**: the sum of the sizes of all
intermediate results. It ignores algorithms but captures what matters most, which is producing
few rows; research has shown it correlates well with real costs. The schema is a typical **star
schema**: a huge fact table `sales` and four dimension tables, with the `date` table already
filtered to one month.

```python run
from itertools import combinations, permutations

# Row counts after each table's own filters...
card = {"sales": 10_000_000, "date": 30, "store": 100, "product": 50_000, "customer": 1_000_000}
# ...and join selectivities (1 / number of distinct key values on the dimension side).
sel = {frozenset(("sales", "date")): 1 / 3650,
       frozenset(("sales", "store")): 1 / 100,
       frozenset(("sales", "product")): 1 / 50_000,
       frozenset(("sales", "customer")): 1 / 1_000_000}

def size(tables):
    """Estimated rows from joining a set of tables (independence assumption)."""
    rows = 1.0
    for t in tables:
        rows *= card[t]
    for a, b in combinations(tables, 2):
        rows *= sel.get(frozenset((a, b)), 1.0)       # 1.0: no predicate, a cross product
    return rows

def cost(order):
    """C_out: the sum of the sizes of all intermediate (and final) join results."""
    return sum(size(order[:i]) for i in range(2, len(order) + 1))

def connected(t, tables):
    return any(frozenset((t, u)) in sel for u in tables)

def dp_left_deep(tables, allow_cross_products):
    best = {frozenset([t]): (0.0, [t]) for t in tables}
    considered = 0
    for k in range(2, len(tables) + 1):
        for subset in map(frozenset, combinations(tables, k)):
            for t in subset:                           # t is the table joined last
                rest = subset - {t}
                if rest not in best:
                    continue
                if not allow_cross_products and not connected(t, rest):
                    continue
                considered += 1
                c = best[rest][0] + size(subset)
                if subset not in best or c < best[subset][0]:
                    best[subset] = (c, best[rest][1] + [t])
    return best[frozenset(tables)], considered

tables = list(card)
for cross in (False, True):
    (c, order), considered = dp_left_deep(tables, cross)
    print(f"DP, cross products {'allowed' if cross else 'avoided'}: "
          f"{' ⋈ '.join(order)}  cost {c:,.0f}  ({considered} sub-plans)")
ranked = sorted(permutations(tables), key=cost)
print(f"best of all {len(ranked)} orders:  {' ⋈ '.join(ranked[0])}  cost {cost(ranked[0]):,.0f}")
print(f"worst order:               {' ⋈ '.join(ranked[-1])}  cost {cost(ranked[-1]):,.0f}")
written = ["sales", "customer", "product", "store", "date"]
print(f"order as written in FROM:  {' ⋈ '.join(written)}  cost {cost(written):,.0f}")
```

Several lessons hide in this output:

* Dynamic programming found the optimum among left-deep plans while looking at a few dozen
  sub-plans; for 15 tables it would still finish in a fraction of a second, while 15! is over a
  trillion.
* The common heuristic "never form a cross product" usually prunes the search safely, but here
  it misses the best plan. Crossing the two tiny dimension tables `date` and `store` (3,000
  rows) and then joining `sales` *once* against both filters is cheaper. Optimisers for data
  warehouses recognise this **star join** pattern specially.
* The order the query was written in costs about 120 times more than the best, and the worst
  order about 600 million times more. Choosing joins well is not an optimisation in the everyday
  sense of "a bit faster"; it decides whether a query finishes at all.

For queries with very many tables, even $2^n$ is too much. PostgreSQL switches from dynamic
programming to a genetic algorithm (GEQO) at 12 tables by default, and other systems use greedy
heuristics or randomised search.

:::example Dynamic programming by hand
**Problem.** Tables $A$ (1,000 rows), $B$ (10 rows), $C$ (100 rows). Join predicates:
$A$–$B$ with selectivity 0.01 and $B$–$C$ with selectivity 0.1 (no $A$–$C$ predicate). Find the
best left-deep order under $C_{out}$, by dynamic programming.

**Plan.** Compute the size of every subset, then the best cost of each subset from the best costs
of its subsets with one table removed.

**Solution.**

1. Sizes: $|AB| = 1000 \cdot 10 \cdot 0.01 = 100$; $|BC| = 10 \cdot 100 \cdot 0.1 = 100$;
   $|AC| = 1000 \cdot 100 = 100{,}000$ (a cross product); $|ABC| = 1000 \cdot 10 \cdot 100 \cdot
   0.01 \cdot 0.1 = 1{,}000$.
2. Two-table subsets: best cost of $\{A,B\}$ is 100, of $\{B,C\}$ is 100, of $\{A,C\}$ is 100,000.
3. $\{A,B,C\}$: last table $C$ gives $100 + 1000 = 1{,}100$; last $A$ gives $100 + 1000 = 1{,}100$;
   last $B$ gives $100{,}000 + 1000 = 101{,}000$.
4. Best: $A \bowtie B \bowtie C$ (or $B \bowtie C \bowtie A$), cost 1,100.

**Check.** The final 1,000 rows appear in every plan; only the intermediate result differs. The
plan that starts with the cross product $A \times C$ makes 100,000 intermediate rows, so it is
about 90 times worse.
:::

## Optimisers in practice

Real optimisers combine everything above: heuristic rewrites first, then a cost-based search
over join orders, join algorithms, access paths and interesting orders. Three practical facts
are worth knowing.

* **Statistics go stale.** After a big load or delete, estimates describe a table that no longer
  exists. PostgreSQL's autovacuum re-analyses tables automatically after enough changes; in
  SQLite you run `ANALYZE` (or `PRAGMA optimize`) yourself. "The query suddenly got slow" is very
  often "the statistics are out of date".
* **Plans are cached.** Prepared statements reuse a plan, which saves optimisation time but can
  lock in a plan chosen for one parameter value (`'SA'`) when it is used for another (`'NZ'`).
* **Adaptive execution.** Because estimates are unreliable, newer systems check cardinalities
  while running and switch strategy mid-query, for instance from a nested-loop join to a hash
  join once more rows arrive than expected (SQL Server's adaptive joins, Spark's adaptive query
  execution).

:::warning Common mistakes
- **Assuming independence silently.** Multiplying selectivities is a modelling choice, and it
  underestimates badly for correlated columns (`city` and `country`, `model` and `make`).
- **Forgetting that errors multiply through joins.** A modest error at the leaves becomes a huge
  error at the top of a five-way join.
- **Using averages for skewed columns.** `1/NDV` is the *average* selectivity of an equality; for
  a very common or very rare value it can be wildly wrong. That is what MCV lists are for.
- **Trusting the written join order.** SQL is declarative; the optimiser reorders joins freely,
  and an obviously "sensible" order can be terrible.
- **Pushing a filter through an outer join.** For `R LEFT JOIN S`, a condition on `S` in the
  `WHERE` clause cannot move below the join unchanged: it would keep the unmatched `R` rows that
  the original query removes. Push-down rules have side conditions.
- **Blaming the optimiser before refreshing statistics.** Run `ANALYZE`, then look at
  `EXPLAIN QUERY PLAN` again.
:::

:::quiz Quick check
- q: "A column has 200 distinct values and the table has 1,000,000 rows. Using the uniform assumption, how many rows does `col = v` return?"
  options: ["200", "1,000", "5,000", "It cannot be estimated"]
  answer: C
  solution: |
    1. Selectivity of an equality under uniformity is 1 / NDV = 1/200.
    2. Rows: 1,000,000 / 200 = **5,000**.
    3. A confuses NDV with the answer; B has no basis.
- q: "Why does dynamic programming over subsets beat trying every left-deep join order?"
  options: ["It ignores join predicates", "Each subset's best plan is computed once and reused by every larger subset, so it does about n·2^(n-1) steps instead of n!", "It only works for three tables", "It uses random sampling"]
  answer: B
  solution: |
    1. Many orders share prefixes: every order starting with {A, B} in some order reuses the best plan for {A, B}.
    2. By the principle of optimality, only the best plan per subset matters, so there are 2^n subsets to solve, each considering at most n last tables.
    3. n·2^(n-1) grows far slower than n!: **B**.
- q: "Which of these are reasons cardinality estimates can be badly wrong? Select all that apply."
  type: multi
  options: ["Correlated columns break the independence assumption", "Skewed values break the uniform assumption", "Statistics may be out of date", "Errors in the inputs of joins multiply"]
  answer: [A, B, C, D]
  solution: |
    1. A: multiplying selectivities of correlated predicates underestimates (or overestimates when they contradict).
    2. B: 1/NDV is an average; frequent values are underestimated, rare ones overestimated.
    3. C: statistics describe the table as it was when ANALYZE last ran.
    4. D: each join multiplies its inputs' estimates, so errors compound.
    5. All four are real causes.
- q: "Which rewrite is always safe for an inner join `R JOIN S ON R.id = S.rid` with `WHERE R.x = 5`?"
  options: ["Move `R.x = 5` below the join, onto the scan of R", "Move `R.x = 5` onto the scan of S", "Replace the join with a cross product", "Drop the condition, since the join already filters rows"]
  answer: A
  solution: |
    1. The predicate mentions only R's columns, so for an inner join σ_{R.x=5}(R ⋈ S) = σ_{R.x=5}(R) ⋈ S: **A**.
    2. B is meaningless: S has no column x from R.
    3. C changes the result; D removes a condition the query needs.
:::

## Exercises

:::exercise [easy] Uniform estimates
Write `est_eq(n, ndv)` returning the estimated rows for `col = v` and `est_range(n, lo, hi, a,
b)` for `a <= col <= b` on a numeric column whose values lie in `[lo, hi]`, using
$n \cdot (\min(b, hi) - \max(a, lo)) / (hi - lo)$, never below 0. Return floats.

```python starter
def est_eq(n, ndv):
    pass

def est_range(n, lo, hi, a, b):
    pass
```

```python tests
assert est_eq(1_000_000, 200) == 5000
assert est_eq(2_000_000, 10) == 200_000
assert est_range(2_000_000, 0, 1000, 900, 1000) == 200_000
assert est_range(1000, 0, 100, 25, 75) == 500
assert est_range(1000, 0, 100, -50, 50) == 500, "the part below the minimum matches nothing"
assert est_range(1000, 0, 100, 200, 300) == 0, "entirely above the maximum"
assert est_range(1000, 0, 100, 60, 40) == 0, "an empty range"
```

:::solution
```python
def est_eq(n, ndv):
    return n / ndv

def est_range(n, lo, hi, a, b):
    overlap = min(b, hi) - max(a, lo)
    return max(0.0, n * overlap / (hi - lo))
```
Clipping the query range to the column's known `[lo, hi]` handles ranges that stick out at
either end, and `max(0.0, ...)` handles ranges that miss the data entirely or are empty. These
are exactly the formulas behind the "uniform" column of the histogram experiment, which is why
that column was so far off on skewed data.
:::
:::

:::exercise [easy] How many plans?
Write `count_plans(n)` returning `(left_deep, bushy)`: the number of left-deep join orders of `n`
tables, $n!$, and the number of all binary join trees with the `n` tables as labelled leaves
(left and right children distinguished), $(2n-2)!/(n-1)!$.

```python starter
import math

def count_plans(n):
    pass
```

```python tests
assert count_plans(1) == (1, 1)
assert count_plans(2) == (2, 2)
assert count_plans(3) == (6, 12)
assert count_plans(5) == (120, 1680)
assert count_plans(10) == (3_628_800, 17_643_225_600)
```

:::solution
```python
import math

def count_plans(n):
    return math.factorial(n), math.factorial(2 * n - 2) // math.factorial(n - 1)
```
A left-deep plan is a permutation of the tables. A bushy plan is a binary tree shape (there
are $C_{n-1}$ of them, the Catalan number) times $n!$ ways to label the leaves, and
$C_{n-1} \cdot n! = (2n-2)!/(n-1)!$. Ten tables already give 17.6 billion trees, which is why
optimisers never enumerate plans one by one.
:::
:::

:::exercise [medium] Most common values
PostgreSQL estimates `col = v` like this: if `v` is in the most-common-values list `mcv` (a dict
from value to the fraction of rows with that value), the selectivity is that fraction;
otherwise, the rows not covered by the list are assumed spread evenly over the remaining
distinct values. Write `estimate_eq(n, ndv, mcv, v)` returning estimated rows, and
`estimate_in(n, ndv, mcv, values)` for `col IN (...)` (the sum over the distinct values listed).
If no distinct values remain outside the list, a value not in the list gets 0 rows.

```python starter
def estimate_eq(n, ndv, mcv, v):
    pass

def estimate_in(n, ndv, mcv, values):
    pass
```

```python tests
mcv = {"SA": 0.6, "AE": 0.2, "EG": 0.1}
assert abs(estimate_eq(1000, 23, mcv, "SA") - 600) < 1e-9
assert abs(estimate_eq(1000, 23, mcv, "NZ") - 5) < 1e-9, "the other 100 rows spread over 20 countries"
assert abs(estimate_in(1000, 23, mcv, ["SA", "NZ", "SA"]) - 605) < 1e-9, "duplicates in the IN list count once"
assert estimate_eq(1000, 3, mcv, "NZ") == 0, "every distinct value is in the list"
assert abs(estimate_eq(500, 50, {}, "x") - 10) < 1e-9, "no MCV list: plain 1/NDV"
```

:::solution
```python
def estimate_eq(n, ndv, mcv, v):
    if v in mcv:
        return n * mcv[v]
    others = ndv - len(mcv)
    if others <= 0:
        return 0
    return n * (1 - sum(mcv.values())) / others

def estimate_in(n, ndv, mcv, values):
    return sum(estimate_eq(n, ndv, mcv, v) for v in set(values))
```
The MCV list makes estimates for the frequent values exact (as of the last `ANALYZE`) and, just
as importantly, removes them from the average used for everything else: without the list,
`'NZ'` would be estimated at $1000/23 \approx 43$ rows, more than eight times too many, because the
average would include Saudi Arabia's 600. `IN` is a disjunction of equalities on the same
column, which are mutually exclusive, so their selectivities simply add (with duplicates removed).
:::
:::

:::exercise [medium] Push the filters down
Plans are nested tuples: `("scan", table)`, `("join", left, right)` and
`("filter", table, predicate, child)`, where a filter's predicate mentions only `table`. Write
`push_down(plan)` that returns an equivalent plan in which every filter sits directly above the
scan of its table. Filters on the same table keep their relative order (the one that was higher
stays higher).

```python starter
def push_down(plan):
    pass
```

```python tests
plan = ("filter", "c", "city = 'Thuwal'",
        ("filter", "o", "year = 2026",
         ("join", ("scan", "o"), ("scan", "c"))))
assert push_down(plan) == ("join",
                           ("filter", "o", "year = 2026", ("scan", "o")),
                           ("filter", "c", "city = 'Thuwal'", ("scan", "c")))
plan2 = ("filter", "a", "x > 1",
         ("join", ("filter", "a", "y < 5", ("scan", "a")),
                  ("join", ("scan", "b"), ("scan", "c"))))
assert push_down(plan2) == ("join",
                            ("filter", "a", "x > 1", ("filter", "a", "y < 5", ("scan", "a"))),
                            ("join", ("scan", "b"), ("scan", "c")))
assert push_down(("scan", "t")) == ("scan", "t")
plan3 = ("filter", "t", "p", ("filter", "t", "q", ("scan", "t")))
assert push_down(plan3) == plan3
```

:::hint
Recurse with an extra argument: the list of filters collected on the way down. A `filter` node
adds itself to the list and disappears; a `join` passes the list to both sides; a `scan` wraps
itself in the collected filters that mention its table.
:::

:::solution
```python
def push_down(plan, pending=()):
    kind = plan[0]
    if kind == "filter":
        _, table, pred, child = plan
        return push_down(child, pending + ((table, pred),))
    if kind == "join":
        return ("join", push_down(plan[1], pending), push_down(plan[2], pending))
    node = plan
    for table, pred in reversed(pending):
        if table == plan[1]:
            node = ("filter", table, pred, node)
    return node
```
Filters are collected top-down, so the first one in `pending` was the highest. Wrapping the scan
starting from the *last* collected filter puts the highest one outermost, preserving the
original order. A filter passed to both sides of a join is only placed where its table is
scanned; since each table is scanned once, it appears exactly once. This rewrite is valid
because every join here is an inner join: for outer joins, push-down needs extra conditions.
:::
:::

:::exercise [hard] Dynamic programming for join order
Write `best_left_deep(card, sel)` returning `(cost, order)`: the minimum $C_{out}$ cost over
all left-deep orders and one order that achieves it. `card` maps table name to row count;
`sel` maps `frozenset({a, b})` to a join selectivity, and a missing pair means selectivity 1 (a
cross product, allowed). The size of a set of tables is the product of their row counts times
the selectivities of all pairs inside the set; $C_{out}$ of an order is the sum of the sizes of
its prefixes of length 2 and more. Use dynamic programming over subsets, not permutations.

```python starter
from itertools import combinations

def best_left_deep(card, sel):
    pass
```

```python tests
from itertools import permutations, combinations
def size(card, sel, ts):
    r = 1.0
    for t in ts:
        r *= card[t]
    for a, b in combinations(ts, 2):
        r *= sel.get(frozenset((a, b)), 1.0)
    return r
def brute(card, sel):
    return min(sum(size(card, sel, o[:i]) for i in range(2, len(o) + 1)) for o in permutations(card))
def close(x, y):
    return abs(x - y) <= 1e-9 * max(1.0, abs(y))

card = {"A": 1000, "B": 10, "C": 100}
sel = {frozenset(("A", "B")): 0.01, frozenset(("B", "C")): 0.1}
c, order = best_left_deep(card, sel)
assert close(c, 1100) and sorted(order) == ["A", "B", "C"], (c, order)
assert close(sum(size(card, sel, order[:i]) for i in range(2, 4)), c), "the order must achieve the cost"
import random
random.seed(8)
for _ in range(20):
    ts = "ABCDEF"[:random.randint(2, 6)]
    card = {t: random.choice([10, 100, 1000, 10**5]) for t in ts}
    sel = {frozenset((a, b)): random.choice([0.5, 0.01, 1e-4]) for a, b in combinations(ts, 2) if random.random() < 0.5}
    c, order = best_left_deep(card, sel)
    assert close(c, brute(card, sel)), (card, sel, c)
    assert close(sum(size(card, sel, order[:i]) for i in range(2, len(order) + 1)), c)
```

:::hint
`best[frozenset(subset)] = (cost, order)`. Initialise every single table with cost 0. For each
subset of size $k \ge 2$ and each table `t` in it, the candidate cost is
`best[subset - {t}][0] + size(subset)`. Note that `size(subset)` does not depend on `t`.
:::

:::solution
```python
from itertools import combinations

def best_left_deep(card, sel):
    tables = list(card)

    def size(ts):
        r = 1.0
        for t in ts:
            r *= card[t]
        for a, b in combinations(ts, 2):
            r *= sel.get(frozenset((a, b)), 1.0)
        return r

    best = {frozenset([t]): (0.0, [t]) for t in tables}
    for k in range(2, len(tables) + 1):
        for subset in map(frozenset, combinations(tables, k)):
            s = size(subset)
            for t in subset:
                prev_cost, prev_order = best[subset - {t}]
                if subset not in best or prev_cost + s < best[subset][0]:
                    best[subset] = (prev_cost + s, prev_order + [t])
    return best[frozenset(tables)]
```
Because subsets are processed in increasing size, every `subset - {t}` already has its best plan
when it is needed. The size of a set of tables does not depend on the order in which they were
joined (multiplication is commutative), which is exactly why the principle of optimality holds
for $C_{out}$: the cost of the last step is the same whichever way the prefix was built, so only
the cheapest prefix matters. With real cost models this is no longer exactly true (a sorted
prefix may make the next join cheaper), which is why System R also keeps the best plan for each
interesting order.
:::
:::

:::exercise [hard] Bushy plans
Left-deep plans cannot join two pairs of tables separately and then join the results. Write
`best_bushy(card, sel)` returning the minimum $C_{out}$ over **all** binary join trees: the cost of
a tree is the sum, over its internal nodes, of the size of the set of tables below the node
(sizes as in the previous exercise). Use dynamic programming over subsets, splitting each subset
into two non-empty parts.

```python starter
from itertools import combinations

def best_bushy(card, sel):
    pass
```

```python tests
from itertools import combinations, permutations
def size(card, sel, ts):
    r = 1.0
    for t in ts:
        r *= card[t]
    for a, b in combinations(ts, 2):
        r *= sel.get(frozenset((a, b)), 1.0)
    return r
def trees(card, sel, ts):
    """Yield the C_out cost of every binary join tree over the tables ts."""
    ts = tuple(ts)
    if len(ts) == 1:
        yield 0.0
        return
    first, rest = ts[0], ts[1:]
    for r in range(len(rest)):
        for extra in combinations(rest, r):
            left = (first,) + extra
            right = tuple(t for t in rest if t not in extra)
            for cl in trees(card, sel, left):
                for cr in trees(card, sel, right):
                    yield cl + cr + size(card, sel, ts)
def brute_bushy(card, sel):
    return min(trees(card, sel, tuple(card)))
def close(x, y):
    return abs(x - y) <= 1e-9 * max(1.0, abs(y))

card = {t: 1000 for t in "ABCD"}
sel = {frozenset(("A", "B")): 1e-5, frozenset(("B", "C")): 1e-2, frozenset(("C", "D")): 1e-5}
assert close(best_bushy(card, sel), 21.0), "(A⋈B) ⋈ (C⋈D): 10 + 10 + 1"
left_deep_best = min(sum(size(card, sel, o[:i]) for i in range(2, 5)) for o in permutations(card))
assert close(left_deep_best, 111.0) and best_bushy(card, sel) < left_deep_best
import random
random.seed(4)
for _ in range(15):
    ts = "ABCDE"[:random.randint(2, 5)]
    card = {t: random.choice([10, 100, 1000]) for t in ts}
    sel = {frozenset((a, b)): random.choice([0.1, 1e-3]) for a, b in combinations(ts, 2) if random.random() < 0.6}
    assert close(best_bushy(card, sel), brute_bushy(card, sel))
```

:::hint
`best[S] = size(S) + min(best[L] + best[S - L])` over non-empty proper subsets `L` of `S`, with
`best` of a single table equal to 0. To consider each split once, put the smallest table of `S`
(in sorted order) always in `L`.
:::

:::solution
```python
from itertools import combinations

def best_bushy(card, sel):
    tables = sorted(card)

    def size(ts):
        r = 1.0
        for t in ts:
            r *= card[t]
        for a, b in combinations(ts, 2):
            r *= sel.get(frozenset((a, b)), 1.0)
        return r

    best = {frozenset([t]): 0.0 for t in tables}
    for k in range(2, len(tables) + 1):
        for subset in map(frozenset, combinations(tables, k)):
            items = sorted(subset)
            first, rest = items[0], items[1:]
            cheapest = None
            for r in range(len(rest)):                    # left gets first + r others
                for extra in combinations(rest, r):
                    left = frozenset((first,) + extra)
                    c = best[left] + best[subset - left]
                    if cheapest is None or c < cheapest:
                        cheapest = c
            best[subset] = cheapest + size(subset)
    return best[frozenset(tables)]
```
Fixing the smallest table in the left part enumerates each unordered split once (the right part
gets at least one table because `r` stops before taking all of `rest`), and $C_{out}$ does not care
which side is which. Summed over all subsets, the number of splits is about $3^n / 2$, more than
the left-deep $n 2^{n-1}$ but still tiny next to the $(2n-2)!/(n-1)!$ trees. In the test case,
every left-deep plan must build a three-table intermediate result, while the bushy plan builds
$A \bowtie B$ and $C \bowtie D$ (10 rows each) and joins them: 21 against 111. Bushy plans also
parallelise well, because their two subtrees can run at the same time, which is why parallel and
distributed engines consider them.
:::
:::

:::summary
- The optimiser first applies **algebraic rewrites** (predicate and projection push-down, constant folding, subquery unnesting), then searches over physical plans using a cost model.
- **Cardinality estimates** use statistics: row counts, **NDV**, min/max, **histograms** (equi-depth beats equi-width on skewed data) and **most-common-value** lists. Selectivity rules assume **uniformity**, **independence** and **containment**.
- Estimates fail with skew, correlated columns and stale statistics, and errors **multiply** through joins; cardinality estimation is the weakest link of real optimisers.
- Plan cost = sum of operator costs computed from estimated cardinalities; **access paths** and **interesting orders** are part of the search.
- **Dynamic programming over subsets** (System R, Selinger 1979) finds the best join order in about $n 2^{n-1}$ steps instead of $n!$; bushy plans take about $3^n$ and can be much cheaper; very large queries fall back on heuristics or randomised search.
- `ANALYZE` refreshes statistics and `EXPLAIN QUERY PLAN` shows the result; prepared-statement caching and adaptive execution are practical responses to wrong estimates.
:::
