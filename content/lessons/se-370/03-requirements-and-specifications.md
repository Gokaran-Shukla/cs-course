---
title: "Requirements and specifications"
minutes: 90
objectives:
  - "Distinguish functional and non-functional requirements and write them so that they can be tested"
  - "Express requirements as user stories with Given/When/Then acceptance criteria, and turn those into executable tests"
  - "Specify behaviour precisely with contracts, decision tables and state machines, and check those specifications mechanically"
  - "Trace requirements to tests and manage change and priorities"
---

In 1999 a spacecraft reached Mars after a ten-month journey and was lost as it entered orbit.
The investigation found that one team's ground software reported thruster impulse in
pound-force seconds, while the navigation software that used those numbers expected
newton-seconds, a factor of about 4.45. Both programs did what their authors intended. The
failure was in the **specification** of the interface between them: what each number meant
was never written down precisely enough for anyone, or any tool, to notice the mismatch.
Most large software failures look like this. The code is not wrong for what someone thought
was needed; what was needed was never stated clearly. This lesson is about stating it: finding
out what a system must do, writing it so that it can be checked, and checking it.

## Requirements and where they come from

A **requirement** is a statement of something the system must do or a property it must have,
from the point of view of the people who need it. Those people are the **stakeholders**: users,
customers, operators, support staff, regulators, the team that will maintain it. Different
stakeholders want different, sometimes conflicting things; part of the job is to surface those
conflicts early.

Requirements come in two broad kinds:

* **Functional requirements** say what the system does: "A customer can cancel an order until
  it ships." "The report lists every invoice overdue by more than 30 days."
* **Non-functional requirements**, or **quality attributes** (lesson 2), say how well it does
  it: performance, availability, security, usability, accessibility, maintainability, legal
  constraints such as data protection.

Finding them out is called **elicitation**, and it is harder than it sounds, because people
describe solutions ("add an export button") rather than problems ("I re-type these figures into
my monthly report"), and they leave out what seems obvious to them. Common techniques:

| Technique | Good for |
|---|---|
| interviews | goals, pain points, vocabulary of the domain |
| observing people at work | the steps nobody mentions because they are routine |
| prototypes and sketches | discovering what people actually want once they see something |
| examples and scenarios | turning vague wishes into concrete cases (the basis of acceptance tests) |
| reading existing documents, data and systems | rules, edge cases and the real data formats |

The cost of a misunderstood requirement grows the later it is found: fixing a sentence in a
discussion costs minutes; fixing the deployed system costs a release, data migration and lost
trust. Exact ratios quoted in textbooks vary widely and the old studies behind them are
disputed, but the direction is not in doubt. That is why modern practice keeps the loop between
"what we think is needed" and "what we built" as short as possible: small releases, early
demonstrations, and requirements written as examples that can be run.

## User stories and acceptance criteria

Teams that work iteratively usually record functional requirements as **user stories**: short
descriptions of a capability from a user's point of view, in the template

> As a *role*, I want *capability*, so that *benefit*.

"As a warehouse manager, I want to see orders that have been paid but not shipped for more than
48 hours, so that I can chase them before customers complain." The "so that" clause matters
most: it records the *problem*, which lets the team find a better solution than the one first
imagined.

Bill Wake's **INVEST** checklist says a good story is Independent, Negotiable, Valuable,
Estimable, Small and Testable. A story is a placeholder for a conversation, not a full
specification; the conversation produces **acceptance criteria**, the concrete conditions under
which the story is done.

A widely used format for acceptance criteria comes from **behaviour-driven development**
(Dan North): each criterion is a scenario written as **Given** (the starting situation),
**When** (the action), **Then** (the observable outcome). Tools such as Cucumber and behave
turn such scenarios, written in plain language, into executable tests by matching each line to
a small piece of code. Here is the mechanism in miniature:

```python run
import re

SCENARIO = """
Given an order paid 50 hours ago and not shipped
And an order paid 10 hours ago and not shipped
And an order paid 70 hours ago and shipped
When the manager opens the late-orders report
Then the report lists 1 order
And the oldest listed order is 50 hours old
"""

STEPS = []
def step(pattern):
    def deco(f):
        STEPS.append((re.compile(pattern + "$"), f))
        return f
    return deco

@step(r"an order paid (\d+) hours ago and (not )?shipped")
def given_order(ctx, hours, not_):
    ctx.setdefault("orders", []).append({"age": int(hours), "shipped": not_ is None})

@step(r"the manager opens the late-orders report")
def open_report(ctx):
    ctx["report"] = [o for o in ctx["orders"] if not o["shipped"] and o["age"] > 48]

@step(r"the report lists (\d+) orders?")
def check_count(ctx, n):
    assert len(ctx["report"]) == int(n), f"expected {n}, got {len(ctx['report'])}"

@step(r"the oldest listed order is (\d+) hours old")
def check_oldest(ctx, h):
    assert max(o["age"] for o in ctx["report"]) == int(h)

def run(scenario):
    ctx = {}
    for line in scenario.strip().splitlines():
        text = re.sub(r"^(Given|When|Then|And)\s+", "", line.strip())
        for pattern, f in STEPS:
            m = pattern.match(text)
            if m:
                f(ctx, *m.groups())
                print("  ok  ", line.strip())
                break
        else:
            raise LookupError(f"no step matches: {line.strip()!r}")
    print("scenario passed")

run(SCENARIO)
```

The value is not the tooling but the discipline: a criterion written as a concrete example
cannot be vague, and when it is executable it becomes a regression test that keeps the
requirement true as the code changes.

## Writing requirements you can test

A requirement you cannot test is a wish. Compare:

| Untestable | Testable |
|---|---|
| The search must be fast. | For the standard catalogue of 1 million items, 99% of searches return within 300 ms, measured at the server, at 200 searches per second. |
| The system should be highly available. | The checkout API succeeds for at least 99.9% of valid requests in each rolling 30-day window. |
| The interface must be user-friendly. | A first-time user completes a purchase without help in under 3 minutes in at least 8 of 10 moderated sessions. |
| Passwords must be secure. | Passwords are stored only as salted hashes with a memory-hard function; a password of fewer than 12 characters is rejected. |

The testable versions share a pattern: a **measurable quantity**, a **threshold**, the
**conditions** under which it holds (load, data size, where it is measured), and, for
performance, a **percentile** rather than an average, because users feel the slow tail
(lesson 2's fan-out calculation; lesson 5 makes percentiles the basis of service level
objectives).

Watch for **weak words** that make a requirement unverifiable: *fast*, *efficient*,
*user-friendly*, *flexible*, *robust*, *appropriate*, *as much as possible*, *etc.*,
*should* (is it required or not?). Many teams adopt the convention of RFC 2119, a short
standards document that fixes the meaning of **MUST**, **SHOULD** and **MAY**.

Alistair Mavin's **EARS** (Easy Approach to Requirements Syntax) templates give every
requirement a recognisable shape, which makes missing cases easier to spot:

| Pattern | Template |
|---|---|
| ubiquitous | The *system* shall *response*. |
| event-driven | **When** *trigger*, the *system* shall *response*. |
| state-driven | **While** *state*, the *system* shall *response*. |
| unwanted behaviour | **If** *condition*, **then** the *system* shall *response*. |
| optional feature | **Where** *feature is included*, the *system* shall *response*. |

Once a requirement is measurable, checking it is mechanical. This helper checks a latency
requirement against measured samples using the **nearest-rank percentile** (the smallest sample
such that at least $p\%$ of samples are at or below it):

```python run
import math, random

def percentile(samples, p):
    s = sorted(samples)
    rank = math.ceil(p / 100 * len(s))        # 1-based nearest rank
    return s[max(rank, 1) - 1]

def meets(samples, p, limit_ms):
    value = percentile(samples, p)
    return value <= limit_ms, value

random.seed(42)
latencies = [random.lognormvariate(4.5, 0.6) for _ in range(10_000)]   # ms
mean = sum(latencies) / len(latencies)
print(f"mean {mean:.0f} ms (looks comfortable)")
for p in (50, 90, 99, 99.9):
    ok, v = meets(latencies, p, 300)
    print(f"p{p:<5} = {v:6.0f} ms -> {'meets' if ok else 'FAILS'} a 300 ms limit")
```

The mean is around 110 ms, yet one request in a hundred takes over 300 ms; whether the
requirement passes depends entirely on which percentile it names. That is why the testable
version must say.

## Specifications: contracts and decision tables

A **specification** describes precisely what a piece of software must do, detailed enough to
build and check against. Requirements speak the users' language; specifications speak the
builders'. You met the smallest kind in se-270, lesson 1: a function **contract**, with
**preconditions** (what the caller must guarantee), **postconditions** (what the function then
guarantees) and **invariants** (what always holds for an object). Interface specifications
between systems, such as an API schema (OpenAPI for web APIs, JSON Schema for documents,
Protocol Buffers for remote procedure calls), are contracts at a larger scale: field names,
types, units, ranges and error responses. The lost spacecraft's interface needed exactly one
more word in such a document: the unit.

Business rules with several interacting conditions are best specified as a **decision table**:
one column per condition, one row per rule, and the action in the last column. Tables make
two classic specification bugs visible: **gaps** (a combination of conditions no rule covers)
and **conflicts** (two rules that cover the same case but say different things). Because the
conditions are finite, a program can check every combination.

:::example Check a shipping-fee rule
**Problem.** The product team writes: "Orders over 200 riyals ship free. Members always ship
free. Express delivery costs 30. Otherwise standard shipping costs 15." Is this a complete and
consistent specification?

**Plan.** Identify the conditions (over 200? member? express?), write one table row per
sentence with "don't care" (`None`) where a sentence does not mention a condition, then
enumerate all $2^3 = 8$ combinations and see which rules match each one.

**Solution.**

1. Encode the four sentences as rules.
2. For each combination, collect the actions of all matching rules.
3. Report combinations with no rule (gaps) and with different actions (conflicts).

```python run
from itertools import product

CONDITIONS = ["over_200", "member", "express"]
RULES = [   # (conditions, action); None = "don't care"
    ({"over_200": True,  "member": None, "express": None},  "free"),
    ({"over_200": None,  "member": True, "express": None},  "free"),
    ({"over_200": None,  "member": None, "express": True},  "fee 30"),
    ({"over_200": False, "member": False, "express": False}, "fee 15"),
]

def matches(rule, case):
    return all(v is None or case[c] == v for c, v in rule.items())

for values in product([False, True], repeat=len(CONDITIONS)):
    case = dict(zip(CONDITIONS, values))
    actions = sorted({a for r, a in RULES if matches(r, case)})
    flag = "GAP" if not actions else ("CONFLICT" if len(actions) > 1 else "")
    label = " ".join(f"{c}={'Y' if v else 'n'}" for c, v in case.items())
    print(f"{label:38} {actions} {flag}")
```

**Check.** There are no gaps, but three combinations conflict: every express order that is over
200 riyals or placed by a member is both "free" and "fee 30". The sentences never said which
wins. That is a question for the product team, not for the programmer to guess; the answer
(say, "free shipping covers standard delivery only; express always costs 30, or 15 for
members") then becomes a table with exactly one action per row, and that table becomes the
test cases.
:::

## Specifying behaviour: state machines and model checking

Many systems are best specified as **state machines**: a set of states, the events or actions
that move between them, and the properties that must always hold. You built one for orders in
lesson 1. Properties come in two main kinds:

* **safety** properties say that something bad never happens ("two processes are never in the
  critical section together", "a refunded order is never shipped");
* **liveness** properties say that something good eventually happens ("every request is
  eventually answered").

**Model checking** explores *every* reachable state of a specification and checks the
properties in each one. When a property fails, the checker returns a **counterexample**: the
exact sequence of steps that leads to the bad state. Concurrency bugs are the classic target,
because the dangerous interleavings are rare in testing but certain to occur somewhere in
billions of executions. Leslie Lamport's specification language **TLA+** with its model checker
TLC, and Daniel Jackson's **Alloy**, are the best-known tools; engineers at several large cloud
companies have reported finding subtle design bugs with TLA+ before writing any code (Chris
Newcombe and colleagues described one such experience in a widely read 2015 article).

The core algorithm is breadth-first search over states, which you can write in a few lines.

:::example Model-check a lock
**Problem.** Two processes share a variable `locked`. Each runs: *check* (if `locked` is
false, continue; otherwise stay), *set* (`locked = True`), *critical section*, *release*
(`locked = False`). Is mutual exclusion guaranteed? Then check Peterson's algorithm, a classic
correct solution that uses two flags and a `turn` variable.

**Plan.** A state is a tuple of both program counters plus the shared variables. Write a
function that lists the successor states (either process may take its next step: that is the
**interleaving**), then search breadth-first from the start, remembering each state's parent so
that a bad state can be traced back to the start.

**Solution.**

1. Define `next_states` for the naive lock and for Peterson's algorithm.
2. Search all reachable states; stop at the first state where both are in `"crit"`.
3. Print the counterexample, or the number of states checked if none exists.

```python run
from collections import deque

def check(start, next_states, bad):
    parent, queue = {start: None}, deque([start])
    while queue:
        s = queue.popleft()
        if bad(s):
            trace = []
            while s is not None:
                trace.append(s)
                s = parent[s]
            return trace[::-1], len(parent)
        for t in next_states(s):
            if t not in parent:
                parent[t] = s
                queue.append(t)
    return None, len(parent)

# Naive lock. State: (pc0, pc1, locked)
NAIVE_NEXT = {"check": "set", "set": "crit", "crit": "release", "release": "check"}
def naive_next(s):
    pcs, locked = list(s[:2]), s[2]
    for i in (0, 1):
        pc, new_pcs, new_locked = pcs[i], pcs[:], locked
        if pc == "check" and locked:
            continue                                  # must wait
        if pc == "set":
            new_locked = True
        if pc == "release":
            new_locked = False
        new_pcs[i] = NAIVE_NEXT[pc]
        yield (new_pcs[0], new_pcs[1], new_locked)

both_crit = lambda s: s[0] == "crit" and s[1] == "crit"
trace, n = check(("check", "check", False), naive_next, both_crit)
print(f"naive lock: violation found after exploring {n} states")
for step, s in enumerate(trace):
    print(f"  {step}: P0={s[0]:8} P1={s[1]:8} locked={s[2]}")

# Peterson. State: (pc0, pc1, flag0, flag1, turn)
def peterson_next(s):
    pc, flag, turn = list(s[:2]), list(s[2:4]), s[4]
    for i in (0, 1):
        j = 1 - i
        npc, nflag, nturn = pc[:], flag[:], turn
        if pc[i] == "idle":   nflag[i], npc[i] = True, "turn"
        elif pc[i] == "turn": nturn, npc[i] = j, "wait"
        elif pc[i] == "wait":
            if flag[j] and turn == j:
                continue                              # must wait
            npc[i] = "crit"
        elif pc[i] == "crit": npc[i] = "exit"
        elif pc[i] == "exit": nflag[i], npc[i] = False, "idle"
        yield (npc[0], npc[1], nflag[0], nflag[1], nturn)

trace, n = check(("idle", "idle", False, False, 0), peterson_next, both_crit)
print(f"Peterson: {'violation!' if trace else 'mutual exclusion holds'} "
      f"in all {n} reachable states")
```

**Check.** For the naive lock the checker finds the shortest bad run: both processes *check*
while `locked` is still false, then both *set* it and both enter. Testing might run this code
millions of times without hitting that interleaving; the model checker finds it at once because
it does not sample, it enumerates. For Peterson's algorithm every reachable state is explored
and none violates the property, which, for this model, is a proof.
:::

The catch is that the model checker checks the **model**, not your code. Its value is at the
design stage: a few dozen lines of specification can reveal a protocol bug that would cost
weeks to find in production. Property-based testing (se-270, lesson 3) is the complementary
tool for checking that the code matches such a model.

## Traceability, priorities and change

In a large project, requirements number in the hundreds, and they change. Three practices keep
them under control.

**Traceability.** Each requirement has an identifier, and tests, design notes and code changes
refer to those identifiers. A **traceability matrix** links them, so you can answer: which
requirements have no test? Which tests check a requirement that no longer exists? What must
change if this requirement changes? In regulated fields (medical devices, aviation, cars)
traceability is mandatory; elsewhere a lightweight version is still valuable.

```python run
requirements = {
    "R1": "cancel an order until it ships",
    "R2": "late-orders report lists paid orders unshipped for > 48 h",
    "R3": "p99 search latency <= 300 ms at 200 req/s",
    "R4": "express shipping costs 30, or 15 for members",
}
tests = {   # test name -> requirement ids it checks (from a marker or naming convention)
    "test_cancel_before_ship": ["R1"],
    "test_cancel_after_ship_refused": ["R1"],
    "test_late_report_scenario": ["R2"],
    "test_express_member_fee": ["R4", "R5"],          # R5 was deleted last month
}
covered = {r for ids in tests.values() for r in ids}
print("untested requirements:", sorted(set(requirements) - covered))
print("tests citing unknown requirements:",
      sorted(t for t, ids in tests.items() if set(ids) - set(requirements)))
```

The output says R3 has no test (performance requirements are the ones most often left
unchecked: they need a load test, not a unit test) and that one test refers to a requirement
that was removed.

**Prioritisation.** Not every requirement fits the time available. **MoSCoW** sorts them into
**M**ust have, **S**hould have, **C**ould have and **W**on't have this time; the explicit
"won't" list is the most useful part, because it records what was deliberately left out.

**Change.** Requirements change because the world changes and because building something
teaches everyone what they really need. Iterative development accepts this: specify the next
small slice in detail, keep the rest coarse, and re-plan often. What must not change silently is
an *interface* that others depend on; those changes go through versioning and deprecation
(se-270, lesson 7, and lesson 6 of this module).

:::warning Common mistakes
1. **Writing solutions instead of problems.** "Add an export button" hides the need ("get these
   figures into my monthly report"), which may have a better solution.
2. **Weak words.** *Fast*, *robust*, *user-friendly* and *should* cannot be tested. Name the
   quantity, threshold, percentile and conditions.
3. **Averages in performance requirements.** The mean hides the tail; specify percentiles.
4. **Unstated units and formats.** Every number crossing an interface needs a unit, range and
   encoding written down; dates need a time zone.
5. **Overlapping rules with no precedence.** Decision tables reveal gaps and conflicts that
   prose hides; enumerate the combinations.
6. **Testing a concurrent design only by running it.** Rare interleavings escape tests; model
   check the protocol or use property-based tests over operation sequences.
7. **Requirements nobody tests.** Non-functional requirements are the most often untested; link
   each requirement to at least one check.
:::

:::quiz Quick check
- q: "Which requirement is testable as written?"
  options: ["The page should load quickly", "The system must be robust against bad input", "95% of page loads complete within 2 s on the reference device over a 10 Mbit/s connection", "The search must be as efficient as possible"]
  answer: C
  solution: |
    1. A testable requirement names a quantity, a threshold and the conditions of measurement.
    2. C has all three (fraction of loads, 2 s, device and network): **C**.
    3. A, B and D use weak words (*quickly*, *robust*, *as efficient as possible*) with no threshold, so no test can pass or fail them.
- q: "In a Given/When/Then scenario, what belongs in the *Then* step?"
  options: ["The setup of the starting data", "The user's action", "An observable outcome that can be checked", "The implementation of the feature"]
  answer: C
  solution: |
    1. Given sets up the situation, When performs the action, Then states the expected observable result: **C**.
    2. A is Given; B is When; D does not belong in a scenario at all, which describes behaviour, not implementation.
- q: "A decision table has two rules that both match the case 'member and express' with different actions. What is this called?"
  options: ["A gap", "A conflict", "A precondition", "A liveness property"]
  answer: B
  solution: |
    1. A gap is a case matched by *no* rule; here two rules match and disagree, which is a **conflict** (**B**).
    2. C is part of a function contract; D is a kind of property of state machines.
- q: "Which statements about model checking are true? Select all that apply."
  type: multi
  options: ["It explores every reachable state of a model, not a random sample", "A failed safety property comes with a counterexample trace", "It proves that the implementation code is correct", "It is especially useful for concurrent and distributed protocols"]
  answer: [A, B, D]
  solution: |
    1. A: exhaustive exploration is what distinguishes it from testing.
    2. B: the checker returns the sequence of steps that reaches the bad state.
    3. D: interleavings are where exhaustive search pays off most.
    4. C is false: it checks the *model*. The code can still differ from the model.
    5. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Find the weak words
Write `weak_words(requirement)` that returns the sorted list of distinct weak words or phrases
from `WEAK` that appear in the requirement, ignoring case and matching whole words only (so
"fastest" does not match "fast", but "Fast," does).

```python starter
import re

WEAK = ["fast", "quickly", "user-friendly", "robust", "efficient", "flexible",
        "as much as possible", "appropriate", "etc", "should"]

def weak_words(requirement):
    pass
```

```python tests
assert weak_words("The search must be fast.") == ["fast"]
assert weak_words("Fast, robust and user-friendly, etc.") == ["etc", "fast", "robust", "user-friendly"]
assert weak_words("This is the fastest path") == []
assert weak_words("99% of searches return within 300 ms") == []
assert weak_words("It SHOULD use memory as much as possible") == ["as much as possible", "should"]
```

:::solution
```python
import re

WEAK = ["fast", "quickly", "user-friendly", "robust", "efficient", "flexible",
        "as much as possible", "appropriate", "etc", "should"]

def weak_words(requirement):
    text = requirement.lower()
    found = []
    for w in WEAK:
        if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", text):
            found.append(w)
    return sorted(found)
```
`re.escape` makes the phrase literal (the hyphen in *user-friendly*), and the look-around
assertions require that the phrase is not preceded or followed by a word character or hyphen,
which is a "whole word" test that also works for multi-word phrases. A checker like this, run
over a requirements document, is a cheap first review; it cannot tell whether a requirement is
*right*, only whether it can be tested.
:::
:::

:::exercise [easy] A percentile requirement
Write `percentile(samples, p)` using the nearest-rank method (sort; take the element at
1-based rank $\lceil p/100 \cdot n \rceil$, at least 1) and `meets(samples, p, limit)`
returning `True` when that percentile is at most `limit`. An empty sample list raises
`ValueError`.

```python starter
import math

def percentile(samples, p):
    pass

def meets(samples, p, limit):
    pass
```

```python tests
data = list(range(1, 101))                     # 1..100
assert percentile(data, 50) == 50
assert percentile(data, 99) == 99
assert percentile(data, 100) == 100
assert percentile([7], 99.9) == 7
assert percentile([3, 1, 2], 0) == 1, "rank is at least 1"
assert meets(data, 90, 90) and not meets(data, 95, 90)
try:
    percentile([], 50); assert False
except ValueError:
    pass
```

:::solution
```python
import math

def percentile(samples, p):
    if not samples:
        raise ValueError("no samples")
    s = sorted(samples)
    rank = max(1, math.ceil(p / 100 * len(s)))
    return s[rank - 1]

def meets(samples, p, limit):
    return percentile(samples, p) <= limit
```
Nearest-rank always returns an actual measured value, which makes it easy to explain ("99% of
requests took at most this long"). Other definitions interpolate between samples (numpy's
default does), and on small samples they give different answers, so a requirement or service
level objective should state the method, or at least use enough samples that the difference
does not matter.
:::
:::

:::exercise [medium] Gaps and conflicts
Write `check_table(conditions, rules)` where `conditions` is a list of condition names and
`rules` a list of `(dict, action)` pairs, the dict mapping some conditions to `True`/`False`
(missing or `None` means "don't care"). Return a pair `(gaps, conflicts)`: `gaps` is the list of
cases (each a tuple of booleans in the order of `conditions`) matched by no rule; `conflicts` is
the list of cases matched by rules with two or more *different* actions. Cases are listed in the
order of `itertools.product([False, True], repeat=n)`.

```python starter
from itertools import product

def check_table(conditions, rules):
    pass
```

```python tests
conds = ["over_200", "member", "express"]
rules = [({"over_200": True}, "free"), ({"member": True}, "free"),
         ({"express": True}, "fee 30"),
         ({"over_200": False, "member": False, "express": False}, "fee 15")]
gaps, conflicts = check_table(conds, rules)
assert gaps == []
assert conflicts == [(False, True, True), (True, False, True), (True, True, True)]
gaps, conflicts = check_table(["a", "b"], [({"a": True, "b": True}, "x"), ({"a": False}, "y")])
assert gaps == [(True, False)] and conflicts == []
g, c = check_table(["a"], [({"a": None}, "x"), ({}, "x")])
assert g == [] and c == [], "two rules with the same action are not a conflict"
```

:::hint
For each case from `product`, build a dict `{name: value}`. A rule matches when every
condition it sets to `True` or `False` has that value in the case. Collect the *set* of
actions of matching rules: an empty set is a gap; a set of size 2 or more is a conflict.
:::

:::solution
```python
from itertools import product

def check_table(conditions, rules):
    gaps, conflicts = [], []
    for values in product([False, True], repeat=len(conditions)):
        case = dict(zip(conditions, values))
        actions = {action for rule, action in rules
                   if all(v is None or case[c] == v for c, v in rule.items())}
        if not actions:
            gaps.append(values)
        elif len(actions) > 1:
            conflicts.append(values)
    return gaps, conflicts
```
With $n$ yes/no conditions there are $2^n$ cases, so exhaustive checking is trivial up to 20 or
so conditions, far more than a human can keep consistent in prose. Real rule engines and
decision-model standards (such as DMN) add **hit policies** that say what to do when rules
overlap ("first match wins", "unique"), but an explicit policy is a specification decision; the
checker's job is to force that decision to be made.
:::
:::

:::exercise [medium] Traceability with results
Write `trace_report(requirements, tests, results)`. `requirements` is a set of ids, `tests` maps
test names to lists of requirement ids, and `results` maps test names to `True` (passed) or
`False` (failed). Return a dict with four sorted lists: `"untested"` (requirements no test
cites), `"failing"` (requirements cited by at least one failing test), `"verified"`
(requirements cited by at least one test, all of whose citing tests passed), and `"orphans"`
(tests citing at least one id not in `requirements`). A test missing from `results` counts as
failed (it did not run).

```python starter
def trace_report(requirements, tests, results):
    pass
```

```python tests
reqs = {"R1", "R2", "R3", "R4"}
tests = {"t1": ["R1"], "t2": ["R1", "R2"], "t3": ["R2"], "t4": ["R4", "R9"]}
results = {"t1": True, "t2": True, "t3": False, "t4": True}
r = trace_report(reqs, tests, results)
assert r["untested"] == ["R3"]
assert r["failing"] == ["R2"]
assert r["verified"] == ["R1", "R4"]
assert r["orphans"] == ["t4"]
r = trace_report({"R1"}, {"t1": ["R1"]}, {})
assert r["failing"] == ["R1"] and r["verified"] == [], "a test that did not run is not evidence"
```

:::solution
```python
def trace_report(requirements, tests, results):
    cited = {}
    for t, ids in tests.items():
        for r in ids:
            cited.setdefault(r, []).append(t)
    untested = sorted(requirements - set(cited))
    failing, verified = [], []
    for r in sorted(requirements & set(cited)):
        if all(results.get(t, False) for t in cited[r]):
            verified.append(r)
        else:
            failing.append(r)
    orphans = sorted(t for t, ids in tests.items() if set(ids) - requirements)
    return {"untested": untested, "failing": failing,
            "verified": verified, "orphans": orphans}
```
Inverting the mapping (requirement to tests) is the heart of a traceability matrix. Treating a
missing result as a failure is the safe default: a requirement is "verified" only by evidence,
and a skipped or crashed test is no evidence. Note that `t4` still verifies R4 even though it
also cites the unknown R9; the orphan report flags the stale reference separately.
:::
:::

:::exercise [hard] A general model checker
Write `find_violation(start, successors, invariant)` that explores all states reachable from
`start` (states are hashable; `successors(s)` returns an iterable of next states) breadth-first
and returns the **shortest** list of states from `start` to the first state where
`invariant(state)` is false, or `None` if the invariant holds everywhere. Use it to check the
puzzle below: with a 3-litre and a 5-litre jug (fill, empty, or pour one into the other until
it is empty or the other is full), can you measure exactly 4 litres? Express "the 5-litre jug
never holds 4" as the invariant.

```python starter
from collections import deque

def find_violation(start, successors, invariant):
    pass

def jugs(state):
    a, b = state        # litres in the 3 L and 5 L jugs
    pass                # return the list of next states
```

```python tests
trace = find_violation((0, 0), jugs, lambda s: s[1] != 4)
assert trace is not None and trace[0] == (0, 0) and trace[-1][1] == 4
assert len(trace) == 7, f"the shortest solution takes 6 moves, got {len(trace) - 1}"
for s, t in zip(trace, trace[1:]):
    assert t in list(jugs(s)), f"{t} is not a legal move from {s}"
assert find_violation((0, 0), jugs, lambda s: s[0] + s[1] <= 8) is None
assert find_violation(5, lambda n: [n], lambda n: n != 5) == [5], "the start itself can violate"
count = lambda n: [n + 1] if n < 1000 else []
assert find_violation(0, count, lambda n: n < 1000)[-1] == 1000
```

:::hint
Keep a `parent` dict from each discovered state to the state it was reached from (`None` for
the start). Check the invariant when you take a state off the queue; when it fails, follow the
parents back and reverse. For pouring A into B, the amount moved is `min(a, 5 - b)`.
:::

:::solution
```python
from collections import deque

def find_violation(start, successors, invariant):
    parent = {start: None}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        if not invariant(s):
            trace = []
            while s is not None:
                trace.append(s)
                s = parent[s]
            return trace[::-1]
        for t in successors(s):
            if t not in parent:
                parent[t] = s
                queue.append(t)
    return None

def jugs(state):
    a, b = state
    pour_ab = min(a, 5 - b)
    pour_ba = min(b, 3 - a)
    return [(3, b), (a, 5), (0, b), (a, 0),
            (a - pour_ab, b + pour_ab), (a + pour_ba, b - pour_ba)]
```
Breadth-first search visits states in order of distance from the start, so the first violation
found has a shortest trace, which is why model checkers report short, readable counterexamples.
The `parent` dict doubles as the "visited" set, so each state is expanded once and the search
ends even though the jug graph has cycles. Here the "bug" is the puzzle's solution: fill the
5 L jug, pour into the 3 L, empty it, pour again, refill and top up, leaving 4 L. The same
function finds the naive lock's race if you pass it that lesson's `naive_next`.
:::
:::

:::exercise [hard] A schema validator
Write `validate(data, schema)` returning a list of error strings (empty if valid). A schema is a
dict with `"type"` one of `"object"`, `"array"`, `"int"`, `"str"`, `"bool"`. Objects may have
`"properties"` (name to schema) and `"required"` (list of names); unknown properties are errors.
Arrays have `"items"` (a schema for every element) and optional `"min_items"`. Ints may have
`"minimum"`; strings may have `"enum"`. Each error is `"<path>: <message>"`, where the path
starts at `$` and uses `.name` and `[i]`, for example `$.lines[1].qty: below minimum 1`.
Booleans are not ints here (`True` fails `"int"`). Return errors in the order found by a
depth-first walk, properties in schema order, then unknown properties.

```python starter
def validate(data, schema, path="$"):
    pass
```

```python tests
ORDER = {"type": "object", "required": ["id", "lines"],
         "properties": {"id": {"type": "int", "minimum": 1},
                        "currency": {"type": "str", "enum": ["SAR", "EUR"]},
                        "lines": {"type": "array", "min_items": 1,
                                  "items": {"type": "object", "required": ["sku", "qty"],
                                            "properties": {"sku": {"type": "str"},
                                                           "qty": {"type": "int", "minimum": 1}}}}}}
good = {"id": 7, "currency": "SAR", "lines": [{"sku": "A1", "qty": 2}]}
assert validate(good, ORDER) == []
bad = {"id": 0, "currency": "USD", "lines": [{"sku": "A1", "qty": 2}, {"sku": 5, "qty": 0}], "note": "x"}
assert validate(bad, ORDER) == [
    "$.id: below minimum 1",
    "$.currency: 'USD' not in ['SAR', 'EUR']",
    "$.lines[1].sku: expected str",
    "$.lines[1].qty: below minimum 1",
    "$.note: unknown property",
], validate(bad, ORDER)
assert validate({"lines": []}, ORDER) == ["$.id: missing required property", "$.lines: fewer than 1 items"]
assert validate(True, {"type": "int"}) == ["$: expected int"]
assert validate([1, "2"], {"type": "array", "items": {"type": "int"}}) == ["$[1]: expected int"]
```

:::hint
Check the type first and return immediately if it is wrong (there is no point checking
properties of a non-object). Write the type test as a small function so that `bool` is rejected
for `"int"` (`isinstance(True, int)` is `True` in Python). Recurse with the extended path, and
extend the error list with what the recursive call returns.
:::

:::solution
```python
def _is(value, kind):
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, {"object": dict, "array": list, "str": str, "bool": bool}[kind])

def validate(data, schema, path="$"):
    kind = schema["type"]
    if not _is(data, kind):
        return [f"{path}: expected {kind}"]
    errors = []
    if kind == "object":
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in data:
                errors.append(f"{path}.{name}: missing required property")
        for name, sub in props.items():
            if name in data:
                errors += validate(data[name], sub, f"{path}.{name}")
        for name in data:
            if name not in props:
                errors.append(f"{path}.{name}: unknown property")
    elif kind == "array":
        if len(data) < schema.get("min_items", 0):
            errors.append(f"{path}: fewer than {schema['min_items']} items")
        for i, item in enumerate(data):
            errors += validate(item, schema["items"], f"{path}[{i}]")
    elif kind == "int":
        if "minimum" in schema and data < schema["minimum"]:
            errors.append(f"{path}: below minimum {schema['minimum']}")
    elif kind == "str":
        if "enum" in schema and data not in schema["enum"]:
            errors.append(f"{path}: {data!r} not in {schema['enum']}")
    return errors
```
This is a miniature of JSON Schema: the schema is a specification written as data, so one
validator enforces it at every boundary, and the same document can generate documentation and
client code. Reporting *all* errors with precise paths, rather than stopping at the first, is
what makes such validators useful to the people sending the data. The `bool` special case is a
reminder that a specification must survive the quirks of each language that implements it.
:::
:::

:::summary
- **Requirements** state what stakeholders need: **functional** (what the system does) and
  **non-functional** (quality attributes). Elicit them with interviews, observation, prototypes
  and concrete examples; problems, not solutions.
- **User stories** ("As a ..., I want ..., so that ...") are placeholders for conversations; their
  **acceptance criteria**, written as **Given/When/Then** scenarios, can be executed as tests.
- A **testable** requirement names a measurable quantity, a threshold, the conditions and, for
  performance, a percentile. Avoid weak words; EARS templates give requirements a checkable shape.
- **Specifications** make requirements precise: function **contracts**, interface **schemas**
  (with units), and **decision tables**, which can be checked exhaustively for gaps and conflicts.
- **State machines** specify behaviour; **model checking** explores every reachable state and
  returns a shortest **counterexample** when a safety property fails (TLA+, Alloy).
- **Traceability** links requirements to tests; **MoSCoW** makes priorities and omissions
  explicit; iterate on requirements, but change shared interfaces only deliberately.
:::
