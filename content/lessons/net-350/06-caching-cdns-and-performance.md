---
title: "Caching, CDNs and performance"
minutes: 95
objectives:
  - "Measure latency with percentiles and explain why tail latency dominates large systems"
  - "Apply HTTP caching rules: freshness, validation, Cache-Control directives and Vary"
  - "Implement and evaluate cache replacement policies such as LRU on realistic workloads"
  - "Explain how CDNs and load balancers work, including anycast, request coalescing, power of two choices and consistent hashing"
  - "Protect a service with rate limiting, load shedding and retries with backoff and jitter"
---

A small charity's website is mentioned on the evening news. Within a minute, two hundred thousand
people open the same page. Its one server, which normally serves twenty visitors an hour, collapses,
and the donations the news was meant to bring never arrive. Had the page been behind a **content
delivery network**, nearly all of those requests would have been answered by servers a few
milliseconds from each viewer, from copies of the same page, and the origin server would have seen a
few dozen requests. This lesson is about the techniques that make that possible, and about
performance more generally: how to measure it honestly, how HTTP caching works in detail, how caches
choose what to keep, how CDNs and load balancers spread work, and how a service protects itself when
demand exceeds what it can do.

## Where the time goes: measuring latency

Before optimising anything, measure. For a network service the key measurement is the distribution
of latencies, and the key mistake is to summarise it with an average. Latency distributions have long
**tails**: most requests are fast, a few are very slow (a garbage-collection pause, a lost packet and
a retransmission timeout, a cold cache, a busy neighbour on the same machine). The average hides the
tail; **percentiles** show it. The $p$-th percentile is the value below which $p\%$ of measurements
fall: p50 is the median, and p99 is the latency that 1 request in 100 exceeds.

```python run
import random

rng = random.Random(42)
latencies = []
for _ in range(10_000):
    t = rng.lognormvariate(3.0, 0.4)         # typical requests: about 20 ms
    if rng.random() < 0.02:
        t += rng.uniform(200, 1000)          # 2% hit a slow path: a pause, a retransmission...
    latencies.append(t)

def percentile(values, p):
    s = sorted(values)
    k = max(0, -(-p * len(s) // 100) - 1)    # nearest-rank method: ceil(p/100 * n), 1-based
    return s[int(k)]

print(f"mean {sum(latencies)/len(latencies):6.1f} ms")
for p in (50, 90, 99, 99.9):
    print(f"p{p:<5} {percentile(latencies, p):6.1f} ms")
```

The mean (about 35 ms) describes no actual request: the median user waits about 20 ms, while 1 in
100 waits well over half a second. Service-level objectives are therefore written as percentiles:
"99% of requests complete within 300 ms".

The tail matters more as systems grow, because of **fan-out**. A web page that needs answers from 100
back-end servers is as slow as the *slowest* of them. If each server is slow just 1% of the time, the
chance that at least one of 100 is slow is $1 - 0.99^{100} \approx 63\%$. Jeff Dean and Luiz André
Barroso's article "The Tail at Scale" (2013) made this point famous: in a large system, the rare slow
case becomes the common case.

```python run
for servers in (1, 10, 100, 1000):
    p_slow = 1 - 0.99 ** servers
    print(f"fan-out to {servers:4d} servers: {p_slow:6.1%} of requests hit a 1-in-100 slow server")
```

The rest of the lesson is largely about two ways to cut latency and load: answer from somewhere
closer and cheaper (caching), and spread the work so that no server becomes the slow one (load
balancing).

## HTTP caching semantics

A **cache** keeps copies of responses so that later requests can be answered without going back to
the **origin** server. HTTP distinguishes **private caches** (your browser's, for one user) and
**shared caches** (proxies, CDNs, reverse proxies in front of the origin, serving many users). RFC
9111 (2022) defines the rules. Two ideas carry most of the weight: **freshness** (how long a stored
response can be used without asking the origin) and **validation** (asking the origin cheaply whether
a stale copy is still good).

The origin controls caching with the `Cache-Control` response header:

| Directive | Meaning |
|---|---|
| `max-age=N` | fresh for N seconds after it was generated |
| `s-maxage=N` | like `max-age`, but for shared caches only; overrides `max-age` there |
| `no-store` | do not store this response anywhere (sensitive data) |
| `no-cache` | may store, but must revalidate with the origin before every use |
| `private` | only a private cache (the browser) may store it; shared caches must not |
| `public` | any cache may store it, even if it would not normally be cacheable |
| `must-revalidate` | once stale, never serve it without successful revalidation |
| `stale-while-revalidate=N` | for N seconds after it goes stale, it may be served while the cache revalidates in the background |
| `immutable` | the content will never change during its freshness lifetime: do not revalidate even on reload |

A response's **freshness lifetime** comes from `s-maxage` (in a shared cache), else `max-age`, else
`Expires` minus `Date`; if there is none of these, caches may use a **heuristic**, typically 10% of
the time since `Last-Modified`. Its **age** is how long ago the origin generated it (a cache adds the
`Age` header it received to the time the response has spent in the cache itself). It is **fresh**
while age is less than the freshness lifetime.

When a stored response is stale, the cache **revalidates**: it sends a **conditional request**
with the validators it stored, `If-None-Match: "<etag>"` and/or `If-Modified-Since: <date>`. If the
resource has not changed, the origin replies `304 Not Modified` with no body, and the cache marks its
copy fresh again. A 304 is a few hundred bytes instead of perhaps megabytes.

Finally, the **cache key** is normally the method and URL. But if the response depends on a request
header (for example a compressed or an uncompressed body, chosen by `Accept-Encoding`), the origin
must say so with `Vary: Accept-Encoding`, and the cache must then store a separate copy for each value
of that header. Forgetting `Vary` is how a cache ends up serving gzip bytes to a client that cannot
decompress them, or one user's language to another.

A widely used strategy for static files such as scripts, styles and images: put a hash of the content
in the file name (`app.3f9a1c.js`) and serve it with `Cache-Control: public, max-age=31536000,
immutable`. The file can then be cached for a year, because a new version gets a new name. The HTML
page that refers to it uses a short lifetime or `no-cache` with an ETag, so users pick up new
versions at once.

:::example A shared cache, traced
**Problem.** Build a small shared cache in front of an origin, honouring `max-age`, `s-maxage`,
`no-store`, `private`, ETag revalidation and `Vary`, with a virtual clock. Trace a sequence of requests
and count how many reach the origin and how many bytes they carry.

**Plan.** Store entries under a key made of the URL plus the values of the request headers named in
`Vary`. On a request, look up the entry: if fresh, it is a HIT; if stale with an ETag, send a
conditional request and, on 304, refresh the entry (REVALIDATED); otherwise fetch (MISS) and store if
allowed.

**Solution.**

```python run
def parse_cc(value):
    out = {}
    for part in value.split(","):
        name, _, arg = part.strip().partition("=")
        if name:
            out[name.lower()] = int(arg) if arg.isdigit() else True
    return out

class Origin:
    def __init__(self):
        self.calls, self.bytes = 0, 0
        self.pages = {"/news": ("v1", "public, max-age=60, s-maxage=30"),
                      "/account": ("v1", "private, max-age=600"),
                      "/logo.png": ("v1", "public, max-age=31536000, immutable")}
    def handle(self, url, headers):
        self.calls += 1
        version, cc = self.pages[url]
        etag = f'"{url}-{version}"'
        if headers.get("if-none-match") == etag:
            return 304, {"etag": etag, "cache-control": cc}, b""
        lang = headers.get("accept-language", "en")
        body = f"{url} {version} in {lang} ".encode() * 50
        self.bytes += len(body)
        return 200, {"etag": etag, "cache-control": cc, "vary": "Accept-Language"}, body

class SharedCache:
    def __init__(self, origin):
        self.origin, self.store, self.now = origin, {}, 0
    def key(self, url, req_headers, vary):
        names = [h.strip().lower() for h in vary.split(",") if h.strip()]
        return (url,) + tuple(req_headers.get(n, "") for n in names)
    def lifetime(self, cc):
        return cc.get("s-maxage", cc.get("max-age", 0))
    def get(self, url, req):
        vary = self.store.get(("vary", url), "")
        entry = self.store.get(self.key(url, req, vary))
        if entry:
            status, headers, body, stored_at = entry
            cc = parse_cc(headers["cache-control"])
            if self.now - stored_at < self.lifetime(cc):
                return "HIT", body
            s, h, _ = self.origin.handle(url, dict(req, **{"if-none-match": headers["etag"]}))
            if s == 304:
                self.store[self.key(url, req, vary)] = (status, headers, body, self.now)
                return "REVALIDATED", body
        status, headers, body = self.origin.handle(url, req)
        cc = parse_cc(headers.get("cache-control", ""))
        if status == 200 and not cc.get("no-store") and not cc.get("private"):
            vary = headers.get("vary", "")
            self.store[("vary", url)] = vary
            self.store[self.key(url, req, vary)] = (status, headers, body, self.now)
        return "MISS", body

origin = Origin()
cache = SharedCache(origin)
script = [(0, "/news", "en"), (5, "/news", "en"), (10, "/news", "ar"), (12, "/news", "ar"),
          (40, "/news", "en"), (45, "/news", "en"), (50, "/account", "en"), (55, "/account", "en"),
          (60, "/logo.png", "en"), (5000, "/logo.png", "ar")]
for t, url, lang in script:
    cache.now = t
    outcome, body = cache.get(url, {"accept-language": lang})
    print(f"t={t:5d}s {url:10s} {lang}: {outcome:11s} origin calls so far {origin.calls}")
print(f"{len(script)} requests, {origin.calls} reached the origin, {origin.bytes} body bytes from it")
```

**Check.** The second English request for `/news` is a HIT. The Arabic one is a MISS because `Vary:
Accept-Language` gives it its own key. At 40 s the English copy is older than `s-maxage=30` (the
shared-cache lifetime wins over `max-age=60`), so the cache revalidates and gets a 304 with no body;
the copy is then fresh again for the request at 45 s. `/account` is `private`, so the shared cache
never stores it and both requests go to the origin. And the logo's Arabic request at 5,000 s is a miss
only because of `Vary` (our origin varies every page by language, which is wasteful for an image: a
real origin would send `Vary` only on responses that truly differ). A real cache also handles
`no-cache`, `must-revalidate`, `Age`, `Expires`, heuristic freshness and much more; exercise 6 adds
some of these.
:::

## What to keep: cache replacement

A cache has limited space, so when it is full and a new object arrives, it must **evict** something.
The best possible policy evicts the object that will next be requested furthest in the future
(Bélády's algorithm, 1966), but that requires knowing the future. Practical policies predict it from
the past:

* **FIFO**: evict the oldest insertion.
* **LRU** (least recently used): evict the object whose last use is oldest. It adapts to changing
  popularity and is cheap: a hash table plus a doubly linked list, or in Python an `OrderedDict`.
* **LFU** (least frequently used): evict the object with the fewest uses; good for stable
  popularity, slow to forget yesterday's hits.
* Modern caches use refinements such as segmented LRU, ARC, TinyLFU and SIEVE, which resist one-off
  scans that would flush an LRU cache of its useful content.

Web request popularity is famously skewed: it roughly follows a **Zipf distribution**, where the
$k$-th most popular object is requested with probability proportional to $1/k^s$, with $s$ near 1.
A few objects get most of the requests, so even a small cache catches a large fraction of them.
Here is LRU against FIFO on a Zipf workload:

```python run
import random
from collections import OrderedDict, deque

def zipf_requests(n_objects, n_requests, s, seed):
    rng = random.Random(seed)
    weights = [1 / (k ** s) for k in range(1, n_objects + 1)]
    return rng.choices(range(n_objects), weights=weights, k=n_requests)

def hit_ratio_lru(requests, size):
    cache, hits = OrderedDict(), 0
    for r in requests:
        if r in cache:
            hits += 1
            cache.move_to_end(r)             # now the most recently used
        else:
            cache[r] = True
            if len(cache) > size:
                cache.popitem(last=False)    # evict the least recently used
    return hits / len(requests)

def hit_ratio_fifo(requests, size):
    cache, order, hits = set(), deque(), 0
    for r in requests:
        if r in cache:
            hits += 1
        else:
            cache.add(r)
            order.append(r)
            if len(cache) > size:
                cache.discard(order.popleft())
    return hits / len(requests)

reqs = zipf_requests(n_objects=10_000, n_requests=50_000, s=1.0, seed=1)
print("cache size   LRU hit ratio   FIFO hit ratio")
for size in (10, 100, 500, 1000, 5000):
    print(f"{size:10d}   {hit_ratio_lru(reqs, size):13.1%}   {hit_ratio_fifo(reqs, size):14.1%}")
```

A cache holding 1% of the objects answers roughly 40% of the requests, and 10% of the objects
answers well over half. Each doubling of the cache adds a roughly constant amount to the hit ratio,
a signature of Zipf workloads. The value of a cache is best measured by what it removes from the
origin: at a 95% hit ratio the origin sees one request in twenty; pushing it to 99% divides the
origin's load by another factor of five.

## Content delivery networks

A **CDN** is a large shared cache distributed around the world: many **points of presence** (PoPs),
each a cluster of caching servers in a data centre close to users and well connected to their ISPs.
Large CDNs have hundreds of PoPs. Users talk to a nearby PoP, which answers from its cache or fetches
from the origin. A CDN improves latency in three ways: content comes from tens of kilometres away
instead of thousands; TCP and TLS handshakes complete over a short round trip; and the CDN keeps warm,
long-lived connections from its PoPs to the origin, so even uncacheable requests travel faster.

How does a user reach the *nearest* PoP? Two techniques:

* **DNS steering**: the CDN's DNS server answers each query with the address of a PoP near the
  resolver that asked (or near the client, if the resolver passes on part of its address using the
  EDNS Client Subnet extension).
* **Anycast**: every PoP announces the *same* IP address prefix with BGP (net-250, lesson 6), and the
  internet's routing delivers each packet to the topologically nearest one. Anycast also absorbs
  denial-of-service floods, which are spread over every PoP instead of hitting one.

Behind the edge, CDNs add layers to protect the origin:

* **Tiered caching** (an **origin shield**): edge PoPs that miss ask a regional parent cache rather
  than the origin, so the origin sees at most one request per parent instead of one per PoP.
* **Request coalescing** (collapsed forwarding): when many requests for the same missing object
  arrive at once, the cache sends *one* request to the origin and makes the others wait for its
  answer. Without it, an expiring popular object causes a **cache stampede** (or **thundering
  herd**): every request in the gap between expiry and refill goes to the origin at once.
* **Purging**: an API to remove an object from every PoP within seconds when it changes, so content
  can have long lifetimes and still be corrected quickly.

```python run
import random

def stampede(requests_per_second, fetch_time, coalesce, seed=0):
    """A popular object expires at t=0; how many requests reach the origin before it is cached again?"""
    rng = random.Random(seed)
    t, arrivals = 0.0, []
    while t < fetch_time:
        t += rng.expovariate(requests_per_second)
        arrivals.append(t)
    in_flight_until = None
    origin_requests = 0
    for a in arrivals:
        if in_flight_until is not None and a < in_flight_until and coalesce:
            continue                      # wait for the fetch already in progress
        if in_flight_until is not None and a >= in_flight_until:
            break                         # the object is cached again
        origin_requests += 1
        if in_flight_until is None:
            in_flight_until = a + fetch_time
    return origin_requests

for rps in (100, 1_000, 10_000):
    print(f"{rps:6d} req/s, 300 ms origin fetch: "
          f"{stampede(rps, 0.3, coalesce=False):5d} origin requests without coalescing, "
          f"{stampede(rps, 0.3, coalesce=True)} with")
```

At 10,000 requests per second, an origin that takes 300 ms to produce a page receives about 3,000
simultaneous requests every time the page expires, which is often what pushes it over the edge. With
coalescing it receives one. (`stale-while-revalidate` attacks the same problem from the other side:
keep serving the old copy while a single refresh happens in the background.)

## Load balancing

Behind a CDN, or in front of any service with more than one server, a **load balancer** spreads
requests across a pool of **backends**. A **layer-4** balancer works on TCP or UDP connections and
forwards packets without looking inside them, which is fast and protocol-agnostic. A **layer-7**
balancer terminates the connection (and usually TLS) and routes individual HTTP requests, so it can
route by path, retry failed requests, and balance HTTP/2 streams. Either way, it performs **health
checks** and stops sending traffic to backends that fail them.

The balancing policy matters most when requests vary in cost:

* **Round robin**: each backend in turn. Simple, but blind to how busy each one is.
* **Least connections** (or least outstanding requests): send to the backend with the fewest active
  requests. Good, but needs up-to-date global knowledge, which many independent balancers do not have.
* **Random**: surprisingly bad at scale; some backends get unlucky streaks.
* **Power of two choices**: pick *two* backends at random and send to the less loaded of the two. This
  tiny change has a dramatic effect, analysed by Michael Mitzenmacher in the 1990s: with $n$ backends
  and $n$ requests, the most loaded backend under random placement has about
  $\frac{\ln n}{\ln \ln n}$ requests, but with two choices about $\frac{\ln \ln n}{\ln 2}$, an
  exponential improvement. It needs only two load readings per decision, so it works well with many
  independent balancers.

:::example Two random choices against one
**Problem.** Place 100,000 requests on 1,000 backends (an average of 100 each) using random
placement, power of two choices, and round robin, and compare the most loaded backend in each case.

**Plan.** Keep a list of loads. For random, increment a random backend; for two choices, draw two
indices and increment the less loaded; for round robin, cycle. Report the maximum and the 99th
percentile load.

**Solution.**

```python run
import random

def place(n_backends, n_requests, policy, seed=7):
    rng = random.Random(seed)
    load = [0] * n_backends
    for i in range(n_requests):
        if policy == "random":
            k = rng.randrange(n_backends)
        elif policy == "two choices":
            a, b = rng.randrange(n_backends), rng.randrange(n_backends)
            k = a if load[a] <= load[b] else b
        else:                                    # round robin
            k = i % n_backends
        load[k] += 1
    return load

n, m = 1000, 100_000
for policy in ("random", "two choices", "round robin"):
    load = sorted(place(n, m, policy))
    print(f"{policy:12s} max {load[-1]:4d}   p99 {load[int(0.99 * n)]:4d}   min {load[0]:4d}")
```

**Check.** With an average of 100 requests per backend, random placement leaves the busiest backend
with about a third more than average and the quietest with far less; two choices keeps every backend
within a few requests of 100, almost as even as round robin. In a real system requests have different
costs and finish at different times, so round robin loses its perfection while two choices, which
looks at actual load, keeps its advantage. Many production balancers (for example in Envoy and
nginx's "random two" mode) use exactly this policy.
:::

### Consistent hashing

Sometimes the *same* key must always go to the same backend: a cache server that holds that user's
data, or a chat room's server. The obvious mapping, `hash(key) % n`, has a fatal flaw: when $n$
changes (a server is added or fails), almost every key moves, and every cache in the pool is
suddenly cold. **Consistent hashing** (Karger and colleagues, 1997, the idea behind Akamai, the first
large CDN) places both servers and keys on a ring of hash values and assigns each key to the first
server clockwise from it. Adding or removing a server moves only the keys in its arc: about $1/n$ of
them. Giving each server many **virtual nodes** (points on the ring) evens out the arc sizes.

```python run
import hashlib, bisect

def h(s):
    return int.from_bytes(hashlib.md5(s.encode()).digest()[:8], "big")   # stable across runs

def modulo_map(keys, servers):
    return {k: servers[h(k) % len(servers)] for k in keys}

def ring_map(keys, servers, vnodes=100):
    points = sorted((h(f"{s}#{i}"), s) for s in servers for i in range(vnodes))
    hashes = [p for p, _ in points]
    return {k: points[bisect.bisect(hashes, h(k)) % len(points)][1] for k in keys}

keys = [f"user{i}" for i in range(20_000)]
before = [f"cache{i}" for i in range(10)]
after = before + ["cache10"]
for name, f in (("hash % n", modulo_map), ("consistent hashing", ring_map)):
    a, b = f(keys, before), f(keys, after)
    moved = sum(a[k] != b[k] for k in keys) / len(keys)
    print(f"{name:20s}: adding an 11th server moves {moved:5.1%} of keys")
loads = {}
for s in ring_map(keys, after).values():
    loads[s] = loads.get(s, 0) + 1
print("keys per server with 100 virtual nodes:", sorted(loads.values()))
```

With modulo hashing, adding one server to ten moves about 91% of the keys; with consistent hashing,
about 1/11, the minimum possible, since the new server must take its share from somewhere. Note the
use of MD5 here for a *stable* hash: Python's built-in `hash()` of a string changes from one run to
the next, so two processes would disagree about where a key lives. (MD5 is broken for security, but
fine for spreading keys.)

## Protecting a service: rate limits, shedding and retries

Caches and balancers spread load; they do not create capacity. When demand exceeds capacity, a
service must protect itself, or it fails for everyone (lesson 1's hockey stick).

A **rate limiter** caps how fast each client may send requests. The standard algorithm is the
**token bucket**: a bucket holds up to $b$ tokens and is refilled at $r$ tokens per second; each
request takes a token, and a request that finds the bucket empty is rejected with `429 Too Many
Requests` and a `Retry-After` header. The bucket allows bursts of up to $b$ requests while holding the
long-run average to $r$ per second. (The **sliding window** counter, which counts requests in the last
$T$ seconds, is the common alternative.)

```python run
class TokenBucket:
    def __init__(self, rate, burst):
        self.rate, self.capacity = rate, burst
        self.tokens, self.last = burst, 0.0
    def allow(self, now):
        self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False

bucket = TokenBucket(rate=2, burst=5)          # 2 requests per second, bursts of up to 5
times = [0.0] * 8 + [1.0, 1.2, 1.4, 3.0, 3.1, 3.2, 3.3, 3.4, 3.5]
results = [(t, "ok " if bucket.allow(t) else "429") for t in times]
print(" ".join(f"{t:.1f}:{r}" for t, r in results))
```

Eight requests at once: five pass (the burst) and three are refused. One second later two tokens
have accumulated; after a quiet spell, the bucket refills to allow another burst.

**Load shedding** applies the same idea to the whole server: when queues or latency exceed a
threshold, reject some requests immediately (cheaply, with 503) rather than accepting them all and
serving every one too late. Shedding the least important work first (background refreshes before user
clicks) keeps the service useful.

Clients have a duty too. A client that retries a failed request immediately, and whose thousands of
siblings do the same, turns a brief outage into a permanent one: a **retry storm**. Well-behaved
clients retry only idempotent requests (or use idempotency keys, lesson 5), honour `Retry-After`,
limit the number of retries, and wait an **exponentially** growing time between attempts, with
random **jitter** so that clients that failed together do not retry together. A common recipe ("full
jitter", described in Marc Brooker's 2015 article "Exponential Backoff And Jitter") waits a random time
between 0 and $\min(\text{cap}, \text{base} \times 2^{\text{attempt}})$.

:::warning Common mistakes
1. **Reporting averages.** Report percentiles (p50, p99, p99.9), and look at the tail of the slowest
   dependency in every fan-out.
2. **Caching personalised responses in a shared cache.** A page with someone's name or account data
   must be `private` or `no-store`. Mistakes here have leaked one user's data to another on real
   sites.
3. **Forgetting `Vary`** when the response depends on a request header such as `Accept-Encoding` or
   `Accept-Language`, or varying on headers with thousands of values (such as `User-Agent`), which
   splits the cache into uselessness.
4. **Confusing `no-cache` and `no-store`.** `no-cache` means "revalidate before use"; only `no-store`
   forbids storing.
5. **Long lifetimes on URLs whose content changes**, with no way to purge. Put a content hash in the
   names of static files instead.
6. **No protection against stampedes**: popular objects expiring at the same moment with no
   coalescing or `stale-while-revalidate`.
7. **`hash(key) % n` for sharding**, which reshuffles everything when $n$ changes; and Python's
   per-process `hash()` for anything shared between processes.
8. **Retrying immediately and forever.** Use bounded retries with exponential backoff and jitter.
:::

:::quiz Quick check
- q: "A page calls 50 back-end services in parallel and waits for all of them. Each is slow on 2% of calls, independently. Roughly what fraction of page loads is slow?"
  options: ["2%", "about 36%", "about 64%", "100%"]
  answer: C
  solution: |
    1. A page load is fast only if all 50 calls are fast: probability $0.98^{50}$.
    2. $0.98^{50} = e^{50 \ln 0.98} \approx e^{-1.01} \approx 0.36$.
    3. So about $1 - 0.36 = 64\%$ of page loads are slow. B is the probability of being fast; A ignores the fan-out; D is wrong because all 50 can be fast.
- q: "A shared cache stored a response with `Cache-Control: max-age=600, s-maxage=60` 120 seconds ago. What should it do with a new request?"
  options: ["Serve it from cache: it is fresh for 600 s", "Treat it as stale and revalidate with the origin", "Never store such a response", "Serve it only to the same user"]
  answer: B
  solution: |
    1. In a shared cache, `s-maxage` overrides `max-age`, so the freshness lifetime is 60 s.
    2. The age is 120 s, more than 60 s: the response is stale.
    3. The cache must revalidate (for example with `If-None-Match`) or fetch again. A would be right for a browser's private cache, where `max-age=600` applies. C and D confuse it with `no-store` and `private`.
- q: "Which statements about consistent hashing are true? Select all that apply."
  type: multi
  options: ["Adding a server to $n$ servers moves about $1/(n+1)$ of the keys", "It guarantees every server exactly the same number of keys", "Virtual nodes make the distribution of keys more even", "It needs a hash function that gives the same value in every process"]
  answer: [A, C, D]
  solution: |
    1. A: the new server takes only the keys in its arcs, about its fair share $1/(n+1)$.
    2. B is false: arc sizes vary randomly; virtual nodes reduce the variation but do not remove it.
    3. C is true: many points per server average out the arc lengths.
    4. D is true: all clients must agree on where each key lives, so a per-process randomised hash (like Python's `hash` on strings) would break it.
- q: "A token bucket has rate 1 token per second and capacity 3, and is full at time 0. Requests arrive at times 0, 0, 0, 0, 2. How many are allowed?"
  options: ["2", "3", "4", "5"]
  answer: C
  solution: |
    1. At time 0 the bucket holds 3 tokens: the first three requests take them; the fourth finds it empty and is refused.
    2. By time 2, two tokens have been added (rate 1 per second for 2 s), so the request at time 2 is allowed.
    3. Total allowed: 3 + 1 = **4**.
:::

## Exercises

:::exercise [easy] Freshness lifetime
Write `freshness_lifetime(cache_control, shared)` that takes a `Cache-Control` header value and
whether the cache is shared, and returns the freshness lifetime in seconds: `s-maxage` if the cache
is shared and it is present, otherwise `max-age`, otherwise 0. Return 0 if `no-store` or `no-cache`
is present, and also for a shared cache if `private` is present. Directive names are
case-insensitive and may have spaces around commas.

```python starter
def freshness_lifetime(cache_control, shared):
    pass
```

```python tests
assert freshness_lifetime("max-age=60", shared=True) == 60
assert freshness_lifetime("max-age=600, s-maxage=60", shared=True) == 60
assert freshness_lifetime("max-age=600, s-maxage=60", shared=False) == 600
assert freshness_lifetime("public,MAX-AGE=31536000,immutable", shared=True) == 31536000
assert freshness_lifetime("private, max-age=300", shared=True) == 0
assert freshness_lifetime("private, max-age=300", shared=False) == 300
assert freshness_lifetime("no-store", shared=False) == 0
assert freshness_lifetime("no-cache, max-age=100", shared=False) == 0
assert freshness_lifetime("", shared=True) == 0
```

:::solution
```python
def freshness_lifetime(cache_control, shared):
    d = {}
    for part in cache_control.split(","):
        name, _, arg = part.strip().partition("=")
        if name:
            d[name.lower()] = arg
    if "no-store" in d or "no-cache" in d:
        return 0
    if shared and "private" in d:
        return 0
    if shared and d.get("s-maxage", "").isdigit():
        return int(d["s-maxage"])
    if d.get("max-age", "").isdigit():
        return int(d["max-age"])
    return 0
```
Parsing into a dict first makes the precedence rules easy to read. Returning 0 for `no-cache` is a
simplification that works for this purpose: the response may be stored, but a lifetime of zero means
it must be revalidated before every use, which is exactly what `no-cache` asks. (A full cache would
also consider `Expires` and heuristic freshness when no `max-age` is given.)
:::
:::

:::exercise [easy] Nearest-rank percentiles
Write `percentile(values, p)` using the **nearest-rank** method: sort the values, and return the
value at 1-based rank $\lceil p \cdot n / 100 \rceil$ (and the smallest value when $p = 0$). Raise
`ValueError` for an empty list.

```python starter
import math

def percentile(values, p):
    pass
```

```python tests
data = [15, 20, 35, 40, 50]
assert percentile(data, 30) == 20
assert percentile(data, 40) == 20
assert percentile(data, 50) == 35
assert percentile(data, 100) == 50
assert percentile(data, 0) == 15
assert percentile([5, 1, 4, 2, 3], 50) == 3, "values must be sorted first"
assert percentile(list(range(1, 1001)), 99) == 990
assert percentile(list(range(1, 1001)), 99.9) == 999
try:
    percentile([], 50)
except ValueError:
    pass
else:
    raise AssertionError("empty input")
```

:::solution
```python
import math

def percentile(values, p):
    if not values:
        raise ValueError("no values")
    s = sorted(values)
    rank = max(1, math.ceil(p * len(s) / 100))
    return s[rank - 1]
```
The nearest-rank percentile is always one of the measured values, which is what you want for
latency: "p99 = 990 ms" then means an actual request took that long. Other definitions interpolate
between neighbours, which is why monitoring tools can disagree slightly; at large sample sizes the
differences vanish. Note that a p99.9 needs at least a thousand samples to mean anything.
:::
:::

:::exercise [medium] An LRU cache
Write `class LRUCache` with `capacity`, `get(key)` (return the value, or `None` on a miss) and
`put(key, value)`. Both `get` and `put` make the key the most recently used; `put` on a full cache
evicts the least recently used key. Count `hits` and `misses` in `get`. Both operations must take
constant time: use `collections.OrderedDict`.

```python starter
from collections import OrderedDict

class LRUCache:
    def __init__(self, capacity):
        pass
    def get(self, key):
        pass
    def put(self, key, value):
        pass
```

```python tests
c = LRUCache(2)
c.put("a", 1)
c.put("b", 2)
assert c.get("a") == 1                 # a is now most recent
c.put("c", 3)                          # evicts b, the least recently used
assert c.get("b") is None
assert c.get("c") == 3 and c.get("a") == 1
c.put("a", 10)                         # update, makes a most recent
c.put("d", 4)                          # evicts c
assert c.get("c") is None and c.get("a") == 10 and c.get("d") == 4
assert (c.hits, c.misses) == (5, 2), (c.hits, c.misses)
z = LRUCache(0)
z.put("x", 1)
assert z.get("x") is None, "a zero-capacity cache stores nothing"
```

:::hint
`OrderedDict.move_to_end(key)` marks a key as most recent; `popitem(last=False)` removes the oldest.
In `put`, if the key exists, update it and move it to the end; otherwise insert, then evict while the
size exceeds the capacity.
:::

:::solution
```python
from collections import OrderedDict

class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self.data = OrderedDict()
        self.hits = self.misses = 0

    def get(self, key):
        if key in self.data:
            self.data.move_to_end(key)
            self.hits += 1
            return self.data[key]
        self.misses += 1
        return None

    def put(self, key, value):
        if key in self.data:
            self.data.move_to_end(key)
        self.data[key] = value
        while len(self.data) > self.capacity:
            self.data.popitem(last=False)
```
An `OrderedDict` is a hash table combined with a doubly linked list of its keys, exactly the classic
LRU structure: lookup in $O(1)$ through the table, and moving a key to the end or removing the oldest
in $O(1)$ through the list. Using a plain list to track order would make every access $O(n)$. The
`while` (rather than `if`) handles a capacity of zero correctly. Python's own `functools.lru_cache`
uses the same idea for memoising functions.
:::
:::

:::exercise [medium] A token bucket per client
Write `class RateLimiter(rate, burst)` with `allow(client, now)`, which keeps one token bucket per
client (each starting full) and returns `True` if the request is allowed. Also write
`retry_after(client, now)`, which returns the number of seconds until that client's next request
would be allowed (0 if it would be allowed now).

```python starter
class RateLimiter:
    def __init__(self, rate, burst):
        pass
    def allow(self, client, now):
        pass
    def retry_after(self, client, now):
        pass
```

```python tests
rl = RateLimiter(rate=1.0, burst=3)
assert [rl.allow("ann", 0) for _ in range(4)] == [True, True, True, False]
assert rl.allow("bob", 0), "each client has its own bucket"
assert abs(rl.retry_after("ann", 0) - 1.0) < 1e-9
assert abs(rl.retry_after("ann", 0.25) - 0.75) < 1e-9
assert rl.allow("ann", 1.0) and not rl.allow("ann", 1.5)
assert rl.retry_after("ann", 10) == 0
assert [rl.allow("ann", 100) for _ in range(4)] == [True, True, True, False], "refills only to burst"
assert RateLimiter(2, 1).retry_after("new", 0) == 0
```

:::hint
Store `(tokens, last_time)` per client. A helper `_refill(client, now)` adds `(now - last) * rate`
tokens, capped at `burst`, and updates the time. `retry_after` is `max(0, (1 - tokens) / rate)`
after refilling.
:::

:::solution
```python
class RateLimiter:
    def __init__(self, rate, burst):
        self.rate, self.burst = rate, burst
        self.state = {}                        # client -> [tokens, last_time]

    def _refill(self, client, now):
        tokens, last = self.state.get(client, (self.burst, now))
        tokens = min(self.burst, tokens + (now - last) * self.rate)
        self.state[client] = [tokens, now]
        return tokens

    def allow(self, client, now):
        tokens = self._refill(client, now)
        if tokens >= 1:
            self.state[client][0] = tokens - 1
            return True
        return False

    def retry_after(self, client, now):
        tokens = self._refill(client, now)
        return max(0.0, (1 - tokens) / self.rate)
```
The bucket is stored as just two numbers and refilled lazily when the client next appears, so an
idle client costs nothing and there is no timer per client. That is what makes token buckets cheap
enough to keep for millions of clients (with old entries expired). `retry_after` is what the server
puts in the `Retry-After` header with its 429, so a well-behaved client knows exactly how long to
wait. In a fleet of servers the buckets must be shared, typically in a fast store such as Redis, or
each server enforces its share of the limit.
:::
:::

:::exercise [hard] A consistent hash ring
Write `class HashRing(vnodes)` with `add(server)`, `remove(server)` and `lookup(key)`. Each server
gets `vnodes` points on the ring at the hash positions of `f"{server}#{i}"`; a key goes to the server
owning the first point at or after the key's hash, wrapping around. Use the stable hash `h` given.
Keep the ring sorted and use `bisect` so that `lookup` is $O(\log n)$.

```python starter
import bisect, hashlib

def h(s):
    return int.from_bytes(hashlib.md5(s.encode()).digest()[:8], "big")

class HashRing:
    def __init__(self, vnodes=100):
        pass
    def add(self, server):
        pass
    def remove(self, server):
        pass
    def lookup(self, key):
        pass
```

```python tests
ring = HashRing(vnodes=100)
for s in ("a", "b", "c", "d"):
    ring.add(s)
keys = [f"k{i}" for i in range(10_000)]
before = {k: ring.lookup(k) for k in keys}
assert set(before.values()) == {"a", "b", "c", "d"}
counts = [list(before.values()).count(s) for s in "abcd"]
assert min(counts) > 1500, f"virtual nodes should balance the load: {counts}"
ring.add("e")
after = {k: ring.lookup(k) for k in keys}
moved = [k for k in keys if before[k] != after[k]]
assert all(after[k] == "e" for k in moved), "keys may only move TO the new server"
assert 0.10 < len(moved) / len(keys) < 0.30, len(moved) / len(keys)
ring.remove("e")
assert {k: ring.lookup(k) for k in keys} == before, "removing it restores the old mapping"
ring.remove("a")
gone = {k: ring.lookup(k) for k in keys}
assert all(gone[k] == before[k] for k in keys if before[k] != "a"), "only a's keys move"
try:
    HashRing().lookup("x")
except LookupError:
    pass
else:
    raise AssertionError("an empty ring has no servers")
```

:::hint
Keep two parallel sorted lists, `self.hashes` and `self.owners`, or one sorted list of
`(hash, server)` pairs plus a separate list of the hashes for `bisect`. In `lookup`, use
`i = bisect.bisect_left(self.hashes, h(key))` and wrap with `i % len(self.hashes)`. For `remove`,
rebuild the lists without that server's points.
:::

:::solution
```python
import bisect, hashlib

def h(s):
    return int.from_bytes(hashlib.md5(s.encode()).digest()[:8], "big")

class HashRing:
    def __init__(self, vnodes=100):
        self.vnodes = vnodes
        self.points = []                       # sorted list of (hash, server)
        self.hashes = []

    def _rebuild(self):
        self.points.sort()
        self.hashes = [p for p, _ in self.points]

    def add(self, server):
        self.points += [(h(f"{server}#{i}"), server) for i in range(self.vnodes)]
        self._rebuild()

    def remove(self, server):
        self.points = [(p, s) for p, s in self.points if s != server]
        self._rebuild()

    def lookup(self, key):
        if not self.points:
            raise LookupError("no servers in the ring")
        i = bisect.bisect_left(self.hashes, h(key)) % len(self.points)
        return self.points[i][1]
```
Adding a server only inserts new points; each one takes over the arc between its predecessor and
itself, so a key can only move *to* the new server, and about $1/5$ of them do when a fifth server
joins. Removing a server hands each of its arcs to the next point clockwise, and nothing else
changes, so removing `e` restores the original mapping exactly. Rebuilding by sorting costs
$O(n \log n)$ per change, fine because membership changes are rare compared with lookups. Systems
such as Amazon's Dynamo, Apache Cassandra and many CDN and cache clusters use this structure, often
with **replication**: a key is also stored on the next few distinct servers clockwise, so that losing
one server loses no data.
:::
:::

:::exercise [hard] A cache that revalidates and respects Vary
Write `class Cache` for a shared cache in front of `origin(url, headers) -> (status, resp_headers,
body)`. `cache.get(url, req_headers, now)` returns `(body, outcome)` with outcome `"HIT"`, `"MISS"`
or `"REVALIDATED"`. Rules (headers are lower-case dict keys):

* Store only 200 responses, and not if `cache-control` contains `no-store` or `private`.
* Freshness lifetime: `s-maxage`, else `max-age`, else 0. Fresh if `now - stored_at < lifetime`.
* The cache key is the URL plus the request's values of the headers named in the response's `vary`.
* A stale entry with an `etag` is revalidated with `if-none-match`; on 304, update `stored_at` (and
  the `cache-control` if the 304 has one) and return the stored body as `"REVALIDATED"`; on 200,
  replace the entry and return `"MISS"`.

```python starter
def parse_cc(value):
    out = {}
    for part in value.split(","):
        name, _, arg = part.strip().partition("=")
        if name:
            out[name.lower()] = int(arg) if arg.isdigit() else True
    return out

class Cache:
    def __init__(self, origin):
        self.origin = origin
    def get(self, url, req_headers, now):
        pass
```

```python tests
calls = []
version = {"/a": 1}
def origin(url, headers):
    calls.append((url, dict(headers)))
    if url == "/secret":
        return 200, {"cache-control": "private, max-age=100"}, b"secret"
    if url == "/live":
        return 200, {"cache-control": "no-store"}, b"live"
    etag = f'"{url}-{version.get(url, 1)}"'
    if headers.get("if-none-match") == etag:
        return 304, {"etag": etag, "cache-control": "max-age=10"}, b""
    lang = headers.get("accept-language", "en")
    return 200, {"etag": etag, "cache-control": "max-age=10", "vary": "accept-language"}, \
           f"{url} v{version.get(url, 1)} {lang}".encode()

c = Cache(origin)
assert c.get("/a", {"accept-language": "en"}, 0) == (b"/a v1 en", "MISS")
assert c.get("/a", {"accept-language": "en"}, 5) == (b"/a v1 en", "HIT")
assert c.get("/a", {"accept-language": "ar"}, 6) == (b"/a v1 ar", "MISS"), "Vary: separate entry"
assert c.get("/a", {"accept-language": "en"}, 12) == (b"/a v1 en", "REVALIDATED")
assert calls[-1][1].get("if-none-match") == '"/a-1"'
assert c.get("/a", {"accept-language": "en"}, 20) == (b"/a v1 en", "HIT"), "fresh again after 304"
version["/a"] = 2
assert c.get("/a", {"accept-language": "en"}, 30) == (b"/a v2 en", "MISS"), "changed: new body"
assert c.get("/a", {"accept-language": "en"}, 31) == (b"/a v2 en", "HIT")
n = len(calls)
assert c.get("/secret", {}, 0)[1] == "MISS" and c.get("/secret", {}, 1)[1] == "MISS"
assert c.get("/live", {}, 0)[1] == "MISS" and c.get("/live", {}, 1)[1] == "MISS"
assert len(calls) == n + 4, "private and no-store responses are never stored"
```

:::hint
Keep `self.vary[url]` (the list of header names from the last stored response for that URL) and
`self.entries[key] = [headers, body, stored_at]`. Build the key from `self.vary.get(url, [])`. When
you store a new 200, update `self.vary[url]` first, then compute the key from it.
:::

:::solution
```python
def parse_cc(value):
    out = {}
    for part in value.split(","):
        name, _, arg = part.strip().partition("=")
        if name:
            out[name.lower()] = int(arg) if arg.isdigit() else True
    return out

class Cache:
    def __init__(self, origin):
        self.origin = origin
        self.vary = {}                         # url -> list of header names
        self.entries = {}                      # key -> [resp_headers, body, stored_at]

    def _key(self, url, req, names):
        return (url,) + tuple(req.get(n, "") for n in names)

    def _lifetime(self, headers):
        cc = parse_cc(headers.get("cache-control", ""))
        return cc.get("s-maxage", cc.get("max-age", 0))

    def _store(self, url, req, status, headers, body, now):
        cc = parse_cc(headers.get("cache-control", ""))
        if status != 200 or cc.get("no-store") or cc.get("private"):
            return
        names = [n.strip().lower() for n in headers.get("vary", "").split(",") if n.strip()]
        self.vary[url] = names
        self.entries[self._key(url, req, names)] = [headers, body, now]

    def get(self, url, req_headers, now):
        key = self._key(url, req_headers, self.vary.get(url, []))
        entry = self.entries.get(key)
        if entry:
            headers, body, stored_at = entry
            if now - stored_at < self._lifetime(headers):
                return body, "HIT"
            if "etag" in headers:
                cond = dict(req_headers, **{"if-none-match": headers["etag"]})
                status, new_headers, new_body = self.origin(url, cond)
                if status == 304:
                    if "cache-control" in new_headers:
                        headers = dict(headers, **{"cache-control": new_headers["cache-control"]})
                    entry[0], entry[2] = headers, now
                    return body, "REVALIDATED"
                self._store(url, req_headers, status, new_headers, new_body, now)
                return new_body, "MISS"
        status, headers, body = self.origin(url, req_headers)
        self._store(url, req_headers, status, headers, body, now)
        return body, "MISS"
```
The structure mirrors RFC 9111: look up by the secondary key that `Vary` defines, serve if fresh,
otherwise validate, otherwise fetch. The 304 path is where a cache earns its keep on content that
changes rarely but must be checked often: the origin does a cheap comparison of tags and sends no
body. The two never-store cases are the safety-critical part: putting a `private` response in a
shared cache would serve one user's secret page to the next visitor, which has caused real data
leaks. A production cache also enforces a size limit with an eviction policy (exercise 3), handles
`no-cache`, `must-revalidate`, `Age` and `stale-while-revalidate`, and coalesces concurrent misses.
:::
:::

:::summary
- Measure latency with **percentiles**, not averages; **fan-out** makes rare slow responses common, so the **tail** decides user experience in large systems.
- HTTP caching (RFC 9111) rests on **freshness** (`max-age`, `s-maxage`, `Expires`) and **validation** (ETag with `If-None-Match`, answered by `304 Not Modified`); `no-store`, `no-cache`, `private`, `immutable` and `Vary` control what is stored and how it is keyed.
- Cache replacement policies such as **LRU** exploit skewed, **Zipf**-like popularity: a small cache absorbs a large share of requests, and the origin sees only the misses.
- **CDNs** put caches in PoPs near users, reached by **DNS steering** or **anycast**, and protect the origin with tiered caching, **request coalescing** and purging.
- **Load balancers** spread requests; **power of two choices** gives near-even load from two random samples, and **consistent hashing** with virtual nodes moves only about $1/n$ of keys when servers change.
- Protect services with **token-bucket rate limiting** (429 with `Retry-After`) and **load shedding**; clients retry only safe requests, with bounded **exponential backoff and jitter**.
:::
