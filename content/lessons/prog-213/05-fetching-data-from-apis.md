---
title: "Fetching data from APIs"
minutes: 85
objectives:
  - "Describe an HTTP request and response: method, URL, headers, body and status code"
  - "Build URLs with query strings safely using `URL` and `URLSearchParams`"
  - "Use `fetch` to read and send JSON, checking `response.ok` and handling every kind of failure"
  - "Cancel requests with `AbortController` and avoid stale responses in search-as-you-type"
  - "Explain CORS, API keys, rate limits and caching, and write a client that respects them"
---

Here is a tiny weather client. The user misspelt the city, the server answered with an error,
and yet the program runs without a single complaint. Run it and look at what it shows.

```javascript run
// A pretend server, so this box works without the internet (explained below).
const reply = (data, status) =>
  new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
const fakeFetch = async (url) =>
  url.endsWith("city=Paris") ? reply({ temperature: 14 }, 200) : reply({ error: "unknown city" }, 404);

const response = await fakeFetch("https://api.example.com/v1/weather?city=Pariss");
const data = await response.json();
console.log(`It is ${data.temperature} °C`);
```

"It is undefined °C" is the kind of bug that reaches real users, because nothing crashed. The
request *did* succeed in one sense: a server was found and it answered. It just answered "404:
I don't know that city", and the code never asked. Every web app that shows live data (weather,
news, prices, maps) talks to servers like this, through an **API**. This lesson teaches you to
do it properly: to build the request, to read the answer, to notice when the answer is bad
news, and to behave well when the network is slow, the user is impatient or the server is busy.

:::note How the examples on this page reach a "server"
The boxes on this page cannot use the internet, so each one defines a small **fake server**: an
`async` function with the same shape as the real `fetch`, which builds a genuine `Response`
object (the same class the browser's `fetch` returns). Everything you learn about reading the
response is therefore exactly what happens with a real server. In your own files you simply
call `fetch(url)`. The exercises take the fetch function as a parameter for the same reason,
which is also a good habit: code that receives its dependencies is easy to test.
:::

## Requests and responses

The web runs on **HTTP** (HyperText Transfer Protocol), which you met in found-100. A client
(your page) sends a **request**; a server sends back a **response**. Both are text messages
with the same three-part shape: a first line, some **headers** (name–value pairs of metadata),
and an optional **body** (the content).

```text
GET /v1/forecast?city=Paris&days=3 HTTP/1.1        ← method, path with query, version
Host: api.example.com                               ← headers
Accept: application/json

HTTP/1.1 200 OK                                     ← status code and reason
Content-Type: application/json                      ← headers
Cache-Control: max-age=600

{"city":"Paris","temperature":14.2,"daily":[...]}   ← body
```

An **API** (application programming interface) is a set of operations a program can ask
another program to perform. A **web API** is one offered over HTTP: each operation lives at a
URL called an **endpoint**, such as `/v1/forecast`, and usually answers in **JSON**. The
**method** says what kind of operation you want:

| Method | Meaning | Has a body? | Safe to repeat? |
|---|---|---|---|
| `GET` | read something | no | yes |
| `POST` | create something, or run an action | yes | no |
| `PUT` | replace something completely | yes | yes |
| `PATCH` | change part of something | yes | not necessarily |
| `DELETE` | remove something | usually no | yes |

"Safe to repeat" is called **idempotent**: doing it twice has the same effect as doing it
once. That matters when a request times out and you wonder whether to retry it: retrying a
`GET` is harmless, but retrying a `POST` that places an order may order twice.

The response's **status code** is a three-digit number whose first digit gives the class:

| Class | Meaning | Codes you will meet |
|---|---|---|
| 2xx | success | `200 OK`, `201 Created`, `204 No Content` (success, empty body) |
| 3xx | look elsewhere | `301 Moved Permanently`, `304 Not Modified` (use your cached copy) |
| 4xx | **your** request was wrong | `400 Bad Request`, `401 Unauthorized` (not signed in), `403 Forbidden`, `404 Not Found`, `429 Too Many Requests` |
| 5xx | the **server** failed | `500 Internal Server Error`, `502 Bad Gateway`, `503 Service Unavailable` |

The distinction between 4xx and 5xx guides your error handling: a 4xx will fail again if you
send the same request, so tell the user what to fix; a 5xx or a 429 might succeed later, so a
retry with backoff (lesson 4) can make sense.

## URLs and query strings

A URL has parts, and the one you will build most often is the **query string**: the part
after `?`, made of `key=value` pairs joined by `&`. It carries the parameters of a `GET`
request. Characters with special meaning (`&`, `=`, `?`, `#`, spaces, accented letters) must be
**percent-encoded**: written as `%` and two hexadecimal digits per byte. Gluing strings
together by hand gets this wrong sooner or later; a user searching for "Fish & Chips" would
send the parameter `q=Fish ` and a stray parameter ` Chips`. JavaScript has two classes that
do it right:

```javascript run
const url = new URL("https://api.example.com/v1/forecast");
url.searchParams.set("city", "São Paulo");
url.searchParams.set("days", 3);                 // numbers become strings
url.searchParams.set("q", "Fish & Chips");
console.log(url.toString());

// reading a URL apart
const u = new URL("https://api.example.com:8080/v1/search?q=rain&page=2#top");
console.log(u.protocol, u.hostname, u.port, u.pathname, u.hash);
console.log(u.searchParams.get("q"), Number(u.searchParams.get("page")), u.searchParams.get("missing"));

// URLSearchParams on its own, built from an object
const params = new URLSearchParams({ lat: 48.85, lon: 2.35, units: "metric" });
console.log(params.toString());
```

The **`URL`** class parses and builds whole URLs; its `searchParams` property is a
**`URLSearchParams`** object with `get`, `set`, `append`, `has` and `delete`. Note that `get`
returns `null` for a missing key and always returns strings, so convert numbers yourself. In a
query string a space may be written as `+` or `%20`; both decode to a space. To encode a
single value for some other part of a URL, use `encodeURIComponent("Fish & Chips")`.

## fetch and the Response object

**`fetch(url, options)`** sends a request and returns a promise. The promise fulfils with a
**`Response`** object as soon as the status line and headers have arrived, *before* the body
has been downloaded. Reading the body is a second asynchronous step, because a body can be
megabytes long. So the basic pattern has two `await`s:

```javascript
const response = await fetch(url);       // 1. wait for the status and headers
const data = await response.json();      // 2. wait for the body, then parse it as JSON
```

The `Response` gives you:

| Property or method | What it gives |
|---|---|
| `response.status` | the status code, such as `200` or `404` |
| `response.ok` | `true` exactly when the status is from 200 to 299 |
| `response.headers.get(name)` | a header's value, such as `"application/json"` (names are case-insensitive) |
| `await response.json()` | the body parsed as JSON (rejects with a `SyntaxError` if it is not JSON) |
| `await response.text()` | the body as a string |

Now the most important fact in this lesson, the cause of the opening bug: **`fetch` rejects only
when no response arrives at all**, for example when the network is down, the server's name
does not exist, or the browser blocks the request. A 404 or a 500 is a response, so the promise
*fulfils*, and it is your job to check `response.ok`. Almost every project therefore writes a
small helper once and uses it everywhere:

```javascript run
// fake server: knows three cities, fails on "crash", and is slow
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const reply = (data, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
const temps = { paris: 14.2, oslo: -3.5, cairo: 31 };
async function fakeFetch(url) {
  await sleep(20);
  const city = new URL(url).searchParams.get("city");
  if (city === "crash") return reply({ error: "database unavailable" }, 500);
  if (!(city in temps)) return reply({ error: `unknown city: ${city}` }, 404);
  return reply({ city, temperature: temps[city] });
}

class HttpError extends Error {
  constructor(response, body) {
    super(`HTTP ${response.status}: ${body?.error ?? "request failed"}`);
    this.name = "HttpError";
    this.status = response.status;
  }
}

async function getJSON(url, fetchFn = fetch) {
  const response = await fetchFn(url);
  const body = await response.json().catch(() => null);  // error pages may not be JSON
  if (!response.ok) throw new HttpError(response, body);
  return body;
}

for (const city of ["paris", "pariss", "crash"]) {
  try {
    const data = await getJSON(`https://api.example.com/v1/weather?city=${city}`, fakeFetch);
    console.log(`${data.city}: ${data.temperature} °C`);
  } catch (err) {
    const advice = err.status >= 500 ? "try again later" : "check the city name";
    console.log(`${err.name} (${err.message}); ${advice}`);
  }
}
```

The helper reads the body even for errors, because many APIs explain what went wrong in a
JSON error body, and the custom `HttpError` class (lesson 1's `extends Error`) carries the
status so that the caller can choose what to tell the user. The `?.` and `??` operators
(lesson 1) cope with a body that is `null`.

:::example From raw forecast JSON to dashboard rows
**Problem.** Many weather APIs (Open-Meteo is a popular free one that needs no key) return
hourly data as **parallel arrays**: one array of times and one array per measurement, matched
by index. A dashboard wants a list of rows, one per hour, for the next 4 hours after the
current time, formatted like `14:00  15.1 °C  rain 20%`.

```text
{ "hourly_units": { "temperature_2m": "°C", "precipitation_probability": "%" },
  "hourly": { "time": ["2026-12-15T12:00", "2026-12-15T13:00", ...],
              "temperature_2m": [13.8, 14.6, ...],
              "precipitation_probability": [10, 15, ...] } }
```

**Plan.** Find the index of the first time at or after "now"; take 4 indices from there;
build one object per index by reading the same position in each array; format at the end.

**Solution.**

1. Times in ISO 8601 format (`YYYY-MM-DDTHH:MM`) sort as text in the same order as in time,
   so `findIndex((t) => t >= now)` finds the first hour that is not over.
2. `Array.from({ length }, (_, k) => ...)` builds the rows from indices.
3. Keep the data (numbers) separate from the presentation (strings): the rows are data, and a
   render function formats them.

```javascript run
const data = {
  hourly_units: { temperature_2m: "°C", precipitation_probability: "%" },
  hourly: {
    time: ["2026-12-15T12:00", "2026-12-15T13:00", "2026-12-15T14:00", "2026-12-15T15:00",
           "2026-12-15T16:00", "2026-12-15T17:00", "2026-12-15T18:00"],
    temperature_2m: [13.8, 14.6, 15.1, 14.9, 13.2, 11.7, 10.4],
    precipitation_probability: [10, 15, 20, 45, 70, 65, 30],
  },
};

function nextHours(data, now, n) {
  const h = data.hourly;
  const start = h.time.findIndex((t) => t >= now);
  if (start === -1) return [];
  const count = Math.min(n, h.time.length - start);
  return Array.from({ length: count }, (_, k) => {
    const i = start + k;
    return { time: h.time[i], temperature: h.temperature_2m[i], rain: h.precipitation_probability[i] };
  });
}

const rows = nextHours(data, "2026-12-15T13:20", 4);
const unit = data.hourly_units.temperature_2m;
for (const r of rows) {
  console.log(`${r.time.slice(11)}  ${r.temperature.toFixed(1)} ${unit}  rain ${r.rain}%`);
}
```

**Check.** At 13:20 the 13:00 hour has begun, so the first row is 14:00 (the first time that is
`>=` "13:20"), followed by 15:00, 16:00 and 17:00: four rows. `slice(11)` cuts
`"2026-12-15T14:00"` down to `"14:00"`. If "now" is after the last time, `findIndex` gives
`-1` and we return an empty list rather than rows from the wrong place; and near the end of the
data `Math.min` stops us running off the arrays.
:::

## Sending data

To send data, pass an **options** object as the second argument of `fetch`. For a JSON API you
set three things: the method, a `Content-Type` header telling the server how the body is
encoded, and the body itself, which must be a **string**, so you call `JSON.stringify`:

```javascript
const response = await fetch("/api/favourites", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ city: "Oslo" }),
});
```

This fake server checks exactly what a strict real server checks:

```javascript run
async function fakeFetch(url, options = {}) {
  const method = options.method ?? "GET";
  // with no Content-Type header, fetch labels a body as plain text
  const type = new Headers(options.headers).get("content-type") ?? "text/plain;charset=UTF-8";
  if (method !== "POST") return new Response(null, { status: 405 });        // Method Not Allowed
  if (type !== "application/json")
    return Response.json({ error: `expected JSON, got ${type}` }, { status: 415 });
  const body = JSON.parse(options.body);
  return Response.json({ id: 101, ...body }, { status: 201 });               // 201 Created
}

// 1. Right
let r = await fakeFetch("/api/favourites", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ city: "Oslo" }),
});
console.log(r.status, await r.json());

// 2. Forgot the header and passed the object itself
r = await fakeFetch("/api/favourites", { method: "POST", body: { city: "Oslo" } });
console.log(r.status, await r.json());

// 3. What a forgotten JSON.stringify actually sends
console.log("the body would be:", String({ city: "Oslo" }));
```

`Response.json(data, init)` is a shortcut that builds a JSON response with the right header.
Case 3 shows why `JSON.stringify` matters: an object used where a string is expected becomes
`"[object Object]"`, which is what the server would have received. A **`Headers`** object, like
`URLSearchParams`, handles the fiddly details for you; here it makes header names
case-insensitive, as HTTP requires.

Two more options you will meet: `credentials: "include"` sends cookies on requests to other
sites (by default `fetch` sends them only to your own site), and `signal`, which the next
section is about.

## Waiting well: loading states, cancellation and races

A network request takes anything from 20 milliseconds to never. A good page is honest about
this. Model every request as one of four states, store it in your state object (lesson 3), and
render each one:

```text
 idle ──search──► loading ──ok──► success (show data)
                     │
                     └──fail──► error (show message and a "Try again" button)
```

Showing "Loading…" stops people clicking twice; showing a clear error with a retry button
beats a page that silently stays empty.

Sometimes you no longer want an answer. The user typed a new search, or closed the panel.
An **`AbortController`** lets you cancel a request. You create one, pass its `signal` to
`fetch`, and call `controller.abort()` when you change your mind; the `fetch` promise then
rejects with an error whose `name` is `"AbortError"`. For a time limit there is a shortcut,
`fetch(url, { signal: AbortSignal.timeout(5000) })`, which aborts after 5 seconds with a
`"TimeoutError"`. Unlike lesson 4's `Promise.race` timeout, aborting really stops the
download.

Cancellation also fixes one of the most common bugs in live search, the **race condition**
between responses. Responses do not necessarily arrive in the order you sent the requests.

:::example Search as you type, without stale results
**Problem.** A search box asks the server for suggestions after each pause in typing. The
user types `par`, the page asks for `"par"`; then they type `paris`, the page asks for
`"paris"`. The server happens to answer `"paris"` in 30 ms and `"par"` (a bigger search) in
120 ms. Show that a naive page ends up displaying the *old* results, then fix it.

**Plan.** Simulate the server with a fake fetch whose delay depends on the query and which
honours an abort signal, as real `fetch` does. Run the naive version, then a version that
aborts the previous request each time a new one starts.

**Solution.**

1. Naive: both responses arrive and each one overwrites the display; the slow, stale one
   arrives last and wins.
2. Fixed: keep the current `AbortController` in a variable. Before each new request, abort the
   previous one. An aborted request rejects with `AbortError`, which we ignore quietly, since
   it is not a failure the user needs to hear about.

```javascript run
const delays = { par: 120, paris: 30 };
function fakeFetch(url, { signal } = {}) {
  return new Promise((resolve, reject) => {
    const q = new URL(url).searchParams.get("q");
    const timer = setTimeout(() => resolve(Response.json([`${q} results`])), delays[q]);
    signal?.addEventListener("abort", () => {
      clearTimeout(timer);
      reject(new DOMException("The request was aborted", "AbortError"));
    });
  });
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const searchUrl = (q) => `https://api.example.com/search?q=${encodeURIComponent(q)}`;

// 1. Naive: every response updates the display
let shown = null;
async function naiveSearch(q) {
  const res = await fakeFetch(searchUrl(q));
  shown = await res.json();
}
naiveSearch("par"); await sleep(10); naiveSearch("paris");
await sleep(200);
console.log("naive display:", shown, " (the user typed 'paris'!)");

// 2. Fixed: abort the previous request
let controller = null;
async function search(q) {
  controller?.abort();                         // cancel the old request, if any
  controller = new AbortController();
  try {
    const res = await fakeFetch(searchUrl(q), { signal: controller.signal });
    shown = await res.json();
  } catch (err) {
    if (err.name === "AbortError") console.log(`(request for "${q}" cancelled)`);
    else throw err;
  }
}
shown = null;
search("par"); await sleep(10); search("paris");
await sleep(200);
console.log("fixed display:", shown);
```

**Check.** The naive version shows `par results` although the box says `paris`; the fixed
version cancels the `par` request and shows `paris results`. In a real page, combine this
with lesson 3's debounce: debouncing reduces *how many* requests you send, and aborting makes
sure only the *latest* one can update the page. Neither alone is enough, because even
debounced requests can overlap when the server is slow.
:::

## Being a good client of someone else's server

The server belongs to somebody else, who sets rules. Four of them affect almost every app.

**CORS.** By default a page may only read responses from its own **origin** (the
combination of protocol, host name and port, such as `https` + `myapp.example` + `443`). This
**same-origin policy** stops a malicious page you visit from quietly reading your email from
another tab's site with your cookies. A server that *wants* other sites to read its API says
so with the header `Access-Control-Allow-Origin`; that mechanism is called **CORS**
(Cross-Origin Resource Sharing). For requests that could change things (for example a `POST`
with a JSON body) the browser first sends a **preflight** `OPTIONS` request to ask permission.
The key facts: CORS is enforced by the *browser*, decided by the *server*, and cannot be fixed
from your page's JavaScript. If the console says a request was "blocked by CORS policy", the
API was not designed to be called from browsers; use one that is, or call it from your own
server. Public APIs meant for web apps (Open-Meteo, for example) allow every origin.

**API keys.** Many APIs require a key, a secret string that identifies you and counts your
usage. Anything in your front-end code (HTML, CSS, JavaScript) is sent to every visitor and
can be read in the browser's developer tools, so **a secret key must never be in front-end
code**. Use APIs that need no key, keys that the provider explicitly says are safe to expose
(usually restricted to your site's origin), or a small server of your own, a **proxy**, which
holds the key and forwards requests.

**Rate limits.** Servers limit how often each client may call them. Exceed the limit and you
get `429 Too Many Requests`, often with a `Retry-After` header saying how many seconds to wait.
Debounce input, cache results and back off on 429 instead of hammering the server.

**Caching.** Weather for Oslo does not change every second. Keeping recent answers in memory
for a while (their **time to live**, or TTL) makes your page faster and kinder to the server.
Browsers also cache HTTP responses themselves according to headers such as `Cache-Control:
max-age=600` (reuse for 600 seconds), and can revalidate with an `ETag`: the server answers
`304 Not Modified` if your copy is still current. In code, a cache is a `Map` from URL to the
response and the time it was stored:

```javascript run
let calls = 0;
const fakeGetJSON = async (url) => { calls++; return { url, fetchedAt: calls }; };

function cached(getJSON, ttlMs, now = Date.now) {
  const store = new Map();                       // url -> { time, value }
  return async (url) => {
    const hit = store.get(url);
    if (hit && now() - hit.time < ttlMs) return hit.value;
    const value = await getJSON(url);
    store.set(url, { time: now(), value });
    return value;
  };
}

let clock = 0;                                   // a fake clock, so the demo is instant
const getWeather = cached(fakeGetJSON, 600_000, () => clock);
await getWeather("/weather?city=oslo");
await getWeather("/weather?city=oslo");          // from the cache
clock = 300_000;  await getWeather("/weather?city=oslo");   // 5 minutes: still fresh
clock = 700_000;  await getWeather("/weather?city=oslo");   // 11 minutes: stale, refetch
console.log("server calls:", calls);
```

The `now` parameter makes time something the test controls, the same trick as passing in
`fetchFn`. One of the exercises asks you to improve this cache so that two calls made at the
same moment share one request.

:::warning Common mistakes
1. **Not checking `response.ok`.** `fetch` fulfils for 404 and 500. Without the check you
   treat an error page as data, as in the opening program. Write a `getJSON` helper once.
2. **Forgetting the second `await`.** `const data = response.json()` gives a promise, not
   data; `data.temperature` is then `undefined`.
3. **Reading the body twice.** A body is a stream that can be read only once; calling
   `response.json()` after `response.text()` rejects with a `TypeError`. Read it once, keep the
   result.
4. **Sending an object as the body**, or forgetting `Content-Type: application/json`. The
   server receives `"[object Object]"` or rejects the request with 400 or 415.
5. **Building query strings by concatenation** without encoding. Use `URLSearchParams`.
6. **Putting secret API keys in front-end code.** Everyone can read them.
7. **Trying to "fix" CORS in the browser.** Only the server can allow cross-origin reads.
8. **Letting stale responses win.** In live search, abort the previous request or ignore any
   response that is not the latest.
9. **No loading or error state.** Model idle, loading, success and error explicitly, and show
   each one.
:::

:::quiz Quick check
- q: "A request to an API returns status 404. What does `await fetch(url)` do?"
  options: ["It throws a `TypeError`", "It fulfils with a `Response` whose `ok` is `false`", "It fulfils with `null`", "It waits until the server returns 200"]
  answer: B
  solution: |
    1. `fetch` rejects only when no response arrives (network failure, blocked request, abort).
    2. A 404 is a complete response from the server, so the promise fulfils with a `Response`.
    3. `response.ok` is `true` only for statuses 200 to 299, so here it is `false`. Answer **B**.
    4. A describes a network failure, not a 404; C and D are not how `fetch` behaves.
- q: "Which statements about HTTP status codes are true? Select all that apply."
  type: multi
  options: ["`429` means the client is sending too many requests", "`500` means the request had a typo in its URL", "Codes from 200 to 299 mean success", "`401` means the client is not authenticated (not signed in)"]
  answer: [A, C, D]
  solution: |
    1. A: 429 Too Many Requests is a rate limit. True.
    2. B: 5xx codes mean the server failed; a wrong URL usually gives 404, a 4xx. False.
    3. C: the 2xx class is success, and `response.ok` checks exactly this range. True.
    4. D: 401 Unauthorized means authentication is missing or failed. True.
- q: "Why does reading JSON from a fetch take two `await`s?"
  options: ["`fetch` is slow, so it is awaited twice to be sure", "The first waits for the status and headers; the second waits for the body to download and be parsed", "The first sends the request; the second sends the headers", "Because `response.json()` is synchronous but `fetch` is not"]
  answer: B
  solution: |
    1. `fetch` fulfils as soon as the status line and headers arrive, so you can check `ok` before downloading a large body.
    2. `response.json()` returns a promise that fulfils when the body has fully arrived and been parsed. So **B**.
    3. Awaiting the same thing twice does nothing extra (A); C invents a step; D is false: `json()` is asynchronous.
- q: "A page's request to a third-party API fails with 'blocked by CORS policy'. What is the right fix?"
  options: ["Add an `Access-Control-Allow-Origin` header to the request in `fetch`", "Wrap the call in `try`/`catch`", "Use an API that allows browser access, or call it from your own server", "Use `XMLHttpRequest` instead of `fetch`"]
  answer: C
  solution: |
    1. CORS permission is granted by the **server**, through headers on its **response**; the browser enforces it.
    2. A request header (A) cannot grant permission, and catching the error (B) does not let you read the response.
    3. Every browser API, including the older `XMLHttpRequest` (D), is subject to the same policy.
    4. So you need a server that allows your origin, or a server of your own that calls the API (servers are not bound by CORS): **C**.
:::

## Exercises

As in lesson 4, you can use `await` at the top level, and the tests do too. Each function
receives the fetch function as a parameter, so the tests can give it a fake server.

:::exercise [easy] Build a URL
Write `buildUrl(base, params)` that returns `base` with every entry of the object `params`
added to its query string, correctly encoded. Skip entries whose value is `null` or
`undefined`. Keep any query parameters `base` already has.

```javascript starter
function buildUrl(base, params) {
  // your code here
}
```

```javascript tests
{
  const B = "https://api.example.com/v1/forecast";
  assert(buildUrl(B, { city: "Oslo", days: 3 }) === B + "?city=Oslo&days=3",
         "simple parameters, got " + buildUrl(B, { city: "Oslo", days: 3 }));
  assert(buildUrl(B, { q: "Fish & Chips" }) === B + "?q=Fish+%26+Chips",
         "special characters must be encoded, got " + buildUrl(B, { q: "Fish & Chips" }));
  assert(buildUrl(B, { city: "Paris", units: undefined, lang: null }) === B + "?city=Paris",
         "null and undefined values are skipped");
  assert(buildUrl(B + "?key=abc", { city: "Rome" }) === B + "?key=abc&city=Rome",
         "existing parameters are kept");
  assert(buildUrl(B, {}) === B, "no parameters, no question mark");
}
```

:::solution
```javascript
function buildUrl(base, params) {
  const url = new URL(base);
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined) url.searchParams.set(key, value);
  }
  return url.toString();
}
```
`new URL(base)` parses the base, including any query it already has; `searchParams.set` adds
each pair and does all the encoding (`&` becomes `%26`, a space becomes `+`). We test for
`null` and `undefined` explicitly instead of using truthiness, because `0`, `false` and `""`
are legitimate parameter values (`days: 0` must not vanish). `URL` leaves out the `?` when
there are no parameters, which the last test checks.
:::
:::

:::exercise [easy] getJSON
Write `async function getJSON(fetchFn, url)` that fetches `url` with `fetchFn`. If the
response is OK, return the parsed JSON body. Otherwise throw an `Error` whose message is
`"HTTP "` followed by the status code, such as `"HTTP 404"`.

```javascript starter
async function getJSON(fetchFn, url) {
  // your code here
}
```

```javascript tests
{
  const server = async (url) => {
    if (url === "/ok") return Response.json({ temperature: 14 });
    if (url === "/missing") return Response.json({ error: "nope" }, { status: 404 });
    return new Response("<h1>Server error</h1>", { status: 500 });
  };
  const data = await getJSON(server, "/ok");
  assert(data && data.temperature === 14, "should return the parsed body, got " + JSON.stringify(data));
  for (const [url, status] of [["/missing", 404], ["/broken", 500]]) {
    let msg = "no error thrown";
    try { await getJSON(server, url); } catch (e) { msg = e.message; }
    assert(msg === "HTTP " + status, `${url} should throw "HTTP ${status}", got: ${msg}`);
  }
}
```

:::solution
```javascript
async function getJSON(fetchFn, url) {
  const response = await fetchFn(url);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
```
We await the response, check `ok` *before* touching the body, and only then parse it. Checking
first matters for the 500 case: its body is HTML, so calling `json()` on it would reject with a
confusing `SyntaxError` instead of our clear message. `return response.json()` returns a
promise from an `async` function, which is fine: the caller's `await` waits for it. (Inside a
`try` block you would write `return await`, as lesson 4's retry exercise explained.)
:::
:::

:::exercise [medium] Next hours
Write `nextHours(data, now, n)` as in the worked example: `data.hourly` has parallel arrays
`time`, `temperature_2m` and `precipitation_probability`. Return an array of at most `n` objects
`{ time, temperature, rain }` starting at the first time that is greater than or equal to the
string `now`. Return `[]` if there is no such time. Then write `warmest(rows)` that returns the
row with the highest temperature (the earliest one if there is a tie), or `null` for an empty
array.

```javascript starter
function nextHours(data, now, n) {
  // your code here
}

function warmest(rows) {
  // your code here
}
```

```javascript tests
{
  const data = { hourly: {
    time: ["2026-12-15T22:00", "2026-12-15T23:00", "2026-12-16T00:00", "2026-12-16T01:00"],
    temperature_2m: [5.5, 6.25, 6.25, 4],
    precipitation_probability: [0, 10, 80, 90],
  } };
  const rows = nextHours(data, "2026-12-15T22:30", 2);
  assert(JSON.stringify(rows) === JSON.stringify([
    { time: "2026-12-15T23:00", temperature: 6.25, rain: 10 },
    { time: "2026-12-16T00:00", temperature: 6.25, rain: 80 },
  ]), "two rows from 23:00, got " + JSON.stringify(rows));
  assert(nextHours(data, "2026-12-15T22:00", 10).length === 4, "an exact match counts, and n may exceed the data");
  assert(JSON.stringify(nextHours(data, "2026-12-17T00:00", 3)) === "[]", "nothing after the end gives []");
  assert(nextHours(data, "2026-12-01T00:00", 1)[0].time === "2026-12-15T22:00", "before the start gives the first hour");
  assert(warmest(rows).time === "2026-12-15T23:00", "on a tie, the earliest row wins");
  assert(warmest(nextHours(data, "2026-12-16T00:30", 5)).temperature === 4, "one row is its own warmest");
  assert(warmest([]) === null, "no rows gives null");
}
```

:::hint
`findIndex` finds the start. For `warmest`, `reduce` with the first row as the starting value
works; replace the best only when a row is strictly warmer, which keeps the earliest on ties.
:::

:::solution
```javascript
function nextHours(data, now, n) {
  const h = data.hourly;
  const start = h.time.findIndex((t) => t >= now);
  if (start === -1) return [];
  return h.time.slice(start, start + n).map((time, k) => ({
    time,
    temperature: h.temperature_2m[start + k],
    rain: h.precipitation_probability[start + k],
  }));
}

function warmest(rows) {
  if (rows.length === 0) return null;
  return rows.reduce((best, r) => (r.temperature > best.temperature ? r : best));
}
```
ISO 8601 strings of the same format compare as text in time order, so `t >= now` is a correct
time comparison without parsing dates. `slice(start, start + n)` stops at the end of the array
by itself, so we need no `Math.min`; the `map` index `k` counts from 0, so the matching position
in the other arrays is `start + k`. In `warmest`, `reduce` without an initial value starts with
the first row, which is why the empty array must be handled first (`reduce` on `[]` with no
initial value throws). The strict `>` keeps the earlier row on a tie.
:::
:::

:::exercise [medium] postJSON
Write `async function postJSON(fetchFn, url, data)` that sends `data` to `url` as a JSON `POST`
request (method, `Content-Type: application/json` header and body). On success return the parsed
JSON response, or `null` if the status is 204 (No Content). On failure throw an `Error`: if the
response body is JSON with an `error` field, use that text as the message; otherwise use
`"HTTP <status>"`.

```javascript starter
async function postJSON(fetchFn, url, data) {
  // your code here
}
```

```javascript tests
{
  const seen = [];
  const server = async (url, opts = {}) => {
    seen.push(opts);
    const type = new Headers(opts.headers).get("content-type");
    if (opts.method !== "POST") return Response.json({ error: "use POST" }, { status: 405 });
    if (type !== "application/json") return Response.json({ error: "send JSON" }, { status: 415 });
    const body = JSON.parse(opts.body);
    if (url === "/empty") return new Response(null, { status: 204 });
    if (url === "/html") return new Response("<p>oops</p>", { status: 502 });
    if (!body.city) return Response.json({ error: "city is required" }, { status: 400 });
    return Response.json({ id: 7, city: body.city }, { status: 201 });
  };
  const made = await postJSON(server, "/favourites", { city: "Lima" });
  assert(made && made.id === 7 && made.city === "Lima", "should return the created object, got " + JSON.stringify(made));
  assert(typeof seen[0].body === "string", "the body must be a JSON string");
  assert(await postJSON(server, "/empty", { city: "Lima" }) === null, "204 should give null");
  let msg = "";
  try { await postJSON(server, "/favourites", { name: "x" }); } catch (e) { msg = e.message; }
  assert(msg === "city is required", "use the server's error message, got: " + msg);
  msg = "";
  try { await postJSON(server, "/html", { city: "Lima" }); } catch (e) { msg = e.message; }
  assert(msg === "HTTP 502", "a non-JSON error body gives HTTP <status>, got: " + msg);
}
```

:::hint
To try to read a JSON error body, `await response.json()` inside `try`/`catch`, or use
`response.json().catch(() => null)`. Check `response.status === 204` before parsing a success,
because an empty body is not valid JSON.
:::

:::solution
```javascript
async function postJSON(fetchFn, url, data) {
  const response = await fetchFn(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.error ?? `HTTP ${response.status}`);
  }
  if (response.status === 204) return null;
  return response.json();
}
```
The three request settings must match: a `POST`, a header that says the body is JSON, and a body
that really is a JSON *string*. On failure we try to parse the body; if it is HTML (the 502 from
a gateway is a typical case), `json()` rejects, the `.catch` turns that into `null`, and `?.`
and `??` fall back to the status. A 204 has an empty body, and `JSON.parse("")` is an error, so
it is handled before parsing. Surfacing the server's own message ("city is required") gives users
something they can act on.
:::
:::

:::exercise [hard] A cache that shares requests
Improve the cache from the lesson. Write `createCachedGetter(getJSON, ttlMs, now = Date.now)`
that returns a function `get(url)` returning a promise of the data, such that:

1. a value fetched less than `ttlMs` milliseconds ago (by the clock `now()`) is reused without
   calling `getJSON`;
2. if a request for the same URL is **still in progress**, `get` returns the same promise
   instead of starting a second request;
3. a failed request is not cached: the caller sees the error, and the next `get` tries again.

```javascript starter
function createCachedGetter(getJSON, ttlMs, now = Date.now) {
  // your code here
}
```

```javascript tests
{
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  let calls = 0, failNext = false, clock = 0;
  const server = async (url) => {
    calls++;
    await sleep(20);
    if (failNext) { failNext = false; throw new Error("network down"); }
    return { url, n: calls };
  };
  const get = createCachedGetter(server, 1000, () => clock);

  const [a, b] = await Promise.all([get("/oslo"), get("/oslo")]);
  assert(calls === 1, "two simultaneous calls should share one request, made " + calls);
  assert(a === b && a.n === 1, "both callers get the same value");
  clock = 999;
  assert((await get("/oslo")).n === 1 && calls === 1, "still fresh just before the TTL");
  await get("/rome");
  assert(calls === 2, "a different URL is a different entry");
  clock = 1000;
  assert((await get("/oslo")).n === 3 && calls === 3, "at the TTL the value is stale and refetched");

  failNext = true; clock = 5000;
  let msg = "";
  try { await get("/oslo"); } catch (e) { msg = e.message; }
  assert(msg === "network down", "the caller should see the error");
  const again = await get("/oslo");
  assert(again.n === 5 && calls === 5, "a failure must not be cached; the next call retries");
}
```

:::hint
Cache the **promise**, not the value: store `{ time, promise }` as soon as the request starts.
Then a second call during the request finds the entry and returns the same promise, and a call
after it has finished gets an already-fulfilled promise. To forget failures, attach
`promise.catch(...)` that deletes the entry (but only if the entry is still the one you added).
:::

:::solution
```javascript
function createCachedGetter(getJSON, ttlMs, now = Date.now) {
  const cache = new Map();                    // url -> { time, promise }
  return function get(url) {
    const hit = cache.get(url);
    if (hit && now() - hit.time < ttlMs) return hit.promise;
    const entry = { time: now(), promise: getJSON(url) };
    cache.set(url, entry);
    entry.promise.catch(() => {
      if (cache.get(url) === entry) cache.delete(url);   // forget failures
    });
    return entry.promise;
  };
}
```
Storing the promise solves two problems at once. While the request is pending, every caller
gets the same pending promise, so there is only one request (this is called **request
deduplication**, and it matters when three panels of a dashboard ask for the same data as the
page loads). Once it has fulfilled, the same promise hands out the value instantly. The `catch`
removes a failed entry, so errors are not remembered; it checks that the entry is still the same
object, in case a newer request has replaced it meanwhile. That `catch` also creates a handled
branch, but the promise we return still rejects for the caller, who sees the error as usual. The
TTL is measured from when the request started, a simple and common choice.
:::
:::

:::exercise [hard] Only the latest answer
Generalise the worked example's fix. Write `latestOnly(fn)`, where `fn(...args, signal)` returns
a promise and should stop work when `signal` is aborted. `latestOnly` returns a function
`run(...args)` that:

1. aborts the `AbortController` of the previous call, if that call is still in progress;
2. calls `fn(...args, signal)` with a new controller's signal;
3. returns a promise that settles like `fn`'s, **except** that a call which has been superseded
   by a newer call fulfils with `null` (whether `fn` then rejected or fulfilled late).

```javascript starter
function latestOnly(fn) {
  // your code here
}
```

```javascript tests
{
  const signals = [];
  const slowSearch = (q, delay, signal) => new Promise((resolve, reject) => {
    signals.push(signal);
    const t = setTimeout(() => (q === "bad" ? reject(new Error("server error")) : resolve(q + " results")), delay);
    signal.addEventListener("abort", () => { clearTimeout(t); reject(new DOMException("aborted", "AbortError")); });
  });
  const search = latestOnly(slowSearch);
  const p1 = search("par", 60);
  const p2 = search("paris", 10);
  const [r1, r2] = await Promise.all([p1, p2]);
  assert(r1 === null, "a superseded call gives null, got " + r1);
  assert(r2 === "paris results", "the latest call gives its result, got " + r2);
  assert(signals[0].aborted && !signals[1].aborted, "the first signal should be aborted, the second not");

  let msg = "";
  try { await search("bad", 5); } catch (e) { msg = e.message; }
  assert(msg === "server error", "errors of the latest call propagate, got: " + msg);

  const stubborn = latestOnly(async (q, signal) => { await new Promise((r) => setTimeout(r, q === "a" ? 40 : 5)); return q; });
  const [s1, s2] = await Promise.all([stubborn("a"), stubborn("b")]);
  assert(s1 === null && s2 === "b", "a late result from a superseded call that ignored the signal is also null");
  assert(await stubborn("c") === "c", "after the others finish, a new call works normally");
}
```

:::hint
Keep the current controller in a variable shared by all calls (a closure). Inside `run`, keep a
reference to *this call's* controller; after `await fn(...)` (and in the `catch`), check
`controller.signal.aborted`: if it is aborted, a newer call replaced this one.
:::

:::solution
```javascript
function latestOnly(fn) {
  let current = null;                              // controller of the call in progress
  return async function run(...args) {
    current?.abort();
    const controller = new AbortController();
    current = controller;
    try {
      const result = await fn(...args, controller.signal);
      return controller.signal.aborted ? null : result;
    } catch (err) {
      if (controller.signal.aborted) return null;  // superseded: not an error
      throw err;
    } finally {
      if (current === controller) current = null;  // finished: nothing left to abort
    }
  };
}
```
Each call keeps its own `controller` in a local variable, while `current` (shared through the
closure) always points to the newest one. When a new call starts, it aborts `current`, which
belongs to the previous call; that call's `fn` rejects, and its `catch` sees that its own signal
is aborted and returns `null` instead of reporting an error. The check after a *successful*
`await` handles functions that ignore the signal and finish late anyway: their result is stale,
so it is discarded too. `finally` clears `current` once the newest call has finished, so a later
call does not abort a request that is already complete. Wrapping a debounced search box's request
in `latestOnly` gives you a search that is both economical and correct.
:::
:::

:::summary
- HTTP requests have a **method**, a **URL**, **headers** and an optional **body**; responses
  have a **status code**, headers and a body. 2xx is success, 4xx is the client's mistake, 5xx
  the server's. `GET`, `PUT` and `DELETE` are **idempotent**; `POST` is not.
- Build URLs with **`URL`** and **`URLSearchParams`**, which percent-encode values for you.
- `await fetch(url)` gives a **`Response`** once headers arrive; `await response.json()` reads
  the body. `fetch` rejects only when no response arrives, so **always check `response.ok`**,
  ideally in one `getJSON` helper that also reads JSON error messages.
- To send JSON, set `method`, a `Content-Type: application/json` header and a
  `JSON.stringify`-ed body.
- Model requests as idle, loading, success or error. Use **`AbortController`** to cancel
  requests and to stop stale responses from overwriting newer ones.
- **CORS** is decided by the server and enforced by the browser; secret **API keys** never go
  in front-end code; respect **rate limits** (429) and **cache** responses for a sensible time.
:::
