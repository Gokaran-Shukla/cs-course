---
title: "Aggregation and grouping"
minutes: 80
objectives:
  - "Summarise data with `COUNT`, `SUM`, `AVG`, `MIN` and `MAX`, and predict how they treat NULL and empty input"
  - "Group rows with `GROUP BY` and filter groups with `HAVING`"
  - "Aggregate across joins correctly, including groups with zero rows and the fan-out trap"
  - "Answer top-per-group questions with correlated subqueries and window functions"
  - "Explain how a database computes `GROUP BY` with hashing or sorting"
---

At the end of the year the library's board wants numbers, not rows: how many loans each
member made, which genre is most popular, which books nobody touched, the average length
of a book by each author. Every one of those answers squeezes many rows into one number.
That is **aggregation**, and with `GROUP BY` you can compute one number *per group* in a
single query: per member, per genre, per month. It is how dashboards, reports and most of
data analysis are built, and it has two famous traps, the vanishing zero and the
double count, which this lesson teaches you to avoid.

## The data

Run this box first. It makes books, members, loans and reviews.

```sql run
DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS loans;
DROP TABLE IF EXISTS members;
DROP TABLE IF EXISTS books;
CREATE TABLE books (book_id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL,
                    genre TEXT, pages INTEGER, price REAL);
CREATE TABLE members (member_id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE loans (loan_id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL,
                    book_id INTEGER NOT NULL, loan_date TEXT NOT NULL);
CREATE TABLE reviews (review_id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL,
                      book_id INTEGER NOT NULL, stars INTEGER CHECK (stars BETWEEN 1 AND 5));
INSERT INTO books VALUES
 (1, 'Dune', 'Frank Herbert', 'Science fiction', 412, 9.99),
 (2, 'The Left Hand of Darkness', 'Ursula K. Le Guin', 'Science fiction', 304, 8.99),
 (3, 'A Wizard of Earthsea', 'Ursula K. Le Guin', 'Fantasy', 183, 6.99),
 (4, 'The Dispossessed', 'Ursula K. Le Guin', 'Science fiction', 387, 9.25),
 (5, 'Pride and Prejudice', 'Jane Austen', 'Classic', 432, 5.50),
 (6, 'Emma', 'Jane Austen', 'Classic', 474, NULL),
 (7, 'A Brief History of Time', 'Stephen Hawking', 'Science', 256, 12.00),
 (8, 'Foundation', 'Isaac Asimov', 'Science fiction', 255, 7.50),
 (9, 'The Hobbit', 'J. R. R. Tolkien', 'Fantasy', 310, 8.50),
 (10, 'Cosmos', 'Carl Sagan', 'Science', 365, 13.00),
 (11, 'Silent Spring', 'Rachel Carson', NULL, 368, 10.00);
INSERT INTO members VALUES (1, 'Amina'), (2, 'Sam'), (3, 'Lena'), (4, 'Omar'), (5, 'Priya');
INSERT INTO loans VALUES
 (1, 1, 1, '2026-09-03'), (2, 1, 2, '2026-09-20'), (3, 1, 9, '2026-10-11'),
 (4, 1, 1, '2026-11-02'), (5, 2, 1, '2026-09-08'), (6, 2, 5, '2026-10-01'),
 (7, 2, 10, '2026-11-14'), (8, 3, 4, '2026-09-15'), (9, 3, 2, '2026-10-02'),
 (10, 3, 3, '2026-10-20'), (11, 3, 7, '2026-11-05'), (12, 3, 1, '2026-11-21'),
 (13, 4, 9, '2026-10-09'), (14, 4, 8, '2026-11-28');
INSERT INTO reviews VALUES
 (1, 1, 1, 5), (2, 1, 2, 4), (3, 2, 1, 4), (4, 3, 4, 5), (5, 3, 2, 5),
 (6, 3, 3, 3), (7, 4, 9, 4), (8, 2, 5, 2);
SELECT (SELECT COUNT(*) FROM books) AS books, (SELECT COUNT(*) FROM loans) AS loans,
       (SELECT COUNT(*) FROM reviews) AS reviews;
```

## Aggregate functions

An **aggregate function** takes a whole column of values and returns one value:

```sql run
SELECT COUNT(*)        AS books,
       COUNT(price)    AS priced_books,
       SUM(pages)      AS total_pages,
       AVG(price)      AS average_price,
       MIN(pages)      AS shortest,
       MAX(pages)      AS longest,
       COUNT(DISTINCT author) AS authors
FROM books;
```

The details matter, because they are where the bugs hide:

| Function | Counts or uses | NULL values | Empty input |
|---|---|---|---|
| `COUNT(*)` | rows | counted (it counts rows, not values) | 0 |
| `COUNT(col)` | non-NULL values in `col` | ignored | 0 |
| `COUNT(DISTINCT col)` | different non-NULL values | ignored | 0 |
| `SUM(col)` | total | ignored | **NULL** |
| `AVG(col)` | mean of non-NULL values | ignored | NULL |
| `MIN(col)`, `MAX(col)` | smallest, largest | ignored | NULL |

So `COUNT(*)` gives 11 but `COUNT(price)` gives 10, because *Emma*'s price is NULL. And
`AVG(price)` is the mean of the 10 known prices, not "total over 11". That is usually what
you want ("average of the prices we know"), but you must know it is happening.

The empty-input column is a classic surprise: the sum of no rows is NULL, not 0.

```sql run
SELECT COUNT(*) AS n, SUM(pages) AS total, TOTAL(pages) AS total_or_zero
FROM books WHERE pages > 1000;
```

`COALESCE(SUM(x), 0)` turns that NULL into 0 in any database; SQLite also has `TOTAL`,
which returns 0.0 for no rows.

An aggregate with a `WHERE` summarises only the rows that pass the filter: `WHERE` runs
**before** the aggregate.

```sql run
SELECT COUNT(*) AS le_guin_books, AVG(pages) AS avg_pages
FROM books WHERE author = 'Ursula K. Le Guin';
```

## GROUP BY: one answer per group

Asking "how many books per genre?" one genre at a time would need a query per genre.
`GROUP BY` does them all at once. It splits the rows into **groups** that share the same
value of the grouping columns, and then computes the aggregates separately for each group:

```sql run
SELECT genre, COUNT(*) AS books, AVG(pages) AS avg_pages
FROM books
GROUP BY genre
ORDER BY books DESC;
```

Picture it in three steps:

```text
 rows             split by genre               aggregate each group
 Dune      SF  ─┐
 LHoD      SF   ├─► Science fiction: 4 rows ─► (Science fiction, 4, 339.5)
 Disposs.  SF   │
 Foundation SF ─┘
 Wizard    Fan ─┬─► Fantasy: 2 rows ─────────► (Fantasy, 2, 246.5)
 Hobbit    Fan ─┘
 ...                ...
 Silent  NULL ────► NULL: 1 row ─────────────► (NULL, 1, 368.0)
```

Note that all the NULL genres form **one group** together, even though `NULL = NULL` is not
true. Grouping treats NULLs as alike.

You may group by several columns; each distinct combination becomes a group:

```sql run
SELECT genre, author, COUNT(*) AS books
FROM books
GROUP BY genre, author
ORDER BY genre, author;
```

**The golden rule of grouping.** After `GROUP BY`, each output row stands for a whole
group. So every item in the `SELECT` list must be either a grouping column or an
aggregate. `SELECT genre, title, COUNT(*) FROM books GROUP BY genre` asks for *the* title
of a group that has four titles. PostgreSQL and the SQL standard reject it. SQLite
quietly picks a title from some row of the group, which is almost never what you meant.

:::aside SQLite's bare columns
SQLite makes one useful exception: if the query uses exactly one `MIN()` or `MAX()`, then
bare columns take their values from the row that holds the minimum or maximum. So
`SELECT genre, title, MAX(pages) FROM books GROUP BY genre` gives the longest book in each
genre. It is handy but not portable: PostgreSQL refuses the query. The portable ways are
in the last section of this lesson.
:::

## HAVING: filtering groups

`WHERE` filters **rows** before grouping. To filter **groups** after aggregating, use
`HAVING`:

```sql run
SELECT author, COUNT(*) AS books, AVG(pages) AS avg_pages
FROM books
GROUP BY author
HAVING COUNT(*) > 1;
```

You cannot write `WHERE COUNT(*) > 1`, because when `WHERE` runs there are no groups yet
to count. The full logical order of a query is now:

| Step | Clause | Works on |
|---|---|---|
| 1 | `FROM` and `JOIN` | tables |
| 2 | `WHERE` | individual rows |
| 3 | `GROUP BY` | forms groups |
| 4 | `HAVING` | whole groups |
| 5 | `SELECT` | computes output columns |
| 6 | `ORDER BY` | sorts the output |
| 7 | `LIMIT` | cuts it |

Both can appear in one query: "among books over 250 pages, which authors have at least
two?" filters rows with `WHERE pages > 250`, groups by author, then filters groups with
`HAVING COUNT(*) >= 2`. Prefer `WHERE` whenever a condition is about single rows: it
throws rows away before the (expensive) grouping.

## Aggregating across joins

Most interesting totals need a join first. Loans per member:

```sql run
SELECT m.name, COUNT(*) AS loans
FROM members AS m
JOIN loans AS l ON l.member_id = m.member_id
GROUP BY m.member_id, m.name
ORDER BY loans DESC;
```

Grouping by `m.member_id` as well as `m.name` matters: two members could share a name, and
grouping by name alone would merge them. Grouping by the key is always safe.

:::example The vanishing zero
**Problem.** The query above lists four members. The library has five. Make every member
appear, with 0 for members who never borrowed.

**Plan.** Priya has no loans, so the inner join drops her before grouping. A left join
keeps her, padded with NULLs. Then count something that is NULL in the padded row.

**Solution.**

1. Change `JOIN` to `LEFT JOIN`. Priya now has one row, with `l.loan_id` NULL.
2. `COUNT(*)` would count that padded row and report 1 loan for Priya. Wrong.
3. `COUNT(l.loan_id)` counts only non-NULL loan ids, so the padded row counts 0.

```sql run
SELECT m.name, COUNT(l.loan_id) AS loans
FROM members AS m
LEFT JOIN loans AS l ON l.member_id = m.member_id
GROUP BY m.member_id, m.name
ORDER BY loans DESC, m.name;
```

**Check.** Lena 5, Amina 4, Sam 3, Omar 2, Priya 0; the total 14 equals the number of
loans. Replace `COUNT(l.loan_id)` by `COUNT(*)` and run it again to see Priya's wrong 1.
:::

:::example The fan-out trap
**Problem.** For each member, show the number of loans and the number of reviews.

**Plan.** The obvious attempt joins both tables to members and counts. Run it and check
the numbers.

**Solution.**

1. The obvious query:

```sql run
SELECT m.name, COUNT(l.loan_id) AS loans, COUNT(r.review_id) AS reviews
FROM members AS m
LEFT JOIN loans   AS l ON l.member_id = m.member_id
LEFT JOIN reviews AS r ON r.member_id = m.member_id
GROUP BY m.member_id, m.name;
```

2. Amina shows 8 loans and 8 reviews, but she made 4 loans and 2 reviews. Why? Both joins
   hang off the member. Each of Amina's 4 loan rows is paired with each of her 2 review
   rows, so the joined table has $4 \times 2 = 8$ rows for her, and each count sees 8.
   This multiplication is called **fan-out**.
3. Fix it by aggregating each child table **before** joining, so each join is one-to-one:

```sql run
SELECT m.name,
       COALESCE(l.n, 0) AS loans,
       COALESCE(r.n, 0) AS reviews
FROM members AS m
LEFT JOIN (SELECT member_id, COUNT(*) AS n FROM loans   GROUP BY member_id) AS l
       ON l.member_id = m.member_id
LEFT JOIN (SELECT member_id, COUNT(*) AS n FROM reviews GROUP BY member_id) AS r
       ON r.member_id = m.member_id
ORDER BY m.member_id;
```

**Check.** Amina 4 and 2, Sam 3 and 2, Lena 5 and 3, Omar 2 and 1, Priya 0 and 0. The
loan column sums to 14 and the review column to 8, the sizes of the two tables.
(`COUNT(DISTINCT l.loan_id)` would also repair the counts in the first query, but not a
`SUM`, and it still builds the big multiplied table first.) Whenever a query joins one
parent to **two** different child tables, suspect fan-out.
:::

## Top per group: subqueries and window functions

"Which book was borrowed most in each genre?" needs, for each genre, the row that holds the
maximum, which plain `GROUP BY` cannot give portably. First compute loans per book as a
derived table, then compare each book with the best in its genre:

```sql run
WITH per_book AS (
    SELECT b.book_id, b.title, b.genre, COUNT(l.loan_id) AS loans
    FROM books AS b LEFT JOIN loans AS l ON l.book_id = b.book_id
    GROUP BY b.book_id, b.title, b.genre
)
SELECT genre, title, loans
FROM per_book AS p
WHERE loans = (SELECT MAX(loans) FROM per_book AS q WHERE q.genre = p.genre)
ORDER BY genre, title;
```

`WITH name AS (subquery)` is a **common table expression** (CTE): a named subquery you can
use like a table in the main query, which keeps long queries readable. The correlated
subquery finds the maximum for the current row's genre. Note that *Silent Spring*, whose
genre is NULL, is missing: `q.genre = p.genre` is UNKNOWN for it. And Science has a tie,
so both its books appear.

**Window functions** solve the same problem more directly. A window function computes a
value for each row from a "window" of related rows, **without** collapsing them into one
row as `GROUP BY` does. `OVER (PARTITION BY genre ORDER BY loans DESC)` means "within this
row's genre, ordered by loans, highest first":

```sql run
WITH per_book AS (
    SELECT b.title, b.genre, COUNT(l.loan_id) AS loans
    FROM books AS b LEFT JOIN loans AS l ON l.book_id = b.book_id
    GROUP BY b.book_id
)
SELECT genre, title, loans,
       RANK()       OVER (PARTITION BY genre ORDER BY loans DESC) AS rank_in_genre,
       ROW_NUMBER() OVER (PARTITION BY genre ORDER BY loans DESC) AS row_no,
       SUM(loans)   OVER (PARTITION BY genre)                     AS genre_loans
FROM per_book
ORDER BY genre, rank_in_genre;
```

`RANK()` gives tied rows the same rank (both Science books are 1); `ROW_NUMBER()` numbers
them 1, 2 regardless. Keep the rows with `rank_in_genre = 1` (in an outer query, since
window functions are computed after `WHERE`) and you have the top book per genre, ties
included. Window functions also make running totals easy, such as loans per month and
the cumulative total so far:

```sql run
SELECT substr(loan_date, 1, 7) AS month, COUNT(*) AS loans,
       SUM(COUNT(*)) OVER (ORDER BY substr(loan_date, 1, 7)) AS running_total
FROM loans
GROUP BY month;
```

## How GROUP BY is computed

A database computes `GROUP BY` in one of two ways, and both explain behaviour you will
meet.

**Hash aggregation** keeps a dictionary from group key to a small running **state**, and
updates it for each row in one pass. The state for `COUNT` is a counter; for `SUM` a
total; for `AVG` the pair (sum, count), because an average cannot be updated from an
average alone. Memory grows with the number of groups, not the number of rows.

**Sort aggregation** sorts the rows by the group key, so that each group's rows are
consecutive, then sweeps through, finishing one group whenever the key changes. It is
chosen when the input is already sorted (by an index) or there are too many groups to
fit in memory. That is why grouped output often comes out sorted, though you must never
rely on it without `ORDER BY`.

```python run
rows = [("Science fiction", 412), ("Fantasy", 183), ("Science fiction", 304),
        ("Classic", 432), ("Fantasy", 310), (None, 368), ("Science fiction", 387),
        ("Classic", None)]

# Hash aggregation: one pass, a little state per group
state = {}
for genre, pages in rows:
    s = state.setdefault(genre, {"count_star": 0, "count": 0, "sum": 0})
    s["count_star"] += 1               # COUNT(*) counts every row
    if pages is not None:              # the other aggregates skip NULL
        s["count"] += 1
        s["sum"] += pages
for genre, s in state.items():
    avg = s["sum"] / s["count"] if s["count"] else None
    print(f"{str(genre):16} COUNT(*)={s['count_star']} COUNT(pages)={s['count']} AVG={avg}")

# Sort aggregation: sort, then close each group when the key changes
print()
key = lambda r: (r[0] is not None, r[0] or "")      # NULL sorts first, as in SQLite
current, n = object(), 0
for genre, pages in sorted(rows, key=key):
    if genre != current and n:
        print(f"{str(current):16} {n} rows")
        n = 0
    current = genre
    n += 1
print(f"{str(current):16} {n} rows")
```

The hash version shows why `COUNT(*)` and `COUNT(pages)` differ for Classic: two rows, but
only one non-NULL page count.

:::warning Common mistakes
1. **Non-grouped columns in `SELECT`.** Every selected column must be grouped or
   aggregated. SQLite will not stop you; it returns an arbitrary row's value.
2. **`COUNT(*)` after a left join.** The padded row counts as 1. Count a column of the
   right-hand table, such as its key.
3. **Fan-out.** Joining one parent to two child tables multiplies rows before counting.
   Aggregate each child in a subquery first.
4. **`WHERE` with an aggregate.** `WHERE COUNT(*) > 1` is an error; use `HAVING`.
5. **Forgetting that `SUM` of nothing is NULL** (and that `AVG` ignores NULLs rather than
   counting them as 0). Use `COALESCE` where a zero is meant.
6. **Grouping by a non-unique label** such as a name, which merges different people.
   Group by the key and select the label too.
:::

:::quiz Quick check
- q: "A table `t(x)` holds the values 4, NULL, 2. What are `COUNT(*)`, `COUNT(x)` and `AVG(x)`?"
  options: ["3, 3, 2", "3, 2, 3", "2, 2, 3", "3, 2, 2"]
  answer: B
  solution: |
    1. `COUNT(*)` counts rows: 3.
    2. `COUNT(x)` counts non-NULL values: 4 and 2, so 2.
    3. `AVG(x)` averages the non-NULL values: (4 + 2) / 2 = 3.
    4. So **3, 2, 3**. Option A treats NULL as a value; D divides the sum 6 by 3 rows, which is not what `AVG` does.
- q: "Which clause filters groups after aggregation?"
  options: ["`WHERE`", "`HAVING`", "`GROUP BY`", "`ORDER BY`"]
  answer: B
  solution: |
    1. `WHERE` runs before grouping and sees individual rows, so it cannot test an aggregate.
    2. `HAVING` runs after `GROUP BY` and tests whole groups, for example `HAVING COUNT(*) > 1`.
    3. Answer **B**. `GROUP BY` forms the groups but filters nothing; `ORDER BY` only sorts.
- q: "Member Ana has 3 loans and 4 reviews. In `members LEFT JOIN loans ... LEFT JOIN reviews ... GROUP BY member`, what does `COUNT(loans.loan_id)` report for Ana?"
  options: ["3", "4", "7", "12"]
  answer: D
  solution: |
    1. Both joins attach to the member, so each of Ana's 3 loan rows pairs with each of her 4 review rows.
    2. The joined table has 3 × 4 = 12 rows for Ana, each with a non-NULL `loan_id`.
    3. `COUNT` counts all 12: **D**. This is fan-out. `COUNT(DISTINCT loans.loan_id)` or aggregating in subqueries gives the correct 3.
- q: "Which statements about window functions are true? Select all that apply."
  type: multi
  options: ["They return one row per input row instead of one row per group", "`RANK()` gives tied rows the same rank", "They can be used directly in `WHERE`", "`PARTITION BY` splits the rows into groups for the window"]
  answer: [A, B, D]
  solution: |
    1. A is true: unlike `GROUP BY`, a window function adds a value to every row without collapsing rows.
    2. B is true: `RANK` gives ties equal ranks and then skips (1, 1, 3); `ROW_NUMBER` does not.
    3. C is false: window functions are computed after `WHERE` (and after `GROUP BY`/`HAVING`), so you filter on them in an outer query.
    4. D is true: `PARTITION BY` defines which rows form each row's window.
:::

## Exercises

The SQL exercises use the tables from the first box on this page.

:::exercise [easy] Books per genre
Show each genre with its number of books, as columns `genre` and `n`. Show the missing
genre as `'Unknown'`. Order by `n` descending, then `genre`.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT genre, 0 AS n
FROM books;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "expected 5 groups" CHECK (a IS 1),
  b CONSTRAINT "Science fiction (4 books) should come first" CHECK (b IS 1),
  c CONSTRAINT "the missing genre should appear as Unknown with 1 book" CHECK (c IS 1),
  d CONSTRAINT "the ties of 2 should be in alphabetical order: Classic, Fantasy, Science" CHECK (d IS 1),
  e CONSTRAINT "the counts should add up to 11" CHECK (e IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 5,
  (SELECT genre || n FROM answer LIMIT 1) = 'Science fiction4',
  (SELECT n FROM answer WHERE genre = 'Unknown') = 1,
  (SELECT group_concat(genre, ',') FROM (SELECT genre FROM answer LIMIT 3 OFFSET 1)) = 'Classic,Fantasy,Science',
  (SELECT SUM(n) FROM answer) = 11;
```

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT COALESCE(genre, 'Unknown') AS genre, COUNT(*) AS n
FROM books
GROUP BY genre
ORDER BY n DESC, genre;
SELECT * FROM answer;
```
Grouping by `genre` puts the single NULL in a group of its own, and `COALESCE` labels it.
`ORDER BY n DESC, genre` uses the output names: Science fiction 4, then the three genres
with 2 books alphabetically, then Unknown 1.
:::
:::

:::exercise [easy] Prolific authors
For each author with **more than one** book, show `author`, the number of books as
`books`, and the average page count rounded to one decimal place as `avg_pages`. Order by
`author`.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT author, COUNT(*) AS books, AVG(pages) AS avg_pages
FROM books
GROUP BY author
ORDER BY author;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "only two authors have more than one book" CHECK (a IS 1),
  b CONSTRAINT "Jane Austen: 2 books, 453.0 pages on average" CHECK (b IS 1),
  c CONSTRAINT "Ursula K. Le Guin: 3 books, 291.3 pages on average (rounded)" CHECK (c IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 2,
  (SELECT books = 2 AND avg_pages = 453.0 FROM answer WHERE author = 'Jane Austen'),
  (SELECT books = 3 AND avg_pages = 291.3 FROM answer WHERE author = 'Ursula K. Le Guin');
```

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT author, COUNT(*) AS books, ROUND(AVG(pages), 1) AS avg_pages
FROM books
GROUP BY author
HAVING COUNT(*) > 1
ORDER BY author;
SELECT * FROM answer;
```
The condition is about groups, so it goes in `HAVING`. Le Guin's books have 304, 183 and
387 pages: 874 / 3 = 291.33..., which rounds to 291.3.
:::
:::

:::exercise [medium] Every member counts
Show every member's `name` and number of loans as `loans`, including members with no
loans (shown as 0). Order by `loans` descending, then `name`.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT m.name, COUNT(*) AS loans
FROM members AS m
JOIN loans AS l ON l.member_id = m.member_id
GROUP BY m.member_id
ORDER BY loans DESC, m.name;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "all 5 members should appear" CHECK (a IS 1),
  b CONSTRAINT "Priya has 0 loans (not 1!)" CHECK (b IS 1),
  c CONSTRAINT "Lena (5 loans) should come first" CHECK (c IS 1),
  d CONSTRAINT "the counts should add up to the 14 loans" CHECK (d IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 5,
  (SELECT loans FROM answer WHERE name = 'Priya') = 0,
  (SELECT name FROM answer LIMIT 1) = 'Lena',
  (SELECT SUM(loans) FROM answer) = 14;
```

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT m.name, COUNT(l.loan_id) AS loans
FROM members AS m
LEFT JOIN loans AS l ON l.member_id = m.member_id
GROUP BY m.member_id
ORDER BY loans DESC, m.name;
SELECT * FROM answer;
```
Two changes: `LEFT JOIN` keeps Priya, and `COUNT(l.loan_id)` ignores her padded row, which
has a NULL `loan_id`. Changing only one of them leaves a bug: with the left join but
`COUNT(*)`, Priya shows 1.
:::
:::

:::exercise [medium] Aggregates with SQL's NULL rules
Write `aggregate(rows, group_col, value_col)` that computes, for each group, the
dictionary `{"count_star", "count", "sum", "avg", "min", "max"}` exactly as SQL would:
`count_star` counts rows; the others ignore `None` values; `sum`, `avg`, `min` and `max`
are `None` when a group has no non-`None` values. Return a dictionary from group value to
its statistics. NULL group values form one group, keyed `None`.

```python starter
def aggregate(rows, group_col, value_col):
    pass
```

```python tests
rows = [{"g": "a", "v": 3}, {"g": "b", "v": None}, {"g": "a", "v": 5},
        {"g": None, "v": 1}, {"g": "a", "v": None}, {"g": None, "v": 7}]
r = aggregate(rows, "g", "v")
assert set(r) == {"a", "b", None}, "three groups, NULL is one group"
assert r["a"] == {"count_star": 3, "count": 2, "sum": 8, "avg": 4.0, "min": 3, "max": 5}, r["a"]
assert r["b"] == {"count_star": 1, "count": 0, "sum": None, "avg": None, "min": None, "max": None}, r["b"]
assert r[None]["sum"] == 8 and r[None]["count_star"] == 2
assert aggregate([], "g", "v") == {}
```

:::solution
```python
def aggregate(rows, group_col, value_col):
    groups = {}
    for row in rows:
        groups.setdefault(row[group_col], []).append(row[value_col])
    result = {}
    for g, values in groups.items():
        known = [v for v in values if v is not None]
        result[g] = {
            "count_star": len(values),
            "count": len(known),
            "sum": sum(known) if known else None,
            "avg": sum(known) / len(known) if known else None,
            "min": min(known) if known else None,
            "max": max(known) if known else None,
        }
    return result
```
Python's dictionary treats every `None` key as the same key, which matches SQL's rule
that NULLs group together. The `if known else None` guards give SQL's empty-input
results: Python's `sum([])` would be 0, but SQL's `SUM` of nothing is NULL. This version
keeps each group's values in a list; a real database keeps only running state (count,
sum, min, max), as in the hash aggregation example.
:::
:::

:::exercise [hard] Most borrowed in each genre
For each genre (ignore the book with no genre), show the most borrowed book or books, as
columns `genre`, `title`, `loans`. If several books tie for first place, show them all.
Order by `genre`, then `title`. Use a window function.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT genre, title, 0 AS loans
FROM books
WHERE genre IS NOT NULL
ORDER BY genre, title;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "expected 5 rows (Science has a tie)" CHECK (a IS 1),
  b CONSTRAINT "Science fiction: Dune with 4 loans" CHECK (b IS 1),
  c CONSTRAINT "Science: both A Brief History of Time and Cosmos, with 1 loan each" CHECK (c IS 1),
  d CONSTRAINT "Fantasy: The Hobbit with 2 loans" CHECK (d IS 1),
  e CONSTRAINT "order by genre then title" CHECK (e IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 5,
  (SELECT title || loans FROM answer WHERE genre = 'Science fiction') = 'Dune4',
  (SELECT group_concat(title || loans, '|') FROM answer WHERE genre = 'Science') = 'A Brief History of Time1|Cosmos1',
  (SELECT title || loans FROM answer WHERE genre = 'Fantasy') = 'The Hobbit2',
  (SELECT group_concat(genre, ',') FROM answer) = 'Classic,Fantasy,Science,Science,Science fiction';
```

:::hint
Use a CTE that counts loans per book (left join, so books with no loans count 0), then a
second CTE that adds `RANK() OVER (PARTITION BY genre ORDER BY loans DESC)`, and finally
select the rows with rank 1.
:::

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
WITH per_book AS (
    SELECT b.genre, b.title, COUNT(l.loan_id) AS loans
    FROM books AS b LEFT JOIN loans AS l ON l.book_id = b.book_id
    WHERE b.genre IS NOT NULL
    GROUP BY b.book_id
),
ranked AS (
    SELECT genre, title, loans,
           RANK() OVER (PARTITION BY genre ORDER BY loans DESC) AS r
    FROM per_book
)
SELECT genre, title, loans FROM ranked
WHERE r = 1
ORDER BY genre, title;
SELECT * FROM answer;
```
The window function cannot be tested in the same query's `WHERE`, because windows are
computed after `WHERE`; hence the second CTE. `RANK` (not `ROW_NUMBER`) keeps both Science
books, which tie at one loan each. The correlated-subquery version from the lesson gives
the same rows.
:::
:::

:::exercise [hard] Loans and reviews without fan-out
For every member show `name`, `loans` and `reviews` (counts, 0 where there are none),
ordered by `name`. Your query must give correct numbers even though a member can have many
loans and many reviews.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT m.name, COUNT(l.loan_id) AS loans, COUNT(r.review_id) AS reviews
FROM members AS m
LEFT JOIN loans   AS l ON l.member_id = m.member_id
LEFT JOIN reviews AS r ON r.member_id = m.member_id
GROUP BY m.member_id
ORDER BY m.name;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "all 5 members" CHECK (a IS 1),
  b CONSTRAINT "Amina made 4 loans and 2 reviews" CHECK (b IS 1),
  c CONSTRAINT "Lena made 5 loans and 3 reviews" CHECK (c IS 1),
  d CONSTRAINT "totals must be 14 loans and 8 reviews" CHECK (d IS 1),
  e CONSTRAINT "Priya: 0 and 0" CHECK (e IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 5,
  (SELECT loans = 4 AND reviews = 2 FROM answer WHERE name = 'Amina'),
  (SELECT loans = 5 AND reviews = 3 FROM answer WHERE name = 'Lena'),
  (SELECT SUM(loans) = 14 AND SUM(reviews) = 8 FROM answer),
  (SELECT loans = 0 AND reviews = 0 FROM answer WHERE name = 'Priya');
```

:::hint
Either aggregate loans and reviews in two derived tables grouped by `member_id` and
left-join those to members, or use two scalar subqueries in the `SELECT` list, one per
child table.
:::

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT m.name,
       (SELECT COUNT(*) FROM loans   AS l WHERE l.member_id = m.member_id) AS loans,
       (SELECT COUNT(*) FROM reviews AS r WHERE r.member_id = m.member_id) AS reviews
FROM members AS m
ORDER BY m.name;
SELECT * FROM answer;
```
Each correlated scalar subquery counts one child table on its own, so the two counts can
never multiply each other. `COUNT(*)` of no rows is 0, so Priya needs no `COALESCE`. The
derived-table version from the lesson's fan-out example is equally correct and can be
faster on big tables, because each child table is aggregated once rather than once per
member (though a good optimiser, helped by an index on `member_id`, makes both fast).
:::
:::

:::summary
- **Aggregate functions** reduce many rows to one value. `COUNT(*)` counts rows; `COUNT(col)`, `SUM`, `AVG`, `MIN` and `MAX` ignore NULLs; `SUM` of no rows is NULL.
- `GROUP BY` computes aggregates per group; all NULLs form one group. Every `SELECT` item must be grouped or aggregated.
- `WHERE` filters rows before grouping; `HAVING` filters groups after. The logical order is `FROM`, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, `ORDER BY`, `LIMIT`.
- To include zero counts, use a `LEFT JOIN` and count a right-table column, not `*`.
- Joining a parent to two child tables causes **fan-out**; aggregate each child separately first.
- Top-per-group questions use a correlated subquery or a **window function** (`RANK`, `ROW_NUMBER`, `SUM ... OVER`), which adds a value per row without collapsing rows. **CTEs** (`WITH`) name subqueries.
- Databases compute grouping by **hash aggregation** (a dictionary of running states) or **sort aggregation**.
:::
