---
title: "Prototyping"
minutes: 85
objectives:
  - "Choose a prototype's fidelity, breadth and depth to answer a specific design question"
  - "Make and run low-fidelity prototypes: sketches, paper prototypes and Wizard of Oz"
  - "Build a wireframe and a clickable prototype with HTML, CSS and JavaScript"
  - "Model an interface's behaviour as a state machine and check it for dead ends, unreachable screens and missing escape routes"
---

In the mid-1990s, Jeff Hawkins was designing a pocket computer that would become the PalmPilot.
Before there was any hardware or software, he cut a block of wood to the size he thought it
should be, glued a paper screen to it, and carried it in his shirt pocket for weeks. When someone
asked to meet, he took the block out and "checked his calendar" by tapping it with a chopstick.
The block answered questions no specification could: does it fit in a pocket, how often would I
really take it out, which three things do I want within one tap? It cost an afternoon. This
lesson is about making things like that block: quick, cheap, deliberately incomplete versions of a
design that let you learn before you build, and then about the more precise, coded prototypes
that come later.

## What a prototype is for

A **prototype** is a representation of a design, made in order to learn something about it. The
key word is *learn*: every good prototype is a question in physical form. "Can people find the
export button?", "Does a pocket-sized device get used for quick checks?", "Is a three-step
checkout faster than one long page?". If you cannot say what question a prototype answers, it is
probably just an early, expensive version of the product.

Prototypes vary in **fidelity**: how closely they resemble the final product. It is helpful to
separate several dimensions instead of one "low to high" scale:

| Dimension | Low end | High end |
|---|---|---|
| **Visual** | hand sketch, grey boxes | final colours, type, images |
| **Breadth** | one screen or feature | every feature |
| **Depth** | surface only, nothing works behind it | a feature works end to end |
| **Interactivity** | a human moves paper | real clicks, typing, animation |
| **Data** | "Lorem ipsum", fake names | real content, real volumes |

A **horizontal prototype** is broad and shallow: every screen exists but little works, good for
testing navigation and the overall structure. A **vertical prototype** is narrow and deep: one
feature works fully, good for testing whether a critical task is feasible and fast. Choose the
dimensions that answer your question and keep the rest as low as possible: they cost time and,
surprisingly, they can make the feedback worse.

Why worse? Because polish changes what people comment on. Show someone a beautiful screen and
they discuss the shade of blue; show them a pencil sketch and they discuss whether the steps make
sense. Rough prototypes also signal that change is cheap, so people (including you) are more
willing to throw them away. Bill Buxton, in *Sketching User Experiences*, draws the distinction
sharply: **sketches** are quick, plentiful and meant to explore; **prototypes** are more refined and
meant to test.

That points to a habit worth forming: make **several** alternatives, not one. In a study by Steven
Dow and colleagues (2010), designers who created several advertisement prototypes in parallel and
got feedback on all of them produced better final designs than those who refined a single idea
step by step. A single design gets defended; several designs get compared.

Finally, decide early whether a prototype is **throwaway** (built to learn, then discarded) or
**evolutionary** (grown into the product). Throwaway prototypes can cut every corner. Problems
start when a throwaway prototype quietly becomes the product, corners and all.

:::example Matching prototypes to questions
**Problem.** The budgeting-app team from lesson 2 has three open questions, a week, and no designer
to spare. (1) Do people understand a single "safe to spend" number on the home screen? (2) Will they
trust an assistant that answers typed questions such as "can I afford a £120 concert ticket?"
(3) Can the app compute the number fast enough on an old phone with a year of transactions? Choose a
prototype for each.

**Plan.** For each question, decide which fidelity dimensions it actually depends on, keep everything
else as low as possible, and estimate the cost.

**Solution.**

1. *Understanding the number* depends on wording, layout and realistic data, not on polish or working
   code. A **paper prototype** of the home screen with three variants of the wording, filled with a
   participant-like month of figures, tested with five people. Cost: an afternoon.
2. *Trust in an assistant* depends on what it says, not on how it computes it. A **Wizard of Oz**
   prototype: a chat window where a teammate types the answers in another room, following a short
   script of rules. Cost: a day, and no machine learning.
3. *Speed on old hardware* depends only on the computation, with no interface at all. A **vertical
   prototype**: the calculation alone, coded properly, run on the slowest phone the team can borrow
   with a year of synthetic transactions. Cost: two days, and possibly evolutionary (the code may be
   kept).

**Check.** Each prototype answers exactly one question and skips every dimension that question does
not need: the paper test does not care about speed, the wizard does not care about layout, and the
speed test has no screens. Together they cost about four days, well inside the week, and none of them
needed a finished product.
:::

## Low fidelity: sketches, paper and wizards

**Paper prototyping**, described in detail in Carolyn Snyder's book *Paper Prototyping*, uses
hand-drawn screens, sticky notes for menus and pop-ups, and index cards for dialogs. In a test, one
person plays **the computer**: when the participant "taps" a button with a finger, the computer
silently swaps in the next piece of paper. A second person runs the session and a third takes
notes. Paper is fast (a screen takes minutes), can be changed between participants, and invites
honest criticism.

```text
 ┌─────────────────────────────┐      ┌─────────────────────────────┐
 │  Pocket Budget          ☰   │      │  ← Can I afford it?         │
 │                             │      │                             │
 │   Left this month           │      │  Amount  [ 120        ]     │
 │      £  412                 │ tap  │                             │
 │  ─────────────────────────  │ ───▶ │   After this you'd have     │
 │  [ Can I afford it? ]       │      │      £ 292                  │
 │                             │      │   (9 days until payday)     │
 │  Upcoming: Rent  £ 650  3rd │      │                             │
 └─────────────────────────────┘      └─────────────────────────────┘
        sketch 1: home                       sketch 2: the check
```

A **storyboard** draws a scenario (lesson 2) as a comic strip: the person, the setting, the moment
of need, the interaction and the outcome. It is the best way to test whether an idea makes sense
*in context*, before any screen is drawn.

When the hard part is the system's intelligence (speech recognition, recommendations, a chatbot),
use a **Wizard of Oz** prototype: a hidden person produces the system's responses while the
participant believes, or pretends, that the system is real. You learn what people say and expect
before writing any recognition or model code. Ethics apply here as in any study: tell participants
afterwards (or beforehand) that a person was involved.

:::tip Rules for paper sessions
Draw at the real size of the device, so that targets are realistic (lesson 1's Fitts's law cares).
Prepare every screen and error state the planned tasks can reach, plus blanks for surprises. The
"computer" must never explain, only react. And pilot it once with a colleague: you will always find
a missing screen.
:::

## Wireframes and clickable prototypes in the browser

A **wireframe** shows the layout and content of a screen without visual styling: boxes, real-ish
text, and placeholders for images. You can draw wireframes in a design tool (Figma, Penpot and
Balsamiq are common), but with prog-213 behind you, HTML and CSS are just as quick, and they are
already the right size, responsive and clickable. Keep the style deliberately plain so that nobody
mistakes it for a finished design:

```html
<main class="wire">
  <header class="box">Pocket Budget <button aria-label="Menu">☰</button></header>
  <section class="box big">
    <p>Left this month</p>
    <p class="number">£412</p>
  </section>
  <button class="box action" data-event="CHECK">Can I afford it?</button>
  <section class="box">
    <p>Upcoming: Rent £650 on the 3rd</p>
  </section>
</main>
```

```css
.wire { font-family: system-ui, sans-serif; max-width: 360px; margin: 1rem auto; }
.wire * { color: #333; background: #fff; }
.box { border: 2px dashed #888; border-radius: 6px; padding: 0.75rem; margin: 0.5rem 0; }
.big .number { font-size: 2.5rem; margin: 0; }
.action { display: block; width: 100%; min-height: 48px; font-size: 1.1rem; }
```

Dashed borders and a single grey say "work in progress" clearly. Use **realistic content**: real
lengths of names, prices and messages. "Lorem ipsum" hides problems such as a product name that
does not fit, or a total that needs six digits.

To make the wireframe clickable, connect the buttons to a model of how the interface behaves. That
model deserves care of its own, because it is where most interaction bugs live.

## Interaction as a state machine

Every interactive system is, at heart, a **state machine**: it is always in one of a set of
**states** (a screen, a dialog, "loading", "error"), and **events** (a click, a key, a server reply)
cause **transitions** from one state to another. Writing this down explicitly, before writing the
interface, is one of the most useful habits in interaction design. It is the same idea as the
reducers you wrote in prog-213 lesson 3, `(state, event) => newState`, with a finite set of states.

Here is an upload dialog. Notice that the whole behaviour is one table:

```javascript run
const uploadMachine = {
  initial: "idle",
  states: {
    idle:       { on: { CHOOSE_FILE: "selected" } },
    selected:   { on: { UPLOAD: "uploading", CLEAR: "idle" } },
    uploading:  { on: { PROGRESS: "uploading", DONE: "success", FAIL: "error", CANCEL: "selected" } },
    error:      { on: { RETRY: "uploading", CLEAR: "idle" } },
    success:    { on: { UPLOAD_ANOTHER: "idle" } },
  },
};

function transition(machine, state, event) {
  const next = machine.states[state].on[event];
  return next === undefined ? state : next;      // events that make no sense here are ignored
}

let state = uploadMachine.initial;
for (const ev of ["UPLOAD", "CHOOSE_FILE", "UPLOAD", "PROGRESS", "FAIL", "RETRY", "DONE"]) {
  const next = transition(uploadMachine, state, ev);
  console.log(`${state.padEnd(10)} --${ev.padEnd(12)}--> ${next}${next === state && ev !== "PROGRESS" ? "   (ignored)" : ""}`);
  state = next;
}
```

The first `UPLOAD` is ignored because no file is chosen yet: the machine simply has no such
transition. That is a **constraint** in Norman's sense (lesson 1), and it is enforced by the
structure, not by an `if` scattered somewhere in the code. In the interface you would show it by
disabling the Upload button in the `idle` state.

Compare this with the common alternative, a handful of booleans:

```javascript run
// Five booleans allow 2**5 = 32 combinations; the dialog has only 5 meaningful states.
const flags = ["hasFile", "isUploading", "isError", "isDone", "isCancelled"];
let impossible = 0;
for (let mask = 0; mask < 2 ** flags.length; mask++) {
  const on = flags.filter((_, i) => mask & (1 << i));
  const conflicting = ["isUploading", "isError", "isDone"].filter((f) => on.includes(f)).length > 1;
  if (conflicting) impossible++;
}
console.log(`${2 ** flags.length} combinations, at least ${impossible} of them contradictory (e.g. uploading AND done)`);
```

With booleans, nothing stops the code from reaching "uploading and finished at once", which might
show a spinner on top of a success message. With an explicit state, **impossible states are
impossible**. For larger interfaces, David Harel's **statecharts** (1987) extend state machines with
nested and parallel states, so that, for example, "a sound toggle" and "the upload dialog" can each
have their own states without multiplying them together. Libraries such as XState implement them,
but the plain table above takes you a long way.

## Checking a design before anyone touches it

Because the machine is data, you can analyse it like any graph (states are nodes, transitions are
edges) and catch design faults before a single user sees them:

* **Unreachable states**: screens no sequence of events can reach (dead code, or a missing link).
* **Dead ends**: states with no way out other than closing the app. Nielsen's usability heuristic
  "user control and freedom" asks for a clearly marked emergency exit everywhere.
* **Task length**: the shortest event sequence from the start to a goal is the minimum number of
  steps the task needs: a first estimate of effort, ready to feed into a KLM estimate (lesson 1).

```python run
import networkx as nx

machine = {
    "home":      {"SEARCH": "results", "CART": "cart"},
    "results":   {"OPEN": "product", "BACK": "home"},
    "product":   {"ADD": "cart", "BACK": "results"},
    "cart":      {"CHECKOUT": "address", "BACK": "home"},
    "address":   {"NEXT": "payment"},
    "payment":   {"PAY": "confirmed", "BACK": "address"},
    "confirmed": {},
    "wishlist":  {"BACK": "home"},
}
finals = {"confirmed"}

g = nx.DiGraph()
for s, edges in machine.items():
    g.add_node(s)
    for ev, t in edges.items():
        g.add_edge(s, t, event=ev)

reachable = nx.descendants(g, "home") | {"home"}
print("unreachable:", sorted(set(machine) - reachable))
print("dead ends:  ", sorted(s for s in machine if not machine[s] and s not in finals))
print("no way home:", sorted(s for s in reachable if s not in finals and not nx.has_path(g, s, "home")))

path = nx.shortest_path(g, "home", "confirmed")
events = [g.edges[a, b]["event"] for a, b in zip(path, path[1:])]
print("shortest purchase:", " -> ".join(events), f"({len(events)} steps)")
```

Two faults appear: nothing leads to `wishlist`, and once on the `address` screen there is no way back
to `home` (only forwards to payment, which leads back to address). The design needs a "Back" or
"Cancel" on the address screen and a link to the wishlist. The shortest purchase is four steps,
because the cart can be opened from home; a first-time buyer, who must search, takes more.

:::example A safer alert console
**Problem.** Redesign lesson 1's emergency-alert flow as a state machine with these properties:
a live alert needs a separate, explicit "live" mode; sending needs a confirmation that is
different from the drill one; a sent alert can be followed immediately by a prepared correction;
and every state except "sent" can get back to the start. Check the properties in code.

**Plan.** List states and events, write the table, then test the properties with a breadth-first
search, the standard way to explore every state reachable from the start.

**Solution.**

1. States: `home`, `drill_compose`, `drill_confirm`, `live_unlock` (a second person approves),
   `live_compose`, `live_confirm` (shows "This will reach every phone in the state"), `sent`,
   `correction_sent`.
2. Write the table, with `CANCEL` from every composing and confirming state back to `home`.
3. Check: everything is reachable from home, the only way to `sent` passes through `live_unlock`
   and `live_confirm`, and every state except the two sent states has a path home.

```javascript run
const alertMachine = {
  home:            { DRILL: "drill_compose", LIVE: "live_unlock" },
  drill_compose:   { SEND: "drill_confirm", CANCEL: "home" },
  drill_confirm:   { CONFIRM: "home", CANCEL: "drill_compose" },     // drill ends with a report
  live_unlock:     { APPROVED: "live_compose", CANCEL: "home" },
  live_compose:    { SEND: "live_confirm", CANCEL: "home" },
  live_confirm:    { TYPE_CONFIRM: "sent", CANCEL: "live_compose" },
  sent:            { SEND_CORRECTION: "correction_sent" },
  correction_sent: { DONE: "home" },
};

function reachableFrom(m, start, banned = new Set()) {
  const seen = new Set([start]);
  const queue = [start];
  while (queue.length) {
    const s = queue.shift();
    for (const t of Object.values(m[s])) {
      if (!seen.has(t) && !banned.has(t)) { seen.add(t); queue.push(t); }
    }
  }
  return seen;
}

const all = Object.keys(alertMachine);
const fromHome = reachableFrom(alertMachine, "home");
console.log("unreachable:", all.filter((s) => !fromHome.has(s)));
console.log("can reach 'sent' while avoiding live_confirm?",
  reachableFrom(alertMachine, "home", new Set(["live_confirm"])).has("sent"));
console.log("can reach 'sent' while avoiding live_unlock?",
  reachableFrom(alertMachine, "home", new Set(["live_unlock"])).has("sent"));
console.log("states with no way home:",
  all.filter((s) => s !== "home" && !reachableFrom(alertMachine, s).has("home")));
```

**Check.** Everything is reachable; `sent` cannot be reached without passing through both the
two-person unlock and the typed confirmation; and every state can get home (even `sent`, through
the prepared correction). The machine cannot prove the design is *usable* (only testing can), but
it proves it is free of a whole class of structural faults, and it doubles as an exact
specification for the programmers.
:::

From here, a **clickable prototype** is only a step away: a function `render(state)` that draws the
screen for each state, and one event listener (with delegation, as in prog-213 lesson 3) that reads
the `data-event` attribute of the clicked button and calls `transition`. Because the state machine
is separate from the drawing, you can change the look completely without touching the behaviour,
and vice versa:

```javascript run
const screens = {
  idle:      () => "[ Choose a file ]",
  selected:  () => "report.pdf  [ Upload ]  [ Clear ]",
  uploading: (ctx) => `Uploading… ${ctx.percent}%  [ Cancel ]`,
  error:     () => "Upload failed: connection lost.  [ Retry ]  [ Clear ]",
  success:   () => "✓ Uploaded report.pdf  [ Upload another ]",
};

// In the browser: element.innerHTML = render(...), with buttons carrying data-event attributes.
const render = (state, ctx) => screens[state](ctx);
const story = [["idle", {}], ["selected", {}], ["uploading", { percent: 40 }], ["error", {}], ["success", {}]];
for (const [s, ctx] of story) console.log(s.padEnd(10), "|", render(s, ctx));
```

The error screen says what went wrong and offers a way forward. Writing one line per state like
this is also a quick review: a state whose screen you cannot write in one clear line is a state
whose design is not yet clear.

:::warning Common mistakes
1. **Prototyping without a question.** Decide what you want to learn first; then choose the
   cheapest prototype that can answer it.
2. **Too much fidelity too early.** Polished screens attract comments about colour and fonts, and
   make everyone reluctant to throw them away.
3. **Only one idea.** Make several alternatives and compare them; you cannot judge a design with
   nothing to compare it with.
4. **Forgetting the unhappy paths.** Errors, empty lists, slow networks, cancelling halfway: write
   states for them. A state machine makes their absence visible.
5. **Booleans instead of states.** Several independent flags allow contradictory combinations; a
   single explicit state does not.
6. **Throwaway code that ships.** If a prototype is meant to be discarded, discard it; if it is
   meant to evolve, build it properly from the start.
:::

:::quiz Quick check
- q: "You want to know whether people can find their way between the eight main sections of a new app. Which prototype fits best?"
  options: ["A vertical prototype of the payment feature, fully working", "A horizontal prototype: all eight sections as linked, shallow screens", "A pixel-perfect mock-up of the home screen", "A Wizard of Oz voice assistant"]
  answer: B
  solution: |
    1. The question is about navigation across the *whole* structure: that needs breadth, not depth.
    2. A horizontal prototype has every section present and linked, with little behind each screen: exactly right.
    3. A covers one feature deeply; C covers one screen; D tests a different kind of interaction.
    4. So the answer is **B**.
- q: "Which are good reasons to keep an early prototype low in visual fidelity? Select all that apply."
  type: multi
  options: ["People comment on structure and flow instead of colours", "It is cheaper to make several alternatives", "Low fidelity proves the design is accessible", "Everyone is more willing to throw it away and change direction"]
  answer: [A, B, D]
  solution: |
    1. A, B and D are the main benefits discussed in the lesson: better feedback, cheap alternatives and willingness to change.
    2. C is false: fidelity says nothing about accessibility, which must be designed and tested (lesson 6).
    3. So the answer is **A, B and D**.
- q: "A machine has transitions idle --CHOOSE--> selected, selected --UPLOAD--> uploading, uploading --DONE--> success. Starting in idle, the events UPLOAD, CHOOSE, DONE, UPLOAD arrive, and unknown events are ignored. Where does it end?"
  options: ["success", "uploading", "selected", "idle"]
  answer: B
  solution: |
    1. idle + UPLOAD: no such transition, stay in **idle**.
    2. idle + CHOOSE: go to **selected**.
    3. selected + DONE: no such transition, stay in **selected**.
    4. selected + UPLOAD: go to **uploading**.
    5. It ends in **uploading**, option B. A would need DONE *after* UPLOAD.
- q: "An app's flow graph has a state 'settings' with no outgoing transitions. What does this most likely mean for users?"
  options: ["Nothing; final states are normal", "Users who open settings have no way back except leaving the app: a dead end", "The settings screen is unreachable", "The app will crash in settings"]
  answer: B
  solution: |
    1. No outgoing transitions means no event leads anywhere from this state.
    2. Settings is not a natural end point (unlike "order confirmed"), so this is a **dead end**: users are stuck (B).
    3. A applies only to genuine final states. C concerns *incoming* transitions, not outgoing. D confuses a design flaw with a program crash.
:::

## Exercises

:::exercise [easy] A transition function (JavaScript)
Write `next(machine, state, event)` for machines in the lesson's format
(`{ states: { name: { on: { EVENT: "target" } } } }`). Unknown events leave the state unchanged.
Then write `runAll(machine, events)` that starts in `machine.initial` and returns the final state.

```javascript starter
function next(machine, state, event) {
  // your code here
}

function runAll(machine, events) {
  // your code here
}
```

```javascript tests
{
  const m = {
    initial: "off",
    states: { off: { on: { PRESS: "on" } }, on: { on: { PRESS: "off", DIM: "dim" } }, dim: { on: { PRESS: "off" } } },
  };
  assert(next(m, "off", "PRESS") === "on", "off + PRESS = on");
  assert(next(m, "off", "DIM") === "off", "unknown events are ignored");
  assert(runAll(m, ["PRESS", "DIM"]) === "dim", "off -> on -> dim");
  assert(runAll(m, []) === "off", "no events: initial state");
  assert(runAll(m, ["DIM", "PRESS", "DIM", "PRESS"]) === "off", "off -> off -> on -> dim -> off");
}
```

:::solution
```javascript
function next(machine, state, event) {
  const target = machine.states[state].on[event];
  return target === undefined ? state : target;
}

function runAll(machine, events) {
  return events.reduce((s, ev) => next(machine, s, ev), machine.initial);
}
```
`runAll` is a **fold**: `reduce` threads the state through every event, exactly as replaying a
history of actions through a reducer did in prog-213.
:::
:::

:::exercise [easy] What can I do here?
A machine is a dict `{state: {event: target}}`. Write `available(machine, state)`, which returns the
**sorted** list of events possible in `state`, and `count(machine)`, which returns
`(number_of_states, number_of_transitions)`.

```python starter
def available(machine, state):
    # your code here
    pass

def count(machine):
    # your code here
    pass
```

```python tests
m = {"a": {"GO": "b", "STAY": "a"}, "b": {"BACK": "a"}, "c": {}}
assert available(m, "a") == ["GO", "STAY"]
assert available(m, "c") == []
assert count(m) == (3, 3), f"3 states, 3 transitions; got {count(m)}"
```

:::solution
```python
def available(machine, state):
    return sorted(machine[state])

def count(machine):
    return len(machine), sum(len(edges) for edges in machine.values())
```
`available` is what an interface should *show*: the buttons enabled in that state. Iterating a dict
gives its keys, so `sorted(machine[state])` lists the events.
:::
:::

:::exercise [medium] Find the faults
Write `faults(machine, start, finals)` that returns a dict with two sorted lists:
`"unreachable"` (states not reachable from `start`) and `"dead_ends"` (states, other than those in
`finals`, with no outgoing transitions). Write the breadth-first search yourself (no networkx).

```python starter
from collections import deque

def faults(machine, start, finals):
    # your code here
    pass
```

```python tests
m = {
    "home": {"A": "list"}, "list": {"OPEN": "item", "BACK": "home"},
    "item": {"BUY": "done"}, "done": {}, "help": {"BACK": "home"}, "settings": {},
}
r = faults(m, "home", {"done"})
assert r == {"unreachable": ["help", "settings"], "dead_ends": ["settings"]}, r
assert faults({"x": {}}, "x", {"x"}) == {"unreachable": [], "dead_ends": []}
```

:::hint
Keep a `seen` set and a `deque` queue starting with `start`. Pop a state, push every target you have
not seen. Afterwards, unreachable states are those in `machine` but not in `seen`.
:::

:::solution
```python
from collections import deque

def faults(machine, start, finals):
    seen = {start}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        for t in machine[s].values():
            if t not in seen:
                seen.add(t)
                queue.append(t)
    return {
        "unreachable": sorted(set(machine) - seen),
        "dead_ends": sorted(s for s, edges in machine.items() if not edges and s not in finals),
    }
```
Breadth-first search visits every state reachable from the start exactly once, in time proportional
to the number of states plus transitions. `settings` is both unreachable and a dead end: two
separate faults, so it is reported in both lists.
:::
:::

:::exercise [medium] Replay a session log (JavaScript)
Usability tests often log raw events. Write `replay(machine, events)` that starts at
`machine.initial` and returns `{ final, path, ignored }`: the final state, the list of states visited
(including the initial one, adding a state only when it changes), and the number of ignored events.
Many ignored events in a log are a warning sign: the participant kept trying things the interface did
not allow.

```javascript starter
function replay(machine, events) {
  // your code here
}
```

```javascript tests
{
  const m = {
    initial: "idle",
    states: {
      idle: { on: { CHOOSE: "selected" } },
      selected: { on: { UPLOAD: "uploading", CLEAR: "idle" } },
      uploading: { on: { DONE: "success", FAIL: "error" } },
      error: { on: { RETRY: "uploading" } },
      success: { on: {} },
    },
  };
  const r = replay(m, ["UPLOAD", "UPLOAD", "CHOOSE", "UPLOAD", "FAIL", "RETRY", "DONE", "DONE"]);
  assert(r.final === "success", "ends in success");
  assert(JSON.stringify(r.path) === '["idle","selected","uploading","error","uploading","success"]', JSON.stringify(r.path));
  assert(r.ignored === 3, "two UPLOADs before choosing and a final DONE were ignored, got " + r.ignored);
  const empty = replay(m, []);
  assert(empty.final === "idle" && empty.path.length === 1 && empty.ignored === 0, "empty log");
}
```

:::hint
Keep three variables: `state`, `path` (starting as `[machine.initial]`) and `ignored`. For each event,
look up the target; if it is `undefined`, count it as ignored, otherwise move, and push to `path` only
when the target differs from the current state.
:::

:::solution
```javascript
function replay(machine, events) {
  let state = machine.initial;
  const path = [state];
  let ignored = 0;
  for (const ev of events) {
    const target = machine.states[state].on[ev];
    if (target === undefined) {
      ignored++;
    } else {
      if (target !== state) path.push(target);
      state = target;
    }
  }
  return { final: state, path, ignored };
}
```
The two ignored UPLOAD events at the start are exactly the kind of evidence you want from a log: the
participant tried to upload before choosing a file, which suggests the Upload button was visible but
should have been visibly disabled, or the "choose a file" step was not obvious.
:::
:::

:::exercise [hard] Shortest route and escape hatches
Write `shortest_events(machine, start, goal)` that returns the shortest list of events leading from
`start` to `goal` (or `None` if impossible), and `trapped(machine, home, finals)` that returns the
sorted list of non-final states, reachable from `home`, from which `home` cannot be reached.

```python starter
from collections import deque

def shortest_events(machine, start, goal):
    # your code here
    pass

def trapped(machine, home, finals):
    # your code here
    pass
```

```python tests
shop = {
    "home": {"SEARCH": "results", "CART": "cart"},
    "results": {"OPEN": "product", "BACK": "home"},
    "product": {"ADD": "cart", "BACK": "results"},
    "cart": {"CHECKOUT": "address", "BACK": "home"},
    "address": {"NEXT": "payment"},
    "payment": {"PAY": "confirmed", "BACK": "address"},
    "confirmed": {},
}
assert shortest_events(shop, "home", "confirmed") == ["CART", "CHECKOUT", "NEXT", "PAY"]
assert shortest_events(shop, "product", "home") == ["ADD", "BACK"] or shortest_events(shop, "product", "home") == ["BACK", "BACK"]
assert shortest_events(shop, "home", "home") == []
assert shortest_events(shop, "confirmed", "home") is None
assert trapped(shop, "home", {"confirmed"}) == ["address", "payment"], trapped(shop, "home", {"confirmed"})
shop["address"]["CANCEL"] = "cart"
assert trapped(shop, "home", {"confirmed"}) == [], "adding CANCEL fixes the trap"
```

:::hint
For the shortest path, do breadth-first search but remember, for each state, the state and event you
came from (`parent[t] = (s, event)`); when you reach the goal, walk the parents back and reverse.
For `trapped`, call `shortest_events(machine, s, home)` for each reachable state.
:::

:::solution
```python
from collections import deque

def shortest_events(machine, start, goal):
    parent = {start: None}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        if s == goal:
            events = []
            while parent[s] is not None:
                s, ev = parent[s]
                events.append(ev)
            return events[::-1]
        for ev, t in machine[s].items():
            if t not in parent:
                parent[t] = (s, ev)
                queue.append(t)
    return None

def trapped(machine, home, finals):
    reachable = [s for s in machine if shortest_events(machine, home, s) is not None]
    return sorted(s for s in reachable
                  if s not in finals and shortest_events(machine, s, home) is None)
```
Breadth-first search explores states in order of distance, so the first time it reaches the goal it
has found a shortest route. `address` and `payment` form a trap: they lead only to each other and
to the final state. One `CANCEL` back to the cart frees both, which is what Nielsen's "emergency
exit" heuristic asks for. (Calling the search once per state is fine for interface-sized machines;
for huge graphs you would instead search *backwards* from `home` once.)
:::
:::

:::exercise [hard] A sign-up form with guards (JavaScript)
Some transitions should only happen if a condition holds. Write `signupStep(state, event)` for a
sign-up form whose state is an object `{ mode, email, password, error }`:

* In mode `"editing"`: `{ type: "EMAIL", value }` and `{ type: "PASSWORD", value }` update the
  fields and clear `error`. `{ type: "SUBMIT" }` moves to `"submitting"` **only if** the email
  contains `@` and the password has at least 8 characters; otherwise it stays in `"editing"` with
  `error` set to `"invalid"`.
* In `"submitting"`: `{ type: "OK" }` goes to `"done"`; `{ type: "FAIL", message }` goes back to
  `"editing"` with `error` set to the message; all other events are ignored (no editing while
  submitting).
* In `"done"`: every event is ignored.

Never change the input object (return a new one). Then the tests try 2,000 random event sequences and
check that the form never reaches `"submitting"` or `"done"` with invalid data.

```javascript starter
function signupStep(state, event) {
  // your code here
}
```

```javascript tests
{
  const start = { mode: "editing", email: "", password: "", error: null };
  let s = signupStep(start, { type: "SUBMIT" });
  assert(s.mode === "editing" && s.error === "invalid", "empty form cannot submit");
  assert(start.error === null, "do not mutate the input");
  s = signupStep(s, { type: "EMAIL", value: "a@b.c" });
  assert(s.error === null && s.email === "a@b.c", "typing clears the error");
  s = signupStep(s, { type: "PASSWORD", value: "longenough" });
  s = signupStep(s, { type: "SUBMIT" });
  assert(s.mode === "submitting", "valid form submits");
  assert(signupStep(s, { type: "EMAIL", value: "x" }).email === "a@b.c", "no editing while submitting");
  const failed = signupStep(s, { type: "FAIL", message: "email taken" });
  assert(failed.mode === "editing" && failed.error === "email taken", "failure returns to editing");
  const done = signupStep(s, { type: "OK" });
  assert(done.mode === "done" && signupStep(done, { type: "FAIL", message: "x" }).mode === "done", "done is final");

  // Random testing: no sequence of events may submit invalid data.
  const values = ["", "bob", "bob@x.org", "short", "correcthorse"];
  const types = ["EMAIL", "PASSWORD", "SUBMIT", "OK", "FAIL"];
  let seed = 7;
  const rand = (n) => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed % n; };
  for (let run = 0; run < 2000; run++) {
    let st = start;
    for (let i = 0; i < 12; i++) {
      const type = types[rand(types.length)];
      st = signupStep(st, { type, value: values[rand(values.length)], message: "server says no" });
      if (st.mode !== "editing") {
        assert(st.email.includes("@") && st.password.length >= 8, "invalid data reached " + st.mode + ": " + JSON.stringify(st));
      }
    }
  }
}
```

:::hint
Use a `switch` on `state.mode`, and inside it on `event.type`. Build new states with the spread
syntax: `{ ...state, email: event.value, error: null }`. Write the guard as a small function
`isValid(state)`.
:::

:::solution
```javascript
const isValid = (s) => s.email.includes("@") && s.password.length >= 8;

function signupStep(state, event) {
  switch (state.mode) {
    case "editing":
      if (event.type === "EMAIL") return { ...state, email: event.value, error: null };
      if (event.type === "PASSWORD") return { ...state, password: event.value, error: null };
      if (event.type === "SUBMIT")
        return isValid(state) ? { ...state, mode: "submitting", error: null } : { ...state, error: "invalid" };
      return state;
    case "submitting":
      if (event.type === "OK") return { ...state, mode: "done" };
      if (event.type === "FAIL") return { ...state, mode: "editing", error: event.message };
      return state;
    default: // "done"
      return state;
  }
}
```
The **guard** `isValid` sits on exactly one transition, so it cannot be forgotten in some other code
path. The random test is a small example of **property-based testing**: instead of listing cases,
you state a property that must always hold ("nothing invalid is ever submitted") and let a generator
hunt for counterexamples. Removing the guard makes the test fail within a few runs, which is a good
way to convince yourself the test is worth having. The simple random-number formula keeps the test
repeatable.
:::
:::

:::summary
- A **prototype** is a question in physical form: decide what you need to learn, then pick the cheapest prototype that answers it.
- Fidelity has several dimensions (**visual, breadth, depth, interactivity, data**); **horizontal** prototypes test structure, **vertical** ones test a feature end to end.
- Low fidelity (sketches, **storyboards**, **paper prototypes**, **Wizard of Oz**) gives honest feedback cheaply; make **several alternatives** and compare them.
- Plain HTML and CSS make quick, realistic **wireframes**; realistic content exposes layout problems that placeholder text hides.
- Model behaviour as a **state machine** (states, events, transitions): impossible states become impossible, and constraints live in the structure.
- Because the machine is a graph, you can check it automatically for **unreachable states**, **dead ends**, **missing escape routes** and the **shortest path** for a task.
- Keep behaviour (the machine) separate from appearance (`render(state)`) so each can change without breaking the other.
:::
