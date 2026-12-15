---
title: "Project: A contact book that remembers"
lead: "Build a contact book that saves to and loads from a JSON file, checks everything the user types, and explains every problem in plain words instead of crashing."
---

Every useful program you have written so far forgets everything the moment it ends. This
project changes that. You'll build a contact book that keeps its contacts in a JSON file,
so they are still there tomorrow; that refuses nonsense such as a phone number of `12`, with
a message that says exactly what's wrong; and that never loses data, even if the file is
damaged or the computer crashes in the middle of a save. It uses every lesson of this
module: string methods to clean input, f-strings to print a tidy table, files and JSON to
persist data, and exceptions, both caught and raised, to fail gracefully. Build it
yourself first; a reference solution is folded away at the end.

## What you'll build

A menu-driven program. A session might look like this:

```text
Contact book: 0 contact(s) loaded from contacts.json.

[L]ist  [A]dd  [F]ind  [D]elete  [Q]uit
> a
Name: Amina Al-Amri
Phone: +966 55 123 4567
Email (optional): Amina@Example.com
Added Amina Al-Amri.

[L]ist  [A]dd  [F]ind  [D]elete  [Q]uit
> a
Name: Sam
Phone: 12
Email (optional): sam@
Error: the phone number '12' should be 8 to 15 digits, optionally starting with +; the email 'sam@' doesn't look like name@example.com

[L]ist  [A]dd  [F]ind  [D]elete  [Q]uit
> l
Name           Phone          Email
-------------  -------------  -----------------
Amina Al-Amri  +966551234567  amina@example.com

[L]ist  [A]dd  [F]ind  [D]elete  [Q]uit
> q
Goodbye!
```

Run it again and Amina is still there, because she was saved to `contacts.json`.

## Specification

Your program must:

1. **Store** contacts in a JSON file, `contacts.json`, shaped like the example below: an
   object with a `version` number and a list of contacts, each with a `name`, a `phone`
   and an `email` (possibly empty). Write it with `indent=2` so a person can read it.
2. **Load** the file at start-up. A missing file means an empty book, not an error.
3. **Refuse to start**, with a clear message and *without touching the file*, if the file
   exists but is damaged: not valid JSON, not the right shape, or holding an invalid
   contact. Never overwrite a file you couldn't read.
4. **Validate** every contact before adding it, and report *all* its problems at once:
   * the name, with surrounding spaces removed and inner runs of spaces squashed to one,
     must not be empty, and at most 50 characters;
   * the phone, with spaces and dashes removed, is an optional `+` followed by 8 to 15
     digits `0` to `9`;
   * the email is optional; if given, it is stored in lower case, and must have exactly
     one `@`, with text before it and a dot inside the part after it.
5. **Reject duplicates**: two contacts can't have the same name, ignoring case.
6. **Offer** these commands: list all contacts as a table sorted by name; add; find (any
   contact whose name, phone or email contains the search text, ignoring case); delete by
   name; quit. Accept a command's first letter or its whole word, in any case.
7. **Save** after every change, **atomically**: write to a temporary file, then replace
   the real file with `os.replace`, so that a crash mid-save can't corrupt it.
8. **Never crash on bad input.** Every expected problem (invalid contact, duplicate, unknown
   name, unknown command, file trouble) is reported in one friendly line, and the menu
   continues. Unexpected bugs, though, must *not* be hidden.

Design your code as small functions, each testable on its own, with **your own exception
types**: a base `ContactError` and specific kinds below it (for example `ValidationError`,
`DuplicateError`, `NotFoundError` and `StorageError`). The menu loop then needs just one
`except ContactError`.

## Leads

**First step.** Decide on your data before writing any menu. Here is the file format from
the specification, built as a Python value, turned into JSON text and back. Run it, and
keep it in mind as the shape everything else must produce and accept:

```python run
import json

example = {"version": 1, "contacts": [
    {"name": "Amina Al-Amri", "phone": "+966551234567", "email": "amina@example.com"},
    {"name": "Sam Lee", "phone": "0551234567", "email": ""},
]}
text = json.dumps(example, indent=2)
print(text)
back = json.loads(text)
print(back == example, len(back["contacts"]), "contacts")
```

Then build in milestones, testing each before starting the next. The menu comes almost
last: functions without `input()` are far easier to test.

### Milestone 1: exception types and validation

Define the exception hierarchy, then write `validate(name, phone, email)`, which returns a
cleaned contact dict or raises `ValidationError` listing every problem.

:::hint
The exercise *Validate a whole contact* in lesson 6 is most of this milestone. Collect
problem messages in a list and raise once, joined with `"; "`. `" ".join(name.split())`
trims and squashes spaces in one move. For the phone, `isdecimal()` alone also accepts
digits from other scripts, such as `٣`; add `isascii()` if you want only `0` to `9`.
`partition("@")` splits an email into user, `@` and domain.
:::

### Milestone 2: the book's operations

Represent the book as a list of contact dicts. Write `add(book, contact)` (raising
`DuplicateError`), `remove(book, name)` (raising `NotFoundError`) and
`search(book, text)` (returning a list of matches).

:::hint
A helper `find_index(book, name)` that compares `casefold()`ed names and returns the
position or `-1` serves both `add` and `remove`; it's the search pattern from *Loop
patterns*. For `search`, `any(...)` over the three fields keeps the test to one line.
:::

### Milestone 3: save and load

Write `save(book, path)` and `load(path)`. Saving must be atomic; loading a missing file
returns `[]`.

:::hint
`save` is lesson 3's `save_text` with `json.dump` inside: write to `path + ".tmp"`, then
`os.replace`. Sort the contacts by name before saving, so the file changes as little as
possible between saves. In `load`, catch `FileNotFoundError` and return an empty list.
:::

### Milestone 4: a load that can't be fooled

Make `load` raise `StorageError` (chained with `from e`) for invalid JSON, for JSON of the
wrong shape, and for a contact in the file that is incomplete or invalid. Hand-edited and
half-copied files are real; your program must survive them.

:::hint
Check the shape with guard clauses: `isinstance(data, dict)` and
`isinstance(data.get("contacts"), list)`. Then run every stored contact back through
`validate` and `add`, so the file obeys exactly the same rules as the keyboard. A record
like `{"name": "A"}` raises `KeyError` when you look up its phone; a record that's a list
raises `TypeError`. Translate those into `StorageError` that says *which* contact
(`enumerate(..., start=1)`) is bad.
:::

### Milestone 5: a tidy table

Write `table(contacts)` that returns the contacts as a text table with columns sized to
their contents, sorted by name, showing `-` for a missing email.

:::hint
This is the self-sizing table from lesson 2: format the cells first, compute each
column's width with `max(len(...))` over the header and the rows, then use
`f"{cell:<{width}}"`. Return a string rather than printing, so a test can check it.
:::

### Milestone 6: the menu loop

Now write `main()`: load (refusing to start on `StorageError`), then loop over the menu,
calling your functions. Save after every successful change.

:::hint
Put one `try` around the body of each pass through the loop, with a single
`except ContactError as e: print("Error:", e)`. Because all your exceptions share that
base class, every expected problem lands there, and the loop simply continues. Do **not**
catch `Exception`: a real bug should still produce a traceback while you develop.
Finish the file with `if __name__ == "__main__": main()`, so that importing it for testing
doesn't start the menu.
:::

### Milestone 7: polish

Read every message your program can print, out loud. Does each one say what went wrong and
what to do? Check plurals, capitals and the wording of the menu.

:::hint
A useful exercise: deliberately trigger each error in turn and copy its message into a
list. If two different problems produce the same message, or a message names an internal
detail (like `KeyError: 'phone'`) instead of something the user understands, rewrite it.
:::

## How to test

Test the functions with `assert`, without touching the menu. Run file tests in a practice
folder (`os.chdir(tempfile.mkdtemp())`, as in the lessons) so you never damage a real
contact book:

```python
c = validate("  Amina   Al-Amri ", "+966 55-123-4567", " Amina@Example.COM ")
assert c == {"name": "Amina Al-Amri", "phone": "+966551234567", "email": "amina@example.com"}

book = []
add(book, c)
try:
    add(book, validate("amina al-amri", "0551234567", ""))
except DuplicateError:
    pass
else:
    assert False, "duplicate names must be refused"

save(book, "test.json")
assert load("test.json") == book
assert load("does-not-exist.json") == []
```

Then work through this plan, by hand, in the running program:

| Test | What to do | Expected |
|---|---|---|
| First run | delete `contacts.json`, start | "0 contact(s) loaded", no error |
| Valid add | add a full contact | "Added ...", and it's in the file |
| No email | add with an empty email | accepted; table shows `-` |
| Several problems | name blank, phone `12`, email `x@` | *one* message listing all three |
| Duplicate | add the same name in other capitals | refused |
| Find | search for part of a phone number | the right contact(s) |
| Delete unknown | delete a name that isn't there | friendly message, menu continues |
| Unknown command | type `hello` | friendly message |
| Persistence | quit, start again, list | everything is still there |
| Damaged file | delete a comma from `contacts.json`, start | clear message with line number; file unchanged |
| Wrong shape | replace the file's contents with `[1, 2]` | "not a contact book file"; file unchanged |
| Bad record | delete one contact's `"phone"` line | message names that contact; file unchanged |
| Crash safety | look in the folder after several saves | no `.tmp` file left behind |

The three "file unchanged" rows matter most: a program that "repairs" a damaged file by
saving an empty book over it has destroyed the user's data.

## Stretch goals

* **Edit a contact.** Change one field of an existing contact, re-validating it; make sure
  renaming to an existing name is refused, but "renaming" to the same name in other
  capitals is allowed.
* **Several phone numbers.** Change the format to store a *list* of phones per contact,
  and bump `version` to 2. Make `load` upgrade a version 1 file automatically. This is a
  **schema migration**, a daily task in real software.
* **Import and export CSV.** Export the book to a CSV file with `DictWriter` that opens in
  a spreadsheet, and import contacts from one, reporting each bad row by its line number
  and importing the rest.
* **Back up damaged files.** Instead of refusing to start, offer to rename a damaged file
  to `contacts.json.broken` and start with an empty book, so the user keeps the old data
  to repair by hand.
* **Birthdays.** Add an optional birthday stored as `YYYY-MM-DD`, validate it with
  `datetime.date.fromisoformat` (catching its `ValueError`), and add a command that lists
  the birthdays in the next 30 days.

:::challenge Build your own
Files, text and error handling are what turn exercises into tools. Here are ideas at this
level, from the practical to the research frontier, each with a lead.

1. **A personal spending report.** Most banks can export transactions as CSV. Write a
   program that reads such an export, puts each transaction in a category by keywords in
   its description (a dict from keyword to category), and prints monthly totals per
   category as a table. *Lead:* start with `csv.DictReader` on a hand-made file of ten
   rows; your first milestone is the total per category for one month. Expect messy data:
   amounts with thousands separators or a currency sign, dates in local formats. Report
   each unparseable row by line number instead of stopping, as in lesson 5.
2. **A web-server log analyser.** Servers record every request in a log, one line each. The
   **NASA-HTTP** logs from 1995, from the Internet Traffic Archive, are a classic free
   dataset: two months of real requests to NASA's Kennedy Space Center web server. Find the
   busiest hours, the most requested pages and the share of errors (status codes 4xx and
   5xx). *Lead:* read the file line by line (it's large), split each line with string
   methods (the request is the part between the first pair of double quotes), and count
   with dictionaries. Some lines are malformed: count and skip them.
3. **Unicode-proof names.** Is `"café"` equal to `"café"`? Not always: one may store `é`
   as a single character and the other as `e` followed by a combining accent. Read Patrick
   McKenzie's essay *Falsehoods Programmers Believe About Names*, then make your contact
   book's duplicate check survive it. *Lead:* `unicodedata.normalize("NFC", text)` from the
   standard library puts both forms into one canonical form; build a test list of twenty
   tricky names (accents, apostrophes, very short and very long names, names in Arabic and
   Chinese scripts) and see which of your rules break.
4. **Finding duplicates that aren't exact.** "Amina Al-Amri" and "Amina Alamri" with the
   same phone are probably one person. Deciding when two records describe the same entity
   is called **record linkage**, a research field since Ivan Fellegi and Alan Sunter's
   1969 paper *A Theory for Record Linkage*. *Lead:* the standard library's `difflib`
   module has `SequenceMatcher(None, a, b).ratio()`, a similarity score from 0 to 1. Start
   by listing all pairs of contacts with a name similarity above 0.85 or an identical
   phone number, and judge by eye how many are real duplicates.
5. **Break your own parser: fuzzing.** Code that reads untrusted files is where many
   security bugs live, and Nicolas Seriot's study *Parsing JSON is a Minefield* shows that
   even mature JSON parsers disagree on unusual inputs. **Fuzzing** means feeding a program
   huge numbers of random or mutated inputs to find crashes. *Lead:* write a loop that
   takes a valid `contacts.json`, makes a random change (delete, duplicate or replace a
   random character, using the `random` module), and calls your `load` on the result
   10,000 times. The goal: `load` must only ever return a book or raise `StorageError`,
   never anything else. When you're ready for more, the **Hypothesis** library does this
   systematically (property-based testing), and **American Fuzzy Lop** (AFL) is the tool
   that made fuzzing famous.
6. **Validation as data.** Instead of writing `if` statements for each field, describe the
   rules as data, such as `{"phone": {"type": "string", "pattern": ...}}`, and write one
   function that checks any record against any description. This is the idea behind
   **JSON Schema**, a published standard for describing JSON documents, and the Python
   library **pydantic**. *Lead:* support just three rules first (required, type, maximum
   length), and make your contact book use your validator instead of `validate`.
:::

## Reference solution

Only open this after you have a working contact book of your own. There are many good
designs; compare the structure with yours rather than the wording.

:::solution Show a reference solution
```python
"""A contact book that keeps its contacts in a JSON file."""
import json
import os

FILE = "contacts.json"


class ContactError(Exception):
    """Base class for every problem the contact book reports to the user."""

class ValidationError(ContactError):
    """A name, phone number or email address is not acceptable."""

class DuplicateError(ContactError):
    """A contact with that name already exists."""

class NotFoundError(ContactError):
    """No contact has that name."""

class StorageError(ContactError):
    """The contacts file can't be read or written."""


# ---------------------------------------------------------------- validation
def validate(name, phone, email):
    """Return a cleaned contact dict, or raise ValidationError listing every problem."""
    problems = []
    name = " ".join(name.split())                      # trim and squash inner spaces
    if not name:
        problems.append("the name can't be empty")
    elif len(name) > 50:
        problems.append("the name can't be longer than 50 characters")

    phone = phone.strip().replace(" ", "").replace("-", "")
    digits = phone.removeprefix("+")
    if not (digits.isdecimal() and digits.isascii() and 8 <= len(digits) <= 15):
        problems.append(f"the phone number {phone!r} should be 8 to 15 digits, optionally starting with +")

    email = email.strip().lower()
    if email:                                          # email is optional
        user, at, domain = email.partition("@")
        if not user or not at or "@" in domain or "." not in domain.strip("."):
            problems.append(f"the email {email!r} doesn't look like name@example.com")

    if problems:
        raise ValidationError("; ".join(problems))
    return {"name": name, "phone": phone, "email": email}


# ---------------------------------------------------------------- the book
def find_index(book, name):
    """Position of the contact called name (ignoring case), or -1."""
    key = name.casefold()
    for i, contact in enumerate(book):
        if contact["name"].casefold() == key:
            return i
    return -1


def add(book, contact):
    if find_index(book, contact["name"]) != -1:
        raise DuplicateError(f"there is already a contact called {contact['name']!r}")
    book.append(contact)


def remove(book, name):
    i = find_index(book, name)
    if i == -1:
        raise NotFoundError(f"there is no contact called {name!r}")
    return book.pop(i)


def search(book, text):
    """Contacts whose name, phone or email contains text, ignoring case."""
    key = text.strip().casefold()
    return [c for c in book
            if any(key in c[field].casefold() for field in ("name", "phone", "email"))]


# ---------------------------------------------------------------- storage
def load(path=FILE):
    """Return the list of contacts in path; an empty list if the file doesn't exist yet."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as e:
        raise StorageError(f"{path} is damaged (line {e.lineno}, column {e.colno}); "
                           "fix or move it, then start again") from e
    except (OSError, UnicodeDecodeError) as e:
        raise StorageError(f"can't read {path}: {e}") from e

    if not isinstance(data, dict) or not isinstance(data.get("contacts"), list):
        raise StorageError(f"{path} is not a contact book file")
    book = []
    for number, record in enumerate(data["contacts"], start=1):
        try:
            contact = validate(record["name"], record["phone"], record.get("email", ""))
            add(book, contact)
        except (KeyError, TypeError, AttributeError) as e:
            raise StorageError(f"contact {number} in {path} is incomplete") from e
        except ContactError as e:
            raise StorageError(f"contact {number} in {path} is invalid: {e}") from e
    return book


def save(book, path=FILE):
    """Write the book to path atomically: a crash never leaves a half-written file."""
    data = {"version": 1, "contacts": sorted(book, key=lambda c: c["name"].casefold())}
    temp = path + ".tmp"
    try:
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(temp, path)
    except OSError as e:
        raise StorageError(f"could not save to {path}: {e}") from e


# ---------------------------------------------------------------- display
def table(contacts):
    if not contacts:
        return "(no contacts)"
    headers = ("Name", "Phone", "Email")
    rows = [(c["name"], c["phone"], c["email"] or "-")
            for c in sorted(contacts, key=lambda c: c["name"].casefold())]
    widths = [max(len(r[i]) for r in rows + [headers]) for i in range(3)]
    lines = ["  ".join(f"{h:<{w}}" for h, w in zip(headers, widths)),
             "  ".join("-" * w for w in widths)]
    lines += ["  ".join(f"{cell:<{w}}" for cell, w in zip(r, widths)) for r in rows]
    return "\n".join(line.rstrip() for line in lines)


# ---------------------------------------------------------------- the program
MENU = "\n[L]ist  [A]dd  [F]ind  [D]elete  [Q]uit"


def main():
    try:
        book = load()
    except StorageError as e:
        print("Error:", e)
        print("Your file has not been changed.")
        return
    print(f"Contact book: {len(book)} contact(s) loaded from {FILE}.")

    while True:
        print(MENU)
        choice = input("> ").strip().lower()
        try:
            if choice in ("l", "list"):
                print(table(book))
            elif choice in ("a", "add"):
                contact = validate(input("Name: "), input("Phone: "), input("Email (optional): "))
                add(book, contact)
                save(book)
                print(f"Added {contact['name']}.")
            elif choice in ("f", "find"):
                print(table(search(book, input("Search for: "))))
            elif choice in ("d", "delete"):
                gone = remove(book, input("Name to delete: "))
                save(book)
                print(f"Deleted {gone['name']}.")
            elif choice in ("q", "quit"):
                print("Goodbye!")
                break
            else:
                print(f"Sorry, {choice!r} is not a menu choice.")
        except ContactError as e:
            print("Error:", e)


if __name__ == "__main__":
    main()
```

How it fits together:

* The **exception hierarchy** is the backbone. Every function raises a specific
  `ContactError`; `main` catches the base class once and prints the message. Errors that
  aren't `ContactError`s, which would be bugs, are deliberately *not* caught.
* `validate` is used **twice**: for what the user types, and for every record in the file.
  So the file can never contain a contact the keyboard would have refused.
* `load` distinguishes a missing file (normal on the first run: return `[]`) from a damaged
  one (raise `StorageError`, chained with `from e` so the original error isn't lost), and
  `main` refuses to start rather than saving over a file it couldn't read.
* `save` writes a temporary file and swaps it in with `os.replace`, so a crash leaves
  either the old file or the new one, never half of each.
* Only `main` calls `input` and `print`. Every other function takes arguments and returns
  values or raises, which is why the tests in *How to test* can check them without typing
  anything.
:::
