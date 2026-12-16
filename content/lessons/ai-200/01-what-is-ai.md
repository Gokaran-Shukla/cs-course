---
title: "What is AI?"
minutes: 60
objectives:
  - "Compare the four classic definitions of artificial intelligence and explain why this module uses the rational-agent view"
  - "Describe an agent with percepts, actions, an agent function and a performance measure, and say what makes it rational"
  - "Specify a task environment with PEAS and classify it as observable, deterministic, episodic, static, discrete and single- or multi-agent"
  - "Tell apart table-driven, simple reflex, model-based, goal-based, utility-based and learning agents"
  - "Formulate a problem as states, actions, a transition model, a goal test and action costs, ready for search"
---

In 1997 IBM's Deep Blue beat the world chess champion Garry Kasparov. Today the map app on
your phone plans a route across a city of a million junctions in a fraction of a second, and
your email quietly sends nine out of ten junk messages to a spam folder. Are these programs
*intelligent*? Deep Blue could not tie a shoelace or hold a conversation; the route planner
knows nothing about chess. Yet each one picks good actions in its own world, faster and more
reliably than a person. That last phrase is the working definition of artificial intelligence
you will use for the rest of this module, and by the end of this lesson you will be able to
take any task, from a vacuum cleaner to a self-driving taxi, and describe it precisely enough
that a program could start solving it.

## Four ways to define AI

People have defined **artificial intelligence (AI)** in many ways. Stuart Russell and Peter
Norvig, in the textbook *Artificial Intelligence: A Modern Approach* (the main reading for this
module), sort the definitions along two questions: are we interested in *thinking* or in
*acting*, and do we measure success against *humans* or against an ideal standard of
*rationality*?

| | Like humans | Rationally |
|---|---|---|
| **Thinking** | *Cognitive modelling*: build programs whose reasoning steps match human thought, checked against psychology experiments | *Laws of thought*: reason by correct logical inference from premises to conclusions |
| **Acting** | *The Turing test*: behave so that an interrogator cannot tell the machine from a person | *Rational agents*: act so as to achieve the best expected outcome |

The **Turing test**, proposed by Alan Turing in his 1950 paper *Computing Machinery and
Intelligence*, asks whether a person chatting by text with a hidden partner can tell whether
the partner is a machine. It is a clever operational test, but it measures imitation: a program
that makes deliberate typing errors and pretends not to know arithmetic would score better.

The **laws of thought** approach, going back to Aristotle's syllogisms and to the logicians of
the nineteenth century, aims for correct reasoning. It is powerful (you will use it in lesson 6),
but not everything worth doing can be proved: when you pull your hand off a hot stove you act
correctly without any deduction, and most real decisions are made under uncertainty, where
logic alone says nothing.

This module takes the fourth view. A **rational agent** acts to achieve the best outcome, or,
when there is uncertainty, the best *expected* outcome. The view is general (correct inference
is one way to act well, but not the only one), and it is precise enough to turn into
mathematics and code. Every technique in the following lessons, from A* search to Bayesian
networks, is a way of building a rational agent for some kind of environment.

## Agents, percepts and rationality

An **agent** is anything that perceives its **environment** through **sensors** and acts on it
through **actuators**. A robot vacuum senses dirt and bumps with its sensors and moves with its
wheels; a chess program "senses" the opponent's move and "acts" by printing its own.

- A **percept** is what the agent senses at one instant; the **percept sequence** is the
  complete history of everything it has ever sensed.
- The **agent function** maps every possible percept sequence to an action. It is a
  mathematical description of behaviour.
- The **agent program** is the code that implements the agent function on a real machine.

The smallest standard example is the **vacuum world**: two squares, `A` and `B`, each either
clean or dirty, and a vacuum robot that is in one of them. Its percept is a pair such as
`("A", "Dirty")`, and its actions are `Left`, `Right`, `Suck` and `NoOp` (do nothing). Here is
an agent program and a small simulator that runs it:

```python run
def reflex_vacuum_agent(percept):
    location, status = percept
    if status == "Dirty":
        return "Suck"
    return "Right" if location == "A" else "Left"

def simulate(agent, dirt, location="A", steps=6):
    dirt = dict(dirt)                      # copy, so the caller's dict is untouched
    for t in range(steps):
        percept = (location, "Dirty" if dirt[location] else "Clean")
        action = agent(percept)
        print(f"t={t}  percept={percept}  action={action}")
        if action == "Suck":
            dirt[location] = False
        elif action == "Right":
            location = "B"
        elif action == "Left":
            location = "A"
    print("final dirt:", dirt)

simulate(reflex_vacuum_agent, {"A": True, "B": True})
```

Is this agent good? That question has no answer until you say what "good" means. A
**performance measure** scores the sequence of *environment states* the agent causes. For the
vacuum world you might award one point for each clean square at each time step. Then the agent
above is excellent: it cleans both squares in three steps. But suppose each move also costs a
point, because it uses electricity and wears the wheels. Now the agent's endless shuttling
between two clean squares is wasteful.

This leads to the central definition of the module.

:::definition Rational agent
For each possible percept sequence, a **rational agent** selects an action that is expected to
maximise its performance measure, given the evidence of its percept sequence and whatever
built-in knowledge it has.
:::

Four things decide what is rational at any moment: the performance measure, the agent's prior
knowledge of the environment, the actions available, and the percept sequence so far. Note what
the definition does *not* demand:

- **Rational is not omniscient.** An agent that crosses an empty street and is hit by a falling
  piece of a passing aircraft was not irrational; it could not have known. Rationality
  maximises *expected* performance given what the agent knows.
- **Rational is not clairvoyant.** It cannot use percepts it has not yet received. But it may
  need to *gather* information, for example by looking both ways before crossing.
- **Rational agents should learn.** If the environment is not fully known in advance, a rational
  agent improves its knowledge from experience. An agent that relies only on its designer's
  prior knowledge, and never adapts, lacks **autonomy**.

## Task environments: PEAS and their properties

Before you design an agent you must specify its **task environment**, the "problem" to which
the agent is the "solution". The **PEAS** description lists four parts: **P**erformance
measure, **E**nvironment, **A**ctuators and **S**ensors. For an automated taxi:

| PEAS | Automated taxi |
|---|---|
| Performance | safe, fast, legal, comfortable trip; maximise profit; minimise impact on other road users |
| Environment | roads, other traffic, police, pedestrians, customers, weather |
| Actuators | steering, accelerator, brake, indicators, horn, display to passenger |
| Sensors | cameras, radar, lidar, speedometer, GPS, engine sensors, touchscreen |

Task environments differ along a handful of dimensions, and those dimensions decide which
techniques apply.

- **Fully observable** (the sensors give the complete relevant state at each moment) or
  **partially observable** (noise, or parts of the state are hidden, such as the opponent's
  cards in poker).
- **Single-agent** or **multi-agent**. In a multi-agent environment the other agents may be
  **competitive** (chess) or **cooperative** (cars avoiding collisions together).
- **Deterministic** (the next state is completely fixed by the current state and the action)
  or **stochastic** (outcomes have probabilities, as when a die is thrown or a tyre bursts).
- **Episodic** (the agent's experience splits into independent episodes, such as inspecting one
  part on a production line) or **sequential** (each decision affects later ones, as in chess
  or driving).
- **Static** (the world waits while the agent thinks) or **dynamic** (it keeps changing; a
  taxi that deliberates too long has already decided to keep driving straight).
- **Discrete** (a finite number of distinct states, percepts and actions) or **continuous**
  (speeds, angles, positions).
- **Known** or **unknown**: whether the agent (or its designer) knows the rules, that is, the
  outcomes of each action. This is about the agent's knowledge, not about the world.

| Task | Observable | Agents | Deterministic | Episodic | Static | Discrete |
|---|---|---|---|---|---|---|
| Crossword puzzle | fully | single | yes | sequential | static | discrete |
| Chess with a clock | fully | multi | yes | sequential | semi | discrete |
| Poker | partially | multi | no | sequential | static | discrete |
| Taxi driving | partially | multi | no | sequential | dynamic | continuous |
| Medical diagnosis | partially | single | no | sequential | dynamic | continuous |
| Image classification | fully | single | yes | episodic | semi | continuous |

("Semi" means the world does not change while you think, but your score does: a chess clock
keeps running.) The hardest case, the one real life usually presents, is partially observable,
multi-agent, stochastic, sequential, dynamic, continuous and unknown. This module starts at the
easy end, with fully observable, deterministic, discrete, known problems (lessons 2, 3 and 5),
then adds an opponent (lesson 4), and finally uncertainty (lesson 7).

:::example Specifying a task environment: a spam filter
**Problem.** Give the PEAS description of an email spam filter and classify its environment.

**Plan.** Go through P, E, A and S in turn; then ask each of the property questions about the
filter's *task*, not about email in general.

**Solution.**

1. *Performance*: few junk messages in the inbox, and, much more important, almost no genuine
   messages lost to the junk folder. A missed meeting invitation costs far more than one spam
   message, so the measure must weigh the two errors differently.
2. *Environment*: the stream of incoming messages, the people who send them, and the user, who
   sometimes moves messages between folders.
3. *Actuators*: move a message to the inbox or the junk folder (and perhaps flag it).
4. *Sensors*: the message text, headers, sender address, attachments and the user's corrections.
5. *Properties*: **partially observable** (the sender's intent is hidden);
   **multi-agent** and **competitive** (spammers change their messages to slip through);
   **stochastic** from the filter's point of view; roughly **episodic** (each message is judged
   on its own), **dynamic** over weeks (spam campaigns change), **discrete** percepts (words).

**Check.** The classification explains the design of real filters: because the environment is
partially observable and stochastic they use probabilities (lesson 7 and the naive Bayes filter
of math-222), and because it is competitive and changing they must keep learning from the
user's corrections.
:::

## Kinds of agent program

The agent function maps whole percept *sequences* to actions. The most obvious program is a
**table-driven agent**: store the action for every possible percept sequence in a giant table
and look it up. It is correct by construction and hopeless in practice. With $P$ possible
percepts and a lifetime of $T$ steps the table needs

$$\sum_{t=1}^{T} P^t$$

entries. Even the tiny vacuum world, with $P = 4$ percepts, explodes:

```python run
P = 4                                    # (A or B) x (Clean or Dirty)
for T in (1, 5, 10, 20, 40):
    entries = sum(P**t for t in range(1, T + 1))
    print(f"lifetime {T:2d} steps: {entries:.3e} table entries")
```

A camera on a taxi produces megabytes of percept every second, so the table would have more
entries than there are atoms in the observable universe. The whole art of AI is to write
*small* programs that produce rational behaviour. Russell and Norvig describe five basic designs,
each adding one ingredient.

| Agent type | Chooses its action from | Example |
|---|---|---|
| **Simple reflex** | the current percept only, by **condition-action rules** | `if status == "Dirty": Suck` |
| **Model-based reflex** | an internal **state** updated by a model of how the world evolves | remembers which squares are already clean |
| **Goal-based** | which action sequences reach a **goal** (needs search or planning) | route planner, puzzle solver |
| **Utility-based** | a **utility function** that scores how *good* each outcome is, under uncertainty | taxi trading off speed against safety |
| **Learning** | any of the above, plus a component that improves it from feedback | spam filter that learns from corrections |

A simple reflex agent works only if the correct action can be decided from the current percept,
which essentially requires a fully observable environment. The vacuum robot cannot *see* the
other square, so it cannot know when to stop. A **model-based** agent fixes this by keeping
internal state: a record of what it has learnt about the parts of the world it cannot currently
see. Let us measure the difference with a performance measure that gives one point per clean
square per step and charges one point per move:

```python run
def reflex_agent(percept):
    location, status = percept
    if status == "Dirty":
        return "Suck"
    return "Right" if location == "A" else "Left"

def make_model_agent():
    known_clean = set()                     # internal state: squares known to be clean
    def agent(percept):
        location, status = percept
        if status == "Dirty":
            known_clean.add(location)       # it will be clean after we suck
            return "Suck"
        known_clean.add(location)
        if known_clean == {"A", "B"}:
            return "NoOp"
        return "Right" if location == "A" else "Left"
    return agent

def score(agent, dirt, location="A", steps=10):
    dirt = dict(dirt)
    total = 0
    for _ in range(steps):
        action = agent((location, "Dirty" if dirt[location] else "Clean"))
        if action == "Suck":
            dirt[location] = False
        elif action == "Right":
            location = "B"
        elif action == "Left":
            location = "A"
        total += sum(not d for d in dirt.values())   # +1 per clean square
        if action in ("Left", "Right"):
            total -= 1                                # -1 per move
    return total

for start in ({"A": True, "B": True}, {"A": False, "B": True}, {"A": False, "B": False}):
    print(start, " reflex:", score(reflex_agent, start),
          " model-based:", score(make_model_agent(), start))
```

The model-based agent scores higher in every case because it stops moving once it *knows* both
squares are clean. (The function `make_model_agent` returns a fresh agent with its own memory
each time; a Python function that remembers variables from the function that created it is a
**closure**.) It is still not perfectly rational in every world: if dirt could reappear, sitting
still forever would be a mistake, and the right policy would depend on how often dirt appears.
That is exactly the point of the definition: rationality is always relative to the performance
measure and the environment.

## Problem formulation: getting ready to search

**Goal-based** agents are the subject of the next two lessons. When the environment is fully
observable, deterministic, discrete and known, the agent can *think ahead*: imagine sequences of
actions, find one that reaches the goal, and then carry it out. To do this it needs a
**problem formulation** with five parts:

1. **States**: what a configuration of the world looks like, and the **initial state**.
2. **Actions**: the actions available in a state $s$, written $\textsc{Actions}(s)$.
3. **Transition model**: $\textsc{Result}(s, a)$, the state that results from doing $a$ in $s$.
4. **Goal test**: whether a state is a goal.
5. **Action cost**: $c(s, a, s')$, the cost of the step from $s$ to $s'$.

The states together with the transitions form the **state space**, a graph whose vertices are
states and whose edges are actions. A **solution** is a path from the initial state to a goal;
an **optimal solution** has the lowest total cost. Choosing the formulation is a design
decision, and the key tool is **abstraction**: leave out every detail that does not matter.
A route planner's state is "which junction am I at", not the colour of the car or the song on
the radio.

The formulation is also where you discover how big the problem is. In the **8-puzzle**, eight
numbered tiles slide in a 3-by-3 frame with one blank; a state is an arrangement of the tiles.
There are $9! = 362{,}880$ arrangements, but only half of them can be reached from any given
start (a parity argument you will check in lesson 2). The 15-puzzle has $16!/2 \approx 10^{13}$
reachable states, and chess about $10^{44}$.

:::example Formulating the water-jug puzzle
**Problem.** You have a 4-litre jug and a 3-litre jug, both empty, a tap and a drain. There are
no markings on the jugs. Can you measure exactly 2 litres? Formulate the problem and let a
program explore the state space.

**Plan.** Choose states, actions and a goal test; then find every state reachable from the
start (breadth-first search from dsa-232, on a graph we generate as we go).

**Solution.**

1. *States*: a pair `(a, b)`, the litres in the 4-litre and 3-litre jugs. Initial state `(0, 0)`.
2. *Actions*: fill a jug from the tap, empty a jug into the drain, or pour one jug into the
   other until the source is empty or the target is full.
3. *Transition model*: the arithmetic of each action, written below.
4. *Goal test*: either jug holds 2 litres.
5. *Cost*: 1 per action, so an optimal solution uses the fewest actions.

```python run
from collections import deque

CAP = (4, 3)

def actions_and_results(state):
    a, b = state
    A, B = CAP
    pour_ab = min(a, B - b)              # how much can go from jug a into jug b
    pour_ba = min(b, A - a)
    return {
        "fill 4":  (A, b),
        "fill 3":  (a, B),
        "empty 4": (0, b),
        "empty 3": (a, 0),
        "pour 4->3": (a - pour_ab, b + pour_ab),
        "pour 3->4": (a + pour_ba, b - pour_ba),
    }

start = (0, 0)
parent = {start: None}                   # state -> (previous state, action)
queue = deque([start])
while queue:
    s = queue.popleft()
    for action, t in actions_and_results(s).items():
        if t not in parent:
            parent[t] = (s, action)
            queue.append(t)

print("reachable states:", len(parent), "of", 5 * 4)
goal = next(s for s in parent if 2 in s)
steps = []
while parent[goal] is not None:
    prev, action = parent[goal]
    steps.append(f"{action:10s} -> {goal}")
    goal = prev
for line in reversed(steps):
    print(line)
```

**Check.** The program finds a 4-step plan: fill the 3-litre jug, pour it into the 4-litre
jug, fill the 3-litre jug again, and pour until the 4-litre jug is full; exactly 2 litres stay
behind in the 3-litre jug. Because breadth-first search explores states in order of the number
of actions, no shorter plan exists. Notice also that only some of the 20 possible pairs are
reachable: states such as `(2, 2)` are impossible, because after every action at least one jug
is empty or full.
:::

:::aside A very short history of AI
The name *artificial intelligence* was coined for a summer workshop at Dartmouth College in
1956 organised by John McCarthy, Marvin Minsky, Claude Shannon and Nathaniel Rochester. The
early decades produced search programs, game players (Arthur Samuel's checkers player learnt
from self-play in the 1950s) and logic-based "expert systems" in the 1970s and 1980s. Brittle
hand-written knowledge and over-promising led to two "AI winters" of reduced funding. From the
1990s probability and statistics took centre stage (Judea Pearl's Bayesian networks, lesson 7),
and from about 2012 deep neural networks trained on huge datasets transformed vision, speech and
language. Modern systems still combine the classic ideas of this module with learning: AlphaGo
(2016) married game-tree search (lesson 4) with neural networks, and route planners still run
A* (lesson 3).
:::

:::warning Common mistakes
1. **Equating rational with perfect.** A rational agent maximises *expected* performance given
   its percepts. Judging it by outcomes it could not have foreseen is unfair; judging it by
   information it did have but ignored is fair.
2. **Scoring the agent's opinion instead of the world.** A performance measure should score the
   environment states that result, not how well the agent *thinks* it did. An agent rewarded for
   "believing the floor is clean" will learn to stop looking.
3. **Rewarding the wrong thing.** Rewarding the vacuum for the amount of dirt it sucks up
   rewards an agent that dumps dirt back out and sucks it again. Design measures for what you
   actually want in the environment, not for how you think the agent should behave.
4. **Mixing up "deterministic" and "fully observable".** A card game can be deterministic (no
   chance once the cards are dealt) yet partially observable (you cannot see the other hands).
   They are separate questions.
5. **Confusing the agent function with the agent program.** The function is an abstract (often
   infinite) table; the program is the finite code. Two very different programs can implement
   the same function.
6. **Forgetting to abstract.** A state that includes irrelevant details makes the state space
   astronomically larger with no benefit.
:::

:::quiz Quick check
- q: "Which approach to AI does this module, following Russell and Norvig, adopt?"
  options: ["Passing the Turing test", "Modelling human cognition", "Correct logical inference only", "Building rational agents that maximise expected performance"]
  answer: D
  solution: |
    1. The module takes the *acting rationally* view: an agent should choose the action expected to maximise its performance measure.
    2. A (the Turing test) measures imitation of humans, not good decisions.
    3. B (cognitive modelling) is about matching human thought processes, which is psychology's goal.
    4. C (laws of thought) is one useful tool, but much rational behaviour, especially under uncertainty, is not logical deduction.
    5. So the answer is **D**.
- q: "A poker-playing agent sees its own cards and the public cards, but not its opponents' cards. Which properties describe its task environment? Select all that apply."
  type: multi
  options: ["Partially observable", "Multi-agent", "Stochastic", "Episodic"]
  answer: [A, B, C]
  solution: |
    1. Opponents' cards are hidden, so it is **partially observable** (A).
    2. There are opponents trying to win, so it is **multi-agent** and competitive (B).
    3. Cards still to be dealt are random, so outcomes are **stochastic** (C).
    4. Within a hand, each bet affects later choices, so it is **sequential**, not episodic: D is wrong.
- q: "A simple reflex vacuum agent in the two-square world never stops moving once both squares are clean. What is the basic reason?"
  options: ["Its rules are wrong", "It cannot see the other square and has no memory of it", "The world is stochastic", "Sucking takes two steps"]
  answer: B
  solution: |
    1. A simple reflex agent chooses its action from the current percept only.
    2. The percept says nothing about the other square, and the agent keeps no internal state, so it can never know both squares are clean.
    3. A model-based agent that remembers which squares it has seen clean can stop. So the reason is **B**.
    4. The rules themselves are sensible (A), and the world here is deterministic (C); D is simply false.
- q: "With 4 possible percepts and a lifetime of 3 steps, how many entries does a table-driven agent need?"
  options: ["12", "64", "84", "81"]
  answer: C
  solution: |
    1. The table needs one entry per percept *sequence* of length 1, 2 and 3.
    2. That is $4 + 4^2 + 4^3 = 4 + 16 + 64 = 84$.
    3. So the answer is **C**. 12 is $4 \times 3$ (counting percepts, not sequences); 64 counts only length-3 sequences; 81 is $3^4$, the wrong way round.
:::

## Exercises

:::exercise [easy] A thermostat agent
Write a simple reflex agent `thermostat(percept)` whose percept is the room temperature in
degrees Celsius. It returns `"heat"` below 19, `"cool"` above 23 and `"off"` otherwise
(19 and 23 themselves are `"off"`).

```python starter
def thermostat(percept):
    # your code here
    pass
```

```python tests
assert thermostat(15) == "heat"
assert thermostat(18.9) == "heat"
assert thermostat(19) == "off", "19 is inside the comfortable band"
assert thermostat(21) == "off"
assert thermostat(23) == "off", "23 is inside the comfortable band"
assert thermostat(23.5) == "cool"
```

:::solution
```python
def thermostat(percept):
    if percept < 19:
        return "heat"
    if percept > 23:
        return "cool"
    return "off"
```
Each branch is a **condition-action rule**. The agent needs no memory, because the current
temperature alone decides the right action: the relevant part of its environment is fully
observable.
:::
:::

:::exercise [easy] Sizing a lookup table
Write `table_entries(P, T)` that returns how many entries a table-driven agent needs with `P`
possible percepts and a lifetime of `T` steps.

```python starter
def table_entries(P, T):
    # your code here
    pass
```

```python tests
assert table_entries(4, 1) == 4
assert table_entries(4, 3) == 84
assert table_entries(1, 5) == 5, "one percept: one sequence of each length"
assert table_entries(2, 10) == 2046
```

:::solution
```python
def table_entries(P, T):
    return sum(P**t for t in range(1, T + 1))
```
There are $P^t$ percept sequences of length $t$, and the table needs one entry for each length
from 1 to $T$. For $P = 2$, $T = 10$ that is $2 + 4 + \dots + 1024 = 2^{11} - 2 = 2046$: a
geometric series, which is why the table grows exponentially with the lifetime.
:::
:::

:::exercise [medium] Classify two environments
Fill in the two dictionaries with the properties of the task environments of (a) solving a
crossword puzzle alone and (b) driving a taxi. Use the strings shown in the comments.

```python starter
crossword = {
    "observable": None,     # "fully" or "partially"
    "agents": None,         # "single" or "multi"
    "deterministic": None,  # True or False
    "episodic": None,       # True or False
    "discrete": None,       # True or False
}
taxi = {
    "observable": None,
    "agents": None,
    "deterministic": None,
    "episodic": None,
    "discrete": None,
}
```

```python tests
assert crossword == {"observable": "fully", "agents": "single", "deterministic": True,
                     "episodic": False, "discrete": True}, crossword
assert taxi["observable"] == "partially", "a taxi cannot see round corners or into other drivers' minds"
assert taxi["agents"] == "multi"
assert taxi["deterministic"] is False
assert taxi["episodic"] is False, "each decision affects the next ones"
assert taxi["discrete"] is False, "speeds and positions are continuous"
```

:::hint
For "episodic", ask: does an early decision change what happens later? In a crossword, an
early wrong word blocks later ones.
:::

:::solution
```python
crossword = {"observable": "fully", "agents": "single", "deterministic": True,
             "episodic": False, "discrete": True}
taxi = {"observable": "partially", "agents": "multi", "deterministic": False,
        "episodic": False, "discrete": False}
```
The whole crossword grid and its clues are visible, no one else plays, and writing a word has a
fixed effect, but early words constrain later ones, so it is sequential. The taxi is the hard
case on every axis: hidden information, other drivers, unpredictable outcomes, long-term
consequences and continuous quantities.
:::
:::

:::exercise [medium] A model-based vacuum agent
Write `make_agent()` that returns a fresh **model-based** agent function for the two-square
vacuum world. The agent sucks when the current square is dirty, remembers every square it has
seen clean (or cleaned), returns `"NoOp"` once it knows both are clean, and otherwise moves to
the other square. Each call to `make_agent()` must give an agent with its own empty memory.

```python starter
def make_agent():
    # create the agent's memory here, then define and return agent(percept)
    pass
```

```python tests
def run(agent, dirt, loc="A", steps=6):
    dirt = dict(dirt)
    actions = []
    for _ in range(steps):
        a = agent((loc, "Dirty" if dirt[loc] else "Clean"))
        actions.append(a)
        if a == "Suck":
            dirt[loc] = False
        elif a == "Right":
            loc = "B"
        elif a == "Left":
            loc = "A"
    return actions, dirt

acts, dirt = run(make_agent(), {"A": True, "B": True})
assert acts == ["Suck", "Right", "Suck", "NoOp", "NoOp", "NoOp"], acts
assert dirt == {"A": False, "B": False}
acts, _ = run(make_agent(), {"A": False, "B": False}, loc="B")
assert acts == ["Left", "NoOp", "NoOp", "NoOp", "NoOp", "NoOp"], acts
acts, _ = run(make_agent(), {"A": False, "B": True})
assert acts[:3] == ["Right", "Suck", "NoOp"], "each new agent must start with an empty memory"
```

:::hint
Use a closure: create a set inside `make_agent`, define `agent(percept)` inside it, and
return `agent`. Mutating the set with `.add` needs no `nonlocal`.
:::

:::solution
```python
def make_agent():
    known_clean = set()
    def agent(percept):
        location, status = percept
        known_clean.add(location)          # clean now, or after this Suck
        if status == "Dirty":
            return "Suck"
        if known_clean == {"A", "B"}:
            return "NoOp"
        return "Right" if location == "A" else "Left"
    return agent
```
The set `known_clean` is the agent's **internal state**. Because it is created inside
`make_agent`, each call builds a brand-new set, so two agents never share memory. Marking a
dirty square as clean before returning `Suck` is safe in this deterministic world, where sucking
always works; in a world where sucking sometimes failed, the model would have to wait for the
next percept to confirm it.
:::
:::

:::exercise [hard] Can you measure it?
Generalise the water-jug example. Write `can_measure(caps, target)` where `caps = (A, B)` are
the jug capacities. Starting from two empty jugs, with the actions fill, empty and pour, return
`True` if some reachable state has exactly `target` litres in either jug.

```python starter
from collections import deque

def can_measure(caps, target):
    # your code here
    pass
```

```python tests
assert can_measure((4, 3), 2) is True
assert can_measure((5, 3), 4) is True
assert can_measure((6, 4), 3) is False, "both capacities are even, so every amount is even"
assert can_measure((6, 4), 2) is True
assert can_measure((7, 5), 0) is True, "the start state already has 0 litres"
assert can_measure((3, 3), 1) is False
assert can_measure((9, 4), 6) is True
```

:::hint
Write a function that returns the six successor states of `(a, b)`, then explore every
reachable state with a queue and a `seen` set, checking the goal on each state you take out.
:::

:::solution
```python
from collections import deque

def can_measure(caps, target):
    A, B = caps
    def successors(state):
        a, b = state
        ab = min(a, B - b)
        ba = min(b, A - a)
        return [(A, b), (a, B), (0, b), (a, 0), (a - ab, b + ab), (a + ba, b - ba)]
    start = (0, 0)
    seen = {start}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        if target in s:
            return True
        for t in successors(s):
            if t not in seen:
                seen.add(t)
                queue.append(t)
    return False
```
The state space has at most $(A + 1)(B + 1)$ states, so the search always ends. A number theory
fact predicts the answers: the amounts you can measure are exactly the multiples of
$\gcd(A, B)$ up to $\max(A, B)$. With jugs of 6 and 4 litres every amount is a multiple of 2,
so 3 is impossible. The program discovers this without knowing any number theory, which is the
attraction of search: formulate the problem and let the machine explore.
:::
:::

:::exercise [hard] Missionaries and cannibals
Three missionaries and three cannibals must cross a river in a boat that holds one or two
people. If cannibals ever outnumber missionaries on either bank (where at least one missionary
is present), the missionaries are eaten. A state is `(m, c, boat_left)`: missionaries and
cannibals on the **left** bank and whether the boat is there. Everyone starts on the left.

Write `successors(state)` returning the set of **legal** states reachable in one crossing, and
`min_crossings()` returning the fewest crossings needed to get everyone to the right bank.

```python starter
from collections import deque

def successors(state):
    # your code here
    pass

def min_crossings():
    # your code here
    pass
```

```python tests
assert successors((3, 3, True)) == {(3, 2, False), (3, 1, False), (2, 2, False)}, successors((3, 3, True))
assert successors((3, 1, False)) == {(3, 2, True), (3, 3, True)}, successors((3, 1, False))
for s in successors((2, 2, False)):
    assert s[2] is True, "the boat must change sides"
assert min_crossings() == 11
```

:::hint
A crossing moves `(dm, dc)` people, one of `(1,0), (2,0), (0,1), (0,2), (1,1)`, from the boat's
bank to the other. A bank is safe when it has no missionaries or at least as many missionaries
as cannibals; check both banks, the right bank holding `(3 - m, 3 - c)`.
:::

:::solution
```python
from collections import deque

def safe(m, c):
    return 0 <= m <= 3 and 0 <= c <= 3 and (m == 0 or m >= c) and (3 - m == 0 or 3 - m >= 3 - c)

def successors(state):
    m, c, left = state
    sign = -1 if left else 1               # people leave the left bank if the boat is there
    result = set()
    for dm, dc in [(1, 0), (2, 0), (0, 1), (0, 2), (1, 1)]:
        nm, nc = m + sign * dm, c + sign * dc
        if safe(nm, nc):
            result.add((nm, nc, not left))
    return result

def min_crossings():
    start, goal = (3, 3, True), (0, 0, False)
    dist = {start: 0}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        if s == goal:
            return dist[s]
        for t in successors(s):
            if t not in dist:
                dist[t] = dist[s] + 1
                queue.append(t)
    return None
```
`safe` checks the range and both banks; the condition `m == 0 or m >= c` says a bank is safe if
it has no missionaries or they are not outnumbered. The search space is tiny (at most
$4 \times 4 \times 2 = 32$ states), and breadth-first search returns the classic answer of 11
crossings. The puzzle, first used as an AI example by Saul Amarel in 1968, is a lesson in
formulation: the obvious state (who is where, boat position, who is *in* the boat) is
needlessly detailed, and counting the left bank is all you need.
:::
:::

:::summary
- AI can be defined by thinking or acting, humanly or rationally; this module builds **rational agents** that choose actions expected to maximise a **performance measure**.
- An **agent** maps its **percept sequence** to actions; the **agent function** is the abstract mapping, the **agent program** the code that implements it.
- Rational is not omniscient: it maximises *expected* performance given the percepts so far and prior knowledge, and it should gather information and learn.
- Specify a task with **PEAS**, then classify it: observable, single/multi-agent, deterministic, episodic, static, discrete, known. These properties decide which methods apply.
- Agent designs grow from **simple reflex** to **model-based** (internal state), **goal-based** (search, planning), **utility-based** (trade-offs under uncertainty) and **learning** agents; a lookup table is correct but exponentially large.
- A search **problem formulation** gives states, initial state, actions, transition model, goal test and action costs; good **abstraction** keeps the state space small.
:::
