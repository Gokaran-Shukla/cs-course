---
title: "Events and interactivity"
minutes: 80
objectives:
  - "Explain event-driven programming and attach handlers with `addEventListener`"
  - "Use the event object: `target`, `currentTarget`, `key` and `preventDefault`"
  - "Trace how an event travels through the capture, target and bubble phases, and use event delegation"
  - "Structure an interactive page as state, a render function and pure update functions"
  - "Control how often handlers run with debouncing"
---

Your to-do app shows a list of 1,000 tasks, each with a small **Delete** button. The obvious
plan is to find all 1,000 buttons and attach a "when clicked, delete this task" instruction to
each. It works, until you add a new task and its Delete button does nothing, because it did
not exist when you attached the instructions. And every time you redraw the list you must
remember to attach them all again. Professional web code does something much simpler: it
attaches **one** instruction to the list itself, and that single listener handles clicks on
every button inside it, including buttons added later. This lesson explains why that works,
and how to organise an interactive page so that it stays correct as it grows.

## Event-driven programs

The programs you wrote in Python ran from top to bottom, and when they needed input they
stopped and waited for it with `input()`. A web page cannot work like that: the user might
click any of twenty buttons, type in a box, resize the window or do nothing at all, in any
order. So browser code is written as an **event-driven program**. Something that happens is
an **event** (a click, a key press, a page finishing loading). You write small functions called
**event handlers** (or **listeners**) and register them, saying "when *this* event happens to
*this* element, call *this* function". Then your script ends. The browser keeps running, and
calls your handlers whenever their events occur.

```javascript
// in a page's script: a counter button
const button = document.querySelector("#count-btn");
let clicks = 0;

button.addEventListener("click", (event) => {
  clicks += 1;
  button.textContent = `Clicked ${clicks} times`;
});
```

`addEventListener(type, handler)` registers the handler; you can add several to one element
and they run in the order they were added. Notice that you pass the **function itself**; you
do not call it. The browser calls it later, passing an **event object** describing what
happened. The handler is a closure (lesson 1): it can see and change `clicks` long after the
script that created it finished.

The event object's most useful parts:

| Property or method | Meaning |
|---|---|
| `event.type` | the kind of event, such as `"click"` |
| `event.target` | the element where the event actually happened (for example, the innermost element clicked) |
| `event.currentTarget` | the element whose listener is running now |
| `event.key` | for keyboard events, the key: `"a"`, `"Enter"`, `"ArrowLeft"`, `"Escape"` |
| `event.preventDefault()` | cancel the browser's default action (following a link, submitting a form) |
| `event.stopPropagation()` | stop the event travelling further (see below) |

To stop listening, call `removeEventListener` with the **same** function object, so keep it in
a variable; or pass `{ once: true }` as a third argument to `addEventListener` to remove the
listener automatically after its first call.

### The events you will use most

| Event | Fires when | Typical use |
|---|---|---|
| `click` | an element is clicked, tapped, or a button is activated with <kbd>Enter</kbd> or <kbd>Space</kbd> | buttons |
| `input` | the value of a text box changes, on every keystroke | live search, character counters |
| `change` | a value is committed: a checkbox ticked, a select changed, a text box left after editing | settings |
| `submit` | a form is submitted (button or <kbd>Enter</kbd> in a field) | forms |
| `keydown` | a key is pressed (repeats while held) | keyboard shortcuts |
| `focus`, `blur` | an element gains or loses keyboard focus | validation hints |
| `DOMContentLoaded` | the HTML has been read and the DOM built | start-up code in classic scripts |
| `scroll`, `resize` | the page scrolls or the window changes size | sticky headers, layout |

Forms deserve a special look, because their default action surprises everyone once. When a
form is submitted, the browser **sends it and loads a new page**, wiping out your app's state.
For a form handled by JavaScript, cancel that default:

```javascript
const form = document.querySelector("#add-form");
form.addEventListener("submit", (event) => {
  event.preventDefault();                     // stay on this page
  const data = new FormData(form);            // read every named field
  const title = data.get("title").trim();
  if (title === "") return;
  addBook(title);
  form.reset();                               // clear the boxes
});
```

Listening for `submit` on the form, rather than `click` on its button, has a bonus: pressing
<kbd>Enter</kbd> in the text box also submits, so keyboard users get the same behaviour for
free. In the same spirit, use real `<button>` elements for clickable things: they can be
reached with <kbd>Tab</kbd> and fire `click` from the keyboard, which a clickable `<div>`
does not.

## Events you can run: the observer pattern

"Register functions now, call them when something happens later" is a general design idea,
not only a browser feature. It is called the **observer pattern** (or **publish/subscribe**):
a **subject** keeps a list of **observers** and notifies them all when something changes. You
can use it in your own code to let parts of an app react to each other without knowing about
each other: the shopping basket announces "changed", and the badge, the total and the save
code each listen.

The browser's own machinery is available to plain JavaScript too: any object made with
`new EventTarget()` can have listeners and dispatch events, and **`CustomEvent`** carries
your own data in its `detail` property. This runs in the boxes on this page, because it needs
no page:

```javascript run
const basket = new EventTarget();
const items = [];

basket.addEventListener("change", (e) => {
  console.log(`badge: ${e.detail.count} item(s)`);
});
basket.addEventListener("change", (e) => {
  console.log(`total: ${e.detail.total.toFixed(2)}`);
});

function addItem(name, price) {
  items.push({ name, price });
  const total = items.reduce((s, it) => s + it.price, 0);
  basket.dispatchEvent(new CustomEvent("change", { detail: { count: items.length, total } }));
}

addItem("tea", 3.5);
addItem("cake", 4.25);
```

`addItem` does not know who is listening, and the listeners do not know about each other. You
could add a third listener that saves the basket without touching `addItem` at all.

:::example Writing your own event emitter
**Problem.** Build a small `Emitter` class with `on(type, handler)`, `emit(type, data)` and
`off(type, handler)`, so you can see that there is no magic in event dispatch. `emit` should
call the handlers for that type in the order they were added, passing `data`.

**Plan.** Keep a `Map` from event type to an array of handlers. `on` appends, `off` filters
out, and `emit` loops over a copy of the array (so that a handler which removes itself during
`emit` does not make the loop skip the next one).

**Solution.**

```javascript run
class Emitter {
  #handlers = new Map();          // type -> array of functions

  on(type, handler) {
    if (!this.#handlers.has(type)) this.#handlers.set(type, []);
    this.#handlers.get(type).push(handler);
  }
  off(type, handler) {
    const list = this.#handlers.get(type) ?? [];
    this.#handlers.set(type, list.filter((h) => h !== handler));
  }
  emit(type, data) {
    for (const handler of [...(this.#handlers.get(type) ?? [])]) {
      handler(data);
    }
  }
}

const chat = new Emitter();
const shout = (msg) => console.log(`LOUD: ${msg.toUpperCase()}`);
chat.on("message", (msg) => console.log(`log: ${msg}`));
chat.on("message", shout);
chat.emit("message", "hello");
chat.off("message", shout);
chat.emit("message", "quieter now");
chat.emit("nobody-listens", "no error either");
```

1. The first `emit` calls both handlers in order.
2. `off` removes `shout` by comparing function objects with `!==`. This is exactly why
   `removeEventListener` needs the same function: two arrow functions with identical code are
   still different objects.
3. Emitting a type with no handlers does nothing.

**Check.** The output is `log: hello`, `LOUD: HELLO`, then only `log: quieter now`. This
twenty-line class is, in essence, what `addEventListener` and `dispatchEvent` do for a single
element. What the browser adds is the tree: an event on one element also visits its ancestors.
:::

## How events travel: capture, target, bubble

Click a `<button>` inside an `<li>` inside a `<ul>`. Did you click the button, the list item
or the list? All of them, and the browser reflects that. An event is dispatched along the
**path** from the top of the tree down to the element where it happened, and back up again, in
three **phases**:

```text
          document                ▲
             │                    │
           <ul>                   │  3. bubble phase: target's parent,
             │                    │     then its parent, ... up to the top
           <li>                   │
             │      1. capture    │
         <button>   phase: top    │
          (target)  down to the   │
                    target's      │
                    parent        │
             2. target phase: listeners on the button itself
```

1. In the **capture phase** the event visits each ancestor from the top down. Only listeners
   registered with `{ capture: true }` run in this phase; they are rarely needed.
2. In the **target phase** it reaches the element itself, the **target**.
3. In the **bubble phase** it goes back up through each ancestor to the top. Ordinary
   listeners run here, as well as at the target.

So a plain `click` listener on the `<ul>` runs for every click on anything inside it. Inside
that listener, `event.target` is the innermost element clicked (the button) and
`event.currentTarget` is the `<ul>`. A handler can call `event.stopPropagation()` to stop the
event visiting any further elements. A few events, such as `focus` and `blur`, do not bubble
at all.

We can model this on a tiny tree, where each node has a `parent`, to watch the order:

```javascript run
const node = (name, parent = null) => ({ name, parent, listeners: [] });
const ul = node("ul");
const li = node("li", ul);
const button = node("button", li);

function listen(n, handler, capture = false) {
  n.listeners.push({ handler, capture });
}

function dispatch(target) {
  const path = [];
  for (let n = target.parent; n !== null; n = n.parent) path.unshift(n);  // top first
  for (const n of path) {                                   // 1. capture, top down
    for (const l of n.listeners) if (l.capture) l.handler(`capture at ${n.name}`);
  }
  for (const l of target.listeners) l.handler(`target at ${target.name}`);  // 2. target
  for (const n of [...path].reverse()) {                    // 3. bubble, bottom up
    for (const l of n.listeners) if (!l.capture) l.handler(`bubble at ${n.name}`);
  }
}

for (const n of [ul, li, button]) {
  listen(n, (msg) => console.log(msg));
  listen(n, (msg) => console.log(msg), true);
}
dispatch(button);
```

(In this simple model, all of the target's listeners run in the order they were added. Current
browsers run the target's capture listeners first and its ordinary ones second; the last
exercise of this lesson models that.)

### Event delegation

Bubbling is the answer to the puzzle from the start of the lesson. Instead of a listener on
every Delete button, put **one** listener on the list, and in it work out which button was
clicked from `event.target`. This is called **event delegation**:

```html
<ul id="tasks">
  <li data-id="17">Buy milk <button class="delete">Delete</button></li>
  <li data-id="18">Call Sam <button class="delete">Delete</button></li>
</ul>
```

```javascript
document.querySelector("#tasks").addEventListener("click", (event) => {
  const button = event.target.closest("button.delete");   // nearest ancestor (or self) matching
  if (button === null) return;                             // the click was somewhere else
  const id = Number(button.closest("li").dataset.id);      // data-id="17" -> dataset.id
  deleteTask(id);
});
```

`closest(selector)` walks up from an element to the nearest ancestor (or the element itself)
matching the selector, and returns `null` if there is none. It matters because the target
might be an icon *inside* the button. Custom attributes whose names start with `data-` are
the standard place to keep information such as an id on an element, and appear in the
element's `dataset` object.

Delegation has three advantages: one listener instead of a thousand, it works for elements
added later, and you never need to re-attach listeners after redrawing the list.

:::example Delegation, modelled
**Problem.** Using the tree model of lesson 2, where elements are `{ tag, attrs, children }`,
write `handleClick(path)` for a task list. `path` is the list of elements from the list down
to the clicked element (as the browser would compute it). If the click landed inside a
`button` with class `delete`, return `{ action: "delete", id }` where `id` is the number in
the nearest `li`'s `data-id`; otherwise return `null`.

**Plan.** Implement `closest` on the path: search it from the clicked element upwards for the
first element that matches a test. Then read the id from the nearest `li`.

**Solution.**

```javascript run
const h = (tag, attrs = {}, ...children) => ({ tag, attrs, children });
const hasClass = (n, c) => (n.attrs.class ?? "").split(" ").includes(c);

// nearest element on the path, starting from the target, that passes test
function closest(path, test) {
  for (let i = path.length - 1; i >= 0; i--) {
    if (test(path[i])) return path[i];
  }
  return null;
}

function handleClick(path) {
  const button = closest(path, (n) => n.tag === "button" && hasClass(n, "delete"));
  if (button === null) return null;
  const item = closest(path.slice(0, path.indexOf(button) + 1), (n) => n.tag === "li");
  return { action: "delete", id: Number(item.attrs["data-id"]) };
}

const icon = h("span", { class: "icon" }, "x");
const btn = h("button", { class: "delete" }, icon);
const li = h("li", { "data-id": "17" }, "Buy milk ", btn);
const ul = h("ul", { id: "tasks" }, li);

console.log(handleClick([ul, li, btn, icon]));   // clicked the icon inside the button
console.log(handleClick([ul, li, btn]));         // clicked the button itself
console.log(handleClick([ul, li]));              // clicked the text of the item
```

1. Clicking the icon: searching upward from the icon finds the button, then the `li` above
   it, so the result is `{"action":"delete","id":17}`.
2. Clicking the button directly gives the same.
3. Clicking the item's text finds no delete button on the path: `null`, so the handler ignores
   the click.

**Check.** This is exactly the logic of the real delegated handler above, which is why that
handler copes with icons inside buttons. Keeping such logic in a function of plain data also
means you can test it without a browser.
:::

## State, render, update

As soon as a page has a few interacting parts, scattering "change this element" code across
handlers leads to bugs: the count says 3 but the list shows 4. A more robust structure, used
by every modern framework, is:

1. Keep all the information that matters in one **state** object, a single source of truth.
2. Write a **render** function that draws the page from the state (lesson 2's render
   functions).
3. Make handlers do only one thing: describe what happened and **update** the state, then
   render again.

```text
   user clicks ──► handler ──► update(state, action) ──► new state ──► render(state) ──► page
        ▲                                                                                 │
        └─────────────────────────────── user sees the page ◄────────────────────────────┘
```

The update step is best written as a pure function called a **reducer**:
`(state, action) => newState`. An **action** is a small object describing what happened, such
as `{ type: "add", title: "Call Sam" }`. A reducer does not change the old state; it returns a
new one, built with spread (lesson 1). That makes it trivial to test, and it makes features
such as undo almost free: keep the old states in an array.

```javascript run
function reducer(state, action) {
  switch (action.type) {
    case "add":
      return { ...state, nextId: state.nextId + 1,
               tasks: [...state.tasks, { id: state.nextId, title: action.title, done: false }] };
    case "toggle":
      return { ...state,
               tasks: state.tasks.map((t) => (t.id === action.id ? { ...t, done: !t.done } : t)) };
    default:
      return state;                      // unknown actions change nothing
  }
}

const render = (s) => s.tasks.map((t) => `[${t.done ? "x" : " "}] ${t.title}`).join("\n");

const history = [{ nextId: 1, tasks: [] }];
const dispatch = (action) => history.push(reducer(history.at(-1), action));

dispatch({ type: "add", title: "Buy milk" });
dispatch({ type: "add", title: "Call Sam" });
dispatch({ type: "toggle", id: 1 });
console.log(render(history.at(-1)));
console.log("--- undo ---");
console.log(render(history.at(-2)));     // the previous state is untouched
```

`switch` compares a value against several `case`s with `===`; each case here ends with
`return`, so execution never "falls through" to the next case (without a `return` or `break`
it would). In the browser, the last step of `dispatch` would be
`root.innerHTML = render(newState)` or a smarter DOM update, and the handlers would contain a
single line each, such as `dispatch({ type: "toggle", id })`.

## Handling floods of events: debouncing

Some events fire very often: `input` on every keystroke, `scroll` and `resize` many times a
second. If the handler is expensive (searching a large list, or asking a server, as you will
in lesson 5), running it every time wastes work and can make the page stutter. Two standard
remedies:

* **Debouncing**: wait until the events *stop* for a given time, then run once with the latest
  values. Ideal for a search box: search when the user pauses typing.
* **Throttling**: run at most once per time interval, however many events arrive. Ideal for
  scroll position updates.

Both rely on `setTimeout(fn, ms)`, which asks the browser to call `fn` after at least `ms`
milliseconds and returns an id you can pass to `clearTimeout` to cancel it. Lesson 4 explains
exactly how such timers fit into JavaScript's single thread.

:::example A debounced search box
**Problem.** The function `search(text)` is slow. Make a version that, when called many times
in quick succession, runs `search` only once, 300 ms after the last call, with the last text.

**Plan.** Keep the id of the pending timer in a closure. Each call cancels the pending timer
(if any) and starts a new one, so only the timer started by the last call survives.

**Solution.**

```javascript run
function debounce(fn, ms) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);                       // cancel the previous plan, if any
    timer = setTimeout(() => fn(...args), ms);  // and plan again from now
  };
}

const started = Date.now();
const search = (text) => console.log(`searching for "${text}" after ${Date.now() - started} ms`);
const debouncedSearch = debounce(search, 300);

// simulate typing "java" with 50 ms between keys
for (const [i, text] of ["j", "ja", "jav", "java"].entries()) {
  setTimeout(() => debouncedSearch(text), i * 50);
}
```

1. Keystrokes arrive at 0, 50, 100 and 150 ms. Each cancels the previous timer.
2. The last timer, started at 150 ms, fires at about 450 ms.
3. `search` runs once, with `"java"`.

**Check.** You should see a single line, `searching for "java"` after roughly 450 ms (timers
can be a few milliseconds late, never early). In a page you would write
`input.addEventListener("input", (e) => debouncedSearch(e.target.value));`. Calling
`clearTimeout(null)` the first time is harmless, which keeps the code short.
:::

:::warning Common mistakes
1. **Calling the handler instead of passing it.** `button.addEventListener("click", save())`
   runs `save` immediately and registers its return value (usually `undefined`). Write
   `save` or `() => save()`.
2. **Forgetting `preventDefault()` on a form.** The page reloads and your app's state is lost;
   the symptom is a quick flash and an empty page.
3. **Removing a listener with a new function.**
   `removeEventListener("click", () => go())` removes nothing, because that arrow function was
   never added. Keep the original in a variable.
4. **Adding listeners inside `render`.** Each redraw adds another copy, so one click runs the
   handler five times. Attach listeners once, preferably on a container, with delegation.
5. **Confusing `target` with `currentTarget`.** `target` is where the event started (maybe an
   icon inside your button); `currentTarget` is the element whose listener is running.
6. **Using `this` in an arrow-function handler.** Arrow functions have no `this` of their own;
   use `event.currentTarget` instead, which works in every kind of function.
7. **Changing state without rendering, or rendering without changing state.** Funnel every
   change through one `dispatch` function that does both.
:::

:::quiz Quick check
- q: "A `click` listener is on a `<ul>`. The user clicks a `<button>` inside an `<li>` inside it. Inside the listener, what are `event.target` and `event.currentTarget`?"
  options: ["both the `<ul>`", "`target` is the `<button>`, `currentTarget` is the `<ul>`", "`target` is the `<ul>`, `currentTarget` is the `<button>`", "both the `<button>`"]
  answer: B
  solution: |
    1. `target` is where the event happened: the innermost element clicked, the `<button>`.
    2. The event bubbles up to the `<ul>`, whose listener runs; `currentTarget` is the element whose listener is running, the `<ul>`.
    3. So **B**. Option C swaps them, a common slip.
- q: "What does this code do when the page loads?"
  code: |
    button.addEventListener("click", alert("hi"));
  lang: javascript
  options: ["Shows `hi` each time the button is clicked", "Shows `hi` once, immediately, and clicks then do nothing useful", "Throws a `SyntaxError`", "Shows `hi` on the first click only"]
  answer: B
  solution: |
    1. `alert("hi")` has brackets, so it is **called** straight away, while the arguments to `addEventListener` are being worked out.
    2. Its return value, `undefined`, is what gets registered as the handler, which does nothing.
    3. So **B**. To run on each click, pass a function: `() => alert("hi")`.
- q: "Which are advantages of event delegation (one listener on a container)? Select all that apply."
  type: multi
  options: ["It handles elements added after the listener was attached", "It needs far fewer listeners for long lists", "It makes the event skip the bubble phase", "Listeners need not be re-attached after the list is redrawn"]
  answer: [A, B, D]
  solution: |
    1. A: the container's listener catches clicks bubbling up from any child, including new ones. True.
    2. B: one listener replaces one per item. True.
    3. C: delegation *relies* on bubbling; it does not skip it. False.
    4. D: the container is not redrawn, so its listener survives. True.
- q: "A debounced function with a 200 ms delay is called at 0 ms, 100 ms and 250 ms. When does the original function run?"
  options: ["At 200 ms only", "At 200 ms and 450 ms", "At 450 ms only", "At 0 ms only"]
  answer: C
  solution: |
    1. The call at 0 ms schedules a run at 200 ms.
    2. The call at 100 ms comes before 200 ms, so it cancels that run and schedules one at 300 ms.
    3. The call at 250 ms comes before 300 ms, so it cancels that run too and schedules one at 450 ms.
    4. No further calls arrive, so the function runs once, at **450 ms**: **C**. Option B forgets that the 100 ms call restarted the wait; A and D describe a function that runs on the first call (that would be closer to throttling).
:::

## Exercises

:::exercise [easy] A counter reducer
Write `counter(state, action)` for a counter whose state is a number. Actions are
`{ type: "increment" }`, `{ type: "decrement" }` and `{ type: "reset" }`. The counter never
goes below 0. Unknown actions return the state unchanged.

```javascript starter
function counter(state, action) {
  // your code here
}
```

```javascript tests
{
  assert(counter(0, { type: "increment" }) === 1, "increment from 0 gives 1");
  assert(counter(5, { type: "decrement" }) === 4, "decrement from 5 gives 4");
  assert(counter(0, { type: "decrement" }) === 0, "never below 0");
  assert(counter(9, { type: "reset" }) === 0, "reset gives 0");
  assert(counter(3, { type: "jump" }) === 3, "unknown actions change nothing");
  const end = [{ type: "increment" }, { type: "increment" }, { type: "decrement" }, { type: "increment" }]
    .reduce(counter, 0);
  assert(end === 2, "a sequence of actions folded with reduce should end at 2");
}
```

:::solution
```javascript
function counter(state, action) {
  switch (action.type) {
    case "increment":
      return state + 1;
    case "decrement":
      return Math.max(0, state - 1);
    case "reset":
      return 0;
    default:
      return state;
  }
}
```
`Math.max(0, state - 1)` enforces the floor. The last test shows a lovely property of
reducers: because they have the shape `(state, action) => state`, the array method `reduce`
can replay a whole history of actions from a starting state in one line.
:::
:::

:::exercise [easy] once
Write `once(fn)`, which returns a function that calls `fn` (with whatever arguments it
receives) the first time it is called and returns `fn`'s result; every later call does not
call `fn` and returns that first result again. This is what `{ once: true }` does for listeners.

```javascript starter
function once(fn) {
  // your code here
}
```

```javascript tests
{
  let calls = 0;
  const init = once((x) => { calls++; return x * 10; });
  assert(init(4) === 40, "first call returns fn's result");
  assert(init(5) === 40, "later calls return the first result");
  assert(calls === 1, "fn must run only once, but ran " + calls + " times");
  let n = 0;
  const noResult = once(() => { n++; });
  noResult(); noResult();
  assert(n === 1, "even when fn returns undefined it must run only once");
}
```

:::solution
```javascript
function once(fn) {
  let called = false;
  let result;
  return (...args) => {
    if (!called) {
      called = true;
      result = fn(...args);
    }
    return result;
  };
}
```
The returned function closes over `called` and `result`. A separate `called` flag is needed:
testing `result === undefined` would call `fn` again whenever its first result happened to be
`undefined`, which the last test catches. Setting `called = true` before calling `fn` also
protects against `fn` calling the wrapper again while it runs.
:::
:::

:::exercise [medium] Subscriptions that clean up
Write a class `Store` that holds state and lets observers subscribe:

* `new Store(reducer, initialState)`;
* `getState()` returns the current state;
* `subscribe(fn)` registers `fn` and returns an **unsubscribe** function that removes it;
* `dispatch(action)` sets the state to `reducer(state, action)` and then calls every
  subscriber with the new state, **but only if the state changed** (compare with `!==`).

```javascript starter
class Store {
  // your code here
}
```

```javascript tests
{
  const reducer = (s, a) => (a.type === "add" ? s + a.n : s);
  const store = new Store(reducer, 0);
  const seen = [];
  const unsubscribe = store.subscribe((s) => seen.push(s));
  store.dispatch({ type: "add", n: 2 });
  store.dispatch({ type: "add", n: 3 });
  assert(store.getState() === 5, "state should be 5");
  assert(JSON.stringify(seen) === "[2,5]", "subscriber should see 2 then 5, saw " + JSON.stringify(seen));
  store.dispatch({ type: "nothing" });
  assert(seen.length === 2, "no notification when the state did not change");
  unsubscribe();
  store.dispatch({ type: "add", n: 1 });
  assert(seen.length === 2 && store.getState() === 6, "after unsubscribing, no more calls (but state still updates)");
  const a = [], b = [];
  const s2 = new Store(reducer, 10);
  s2.subscribe((s) => a.push(s));
  s2.subscribe((s) => b.push(s));
  s2.dispatch({ type: "add", n: 1 });
  assert(a[0] === 11 && b[0] === 11, "every subscriber is notified");
}
```

:::hint
Keep the subscribers in a `Set` (or array) in a private field. `subscribe` can return an arrow
function that deletes `fn` from it: the arrow function closes over `fn`.
:::

:::solution
```javascript
class Store {
  #state;
  #reducer;
  #subscribers = new Set();

  constructor(reducer, initialState) {
    this.#reducer = reducer;
    this.#state = initialState;
  }
  getState() {
    return this.#state;
  }
  subscribe(fn) {
    this.#subscribers.add(fn);
    return () => this.#subscribers.delete(fn);
  }
  dispatch(action) {
    const next = this.#reducer(this.#state, action);
    if (next === this.#state) return;          // nothing changed: stay quiet
    this.#state = next;
    for (const fn of [...this.#subscribers]) fn(next);
  }
}
```
Returning an unsubscribe function is a neat alternative to a separate `unsubscribe(fn)`
method: the caller cannot get the wrong function, because the closure remembers it. The
"only if changed" rule works with `!==` because reducers return the **same** object when
nothing changes and a **new** one when something does; that is one of the main reasons to
write immutable updates. (The arrow function inside `subscribe` uses `this` from `subscribe`,
because arrow functions have no `this` of their own.) This is the core of the Redux library,
in fifteen lines.
:::
:::

:::exercise [medium] A to-do reducer
Write `todos(state, action)` where `state` is an array of `{ id, title, done }` objects and
actions are:

* `{ type: "add", id, title }` appends a task (not done); an empty or whitespace-only title is
  ignored, and the title is trimmed;
* `{ type: "toggle", id }` flips `done` on that task;
* `{ type: "remove", id }` removes that task;
* `{ type: "clearDone" }` removes all done tasks.

Never change the old state or the old task objects: return new ones. Return the **same**
array for unknown actions and for actions that change nothing.

```javascript starter
function todos(state, action) {
  // your code here
}
```

```javascript tests
{
  let s = [];
  s = todos(s, { type: "add", id: 1, title: "  Buy milk " });
  s = todos(s, { type: "add", id: 2, title: "Call Sam" });
  assert(s.length === 2 && s[0].title === "Buy milk" && s[0].done === false, "add trims and starts not done");
  assert(todos(s, { type: "add", id: 3, title: "   " }) === s, "a blank title changes nothing (same array)");
  const before = s;
  const firstTask = s[0];
  s = todos(s, { type: "toggle", id: 1 });
  assert(s[0].done === true, "toggle marks it done");
  assert(firstTask.done === false && before[0] === firstTask, "the old state and old task must not change");
  assert(s[1] === before[1], "untouched tasks can be reused");
  s = todos(s, { type: "clearDone" });
  assert(s.length === 1 && s[0].id === 2, "clearDone removes done tasks");
  s = todos(s, { type: "remove", id: 2 });
  assert(Array.isArray(s) && s.length === 0, "remove removes the task");
  assert(todos(before, { type: "dance" }) === before, "unknown action returns the same array");
}
```

:::hint
`map` with a spread (`{ ...t, done: !t.done }`) for toggle, `filter` for remove and clearDone,
spread for add. For "blank title" return `state` itself before building anything.
:::

:::solution
```javascript
function todos(state, action) {
  switch (action.type) {
    case "add": {
      const title = action.title.trim();
      if (title === "") return state;
      return [...state, { id: action.id, title, done: false }];
    }
    case "toggle":
      return state.map((t) => (t.id === action.id ? { ...t, done: !t.done } : t));
    case "remove":
      return state.filter((t) => t.id !== action.id);
    case "clearDone":
      return state.filter((t) => !t.done);
    default:
      return state;
  }
}
```
The braces after `case "add":` create a block so `const title` is local to that case (all
cases of a `switch` share one scope otherwise). `map` and `filter` always return new arrays,
and the toggled task is a new object, so the old state is never touched; untouched tasks are
shared between the old and new arrays, which is safe precisely because nobody changes them.
This **structural sharing** keeps immutable updates cheap. The tests do not demand that
`toggle` or `remove` of a missing id return the same array; a stricter version could check
`state.some(...)` first.
:::
:::

:::exercise [hard] debounce with cancel and flush
Write `debounce(fn, ms)` that returns a debounced function `d` as in the worked example, plus
two methods:

* `d.cancel()` drops any pending call;
* `d.flush()` runs a pending call **now** (with its latest arguments) instead of waiting, and
  does nothing if no call is pending.

`fn` must never run twice for the same burst of calls.

```javascript starter
function debounce(fn, ms) {
  // your code here
}
```

```javascript tests
{
  const sleep = (t) => new Promise((r) => setTimeout(r, t));
  let log = [];
  const d = debounce((x) => log.push(x), 40);
  d("a"); d("b"); d("c");
  assert(log.length === 0, "nothing runs immediately");
  await sleep(80);
  assert(JSON.stringify(log) === '["c"]', "runs once with the last argument, got " + JSON.stringify(log));

  log = [];
  d("x"); d("y");
  d.cancel();
  await sleep(80);
  assert(log.length === 0, "cancel drops the pending call");

  d("p"); d("q");
  d.flush();
  assert(JSON.stringify(log) === '["q"]', "flush runs immediately with the latest argument");
  await sleep(80);
  assert(log.length === 1, "after flush, the timer must not run it again");
  d.flush();
  assert(log.length === 1, "flush with nothing pending does nothing");
}
```

:::hint
Functions are objects, so you can attach properties: `d.cancel = () => ...`. Keep both the
timer id and the latest arguments in the closure, and use `null` for "nothing pending". Put
the "really call `fn`" code in one small helper that both the timer and `flush` use, and make
it clear the pending state before calling `fn`.
:::

:::solution
```javascript
function debounce(fn, ms) {
  let timer = null;
  let pendingArgs = null;

  const run = () => {
    const args = pendingArgs;
    clearTimeout(timer);
    timer = null;
    pendingArgs = null;           // clear first, so nothing can run this burst twice
    fn(...args);
  };

  const d = (...args) => {
    pendingArgs = args;
    clearTimeout(timer);
    timer = setTimeout(run, ms);
  };
  d.cancel = () => {
    clearTimeout(timer);
    timer = null;
    pendingArgs = null;
  };
  d.flush = () => {
    if (pendingArgs !== null) run();
  };
  return d;
}
```
All three entry points share the closure variables. `run` is the only place that calls `fn`,
and it cancels the timer and clears `pendingArgs` before calling, so a `flush` followed by the
timer firing cannot call `fn` twice. `flush` is useful when the page is about to close: you
want the last debounced save to happen now, not never. The tests use `await` at the top
level, which works because the runner wraps your code in an `async` function (lesson 4).
:::
:::

:::exercise [hard] Dispatch with stopPropagation
Model the full dispatch algorithm. Nodes are `{ name, parent, listeners }` and a listener is
`{ type, handler, capture }`. Write `dispatch(target, event)` where `event` is a plain object
with `type` and `bubbles` (true or false). It must:

1. set `event.target = target`, and give `event` a method `stopPropagation()`;
2. **capture**: for each ancestor from the root down to the target's parent, run its listeners
   of this type that have `capture: true`;
3. **target**: run the target's listeners of this type (capture ones first, then the others,
   each group in the order added);
4. **bubble** (only if `event.bubbles`): for each ancestor from the parent up to the root, run
   its listeners of this type with `capture: false`;
5. before each handler call, set `event.currentTarget` to the node whose listener it is, and
   call the handler with `event`;
6. after `stopPropagation()` is called, finish the listeners **on the current node** but visit
   no further nodes.

```javascript starter
function dispatch(target, event) {
  // your code here
}
```

```javascript tests
{
  const node = (name, parent = null) => ({ name, parent, listeners: [] });
  const on = (n, type, handler, capture = false) => n.listeners.push({ type, handler, capture });
  const root = node("root"), mid = node("mid", root), leaf = node("leaf", mid);
  let log = [];
  const rec = (tag) => (e) => log.push(`${tag}:${e.currentTarget.name}:${e.target.name}`);
  for (const n of [root, mid, leaf]) {
    on(n, "click", rec("bub"));
    on(n, "click", rec("cap"), true);
    on(n, "focus", rec("f"));
  }
  dispatch(leaf, { type: "click", bubbles: true });
  assert(log.join(" ") === "cap:root:leaf cap:mid:leaf cap:leaf:leaf bub:leaf:leaf bub:mid:leaf bub:root:leaf",
    "full order wrong: " + log.join(" "));

  log = [];
  dispatch(leaf, { type: "focus", bubbles: false });
  assert(log.join(" ") === "f:leaf:leaf", "a non-bubbling event stops at the target: " + log.join(" "));

  log = [];
  on(mid, "click", (e) => { log.push("stop"); e.stopPropagation(); });
  on(mid, "click", rec("after"));
  dispatch(leaf, { type: "click", bubbles: true });
  assert(log.join(" ") === "cap:root:leaf cap:mid:leaf cap:leaf:leaf bub:leaf:leaf bub:mid:leaf stop after:mid:leaf",
    "stopPropagation finishes the current node then stops: " + log.join(" "));

  log = [];
  on(root, "click", (e) => { log.push("halt"); e.stopPropagation(); }, true);
  dispatch(leaf, { type: "click", bubbles: true });
  assert(log.join(" ") === "cap:root:leaf halt", "stopping in the capture phase skips everything after: " + log.join(" "));
}
```

:::hint
Build the path of ancestors first (top first). Then make a list of **steps**, each a node and
the listeners to run there, in the order the phases visit them, and loop over the steps,
breaking out of the outer loop once a flag set by `stopPropagation` is true. Collecting the
listeners for a step with `filter` before running them also protects you from listeners added
during dispatch.
:::

:::solution
```javascript
function dispatch(target, event) {
  let stopped = false;
  event.target = target;
  event.stopPropagation = () => { stopped = true; };

  const path = [];
  for (let n = target.parent; n !== null; n = n.parent) path.unshift(n);   // root first

  const ofType = (n, capture) =>
    n.listeners.filter((l) => l.type === event.type && l.capture === capture);

  const steps = [
    ...path.map((n) => [n, ofType(n, true)]),                              // capture
    [target, [...ofType(target, true), ...ofType(target, false)]],         // target
    ...(event.bubbles ? [...path].reverse().map((n) => [n, ofType(n, false)]) : []), // bubble
  ];

  for (const [node, listeners] of steps) {
    for (const l of listeners) {
      event.currentTarget = node;
      l.handler(event);
    }
    if (stopped) break;           // finish this node's listeners, then stop
  }
}
```
Turning the three phases into one flat list of steps makes stopping easy: there is a single
loop to leave. The `stopped` flag is checked only *after* a node's listeners have all run,
which gives the rule "finish the current node". The real DOM also has
`stopImmediatePropagation()`, which skips even the remaining listeners on the current node;
you could add it with a second flag checked inside the inner loop. One small difference from
the real DOM: this solution reads every node's listener list before any handler runs, while
the DOM reads each node's list only when the event reaches that node, so there a listener
added during dispatch to a node further along the path does run.
:::
:::

:::summary
- Browser code is **event-driven**: register handlers with `addEventListener(type, handler)`
  and the browser calls them with an **event object** when events happen. Pass the function;
  do not call it.
- Use `event.target` (where it happened), `event.currentTarget` (whose listener is running),
  `event.key` and `event.preventDefault()` (essential on form `submit`).
- Events travel in three phases: **capture** (down), **target**, **bubble** (up).
  `stopPropagation()` ends the journey. **Event delegation** puts one listener on a container
  and uses `event.target.closest(...)` to find the element that matters.
- The **observer pattern** (`EventTarget`, `CustomEvent`, or your own emitter) lets parts of
  an app react to each other without knowing about each other.
- Structure pages as **state + render + update**: handlers dispatch actions, a pure
  **reducer** computes the new state immutably, and render draws it.
- **Debounce** handlers for bursty events such as typing; throttle those that must run
  regularly, such as scroll updates.
:::
