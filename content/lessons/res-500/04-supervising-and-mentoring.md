---
title: "Supervising and mentoring"
minutes: 105
objectives:
  - "Distinguish supervising, mentoring and sponsoring, and adapt your support to a student's stage"
  - "Set expectations, run one-to-one meetings and give feedback that improves work"
  - "Model your own feedback time as a queue and predict how turnaround grows with group size"
  - "Run a group that keeps its knowledge, credits contributions fairly and collaborates well"
  - "Handle power, wellbeing and difficult situations responsibly"
---

The week you supervise your first student, your output stops being only what you produce
and becomes, more and more, what other people produce with your help. Many researchers
find this harder than anything in their own doctorate. Nobody trained them for it; they
copy what their own supervisor did, good and bad, and learn the rest by trial and error on
real people's careers. This lesson makes the craft explicit: the roles you play, how to
start a student well, how to run meetings and give feedback that helps, why your own time
behaves like a queue, how to run a group and collaborate fairly, and how to handle the
power you now hold.

## Supervisor, mentor, sponsor

Three roles are often confused:

- A **supervisor** (or adviser) is responsible for a student's project and progress: the
  research questions, the methods, the milestones, the thesis.
- A **mentor** helps a person grow as a researcher and professional more broadly: careers,
  habits, confidence, navigating the field. A mentor need not be in charge of anything.
- A **sponsor** spends their own reputation on someone: nominates them for talks and
  awards, recommends them for jobs, introduces them to collaborators.

A good supervisor usually plays all three roles, but no one person can be everything to a
student. Encourage students to build a **mentoring network**: a second reader, a peer group,
someone outside the group, someone a few years ahead of them. The same advice applies to
you: you need mentors at every stage.

What a student needs changes as they grow. A useful model from education is the **gradual
release of responsibility**: *I do, we do, you do*. Early on you choose the problem and
show the method; then you work on it together; finally the student leads and you advise.
The psychologist Lev Vygotsky's idea of the **zone of proximal development** says the
same thing from the learner's side: people learn fastest on tasks just beyond what they
can do alone but within reach with help. Support that is too strong stunts independence;
support that is too weak leaves a student lost.

| Stage | Student needs | You provide |
|---|---|---|
| First months | skills, a feasible first project, confidence | a well-scoped problem, worked examples, frequent short check-ins |
| Middle years | ownership, judgement, a line of work | questions rather than answers, critique of plans, introductions |
| Final year | independence, a next step | sponsorship, letters, space to disagree with you |
| Postdoc | an agenda of their own | resources, visibility, co-supervision experience, honest career advice |

:::tip The expectations conversation
At the start of every supervision, talk through expectations explicitly and write them
down: how often you meet and who sets the agenda; how fast drafts get feedback; working
hours and holidays; how authorship is decided; what the student can expect from you, and
you from them; what happens when things go wrong. Revisit the document every year. Most
supervision conflicts are unspoken mismatches in expectations, and writing them down is
the cheapest prevention there is.
:::

## Starting a student well

The first project decides a lot. Following Alon's advice (res-400), it should be **highly
feasible**: a problem you are fairly sure can be solved, with a first result within two or
three months, that teaches the group's tools. A student's first success builds the
confidence they will need for the confusing middle of a harder project.

A simple onboarding plan for the first three months:

1. **Week 1**: accounts, tools, the group's documentation; read three key papers with you
   (res-400's three-pass method); a written expectations document.
2. **Weeks 2 to 4**: reproduce one result from the group's previous work. It teaches the
   code, the data and the standards, and gives the student something that works.
3. **Weeks 4 to 8**: a small extension of that result: a new dataset, a new baseline, an
   ablation. This is the first piece of original work.
4. **Weeks 8 to 12**: a short written report and a group talk; then a planning meeting to
   choose the first real project, using the feasibility–interest map together.

Match the student to the project, not only the project to the funding. A student who loves
theory will struggle on a pure engineering project and vice versa. Ask what they enjoyed
most in the past, and look for a project where that strength is the leverage.

## Meetings and feedback

The **one-to-one meeting** is the main instrument of supervision. Some habits make it work:

- **Regular and protected.** Weekly for most students, at a fixed time, rarely cancelled.
  A cancelled meeting tells the student their work is unimportant.
- **The student owns the agenda.** They send it a day ahead: what they did, what they
  found, where they are stuck, what they need from you. This trains them to lead.
- **Written notes.** A few lines after each meeting (decisions, next steps, who does what)
  stop the same conversation happening twice and form a record of progress.
- **Ask before you tell.** "What do you think is going on?" and "what would you try next?"
  build judgement; giving the answer immediately builds dependence.

**Feedback** is where good intentions often go wrong. A large review of studies by Avraham
Kluger and Angelo DeNisi, *The Effects of Feedback Interventions on Performance* (1996),
found that feedback improved performance on average, but in about a third of cases it made
performance *worse*, especially when it drew attention to the person rather than the task.
Three principles follow:

1. **Describe the work, not the person.** "The second figure does not show the baseline,
   so I cannot tell whether the gain is real" helps; "you are careless with figures" hurts
   and teaches nothing.
2. **Be specific and actionable.** A useful pattern is **situation, behaviour, impact**:
   *in the group talk on Tuesday* (situation), *you skipped the motivation and started with
   the architecture diagram* (behaviour), *so two of us did not know what problem the system
   solved until slide nine* (impact). Then ask what they think, and agree on a change.
3. **Comment in levels.** On a draft, give **global** comments first (is the argument
   right, is the contribution clear, is the structure right?) and only then **local** ones
   (sentences, figures, typos). Line-editing a draft whose argument is wrong wastes both
   your time and the student's, because those lines will be deleted.

:::example Rewriting feedback on a draft
**Problem.** A supervisor's comment on a student's first paper draft reads:

> *This is not ready. The writing is weak and the experiments are not convincing. Please
> fix it before I look again.*

Rewrite it as useful feedback.

**Plan.** Separate global from local issues, describe the work rather than the person,
make each point specific and actionable, and say what is good, because a student needs to
know what to keep.

**Solution.**

> *Thank you for this; it is a real first draft, and the method section is clear enough
> that I could reimplement it. Three global points, in order of importance:*
>
> *1. The introduction does not yet say what problem the method solves or why existing
> methods fail at it. Could you write one paragraph that states the gap and our claim, as
> in the contribution list template we discussed? Everything else follows from that.*
>
> *2. Table 2 compares against the baseline with default settings only. A reviewer will
> ask whether the baseline was tuned. Could you give it the same tuning budget as ours, as
> in res-401's checklist? If our gain survives, the paper is much stronger; if not, we
> need to know now.*
>
> *3. Every result is a single run. Please add five seeds and intervals.*
>
> *I have not commented on sentences yet, because points 1 and 2 may change a lot of
> them. Shall we talk on Thursday about point 2 before you start?*

**Check.** Each point names a specific part of the draft, explains its impact on a reader
or reviewer, and proposes a concrete next step. The tone treats the draft as work in
progress, which it is, and the order tells the student where to spend effort first.
:::

## Your time is a queue

As a group grows, the scarcest resource is your attention. Drafts, code reviews and
questions arrive at random times and wait for you. That makes your feedback a **queue**,
and queueing theory predicts something many supervisors learn painfully: **turnaround time
grows explosively as you approach full utilisation**.

In the simplest model, the **M/M/1 queue**, requests arrive at random at rate $\lambda$
(per week) and you handle them one at a time at rate $\mu$ (per week, if you did nothing
else). Your **utilisation** is $\rho = \lambda / \mu$, and the average time from a draft's
arrival to its return is

$$ W = \frac{1}{\mu - \lambda} = \frac{1}{\mu} \cdot \frac{1}{1 - \rho}, \qquad \rho < 1 . $$

At $\rho = 0.5$ the turnaround is twice the time a draft actually takes; at $\rho = 0.9$, ten
times. A queue at full utilisation never empties.

```python run
import numpy as np

rng = np.random.default_rng(2)

def mean_turnaround(n_students, weeks=4000, feedback_hours_per_week=10,
                    hours_per_draft=2, weeks_between_drafts=2):
    """Simulate a first-come, first-served queue of drafts; return the mean weeks in system."""
    lam = n_students / weeks_between_drafts                 # drafts arriving per week
    arrivals = np.cumsum(rng.exponential(1 / lam, int(lam * weeks)))
    service = rng.exponential(hours_per_draft / feedback_hours_per_week, len(arrivals))
    wait, total = 0.0, 0.0
    for i in range(len(arrivals)):
        if i > 0:   # Lindley's recursion: the wait of the next draft
            wait = max(0.0, wait + service[i - 1] - (arrivals[i] - arrivals[i - 1]))
        total += wait + service[i]
    return total / len(arrivals)

mu = 10 / 2      # 10 feedback hours a week, 2 hours per draft: 5 drafts a week
print("students  utilisation  simulated  formula   (weeks from draft to feedback)")
for n in [2, 4, 6, 8, 9]:
    lam = n / 2
    print(f"{n:8d}  {lam / mu:11.1f}  {mean_turnaround(n):9.2f}  {1 / (mu - lam):7.2f}")
```

The simulation follows the formula: with ten hours a week for feedback, four students
get drafts back in about two days, eight wait a week, and nine wait about two weeks
(the simulation is noisier here, because near saturation the queue swings widely).
Real supervisors also teach, review and write proposals, so their $\mu$ is smaller than they
think, and the explosion comes sooner.

:::example How many students can you support well?
**Problem.** You can protect 8 hours a week for student feedback. Each student sends
something needing about 1.5 hours of your attention every 10 days on average (a draft,
code to review, a result to discuss). You promise feedback within 3 working days on average
(0.6 weeks). How many students can you take?

**Plan.** Convert to rates per week, then find the largest $n$ with
$W = 1/(\mu - \lambda) \le 0.6$.

**Solution.**

1. Service rate: $\mu = 8 / 1.5 \approx 5.33$ items per week.
2. Each student sends $7/10 = 0.7$ items per week, so $\lambda = 0.7n$.
3. We need $\mu - \lambda \ge 1/0.6 \approx 1.67$, so $0.7n \le 5.33 - 1.67 = 3.67$,
   giving $n \le 5.2$.

```python run
mu = 8 / 1.5
for n in range(1, 9):
    lam = 0.7 * n
    w = 1 / (mu - lam) if lam < mu else float("inf")
    print(f"{n} students: utilisation {lam / mu:.2f}, mean turnaround {w:.2f} weeks"
          + ("  <- within promise" if w <= 0.6 else ""))
```

**Check.** Five students keep turnaround at about 0.55 weeks at a utilisation of 0.66. A
sixth pushes it to about 0.88 weeks, past the promise for everyone, and a seventh to more
than two weeks. Two practical
responses beyond "take fewer students": reduce the *variance* of requests (regular
scheduled reviews rather than surprise drafts), and add **servers**: postdocs and senior
students who review each other's work first, which is good for them too.
:::

## Running a group and collaborating

A research group is a small organisation, and it needs a few organisational habits.

**Keep the knowledge.** Students leave every few years, and their knowledge leaves with
them unless it is written down and shared. Keep group documentation (how to run the
cluster jobs, where the data are, the house style for figures), require code review for
shared code, and pair people on critical tools. Software engineers measure the risk with
the **bus factor** (or **truck factor**): the smallest number of people who would have to
leave before most of a codebase has no one left who knows it. Guilherme Avelino and
colleagues' *A Novel Approach for Estimating Truck Factors* (2016) estimated it from
authorship data for many open-source projects and found it is often 1 or 2. A group whose
core tool has a bus factor of 1 is one graduation away from losing it.

**Credit contributions fairly.** Authorship disputes are among the most damaging conflicts
in research, and they are almost always about expectations nobody stated. Agree on
authorship and order **early**, when the project starts, and revisit it when contributions
change. Use a vocabulary for contributions: the **CRediT** taxonomy (Contributor Roles
Taxonomy) lists 14 roles, among them conceptualisation, methodology, software,
investigation, formal analysis, data curation, writing (original draft), writing (review
and editing), visualisation, supervision and funding acquisition. Many journals now ask
for a contribution statement in these terms. Fields differ on author order (in much of
computer science, the student who did most of the work goes first and the supervisor last;
in theory, alphabetical order is common), so state your convention explicitly when
collaborating across fields.

**Collaborate with intent.** Good collaborations have a shared question that neither side
could answer alone, a clear owner for each part, a regular meeting, and a written
agreement on data, code, authorship and what happens if someone leaves. Collaborations
across disciplines take longer than either side expects, mostly because the same word
means different things; a shared glossary in the first month saves months later.

## Power, wellbeing and difficult situations

A supervisor controls a student's funding, letters, authorship and often visa or contract
status. That is real **power**, and it shapes every interaction whether you intend it or
not. A student may not tell you they are struggling, disagree with you, or report a
problem with a colleague, because the cost to them of you reacting badly is high. Your job
is to make honesty safe: ask, listen, thank people for bad news, and never punish
disagreement.

Some situations need care beyond good supervision:

- **A student is struggling.** Talk early and privately, describe what you have noticed,
  and ask how they are. Separate the research problem (which you can help with) from
  personal or health problems (where your role is to listen, adjust deadlines where you
  can, and point them to professional support services, not to act as a therapist).
- **Mental health.** Research involves long uncertainty, isolation and repeated rejection,
  and surveys consistently find high rates of anxiety and depression among doctoral
  students. Normalise talking about it, model reasonable working hours, and know where
  your organisation's support services are before you need them.
- **Harassment, discrimination or misconduct.** These are not supervision problems to
  solve informally. Know the reporting routes and your obligations, take reports seriously,
  and protect the person reporting from retaliation.
- **A student wants to leave or change direction.** Sometimes the best outcome is a
  different project, a different supervisor or a different career. Help them leave well;
  a student who leaves with your support is not a failure of supervision.
- **Reference letters.** Write honest, specific letters: what the person did, how they
  compare with others you have known, with concrete examples. Vague praise is read as a
  warning.

:::warning Common mistakes
1. **Supervising as you were supervised.** Your own experience is one data point; ask each
   student what support helps them.
2. **Too much help or too little.** Giving answers builds dependence; leaving a new student
   alone with a vague problem builds despair. Adjust to the stage.
3. **Line-editing before the argument works.** Give global feedback first.
4. **Feedback about the person.** Describe the work and its impact, specifically.
5. **Running at full utilisation.** Turnaround explodes near capacity; protect feedback
   time, and take on only as many students as it supports.
6. **Unstated authorship rules.** Agree on authorship at the start and revisit it; most
   disputes are surprises.
7. **Forgetting your power.** Silence does not mean everything is fine; ask, and make bad
   news safe to bring.
:::

:::quiz Quick check
- q: "Who is a sponsor, in the lesson's sense?"
  options: ["Someone who pays a student's stipend", "Someone who spends their reputation on a person, for example by nominating them for talks and jobs", "The person responsible for a student's thesis", "Anyone who gives career advice"]
  answer: B
  solution: |
    1. A sponsor actively advocates for someone: nominations, recommendations, introductions.
    2. That is **B**.
    3. A is a funder; C is a supervisor; D is a mentor. One person may play several roles, but the roles differ.
- q: "Requests arrive at 4 per week and you can process 5 per week. What is the mean turnaround in the M/M/1 model?"
  options: ["0.2 weeks", "1 week", "0.25 weeks", "5 weeks"]
  answer: B
  solution: |
    1. $W = 1/(\mu - \lambda) = 1/(5 - 4) = 1$ week: **B**.
    2. A is the bare service time $1/\mu$, ignoring waiting. C is $1/\lambda$. D has no basis in the formula.
- q: "Which of these follow the lesson's advice on feedback? Select all that apply."
  type: multi
  options: ["Comment on the argument and structure before the sentences", "Say 'you are careless' so the student takes it seriously", "Describe the situation, the behaviour and its impact, then ask what they think", "Point out what works, so the student knows what to keep"]
  answer: [A, C, D]
  solution: |
    1. A: global comments before local ones.
    2. C: the situation–behaviour–impact pattern, followed by a question.
    3. D: specific positive feedback is information too.
    4. B describes the person, not the work; feedback aimed at the person is the kind most likely to make performance worse.
    5. So **A, C and D**.
- q: "Why does reducing the variance of requests (scheduled reviews instead of surprise drafts) help turnaround?"
  options: ["It increases your service rate", "Queueing delay depends on variability as well as utilisation; smoother arrivals mean less waiting at the same load", "It reduces the number of drafts", "It has no effect; only the averages matter"]
  answer: B
  solution: |
    1. In queueing models beyond M/M/1, waiting time grows with the variability of arrivals and service, not only with utilisation.
    2. Scheduled reviews make arrivals more regular, so fewer drafts arrive in bunches and wait behind each other: **B**.
    3. A and C change the averages, which is a different lever; D is false for exactly this reason.
:::

## Exercises

:::exercise [easy] Turnaround from the M/M/1 formula
Write `turnaround(lam, mu)` returning the mean time in the system $1/(\mu - \lambda)$,
rounded to 3 places, or `None` if $\lambda \ge \mu$ (the queue grows without limit). Raise
`ValueError` for a non-positive `mu` or a negative `lam`.

```python starter
def turnaround(lam, mu):
    # your code here
    pass
```

```python tests
assert turnaround(4, 5) == 1.0
assert turnaround(0, 5) == 0.2, "an idle supervisor still needs the service time"
assert turnaround(4.5, 5) == 2.0
assert turnaround(5, 5) is None, "at full utilisation the queue never empties"
for bad in ((-1, 5), (1, 0)):
    try:
        turnaround(*bad)
        assert False
    except ValueError:
        pass
```

:::solution
```python
def turnaround(lam, mu):
    if mu <= 0 or lam < 0:
        raise ValueError("need mu > 0 and lam >= 0")
    if lam >= mu:
        return None
    return round(1 / (mu - lam), 3)
```
Going from $\lambda = 4$ to $4.5$, a 12.5% increase in load, doubles the turnaround. That
non-linearity is the whole lesson of the section.
:::
:::

:::exercise [easy] Situation, behaviour, impact
Rewrite each comment as specific, actionable feedback about the work, using situation,
behaviour and impact, and end with a question or a suggested next step.

1. "Your talk was confusing."
2. "You need to be more independent."
3. "Great job!"

:::solution
Model answers:

1. *In today's group talk, the results slide showed four plots with no labels on the
   axes, so I could not tell which line was our method. Could you label the axes and the
   lines, and say the one-sentence takeaway out loud before showing it? Shall we do a
   five-minute run-through on Monday?*
2. *In the last three meetings, when an experiment failed, you waited for our meeting to
   ask what to try next, which cost you several days each time. Next time, could you
   bring two possible next steps and which one you would choose and why? I would like to
   see your reasoning, and you will often already be right.*
3. *The ablation you added in section 5 answers exactly the question the reviewers asked,
   and removing the learned feature cleanly shows where the gain comes from. Can you use
   the same structure for the latency experiment?*

Even praise benefits from specificity: "great job" teaches nothing, while naming what was
good tells the student what to repeat.
:::
:::

:::exercise [medium] A contribution statement
Write `contribution_statement(roles)` where `roles` maps a person's name to a list of
CRediT roles. Return a string with one clause per role in this fixed order:
`Conceptualization, Methodology, Software, Investigation, Formal analysis, Data curation,
Writing - original draft, Writing - review & editing, Visualization, Supervision, Funding
acquisition`, each as `"Role: Name1, Name2."` with names in alphabetical order, clauses
joined by single spaces, skipping roles nobody holds. Raise `ValueError` for a role not in
the list.

```python starter
ORDER = ["Conceptualization", "Methodology", "Software", "Investigation", "Formal analysis",
         "Data curation", "Writing - original draft", "Writing - review & editing",
         "Visualization", "Supervision", "Funding acquisition"]

def contribution_statement(roles):
    # your code here
    pass
```

```python tests
roles = {"Sam Okafor": ["Software", "Investigation", "Writing - original draft"],
         "Lee Park": ["Conceptualization", "Supervision", "Writing - review & editing"],
         "Ana Ruiz": ["Software", "Visualization"]}
assert contribution_statement(roles) == (
    "Conceptualization: Lee Park. Software: Ana Ruiz, Sam Okafor. Investigation: Sam Okafor. "
    "Writing - original draft: Sam Okafor. Writing - review & editing: Lee Park. "
    "Visualization: Ana Ruiz. Supervision: Lee Park.")
assert contribution_statement({}) == ""
try:
    contribution_statement({"X": ["Being famous"]})
    assert False, "unknown roles must be rejected"
except ValueError:
    pass
```

:::solution
```python
ORDER = ["Conceptualization", "Methodology", "Software", "Investigation", "Formal analysis",
         "Data curation", "Writing - original draft", "Writing - review & editing",
         "Visualization", "Supervision", "Funding acquisition"]

def contribution_statement(roles):
    holders = {r: [] for r in ORDER}
    for name, rs in roles.items():
        for r in rs:
            if r not in holders:
                raise ValueError(f"unknown role {r!r}")
            holders[r].append(name)
    clauses = [f"{r}: {', '.join(sorted(holders[r]))}." for r in ORDER if holders[r]]
    return " ".join(clauses)
```
The fixed order and the rejection of invented roles are the point: a shared, closed
vocabulary makes contributions comparable and disputes concrete. (CRediT itself spells the
roles in American English, which is why this exercise does too.)
:::
:::

:::exercise [medium] The bus factor
Write `bus_factor(knows)` where `knows` maps each file to the set of people who know it.
Greedily remove, one at a time, the person who knows the most files that are still
**covered** (have at least one remaining knower), breaking ties alphabetically. Stop as
soon as **more than half** of the files are uncovered, and return how many people were
removed. Files with an empty set count as uncovered from the start (and if more than half
are already uncovered, return 0).

```python starter
def bus_factor(knows):
    # your code here
    pass
```

```python tests
k = {"sim.py": {"ana"}, "plot.py": {"ana"}, "io.py": {"ana"},
     "model.py": {"ana", "lee"}, "train.py": {"lee"}}
assert bus_factor(k) == 1, "losing ana leaves 3 of 5 files uncovered"
k2 = {"a": {"x", "y"}, "b": {"x", "y"}, "c": {"y", "z"}, "d": {"z", "x"}, "e": {"x", "y"}}
assert bus_factor(k2) == 2
assert bus_factor({"a": set(), "b": set(), "c": {"p"}}) == 0
assert bus_factor({"a": {"p", "q", "r"}}) == 3
```

:::hint
Keep a set of removed people. A file is covered if its set minus the removed set is
non-empty. In each round, count for every remaining person how many covered files they
know, pick the maximum with `key=lambda p: (-count[p], p)`, and remove them.
:::

:::solution
```python
def bus_factor(knows):
    files = list(knows)
    removed = set()

    def uncovered():
        return sum(1 for f in files if not (knows[f] - removed))

    people = set().union(*knows.values()) if knows else set()
    while uncovered() <= len(files) / 2:
        count = {p: sum(1 for f in files if p in knows[f] and (knows[f] - removed))
                 for p in people - removed}
        if not count:
            break
        best = min(count, key=lambda p: (-count[p], p))
        removed.add(best)
    return len(removed)
```
The greedy choice (always remove whoever currently knows the most covered files) is the
heuristic used in practice; computing the exact minimum is a set-cover problem, which is
NP-hard in general. In `k2`, `x` and `y` each know four files; the tie goes to `x`, and removing
it leaves every file covered. Removing `y` next orphans files a, b and e, three of five,
which is more than half, giving 2. Note the strict "more than half": with an even number of
files, exactly half orphaned is not yet enough.
:::
:::

:::exercise [medium] A first-term onboarding plan
A new doctoral student joins your group next month. They have strong programming skills
but have never read a research paper in your area. Write a twelve-week plan with a goal
for each block of weeks, a concrete deliverable for each, the meetings you will hold, and
two warning signs you will watch for, with what you will do if you see them.

:::solution
A model plan:

- **Weeks 1 and 2.** Goal: settle in and learn the landscape. Deliverables: accounts and
  tools working; a written expectations agreement; first-pass notes (res-400) on eight
  papers and a second pass on three, chosen with you. Meetings: daily ten-minute check-ins
  in week 1, then the weekly one-to-one.
- **Weeks 3 to 5.** Goal: learn the group's code and standards. Deliverable: reproduce one
  figure from a group paper, with a short note on anything that did not match. Meeting:
  weekly one-to-one; one code review with a senior student.
- **Weeks 6 to 9.** Goal: first original work. Deliverable: one small extension (a new
  dataset or a tuned baseline) with five seeds and intervals. Meeting: weekly, with the
  student owning the agenda.
- **Weeks 10 to 12.** Goal: communicate and choose a direction. Deliverables: a four-page
  report and a twenty-minute group talk; a planning meeting placing three candidate first
  projects on the feasibility–interest map.

**Warning signs.** (1) *Silence*: the student stops bringing results or questions. Ask
directly and privately how things are going, and whether the task is unclear, too hard or
something else; shrink the next step to something achievable in days. (2) *Stuck on the
reproduction for more than two weeks.* Pair them with the original author or a senior
student for an afternoon; check whether the problem is the student or the artifact (it is
often the artifact, which is worth fixing for everyone).

The plan follows "I do, we do, you do": early tasks are well defined and reproduce known
results; later ones give more ownership. Every block ends with something concrete, so
progress and problems are visible early.
:::
:::

:::exercise [hard] Turnaround by Lindley's recursion
Write `waits(arrivals, service)` for a single-server, first-come first-served queue.
`arrivals` is a sorted list of arrival times and `service` the matching list of service
durations. Return the list of **waiting times before service starts**, each rounded to 3
places, using Lindley's recursion $w_1 = 0$,
$w_{n+1} = \max(0,\ w_n + s_n - (a_{n+1} - a_n))$. Then write `mean_response(arrivals,
service)` returning the mean of waiting plus service time, rounded to 3 places.

```python starter
def waits(arrivals, service):
    # your code here
    pass

def mean_response(arrivals, service):
    # your code here
    pass
```

```python tests
assert waits([0, 1, 2], [2, 2, 2]) == [0, 1, 2], "each draft waits for the previous ones"
assert waits([0, 5, 10], [1, 1, 1]) == [0, 0, 0], "arrivals far apart never wait"
assert waits([0, 0, 0], [1, 2, 3]) == [0, 1, 3]
assert mean_response([0, 1, 2], [2, 2, 2]) == 3.0
assert waits([], []) == [] and mean_response([], []) == 0.0
```

:::hint
Loop over the arrivals keeping the previous wait. The next draft waits for whatever is left
of the previous draft's wait and service once its own arrival gap has passed, or not at all.
:::

:::solution
```python
def waits(arrivals, service):
    out = []
    w = 0.0
    for i in range(len(arrivals)):
        if i > 0:
            w = max(0.0, w + service[i - 1] - (arrivals[i] - arrivals[i - 1]))
        out.append(round(w, 3))
    return out

def mean_response(arrivals, service):
    if not arrivals:
        return 0.0
    ws = waits(arrivals, service)
    return round(sum(w + s for w, s in zip(ws, service)) / len(ws), 3)
```
Lindley's recursion says that the previous customer leaves $w_n + s_n$ after it arrived;
if the next one arrives later than that, it waits zero, otherwise it waits the difference.
It needs no event list, which makes it the fastest way to simulate a single queue, as in
the lesson's turnaround simulation. (Integers like `0` compare equal to `0.0`, so the
tests can use either.)
:::
:::

:::exercise [hard] Scheduling one-to-ones
Each week you have a set of meeting slots, and each student lists the slots they can
attend. Write `schedule(avail)` mapping each student to a distinct slot so that as many
students as possible get a meeting; return a dictionary student → slot for the students
who get one. Use a maximum bipartite matching (`networkx.bipartite.maximum_matching` or
your own augmenting paths).

```python starter
import networkx as nx

def schedule(avail):
    # your code here
    pass
```

```python tests
avail = {"ana": ["Mon 10", "Tue 14"], "lee": ["Mon 10"], "sam": ["Tue 14", "Wed 9"],
         "kai": ["Wed 9"]}
s = schedule(avail)
assert len(s) == 3, f"one of sam/kai/ana must miss out: only 3 slots exist, got {s}"
assert all(s[p] in avail[p] for p in s), "every meeting must be in an available slot"
assert len(set(s.values())) == len(s), "no slot used twice"
assert schedule({"x": [], "y": ["A"]}) == {"y": "A"}
s2 = schedule({"a": ["1", "2"], "b": ["1"]})
assert s2 == {"a": "2", "b": "1"}, "the greedy choice a->1 would leave b out"
```

:::hint
Build a bipartite graph with students on one side and slots on the other (prefix the
slot names, for example `("slot", name)`, so a student and a slot can never share a node).
Call `nx.bipartite.maximum_matching(G, top_nodes=students)`; it returns both directions of
each matched pair, so keep only the student keys.
:::

:::solution
```python
import networkx as nx

def schedule(avail):
    G = nx.Graph()
    students = [("student", p) for p in avail]
    G.add_nodes_from(students)
    for p, slots in avail.items():
        for t in slots:
            G.add_edge(("student", p), ("slot", t))
    match = nx.bipartite.maximum_matching(G, top_nodes=students)
    return {p: match[("student", p)][1] for p in avail if ("student", p) in match}
```
Greedy assignment fails exactly as in the last test: giving `a` the first slot it lists
blocks `b`. The Hopcroft–Karp algorithm behind `maximum_matching` finds **augmenting
paths** that reassign earlier choices, and guarantees the largest possible number of
meetings. Tagging nodes as students or slots avoids a subtle bug when a student's name
equals a slot's.
:::
:::

:::summary
- **Supervisors** own a project, **mentors** support growth, **sponsors** spend reputation; students need all three and a network beyond you.
- Adapt support to the stage (**gradual release of responsibility**, the **zone of proximal development**), and write down **expectations** at the start.
- Start students on a **feasible** first project with a reproduction, a small extension and a talk; run regular **one-to-ones** that the student leads.
- Give feedback on the **work**, specifically (**situation, behaviour, impact**), **global before local**; badly aimed feedback can make performance worse.
- Your feedback time is a **queue**: $W = 1/(\mu-\lambda)$ explodes near full utilisation; protect time, smooth requests and add reviewers.
- Keep group knowledge (documentation, code review, **bus factor**), agree on **authorship** early using **CRediT** roles, and collaborate with written agreements.
- You hold **power**: make bad news safe, refer health and misconduct issues to the proper support and reporting routes, and help people leave well.
:::
