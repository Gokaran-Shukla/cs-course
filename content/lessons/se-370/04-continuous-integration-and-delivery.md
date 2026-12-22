---
title: "Continuous integration and delivery"
minutes: 95
objectives:
  - "Explain continuous integration, continuous delivery and continuous deployment, and the practices that make them work"
  - "Model builds and CI pipelines as dependency graphs: incremental builds with content hashes, affected-target selection and critical paths"
  - "Explain how package managers resolve versions, why lockfiles exist, and why resolution needs backtracking"
  - "Release safely with deployment strategies, feature flags and statistically sound canary analysis"
---

Picture a team of twelve that works on separate branches for three months and then sets aside
"integration week" to merge everything. The week becomes three. Each branch passed its own
tests, but together they conflict in hundreds of places; one branch renamed a function that
four others call; nobody can say which change broke the payment tests. Release day arrives late,
everyone stays up, and the fix for the bug found the next morning has to wait for the next
quarterly release. Teams that work this way are not careless; their *process* makes integration
rare, so each integration is huge and dangerous. The fix is counter-intuitive: integrate and
release so often that each step is tiny and boring. This lesson shows how, and models the
machinery underneath (build graphs, pipelines, version resolvers and canary statistics) in
Python.

## Continuous integration

**Continuous integration** (CI) is the practice of merging every developer's work into a shared
mainline frequently, at least daily, with each merge verified by an automated build and test
run. The term was popularised by extreme programming; Martin Fowler's essay of the same name set out the
practices most teams still follow:

* keep everything needed to build in version control (code, tests, build scripts, configuration);
* make the build **automated** and **self-testing**: one command builds and runs the tests;
* everyone commits to the mainline at least once a day;
* every commit triggers a build on a clean machine, and a red (failed) build is fixed or the
  change **reverted** at once: the mainline must stay releasable;
* keep the build fast (ten minutes is the usual target), so that feedback arrives while the
  change is still fresh in your mind.

**Trunk-based development** takes this to its natural end: branches live for hours or a day or
two, not weeks, and unfinished features hide behind feature flags (below) rather than on long
branches. Large teams add a **merge queue**: changes are tested *in the order they will be
merged*, on top of everything ahead of them, so two changes that each pass alone but conflict
together can never both land.

Two further steps take the same idea from integration to release:

| Practice | Every change that passes the pipeline is... |
|---|---|
| continuous integration | merged and verified on the mainline |
| **continuous delivery** | packaged and *ready* to release at the press of a button |
| **continuous deployment** | released to production automatically, with no human step |

Jez Humble and David Farley's *Continuous Delivery* (2010) is the standard book. The research
summarised in Nicole Forsgren, Jez Humble and Gene Kim's *Accelerate* (2018) found that teams
that deploy more often also have *fewer* failed changes and recover faster, and proposed four
measures now known as the **DORA metrics**: deployment frequency, lead time for changes (commit
to production), change failure rate, and time to restore service. Speed and stability are not
a trade-off here; small batches improve both.

## Builds as dependency graphs

Behind every CI system is a **build system**: the tool that turns source files into tested
artefacts. A build is a directed acyclic graph (DAG) of **targets**: each target has inputs
(source files and other targets) and an action that produces its output. Running the build means
running actions in a **topological order**, so that every target is built after the targets it
needs (you computed such orders in lesson 2's levels exercise).

The key to speed is **incremental** building: redo only what changed. The classic tool, Make,
decides by comparing file **timestamps**: rebuild a target if any input is newer than its
output. Timestamps are fragile (a checkout or a clock difference can change them without
changing content) and they cannot be shared between machines. Modern build systems such as
Bazel, Buck2 and Pants instead compute a **content hash** of each action: a hash of the input
files' contents, the hashes of the dependencies and the command itself. If that hash has been
seen before, on any machine, the stored output can be reused from a **cache**. For this to be
safe, actions must be **hermetic**: their output must depend only on the declared inputs, not on
the network, the clock or whatever happens to be installed.

```python run
import hashlib

files = {"util.py": "def add(a, b): return a + b",
         "core.py": "from util import add",
         "app.py": "import core",
         "test_core.py": "assert core"}
targets = {   # target -> (source files, dependency targets)
    "util":      (["util.py"], []),
    "core":      (["core.py"], ["util"]),
    "app":       (["app.py"], ["core"]),
    "test_core": (["test_core.py"], ["core"]),
}
cache = {}    # action hash -> output (shared by every machine in a real system)

def topo(targets):
    order, done = [], set()
    def visit(t):
        if t not in done:
            for d in targets[t][1]:
                visit(d)
            done.add(t)
            order.append(t)
    for t in sorted(targets):
        visit(t)
    return order

def build():
    key, ran = {}, []
    for t in topo(targets):
        srcs, deps = targets[t]
        h = hashlib.sha256(t.encode())
        for f in srcs:
            h.update(files[f].encode())
        for d in deps:
            h.update(key[d].encode())          # a dependency's key covers its whole subtree
        key[t] = h.hexdigest()[:12]
        if key[t] not in cache:
            cache[key[t]] = f"output of {t}"    # run the action
            ran.append(t)
    return ran

print("first build ran:     ", build())
print("no change ran:       ", build())
files["app.py"] += "  # comment"
print("app.py changed ran:  ", build())
files["util.py"] = "def add(a, b):\n    return a + b"
print("util.py changed ran: ", build())
```

Changing `app.py` rebuilds only `app`; changing `util.py` rebuilds everything that depends on it,
directly or indirectly. In a large **monorepo** (one repository for many projects), the same
graph answers the most valuable CI question: *which tests can this change possibly affect?*
Running only those (**test selection**) turns a four-hour test suite into minutes for most
changes. The answer is the set of targets that can reach a changed file through the dependency
graph, which you will compute in an exercise.

:::note Reproducible builds
A build is **reproducible** if the same source always produces bit-for-bit identical output.
Then anyone can rebuild a released binary and check that it really came from the published
source, a strong defence against tampering in the supply chain (lesson 6). Timestamps embedded
in files, unordered file listings and absolute paths are the usual enemies.
:::

## Pipelines as DAGs

A **CI pipeline** is the sequence of automated steps that each change goes through: build, unit
tests, static checks (linters, type checker, the architecture fitness functions of lesson 2),
integration tests, packaging, and in continuous delivery, deployment to test environments and
production. Most CI services describe the pipeline in a YAML file stored in the repository. The
syntax varies between services; the shape is always a graph of jobs:

```yaml
# .ci/pipeline.yml (generic sketch; each CI service has its own keywords)
jobs:
  lint:        { run: "ruff check . && mypy src" }
  unit:        { run: "pytest -q tests/unit", needs: [] }
  build:       { run: "python -m build", needs: [] }
  integration: { run: "pytest -q tests/integration", needs: [build] }
  package:     { run: "docker build -t app:$COMMIT .", needs: [lint, unit, integration] }
  deploy-staging:  { run: "./deploy staging app:$COMMIT", needs: [package] }
  smoke-staging:   { run: "./smoke-test staging", needs: [deploy-staging] }
```

Jobs whose dependencies are done can run **in parallel**, so the pipeline's duration is not the
sum of its jobs but the length of its **critical path**: the longest chain of dependent jobs.
Speeding up a job off the critical path does not make the pipeline any faster; speeding up one
on it does. The same calculation is used in project management under the name critical path
method.

```python run
durations = {"lint": 2, "unit": 4, "build": 3, "integration": 9,
             "package": 2, "deploy-staging": 3, "smoke-staging": 2}
needs = {"lint": [], "unit": [], "build": [], "integration": ["build"],
         "package": ["lint", "unit", "integration"],
         "deploy-staging": ["package"], "smoke-staging": ["deploy-staging"]}

finish, via = {}, {}
def earliest_finish(job):
    if job not in finish:
        start = 0
        for d in needs[job]:
            if earliest_finish(d) > start:
                start, via[job] = finish[d], d
        finish[job] = start + durations[job]
    return finish[job]

end = max(needs, key=earliest_finish)
path = [end]
while path[-1] in via:
    path.append(via[path[-1]])
print("sequential time:", sum(durations.values()), "min")
print("parallel time:  ", finish[end], "min")
print("critical path:  ", " -> ".join(reversed(path)))
```

The pipeline takes 19 minutes instead of 25, and the critical path runs through `build` and
`integration`: shaving a minute off `lint` changes nothing, while splitting the integration tests
into parallel shards would save real time.

:::example Get the pipeline under 15 minutes
**Problem.** The team wants the pipeline above under 15 minutes. Options on the table: (a) make
`lint` twice as fast, (b) split `integration` into three equal shards that run in parallel (each
needs `build`, and `package` needs all three), (c) let `unit` and `integration` share one cached
`build` so that `build` drops from 3 to 1 minute, (d) both (b) and (c). Which options reach the
goal?

**Plan.** Rewrite the earliest-finish calculation as a function of the durations and dependencies,
build each variant of the graph, and compare. Only the critical path matters, so predict first:
(a) cannot help, because `lint` is not on it.

**Solution.**

1. Put the calculation in a function `pipeline_time(durations, needs)`.
2. Build the four variants: change a duration, or replace `integration` by three shards.
3. Print the time of each.

```python run
def pipeline_time(durations, needs):
    finish = {}
    def f(job):
        if job not in finish:
            finish[job] = durations[job] + max((f(d) for d in needs[job]), default=0)
        return finish[job]
    return max(f(j) for j in durations)

base_d = {"lint": 2, "unit": 4, "build": 3, "integration": 9,
          "package": 2, "deploy-staging": 3, "smoke-staging": 2}
base_n = {"lint": [], "unit": [], "build": [], "integration": ["build"],
          "package": ["lint", "unit", "integration"],
          "deploy-staging": ["package"], "smoke-staging": ["deploy-staging"]}

def sharded(d, n, shards=3):
    d, n = dict(d), dict(n)
    total = d.pop("integration")
    n.pop("integration")
    names = [f"integration-{i}" for i in range(1, shards + 1)]
    for name in names:
        d[name], n[name] = total / shards, ["build"]
    n["package"] = ["lint", "unit"] + names
    return d, n

variants = {
    "today": (base_d, base_n),
    "(a) faster lint": ({**base_d, "lint": 1}, base_n),
    "(b) 3 shards": sharded(base_d, base_n),
    "(c) cached build": ({**base_d, "build": 1}, base_n),
    "(d) shards + cache": sharded({**base_d, "build": 1}, base_n),
}
for name, (d, n) in variants.items():
    t = pipeline_time(d, n)
    print(f"{name:20} {t:5.1f} min  {'meets' if t < 15 else 'misses'} the goal")
```

**Check.** As predicted, a faster `lint` changes nothing. Sharding alone gives 13 minutes and the
cache alone 17; together they give 11. Look at what happened in (d): `build` plus one shard now
takes 4 minutes, exactly as long as `unit`, so `unit` has joined the critical path and further
sharding of the integration tests would stop helping. After every improvement, recompute the critical path before choosing the
next one.
:::

## Dependencies and version resolution

Almost every program depends on packages written by others, and those depend on more packages.
A **package manager** (pip, npm, Cargo, Maven...) must choose one version of each package that
satisfies every **version constraint** in the graph. Constraints use **semantic versioning**
(se-270, lesson 7): `MAJOR.MINOR.PATCH`, where a new MAJOR number signals a breaking change. A
constraint such as `>=2.1,<3` says "any 2.x from 2.1 on", trusting that minor and patch releases
do not break callers.

The hard case is the **diamond dependency**: your app needs `web` and `db`, and both need `json`,
with constraints that may or may not overlap. Picking the newest version of each package
greedily, in the order you meet them, can paint the resolver into a corner:

```python run
INDEX = {   # package -> version -> {dependency: (min_inclusive, max_exclusive)}
    "web":  {(3, 0): {"json": ((2, 0), (3, 0))}, (2, 5): {"json": ((1, 4), (3, 0))}},
    "db":   {(1, 2): {"json": ((1, 0), (2, 0))}},
    "json": {(2, 1): {}, (1, 9): {}, (1, 4): {}},
}
ROOT = {"web": ((2, 0), (4, 0)), "db": ((1, 0), (2, 0))}

def ok(v, rng):
    return rng[0] <= v < rng[1]

def greedy(requirements):
    chosen, todo = {}, list(requirements.items())
    while todo:
        pkg, rng = todo.pop(0)
        if pkg in chosen:
            if not ok(chosen[pkg], rng):
                return f"conflict: {pkg} {chosen[pkg]} chosen, but {rng} required"
            continue
        v = max(v for v in INDEX[pkg] if ok(v, rng))      # newest that fits *now*
        chosen[pkg] = v
        todo += INDEX[pkg][v].items()
    return chosen

print(greedy(ROOT))
```

Greedy chooses `web 3.0`, which needs `json 2.x`, and then `db` needs `json 1.x`: stuck. A
solution exists (`web 2.5` accepts `json 1.4` to `2.x`), but finding it needs **backtracking**:
undo an earlier choice and try the next candidate. In general, version resolution is
NP-complete (it can encode Boolean satisfiability), so real resolvers use backtracking with
good heuristics or a SAT-style solver (pip's resolver backtracks; Dart's pub, Poetry and uv
use variants of the PubGrub algorithm). You will write a backtracking resolver in the exercises.

Two practices keep the result under control:

* A **lockfile** (`poetry.lock`, `package-lock.json`, `Cargo.lock`, or a fully pinned
  `requirements.txt`) records the exact version (and a content hash) of every package the
  resolver chose. Builds install from the lockfile, so every machine and every CI run uses
  exactly the same code. Updating dependencies becomes a deliberate change, reviewed and tested
  like any other, often proposed automatically by bots such as Dependabot or Renovate.
* **Ranges in libraries, pins in applications.** A library declares the widest ranges it truly
  supports, so that it can be combined with others; an application pins everything.

## Continuous delivery: releasing safely

In continuous delivery, the pipeline's output is an **artefact** (a package or container image)
that is built **once** and then *promoted* unchanged through environments: test, staging,
production. Rebuilding for each environment risks shipping something different from what was
tested; configuration differences go in environment-specific settings, not in the artefact.

How the new version replaces the old one is the **deployment strategy**:

| Strategy | How it works | Rollback | Cost |
|---|---|---|---|
| recreate | stop old, start new | redeploy old | downtime |
| rolling | replace instances a few at a time | roll back the same way | old and new run together |
| blue-green | start a full new copy (green); switch all traffic from blue | switch back instantly | double capacity during switch |
| canary | send a small fraction of traffic to the new version, compare, then widen | route the fraction back | needs good metrics and statistics |

Because old and new versions run side by side during rolling and canary deployments, each
version must work with the data and APIs of the other. Database schema changes therefore use
**expand and contract** (also called parallel change): first *expand* (add the new column and
write both), deploy code that reads the new column, migrate old data, and only then *contract*
(remove the old column) in a later release. Each step is backward compatible and can be rolled
back.

**Feature flags** (also called feature toggles) separate *deploying* code from *releasing* a
feature. The new code ships switched off; a flag, changed at run time without a deployment,
turns it on for internal users, then 1% of customers, then everyone. Pete Hodgson's widely read
article on feature toggles distinguishes release toggles (short-lived), experiment toggles (A/B
tests), ops toggles (kill switches for expensive features) and permission toggles (premium
features). Percentage rollouts must be **sticky**: the same user must get the same answer on every
request, and raising the percentage must only *add* users. Hashing the user id does both:

```python run
import hashlib

def bucket(user_id, flag):
    """A stable number in 0..9999 for this user and this flag."""
    digest = hashlib.sha256(f"{flag}:{user_id}".encode()).hexdigest()
    return int(digest[:8], 16) % 10_000

def enabled(user_id, flag, percent):
    return bucket(user_id, flag) < percent * 100

users = [f"user{i}" for i in range(20_000)]
for pct in (1, 10, 50):
    on = sum(enabled(u, "new-checkout", pct) for u in users)
    print(f"{pct:>3}% rollout -> {on / len(users):.2%} of users enabled")
at10 = {u for u in users if enabled(u, "new-checkout", 10)}
at50 = {u for u in users if enabled(u, "new-checkout", 50)}
print("everyone enabled at 10% is still enabled at 50%:", at10 <= at50)
print("other flags get independent buckets:",
      bucket("user7", "new-checkout"), bucket("user7", "dark-mode"))
```

Including the flag name in the hash matters: otherwise the same 1% of users would be the guinea
pigs for every experiment. Flags have a cost too: every flag doubles the number of code paths,
and stale flags are technical debt. Give each release flag an owner and a removal date.

## Canary analysis with statistics

A canary deployment is an experiment: does the new version behave worse than the old? Answering
by eye ("the error graph looks about the same") fails in both directions: random noise looks like
a regression, and a real regression hides in noise when traffic is small. **Automated canary
analysis** compares the canary with a **baseline** (old-version instances receiving the same kind
of traffic, started at the same time) using a statistical test on each key metric.

For error rates, the natural test is the **two-proportion z-test**. With $x_b$ errors in $n_b$
baseline requests and $x_c$ in $n_c$ canary requests, estimate the rates $\hat p_b = x_b/n_b$ and
$\hat p_c = x_c/n_c$ and the pooled rate $\hat p = (x_b + x_c)/(n_b + n_c)$. If the versions are
really the same, the statistic

$$ z = \frac{\hat p_c - \hat p_b}{\sqrt{\hat p (1-\hat p)\left(\frac{1}{n_b} + \frac{1}{n_c}\right)}} $$

is approximately standard normal. A large positive $z$ (a small one-sided **p-value**
$P(Z \ge z)$) is evidence that the canary is worse.

:::example Should this canary be promoted?
**Problem.** After 30 minutes the baseline served 60,000 requests with 120 errors (0.20%). The
canary, given 10% of traffic, served 6,000 requests with 21 errors (0.35%). Earlier, after only
5 minutes, the canary had 500 requests with 2 errors (0.40%). Decide at a 1% significance level.

**Plan.** Compute $z$ and the one-sided p-value for both snapshots with the formula above.
Use the standard normal tail $P(Z \ge z) = \tfrac12 \operatorname{erfc}(z/\sqrt2)$.

**Solution.**

1. Write a function for the test.
2. Apply it to the 5-minute and the 30-minute data.
3. Roll back if $p < 0.01$; otherwise the data show no significant regression.

```python run
import math

def canary_test(x_b, n_b, x_c, n_c):
    p_b, p_c = x_b / n_b, x_c / n_c
    pooled = (x_b + x_c) / (n_b + n_c)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n_b + 1 / n_c))
    z = (p_c - p_b) / se
    p_value = 0.5 * math.erfc(z / math.sqrt(2))       # one-sided: is the canary worse?
    return z, p_value

for label, (x_c, n_c) in [("after 5 min ", (2, 500)), ("after 30 min", (21, 6000))]:
    z, p = canary_test(120, 60_000, x_c, n_c)
    verdict = "ROLL BACK" if p < 0.01 else "no significant regression"
    print(f"{label}: canary {x_c / n_c:.2%} vs 0.20%  z = {z:5.2f}  p = {p:.4f}  -> {verdict}")

# How much traffic does the canary need to detect 0.20% -> 0.35% reliably?
p0, p1, z_a, z_b = 0.002, 0.0035, 2.326, 1.282      # 1% false alarms, 90% power
n = ((z_a * math.sqrt(2 * p0 * (1 - p0)) + z_b * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1)))
     / (p1 - p0)) ** 2
print(f"about {n:,.0f} canary requests needed (equal-size groups)")
```

**Check.** After 5 minutes the canary's rate is *higher* (0.40%), but with 2 errors in 500
requests that difference is well within chance, so the test does not flag it. After 30 minutes,
0.35% against 0.20% on 6,000 requests is significant ($p \approx 0.008$, below 0.01): roll back. The power
calculation explains the first snapshot: detecting a change from 0.20% to 0.35% reliably needs
roughly 26,000 canary requests, so a short canary on little traffic can only catch large
regressions.
:::

Three statistical traps are worth knowing:

* **Peeking.** Checking the p-value every minute and stopping at the first "significant" result
  inflates false alarms far above the nominal level. Either fix the analysis time in advance or
  use sequential tests designed for repeated looks.
* **Many metrics.** Testing 20 metrics at the 5% level gives about a 64% chance ($1 - 0.95^{20}$)
  that at least one flags by chance. Correct for it (the simple Bonferroni correction tests each
  at $\alpha / m$) and choose a few metrics that matter.
* **Unfair comparisons.** Compare against a baseline started at the same time on the same kind
  of instances, not against the long-running production fleet, whose caches are warm and whose
  traffic mix may differ. Latency metrics, which are skewed, need rank-based tests such as
  Mann-Whitney U rather than the z-test.

:::warning Common mistakes
1. **Long-lived branches.** The longer a branch lives, the larger and riskier its merge.
   Integrate daily; hide unfinished work behind flags.
2. **Ignoring a red build.** Once people get used to a failing mainline, real failures hide among
   known ones. Fix or revert immediately; quarantine flaky tests (se-270, lesson 2) and fix them.
3. **Slow pipelines nobody optimises.** Find the critical path, parallelise, cache and select
   affected tests; speeding up jobs off the critical path is wasted effort.
4. **Rebuilding per environment.** Build the artefact once and promote it; otherwise you deploy
   something you did not test.
5. **Unpinned application dependencies.** Without a lockfile, two builds of the same commit can
   differ; a broken upstream release breaks you overnight.
6. **Non-sticky or correlated flag rollouts.** Use a stable hash of flag and user; never
   `random()` per request.
7. **Judging canaries by eye or by peeking.** Use a test fixed in advance, enough traffic, a fair
   baseline and few metrics.
8. **Breaking schema changes deployed in one step.** Expand, migrate, then contract.
:::

:::quiz Quick check
- q: "What is the difference between continuous delivery and continuous deployment?"
  options: ["There is none", "In delivery every passing change is ready to release with a button; in deployment it is released automatically", "Delivery is about building; deployment is about testing", "Deployment is done once a quarter"]
  answer: B
  solution: |
    1. Continuous delivery keeps every passing change releasable; a person decides when to release.
    2. Continuous deployment removes that step: every change that passes goes to production: **B**.
    3. A, C and D misdescribe the terms; D is the opposite of both.
- q: "A pipeline has jobs A (5 min) and B (3 min) in parallel, then C (4 min) which needs both. How long does it take with enough machines, and which change shortens it?"
  options: ["12 min; speeding up B", "9 min; speeding up A or C", "9 min; speeding up B", "8 min; speeding up B"]
  answer: B
  solution: |
    1. C can start when both A and B are done, at max(5, 3) = 5 minutes, and finishes at 5 + 4 = 9.
    2. The critical path is A then C, so only speeding up A or C helps: **B**.
    3. A is the sequential sum. C names a job off the critical path. D uses B's time instead of A's.
- q: "Why does a build system include the hashes of a target's dependencies in its own cache key?"
  options: ["To make keys longer", "So that a change anywhere in the target's dependency subtree changes its key and forces a rebuild", "Because hashing is faster than reading files", "To sort targets alphabetically"]
  answer: B
  solution: |
    1. A target's output depends on its own sources *and* on what its dependencies produced.
    2. Folding the dependencies' keys in means a change deep in the graph propagates up to every dependent: **B**.
    3. A, C and D are not reasons; length and speed are side issues and ordering comes from the graph.
- q: "Which practices make a percentage feature-flag rollout correct? Select all that apply."
  type: multi
  options: ["Decide per request with `random() < percent`", "Hash a stable user id together with the flag name", "Ensure that raising the percentage only adds users", "Use the same user bucket for every flag"]
  answer: [B, C]
  solution: |
    1. B gives every user a stable bucket per flag, so their experience does not flicker between requests.
    2. C follows from comparing a fixed bucket with a rising threshold.
    3. A changes the answer on every request. D makes the same users the test group for every flag, so experiments interfere.
    4. So **B and C**.
- q: "A team tests 10 canary metrics, each at the 5% level, and rolls back if any is significant. Roughly how often does a *perfectly good* release get rolled back?"
  options: ["5%", "about 40%", "50%", "never"]
  answer: B
  solution: |
    1. Each metric falsely flags with probability 0.05; with 10 independent metrics, at least one does with probability $1 - 0.95^{10} \approx 0.40$: **B**.
    2. A is the rate for one metric. C and D have no basis. The fix is fewer metrics or a correction such as Bonferroni ($\alpha/10$ each).
:::

## Exercises

:::exercise [easy] Schedule the pipeline
Write `topo_order(needs)` where `needs` maps each job to the list of jobs it depends on. Return a
list of all jobs in an order where each job comes after its dependencies; among jobs that are
ready at the same time, take the alphabetically smallest first (Kahn's algorithm with a sorted
ready list). Raise `ValueError` if there is a cycle. Jobs that appear only as dependencies are
included.

```python starter
def topo_order(needs):
    pass
```

```python tests
needs = {"package": ["lint", "unit", "integration"], "integration": ["build"],
         "lint": [], "unit": [], "build": [], "deploy": ["package"]}
assert topo_order(needs) == ["build", "integration", "lint", "unit", "package", "deploy"]
assert topo_order({"b": ["a"]}) == ["a", "b"]
try:
    topo_order({"a": ["b"], "b": ["a"]}); assert False
except ValueError:
    pass
```

:::solution
```python
import heapq

def topo_order(needs):
    jobs = set(needs) | {d for ds in needs.values() for d in ds}
    remaining = {j: len(set(needs.get(j, []))) for j in jobs}
    users = {j: [] for j in jobs}
    for j, ds in needs.items():
        for d in set(ds):
            users[d].append(j)
    ready = [j for j in jobs if remaining[j] == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        j = heapq.heappop(ready)
        order.append(j)
        for u in users[j]:
            remaining[u] -= 1
            if remaining[u] == 0:
                heapq.heappush(ready, u)
    if len(order) != len(jobs):
        raise ValueError("cycle in pipeline")
    return order
```
Kahn's algorithm repeatedly takes a job with no unfinished dependencies. A heap keeps the ready
jobs sorted so the order is deterministic, which matters for CI: the same pipeline should always
be scheduled the same way, or failures become hard to reproduce. If jobs remain when nothing is
ready, they wait on each other: a cycle.
:::
:::

:::exercise [easy] Sticky percentage rollout
Write `bucket(user_id, flag)` returning `int(sha256("flag:user_id").hexdigest()[:8], 16) % 10000`
and `enabled(user_id, flag, percent, allow=(), deny=())`: users in `deny` are always off, users
in `allow` are always on (deny wins if a user is in both), and everyone else is on when
`bucket < percent * 100`.

```python starter
import hashlib

def bucket(user_id, flag):
    pass

def enabled(user_id, flag, percent, allow=(), deny=()):
    pass
```

```python tests
assert bucket("user7", "f") == bucket("user7", "f"), "must be deterministic"
assert 0 <= bucket("x", "y") < 10000
users = [f"u{i}" for i in range(10000)]
share = sum(enabled(u, "f", 25) for u in users) / len(users)
assert 0.23 < share < 0.27, share
assert all(enabled(u, "f", 30) for u in users if enabled(u, "f", 10)), "raising percent only adds users"
assert enabled("boss", "f", 0, allow={"boss"})
assert not enabled("troll", "f", 100, deny={"troll"})
assert not enabled("both", "f", 100, allow={"both"}, deny={"both"})
assert not any(enabled(u, "f", 0) for u in users[:100]) and all(enabled(u, "f", 100) for u in users[:100])
```

:::solution
```python
import hashlib

def bucket(user_id, flag):
    digest = hashlib.sha256(f"{flag}:{user_id}".encode()).hexdigest()
    return int(digest[:8], 16) % 10_000

def enabled(user_id, flag, percent, allow=(), deny=()):
    if user_id in deny:
        return False
    if user_id in allow:
        return True
    return bucket(user_id, flag) < percent * 100
```
A cryptographic hash spreads ids evenly, so about `percent`% of users fall below the threshold,
and the same user always lands in the same bucket. Allow and deny lists are how teams turn a
feature on for themselves first ("dogfooding") and keep it away from accounts where it must not
run; checking `deny` first makes the safe answer win when the lists disagree.
:::
:::

:::exercise [medium] The critical path
Write `critical_path(durations, needs)` returning `(total, path)`: the minimum time to run the
whole pipeline with unlimited parallel machines, and one longest chain of jobs as a list from
first to last. When two dependencies finish at the same time, follow the alphabetically
smaller one. Jobs with no `needs` entry have no dependencies.

```python starter
def critical_path(durations, needs):
    pass
```

```python tests
d = {"lint": 2, "unit": 4, "build": 3, "integration": 9, "package": 2, "deploy": 3, "smoke": 2}
n = {"integration": ["build"], "package": ["lint", "unit", "integration"],
     "deploy": ["package"], "smoke": ["deploy"]}
assert critical_path(d, n) == (19, ["build", "integration", "package", "deploy", "smoke"])
assert critical_path({"a": 5, "b": 5, "c": 1}, {"c": ["b", "a"]}) == (6, ["a", "c"])
assert critical_path({"x": 7}, {}) == (7, ["x"])
big_d = {f"j{i}": 1 for i in range(3000)}
big_n = {f"j{i}": [f"j{i-1}"] for i in range(1, 3000)}
assert critical_path(big_d, big_n)[0] == 3000, "avoid deep recursion"
```

:::hint
Process jobs in topological order (the previous exercise, or a loop that repeatedly picks jobs
whose dependencies are all done). For each job, `start = max(finish of its dependencies)`, and
remember *which* dependency gave that maximum. The end of the path is the job with the largest
finish time; walk the remembered links backwards.
:::

:::solution
```python
def critical_path(durations, needs):
    jobs = set(durations)
    finish, via = {}, {}
    pending = sorted(jobs)
    while pending:
        progress = []
        for j in pending:
            deps = sorted(needs.get(j, []))
            if all(d in finish for d in deps):
                start, best = 0, None
                for d in deps:
                    if finish[d] > start:
                        start, best = finish[d], d
                finish[j] = start + durations[j]
                if best is not None:
                    via[j] = best
                progress.append(j)
        if not progress:
            raise ValueError("cycle")
        pending = [j for j in pending if j not in finish]
    end = max(sorted(jobs), key=lambda j: finish[j])
    path = [end]
    while path[-1] in via:
        path.append(via[path[-1]])
    return finish[end], path[::-1]
```
The earliest finish time of a job is its duration plus the latest finish among its
dependencies, so the pipeline's duration is the largest finish time, and the chain that produced
it is the critical path. Iterating in rounds instead of recursing keeps it safe for very long
chains. Visiting dependencies in sorted order and replacing the best only on a *strictly* larger
finish implements the tie-break.
:::
:::

:::exercise [medium] Which targets are affected?
In a monorepo, `deps` maps each target to the targets and files it depends on directly (files are
names ending in `.py`). Write `affected(deps, changed_files)` returning the sorted list of
targets that depend, directly or transitively, on any changed file, and `tests_to_run(deps,
changed_files)` returning only the affected targets whose names start with `test_`.

```python starter
def affected(deps, changed_files):
    pass

def tests_to_run(deps, changed_files):
    pass
```

```python tests
deps = {"util": ["util.py"], "core": ["core.py", "util"], "web": ["web.py", "core"],
        "report": ["report.py", "util"], "test_core": ["test_core.py", "core"],
        "test_web": ["test_web.py", "web"], "test_report": ["test_report.py", "report"],
        "docs": ["docs.py"]}
assert affected(deps, ["web.py"]) == ["test_web", "web"]
assert affected(deps, ["util.py"]) == ["core", "report", "test_core", "test_report", "test_web", "util", "web"]
assert tests_to_run(deps, ["core.py"]) == ["test_core", "test_web"]
assert tests_to_run(deps, ["README.md"]) == []
assert affected(deps, ["docs.py", "report.py"]) == ["docs", "report", "test_report"]
```

:::hint
Build the *reverse* graph: for each dependency (file or target), the list of targets that
depend on it directly. Then do a breadth-first search from the changed files along reverse
edges, collecting the targets you reach.
:::

:::solution
```python
from collections import deque

def affected(deps, changed_files):
    users = {}
    for target, ds in deps.items():
        for d in ds:
            users.setdefault(d, []).append(target)
    seen, queue = set(), deque(changed_files)
    while queue:
        for t in users.get(queue.popleft(), []):
            if t not in seen:
                seen.add(t)
                queue.append(t)
    return sorted(seen)

def tests_to_run(deps, changed_files):
    return [t for t in affected(deps, changed_files) if t.startswith("test_")]
```
Reversing the edges turns "what does X need?" into "who needs X?", and reachability in the
reverse graph is exactly the set of targets whose outputs could change. This is safe only if the
dependency declarations are complete, which is why build systems that rely on it enforce
hermetic, declared inputs. A change to `docs.py` runs no tests at all, while a change to `util.py`
runs all three test targets.
:::
:::

:::exercise [hard] A backtracking resolver
Write `resolve(index, root)` where `index[pkg][version]` is a dict of that version's dependencies,
each `{dep: (lo, hi)}` meaning `lo <= version < hi`, versions are tuples, and `root` is a dict
of top-level constraints. Return a dict `pkg -> version` choosing exactly one version of every
package needed, satisfying every constraint of every chosen version, preferring **newer** versions
(try candidates newest first, backtracking on conflict). Raise `ValueError` if no solution exists.

```python starter
def resolve(index, root):
    pass
```

```python tests
INDEX = {
    "web":  {(3, 0): {"json": ((2, 0), (3, 0))}, (2, 5): {"json": ((1, 4), (3, 0))}},
    "db":   {(1, 2): {"json": ((1, 0), (2, 0))}},
    "json": {(2, 1): {}, (1, 9): {}, (1, 4): {}},
}
assert resolve(INDEX, {"web": ((2, 0), (4, 0)), "db": ((1, 0), (2, 0))}) == \
    {"web": (2, 5), "db": (1, 2), "json": (1, 9)}
assert resolve(INDEX, {"web": ((2, 0), (4, 0))}) == {"web": (3, 0), "json": (2, 1)}
try:
    resolve(INDEX, {"web": ((3, 0), (4, 0)), "db": ((1, 0), (2, 0))}); assert False
except ValueError:
    pass
I2 = {"a": {(2,): {"b": ((2,), (3,))}, (1,): {"b": ((1,), (2,))}},
      "b": {(2,): {"c": ((9,), (10,))}, (1,): {}}, "c": {(1,): {}}}
assert resolve(I2, {"a": ((1,), (3,))}) == {"a": (1,), "b": (1,)}
```

:::hint
Write a recursive `solve(chosen, constraints)` where `constraints` maps each package to a list
of ranges collected so far. Pick any package that is constrained but not yet chosen (sorted, for
determinism). If none, return `chosen`. Otherwise, for each of its versions newest first that
satisfies *all* its ranges and whose own dependencies do not contradict an already chosen
version, recurse with that version added and its dependency ranges appended. Return the first
success; if every candidate fails, return `None` so the caller tries its next candidate.
:::

:::solution
```python
def resolve(index, root):
    def fits(v, ranges):
        return all(lo <= v < hi for lo, hi in ranges)

    def solve(chosen, constraints):
        open_pkgs = sorted(p for p in constraints if p not in chosen)
        if not open_pkgs:
            return chosen
        pkg = open_pkgs[0]
        for v in sorted(index.get(pkg, {}), reverse=True):
            if not fits(v, constraints[pkg]):
                continue
            deps = index[pkg][v]
            if any(d in chosen and not fits(chosen[d], [r]) for d, r in deps.items()):
                continue
            new_constraints = {p: list(rs) for p, rs in constraints.items()}
            for d, r in deps.items():
                new_constraints.setdefault(d, []).append(r)
            result = solve({**chosen, pkg: v}, new_constraints)
            if result is not None:
                return result
        return None                                   # every candidate failed: backtrack

    result = solve({}, {p: [r] for p, r in root.items()})
    if result is None:
        raise ValueError("no set of versions satisfies all constraints")
    return result
```
Each level of recursion commits to one package version; when a later package has no acceptable
candidate, the function returns `None` and the caller moves to its next-older candidate. That is
how the diamond resolves: `web 3.0` leads to a dead end at `json`, so the search backs up and
tries `web 2.5`. Copying the constraint lists keeps each branch independent, so undoing a choice
is automatic. In the worst case the search is exponential, which is why production resolvers add
conflict learning (PubGrub records *why* a branch failed and never repeats it) and why lockfiles
matter: resolve once, then reuse the answer.
:::
:::

:::exercise [hard] An automated canary judge
Write `judge(baseline, canary, alpha=0.01, min_requests=1000, max_ratio=None)` where `baseline`
and `canary` are dicts mapping metric names to `(errors, requests)`. For each metric in the
canary, run the one-sided two-proportion z-test of the lesson (canary worse than baseline) at
significance `alpha / m` (Bonferroni, `m` = number of metrics). Return `"wait"` if any metric has
fewer than `min_requests` canary requests; otherwise `"rollback"` if any metric is significant,
or if `max_ratio` is given and any canary rate exceeds `max_ratio` times the baseline rate;
otherwise `"promote"`. If both groups have zero errors for a metric, it is not significant.

```python starter
import math

def judge(baseline, canary, alpha=0.01, min_requests=1000, max_ratio=None):
    pass
```

```python tests
base = {"http_5xx": (120, 60000), "timeouts": (30, 60000)}
assert judge(base, {"http_5xx": (2, 500), "timeouts": (0, 500)}) == "wait"
assert judge(base, {"http_5xx": (25, 6000), "timeouts": (3, 6000)}) == "rollback"
assert judge(base, {"http_5xx": (21, 6000), "timeouts": (3, 6000)}) == "promote", "p = 0.008 is not below 0.01 / 2"
assert judge(base, {"http_5xx": (13, 6000), "timeouts": (3, 6000)}, max_ratio=1.2) == "promote"
assert judge(base, {"http_5xx": (16, 6000), "timeouts": (3, 6000)}, max_ratio=1.2) == "rollback"
assert judge({"e": (0, 5000)}, {"e": (0, 5000)}) == "promote"
# Bonferroni: 127 vs 100 errors gives p = 0.036, significant at 0.05 alone but not at 0.05 / 2
b = {"a": (100, 50000), "b": (100, 50000)}
c = {"a": (127, 50000), "b": (100, 50000)}
assert judge(b, {"a": c["a"]}, alpha=0.05) == "rollback"
assert judge(b, c, alpha=0.05) == "promote"
```

:::hint
Compute the pooled standard error as in the worked example and the one-sided p-value
`0.5 * math.erfc(z / math.sqrt(2))`. Check every metric for `"wait"` first, before any
`"rollback"`, so the result does not depend on the order of the dict. Guard the zero-error case,
where the standard error is 0.
:::

:::solution
```python
import math

def judge(baseline, canary, alpha=0.01, min_requests=1000, max_ratio=None):
    if any(n < min_requests for _, n in canary.values()):
        return "wait"
    level = alpha / len(canary)
    for metric, (x_c, n_c) in canary.items():
        x_b, n_b = baseline[metric]
        p_b, p_c = x_b / n_b, x_c / n_c
        if max_ratio is not None and p_c > max_ratio * p_b:
            return "rollback"
        pooled = (x_b + x_c) / (n_b + n_c)
        if pooled in (0, 1):
            continue                                   # no variation: nothing to test
        se = math.sqrt(pooled * (1 - pooled) * (1 / n_b + 1 / n_c))
        z = (p_c - p_b) / se
        if 0.5 * math.erfc(z / math.sqrt(2)) < level:
            return "rollback"
    return "promote"
```
The three outcomes encode the lessons of the worked example: too little data means "keep
watching", not "fine". The Bonferroni correction keeps the chance of a false rollback near
`alpha` however many metrics you watch. The optional ratio threshold adds a *practical*
criterion next to the statistical one: with enough traffic, even a tiny, harmless difference
becomes statistically significant, and with little traffic, a large one may not; production
canary systems combine both kinds of check.
:::
:::

:::summary
- **Continuous integration** merges small changes to the mainline at least daily, each verified
  by a fast automated build; a red build is fixed or reverted at once. **Continuous delivery**
  keeps every passing change releasable; **continuous deployment** releases it automatically.
- Small, frequent changes improve both speed and stability (the **DORA metrics**: deployment
  frequency, lead time, change failure rate, time to restore).
- **Build systems** execute a DAG of targets; content-hash keys over sources, dependency keys and
  commands give safe incremental builds and shared caches, if actions are hermetic. The reverse
  graph selects **affected tests**.
- A **pipeline** is a DAG of jobs; its duration is its **critical path**, the only place where
  speed-ups pay.
- **Version resolution** must pick one version per package satisfying all constraints; diamonds
  need **backtracking**, and **lockfiles** make the result reproducible.
- Release safely: build once and promote, choose a **deployment strategy**, change schemas by
  **expand and contract**, and decouple deploy from release with **sticky feature flags**.
- Judge **canaries** with statistics (two-proportion z-test), enough traffic, a fair baseline and
  corrections for many metrics; never by eye or by peeking.
:::
