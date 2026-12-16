---
title: "Joins"
minutes: 85
objectives:
  - "Combine tables with `INNER JOIN`, `LEFT JOIN` and self joins, and predict how many rows result"
  - "Find rows with no match using an anti-join (`LEFT JOIN ... IS NULL` or `NOT EXISTS`)"
  - "Write subqueries with `IN`, `EXISTS` and scalar values, including correlated subqueries"
  - "Explain how nested-loop, hash and sort-merge joins work and what each costs"
---

"Which members have books overdue, and which books?" The members are in one table, the
books in another and the loans in a third. That split is deliberate: lesson 5 will show
that keeping each fact in exactly one place is what stops data going inconsistent. But it
means that nearly every useful question needs data from several tables at once. The
operation that brings them back together is the **join**, and it is the heart of
relational databases. A large company's reporting queries routinely join ten or twenty
tables, and a database engine's speed is judged largely by how well it joins.

## The library database

This lesson's tables: authors, the books they wrote, members, and the loans that connect
members to books. Run the box first.

```sql run
DROP TABLE IF EXISTS loans;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS authors;
DROP TABLE IF EXISTS members;
CREATE TABLE authors (author_id INTEGER PRIMARY KEY, name TEXT NOT NULL, country TEXT);
CREATE TABLE books (book_id INTEGER PRIMARY KEY, title TEXT NOT NULL,
                    author_id INTEGER REFERENCES authors(author_id),
                    year INTEGER, genre TEXT);
CREATE TABLE members (member_id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                      referred_by INTEGER REFERENCES members(member_id));
CREATE TABLE loans (loan_id INTEGER PRIMARY KEY,
                    member_id INTEGER NOT NULL REFERENCES members(member_id),
                    book_id INTEGER NOT NULL REFERENCES books(book_id),
                    loan_date TEXT NOT NULL, due_date TEXT NOT NULL, returned TEXT);
INSERT INTO authors VALUES (1, 'Ursula K. Le Guin', 'USA'), (2, 'Frank Herbert', 'USA'),
  (3, 'Jane Austen', 'UK'), (4, 'Stephen Hawking', 'UK'),
  (5, 'Chimamanda Ngozi Adichie', 'Nigeria'), (6, 'Isaac Asimov', 'USA');
INSERT INTO books VALUES
  (1, 'Dune', 2, 1965, 'Science fiction'),
  (2, 'The Left Hand of Darkness', 1, 1969, 'Science fiction'),
  (3, 'A Wizard of Earthsea', 1, 1968, 'Fantasy'),
  (4, 'The Dispossessed', 1, 1974, 'Science fiction'),
  (5, 'Pride and Prejudice', 3, 1813, 'Classic'),
  (6, 'Emma', 3, 1815, 'Classic'),
  (7, 'A Brief History of Time', 4, 1988, 'Science'),
  (8, 'Foundation', 6, 1951, 'Science fiction'),
  (9, 'Children of Dune', 2, 1976, 'Science fiction');
INSERT INTO members VALUES (1, 'Amina', NULL), (2, 'Sam', 1), (3, 'Lena', 1),
  (4, 'Omar', 2), (5, 'Priya', NULL);
INSERT INTO loans VALUES
  (1,  1, 1, '2026-10-01', '2026-10-22', '2026-10-20'),
  (2,  1, 2, '2026-10-25', '2026-11-15', '2026-11-10'),
  (3,  1, 3, '2026-11-12', '2026-12-03', NULL),
  (4,  2, 1, '2026-10-21', '2026-11-11', '2026-11-30'),
  (5,  2, 5, '2026-11-20', '2026-12-11', NULL),
  (6,  3, 4, '2026-11-01', '2026-11-22', NULL),
  (7,  3, 7, '2026-11-05', '2026-11-26', NULL),
  (8,  4, 5, '2026-10-02', '2026-10-23', '2026-10-23'),
  (9,  3, 2, '2026-11-15', '2026-12-06', NULL),
  (10, 4, 8, '2026-11-28', '2026-12-19', NULL),
  (11, 3, 3, '2026-10-03', '2026-10-24', '2026-10-22');
SELECT (SELECT COUNT(*) FROM authors) AS authors, (SELECT COUNT(*) FROM books) AS books,
       (SELECT COUNT(*) FROM members) AS members, (SELECT COUNT(*) FROM loans) AS loans;
```

A loan with `returned` NULL is still out. Dates are stored as text in the ISO format
`YYYY-MM-DD`, which has the useful property that alphabetical order is date order.

## From product to join

The simplest way to combine two tables is the **Cartesian product** (lesson 1's
$R \times S$): every row of the first paired with every row of the second. SQL calls it
`CROSS JOIN`:

```sql run
SELECT a.name, b.title
FROM authors AS a CROSS JOIN books AS b;
```

Six authors times nine books is 54 rows, nearly all of them nonsense: it pairs Jane
Austen with *Dune*. The sensible rows are the ones where the book's `author_id` matches
the author's. Keep only those and you have a join:

```sql run
SELECT a.name, b.title
FROM authors AS a
JOIN books AS b ON b.author_id = a.author_id;
```

An **inner join** `R JOIN S ON condition` returns the pairs of rows, one from each table,
for which the condition is true. Conceptually it is a product followed by a selection,
$\sigma_{\text{cond}}(R \times S)$, though no sensible database computes it that way, as
the last section shows. `JOIN` on its own means `INNER JOIN`.

Notice the **table aliases** `a` and `b`. They save typing, and they are needed whenever
two tables have a column with the same name: `author_id` exists in both, so you must say
which one with `a.author_id` or `b.author_id`.

How many rows does a join produce? Each book has exactly one author, so joining books to
authors gives one row per book: 9 rows. In general, if every row of $S$ matches at most one
row of $R$ (because the join is on $R$'s key), the join has at most $|S|$ rows. Joining on
anything that is not a key can multiply rows, a fact that will matter for aggregation in
lesson 4.

Some shorthands exist. `JOIN books USING (author_id)` joins on equal columns with that
name, and `NATURAL JOIN` joins on *every* column with a shared name. Avoid `NATURAL JOIN`:
it silently changes meaning when someone adds a column. If a `name` column were added to
`books`, `authors NATURAL JOIN books` would suddenly also demand that the author's name
equal the book's name, and return nothing.

## Joining more tables

A join's result is a table, so you can join it to another. To describe each loan in words
you need loans, members and books:

```sql run
SELECT l.loan_id, m.name AS member, b.title, l.due_date
FROM loans AS l
JOIN members AS m ON m.member_id = l.member_id
JOIN books   AS b ON b.book_id   = l.book_id
ORDER BY l.loan_id;
```

Read the `FROM` clause as building one wide table step by step: start with loans, attach
each loan's member, then attach each loan's book. Each loan matches exactly one member and
one book (the foreign keys guarantee it), so the result has one row per loan.

:::example Overdue books
**Problem.** Taking today as 1 December 2026, list each overdue loan (not returned, due
date passed) with the member's name, the book's title, the author and how many days
overdue it is, most overdue first.

**Plan.** We need four tables: loans (the dates), members (the name), books (the title)
and authors (the author). Join them along the foreign keys, filter with `WHERE`, compute
the days with SQLite's `julianday` function, which turns a date into a day number.

**Solution.**

1. Start from `loans`, since each output row is a loan.
2. Join `members` on `member_id`, `books` on `book_id`, then `authors` on the book's
   `author_id`.
3. Keep loans with `returned IS NULL AND due_date < '2026-12-01'`. Comparing ISO date
   strings works because their alphabetical order is their date order.
4. Compute `julianday('2026-12-01') - julianday(l.due_date)` and sort by it, descending.

```sql run
SELECT m.name AS member, b.title, a.name AS author,
       CAST(julianday('2026-12-01') - julianday(l.due_date) AS INTEGER) AS days_overdue
FROM loans AS l
JOIN members AS m ON m.member_id = l.member_id
JOIN books   AS b ON b.book_id   = l.book_id
JOIN authors AS a ON a.author_id = b.author_id
WHERE l.returned IS NULL AND l.due_date < '2026-12-01'
ORDER BY days_overdue DESC;
```

**Check.** Six loans are still out: 3, 5, 6, 7, 9 and 10. Of those, loan 6 (due 22 November) and loan 7 (due 26 November) are past due: 9 and 5 days.
Both belong to Lena. Loans 3, 5, 9 and 10 are due in December, so they are not yet late.
Two rows, as the query shows. (In a real application you would write `date('now')`
instead of a fixed date.)
:::

## LEFT JOIN: keeping rows without a match

Which authors have no books in the library? An inner join cannot tell you, because an
author without books matches nothing and simply disappears. Count the authors in the
inner join above: Chimamanda Ngozi Adichie is not there.

A **left outer join**, `R LEFT JOIN S ON cond`, returns every row of the inner join *plus*
every row of $R$ that matched nothing, with NULL in all of $S$'s columns:

```sql run
SELECT a.name, b.title
FROM authors AS a
LEFT JOIN books AS b ON b.author_id = a.author_id
ORDER BY a.name;
```

Adichie now appears once, with `title` NULL. That gives the standard way to find rows
with no match, an **anti-join**: left join, then keep the rows where the right side is
NULL.

```sql run
SELECT a.name
FROM authors AS a
LEFT JOIN books AS b ON b.author_id = a.author_id
WHERE b.book_id IS NULL;
```

Test a column of the right table that cannot be NULL in a real match, such as its primary
key. Then NULL there can only mean "no match".

There are also `RIGHT JOIN` (keep unmatched rows of the right table; it is a left join
with the tables swapped) and `FULL OUTER JOIN` (keep unmatched rows of both). SQLite
supports both since version 3.39, but most people write left joins only, putting the table
they want to keep first.

:::warning ON or WHERE? The left-join trap
With an inner join it makes no difference whether a condition goes in `ON` or `WHERE`.
With a left join it matters a lot. Suppose you want **every member**, together with any
overdue book they have (and NULL if they have none). Compare:

```sql run
-- Wrong: only Lena survives
SELECT m.name, l.book_id
FROM members AS m LEFT JOIN loans AS l ON l.member_id = m.member_id
WHERE l.returned IS NULL AND l.due_date < '2026-12-01';
```

```sql run
-- Right: every member is kept; the condition only decides which loans match
SELECT m.name, l.book_id
FROM members AS m LEFT JOIN loans AS l
     ON l.member_id = m.member_id
    AND l.returned IS NULL AND l.due_date < '2026-12-01';
```

The first query returns 2 rows, the second 6. In the first, the left join runs first and
pads Priya with NULLs; then `WHERE` tests `NULL < '2026-12-01'`, which is UNKNOWN, and
throws her away, along with every member whose loans are not overdue. In the second, the
extra conditions are part of the *matching*: loans that are not overdue simply do not
match, and members with no matching loan are kept with NULLs, which is what a left join
is for. **Conditions on the right-hand table of a left join belong in `ON`.** A condition
in `WHERE` on the right table usually turns the left join back into an inner join.
:::

## Self joins

A table can be joined to itself. `members.referred_by` holds the id of the member who
recommended them, so to show each member with the name of their referrer, join `members`
to a second copy of `members`. Two aliases tell the copies apart:

```sql run
SELECT m.name AS member, r.name AS referred_by
FROM members AS m
LEFT JOIN members AS r ON r.member_id = m.referred_by
ORDER BY m.member_id;
```

A self join is also how you compare rows of the same table: pairs of books by the same
author, pairs of loans that overlap in time, and so on. Here are pairs of books by the same
author:

```sql run
SELECT b1.title, b2.title AS same_author_as
FROM books AS b1
JOIN books AS b2 ON b1.author_id = b2.author_id AND b1.book_id < b2.book_id;
```

The condition `b1.book_id < b2.book_id` does two jobs: it stops a book being paired with
itself, and it lists each pair once rather than twice (as (A, B) and (B, A)).

## Subqueries

A **subquery** is a `SELECT` inside another statement, in parentheses. Many questions read
more naturally with one than with a join.

**`IN` with a subquery** tests membership in a column of results:

```sql run
-- titles that have ever been borrowed by Amina
SELECT title FROM books
WHERE book_id IN (SELECT book_id FROM loans WHERE member_id = 1);
```

**`EXISTS`** is true when its subquery returns at least one row. The subquery here refers
to `b`, a table of the *outer* query, so it is re-evaluated for each book: a **correlated
subquery**.

```sql run
-- books that are out on loan right now
SELECT b.title FROM books AS b
WHERE EXISTS (SELECT 1 FROM loans AS l
              WHERE l.book_id = b.book_id AND l.returned IS NULL);
```

**`NOT EXISTS`** gives another anti-join, often the clearest one:

```sql run
-- books that have never been borrowed
SELECT b.title FROM books AS b
WHERE NOT EXISTS (SELECT 1 FROM loans AS l WHERE l.book_id = b.book_id);
```

A **scalar subquery** returns a single value and can be used wherever a value can:

```sql run
SELECT title, year,
       year - (SELECT MIN(year) FROM books) AS years_after_oldest
FROM books ORDER BY year;
```

Finally, a subquery in `FROM`, called a **derived table**, acts as a temporary table, and
must be given an alias:

```sql run
SELECT open.member_id, open.book_id
FROM (SELECT * FROM loans WHERE returned IS NULL) AS open
WHERE open.due_date < '2026-12-10';
```

:::example Authors with no books, three ways
**Problem.** Find the authors with no books in the library, and see why one natural
attempt is dangerous.

**Plan.** Compare the left-join anti-join, `NOT EXISTS` and `NOT IN`, then add a book with
an unknown author and compare again.

**Solution.**

1. Left join: shown above, returns Adichie.
2. `NOT EXISTS`:

```sql run
SELECT name FROM authors AS a
WHERE NOT EXISTS (SELECT 1 FROM books AS b WHERE b.author_id = a.author_id);
```

3. `NOT IN`:

```sql run
SELECT name FROM authors
WHERE author_id NOT IN (SELECT author_id FROM books);
```

4. All three return Adichie. Now add an anonymous book, whose `author_id` is NULL, and run
   the `NOT IN` query again:

```sql run
INSERT INTO books VALUES (10, 'Beowulf', NULL, 1000, 'Classic');
SELECT name FROM authors
WHERE author_id NOT IN (SELECT author_id FROM books);
```

**Check.** Zero rows! The list now contains NULL, and `5 NOT IN (2, 1, ..., NULL)` means
`5 <> 2 AND ... AND 5 <> NULL`, which is UNKNOWN (lesson 2's three-valued logic). Run the
`NOT EXISTS` box again: it still returns Adichie, because `b.author_id = a.author_id` is
simply not true for Beowulf. **Prefer `NOT EXISTS` (or the left-join anti-join) to
`NOT IN` with a subquery.** Now tidy up:

```sql run
DELETE FROM books WHERE book_id = 10;
SELECT COUNT(*) AS books FROM books;
```
:::

## How a database computes a join

A join is only *defined* as a filtered product. Computing the product and then filtering
would be hopeless for big tables: joining a million loans to a million books would build
$10^{12}$ pairs. Databases use three main algorithms instead.

**Nested-loop join.** For each row of the outer table, scan the inner table for matches.
That is $|R| \times |S|$ comparisons, fine for small tables, and fast when an **index** on
the inner table's join column (lesson 6) lets each lookup jump straight to the matches.

**Hash join.** Build a hash table (a Python `dict`) from the smaller table, keyed on the
join column; then scan the other table once and look each row's key up. About
$|R| + |S|$ steps. Works only for equality conditions.

**Sort-merge join.** Sort both tables on the join column, then walk through them together
like merging two sorted lists. About $|R| \log |R| + |S| \log |S|$ for the sorting, and
very cheap if the inputs are already sorted (for example by an index).

Here are the first two, counting their work:

```python run
import random

def nested_loop_join(R, S, rkey, skey):
    out, comparisons = [], 0
    for r in R:
        for s in S:
            comparisons += 1
            if r[rkey] == s[skey]:
                out.append({**r, **s})
    return out, comparisons

def hash_join(R, S, rkey, skey):
    table = {}                                 # build phase: hash the smaller input
    for s in S:
        table.setdefault(s[skey], []).append(s)
    out, probes = [], 0
    for r in R:                                # probe phase: one lookup per row
        probes += 1
        for s in table.get(r[rkey], []):
            out.append({**r, **s})
    return out, probes + len(S)

random.seed(1)
books = [{"book_id": i, "title": f"Book {i}"} for i in range(2000)]
loans = [{"loan_id": j, "book_id": random.randrange(2000)} for j in range(5000)]

res1, work1 = nested_loop_join(loans, books, "book_id", "book_id")
res2, work2 = hash_join(loans, books, "book_id", "book_id")
print("rows:", len(res1), len(res2))
print(f"nested loop: {work1:>10,} comparisons")
print(f"hash join:   {work2:>10,} steps")
```

Same 5,000 rows, but ten million comparisons against seven thousand steps. You never
choose the algorithm yourself in SQL: the **query planner** picks one from the sizes of
the tables and the indexes available. SQLite uses nested loops, relying on indexes (and,
where none exists, building a temporary **automatic index** on the fly); PostgreSQL chooses
between all three. Lesson 6 shows how to see the planner's choice with
`EXPLAIN QUERY PLAN`.

:::warning Common mistakes
1. **Forgetting the join condition.** `FROM loans, books` with no condition (or a typo
   that compares the wrong columns) is a Cartesian product: thousands of nonsense rows.
   If a join returns far more rows than you expected, check the `ON` clauses first.
2. **Ambiguous column names.** `SELECT author_id FROM authors JOIN books ...` fails with
   "ambiguous column name". Prefix with the alias.
3. **Using an inner join when rows may have no match.** Members with no loans silently
   vanish. Ask yourself, "do I want the rows without partners?"
4. **Putting right-table conditions of a left join in `WHERE`**, which undoes the left
   join.
5. **`NOT IN (subquery)` when the subquery can return NULL.** One NULL makes the whole
   test UNKNOWN. Use `NOT EXISTS`.
6. **Self join without `a.id < b.id`**, which pairs each row with itself and lists each
   pair twice.
:::

:::quiz Quick check
- q: "`authors` has 6 rows and `books` has 9; every book has an author, and one author has no books. How many rows does `authors LEFT JOIN books ON books.author_id = authors.author_id` return?"
  options: ["9", "10", "15", "54"]
  answer: B
  solution: |
    1. The inner join gives one row per book, since each book matches exactly one author: 9 rows.
    2. The left join adds one padded row for each author with no match: 1 more.
    3. Total **10**. 54 is the Cartesian product; 15 adds the two table sizes, which has no meaning here.
- q: "Which queries list members who have never borrowed a book? Select all that apply."
  type: multi
  options: ["`SELECT name FROM members m LEFT JOIN loans l ON l.member_id = m.member_id WHERE l.loan_id IS NULL`", "`SELECT name FROM members m WHERE NOT EXISTS (SELECT 1 FROM loans l WHERE l.member_id = m.member_id)`", "`SELECT name FROM members m JOIN loans l ON l.member_id = m.member_id WHERE l.loan_id IS NULL`", "`SELECT name FROM members WHERE member_id NOT IN (SELECT member_id FROM loans)`"]
  answer: [A, B, D]
  solution: |
    1. A is the left-join anti-join: members with no loans get a padded row whose `loan_id` is NULL. Correct.
    2. B is the `NOT EXISTS` anti-join. Correct.
    3. C uses an inner join: members without loans are not in the result at all, and matched rows have a non-NULL `loan_id`, so it returns nothing. Wrong.
    4. D works here because `loans.member_id` is declared `NOT NULL`, so the subquery can never contain NULL. Correct, though `NOT EXISTS` is the safer habit.
- q: "Why does a hash join need only about |R| + |S| steps while a nested-loop join needs |R| × |S|?"
  options: ["The hash join sorts both tables first", "The hash join finds each row's matches with one dictionary lookup instead of scanning the other table", "The hash join ignores duplicate keys", "The hash join only works on primary keys"]
  answer: B
  solution: |
    1. A nested-loop join compares each row of R with every row of S.
    2. A hash join first puts S into a hash table keyed on the join column (|S| steps), then looks up each row of R once (|R| lookups), each taking constant time on average.
    3. So **B**. A describes sort-merge; C and D are false: duplicates are kept in lists, and any equality column works.
- q: "In `SELECT b.title FROM books b WHERE EXISTS (SELECT 1 FROM loans l WHERE l.book_id = b.book_id)`, what makes the subquery *correlated*?"
  options: ["It uses `EXISTS`", "It selects the constant 1", "It refers to `b.book_id`, a column of the outer query", "It reads a different table from the outer query"]
  answer: C
  solution: |
    1. A correlated subquery depends on the current row of the outer query.
    2. Here `b.book_id` comes from the outer `books b`, so the subquery has a different meaning for each book.
    3. Answer **C**. `EXISTS` subqueries can be uncorrelated (A), and selecting 1 is just a convention since only existence matters (B).
:::

## Exercises

The SQL exercises use the library tables from the first box on this page.

:::exercise [easy] Who borrowed what
List every loan as a row with the member's `name` and the book's `title`, ordered by
`loan_id`. The result must have exactly those two columns.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT l.loan_id
FROM loans AS l
ORDER BY l.loan_id;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "columns should be exactly name and title" CHECK (a IS 1),
  b CONSTRAINT "one row per loan: 11 rows" CHECK (b IS 1),
  c CONSTRAINT "the first loan is Amina borrowing Dune" CHECK (c IS 1),
  d CONSTRAINT "the last loan is Lena borrowing A Wizard of Earthsea" CHECK (d IS 1)
);
INSERT INTO checks SELECT
  (SELECT group_concat(name) FROM pragma_table_info('answer')) = 'name,title',
  (SELECT COUNT(*) FROM answer) = 11,
  (SELECT name || '/' || title FROM answer LIMIT 1) = 'Amina/Dune',
  (SELECT name || '/' || title FROM answer LIMIT 1 OFFSET 10) = 'Lena/A Wizard of Earthsea';
```

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT m.name, b.title
FROM loans AS l
JOIN members AS m ON m.member_id = l.member_id
JOIN books   AS b ON b.book_id   = l.book_id
ORDER BY l.loan_id;
SELECT * FROM answer;
```
Each loan matches exactly one member and one book, so there is one row per loan. You may
sort by `l.loan_id` even though it is not in the `SELECT` list.
:::
:::

:::exercise [easy] Never borrowed
List the `title` of every book that has never been borrowed, in alphabetical order.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT b.title
FROM books AS b
ORDER BY b.title;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "two books have never been borrowed" CHECK (a IS 1),
  b CONSTRAINT "expected Children of Dune and Emma, in that order" CHECK (b IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 2,
  (SELECT group_concat(title, '|') FROM answer) = 'Children of Dune|Emma';
```

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT b.title
FROM books AS b
LEFT JOIN loans AS l ON l.book_id = b.book_id
WHERE l.loan_id IS NULL
ORDER BY b.title;
SELECT * FROM answer;
```
The left join keeps every book; a book with no loans gets one padded row whose
`l.loan_id` is NULL, and `WHERE l.loan_id IS NULL` keeps exactly those. The
`NOT EXISTS` version is equally good:
`WHERE NOT EXISTS (SELECT 1 FROM loans l WHERE l.book_id = b.book_id)`.
:::
:::

:::exercise [medium] Reading twins
Find every pair of **different** members who have borrowed at least one book in common.
Show columns `member1` and `member2` (names), each pair once, with the member with the
smaller `member_id` as `member1`. Order by `member1`, then `member2`.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT 'x' AS member1, 'y' AS member2;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "columns should be member1 and member2" CHECK (a IS 1),
  b CONSTRAINT "expected 3 pairs, each listed once" CHECK (b IS 1),
  c CONSTRAINT "expected Amina/Lena, Amina/Sam and Sam/Omar" CHECK (c IS 1)
);
INSERT INTO checks SELECT
  (SELECT group_concat(name) FROM pragma_table_info('answer')) = 'member1,member2',
  (SELECT COUNT(*) FROM answer) = 3,
  (SELECT group_concat(member1 || '/' || member2, ' ') FROM answer) = 'Amina/Lena Amina/Sam Sam/Omar';
```

:::hint
Self-join `loans` to itself on `book_id`, with `l1.member_id < l2.member_id`. Then join
`members` twice, once for each side. Amina and Lena share two books, so you need
`DISTINCT` to list them once.
:::

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT DISTINCT m1.name AS member1, m2.name AS member2
FROM loans AS l1
JOIN loans AS l2 ON l2.book_id = l1.book_id AND l1.member_id < l2.member_id
JOIN members AS m1 ON m1.member_id = l1.member_id
JOIN members AS m2 ON m2.member_id = l2.member_id
ORDER BY member1, member2;
SELECT * FROM answer;
```
The self join pairs two loans of the same book. `l1.member_id < l2.member_id` excludes a
member paired with their own loans and keeps each pair in one orientation. Amina and Lena
both borrowed *The Left Hand of Darkness* and *A Wizard of Earthsea*, which gives two
identical name pairs; `DISTINCT` merges them.
:::
:::

:::exercise [medium] A hash join in Python
Write `hash_join(R, S, rkey, skey)` that returns the inner equi-join of two lists of
dictionaries: all merged rows `{**r, **s}` with `r[rkey] == s[skey]`, in the order of `R`
(and, for each `r`, in the order of its matches in `S`). Build a dictionary from `S` and
probe it once per row of `R`. Rows whose key is `None` must match nothing, as in SQL.

```python starter
def hash_join(R, S, rkey, skey):
    pass
```

```python tests
loans = [{"loan": 1, "book": 10}, {"loan": 2, "book": 11}, {"loan": 3, "book": 10},
         {"loan": 4, "book": None}, {"loan": 5, "book": 99}]
copies = [{"book": 10, "shelf": "A"}, {"book": 11, "shelf": "B"}, {"book": 10, "shelf": "C"},
          {"book": None, "shelf": "lost"}]
out = hash_join(loans, copies, "book", "book")
assert [(r["loan"], r["shelf"]) for r in out] == [(1, "A"), (1, "C"), (2, "B"), (3, "A"), (3, "C")], out
assert hash_join([], copies, "book", "book") == []
assert hash_join(loans, [], "book", "book") == []
```

:::solution
```python
def hash_join(R, S, rkey, skey):
    table = {}
    for s in S:                       # build
        if s[skey] is not None:
            table.setdefault(s[skey], []).append(s)
    out = []
    for r in R:                       # probe
        if r[rkey] is None:
            continue
        for s in table.get(r[rkey], []):
            out.append({**r, **s})
    return out
```
Each key maps to a *list* of rows, so duplicate keys in `S` (book 10 has two copies)
produce one output row each. In SQL, `NULL = NULL` is not true, so NULL keys never join;
leaving them out of the table and skipping them in the probe reproduces that. Python's
own `None == None` is `True`, which is why the explicit checks are needed.
:::
:::

:::exercise [hard] Sort-merge join
Write `merge_join(R, S, key)` that joins two lists of dictionaries on equal values of
`key` by the sort-merge method: sort both lists by `key`, then advance two positions
through them. When both sides have a run of equal keys, output every pairing in the
run (a run of 2 against a run of 3 gives 6 rows). Return the merged rows sorted by key
(within a key, in the order produced by Python's stable sort). Do not use a dictionary.
Assume no key is `None`.

```python starter
def merge_join(R, S, key):
    pass
```

```python tests
R = [{"k": 3, "r": "a"}, {"k": 1, "r": "b"}, {"k": 3, "r": "c"}, {"k": 5, "r": "d"}]
S = [{"k": 3, "s": "x"}, {"k": 4, "s": "y"}, {"k": 3, "s": "z"}, {"k": 1, "s": "w"}, {"k": 3, "s": "v"}]
out = merge_join(R, S, "k")
assert len(out) == 1 + 2 * 3, "one pair for k=1 and 2 x 3 pairs for k=3"
assert [(o["r"], o["s"]) for o in out] == [("b", "w"), ("a", "x"), ("a", "z"), ("a", "v"),
                                           ("c", "x"), ("c", "z"), ("c", "v")], out
assert merge_join(R, [], "k") == []
assert merge_join([{"k": 1}], [{"k": 2}], "k") == []
```

:::hint
Keep indices `i` and `j`. If `R[i]`'s key is smaller, advance `i`; if larger, advance `j`.
When they are equal, find the end of the run of that key on *both* sides (`i2`, `j2`),
output all pairs from `R[i:i2]` and `S[j:j2]`, then jump to `i2` and `j2`.
:::

:::solution
```python
def merge_join(R, S, key):
    R = sorted(R, key=lambda r: r[key])
    S = sorted(S, key=lambda s: s[key])
    out = []
    i = j = 0
    while i < len(R) and j < len(S):
        a, b = R[i][key], S[j][key]
        if a < b:
            i += 1
        elif a > b:
            j += 1
        else:
            i2 = i
            while i2 < len(R) and R[i2][key] == a:
                i2 += 1
            j2 = j
            while j2 < len(S) and S[j2][key] == a:
                j2 += 1
            for r in R[i:i2]:
                for s in S[j:j2]:
                    out.append({**r, **s})
            i, j = i2, j2
    return out
```
After sorting, matching keys line up, so the two pointers only ever move forward: the
merge phase costs $O(|R| + |S|)$ plus the size of the output. The run handling is the
subtle part: a naive merge that advances both pointers after a match would pair `a` with
`x` and `c` with `z` and miss the other four pairs. Sorting dominates the cost unless the
inputs arrive sorted, for example from an index, which is when databases favour this
algorithm.
:::
:::

:::exercise [hard] Every book by Le Guin
Find the members who have borrowed **every** book by Ursula K. Le Guin (author 1) at some
time. Show only the column `name`. Use a double `NOT EXISTS`: a member qualifies if there
is no Le Guin book that they have not borrowed. (This is lesson 1's relational division.)

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT m.name
FROM members AS m;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "only one member has borrowed all three Le Guin books" CHECK (a IS 1),
  b CONSTRAINT "that member is Lena" CHECK (b IS 1),
  c CONSTRAINT "the only column should be name" CHECK (c IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 1,
  (SELECT name FROM answer) = 'Lena',
  (SELECT group_concat(name) FROM pragma_table_info('answer')) = 'name';
```

:::hint
Outer query: members `m`. Middle: `NOT EXISTS` a book `b` with `b.author_id = 1` such
that inner: `NOT EXISTS` a loan `l` with `l.member_id = m.member_id AND l.book_id = b.book_id`.
:::

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT m.name
FROM members AS m
WHERE NOT EXISTS (
    SELECT 1 FROM books AS b
    WHERE b.author_id = 1
      AND NOT EXISTS (
          SELECT 1 FROM loans AS l
          WHERE l.member_id = m.member_id AND l.book_id = b.book_id));
SELECT * FROM answer;
```
Read it as logic: "for all Le Guin books $b$, member $m$ borrowed $b$" is the same as
"there is no Le Guin book $b$ that $m$ did not borrow", since
$\forall b\, P(b) \equiv \neg \exists b\, \neg P(b)$. SQL has no "for all", so double
negation is the standard trick. Amina borrowed books 2 and 3 but not 4; Lena borrowed 2,
3 (loan 11) and 4. Lesson 4 gives a second method, counting with `GROUP BY`.
:::
:::

:::summary
- An **inner join** returns pairs of rows that satisfy the join condition: conceptually a filtered Cartesian product. Join along foreign keys; use table **aliases** to tell columns apart.
- Joining on a key gives at most one match per row; joining on a non-key can multiply rows.
- A **left join** also keeps unmatched rows of the left table, padded with NULL. Conditions on the right table belong in `ON`, not `WHERE`.
- An **anti-join** finds rows with no match: `LEFT JOIN ... WHERE right.key IS NULL`, or `NOT EXISTS`. Avoid `NOT IN` with a subquery that might contain NULL.
- A **self join** compares rows of one table using two aliases; `a.id < b.id` lists each pair once.
- **Subqueries** can test membership (`IN`), existence (`EXISTS`), give a single value (scalar) or act as a table (derived table); a **correlated** subquery refers to the outer row. "For all" questions use a double `NOT EXISTS`.
- Databases compute joins by **nested loops** (with indexes), **hash joins** or **sort-merge joins**; the query planner chooses.
:::
