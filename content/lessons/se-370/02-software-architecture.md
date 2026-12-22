---
title: "Software architecture"
minutes: 90
objectives:
  - "Explain what software architecture is, in terms of quality attributes, trade-offs and decisions that are expensive to change"
  - "Structure a system in layers or as ports and adapters, and check the dependency rules automatically"
  - "Compare monoliths, modular monoliths and microservices, including the costs of distribution: availability, latency tails and partial failure"
  - "Choose between synchronous calls and asynchronous messages, and make message consumers idempotent"
---

A start-up of six engineers read that successful companies use microservices, so they built
forty of them. A year later, every feature touches five services owned by the same three
people, a page load makes thirty network calls, and nobody can run the whole system on a
laptop. Across town, a company of four hundred engineers ships one enormous application; each
release waits for every team, and a bug in the reporting code takes down checkout. Both teams
made architecture decisions, and both are now paying for them. This lesson is about making
those decisions on purpose: what architecture is, the main styles, what each costs, and how
to check that the code still follows the design you chose.

## What architecture is

There are many definitions. A practical one: the **software architecture** of a system is the
set of decisions about its structure that are **expensive to change later**: how it is split
into parts, how those parts communicate, where data lives, and what each part may depend on.
Choosing a variable name is design; choosing to split the system into services that talk over
a network is architecture.

Architecture exists to deliver **quality attributes** (also called non-functional
requirements; lesson 3): properties of the system as a whole rather than features.

| Quality attribute | Question it asks |
|---|---|
| performance | how fast, how much load? |
| availability | what fraction of the time does it work? |
| scalability | what happens with 10 times the users or data? |
| modifiability | how costly is a typical change? |
| deployability | how often and how safely can we release? |
| testability | how easily can we show it works? |
| security | who can do what, and what happens under attack? |

These attributes pull against each other. Caching improves performance and hurts
consistency; splitting into services improves independent deployability and hurts latency and
debuggability. There is no best architecture, only a set of **trade-offs** that fits a given
set of priorities. Len Bass, Paul Clements and Rick Kazman's *Software Architecture in
Practice* builds its whole method on that idea, and Mark Richards and Neal Ford's *Fundamentals
of Software Architecture* calls it the first law of the field: everything is a trade-off.

Because the decisions are expensive and the reasons fade, record them. The **architecture
decision record** (ADR) from se-270, lesson 7 is the standard tool: context, decision,
consequences, one short file per decision.

## Layers, and ports and adapters

The oldest architectural style is **layering**: arrange the code in layers, each using only
the layers below it. A typical business application has a presentation layer (web pages,
command line), an application layer (use cases), a domain layer (business rules) and an
infrastructure layer (database, e-mail, files). Layering limits the blast radius of change:
replacing the web framework should not touch the business rules.

Plain layering has one weakness: the domain sits *above* the database layer and so depends on
it. **Hexagonal architecture**, also called **ports and adapters** (Alistair Cockburn, met in
se-270, lesson 6) fixes this with dependency inversion. The domain is the centre. It defines
**ports**: interfaces for what it needs from the outside world (store an order, send a
message) and for what it offers. **Adapters** around the edge implement those ports for real
technologies: an SQL adapter, an e-mail adapter, a web adapter, and an in-memory adapter for
tests. All dependencies point **inwards**.

```text
        web adapter      CLI adapter              (driving side: call the app)
              \             /
            +-----------------+
            |  application    |   ports: OrderRepository, Notifier
            |    + domain     |   (interfaces owned by the centre)
            +-----------------+
              /             \
       SQL adapter       e-mail adapter           (driven side: called by the app)
```

```python run
from typing import Protocol
from dataclasses import dataclass, field

# ---- domain and application: no imports of databases, web or mail ----
@dataclass
class Order:
    id: int
    lines: dict = field(default_factory=dict)      # item -> quantity
    def add(self, item, qty):
        if qty <= 0:
            raise ValueError("quantity must be positive")
        self.lines[item] = self.lines.get(item, 0) + qty

class OrderRepository(Protocol):                    # a port
    def get(self, order_id: int) -> Order: ...
    def save(self, order: Order) -> None: ...

class Notifier(Protocol):                           # another port
    def notify(self, text: str) -> None: ...

def add_to_order(repo: OrderRepository, notifier: Notifier, order_id, item, qty):
    """A use case: it orchestrates the domain through ports only."""
    order = repo.get(order_id)
    order.add(item, qty)
    repo.save(order)
    notifier.notify(f"order {order_id}: {qty} x {item}")
    return order

# ---- adapters: one per technology; these are the in-memory ones for tests ----
class MemoryRepo:
    def __init__(self): self.data = {1: Order(1)}
    def get(self, order_id): return self.data[order_id]
    def save(self, order): self.data[order.id] = order

class ListNotifier:
    def __init__(self): self.sent = []
    def notify(self, text): self.sent.append(text)

repo, notes = MemoryRepo(), ListNotifier()
add_to_order(repo, notes, 1, "lamp", 2)
add_to_order(repo, notes, 1, "lamp", 1)
print(repo.get(1).lines, notes.sent)
```

The use case runs in microseconds with no database, so most tests can be fast unit tests
(se-270, lesson 2), and a few integration tests check each real adapter against its port.

### Checking the rules automatically

An architecture that exists only in a diagram decays: one convenient import at a time, the
domain starts to depend on the web framework. The defence is to **check the dependency rules
in CI** (lesson 4), with tools such as import-linter for Python or ArchUnit for Java. The core
of such a tool is small: build the graph of which module imports which, then test rules
against it.

```python run
import ast

SOURCES = {   # module name -> source code (a miniature codebase)
    "app.web":        "import app.usecases\nimport app.domain",
    "app.usecases":   "import app.domain\nimport app.ports",
    "app.domain":     "import app.db  # a 'quick fix' someone merged",
    "app.ports":      "import app.domain",
    "app.db":         "import app.ports\nimport app.domain",
}
LAYER = {"app.web": 3, "app.usecases": 2, "app.ports": 1, "app.domain": 0, "app.db": 3}
# rule: a module may import only modules in the same or a lower layer (db is an outer adapter)

def imports_of(source):
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names

graph = {m: sorted(imports_of(src) & SOURCES.keys()) for m, src in SOURCES.items()}
for m, deps in graph.items():
    print(f"{m:13} -> {deps}")
violations = [(a, b) for a, deps in graph.items() for b in deps if LAYER[b] > LAYER[a]]
print("violations:", violations)
```

The check finds the domain importing the database adapter, the classic leak that turns a
hexagon back into a tangle. The same graph also exposes **cycles**, which the first worked
example removes.

Robert Martin proposed a simple number for how risky a module is to depend on. For a module
with **efferent coupling** $C_e$ (modules it depends on) and **afferent coupling** $C_a$
(modules that depend on it), its **instability** is

$$ I = \frac{C_e}{C_a + C_e}. $$

A module with $I = 0$ has many dependants and depends on nothing: it is hard to change and
should therefore be stable and abstract (like the domain and its ports). A module with $I = 1$
depends on others and nothing depends on it: easy to change (like a web adapter). His **stable
dependencies principle** says dependencies should point towards lower instability.

:::example Break a dependency cycle
**Problem.** In the miniature codebase above, `app.domain` imports `app.db`, and `app.db`
imports `app.domain`. Find every cycle in the graph and remove it without losing the feature:
the domain wanted to save audit records through the database.

**Plan.** Find cycles with depth-first search: a cycle exists exactly when the search meets a
module that is still on the current path. Then apply dependency inversion: the domain should
depend on a port it owns (`AuditLog`, placed in `app.ports`), which `app.db` implements.

**Solution.**

1. Run a depth-first search that colours each module white (not visited), grey (on the current
   path) or black (finished).
2. Reaching a grey module closes a cycle; record the path from it.
3. Move the dependency: `app.domain` now uses a port; `app.db` implements it; recompute.

```python run
def find_cycles(graph):
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {m: WHITE for m in graph}
    path, cycles = [], []
    def visit(m):
        colour[m] = GREY
        path.append(m)
        for d in graph.get(m, []):
            if colour.get(d, WHITE) == GREY:
                cycles.append(path[path.index(d):] + [d])
            elif colour.get(d, WHITE) == WHITE:
                visit(d)
        path.pop()
        colour[m] = BLACK
    for m in sorted(graph):
        if colour[m] == WHITE:
            visit(m)
    return cycles

before = {"app.web": ["app.domain", "app.usecases"], "app.usecases": ["app.domain", "app.ports"],
          "app.domain": ["app.db"], "app.ports": ["app.domain"], "app.db": ["app.domain", "app.ports"]}
print("before:", find_cycles(before))

after = dict(before)
after["app.domain"] = []            # the domain now calls an AuditLog port passed in by the use case
after["app.ports"] = []             # ports are pure interfaces: they import nothing
print("after: ", find_cycles(after))
```

**Check.** Before the change, the search reports the cycle `app.db -> app.domain -> app.db`.
It reports one cycle per "back edge" it meets, not every cycle: the longer loop
`app.db -> app.ports -> app.domain -> app.db` uses the same back edge, so fixing that edge
fixes both. After the change there are none: every arrow now points towards the domain, and
`app.db` depends on the ports it implements, not the other way round.
:::

## Monoliths and microservices

The biggest architectural choice in many systems is how many separately deployed units to
have.

* A **monolith** is one deployable unit: one codebase, one process (perhaps replicated), one
  database. Calls between parts are function calls.
* A **modular monolith** is still one deployable unit, but with strictly enforced internal
  modules, each owning its data and talking to the others only through published interfaces.
  The boundary checks above are how it stays modular.
* **Microservices** split the system into many small services, each deployed independently,
  each owning its own data, talking over the network (HTTP APIs, remote procedure calls or
  messages). Sam Newman's *Building Microservices* is the standard reference.

| | monolith / modular monolith | microservices |
|---|---|---|
| call between parts | function call (nanoseconds, cannot be "down") | network call (milliseconds, can fail) |
| deployment | all together | each service independently |
| data | one database, transactions across modules | one database per service, no cross-service transactions |
| scaling | the whole application | each service separately |
| team autonomy | coordination on each release | teams release on their own schedule |
| debugging | one stack trace | distributed tracing (lesson 5) needed |
| operational cost | low | high: many deployments, dashboards, on-call rotas |

Microservices mainly solve an *organisational* problem: letting many teams change and
release their parts independently. This is connected to **Conway's law** (Melvin Conway,
1968): organisations design systems whose structure copies their own communication
structure. Teams that do not talk build parts that do not fit; a single team that owns five
services has built a monolith with network calls in the middle. Some organisations now apply
the law deliberately (the "inverse Conway manoeuvre"): shape the teams to match the
architecture they want.

### The costs of distribution

Every network call adds latency and a new way to fail, and those costs **multiply**. If a
request must pass through a chain of services, it succeeds only if all of them do. If service
$i$ is available a fraction $a_i$ of the time and failures are independent, the chain's
availability is the product $\prod_i a_i$. Redundancy works the other way: $k$ independent
replicas, any one of which can serve, fail together only with probability $\prod_i (1-a_i)$.

```python run
import math

def chain(avails):
    return math.prod(avails)

def redundant(avails):
    return 1 - math.prod(1 - a for a in avails)

for n in [1, 3, 5, 10, 20]:
    a = chain([0.999] * n)
    print(f"{n:2} services in series at 99.9%: {a:.4%}  "
          f"(down {(1 - a) * 365 * 24:5.1f} hours a year)")
print(f"two replicas at 99%: {redundant([0.99, 0.99]):.4%}")
```

Latency is worse than it looks because of **tail latency**: the slowest few per cent of
responses. Jeffrey Dean and Luiz André Barroso's paper *The Tail at Scale* (2013) gives the key
calculation. Suppose a request fans out to $n$ servers in parallel and must wait for all of
them, and each server is slow (say, over one second) with probability $p$. Then

$$ P(\text{request slow}) = 1 - (1-p)^n. $$

With $p = 1\%$ and $n = 100$, that is $1 - 0.99^{100} \approx 63\%$: a problem that affects one
server response in a hundred affects most user requests. The simulation below confirms it, and
tries one of the paper's remedies, the **hedged request**: if a server has not answered by its
95th-percentile time, send the same request to a second replica and use whichever answers
first.

```python run
import numpy as np

rng = np.random.default_rng(7)
def server_latency(size):
    """Mostly about 10 ms, but 1% of responses take about 1 second."""
    base = rng.exponential(10, size)
    slow = rng.random(size) < 0.01
    return np.where(slow, 1000 + rng.exponential(100, size), base)

requests, fanout = 20_000, 100
lat = server_latency((requests, fanout))
user = lat.max(axis=1)                         # wait for the slowest of the 100
print(f"one server: median = {np.median(lat):4.0f} ms, p99.9 = {np.percentile(lat, 99.9):5.0f} ms")
print(f"fan-out {fanout}: median = {np.median(user):6.0f} ms, "
      f"slow (>500 ms) = {np.mean(user > 500):.1%}")

hedge_after = np.percentile(lat, 95)           # send a backup after the p95 time
backup = hedge_after + server_latency((requests, fanout))
hedged = np.minimum(lat, backup).max(axis=1)
extra = np.mean(lat > hedge_after)
print(f"hedged:     median = {np.median(hedged):6.0f} ms, "
      f"slow (>500 ms) = {np.mean(hedged > 500):.1%}, extra load = {extra:.0%}")
```

Hedging trades about 5% more load for a dramatic cut in slow requests, because a request is
now slow only if *both* copies are. There is a third cost with no formula: **partial
failure**. In a monolith a call either happens or the whole process is gone; across a network
a call can time out after the other side *did* the work. Lesson 5 covers timeouts, retries
and circuit breakers; the next section covers the design that makes retries safe.

:::warning The distributed monolith
The worst of both worlds is a system split into services that still must be deployed
together, share one database, or call each other in long synchronous chains. It has all the
costs of distribution and none of the independence. Warning signs: a "release train" for
services; changing one service's API breaks three others; a schema change needs four teams. Most
experienced architects advise starting with a well-modularised monolith and extracting a
service only when a clear boundary and a clear reason (independent scaling, a separate team,
different reliability needs) appear.
:::

## Talking to each other: calls and messages

Parts of a distributed system communicate in two basic ways.

**Synchronous request/response**: the caller sends a request (an HTTP call, a remote
procedure call) and waits for the answer. It is simple to reason about, but couples the caller
to the callee's availability and latency, as the chain calculation showed.

**Asynchronous messaging**: the sender puts a **message** on a **queue** or publishes an
**event** to a log (systems such as RabbitMQ or Apache Kafka), and carries on; consumers
process it later. This is the Observer pattern of lesson 1 across machines, and the style is
called **event-driven architecture**. The sender does not need the consumer to be up, bursts of
load are smoothed out by the queue, and new consumers can be added without touching the
sender. The price: the system becomes **eventually consistent** (the consumer's view lags),
flows are harder to follow, and you must design for the delivery guarantees the queue gives.

Real queues offer **at-most-once** delivery (a message may be lost) or **at-least-once**
delivery (a message is never lost, but may arrive more than once, for example when a consumer
crashes after processing a message but before acknowledging it). "Exactly-once" end-to-end
behaviour is built on top of at-least-once delivery by making consumers **idempotent**: an
operation is idempotent if doing it twice has the same effect as doing it once. Setting a
value is naturally idempotent; adding to a balance is not, unless the consumer remembers which
messages it has already applied.

:::example An idempotent payment consumer
**Problem.** A queue delivers payment messages at least once. A crash in the middle of a batch
causes some messages to be redelivered. Show the damage a naive consumer does, then fix it.

**Plan.** Simulate redelivery by duplicating random messages. Give every message a unique id
(set by the sender). The fixed consumer records processed ids and skips repeats. In a real
system, the id set and the balance change must be stored in the same database transaction;
otherwise a crash between them reopens the gap.

**Solution.**

1. Generate 1,000 payments and a delivery stream with about 5% duplicates.
2. Apply them with a naive consumer and with a deduplicating one.
3. Compare each final balance with the true total.

```python run
import random

random.seed(3)
payments = [{"id": f"p{i}", "account": random.choice("ABC"), "amount": random.randint(1, 100)}
            for i in range(1000)]
stream = []
for msg in payments:
    stream.append(msg)
    if random.random() < 0.05:                  # redelivered after a consumer crash
        stream.append(msg)

truth = {}
for m in payments:
    truth[m["account"]] = truth.get(m["account"], 0) + m["amount"]

def naive(stream):
    bal = {}
    for m in stream:
        bal[m["account"]] = bal.get(m["account"], 0) + m["amount"]
    return bal

def idempotent(stream):
    bal, seen = {}, set()
    for m in stream:
        if m["id"] in seen:
            continue                            # already applied: acknowledge and skip
        seen.add(m["id"])
        bal[m["account"]] = bal.get(m["account"], 0) + m["amount"]
    return bal

print("deliveries:", len(stream), "for", len(payments), "payments")
for name, f in [("naive", naive), ("idempotent", idempotent)]:
    b = f(stream)
    print(f"{name:10}", {k: b[k] - truth[k] for k in sorted(b)}, "(error per account)")
```

**Check.** The naive consumer overcounts every account by the amounts of the duplicated
messages; the idempotent one ends with an error of exactly zero everywhere. The deduplication
set grows forever here; production systems keep ids for a bounded window (longer than the
longest possible redelivery delay) or use per-sender sequence numbers, as the last exercise
asks you to do.
:::

## Evolving an architecture

Architectures are never finished; requirements, load and teams change. Two practices help
them evolve safely.

The **strangler fig** pattern (named by Martin Fowler after a vine that slowly grows around a
tree) replaces a legacy system piece by piece. Put a routing layer in front of the old system,
build one new capability beside it, route that capability's traffic to the new code, and repeat
until the old system can be switched off. Each step is small and reversible, which is the
lesson-4 idea of small batches applied to architecture.

**Fitness functions** (Neal Ford, Rebecca Parsons and Patrick Kua, *Building Evolutionary
Architectures*) are automated checks that the architecture still has the properties you chose
it for: the import-rule check above, a test that the p99 latency of a key page stays under
300 ms, a check that no service calls more than three others synchronously. They run in CI, so
architecture drift is caught like any other failing test.

:::warning Common mistakes
1. **Copying the architecture of a much larger organisation.** Microservices solve the
   coordination problems of many teams; a small team pays their costs without the benefit.
2. **Treating architecture as diagrams only.** Rules that are not checked by a tool decay.
   Encode dependency rules and other fitness functions in CI.
3. **Ignoring how failures multiply.** Ten services at 99.9% in a chain give about 99%:
   87 hours of downtime a year instead of 9.
4. **Designing for the average latency.** With fan-out, the tail dominates. Measure and
   budget percentiles (lesson 5), not means.
5. **Assuming exactly-once delivery.** Queues redeliver; non-idempotent consumers double-count.
6. **Sharing a database between services.** It couples their schemas and deployments: a
   distributed monolith.
7. **Undocumented decisions.** Without ADRs, the next team re-argues the same trade-offs or
   reverses them by accident.
:::

:::quiz Quick check
- q: "Five services in a synchronous chain each have 99.9% availability, failing independently. What is the chain's availability, approximately?"
  options: ["99.9%", "99.5%", "95%", "99.99%"]
  answer: B
  solution: |
    1. A chain works only if every service works, so multiply: $0.999^5 \approx 0.995$.
    2. That is about **99.5%** (**B**).
    3. A ignores the other four services. C would need much worse services ($0.95^{1/5} \approx 0.99$ each). D is higher than any single link, which a chain can never be.
- q: "In hexagonal architecture, which way do source-code dependencies point?"
  options: ["From the domain outwards to the adapters", "From the adapters inwards to the ports and domain", "In both directions between domain and database", "There are no dependencies"]
  answer: B
  solution: |
    1. The domain owns the ports (interfaces); adapters implement them, so adapters depend on the centre: **B**.
    2. A is plain layering's weakness that hexagonal architecture removes. C is a cycle. D is impossible: the parts must be connected.
- q: "A request fans out to 50 servers and waits for all; each is slow with probability 2%, independently. Roughly what fraction of requests are slow?"
  options: ["2%", "about 36%", "about 64%", "100%"]
  answer: C
  solution: |
    1. $P(\text{slow}) = 1 - (1-0.02)^{50} = 1 - 0.98^{50}$.
    2. $0.98^{50} \approx e^{-50 \times 0.0202} \approx 0.364$, so $P \approx 0.636$: **C**.
    3. B is $0.98^{50}$ itself, the probability that *no* server is slow. A ignores the fan-out. D would need every request to hit a slow server for certain.
- q: "Which are good reasons to extract a microservice from a monolith? Select all that apply."
  type: multi
  options: ["A separate team needs to release that part on its own schedule", "That part needs to scale very differently from the rest", "Microservices are the modern way to build software", "That part has very different reliability or security requirements"]
  answer: [A, B, D]
  solution: |
    1. A, B and D each name a concrete force that independent deployment, scaling or isolation addresses.
    2. C is fashion, not a reason: it names no problem that the extraction would solve, and the costs of distribution are real.
    3. So **A, B and D**.
- q: "A queue delivers at least once. Which consumer operations are safe without extra deduplication? Select all that apply."
  type: multi
  options: ["Set a user's e-mail address to the value in the message", "Add the message's amount to a balance", "Delete the file named in the message (ignoring 'already deleted')", "Send a welcome e-mail"]
  answer: [A, C]
  solution: |
    1. Setting a value twice leaves the same value: A is idempotent.
    2. Deleting something that is already gone, if that is not treated as an error, has the same end state: C is idempotent.
    3. B adds the amount twice, and D sends two e-mails: both need deduplication by message id.
    4. So **A and C**.
:::

## Exercises

:::exercise [easy] Series and parallel availability
Write `chain(avails)` returning the availability of components that must *all* work, and
`replicas(avails)` returning the availability when *any one* is enough. Then write
`system()` returning the availability of this system: a load balancer (99.99%) in series with
two redundant web servers (99% each), in series with a database (99.95%). Assume independence.

```python starter
def chain(avails):
    pass

def replicas(avails):
    pass

def system():
    pass
```

```python tests
assert abs(chain([0.9, 0.9]) - 0.81) < 1e-12
assert abs(replicas([0.9, 0.9]) - 0.99) < 1e-12
assert chain([]) == 1
assert abs(system() - 0.9999 * (1 - 0.01 ** 2) * 0.9995) < 1e-12
assert system() < 0.9995, "the system cannot beat its weakest single-point component"
```

:::solution
```python
import math

def chain(avails):
    return math.prod(avails)

def replicas(avails):
    return 1 - math.prod(1 - a for a in avails)

def system():
    return chain([0.9999, replicas([0.99, 0.99]), 0.9995])
```
Series components multiply their availabilities; redundant components multiply their
*unavailabilities*. The two 99% web servers together reach 99.99%, so the database at 99.95%
becomes the weakest link, which tells you where redundancy would help next. Real failures are
often *not* independent (shared power, a bad configuration pushed to every replica), so these
numbers are upper bounds.
:::
:::

:::exercise [easy] Instability
Given a dependency graph as a dict `module -> list of modules it depends on`, write
`instability(graph)` returning a dict `module -> I`, where $I = C_e / (C_a + C_e)$ rounded to
2 decimals, $C_e$ is the number of distinct modules it depends on and $C_a$ the number of
distinct modules depending on it. A module with no couplings at all gets `0.0`. Modules that
appear only as dependencies count too.

```python starter
def instability(graph):
    pass
```

```python tests
g = {"web": ["usecases", "domain"], "usecases": ["domain", "ports"],
     "db": ["ports", "domain"], "ports": ["domain"]}
I = instability(g)
assert I["domain"] == 0.0, "the domain depends on nothing"
assert I["web"] == 1.0 and I["db"] == 1.0, "nothing depends on the adapters"
assert I["usecases"] == 0.67, f"usecases: Ce=2, Ca=1, got {I['usecases']}"
assert I["ports"] == 0.33
assert instability({"lonely": []}) == {"lonely": 0.0}
```

:::solution
```python
def instability(graph):
    modules = set(graph) | {d for deps in graph.values() for d in deps}
    ce = {m: len(set(graph.get(m, []))) for m in modules}
    ca = {m: 0 for m in modules}
    for m, deps in graph.items():
        for d in set(deps):
            ca[d] += 1
    return {m: round(ce[m] / (ca[m] + ce[m]), 2) if ca[m] + ce[m] else 0.0 for m in modules}
```
The ports module (depended on by three, depending on one) is fairly stable, and the domain is
maximally stable, which is right: everything else is built on them. The adapters are maximally
unstable and therefore cheap to change, also right. A stable module that is concrete and full
of detail would be a warning sign: it is painful to change, yet likely to need changing.
:::
:::

:::exercise [medium] Find a dependency cycle
Write `find_cycle(graph)` that returns one cycle as a list of modules starting and ending with
the same module (for example `["a", "b", "a"]`), or `None` if the graph is acyclic. Modules
are visited in sorted order. Self-imports count as cycles (`["a", "a"]`).

```python starter
def find_cycle(graph):
    pass
```

```python tests
assert find_cycle({"a": ["b"], "b": ["c"], "c": []}) is None
c = find_cycle({"a": ["b"], "b": ["c"], "c": ["a"]})
assert c is not None and c[0] == c[-1] and set(c) == {"a", "b", "c"}
assert find_cycle({"a": ["a"]}) == ["a", "a"]
c = find_cycle({"x": ["y"], "y": [], "p": ["q"], "q": ["r"], "r": ["q"]})
assert c is not None and c[0] == c[-1] and set(c) == {"q", "r"}
g = {"m": ["n"]}            # n has no entry of its own
assert find_cycle(g) is None
for a, b in zip(c, c[1:]):
    assert b in {"x": ["y"], "y": [], "p": ["q"], "q": ["r"], "r": ["q"]}[a], "consecutive modules must be real edges"
```

:::hint
Use depth-first search with three colours, as in the worked example, but stop at the first
cycle: when you reach a grey (on-path) module `d`, return the part of the current path from
`d` onwards, plus `d` again. Treat modules missing from the dict as having no dependencies.
:::

:::solution
```python
def find_cycle(graph):
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {}
    path = []

    def visit(m):
        colour[m] = GREY
        path.append(m)
        for d in graph.get(m, []):
            state = colour.get(d, WHITE)
            if state == GREY:
                return path[path.index(d):] + [d]
            if state == WHITE:
                found = visit(d)
                if found:
                    return found
        path.pop()
        colour[m] = BLACK
        return None

    for m in sorted(graph):
        if colour.get(m, WHITE) == WHITE:
            found = visit(m)
            if found:
                return found
    return None
```
A grey module is an ancestor on the current search path, so an edge to it closes a loop; a
black module was fully explored earlier and cannot lead back to the current path (otherwise it
would have been found then). Each module and edge is processed once, so the search is linear in
the size of the graph, fast enough to run on every commit of a large codebase.
:::
:::

:::exercise [medium] Layer violations
Write `violations(graph, layers)` where `layers` is a list of lists of module names from the
**top** layer to the **bottom** layer. A module may depend on modules in its own layer or any
layer below. Return the sorted list of violating edges `(from, to)`. A dependency on a module
that is in no layer is also a violation (unknown modules are not allowed).

```python starter
def violations(graph, layers):
    pass
```

```python tests
layers = [["web", "cli"], ["usecases"], ["domain", "ports"]]
g = {"web": ["usecases", "domain"], "cli": ["web"], "usecases": ["ports"],
     "domain": ["usecases"], "ports": ["domain", "requests"]}
assert violations(g, layers) == [("domain", "usecases"), ("ports", "requests")]
assert violations({"web": ["usecases"]}, layers) == []
assert violations({"usecases": ["web", "cli"]}, layers) == [("usecases", "cli"), ("usecases", "web")]
```

:::solution
```python
def violations(graph, layers):
    rank = {m: i for i, layer in enumerate(layers) for m in layer}   # 0 = top
    bad = []
    for a, deps in graph.items():
        for b in deps:
            if b not in rank or a not in rank or rank[b] < rank[a]:
                bad.append((a, b))
    return sorted(bad)
```
Numbering layers from the top, a dependency is legal when it goes to the same rank or a larger
one (further down). `cli -> web` is allowed because they share a layer; `domain -> usecases`
points upwards. Rejecting unknown modules (`requests` here) turns the check into an
allow-list: a new third-party dependency in the domain must be a deliberate decision, made by
adding it to the rules in a reviewed change.
:::
:::

:::exercise [hard] Components and levels
Write `components(graph)`, returning the **strongly connected components** with more than one
module (each a sorted list; the list of components sorted), where two modules are in the same
component if each can reach the other. Then write `levels(graph)` for an acyclic graph: modules
with no dependencies are level 0, and any other module is one more than the highest level of
its dependencies. It must raise `ValueError` if the graph has a cycle. Modules that appear only
as dependencies are included.

```python starter
def components(graph):
    pass

def levels(graph):
    pass
```

```python tests
g = {"a": ["b"], "b": ["c"], "c": ["a", "d"], "d": ["e"], "e": ["d"], "f": ["a"]}
assert components(g) == [["a", "b", "c"], ["d", "e"]]
assert components({"x": ["y"], "y": []}) == []
dag = {"web": ["usecases"], "usecases": ["domain", "ports"], "ports": ["domain"], "db": ["ports"]}
assert levels(dag) == {"domain": 0, "ports": 1, "usecases": 2, "web": 3, "db": 2}
try:
    levels(g); assert False, "a cyclic graph has no levels"
except ValueError:
    pass
big = {f"m{i}": [f"m{i+1}"] for i in range(2000)}
assert levels(big)["m0"] == 2000, "must cope with deep graphs (avoid deep recursion)"
```

:::hint
For components, a simple correct method: module `a`'s component is the set of modules that
`a` reaches *and* that reach `a`. Compute reachability with a breadth-first search on the
graph and on the reversed graph. (Tarjan's or Kosaraju's algorithm does it in linear time, if
you want a challenge.) For levels, use Kahn's algorithm on dependencies: repeatedly take
modules all of whose dependencies already have a level; if you get stuck with modules left,
there is a cycle. This avoids recursion entirely.
:::

:::solution
```python
from collections import deque

def _nodes(graph):
    return set(graph) | {d for ds in graph.values() for d in ds}

def _reach(start, adj):
    seen, q = {start}, deque([start])
    while q:
        for n in adj.get(q.popleft(), []):
            if n not in seen:
                seen.add(n)
                q.append(n)
    return seen

def components(graph):
    rev = {}
    for a, ds in graph.items():
        for d in ds:
            rev.setdefault(d, []).append(a)
    done, comps = set(), []
    for n in sorted(_nodes(graph)):
        if n in done:
            continue
        comp = _reach(n, graph) & _reach(n, rev)
        done |= comp
        if len(comp) > 1:
            comps.append(sorted(comp))
    return sorted(comps)

def levels(graph):
    nodes = _nodes(graph)
    deps = {n: set(graph.get(n, [])) for n in nodes}
    users = {n: [] for n in nodes}
    for n, ds in deps.items():
        for d in ds:
            users[d].append(n)
    remaining = {n: len(ds) for n, ds in deps.items()}
    level = {}
    ready = deque(n for n in nodes if remaining[n] == 0)
    while ready:
        n = ready.popleft()
        level[n] = 1 + max((level[d] for d in deps[n]), default=-1)
        for u in users[n]:
            remaining[u] -= 1
            if remaining[u] == 0:
                ready.append(u)
    if len(level) != len(nodes):
        raise ValueError(f"cycle among {sorted(nodes - set(level))}")
    return level
```
Every cycle lies inside one strongly connected component, so the components are exactly the
tangles to break; collapsing each into a single node always leaves an acyclic graph. The
two-search method costs one search per module (quadratic in the worst case), fine for
hundreds of modules; Tarjan's algorithm is linear. `levels` is a topological sort that also
records depth: modules at the same level can be built, tested or deployed in parallel, which
is exactly how build systems and CI pipelines schedule work (lesson 4).
:::
:::

:::exercise [hard] In-order, exactly-once processing
Messages for an account carry a per-account sequence number starting at 1. The queue delivers
at least once and may reorder. Write a class `Consumer` with `receive(msg)`, where `msg` is
`(account, seq, amount)`, and a dict attribute `balance`. Apply each sequence number exactly
once and in order: duplicates (a sequence number already applied, or already waiting) are
ignored; a message that arrives early is buffered until all earlier ones have been applied.
`receive` returns the list of sequence numbers applied by that call. Also provide
`waiting(account)`, the sorted list of buffered sequence numbers.

```python starter
class Consumer:
    def __init__(self):
        self.balance = {}
    def receive(self, msg):
        pass
    def waiting(self, account):
        pass
```

```python tests
c = Consumer()
assert c.receive(("A", 2, 10)) == []          # early: buffered
assert c.waiting("A") == [2]
assert c.receive(("A", 1, 5)) == [1, 2]       # fills the gap: both applied
assert c.balance == {"A": 15}
assert c.receive(("A", 1, 5)) == [], "duplicate of an applied message"
assert c.receive(("A", 4, 1)) == [] and c.receive(("A", 4, 1)) == []
assert c.waiting("A") == [4]
assert c.receive(("A", 3, 100)) == [3, 4]
assert c.balance["A"] == 116
assert c.receive(("B", 1, -7)) == [1] and c.balance["B"] == -7
import random
random.seed(1)
msgs = [("C", i, i) for i in range(1, 51)] * 2
random.shuffle(msgs)
c2 = Consumer()
for m in msgs:
    c2.receive(m)
assert c2.balance["C"] == sum(range(1, 51)) and c2.waiting("C") == []
```

:::hint
Keep, per account, the last applied sequence number (initially 0) and a dict of buffered
messages by sequence number. On receive: ignore it if `seq <= last` or it is already buffered;
otherwise buffer it, then apply in a loop while `last + 1` is in the buffer.
:::

:::solution
```python
class Consumer:
    def __init__(self):
        self.balance = {}
        self.last = {}
        self.buffer = {}

    def receive(self, msg):
        account, seq, amount = msg
        last = self.last.get(account, 0)
        buf = self.buffer.setdefault(account, {})
        if seq <= last or seq in buf:
            return []                                  # duplicate
        buf[seq] = amount
        applied = []
        while last + 1 in buf:
            last += 1
            self.balance[account] = self.balance.get(account, 0) + buf.pop(last)
            applied.append(last)
        self.last[account] = last
        return applied

    def waiting(self, account):
        return sorted(self.buffer.get(account, {}))
```
Sequence numbers replace the ever-growing set of seen ids with one integer per account plus a
small buffer: anything at or below `last` is known to be applied. This is the same idea TCP
uses to deliver a byte stream exactly once and in order over a network that loses, duplicates
and reorders packets. In production, `last` and the balance must be updated in one transaction,
and a buffer that never drains (a message lost for good) needs an alert and a timeout.
:::
:::

:::summary
- **Architecture** is the set of structural decisions that are expensive to change; it exists
  to deliver **quality attributes**, which trade off against each other. Record decisions in ADRs.
- **Layers** limit the blast radius of change; **ports and adapters** inverts the dependency on
  infrastructure so that all dependencies point towards the domain.
- Check architectural rules automatically: import graphs, layer rules, cycle detection and
  metrics like **instability** $I = C_e/(C_a+C_e)$ belong in CI as **fitness functions**.
- **Monolith, modular monolith, microservices**: microservices buy team and deployment
  independence at the price of network latency, partial failure and operational cost.
  Conway's law links system structure to team structure.
- Distribution costs multiply: chained availabilities multiply, and fan-out turns a rare slow
  server into a common slow request ($1-(1-p)^n$); hedged requests and redundancy fight back.
- **Asynchronous messaging** decouples services but delivers at least once and may reorder;
  make consumers **idempotent** with message ids or sequence numbers.
- Evolve architectures in small steps: the **strangler fig** pattern replaces old systems piece
  by piece.
:::
