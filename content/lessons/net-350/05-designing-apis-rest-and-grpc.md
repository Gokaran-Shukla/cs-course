---
title: "Designing APIs: REST and gRPC"
minutes: 95
objectives:
  - "Design a resource-oriented HTTP API: resources, URIs, methods, status codes and error bodies"
  - "Handle pagination, versioning, idempotent retries and concurrent updates correctly"
  - "Describe an API with OpenAPI and test that an implementation honours its contract"
  - "Encode Protocol Buffers messages by hand and explain how gRPC carries them over HTTP/2"
  - "Choose between REST, gRPC and GraphQL, and evolve an API without breaking its clients"
---

A weather app is installed on ten million phones, and every one of them asks your server for
`/forecast?city=Jeddah` once an hour. One day you rename the field `temp` to `temperature` because it
reads better. Within minutes, ten million apps show blank screens, and they will keep doing so until
every user installs an update, which some never will. An **API** (application programming
interface) is a contract with programs you do not control, and unlike your own code, you cannot
refactor both sides at once. This lesson is about writing contracts that are easy to use, hard to
misuse, and possible to change: the resource-oriented style called REST, the practical problems
every real API meets (pagination, retries, concurrent edits, versions), and gRPC, the binary RPC
framework that connects most large back-end systems.

## What makes an API good

An API's users are programmers, and their programs. A good API is:

* **Predictable**: once you have learnt one part, you can guess the rest. The same names, the same
  error format and the same pagination everywhere.
* **Hard to misuse**: unsafe operations are clearly distinguished from safe ones, and retries do not
  cause damage.
* **Evolvable**: new features can be added without breaking existing clients.
* **Documented** precisely enough that a client can be written, and tested, from the document alone.

There are two broad styles. In **resource-oriented** design (REST), the API is a set of *things*
(customers, orders, messages), each with an address, manipulated through a small, fixed set of
operations: HTTP's methods. In **remote procedure call** (RPC) design, the API is a set of *actions*
(`SendMessage`, `CancelOrder`), each called like a function. Both are good tools; the rest of the
lesson covers each, and when to choose which.

## REST: resources and a uniform interface

**REST** (representational state transfer) was described by Roy Fielding in his PhD dissertation in
2000, as an account of why the web itself scaled so well. Its central constraints are:

* **Resources** are identified by URIs. A resource is any concept worth naming: `/books/42`, or the
  collection `/books`.
* A **uniform interface**: every resource is manipulated with the same methods, whose meanings are
  fixed by HTTP (safe `GET`, idempotent `PUT` and `DELETE`, and so on, as in lesson 3).
* **Representations**: clients never touch the resource itself, only representations of it, such
  as a JSON document, chosen by content negotiation.
* **Statelessness**: each request carries everything needed to understand it. The server keeps no
  per-client session between requests (application *data* lives in the database, of course). Any
  server in a pool can then handle any request, which is what makes load balancing easy.
* **Cacheability**: responses say whether and for how long they may be cached (lesson 6).

In practice "REST API" usually means an HTTP API designed around resources with JSON bodies. A
typical design for a library:

| Operation | Request | Success response |
|---|---|---|
| list books | `GET /books?author=Woolf&limit=20` | `200 OK`, a page of books |
| create a book | `POST /books` with JSON body | `201 Created`, `Location: /books/43` |
| read one | `GET /books/43` | `200 OK`, the book |
| replace it | `PUT /books/43` with the full new representation | `200 OK` |
| change some fields | `PATCH /books/43` with the changes | `200 OK` |
| delete it | `DELETE /books/43` | `204 No Content` |
| a sub-resource | `GET /books/43/reviews` | `200 OK` |

URIs use plural nouns for collections, and identifiers for members; actions are expressed by
methods, not by verbs in the path (`POST /books`, not `POST /createBook`). When an operation really
is an action that fits no method, such as "send this invoice by email", a common convention is a
sub-resource like `POST /invoices/7/send`, or a resource representing the action itself
(`POST /invoice-deliveries`).

Errors deserve as much design as successes. Use the status code for the category (400 malformed,
401/403 authentication and permission, 404 missing, 409 conflict, 422 invalid content, 429 rate
limited) and a consistent body for the details. RFC 9457 (2023) standardises such a body as
**problem details**, with media type `application/problem+json`:

```json
{
  "title": "Invalid book",
  "status": 422,
  "detail": "Field 'year' must be an integer",
  "instance": "/books"
}
```

(The standard also defines a `type` member, a URI that names the kind of problem; we leave it out
of our examples.)

:::example A small REST service, end to end
**Problem.** Implement an in-memory REST API for books with list, create, read, replace, delete,
proper status codes, a `Location` header, validation errors as problem details, and `405` with an
`Allow` header for unsupported methods. Then run a client session against it.

**Plan.** (1) A tiny router that turns patterns like `/books/{id}` into regular expressions and
passes the captured parts to handlers. (2) Handlers that return `(status, headers, body)`.
(3) One validation function used by both create and replace. (4) A script of requests.

**Solution.**

```python run
import json, re

STATUS = {200: "OK", 201: "Created", 204: "No Content", 404: "Not Found",
          405: "Method Not Allowed", 422: "Unprocessable Content"}

def problem(status, title, detail):
    return status, {"Content-Type": "application/problem+json"}, \
           {"title": title, "status": status, "detail": detail}

class App:
    def __init__(self):
        self.routes = []
    def route(self, method, pattern):
        regex = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$")
        def register(handler):
            self.routes.append((method, regex, handler))
            return handler
        return register
    def handle(self, method, path, body=None):
        allowed = []
        for m, regex, handler in self.routes:
            match = regex.match(path)
            if match and m == method:
                return handler(body, **match.groupdict())
            if match:
                allowed.append(m)
        if allowed:
            status, headers, b = problem(405, "Method not allowed", f"{method} {path}")
            return status, dict(headers, Allow=", ".join(allowed)), b
        return problem(404, "Not found", path)

app = App()
books, next_id = {}, [1]

def validate(body):
    if not isinstance(body, dict):
        return "body must be a JSON object"
    if not isinstance(body.get("title"), str) or not body["title"].strip():
        return "field 'title' must be a non-empty string"
    if not isinstance(body.get("year"), int):
        return "field 'year' must be an integer"
    return None

@app.route("GET", "/books")
def list_books(body):
    return 200, {}, {"items": list(books.values())}

@app.route("POST", "/books")
def create_book(body):
    if err := validate(body):
        return problem(422, "Invalid book", err)
    book = {"id": next_id[0], "title": body["title"], "year": body["year"]}
    books[book["id"]] = book
    next_id[0] += 1
    return 201, {"Location": f"/books/{book['id']}"}, book

@app.route("GET", "/books/{id}")
def get_book(body, id):
    book = books.get(int(id)) if id.isdigit() else None
    return (200, {}, book) if book else problem(404, "Not found", f"no book {id}")

@app.route("PUT", "/books/{id}")
def put_book(body, id):
    if not (id.isdigit() and int(id) in books):
        return problem(404, "Not found", f"no book {id}")
    if err := validate(body):
        return problem(422, "Invalid book", err)
    books[int(id)] = {"id": int(id), "title": body["title"], "year": body["year"]}
    return 200, {}, books[int(id)]

@app.route("DELETE", "/books/{id}")
def delete_book(body, id):
    if id.isdigit() and books.pop(int(id), None):
        return 204, {}, None
    return problem(404, "Not found", f"no book {id}")

session = [("POST", "/books", {"title": "Mrs Dalloway", "year": 1925}),
           ("POST", "/books", {"title": "Orlando", "year": "1928"}),
           ("POST", "/books", {"title": "Orlando", "year": 1928}),
           ("GET", "/books/2", None),
           ("PUT", "/books/2", {"title": "Orlando: A Biography", "year": 1928}),
           ("PATCH", "/books/2", {"year": 1929}),
           ("DELETE", "/books/1", None),
           ("DELETE", "/books/1", None),
           ("GET", "/books", None),
           ("GET", "/authors", None)]
for method, path, body in session:
    status, headers, out = app.handle(method, path, body)
    print(f"{method:6s} {path:9s} -> {status} {STATUS[status]} {headers or ''}")
    if out is not None:
        print("        ", json.dumps(out))
```

**Check.** Create returns 201 with a `Location`; the string `"1928"` is rejected with 422 and a
reason, not stored and not a crash; the second `DELETE` of the same book is 404, while the server's
state is the same as after one delete (idempotent); `PATCH` is 405 with `Allow: GET, PUT, DELETE`,
telling the client what *would* work; an unknown path is 404. Each handler is a small function of
its inputs, so the API can be tested exhaustively without a network, just as in net-250.
:::

## The problems every real API meets

### Pagination

A collection may hold millions of items, so list endpoints return **pages**. There are two common
designs. **Offset pagination** (`?offset=40&limit=20`) is simple and lets a user jump to page 50, but
it is slow for large offsets (the database must skip 40 rows to find the 41st) and it misbehaves when
the collection changes between requests. **Cursor pagination** returns an opaque token that marks a
position, and the next request continues from it (`?cursor=eyJpZCI6...`). Watch the difference when a
new message arrives while a client is reading a newest-first feed:

```python run
import base64, json

messages = [{"id": i, "text": f"message {i}"} for i in range(1, 11)]   # id 10 is newest

def newest_first():
    return sorted(messages, key=lambda m: -m["id"])

def page_offset(offset, limit):
    return [m["id"] for m in newest_first()[offset:offset + limit]]

def page_cursor(cursor, limit):
    after = json.loads(base64.urlsafe_b64decode(cursor))["before_id"] if cursor else float("inf")
    items = [m for m in newest_first() if m["id"] < after][:limit]
    next_cursor = None
    if items:
        next_cursor = base64.urlsafe_b64encode(json.dumps({"before_id": items[-1]["id"]}).encode()).decode()
    return [m["id"] for m in items], next_cursor

p1 = page_offset(0, 4)
c1, cursor = page_cursor(None, 4)
messages.append({"id": 11, "text": "breaking news"})     # arrives between page 1 and page 2
p2 = page_offset(4, 4)
c2, _ = page_cursor(cursor, 4)
print("offset pages:", p1, p2, " <- id 7 shown twice")
print("cursor pages:", c1, c2)
print("the cursor token:", cursor)
```

With offsets, the insertion shifts everything down by one, so the client sees message 7 twice (a
deletion would make it skip one instead). The cursor says "older than id 7", which is unaffected by
inserts. Encoding the cursor (here in Base64) tells clients it is opaque: they must pass it back,
not build or parse it, so the server is free to change what is inside. A page response usually
looks like `{"items": [...], "next_cursor": "..."}`, with `next_cursor` absent or null on the last
page.

### Versioning

Some changes are **backward compatible**: old clients keep working. Adding an optional request
field, adding a response field (if clients ignore fields they do not know, which they must be told
to do), adding an endpoint, adding a new value that clients can ignore. Others are **breaking**:
removing or renaming a field, changing a type or a meaning, adding a required field, tightening
validation. The opening story was a rename.

Make compatible changes freely and avoid breaking ones. When you must break, publish a new version
alongside the old: in the path (`/v2/forecast`, the most common and the easiest to see in logs), in a
header (`Accept: application/vnd.weather.v2+json`), or as a dated version string. Then give old
clients a long, announced deprecation period, and measure who still uses the old version before
switching it off.

### Retries and idempotency keys

A mobile client sends `POST /payments`, and the connection drops before the response arrives. Did
the payment happen? The client cannot know. Retrying a `POST` might pay twice; not retrying might
not pay at all. The standard solution is an **idempotency key**: the client generates a unique
random key for each logical operation and sends it in a header (`Idempotency-Key: 4f1c...`), the
same key on every retry. The server stores the result of the first request under that key, and for
any repeat with the same key it returns the stored result instead of doing the work again. Payment
APIs popularised the idea, and the IETF is standardising the header. Exercise 6 builds it.

### Concurrent updates and ETags

Two editors open the same book record. Alice changes the title, Bob changes the year, and each saves
the whole record with `PUT`. Whoever saves second silently erases the other's change: a **lost
update**, the same race as lesson 1's counter, at the scale of the web. HTTP's answer is
**optimistic concurrency control** with conditional requests:

1. Every `GET` returns an **ETag**, a version tag for the current representation (a hash of the
   content, or a version number).
2. An update sends `If-Match: "<etag>"`: "apply this only if the resource is still the version I
   read".
3. If someone else changed it meanwhile, the ETag no longer matches and the server answers
   `412 Precondition Failed`. The client re-reads, merges, and tries again.

It is called optimistic because nothing is locked: conflicts are assumed to be rare and are
detected, not prevented. Exercise 4 implements it.

## Describing an API: OpenAPI and contract tests

An API needs a precise, machine-readable description. The most widely used format for HTTP APIs is
the **OpenAPI Specification** (formerly called Swagger), written in YAML or JSON. From one file, tools
generate reference documentation, client libraries in many languages, server stubs, mock servers and
tests. A fragment for the books API:

```yaml
openapi: 3.1.0
info:
  title: Library API
  version: 1.2.0
paths:
  /books/{id}:
    get:
      summary: Read one book
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: integer, minimum: 1}
      responses:
        "200":
          description: The book
          headers:
            ETag: {schema: {type: string}}
          content:
            application/json:
              schema: {$ref: "#/components/schemas/Book"}
        "404":
          description: No such book
          content:
            application/problem+json:
              schema: {$ref: "#/components/schemas/Problem"}
components:
  schemas:
    Book:
      type: object
      required: [id, title, year]
      properties:
        id: {type: integer}
        title: {type: string, minLength: 1}
        year: {type: integer}
```

Schemas in OpenAPI 3.1 are **JSON Schema**. Some teams write the description first and generate code
from it (**design-first**); others generate the description from annotated code (**code-first**).
Either way, a **contract test** checks that the implementation's actual responses match the
document. Here is the heart of one: a validator for a small subset of JSON Schema, applied to
responses from the service.

```python run
def check(value, schema, path="$"):
    """Return a list of problems with value according to a small subset of JSON Schema."""
    problems = []
    types = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int}
    t = schema.get("type")
    if t:
        ok = isinstance(value, types[t]) and not (t == "integer" and isinstance(value, bool))
        if not ok:
            return [f"{path}: expected {t}, got {type(value).__name__}"]
    if t == "object":
        for name in schema.get("required", []):
            if name not in value:
                problems.append(f"{path}: missing required field '{name}'")
        for name, sub in schema.get("properties", {}).items():
            if name in value:
                problems += check(value[name], sub, f"{path}.{name}")
    if t == "array":
        for i, item in enumerate(value):
            problems += check(item, schema.get("items", {}), f"{path}[{i}]")
    if t == "string" and len(value) < schema.get("minLength", 0):
        problems.append(f"{path}: shorter than {schema['minLength']}")
    return problems

BOOK = {"type": "object", "required": ["id", "title", "year"],
        "properties": {"id": {"type": "integer"}, "title": {"type": "string", "minLength": 1},
                       "year": {"type": "integer"}}}
PAGE = {"type": "object", "required": ["items"],
        "properties": {"items": {"type": "array", "items": BOOK}}}

responses = [{"id": 1, "title": "Orlando", "year": 1928},
             {"id": 2, "title": "", "year": 1931},
             {"id": "3", "title": "The Waves"},
             {"items": [{"id": 4, "title": "Flush", "year": True}]}]
for r, schema in zip(responses, [BOOK, BOOK, BOOK, PAGE]):
    print(r, "->", check(r, schema) or "conforms")
```

Run in a test suite against every endpoint, such a check catches the day someone returns `"id"` as a
string, long before a client in production does. Note the special case for booleans: in Python,
`True` is an instance of `int`, a classic trap when validating JSON.

## RPC and gRPC

Inside a company's data centre, thousands of services call each other millions of times a second.
There, the overheads of JSON (parsing text, repeating field names in every message) and the looseness
of hand-written HTTP endpoints matter. **gRPC**, released as open source by Google in 2015 and based
on its internal RPC system, takes the RPC style instead: you define **services** with **methods** and
typed **messages** in an interface definition language, and a compiler generates client and server
code for your language. The client calls `stub.Send(message)` as if it were a local function.

Messages are defined with **Protocol Buffers** (protobuf):

```protobuf
syntax = "proto3";
package chat.v1;

message ChatMessage {
  string room = 1;
  string sender = 2;
  string text = 3;
  int64 sent_at_ms = 4;          // milliseconds since 1970
  repeated string tags = 5;
}

message SendReply { int64 id = 1; }
message SubscribeRequest { string room = 1; }

service Chat {
  rpc Send(ChatMessage) returns (SendReply);                    // unary
  rpc Subscribe(SubscribeRequest) returns (stream ChatMessage); // server streaming
}
```

The numbers are **field numbers**, and they, not the names, are what goes on the wire. Each field is
encoded as a **tag**, a varint holding `(field_number << 3) | wire_type`, followed by its value. A
**varint** stores an integer in 7-bit groups, lowest first, with the top bit of each byte meaning
"more follows" (the same idea as HPACK's integers in lesson 3, without the prefix). The **wire
types** are 0 (varint: integers, booleans, enums), 1 (8 bytes fixed: `double`, `fixed64`), 2
(length-delimited: strings, bytes, nested messages, packed repeated numbers) and 5 (4 bytes fixed:
`float`, `fixed32`). A field with its default value (0, empty string) is simply left out in proto3.

:::example Encoding a chat message, and framing it for gRPC
**Problem.** Encode a `ChatMessage` by hand in protobuf's wire format, check the encoder against
the documented example (field 1 holding 150 encodes as `08 96 01`), compare the size with JSON, and
wrap it as gRPC sends it.

**Plan.** Write `varint`, then a field encoder for each wire type we need, then a message encoder
driven by a little schema of field numbers and types. gRPC frames each message with a 1-byte
"compressed" flag and a 4-byte big-endian length.

**Solution.**

```python run
import json, struct

def varint(n):
    if n < 0:
        n += 1 << 64                 # negative int64 values are sent as 10-byte two's complement
    out = bytearray()
    while True:
        low = n & 0x7F
        n >>= 7
        if n:
            out.append(low | 0x80)   # more bytes follow
        else:
            out.append(low)
            return bytes(out)

def tag(number, wire_type):
    return varint(number << 3 | wire_type)

def encode(message, schema):
    out = b""
    for name, (number, kind) in schema.items():
        values = message.get(name)
        if values in (None, 0, "", []):
            continue                                     # proto3: defaults are not sent
        for v in (values if isinstance(values, list) else [values]):
            if kind == "int":
                out += tag(number, 0) + varint(v)
            elif kind == "string":
                data = v.encode()
                out += tag(number, 2) + varint(len(data)) + data
    return out

print("field 1 = 150 ->", encode({"a": 150}, {"a": (1, "int")}).hex(" "))

CHAT = {"room": (1, "string"), "sender": (2, "string"), "text": (3, "string"),
        "sent_at_ms": (4, "int"), "tags": (5, "string")}
msg = {"room": "physics", "sender": "gokaran", "text": "Seminar moved to 3 pm",
       "sent_at_ms": 1765000000000, "tags": ["urgent", "seminar"]}
wire = encode(msg, CHAT)
print("protobuf:", len(wire), "bytes:", wire.hex(" "))
print("JSON    :", len(json.dumps(msg, separators=(",", ":"))), "bytes")

grpc_frame = b"\x00" + struct.pack("!I", len(wire)) + wire   # not compressed, then length
print("gRPC frame header:", grpc_frame[:5].hex(" "))
```

**Check.** The first line prints `08 96 01`: tag `(1 << 3) | 0 = 8`, then 150 as a varint
(`150 = 0b1_0010110`: low 7 bits `0010110` with the continuation bit gives `0x96`, then `0x01`). In
the chat message, `0a 07` is field 1, wire type 2 (`1 << 3 | 2 = 10`), length 7, followed by
`physics`. The protobuf encoding is about half the size of compact JSON, mostly because field names
are replaced by one-byte tags, and it is much faster to parse. The price: the bytes mean nothing
without the `.proto` file.
:::

### How gRPC uses HTTP/2

A gRPC call is an HTTP/2 request (lesson 3), which gives it multiplexing, flow control and header
compression for free:

* The request is a `POST` to the path `/package.Service/Method`, here `/chat.v1.Chat/Send`, with
  `content-type: application/grpc`.
* The body is a sequence of **length-prefixed messages** as framed above. A unary call sends one; a
  streaming call sends many on the same HTTP/2 stream.
* The response body carries the reply messages, and the call's outcome comes in HTTP **trailers**
  (lesson 3): `grpc-status` (0 means OK) and an optional `grpc-message`. The HTTP status is 200 even
  for most failures; the trailer is the real result. Trailers are used because a streaming server
  only knows the final status after sending all its messages.

gRPC has four kinds of method: **unary** (one request, one response), **server streaming** (one
request, a stream of responses, like `Subscribe` above), **client streaming**, and **bidirectional
streaming**. Its standard status codes include `INVALID_ARGUMENT` (3), `DEADLINE_EXCEEDED` (4),
`NOT_FOUND` (5), `ALREADY_EXISTS` (6), `PERMISSION_DENIED` (7), `RESOURCE_EXHAUSTED` (8),
`UNAVAILABLE` (14) and `UNAUTHENTICATED` (16). Every call should carry a **deadline**, sent in the
`grpc-timeout` header and passed on to any calls the server makes in turn, so that a slow request
deep in a chain of services is abandoned everywhere at once instead of tying up resources long after
the user has given up.

Protobuf's rules for evolution are strict and simple: never change a field's number or type, never
reuse the number of a deleted field (mark it `reserved`), and add new fields with new numbers. An old
program skips fields it does not know, using the wire type to know how many bytes to skip; a new
program sees a missing field as its default value. That is how Google could change message
definitions for years without updating every program at once.

## Choosing a style

| | REST over HTTP with JSON | gRPC | GraphQL |
|---|---|---|---|
| Model | resources and methods | services and typed methods | one endpoint; the client writes a query for exactly the data it wants |
| Encoding | text (JSON), self-describing | binary (protobuf), needs the schema | JSON |
| Contract | OpenAPI, often added afterwards | `.proto` file, required, code generated | schema, required |
| Caching | HTTP caches and CDNs work out of the box | not by HTTP caches | hard: every query differs |
| Streaming | WebSockets or server-sent events | built in, both directions | subscriptions |
| Browsers | native | needs a proxy (gRPC-Web) | native |
| Best for | public APIs, web clients, cacheable data | internal service-to-service calls, low latency, polyglot back ends | clients with varied data needs, such as mobile apps over many back-end services |

A common architecture uses all three: gRPC between internal services, and REST or GraphQL at the
edge for browsers, mobile apps and third-party developers.

:::warning Common mistakes
1. **Verbs in URIs and the wrong methods**: `GET /deleteBook?id=4` can be triggered by a crawler or
   a prefetching browser, because `GET` is supposed to be safe.
2. **200 for everything**, with an error flag in the body. Caches, monitoring, retries and client
   libraries all rely on the status code.
3. **Breaking changes without a new version**: renaming or removing fields, changing types, or
   adding required fields. Reusing a deleted protobuf field number is the gRPC equivalent.
4. **Offset pagination on changing data**, which duplicates or skips items; and unbounded list
   endpoints with no pagination at all.
5. **Retrying non-idempotent requests without an idempotency key.**
6. **Lost updates**: `PUT` without `If-Match` when several clients may edit the same resource.
7. **Leaking internals**: database column names, stack traces or internal IDs in responses become
   part of the contract the moment a client depends on them.
8. **No deadlines on RPCs**, so one slow service backs up every service that calls it.
:::

:::quiz Quick check
- q: "A client wants to change only the `year` of book 7 and leave every other field alone. Which request fits REST conventions best?"
  options: ["`POST /books/7/updateYear` with `{\"year\": 1929}`", "`PATCH /books/7` with `{\"year\": 1929}`", "`PUT /books/7` with `{\"year\": 1929}`", "`GET /books/7?year=1929`"]
  answer: B
  solution: |
    1. `PATCH` applies a partial modification, which is what is wanted.
    2. `PUT` (C) replaces the whole representation, so sending only `year` would, strictly, remove the other fields or be rejected as invalid.
    3. A puts a verb in the URI instead of using the uniform interface; D changes state with `GET`, which must be safe.
- q: "Which of these changes to a JSON API are backward compatible for existing clients (assuming clients ignore unknown fields)? Select all that apply."
  type: multi
  options: ["Adding a new optional query parameter", "Adding a new field to a response", "Renaming a response field", "Making a previously optional request field required"]
  answer: [A, B]
  solution: |
    1. A: old clients do not send the parameter, and the server's default behaviour is unchanged.
    2. B: old clients ignore the field they do not know.
    3. C breaks every client that reads the old name, as in the opening story.
    4. D breaks every client that does not send the field: their requests start failing validation.
- q: "What is the protobuf encoding of field number 2 holding the string `hi`?"
  options: ["`02 02 68 69`", "`12 02 68 69`", "`10 02 68 69`", "`12 68 69`"]
  answer: B
  solution: |
    1. Strings use wire type 2 (length-delimited).
    2. The tag is `(2 << 3) | 2 = 16 + 2 = 18 = 0x12`.
    3. Then the length, 2, then the bytes `68 69`. So **`12 02 68 69`**.
    4. A uses the field number alone as the tag; C uses wire type 0 (`0x10`); D omits the length.
- q: "Two clients read a resource with ETag `\"v5\"`. Client 1 sends `PUT` with `If-Match: \"v5\"` and succeeds. Client 2 then sends its own `PUT` with `If-Match: \"v5\"`. What should happen?"
  options: ["Client 2's update replaces client 1's", "The server returns 412 Precondition Failed to client 2", "The server merges both updates", "The server returns 404"]
  answer: B
  solution: |
    1. After client 1's update, the resource has a new version and a new ETag, say `"v6"`.
    2. Client 2's condition `If-Match: "v5"` is now false, so the server must not apply the update: **412 Precondition Failed**.
    3. Client 2 then re-reads, merges its change into the new version, and retries. A is exactly the lost update that the ETag prevents; HTTP does not merge (C); the resource exists (D).
:::

## Exercises

:::exercise [easy] Matching path patterns
Write `match(pattern, path)` for patterns like `/books/{id}/reviews/{rid}`: return a dict of the
captured segments if the path matches, or `None`. A `{name}` matches exactly one non-empty path
segment. Do not use regular expressions; split on `/`.

```python starter
def match(pattern, path):
    pass
```

```python tests
assert match("/books/{id}", "/books/42") == {"id": "42"}
assert match("/books/{id}/reviews/{rid}", "/books/7/reviews/x9") == {"id": "7", "rid": "x9"}
assert match("/books", "/books") == {}
assert match("/books/{id}", "/books") is None
assert match("/books/{id}", "/books/42/reviews") is None
assert match("/books/{id}", "/authors/42") is None
assert match("/books/{id}", "/books/") is None, "an empty segment is not an id"
```

:::solution
```python
def match(pattern, path):
    p_parts, parts = pattern.split("/"), path.split("/")
    if len(p_parts) != len(parts):
        return None
    params = {}
    for p, s in zip(p_parts, parts):
        if p.startswith("{") and p.endswith("}"):
            if not s:
                return None
            params[p[1:-1]] = s
        elif p != s:
            return None
    return params
```
Splitting both strings on `/` turns matching into a segment-by-segment comparison: literal segments
must be equal, and placeholders capture whatever is there, as long as it is not empty. Comparing
segment counts first rejects paths that are too long or too short. Web frameworks do the same,
usually with a tree of segments (a **trie**) so that thousands of routes can be matched without
trying each in turn.
:::
:::

:::exercise [easy] Varints
Write protobuf's `encode_varint(n)` for non-negative integers, and `decode_varint(data, pos=0)`
returning `(value, new_pos)`.

```python starter
def encode_varint(n):
    pass

def decode_varint(data, pos=0):
    pass
```

```python tests
assert encode_varint(0) == b"\x00"
assert encode_varint(1) == b"\x01"
assert encode_varint(127) == b"\x7f"
assert encode_varint(128) == b"\x80\x01"
assert encode_varint(150) == b"\x96\x01"
assert encode_varint(300) == b"\xac\x02"
assert decode_varint(b"\x96\x01") == (150, 2)
assert decode_varint(b"\x08\x96\x01", 1) == (150, 3)
for n in (0, 5, 127, 128, 16383, 16384, 2**35 + 3, 2**64 - 1):
    assert decode_varint(encode_varint(n)) == (n, len(encode_varint(n)))
assert len(encode_varint(2**64 - 1)) == 10
```

:::solution
```python
def encode_varint(n):
    out = bytearray()
    while True:
        low = n & 0x7F
        n >>= 7
        if n:
            out.append(low | 0x80)
        else:
            out.append(low)
            return bytes(out)

def decode_varint(data, pos=0):
    value, shift = 0, 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, pos
        shift += 7
```
Small numbers, which are the common case (field tags, lengths, counts), take one byte, and any
64-bit value fits in at most 10. 300 is `10_0101100` in binary: the low 7 bits `0101100` (0x2c)
go first with the continuation bit (0xac), then `10` (0x02). Negative numbers are the weak spot: an
`int32` of $-1$ is sent as a 10-byte varint, which is why protobuf has `sint32`/`sint64` types using
**ZigZag** encoding ($0, -1, 1, -2, \ldots \mapsto 0, 1, 2, 3, \ldots$).
:::
:::

:::exercise [medium] Cursor pagination
Write `list_page(items, limit, cursor=None)` for a collection of dicts with unique integer `"id"`s,
listed in **ascending id** order. It returns `(page, next_cursor)`: up to `limit` items with ids
greater than the cursor's position, and an opaque string cursor for the next page, or `None` if
there are no more items after this page. Encode the cursor as URL-safe Base64 of JSON, as in the
lesson. The tests check that inserting items between page requests neither duplicates nor skips
existing items.

```python starter
import base64, json

def list_page(items, limit, cursor=None):
    pass
```

```python tests
items = [{"id": i} for i in (3, 1, 4, 10, 5, 9, 2, 6)]
page, cur = list_page(items, 3)
assert [x["id"] for x in page] == [1, 2, 3] and isinstance(cur, str)
page, cur = list_page(items, 3, cur)
assert [x["id"] for x in page] == [4, 5, 6]
items.append({"id": 0})                 # inserted before the cursor: must not appear
items.append({"id": 7})                 # inserted after it: must appear
page, cur = list_page(items, 3, cur)
assert [x["id"] for x in page] == [7, 9, 10], page
assert cur is None, "no items after 10: no next cursor"
assert list_page([], 5) == ([], None)
assert list_page([{"id": 1}], 1) == ([{"id": 1}], None)
```

:::hint
Decode the cursor to get the last id seen (or start below every id). Filter and sort the items with
larger ids, take `limit + 1` of them: if you got more than `limit`, there is a next page, and its
cursor encodes the id of the last item on *this* page.
:::

:::solution
```python
import base64, json

def list_page(items, limit, cursor=None):
    after = json.loads(base64.urlsafe_b64decode(cursor))["after_id"] if cursor else None
    rest = sorted((x for x in items if after is None or x["id"] > after), key=lambda x: x["id"])
    page = rest[:limit]
    if len(rest) > limit:
        token = json.dumps({"after_id": page[-1]["id"]}).encode()
        return page, base64.urlsafe_b64encode(token).decode()
    return page, None
```
Asking for one more item than the page size is the standard trick for knowing whether a next page
exists without a separate count query. In a database this becomes
`WHERE id > ? ORDER BY id LIMIT ?`, which uses the index on `id` and costs the same for page 1 and
page 10,000, unlike `OFFSET`, which must walk past every skipped row. Production APIs often also
sign or encrypt the cursor so that clients cannot tamper with it.
:::
:::

:::exercise [medium] Optimistic concurrency with ETags
Write `get(store, key)` returning `(status, etag, value)` and
`put(store, key, value, if_match=None)` returning `(status, etag)`. The ETag of a value is the first
16 hex digits of the SHA-256 of its JSON encoding with sorted keys, in double quotes. `put` rules:
if `if_match` is given and the key does not exist, or its current ETag differs, return
`(412, None)` and change nothing; otherwise store the value and return `(200, new_etag)` if it
replaced an existing value, or `(201, new_etag)` if it created one. `get` of a missing key returns
`(404, None, None)`.

```python starter
import hashlib, json

def etag_of(value):
    pass

def get(store, key):
    pass

def put(store, key, value, if_match=None):
    pass
```

```python tests
store = {}
s, e0 = put(store, "book7", {"title": "Orlando", "year": 1928})
assert s == 201 and e0.startswith('"') and e0.endswith('"') and len(e0) == 18
assert get(store, "book7") == (200, e0, {"title": "Orlando", "year": 1928})
assert etag_of({"year": 1928, "title": "Orlando"}) == e0, "key order must not matter"
# Alice and Bob both read version e0
s, e1 = put(store, "book7", {"title": "Orlando: A Biography", "year": 1928}, if_match=e0)
assert s == 200 and e1 != e0
s, e2 = put(store, "book7", {"title": "Orlando", "year": 1929}, if_match=e0)
assert (s, e2) == (412, None), "Bob's stale write must be refused"
assert get(store, "book7")[2]["title"] == "Orlando: A Biography", "Alice's change survives"
assert put(store, "nope", {}, if_match=e0) == (412, None)
assert get(store, "nope") == (404, None, None)
```

:::solution
```python
import hashlib, json

def etag_of(value):
    digest = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
    return f'"{digest[:16]}"'

def get(store, key):
    if key not in store:
        return 404, None, None
    return 200, etag_of(store[key]), store[key]

def put(store, key, value, if_match=None):
    if if_match is not None:
        if key not in store or etag_of(store[key]) != if_match:
            return 412, None
    created = key not in store
    store[key] = value
    return (201 if created else 200), etag_of(value)
```
A content hash makes a good ETag: equal content gives an equal tag, and any change gives a new one.
Sorting keys matters, because `{"a": 1, "b": 2}` and `{"b": 2, "a": 1}` are the same JSON object
but different strings. In a real server, the check and the write must happen atomically (inside one
database transaction, or with a `WHERE version = ?` clause in the `UPDATE`); otherwise two requests
can both pass the check before either writes, which is the same race moved one level down. A
`412` is not a failure of the system: it is the system working, and the client now merges and
retries.
:::
:::

:::exercise [hard] Decoding protobuf without the schema
Write `decode_fields(data)` that decodes any protobuf message into a dict mapping each field number to
the list of its values, in order. Varint fields (wire type 0) give ints; fixed 64-bit (1) and 32-bit
(5) fields give the raw 8 or 4 bytes; length-delimited fields (2) give the raw bytes. Raise
`ValueError` for wire types 3, 4, 6 and 7, or for a message that ends in the middle of a field. Then
write `decode_chat(data)` that turns a `ChatMessage` (schema in the lesson) into a dict with proper
types, ignoring unknown fields and giving missing fields their defaults.

```python starter
def decode_varint(data, pos):
    value, shift = 0, 0
    while True:
        if pos >= len(data):
            raise ValueError("truncated varint")
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, pos
        shift += 7

def decode_fields(data):
    pass

def decode_chat(data):
    pass
```

```python tests
assert decode_fields(bytes.fromhex("089601")) == {1: [150]}
assert decode_fields(bytes.fromhex("120774657374696e67")) == {2: [b"testing"]}
assert decode_fields(bytes.fromhex("1a03089601")) == {3: [bytes.fromhex("089601")]}, "nested message"
assert decode_fields(bytes.fromhex("0d01000000" + "1101020304050607 08".replace(" ", ""))) == \
    {1: [b"\x01\x00\x00\x00"], 2: [bytes.fromhex("0102030405060708")]}
assert decode_fields(b"") == {}
for bad in (bytes.fromhex("0b"), bytes.fromhex("1205616263"), bytes.fromhex("0896")):
    try:
        decode_fields(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"should reject {bad.hex()}")
# room="physics", text="hi", sent_at_ms=1765000000000, tags=["a", "b"], plus unknown field 30 = 5
wire = bytes.fromhex("0a0770687973696373" "1a026869" "2080e4ca91af33" "2a0161" "2a0162" "f00105")
assert decode_chat(wire) == {"room": "physics", "sender": "", "text": "hi",
                             "sent_at_ms": 1765000000000, "tags": ["a", "b"]}, decode_chat(wire)
assert decode_chat(b"") == {"room": "", "sender": "", "text": "", "sent_at_ms": 0, "tags": []}
```

:::hint
Loop while `pos < len(data)`: read the tag varint, split it into `number = tag >> 3` and
`wire_type = tag & 7`, then read the value according to the wire type, checking that enough bytes
remain. For `decode_chat`, start from a dict of defaults, then walk the decoded fields: decode
strings with UTF-8, keep the *last* value for single fields and all values for `tags`, and skip
field numbers you do not know.
:::

:::solution
```python
def decode_varint(data, pos):
    value, shift = 0, 0
    while True:
        if pos >= len(data):
            raise ValueError("truncated varint")
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, pos
        shift += 7

def decode_fields(data):
    fields, pos = {}, 0
    while pos < len(data):
        tag, pos = decode_varint(data, pos)
        number, wire_type = tag >> 3, tag & 7
        if wire_type == 0:
            value, pos = decode_varint(data, pos)
        elif wire_type in (1, 5):
            size = 8 if wire_type == 1 else 4
            if pos + size > len(data):
                raise ValueError("truncated fixed-size field")
            value, pos = data[pos:pos + size], pos + size
        elif wire_type == 2:
            length, pos = decode_varint(data, pos)
            if pos + length > len(data):
                raise ValueError("truncated length-delimited field")
            value, pos = data[pos:pos + length], pos + length
        else:
            raise ValueError(f"unsupported wire type {wire_type}")
        fields.setdefault(number, []).append(value)
    return fields

def decode_chat(data):
    out = {"room": "", "sender": "", "text": "", "sent_at_ms": 0, "tags": []}
    names = {1: "room", 2: "sender", 3: "text", 4: "sent_at_ms"}
    for number, values in decode_fields(data).items():
        if number in (1, 2, 3):
            out[names[number]] = values[-1].decode("utf-8")
        elif number == 4:
            out["sent_at_ms"] = values[-1]
        elif number == 5:
            out["tags"] = [v.decode("utf-8") for v in values]
        # any other field number: unknown to this version, skipped
    return out
```
This is exactly how protobuf achieves forward compatibility: the wire type alone says how many bytes
a field occupies, so a program can skip fields added by a newer version of the schema (field 30 in
the test) without understanding them. It is also why the `.proto` file is essential for meaning: a
length-delimited field might be a string, raw bytes or a nested message (the third test is
`ChatMessage`-like bytes inside bytes), and only the schema says which. "The last value wins" for a
repeated non-repeated field is the protobuf rule too; it lets two encoded messages be merged simply by
concatenating them.
:::
:::

:::exercise [hard] Idempotency keys
Write `class IdempotentEndpoint` wrapping a handler function `handler(body) -> (status, response)`.
Its method `call(key, body)` must:

* with `key=None`, just call the handler;
* the first time a key is seen, call the handler and remember the key, a fingerprint of the body
  (the SHA-256 of its sorted-keys JSON) and the result, then return the result;
* for a repeat with the same key and the same body, return the stored result **without** calling the
  handler again;
* for a repeat with the same key but a different body, return `(422, {"error": "key reused with
  different body"})`;
* not store results with a 5xx status, so that a retry after a server error runs again.

```python starter
import hashlib, json

class IdempotentEndpoint:
    def __init__(self, handler):
        self.handler = handler
        self.seen = {}

    def call(self, key, body):
        pass
```

```python tests
charges = []
def charge(body):
    if body.get("amount", 0) <= 0:
        return 400, {"error": "bad amount"}
    if body.get("simulate_crash") and len(charges) == 0 and not getattr(charge, "crashed", False):
        charge.crashed = True
        return 503, {"error": "try again"}
    charges.append(body["amount"])
    return 201, {"charge_id": len(charges), "amount": body["amount"]}

ep = IdempotentEndpoint(charge)
r1 = ep.call("k-1", {"amount": 50})
r2 = ep.call("k-1", {"amount": 50})          # the client retried after a timeout
assert r1 == r2 == (201, {"charge_id": 1, "amount": 50})
assert charges == [50], "the customer must be charged once"
assert ep.call("k-1", {"amount": 500})[0] == 422
assert ep.call("k-2", {"amount": 50}) == (201, {"charge_id": 2, "amount": 50}), "a new key is a new charge"
assert ep.call("k-3", {"amount": -1}) == (400, {"error": "bad amount"})
assert ep.call("k-3", {"amount": -1}) == (400, {"error": "bad amount"}), "4xx results are replayed too"
charges.clear()
ep2 = IdempotentEndpoint(charge)
assert ep2.call("k-9", {"amount": 7, "simulate_crash": True})[0] == 503
assert ep2.call("k-9", {"amount": 7, "simulate_crash": True})[0] == 201, "5xx is not stored: retry runs"
assert charges == [7]
assert ep2.call(None, {"amount": 1})[0] == 201 and ep2.call(None, {"amount": 1})[0] == 201
assert charges == [7, 1, 1], "without a key, nothing is deduplicated"
```

:::hint
Store `self.seen[key] = (fingerprint, result)`. On each call with a key: if the key is stored, compare
fingerprints and either replay or return 422; otherwise call the handler and store the result only if
`status < 500`.
:::

:::solution
```python
import hashlib, json

class IdempotentEndpoint:
    def __init__(self, handler):
        self.handler = handler
        self.seen = {}

    @staticmethod
    def fingerprint(body):
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    def call(self, key, body):
        if key is None:
            return self.handler(body)
        fp = self.fingerprint(body)
        if key in self.seen:
            stored_fp, result = self.seen[key]
            if stored_fp != fp:
                return 422, {"error": "key reused with different body"}
            return result                              # replay: do not charge again
        result = self.handler(body)
        if result[0] < 500:
            self.seen[key] = (fp, result)
        return result
```
The key turns "at least once" delivery (the client retries until it gets an answer) into "exactly
once" effects. The fingerprint check catches a client bug where one key is reused for a different
operation, which would otherwise silently return the wrong result. Not storing 5xx results means a
transient server failure can be retried; storing 4xx results means a retried bad request gets the same
answer. A production version has two more duties: keys expire after a day or so, and a second request
that arrives *while the first is still running* must wait or get `409 Conflict`, so the "check, then
handle, then store" sequence must be protected by a lock or a database constraint, or two
simultaneous retries could both charge the card.
:::
:::

:::summary
- An API is a contract with programs you do not control: make it predictable, hard to misuse, evolvable and precisely documented.
- **REST** models an API as **resources** with URIs, manipulated through HTTP's uniform interface; use the right method, status code and a consistent error body such as RFC 9457 **problem details**. Statelessness makes servers interchangeable.
- Use **cursor pagination** for changing collections, **version** only for breaking changes, **idempotency keys** to make `POST` retries safe, and **ETags** with `If-Match` (412 on conflict) to prevent lost updates.
- Describe HTTP APIs with **OpenAPI** (schemas in JSON Schema) and run **contract tests** against the implementation.
- **gRPC** defines services and **Protocol Buffers** messages in a `.proto` file; messages are tag-value pairs with **varints** and four wire types, framed with a 5-byte prefix over HTTP/2, with the status in **trailers**, four streaming modes and **deadlines**.
- Choose REST for public and cacheable APIs, gRPC between internal services, GraphQL for clients with varied data needs; evolve by adding, never by renaming, removing or reusing.
:::
