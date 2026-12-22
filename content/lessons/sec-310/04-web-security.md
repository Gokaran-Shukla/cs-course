---
title: "Web security"
minutes: 90
objectives:
  - "Explain the root cause shared by injection bugs: untrusted data crossing into an interpreter as code"
  - "Demonstrate SQL injection on a local SQLite app and prevent it with parameterised queries and allow-lists"
  - "Explain stored, reflected and DOM-based cross-site scripting and prevent it with context-aware output encoding, auto-escaping templates and Content Security Policy"
  - "Explain the same-origin policy and cross-site request forgery, and defend with tokens, SameSite cookies and Origin checks"
  - "Recognise command injection, path traversal and unsafe deserialisation, and apply the same separation of code and data"
---

Here is a line of Python that has appeared, in one form or another, in thousands of real web
applications:

```python
query = "SELECT * FROM users WHERE name = '" + name + "' AND password = '" + password + "'"
```

It looks innocent. It reads two values from a login form and asks the database whether they
match. But what if someone types their name as `alice' --`? The comic strip *xkcd* has a
famous example: a parent names their child `Robert'); DROP TABLE Students;--`, and when the
school types the name into its system, the table of student records vanishes. The joke
works because the bug is real, simple and everywhere. Web applications are the largest attack
surface most organisations have: they sit on the internet, accept text from anyone, and feed
it to databases, browsers and operating systems. This lesson covers the three classic web
vulnerabilities (injection, cross-site scripting and cross-site request forgery), the single
idea behind most of them, and the defences that actually work.

## One root cause: data that becomes code

Every web application is a chain of **interpreters**: the SQL engine interprets queries, the
browser interprets HTML and JavaScript, the shell interprets commands, the file system
interprets paths. Each interpreter reads a string and decides which parts are *instructions*
(keywords, tags, operators) and which parts are *data* (values, text).

An **injection** vulnerability happens when untrusted data is pasted into a string that an
interpreter will read, and the data contains characters the interpreter treats as
instructions. The attacker's data escapes its intended role and becomes code.

| Interpreter | Special characters | Vulnerability |
|---|---|---|
| SQL database | `'` `;` `--` | **SQL injection** |
| Browser (HTML/JS) | `<` `>` `"` `'` `&` | **cross-site scripting (XSS)** |
| Shell | `;` `&` `$( )`, backquotes and the pipe symbol | **command injection** |
| File system | `../` `/` | **path traversal** |

The cure is always one of two things, and preferably the first:

1. **Keep code and data separate structurally**: send the data through a channel the
   interpreter never parses as code (parameterised queries, argument lists, DOM text nodes).
2. **Encode the data for its context**, so that every special character is turned into its
   harmless "literal" form before the interpreter sees it (escaping).

Input **validation** (checking that a postcode looks like a postcode) is a useful extra layer
(lesson 1's defence in depth), but it is not the cure: a perfectly valid surname such as
O'Brien contains a quote.

The **OWASP Top Ten**, a list maintained by the Open Worldwide Application Security Project,
ranks the most critical web application risks. Its 2021 edition puts broken access control
first (lesson 6) and injection third; it is worth reading in full.

## SQL injection

Let's build a tiny login system with SQLite, entirely in memory, and attack it. (It stores
passwords in plain text, which is a separate disaster that lesson 5 fixes.)

```python run
import sqlite3

db = sqlite3.connect(":memory:")
db.executescript("""
    CREATE TABLE users (name TEXT, password TEXT, role TEXT);
    INSERT INTO users VALUES ('alice', 'correct horse', 'admin'),
                             ('bob',   'hunter2',       'user');
""")

def login_vulnerable(name, password):
    query = ("SELECT name, role FROM users WHERE name = '" + name +
             "' AND password = '" + password + "'")
    print("   SQL sent:", query)
    return db.execute(query).fetchone()

print(login_vulnerable("bob", "hunter2"))           # correct password
print(login_vulnerable("bob", "guess"))             # wrong password
print(login_vulnerable("alice' --", "anything"))    # no password at all
```

The third call logs in as the administrator without knowing the password. The input closes
the string literal with `'`, and `--` starts an SQL comment, so the database sees:

```text
SELECT name, role FROM users WHERE name = 'alice' --' AND password = 'anything'
```

Everything after `--` is ignored, including the password check. The attacker did not break
the database; they *rewrote the query*. Depending on the query, injection can also read other
tables (using `UNION SELECT`), modify or delete data, and sometimes reach the operating system.

### The fix: parameterised queries

A **parameterised query** (or **prepared statement**) sends the SQL text with placeholders
(`?` in SQLite) and the values *separately*. The database parses the SQL first, deciding once
and for all which parts are code, and only then binds the values into the slots. A value can
never change the structure of the query, whatever characters it contains.

```python run
import sqlite3

db = sqlite3.connect(":memory:")
db.executescript("""
    CREATE TABLE users (name TEXT, password TEXT, role TEXT);
    INSERT INTO users VALUES ('alice', 'correct horse', 'admin'),
                             ('bob',   'hunter2',       'user'),
                             ('o''brien', 'pa55', 'user');
""")

def login(name, password):
    return db.execute("SELECT name, role FROM users WHERE name = ? AND password = ?",
                      (name, password)).fetchone()

print(login("bob", "hunter2"))
print(login("alice' --", "anything"))     # just a strange user name: no such user
print(login("o'brien", "pa55"))            # and real apostrophes simply work
```

Notice the bonus: the user `o'brien` can log in. String-gluing code would either break on
that name or force developers into fragile hand-written escaping.

:::example Search that leaks the password table
**Problem.** A shop has a product search written as
`"SELECT name, price FROM products WHERE name LIKE '%" + term + "%'"`. Show, on a local copy,
how an attacker could read the `users` table through it, then fix it.

**Plan.** The query returns two columns. `UNION SELECT` appends the rows of a second query
with the same number of columns. Close the string, add the union, comment out the rest.

**Solution.**

```python run
import sqlite3

db = sqlite3.connect(":memory:")
db.executescript("""
    CREATE TABLE products (name TEXT, price REAL);
    INSERT INTO products VALUES ('kettle', 25.0), ('teapot', 18.5);
    CREATE TABLE users (name TEXT, password TEXT);
    INSERT INTO users VALUES ('alice', 'correct horse'), ('bob', 'hunter2');
""")

def search_vulnerable(term):
    sql = "SELECT name, price FROM products WHERE name LIKE '%" + term + "%'"
    return db.execute(sql).fetchall()

def search(term):
    return db.execute("SELECT name, price FROM products WHERE name LIKE ?",
                      ("%" + term + "%",)).fetchall()

attack = "zzz' UNION SELECT name, password FROM users --"
print("vulnerable:", search_vulnerable("tea"))
print("vulnerable:", search_vulnerable(attack))
print("fixed:     ", search("tea"))
print("fixed:     ", search(attack))
```

1. The term `zzz'` matches no product and closes the string literal.
2. `UNION SELECT name, password FROM users` adds every user's name and password as extra
   "products".
3. `--` comments out the trailing `%'`, so the SQL stays valid.
4. In the fixed version the whole term, wildcards added in Python, is bound to the single `?`
   placeholder. The database looks for a product whose name contains that odd string, finds
   none, and returns an empty list.

**Check.** The fixed function still finds the teapot for `tea`; the attack returns `[]`.
:::

Parameters cover *values*. They cannot stand for **identifiers** (table and column names) or
keywords such as `ASC` and `DESC`. When users may choose a sort column, map their choice
through an **allow-list**: a fixed dictionary of permitted names, so the SQL text only ever
contains strings you wrote. Finally, apply least privilege: the web application's database
account should have only the rights it needs, so that even a successful injection cannot drop
tables.

## Cross-site scripting (XSS)

The browser is an interpreter too. When a server builds an HTML page by pasting user-supplied
text into it, that text can contain tags, including `<script>`, which the browser will run
*as part of the site's own page*. That is **cross-site scripting (XSS)**. The injected script
runs with the site's full authority: it can read the page, act as the logged-in user, and
send data anywhere.

There are three kinds:

* **Stored XSS**: the malicious text is saved by the server (a comment, a profile name) and
  served to every visitor.
* **Reflected XSS**: the text comes from the current request (a search term shown back as
  "Results for ...") and is reflected straight into the response; the attacker tricks the
  victim into following a crafted link.
* **DOM-based XSS**: the page's own JavaScript takes text from somewhere (the URL fragment, a
  message) and inserts it with an API that parses HTML, such as `element.innerHTML = text`.

Here is a comment page that builds HTML with string formatting:

```python run
import html

comments = ["Great article!",
            'Nice <script>alert("XSS: this ran on your page")</script>']

def render_vulnerable(comments):
    items = "".join(f"<li>{c}</li>" for c in comments)
    return f"<ul>{items}</ul>"

def render(comments):
    items = "".join(f"<li>{html.escape(c)}</li>" for c in comments)
    return f"<ul>{items}</ul>"

print(render_vulnerable(comments))
print()
print(render(comments))
```

In the vulnerable output, the second comment contains a real `<script>` element: every visitor's
browser would run it. In the escaped output it has become
`&lt;script&gt;...`, which the browser *displays* as the text `<script>...` and never runs.
**Output encoding** (escaping) replaces each special character by an HTML **character
reference**: `<` becomes `&lt;`, `>` becomes `&gt;`, `&` becomes `&amp;`, `"` becomes
`&quot;` and `'` becomes `&#x27;`.

### Context matters

The correct encoding depends on *where* in the page the data goes:

| Context | Example | Encoding |
|---|---|---|
| HTML text | `<p>DATA</p>` | HTML-escape `& < >` (and quotes, to be safe) |
| Quoted attribute | `<input value="DATA">` | HTML-escape including `"` and `'`; always quote attributes |
| URL in `href`/`src` | `<a href="DATA">` | allow only safe schemes (`http`, `https`, relative), then percent-encode; a `javascript:` URL runs code when clicked |
| Inside a script | `<script>var x = "DATA";</script>` | avoid if possible; otherwise JSON-encode *and* escape `<`, so `</script>` cannot end the block |
| CSS, event handlers | `style="..."`, `onclick="..."` | do not put untrusted data here |

Because remembering this table at every line is error-prone, modern web frameworks use
**auto-escaping templates** (Jinja2, Django templates, React's JSX): every inserted value is
escaped by default, and a developer must do something explicit and greppable (such as `|safe`
or `dangerouslySetInnerHTML`) to insert raw HTML. In client-side code, set
`element.textContent` rather than `innerHTML`.

Two further layers limit the damage if an XSS bug slips through:

* **Content Security Policy (CSP)**: a response header such as
  `Content-Security-Policy: script-src 'self'` tells the browser to run scripts only from the
  site's own files, never inline `<script>` blocks or injected handlers.
* **HttpOnly cookies**: a cookie marked `HttpOnly` cannot be read by JavaScript, so an
  injected script cannot simply copy the session cookie (though it can still act within the
  page while it runs).

## The same-origin policy and cross-site request forgery

Browsers enforce the **same-origin policy (SOP)**. An **origin** is the triple
(scheme, host, port), for example (https, bank.example, 443). JavaScript running on a page
from one origin may freely read responses and pages from the *same* origin, but not from a
different one. This is what stops a page from an attacker's site, open in one tab, reading
your bank's pages in another.

But the SOP restricts *reading*, not *sending*. A page on any site may submit a form to any
other site, and, unless told otherwise, the browser attaches the target site's cookies to that
request (net-250, lesson 2: cookies are sent with every request to their site). So if you are
logged in to your bank, a page on an attacker's site can contain a hidden form that posts
`to=attacker&amount=1000` to the bank's transfer endpoint and submits it with JavaScript. The
bank receives a perfectly valid request carrying your session cookie. This is **cross-site
request forgery (CSRF)**: the attacker cannot read anything, but can make your browser *act*.

Here is a model of a browser, a bank and an attacker's page:

```python run
class Browser:
    def __init__(self):
        self.cookies = {}                       # site -> {name: (value, samesite)}

    def set_cookie(self, site, name, value, samesite="None"):
        self.cookies.setdefault(site, {})[name] = (value, samesite)

    def post(self, from_site, to_site, form, server):
        """Submit a form shown on from_site to to_site."""
        cross_site = from_site != to_site
        sent = {name: value for name, (value, samesite) in self.cookies.get(to_site, {}).items()
                if not (cross_site and samesite in ("Lax", "Strict"))}
        headers = {"Origin": from_site, "Cookie": sent}
        return server(headers, form)

SESSIONS = {"s3cr3t-session": "victim"}

def bank_transfer_vulnerable(headers, form):
    user = SESSIONS.get(headers["Cookie"].get("session"))
    if user is None:
        return "401 please log in"
    return f"200 moved {form['amount']} from {user} to {form['to']}"

browser = Browser()
browser.set_cookie("bank.example", "session", "s3cr3t-session")     # victim logged in

# The victim uses the bank's own page:
print(browser.post("bank.example", "bank.example", {"to": "landlord", "amount": 500},
                   bank_transfer_vulnerable))
# The victim visits the attacker's page, which silently submits a form to the bank:
print(browser.post("evil.example", "bank.example", {"to": "attacker", "amount": 1000},
                   bank_transfer_vulnerable))

# The same attack against a browser whose session cookie is marked SameSite=Lax:
careful = Browser()
careful.set_cookie("bank.example", "session", "s3cr3t-session", samesite="Lax")
print(careful.post("evil.example", "bank.example", {"to": "attacker", "amount": 1000},
                   bank_transfer_vulnerable))
```

The bank cannot tell the first two requests apart by the cookie, because the cookie is the
same. The third shows one of the defences at work. There are three standard defences, best used together:

1. **Anti-CSRF tokens** (the **synchroniser token** pattern). The bank puts a secret,
   unpredictable token in a hidden field of its own forms and accepts a state-changing request
   only if the token is present and correct. The attacker's page cannot read the bank's form
   (SOP!), so it cannot learn the token.
2. **SameSite cookies.** The cookie attribute `SameSite=Lax` tells the browser not to send the
   cookie on cross-site sub-requests and form `POST`s (it is still sent when the user follows
   a link to the site); `SameSite=Strict` never sends it cross-site. Modern browsers treat
   cookies without the attribute as `Lax` by default.
3. **Checking the `Origin` header.** Browsers add an `Origin` header to cross-origin `POST`
   requests, and scripts cannot forge it. The server can reject state-changing requests whose
   origin is not its own.

And one rule underlies them all: **never change state on a `GET` request**. Links and images
trigger `GET`s freely, and `SameSite=Lax` deliberately allows them.

:::example Adding a CSRF token
**Problem.** Fix the bank. Each session gets a token derived from the session identifier with
a server-side secret, embedded in the bank's own forms and checked on every transfer.

**Plan.** Use an HMAC (a keyed hash; the cryptography module explains it fully) so that tokens
need no storage: `token = HMAC(server_secret, session_id)`. Compare with
`hmac.compare_digest`, which takes the same time however many characters match (lesson 5
explains why that matters).

**Solution.**

```python run
import hmac, hashlib, secrets

SERVER_SECRET = secrets.token_bytes(32)
SESSIONS = {"s3cr3t-session": "victim"}

def csrf_token(session_id):
    return hmac.new(SERVER_SECRET, session_id.encode(), hashlib.sha256).hexdigest()

def bank_transfer(cookies, form):
    session_id = cookies.get("session")
    user = SESSIONS.get(session_id)
    if user is None:
        return "401 please log in"
    if not hmac.compare_digest(form.get("csrf", ""), csrf_token(session_id)):
        return "403 bad or missing CSRF token"
    return f"200 moved {form['amount']} from {user} to {form['to']}"

victim_cookies = {"session": "s3cr3t-session"}
own_form = {"to": "landlord", "amount": 500, "csrf": csrf_token("s3cr3t-session")}
forged = {"to": "attacker", "amount": 1000}                        # no token
guessed = {"to": "attacker", "amount": 1000, "csrf": "0" * 64}     # a guess

print(bank_transfer(victim_cookies, own_form))
print(bank_transfer(victim_cookies, forged))
print(bank_transfer(victim_cookies, guessed))
```

1. The bank's own page includes `csrf_token(session_id)` in a hidden field, so legitimate
   forms carry it.
2. The attacker's forged form has no token, or a guessed one, and is rejected.
3. The token is bound to the session: a token stolen from one user is useless with another
   user's session, and the HMAC secret means nobody can compute tokens without the server.

**Check.** Without the secret, guessing a 256-bit token succeeds with probability $2^{-256}$.
The legitimate flow still works.
:::

## Other injections: commands, paths and deserialisation

The same pattern appears wherever strings meet an interpreter.

**Command injection.** Code such as `os.system("convert " + filename + " out.png")` hands the
whole string to the shell, so a "file name" like `x.jpg; rm -rf ~` runs a second command. The
fix is to avoid the shell entirely and pass an **argument list**, so each argument reaches the
program as one opaque string:

```python
import subprocess
subprocess.run(["convert", filename, "out.png"], check=True)     # no shell, no parsing
# never: subprocess.run("convert " + filename + " out.png", shell=True)
```

Better still, use a library function instead of an external program.

**Path traversal.** A download handler that serves `base_dir + "/" + requested_name` will
happily serve `../../etc/passwd` if asked. Normalise the path and check that the result is
still inside the base directory:

```python run
import posixpath

BASE = "/srv/app/files"

def safe_path(name):
    full = posixpath.normpath(posixpath.join(BASE, name))
    if full != BASE and not full.startswith(BASE + "/"):
        raise ValueError(f"refusing {name!r}: resolves to {full}")
    return full

for name in ["report.pdf", "2026/marks.csv", "../../../etc/passwd", "/etc/passwd",
             "a/../../files_backup/x"]:
    try:
        print("ok     ", safe_path(name))
    except ValueError as e:
        print("blocked", e)
```

Note the last case: a naive check `full.startswith(BASE)` would accept
`/srv/app/files_backup/x`, a *sibling* directory. Checking for `BASE + "/"` closes that gap.
(Symbolic links inside the directory need a further check on the real path, with
`os.path.realpath`, in a real file system.)

**Unsafe deserialisation.** Some serialisation formats can encode *objects with behaviour*.
Python's `pickle` module documentation warns that unpickling data can execute arbitrary code,
so you must never unpickle data from an untrusted source. Use a data-only format such as JSON
for anything that crosses a trust boundary.

**Server-side request forgery (SSRF)** completes the set: a feature that fetches a URL on the
user's behalf ("import your profile picture from a link") can be pointed at the server's
*internal* network, which outsiders could not reach directly. Allow-list destinations.

:::warning Common mistakes
1. **Escaping by hand, or in the wrong place.** Hand-written `replace("'", "''")` misses
   cases and differs between databases. Use parameters. For HTML, escape at *output* time, in
   the template, for the right context; data escaped once on input and inserted elsewhere is
   double-escaped or unescaped.
2. **Deny-lists.** Removing the word `<script>` from input fails against `<SCRIPT>`,
   `<img src=x onerror=...>` and dozens of other forms. Encode output instead.
3. **Trusting client-side validation.** JavaScript checks in the browser are a convenience;
   an attacker sends requests directly.
4. **Parameterising values but not identifiers.** A user-chosen sort column needs an
   allow-list, because `?` cannot stand for a column name.
5. **State-changing `GET` requests.** `GET /delete?id=5` can be triggered by an image tag on
   any site and bypasses `SameSite=Lax`.
6. **Thinking HTTPS prevents these bugs.** TLS protects data in transit (net-250). It does
   nothing about what your server does with the data once it arrives.
:::

:::quiz Quick check
- q: "Why does a parameterised query prevent SQL injection?"
  options: ["It removes quote characters from the input", "The SQL text is parsed before the values are bound, so values can never change the query's structure", "It encrypts the values before sending them", "It checks the input against a list of dangerous words"]
  answer: B
  solution: |
    1. With placeholders, the database receives the query's code and its data separately.
    2. It parses the code first; the values are bound afterwards, into slots that can only hold data.
    3. A is escaping, which is fragile and not what parameters do (the quotes are stored unchanged). C is unrelated to injection. D is a deny-list, which attackers bypass.
- q: "A search page shows `You searched for: TERM`, inserting the term from the request without escaping. What kind of vulnerability is it?"
  options: ["Stored XSS", "Reflected XSS", "CSRF", "SQL injection"]
  answer: B
  solution: |
    1. The text comes from the current request and is reflected straight back in the response.
    2. That is **reflected XSS**: the attacker sends the victim a crafted link containing a script as the search term.
    3. Stored XSS (A) needs the server to save it. CSRF (C) forges actions rather than injecting script. Nothing here reaches a database (D).
- q: "Which of these are effective defences against CSRF? Select all that apply."
  type: multi
  options: ["An unpredictable token in the site's own forms, checked on each state-changing request", "Marking the session cookie `SameSite=Lax`", "Rejecting state-changing requests whose `Origin` header is another site", "Requiring that requests use `POST` instead of `GET`, with no other check"]
  answer: [A, B, C]
  solution: |
    1. A: the attacker's page cannot read the token because of the same-origin policy, so it cannot include it.
    2. B: the browser stops sending the cookie with cross-site form posts.
    3. C: scripts cannot forge the `Origin` header, so a cross-site origin reveals the forgery.
    4. D is not enough: an attacker's page can submit a `POST` form just as easily. (Avoiding state-changing `GET`s is necessary, but not sufficient.)
- q: "A file server builds `BASE + '/' + name`. Which input is a path-traversal attempt?"
  options: ["`report.pdf`", "`2026/report.pdf`", "`../../etc/passwd`", "`report%20final.pdf`"]
  answer: C
  solution: |
    1. `..` means the parent directory, so each `../` climbs one level above `BASE`.
    2. Enough of them escape the served directory entirely and reach system files: **C**.
    3. A and B stay inside the base directory; D is an ordinary encoded space.
:::

## Exercises

:::exercise [easy] Escape HTML yourself
Write `escape_html(s)` that replaces `&`, `<`, `>`, `"` and `'` with `&amp;`, `&lt;`, `&gt;`,
`&quot;` and `&#x27;`. Do not use the `html` module (the tests do, to check you).

```python starter
def escape_html(s):
    pass
```

```python tests
import html
for s in ["plain", "<b>bold</b>", 'say "hi"', "it's", "Tom & Jerry", "&lt;", ""]:
    assert escape_html(s) == html.escape(s), (s, escape_html(s), html.escape(s))
assert escape_html("&lt;") == "&amp;lt;", "existing entities must be escaped again"
```

:::hint
Order matters. If you replace `<` with `&lt;` first and then replace `&` with `&amp;`, you
turn your own `&lt;` into `&amp;lt;`.
:::

:::solution
```python
def escape_html(s):
    return (s.replace("&", "&amp;")
             .replace("<", "&lt;")
             .replace(">", "&gt;")
             .replace('"', "&quot;")
             .replace("'", "&#x27;"))
```
`&` must be replaced first, because every other replacement introduces an `&`. The test with
`&lt;` shows the correct behaviour: text that *looks like* an entity is still just text, and
must display literally as `&lt;`.
:::
:::

:::exercise [easy] Same origin?
An origin is given as a tuple `(scheme, host, port)` where `port` may be `None`, meaning the
scheme's default (80 for `"http"`, 443 for `"https"`). Write `same_origin(a, b)`. Hosts are
case-insensitive; schemes too.

```python starter
def same_origin(a, b):
    pass
```

```python tests
assert same_origin(("https", "bank.example", None), ("https", "bank.example", 443))
assert same_origin(("HTTPS", "Bank.Example", 443), ("https", "bank.example", None))
assert not same_origin(("http", "bank.example", None), ("https", "bank.example", None)), "scheme differs"
assert not same_origin(("https", "bank.example", None), ("https", "www.bank.example", None)), "host differs"
assert not same_origin(("https", "bank.example", 8443), ("https", "bank.example", None)), "port differs"
```

:::solution
```python
DEFAULT_PORTS = {"http": 80, "https": 443}

def normalise(origin):
    scheme, host, port = origin
    scheme = scheme.lower()
    return scheme, host.lower(), port if port is not None else DEFAULT_PORTS[scheme]

def same_origin(a, b):
    return normalise(a) == normalise(b)
```
All three parts must match exactly after normalisation. A subdomain is a *different* origin,
and so is the same host over plain HTTP, which is why a page loaded insecurely cannot read
the secure site.
:::
:::

:::exercise [medium] Safe queries, including sorting
Using the SQLite connection passed in, write `find_users(db, name_prefix)` returning a sorted
list of names starting with `name_prefix` (parameterised, with `LIKE`), and
`list_users(db, sort_by, descending)` returning all names ordered by the column `sort_by`,
which must be one of `name` or `joined`; raise `ValueError` for anything else.

```python starter
def find_users(db, name_prefix):
    pass

def list_users(db, sort_by, descending=False):
    pass
```

```python tests
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""CREATE TABLE users (name TEXT, joined INTEGER, password TEXT);
INSERT INTO users VALUES ('alice', 2019, 'x'), ('albert', 2024, 'y'), ('bob', 2021, 'z');""")
assert find_users(db, "al") == ["albert", "alice"]
assert find_users(db, "' OR '1'='1") == [], "injection must find nothing"
assert find_users(db, "%") == [], "wildcards typed by the user are treated as text by this spec"
assert list_users(db, "joined") == ["alice", "bob", "albert"]
assert list_users(db, "name", descending=True) == ["bob", "alice", "albert"]
for bad in ["password", "name; DROP TABLE users", "joined DESC"]:
    try:
        list_users(db, bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad!r} must be rejected")
assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 3
```

:::hint
For `find_users`, escape the `LIKE` wildcards `%` and `_` in the user's prefix (and the escape
character itself), then use `LIKE ? ESCAPE '\'`. For sorting, look the column up in a
dictionary of allowed names; the direction comes from a Boolean, so you choose the keyword.
:::

:::solution
```python
def find_users(db, name_prefix):
    escaped = (name_prefix.replace("\\", "\\\\")
                          .replace("%", "\\%")
                          .replace("_", "\\_"))
    rows = db.execute("SELECT name FROM users WHERE name LIKE ? ESCAPE '\\' ORDER BY name",
                      (escaped + "%",)).fetchall()
    return [r[0] for r in rows]

SORTABLE = {"name": "name", "joined": "joined"}

def list_users(db, sort_by, descending=False):
    if sort_by not in SORTABLE:
        raise ValueError(f"cannot sort by {sort_by!r}")
    direction = "DESC" if descending else "ASC"
    sql = f"SELECT name FROM users ORDER BY {SORTABLE[sort_by]} {direction}"
    return [r[0] for r in db.execute(sql).fetchall()]
```
The parameter stops injection; escaping `%` and `_` is a separate, subtler issue: inside a
`LIKE` pattern they are wildcards, so without escaping, a search for `%` would match everyone.
For sorting, the f-string only ever inserts strings *we* wrote (from `SORTABLE` and the two
keywords), so the allow-list makes it safe. Note that `password` is deliberately not sortable:
sorting by a secret column leaks information about it.
:::
:::

:::exercise [medium] Contain the path
Write `safe_join(base, name)` returning the normalised absolute path for `name` inside the
directory `base`, or raising `ValueError` if it would leave `base`. Use `posixpath` (no file
system access needed). Reject empty names and names containing a NUL character too.

```python starter
import posixpath

def safe_join(base, name):
    pass
```

```python tests
B = "/srv/files"
assert safe_join(B, "a.txt") == "/srv/files/a.txt"
assert safe_join(B, "x/../a.txt") == "/srv/files/a.txt"
assert safe_join(B, "./sub/b.txt") == "/srv/files/sub/b.txt"
for bad in ["../secret", "/etc/passwd", "sub/../../x", "", "a\x00.txt", "../files_old/x", ".."]:
    try:
        safe_join(B, bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad!r} must be rejected")
```

:::hint
`posixpath.join(base, "/etc/passwd")` returns `/etc/passwd`: an absolute name replaces the
base. Normalise with `posixpath.normpath`, then require the result to start with `base + "/"`.
:::

:::solution
```python
import posixpath

def safe_join(base, name):
    if not name or "\x00" in name:
        raise ValueError("empty name or NUL byte")
    base = posixpath.normpath(base)
    full = posixpath.normpath(posixpath.join(base, name))
    if not full.startswith(base + "/"):
        raise ValueError(f"{name!r} escapes {base}")
    return full
```
Requiring `base + "/"` as a prefix rejects the base itself (`".."`-style names that resolve to
it or above) and sibling directories such as `/srv/files_old`. The NUL check matters because
lower-level C code stops reading a string at the NUL, so `a.pdf\x00.txt` can pass a Python
suffix check yet open `a.pdf`: two parsers disagreeing about the same string.
:::
:::

:::exercise [hard] Tokens and origins together
Write a CSRF guard for a server with a secret key.

* `make_token(secret, session_id)` returns the hex HMAC-SHA256 of the session id.
* `check_request(secret, method, session_id, form, origin, own_origin)` returns `True` if the
  request may proceed. Safe methods (`GET`, `HEAD`, `OPTIONS`) always proceed. For other
  methods, require a session, an `Origin` that equals `own_origin` (or is `None`, since some
  older clients omit it), and a form field `csrf` matching the token, compared with
  `hmac.compare_digest`.

```python starter
import hmac, hashlib

def make_token(secret, session_id):
    pass

def check_request(secret, method, session_id, form, origin, own_origin):
    pass
```

```python tests
S = b"k" * 32
t = make_token(S, "sess-1")
assert isinstance(t, str) and len(t) == 64
assert make_token(S, "sess-2") != t and make_token(b"j" * 32, "sess-1") != t
own = "bank.example"
assert check_request(S, "GET", None, {}, "evil.example", own) is True
assert check_request(S, "POST", "sess-1", {"csrf": t}, own, own) is True
assert check_request(S, "POST", "sess-1", {"csrf": t}, None, own) is True
assert check_request(S, "POST", "sess-1", {"csrf": t}, "evil.example", own) is False
assert check_request(S, "POST", "sess-1", {}, own, own) is False
assert check_request(S, "POST", "sess-2", {"csrf": t}, own, own) is False, "token bound to session"
assert check_request(S, "DELETE", None, {"csrf": t}, own, own) is False, "no session"
```

:::hint
`hmac.new(secret, session_id.encode(), hashlib.sha256).hexdigest()`. Check the cheap,
structural conditions first, and the token last.
:::

:::solution
```python
import hmac, hashlib

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

def make_token(secret, session_id):
    return hmac.new(secret, session_id.encode(), hashlib.sha256).hexdigest()

def check_request(secret, method, session_id, form, origin, own_origin):
    if method.upper() in SAFE_METHODS:
        return True
    if session_id is None:
        return False
    if origin is not None and origin != own_origin:
        return False
    expected = make_token(secret, session_id)
    return hmac.compare_digest(form.get("csrf", ""), expected)
```
Two independent checks (origin and token) are defence in depth: either alone stops the
forged form, and a bug in one does not open the door. The design depends on the rule that
safe methods never change state; if the application ever deletes things on `GET`, this
guard waves the attack straight through.
:::
:::

:::exercise [hard] An auto-escaping template engine
Write `render(template, **values)` that replaces each `{{ name }}` (spaces optional) with the
value of `name`, **HTML-escaped**, unless the value is an instance of the class `Markup`, which
marks HTML that the developer has explicitly declared safe; `Markup` values are inserted as
they are. Non-string values are converted with `str` and escaped. A name that is missing from
`values` raises `KeyError`.

```python starter
import html, re

class Markup(str):
    """A string the developer vouches for: inserted without escaping."""

def render(template, **values):
    pass
```

```python tests
assert render("<p>{{ msg }}</p>", msg="<b>hi</b>") == "<p>&lt;b&gt;hi&lt;/b&gt;</p>"
assert render("<p>{{msg}}</p>", msg=Markup("<b>hi</b>")) == "<p><b>hi</b></p>"
assert render('<input value="{{ v }}">', v='" onfocus="x') == '<input value="&quot; onfocus=&quot;x">'
assert render("{{ n }} items", n=3) == "3 items"
assert render("{{a}}{{b}}", a="<", b=Markup("<")) == "&lt;<"
try:
    render("{{ missing }}")
except KeyError:
    pass
else:
    raise AssertionError("missing values must raise KeyError")
```

:::hint
`re.sub` accepts a function as the replacement. Match `\{\{\s*(\w+)\s*\}\}`, look the name up,
and choose between `html.escape(str(v))` and `v` with `isinstance(v, Markup)`.
:::

:::solution
```python
import html, re

class Markup(str):
    """A string the developer vouches for: inserted without escaping."""

PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*\}\}")

def render(template, **values):
    def substitute(match):
        value = values[match.group(1)]          # KeyError if missing
        if isinstance(value, Markup):
            return str(value)
        return html.escape(str(value), quote=True)
    return PLACEHOLDER.sub(substitute, template)
```
This is the design of real auto-escaping engines: escaping is the **default**, and opting out
requires wrapping a value in a special type, which is easy to search for in code review. It
is the fail-safe default principle from lesson 1. (Real engines also know the *context* of each
placeholder; ours treats every one as HTML text or a quoted attribute, which is why the
attribute test only works because the template quotes its attribute.)
:::
:::

:::summary
- Injection happens when untrusted **data** reaches an **interpreter** (SQL, HTML/JS, shell, file system) inside a string that it parses as **code**. The cure is to keep them structurally separate, or to encode data for its exact context; validation is an extra layer.
- **SQL injection**: never build queries by string concatenation. Use **parameterised queries** for values, **allow-lists** for identifiers and keywords, and a least-privilege database account.
- **XSS** (stored, reflected, DOM-based) runs attacker script inside your site's pages. Prevent it with **context-aware output encoding**, **auto-escaping templates**, `textContent` instead of `innerHTML`, plus **CSP** and **HttpOnly** cookies to limit the damage.
- The **same-origin policy** stops other sites *reading* your pages but not *sending* requests to your site with your cookies: that is **CSRF**. Defend with **anti-CSRF tokens**, **SameSite** cookies, `Origin` checks, and no state changes on `GET`.
- The same thinking prevents **command injection** (argument lists, no shell), **path traversal** (normalise, then check containment), **unsafe deserialisation** (no `pickle` on untrusted data) and **SSRF** (allow-list destinations).
:::
