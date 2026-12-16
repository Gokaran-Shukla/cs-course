---
title: "Schema design and normalisation"
minutes: 90
objectives:
  - "Turn written requirements into entities, relationships and tables, including junction tables for many-to-many relationships"
  - "Recognise update, insertion and deletion anomalies and trace them to redundancy"
  - "Reason with functional dependencies: check them, compute attribute closures and find candidate keys"
  - "Test whether a schema is in 1NF, 2NF, 3NF or BCNF, and decompose it losslessly"
  - "Write the final design as SQL with keys, foreign keys and constraints"
---

Here is a real spreadsheet pattern. A lab tracks loans of shared equipment in one sheet:
one row per loan, with the borrower's name, email and group, and the instrument's name,
serial number and location. It works for a month. Then a student changes email and only
some of their rows are updated, so a report emails the old address. A new oscilloscope
arrives but cannot be entered, because a row needs a borrower. The last loan of an old
microscope is deleted, and with it the only record that the microscope exists. Each of
these is a symptom of one disease, **redundancy**, and database theory has a precise cure
for it called **normalisation**. This lesson teaches you to design schemas that cannot
develop these problems, which is the most important skill in this module: queries can be
rewritten in an afternoon, but a bad schema infects every program built on it.

## From requirements to tables

Design starts in words. Read the requirements and look for:

* **Entities**: the things you keep data about, usually nouns. *Member*, *book*, *author*.
* **Attributes**: facts about one entity. A member's *email*, a book's *year*.
* **Relationships**: how entities are connected, usually verbs. A member *borrows* a
  book; an author *writes* a book.

The most important property of a relationship is its **cardinality**: how many of each
side can be linked to one of the other.

| Cardinality | Example | How to store it |
|---|---|---|
| **One-to-many** (1:N) | one publisher, many books | a foreign key on the "many" side: `book.publisher_id` |
| **Many-to-many** (M:N) | a book has several authors; an author writes several books | a **junction table** `book_author(book_id, author_id)` whose primary key is both columns |
| **One-to-one** (1:1) | one member, one library card | a foreign key with `UNIQUE` on either side (or merge the tables) |

The rule for many-to-many is the one beginners miss. You cannot put `author_id` in the
book table (a book may have two authors) nor `book_id` in the author table. The
relationship needs its own table, with one row per link. Attributes that belong to the
*link* rather than to either entity also live there: the date of a loan belongs neither to
the member nor to the book but to the member–book pair at a particular time, so a *loan*
is a junction table with extra columns.

An **entity–relationship (ER) diagram** draws this design. A simple text version:

```text
  PUBLISHER 1 ──────< BOOK >────── AUTHOR          (via BOOK_AUTHOR, M:N)
                       1
                       │
                       ^ many
  MEMBER 1 ─────────< LOAN                         (a loan links one member and one book)
```

Read `1 ──< ` as "one to many". A loan belongs to one member and one book; a member has
many loans; a book has many loans over its life.

:::example Designing a lab inventory
**Problem.** Requirements: *"We keep chemicals in bottles. Each bottle has a barcode,
contains one chemical, sits in one room and has an opening date. Each chemical has a name,
a CAS registry number (unique) and a hazard class. Each room has a number and a safety
officer. A chemical can be bought from several suppliers, and a supplier sells many
chemicals, each at its own catalogue number."* Design the tables.

**Plan.** Find entities, attributes and relationships with their cardinalities, then
apply the storage rules.

**Solution.**

1. Entities: *Chemical*, *Bottle*, *Room*, *Supplier*.
2. Bottle–Chemical: a bottle holds one chemical, a chemical fills many bottles: 1:N, so
   `bottle.chemical_id`.
3. Bottle–Room: 1:N, so `bottle.room_no`.
4. Chemical–Supplier: M:N, with an attribute (catalogue number) that belongs to the pair.
   So a junction table `supplies(chemical_id, supplier_id, catalogue_no)`.
5. The tables:

```text
chemical(chemical_id PK, name, cas_number UNIQUE, hazard_class)
room(room_no PK, safety_officer)
supplier(supplier_id PK, name, phone)
bottle(barcode PK, chemical_id FK, room_no FK, opened_on)
supplies(chemical_id FK, supplier_id FK, catalogue_no, PK(chemical_id, supplier_id))
```

**Check.** Every fact appears once: a supplier's phone number lives in one row of
`supplier`, however many bottles we buy from them. Adding a new supplier needs no bottle;
deleting a bottle loses no chemical. These are exactly the three spreadsheet problems
from the introduction, and the design has none of them.
:::

## What goes wrong in a flat table

To see the disease clearly, here is the library stored the spreadsheet way, one wide
table:

```sql run
DROP TABLE IF EXISTS loan_sheet;
CREATE TABLE loan_sheet (
    member_id INTEGER, member_name TEXT, member_email TEXT,
    book_id INTEGER, title TEXT, author TEXT,
    loan_date TEXT,
    PRIMARY KEY (member_id, book_id, loan_date)
);
INSERT INTO loan_sheet VALUES
 (1, 'Amina', 'amina@example.org', 10, 'Dune',       'Frank Herbert',     '2026-09-03'),
 (1, 'Amina', 'amina@example.org', 11, 'Emma',       'Jane Austen',       '2026-10-11'),
 (1, 'Amina', 'amina@example.org', 10, 'Dune',       'Frank Herbert',     '2026-11-02'),
 (2, 'Sam',   'sam@example.org',   10, 'Dune',       'Frank Herbert',     '2026-09-08'),
 (2, 'Sam',   'sam@example.org',   12, 'Foundation', 'Isaac Asimov',      '2026-10-01');
SELECT * FROM loan_sheet;
```

Amina's email is stored three times; *Dune*'s title and author three times. Now watch
the three **anomalies**:

```sql run
-- Update anomaly: change Amina's email in one row only (as a careless program might)
UPDATE loan_sheet SET member_email = 'amina.h@example.org'
WHERE member_id = 1 AND loan_date = '2026-11-02';
SELECT DISTINCT member_id, member_email FROM loan_sheet ORDER BY member_id;
```

Member 1 now has two emails. Which is right? The database cannot say.

* **Insertion anomaly.** A new member who has borrowed nothing cannot be stored: every
  row needs a `book_id` and `loan_date`, which are part of the primary key.
* **Deletion anomaly.** Delete Sam's *Foundation* loan and the library forgets that it
  owns *Foundation*, or that Asimov wrote it.
* **Update anomaly.** One real-world change (a new email) must be made in many rows, and
  missing one leaves the data contradicting itself.

All three come from storing facts about *members* and facts about *books* in a table whose
rows are about *loans*. The theory below makes "facts about" precise.

## Functional dependencies

:::definition Functional dependency
For sets of attributes $X$ and $Y$ of a relation, the **functional dependency**
$X \to Y$ ("$X$ determines $Y$") holds when any two tuples that agree on $X$ must also
agree on $Y$. For each value of $X$ there is only one possible value of $Y$.
:::

In the loan sheet:

* `member_id → member_name, member_email` (a member has one name and one email);
* `book_id → title, author`;
* `member_id, book_id, loan_date → everything` (it is the key).

But not `title → book_id`: two different books may share a title. Like keys,
functional dependencies come from the **meaning** of the data, and an instance can only
disprove one. A key is a special case: $K$ is a superkey exactly when $K \to$ (all
attributes).

```python run
def fd_holds(rows, X, Y):
    """Does X -> Y hold in this instance? (It can only be disproved by data.)"""
    seen = {}
    for r in rows:
        x = tuple(r[a] for a in X)
        y = tuple(r[a] for a in Y)
        if x in seen and seen[x] != y:
            return False
        seen[x] = y
    return True

sheet = [
    {"member_id": 1, "email": "amina@example.org",   "book_id": 10, "title": "Dune"},
    {"member_id": 1, "email": "amina.h@example.org", "book_id": 11, "title": "Emma"},
    {"member_id": 2, "email": "sam@example.org",     "book_id": 10, "title": "Dune"},
]
print("member_id -> email:", fd_holds(sheet, ["member_id"], ["email"]))   # broken by the update
print("book_id -> title:  ", fd_holds(sheet, ["book_id"], ["title"]))
```

From some dependencies, others follow. If `member_id → group` and `group → building`, then
`member_id → building`. **Armstrong's axioms** are three rules that derive every
dependency that follows logically:

1. **Reflexivity:** if $Y \subseteq X$, then $X \to Y$ (trivial dependencies).
2. **Augmentation:** if $X \to Y$, then $XZ \to YZ$ for any $Z$.
3. **Transitivity:** if $X \to Y$ and $Y \to Z$, then $X \to Z$.

In practice you rarely apply the axioms by hand. Instead you compute the **closure** of a
set of attributes $X$, written $X^+$: every attribute that $X$ determines. The algorithm is
simple: start with $X$; whenever a dependency's left side is already inside your set, add
its right side; repeat until nothing changes.

```python run
def closure(X, fds):
    """Attribute closure X+. fds is a list of (lhs, rhs) pairs of strings,
    one letter per attribute, e.g. ("AB", "C") means AB -> C."""
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs)
                changed = True
    return result

# R(A, B, C, D, E) with A -> B, B -> C, CD -> E
F = [("A", "B"), ("B", "C"), ("CD", "E")]
for X in ["A", "AD", "BD", "CD"]:
    print(f"{X}+ = {''.join(sorted(closure(X, F)))}")
```

Closures answer the important questions directly:

* Does $X \to Y$ follow from the dependencies? Exactly when $Y \subseteq X^+$.
* Is $X$ a superkey of $R$? Exactly when $X^+$ contains every attribute of $R$.
* Is $X$ a candidate key? When it is a superkey and no proper subset is.

Above, $AD^+ = ABCDE$, all of $R$, so $AD$ is a superkey. Neither $A^+ = ABC$ nor
$D^+ = D$ is everything, so $AD$ is a candidate key. A useful shortcut: an attribute that
never appears on the right side of any dependency (here $A$ and $D$) can be determined by
nothing else, so it must belong to **every** key.

## Normal forms

A **normal form** is a condition on a schema and its dependencies that rules out a kind
of redundancy. Each is stricter than the one before. An attribute is **prime** if it
belongs to some candidate key.

| Normal form | Condition | Problem it removes |
|---|---|---|
| **1NF** | every value is atomic; no repeating groups | lists in cells (`"chem, bio"`), columns `phone1, phone2, phone3` |
| **2NF** | 1NF, and no non-prime attribute depends on **part** of a candidate key | facts about part of a composite key |
| **3NF** | for every non-trivial $X \to A$: $X$ is a superkey **or** $A$ is prime | also facts about non-key attributes (transitive dependencies) |
| **BCNF** (Boyce–Codd) | for every non-trivial $X \to A$: $X$ is a superkey | every redundancy caused by functional dependencies |

The informal summary, a well-known mnemonic: every non-key attribute must depend on
"**the key, the whole key, and nothing but the key**". 2NF is "the whole key", 3NF
"nothing but the key", and BCNF applies the rule to key attributes too.

Some examples:

* `Enrolment(student_id, course_id, student_name, grade)` with key
  `(student_id, course_id)` is **not 2NF**: `student_id → student_name` depends on part
  of the key. Every enrolment repeats the student's name.
* `Student(student_id, dept, dept_head)` with `student_id → dept` and
  `dept → dept_head` is 2NF (the key is a single attribute, so there are no parts) but
  **not 3NF**: `dept → dept_head`, and `dept` is not a superkey. Every student in a
  department repeats its head.
* `Tutoring(student, course, tutor)`, where each tutor teaches one course and each
  student has one tutor per course: `{student, course} → tutor` and `tutor → course`.
  The candidate keys are `{student, course}` and `{student, tutor}`. The dependency
  `tutor → course` has a non-superkey on the left, so this is **not BCNF**; but `course`
  is prime, so it **is 3NF**. The redundancy is real: a tutor's course is repeated for
  every student they tutor.

The loan sheet breaks 2NF: its key is `(member_id, book_id, loan_date)`, yet
`member_id → member_name` and `book_id → title` depend on parts of it.

## Decomposition: splitting tables without losing information

The cure for a violation is to **decompose**: split the relation into smaller ones, each
holding one kind of fact, that can be joined back together. Not every split is safe.

:::definition Lossless-join decomposition
Splitting $R$ into $R_1$ and $R_2$ is **lossless** if joining the two projections always
gives back exactly $R$, with no extra rows. A sufficient and necessary test, for
dependencies: the shared attributes $R_1 \cap R_2$ are a superkey of $R_1$ or of $R_2$,
that is, $(R_1 \cap R_2)^+ \supseteq R_1$ or $(R_1 \cap R_2)^+ \supseteq R_2$.
:::

A bad split loses information by *adding* rows that never existed, called **spurious
tuples**:

```python run
loans = [
    {"member": "Amina", "book": "Dune",       "date": "2026-11-02"},
    {"member": "Sam",   "book": "Foundation", "date": "2026-11-02"},
]
# Split into (member, date) and (book, date): the shared attribute is only `date`,
# which is not a key of either part.
part1 = [{"member": r["member"], "date": r["date"]} for r in loans]
part2 = [{"book": r["book"], "date": r["date"]} for r in loans]
joined = [{**a, **b} for a in part1 for b in part2 if a["date"] == b["date"]]
for r in joined:
    print(r, "" if r in loans else "  <- spurious!")
```

After the join, the data claims Amina borrowed *Foundation*. With four rows instead of two
we no longer know who borrowed what: that information is lost.

**The BCNF decomposition algorithm.** While some relation $R_i$ has a violating
dependency $X \to Y$ (with $X$ not a superkey of $R_i$), replace $R_i$ by two relations:
$X \cup X^+$ (restricted to $R_i$), and $R_i$ minus the attributes $X$ determines.
The shared attributes are exactly $X$, which is a key of the first part, so each step is
lossless.

:::example Normalising the loan sheet
**Problem.** Decompose `LoanSheet(member_id, member_name, member_email, book_id, title,
author, loan_date)` into BCNF. Write M, N, E, B, T, A, D for the attributes. The
dependencies: $M \to NE$, $B \to TA$, and the key $MBD$.

**Plan.** Find a violation, split, and repeat on each part.

**Solution.**

1. $M^+ = MNE$, which is not all of $R$, so $M$ is not a superkey and $M \to NE$ violates
   BCNF.
2. Split into $R_1 = MNE$ (member facts) and $R_2 = MBTAD$ (everything except $N, E$).
   Shared attribute $M$; $M^+ \supseteq R_1$, so the split is lossless.
3. In $R_1$, $M$ is the key, so $R_1$ is BCNF.
4. In $R_2$, $B^+ = BTA \ne R_2$, so $B \to TA$ violates. Split into $R_3 = BTA$ and
   $R_4 = MBD$.
5. $R_3$ has key $B$; $R_4$ has key $MBD$ and no other dependencies. Both are BCNF.

```python run
from itertools import combinations

def closure(X, fds):
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs); changed = True
    return result

def violation(R, fds):
    """A BCNF violation X -> Y inside R (using all of fds), or None."""
    for size in range(1, len(R)):
        for X in combinations(sorted(R), size):
            c = closure(X, fds) & set(R)
            if c != set(X) and c != set(R):
                return "".join(X), "".join(sorted(c - set(X)))
    return None

def bcnf(R, fds):
    todo, done = [R], []
    while todo:
        r = todo.pop()
        v = violation(r, fds)
        if v is None:
            done.append(r)
        else:
            X, Y = v
            todo.append("".join(sorted(set(X) | set(Y))))
            todo.append("".join(sorted(set(r) - set(Y))))
            print(f"  {r}: {X} -> {Y} violates BCNF, split into "
                  f"{todo[-2]} and {todo[-1]}")
    return sorted(done)

F = [("M", "NE"), ("B", "TA")]
print(bcnf("MNEBTAD", F))
```

**Check.** The result is member(M, N, E), book(B, T, A) and loan(M, B, D): precisely the
three tables a sensible designer would draw. The email now lives in one row, a member can
exist without loans, and deleting a loan deletes only the loan.
:::

BCNF decomposition always succeeds and is always lossless, but occasionally it cannot
keep every dependency checkable inside a single table (the tutoring example: splitting
off `tutor → course` leaves `{student, course} → tutor` spanning two tables). Such a
decomposition is not **dependency preserving**. The alternative, the **3NF synthesis
algorithm** (one table per dependency of a minimal cover, plus a key), is always lossless
*and* dependency preserving, at the price of the small redundancy 3NF allows. In practice
designers aim for BCNF and accept 3NF in these rare cases.

## Design in practice

Theory tells you *what* is redundant; a few practical habits finish the job.

* **Surrogate keys.** A **natural key** comes from the data (an ISBN, an email). A
  **surrogate key** is an invented number (`member_id INTEGER PRIMARY KEY`). Use
  surrogates for things whose natural identifiers can change or be missing (people
  change email; old books have no ISBN), and add `UNIQUE` on the natural key to keep its
  guarantee.
* **Declare every rule you know.** `NOT NULL`, `UNIQUE`, `CHECK` and `REFERENCES` turn the
  requirements into guarantees, so no buggy program can break them.
* **Choose what happens on delete.** `ON DELETE CASCADE` deletes child rows with their
  parent (a member's reservations), `ON DELETE RESTRICT` forbids deleting a parent that
  still has children (a book with loan history), `ON DELETE SET NULL` keeps the child and
  forgets the link.
* **Denormalise only on purpose.** Read-heavy systems sometimes store a copy (for example a
  `loan_count` column on `book`) to avoid recomputing it. That re-introduces an update
  anomaly, so do it only when you have measured a need, and keep the copy in step
  automatically (with a trigger, or in one place in the code).

Here is the library as a normalised schema. The `book_author` junction table handles
books with several authors:

```sql run
PRAGMA foreign_keys = ON;
DROP TABLE IF EXISTS loan;
DROP TABLE IF EXISTS book_author;
DROP TABLE IF EXISTS book;
DROP TABLE IF EXISTS author;
DROP TABLE IF EXISTS member;

CREATE TABLE member (
    member_id INTEGER PRIMARY KEY,
    name      TEXT NOT NULL,
    email     TEXT NOT NULL UNIQUE
);
CREATE TABLE author (
    author_id INTEGER PRIMARY KEY,
    name      TEXT NOT NULL
);
CREATE TABLE book (
    book_id INTEGER PRIMARY KEY,
    isbn    TEXT UNIQUE,                 -- natural key, may be missing for old books
    title   TEXT NOT NULL,
    year    INTEGER CHECK (year > 0)
);
CREATE TABLE book_author (             -- M:N junction table
    book_id   INTEGER NOT NULL REFERENCES book(book_id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES author(author_id) ON DELETE RESTRICT,
    position  INTEGER NOT NULL DEFAULT 1, -- first author, second author, ...
    PRIMARY KEY (book_id, author_id)
);
CREATE TABLE loan (
    loan_id   INTEGER PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES member(member_id) ON DELETE RESTRICT,
    book_id   INTEGER NOT NULL REFERENCES book(book_id) ON DELETE RESTRICT,
    loan_date TEXT NOT NULL,
    due_date  TEXT NOT NULL,
    returned  TEXT,
    CHECK (due_date > loan_date)
);
INSERT INTO author VALUES (1, 'Terry Pratchett'), (2, 'Neil Gaiman');
INSERT INTO book VALUES (1, '9780552137034', 'Good Omens', 1990);
INSERT INTO book_author VALUES (1, 1, 1), (1, 2, 2);
SELECT b.title, a.name, ba.position
FROM book b JOIN book_author ba ON ba.book_id = b.book_id
            JOIN author a ON a.author_id = ba.author_id
ORDER BY ba.position;
```

SQLite can describe the result back to you. `pragma_foreign_key_list` lists a table's
foreign keys:

```sql run
SELECT "table" AS refers_to, "from" AS column_name, on_delete
FROM pragma_foreign_key_list('loan');
```

:::warning Common mistakes
1. **A foreign key on the wrong side of a 1:N relationship.** It goes on the "many" side:
   `book.publisher_id`, never a list of book ids in `publisher`.
2. **Modelling M:N with columns** such as `author1`, `author2`, `author3`. The fourth
   author has nowhere to go, and "books by X" needs three conditions. Use a junction table.
3. **Deciding dependencies from sample data.** In a small sample, `title → author` may
   look true. Ask what the data *means*.
4. **Splitting tables arbitrarily.** Every decomposition must be lossless: the shared
   columns must be a key of one side, or the join invents rows.
5. **Normalising away facts that change over time.** A loan's price or a sale's address
   should be copied into the loan or sale row, because it records *what was true then*.
   That is not redundancy: it is a different fact from the book's current price.
6. **Forgetting `UNIQUE` on a natural key** after introducing a surrogate key, which lets
   the same email be registered twice.
:::

:::quiz Quick check
- q: "Each course has one lecturer; each lecturer teaches many courses; each student takes many courses. How should student–course enrolments be stored?"
  options: ["A `course_ids` column in `student` holding a comma-separated list", "A `student_id` column in `course`", "A junction table `enrolment(student_id, course_id)` with both columns as its primary key", "Columns `course1`, `course2`, ... in `student`"]
  answer: C
  solution: |
    1. Student–course is many-to-many: a student takes many courses and a course has many students.
    2. A many-to-many relationship needs its own table with one row per link: **C**.
    3. A breaks 1NF (a list in a cell). B allows only one student per course. D limits the number of courses and makes queries clumsy.
- q: "R(A, B, C, D) has dependencies A → B and B → C. What is $A^+$?"
  options: ["`{A}`", "`{A, B}`", "`{A, B, C}`", "`{A, B, C, D}`"]
  answer: C
  solution: |
    1. Start with {A}.
    2. A → B applies (A is in the set): add B, giving {A, B}.
    3. B → C now applies: add C, giving {A, B, C}.
    4. No rule produces D, so stop: **{A, B, C}**. A is therefore not a key, since D is missing.
- q: "`Student(student_id, dept, dept_head)` with student_id → dept and dept → dept_head. Which statements are true? Select all that apply."
  type: multi
  options: ["It is in 2NF", "It is in 3NF", "`dept → dept_head` causes redundancy", "Splitting into (student_id, dept) and (dept, dept_head) is lossless"]
  answer: [A, C, D]
  solution: |
    1. The only key is {student_id}, a single attribute, so nothing can depend on *part* of it: 2NF holds (A).
    2. `dept → dept_head` has a non-superkey on the left and a non-prime attribute on the right: 3NF fails (B is false).
    3. Every student of a department repeats the head's name: redundancy (C).
    4. The shared attribute `dept` is a key of (dept, dept_head), so the split is lossless (D).
- q: "Splitting R(member, book, date) into (member, date) and (book, date) is lossy. Why?"
  options: ["The parts have different numbers of columns", "The shared attribute `date` is not a superkey of either part, so the join can create spurious rows", "Dates cannot be part of a key", "Decompositions are always lossy"]
  answer: B
  solution: |
    1. The lossless test asks whether the shared attributes are a superkey of one part.
    2. Here the only shared attribute is `date`. Several members borrow on the same date, and several books are borrowed on the same date, so `date` determines neither.
    3. Joining on `date` then pairs every member with every book of that day, creating spurious rows: **B**.
:::

## Exercises

In these exercises, attributes are single letters and a set of dependencies is a list of
pairs of strings, as in the lesson: `("AB", "C")` means $AB \to C$.

:::exercise [easy] Does the dependency hold?
Write `fd_holds(rows, X, Y)` that returns `True` if the functional dependency $X \to Y$
is not contradicted by the rows (lists of dictionaries; `X` and `Y` are lists of
attribute names).

```python starter
def fd_holds(rows, X, Y):
    pass
```

```python tests
rows = [{"a": 1, "b": 2, "c": 3}, {"a": 1, "b": 2, "c": 4}, {"a": 2, "b": 5, "c": 3}]
assert fd_holds(rows, ["a"], ["b"])
assert not fd_holds(rows, ["a"], ["c"]), "a = 1 appears with c = 3 and c = 4"
assert fd_holds(rows, ["a", "c"], ["b"])
assert not fd_holds(rows, ["c"], ["b"]), "c = 3 appears with b = 2 and b = 5"
assert fd_holds(rows, ["b"], ["a"])
assert fd_holds([], ["a"], ["b"]), "an empty instance contradicts nothing"
```

:::solution
```python
def fd_holds(rows, X, Y):
    seen = {}
    for r in rows:
        x = tuple(r[a] for a in X)
        y = tuple(r[a] for a in Y)
        if x in seen and seen[x] != y:
            return False
        seen[x] = y
    return True
```
For each value of $X$ we remember the first $Y$ value seen; a different $Y$ for the same
$X$ disproves the dependency. One pass, with a dictionary: $O(n)$. Remember the direction
of the logic: `True` only means "not contradicted *here*".
:::
:::

:::exercise [easy] Attribute closure
Write `closure(X, fds)` returning the set of attributes (single letters) determined by
the string `X`.

```python starter
def closure(X, fds):
    pass
```

```python tests
F = [("A", "B"), ("B", "C"), ("CD", "E")]
assert closure("A", F) == {"A", "B", "C"}
assert closure("AD", F) == {"A", "B", "C", "D", "E"}
assert closure("D", F) == {"D"}
assert closure("E", F) == {"E"}
G = [("AB", "C"), ("C", "A"), ("C", "D")]
assert closure("BC", G) == {"A", "B", "C", "D"}, "C gives A and D; then AB gives C again"
assert closure("", F) == set()
```

:::hint
Keep applying every dependency whose left side is already inside your result, until a
full pass over the list adds nothing new.
:::

:::solution
```python
def closure(X, fds):
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs)
                changed = True
    return result
```
Each pass either adds at least one attribute or ends the loop, so there are at most as
many passes as attributes. The loop must repeat because a dependency earlier in the list
may become usable only after a later one fires (in `F`, if the list were reversed,
`CD -> E` could not fire until `B -> C` had run).
:::
:::

:::exercise [medium] Every candidate key
Write `candidate_keys(R, fds)` that returns all candidate keys of the relation `R` (a
string of attribute letters) as a sorted list of strings, each with its letters sorted.
The starter includes a working `closure`.

```python starter
from itertools import combinations

def closure(X, fds):
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs); changed = True
    return result

def candidate_keys(R, fds):
    pass
```

```python tests
assert candidate_keys("ABCDE", [("A", "B"), ("B", "C"), ("CD", "E")]) == ["AD"]
assert candidate_keys("SCT", [("SC", "T"), ("T", "C")]) == ["CS", "ST"], "the tutoring example has two keys"
assert candidate_keys("AB", []) == ["AB"], "no dependencies: only the whole relation is a key"
assert candidate_keys("ABC", [("A", "B"), ("B", "C"), ("C", "A")]) == ["A", "B", "C"]
```

:::hint
Try subsets of `R` from size 1 upwards; a subset is a candidate key if its closure covers
`R` and it contains no key found earlier. For speed on bigger schemas, use the fact that
attributes appearing on no right-hand side must be in every key.
:::

:::solution
```python
from itertools import combinations

def closure(X, fds):
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs); changed = True
    return result

def candidate_keys(R, fds):
    keys = []
    for size in range(1, len(R) + 1):
        for X in combinations(sorted(R), size):
            if any(set(k) <= set(X) for k in keys):
                continue                       # contains a key: not minimal
            if set(R) <= closure(X, fds):
                keys.append("".join(X))
    return sorted(keys)
```
This is the instance-based search of lesson 1's last exercise, but now driven by
dependencies, so the keys it finds are true for *every* instance that satisfies them.
In the cycle $A \to B \to C \to A$, any one attribute determines the others, so there are
three single-attribute keys.
:::
:::

:::exercise [medium] Courses, students and enrolments
Write the DDL for this requirement: *"Students (id, name) take courses (a text code such
as `'CS101'`, and a title). A student may take a course once per term (such as
`'2026-autumn'`) and gets a grade. If a student is deleted, their enrolments are deleted
too. A course with enrolments may not be deleted."* Create tables `student`, `course`
and `enrolment`. All names and titles are required.

```sql starter
PRAGMA foreign_keys = ON;
DROP TABLE IF EXISTS enrolment;
DROP TABLE IF EXISTS student;
DROP TABLE IF EXISTS course;
CREATE TABLE student (student_id INTEGER PRIMARY KEY);
CREATE TABLE course (course_id TEXT PRIMARY KEY);
CREATE TABLE enrolment (student_id INTEGER);
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "student needs a NOT NULL name and course a NOT NULL title" CHECK (a IS 1),
  b CONSTRAINT "enrolment needs student_id, course_id, term and grade" CHECK (b IS 1),
  c CONSTRAINT "the primary key of enrolment should be (student_id, course_id, term)" CHECK (c IS 1),
  d CONSTRAINT "enrolment.student_id should reference student with ON DELETE CASCADE" CHECK (d IS 1),
  e CONSTRAINT "enrolment.course_id should reference course with ON DELETE RESTRICT" CHECK (e IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM pragma_table_info('student') WHERE name = 'name' AND "notnull" = 1)
  + (SELECT COUNT(*) FROM pragma_table_info('course') WHERE name = 'title' AND "notnull" = 1) = 2,
  (SELECT COUNT(*) FROM pragma_table_info('enrolment')
     WHERE name IN ('student_id', 'course_id', 'term', 'grade')) = 4,
  (SELECT group_concat(name, ',') FROM (SELECT name FROM pragma_table_info('enrolment')
     WHERE pk > 0 ORDER BY name)) = 'course_id,student_id,term',
  (SELECT COUNT(*) FROM pragma_foreign_key_list('enrolment')
     WHERE "table" = 'student' AND "from" = 'student_id' AND on_delete = 'CASCADE') = 1,
  (SELECT COUNT(*) FROM pragma_foreign_key_list('enrolment')
     WHERE "table" = 'course' AND "from" = 'course_id' AND on_delete = 'RESTRICT') = 1;
```

:::solution
```sql
PRAGMA foreign_keys = ON;
DROP TABLE IF EXISTS enrolment;
DROP TABLE IF EXISTS student;
DROP TABLE IF EXISTS course;
CREATE TABLE student (
    student_id INTEGER PRIMARY KEY,
    name       TEXT NOT NULL
);
CREATE TABLE course (
    course_id TEXT PRIMARY KEY,
    title     TEXT NOT NULL
);
CREATE TABLE enrolment (
    student_id INTEGER NOT NULL REFERENCES student(student_id) ON DELETE CASCADE,
    course_id  TEXT    NOT NULL REFERENCES course(course_id)   ON DELETE RESTRICT,
    term       TEXT    NOT NULL,
    grade      TEXT,
    PRIMARY KEY (student_id, course_id, term)
);
```
Student–course is many-to-many with attributes of the link (term, grade), so it becomes a
junction table. "Once per term" makes `(student_id, course_id, term)` the key: a student
can retake a course in another term. The two delete rules come straight from the
requirements. `grade` may be NULL while the term is still running. The child table is
dropped first in the starter because, with foreign keys on, a parent table should not
disappear while rows still refer to it.
:::
:::

:::exercise [hard] Find a BCNF violation
Write `bcnf_violation(R, fds)` that returns the first BCNF violation in relation `R` as a
pair `(X, Y)` of sorted strings, or `None` if `R` is in BCNF. Use all dependencies that
follow from `fds` (through closures), not just those listed, and search subsets `X` of `R`
by increasing size, in the order `itertools.combinations(sorted(R), size)` gives. For each
`X`, let `C` be its closure restricted to `R`. `X` is a violation when `C` is bigger than
`X` but not all of `R`; then `Y` is `C` minus `X`.

```python starter
from itertools import combinations

def closure(X, fds):
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs); changed = True
    return result

def bcnf_violation(R, fds):
    pass
```

```python tests
assert bcnf_violation("ABCD", [("A", "B"), ("B", "C")]) == ("A", "BC")
assert bcnf_violation("SCT", [("SC", "T"), ("T", "C")]) == ("T", "C"), "the tutoring example is not BCNF"
assert bcnf_violation("AB", [("A", "B")]) is None
assert bcnf_violation("ABC", [("A", "B"), ("B", "A")]) == ("A", "B")
assert bcnf_violation("BTA", [("M", "NE"), ("B", "TA")]) is None, "B is a key of BTA"
assert bcnf_violation("AC", [("A", "B"), ("B", "C")]) is None, "A -> C follows from the FDs, and A is a key of AC"
assert bcnf_violation("ACD", [("A", "B"), ("B", "C")]) == ("A", "C"), "the implied A -> C violates BCNF in ACD"
```

:::hint
Why the restriction to `R`? When `R` is part of a decomposed schema, dependencies may pass
through attributes that are no longer in `R` (in the last two tests, $A \to B \to C$
implies $A \to C$ although `B` is gone). Computing closures with all of `fds` and then
intersecting with `R` finds exactly these implied dependencies.
:::

:::solution
```python
from itertools import combinations

def closure(X, fds):
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs); changed = True
    return result

def bcnf_violation(R, fds):
    for size in range(1, len(R)):
        for X in combinations(sorted(R), size):
            C = closure(X, fds) & set(R)
            if C != set(X) and C != set(R):
                return "".join(X), "".join(sorted(C - set(X)))
    return None
```
$X$ determines more than itself (a non-trivial dependency) but not all of $R$ (so $X$ is
not a superkey): exactly the BCNF condition. Subsets of size `len(R)` are skipped because
$R$ itself is always a superkey. The search looks at up to $2^{|R|}$ subsets, which is
fine for schemas of a dozen attributes; deciding BCNF for a decomposed schema is in fact
computationally hard in general, so no shortcut works for every case. Put this function in
a loop that splits on each violation and you have the full BCNF decomposition algorithm
from the worked example.
:::
:::

:::exercise [hard] Is the split lossless?
Write `lossless(R1, R2, fds)` that returns `True` if decomposing $R_1 \cup R_2$ into
`R1` and `R2` (strings of letters) is lossless, using the test from the lesson. Then use
it to check the loan-sheet decomposition and the bad (member, date) / (book, date) split.

```python starter
def closure(X, fds):
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs); changed = True
    return result

def lossless(R1, R2, fds):
    pass
```

```python tests
F = [("M", "NE"), ("B", "TA")]
assert lossless("MNE", "MBTAD", F), "M is a key of MNE"
assert lossless("BTA", "MBD", F), "B is a key of BTA"
assert not lossless("MD", "BD", [("MBD", "MBD")]), "D alone is a key of neither part"
assert lossless("AB", "BC", [("B", "C")])
assert not lossless("AB", "BC", [("C", "B")]), "B determines neither A nor C"
assert not lossless("AB", "CD", []), "no shared attributes: the join is a Cartesian product"
```

:::hint
Compute the shared attributes `S = set(R1) & set(R2)`, then its closure. The split is
lossless when that closure contains all of `R1` or all of `R2`.
:::

:::solution
```python
def closure(X, fds):
    result = set(X)
    changed = True
    while changed:
        changed = False
        for lhs, rhs in fds:
            if set(lhs) <= result and not set(rhs) <= result:
                result |= set(rhs); changed = True
    return result

def lossless(R1, R2, fds):
    shared = set(R1) & set(R2)
    c = closure(shared, fds)
    return set(R1) <= c or set(R2) <= c
```
If the shared attributes are a key of, say, `R1`, then each row of `R2` matches **at most
one** row of `R1` in the join, so the join can only reassemble rows that existed. If they
are a key of neither part, a shared value can match several rows on both sides, and the
join pairs them in every combination, creating spurious tuples. With no shared attributes
at all, the closure of the empty set is empty (when no dependency has an empty left side)
and the join is a full Cartesian product, which is as lossy as it gets.
:::
:::

:::summary
- Design from requirements: **entities** become tables, **attributes** columns, **relationships** foreign keys. A 1:N relationship puts a foreign key on the "many" side; an M:N relationship needs a **junction table**.
- Redundancy causes **update**, **insertion** and **deletion anomalies**.
- A **functional dependency** $X \to Y$ says equal $X$ values force equal $Y$ values. The **closure** $X^+$ finds everything $X$ determines; $X$ is a superkey exactly when $X^+$ is the whole relation.
- **1NF**: atomic values. **2NF**: no dependency on part of a key. **3NF**: every determinant is a superkey or the dependent attribute is prime. **BCNF**: every non-trivial determinant is a superkey.
- Fix violations by **decomposing**. A split is **lossless** when the shared attributes are a key of one part; otherwise the join invents spurious rows.
- BCNF decomposition is always lossless but may not preserve all dependencies; 3NF synthesis preserves them.
- In SQL, state the design fully: primary keys, `UNIQUE` natural keys, `NOT NULL`, `CHECK`, foreign keys with deliberate `ON DELETE` rules. Denormalise only on purpose.
:::
