---
title: "Why design matters"
minutes: 80
objectives:
  - "Define usability by its measurable parts and explain why it is a property of a person, a task and a system together"
  - "Use Norman's vocabulary (affordance, signifier, mapping, constraint, feedback, conceptual model) to diagnose a confusing interface"
  - "Fit Fitts's law and the Hick–Hyman law to measured data and use the fitted models to compare designs"
  - "Predict expert task times with the Keystroke-Level Model"
  - "Tell slips from mistakes and choose design defences against each"
---

On a Saturday morning in January 2018, every phone in Hawaii lit up with the words
"BALLISTIC MISSILE THREAT INBOUND TO HAWAII. SEEK IMMEDIATE SHELTER. THIS IS NOT A DRILL."
There was no missile. An operator at the state's emergency agency had sent a live alert
during what should have been a drill. The investigations that followed found a person under
pressure, but they also found an interface: the drill and the live alert were chosen from the
same kind of list of links, the confirmation prompt looked the same for a test as for the real
thing, and there was no prepared message for cancelling a false alarm. It took 38 minutes for
a correction to reach people's phones. Nothing in that software was "buggy" in the usual sense:
every button did exactly what its code said. It still failed, because it was designed without
enough attention to the person using it. This module is about that attention, and this lesson
shows that it is not a matter of taste: much of it can be named, measured and predicted.

## What "usable" means

**Human-computer interaction** (HCI) is the study and design of how people use computers. Its
central quality is **usability**: how well particular people can use a system to achieve
particular goals in a particular situation. The phrase "particular people, goals and
situation" matters. A cockpit is highly usable for a trained pilot and unusable for you; a
phone app that is fine on a sofa may be unusable while walking in sunlight with one hand.
Usability is a property of the *combination* of person, task, system and context, never of
the software alone.

Because it is a combination, you cannot judge it by looking at the screen. You judge it by
watching people do tasks and measuring what happens. Usability is usually broken down into
three measurable parts:

| Part | Question | Typical measure |
|---|---|---|
| **Effectiveness** | Can people complete the task correctly? | completion rate, error rate |
| **Efficiency** | How much time and effort does it take? | time on task, clicks, keystrokes |
| **Satisfaction** | How do they feel about it? | questionnaire scores |

Jakob Nielsen, in his book *Usability Engineering*, splits it further into five qualities:
**learnability** (how easy the first use is), **efficiency** (how fast experts are),
**memorability** (how easy it is to come back after a break), **errors** (how few, how severe,
how easy to recover from) and **satisfaction**. These can pull against each other. A command
line is efficient for experts and poor for learnability; a step-by-step wizard is the reverse.
Design is choosing the trade-off that fits the people and tasks you actually have, which is
why the next lesson is about finding out who those people are.

Why should a programmer care? Three reasons. First, **cost**: a fix found while sketching
costs minutes, the same fix after launch costs a release, support calls and lost users.
Second, **safety**: in medicine, aviation, finance and emergency systems, a confusing screen
can hurt people. Third, **fairness**: a design that only works for young, sighted, fluent,
mouse-using people quietly excludes everyone else (lesson 6).

## Norman's vocabulary: why some things are easy to use

In *The Design of Everyday Things*, Don Norman gives a small vocabulary that lets you say
*why* a design is confusing instead of just "it feels wrong". Each term names something you
can check.

* An **affordance** is a relationship between an object and a person: what actions are
  *possible*. A flat plate on a door affords pushing; a chair affords sitting.
* A **signifier** is a perceivable signal that tells people *where* and *how* to act: the
  plate itself, a label saying PUSH, the underline on a link, the raised look of a button.
  Many on-screen problems are not missing affordances but missing signifiers: the action is
  possible, but nothing shows it. A swipe gesture with no hint is a classic example.
* A **mapping** is the relationship between controls and their effects. A good mapping uses
  spatial layout: four stove knobs arranged like the four burners need no labels. A slider
  that moves right to make something bigger has a natural mapping; one that moves right to
  make it smaller does not.
* A **constraint** limits what can be done, so that wrong actions are impossible. A date
  picker that will not offer February 30th is a constraint; a USB-C plug that fits either way
  up removes the need for one.
* **Feedback** tells people what happened, promptly and clearly. A button that changes as it
  is pressed, a progress bar, the sound of a sent message. Feedback that arrives after about a
  tenth of a second already feels sluggish; after about a second, people lose their sense of
  direct control; after about ten seconds they start doing something else.
* A **conceptual model** is the person's understanding of how the system works. The folder
  and file model of storage is a conceptual model; so is "the thermostat is a valve" (it is
  not: turning it higher does not heat faster). Interfaces should present a simple, accurate
  model through everything people see.

Norman also describes two **gulfs** a person must cross on every action. The **gulf of
execution** is the gap between what you want and knowing what to do ("I want to crop this
photo: which of these icons does that?"). The **gulf of evaluation** is the gap between what
happened and knowing whether it worked ("did my payment go through?"). Signifiers, mappings
and constraints narrow the first; feedback and a clear conceptual model narrow the second.

```text
            gulf of execution
   goal  ─────────────────────────▶  action on the system
     ▲                                        │
     │                                        ▼
 interpretation ◀─────────────────────  system state changes
            gulf of evaluation
```

:::example Diagnosing a confusing settings screen
**Problem.** A music app has a toggle labelled "Offline". When it is on (green), the app plays
only downloaded songs. Users repeatedly turn it on thinking it *downloads* songs for offline
use, then complain that their library has "disappeared". Diagnose the problem with Norman's
vocabulary and propose a fix.

**Plan.** Walk through the action cycle: what did users intend, what did the control signify,
what feedback did they get, and what conceptual model did they form?

**Solution.**

1. **Intention:** "make my music available offline". The control's label matches the user's
   words, so the gulf of execution *looks* closed, but it leads to the wrong action.
2. **Signifier:** "Offline" names a *state* of the app, while users read it as an *action*
   on their music. The label is ambiguous.
3. **Feedback:** after switching, the visible library shrinks with no explanation. The gulf of
   evaluation is wide: the change looks like data loss.
4. **Conceptual model:** users believe "offline = downloaded copies"; the system means "offline
   = pretend there is no network". The two models differ.
5. **Fix:** rename the toggle "Play downloaded songs only", show a short banner while it is on
   ("Showing 214 downloaded songs. Turn off to see everything"), and put the download action
   on each song or playlist, where it belongs.

**Check.** Each change targets one diagnosed cause: the label fixes the signifier, the banner
fixes feedback, and moving downloading to songs matches the users' model. The fix would then be
*tested* with users (lesson 4), because a diagnosis is a hypothesis, not a result.
:::

## Fitts's law: the time to point

Some aspects of human performance are regular enough to model with equations. The most famous
is **Fitts's law**, from Paul Fitts's 1954 experiments: the time to move to a target grows
with the distance to it and shrinks with its size. In the form used in HCI (the "Shannon
formulation" popularised by Scott MacKenzie),

$$
MT = a + b \cdot ID, \qquad ID = \log_2\!\left(\frac{D}{W} + 1\right)
$$

where $MT$ is the **movement time**, $D$ the distance to the target's centre, $W$ the target's
width along the direction of movement, and $ID$ the **index of difficulty**, measured in bits.
The constants $a$ (seconds) and $b$ (seconds per bit) depend on the person and the device
(mouse, finger, trackpad) and are found by **fitting** the model to measurements. The
reciprocal $1/b$ is often called the **throughput**, in bits per second.

Two consequences shape every interface you use:

* Doubling a target's size helps about as much as halving its distance. Big, close targets are
  fast; small, far ones are slow.
* Because the logarithm grows slowly, *very* far targets are not proportionally worse, and a
  target on the edge of the screen is excellent: the pointer stops at the edge, so the target is
  effectively infinitely deep. That is why menus pinned to the top of the screen and corners
  that open overviews are quick to hit.

Here is a small pointing experiment. Eight distance and width combinations were tested; each
time is the mean over many trials. Fitting is a straight line through $(ID, MT)$ points:

```python run
import numpy as np

D  = np.array([64, 128, 256, 512, 128, 256, 512, 64])        # distance, pixels
W  = np.array([32,  32,  32,  32,   8,   8,   8, 16])        # width, pixels
MT = np.array([0.51, 0.65, 0.86, 1.03, 1.07, 1.24, 1.49, 0.68])  # mean time, seconds

ID = np.log2(D / W + 1)
b, a = np.polyfit(ID, MT, 1)          # least-squares line: slope first, then intercept
pred = a + b * ID
r2 = 1 - np.sum((MT - pred) ** 2) / np.sum((MT - MT.mean()) ** 2)

print(f"a = {a:.3f} s, b = {b:.3f} s/bit, throughput = {1/b:.2f} bits/s, R^2 = {r2:.3f}")
for d, w, i, m, p in zip(D, W, ID, MT, pred):
    print(f"D={d:4d} W={w:3d}  ID={i:4.2f} bits  measured {m:.2f} s  model {p:.2f} s")
```

An $R^2$ (the share of variation the line explains) near 0.997 is typical: averaged pointing
times follow Fitts's law remarkably well. Throughputs of roughly 4 to 5 bits per second are
typical for a mouse; a thumb on a phone is lower, and the constants are different again for
eye-tracking or game controllers. Never borrow someone else's constants for a decision that
matters: measure your own device and population.

Once fitted, the model answers design questions. Should a "Buy" button be 40 or 60 pixels
wide, 300 pixels from where the pointer usually is?

```python run
import math

a, b = 0.160, 0.218          # the fit above

def fitts_time(D, W):
    return a + b * math.log2(D / W + 1)

for w in (20, 40, 60, 120):
    print(f"width {w:3d}px at 300px: {fitts_time(300, w)*1000:5.0f} ms")
```

Going from 40 to 60 pixels saves about 110 ms, a small gain for each click, but on a
button pressed millions of times a day, or by someone with a tremor, it adds up. Fitts's law
does not say "make everything huge": space is limited, and making one target bigger makes
others further away.

:::note Width means width along the movement
$W$ is the target's size *in the direction you move*. A wide, short button is easy to reach
moving sideways and hard moving vertically. For two-dimensional targets, a common practical
choice is the smaller of width and height.
:::

## The Hick–Hyman law: the time to choose

Before pointing, you must decide *what* to point at. The **Hick–Hyman law** (William Hick and
Ray Hyman, 1952–53) says that the time to choose among $n$ equally likely options grows with
the logarithm of $n$:

$$
RT = a + b \log_2(n + 1)
$$

The $+1$ is often explained as the extra option of "not responding yet". The law holds well
when people know the options and their positions, so the choice is a decision, not a search:
an expert picking a familiar tool from a palette. Each doubling of options adds a constant
amount of time, which is an argument for well-organised menus with many items rather than deep
trees of tiny menus.

It does **not** hold when people must read an unfamiliar, unordered list: then they scan item
by item, and time grows roughly **linearly** with the number of items. Knowing which regime you
are in matters, and data can tell you. Here are mean choice times from a menu of familiar
commands:

```python run
import numpy as np

n = np.array([2, 4, 8, 16, 32])
T = np.array([0.45, 0.54, 0.69, 0.80, 0.97])     # seconds

H = np.log2(n + 1)
b, a = np.polyfit(H, T, 1)
print(f"Hick-Hyman fit: RT = {a:.3f} + {b:.3f} * log2(n+1)")
for k in (2, 8, 64, 128):
    print(f"  predicted for {k:3d} options: {a + b*np.log2(k+1):.2f} s")
```

The model predicts that going from 64 to 128 familiar options costs only about 0.15 s more.
That is the logarithm at work, and it is why a single big, well-sorted menu often beats a
chain of three small ones, where you pay a decision *and* a pointing movement at every level.

:::example Is this menu a decision or a search?
**Problem.** A team measured how long people take to find a colleague's name in an
**alphabetically unsorted** list of n names. The results are below. Fit both a logarithmic
(Hick–Hyman) model and a linear model, and decide which describes the data.

**Plan.** Fit both models by least squares and compare their **sum of squared residuals**
(SSR): the total squared gap between measured and predicted times. The smaller SSR fits better;
both models have two parameters, so the comparison is fair.

**Solution.**

1. Build the two predictors, $\log_2(n+1)$ and $n$.
2. Fit each with `np.polyfit(x, T, 1)`.
3. Compute each SSR and compare.

```python run
import numpy as np

n = np.array([5, 10, 20, 40, 80])
T = np.array([0.66, 0.88, 1.43, 2.37, 4.42])

def fit_ssr(x, y):
    b, a = np.polyfit(x, y, 1)
    return a, b, float(np.sum((y - (a + b * x)) ** 2))

a1, b1, s1 = fit_ssr(np.log2(n + 1), T)
a2, b2, s2 = fit_ssr(n, T)
print(f"log model:    T = {a1:.2f} + {b1:.2f}*log2(n+1)   SSR = {s1:.4f}")
print(f"linear model: T = {a2:.2f} + {b2:.3f}*n          SSR = {s2:.4f}")
print("better fit:", "linear (people are scanning)" if s2 < s1 else "logarithmic (people are deciding)")
```

**Check.** The linear model's SSR is far smaller, and its slope (about 0.05 s per name) is a
plausible reading time per item. People were *searching*, not *deciding*. The design lesson:
sort the list alphabetically or add a search box, so that people can jump instead of scan.
With only five points this is evidence, not proof; more sizes and more people would firm it up.
:::

## Predicting expert time: the Keystroke-Level Model

Fitts's and Hick's laws describe single movements and choices. To estimate a whole task, Stuart
Card, Thomas Moran and Allen Newell proposed the **Keystroke-Level Model** (KLM) in 1980 (later
in their book *The Psychology of Human-Computer Interaction*). You write the task as a sequence
of primitive **operators** and add up their standard times:

| Operator | Meaning | Typical time |
|---|---|---|
| `K` | press a key | 0.20 s (average skilled typist; 0.08 to 1.2 s across people) |
| `P` | point with the mouse to a target | 1.10 s (average; Fitts's law gives a precise value) |
| `B` | press *or* release the mouse button (a click is `BB`) | 0.10 s |
| `H` | move a hand between keyboard and mouse | 0.40 s |
| `M` | mentally prepare for the next step | 1.35 s |

The KLM predicts **error-free expert** time: it assumes the person knows exactly what to do. It
says nothing about learnability or errors. Within that scope it is surprisingly accurate (often
within 20%), and it costs minutes instead of a study. The trickiest part is placing `M`
operators; the original paper gives heuristics, but a simple rule is one `M` before each
"chunk" the user must think of: choosing a command, recalling a file name, checking a result.

```python run
KLM = {"K": 0.20, "P": 1.10, "B": 0.10, "H": 0.40, "M": 1.35}

def klm_time(ops):
    """ops is a string of operators such as 'HMPBB'. Spaces are ignored."""
    return sum(KLM[c] for c in ops if c != " ")

# Save a document.
menu     = "H MPBB MPBB"      # hand to mouse, find File and click it, find Save and click it
shortcut = "MKK"              # think, press Ctrl and S
print(f"menu:     {klm_time(menu):.2f} s")
print(f"shortcut: {klm_time(shortcut):.2f} s")
```

The shortcut is about three times as fast for an expert. That does not mean "remove the menu":
the menu is how people *discover* the shortcut (it is printed next to the command). Good design
serves novices and experts at once, a theme you will meet again.

:::example How much time does a design change save each year?
**Problem.** A customer-support tool asks agents to pick a "reason code" for every call from a
drop-down list: click the box, scroll and click the reason. A redesign shows the eight most
common reasons as buttons. Agents handle 60 calls a day each, there are 200 agents, and they
work 220 days a year. Estimate the hours saved.

**Plan.** Write each version as KLM operators, find the time difference per call, then scale up.
Agents already have a hand on the mouse.

**Solution.**

1. Old design: think of the reason (`M`), point at the box and click (`PBB`), point at the right
   item (scrolling and reading folded into an extra `M` and a `P`) and click (`PBB`):
   `MPBB MPBB`.
2. New design: think (`M`), point at the button and click (`PBB`): `MPBB`.
3. Difference: one `M`, one `P` and one `BB`: $1.35 + 1.10 + 0.20 = 2.65$ s per call.
4. Scale: $2.65 \times 60 \times 200 \times 220$ s.

```python run
KLM = {"K": 0.20, "P": 1.10, "B": 0.10, "H": 0.40, "M": 1.35}
t = lambda s: sum(KLM[c] for c in s if c != " ")

old, new = t("MPBB MPBB"), t("MPBB")
saved_per_call = old - new
hours = saved_per_call * 60 * 200 * 220 / 3600
print(f"old {old:.2f} s, new {new:.2f} s, saved {saved_per_call:.2f} s per call")
print(f"about {hours:,.0f} agent-hours a year")
```

**Check.** About 1,900 hours: roughly one full-time job, from a change to one screen. The
estimate is rough (it ignores the rarer reasons, which still need the list), so the real saving
is somewhat smaller, but the order of magnitude is the useful answer: this change is worth doing.
:::

## Errors: slips, mistakes and designing for them

People make errors; good design expects them. Norman, following James Reason, separates two
kinds:

* A **slip** is when you intend the right action but do something else: clicking the button next
  to the one you meant, typing in the wrong window, a habit taking over ("I meant to stop at the
  shop but drove home"). Slips happen to experts, often *because* they are experts acting
  automatically.
* A **mistake** is when you form the wrong goal or plan: choosing "Offline" because you
  misunderstood what it does. Mistakes come from a wrong conceptual model or missing information.

They need different defences:

| Defence | Helps against | Example |
|---|---|---|
| **Constraints** that make the error impossible | slips and mistakes | a disabled "Send" until the form is valid |
| **Undo** | slips (and many mistakes) | "Message deleted. Undo" for a few seconds |
| **Distinct, separated controls** | slips | "Delete" placed away from "Save", looking different |
| **Clear feedback and state** | mistakes | a large "TEST MODE" banner while in a drill |
| **Confirmation that shows consequences** | mistakes (rarely slips) | "Send alert to 1.4 million phones?" |
| **Forcing functions** | serious slips | a second person must approve a live alert |

Confirmation dialogs deserve a warning. A dialog that appears every time ("Are you sure?") is
soon answered by habit, which makes it useless against slips. A confirmation works when it is
rare, *states the specific consequence* and, for the most serious actions, needs a different
response from the usual one, such as typing the name of the thing being deleted. Where
possible, prefer undo: it lets people act quickly and recover, instead of slowing everyone down
to stop a few.

Look back at the hook through this lens. Drill and live alert looked alike (no distinct
controls), the confirmation was the same for both (a habit-forming prompt), and there was no
prepared correction (no undo). Each is a recognised, preventable design failure.

:::warning Common mistakes
1. **Blaming the user.** "Users are stupid" or "they should read the manual" ends the analysis
   just before it gets useful. If many people make the same error, the design is the cause.
2. **Designing for yourself.** You know how your software works, so every label is clear to you.
   You are the one person whose judgement of its usability is worthless; lesson 2 shows how to
   find out what others think.
3. **Treating models as truth.** Fitts, Hick–Hyman and the KLM are averages for practised people
   under stated conditions. They are excellent for *comparing* designs and poor for promising an
   exact time.
4. **Borrowing constants.** The fitted $a$ and $b$ depend on device, people and how $W$ was
   measured. Fit your own.
5. **Using Hick's law for searches.** If people must read the options, time grows linearly, not
   logarithmically.
6. **Answering every risk with "Are you sure?"** Frequent confirmations train people to click
   through them. Prefer undo, constraints and specific consequences.
:::

:::quiz Quick check
- q: "A door has a flat metal plate where you would expect a handle. In Norman's terms, the plate is..."
  options: ["a signifier showing that the door should be pushed", "a constraint that prevents pulling", "feedback about the door's state", "a mapping between the door and the room"]
  answer: A
  solution: |
    1. The plate is something you *perceive* that tells you how to act: that is a **signifier**.
    2. It is not a constraint: nothing physically stops you trying to pull (there is simply nothing to grip, which reinforces the message).
    3. It is not feedback, which comes *after* an action, and not a mapping, which relates controls to their effects.
    4. So the answer is **A**.
- q: "Using Fitts's law with ID = log2(D/W + 1), which change makes a target fastest to reach? It starts at D = 400, W = 20."
  options: ["Halve the distance to 200", "Double the width to 40", "Neither changes the predicted time", "Move it to the far edge of the screen, D = 800, making it effectively infinitely deep in the direction of movement"]
  answer: D
  solution: |
    1. Original: ID = log2(400/20 + 1) = log2(21) ≈ 4.39 bits.
    2. Halving D: log2(200/20 + 1) = log2(11) ≈ 3.46 bits. Doubling W: log2(400/40 + 1) = log2(11) ≈ 3.46 bits. So A and B help equally (C is wrong), but neither is the fastest.
    3. At a screen edge the pointer stops, so the effective width along the movement is huge: D/W approaches 0 and ID approaches log2(1) = 0 bits. That is the fastest, **D**.
    4. This is why corners and edges are prime places for frequent commands.
- q: "Which situations does the Hick–Hyman law describe well? Select all that apply."
  type: multi
  options: ["An expert choosing a familiar tool from a fixed palette", "A newcomer reading an unsorted list of 200 product names", "A driver choosing which of four labelled, familiar pedals and levers to use", "Someone hunting for a file in a folder they have never seen"]
  answer: [A, C]
  solution: |
    1. The law models a *decision* among known options, where time grows with log2(n + 1).
    2. A and C are decisions among familiar, known options: the law applies.
    3. B and D are *searches*: people must read unfamiliar items one by one, so time grows roughly linearly with the number of items, not logarithmically.
    4. So the answer is **A and C**.
- q: "Using the KLM times in this lesson (K 0.2, P 1.1, B 0.1, H 0.4, M 1.35), how long does `HMPBB` take?"
  options: ["2.95 s", "3.05 s", "2.85 s", "3.15 s"]
  answer: B
  solution: |
    1. H = 0.40, M = 1.35, P = 1.10, B + B = 0.20.
    2. Sum: 0.40 + 1.35 = 1.75; + 1.10 = 2.85; + 0.20 = 3.05.
    3. The answer is **B**, 3.05 s. Option C forgets the two B operators; A counts only one B and drops 0.1 elsewhere.
- q: "You type your password into the username box of a login form because your hands moved before you looked. This is..."
  options: ["a mistake, because the goal was wrong", "a slip, because the intention was right but the action went wrong", "neither, because it is the user's fault", "a violation of Fitts's law"]
  answer: B
  solution: |
    1. Your goal (log in with your password) was correct.
    2. The execution went wrong through an automatic action: that is a **slip**.
    3. A mistake would be a wrong goal or plan, such as using an old password you believed was current. Calling it "the user's fault" is exactly the attitude this lesson warns against.
    4. So the answer is **B**.
:::

## Exercises

:::exercise [easy] Index of difficulty
Write `fitts_id(D, W)` that returns the index of difficulty in bits, using the Shannon form
$\log_2(D/W + 1)$. Then write `fitts_time(D, W, a, b)` that returns the predicted movement time.

```python starter
import math

def fitts_id(D, W):
    # your code here
    pass

def fitts_time(D, W, a, b):
    # your code here
    pass
```

```python tests
assert abs(fitts_id(100, 100) - 1.0) < 1e-9, "D = W gives log2(2) = 1 bit"
assert abs(fitts_id(300, 100) - 2.0) < 1e-9, "D/W = 3 gives log2(4) = 2 bits"
assert abs(fitts_id(0, 50) - 0.0) < 1e-9, "zero distance means zero difficulty"
assert abs(fitts_time(300, 100, 0.1, 0.2) - 0.5) < 1e-9, "0.1 + 0.2 * 2 = 0.5 s"
assert fitts_time(400, 10, 0.1, 0.2) > fitts_time(400, 40, 0.1, 0.2), "smaller targets take longer"
```

:::solution
```python
import math

def fitts_id(D, W):
    return math.log2(D / W + 1)

def fitts_time(D, W, a, b):
    return a + b * fitts_id(D, W)
```
`fitts_time` reuses `fitts_id`, so the formula lives in one place. With $D = 0$ the ID is
$\log_2 1 = 0$ and the predicted time is just $a$, the fixed cost of starting and confirming a
movement.
:::
:::

:::exercise [easy] A KLM calculator
Write `klm(ops)` that takes a string of KLM operators and returns the predicted time in seconds,
using K = 0.2, P = 1.1, B = 0.1, H = 0.4, M = 1.35. Ignore spaces. Raise a `ValueError` for any
other character.

```python starter
TIMES = {"K": 0.2, "P": 1.1, "B": 0.1, "H": 0.4, "M": 1.35}

def klm(ops):
    # your code here
    pass
```

```python tests
assert abs(klm("MKK") - 1.75) < 1e-9, "M + 2K = 1.35 + 0.4"
assert abs(klm("H MPBB") - 3.05) < 1e-9, "spaces are ignored"
assert klm("") == 0, "no operators take no time"
try:
    klm("MX")
    assert False, "an unknown operator should raise ValueError"
except ValueError:
    pass
```

:::solution
```python
TIMES = {"K": 0.2, "P": 1.1, "B": 0.1, "H": 0.4, "M": 1.35}

def klm(ops):
    total = 0.0
    for c in ops:
        if c == " ":
            continue
        if c not in TIMES:
            raise ValueError(f"unknown KLM operator {c!r}")
        total += TIMES[c]
    return total
```
Raising an error on unknown operators is better than skipping them silently: a typo such as
`"MPBBb"` would otherwise give a quietly wrong estimate.
:::
:::

:::exercise [medium] Fit Fitts's law
Write `fit_fitts(D, W, MT)` that takes three equal-length lists and returns a tuple
`(a, b, r2)`: the least-squares intercept, slope and $R^2$ of $MT = a + b \cdot ID$. You may use
`numpy`.

```python starter
import numpy as np

def fit_fitts(D, W, MT):
    # your code here
    pass
```

```python tests
import numpy as np
D = [64, 128, 256, 512, 128, 256]
W = [32, 32, 32, 32, 8, 8]
ID = np.log2(np.array(D) / np.array(W) + 1)
MT = list(0.2 + 0.15 * ID)                 # perfect data
a, b, r2 = fit_fitts(D, W, MT)
assert abs(a - 0.2) < 1e-6 and abs(b - 0.15) < 1e-6, f"expected a=0.2, b=0.15, got {a}, {b}"
assert abs(r2 - 1.0) < 1e-9, "perfect data must give R^2 = 1"
noisy = [m + e for m, e in zip(MT, [0.02, -0.03, 0.01, 0.04, -0.02, 0.0])]
a2, b2, r22 = fit_fitts(D, W, noisy)
assert 0.9 < r22 < 1.0, "noisy data gives R^2 a little below 1"
```

:::hint
Compute `ID` with numpy, then `b, a = np.polyfit(ID, MT, 1)` (slope comes first). $R^2 = 1 -
SS_{res}/SS_{tot}$, where $SS_{tot} = \sum (MT - \overline{MT})^2$.
:::

:::solution
```python
import numpy as np

def fit_fitts(D, W, MT):
    D, W, MT = map(lambda x: np.asarray(x, dtype=float), (D, W, MT))
    ID = np.log2(D / W + 1)
    b, a = np.polyfit(ID, MT, 1)
    pred = a + b * ID
    ss_res = np.sum((MT - pred) ** 2)
    ss_tot = np.sum((MT - MT.mean()) ** 2)
    return float(a), float(b), float(1 - ss_res / ss_tot)
```
The first test uses data generated from the model itself, so a correct fit must recover the
exact constants: a good habit for testing any fitting code. The second checks that noise lowers
$R^2$ without breaking the fit.
:::
:::

:::exercise [medium] Which button is quicker? (JavaScript)
A toolbar has buttons described as objects `{ name, distance, width }`. Write
`quickest(buttons, a, b)` that returns the **name** of the button with the smallest predicted
Fitts's-law time, and `ranking(buttons, a, b)` that returns all names sorted from fastest to
slowest.

```javascript starter
function quickest(buttons, a, b) {
  // your code here
}

function ranking(buttons, a, b) {
  // your code here
}
```

```javascript tests
{
  const bar = [
    { name: "save",  distance: 300, width: 30 },
    { name: "print", distance: 100, width: 20 },
    { name: "share", distance: 600, width: 120 },
  ];
  // IDs: save log2(11)=3.46, print log2(6)=2.58, share log2(6)=2.58 (tie)
  assert(["print", "share"].includes(quickest(bar, 0.1, 0.2)), "print and share tie for quickest");
  const r = ranking(bar, 0.1, 0.2);
  assert(r.length === 3 && r[2] === "save", "save is slowest, got " + JSON.stringify(r));
  const two = [{ name: "far", distance: 800, width: 40 }, { name: "near", distance: 80, width: 40 }];
  assert(quickest(two, 0.2, 0.1) === "near", "near is quicker");
  assert(JSON.stringify(ranking(two, 0.2, 0.1)) === '["near","far"]', "ranking order");
  assert(bar[0].name === "save", "do not reorder the caller's array");
}
```

:::hint
Write a helper `timeOf(button, a, b)` with `Math.log2`. Sort a *copy* of the array (`[...buttons]`) by
time, then `map` to names; `quickest` is the first name of the ranking.
:::

:::solution
```javascript
const timeOf = (btn, a, b) => a + b * Math.log2(btn.distance / btn.width + 1);

function ranking(buttons, a, b) {
  return [...buttons]
    .sort((x, y) => timeOf(x, a, b) - timeOf(y, a, b))
    .map((btn) => btn.name);
}

function quickest(buttons, a, b) {
  return ranking(buttons, a, b)[0];
}
```
`[...buttons]` copies the array before sorting, because `sort` works in place and would
otherwise change the caller's data (prog-213 lesson 1). Notice that "share", six times further
away than "print", ties with it because it is also six times wider: only the ratio $D/W$
matters.
:::
:::

:::exercise [hard] Decision or search?
Write `which_model(n, T)` that fits both $T = a + b\log_2(n+1)$ and $T = a + c\,n$ by least squares
and returns the string `"hick"` if the logarithmic model has the smaller sum of squared residuals,
otherwise `"linear"`.

```python starter
import numpy as np

def which_model(n, T):
    # your code here
    pass
```

```python tests
import numpy as np
n = np.array([2, 4, 8, 16, 32, 64])
assert which_model(n, 0.2 + 0.15 * np.log2(n + 1)) == "hick", "pure log data"
assert which_model(n, 0.3 + 0.04 * n) == "linear", "pure linear data"
assert which_model([5, 10, 20, 40, 80], [0.66, 0.88, 1.43, 2.37, 4.42]) == "linear", "the lesson's search data"
assert which_model([2, 4, 8, 16, 32], [0.45, 0.54, 0.69, 0.80, 0.97]) == "hick", "the lesson's menu data"
```

:::hint
Write a helper `ssr(x, y)` that fits `np.polyfit(x, y, 1)` and returns the sum of squared
residuals. Call it once with `x = log2(n+1)` and once with `x = n`.
:::

:::solution
```python
import numpy as np

def ssr(x, y):
    b, a = np.polyfit(x, y, 1)
    return float(np.sum((y - (a + b * x)) ** 2))

def which_model(n, T):
    n = np.asarray(n, dtype=float)
    T = np.asarray(T, dtype=float)
    return "hick" if ssr(np.log2(n + 1), T) < ssr(n, T) else "linear"
```
Both models have two parameters, so comparing their residuals directly is fair. If one had
more parameters it would usually win by flexibility alone, and you would need a penalty such as
the adjusted $R^2$ or a cross-validation. Also notice what the answer *means*: "linear" says
people are reading, so the fix is ordering or search, not fewer options.
:::
:::

:::exercise [hard] The best order for a menu
In an unsorted list that people scan from the top, the time to reach item in position $i$
(0, 1, 2, ...) is about $a + c\,i$. You know how often each command is used. Write
`best_order(freq)`, which takes a dict from command name to frequency and returns the list of
names in the order that minimises the **expected** time per selection, and
`expected_time(order, freq, a, c)` that computes that expected time (frequencies are weights; they
need not sum to 1). Then explain in a comment why your order is optimal.

```python starter
def best_order(freq):
    # your code here
    pass

def expected_time(order, freq, a, c):
    # your code here
    pass
```

```python tests
freq = {"copy": 50, "paste": 45, "rename": 5, "delete": 20, "share": 10}
order = best_order(freq)
assert order == ["copy", "paste", "delete", "share", "rename"], f"got {order}"
t_best = expected_time(order, freq, 0.5, 0.2)
t_alpha = expected_time(sorted(freq), freq, 0.5, 0.2)
assert abs(t_best - (0.5 + 0.2 * (0*50 + 1*45 + 2*20 + 3*10 + 4*5) / 130)) < 1e-9, "expected-time formula"
assert t_best < t_alpha, "frequency order must beat alphabetical order"
import itertools
assert all(expected_time(list(p), freq, 0.5, 0.2) >= t_best - 1e-12 for p in itertools.permutations(freq)), "no order is better"
```

:::hint
Sort by frequency, highest first. For the proof, use an **exchange argument**: if a less frequent
item sits directly above a more frequent one, swapping them changes the expected time by a
negative amount.
:::

:::solution
```python
def best_order(freq):
    return sorted(freq, key=lambda name: -freq[name])

def expected_time(order, freq, a, c):
    total = sum(freq.values())
    return a + c * sum(i * freq[name] for i, name in enumerate(order)) / total

# Why it is optimal: suppose items x and y are adjacent at positions i and i+1 with
# freq[x] < freq[y]. Swapping them changes the weighted position sum by
# (i*f_y + (i+1)*f_x) - (i*f_x + (i+1)*f_y) = f_x - f_y < 0, so the swap helps.
# Any order that is not sorted by decreasing frequency has such an adjacent pair,
# so only the sorted order cannot be improved.
```
The test even tries all 120 orders to confirm. In practice, frequency ordering has a cost:
the order differs between people and may change over time, which hurts memorability, and
"adaptive menus" that reorder themselves are often disliked for exactly that reason. A common
compromise is a short fixed "most used" section above a stable, alphabetical full list.
:::
:::

:::exercise [medium] Diagnose a design
A ticket machine has two buttons side by side, identical in size and colour: **Buy ticket** and
**Cancel**, with Cancel on the right. Users who rush often press Cancel and lose everything they
entered, then start again. Using this lesson's vocabulary, (1) say whether this is a slip or a
mistake, (2) name two design defences and (3) say which one you would try first and why.

```python starter
# Write your answer as comments.
```

:::hint
Ask first whether the users' *goal* was wrong or only their *action*. Then look down the lesson's table
of defences for the ones aimed at that kind of error, and prefer a defence that removes the cause over
one that adds work to every use.
:::

:::solution
1. It is a **slip**: users intend to buy and know what both buttons do, but their action lands on
   the wrong control, especially when rushing.
2. Defences: make the controls **distinct and separated** (different colour and size, Buy as the
   large primary button where the eye and hand go first, Cancel smaller and further away); add
   **undo** ("Order cancelled. Restore?" for a few seconds); keep the entered data when Cancel is
   pressed so restarting is cheap.
3. I would first make the buttons distinct and separated: it removes the cause, costs nothing per
   use and does not slow anyone down, while undo only repairs the damage afterwards. A confirmation
   dialog on Cancel is a poor choice: it slows everyone and is soon clicked through by habit.

The best answers tie each defence to the diagnosed cause; then lesson 4's testing checks whether
the redesign really reduced the error rate.
:::
:::

:::summary
- **Usability** is how well particular people achieve particular goals in a particular context: measure it by **effectiveness**, **efficiency** and **satisfaction** (plus learnability, memorability and errors).
- Norman's vocabulary turns "it feels wrong" into a diagnosis: **affordances** and **signifiers**, **mappings**, **constraints**, **feedback** and **conceptual models**, and the **gulfs of execution and evaluation**.
- **Fitts's law**, $MT = a + b\log_2(D/W+1)$, predicts pointing time; fit $a$ and $b$ to your own data with least squares, and remember that only $D/W$ matters and screen edges are fast.
- The **Hick–Hyman law**, $RT = a + b\log_2(n+1)$, describes *decisions* among known options; when people must *search*, time grows linearly.
- The **Keystroke-Level Model** adds operator times to predict error-free expert task time cheaply; use it to compare designs.
- **Slips** (right goal, wrong action) and **mistakes** (wrong goal) need different defences: constraints, distinct controls, undo, clear state and, sparingly, specific confirmations.
:::
