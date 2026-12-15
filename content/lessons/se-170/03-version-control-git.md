---
title: "Version control with Git"
minutes: 75
objectives:
  - "Explain what version control is and how Git's working tree, staging area and repository fit together"
  - "Record changes as commits with clear messages, and inspect them with `status`, `diff` and `log`"
  - "Undo mistakes safely with `restore`, `revert` and `.gitignore`"
  - "Create branches, merge them and resolve a merge conflict"
  - "Describe how Git identifies every file and commit by a hash of its contents"
---

Yesterday your program worked. Today it prints nonsense, and you have changed a dozen
things since. Which change broke it? You could keep copies, `report.py`, `report_old.py`,
`report_final.py`, `report_final_REALLY.py`, but you know how that ends. Every professional
programmer solves this problem the same way, with **version control**: a tool that keeps
every saved version of every file, tells you exactly what changed between any two, and
lets you go back. The tool almost everyone uses is **Git**, created by Linus Torvalds in
2005 to manage the Linux kernel and now used for nearly all software in the world. This
lesson teaches you to use it for your own work.

:::note Running Git
Git is a command-line program you install on your own computer: it comes with Xcode's
command-line tools on macOS (type `git --version` and accept the offer to install), with
Git for Windows (which also gives you Git Bash), and on Linux through the package manager
(`sudo apt install git`). The Git sessions below are real; type them in your own terminal
to follow along. The green **Run** boxes model Git's ideas in Python.
:::

## Snapshots, commits and repositories

A **repository** (or *repo*) is a project folder whose history Git is keeping. The history
lives in a hidden folder called `.git` inside the project. Do not edit it by hand.

Git records history as a series of **commits**. A commit is a **snapshot** of every file in
the project at one moment, together with who made it, when, a **message** saying why, and a
link to the commit before it, its **parent**. Each commit is named by a long hexadecimal
**hash** such as `a66de840ed9611f5deb96ddb7a15bb48ba7d56e1`, usually shortened to its first
seven characters, `a66de84`.

Between commits, your files can be in three places:

```text
 working tree            staging area              repository (.git)
 (the files you edit)    (the next commit,         (all the commits
                          being prepared)           ever made)
        │                       │                        │
        │ ──── git add ───────► │                        │
        │                       │ ──── git commit ─────► │
        │ ◄──────────────── git restore ──────────────── │
```

* The **working tree** is the ordinary files in your folder, which you edit as usual.
* The **staging area** (also called the **index**) holds the changes you have chosen to
  put in the next commit.
* The **repository** holds the commits.

Why the middle step? Because it lets you choose. If you fixed a bug *and* tidied some
comments, you can stage and commit the bug fix on its own, then the tidying, so that each
commit is one meaningful change. Small, single-purpose commits make history easy to read
and easy to undo.

## Your first repository

Once per computer, tell Git who you are; it writes this into every commit:

```text
$ git config --global user.name "Ada Lovelace"
$ git config --global user.email "ada@example.org"
$ git config --global init.defaultBranch main
```

Now turn a project folder into a repository and make the first commit. Read every message
Git prints: Git is unusually good at telling you what to do next.

```text
$ cd weather
$ git init
Initialized empty Git repository in /home/ada/weather/.git/
$ git status
On branch main

No commits yet

Untracked files:
  (use "git add <file>..." to include in what will be committed)
	README.md
	report.py

nothing added to commit but untracked files present (use "git add" to track)
$ git add README.md
$ git status --short
A  README.md
?? report.py
$ git add report.py
$ git commit -m "Add README and first script"
[main (root-commit) 00d6646] Add README and first script
 2 files changed, 4 insertions(+)
 create mode 100644 README.md
 create mode 100644 report.py
```

**Untracked** files are ones Git has never been told about. `git add` stages them;
`git commit -m "..."` records everything staged as a new commit. `git status --short` gives
two columns: the left one describes the staging area, the right one the working tree.

| Short code | Meaning |
|---|---|
| `??` | untracked: Git has never seen this file |
| `A ` | added: a new file, staged |
| ` M` | modified in the working tree, not staged yet |
| `M ` | modified and staged |
| `MM` | staged, then changed again since staging |

## Seeing what changed: `diff` and `log`

Edit `report.py`, then ask Git what is different from the last commit:

```text
$ git status
On branch main
Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   report.py

no changes added to commit (use "git add" and/or "git commit -a")
$ git diff
diff --git a/report.py b/report.py
index 11b15b1..84bb9ce 100644
--- a/report.py
+++ b/report.py
@@ -1 +1,2 @@
-print("hello")
+temps = [31, 12, 29]
+print("mean:", sum(temps) / len(temps))
```

A **diff** shows changes line by line: lines starting with `-` were removed, lines starting
with `+` were added, and lines starting with a space are unchanged context. The `@@ -1 +1,2 @@`
**hunk header** says "line 1 of the old file became lines 1 to 2 of the new one". `git diff`
compares the working tree with the staging area; after `git add`, use `git diff --staged`
to see what *will* be committed.

```text
$ git add report.py
$ git commit -m "Compute the mean temperature"
[main a66de84] Compute the mean temperature
 1 file changed, 2 insertions(+), 1 deletion(-)
$ git log --oneline
a66de84 Compute the mean temperature
00d6646 Add README and first script
$ git log -1
commit a66de840ed9611f5deb96ddb7a15bb48ba7d56e1
Author: Ada Lovelace <ada@example.org>
Date:   Tue Dec 15 14:38:57 2026 +0000

    Compute the mean temperature
```

`git log` lists commits, newest first; `--oneline` gives one line each, and `git show a66de84`
shows a single commit with its diff.

### Writing good commit messages

The message is a note to every future reader, including you in six months. The widely used
convention:

* a **summary line** of about 50 characters or fewer, in the **imperative mood**, as if
  giving an order: "Fix rounding of negative temperatures", not "fixed stuff" or "changes";
* if more is needed, a blank line and then a **body** explaining *why* the change was made
  (the diff already shows *what*).

A good test: the summary should complete the sentence "If applied, this commit will ...".

:::example Two changes, two commits
**Problem.** You have fixed a bug in `report.py` and, while there, also corrected a typo in
`README.md`. Record them as two separate commits.

**Plan.** The staging area lets you pick which changes go in each commit. Stage one file,
commit, then the other.

**Solution.**

1. Check the situation:

```text
$ git status --short
 M README.md
 M report.py
```

2. Stage and commit only the bug fix, then check what is left:

```text
$ git add report.py
$ git commit -m "Ignore empty lines when reading temperatures"
[main 3f9c2e1] Ignore empty lines when reading temperatures
 1 file changed, 2 insertions(+)
$ git status --short
 M README.md
```

3. Commit the typo fix on its own:

```text
$ git add README.md
$ git commit -m "Fix spelling of Fahrenheit in README"
[main 7b1d0a4] Fix spelling of Fahrenheit in README
 1 file changed, 1 insertion(+), 1 deletion(-)
```

**Check.** `git log --oneline` shows two commits, each describing one change. If the bug fix
ever needs undoing, you can undo it without also undoing the typo fix. When two unrelated
changes are in the *same* file, `git add -p` ("patch") lets you stage it hunk by hunk.
:::

## Undoing things, and ignoring things

Git's great promise is that anything you have **committed** can be recovered. Here are the
everyday undo tools:

| Situation | Command | Effect |
|---|---|---|
| I messed up a file and want the last committed version back | `git restore report.py` | discards the uncommitted changes (they are gone for good) |
| I staged a file by mistake | `git restore --staged report.py` | unstages it; your edits stay in the working tree |
| I just committed with a typo in the message, and haven't shared it | `git commit --amend -m "Better message"` | replaces the last commit |
| An old commit was a mistake | `git revert a66de84` | makes a **new** commit that undoes it; history is kept |
| I want to see an old version | `git switch --detach a66de84` | moves your working tree to that commit (come back with `git switch main`) |

`git revert` is the safe choice for anything other people may already have, because it adds
to history instead of rewriting it. You will also meet `git reset --hard`, which throws away
commits and uncommitted work; leave it alone until you know exactly what it does.

### `.gitignore`

Some files should never be committed: your virtual environment, Python's `__pycache__`
folders, large generated data, and above all **secrets** such as passwords and access
keys. List their patterns in a file called `.gitignore` at the top of the repository, and
commit that file:

```text
# .gitignore
.venv/
__pycache__/
*.pyc
.env
results/
```

`*` matches any characters, so `*.pyc` matches every compiled Python file; a trailing `/`
means "a directory with this name"; and a name without a slash, like `.env`, matches a file
of that name in any folder. Ignored files no longer appear in `git status`, and `git add .`
(stage everything) skips them. Note that `.gitignore` only affects files that are not yet
tracked; if you already committed a file, `git rm --cached FILE` stops tracking it.

## Branches and merging

A **branch** is a line of development: a movable label that points at a commit and moves
forward each time you commit on it. Your first branch is called `main`. A special pointer
called **HEAD** marks the branch you are on. Branches are cheap, so use one whenever you try
something new: if the experiment fails, `main` is untouched.

```text
$ git switch -c rounding                 # create a branch and switch to it
Switched to a new branch 'rounding'
$ # ... edit report.py to round the mean ...
$ git commit -am "Round the mean to one decimal place"
[rounding e21f52c] Round the mean to one decimal place
 1 file changed, 1 insertion(+), 1 deletion(-)
$ git switch main
Switched to branch 'main'
$ # ... meanwhile, on main, change the label ...
$ git commit -am "Say average instead of mean"
[main 546af32] Say average instead of mean
 1 file changed, 1 insertion(+), 1 deletion(-)
$ git log --oneline --graph --all
* 546af32 Say average instead of mean
| * e21f52c Round the mean to one decimal place
|/
* a66de84 Compute the mean temperature
* 00d6646 Add README and first script
```

(`git commit -am` stages every *tracked* modified file and commits in one step; it does not
add untracked files.) The graph shows history has **diverged**: both branches grew from
`a66de84`. `git merge rounding`, run on `main`, combines them. If only one side had moved,
Git would simply slide the label forward, a **fast-forward** merge. Here both moved, so
Git makes a **merge commit** with two parents. And because both commits changed the *same
line*, Git cannot decide alone.

:::example Resolving a merge conflict
**Problem.** Merge `rounding` into `main` and keep *both* intentions: the word "average"
and the rounding.

**Plan.** Start the merge, read Git's report, edit the conflicted file, then stage and
commit to finish.

**Solution.**

1. Start the merge:

```text
$ git merge rounding
Auto-merging report.py
CONFLICT (content): Merge conflict in report.py
Automatic merge failed; fix conflicts and then commit the result.
$ git status
On branch main
You have unmerged paths.
  (fix conflicts and run "git commit")
  (use "git merge --abort" to abort the merge)

Unmerged paths:
  (use "git add <file>..." to mark resolution)
	both modified:   report.py
```

2. Open `report.py`. Git has written both versions into it, between **conflict markers**:

```text
temps = [31, 12, 29]
<<<<<<< HEAD
print("average:", sum(temps) / len(temps))
=======
print("mean:", round(sum(temps) / len(temps), 1))
>>>>>>> rounding
```

   The part between `<<<<<<< HEAD` and `=======` is your current branch (`main`); the part
   between `=======` and `>>>>>>> rounding` is the branch being merged.

3. Edit the file into what it *should* be, deleting all three marker lines:

```python
temps = [31, 12, 29]
print("average:", round(sum(temps) / len(temps), 1))
```

4. Mark it resolved and finish the merge:

```text
$ git add report.py
$ git commit -m "Merge branch 'rounding'"
[main eb59d51] Merge branch 'rounding'
$ git log --oneline --graph
*   eb59d51 Merge branch 'rounding'
|\
| * e21f52c Round the mean to one decimal place
* | 546af32 Say average instead of mean
|/
* a66de84 Compute the mean temperature
* 00d6646 Add README and first script
```

**Check.** Run the program: it prints `average: 24.0`, combining both changes. The graph
shows the merge commit joining the two lines. Whenever you are unsure mid-merge,
`git merge --abort` puts everything back as it was before you started.
:::

A conflict is not an error; it is Git asking a human to decide. It only happens when two
branches change the *same lines*; changes to different parts of a file, or to different
files, merge automatically.

## Inside Git: everything is a hash

How can Git be so sure nothing has changed, or that two files are identical? It names every
piece of content by a **hash**: a fixed-length fingerprint computed from the content by a
**cryptographic hash function** (classically SHA-1). The same content always gives the same
hash, and any change, even one character, gives a completely different one.

Git stores each file's contents as a **blob** object. Its name is the SHA-1 hash of the word
`blob`, a space, the size in bytes, a zero byte, and then the contents. You can compute it
yourself; these are the very hashes from the `index 11b15b1..84bb9ce` line in the diff above:

```python run
import hashlib

def blob_hash(text):
    data = text.encode("utf-8")
    header = f"blob {len(data)}\0".encode()
    return hashlib.sha1(header + data).hexdigest()

old = 'print("hello")\n'
new = 'temps = [31, 12, 29]\nprint("mean:", sum(temps) / len(temps))\n'
print(blob_hash(old))
print(blob_hash(new))
print(blob_hash(old + " "))   # one extra character: a totally different hash
```

A commit is an object too. Its text lists the hash of a **tree** (a directory listing of
blob hashes), the hash of its parent, the author and the message, and the commit's own hash
is the hash of that text. So each commit's name depends on its parent's name, which depends
on *its* parent's, all the way back: changing anything in the past would change every hash
after it. History in Git is a chain of fingerprints, which is why it is so hard to corrupt
by accident. Here is the idea as a tiny model:

```python run
import hashlib

commits = {}          # hash -> commit

def commit(snapshot, message, parent):
    text = f"{sorted(snapshot.items())}|{parent}|{message}"
    h = hashlib.sha1(text.encode()).hexdigest()[:7]
    commits[h] = {"snapshot": dict(snapshot), "message": message, "parent": parent}
    return h

c1 = commit({"report.py": 'print("hello")'}, "Add first script", None)
c2 = commit({"report.py": "print(24)"}, "Compute the mean", c1)
c3 = commit({"report.py": "print(24.0)", "README.md": "# Weather"}, "Add README", c2)

h = c3                # walk the parents, like git log
while h is not None:
    print(h, commits[h]["message"])
    h = commits[h]["parent"]
```

:::warning Common mistakes
1. **Committing without looking.** Run `git status` and `git diff --staged` before every
   commit. It takes seconds and catches stray files, debug prints and secrets.
2. **Giant "did stuff" commits.** One commit per logical change, with a message that says
   why. "Update", "fix" and "asdf" help nobody.
3. **Committing secrets.** A password committed once stays in history even after you
   delete the file. Put `.env` and key files in `.gitignore` from the start; if a secret
   does get committed and shared, treat it as leaked and change it.
4. **Committing generated files.** `.venv/`, `__pycache__/`, large outputs and editor
   settings belong in `.gitignore`.
5. **Leaving conflict markers in.** After resolving, search the file for `<<<<<<<`. A
   committed marker is a `SyntaxError` waiting to happen.
6. **Amending or resetting shared commits.** `--amend` and `reset` rewrite history; once
   others have your commits, use `git revert` instead.
7. **Panicking mid-merge.** Read `git status`; it lists what to do. `git merge --abort`
   always gets you back to safety.
:::

:::quiz Quick check
- q: "You edit `report.py` and run `git add report.py`. Where is the change now?"
  options: ["In a new commit", "In the staging area, ready for the next commit", "Only in the working tree; `add` does nothing until you commit", "On GitHub"]
  answer: B
  solution: |
    1. `git add` copies the current version of the file into the **staging area**.
    2. No commit exists until you run `git commit` (so A is wrong).
    3. The change is in the working tree *and* staged (C is wrong), and nothing has been sent anywhere (D is wrong). So **B**.
- q: "Which command makes a new commit that undoes an earlier commit, without rewriting history?"
  options: ["`git restore <file>`", "`git commit --amend`", "`git reset --hard`", "`git revert <hash>`"]
  answer: D
  solution: |
    1. `git revert` creates a new commit whose changes are the opposite of the given commit's, so history is kept: **D**.
    2. `git restore` (A) changes files, not history. `--amend` (B) replaces the last commit, rewriting it. `reset --hard` (C) moves the branch and discards work. None of those makes an undo commit.
- q: "In a diff, what does a line beginning with `+` mean?"
  options: ["The line was added", "The line was removed", "The line is unchanged", "The line has a conflict"]
  answer: A
  solution: |
    1. Diffs mark added lines with `+`, removed lines with `-`, and unchanged context lines with a space.
    2. Conflicts are shown with `<<<<<<<` markers in the file, not in diff prefixes. So **A**.
- q: "Which of these should normally go in `.gitignore`? Select all that apply."
  type: multi
  options: ["`.venv/`", "`report.py`", "`__pycache__/`", "`.env` (holding a password)", "`requirements.txt`"]
  answer: [A, C, D]
  solution: |
    1. A: the virtual environment is large and specific to one machine. Ignore it.
    2. B: your source code is exactly what Git is for. Commit it.
    3. C: compiled bytecode caches are regenerated automatically. Ignore them.
    4. D: secrets must never be committed. Ignore it.
    5. E: `requirements.txt` is the recipe others need to rebuild the environment. Commit it.
    6. So **A, C and D**.
- q: "Why does changing an old commit change the hashes of all later commits?"
  options: ["Git renumbers commits every day", "Hashes are random", "Each commit's content includes its parent's hash, so its own hash depends on it", "Because `git log` sorts by hash"]
  answer: C
  solution: |
    1. A commit's text includes the hash of its parent, and its own hash is computed from that text.
    2. Change the parent and the parent's hash changes, so the child's text changes, so the child's hash changes, and so on down the chain: **C**.
    3. Hashes are deterministic, not random (B), and are never renumbered (A) or used for sorting (D).
:::

## Exercises

:::exercise [easy] What state is each file in?
For each situation, store one of the words `"untracked"`, `"staged"`, `"modified"`
(changed but not staged) or `"clean"` (same as the last commit).

1. `f1`: you create `notes.txt` and run nothing else.
2. `f2`: you then run `git add notes.txt`.
3. `f3`: you commit, and do nothing else.
4. `f4`: you edit `notes.txt` again after that commit.
5. `f5`: you then run `git restore notes.txt`.

```python starter
f1 = ""
f2 = ""
f3 = ""
f4 = ""
f5 = ""
```

```python tests
_want = {"f1": "untracked", "f2": "staged", "f3": "clean", "f4": "modified", "f5": "clean"}
_got = {"f1": f1, "f2": f2, "f3": f3, "f4": f4, "f5": f5}
for _k in _want:
    assert _got[_k].strip().lower() == _want[_k], f"{_k}: expected {_want[_k]!r}, you wrote {_got[_k]!r}"
```

:::solution
```python
f1 = "untracked"
f2 = "staged"
f3 = "clean"
f4 = "modified"
f5 = "clean"
```
A new file is untracked until you `add` it, which stages it. Committing records the staged
version, so the file matches the last commit: clean. Editing makes it modified (not staged).
`git restore` replaces the working copy with the committed version, discarding the edit,
so it is clean again; the discarded edit is gone for good.
:::
:::

:::exercise [easy] Read the graph
Here is the history from the merge example:

```text
*   eb59d51 Merge branch 'rounding'
|\
| * e21f52c Round the mean to one decimal place
* | 546af32 Say average instead of mean
|/
* a66de84 Compute the mean temperature
* 00d6646 Add README and first script
```

1. `g1`: how many commits are shown?
2. `g2`: the short hash of the commit with two parents.
3. `g3`: the short hash of the commit where the two branches split apart.
4. `g4`: the short hash of the **root** commit (the one with no parent).

```python starter
g1 = 0
g2 = ""
g3 = ""
g4 = ""
```

```python tests
assert g1 == 5, f"g1: count the lines with a *; you wrote {g1}"
assert g2 == "eb59d51", f"g2: the merge commit joins two lines of history; you wrote {g2!r}"
assert g3 == "a66de84", f"g3: both branches grew from the same commit; you wrote {g3!r}"
assert g4 == "00d6646", f"g4: the oldest commit, at the bottom; you wrote {g4!r}"
```

:::solution
```python
g1 = 5
g2 = "eb59d51"
g3 = "a66de84"
g4 = "00d6646"
```
Each `*` is a commit, so there are five. The merge commit `eb59d51` is where the two lines
`|\` join, so it has two parents, `546af32` and `e21f52c`. The lines split (`|/`) just above
`a66de84`, which is the parent of both branch commits; this commit is called the **merge
base**. The oldest commit, at the bottom, is the root.
:::
:::

:::exercise [medium] Compute a blob hash
Write `blob_hash(text)` that returns the 40-character hexadecimal hash Git gives a file whose
contents are `text`: the SHA-1 of `blob `, the size **in bytes** of the UTF-8 encoded text,
a zero byte `\0`, and then the encoded text. Use `hashlib.sha1`.

```python starter
import hashlib

def blob_hash(text):
    # your code here
    pass
```

```python tests
_h = blob_hash("hello\n")
assert _h == "ce013625030ba8dba906f756967f9e9ca394464a", f"blob_hash of 'hello' plus a newline gave {_h}"
assert blob_hash("") == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391", "the empty file has a famous hash too"
assert blob_hash('print("hello")\n') == "11b15b1a4584b08fa423a57964bdbf018b0da0d5"
assert blob_hash("café\n") == "572eb43fe8e34fb87d01c69e01151ff696022924", "the size must count bytes, not characters: é takes 2 bytes in UTF-8"
```

:::hint
Encode first: `data = text.encode("utf-8")`. Then `len(data)` is the size in bytes.
Build the header as bytes, for example `b"blob " + str(len(data)).encode() + b"\0"`, and
hash `header + data`.
:::

:::solution
```python
import hashlib

def blob_hash(text):
    data = text.encode("utf-8")
    header = b"blob " + str(len(data)).encode() + b"\0"
    return hashlib.sha1(header + data).hexdigest()
```
Git hashes **bytes**, not characters. For plain English text the two counts agree, but
`café\n` is 5 characters and 6 bytes, because `é` is stored as two bytes in UTF-8. Using
`len(text)` would give the wrong header and a different hash. These values match
`git hash-object` exactly, so you can check them on your own machine with
`printf 'hello\n' | git hash-object --stdin`.
:::
:::

:::exercise [medium] Walk the history
Commits are stored in a dictionary from hash to a dictionary with keys `"message"` and
`"parent"` (the parent's hash, or `None` for the root). Write `log(commits, head)` that
returns the list of messages from `head` back to the root, newest first, like
`git log --oneline` on a history with no merges.

```python starter
def log(commits, head):
    # your code here
    pass
```

```python tests
_c = {
    "c3": {"message": "Add README", "parent": "c2"},
    "c1": {"message": "First script", "parent": None},
    "c2": {"message": "Compute the mean", "parent": "c1"},
}
assert log(_c, "c3") == ["Add README", "Compute the mean", "First script"], f"got {log(_c, 'c3')}"
assert log(_c, "c1") == ["First script"], "the root commit alone"
assert log(_c, "c2") == ["Compute the mean", "First script"], "start from any commit, not the newest"
assert log({}, None) == [], "an empty repository (no HEAD yet) has no history"
```

:::hint
Keep a variable `h` holding the current hash. While `h` is not `None`, append
`commits[h]["message"]` and move to `commits[h]["parent"]`. The order of the keys in the
dictionary does not matter: only the parent links do.
:::

:::solution
```python
def log(commits, head):
    messages = []
    h = head
    while h is not None:
        messages.append(commits[h]["message"])
        h = commits[h]["parent"]
    return messages
```
History in Git is a **linked list** of commits (a graph, once merges appear): each commit
knows only its parent, so `git log` starts at HEAD and follows parent links back. That is
also why a new commit is cheap: it just points at the old tip. Starting from `c2` shows
history as it was before `c3` was made.
:::
:::

:::exercise [hard] Resolve conflicts automatically
Write `resolve(text, choice)` that takes the text of a file containing one or more conflict
blocks and returns the text with every block resolved. `choice` is `"ours"` (keep the part
between `<<<<<<<` and `=======`), `"theirs"` (keep the part between `=======` and
`>>>>>>>`) or `"both"` (ours, then theirs). Lines outside conflict blocks are always kept.
Marker lines start with exactly seven `<`, `=` or `>` characters.

```python starter
def resolve(text, choice):
    # your code here
    pass
```

```python tests
_t = """temps = [31, 12, 29]
<<<<<<< HEAD
print("average:", sum(temps) / len(temps))
=======
print("mean:", round(sum(temps) / len(temps), 1))
>>>>>>> rounding
print("done")
"""
assert resolve(_t, "ours") == 'temps = [31, 12, 29]\nprint("average:", sum(temps) / len(temps))\nprint("done")\n'
assert resolve(_t, "theirs") == 'temps = [31, 12, 29]\nprint("mean:", round(sum(temps) / len(temps), 1))\nprint("done")\n'
assert resolve(_t, "both") == 'temps = [31, 12, 29]\nprint("average:", sum(temps) / len(temps))\nprint("mean:", round(sum(temps) / len(temps), 1))\nprint("done")\n'
_two = "a\n<<<<<<< HEAD\nb\n=======\nc\n>>>>>>> x\nd\n<<<<<<< HEAD\ne\n=======\nf\ng\n>>>>>>> x\n"
assert resolve(_two, "theirs") == "a\nc\nd\nf\ng\n", "handle several blocks, and blocks with several lines"
assert resolve("no conflicts\n", "ours") == "no conflicts\n"
```

:::hint
Go line by line (`text.splitlines(keepends=True)`) and remember which part you are in: a
variable `state` that is `"outside"`, `"ours"` or `"theirs"`. The marker lines switch the
state and are never output. A normal line is output if `state` is `"outside"`, or if the
state is one that `choice` keeps.
:::

:::solution
```python
def resolve(text, choice):
    keep = {"ours": {"ours"}, "theirs": {"theirs"}, "both": {"ours", "theirs"}}[choice]
    out = []
    state = "outside"
    for line in text.splitlines(keepends=True):
        if line.startswith("<<<<<<<"):
            state = "ours"
        elif line.startswith("=======") and state == "ours":
            state = "theirs"
        elif line.startswith(">>>>>>>") and state == "theirs":
            state = "outside"
        elif state == "outside" or state in keep:
            out.append(line)
    return "".join(out)
```
This is a small **state machine**: the marker lines move between three states, and the
state decides whether each ordinary line is kept. Checking the current state before
accepting `=======` or `>>>>>>>` means a line of equals signs outside a conflict is kept as
ordinary text. In real life you should *read* each conflict rather than resolve them all one
way, but tools such as `git checkout --ours FILE` do exactly this for whole files.
:::
:::

:::exercise [hard] A `.gitignore` matcher
Write `is_ignored(path, patterns)`. `path` is a file path such as `"src/__pycache__/a.pyc"`
and `patterns` is a list of `.gitignore` lines. Implement these rules:

* blank lines and lines starting with `#` are ignored;
* a pattern ending in `/` (like `.venv/`) matches if any **directory** in the path (any
  part except the last) matches the name before the `/`;
* any other pattern matches if **any part** of the path matches it, using
  `fnmatch.fnmatchcase` (so `*.pyc` matches `a.pyc`);
* a pattern starting with `!` **re-includes** paths that match the rest of it;
* when several patterns match, the **last** one wins.

```python starter
from fnmatch import fnmatchcase

def is_ignored(path, patterns):
    # your code here
    pass
```

```python tests
_p = ["# Python", "*.pyc", "__pycache__/", "", ".venv/", ".env", "results/", "!results/summary.txt"]
assert is_ignored("a.pyc", _p) is True
assert is_ignored("src/b.pyc", _p) is True, "a pattern without / matches in any folder"
assert is_ignored("src/__pycache__/mod.cpython-313.pyc", _p) is True
assert is_ignored(".venv/bin/python", _p) is True
assert is_ignored(".env", _p) is True
assert is_ignored("report.py", _p) is False
assert is_ignored("notes/.env.example", _p) is False, "'.env' must match a whole part, not a prefix"
assert is_ignored("venv_notes.txt", _p) is False
assert is_ignored("results/plot.png", _p) is True
assert is_ignored("results/summary.txt", _p) is False, "a later !pattern re-includes"
assert is_ignored("data/results", _p) is False, "'results/' matches directories only, and here results is a file"
```

:::hint
Split the path with `path.split("/")`. Keep `ignored = False`, then go through the patterns
in order; when one matches, set `ignored` to `True`, or to `False` if it started with `!`.
For a `!` pattern, test whether the path matches the rest: here `!results/summary.txt`
contains a slash, so compare it with the whole path using `fnmatchcase(path, rest)`.
:::

:::solution
```python
from fnmatch import fnmatchcase

def _matches(path, parts, pattern):
    if pattern.endswith("/"):
        name = pattern[:-1]
        return any(fnmatchcase(p, name) for p in parts[:-1])
    if "/" in pattern:
        return fnmatchcase(path, pattern)
    return any(fnmatchcase(p, pattern) for p in parts)

def is_ignored(path, patterns):
    parts = path.split("/")
    ignored = False
    for line in patterns:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        negate = line.startswith("!")
        pattern = line[1:] if negate else line
        if _matches(path, parts, pattern):
            ignored = not negate
    return ignored
```
"Last match wins" is why `!results/summary.txt` must come *after* `results/`: the later
line overrides the earlier one. Directory patterns only look at `parts[:-1]`, the folders,
so a *file* called `results` is not caught. Real Git has more rules (a leading `/` anchors a
pattern to the top folder, `**` matches any depth, and a file inside an ignored directory
cannot be re-included), but this covers the patterns you will write most often.
:::
:::

:::summary
- **Version control** records the history of a project. **Git** keeps it in a **repository**, as a chain of **commits**: snapshots with an author, a message and a link to their **parent**.
- Changes move from the **working tree** to the **staging area** with `git add`, and into the repository with `git commit`. Check with `git status` and `git diff` (`--staged`) before every commit; read history with `git log --oneline`.
- Write small commits with an imperative summary line, plus a body explaining why. Keep machine-specific files and secrets out with `.gitignore`.
- Undo with `git restore` (files), `git restore --staged` (unstage) and `git revert` (a new commit that undoes an old one, safe once shared).
- A **branch** is a movable label; `git switch -c` makes one and `git merge` joins them, by fast-forward or with a merge commit. A **conflict** marks lines both sides changed; edit the file, `git add` it and commit.
- Git names every blob and commit by a **hash** of its contents; because each commit includes its parent's hash, history is tamper-evident.
:::
