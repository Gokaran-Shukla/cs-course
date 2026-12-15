---
title: "Asynchronous JavaScript"
minutes: 85
objectives:
  - "Explain why JavaScript never blocks, and trace the event loop with its task and microtask queues"
  - "Create, chain and combine promises, and handle their errors"
  - "Rewrite promise code with `async`/`await`, choosing correctly between sequential and parallel waiting"
  - "Use `Promise.all`, `allSettled`, `race` and `any` to build timeouts and retries"
  - "Recognise the classic async bugs: a missing `await`, `forEach` with async callbacks, unhandled rejections"
---

Run this and read the output carefully before reading on.

```javascript run
console.log("1: start");
setTimeout(() => console.log("2: timer with a delay of 0 ms"), 0);
Promise.resolve().then(() => console.log("3: promise callback"));
console.log("4: end");
```

The timer was asked to wait *zero* milliseconds, yet it printed last, after a line written
below it, and even after the promise. This is not a quirk to memorise. It follows from the
one design decision that shapes every line of JavaScript in a browser: there is a **single
thread** running your code, and it must never be blocked. A weather app that waited for the
network the way Python's `input()` waits for the keyboard would freeze the whole page (no
scrolling, no clicks, no animation) for as long as the server took to answer. This lesson
explains how JavaScript waits without blocking, and gives you the tools you will use to talk to
servers in the next lesson.

## One thread and the event loop

**Synchronous** code runs one statement after another, each finishing before the next starts.
**Asynchronous** code starts an operation (a timer, a network request, reading a file) and
continues immediately; the result is delivered later, by calling a function you supplied.

JavaScript in a page runs on one thread, the **main thread**, which also handles clicks and
redraws the screen. While your code is running, nothing else happens: no other handler, no
redraw. So the browser does slow work (waiting for timers and the network) elsewhere, and
when it finishes it puts a small job in a queue to be run on the main thread. The rules for
running those jobs are called the **event loop**:

```text
   ┌─────────────────────────┐
   │       call stack        │  ← the code running now, to completion
   └───────────┬─────────────┘
               │ when the stack is empty:
               ▼
   1. run EVERY job in the microtask queue   (promise callbacks, await resumptions)
   2. maybe redraw the screen
   3. take ONE job from the task queue       (timers, clicks, network events)
   4. run it, then go back to 1
```

* The **call stack** holds the functions currently executing. A job always runs to the end:
  nothing can interrupt it in the middle.
* The **task queue** (or macrotask queue) holds jobs such as "this timer is due" or "the user
  clicked".
* The **microtask queue** holds promise callbacks. It is emptied completely after each job,
  before the next task and before any redraw.

Now the opening program makes sense. Lines 1 and 4 run first because they are part of the
current job. `setTimeout(..., 0)` puts its callback in the task queue (with a delay of "at
least 0 ms"); `.then` puts its callback in the microtask queue. When the current job ends,
microtasks go first (line 3), then the next task (line 2).

:::example Predicting the order
**Problem.** Predict the output of this program, then run it.

```javascript run
console.log("A");
setTimeout(() => {
  console.log("B");
  Promise.resolve().then(() => console.log("C"));
}, 0);
setTimeout(() => console.log("D"), 0);
Promise.resolve()
  .then(() => console.log("E"))
  .then(() => console.log("F"));
console.log("G");
```

**Plan.** Run the current job to completion, noting what goes into each queue. Then empty the
microtask queue, then take one task at a time, emptying microtasks after each.

**Solution.**

1. Current job: print `A`; queue timer task T1 (prints B); queue timer task T2 (prints D);
   queue microtask M1 (prints E); print `G`.
2. Empty microtasks: M1 prints `E`. Finishing M1 settles the promise that `.then(F)` was
   waiting on, which queues microtask M2; it runs in the same emptying: `F`.
3. Task T1: prints `B` and queues microtask M3 (prints C).
4. Empty microtasks before the next task: `C`.
5. Task T2: `D`.

**Check.** The output is `A G E F B C D`. The key step is 4: `C` comes before `D` even though
D's timer was queued long before C's promise existed, because microtasks always run before
the next task.
:::

A consequence worth remembering: a long computation on the main thread blocks everything,
including timers that are due. A timer is a *minimum* delay, not a promise of punctuality.

```javascript run
const t0 = Date.now();
setTimeout(() => console.log(`timer asked for 10 ms, ran after ${Date.now() - t0} ms`), 10);
let x = 0;
while (Date.now() - t0 < 200) x++;      // keep the thread busy for 200 ms
console.log(`busy loop finished after ${Date.now() - t0} ms`);
```

In a real page, those 200 ms would also freeze scrolling and clicks. Heavy computation belongs
in a **Web Worker**, a separate thread that talks to the page by messages; ordinary code just
needs to avoid long loops on the main thread.

## Callbacks, and why they were not enough

The oldest way to get an asynchronous result is a **callback**: you pass a function, and it is
called when the result is ready. `setTimeout` and `addEventListener` work this way. Node.js
popularised a convention for callbacks that can fail, the **error-first callback**: the first
argument is an error (or `null`), the second is the result.

```javascript run
// pretend this reads from a slow database
function getUser(id, callback) {
  setTimeout(() => {
    if (id <= 0) callback(new Error(`no user ${id}`));
    else callback(null, { id, name: `user${id}`, teamId: 7 });
  }, 20);
}

getUser(3, (err, user) => {
  if (err) return console.log("failed:", err.message);
  console.log("got", user.name);
});
getUser(-1, (err, user) => {
  if (err) return console.log("failed:", err.message);
  console.log("got", user.name);
});
```

The trouble starts when one step depends on another: get the user, then their team, then the
team's projects. Each step nests inside the previous callback, and each level needs its own
error check. The code drifts to the right in a shape programmers call **callback hell** or
the **pyramid of doom**:

```javascript
getUser(3, (err, user) => {
  if (err) return handle(err);
  getTeam(user.teamId, (err, team) => {
    if (err) return handle(err);
    getProjects(team.id, (err, projects) => {
      if (err) return handle(err);
      show(projects);                        // finally!
    });
  });
});
```

Worse, nothing stops a buggy function from calling your callback twice, or never. Promises
were added to the language in 2015 to fix all of this.

## Promises

A **promise** is an object that stands for a value that may not be ready yet. It is always in
one of three states: **pending** (still waiting), **fulfilled** (it has a value) or
**rejected** (it has an error, the **reason**). Fulfilled or rejected is called **settled**,
and once settled a promise never changes again.

You react to a promise by registering callbacks:

* `p.then(onFulfilled)` runs `onFulfilled(value)` when `p` fulfils;
* `p.catch(onRejected)` runs `onRejected(reason)` when `p` rejects;
* `p.finally(fn)` runs `fn()` either way, useful for hiding a loading spinner.

The crucial property: **`then` returns a new promise**, which settles with whatever your
callback returns. If the callback returns another promise, the new promise waits for it. If
the callback throws, the new promise rejects. So steps can be **chained** flat instead of
nested, and one `catch` at the end handles a failure at any step:

```javascript
getUser(3)
  .then((user) => getTeam(user.teamId))       // returns a promise: the chain waits for it
  .then((team) => getProjects(team.id))
  .then((projects) => show(projects))
  .catch((err) => handle(err))                 // any failure above lands here
  .finally(() => hideSpinner());
```

To turn a callback-based operation into a promise, use the constructor
`new Promise((resolve, reject) => { ... })`. The function you pass runs immediately and
receives two functions: call `resolve(value)` to fulfil the promise, or `reject(error)` to
reject it. The most useful promise in the world, `sleep`, is three lines:

```javascript run
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function getUser(id) {                         // the database example, promise style
  return new Promise((resolve, reject) => {
    setTimeout(() => {
      if (id <= 0) reject(new Error(`no user ${id}`));
      else resolve({ id, name: `user${id}`, teamId: 7 });
    }, 20);
  });
}

const t0 = Date.now();
sleep(50)
  .then(() => getUser(3))
  .then((user) => console.log(`after ${Date.now() - t0} ms:`, user.name))
  .then(() => getUser(-1))
  .then((user) => console.log("never printed", user))
  .catch((err) => console.log("caught:", err.message))
  .finally(() => console.log("done"));
```

The second `getUser` rejects, so the next `then` is skipped and the rejection travels down
the chain to `catch`, like an exception propagating up through function calls. Shortcuts exist
for promises that are already settled: `Promise.resolve(value)` and `Promise.reject(error)`.

## async and await

Chains are better than pyramids, but still not as readable as ordinary step-by-step code.
**`async` functions** give you that. Two keywords:

* Putting **`async`** before a function makes it always return a promise: a returned value
  fulfils the promise; a thrown error rejects it.
* Inside an `async` function, **`await p`** pauses *this function* until promise `p` settles,
  then gives you its value, or throws its rejection reason as an exception.

```javascript run
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function getUser(id) {
  await sleep(20);
  if (id <= 0) throw new Error(`no user ${id}`);
  return { id, name: `user${id}`, teamId: 7 };
}
async function getTeam(id) {
  await sleep(20);
  return { id, name: "Platform team" };
}

async function describeUser(id) {
  try {
    const user = await getUser(id);
    const team = await getTeam(user.teamId);
    return `${user.name} is in ${team.name}`;
  } catch (err) {
    return `could not describe user: ${err.message}`;
  }
}

console.log(await describeUser(3));
console.log(await describeUser(0));
const p = describeUser(5);
console.log("without await you get a promise:", p instanceof Promise);
```

It reads like synchronous Python, with ordinary `try`/`catch`, yet the thread is never
blocked: at each `await`, `describeUser` is suspended, the event loop runs other jobs, and the
function resumes (as a microtask) when the promise settles. The `await` at the top level works
in these boxes because each box runs inside an `async` function; in a real page, top-level
`await` works in module scripts (`type="module"`).

### Sequential or parallel?

`await` makes it easy to wait for things one after another even when they do not depend on
each other, and that is slow. If you need three independent results, **start** all three
operations first, then wait for them together with **`Promise.all`**, which takes an array of
promises and fulfils with an array of their values, in the same order, once all have fulfilled:

```javascript run
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const fetchFake = async (name, ms) => { await sleep(ms); return `${name} data`; };

let t0 = Date.now();
const a = await fetchFake("weather", 100);
const b = await fetchFake("news", 100);
const c = await fetchFake("calendar", 100);
console.log(`sequential: ${Date.now() - t0} ms`, [a, b, c]);

t0 = Date.now();
const [x, y, z] = await Promise.all([
  fetchFake("weather", 100),
  fetchFake("news", 100),
  fetchFake("calendar", 100),
]);
console.log(`parallel:   ${Date.now() - t0} ms`, [x, y, z]);
```

The parallel version takes about as long as the slowest operation (100 ms) instead of the
sum (300 ms). "Parallel" here means the *waiting* overlaps; your JavaScript still runs on one
thread. Use sequential `await` only when a step needs the result of the previous one.

## Combining promises

`Promise.all` has three siblings. All four take an iterable (usually an array) of promises.

| Combinator | Fulfils when | Rejects when | Use it for |
|---|---|---|---|
| `Promise.all(ps)` | all fulfil (array of values) | **any** rejects (first reason) | everything is needed |
| `Promise.allSettled(ps)` | all have settled, either way | never | best effort: show what worked |
| `Promise.race(ps)` | the first to settle fulfils | the first to settle rejects | timeouts |
| `Promise.any(ps)` | the first to **fulfil** | all reject (an `AggregateError`) | try several sources, take the fastest |

`allSettled` gives an array of objects such as `{ status: "fulfilled", value }` or
`{ status: "rejected", reason }`, which is ideal for a dashboard where one broken panel should
not blank the whole page. Note that none of these *cancels* the losing operations; they
simply stop waiting for them. (Real cancellation needs the operation's co-operation; lesson 5
shows `AbortController`, which `fetch` supports.)

:::example A dashboard loader with a time limit
**Problem.** A dashboard loads three panels. Each panel must give up after 150 ms with the
message `"timed out"`, a failing panel shows its error message, and the other panels must still
appear. Loading must take no longer than about 150 ms in total.

**Plan.** Write `withTimeout(promise, ms)` using `Promise.race` against a promise that rejects
after `ms` milliseconds. Wrap each panel's promise, start all three at once, and collect them
with `Promise.allSettled` so that failures do not stop the others.

**Solution.**

1. The timeout promise rejects after `ms`; whichever settles first decides the race.
2. Clear the timer when the race is over, so no stray timer is left running.
3. `allSettled` turns every outcome into a status record, which we print.

```javascript run
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function withTimeout(promise, ms) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error("timed out")), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

async function panel(name, ms, fail = false) {
  await sleep(ms);
  if (fail) throw new Error(`${name} server error`);
  return `${name}: ok`;
}

const t0 = Date.now();
const results = await Promise.allSettled([
  withTimeout(panel("weather", 50), 150),
  withTimeout(panel("news", 400), 150),               // too slow
  withTimeout(panel("stocks", 30, true), 150),        // fails
]);
for (const r of results) {
  console.log(r.status === "fulfilled" ? r.value : `error: ${r.reason.message}`);
}
console.log(`total time about ${Math.round((Date.now() - t0) / 50) * 50} ms`);
```

**Check.** Weather arrives at 50 ms; stocks fails at 30 ms with its own message; news loses
the race at 150 ms and reports `timed out`. The total is about 150 ms: all three ran at the
same time and the slowest was cut short. The news operation itself keeps going in the
background until 400 ms, because a race does not cancel the loser; its late result is simply
ignored.
:::

:::warning Common mistakes
1. **Forgetting `await`.** `const user = getUser(3); console.log(user.name)` prints
   `undefined`, because `user` is a pending promise. If a value is a promise where you
   expected data, look for a missing `await`.
2. **`forEach` with an async callback.** `ids.forEach(async (id) => { await save(id); })`
   does not wait: `forEach` ignores the promises the callback returns, so the code after it
   runs before any save finishes, and errors go nowhere. Use `for (const id of ids) await
   save(id);` (one at a time) or `await Promise.all(ids.map(save))` (all at once).
3. **Accidentally sequential code.** `await` in a loop over independent operations waits for
   each in turn. Start them all, then `Promise.all`.
4. **Unhandled rejections.** A promise that rejects with no `catch` (and no `await` inside a
   `try`) reports an "Uncaught (in promise)" error and your user sees nothing. Every chain needs
   an end that handles errors.
5. **Mixing `then` and `await` in one function.** It works but is hard to read; pick one style
   per function, usually `await`.
6. **Expecting `setTimeout` to be precise, or `0` to mean "now".** A timer runs no sooner than
   asked and only when the main thread is free.
7. **Expecting `Promise.race` or a timeout to stop the slow work.** It only stops the waiting.
:::

:::quiz Quick check
- q: "What does this print?"
  code: |
    setTimeout(() => console.log("a"), 0);
    Promise.resolve().then(() => console.log("b"));
    console.log("c");
  lang: javascript
  options: ["`a b c`", "`c a b`", "`c b a`", "`b c a`"]
  answer: C
  solution: |
    1. The current job runs first: it schedules a task (a), schedules a microtask (b) and prints **c**.
    2. When the job ends, the microtask queue is emptied before the next task: **b**.
    3. Then the timer task runs: **a**. So **c b a**.
    4. A ignores that synchronous code runs first; B puts the timer before the promise, but microtasks always run before the next task.
- q: "`async function f() { return 5; }` What is `f()`?"
  options: ["`5`", "A promise that fulfils with `5`", "`undefined`", "A pending promise that never settles"]
  answer: B
  solution: |
    1. An `async` function always returns a promise.
    2. Returning `5` fulfils that promise with `5`, so **B**. To get the number itself you write `await f()` (inside an async function) or `f().then(...)`.
- q: "Three independent requests take 100 ms, 200 ms and 300 ms. About how long does `await Promise.all([r1(), r2(), r3()])` take, compared with three `await`s one after another?"
  options: ["300 ms versus 600 ms", "600 ms versus 600 ms", "100 ms versus 600 ms", "300 ms versus 300 ms"]
  answer: A
  solution: |
    1. With `Promise.all`, all three start at once, so the waiting overlaps; it finishes when the slowest does: about 300 ms.
    2. Sequential awaits start each request only after the previous finished: 100 + 200 + 300 = 600 ms.
    3. So **A**. C would be `Promise.race` (the first to settle) for the first figure.
- q: "Which statements about promises are true? Select all that apply."
  type: multi
  options: ["`then` returns a new promise", "A settled promise can later change from fulfilled to rejected", "Throwing inside a `then` callback rejects the promise that `then` returned", "`Promise.allSettled` rejects if any input rejects"]
  answer: [A, C]
  solution: |
    1. A: `then` always returns a new promise, which is what makes chaining work. True.
    2. B: once settled, a promise never changes. False.
    3. C: an exception in the callback rejects the returned promise, so it travels down the chain to the next `catch`. True.
    4. D: `allSettled` never rejects; it reports every outcome. False (that describes `Promise.all`).
:::

## Exercises

In these exercises you can use `await` at the top level of your code, and the tests do too.

:::exercise [easy] sleep
Write `sleep(ms)` that returns a promise which fulfils after `ms` milliseconds with the value
`ms`.

```javascript starter
function sleep(ms) {
  // your code here
}
```

```javascript tests
{
  const p = sleep(30);
  assert(p instanceof Promise, "sleep must return a promise");
  const t0 = Date.now();
  const v = await p;
  const t1 = Date.now();
  assert(v === 30, "sleep(30) should fulfil with 30, got " + v);
  assert(t1 - t0 >= 20, "sleep(30) should take about 30 ms");
  const t2 = Date.now();
  await Promise.all([sleep(50), sleep(50)]);
  assert(Date.now() - t2 < 95, "two sleeps of 50 ms together should take about 50 ms, not 100");
}
```

:::solution
```javascript
function sleep(ms) {
  return new Promise((resolve) => setTimeout(() => resolve(ms), ms));
}
```
The promise constructor gives us `resolve`; the timer calls it after `ms` milliseconds. The
callback must be `() => resolve(ms)`: writing `setTimeout(resolve(ms), ms)` would call
`resolve` immediately, the "called instead of passed" mistake from lesson 3. The last test
shows that two sleeps overlap: timers wait elsewhere, not on the main thread.
:::
:::

:::exercise [easy] promisify
Write `promisify(fn)`. `fn` takes some arguments followed by an error-first callback. The
result is a function that takes the same arguments (without the callback) and returns a promise
that fulfils with the callback's result or rejects with its error.

```javascript starter
function promisify(fn) {
  // your code here
}
```

```javascript tests
{
  const divideLater = (a, b, cb) =>
    setTimeout(() => (b === 0 ? cb(new Error("divide by zero")) : cb(null, a / b)), 10);
  const divide = promisify(divideLater);
  assert(await divide(10, 4) === 2.5, "10 / 4 should be 2.5");
  let message = "no error";
  try { await divide(1, 0); } catch (e) { message = e.message; }
  assert(message === "divide by zero", "the callback's error should reject the promise");
  const add3 = promisify((a, b, c, cb) => cb(null, a + b + c));
  assert(await add3(1, 2, 3) === 6, "works with any number of arguments");
}
```

:::hint
Return `(...args) => new Promise((resolve, reject) => { fn(...args, callback); })`, and write
the callback: `(err, result) => ...`.
:::

:::solution
```javascript
function promisify(fn) {
  return (...args) =>
    new Promise((resolve, reject) => {
      fn(...args, (err, result) => {
        if (err) reject(err);
        else resolve(result);
      });
    });
}
```
We collect the caller's arguments with a rest parameter, add our own callback at the end, and
translate the error-first convention into the promise's two outcomes. Node ships this exact
helper as `util.promisify`. A promise settles only once, so even a badly behaved `fn` that
calls back twice cannot deliver two results.
:::
:::

:::exercise [medium] withTimeout
Write `withTimeout(promise, ms)` returning a promise that settles like `promise` if `promise`
settles within `ms` milliseconds, and otherwise rejects with an `Error` whose message is
`"timed out after <ms> ms"`. Do not leave a timer running after the result is known.

```javascript starter
function withTimeout(promise, ms) {
  // your code here
}
```

```javascript tests
{
  const sleep = (t, v) => new Promise((r) => setTimeout(() => r(v), t));
  assert(await withTimeout(sleep(10, "fast"), 100) === "fast", "a fast promise keeps its value");
  let msg = "";
  try { await withTimeout(sleep(200, "slow"), 30); } catch (e) { msg = e.message; }
  assert(msg === "timed out after 30 ms", "a slow promise should time out, got: " + msg);
  msg = "";
  try { await withTimeout(Promise.reject(new Error("boom")), 50); } catch (e) { msg = e.message; }
  assert(msg === "boom", "an early rejection passes through unchanged");
  const t0 = Date.now();
  await withTimeout(sleep(5, 1), 10000);
  assert(Date.now() - t0 < 1000, "must not wait for the timeout when the promise is fast");
}
```

:::hint
Race the promise against one you create, which rejects from a `setTimeout`. Keep the timer id
in a variable outside the constructor, and clear it in `finally`.
:::

:::solution
```javascript
function withTimeout(promise, ms) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(`timed out after ${ms} ms`)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}
```
`Promise.race` settles with whichever settles first. `finally` runs whichever way the race
ends and clears the timer, so a fast promise does not leave a 10-second timer queued, which in
Node would even keep the program from exiting. The callback in the timeout promise is called
with `(resolve, reject)`; we only need `reject`, so the first parameter is named `_`, a
common convention for "unused".
:::
:::

:::exercise [medium] One at a time
Write `async function mapSeries(items, fn)` where `fn(item)` returns a promise. Call `fn` on
each item **one at a time**, starting the next only when the previous has fulfilled, and
return an array of the results in order. If any call rejects, `mapSeries` rejects with that
error and does not start the remaining calls.

```javascript starter
async function mapSeries(items, fn) {
  // your code here
}
```

```javascript tests
{
  const sleep = (t) => new Promise((r) => setTimeout(r, t));
  let running = 0, maxRunning = 0;
  const work = async (x) => {
    running++; maxRunning = Math.max(maxRunning, running);
    await sleep(10);
    running--;
    return x * x;
  };
  const out = await mapSeries([1, 2, 3, 4], work);
  assert(JSON.stringify(out) === "[1,4,9,16]", "results in order, got " + JSON.stringify(out));
  assert(maxRunning === 1, "only one call may run at a time, but " + maxRunning + " ran together");
  const started = [];
  const failing = async (x) => { started.push(x); await sleep(5); if (x === 2) throw new Error("bad 2"); return x; };
  let msg = "";
  try { await mapSeries([1, 2, 3], failing); } catch (e) { msg = e.message; }
  assert(msg === "bad 2", "the error should propagate");
  assert(JSON.stringify(started) === "[1,2]", "item 3 must not start after item 2 failed");
  assert(JSON.stringify(await mapSeries([], work)) === "[]", "an empty list gives []");
}
```

:::solution
```javascript
async function mapSeries(items, fn) {
  const results = [];
  for (const item of items) {
    results.push(await fn(item));
  }
  return results;
}
```
A `for...of` loop with `await` inside is exactly "one at a time": each iteration waits before
the next begins. If `fn` rejects, `await` throws, the loop stops, and the `async` function's
promise rejects with that error, all without any explicit error code. This is the right tool
when order matters or a server limits you to one request at a time; `items.map(fn)` with
`Promise.all` would start them all at once, and `items.forEach` would not wait at all.
:::
:::

:::exercise [hard] Retry with backoff
Write `async function retry(fn, { attempts = 3, delay = 100 } = {})`. It calls `fn()` (which
returns a promise) and returns its value if it fulfils. If it rejects, wait and try again, up to
`attempts` calls in total. The waits double each time: `delay`, then `2 * delay`, then
`4 * delay`, and so on (**exponential backoff**). If every attempt fails, reject with the
**last** error.

```javascript starter
async function retry(fn, { attempts = 3, delay = 100 } = {}) {
  // your code here
}
```

```javascript tests
{
  let calls = 0;
  const flaky = async () => { calls++; if (calls < 3) throw new Error("fail " + calls); return "ok on " + calls; };
  const t0 = Date.now();
  const v = await retry(flaky, { attempts: 5, delay: 20 });
  const took = Date.now() - t0;
  assert(v === "ok on 3", "should succeed on the third call, got " + v);
  assert(took >= 55 && took < 400, "should wait 20 then 40 ms (about 60 ms), took " + took);

  calls = 0;
  const broken = async () => { calls++; throw new Error("still broken " + calls); };
  let msg = "";
  try { await retry(broken, { attempts: 3, delay: 5 }); } catch (e) { msg = e.message; }
  assert(calls === 3, "should try exactly 3 times, tried " + calls);
  assert(msg === "still broken 3", "should reject with the last error, got: " + msg);

  calls = 0;
  const t1 = Date.now();
  assert(await retry(async () => { calls++; return 42; }) === 42 && calls === 1, "a first success returns at once");
  assert(Date.now() - t1 < 50, "no waiting after a success");
}
```

:::hint
A `for` loop over attempt numbers with `try { return await fn(); } catch (err) { ... }` inside.
`return await` inside `try` matters: without `await`, a rejection would escape the `try`.
Remember the error, and sleep only if another attempt follows.
:::

:::solution
```javascript
async function retry(fn, { attempts = 3, delay = 100 } = {}) {
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  let lastError;
  for (let i = 0; i < attempts; i++) {
    try {
      return await fn();
    } catch (err) {
      lastError = err;
      if (i < attempts - 1) await sleep(delay * 2 ** i);   // 1x, 2x, 4x, ...
    }
  }
  throw lastError;
}
```
The parameter list destructures an options object with defaults, and `= {}` lets callers omit
it entirely. `return await fn()` is the subtle part: `return fn()` would hand back the promise
without waiting, so a rejection would happen *after* we had left the `try` and the retry would
never happen. No sleep follows the last failure, because nothing comes after it. Exponential
backoff is standard practice for talking to busy servers: if a server is overloaded, clients
that retry quickly make it worse, and spreading retries out gives it room to recover. Real
systems also add random **jitter** to the delays so that many clients do not retry in lockstep.
:::
:::

:::exercise [hard] A concurrency limit
`Promise.all(items.map(fn))` starts everything at once, which can overwhelm a server with a
thousand requests. Write `async function mapLimit(items, limit, fn)` that calls `fn(item)` on
every item with **at most `limit` calls running at any moment**, starting a new call as soon as
one finishes, and returns the results **in the original order**. If any call rejects,
`mapLimit` rejects with that error (it need not stop calls already running).

```javascript starter
async function mapLimit(items, limit, fn) {
  // your code here
}
```

```javascript tests
{
  const sleep = (t) => new Promise((r) => setTimeout(r, t));
  let running = 0, maxRunning = 0;
  const work = async (ms) => {
    running++; maxRunning = Math.max(maxRunning, running);
    await sleep(ms);
    running--;
    return ms;
  };
  const items = [50, 10, 10, 10, 30, 10, 20, 10];
  const t0 = Date.now();
  const out = await mapLimit(items, 3, work);
  const took = Date.now() - t0;
  assert(JSON.stringify(out) === JSON.stringify(items), "results must be in the original order, got " + JSON.stringify(out));
  assert(maxRunning === 3, "at most 3 at a time (and the limit should be used), max was " + maxRunning);
  assert(took < 120, "should take about 60 ms with 3 workers, took " + took);
  running = 0; maxRunning = 0;
  await mapLimit([5, 5], 10, work);
  assert(maxRunning === 2, "a limit above the number of items is fine");
  let msg = "";
  try { await mapLimit([1, 2, 3], 2, async (x) => { await sleep(5); if (x === 2) throw new Error("no 2"); return x; }); }
  catch (e) { msg = e.message; }
  assert(msg === "no 2", "errors should reject the result");
  assert(JSON.stringify(await mapLimit([], 2, work)) === "[]", "an empty list gives []");
}
```

:::hint
Start `limit` **workers**: async functions that each loop, taking the next unclaimed index from
a shared counter (`let next = 0;` then `const i = next++;`), awaiting `fn(items[i])` and storing
the value at `results[i]`, until no items are left. Then `await Promise.all(workers)`. Because
JavaScript runs one job at a time, `next++` can never be claimed twice.
:::

:::solution
```javascript
async function mapLimit(items, limit, fn) {
  const results = new Array(items.length);
  let next = 0;                                   // index of the next unclaimed item

  async function worker() {
    while (next < items.length) {
      const i = next++;                           // claim an item
      results[i] = await fn(items[i]);            // store by index: keeps the order
    }
  }

  const workers = Array.from({ length: Math.min(limit, items.length) }, () => worker());
  await Promise.all(workers);
  return results;
}
```
Each worker is a loop that claims the next index, waits for its call, and repeats; with
`limit` workers, at most `limit` calls are ever in flight, and a worker that finishes early
immediately takes more work, so short tasks do not wait behind long ones. Storing each result
at its own index keeps the original order even though calls finish out of order. Claiming
with `next++` is safe without locks because the check and the increment happen in one job,
with no `await` between them: the single-threaded event loop is a feature here. If any `fn`
rejects, that worker's promise rejects, so `Promise.all` rejects with the error. Libraries
such as p-limit offer this pattern ready-made; it is also how you would politely download a
thousand files.
:::
:::

:::summary
- JavaScript runs your code on **one thread** and must never block. Slow operations happen
  elsewhere; their results come back as jobs in queues, run by the **event loop**.
- After each job, **all microtasks** (promise callbacks) run, then **one task** (timers,
  events). So `Promise.then` callbacks run before `setTimeout(..., 0)` callbacks.
- A **promise** is pending, then fulfilled or rejected, once. `then` returns a new promise, so
  steps chain flat and one `catch` handles errors from any step. `new Promise((resolve, reject)
  => ...)` wraps callback APIs.
- **`async`** functions return promises; **`await`** pauses only the function, not the thread,
  and turns rejections into exceptions for `try`/`catch`.
- Start independent operations together and wait with **`Promise.all`**; use **`allSettled`**
  for best effort, **`race`** for timeouts, **`any`** for the first success. None cancels the
  losers.
- Watch for missing `await`, `forEach` with async callbacks, accidental sequential loops and
  unhandled rejections. Retries with exponential backoff and concurrency limits are standard
  tools for working with servers.
:::
