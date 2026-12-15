---
title: "Project: A weather dashboard that works offline"
---

This module took you from your first line of JavaScript to service workers. Now put all of it
into one app that people can really use: a weather dashboard that searches for any place on
Earth, remembers your favourite places, keeps working on a train with no signal, can be
installed on a phone's home screen, and lives at a public address you can send to a friend. It
uses every lesson: modern JavaScript (lesson 1), rendering into the DOM (2), events and the
state–render–update loop (3), promises and `async`/`await` (4), `fetch` and API etiquette (5),
and modules, routing, storage, the service worker and deployment (6). Budget two or three
weekends. Build it yourself first; a reference design is folded away at the end.

If weather does not interest you, build a **news dashboard** instead (the variant is described
after the specification). The structure, and every lead below, is the same.

## What you'll build

A single-page app, called Pocket Weather here, with three screens:

```text
┌───────────────────────────────────────┐   ┌───────────────────────────────────────┐
│ Pocket Weather            [°C|°F] [⚙] │   │ ← Oslo, Norway                    [★] │
│ ┌───────────────────────────────────┐ │   │                                       │
│ │ Search for a place…   osl         │ │   │   −3 °C   Overcast                    │
│ └───────────────────────────────────┘ │   │   Updated 14:00                       │
│   Oslo, Norway                        │   │                                       │
│   Oslomeia, Norway                    │   │   15:00  −3.4°  ☁   rain 10%          │
│                                       │   │   16:00  −4.1°  ☁   rain 10%          │
│ Favourites                            │   │   …  (next 12 hours)                  │
│   ★ Oslo        −3 °C  Overcast       │   │                                       │
│   ★ Lima        19 °C  Clear sky      │   │   Tue  −6° / −1°   Snow               │
│                                       │   │   Wed  −8° / −2°   Clear sky          │
│                                       │   │   …  (7 days)                         │
└───────────────────────────────────────┘   └───────────────────────────────────────┘
     #/                                        #/place/59.91/10.75/Oslo%2C%20Norway

  Offline?  ┌───────────────────────────────────────────────────────────────┐
            │ ⚠ You are offline. Showing the forecast saved at 14:00.        │
            └───────────────────────────────────────────────────────────────┘
```

The data comes from **Open-Meteo**, a free weather service that needs no API key and allows
requests from web pages (lesson 5's CORS). You will use two of its APIs: the **Geocoding API**,
which turns a name such as `osl` into places with coordinates, and the **Forecast API**, which
takes a latitude and longitude and returns current, hourly and daily data. Look up their
addresses and parameters in Open-Meteo's documentation; this guide names the parameters you
need. Responses look like this (shortened):

```text
{ "current": { "time": "2026-12-15T14:00", "temperature_2m": -3.0, "weather_code": 3 },
  "hourly":  { "time": ["2026-12-15T00:00", ...], "temperature_2m": [...],
               "precipitation_probability": [...], "weather_code": [...] },
  "daily":   { "time": ["2026-12-15", ...], "temperature_2m_max": [...],
               "temperature_2m_min": [...], "weather_code": [...] } }
```

The `weather_code` values are the World Meteorological Organization's weather interpretation
codes; this pure function, which you can paste into your `view.js`, turns them into words and
shows the reshaping you will do throughout the project:

```javascript run
const WEATHER = [
  [0, "Clear sky"], [1, "Mainly clear"], [2, "Partly cloudy"], [3, "Overcast"],
  [48, "Fog"], [57, "Drizzle"], [67, "Rain"], [77, "Snow"], [82, "Rain showers"],
  [86, "Snow showers"], [99, "Thunderstorm"],
];
// each entry covers every code up to its number, so 61, 63 and 65 are all "Rain"
const describe = (code) => (WEATHER.find(([max]) => code <= max) ?? [0, "Unknown"])[1];

const sample = {
  current: { time: "2026-12-15T14:00", temperature_2m: -3.0, weather_code: 3 },
  daily: {
    time: ["2026-12-15", "2026-12-16", "2026-12-17"],
    temperature_2m_max: [-1.2, -1.9, 0.4],
    temperature_2m_min: [-6.3, -8.0, -4.4],
    weather_code: [73, 0, 63],
  },
};

const days = sample.daily.time.map((date, i) => ({
  day: new Date(date + "T12:00").toLocaleDateString("en-GB", { weekday: "short" }),
  min: Math.round(sample.daily.temperature_2m_min[i]),
  max: Math.round(sample.daily.temperature_2m_max[i]),
  text: describe(sample.daily.weather_code[i]),
}));
console.log(`Now: ${sample.current.temperature_2m} °C, ${describe(sample.current.weather_code)}`);
for (const d of days) console.log(`${d.day}  ${d.min}° / ${d.max}°  ${d.text}`);
```

(The table groups the codes coarsely; Open-Meteo's documentation lists each one, with
light, moderate and heavy versions of drizzle, rain and snow, if you want finer descriptions.)

## Specification

Your app must:

1. **Search.** A search box finds places with the Geocoding API as the user types, at most one
   request per pause in typing (debounced, lesson 3), and never shows the results of an older
   search over a newer one (lesson 5). Fewer than 2 characters shows no results. Choosing a
   result opens that place.
2. **Forecast.** A place screen shows the current temperature and conditions, the time the data
   is for, the next 12 hours (time, temperature, conditions, chance of rain) and 7 days (minimum,
   maximum, conditions).
3. **Units.** A switch chooses °C or °F (the Forecast API's `temperature_unit` parameter) and
   is remembered.
4. **Favourites.** A star on the place screen adds or removes the place; the home screen lists
   favourites with their current temperature, each loaded in parallel (lesson 4), and a failure
   for one favourite must not blank the others.
5. **Addresses.** Every screen has its own address (hash routing), so refresh, the back button
   and sharing a link to a place all work, even for a place that is not a favourite. Unknown
   addresses show a friendly "not found" screen with a link home.
6. **Honest states.** Every request shows a loading state; every failure shows a clear message
   and a "Try again" button; requests that take longer than 8 seconds give up.
7. **Persistence.** Favourites and units survive a refresh and a browser restart
   (`localStorage`, with a version number in the saved data). Nothing transient is saved.
8. **Offline.** After one visit online, the app opens with no network, and a place you have
   viewed shows its last forecast with a clear notice and the time it was saved.
9. **Installable.** A web app manifest with a name, colours and icons of 192 and 512 pixels, and
   a service worker, so that browsers offer to install it.
10. **Deployed.** The app is on a static host over HTTPS, at an address that works when you
    share it, and the deployed copy passes the test plan below.
11. **Safe and accessible.** Place names from the API are inserted with `textContent` or escaped
    (lesson 2), never as raw HTML; every control is a real `<button>`, link or labelled `<input>`,
    usable with the keyboard alone.

**The news variant.** Replace the Forecast API with a news source that allows browser requests
and needs no secret key; the official **Hacker News API** is a good choice (it returns lists of
story ids, then one JSON object per story, which is excellent practice for lesson 4's
concurrency limit). Search becomes a filter over loaded headlines, favourites become saved
stories, and requirement 8 becomes "the last loaded front page and every saved story can be read
offline". Use stale-while-revalidate for the front page.

## Leads

**First step.** Create the folder from lesson 6 with an `index.html` that loads
`./js/main.js` as a module, and a `main.js` that only does
`document.querySelector("#app").textContent = "It works";`. Serve it with
`python3 -m http.server 8000`, open `localhost:8000`, and keep the developer tools open (Console
and Network panels) for the whole project. Then grow the app one milestone at a time, checking it
in the browser after each, exactly as in prog-110 and prog-115: never write the whole thing and
then test it.

### Milestone 1: render a saved sample

Before touching the network, save one real response from the Forecast API in a file (open the
API address with your parameters in a browser tab and save the JSON) and make the place screen
draw it perfectly.

:::hint
Write `view.js` as **pure** functions from data to HTML strings or DOM nodes (lesson 2), such as
`renderPlace(place, forecast, units)`. Write the reshaping as separate pure functions, such as
`nextHours(forecast, 12)` and `days(forecast)` (lesson 5's worked example), so you can test them
in Node. Import the sample with `const sample = await (await fetch("./sample.json")).json();`:
it is a request to your own server, so it works under `localhost`. A good sign of progress: you
can restyle the page for an hour without touching any logic.
:::

### Milestone 2: a real forecast

Replace the sample with a live request for one fixed place, with a loading state and an error
state.

:::hint
Put lesson 5's `getJSON` helper in `api.js`, with its `response.ok` check, and build the address
with `URL` and `searchParams` (`latitude`, `longitude`, `current`, `hourly`, `daily`,
`temperature_unit`, and `timezone=auto` so times are local to the place). For the time limit,
pass `signal: AbortSignal.timeout(8000)` to `fetch`. Test the error state on purpose: misspell a
parameter (the API answers 400 with a JSON `reason`), and use the Network panel's "Offline"
option.
:::

### Milestone 3: state, actions and routing

Introduce a single state object, a reducer and hash routing, so that `#/` and
`#/place/<lat>/<lon>/<name>` show the right screens.

:::hint
A state shape that works: `{ route, units, favourites, search: { query, status, results },
place: { status, data, error, savedAt } }`, with `status` one of `"idle"`, `"loading"`, `"ok"`,
`"error"` (lesson 5). Every change goes through `dispatch(action)`, which runs the reducer, then
renders (lesson 3). Navigation is just a link: `<a href="#/place/59.91/10.75/Oslo">`. In the
`hashchange` handler, resolve the route (lesson 6's router), dispatch `navigate`, and if the
route is a place, start loading its forecast. Put the name in the address with
`encodeURIComponent`, and read the coordinates back with `Number(...)`.
:::

### Milestone 4: search as you type

Add the search box, using the Geocoding API's `name` and `count` parameters.

:::hint
Combine lesson 3's `debounce` (about 300 ms) with lesson 5's `latestOnly` (or an
`AbortController` you abort on each new search). When there are no matches the API omits the
`results` key, so use `data.results ?? []`. Display each result as a link to its place address;
event delegation (lesson 3) on the results list is unnecessary when the results are links, which
is one reason links are better than click handlers here: they also work with the keyboard and
"open in new tab" for free.
:::

### Milestone 5: favourites and settings that persist

Add the star button, the units switch and the favourites list on the home screen.

:::hint
Save with a `storage.js` module that stores `{ version: 1, favourites, units }` under one key,
loads with `try`/`catch` and defaults (lesson 6's worked example), and is called after every
dispatch that changes those fields. Store each favourite as `{ name, lat, lon }`, not just a name:
names are ambiguous (there are several places called Paris). Load the favourites' current
conditions with `Promise.allSettled` so that one failure shows "unavailable" on its own row only.
If you have many favourites, lesson 4's `mapLimit` keeps the number of simultaneous requests
polite.
:::

### Milestone 6: offline and installable

Add `manifest.webmanifest`, icons and `sw.js`, and make the place screen show saved data when
the network fails.

:::hint
Start from lesson 6's service worker: precache the app shell (cache first) and use network first
for requests to the API's origin. To show "saved at 14:00", the page needs to know it got old data.
The simplest way: in `api.js`, after every successful forecast, save it in `localStorage` under a
key made from the coordinates and units, with the time; when a forecast request fails, look there
before showing an error, and set `savedAt` in the state. (Then the service worker only needs to
make the *app* load offline.) In Chrome's Application panel, tick "Update on reload" while
developing, or you will keep seeing old code; use "Clear site data" when confused.
:::

### Milestone 7: deploy

Publish the folder to a static host (GitHub Pages, Netlify or Cloudflare Pages), then run the
test plan on the deployed copy, on a real phone as well as a computer.

:::hint
The classic failures are lesson 6's: absolute paths (`/js/main.js`) that break in a sub-folder,
a `start_url` or service worker list that does the same, and a stale service worker from your
local testing. Use relative paths everywhere, and bump `VERSION` in `sw.js` with every release. A
deep link such as `#/place/...` needs no server configuration because the part after `#` never
reaches the server.
:::

## How to test

**Unit tests for the pure parts.** Your reducer, router, reshaping functions, weather-code
descriptions and storage functions (given a `memoryStorage()` stand-in) can be tested without a
browser, with Node's built-in test runner. Name the file `test/view.test.js`, import your module,
and run `node --test`:

```javascript
// test/view.test.js
import { test } from "node:test";
import assert from "node:assert/strict";
import { describe, nextHours } from "../js/view.js";

test("weather codes", () => {
  assert.equal(describe(0), "Clear sky");
  assert.equal(describe(63), "Rain");
});

test("next hours starts at the current hour and stops at the end of the data", () => {
  const f = { current: { time: "2026-12-15T22:00" },
              hourly: { time: ["2026-12-15T22:00", "2026-12-15T23:00"], temperature_2m: [1, 2],
                        precipitation_probability: [0, 5], weather_code: [0, 3] } };
  assert.equal(nextHours(f, 12).length, 2);
});
```

(Node treats `.js` files as ES modules when your folder has a `package.json` containing
`"type": "module"`.)

**A test plan for the whole app.** Work through it in the browser, then again on the deployed
copy.

| Test | How | Expected |
|---|---|---|
| Search | type `osl` slowly, then quickly | results for `osl`; one request per pause (Network panel) |
| Stale results | in Network, throttle to "Slow 3G"; type `par`, pause, type `is` | only Paris-like results, never `par`'s |
| No matches | `xqzzq` | "No places found", no error |
| Short query | `o` | no request, no results |
| Forecast | choose Oslo | current, 12 hours, 7 days; times local to Oslo |
| Units | switch to °F, refresh | °F everywhere, still °F after the refresh |
| Favourites | star two places, restart the browser | both still listed, with temperatures |
| One failure | block the API for one request (Network panel, "Block request URL") | that row says unavailable, others fine |
| Deep link | copy a place address into a new tab | that place opens directly |
| Back button | home, place, back | returns home |
| Not found | `#/nowhere` | friendly not-found screen |
| Error state | go offline, open a place never visited | clear message and "Try again" |
| Offline | visit Oslo, go offline, reload, open Oslo | app loads; Oslo shows "saved at …" |
| Escaping | a place named `<b>Test</b>` (call your render function with it) | shown as text, not bold |
| Keyboard | unplug the mouse | search, choose, star and switch units with Tab and Enter |
| Install | the browser's install option | the app opens in its own window with its icon |
| Update | change a colour, bump `VERSION`, deploy, reopen twice | the new colour appears |

The "stale results" and "offline" rows catch the two hardest bugs of the project: a slow old
search overwriting a new one, and an app that works offline only on the developer's machine.

## Stretch goals

* **A temperature chart.** Draw the next 24 hours as an SVG line chart from your data (an SVG
  `<polyline>` whose points you compute), with the axes labelled. Add a text summary for
  screen-reader users, such as "Warmest at 15:00, 4 °C".
* **"Use my location".** The Geolocation API (`navigator.geolocation.getCurrentPosition`) asks
  the user's permission and gives coordinates. Wrap its callbacks in a promise (lesson 4's
  `promisify` idea) and handle the user saying no.
* **Dark mode.** Follow the system setting with the CSS media query `prefers-color-scheme`, and
  let a setting override it with a class on the root element (lesson 2's opening example).
* **Proper dates and numbers.** Format times and days with `Intl.DateTimeFormat` and
  temperatures with `Intl.NumberFormat` in the user's language (`navigator.language`).
* **Stale-while-revalidate favourites.** Show the saved temperatures on the home screen at once,
  then update them as fresh data arrives, with a subtle "updated" animation.
* **Continuous integration.** Put the project in a repository and have a workflow (for example
  GitHub Actions) run `node --test` on every push and deploy only when the tests pass.
* **Content hashes.** Add a small build script, based on lesson 6's `fingerprint` exercise, that
  writes a `dist/` folder with hashed file names and the service worker's list filled in
  automatically, so you never forget a file again.

:::challenge Build your own
Once your dashboard is live, here are bigger directions, each with a concrete way in. Several
reach the frontier of current research and practice on the web platform.

1. **Local-first sync.** Your favourites live in one browser. Sync them between a phone and a
   laptop *without* making a server the owner of the data. *Lead:* read Martin Kleppmann, Adam
   Wiggins, Peter van Hardenberg and Mark McGranaghan, *Local-first software: you own your data, in
   spite of the cloud* (Onward! 2019), then learn about **CRDTs** (conflict-free replicated data
   types), data structures whose copies can be edited independently and always merge to the same
   result. The libraries **Automerge** and **Yjs** implement them in JavaScript. *First milestone:*
   implement an **observed-remove set** (each addition gets a unique tag; a removal removes the
   tags it has seen) for favourites, and sync two tabs of your app through the browser's
   `BroadcastChannel` API, checking that adding in one tab while removing in the other ends the
   same in both.
2. **Beat the forecast at one thing.** *Lead:* Open-Meteo also has a **Historical Weather API**
   with decades of hourly data. Download a few years for your town and build the simplest
   honest baseline, **persistence** ("tomorrow's maximum equals today's"), then a linear
   regression on the last few days (Python with pandas is fine for this part, prog-115 style).
   Compare both with the stored forecasts using mean absolute error. For the state of the art,
   read Remi Lam and colleagues, *Learning skillful medium-range global weather forecasting*
   (Science, 2023), which describes **GraphCast**. *First milestone:* a table of mean absolute
   error for persistence, your regression and the official forecast, for one-day-ahead maximum
   temperature over a whole year.
3. **Fast on a slow phone.** *Lead:* Google's **Core Web Vitals** measure loading (Largest
   Contentful Paint), responsiveness (Interaction to Next Paint) and visual stability (Cumulative
   Layout Shift). Measure your app with Lighthouse and with the **web-vitals** JavaScript library,
   on a throttled connection and a throttled CPU. *First milestone:* record the three numbers
   before and after two changes of your choice (for example inlining the critical CSS, and
   showing saved favourites before any request), and explain each change's effect.
4. **Charts everyone can read.** *Lead:* read Alan Lundgard and Arvind Satyanarayan, *Accessible
   Visualization via Natural Language Descriptions: A Four-Level Model of Semantic Content* (IEEE
   VIS 2021), which classifies what a description of a chart can say, from its axes up to the
   trends and their explanation. *First milestone:* generate descriptions at the first three
   levels automatically from your forecast data (for example "Temperatures rise from −6 °C at 03:00
   to −1 °C at 14:00, then fall"), and test them with a screen reader such as NVDA or VoiceOver.
5. **Heavy computation off the main thread.** *Lead:* lesson 4 mentioned **Web Workers**. Move
   a deliberately heavy task, such as smoothing a year of hourly history or computing the
   statistics of the second idea, into a worker, and talk to it with `postMessage`. Then try
   **WebAssembly**: compile the same routine from C or Rust (the Emscripten and wasm-pack tools)
   and compare speeds. *First milestone:* a page that stays responsive (keeps animating a
   spinner) while computing, with timings for plain JavaScript on the main thread, in a worker,
   and in WebAssembly.
:::

## Reference design

Only open this after you have a working app of your own. It shows one way to organise the
whole project, with the key code of each module; the HTML templates and CSS are left to you.
Compare the structure with yours rather than the details.

:::solution Show a reference design
**Files and responsibilities**

| File | Responsibility | Pure? |
|---|---|---|
| `index.html` | the shell: header, `<main id="app">`, the manifest link, the module script | n/a |
| `js/state.js` | `initialState`, `reducer(state, action)` | yes |
| `js/router.js` | `resolveRoute(hash)`, `placeHref(place)` | yes |
| `js/weather.js` | `describe(code)`, `nextHours`, `days`: reshaping API data | yes |
| `js/view.js` | `render(state)`: returns the HTML for the current screen, escaping all text | yes |
| `js/api.js` | `searchPlaces(query, signal)`, `getForecast(place, units)` with saved fallback | no |
| `js/storage.js` | `loadSettings()`, `saveSettings(state)`, `saveForecast`, `loadForecast` | no |
| `js/main.js` | creates the store, wires events, routing and the service worker | no |
| `sw.js` | precache the shell; cache first for own files, network first for the API | no |

**State and actions**

```javascript
// js/state.js
export const initialState = {
  route: { screen: "home", params: {} },
  units: "celsius",
  favourites: [],                      // [{ name, lat, lon }]
  search: { query: "", status: "idle", results: [] },
  place: { status: "idle", data: null, error: null, savedAt: null },
  favWeather: {},                      // "lat,lon" -> current conditions, or null if unavailable
};

const same = (a, b) => a.lat === b.lat && a.lon === b.lon;

export function reducer(state, action) {
  switch (action.type) {
    case "navigate":
      return { ...state, route: action.route };
    case "setUnits":
      return { ...state, units: action.units };
    case "toggleFavourite": {
      const has = state.favourites.some((f) => same(f, action.place));
      const favourites = has
        ? state.favourites.filter((f) => !same(f, action.place))
        : [...state.favourites, action.place];
      return { ...state, favourites };
    }
    case "searchStart":
      return { ...state, search: { query: action.query, status: "loading", results: [] } };
    case "searchDone":
      return { ...state, search: { ...state.search, status: "ok", results: action.results } };
    case "searchFailed":
      return { ...state, search: { ...state.search, status: "error", results: [] } };
    case "placeLoading":
      return { ...state, place: { status: "loading", data: null, error: null, savedAt: null } };
    case "placeLoaded":
      return { ...state, place: { status: "ok", data: action.data, error: null, savedAt: action.savedAt } };
    case "placeFailed":
      return { ...state, place: { status: "error", data: null, error: action.message, savedAt: null } };
    case "favWeather":
      return { ...state, favWeather: action.weather };
    default:
      return state;
  }
}
```

**The API module, with the saved fallback**

```javascript
// js/api.js
import { saveForecast, loadForecast } from "./storage.js";

const GEOCODING_URL = "...";   // the Geocoding API's search address, from Open-Meteo's documentation
const FORECAST_URL = "...";    // the Forecast API's address

async function getJSON(url, signal) {
  const response = await fetch(url, { signal });
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(body?.reason ?? `HTTP ${response.status}`);
  return body;
}

export async function searchPlaces(query, signal) {
  const url = new URL(GEOCODING_URL);
  url.search = new URLSearchParams({ name: query, count: 8, language: "en" });
  const data = await getJSON(url, signal);
  return (data.results ?? []).map((r) => ({
    name: [r.name, r.admin1, r.country].filter(Boolean).join(", "),
    lat: Number(r.latitude.toFixed(2)),
    lon: Number(r.longitude.toFixed(2)),
  }));
}

export async function getForecast(place, units) {
  const url = new URL(FORECAST_URL);
  url.search = new URLSearchParams({
    latitude: place.lat, longitude: place.lon, timezone: "auto", forecast_days: 7,
    temperature_unit: units,
    current: "temperature_2m,weather_code",
    hourly: "temperature_2m,precipitation_probability,weather_code",
    daily: "temperature_2m_max,temperature_2m_min,weather_code",
  });
  const key = `${place.lat},${place.lon},${units}`;
  try {
    const data = await getJSON(url, AbortSignal.timeout(8000));
    saveForecast(key, data);
    return { data, savedAt: null };                  // fresh
  } catch (err) {
    const saved = loadForecast(key);                 // { data, time } or null
    if (saved) return { data: saved.data, savedAt: saved.time };
    throw err;
  }
}
```

**Wiring it together**

```javascript
// js/main.js
import { initialState, reducer } from "./state.js";
import { render } from "./view.js";
import { resolveRoute } from "./router.js";
import { searchPlaces, getForecast } from "./api.js";
import { loadSettings, saveSettings } from "./storage.js";

const app = document.querySelector("#app");
let state = { ...initialState, ...loadSettings() };      // favourites and units only

function dispatch(action) {
  state = reducer(state, action);
  saveSettings(state);                                    // saves just { version, favourites, units }
  app.innerHTML = render(state);                          // render escapes every piece of text
}

async function openPlace(place) {
  dispatch({ type: "placeLoading" });
  try {
    const { data, savedAt } = await getForecast(place, state.units);
    const now = state.route.params;                         // still on the same place?
    if (now.lat === place.lat && now.lon === place.lon) dispatch({ type: "placeLoaded", data, savedAt });
  } catch (err) {
    dispatch({ type: "placeFailed", message: navigator.onLine ? err.message : "You are offline." });
  }
}

async function refreshFavourites() {
  const favs = state.favourites;                          // the list as it is now
  const results = await Promise.allSettled(favs.map((p) => getForecast(p, state.units)));
  const weather = {};
  favs.forEach((p, i) => {
    const r = results[i];
    weather[`${p.lat},${p.lon}`] = r.status === "fulfilled" ? r.value.data.current : null;
  });
  dispatch({ type: "favWeather", weather });              // one failure only blanks its own row
}

function onRoute() {
  const route = resolveRoute(location.hash);
  dispatch({ type: "navigate", route });
  if (route.screen === "place") openPlace(route.params);  // params: { lat, lon, name }
  if (route.screen === "home") refreshFavourites();
}

let controller = null;
const search = debounce(async (query) => {
  controller?.abort();
  if (query.length < 2) return dispatch({ type: "searchDone", results: [] });
  controller = new AbortController();
  dispatch({ type: "searchStart", query });
  try {
    dispatch({ type: "searchDone", results: await searchPlaces(query, controller.signal) });
  } catch (err) {
    if (err.name !== "AbortError") dispatch({ type: "searchFailed" });
  }
}, 300);

// The search box lives in the header, outside #app, so re-rendering never replaces it.
document.querySelector("#search").addEventListener("input", (e) => search(e.target.value.trim()));

// One click listener for everything inside #app: event delegation (lesson 3).
app.addEventListener("click", (e) => {
  const button = e.target.closest("button[data-action]");
  if (!button) return;
  const { action } = button.dataset;
  if (action === "star") dispatch({ type: "toggleFavourite", place: state.route.params });
  if (action === "units") { dispatch({ type: "setUnits", units: button.value }); onRoute(); }
  if (action === "retry") onRoute();
});

window.addEventListener("hashchange", onRoute);
onRoute();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("./sw.js");

function debounce(fn, ms) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}
```

How it fits together:

* Only `main.js`, `api.js` and `storage.js` touch the outside world; everything else is pure and
  tested with `node --test`.
* `render` replaces the whole screen on each dispatch, which is simple and fast enough here, but
  it would also replace the search box you are typing in, losing the cursor. So the search box
  sits in the header, outside `#app`, and only its results are rendered. This is lesson 2's
  aside about rebuilding everything, met in practice.
* `openPlace` checks that the user is still on the same place before showing the result: the
  same stale-response problem as in search, solved here by comparing with the current route
  rather than aborting.
* The home screen fetches each favourite with `Promise.allSettled`, so one failure shows
  "unavailable" on its own row. (Asking the Forecast API for `current` only would make these
  requests smaller.)
* The forecast fallback lives in `api.js`, so the view only needs `savedAt` to decide whether
  to show the offline notice; the service worker's job is just to make the shell load.
* Settings are saved after every dispatch. `saveSettings` writes only the persistent fields, so
  saving often is cheap and transient state never reaches storage.
:::
