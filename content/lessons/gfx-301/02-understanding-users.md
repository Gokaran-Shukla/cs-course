---
title: "Understanding users"
minutes: 85
objectives:
  - "Choose a research method by asking whether you need to know what people say or what they do, and why or how many"
  - "Plan and run an interview with open, non-leading questions about real past behaviour"
  - "Observe people in context and keep observations separate from interpretations"
  - "Code qualitative data into themes, and measure agreement between coders with Cohen's kappa"
  - "Estimate how many participants you need, and turn findings into personas, scenarios and task analyses"
---

A team building a budgeting app ran a survey. Eighty per cent of the people who answered said
they would "definitely use" a feature that automatically sorted every purchase into a category.
The team spent three months building it. Six weeks after launch, fewer than one user in twenty
had opened it twice. Then a designer spent an afternoon sitting beside five people while they
did their monthly budget. None of them cared about categories. What they actually did was check
one number, "can I afford this weekend?", and three of them kept a note on their phone because
the app could not answer that question in one glance. The survey had asked what people *would*
like; the afternoon showed what they *did*. This lesson is about finding out what people
actually need, before you build, with methods that are cheap, systematic and honest about their
limits.

## Ask, watch or measure: choosing a method

**User research** is the systematic study of the people who will use a system: their goals,
tasks, context, abilities and frustrations. The first rule follows from the hook and is worth
learning by heart: **what people say and what people do are different things**. People are poor
at predicting their own future behaviour, at explaining why they do things, and at remembering
how often they do them. They are good at describing specific recent events and at showing you
what they do.

Methods can be placed on two axes. **Attitudinal** methods collect what people *say* (opinions,
beliefs, stated needs); **behavioural** methods record what people *do*. **Qualitative** methods
answer *why* and *how*, usually with few people and rich data; **quantitative** methods answer
*how many* and *how much*, with many people and numbers.

| | Qualitative (why, how) | Quantitative (how many, how much) |
|---|---|---|
| **Behavioural** (do) | contextual inquiry, observation, diary studies, usability tests | analytics, A/B tests, logged task times |
| **Attitudinal** (say) | interviews, focus groups | surveys, ratings, questionnaires |

No cell is best. A good research plan starts from a **research question** ("why do people abandon
their budget after the first month?") and picks the methods that can answer it. Early in a
project, when you do not yet know what matters, qualitative methods find the questions; later,
quantitative methods measure how common the answers are. Mixing them is called
**triangulation**: when an interview, an observation and the usage logs agree, you can trust the
finding.

Who do you study? Not "users" in general, but people who match the **target population** in the
ways that matter for the task: experience, context, abilities, devices. Recruiting only friends,
colleagues or enthusiastic early adopters gives you a **biased sample**: their needs are not
everyone's. Make a short **screener**, a few questions that check a candidate fits, and recruit
across the range you care about, including people with disabilities (lesson 6).

## Interviews: asking well

A **user interview** is a one-to-one conversation, usually 30 to 60 minutes, guided by a short
**discussion guide**: the topics and key questions in a rough order. It is semi-structured: you
follow the guide, but you follow the participant more.

The quality of an interview is decided by its questions:

* **Ask about specific past behaviour, not opinions or the future.** "Tell me about the last time
  you planned a trip" produces real detail; "Would you use a trip planner?" produces a polite
  guess. Future-tense, hypothetical questions are the source of the hook's misleading 80%.
* **Ask open questions.** An **open question** cannot be answered with yes or no ("How did you
  decide which flight to book?"). A **closed question** can ("Did you compare prices?"). Closed
  questions are fine for checking a fact, but they stop the story.
* **Never lead.** A **leading question** suggests its own answer: "Don't you find the checkout
  confusing?", "How much do you love the new design?". People like to please the interviewer, so
  they agree.
* **One thing at a time.** A **double-barrelled question** asks two things at once ("Was the app
  fast and easy to use?"), and you cannot tell which part the answer is about.
* **Probe.** When something interesting comes up, ask "Can you tell me more about that?", "Why was
  that?", "What happened next?", "Can you show me?". Then be quiet. Silence feels awkward, and
  participants fill it, often with the most useful thing they say.

| Weak question | Problem | Better |
|---|---|---|
| Would you use a feature that tracks your spending? | hypothetical, closed | Tell me about the last time you checked how much you had spent. |
| Don't you think the old version was better? | leading | How does the new version compare with how you worked before? |
| Is the app quick and reliable? | double-barrelled, closed | Tell me about a time the app let you down. |
| How often do you budget? | asks for an estimate people are bad at | When did you last sit down to look at your budget? Walk me through it. |

Checking questions is mechanical enough that a small program can catch the obvious problems.
This toy **question linter** is the sort of tool you might run over a discussion guide before a
pilot interview:

```javascript run
const OPENERS = ["what", "how", "why", "tell me", "describe", "walk me", "show me", "when", "where", "who"];
const CLOSED = ["do", "does", "did", "is", "are", "was", "were", "would", "will", "can", "could", "have", "has", "should"];
const LEADING = ["don't you", "wouldn't you", "isn't it", "aren't you", "love", "hate", "obviously", "easy", "confusing"];

function lint(question) {
  const q = question.toLowerCase().trim();
  const problems = [];
  const first = q.split(/\s+/)[0];
  if (CLOSED.includes(first)) problems.push("closed (yes/no) question");
  if (LEADING.some((w) => q.includes(w))) problems.push("may be leading");
  if (/\bwould you\b|\bwill you\b|\bif there were\b/.test(q)) problems.push("hypothetical / future");
  if (/\band\b|\bor\b/.test(q) && q.split(/\band\b|\bor\b/).length > 1 && !OPENERS.some((o) => q.startsWith(o)))
    problems.push("possibly double-barrelled");
  return problems;
}

const guide = [
  "Tell me about the last time you planned a trip.",
  "Would you use a feature that tracks your spending?",
  "Don't you find the checkout confusing?",
  "Was the app fast and easy to use?",
  "How did you choose which hotel to book?",
];
for (const q of guide) {
  const p = lint(q);
  console.log((p.length ? "CHECK  " : "ok     ") + q + (p.length ? "  <- " + p.join("; ") : ""));
}
```

A linter like this is crude: it cannot understand meaning, and it would miss "How much do you
enjoy our wonderful new design?". Use it as a spell-checker for habits, not as a judge.

Two practical points. **Record** (audio, with permission) so that you can listen instead of
scribbling, and so that quotes are exact. And interview in pairs if you can: one person talks,
the other takes notes and watches for the moments worth probing.

:::important Research ethics
People who take part in research trust you. Before any session, get **informed consent**: explain
in plain words what the study is for, what you will record, how the data will be stored and
used, that taking part is voluntary and that they can stop at any time without giving a reason.
Collect only the personal data you need (**data minimisation**), store it securely, remove names
and identifying details from notes and quotes (**anonymisation** or, more precisely, using
pseudonyms such as P1, P2), and delete recordings when you no longer need them. Pay people fairly
for their time. Take extra care with children and with anyone who may feel unable to say no, such
as your own employees or patients of a clinic you work with. Many organisations require an
ethics review before research with people; find out the rules where you work before you start.
:::

## Watching: observation and contextual inquiry

Interviews still rely on what people say. To see what they do, go where they do it. In
**contextual inquiry**, described by Hugh Beyer and Karen Holtzblatt in *Contextual Design*, you
observe someone doing their real work in their real setting and talk with them as you go. The
model is **master and apprentice**: the participant is the expert in their work and you are
learning it. You watch, ask "why did you do that?" at natural pauses, and check your
understanding aloud ("So you copy this into the spreadsheet because the system can't filter by
date. Is that right?"), letting them correct you.

Look especially for:

* **Workarounds**: sticky notes on monitors, spreadsheets beside the "real" system, printed lists,
  photos of screens. Each one marks a need the system does not meet. The phone note in the hook
  was one.
* **Breakdowns**: moments where work stops, slows or goes wrong, and what people do to recover.
* **Interruptions and context**: noise, other people, one hand busy, poor connection, gloves.
  Designing for the context people are really in is a large part of designing well.
* **Artefacts**: the forms, notes, documents and devices people use alongside your system.

When you write field notes, keep **observations** (what you saw and heard) separate from
**interpretations** (what you think it means). "P3 wrote the total on a sticky note and stuck it
to the monitor" is an observation; "P3 doesn't trust the system's total" is an interpretation, and
possibly wrong (perhaps they just need it visible while using another program). A simple
two-column note format keeps you honest, and lets a teammate disagree with your interpretation
without disputing the facts.

Other observational methods trade depth for scale. In a **diary study**, participants record
events as they happen over days or weeks (useful for things that happen rarely or slowly).
**Analytics**, logs of what users do in your product, show the behaviour of everyone but cannot
show why, nor anything that happens outside the product.

## Making sense: coding, themes and agreement

After a handful of interviews and observations you will have hours of recordings and pages of
notes. Turning them into findings is called **qualitative analysis**. A widely used approach is
**thematic analysis** (described by Virginia Braun and Victoria Clarke): read the data closely,
attach short labels called **codes** to meaningful pieces of it ("checks balance before buying",
"distrusts automatic categories"), then group related codes into **themes**, patterns that
answer your research question.

A low-tech version that teams love is the **affinity diagram**: write each observation on a
sticky note, put them all on a wall, and move them around until notes that belong together form
clusters; then name each cluster. Whether on a wall or in a spreadsheet, two numbers help you
judge a theme:

* **Breadth**: how many *participants* mentioned it. A theme raised by 6 of 8 people matters more
  than one raised 12 times by a single talkative person.
* **Depth or severity**: how much it hurts when it happens.

```python run
import pandas as pd

notes = pd.DataFrame([
    ("P1", "checks balance before weekend spending",  "afford-check"),
    ("P1", "keeps separate note of fixed bills",       "workaround"),
    ("P1", "ignores category charts",                  "categories-unused"),
    ("P2", "asks partner before big purchases",        "shared-money"),
    ("P2", "checks balance before weekend spending",   "afford-check"),
    ("P3", "spreadsheet next to app for bills",        "workaround"),
    ("P3", "checks balance on payday",                 "afford-check"),
    ("P3", "checks balance again two days later",      "afford-check"),
    ("P3", "checks balance on Friday",                 "afford-check"),
    ("P4", "renamed categories then gave up",          "categories-unused"),
    ("P4", "shares a card with partner",               "shared-money"),
    ("P5", "phone note with amount left this month",   "workaround"),
    ("P5", "asks 'can I afford it?' before buying",    "afford-check"),
], columns=["participant", "note", "code"])

summary = (notes.groupby("code")
                .agg(mentions=("note", "size"), participants=("participant", "nunique"))
                .sort_values(["participants", "mentions"], ascending=False))
print(summary)
print()
print("Participants per code:")
print(notes.groupby("code")["participant"].unique())
```

Notice that `afford-check` is mentioned most *and* by the most people, while P3 alone accounts
for three of its six mentions. Counting participants, not mentions, protects you from one vocal
person.

When codes drive decisions, check that they are not just one person's reading. Have two people
code the same notes independently and measure their agreement. Raw percentage agreement
overstates it, because two coders who guess will agree sometimes by chance. **Cohen's kappa**
corrects for this:

$$
\kappa = \frac{p_o - p_e}{1 - p_e}
$$

where $p_o$ is the observed proportion of agreement and $p_e$ is the agreement expected by
chance, computed from how often each coder used each code: $p_e = \sum_k p_{A,k}\,p_{B,k}$.
$\kappa = 1$ is perfect agreement, $0$ is no better than chance. As a rough guide, values above
about 0.6 are usually considered substantial and above 0.8 very strong.

:::example Do two coders agree?
**Problem.** Two researchers each coded the same 20 notes into four codes: `nav` (navigation
problems), `search`, `price` and `trust`. Compute $p_o$, $p_e$ and $\kappa$.

**Plan.** Compare the two lists position by position for $p_o$. For $p_e$, multiply the two
coders' proportions for each code and add. Then apply the formula.

**Solution.**

1. Count agreements: 16 of the 20 positions match, so $p_o = 0.80$.
2. Coder A used nav 7, search 5, price 4, trust 4 times; coder B used nav 6, search 5, price 5,
   trust 4 times.
3. $p_e = (7\cdot6 + 5\cdot5 + 4\cdot5 + 4\cdot4)/20^2 = 103/400 = 0.2575$.
4. $\kappa = (0.80 - 0.2575)/(1 - 0.2575) \approx 0.73$.

```python run
from collections import Counter

A = "nav nav search search price nav trust trust price search nav price trust nav search search price trust nav nav".split()
B = "nav search search search price nav trust price price search nav price trust nav nav search price trust nav trust".split()

n = len(A)
p_o = sum(a == b for a, b in zip(A, B)) / n
ca, cb = Counter(A), Counter(B)
p_e = sum(ca[k] * cb[k] for k in ca.keys() | cb.keys()) / n**2
kappa = (p_o - p_e) / (1 - p_e)
print(f"agreement {p_o:.2f}, chance {p_e:.4f}, kappa {kappa:.2f}")
for a, b in zip(A, B):
    if a != b:
        print("  disagree:", a, "vs", b)
```

**Check.** $\kappa \approx 0.73$ is substantial agreement. The printed disagreements are the
useful part: three of the four involve `nav`, which suggests the two coders understand that code
differently. The next step is to sharpen its definition in the **codebook** (the written list of
codes with definitions and examples) and recode.
:::

## How many people is enough?

Qualitative research does not aim for statistical significance; it aims to find the important
patterns. Still, "how many interviews?" has a useful mathematical answer. Suppose some need is
held by a fraction $p$ of your population and each participant independently either has it or
not. The probability that at least one of $n$ participants has it, so that you have a chance to
see it, is

$$
P(\text{seen}) = 1 - (1 - p)^n .
$$

Solving $1 - (1-p)^n \ge c$ for $n$ gives $n \ge \ln(1-c)/\ln(1-p)$. The same formula will
reappear in lesson 4 as the famous "five users" rule.

```python run
import math

def interviews_needed(p, confidence):
    return math.ceil(math.log(1 - confidence) / math.log(1 - p))

for p in (0.5, 0.3, 0.2, 0.1, 0.05):
    row = [f"{1 - (1 - p) ** n:.0%}" for n in (3, 5, 8, 12)]
    print(f"need held by {p:4.0%}: seen with 3/5/8/12 people = {row};"
          f" 90% sure needs {interviews_needed(p, 0.9)}")
```

The table shows **diminishing returns**: common needs show up in the first few sessions, and
rarer ones need many more. In practice, researchers watch for **saturation**: the point where new
sessions stop producing new codes. A common pattern is 5 to 12 interviews per distinct user group;
if you have three very different groups (say buyers, sellers and administrators), you need that
many for *each*.

:::example Planning a study
**Problem.** A clinic's booking app is used by patients and by reception staff. You want to be
90% sure of meeting any need shared by at least 20% of each group. How many sessions should you
plan?

**Plan.** Use $n \ge \ln(1-c)/\ln(1-p)$ with $c = 0.9$ and $p = 0.2$, once per group.

**Solution.**

1. $\ln(0.1) / \ln(0.8) = -2.303 / -0.223 \approx 10.3$, so $n = 11$ per group.
2. Two groups, so plan 22 sessions.
3. Practical check: reception staff are few and busy. If you can only get 6, then
   $1 - 0.8^6 \approx 0.74$: you have about a 74% chance of meeting each 20% need, and you should
   say so in your report.

**Check.** $1 - 0.8^{11} \approx 0.914 \ge 0.9$ and $1 - 0.8^{10} \approx 0.893 < 0.9$, so 11 is the
smallest number that works. The model assumes independent, randomly chosen participants; a
biased sample breaks it no matter how large it is.
:::

## From findings to design: personas, scenarios and task analysis

Findings must be carried into design decisions, by people who were not in the room. Several
artefacts help.

A **persona** is a short, concrete description of a fictional person who represents a group of
real users found in your research: their goals, context, frustrations and abilities, with a name
and a few details that make them memorable. Alan Cooper popularised personas in *The Inmates Are
Running the Asylum*. Their power is focus: "Would Amira, who checks her balance on the bus with
one hand, understand this?" is a sharper question than "Would users understand this?". Their danger
is invention: a persona made up in a meeting, or built from stereotypes, gives false confidence.
Every detail should trace back to data.

A **scenario** is a short story of a persona achieving a goal in context ("On Friday evening,
Amira wants to know whether she can afford a concert ticket..."). Scenarios are the bridge to
prototypes (lesson 3) and to usability-test tasks (lesson 4). A **journey map** lays a scenario out
over time, with what the person does, thinks and feels at each step, and marks the low points
where design can help most.

For work with clear steps, **hierarchical task analysis** (HTA) breaks a goal into subtasks, and
subtasks into actions, with a **plan** saying in what order they are done. It is a tree, and like
any tree it is easy to represent in code:

```python run
hta = ("Pay a bill", [
    ("Find the bill", [
        ("Open the app", []),
        ("Go to Bills", []),
        ("Pick the bill", []),
    ]),
    ("Check the amount", []),
    ("Confirm payment", [
        ("Choose the account", []),
        ("Enter the security code", []),
        ("Press Pay", []),
    ]),
])

def show(node, depth=0):
    name, children = node
    print("  " * depth + ("- " if depth else "") + name)
    for child in children:
        show(child, depth + 1)

def actions(node):
    """The leaves: the actions a person actually performs."""
    name, children = node
    return [name] if not children else [a for c in children for a in actions(c)]

show(hta)
print("\nActions in order:", len(actions(hta)))
print(" -> ".join(actions(hta)))
```

Counting leaves gives a first measure of effort, and the tree shows where steps could be merged or
removed: does the user really need to "Go to Bills" if the app can show the next bill due on its
home screen?

:::warning Common mistakes
1. **Asking people to design for you.** "What features do you want?" gets a wish list. Ask about
   their goals and problems; designing the solution is your job.
2. **Believing predictions.** "I would use that every day" is not evidence. Past behaviour is.
3. **Leading questions and nodding.** Your tone and reactions lead as much as your words. Stay
   neutral and curious, even when you hear criticism of something you built.
4. **Counting mentions instead of people.** One talkative participant can dominate a sticky-note
   wall. Count how many participants support each theme.
5. **Mixing observation and interpretation.** Write down what happened, then separately what you
   think it means, so that others can check your reasoning.
6. **Recruiting whoever is convenient.** Colleagues, friends and power users are not your
   population. A small but well-chosen sample beats a large biased one.
7. **Personas from imagination.** A persona with no research behind it is a stereotype with a name.
:::

:::quiz Quick check
- q: "You want to know why people stop using a fitness app after two weeks. Which method is the best *first* step?"
  options: ["A survey asking 'Would you use the app more if it had reminders?'", "Interviews asking recent ex-users to walk through their last weeks with the app", "An A/B test of two icon colours", "Counting daily active users in the analytics"]
  answer: B
  solution: |
    1. The question is *why*, and you do not yet know the possible reasons: that calls for a qualitative method.
    2. B asks about specific past behaviour of exactly the people who stopped: good.
    3. A is a hypothetical, closed, leading question. C tests a detail before you know the problem. D tells you *how many* stop and *when*, not why.
    4. So the answer is **B**; analytics would be a good *second* step to measure how common each reason is.
- q: "Which interview questions are leading or hypothetical? Select all that apply."
  type: multi
  options: ["Wouldn't it be easier with a search box?", "Tell me about the last time you looked for a recipe.", "Would you pay for a premium version?", "What happened after you pressed Save?"]
  answer: [A, C]
  solution: |
    1. A suggests its own answer ("wouldn't it be easier"): leading.
    2. B asks about a specific past event with an open question: good.
    3. C asks for a prediction about future behaviour: hypothetical, and closed.
    4. D is open and about what actually happened: good.
    5. So the answer is **A and C**.
- q: "Two coders agree on 90% of items, and the chance agreement p_e is 0.5. What is Cohen's kappa?"
  options: ["0.9", "0.8", "0.4", "0.45"]
  answer: B
  solution: |
    1. κ = (p_o − p_e)/(1 − p_e).
    2. Substitute: (0.9 − 0.5)/(1 − 0.5) = 0.4/0.5 = 0.8.
    3. So κ = **0.8**, option B. A is raw agreement, which ignores chance; C is the numerator alone; D divides by 2 wrongly from 0.9.
- q: "A need is shared by 10% of users. Roughly what is the chance that at least one of 5 randomly chosen participants has it?"
  options: ["50%", "about 41%", "10%", "about 59%"]
  answer: B
  solution: |
    1. P(seen) = 1 − (1 − p)^n = 1 − 0.9^5.
    2. 0.9^5 = 0.59049, so P = 0.40951, about **41%** (B).
    3. A wrongly adds 5 × 10%. D is 0.9^5, the chance of *missing* it. C ignores that there are five people.
- q: "In field notes, which of these is an observation rather than an interpretation?"
  options: ["P2 is frustrated with the search.", "P2 typed three different spellings of the product name before finding it.", "P2 doesn't understand the menu.", "P2 prefers the old version."]
  answer: B
  solution: |
    1. An observation records what was seen or heard, without inference.
    2. B describes exactly what P2 did.
    3. A, C and D each infer a feeling, an understanding or a preference: possibly right, but interpretations to be checked.
    4. So the answer is **B**.
:::

## Exercises

:::exercise [easy] Breadth of a theme
Write `participants_per_code(rows)`, where `rows` is a list of `(participant, code)` pairs, that
returns a dict from code to the **number of distinct participants** who mentioned it.

```python starter
def participants_per_code(rows):
    # your code here
    pass
```

```python tests
rows = [("P1", "a"), ("P1", "a"), ("P1", "a"), ("P2", "b"), ("P3", "a"), ("P3", "b")]
r = participants_per_code(rows)
assert r == {"a": 2, "b": 2}, f"expected a: 2, b: 2, got {r}"
assert participants_per_code([]) == {}, "no rows, no codes"
assert participants_per_code([("P9", "x")]) == {"x": 1}
```

:::solution
```python
def participants_per_code(rows):
    seen = {}
    for participant, code in rows:
        seen.setdefault(code, set()).add(participant)
    return {code: len(people) for code, people in seen.items()}
```
A **set** per code removes repeats, so P1's three mentions of `a` count once. This is the "count
people, not mentions" rule in code.
:::
:::

:::exercise [easy] Open or closed? (JavaScript)
Write `isOpen(question)` that returns `true` if a question starts (ignoring case and leading
spaces) with one of: what, how, why, when, where, who, tell me, describe, walk me, show me; and
`false` otherwise.

```javascript starter
function isOpen(question) {
  // your code here
}
```

```javascript tests
{
  assert(isOpen("Tell me about your last trip.") === true, "tell me is open");
  assert(isOpen("  How did you choose?") === true, "leading spaces are ignored");
  assert(isOpen("WHY was that?") === true, "case is ignored");
  assert(isOpen("Did you compare prices?") === false, "did is closed");
  assert(isOpen("Whatever happened?") === false, "whole words only: 'whatever' is not 'what'");
}
```

:::hint
Lower-case and trim the question, then check `startsWith(opener + " ")` for each opener. Adding the
space makes "whatever" fail.
:::

:::solution
```javascript
const OPEN_STARTS = ["what", "how", "why", "when", "where", "who", "tell me", "describe", "walk me", "show me"];

function isOpen(question) {
  const q = question.trim().toLowerCase();
  return OPEN_STARTS.some((w) => q.startsWith(w + " "));
}
```
Checking for the opener followed by a space is a cheap way to match whole words. A real tool would
also handle punctuation ("How?"), but the idea is the same.
:::
:::

:::exercise [medium] Cohen's kappa
Write `cohen_kappa(a, b)` for two equal-length lists of codes. If chance agreement $p_e$ is 1 (both
coders used one single, identical code throughout), return `1.0`.

```python starter
def cohen_kappa(a, b):
    # your code here
    pass
```

```python tests
A = "nav nav search search price nav trust trust price search nav price trust nav search search price trust nav nav".split()
B = "nav search search search price nav trust price price search nav price trust nav nav search price trust nav trust".split()
assert abs(cohen_kappa(A, B) - 0.7306397) < 1e-6, "the lesson's example"
assert cohen_kappa(["x", "y", "x"], ["x", "y", "x"]) == 1.0, "identical lists"
assert abs(cohen_kappa(["x", "y"], ["y", "x"]) - (-1.0)) < 1e-9, "complete disagreement can be negative"
assert cohen_kappa(["x", "x"], ["x", "x"]) == 1.0, "p_e = 1 case"
```

:::hint
Use `collections.Counter` for each coder's code counts. $p_e = \sum_k (n_{A,k}/n)(n_{B,k}/n)$ over
every code either coder used.
:::

:::solution
```python
from collections import Counter

def cohen_kappa(a, b):
    n = len(a)
    p_o = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    p_e = sum(ca[k] * cb[k] for k in ca.keys() | cb.keys()) / n**2
    if p_e == 1:
        return 1.0
    return (p_o - p_e) / (1 - p_e)
```
Kappa can be negative: agreement worse than chance, as in the third test, usually means the coders
understand a code in opposite ways. The special case avoids dividing by zero when there is nothing
to disagree about.
:::
:::

:::exercise [medium] How many sessions?
Write `prob_seen(p, n)` (the chance that at least one of `n` participants has a need held by
fraction `p`) and `sessions_needed(p, confidence)` (the smallest whole `n` with
`prob_seen(p, n) >= confidence`). Find the answer by a loop or by the formula, but make sure it is
the *smallest* such `n`.

```python starter
def prob_seen(p, n):
    # your code here
    pass

def sessions_needed(p, confidence):
    # your code here
    pass
```

```python tests
assert abs(prob_seen(0.1, 5) - 0.40951) < 1e-9
assert sessions_needed(0.2, 0.9) == 11, "the lesson's worked example"
assert sessions_needed(0.5, 0.75) == 2, "1 - 0.5**2 = 0.75 exactly"
assert sessions_needed(0.31, 0.85) == 6
for p in (0.05, 0.2, 0.5):
    n = sessions_needed(p, 0.9)
    assert prob_seen(p, n) >= 0.9 and prob_seen(p, n - 1) < 0.9, "must be the smallest n"
```

:::hint
The formula $\lceil \ln(1-c)/\ln(1-p) \rceil$ can be off by one when the ratio is a whole number
plus a tiny floating-point error (try $p = 0.5$, $c = 0.75$). A simple loop that increases `n`
until `prob_seen` reaches the target avoids that.
:::

:::solution
```python
def prob_seen(p, n):
    return 1 - (1 - p) ** n

def sessions_needed(p, confidence):
    n = 0
    while prob_seen(p, n) < confidence - 1e-12:
        n += 1
    return n
```
The loop is exact and fast for any realistic numbers. The small tolerance `1e-12` handles cases like
$1 - 0.5^2 = 0.75$, where floating-point arithmetic might give `0.7499999999`. With $p = 0.31$
(a value you will meet again in lesson 4), 6 people give an 89% chance.
:::
:::

:::exercise [hard] Affinity clusters
On an affinity wall, two notes belong in the same cluster if they share a tag, directly or through a
chain of notes. Write `clusters(notes)`, where `notes` maps a note id to a set of tags, that returns
a list of clusters, each a **sorted list** of note ids, with the clusters sorted by size (largest
first) and then by their first id.

```python starter
def clusters(notes):
    # your code here
    pass
```

```python tests
notes = {
    "n1": {"bills", "workaround"},
    "n2": {"workaround"},
    "n3": {"afford"},
    "n4": {"afford", "weekend"},
    "n5": {"weekend"},
    "n6": {"partner"},
    "n7": {"bills"},
}
assert clusters(notes) == [["n1", "n2", "n7"], ["n3", "n4", "n5"], ["n6"]], clusters(notes)
assert clusters({}) == []
assert clusters({"a": set(), "b": set()}) == [["a"], ["b"]], "untagged notes are alone"
```

:::hint
Build a graph whose nodes are notes, with an edge between two notes that share a tag; the clusters
are its **connected components**. `networkx` has `connected_components`, or you can write a
breadth-first search. To avoid comparing every pair, first map each tag to the notes that carry it.
:::

:::solution
```python
import networkx as nx

def clusters(notes):
    g = nx.Graph()
    g.add_nodes_from(notes)
    by_tag = {}
    for note, tags in notes.items():
        for t in tags:
            by_tag.setdefault(t, []).append(note)
    for members in by_tag.values():
        for other in members[1:]:
            g.add_edge(members[0], other)    # a star per tag is enough to connect them
    comps = [sorted(c) for c in nx.connected_components(g)]
    return sorted(comps, key=lambda c: (-len(c), c[0]))
```
Linking each tag's notes in a star rather than every pair keeps the graph small: $k-1$ edges per tag
instead of $k(k-1)/2$. Real affinity diagramming is a human judgement about *meaning*, not shared
keywords, but this is how tools suggest first groupings; and the "chain" rule shows a weakness:
one note tagged with two unrelated tags can merge two clusters that should stay apart.
:::
:::

:::exercise [hard] A better question linter (JavaScript)
Write `lintQuestion(q)` that returns an array of problem labels, in this order, for each that applies:

* `"closed"`: the first word is one of do, does, did, is, are, was, were, can, could, have, has,
  would, will, should. A first word ending in **n't** counts as the word without it
  ("don't" is "do", "isn't" is "is"), except that "won't" counts as "will";
* `"leading"`: contains one of "don't you", "wouldn't you", "isn't it", "aren't you", "love",
  "hate", "obviously";
* `"hypothetical"`: contains the words "would you", "will you" or "if there were";
* `"double"`: the question is closed **and** contains "and" or "or" as a whole word.

Matching ignores case and punctuation attached to the first word.

```javascript starter
function lintQuestion(q) {
  // your code here
}
```

```javascript tests
{
  const s = (x) => JSON.stringify(lintQuestion(x));
  assert(s("Tell me about the last time you shopped.") === "[]", "a good question");
  assert(s("Would you use it?") === '["closed","hypothetical"]', "got " + s("Would you use it?"));
  assert(s("Don't you love it?") === '["closed","leading"]', "don't counts as do: got " + s("Don't you love it?"));
  assert(s("Won't you try it?") === '["closed"]', "won't counts as will: got " + s("Won't you try it?"));
  assert(s("Was it fast and easy?") === '["closed","double"]', "got " + s("Was it fast and easy?"));
  assert(s("How did you find and compare hotels?") === "[]", "open questions may use 'and'");
  assert(s("Is it ORIGINAL or obviously copied?") === '["closed","leading","double"]', "got " + s("Is it ORIGINAL or obviously copied?"));
  assert(s("Is this the brand?") === '["closed"]', "'brand' contains 'and' but not as a whole word");
}
```

:::hint
Lower-case and trim first. Take the first word with `s.split(/\s+/)[0]`, remove any punctuation
except the apostrophe, then handle "won't" and the `n't` ending. For whole words use a regular
expression with `\b`, such as `/\b(and|or)\b/`.
:::

:::solution
```javascript
const CLOSED_WORDS = ["do", "does", "did", "is", "are", "was", "were", "can", "could", "have", "has", "would", "will", "should"];
const LEADING_PHRASES = ["don't you", "wouldn't you", "isn't it", "aren't you", "love", "hate", "obviously"];

function firstWord(s) {
  let w = (s.split(/\s+/)[0] || "").replace(/[^a-z']/g, "");
  if (w === "won't") return "will";
  return w.endsWith("n't") ? w.slice(0, -3) : w;
}

function lintQuestion(q) {
  const s = q.trim().toLowerCase();
  const out = [];
  const closed = CLOSED_WORDS.includes(firstWord(s));
  if (closed) out.push("closed");
  if (LEADING_PHRASES.some((p) => s.includes(p))) out.push("leading");
  if (/\bwould you\b|\bwill you\b|\bif there were\b/.test(s)) out.push("hypothetical");
  if (closed && /\b(and|or)\b/.test(s)) out.push("double");
  return out;
}
```
"Don't you...?" is a yes/no question just like "Do you...?", so `firstWord` strips the `n't`
ending before the lookup; "won't" is irregular and needs its own case. Whole-word matching with
`\b` stops "brand" from counting as "and". Restricting `double` to closed questions avoids flagging
good open questions such as "How did you find and compare hotels?", where "and" joins two parts of
one story. When a rule is fuzzy like this, write the examples (the tests) first, then the code.
:::
:::

:::summary
- **What people say differs from what they do.** Prefer methods that observe behaviour, and ask about specific past events rather than opinions or predictions.
- Choose methods on two axes, **attitudinal vs behavioural** and **qualitative vs quantitative**, starting from a research question; combine them to **triangulate**.
- Good interview questions are **open**, **neutral**, about **one thing** and about **real past behaviour**; probe, then stay quiet. Always get **informed consent** and protect participants' data.
- **Contextual inquiry** treats the participant as the master of their work; look for workarounds and breakdowns, and keep observations separate from interpretations.
- Analyse by **coding** data into **themes**; count participants, not mentions, and check coder agreement with **Cohen's kappa**, $\kappa = (p_o - p_e)/(1 - p_e)$.
- The chance of meeting a need held by a fraction $p$ in $n$ sessions is $1-(1-p)^n$: plan roughly 5 to 12 sessions **per user group** and watch for saturation.
- Carry findings into design with data-based **personas**, **scenarios**, **journey maps** and **hierarchical task analysis**.
:::
