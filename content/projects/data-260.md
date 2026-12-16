---
title: "Project: A library database with a Python front end"
---

You can now design a schema, query it with joins and grouping, speed it up with indexes
and protect it with transactions. This project puts all of that into one working system:
the database behind a small library (or, if you prefer, a lab's chemical and equipment
inventory), with a Python program that librarians could actually use. It is the kind of
system that runs in thousands of real libraries, labs and small businesses. Plan the
schema on paper first; a reference design and solution are at the end, folded away.

## What you'll build

A library lends physical **copies** of **books** to **members**. Your program keeps the
catalogue, lends and takes back copies, works out fines, and answers the questions a
librarian asks. A session with the text front end might look like this:

```text
> member Amina Haddad, Amina@Example.org
member 1 added
> book Good Omens; Terry Pratchett, Neil Gaiman; 1990; 1
book 2 added with 1 copy
> borrow 1 2 2026-11-20
copy 3 lent, due 2026-12-11
> borrow 2 2 2026-11-21
sorry: no copy of book 2 is available
> search gaiman
  2  Good Omens (1990) by Terry Pratchett, Neil Gaiman  [0 available]
> overdue 2026-12-01
Sam Okafor <sam@example.org>: Dune (copy 2), 8 days late
> return 3 2026-12-14
returned; fine 1.50
```

**Prefer a lab inventory?** Everything below maps one to one. Members become lab users,
books become *chemicals* or *instrument models*, copies become *bottles* or *individual
instruments* (each with a barcode and a room), and loans become *check-outs*. Instead of
fines, report bottles past their expiry date and instruments not returned. Lesson 5's
worked example gives a starting schema.

## Specification

Your database must:

1. Store **members** (name, unique email, date joined), **authors**, **books** (title, year,
   optional unique ISBN), the **many-to-many** link between books and authors (keeping the
   order of authors), physical **copies** of each book (a barcode and a shelf), and
   **loans** of copies to members (loan date, due date, return date).
2. Be in **BCNF**: every fact stored once. Every table has a primary key; every link is a
   foreign key with a deliberate `ON DELETE` rule; `NOT NULL`, `UNIQUE` and `CHECK`
   constraints express every rule you can (no due date before the loan date, emails in
   lower case, and so on).
3. Guarantee in the **schema itself** that a copy can never be on two open loans at once.
4. Have **indexes** for the queries the front end runs, checked with `EXPLAIN QUERY PLAN`.

Your Python front end must:

5. Add members and books (with several authors and several copies) and **search** books by
   any part of the title or of an author's name, showing how many copies are available.
6. **Borrow**: lend an available copy of a book for 21 days, refusing unknown members,
   members who already hold 5 books, and books with no copy available.
7. **Return**: close the loan of a copy and report the fine, 0.50 per day late.
8. Report **overdue** loans as of a given date (most overdue first), the **most popular**
   books, and a member's **history**.
9. Do every multi-step change in a **transaction**, so that a failure part way leaves the
   database unchanged, and use `?` placeholders for every value that comes from the user.
10. Never crash on bad input: explain the problem and carry on.

Requirement 3 needs a feature you have not met yet: a **partial index**, an index over only
the rows that satisfy a `WHERE` condition. A *unique* partial index over the loans that are
still open means "among open loans, each copy appears at most once", which is exactly the
rule. Try it:

```python run
import sqlite3

conn = sqlite3.connect(":memory:")
conn.executescript("""
CREATE TABLE loan (loan_id INTEGER PRIMARY KEY, copy_id INTEGER NOT NULL,
                   member_id INTEGER NOT NULL, returned TEXT);
CREATE UNIQUE INDEX one_open_loan_per_copy ON loan(copy_id) WHERE returned IS NULL;
INSERT INTO loan (copy_id, member_id, returned) VALUES (7, 1, '2026-10-01');  -- old, closed
INSERT INTO loan (copy_id, member_id, returned) VALUES (7, 2, '2026-11-15');  -- old, closed
INSERT INTO loan (copy_id, member_id, returned) VALUES (7, 3, NULL);          -- open: fine
""")
print("three loans of copy 7, one open:", conn.execute("SELECT COUNT(*) FROM loan").fetchone()[0])
try:
    conn.execute("INSERT INTO loan (copy_id, member_id, returned) VALUES (7, 4, NULL)")
except sqlite3.IntegrityError as e:
    print("second open loan refused:", e)
```

Your program should still check availability itself to give a friendly message, but the
index is the guarantee: even a buggy program, or two librarians clicking at the same
moment, cannot lend one copy twice.

## Leads

**First step.** Before any Python, write the schema as a `.sql` file and draw the
relationships. For each table, write its candidate keys and functional dependencies next to
it, and check BCNF with lesson 5's tests. Then load the schema into SQLite (the `sqlite3`
command-line shell, or a Python script) and insert a few rows by hand, including some that
*should* be refused, to see your constraints fire.

Then build the program one milestone at a time, running it after each.

### Milestone 1: the schema

Get the tables, keys and constraints right before writing any front end.

:::hint
Separate the *book* (a title, written by authors) from the *copy* (a physical object on a
shelf): loans are of copies, searches are of books. Book–author is many-to-many, so it
needs a junction table with a `position` column for the author order. `loan` is a
junction between copy and member with extra columns. Use `INTEGER PRIMARY KEY` surrogate
keys and put `UNIQUE` on natural keys (email, ISBN). Remember `PRAGMA foreign_keys = ON`
on every connection.
:::

### Milestone 2: a data-access layer

Write a class (say `Library`) that owns the connection and has one method per operation:
`add_member`, `add_book`, `search`, `borrow`, `give_back`, `overdue`, `popular`,
`history`. No `print` or `input` inside it.

:::hint
Keeping SQL inside one class, and user interaction outside it, means you can test every
method with an in-memory database (`Library(":memory:")`) and later put a different front
end (a web page, a GUI) on the same class. `conn.row_factory = sqlite3.Row` lets you read
columns by name, `row["title"]`, which makes the code far easier to read than `row[1]`.
:::

### Milestone 3: transactions

`add_book` inserts into four tables; `borrow` checks three rules and then inserts. Make
each one atomic.

:::hint
Open the connection with `isolation_level=None` and write a helper that runs a function
between `BEGIN IMMEDIATE` and `COMMIT`, calling `ROLLBACK` and re-raising if anything goes
wrong (lesson 7). `IMMEDIATE` takes SQLite's write lock at the start, so two programs
borrowing at the same moment cannot both pass the "is a copy free?" check and then
collide. Raise your own exception class (say `LibraryError`) for broken library rules, and
turn `sqlite3.IntegrityError` into it, so the front end can show a clean message.
:::

### Milestone 4: the questions librarians ask

Write `search`, `overdue`, `popular` and `history` as single SQL queries.

:::hint
`search` needs the book's authors as one string: `group_concat` over a subquery ordered by
`position`. Count *available* copies with a correlated `NOT EXISTS` against open loans.
`popular` needs a `LEFT JOIN` from book through copy to loan and `COUNT(l.loan_id)`, so that
never-borrowed books count 0 (lesson 4's vanishing zero). For `overdue`, SQLite's
`julianday` turns dates into day numbers. Pass "today" in as a parameter instead of using
`date('now')`, so that you can test with fixed dates.
:::

### Milestone 5: the front end

Write `handle(lib, line)`, which carries out one typed command and returns the text to
show, and a `main()` loop that reads lines with `input()` and prints `handle`'s answer.

:::hint
Splitting the loop from `handle` means you can test the front end by calling `handle` with
strings, no typing needed. Parse with `str.partition` and `str.split`; catch your
`LibraryError` (rule broken) and `ValueError` (unparseable input) in `handle`, so that no
mistake ever crashes the program. Never build SQL from the typed text: everything goes
through `?` placeholders, including the `%` patterns for `LIKE`
(`params = (f"%{text}%",)`).
:::

### Milestone 6: indexes

Load a few thousand made-up books and loans (a loop, or a recursive CTE as in lesson 6),
then run `EXPLAIN QUERY PLAN` on every query your program uses.

:::hint
SQLite indexes primary keys and `UNIQUE` columns for you, but not foreign keys. The plans
will show `SCAN loan` inside the availability check and the member history until you index
`loan(copy_id)` and `loan(member_id)`. Your partial unique index already covers open loans
by copy. Index `copy(book_id)` and `book_author(author_id)` for the joins. Measure before and
after with `time.perf_counter()`.
:::

## How to test

Test the `Library` class with an in-memory database, so every test starts from a clean,
known state. A few tests in plain Python (or with `unittest` or `pytest`):

```python
lib = Library(":memory:")
amina = lib.add_member("Amina", "amina@example.org")
dune = lib.add_book("Dune", ["Frank Herbert"], 1965, copies=1)

copy_id, due = lib.borrow(amina, dune, "2026-11-01")
assert due == "2026-11-22"
try:
    lib.borrow(amina, dune, "2026-11-02")
    assert False, "the only copy is out"
except LibraryError:
    pass
assert lib.give_back(copy_id, "2026-11-25") == 1.50      # 3 days late
assert not lib.conn.in_transaction                        # nothing left open
```

| Test | Expected |
|---|---|
| Add a member twice with the same email (different capitals) | second one refused |
| Add a book with two authors, then search for the second author | found, authors in order |
| Add a book whose year breaks the `CHECK` | refused, and **no** author or copy rows left behind |
| Borrow the last copy, then borrow again | "no copy available" |
| Borrow as an unknown member | refused |
| A member borrows a 6th book | refused, and their 5 loans unchanged |
| Return on the due date | fine 0.00 |
| Return 3 days late | fine 1.50 |
| Return a copy that is not out | refused |
| Insert a second open loan for a copy **directly in SQL** | refused by the partial index |
| `overdue` on a date before any due date | empty |
| `popular` with a never-borrowed book | it appears with 0 loans |
| A search text containing `'` or `%` | no crash, no SQL error |
| Type nonsense at the prompt | a help message, no crash |

The third row is the transaction test: deliberately make the last step of `add_book` fail
and check that the earlier inserts were rolled back.

## Stretch goals

* **Reservations.** Let members reserve a book that has no copy free; when a copy is
  returned, it is held for the first person in the queue. Model the queue in a table and
  write the hand-over as one transaction.
* **An audit trail with triggers.** Use `CREATE TRIGGER ... AFTER UPDATE ON loan` to write
  every change into a `loan_log` table automatically. This is a small write-ahead-log of
  your own.
* **Full-text search.** SQLite's FTS5 extension builds an inverted index over text. Create
  a `book_fts` virtual table, keep it in step with triggers, and compare `MATCH` with
  `LIKE '%...%'` on 100,000 made-up titles.
* **Two librarians at once.** Run two front ends on the same database file and try to lend
  the last copy from both at the same moment. Observe what `BEGIN IMMEDIATE` and the
  partial index do, and handle `sqlite3.OperationalError: database is locked` with a short
  retry loop.
* **A web front end.** Put the same `Library` class behind a small web framework such as
  Flask, with a page per command. Nothing in `Library` should need to change, which is
  the payoff of milestone 2.
* **Statistics.** Monthly loans with a running total, the busiest weekday, and members
  ranked by loans, all with window functions (lesson 4).

:::challenge Build your own
Here are larger directions, from practical to research-level. Each is open-ended; pick one
and define your own first milestone.

1. **A provenance database for computational experiments.** If you run simulations
   (DFT, molecular dynamics, machine-learning training), design a database that records each
   run's code version, input parameters, structure, cluster job and results, so that you can
   ask "every converged run of this material with a cutoff of at least 500 eV, and their
   band gaps". *Lead:* read how the AiiDA framework models provenance as a graph of
   calculations and data nodes, and look at the ASE database module (`ase.db`), which
   stores atoms objects in SQLite. First milestone: a schema of `run`, `parameter` (one row
   per name/value, or a JSON column; argue which) and `result`, loaded from the output files
   of twenty real runs, answering three questions you actually ask.
2. **Your own tiny relational engine.** Implement a SQL subset (`SELECT`, `WHERE`, `JOIN`,
   `GROUP BY`) in Python: a tokenizer and parser, a translation into lesson 1's relational
   algebra operators, a hash join, and an optional B+ tree index from lesson 6. *Lead:*
   read *Architecture of a Database System* by Hellerstein, Stonebraker and Hamilton for the
   overall structure, and SQLite's own documentation of its query planner. First milestone:
   `SELECT columns FROM table WHERE condition` over CSV files, checked against SQLite on the
   same data. The module *Database internals* (data-360) continues this direction.
3. **Learned indexes.** Kraska and colleagues' paper *The Case for Learned Index Structures*
   (2018) replaces a B-tree with a model that predicts a key's position in the sorted data.
   *Lead:* fit a linear regression to sorted keys (uniform, then log-normal) and record its
   maximum error; a lookup then searches only the window `prediction ± error`. First
   milestone: compare the number of comparisons with lesson 6's B+ tree model for a million
   keys, then try a two-stage "recursive model index".
4. **How good are query optimisers?** Leis and colleagues' paper *How Good Are Query
   Optimizers, Really?* (2015) shows that bad **cardinality estimates** (how many rows each
   step will produce) cause most bad plans. *Lead:* the paper's Join Order Benchmark uses
   the IMDb dataset. First milestone: on your library data, run `ANALYZE`, read the
   statistics SQLite stores in `sqlite_stat1`, and compare the planner's estimated row
   counts with the true counts for joins of three and four tables.
5. **Text-to-SQL.** Large language models can translate questions into SQL. *Lead:* the
   Spider benchmark (Yu and colleagues, 2018) and the newer BIRD benchmark evaluate this by
   **execution accuracy**: does the generated query return the same rows as a correct one?
   First milestone: write twenty questions about your library with hand-written reference
   queries, run a local open model on them, and measure execution accuracy; then study
   which mistakes it makes (joins? NULLs? grouping?), which are often exactly the
   traps this module taught.
:::

## Reference solution

Only open this after you have a working system of your own. It is one good design among
many; compare its structure and its transactions with yours rather than its wording. It
runs as it is (copy it into a file, or into any Python box on this site) and ends with a
scripted session instead of the `input()` loop; call `main()` to use it interactively.

:::solution Show a reference solution
```python
import sqlite3
from datetime import date, timedelta

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS member (
    member_id INTEGER PRIMARY KEY,
    name      TEXT NOT NULL,
    email     TEXT NOT NULL UNIQUE CHECK (email = lower(email) AND email LIKE '%_@_%'),
    joined    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS author (
    author_id INTEGER PRIMARY KEY,
    name      TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS book (
    book_id INTEGER PRIMARY KEY,
    isbn    TEXT UNIQUE,
    title   TEXT NOT NULL,
    year    INTEGER CHECK (year BETWEEN 1000 AND 2100)
);
CREATE TABLE IF NOT EXISTS book_author (
    book_id   INTEGER NOT NULL REFERENCES book(book_id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES author(author_id) ON DELETE RESTRICT,
    position  INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (book_id, author_id)
);
CREATE TABLE IF NOT EXISTS copy (
    copy_id INTEGER PRIMARY KEY,          -- the barcode on the physical copy
    book_id INTEGER NOT NULL REFERENCES book(book_id) ON DELETE RESTRICT,
    shelf   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS loan (
    loan_id   INTEGER PRIMARY KEY,
    copy_id   INTEGER NOT NULL REFERENCES copy(copy_id) ON DELETE RESTRICT,
    member_id INTEGER NOT NULL REFERENCES member(member_id) ON DELETE RESTRICT,
    loan_date TEXT NOT NULL,
    due_date  TEXT NOT NULL,
    returned  TEXT,
    CHECK (due_date > loan_date),
    CHECK (returned IS NULL OR returned >= loan_date)
);
-- a copy can be out on at most one open loan: a partial unique index
CREATE UNIQUE INDEX IF NOT EXISTS one_open_loan_per_copy ON loan(copy_id) WHERE returned IS NULL;
CREATE INDEX IF NOT EXISTS loan_member ON loan(member_id);
CREATE INDEX IF NOT EXISTS copy_book ON copy(book_id);
CREATE INDEX IF NOT EXISTS book_author_author ON book_author(author_id);
"""

MAX_LOANS = 5
LOAN_DAYS = 21
FINE_PER_DAY = 0.50


class LibraryError(Exception):
    """A request that breaks a library rule (shown to the user)."""


class Library:
    def __init__(self, path=":memory:"):
        self.conn = sqlite3.connect(path, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    # -- a small helper: run a function inside one transaction ---------------
    def _tx(self, work):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            result = work()
        except Exception:
            self.conn.execute("ROLLBACK")
            raise
        self.conn.execute("COMMIT")
        return result

    # -- adding data ---------------------------------------------------------
    def add_member(self, name, email, joined=None):
        joined = joined or date.today().isoformat()
        try:
            cur = self.conn.execute(
                "INSERT INTO member (name, email, joined) VALUES (?, ?, ?)",
                (name.strip(), email.strip().lower(), joined))
        except sqlite3.IntegrityError as e:
            raise LibraryError(f"cannot add member: {e}") from None
        return cur.lastrowid

    def add_book(self, title, authors, year=None, isbn=None, copies=1, shelf="A1"):
        def work():
            cur = self.conn.execute(
                "INSERT INTO book (isbn, title, year) VALUES (?, ?, ?)", (isbn, title, year))
            book_id = cur.lastrowid
            for pos, name in enumerate(authors, start=1):
                self.conn.execute("INSERT OR IGNORE INTO author (name) VALUES (?)", (name,))
                (author_id,) = self.conn.execute(
                    "SELECT author_id FROM author WHERE name = ?", (name,)).fetchone()
                self.conn.execute("INSERT INTO book_author VALUES (?, ?, ?)",
                                  (book_id, author_id, pos))
            for _ in range(copies):
                self.conn.execute("INSERT INTO copy (book_id, shelf) VALUES (?, ?)",
                                  (book_id, shelf))
            return book_id
        try:
            return self._tx(work)
        except sqlite3.IntegrityError as e:
            raise LibraryError(f"cannot add book: {e}") from None

    # -- queries -------------------------------------------------------------
    def search(self, text):
        """Books whose title or any author contains text, with available copies."""
        pattern = f"%{text}%"
        return self.conn.execute("""
            SELECT b.book_id, b.title, b.year,
                   (SELECT group_concat(name, ', ') FROM
                       (SELECT a.name FROM book_author ba JOIN author a USING (author_id)
                        WHERE ba.book_id = b.book_id ORDER BY ba.position)) AS authors,
                   (SELECT COUNT(*) FROM copy c WHERE c.book_id = b.book_id
                      AND NOT EXISTS (SELECT 1 FROM loan l
                                      WHERE l.copy_id = c.copy_id AND l.returned IS NULL))
                     AS available
            FROM book b
            WHERE b.title LIKE ?
               OR EXISTS (SELECT 1 FROM book_author ba JOIN author a USING (author_id)
                          WHERE ba.book_id = b.book_id AND a.name LIKE ?)
            ORDER BY b.title, b.book_id""", (pattern, pattern)).fetchall()

    def overdue(self, today):
        return self.conn.execute("""
            SELECT m.name, m.email, b.title, l.copy_id, l.due_date,
                   CAST(julianday(?) - julianday(l.due_date) AS INTEGER) AS days_late
            FROM loan l JOIN member m USING (member_id)
                        JOIN copy c USING (copy_id)
                        JOIN book b ON b.book_id = c.book_id
            WHERE l.returned IS NULL AND l.due_date < ?
            ORDER BY days_late DESC, m.name""", (today, today)).fetchall()

    def popular(self, limit=5):
        return self.conn.execute("""
            SELECT b.title, COUNT(l.loan_id) AS loans
            FROM book b LEFT JOIN copy c ON c.book_id = b.book_id
                        LEFT JOIN loan l ON l.copy_id = c.copy_id
            GROUP BY b.book_id
            ORDER BY loans DESC, b.title
            LIMIT ?""", (limit,)).fetchall()

    def history(self, member_id):
        return self.conn.execute("""
            SELECT b.title, l.loan_date, l.due_date, l.returned
            FROM loan l JOIN copy c USING (copy_id) JOIN book b ON b.book_id = c.book_id
            WHERE l.member_id = ?
            ORDER BY l.loan_date, l.loan_id""", (member_id,)).fetchall()

    # -- borrowing and returning: the transactions ---------------------------
    def borrow(self, member_id, book_id, today):
        def work():
            if self.conn.execute("SELECT 1 FROM member WHERE member_id = ?",
                                 (member_id,)).fetchone() is None:
                raise LibraryError(f"no member {member_id}")
            (open_loans,) = self.conn.execute(
                "SELECT COUNT(*) FROM loan WHERE member_id = ? AND returned IS NULL",
                (member_id,)).fetchone()
            if open_loans >= MAX_LOANS:
                raise LibraryError(f"member {member_id} already has {MAX_LOANS} books")
            row = self.conn.execute("""
                SELECT c.copy_id FROM copy c
                WHERE c.book_id = ? AND NOT EXISTS (
                    SELECT 1 FROM loan l WHERE l.copy_id = c.copy_id AND l.returned IS NULL)
                ORDER BY c.copy_id LIMIT 1""", (book_id,)).fetchone()
            if row is None:
                raise LibraryError(f"no copy of book {book_id} is available")
            due = (date.fromisoformat(today) + timedelta(days=LOAN_DAYS)).isoformat()
            self.conn.execute(
                "INSERT INTO loan (copy_id, member_id, loan_date, due_date) VALUES (?, ?, ?, ?)",
                (row["copy_id"], member_id, today, due))
            return row["copy_id"], due
        return self._tx(work)

    def give_back(self, copy_id, today):
        """Return a copy; gives the fine owed (0.0 if on time)."""
        def work():
            loan = self.conn.execute(
                "SELECT loan_id, due_date FROM loan WHERE copy_id = ? AND returned IS NULL",
                (copy_id,)).fetchone()
            if loan is None:
                raise LibraryError(f"copy {copy_id} is not on loan")
            self.conn.execute("UPDATE loan SET returned = ? WHERE loan_id = ?",
                              (today, loan["loan_id"]))
            late = (date.fromisoformat(today) - date.fromisoformat(loan["due_date"])).days
            return max(0, late) * FINE_PER_DAY
        return self._tx(work)


# -- the text front end ----------------------------------------------------------
HELP = """commands:
  member NAME, EMAIL          add a member
  book TITLE; AUTHOR[, AUTHOR...]; YEAR; COPIES
  search TEXT                 find books by title or author
  borrow MEMBER_ID BOOK_ID DATE
  return COPY_ID DATE
  overdue DATE                list overdue loans
  popular                     the most borrowed books
  history MEMBER_ID           a member's loans
  quit"""


def handle(lib, line):
    """Carry out one command and return the text to show."""
    cmd, _, rest = line.strip().partition(" ")
    try:
        if cmd == "member":
            name, email = [p.strip() for p in rest.split(",", 1)]
            return f"member {lib.add_member(name, email)} added"
        if cmd == "book":
            title, authors, year, copies = [p.strip() for p in rest.split(";")]
            book_id = lib.add_book(title, [a.strip() for a in authors.split(",")],
                                   int(year), copies=int(copies))
            return f"book {book_id} added with {copies} cop{'y' if copies == '1' else 'ies'}"
        if cmd == "search":
            rows = lib.search(rest)
            return "\n".join(f"{r['book_id']:>3}  {r['title']} ({r['year']}) by {r['authors']}"
                             f"  [{r['available']} available]" for r in rows) or "no matches"
        if cmd == "borrow":
            member_id, book_id, day = rest.split()
            copy_id, due = lib.borrow(int(member_id), int(book_id), day)
            return f"copy {copy_id} lent, due {due}"
        if cmd == "return":
            copy_id, day = rest.split()
            fine = lib.give_back(int(copy_id), day)
            return f"returned; fine {fine:.2f}" if fine else "returned on time"
        if cmd == "overdue":
            rows = lib.overdue(rest.strip())
            return "\n".join(f"{r['name']} <{r['email']}>: {r['title']} (copy {r['copy_id']}), "
                             f"{r['days_late']} days late" for r in rows) or "nothing overdue"
        if cmd == "popular":
            return "\n".join(f"{r['loans']:>3}  {r['title']}" for r in lib.popular())
        if cmd == "history":
            rows = lib.history(int(rest))
            return "\n".join(f"{r['loan_date']}  {r['title']}  "
                             f"{'returned ' + r['returned'] if r['returned'] else 'still out'}"
                             for r in rows) or "no loans"
        return HELP
    except LibraryError as e:
        return f"sorry: {e}"
    except (ValueError, TypeError):
        return "could not understand that; type help"


def main(path="library.db"):
    lib = Library(path)
    print("Library. Type help for commands.")
    while True:
        line = input("> ")
        if line.strip() == "quit":
            break
        print(handle(lib, line))


# A scripted session (instead of typing): replace with main() to use it for real.
lib = Library()
for line in ["member Amina Haddad, Amina@Example.org",
             "member Sam Okafor, sam@example.org",
             "book Dune; Frank Herbert; 1965; 2",
             "book Good Omens; Terry Pratchett, Neil Gaiman; 1990; 1",
             "borrow 1 1 2026-11-01",
             "borrow 2 1 2026-11-02",
             "borrow 2 1 2026-11-03",
             "borrow 1 2 2026-11-20",
             "search gaiman",
             "overdue 2026-12-01",
             "return 1 2026-12-01",
             "return 1 2026-12-02",
             "member Someone, amina@example.org",
             "popular",
             "history 1"]:
    print(">", line)
    print(handle(lib, line))
```

How it fits together:

* **Schema.** Book and copy are separate, so loans are of physical copies and searches are
  of books. `book_author` is the many-to-many junction, with `position` keeping the author
  order. Every table is in BCNF: each non-key fact (a member's email, a book's title, a
  copy's shelf) depends on its own table's key and nothing else.
* **Rules in the schema.** `UNIQUE` emails stored in lower case (`CHECK (email =
  lower(email))`), date `CHECK`s, and the partial unique index that makes a double loan of
  one copy impossible. Foreign keys use `RESTRICT` where history must be kept (you cannot
  delete a member with loans) and `CASCADE` where a row only makes sense with its parent.
* **Indexes** on the foreign-key columns that the queries join and filter on.
* **Transactions.** `_tx` wraps a function in `BEGIN IMMEDIATE` ... `COMMIT`, rolling back
  on any exception. `add_book` touches four tables and is all-or-nothing; `borrow` checks the
  rules and inserts inside one transaction, so no other program can take the copy between
  the check and the insert.
* **Separation.** `Library` knows SQL and nothing about the keyboard; `handle` knows the
  commands and nothing about SQL; `main` only reads and prints. Every user value reaches
  SQL through `?` placeholders.
* **Errors.** Broken rules become `LibraryError` with a readable message; constraint
  violations are translated into it; unparseable commands are caught in `handle`. The
  program never shows a traceback to a librarian.
:::
