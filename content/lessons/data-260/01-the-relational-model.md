---
title: "The relational model"
minutes: 75
objectives:
  - "Explain what a database management system adds over keeping data in files"
  - "Describe data with relations, tuples, attributes, domains and schemas"
  - "Identify superkeys, candidate keys, primary keys and foreign keys"
  - "Express questions in relational algebra and evaluate them with Python"
  - "Create tables with constraints in SQL and insert rows into them"
---

A research group keeps its chemical inventory in a spreadsheet: one row per bottle, with
the chemical's name, its hazard class, the room, the supplier's name and the supplier's
phone number. After two years the supplier "Fisher" appears with three different phone
numbers, nobody knows which bottles in room 3 are past their expiry date without writing a
script, and when two students edited the file at the same time, one student's changes
vanished. None of these problems is about chemistry. They are about how the data is
**organised**. In 1970 Edgar F. Codd, a mathematician at IBM, proposed a way of organising
data, the **relational model**, that solves them so well that it still runs most of the
world's databases more than fifty years later. This lesson is about that model.

## Why not just files?

You already know how to keep data in CSV and JSON files (prog-113). For one person and a
few hundred rows, that is often enough. As data grows and is shared, files run into
problems:

| Problem | What goes wrong with plain files |
|---|---|
| **Redundancy** | The supplier's phone number is copied into every bottle's row; copies drift apart. |
| **Integrity** | Nothing stops a row with an empty name, a negative quantity or a room that does not exist. |
| **Querying** | Every new question ("expired bottles in room 3") needs a new program. |
| **Concurrency** | Two people saving at once: the last save silently wins. |
| **Crashes** | A power cut halfway through saving can leave a half-written file. |

A **database** is an organised collection of data. A **database management system**
(**DBMS**) is the software that stores it and answers requests about it: SQLite,
PostgreSQL, MySQL, Oracle and SQL Server are examples. A DBMS lets you *declare* the
shape of your data and rules it must obey, then ask questions in a **query language**,
while it takes care of storage, speed, concurrent users and crash safety.

One idea from Codd matters above all: **data independence**. You describe *what* the data
is and *what* you want, never *how* it is laid out on disk or *how* to search it. The DBMS
is free to reorganise storage, add indexes (lesson 6) or change its search strategy, and
your queries keep working. Compare that with your CSV script, which breaks the day someone
inserts a column.

## Relations, tuples and attributes

In the relational model, all data lives in **relations**. Informally, a relation is a
table:

```text
book
+-------+-------------------------+------+--------------+
| isbn  | title                   | year | publisher_id |
+-------+-------------------------+------+--------------+
| 1001  | Dune                    | 1965 | 1            |
| 1002  | The Hobbit              | 1937 | 2            |
| 1003  | A Brief History of Time | 1988 | 3            |
+-------+-------------------------+------+--------------+
```

The vocabulary:

* An **attribute** is a named column: `isbn`, `title`, `year`, `publisher_id`.
* Each attribute has a **domain**, the set of values it may take: whole numbers for `year`,
  text for `title`.
* A **tuple** is a row: one value for each attribute, such as
  `(1001, "Dune", 1965, 1)`.
* The **relation schema** is the relation's name with its attributes, written
  `Book(isbn, title, year, publisher_id)`. A **database schema** is the set of all
  relation schemas.
* A **relation instance** is the set of tuples present at one moment. The schema changes
  rarely; the instance changes every time someone borrows a book.

Formally, a relation on domains $D_1, \dots, D_n$ is a subset of the Cartesian product
$D_1 \times D_2 \times \cdots \times D_n$, that is, a **set** of tuples. Two consequences
follow from the word *set*, and they surprise people who think "table":

1. **There is no row order.** The tuples are not first, second and third; any order you
   see is just how they happen to be shown.
2. **There are no duplicate rows.** A set cannot contain the same element twice.

The relational model also asks that every value be **atomic**: a single value, not a list.
A `phones` cell holding `"555-1234, 555-9876"` breaks this rule, and lesson 5 shows the
trouble it causes.

Finally, a value may be **missing**. SQL marks a missing or unknown value with **NULL**.
NULL is not zero and not the empty string: it means "no value here". It has some strange
behaviour that lesson 2 explores.

Python's sets make a good model of a relation, because they share both properties:

```python run
book = {
    (1001, "Dune", 1965, 1),
    (1002, "The Hobbit", 1937, 2),
    (1003, "A Brief History of Time", 1988, 3),
}
book.add((1001, "Dune", 1965, 1))     # adding a duplicate changes nothing
print(len(book), "tuples")
print((1002, "The Hobbit", 1937, 2) in book)

# Order does not matter: the same set written in another order is equal
same = {(1003, "A Brief History of Time", 1988, 3),
        (1001, "Dune", 1965, 1),
        (1002, "The Hobbit", 1937, 2)}
print(book == same)
```

In the rest of the lesson we use a list of dictionaries, one per tuple, so that attributes
have names. We just have to remove duplicates ourselves.

## Keys

How do you tell one book from another? By something that is different for every book.

:::definition Keys
* A **superkey** of a relation is a set of attributes whose values are different for every
  pair of tuples. If two tuples agree on all the superkey's attributes, they are the same
  tuple.
* A **candidate key** is a *minimal* superkey: remove any attribute and it stops being a
  superkey.
* The **primary key** is the candidate key the designer chooses as the main way to identify
  tuples. Its attributes may not be NULL.
* A **foreign key** is a set of attributes in one relation whose values must appear as a
  key in another (or the same) relation. It is how relations refer to each other.
:::

In `Book(isbn, title, year, publisher_id)`:

* `{isbn}` is a superkey, and so is `{isbn, title}`, since adding attributes to a superkey
  keeps it a superkey.
* `{isbn}` is a candidate key, because it is minimal. `{isbn, title}` is not minimal.
* `{title}` is *not* a key: two different books can share a title.
* `publisher_id` is a foreign key referring to `Publisher(publisher_id, name, city)`.

Keys are a statement about **every possible instance**, not just the rows you have today.
If your three books happen to have different years, `{year}` *looks* like a key in this
instance, but the next book could be from 1965 too. So a key is a design decision based on
what the data means. Looking at the data can only *disprove* a key, by finding two rows
that clash:

```python run
def is_superkey(rows, attrs):
    """True if no two rows of this instance agree on all of attrs."""
    seen = set()
    for row in rows:
        k = tuple(row[a] for a in attrs)
        if k in seen:
            return False
        seen.add(k)
    return True

loans = [
    {"member": "Amina", "isbn": 1001, "date": "2026-03-01"},
    {"member": "Amina", "isbn": 1002, "date": "2026-03-01"},
    {"member": "Sam",   "isbn": 1001, "date": "2026-03-09"},
]
for attrs in (["member"], ["isbn"], ["member", "isbn"], ["member", "date"]):
    print(attrs, is_superkey(loans, attrs))
```

`{member, isbn}` passes here, but think about the meaning: can Amina borrow the same book
twice, in March and again in June? Then `{member, isbn}` is not a key in general, and
`{member, isbn, date}` is a better choice. The data cannot tell you that; the
requirements can.

**Referential integrity** is the rule that every foreign key value must match an existing
key in the referenced relation (or be NULL). A loan for book 9999 when there is no book 9999
is a **dangling reference**, and a DBMS can refuse to store it.

:::example Choosing keys for a lab inventory
**Problem.** A lab records `Bottle(bottle_id, chemical, room, shelf, opened_on)`. Each
bottle has a printed barcode `bottle_id`. Each shelf position `(room, shelf)` holds at
most one bottle. Which candidate keys are there, and which should be the primary key?

**Plan.** List the attribute sets that the *requirements* say are unique, then check
minimality.

**Solution.**

1. Barcodes are unique by design, so `{bottle_id}` is a superkey. A single attribute is
   automatically minimal, so it is a candidate key.
2. "Each shelf position holds at most one bottle" means no two bottles share
   `(room, shelf)`. So `{room, shelf}` is a superkey. Is it minimal? `{room}` alone is not
   unique (a room has many shelves), nor is `{shelf}` (shelf 1 exists in every room). So
   `{room, shelf}` is a second candidate key.
3. `{chemical}` is not a key: the lab may own two bottles of ethanol.
4. For the primary key, prefer the one that never changes. Bottles get moved between
   shelves, so `{room, shelf}` changes over a bottle's life; the barcode does not. Choose
   `bottle_id`.

**Check.** Every other superkey, such as `{bottle_id, room}`, contains one of the two
candidate keys, as it must.
:::

## Relational algebra: asking questions with operators

Codd's second idea was a small set of operators that take relations as input and produce a
relation as output. Because the output is again a relation, operators can be chained,
just as arithmetic operators can. This is **relational algebra**, and every SQL query you
write is translated by the DBMS into something very like it.

| Operator | Symbol | Result |
|---|---|---|
| **Selection** | $\sigma_{\text{cond}}(R)$ | the tuples of $R$ that satisfy the condition (keeps rows) |
| **Projection** | $\pi_{A,B}(R)$ | only attributes $A, B$ of each tuple, duplicates removed (keeps columns) |
| **Product** | $R \times S$ | every tuple of $R$ paired with every tuple of $S$ |
| **Natural join** | $R \bowtie S$ | pairs of tuples that agree on all attributes with the same name |
| **Union** | $R \cup S$ | tuples in either (same attributes) |
| **Difference** | $R - S$ | tuples in $R$ but not in $S$ |
| **Rename** | $\rho_{\text{new}/\text{old}}(R)$ | the same relation with an attribute renamed |

Here they are in Python, working on lists of dictionaries with set semantics:

```python run
def dedupe(rows):
    """Remove duplicate rows, keeping the first of each (set semantics)."""
    seen, out = set(), []
    for r in rows:
        key = tuple(sorted(r.items()))
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out

def select(R, cond):                 # sigma
    return [r for r in R if cond(r)]

def project(R, attrs):               # pi
    return dedupe([{a: r[a] for a in attrs} for r in R])

def natural_join(R, S):              # bowtie
    out = []
    for r in R:
        for s in S:
            common = r.keys() & s.keys()
            if all(r[a] == s[a] for a in common):
                out.append({**r, **s})
    return dedupe(out)

def rename(R, old, new):             # rho
    return [{(new if a == old else a): v for a, v in r.items()} for r in R]

book = [
    {"isbn": 1001, "title": "Dune", "year": 1965, "publisher_id": 1},
    {"isbn": 1002, "title": "The Hobbit", "year": 1937, "publisher_id": 2},
    {"isbn": 1003, "title": "A Brief History of Time", "year": 1988, "publisher_id": 3},
    {"isbn": 1004, "title": "Children of Dune", "year": 1976, "publisher_id": 1},
]
publisher = [
    {"publisher_id": 1, "name": "Chilton", "city": "Philadelphia"},
    {"publisher_id": 2, "name": "Allen & Unwin", "city": "London"},
    {"publisher_id": 3, "name": "Bantam", "city": "New York"},
]

# Titles of books published by Chilton:
#   pi_title( sigma_name='Chilton'( book JOIN publisher ) )
result = project(select(natural_join(book, publisher),
                        lambda r: r["name"] == "Chilton"),
                 ["title"])
print(result)

# Which cities have a publisher? Projection removes the duplicate rows.
print(project(publisher + publisher, ["city"]))
```

Read the query inside out: join books with their publishers, keep the Chilton rows, keep
only the title column. The same question can be written in more than one way; for
example, selecting Chilton from `publisher` *before* joining gives the same answer with
far less work, because the join then sees one publisher instead of three. Choosing between
equivalent expressions like these is exactly what a **query optimiser** does inside a DBMS.

Union and difference need **union-compatible** relations, with the same attributes.
Difference is how you ask "which X have no Y?":

$$
\pi_{\text{publisher\_id}}(\text{Publisher}) - \pi_{\text{publisher\_id}}(\text{Book})
$$

gives the publishers with no books in the library.

:::example Expressing a question in algebra
**Problem.** Using `Member(member_id, name)`, `Loan(member_id, isbn)` and
`Book(isbn, title, year, publisher_id)`, find the names of members who borrowed a book
published before 1950.

**Plan.** Find the old books, connect them to loans, connect loans to members, keep the
names. Natural join connects relations through shared attribute names (`isbn` between
loans and books, `member_id` between loans and members).

**Solution.**

1. Old books: $\sigma_{\text{year} < 1950}(\text{Book})$.
2. Loans of old books: $\text{Loan} \bowtie \sigma_{\text{year} < 1950}(\text{Book})$.
3. Add the member: $\text{Member} \bowtie (\text{Loan} \bowtie \sigma_{\text{year}<1950}(\text{Book}))$.
4. Keep names: $\pi_{\text{name}}(\dots)$.

```python run
def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        k = tuple(sorted(r.items()))
        if k not in seen:
            seen.add(k); out.append(r)
    return out
def select(R, cond): return [r for r in R if cond(r)]
def project(R, attrs): return dedupe([{a: r[a] for a in attrs} for r in R])
def natural_join(R, S):
    return dedupe([{**r, **s} for r in R for s in S
                   if all(r[a] == s[a] for a in r.keys() & s.keys())])

member = [{"member_id": 1, "name": "Amina"}, {"member_id": 2, "name": "Sam"},
          {"member_id": 3, "name": "Lena"}]
loan = [{"member_id": 1, "isbn": 1002}, {"member_id": 2, "isbn": 1001},
        {"member_id": 3, "isbn": 1002}, {"member_id": 3, "isbn": 1003}]
book = [{"isbn": 1001, "title": "Dune", "year": 1965},
        {"isbn": 1002, "title": "The Hobbit", "year": 1937},
        {"isbn": 1003, "title": "A Brief History of Time", "year": 1988}]

old = select(book, lambda r: r["year"] < 1950)
print(project(natural_join(member, natural_join(loan, old)), ["name"]))
```

**Check.** The only pre-1950 book is *The Hobbit* (1002), borrowed by members 1 and 3,
Amina and Lena. Sam borrowed only *Dune* (1965) and is correctly absent.
:::

Notice what you did *not* write: no loops over files, no "open the loans, then for each
loan look up the book". You described the answer; how to compute it was left to the
operators. SQL takes this one step further and lets you write the description in
something close to English.

## From the model to SQL

**SQL** (Structured Query Language, from IBM's *SEQUEL* of 1974) is the standard language
of relational databases. It has two halves: the **data definition language** (DDL), which
creates and changes schemas, and the **data manipulation language** (DML), which inserts,
changes, deletes and queries rows.

The grey SQL boxes on this page run **SQLite** in your browser. SQLite is a complete DBMS
in a small library; it is built into every Android and iPhone handset and every major web
browser, which very likely makes it the most widely deployed database engine there is.

:::note How SQL boxes on this page work
All SQL boxes on one page share **one** database, which lives in your browser until you
reload the page. Run the boxes in order: later boxes use tables that earlier boxes create.
Each set-up box starts with `DROP TABLE IF EXISTS`, so running it again resets its tables.
:::

Here is the library schema with its keys and rules written down as **constraints**:

```sql run
PRAGMA foreign_keys = ON;   -- SQLite checks foreign keys only when this is on
DROP TABLE IF EXISTS book;
DROP TABLE IF EXISTS publisher;

CREATE TABLE publisher (
    publisher_id INTEGER PRIMARY KEY,
    name         TEXT NOT NULL UNIQUE,
    city         TEXT
);

CREATE TABLE book (
    isbn         INTEGER PRIMARY KEY,
    title        TEXT    NOT NULL,
    year         INTEGER CHECK (year BETWEEN 1450 AND 2100),
    publisher_id INTEGER REFERENCES publisher(publisher_id)
);

INSERT INTO publisher VALUES (1, 'Chilton', 'Philadelphia'),
                             (2, 'Allen & Unwin', 'London'),
                             (3, 'Bantam', 'New York');
INSERT INTO book VALUES (1001, 'Dune', 1965, 1),
                        (1002, 'The Hobbit', 1937, 2),
                        (1003, 'A Brief History of Time', 1988, 3),
                        (1004, 'Children of Dune', 1976, 1);
SELECT * FROM book;
```

Each constraint turns a sentence from the requirements into a rule the DBMS enforces on
every change, forever:

| Constraint | Meaning |
|---|---|
| `PRIMARY KEY` | this column identifies the row: unique and present |
| `NOT NULL` | a value must be given |
| `UNIQUE` | no two rows share this value (NULLs excepted) |
| `CHECK (...)` | every row must make the condition true (or unknown) |
| `REFERENCES t(c)` | a foreign key: the value must exist in `t.c` |

Now try to break the rules. Each of the next three boxes **fails on purpose**, and the error
message names the rule that stopped it:

```sql run expect-error
INSERT INTO book VALUES (1005, 'Dune Messiah', 1969, 99);   -- no publisher 99
```

```sql run expect-error
INSERT INTO book VALUES (1001, 'A different book', 2001, 1);  -- isbn 1001 is taken
```

```sql run expect-error
INSERT INTO book VALUES (1006, NULL, 2001, 1);              -- a book needs a title
```

The relational algebra queries from earlier become SQL like this. Projection is the list
after `SELECT`, selection is `WHERE`, and the join is `JOIN ... ON`:

```sql run
SELECT b.title
FROM book AS b JOIN publisher AS p ON b.publisher_id = p.publisher_id
WHERE p.name = 'Chilton';
```

You will learn `SELECT` thoroughly in the next lesson and joins in lesson 3.

:::aside Tables are bags, not sets
SQL bends Codd's model in one important way: a SQL table or query result is a **bag**
(a multiset) and may contain duplicate rows. A table without a primary key can hold the
same row twice, and `SELECT city FROM publisher` returns one row per publisher, repeats
and all, unlike the projection $\pi$. You ask for set behaviour with `SELECT DISTINCT`.
SQL made this choice because removing duplicates costs time (it needs sorting or
hashing) and because duplicates are sometimes wanted, for example to count things.
:::

:::aside SQLite's flexible types
Most databases refuse to put text into an `INTEGER` column. SQLite, by default, does not:
it uses **type affinity**, converting a value to the column's type if it can and storing
it as given otherwise. So `INSERT INTO book VALUES (1007, 'X', 'nineteen', 1)` would fail
only because of the `CHECK`, not because of the type. Since version 3.37 you can write
`CREATE TABLE ... ( ... ) STRICT;` to get the strict checking other databases give.
:::

:::warning Common mistakes
1. **Treating row order as meaningful.** Without `ORDER BY` (next lesson), the database may
   return rows in any order, and the order can change when the data or the indexes change.
2. **Deciding keys from today's data.** "No two members share a name *so far*" does not make
   `name` a key. Keys come from the meaning of the data.
3. **Forgetting `PRAGMA foreign_keys = ON` in SQLite.** For backwards compatibility SQLite
   ignores `REFERENCES` unless this is switched on, once per connection. Other DBMSs
   always enforce foreign keys.
4. **Storing lists in one cell** (`"chem, bio, phys"`). You can no longer search, count or
   constrain the parts. Use a separate table instead (lesson 5).
5. **Confusing NULL with 0 or `''`.** NULL means "no value"; 0 is a value.
:::

:::quiz Quick check
- q: "In `Enrolment(student_id, course_id, term, grade)`, a student may take the same course again in a later term, but only once per term. What is the best candidate key?"
  options: ["`{student_id}`", "`{student_id, course_id}`", "`{student_id, course_id, term}`", "`{student_id, course_id, term, grade}`"]
  answer: C
  solution: |
    1. One student has many enrolments, so `{student_id}` repeats: not a key (A).
    2. Retaking a course gives two rows with the same student and course, so B is not a key either.
    3. Once per term means student, course and term together are unique: C is a superkey. Drop any of the three and repeats become possible, so it is minimal: a candidate key.
    4. D is a superkey but not minimal, because it contains C.
- q: "What does the projection $\\pi_{\\text{city}}$ return for a relation whose `city` values are London, London, Paris?"
  options: ["Three tuples: London, London, Paris", "Two tuples: London, Paris", "One tuple: London", "An error, because the values repeat"]
  answer: B
  solution: |
    1. Projection keeps only the `city` attribute of each tuple: London, London, Paris.
    2. A relation is a set, so the two equal tuples become one.
    3. The result is {London, Paris}: **B**. A is what SQL's `SELECT city` (a bag) would give without `DISTINCT`.
- q: "Which statements about relations are true in Codd's model? Select all that apply."
  type: multi
  options: ["A relation cannot contain two identical tuples", "The order of tuples carries meaning", "Every value is atomic", "A foreign key must refer to the primary key of a different relation"]
  answer: [A, C]
  solution: |
    1. A relation is a set of tuples, so duplicates are impossible: A is true.
    2. Sets have no order, so B is false.
    3. The model asks for atomic values (first normal form): C is true.
    4. A foreign key may refer to the same relation, for example `Employee.manager_id` referring to `Employee.employee_id`, and may refer to any candidate key, so D is false.
- q: "With `PRAGMA foreign_keys = ON`, what happens on `INSERT INTO book VALUES (2000, 'Emma', 1815, 42)` if no publisher has id 42?"
  options: ["The row is inserted with `publisher_id` set to NULL", "The row is inserted unchanged", "The insert fails with a FOREIGN KEY constraint error", "SQLite creates publisher 42 automatically"]
  answer: C
  solution: |
    1. `publisher_id` is declared `REFERENCES publisher(publisher_id)`.
    2. With foreign key checking on, a value that does not exist in the referenced column is refused.
    3. So the insert fails: **C**. Without the pragma, SQLite would insert it unchanged (B), which is why the pragma matters.
:::

## Exercises

The Python exercises are checked by tests in the usual way. For SQL exercises, your query
goes inside a `CREATE VIEW answer AS ...` statement, so that the tests can look at its
result. A failing test shows as `CHECK constraint failed:` followed by a message that
says what is wrong.

:::exercise [easy] Projection with set semantics
Write `project(rows, attrs)` that returns a list of dictionaries with only the attributes
in `attrs`, **without duplicates**, keeping the first occurrence of each and the original
order.

```python starter
def project(rows, attrs):
    # your code here
    pass
```

```python tests
staff = [{"name": "Ali", "dept": "Physics", "room": 3},
         {"name": "Bea", "dept": "Physics", "room": 3},
         {"name": "Cy",  "dept": "Chemistry", "room": 7}]
assert project(staff, ["dept"]) == [{"dept": "Physics"}, {"dept": "Chemistry"}], "duplicates must be removed"
assert project(staff, ["dept", "room"]) == [{"dept": "Physics", "room": 3}, {"dept": "Chemistry", "room": 7}]
assert project(staff, ["name"]) == [{"name": "Ali"}, {"name": "Bea"}, {"name": "Cy"}]
assert project([], ["name"]) == [], "an empty relation projects to an empty relation"
```

:::solution
```python
def project(rows, attrs):
    seen = set()
    out = []
    for r in rows:
        key = tuple(r[a] for a in attrs)
        if key not in seen:
            seen.add(key)
            out.append({a: r[a] for a in attrs})
    return out
```
Each projected row is identified by the tuple of its values, which is hashable, so a set
remembers which rows we have already produced. A dictionary itself cannot go in a set
because it is mutable. Keeping a separate list preserves the original order.
:::
:::

:::exercise [easy] A members table with constraints
Create a table `member` with columns:

* `member_id`, an integer primary key;
* `name`, text, required;
* `email`, text, required and unique;
* `joined`, text (a date such as `'2026-01-31'`);
* `fines`, an integer that must never be negative, defaulting to 0 (`DEFAULT 0`).

Then insert two members of your choice.

```sql starter
DROP TABLE IF EXISTS member;
CREATE TABLE member (
    member_id INTEGER PRIMARY KEY
    -- add the other columns here
);
-- insert two members here

SELECT * FROM member;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "member needs 5 columns" CHECK (a IS 1),
  b CONSTRAINT "name and email must be NOT NULL" CHECK (b IS 1),
  c CONSTRAINT "email must be UNIQUE" CHECK (c IS 1),
  d CONSTRAINT "fines needs a CHECK that it is not negative" CHECK (d IS 1),
  e CONSTRAINT "fines should default to 0" CHECK (e IS 1),
  f CONSTRAINT "insert two members" CHECK (f IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM pragma_table_info('member')) = 5,
  (SELECT COUNT(*) FROM pragma_table_info('member') WHERE name IN ('name', 'email') AND "notnull" = 1) = 2,
  (SELECT COUNT(*) FROM pragma_index_list('member') AS il
     JOIN pragma_index_info(il.name) AS ii WHERE il."unique" = 1 AND ii.name = 'email') = 1,
  (SELECT sql FROM sqlite_master WHERE name = 'member') LIKE '%CHECK%fines%>=%0%'
    OR (SELECT sql FROM sqlite_master WHERE name = 'member') LIKE '%fines%CHECK%>=%0%',
  (SELECT dflt_value FROM pragma_table_info('member') WHERE name = 'fines') = '0',
  (SELECT COUNT(*) FROM member) = 2;
```

:::hint
Constraints go after the column's type: `email TEXT NOT NULL UNIQUE`. A check on one
column can be written right after it: `fines INTEGER DEFAULT 0 CHECK (fines >= 0)`.
:::

:::solution
```sql
DROP TABLE IF EXISTS member;
CREATE TABLE member (
    member_id INTEGER PRIMARY KEY,
    name      TEXT NOT NULL,
    email     TEXT NOT NULL UNIQUE,
    joined    TEXT,
    fines     INTEGER DEFAULT 0 CHECK (fines >= 0)
);
INSERT INTO member (name, email, joined) VALUES
    ('Amina Haddad', 'amina@example.org', '2026-01-31'),
    ('Sam Okafor',   'sam@example.org',   '2026-02-14');
SELECT * FROM member;
```
Listing the columns in the `INSERT` lets us leave out `member_id`, which SQLite fills in
automatically for an `INTEGER PRIMARY KEY`, and `fines`, which takes its default of 0.
The tests read the schema back through SQLite's `pragma_table_info` and
`pragma_index_list` functions, which describe a table's columns and indexes as rows.
:::
:::

:::exercise [medium] Is it a superkey?
Write `is_superkey(rows, attrs)` returning `True` if no two rows agree on every attribute
in `attrs`, and `is_candidate_key(rows, attrs)` returning `True` if `attrs` is a superkey
of this instance **and** removing any one attribute makes it stop being one.

```python starter
def is_superkey(rows, attrs):
    pass

def is_candidate_key(rows, attrs):
    pass
```

```python tests
r = [{"a": 1, "b": 1, "c": 5},
     {"a": 1, "b": 2, "c": 5},
     {"a": 2, "b": 1, "c": 6}]
assert is_superkey(r, ["a", "b"])
assert not is_superkey(r, ["a"]), "a = 1 appears twice"
assert is_superkey(r, ["a", "b", "c"])
assert is_candidate_key(r, ["a", "b"])
assert not is_candidate_key(r, ["a", "b", "c"]), "not minimal: {a, b} already works"
assert not is_candidate_key(r, ["c"]), "c is not even a superkey"
assert is_candidate_key(r, ["b", "c"]), "{b, c}: (1,5), (2,5), (1,6) all differ, and neither b nor c alone is unique"
```

:::hint
For minimality you only need to try removing each attribute once: if no set with one
attribute fewer is a superkey, then no smaller subset is either (a subset of a
non-superkey is never a superkey).
:::

:::solution
```python
def is_superkey(rows, attrs):
    seen = set()
    for r in rows:
        k = tuple(r[a] for a in attrs)
        if k in seen:
            return False
        seen.add(k)
    return True

def is_candidate_key(rows, attrs):
    if not is_superkey(rows, attrs):
        return False
    for a in attrs:
        smaller = [x for x in attrs if x != a]
        if is_superkey(rows, smaller):
            return False
    return True
```
The hint's fact is what makes the minimality test cheap: if a set $K$ is not a superkey,
two rows agree on all of $K$, so they also agree on any subset of $K$. Hence checking the
sets with exactly one attribute removed is enough. Remember that on a real schema this
only tells you about one instance; true keys come from the requirements.
:::
:::

:::exercise [medium] Natural join
Write `natural_join(R, S)` for relations given as lists of dictionaries. A pair of rows
joins when they agree on **every** attribute name the two share; the result row has the
attributes of both. If they share no attributes, the result is the Cartesian product.
Keep the order: all matches of the first row of `R` first, and so on.

```python starter
def natural_join(R, S):
    pass
```

```python tests
emp = [{"name": "Ali", "dept": 1}, {"name": "Bea", "dept": 2}, {"name": "Cy", "dept": 3}]
dept = [{"dept": 1, "dname": "Physics"}, {"dept": 2, "dname": "Chemistry"}]
assert natural_join(emp, dept) == [
    {"name": "Ali", "dept": 1, "dname": "Physics"},
    {"name": "Bea", "dept": 2, "dname": "Chemistry"}], "Cy's dept 3 has no match, so Cy drops out"
colours = [{"c": "red"}, {"c": "blue"}]
sizes = [{"s": "S"}, {"s": "L"}]
assert len(natural_join(colours, sizes)) == 4, "no shared attributes: a product, 2 x 2 rows"
x = [{"a": 1, "b": 2}, {"a": 1, "b": 3}]
y = [{"a": 1, "b": 3, "c": 9}]
assert natural_join(x, y) == [{"a": 1, "b": 3, "c": 9}], "rows must agree on both a and b"
assert natural_join([], dept) == []
```

:::solution
```python
def natural_join(R, S):
    out = []
    for r in R:
        for s in S:
            common = r.keys() & s.keys()
            if all(r[a] == s[a] for a in common):
                out.append({**r, **s})
    return out
```
`r.keys() & s.keys()` is the set of shared attribute names. When it is empty, `all(...)`
of nothing is `True`, so every pair matches and we get the product, exactly as the
definition says. This double loop is the **nested-loop join**; lesson 3 shows faster
ways to compute the same result.
:::
:::

:::exercise [hard] All candidate keys of an instance
Write `candidate_keys(rows, attrs)` that returns every candidate key of the given instance
as a sorted list of sorted lists of attribute names. Order the result by size, then
alphabetically. Use `itertools.combinations` to try subsets from smallest to largest.

```python starter
from itertools import combinations

def candidate_keys(rows, attrs):
    pass
```

```python tests
r = [{"id": 1, "room": "A", "shelf": 1, "chem": "ethanol"},
     {"id": 2, "room": "A", "shelf": 2, "chem": "ethanol"},
     {"id": 3, "room": "B", "shelf": 1, "chem": "acetone"}]
assert candidate_keys(r, ["id", "room", "shelf", "chem"]) == [["id"], ["chem", "shelf"], ["room", "shelf"]], candidate_keys(r, ["id", "room", "shelf", "chem"])
assert candidate_keys([{"x": 1, "y": 1}, {"x": 1, "y": 1}], ["x", "y"]) == [], "duplicate rows: no superkey at all"
assert candidate_keys([{"x": 1}], ["x"]) == [["x"]]
```

:::hint
Go through sizes 1, 2, 3, .... A subset is a candidate key if it is a superkey and
contains none of the keys you have already found (those are smaller, so they were found
first). Containment is easy with sets: `set(found) <= set(subset)`.
:::

:::solution
```python
from itertools import combinations

def candidate_keys(rows, attrs):
    def is_superkey(cols):
        seen = set()
        for r in rows:
            k = tuple(r[c] for c in cols)
            if k in seen:
                return False
            seen.add(k)
        return True

    keys = []
    for size in range(1, len(attrs) + 1):
        for cols in combinations(sorted(attrs), size):
            if any(set(k) <= set(cols) for k in keys):
                continue                 # contains a smaller key: not minimal
            if is_superkey(cols):
                keys.append(list(cols))
    return keys
```
Searching by increasing size guarantees that when we test a subset, every smaller key has
already been found, so "superkey and contains no known key" is exactly "minimal
superkey". In this instance `{chem, shelf}` comes out as a key, which shows why instance
keys are not design keys: a second bottle of ethanol on shelf 1 of another room would
break it. The search tries up to $2^n$ subsets, which is fine for the handful of
attributes a real table has.
:::
:::

:::exercise [hard] Relational division: who borrowed them all?
**Division** $R \div S$ answers "for all" questions. If $R$ has attributes
$(\text{member}, \text{isbn})$ and $S$ has $(\text{isbn})$, then $R \div S$ is the set of
members who appear in $R$ with **every** isbn in $S$. Write `divide(R, S)` where
`R` is a list of `(a_value, b_value)` pairs, `S` is a list of `b` values, and the result
is the sorted list of `a` values that are paired with all of `S`.

Then express division with the other operators in a comment. (If $S$ is empty, every
member of $R$ qualifies, since "all of nothing" is vacuously true.)

```python starter
def divide(R, S):
    pass
```

```python tests
loans = [("Amina", 1), ("Amina", 2), ("Amina", 3), ("Sam", 1), ("Sam", 3), ("Lena", 2),
         ("Lena", 1), ("Lena", 3), ("Lena", 3)]
assert divide(loans, [1, 3]) == ["Amina", "Lena", "Sam"]
assert divide(loans, [1, 2, 3]) == ["Amina", "Lena"]
assert divide(loans, [4]) == [], "nobody borrowed book 4"
assert divide(loans, []) == ["Amina", "Lena", "Sam"], "every member qualifies when S is empty"
```

:::hint
Collect, for each member, the set of books they borrowed. A member qualifies when the set
of required books is a subset of theirs. For the algebra: start from every possible
(member, book) pair, take away the pairs that really happened, and you get the pairs
that are *missing*; the members with any missing pair are the ones to exclude.
:::

:::solution
```python
def divide(R, S):
    have = {}
    for a, b in R:
        have.setdefault(a, set()).add(b)
    need = set(S)
    return sorted(a for a, books in have.items() if need <= books)

# In relational algebra, with A = pi_member(R):
#   R / S  =  A  -  pi_member( (A x S) - R )
# (A x S) is every member paired with every needed book; subtracting R leaves the
# pairs that never happened; the members appearing there are missing a book, so we
# remove them from A.
```
The algebraic formula is worth understanding because SQL has no division operator: in
lesson 3 you will write the same "for all" question with a double `NOT EXISTS`, which is
the formula in disguise ("there is no required book that this member has not
borrowed").
:::
:::

:::summary
- A **DBMS** stores data and answers declarative queries, while enforcing rules, handling concurrent users and surviving crashes; **data independence** separates *what* from *how*.
- A **relation** is a set of **tuples** over named **attributes** with **domains**: no order, no duplicates, atomic values. The **schema** is its shape; the **instance** is its current contents.
- A **superkey** identifies tuples uniquely; a **candidate key** is a minimal superkey; the **primary key** is the chosen one; a **foreign key** refers to a key elsewhere, and **referential integrity** forbids dangling references.
- Keys come from the meaning of the data; an instance can only disprove a key.
- **Relational algebra** (selection, projection, product, join, union, difference, rename) builds queries by composing operators on relations; SQL queries are translated into it.
- In SQL, `CREATE TABLE` declares columns and **constraints** (`PRIMARY KEY`, `NOT NULL`, `UNIQUE`, `CHECK`, `REFERENCES`); in SQLite, turn foreign keys on with `PRAGMA foreign_keys = ON`.
- SQL tables are **bags**, not sets: use `DISTINCT` when you need set behaviour.
:::
