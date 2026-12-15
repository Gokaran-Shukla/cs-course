---
title: "Building and deploying a web app"
minutes: 90
objectives:
  - "Organise a single-page app into ES modules with a clear split between state, views, data and storage"
  - "Give each screen its own address with hash-based routing"
  - "Save and reload state with `localStorage`, safely and with room for future changes"
  - "Make an app work offline as a Progressive Web App, choosing a caching strategy for each kind of request"
  - "Deploy a static site, avoiding the classic path and caching mistakes"
---

You can now fetch a forecast, draw it into the page and react to clicks. But open your page on
a phone and the difference from a "real" app is plain. You cannot send anyone a link to the
Oslo forecast. Refresh, and your favourite cities are gone. On a train with no signal you get
the browser's "No internet" dinosaur. And it lives in a file on your laptop, so nobody else can
open it at all. None of these needs a framework, a database or a server of your own. They need
about six small files and four browser features: **modules**, the **URL hash**, **local
storage** and a **service worker**, followed by a copy onto a free static host. That is this
lesson, and when you finish it you will have everything the module project needs.

```text
weather/
├── index.html              the one HTML page
├── style.css
├── manifest.webmanifest    name and icons, so the app can be installed
├── sw.js                   the service worker: makes the app work offline
├── icons/  icon-192.png  icon-512.png
└── js/
    ├── main.js             start-up: wires everything together
    ├── state.js            the reducer (lesson 3)
    ├── view.js             render functions (lesson 2)
    ├── api.js              getJSON and the forecast calls (lesson 5)
    ├── storage.js          save and load with localStorage
    └── router.js           which screen does the address ask for?
```

## The shape of a single-page app

A **single-page app** (SPA) loads one HTML page once and then changes what you see with
JavaScript, instead of asking the server for a new page at every click. Your weather dashboard
is one: the server only ever sends the same files, and all the data comes from APIs.

As the code grows, one file becomes hard to navigate. **ES modules** (introduced in lesson 1)
split it into files, each with its own scope. A module makes names available with **`export`**
and uses another module's names with **`import`**:

```javascript
// js/api.js
const BASE = "https://api.example.com/v1";
export async function getJSON(url) { /* lesson 5's helper */ }
export function getForecast(city) {
  return getJSON(`${BASE}/forecast?city=${encodeURIComponent(city)}`);
}

// js/main.js
import { getForecast } from "./api.js";
import { reducer, initialState } from "./state.js";
import { render } from "./view.js";
import * as storage from "./storage.js";       // all exports, as storage.load, storage.save
```

```html
<!-- index.html: one script tag loads main.js, which imports the rest -->
<script type="module" src="./js/main.js"></script>
```

Module scripts differ from classic `<script>` tags in useful ways: they run in strict mode,
their top-level variables are private to the file (no accidental globals), each module runs only
once however many files import it, they run after the HTML has been parsed (so the elements
exist), and top-level `await` works. Import paths are URLs relative to the importing file, and
the browser needs the `.js` ending.

One practical consequence: **modules do not load from a file opened by double-clicking.** A page
opened as a file has no proper origin, and the browser refuses to load modules from it (the
console shows a CORS error, lesson 5's same-origin policy at work). Serve the folder with a
small web server instead; Python has one built in:

```text
$ cd weather
$ python3 -m http.server 8000
Serving HTTP on 0.0.0.0 port 8000 ...
```

and open `localhost:8000` in your browser.

How should you divide the code? By responsibility, so that each module has one reason to
change, and so that most modules are **pure**: they compute results without touching the page,
the network or storage. Pure modules (the reducer, the render functions that return HTML
strings, the router's matching, the forecast reshaping) can be tested in Node or in boxes like
the ones on this page. Only `main.js` connects the pure parts to the outside world:

```text
        events ─► main.js ─► dispatch(action) ─► state.js (pure reducer)
                     │                                  │ new state
                     ├──► api.js ──► network            ▼
                     ├──► storage.js ──► localStorage   view.js (pure render) ─► page
                     └──► router.js (pure) ◄── location.hash
```

:::aside What about React, Vue and Svelte?
Frameworks automate the state–render–update loop of lesson 3: you describe what the page should
look like for a given state, and the framework works out the smallest set of DOM changes. They
pay off in large apps with many people working on them. Everything in this module (modules,
state, events, `fetch`, storage, service workers) sits underneath every framework, so learning
it first makes any framework easier to pick up, and a dashboard this size does not need one.
:::

## Routing: one page, many addresses

In a single-page app, clicking "Oslo" changes the screen but not the page, so by default the
address bar does not change either. That breaks three things users rely on: the **back
button**, **sharing a link** and **refreshing**. The fix is to treat the address as part of the
state. Deciding which screen to show from the address is called **routing**.

The simplest way uses the **hash**, the part of the URL after `#`, such as `#/city/oslo`.
Changing the hash does not load a new page, but it does create a history entry (so the back
button works) and fires a **`hashchange`** event. A link needs no JavaScript at all:
`<a href="#/city/oslo">Oslo</a>`. In `main.js`:

```javascript
function onRouteChange() {
  const path = location.hash.slice(1) || "/";        // "#/city/oslo" -> "/city/oslo"
  dispatch({ type: "navigate", route: resolveRoute(path) });
}
window.addEventListener("hashchange", onRouteChange);
onRouteChange();                                     // handle the address we started on
```

The interesting part, `resolveRoute`, is pure: it turns a path into a description of a screen.
Route **patterns** such as `/city/:name` contain **parameters**, segments beginning with `:` that
match anything and capture it.

:::example A router for the dashboard
**Problem.** The dashboard has a home screen (`/`), a city screen (`/city/:name`), a comparison
screen (`/compare/:a/:b`) and a settings screen (`/settings`). Anything else is "not found".
Write a function that turns a path into `{ screen, params }`, decoding encoded characters so that
`/city/S%C3%A3o%20Paulo` gives the city `São Paulo`.

**Plan.** Split pattern and path into segments on `/`. They match if they have the same number
of segments and every segment either is equal or is a parameter. Try the routes in order and
return the first match.

**Solution.**

1. `"/city/oslo".split("/")` is `["", "city", "oslo"]`; the empty first segment matches the
   pattern's empty first segment, so no special case is needed.
2. A parameter segment stores `decodeURIComponent(segment)` under its name (without the `:`).
3. A trailing slash (`/settings/`) is common in typed addresses, so remove it first.

```javascript run
const routes = [
  ["/", "home"],
  ["/city/:name", "city"],
  ["/compare/:a/:b", "compare"],
  ["/settings", "settings"],
];

function matchRoute(pattern, path) {
  const want = pattern.split("/"), got = path.split("/");
  if (want.length !== got.length) return null;
  const params = {};
  for (let i = 0; i < want.length; i++) {
    if (want[i].startsWith(":")) params[want[i].slice(1)] = decodeURIComponent(got[i]);
    else if (want[i] !== got[i]) return null;
  }
  return params;
}

function resolveRoute(path) {
  if (path.length > 1 && path.endsWith("/")) path = path.slice(0, -1);
  for (const [pattern, screen] of routes) {
    const params = matchRoute(pattern, path);
    if (params) return { screen, params };
  }
  return { screen: "notFound", params: { path } };
}

for (const p of ["/", "/city/oslo", "/city/S%C3%A3o%20Paulo", "/compare/oslo/rome",
                 "/settings/", "/city", "/city/oslo/extra"]) {
  console.log(p.padEnd(24), JSON.stringify(resolveRoute(p)));
}
```

**Check.** `/city` has two segments where the pattern has three, so it is not found; so is
`/city/oslo/extra`. The trailing slash on `/settings/` is tolerated. Order matters: if a route
`/city/:name` came before a more specific `/city/new`, the specific one could never match, so
list specific routes first. An empty params object `{}` is truthy, so the home route matches
correctly.
:::

The alternative to hashes is the **History API**: `history.pushState(null, "", "/city/oslo")`
changes the path itself, without a `#`, and the `popstate` event reports the back button. The
addresses look cleaner, but if someone refreshes on `/city/oslo` the browser asks the *server* for
that file, which does not exist; the server must be configured to send `index.html` for every
path. Hash routing needs no server configuration, which makes it the simple choice for static
hosting.

## Remembering things: localStorage

**`localStorage`** is a small key–value store that the browser keeps for each origin, surviving
refreshes, restarts and reboots until the user clears their browsing data. Its interface is
tiny:

```javascript
localStorage.setItem("units", "metric");
localStorage.getItem("units");          // "metric"
localStorage.getItem("nothing");        // null
localStorage.removeItem("units");
```

Its rules, each of which causes a common bug:

* **Keys and values are strings.** Anything else is converted with `String()`, so an array is
  stored as `"Oslo,Rome"` and an object as `"[object Object]"`. Store data as JSON:
  `setItem(key, JSON.stringify(value))` and `JSON.parse(getItem(key))`.
* **Reading may fail.** The stored text may be missing (`null`), or corrupt (an older version of
  your app, or a user editing it in the developer tools), and `JSON.parse` throws on bad JSON.
  Wrap loading in `try`/`catch` and fall back to defaults.
* **Writing may fail.** Each origin gets a few megabytes (about 5 MB in most browsers), and
  `setItem` throws a `QuotaExceededError` when it is full. Some privacy modes refuse storage too.
* **It is synchronous**, so it pauses the main thread while it works. Fine for small settings;
  for large data, such as hundreds of cached articles, use **IndexedDB**, the browser's
  asynchronous database.
* **Any script on your page can read it**, so never store secrets such as passwords or private
  tokens in it; an XSS bug (lesson 2) would leak them.

`sessionStorage` has the same interface but lasts only as long as the tab.

The boxes on this page have no `localStorage`, so the examples use a stand-in with the same
methods, built on a `Map`. Writing your storage code against "anything with `getItem` and
`setItem`" also makes it testable, just as passing `fetchFn` did in lesson 5.

:::example Saving the right part of the state
**Problem.** The dashboard's state is
`{ favourites, units, route, forecast, loading, error }`. Save it after every change so that a
refresh restores the user's world, and load it at start-up. Make sure that a later version of the
app, which adds a new setting `theme`, still loads old saved data correctly.

**Plan.** Not everything should be saved. `favourites` and `units` are the user's choices;
`route` already lives in the address; `forecast` will be refetched; `loading` and `error`
describe a moment that has passed, and restoring `loading: true` would show a spinner for ever.
So save a chosen subset, under a key with the app's name in it, and when loading, start from the
defaults and lay the saved values over them.

**Solution.**

1. `pick` copies only the persistent keys.
2. On load, `{ ...defaults, ...saved }`: keys missing from old data (such as `theme`) keep their
   default values.
3. Any failure, either missing or corrupt data, gives the defaults.

```javascript run
function memoryStorage() {                       // a stand-in for localStorage
  const data = new Map();
  return {
    getItem: (k) => (data.has(k) ? data.get(k) : null),
    setItem: (k, v) => { data.set(k, String(v)); },
    removeItem: (k) => { data.delete(k); },
  };
}

const KEY = "pocket-weather:settings";
const PERSISTENT = ["favourites", "units", "theme"];
const defaults = { favourites: [], units: "metric", theme: "light" };

const pick = (obj, keys) => Object.fromEntries(keys.filter((k) => k in obj).map((k) => [k, obj[k]]));

function save(storage, state) {
  try {
    storage.setItem(KEY, JSON.stringify(pick(state, PERSISTENT)));
  } catch (err) {
    console.log("could not save:", err.message);  // full storage must not crash the app
  }
}

function load(storage) {
  try {
    const saved = JSON.parse(storage.getItem(KEY));
    return { ...defaults, ...(saved && typeof saved === "object" ? saved : {}) };
  } catch {
    return { ...defaults };
  }
}

const storage = memoryStorage();
console.log("first visit:", load(storage));

// an old version of the app, which had no theme, saved this state
save(storage, { favourites: ["Oslo", "Lima"], units: "imperial", loading: true, error: null });
console.log("stored text:", storage.getItem(KEY));
console.log("after reload:", load(storage));

storage.setItem(KEY, "{oops");                     // corrupt data
console.log("corrupt data:", load(storage));
```

**Check.** The stored text contains only `favourites` and `units`: no `loading`, no `error`.
Loading it gives back the user's choices plus the new default `theme: "light"`, so adding a
setting needs no special code. `JSON.parse(null)` gives `null`, and the `saved &&` test turns
that into "nothing saved"; corrupt text throws and is caught. In `main.js` you would call
`save(localStorage, state)` after each `dispatch`. (`catch` without `(err)` is allowed when you
do not need the error.)
:::

Laying new data over defaults handles *added* fields. A change of *meaning*, such as favourites
changing from a list of names to a list of objects with coordinates, needs a **version number**
stored with the data and a **migration** that upgrades old formats; one of the exercises asks you
to write one.

## Working offline: Progressive Web Apps

A **Progressive Web App** (PWA) is an ordinary website that adds two files so that it can behave
like an installed app: it can be added to the home screen with its own icon, open in its own
window, and work without a network. The two files are a manifest and a service worker, and the
site must be served over **HTTPS** (`localhost` is allowed for development).

The **web app manifest** is a JSON file describing the app, linked from the page with
`<link rel="manifest" href="manifest.webmanifest">`:

```json
{
  "name": "Pocket Weather",
  "short_name": "Weather",
  "start_url": "./",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#1d4ed8",
  "icons": [
    { "src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png" }
  ]
}
```

`"display": "standalone"` opens the installed app without the browser's address bar. Paths in the
manifest are relative to the manifest file.

A **service worker** is a script that the browser runs separately from your pages, with no access
to the DOM, and which sits **between your pages and the network**. Every request made by a page it
controls, for HTML, scripts, images or API data, first fires a `fetch` event in the service
worker, which may answer from a cache, go to the network, or combine the two. It is a
programmable proxy that you install in the user's browser. Its **lifecycle** has three steps:

1. **Register.** The page asks for it: `navigator.serviceWorker.register("./sw.js")`. A service
   worker controls only pages at or below its own folder (its **scope**), so put `sw.js` in the
   app's top folder.
2. **Install.** The browser runs the worker's `install` event once per version. This is where you
   **precache** the **app shell**: the files needed to draw the app at all (HTML, CSS, JS, icons).
3. **Activate.** When no page is using the old version any more, the new one activates. This is
   where you delete caches left by older versions. Then it handles `fetch` events.

The browser checks for a new `sw.js` when the app is opened, and treats any changed byte as a new
version. So to ship an update, change the version string inside it.

```javascript
// sw.js: runs in the service worker, not the page
const VERSION = "v4";
const SHELL_CACHE = `shell-${VERSION}`;
const SHELL = ["./", "./index.html", "./style.css", "./js/main.js", "./js/api.js",
               "./js/state.js", "./js/view.js", "./js/storage.js", "./js/router.js",
               "./icons/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((names) => Promise.all(
      names.filter((n) => n.startsWith("shell-") && n !== SHELL_CACHE).map((n) => caches.delete(n))
    ))
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;        // only GET responses can be cached
  const url = new URL(event.request.url);
  if (url.origin === location.origin) event.respondWith(cacheFirst(event.request));
  else event.respondWith(networkFirst(event.request));  // API data
});

async function cacheFirst(request) {
  return (await caches.match(request)) ?? fetch(request);
}

async function networkFirst(request) {
  const cache = await caches.open("data");
  try {
    const response = await fetch(request);
    if (response.ok) await cache.put(request, response.clone());
    return response;
  } catch (err) {
    const cached = await cache.match(request);
    if (cached) return cached;
    throw err;
  }
}
```

A few details carry ideas from earlier lessons. `event.waitUntil(promise)` tells the browser not
to finish installing (or activating) until the promise settles; if precaching fails, the install
fails and the old version stays. `caches` is the **Cache Storage** API, an asynchronous store of
request–response pairs. `response.clone()` is needed because a body can be read only once
(lesson 5): one copy goes into the cache and the other to the page. And in the fetch handler,
`event.respondWith` takes a *promise* of a response, so all of this is lesson 4's asynchronous
code.

The fetch handler is where you choose a **caching strategy** for each kind of request:

| Strategy | How it answers | Good for |
|---|---|---|
| **Cache first** | from the cache; network only if not cached | the app shell and icons, which only change with a new version |
| **Network first** | from the network; the cache if the network fails | data that should be fresh but is better old than missing, such as forecasts |
| **Stale while revalidate** | from the cache at once, while fetching a fresh copy for next time | data where speed beats freshness, such as a list of news headlines |
| **Network only** | always the network | anything that must not be stale, such as a payment |

Here are two of these strategies, run against a fake network that you can switch off:

```javascript run
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let online = true, version = 1;
async function network(url) {
  await sleep(30);
  if (!online) throw new TypeError("Failed to fetch");      // what fetch does offline
  return `${url} (version ${version})`;
}
const cache = new Map();

async function cacheFirst(url) {
  if (cache.has(url)) return cache.get(url) + " [cache]";
  const body = await network(url);
  cache.set(url, body);
  return body + " [network]";
}

async function staleWhileRevalidate(url) {
  const refresh = network(url).then((body) => { cache.set(url, body); return body; });
  if (cache.has(url)) {
    refresh.catch(() => {});                // offline? keep the old copy quietly
    return cache.get(url) + " [cache, refreshing]";
  }
  return (await refresh) + " [network]";
}

console.log(await cacheFirst("/style.css"));
version = 2;                                 // the server now has a new version
console.log(await cacheFirst("/style.css"), "<- never sees version 2");

console.log(await staleWhileRevalidate("/news"));
version = 3;                                 // the news changes
console.log(await staleWhileRevalidate("/news"));
await sleep(50);                             // the background refresh lands
console.log(await staleWhileRevalidate("/news"), "<- one visit late, but fresh");

online = false;
console.log(await staleWhileRevalidate("/news"), "<- offline, still works");
```

Cache first never sees version 2 of the stylesheet. That is exactly why shell files are precached
under a versioned cache name: a new `sw.js` precaches the new files into a new cache and deletes
the old one. Stale-while-revalidate is always fast and keeps working offline, at the price of
showing data one visit old.

## Building and deploying

Your app is now a folder of static files: files the server sends unchanged to everyone. That
makes deploying it simple, because you need no server program, only a **static host**: a service
that serves a folder over HTTPS. GitHub Pages (which publishes a folder from a repository),
Netlify, Cloudflare Pages and Vercel all have free plans, and all provide HTTPS, which service
workers require.

**Relative paths.** Hosts often serve your site from a sub-folder; GitHub Pages, for instance,
serves a repository's site under a path named after the repository. A path beginning with `/`
(`/js/main.js`) means "from the top of the domain" and then points at the wrong place, while a
relative path (`./js/main.js`) works anywhere. Use relative paths in your HTML, your manifest and
your service worker's list, and test the deployed copy, not just the local one.

**Build tools.** Plain modules work in every current browser, so a project this size needs no
build step. Larger projects use a **bundler** such as Vite, esbuild or Rollup, which combines
many modules into a few files, **minifies** them (removes spaces and shortens names to make them
smaller), lets you import packages installed with npm, and gives each output file a **content
hash** in its name, such as `main.3f2a91bc.js`.

That last trick, **cache busting**, solves the problem the cache-first demo showed. If a file's
name changes whenever its content changes, browsers (and service workers) can cache files
forever: new content is a new name, so a stale copy is never used. Only `index.html`, which
lists the current names, must always be checked for freshness. A content hash is a short
fingerprint computed from the file's bytes:

```javascript run
// FNV-1a, a simple 32-bit hash: fine for fingerprints, NOT for security
function fnv1a(text) {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);            // 32-bit multiplication
  }
  return (h >>> 0).toString(16).padStart(8, "0");
}

const v1 = 'body { color: navy; }';
const v2 = 'body { color: teal; }';
console.log(`style.${fnv1a(v1)}.css`);
console.log(`style.${fnv1a(v1)}.css`, "(same content, same name)");
console.log(`style.${fnv1a(v2)}.css`, "(one word changed, new name)");
```

**Before you share the link**, run through a short checklist. In Chrome's developer tools, the
**Lighthouse** panel audits performance, accessibility and best practices; the **Application**
panel shows your manifest, your service worker and everything in local storage and Cache Storage;
and the **Network** panel's "Offline" option lets you test the train journey from your desk.
Check that the page loads with the network off (after one online visit), that a deep link such as
`#/city/oslo` opens the right screen, that favourites survive a refresh, and that an error from the
API produces a message rather than a blank panel.

:::warning Common mistakes
1. **Opening `index.html` by double-clicking.** Modules will not load from a file. Serve the
   folder (`python3 -m http.server`) and use `localhost`.
2. **Forgetting `type="module"`.** A classic script containing `import` fails with "Cannot use
   import statement outside a module". Also remember the `.js` in import paths.
3. **Absolute paths on a sub-folder host.** `/js/main.js` breaks when the site lives in a
   sub-folder; use `./js/main.js`.
4. **Storing non-strings in `localStorage`**, or parsing without `try`/`catch`. Use JSON both
   ways and fall back to defaults.
5. **Saving transient state.** Restoring `loading: true` or an old error message after a refresh
   leaves the app stuck. Save the user's choices, not the moment.
6. **Users stuck on an old version.** With cache-first shell files, nothing changes until `sw.js`
   changes. Bump the version string on every release and delete old caches in `activate`.
7. **Cache-first for live data.** The forecast would never update. Use network first (or
   stale-while-revalidate) for API data.
8. **`sw.js` in a sub-folder.** It then controls only that sub-folder. Put it at the app's top
   level.
9. **Secrets in the repository or in local storage.** Everything you deploy is public.
:::

:::quiz Quick check
- q: "What does `localStorage.getItem(\"fav\")` return after `localStorage.setItem(\"fav\", [\"Oslo\", \"Rome\"])`?"
  options: ["The array `[\"Oslo\", \"Rome\"]`", "The string `\"Oslo,Rome\"`", "The string `'[\"Oslo\",\"Rome\"]'`", "`null`, because only strings can be stored"]
  answer: B
  solution: |
    1. `localStorage` stores strings only; any other value is converted with `String(value)`.
    2. `String(["Oslo", "Rome"])` joins the elements with commas: `"Oslo,Rome"`. So **B**.
    3. A is what people hope for, but no conversion back happens. C is what `JSON.stringify` would have produced, which is why you should call it yourself. D is wrong: the value is converted, not refused.
- q: "Which caching strategy suits the weather API's forecast data best?"
  options: ["Cache first", "Network first, falling back to the cache", "Network only", "Precache it at install time"]
  answer: B
  solution: |
    1. Forecasts change, so the app should try for fresh data: that rules out cache first (A) and precaching (D), which would keep serving old data.
    2. But an old forecast is more useful than an error on a train, so network only (C) throws away a useful fallback.
    3. Network first with a cache fallback gives fresh data online and the last known data offline: **B**.
- q: "Which statements about service workers are true? Select all that apply."
  type: multi
  options: ["They run separately from the page and cannot touch the DOM", "They can answer requests made by pages in their scope, for example from a cache", "They work on any site served over plain HTTP", "A new version takes over at once, even while pages using the old one are still open"]
  answer: [A, B]
  solution: |
    1. A: a service worker is a separate script with no `document`; it talks to pages through events and messages. True.
    2. B: every request from a controlled page fires a `fetch` event that the worker may answer with `respondWith`. True.
    3. C: service workers require HTTPS, except on `localhost` for development. False.
    4. D: by default a new version installs and then **waits** until no page uses the old one before activating. False.
- q: "A site deployed in a sub-folder shows a blank page, and the console says `/js/main.js` was not found, although the file is in the repository. What is the most likely cause?"
  options: ["The browser does not support modules", "The script tag uses an absolute path, which points at the top of the domain instead of the sub-folder", "The service worker is caching an old version", "`localStorage` is full"]
  answer: B
  solution: |
    1. A path starting with `/` is resolved from the top of the domain, ignoring the sub-folder the site lives in.
    2. So the browser asks for a file that is not there, and nothing runs. Writing `./js/main.js` fixes it: **B**.
    3. A is unlikely in any current browser and would give a different error; C would show an old page, not a missing file; D cannot stop a script from loading.
:::

## Exercises

The storage exercises use `memoryStorage()`, the stand-in from the lesson, which the tests define
for you; your code should only use its `getItem`, `setItem` and `removeItem` methods.

:::exercise [easy] Match a route
Write `matchRoute(pattern, path)`. Split both on `/`. If they have different numbers of segments,
return `null`. Otherwise every pattern segment starting with `:` is a parameter that matches any
segment and is stored, decoded with `decodeURIComponent`, under its name without the colon; every
other segment must be equal. Return the object of parameters (`{}` if there are none), or `null`
if anything fails to match.

```javascript starter
function matchRoute(pattern, path) {
  // your code here
}
```

```javascript tests
{
  const j = (x) => JSON.stringify(x);
  assert(j(matchRoute("/city/:name", "/city/oslo")) === '{"name":"oslo"}', "one parameter");
  assert(j(matchRoute("/compare/:a/:b", "/compare/oslo/rome")) === '{"a":"oslo","b":"rome"}', "two parameters");
  assert(j(matchRoute("/settings", "/settings")) === "{}", "no parameters gives {}");
  assert(matchRoute("/settings", "/setting") === null, "different text does not match");
  assert(matchRoute("/city/:name", "/city") === null, "too few segments");
  assert(matchRoute("/city/:name", "/city/oslo/x") === null, "too many segments");
  assert(matchRoute("/city/:name", "/town/oslo") === null, "a fixed segment must be equal");
  assert(matchRoute("/city/:name", "/city/S%C3%A3o%20Paulo").name === "São Paulo", "parameters are decoded");
}
```

:::solution
```javascript
function matchRoute(pattern, path) {
  const want = pattern.split("/");
  const got = path.split("/");
  if (want.length !== got.length) return null;
  const params = {};
  for (let i = 0; i < want.length; i++) {
    if (want[i].startsWith(":")) {
      params[want[i].slice(1)] = decodeURIComponent(got[i]);
    } else if (want[i] !== got[i]) {
      return null;
    }
  }
  return params;
}
```
Comparing segment counts first makes the loop simple: after that, both arrays have the same
length and we can walk them together. A parameter accepts anything; a fixed segment must be
identical, and one mismatch ends the search with `null`. We return `{}` rather than `true` for a
match without parameters so that callers always get the same kind of value; note that `{}` is
truthy, so `if (params)` still works. Decoding matters because browsers percent-encode spaces and
accented letters in addresses.
:::
:::

:::exercise [easy] Safe load and save
Write `saveJSON(storage, key, value)`, which stores `value` as JSON and returns `true`, or returns
`false` if `setItem` throws (for example when storage is full). Write `loadJSON(storage, key,
fallback)`, which returns the parsed value, or `fallback` if the key is missing or its text is not
valid JSON.

```javascript starter
function saveJSON(storage, key, value) {
  // your code here
}

function loadJSON(storage, key, fallback) {
  // your code here
}
```

```javascript tests
{
  function memoryStorage() {
    const data = new Map();
    return { getItem: (k) => (data.has(k) ? data.get(k) : null),
             setItem: (k, v) => { data.set(k, String(v)); },
             removeItem: (k) => { data.delete(k); } };
  }
  const s = memoryStorage();
  assert(saveJSON(s, "fav", ["Oslo", "Rome"]) === true, "saving should return true");
  assert(s.getItem("fav") === '["Oslo","Rome"]', "the value must be stored as JSON, got " + s.getItem("fav"));
  const back = loadJSON(s, "fav", []);
  assert(Array.isArray(back) && back.length === 2 && back[1] === "Rome", "should load the array back");
  assert(loadJSON(s, "missing", "default") === "default", "a missing key gives the fallback");
  s.setItem("bad", "{not json");
  assert(loadJSON(s, "bad", 42) === 42, "corrupt text gives the fallback");
  saveJSON(s, "zero", 0);
  assert(loadJSON(s, "zero", 99) === 0, "a stored 0 is a real value, not a missing one");
  const full = { getItem: () => null, setItem: () => { throw new Error("QuotaExceededError"); } };
  assert(saveJSON(full, "x", 1) === false, "a failing setItem gives false, not a crash");
}
```

:::solution
```javascript
function saveJSON(storage, key, value) {
  try {
    storage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

function loadJSON(storage, key, fallback) {
  const text = storage.getItem(key);
  if (text === null) return fallback;
  try {
    return JSON.parse(text);
  } catch {
    return fallback;
  }
}
```
`JSON.stringify` turns any plain data into text and `JSON.parse` turns it back, which works
around the strings-only rule. A missing key gives `null`, which we check explicitly (not with
truthiness, or a stored `0`, `false` or `""` would wrongly become the fallback). `JSON.parse`
throws a `SyntaxError` on corrupt text, and returning the fallback keeps the app running.
Returning `true` or `false` from `saveJSON` lets the caller warn the user that their changes
could not be saved, instead of crashing.
:::
:::

:::exercise [medium] A small router
Write `createRouter(routes, notFound)`. `routes` is an array of `[pattern, handler]` pairs and
`notFound` is a function. The result is a function `go(hash)` that:

1. removes a leading `#`; an empty result means `"/"`;
2. ignores anything from a `?` onwards, and removes one trailing `/` (except from `"/"` itself);
3. finds the **first** route whose pattern matches (use `matchRoute` from the previous exercise,
   included in your code) and returns `handler(params)`;
4. if none matches, returns `notFound(path)` with the cleaned path.

```javascript starter
function matchRoute(pattern, path) {
  // copy your answer to the previous exercise
}

function createRouter(routes, notFound) {
  // your code here
}
```

```javascript tests
{
  const go = createRouter([
    ["/", () => "home"],
    ["/city/new", () => "add a city"],
    ["/city/:name", (p) => "city " + p.name],
    ["/compare/:a/:b", (p) => `${p.a} vs ${p.b}`],
  ], (path) => "not found: " + path);
  assert(go("") === "home", "an empty hash is the home page");
  assert(go("#") === "home", "a bare # is the home page");
  assert(go("#/") === "home", "#/ is the home page");
  assert(go("#/city/oslo") === "city oslo", "a parameter, got " + go("#/city/oslo"));
  assert(go("#/city/new") === "add a city", "the first matching route wins");
  assert(go("#/city/oslo/") === "city oslo", "a trailing slash is ignored");
  assert(go("#/city/oslo?units=metric") === "city oslo", "a query part is ignored");
  assert(go("#/compare/oslo/S%C3%A3o%20Paulo") === "oslo vs São Paulo", "decoded parameters");
  assert(go("#/weather") === "not found: /weather", "unknown paths go to notFound, got " + go("#/weather"));
}
```

:::hint
Clean the path step by step: `hash.replace(/^#/, "")`, then `split("?")[0]`, then the trailing
slash, then `|| "/"`. A `for...of` loop over the routes with an early `return` gives "first match
wins".
:::

:::solution
```javascript
function matchRoute(pattern, path) {
  const want = pattern.split("/"), got = path.split("/");
  if (want.length !== got.length) return null;
  const params = {};
  for (let i = 0; i < want.length; i++) {
    if (want[i].startsWith(":")) params[want[i].slice(1)] = decodeURIComponent(got[i]);
    else if (want[i] !== got[i]) return null;
  }
  return params;
}

function createRouter(routes, notFound) {
  return function go(hash) {
    let path = hash.replace(/^#/, "").split("?")[0];
    if (path.length > 1 && path.endsWith("/")) path = path.slice(0, -1);
    if (path === "") path = "/";
    for (const [pattern, handler] of routes) {
      const params = matchRoute(pattern, path);
      if (params) return handler(params);
    }
    return notFound(path);
  };
}
```
`createRouter` returns a closure that remembers `routes` and `notFound` (lesson 1). Cleaning the
path first means the matching code sees only one form of each address. The regular expression
`/^#/` removes a `#` only at the start. The order of the checks matters: removing the trailing
slash before turning `""` into `"/"` keeps `"#/"` working. Because the routes are tried in order,
the specific `/city/new` must come before `/city/:name`, as the test shows. In a page you would
call `go(location.hash)` on start-up and on every `hashchange`.
:::
:::

:::exercise [medium] Migrating saved favourites
Version 1 of the app saved favourites under the key `"pw:favourites"` as a JSON array of names:
`["Oslo","Lima"]`. Version 2 saves `{"version":2,"cities":[{"name":"Oslo","pinned":false}, ...]}`.
Write `loadFavourites(storage)` that returns the version 2 object, so that:

* version 2 data is returned as stored;
* version 1 data (an array of strings) is converted, with every city `pinned: false`, **and the
  converted data is written back** to storage, so the migration happens only once;
* missing, corrupt or unrecognised data (including a version greater than 2, from a newer app)
  gives `{ version: 2, cities: [] }`, and leaves storage unchanged.

```javascript starter
function loadFavourites(storage) {
  // your code here
}
```

```javascript tests
{
  function memoryStorage() {
    const data = new Map();
    return { getItem: (k) => (data.has(k) ? data.get(k) : null),
             setItem: (k, v) => { data.set(k, String(v)); },
             removeItem: (k) => { data.delete(k); } };
  }
  const K = "pw:favourites", j = JSON.stringify;
  const empty = j({ version: 2, cities: [] });

  let s = memoryStorage();
  assert(j(loadFavourites(s)) === empty, "missing data gives an empty list");
  assert(s.getItem(K) === null, "missing data is not written");

  s.setItem(K, j(["Oslo", "Lima"]));
  const want = j({ version: 2, cities: [{ name: "Oslo", pinned: false }, { name: "Lima", pinned: false }] });
  const got = j(loadFavourites(s));
  assert(got === want, "version 1 is migrated, got " + got);
  assert(s.getItem(K) === want, "the migrated data must be saved back");

  const v2 = j({ version: 2, cities: [{ name: "Rome", pinned: true }] });
  s.setItem(K, v2);
  assert(j(loadFavourites(s)) === v2, "version 2 is returned unchanged");

  for (const bad of ["{oops", j({ version: 3, places: [] }), j(42), j([1, 2])]) {
    s = memoryStorage();
    s.setItem(K, bad);
    assert(j(loadFavourites(s)) === empty, "unrecognised data gives an empty list: " + bad);
    assert(s.getItem(K) === bad, "unrecognised data is left alone (a newer app may own it)");
  }
}
```

:::hint
Parse inside `try`/`catch`. Then test the shapes in turn: `Array.isArray(data) &&
data.every((x) => typeof x === "string")` is version 1; `data && data.version === 2` is version 2.
Anything else is unrecognised. `map` turns names into objects.
:::

:::solution
```javascript
function loadFavourites(storage) {
  const KEY = "pw:favourites";
  const empty = () => ({ version: 2, cities: [] });
  let data;
  try {
    data = JSON.parse(storage.getItem(KEY));
  } catch {
    return empty();
  }
  if (data && data.version === 2 && Array.isArray(data.cities)) return data;
  if (Array.isArray(data) && data.every((x) => typeof x === "string")) {
    const migrated = { version: 2, cities: data.map((name) => ({ name, pinned: false })) };
    storage.setItem(KEY, JSON.stringify(migrated));
    return migrated;
  }
  return empty();
}
```
The stored data now says which format it is in, so a loader can recognise each format and
upgrade old ones. Version 1 had no version number, so we recognise it by its shape: an array of
strings. Writing the migrated data back means the conversion runs once per user, not on every
start. Unrecognised data is deliberately not overwritten: it might come from a *newer* version of
the app (the user opened an old copy in another tab), and destroying it would lose their
favourites. `JSON.parse(null)` is `null`, so missing data falls through to `empty()`. `empty` is a
function that builds a fresh object each time, so no caller can change a shared default by
accident. Databases use the same idea under the name **schema migrations**.
:::
:::

:::exercise [hard] Network first, with a time limit
Write `async function networkFirst(url, { network, cache, timeoutMs })`. `network(url)` returns a
promise of data (and rejects when offline); `cache` has asynchronous methods `get(url)` (fulfils
with the data or `undefined`) and `put(url, data)`.

* Try the network, but give up on it after `timeoutMs` milliseconds.
* If the network answers in time, store the data with `cache.put` and return
  `{ source: "network", data }`.
* Otherwise (failure or timeout), if the cache has data return `{ source: "cache", data }`;
  if it does not, reject with the network's error (or, for a timeout, an `Error` whose message is
  `"timed out"`).

This is how a weather app on a bad mobile connection shows the last forecast after a few seconds
instead of a spinner for a minute.

```javascript starter
async function networkFirst(url, { network, cache, timeoutMs }) {
  // your code here
}
```

```javascript tests
{
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const store = new Map();
  const cache = { get: async (k) => store.get(k), put: async (k, v) => { store.set(k, v); } };
  let mode = "fast";
  const network = async (url) => {
    if (mode === "offline") throw new TypeError("Failed to fetch");
    await sleep(mode === "slow" ? 300 : 10);
    return url + " fresh at " + mode;
  };
  const opts = { network, cache, timeoutMs: 80 };
  const j = JSON.stringify;

  let r = await networkFirst("/oslo", opts);
  assert(j(r) === j({ source: "network", data: "/oslo fresh at fast" }), "online: network data, got " + j(r));
  assert(store.get("/oslo") === "/oslo fresh at fast", "network data must be cached");

  mode = "offline";
  r = await networkFirst("/oslo", opts);
  assert(j(r) === j({ source: "cache", data: "/oslo fresh at fast" }), "offline: cached data, got " + j(r));

  mode = "slow";
  const t0 = Date.now();
  r = await networkFirst("/oslo", opts);
  const took = Date.now() - t0;
  assert(r.source === "cache", "a slow network falls back to the cache");
  assert(took < 200, "should give up after about 80 ms, took " + took);

  let msg = "";
  try { await networkFirst("/lima", opts); } catch (e) { msg = e.message; }
  assert(msg === "timed out", "slow and nothing cached: 'timed out', got: " + msg);
  mode = "offline"; msg = "";
  try { await networkFirst("/lima", opts); } catch (e) { msg = e.message; }
  assert(msg === "Failed to fetch", "offline and nothing cached: the network's error, got: " + msg);
}
```

:::hint
Reuse lesson 4's `withTimeout`: race the network against a promise that rejects with
`new Error("timed out")` after `timeoutMs`, and clear the timer in `finally`. Put the network
part in `try`; in `catch (err)`, look in the cache, and `throw err` if it is empty.
:::

:::solution
```javascript
async function networkFirst(url, { network, cache, timeoutMs }) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error("timed out")), timeoutMs);
  });
  try {
    const data = await Promise.race([network(url), timeout]);
    await cache.put(url, data);
    return { source: "network", data };
  } catch (err) {
    const cached = await cache.get(url);
    if (cached !== undefined) return { source: "cache", data: cached };
    throw err;
  } finally {
    clearTimeout(timer);
  }
}
```
The race decides between the network and the timer; either way `finally` clears the timer. Both
kinds of failure, a rejected network call and a timeout, land in the same `catch`, which is the
point: from the user's side "offline" and "too slow" deserve the same answer, the last known data.
Only when there is nothing cached do we report the error, and it is the real one, so the page can
show a fitting message. We test `cached !== undefined` rather than truthiness so that cached
values such as `0` or `""` count. One subtlety: after a timeout the slow request carries on and
its result is ignored. In a real service worker you would pass an `AbortSignal` to `fetch`, as in
lesson 5, to stop it.
:::
:::

:::exercise [hard] Fingerprint the build
Write `fingerprint(files, hash)`, a tiny build step. `files` maps file paths to their text, for
example `{ "index.html": "...", "sw.js": "...", "js/main.js": "...", "style.css": "..." }`, and
`hash(text)` returns a short string. Return a **new** object in which:

1. `index.html` and `sw.js` keep their names (their addresses must never change);
2. every other file is renamed by inserting `.` and the hash of its content before the last `.` of
   its file name: `js/main.js` becomes `js/main.<hash>.js`, and `img/logo.v2.png` becomes
   `img/logo.v2.<hash>.png` (a name with no `.` just gets `.<hash>` added at the end);
3. in `index.html` and `sw.js`, every **quoted** reference to a renamed file is updated: an opening
   quote (`"` or `'`), optionally `./`, the old path, and the same closing quote. Unquoted text, and
   names that merely contain the old name (such as `"myjs/main.js"`), are left alone.

```javascript starter
function fingerprint(files, hash) {
  // your code here
}
```

```javascript tests
{
  function fnv1a(text) {
    let h = 0x811c9dc5;
    for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 0x01000193); }
    return (h >>> 0).toString(16).padStart(8, "0");
  }
  const files = {
    "index.html": '<link href="./style.css"><script type="module" src="./js/main.js"></script><p>see js/main.js</p>',
    "sw.js": "const SHELL = ['./', './index.html', './style.css', './js/main.js', 'myjs/main.js'];",
    "js/main.js": "console.log('hello');",
    "style.css": "body { color: navy; }",
    "img/logo.v2.png": "PNG...",
    "LICENSE": "MIT",
  };
  const copy = JSON.stringify(files);
  const out = fingerprint(files, fnv1a);
  const h = (name) => fnv1a(files[name]);
  const names = Object.keys(out).sort();
  const expected = ["LICENSE." + h("LICENSE"), "img/logo.v2." + h("img/logo.v2.png") + ".png", "index.html",
                    "js/main." + h("js/main.js") + ".js", "style." + h("style.css") + ".css", "sw.js"].sort();
  assert(JSON.stringify(names) === JSON.stringify(expected), "file names, got " + JSON.stringify(names));
  assert(out[`js/main.${h("js/main.js")}.js`] === files["js/main.js"], "renamed files keep their content");
  const html = out["index.html"];
  assert(html.includes(`href="./style.${h("style.css")}.css"`), "the stylesheet reference is updated: " + html);
  assert(html.includes(`src="./js/main.${h("js/main.js")}.js"`), "the script reference is updated: " + html);
  assert(html.includes("<p>see js/main.js</p>"), "unquoted text is left alone");
  const sw = out["sw.js"];
  assert(sw.includes(`'./js/main.${h("js/main.js")}.js'`) && sw.includes(`'./style.${h("style.css")}.css'`), "sw.js references are updated: " + sw);
  assert(sw.includes("'./index.html'") && sw.includes("'myjs/main.js'"), "other names are untouched: " + sw);
  assert(JSON.stringify(files) === copy, "the input object must not be changed");
}
```

:::hint
First build a map from old path to new path. For the new name, find the last `.` *after* the last
`/` (`lastIndexOf` on both). For the replacements, build a regular expression per file, escaping
the path's special characters with `path.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")`; a pattern such as
`(["'])(\.\/)?PATH\1` matches a quote, an optional `./`, the path and the same quote (`\1` refers
back to the first group).
:::

:::solution
```javascript
function fingerprint(files, hash) {
  const KEEP = new Set(["index.html", "sw.js"]);
  const renamed = new Map();                       // old path -> new path
  for (const [path, text] of Object.entries(files)) {
    if (KEEP.has(path)) continue;
    const slash = path.lastIndexOf("/");
    const dot = path.lastIndexOf(".");
    const h = hash(text);
    renamed.set(path, dot > slash ? `${path.slice(0, dot)}.${h}${path.slice(dot)}` : `${path}.${h}`);
  }

  const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const out = {};
  for (const [path, text] of Object.entries(files)) {
    if (!KEEP.has(path)) { out[renamed.get(path)] = text; continue; }
    let updated = text;
    for (const [oldPath, newPath] of renamed) {
      const pattern = new RegExp(`(["'])(\\./)?${escape(oldPath)}\\1`, "g");
      updated = updated.replace(pattern, (_, quote, dotSlash = "") => quote + dotSlash + newPath + quote);
    }
    out[path] = updated;
  }
  return out;
}
```
The work splits into two passes. The first decides every new name, so that the second can rewrite
references knowing all of them. The last dot only counts if it comes after the last slash; otherwise
a name like `v1.0/LICENSE` would be cut in the wrong place. Building each regular expression from
a path needs escaping, because `.` in `main.js` would otherwise match any character. The pattern
insists on a quote on both sides, the same quote (`\1`), so `"myjs/main.js"` and the unquoted
`js/main.js` in the paragraph are untouched; the replacement function puts back the quote and the
optional `./` it found. We fill a new object instead of changing `files`, so the caller's data
stays as it was. Real bundlers do the same in a more careful way (they parse the HTML and the
imports instead of using regular expressions, and they also rewrite references *between* hashed
files, which forces them to hash files in dependency order).
:::
:::

:::summary
- A **single-page app** loads one page and redraws with JavaScript. Split it into **ES modules**
  (`export`, `import`, `<script type="module">`) by responsibility, keep most modules pure, and
  serve the folder over HTTP even during development.
- **Routing** keeps the screen in the address so links, refresh and the back button work. Hash
  routing (`#/city/oslo` and the `hashchange` event) needs no server configuration; match patterns
  with parameters such as `/city/:name`.
- **`localStorage`** stores strings per origin: use JSON, wrap reads and writes in `try`/`catch`,
  save the user's choices rather than transient state, merge with defaults, and add a version
  number and migrations when the format changes. Never store secrets there.
- A **Progressive Web App** adds a **manifest** and a **service worker** and is served over HTTPS.
  The service worker precaches the app shell on **install**, deletes old caches on **activate**,
  and answers requests in **fetch** with a strategy: cache first for the shell, network first or
  stale-while-revalidate for data.
- Deploy the static folder to a static host, using **relative paths**. Bundlers add
  **content-hashed** file names so files can be cached for ever; bump the service worker version
  on every release, and test offline before sharing.
:::
