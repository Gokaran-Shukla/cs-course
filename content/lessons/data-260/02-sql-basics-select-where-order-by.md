---
title: "SQL basics: SELECT, WHERE, ORDER BY"
minutes: 75
objectives:
  - "Write `SELECT` queries that choose columns, compute expressions and rename results"
  - "Filter rows with `WHERE`, using comparisons, `AND`/`OR`/`NOT`, `BETWEEN`, `IN` and `LIKE`"
  - "Explain SQL's three-valued logic and handle NULL correctly with `IS NULL` and `COALESCE`"
  - "Sort, de-duplicate and page through results with `ORDER BY`, `DISTINCT`, `LIMIT` and `OFFSET`"
  - "Run parameterised SQL from Python and explain why it prevents SQL injection"
---

A librarian asks: "Which science fiction books do we have in stock for under 9 riyals,
cheapest first?" In Python you would open a file, loop over the rows, test three
conditions, collect the matches and sort them: ten lines, and a new program for the next
question. In SQL it is one sentence:

```text
SELECT title, price FROM books
WHERE genre = 'Science fiction' AND copies > 0 AND price < 9
ORDER BY price;
```

You say *what* you want; the database works out *how*. This lesson teaches the part of
SQL you will use most: reading rows from one table, choosing which ones, and putting them
in order. It also teaches the one idea in SQL that trips up nearly everyone, the
missing value `NULL`.

## The catalogue

Every query in this lesson uses one table, a small made-up library catalogue. Run this box
first; it creates the table and fills it. (If you reload the page, run it again.)

```sql run
DROP TABLE IF EXISTS books;
CREATE TABLE books (
    id      INTEGER PRIMARY KEY,
    title   TEXT NOT NULL,
    author  TEXT NOT NULL,
    year    INTEGER,
    genre   TEXT,
    pages   INTEGER,
    price   REAL,
    copies  INTEGER NOT NULL DEFAULT 0
);
INSERT INTO books VALUES
 (1,  'Dune',                      'Frank Herbert',     1965, 'Science fiction', 412,  9.99, 3),
 (2,  'The Hobbit',                'J. R. R. Tolkien',  1937, 'Fantasy',         310,  8.50, 4),
 (3,  'A Brief History of Time',   'Stephen Hawking',   1988, 'Science',         256, 12.00, 2),
 (4,  'Neuromancer',               'William Gibson',    1984, 'Science fiction', 271,  7.99, 1),
 (5,  'The Left Hand of Darkness', 'Ursula K. Le Guin', 1969, 'Science fiction', 304,  8.99, 2),
 (6,  'Pride and Prejudice',       'Jane Austen',       1813, 'Classic',         432,  5.50, 3),
 (7,  'The Selfish Gene',          'Richard Dawkins',   1976, 'Science',         360, 11.50, 1),
 (8,  'Foundation',                'Isaac Asimov',      1951, 'Science fiction', 255,  7.50, 2),
 (9,  'Emma',                      'Jane Austen',       1815, 'Classic',         474,  NULL, 1),
 (10, 'The Name of the Wind',      'Patrick Rothfuss',  2007, 'Fantasy',         662, 10.99, 2),
 (11, 'The Martian',               'Andy Weir',         2011, 'Science fiction', 369,  9.50, 0),
 (12, 'Cosmos',                    'Carl Sagan',        1980, 'Science',         365, 13.00, 1),
 (13, 'A Wizard of Earthsea',      'Ursula K. Le Guin', 1968, 'Fantasy',         183,  6.99, 2),
 (14, 'Silent Spring',             'Rachel Carson',     1962, NULL,              368, 10.00, 1),
 (15, 'The Dispossessed',          'Ursula K. Le Guin', 1974, 'Science fiction', 387,  9.25, 1),
 (16, 'Middlemarch',               'George Eliot',      1871, 'Classic',         880,  7.00, 1);
SELECT COUNT(*) AS books_loaded FROM books;
```

Two values are missing on purpose: *Emma* has no price and *Silent Spring* no genre.

## Choosing columns: SELECT and FROM

The simplest query reads a whole table. `*` means "every column":

```sql run
SELECT * FROM books;
```

Usually you want only some columns. List them after `SELECT`, in the order you want:

```sql run
SELECT title, author FROM books;
```

The list after `SELECT` may contain **expressions**, not just column names, and
`AS` gives a result column a new name, called an **alias**:

```sql run
SELECT title,
       price,
       price * 1.15          AS price_with_vat,
       pages / 30            AS days_at_30_pages,
       title || ' by ' || author AS label
FROM books;
```

Three things to notice:

* `||` joins strings in SQL (most databases; MySQL uses `CONCAT`).
* `pages / 30` divides two integers, so SQLite gives an **integer** result, throwing the
  remainder away: 412 / 30 is 13. Write `pages / 30.0` for a decimal answer.
* *Emma* has no price, so `price * 1.15` is NULL too. Arithmetic with NULL gives NULL.

SQL keywords are not case-sensitive (`select` works), but writing them in capitals is a
common convention that makes queries easier to read. Text values go in **single quotes**:
`'Fantasy'`. Double quotes are for names of columns or tables, as in `"order"`, a column
whose name is also a keyword.

## Choosing rows: WHERE

`WHERE` keeps only the rows for which a condition is true. It is the relational
algebra's selection $\sigma$.

```sql run
SELECT title, year FROM books WHERE year < 1900;
```

The comparison operators are `=`, `<>` (or `!=`), `<`, `<=`, `>` and `>=`. Note the single
`=` for "equals": SQL has no `==`. Conditions combine with `AND`, `OR` and `NOT`. As in
Python, `AND` binds more tightly than `OR`, so use parentheses whenever you mix them:

```sql run
-- Le Guin's books that are fantasy or under 9 riyals
SELECT title, genre, price FROM books
WHERE author = 'Ursula K. Le Guin' AND (genre = 'Fantasy' OR price < 9);
```

Without the parentheses, `A AND B OR C` means `(A AND B) OR C`, which would also bring in
every book of any author under 9 riyals. Try deleting them and compare.

A few shorthands make conditions easier to read:

| Shorthand | Means |
|---|---|
| `pages BETWEEN 300 AND 400` | `pages >= 300 AND pages <= 400` (both ends included) |
| `genre IN ('Science', 'Classic')` | `genre = 'Science' OR genre = 'Classic'` |
| `title LIKE 'The %'` | title starts with `The ` (`%` matches any run of characters) |
| `title LIKE '_mma'` | `_` matches exactly one character |

```sql run
SELECT title, pages FROM books
WHERE pages BETWEEN 300 AND 400 AND genre IN ('Science', 'Fantasy');
```

```sql run
SELECT title FROM books WHERE title LIKE '%of%';
```

In SQLite, `LIKE` ignores the case of English letters, so `'%OF%'` gives the same answer.
Other databases differ: in PostgreSQL `LIKE` is case-sensitive and `ILIKE` is not.

:::example A reading list
**Problem.** A student wants science books (genre `Science`) costing at most 12.50 or any
book by Carl Sagan, showing the title, the price and how many copies are in.

**Plan.** Two alternatives joined by `OR`; the first is itself an `AND` of two
conditions. Parenthesise the `AND` part so the meaning is obvious.

**Solution.**

1. First alternative: `(genre = 'Science' AND price <= 12.50)`.
2. Second alternative: `author = 'Carl Sagan'`.
3. Combine with `OR` and choose the columns.

```sql run
SELECT title, price, copies FROM books
WHERE (genre = 'Science' AND price <= 12.50) OR author = 'Carl Sagan';
```

**Check.** The science books are *A Brief History of Time* (12.00), *The Selfish Gene*
(11.50) and *Cosmos* (13.00). The first two pass the price test; *Cosmos* is too expensive
but is by Carl Sagan, so it is included through the second alternative. Three rows.
:::

## NULL and three-valued logic

Which books are *not* science fiction?

```sql run
SELECT title, genre FROM books WHERE genre <> 'Science fiction';
```

Count them: 9 rows. But the table has 16 books and 6 science fiction books, so you
expected 10. *Silent Spring* is missing. Why?

Because its genre is NULL, and **any comparison with NULL gives neither true nor false
but a third truth value, UNKNOWN**. Is an unknown genre different from science fiction?
SQL's answer is "I don't know", and `WHERE` keeps a row only when the condition is
**true**. Unknown is not true, so the row is dropped. This is **three-valued logic**:

| `p` | `q` | `p AND q` | `p OR q` | `NOT p` |
|---|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | TRUE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN | TRUE |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

The rules make sense if you read UNKNOWN as "could be either": `FALSE AND anything` is
false whatever the unknown is, `TRUE OR anything` is true, and everything else stays
unknown.

The most surprising consequence: even `NULL = NULL` is UNKNOWN, not true. So you can never
find missing values with `=`:

```sql run
SELECT title FROM books WHERE price = NULL;     -- always zero rows!
```

```sql run
SELECT title FROM books WHERE price IS NULL;    -- the right way
```

The tools for NULL:

* `x IS NULL` and `x IS NOT NULL` test for a missing value; they are always true or false.
* `COALESCE(a, b, ...)` returns its first argument that is not NULL: a default value.
* In SQLite, `x IS y` compares values treating two NULLs as equal (the standard spells this
  `IS NOT DISTINCT FROM`).

:::example Fixing the NULL trap
**Problem.** List every book that is not science fiction, including books with no genre
recorded, and show `Unknown` where the genre is missing.

**Plan.** Make the condition true for NULL genres explicitly, and replace NULL in the
output with `COALESCE`.

**Solution.**

1. Keep a row if its genre is not science fiction *or* it has no genre:
   `genre <> 'Science fiction' OR genre IS NULL`.
2. Display `COALESCE(genre, 'Unknown')`.

```sql run
SELECT title, COALESCE(genre, 'Unknown') AS genre
FROM books
WHERE genre <> 'Science fiction' OR genre IS NULL;
```

**Check.** For *Silent Spring*, the first part is UNKNOWN and the second TRUE, and
`UNKNOWN OR TRUE` is TRUE, so it is kept. Now 10 rows, as expected:
16 books minus 6 science fiction.

An equivalent, shorter condition in SQLite is `genre IS NOT 'Science fiction'`, since
`IS NOT` treats NULL as an ordinary value.
:::

## Sorting, removing duplicates and limiting

Rows come back in no guaranteed order (lesson 1: a relation has none). To get an order,
ask for it with `ORDER BY`:

```sql run
SELECT title, year FROM books ORDER BY year DESC;
```

`ASC` (ascending, the default) and `DESC` (descending) apply to each sort key separately.
With several keys, the second breaks ties in the first, the third ties in the second, and
so on:

```sql run
SELECT author, title, year FROM books
ORDER BY author, year DESC;
```

Where do NULLs go? In SQLite they count as **smaller** than every value, so they come
first in ascending order and last in descending order. PostgreSQL does the opposite. Say
what you want explicitly with `NULLS FIRST` or `NULLS LAST`:

```sql run
SELECT title, price FROM books ORDER BY price NULLS LAST;
```

`DISTINCT` removes duplicate rows from the result, turning the bag into a set:

```sql run
SELECT DISTINCT genre FROM books ORDER BY genre;
```

`LIMIT n` keeps the first `n` rows, and `OFFSET k` skips `k` rows first. Together they
**page** through a long result, ten rows at a time say:

```sql run
SELECT title, price FROM books
ORDER BY price DESC, id
LIMIT 5 OFFSET 5;     -- the 6th to 10th most expensive books
```

Why `, id` at the end? Without a tie-breaker, two books with the same price may come back
in either order, and then page 1 and page 2 might both show one of them and neither show
the other. A unique last sort key makes the order **deterministic**.

## Computing new values: functions and CASE

SQL has many built-in functions. A few you will use constantly in SQLite:

| Function | Example | Result |
|---|---|---|
| `UPPER`, `LOWER` | `UPPER('dune')` | `DUNE` |
| `LENGTH` | `LENGTH('Emma')` | `4` |
| `SUBSTR(s, start, n)` | `SUBSTR('Foundation', 1, 5)` | `Found` (positions count from 1) |
| `ROUND(x, d)` | `ROUND(8.987, 2)` | `8.99` |
| `ABS`, `MAX(a, b)`, `MIN(a, b)` | `MAX(3, 7)` | `7` |
| `CAST(x AS type)` | `CAST('42' AS INTEGER)` | `42` |
| `COALESCE` | `COALESCE(NULL, 0)` | `0` |

`CASE` is SQL's `if`/`elif`/`else`. The first `WHEN` whose condition is true wins:

```sql run
SELECT title, pages,
       CASE
           WHEN pages < 300 THEN 'short'
           WHEN pages < 500 THEN 'medium'
           ELSE 'long'
       END AS length
FROM books
ORDER BY pages;
```

A `CASE` expression can also sort in a custom order: `ORDER BY CASE genre WHEN 'Classic'
THEN 1 WHEN 'Fantasy' THEN 2 ELSE 3 END` puts classics first, then fantasy, then the rest.

:::note The order SQL evaluates a query in
You *write* `SELECT ... FROM ... WHERE ... ORDER BY ... LIMIT`, but the database
*evaluates* it in a different logical order:

1. `FROM`: which table(s)
2. `WHERE`: keep the matching rows
3. `SELECT`: compute the output columns (and `DISTINCT`)
4. `ORDER BY`: sort
5. `LIMIT`/`OFFSET`: cut

This explains a rule that puzzles beginners: you cannot use a `SELECT` alias in `WHERE`
(the alias does not exist yet at step 2), but you *can* use it in `ORDER BY` (step 4).
SQLite is lenient and accepts aliases in `WHERE` too, but PostgreSQL refuses, so do not
rely on it.
:::

## SQL from Python

Real programs send SQL to the database from a host language. Python's standard library
includes the `sqlite3` module. You **connect** to a database (a file name, or
`":memory:"` for a temporary one), **execute** SQL through the connection, and
**fetch** the result rows as tuples:

```python run
import sqlite3

conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT, price REAL)")
conn.executemany("INSERT INTO books (title, price) VALUES (?, ?)",
                 [("Dune", 9.99), ("Emma", None), ("Cosmos", 13.00)])

rows = conn.execute("SELECT title, price FROM books ORDER BY title").fetchall()
print(rows)                      # a list of tuples; NULL arrives as None
for title, price in rows:
    print(f"{title:8} {price}")
```

The `?` marks are **placeholders**. You pass the values separately, and the database
fills them in safely. Never build SQL by pasting user input into a string. Here is why:

```python run
import sqlite3
conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE users (name TEXT, secret TEXT)")
conn.executemany("INSERT INTO users VALUES (?, ?)",
                 [("amina", "rose"), ("sam", "tulip"), ("lena", "daisy")])

name = "nobody' OR '1'='1"            # what an attacker types into a form

# DANGEROUS: the input becomes part of the SQL itself
query = f"SELECT name, secret FROM users WHERE name = '{name}'"
print("Query run:", query)
print("Unsafe:", conn.execute(query).fetchall())

# SAFE: the input is only ever treated as a value
print("Safe:  ", conn.execute("SELECT name, secret FROM users WHERE name = ?",
                              (name,)).fetchall())
```

The attacker's quote mark closed the string early and their `OR '1'='1'` became part of
the condition, which is true for every row, so every secret leaked. This is **SQL
injection**, for decades one of the most common security holes on the web. With a
placeholder, the input is sent as data, never parsed as SQL, so the worst it can do is
fail to match.

:::warning Common mistakes
1. **`= NULL` instead of `IS NULL`.** `price = NULL` is never true, so the query silently
   returns nothing.
2. **Forgetting NULL in negative conditions.** `genre <> 'X'` and `genre NOT IN (...)` both
   drop rows whose genre is NULL.
3. **Mixing `AND` and `OR` without parentheses.** `a AND b OR c` is `(a AND b) OR c`.
4. **Double quotes for text.** Write `'Fantasy'`. In standard SQL `"Fantasy"` means a column
   called Fantasy; SQLite falls back to treating it as text when no such column exists,
   which hides the bug until the day a column with that name appears.
5. **Integer division.** `pages / 30` drops the remainder in SQLite and PostgreSQL. Use
   `30.0` or `CAST(pages AS REAL)`.
6. **Relying on row order without `ORDER BY`,** or paging without a unique tie-breaker.
7. **Building SQL with f-strings or `+`.** Always use `?` placeholders for values.
:::

:::quiz Quick check
- q: "How many rows does `SELECT title FROM books WHERE price > 10 OR price <= 10` return for our 16-book catalogue?"
  options: ["16", "15", "0", "It depends on the order of the rows"]
  answer: B
  solution: |
    1. For every book with a price, exactly one of `price > 10` and `price <= 10` is true, so the row is kept.
    2. For *Emma*, `price` is NULL, so both comparisons are UNKNOWN, and `UNKNOWN OR UNKNOWN` is UNKNOWN.
    3. `WHERE` keeps only TRUE rows, so *Emma* is dropped: 16 - 1 = **15**. A forgets NULL; D is wrong because `WHERE` looks at each row on its own.
- q: "What is the value of `NULL = NULL` in SQL?"
  options: ["TRUE", "FALSE", "UNKNOWN (NULL)", "An error"]
  answer: C
  solution: |
    1. A comparison with a missing value cannot be decided: "is one unknown thing equal to another unknown thing?"
    2. So SQL gives the third truth value, UNKNOWN, which is represented by NULL.
    3. That is why we must test with `IS NULL`. Answer **C**.
- q: "Which conditions keep *Silent Spring* (genre NULL)? Select all that apply."
  type: multi
  options: ["`genre <> 'Fantasy'`", "`genre IS NULL`", "`COALESCE(genre, '') <> 'Fantasy'`", "`NOT (genre = 'Fantasy')`"]
  answer: [B, C]
  solution: |
    1. A: `NULL <> 'Fantasy'` is UNKNOWN, so the row is dropped.
    2. B: `IS NULL` is TRUE for a missing value: kept.
    3. C: `COALESCE` turns NULL into `''`, and `'' <> 'Fantasy'` is TRUE: kept.
    4. D: `genre = 'Fantasy'` is UNKNOWN and `NOT UNKNOWN` is still UNKNOWN: dropped.
- q: "Which query returns the 3rd, 4th and 5th cheapest books, reliably?"
  options: ["`SELECT title FROM books ORDER BY price LIMIT 3 OFFSET 2`", "`SELECT title FROM books ORDER BY price, id LIMIT 3 OFFSET 2`", "`SELECT title FROM books LIMIT 3 OFFSET 2 ORDER BY price, id`", "`SELECT title FROM books ORDER BY price, id LIMIT 2 OFFSET 3`"]
  answer: B
  solution: |
    1. `OFFSET 2` skips the two cheapest, then `LIMIT 3` takes the next three: positions 3, 4 and 5.
    2. A gives the right positions but without a tie-breaker; if two prices are equal the result can change between runs, so it is not reliable.
    3. C is a syntax error: `ORDER BY` must come before `LIMIT`.
    4. D skips three and takes two: positions 4 and 5.
    5. So **B**. (Note: with SQLite's default, the NULL price of *Emma* sorts first.)
:::

## Exercises

All SQL exercises use the `books` table from the first box on this page. Run that box
first if you have reloaded the page. Write your query inside the `CREATE VIEW answer AS`
statement; the last line of the starter shows your result.

:::exercise [easy] Old books
Show the `title` and `year` of every book published before 1900, oldest first.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT title, year
FROM books;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "the answer should have exactly the columns title and year" CHECK (a IS 1),
  b CONSTRAINT "there are 3 books from before 1900" CHECK (b IS 1),
  c CONSTRAINT "the oldest book should come first" CHECK (c IS 1),
  d CONSTRAINT "the newest of them should come last" CHECK (d IS 1)
);
INSERT INTO checks SELECT
  (SELECT group_concat(name) FROM pragma_table_info('answer')) = 'title,year',
  (SELECT COUNT(*) FROM answer) = 3,
  (SELECT title FROM answer LIMIT 1) = 'Pride and Prejudice',
  (SELECT title FROM answer LIMIT 1 OFFSET 2) = 'Middlemarch';
```

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT title, year
FROM books
WHERE year < 1900
ORDER BY year;
SELECT * FROM answer;
```
`WHERE year < 1900` keeps *Pride and Prejudice* (1813), *Emma* (1815) and *Middlemarch*
(1871); `ORDER BY year` sorts them ascending, the default, so the oldest comes first.
:::
:::

:::exercise [easy] Cheap science fiction in stock
Show the `title` and `price` of science fiction books that have at least one copy in
stock and cost less than 9, cheapest first.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT title, price
FROM books;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "expected 3 books" CHECK (a IS 1),
  b CONSTRAINT "the cheapest (Foundation, 7.50) should be first" CHECK (b IS 1),
  c CONSTRAINT "every book must be science fiction, in stock and under 9" CHECK (c IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 3,
  (SELECT title FROM answer LIMIT 1) = 'Foundation',
  (SELECT COUNT(*) FROM answer a JOIN books b ON a.title = b.title
     WHERE b.genre = 'Science fiction' AND b.copies > 0 AND b.price < 9) = 3;
```

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT title, price
FROM books
WHERE genre = 'Science fiction' AND copies > 0 AND price < 9
ORDER BY price;
SELECT * FROM answer;
```
All three conditions must hold, so they are joined with `AND`. The result is
*Foundation* (7.50), *Neuromancer* (7.99) and *The Left Hand of Darkness* (8.99).
*The Martian* fails twice: no copies and a price of 9.50.
:::
:::

:::exercise [medium] Everything but science fiction
List the `title` and `genre` of every book that is **not** science fiction, including
books whose genre is missing. Show missing genres as `'Unknown'`, keep the column name
`genre`, and sort by title.

```sql starter
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT title, genre
FROM books
WHERE genre <> 'Science fiction'
ORDER BY title;
SELECT * FROM answer;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "expected 10 rows: did you lose the book with no genre?" CHECK (a IS 1),
  b CONSTRAINT "Silent Spring should show the genre Unknown" CHECK (b IS 1),
  c CONSTRAINT "no science fiction allowed" CHECK (c IS 1),
  d CONSTRAINT "sort by title: A Brief History of Time first" CHECK (d IS 1),
  e CONSTRAINT "the columns should be called title and genre" CHECK (e IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM answer) = 10,
  (SELECT genre FROM answer WHERE title = 'Silent Spring') = 'Unknown',
  (SELECT COUNT(*) FROM answer WHERE genre = 'Science fiction') = 0,
  (SELECT title FROM answer LIMIT 1) = 'A Brief History of Time',
  (SELECT group_concat(name) FROM pragma_table_info('answer')) = 'title,genre';
```

:::hint
The starter's condition is UNKNOWN for a NULL genre. Add an alternative that is TRUE for
it, and use `COALESCE(...) AS genre` in the `SELECT` list.
:::

:::solution
```sql
DROP VIEW IF EXISTS answer;
CREATE VIEW answer AS
SELECT title, COALESCE(genre, 'Unknown') AS genre
FROM books
WHERE genre <> 'Science fiction' OR genre IS NULL
ORDER BY title;
SELECT * FROM answer;
```
`genre IS NULL` rescues *Silent Spring*, whose first comparison is UNKNOWN.
`COALESCE(genre, 'Unknown')` swaps the NULL for a readable label, and the alias keeps the
column name. In SQLite, `WHERE genre IS NOT 'Science fiction'` is an equivalent one-part
condition.
:::
:::

:::exercise [medium] A safe search function
Write `cheaper_than(conn, max_price, genre=None)` that returns a list of titles (strings)
of books whose price is below `max_price`, ordered by price and then title. If `genre` is
given, keep only that genre. Use `?` placeholders for every value: the tests include an
injection attempt.

```python starter
import sqlite3

def cheaper_than(conn, max_price, genre=None):
    pass

# a small database for testing
conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE books (title TEXT, genre TEXT, price REAL)")
conn.executemany("INSERT INTO books VALUES (?, ?, ?)", [
    ("Dune", "Science fiction", 9.99), ("Emma", "Classic", None),
    ("Foundation", "Science fiction", 7.50), ("The Hobbit", "Fantasy", 8.50),
    ("Middlemarch", "Classic", 7.00), ("Cosmos", "Science", 13.00)])
print(cheaper_than(conn, 9))
```

```python tests
assert cheaper_than(conn, 9) == ["Middlemarch", "Foundation", "The Hobbit"], cheaper_than(conn, 9)
assert cheaper_than(conn, 9, "Science fiction") == ["Foundation"]
assert cheaper_than(conn, 100, "Classic") == ["Middlemarch"], "Emma has no price, so it is not 'cheaper than' anything"
assert cheaper_than(conn, 100, "x' OR '1'='1") == [], "the genre must be passed as a value, not pasted into the SQL"
assert cheaper_than(conn, 5) == []
```

:::solution
```python
import sqlite3

def cheaper_than(conn, max_price, genre=None):
    sql = "SELECT title FROM books WHERE price < ?"
    params = [max_price]
    if genre is not None:
        sql += " AND genre = ?"
        params.append(genre)
    sql += " ORDER BY price, title"
    return [row[0] for row in conn.execute(sql, params).fetchall()]

conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE books (title TEXT, genre TEXT, price REAL)")
conn.executemany("INSERT INTO books VALUES (?, ?, ?)", [
    ("Dune", "Science fiction", 9.99), ("Emma", "Classic", None),
    ("Foundation", "Science fiction", 7.50), ("The Hobbit", "Fantasy", 8.50),
    ("Middlemarch", "Classic", 7.00), ("Cosmos", "Science", 13.00)])
```
Building the SQL text from *fixed* pieces is fine; only the *values* must travel as
parameters. Each row comes back as a tuple, so `row[0]` is the title. *Emma*'s NULL price
makes `price < ?` UNKNOWN, so it never appears, which is the correct meaning of "cheaper
than": we do not know its price.
:::
:::

:::exercise [hard] Paging without gaps
Write `page(conn, n, size)` returning the titles on page `n` (counting from 1) when the
books are listed from most to least expensive, with books of unknown price at the very end
and ties broken by `id`. Pages must not overlap or skip books.

```python starter
import sqlite3

def page(conn, n, size):
    pass

conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT, price REAL)")
conn.executemany("INSERT INTO books (title, price) VALUES (?, ?)", [
    ("A", 10.0), ("B", 8.0), ("C", 10.0), ("D", None), ("E", 8.0), ("F", 12.0), ("G", 10.0)])
print(page(conn, 1, 3))
```

```python tests
assert page(conn, 1, 3) == ["F", "A", "C"], page(conn, 1, 3)
assert page(conn, 2, 3) == ["G", "B", "E"]
assert page(conn, 3, 3) == ["D"], "the book with no price comes last"
assert page(conn, 4, 3) == []
everything = [t for k in range(1, 8) for t in page(conn, k, 2)]
assert sorted(everything) == list("ABCDEFG"), "every book exactly once across the pages"
```

:::hint
`LIMIT ? OFFSET ?` takes placeholders too. Page `n` starts after `(n - 1) * size` rows.
Sort by `price DESC NULLS LAST, id`.
:::

:::solution
```python
import sqlite3

def page(conn, n, size):
    rows = conn.execute(
        "SELECT title FROM books ORDER BY price DESC NULLS LAST, id "
        "LIMIT ? OFFSET ?", (size, (n - 1) * size)).fetchall()
    return [r[0] for r in rows]

conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT, price REAL)")
conn.executemany("INSERT INTO books (title, price) VALUES (?, ?)", [
    ("A", 10.0), ("B", 8.0), ("C", 10.0), ("D", None), ("E", 8.0), ("F", 12.0), ("G", 10.0)])
```
Three books cost 10.0. Without `id` as a tie-breaker, the database may order them
differently on different runs, and a book could then appear on two pages while another
vanishes. Adding the unique `id` makes the full order fixed, so consecutive `OFFSET`
windows tile it exactly. (For very large tables, `OFFSET` is slow because the database
still walks past all skipped rows; real systems often use **keyset pagination** instead,
`WHERE (price, id) < (?, ?)`, continuing from the last row seen.)
:::
:::

:::exercise [hard] Three-valued logic in Python
Model SQL's logic in Python, with `True`, `False` and `None` (for UNKNOWN):

* `sql_not(p)`, `sql_and(p, q)`, `sql_or(p, q)` following the truth table in this lesson;
* `sql_eq(a, b)`: `None` if either value is `None`, else `a == b`;
* `sql_not_in(x, values)`: SQL's `x NOT IN (values)`, which is
  `x <> v1 AND x <> v2 AND ...` (and TRUE for an empty list);
* `where_keeps(p)`: whether `WHERE` keeps a row whose condition is `p`.

Then explain, using your functions, why `SELECT ... WHERE 5 NOT IN (1, 2, NULL)` returns
no rows.

```python starter
def sql_not(p): pass
def sql_and(p, q): pass
def sql_or(p, q): pass
def sql_eq(a, b): pass
def sql_not_in(x, values): pass
def where_keeps(p): pass
```

```python tests
T, F, U = True, False, None
assert sql_and(F, U) is False and sql_and(U, F) is False
assert sql_and(T, U) is None and sql_and(U, U) is None and sql_and(T, T) is True
assert sql_or(T, U) is True and sql_or(U, T) is True
assert sql_or(F, U) is None and sql_or(F, F) is False
assert sql_not(U) is None and sql_not(T) is False
assert sql_eq(None, None) is None and sql_eq(3, 3) is True and sql_eq(3, 4) is False
assert sql_not_in(5, [1, 2]) is True
assert sql_not_in(5, [1, 2, None]) is None, "5 <> NULL is UNKNOWN, so the whole AND is UNKNOWN"
assert sql_not_in(1, [1, None]) is False, "1 <> 1 is FALSE, and FALSE AND anything is FALSE"
assert sql_not_in(5, []) is True
assert where_keeps(T) and not where_keeps(F) and not where_keeps(U)
```

:::hint
For `sql_and`: if either side is `False` the answer is `False`; otherwise if either is
`None` it is `None`; otherwise `True`. `sql_or` is the mirror image. Build `sql_not_in`
by folding `sql_and` over `sql_not(sql_eq(x, v))`, starting from `True`.
:::

:::solution
```python
def sql_not(p):
    return None if p is None else (not p)

def sql_and(p, q):
    if p is False or q is False:
        return False
    if p is None or q is None:
        return None
    return True

def sql_or(p, q):
    if p is True or q is True:
        return True
    if p is None or q is None:
        return None
    return False

def sql_eq(a, b):
    if a is None or b is None:
        return None
    return a == b

def sql_not_in(x, values):
    result = True
    for v in values:
        result = sql_and(result, sql_not(sql_eq(x, v)))
    return result

def where_keeps(p):
    return p is True
```
For `5 NOT IN (1, 2, NULL)`: `5 <> 1` is TRUE, `5 <> 2` is TRUE, but `5 <> NULL` is
UNKNOWN, and `TRUE AND TRUE AND UNKNOWN` is UNKNOWN. `where_keeps(None)` is `False`, so
the row disappears. In practice this bites when you write
`WHERE id NOT IN (SELECT book_id FROM loans)` and one `book_id` is NULL: the query
suddenly returns nothing at all. Lesson 3 shows the safe alternative, `NOT EXISTS`.
:::
:::

:::summary
- `SELECT columns FROM table` reads data; the `SELECT` list may hold expressions, and `AS` names them.
- `WHERE` keeps rows whose condition is **true**; combine conditions with `AND`, `OR`, `NOT` (parenthesise mixtures) and use `BETWEEN`, `IN` and `LIKE` (`%` any run, `_` one character) as shorthands.
- NULL means "missing". Comparisons with NULL are **UNKNOWN**, so `= NULL` never matches and negative conditions drop NULL rows. Use `IS NULL`, `IS NOT NULL` and `COALESCE`.
- `ORDER BY` is the only way to get a guaranteed order; add a unique tie-breaker for stable paging with `LIMIT` and `OFFSET`. `DISTINCT` removes duplicate rows.
- Logical evaluation order: `FROM`, `WHERE`, `SELECT`, `ORDER BY`, `LIMIT`.
- In SQLite, integer division truncates, `||` joins strings, `LIKE` ignores case and NULLs sort first.
- From Python, use `sqlite3` with `?` placeholders; never paste input into SQL text, or you invite **SQL injection**.
:::
