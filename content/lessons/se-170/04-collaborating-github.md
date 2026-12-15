---
title: "Collaborating with GitHub"
minutes: 70
objectives:
  - "Explain what a remote is and how Git and GitHub differ"
  - "Publish a repository with `git push`, and keep in step with others using `clone`, `fetch` and `pull`"
  - "Diagnose and fix a rejected push"
  - "Give a project a useful README and licence"
  - "Contribute through branches, pull requests and code review"
---

Your laptop is stolen on the bus. Three months of work on your project: gone? And next week
a classmate wants to help; are you going to email zip files back and forth and copy each
other's changes by hand? Git keeps your history safe *on one computer*. To protect it and to
work with other people, you need a copy somewhere else that everyone can reach. That is what
**GitHub** provides, and the way people use it, through branches, pull requests and review,
is how almost all modern software, from tiny student projects to Python itself, gets built.

:::note Git is not GitHub
**Git** is the version-control program on your computer. **GitHub** is a website, owned by
Microsoft, that hosts Git repositories and adds tools for working together: a web view of
the code, issues, pull requests, review and automation. Similar services include
**GitLab**, **Bitbucket** and **Codeberg**; everything in this lesson works the same way on
them, because the Git commands underneath are identical. Creating an account on GitHub is
free.
:::

## Remotes

A **remote** is another copy of the same repository, somewhere else, that your repository
knows by a short name. The usual name for the main one is **`origin`**. Your repository
and the remote each have the full history; Git copies commits between them only when you
ask:

```text
     your computer                                   GitHub
 ┌───────────────────────┐   git push   ──►   ┌──────────────────┐
 │ repository  (main)    │                    │ origin   (main)  │
 │ origin/main (a note of│   ◄── git fetch    │                  │
 │  where origin was)    │   ◄── git pull     │                  │
 └───────────────────────┘   ◄── git clone    └──────────────────┘
```

| Command | What it does |
|---|---|
| `git clone ADDRESS` | copy a whole remote repository to a new folder, with `origin` set up |
| `git remote -v` | list your remotes and their addresses |
| `git push` | send your new commits to the remote |
| `git fetch` | download new commits from the remote, without changing your files |
| `git pull` | `fetch`, then **merge** the remote's commits into your branch |

After a fetch, Git keeps a **remote-tracking branch** called `origin/main`: a read-only
note of where `main` was on the remote when you last talked to it. `git status` compares
your `main` with `origin/main` and tells you if you are **ahead** (you have commits the
remote lacks) or **behind** (the remote has commits you lack).

## Putting a project on GitHub

**1. Prove who you are.** GitHub must know that a push really comes from you. Your account
password is *not* accepted by Git. Use one of these instead:

* **SSH keys.** `ssh-keygen -t ed25519` creates a pair of files: a **private key**, which
  never leaves your computer, and a **public key** (ending in `.pub`), which you paste into
  your GitHub account's settings under "SSH and GPG keys". Then use the repository's SSH
  address, the one beginning with `git@`.
* **The GitHub CLI.** Install the `gh` program and run `gh auth login`; it signs you in
  through your browser and sets Git up to use HTTPS addresses (the ones beginning with
  `https`) without passwords.

**2. Create an empty repository on GitHub**, with the **New repository** button. Give it the
same name as your folder. If you are going to push an existing project, do *not* tick "Add
a README", so the new repository starts empty. GitHub then shows the repository's
address: copy it.

**3. Connect and push.** In your project folder:

```text
$ git remote add origin ADDRESS-YOU-COPIED
$ git push -u origin main
Enumerating objects: 21, done.
Counting objects: 100% (21/21), done.
Delta compression using up to 8 threads
Compressing objects: 100% (14/14), done.
Writing objects: 100% (21/21), 2.05 KiB | 2.05 MiB/s, done.
Total 21 (delta 4), reused 0 (delta 0), pack-reused 0
To ADDRESS-YOU-COPIED
 * [new branch]      main -> main
branch 'main' set up to track 'origin/main'.
```

`git remote add origin ADDRESS` gives the remote its name. In `git push -u origin main`,
`origin` is where to push and `main` is which branch; `-u` (short for `--set-upstream`)
remembers that pairing, so from now on a plain `git push` or `git pull` on `main` knows
where to go. Refresh the page on GitHub and your files and full history are there.

Working the other way round, starting from a project that is already on GitHub (yours or
someone else's), you **clone** it:

```text
$ git clone ADDRESS
Cloning into 'weather'...
remote: Enumerating objects: 21, done.
remote: Counting objects: 100% (21/21), done.
remote: Compressing objects: 100% (12/12), done.
remote: Total 21 (delta 4), reused 21 (delta 4), pack-reused 0
Receiving objects: 100% (21/21), done.
Resolving deltas: 100% (4/4), done.
$ cd weather
$ git log --oneline -3
3892912 Merge branch 'main' of ...
bbd5a4f Document the data format
22fd633 Print done at the end
```

## Staying in step: `fetch`, `pull` and the rejected push

When several people (or one person on two computers) push to the same branch, your copy
falls behind. Git will never silently throw away someone's commits, so it refuses a push
that would.

:::example A rejected push
**Problem.** Ada committed on her laptop, while Bob pushed a commit of his own to `main` on
GitHub. Now Ada's push fails. Get her work onto GitHub without losing Bob's.

**Plan.** Read the error, find out how the histories differ, combine them with a pull, then
push again.

**Solution.**

1. Ada pushes and is refused:

```text
$ git push
To ADDRESS
 ! [rejected]        main -> main (fetch first)
error: failed to push some refs to 'ADDRESS'
hint: Updates were rejected because the remote contains work that you do not
hint: have locally. This is usually caused by another repository pushing to
hint: the same ref. If you want to integrate the remote changes, use
hint: 'git pull' before pushing again.
```

2. She fetches, to see the situation without changing anything yet:

```text
$ git fetch
From ADDRESS
   9ef6d5e..bbd5a4f  main       -> origin/main
$ git status
On branch main
Your branch and 'origin/main' have diverged,
and have 1 and 1 different commits each, respectively.
```

   **Diverged**: she is one commit ahead (hers) and one behind (Bob's).

3. She pulls, which merges Bob's commit into her branch. They edited different files, so
   there is no conflict; if there were, she would resolve it exactly as in lesson 3:

```text
$ git pull
Merge made by the 'ort' strategy.
 README.md | 1 +
 1 file changed, 1 insertion(+)
$ git log --oneline --graph -4
*   3892912 Merge branch 'main' of ...
|\
| * bbd5a4f Document the data format
* | 22fd633 Print done at the end
|/
* 9ef6d5e Revert "Add extra"
```

4. Now her `main` contains everything on GitHub, so the push is allowed:

```text
$ git push
To ADDRESS
   bbd5a4f..3892912  main -> main
```

**Check.** The push line `bbd5a4f..3892912` shows the remote's `main` moving forward from
Bob's commit to the merge, so nothing of Bob's was lost. The habit that avoids most of this:
**pull before you start work, and push when you finish.**
:::

A push is accepted only if it is a **fast-forward** for the remote: the commit the remote's
branch points at must be an **ancestor** (a parent, grandparent, ...) of what you push, so
that the remote's label can slide forward without dropping anything. You can model that
check in a few lines:

```python run
# Each commit maps to the list of its parents.
parents = {
    "9ef6d5e": [],
    "bbd5a4f": ["9ef6d5e"],              # Bob's commit, on GitHub
    "22fd633": ["9ef6d5e"],              # Ada's commit, on her laptop
    "3892912": ["22fd633", "bbd5a4f"],   # Ada's merge after git pull
}

def ancestors(commit):
    seen, todo = set(), [commit]
    while todo:
        c = todo.pop()
        if c not in seen:
            seen.add(c)
            todo.extend(parents[c])
    return seen

remote_tip = "bbd5a4f"
for local_tip in ["22fd633", "3892912"]:
    ok = remote_tip in ancestors(local_tip)
    print(f"push {local_tip} over {remote_tip}: {'accepted' if ok else 'rejected'}")
```

:::warning Never force-push a shared branch
Git offers `git push --force`, which overwrites the remote branch even when that drops
commits. On a branch other people use, that deletes their work from GitHub. Fix a rejected
push by pulling, never by forcing. (Forcing your *own* feature branch is sometimes fine; you
will learn when in later modules.)
:::

## The front door: README and licence

When someone opens your repository, GitHub shows the file **`README.md`** under the list
of files. It is written in **Markdown**, the same plain-text format as these lessons:
`#` for headings, `-` for bullet points, backticks for code. A good README answers, in this
order: what is this, how do I install it, how do I use it, and how do I run the tests.

````text
# Weather summary

Summarise temperature readings from CSV files: count readings per city and
report the mean, coldest and hottest temperature.

## Installation

```
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Usage

```
python report.py data/temps.csv
```

## Running the tests

```
python -m pytest
```

## Licence

MIT. See `LICENSE`.
````

A **licence** is the legal permission for others to use, change and share your code.
Without one, the default is that nobody else may legally reuse it, even if it is public.
For personal projects, the short **MIT licence** (do anything, keep the copyright notice)
is a common choice; GitHub's "Add file" menu offers ready-made licence files.

## Pull requests and code review

On a team, nobody pushes straight to `main`. Instead, each change travels through a
**pull request** (a **PR**; GitLab calls it a *merge request*): a proposal, shown on
GitHub, to merge one branch into another. The PR page shows the diff, lets teammates
**review** it by commenting on individual lines, runs automatic **checks** (such as the
test suite) and, once approved, merges it with a button.

:::example From idea to merged pull request
**Problem.** Issue #12 on your team's repository says the report crashes on an empty file.
Fix it through a pull request.

**Plan.** Branch from an up-to-date `main`, commit the fix, push the branch, open a PR,
respond to review, merge, tidy up.

**Solution.**

1. Start from the latest `main` and create a branch named after the work:

```text
$ git switch main
$ git pull
$ git switch -c fix-empty-file
```

2. Make the fix and commit it. The words "Fixes #12" in the message tell GitHub to close
   issue 12 automatically when the PR is merged:

```text
$ git commit -am "Report 'no readings' for an empty file

Fixes #12. Previously the mean divided by zero."
```

3. Push the branch (the first time, with `-u`):

```text
$ git push -u origin fix-empty-file
```

   Git's reply includes a line suggesting that you create a pull request for the branch.

4. On GitHub, open the pull request from `fix-empty-file` into `main`. Give it a clear title
   and a description: what changed, why, and how you tested it. (With the GitHub CLI:
   `gh pr create --fill`.)

5. A teammate reviews and comments: "Please add a test for this." You add the test on the
   **same branch**, commit and `git push`; the PR updates itself with the new commit.

6. The reviewer approves, the checks are green, and the PR is merged. Back home:

```text
$ git switch main
$ git pull
$ git branch -d fix-empty-file
Deleted branch fix-empty-file (was 4c1e2b7).
```

**Check.** `git log --oneline` on `main` shows your fix, and issue #12 is closed on GitHub.
The fix was seen by a second pair of eyes before reaching `main`, and the discussion is
saved with the PR for anyone who wonders later why the code looks the way it does.
:::

To contribute to a project where you cannot push, such as an open-source library, you
first **fork** it: GitHub makes a copy of the repository under your account. You clone
your fork, push branches to it, and open the pull request from your fork into the original
project. Projects usually explain their rules in a file called `CONTRIBUTING.md`.

Good review, from both sides:

* **As an author**: keep PRs small and focused on one change; explain *why*; review your
  own diff before asking anyone else to; respond to every comment.
* **As a reviewer**: be kind and specific ("this divides by zero when `values` is empty;
  could we return `None`?"), separate must-fix problems from matters of taste, and ask
  questions when you do not understand: that is part of the point.

:::aside Going deeper: automatic checks
GitHub can run your tests on its own computers every time someone pushes or opens a pull
request, using **GitHub Actions**. You describe the job in a YAML file in the folder
`.github/workflows/`: which Python to install, then the commands to run, such as
`python -m pytest`. A green tick or a red cross then appears beside every commit and PR.
This practice, testing every change automatically as it arrives, is called **continuous
integration** (CI). The project for this module invites you to set it up, and lesson 6
writes the tests it runs. You will also hear of `git pull --rebase`, which, instead of a
merge commit, replays your local commits on top of the remote's, giving a straight-line
history.
:::

:::warning Common mistakes
1. **Starting work without pulling.** Then your branch is out of date and conflicts pile up.
   Begin every session with `git pull`.
2. **Ticking "Add a README" when creating a repository for an existing project.** The remote
   then has a commit you don't, and your first push is rejected. Fix it with `git pull`
   (you may need `--allow-unrelated-histories`), or create the repository empty.
3. **Typing your account password at Git's prompt.** It is refused. Use an SSH key or
   `gh auth login`.
4. **Pushing secrets.** Once a key or password is on GitHub, assume it has been copied:
   automated scanners search public repositories within minutes. Change (rotate) the secret;
   deleting the file is not enough, because it is still in history.
5. **One huge pull request.** A 2,000-line PR gets a skim, not a review. Split work into
   small PRs that each do one thing.
6. **Committing to `main` by accident.** Check `git status` (it names your branch) before
   committing; if you did commit to `main`, `git switch -c new-branch` carries the commit to
   a new branch, and a teammate can help you tidy `main`.
7. **Force-pushing to fix a rejection.** It deletes other people's commits. Pull instead.
:::

:::quiz Quick check
- q: "What does `git pull` do?"
  options: ["Sends your commits to the remote", "Downloads new commits without changing your branch", "Fetches new commits from the remote and merges them into your current branch", "Copies a whole repository into a new folder"]
  answer: C
  solution: |
    1. `git pull` is `git fetch` followed by a merge of the fetched branch into yours: **C**.
    2. A is `git push`, B is `git fetch` alone, and D is `git clone`.
- q: "Your push is rejected with `(fetch first)`. What is the right fix?"
  options: ["Run `git push --force`", "Run `git pull`, resolve any conflicts, then push again", "Delete your repository and clone it again", "Commit again with a different message"]
  answer: B
  solution: |
    1. The remote has commits you don't have, so your push would drop them; Git refuses.
    2. Pulling merges their commits into your branch; then your push is a fast-forward and is accepted: **B**.
    3. A would delete their commits from the remote. C throws away your unpushed work. D changes nothing about the missing commits.
- q: "In `git push -u origin feature`, what is `origin`?"
  options: ["The short name of the remote repository", "The name of the branch", "Your GitHub user name", "The first commit"]
  answer: A
  solution: |
    1. The arguments of `git push` are the **remote** and then the **branch**.
    2. `origin` is the conventional name of the remote you cloned from or added: **A**. `feature` is the branch (B).
- q: "Which of these are good practices for pull requests? Select all that apply."
  type: multi
  options: ["Push directly to `main` to save the reviewer time", "Keep each pull request focused on one change", "Explain why the change is needed in the description", "Add commits to the same branch to respond to review comments"]
  answer: [B, C, D]
  solution: |
    1. A: skipping review defeats the purpose of the workflow. Bad.
    2. B: small, focused pull requests get careful reviews. Good.
    3. C: the diff shows what changed; the description must explain why. Good.
    4. D: new commits pushed to the pull request's branch appear in it automatically. Good.
    5. So **B, C and D**.
:::

## Exercises

:::exercise [easy] Which command?
Store the Git command (just the word after `git`) for each job.

1. `k1`: copy a repository from GitHub to your computer for the first time.
2. `k2`: send your new commits to GitHub.
3. `k3`: download new commits from GitHub **without** changing your files or branch.
4. `k4`: download new commits and merge them into your branch.
5. `k5`: list the remotes your repository knows about (with `-v`).

```python starter
k1 = ""
k2 = ""
k3 = ""
k4 = ""
k5 = ""
```

```python tests
_want = {"k1": "clone", "k2": "push", "k3": "fetch", "k4": "pull", "k5": "remote"}
_got = {"k1": k1, "k2": k2, "k3": k3, "k4": k4, "k5": k5}
for _k, _w in _want.items():
    _g = _got[_k].strip().lower().removeprefix("git ").split(" ")[0]
    assert _g == _w, f"{_k}: the command is 'git {_w}', you wrote {_got[_k]!r}"
```

:::solution
```python
k1 = "clone"
k2 = "push"
k3 = "fetch"
k4 = "pull"
k5 = "remote"
```
`clone` makes the first copy, `push` sends, `fetch` only downloads (updating `origin/main`
but not your branch), `pull` is fetch plus merge, and `git remote -v` lists remotes with
their addresses. The fetch/pull difference matters: `fetch` is always safe, so it is a
good way to look before you merge.
:::
:::

:::exercise [easy] Read `git status`
Ada runs `git fetch` and then `git status`, which says:

```text
On branch main
Your branch and 'origin/main' have diverged,
and have 2 and 3 different commits each, respectively.
```

1. `d1`: how many commits does Ada have that GitHub's `main` does not?
2. `d2`: how many commits does GitHub's `main` have that Ada does not?
3. `d3`: if she runs `git push` now, will it be `"accepted"` or `"rejected"`?
4. `d4`: which command should she run first: `"pull"`, `"push --force"` or `"clone"`?

```python starter
d1 = 0
d2 = 0
d3 = ""
d4 = ""
```

```python tests
assert d1 == 2, f"d1: 'have 2 and 3 different commits': the first number is yours; you wrote {d1}"
assert d2 == 3, f"d2: the second number belongs to origin/main; you wrote {d2}"
assert d3.strip().lower() == "rejected", "d3: the remote has commits she lacks, so a push would not be a fast-forward"
assert d4.strip().lower() == "pull", "d4: pull merges the remote's commits in; force would delete them"
```

:::solution
```python
d1 = 2
d2 = 3
d3 = "rejected"
d4 = "pull"
```
"Diverged, 2 and 3 different commits" means she is 2 ahead and 3 behind. A push is only
accepted when the remote is not ahead of her at all, so it would be rejected. `git pull`
merges the 3 remote commits into her branch, adding one merge commit. After that she has 3 commits GitHub lacks (her 2 plus the merge) and is missing none, so she is 3 ahead and 0 behind, and the push goes through.
:::
:::

:::exercise [medium] Ancestors
Commits are given as a dictionary from each commit to the **list** of its parents (an
empty list for the root, two parents for a merge). Write `ancestors(parents, commit)` that
returns the **set** of all commits reachable from `commit` by following parent links,
including `commit` itself.

```python starter
def ancestors(parents, commit):
    # your code here
    pass
```

```python tests
_g = {"A": [], "B": ["A"], "C": ["B"], "D": ["B"], "M": ["C", "D"], "E": ["M"]}
assert ancestors(_g, "A") == {"A"}
assert ancestors(_g, "C") == {"A", "B", "C"}
assert ancestors(_g, "M") == {"A", "B", "C", "D", "M"}, "a merge commit has two parents: follow both"
assert ancestors(_g, "E") == {"A", "B", "C", "D", "M", "E"}
```

:::hint
Keep a set `seen` and a list `todo` of commits still to visit, starting with `[commit]`.
Repeatedly take one out of `todo`; if it is not in `seen`, add it and put all its parents
into `todo`. Stop when `todo` is empty.
:::

:::solution
```python
def ancestors(parents, commit):
    seen = set()
    todo = [commit]
    while todo:
        c = todo.pop()
        if c not in seen:
            seen.add(c)
            todo.extend(parents[c])
    return seen
```
This is a **graph search**: commits are nodes and parent links are edges. The `seen` set
stops us visiting `B` twice when both `C` and `D` lead to it; in a big repository with
many merges, that makes the difference between instant and hopeless. You will study this
pattern properly in the Algorithms track.
:::
:::

:::exercise [medium] Is anything missing from the README?
Write `missing_sections(readme, required)` that returns the list of names in `required`
that do **not** appear as a Markdown heading in `readme`. A heading is a line starting with
one or more `#` and a space; compare names ignoring case and surrounding spaces. Keep the
order of `required`.

```python starter
def missing_sections(readme, required):
    # your code here
    pass
```

```python tests
_readme = """# Weather summary

Summarise temperature readings.

## installation
Run pip.

### Usage ###
python report.py

Running the tests is easy.
"""
_req = ["Installation", "Usage", "Running the tests", "Licence"]
assert missing_sections(_readme, _req) == ["Running the tests", "Licence"], f"got {missing_sections(_readme, _req)}"
assert missing_sections(_readme, []) == []
assert missing_sections("", ["Usage"]) == ["Usage"]
assert missing_sections("#Usage\n", ["Usage"]) == ["Usage"], "'#Usage' without a space is not a Markdown heading"
```

:::hint
First collect the heading names: for each line that `startswith("#")`, strip the leading
`#` characters with `line.lstrip("#")`; it is a heading only if what remains starts with a
space. Strip trailing `#` and spaces too, and lower-case it. Then keep the required names
whose lower-case form is not in that set.
:::

:::solution
```python
def missing_sections(readme, required):
    headings = set()
    for line in readme.splitlines():
        if line.startswith("#"):
            rest = line.lstrip("#")
            if rest.startswith(" "):
                headings.add(rest.strip().rstrip("#").strip().lower())
    return [name for name in required if name.strip().lower() not in headings]
```
Only real heading lines count: "Running the tests is easy." mentions the words but is a
paragraph, so that section is still missing. Markdown allows optional closing `#`s, as in
`### Usage ###`, which is why we strip them. A check like this could run automatically in
CI, so that no project in an organisation ships without install and usage notes.
:::
:::

:::exercise [hard] Ahead and behind
Write `ahead_behind(parents, local, remote)` that returns a tuple `(ahead, behind)`:
`ahead` is the number of commits reachable from `local` but not from `remote`, and `behind`
the number reachable from `remote` but not from `local`. This is exactly what `git status`
reports. Then write `push_allowed(parents, local, remote)`, which is `True` when a push of
`local` would be a fast-forward of `remote`. (`ancestors` is given.)

```python starter
def ancestors(parents, commit):
    seen, todo = set(), [commit]
    while todo:
        c = todo.pop()
        if c not in seen:
            seen.add(c)
            todo.extend(parents[c])
    return seen

def ahead_behind(parents, local, remote):
    pass

def push_allowed(parents, local, remote):
    pass
```

```python tests
_g = {"A": [], "B": ["A"], "C": ["B"], "L1": ["C"], "L2": ["L1"], "R1": ["C"], "R2": ["R1"], "R3": ["R2"], "M": ["L2", "R3"]}
assert ahead_behind(_g, "C", "C") == (0, 0), "same commit: in step"
assert ahead_behind(_g, "L2", "C") == (2, 0), "two new local commits"
assert ahead_behind(_g, "C", "R3") == (0, 3), "three commits behind"
assert ahead_behind(_g, "L2", "R3") == (2, 3), "diverged, like the git status in the earlier exercise"
assert ahead_behind(_g, "M", "R3") == (3, 0), "after pulling: the 2 local commits plus the merge commit"
assert push_allowed(_g, "L2", "C") is True
assert push_allowed(_g, "L2", "R3") is False, "diverged: the push would drop R1 to R3"
assert push_allowed(_g, "M", "R3") is True, "after the merge, R3 is an ancestor of M"
assert push_allowed(_g, "C", "C") is True, "nothing new: trivially a fast-forward"
```

:::hint
Compute the two ancestor sets once. "Reachable from `local` but not from `remote`" is a
**set difference**: `a - b`. A push is a fast-forward exactly when nothing on the remote
is missing locally, that is, when `behind` is 0 (equivalently, `remote` is an ancestor of
`local`).
:::

:::solution
```python
def ancestors(parents, commit):
    seen, todo = set(), [commit]
    while todo:
        c = todo.pop()
        if c not in seen:
            seen.add(c)
            todo.extend(parents[c])
    return seen

def ahead_behind(parents, local, remote):
    mine = ancestors(parents, local)
    theirs = ancestors(parents, remote)
    return len(mine - theirs), len(theirs - mine)

def push_allowed(parents, local, remote):
    return remote in ancestors(parents, local)
```
The two set differences are the commits unique to each side. Everything from the common
history down (`C`, `B`, `A`) is in both sets and cancels out. After the merge `M`, the
remote's three commits are all ancestors of `M`, so `behind` is 0 and the push is a
fast-forward; `ahead` is 3 because the merge commit itself is also new. Git computes the
same numbers with a cleverer search that stops at the common history instead of walking
all the way to the root.
:::
:::

:::exercise [hard] Catch secrets before you push
Write `find_secrets(files)`. `files` is a dictionary from file name to file contents.
Return a sorted list of `(file_name, line_number)` pairs (lines numbered from 1) for every
line that looks like a secret:

* a line containing `password`, `secret` or `api_key` (any capitalisation), then optional
  spaces, then `=` or `:`, then optional spaces and a value that is **not empty**;
* a line containing an access-key-like token: `AKIA` followed by exactly 16 capital letters
  or digits;
* a line containing `-----BEGIN` and `PRIVATE KEY-----`.

Also, any file whose name is `.env` or ends in `/.env` is reported once, as line `0`, whatever
its contents. Use the `re` module.

```python starter
import re

def find_secrets(files):
    # your code here
    pass
```

```python tests
_files = {
    "report.py": "import os\npassword = os.environ['DB_PASSWORD']\nprint('hi')\n",
    "config.yaml": "name: weather\nApi_Key: 12345abcde\nsecret:\n",
    "deploy/keys.txt": "id AKIAIOSFODNN7EXAMPLE end\n-----BEGIN OPENSSH PRIVATE KEY-----\n",
    "settings/.env": "",
    "notes.md": "Remember: never commit a password.\nThe key AKIA123 is too short.\n",
}
_got = find_secrets(_files)
assert ("config.yaml", 2) in _got, "Api_Key: 12345abcde is a secret (any capitalisation)"
assert ("config.yaml", 3) not in _got, "'secret:' with an empty value is not a secret"
assert ("deploy/keys.txt", 1) in _got, "AKIA plus 16 capitals or digits looks like an access key"
assert ("deploy/keys.txt", 2) in _got, "a private key header"
assert ("settings/.env", 0) in _got, ".env files are reported as line 0"
assert ("report.py", 2) in _got, "password = ... has a value (even if it reads it safely; a human should look)"
assert ("notes.md", 1) not in _got, "a sentence mentioning 'password' without = or : is fine"
assert ("notes.md", 2) not in _got, "AKIA123 is too short to be a key"
assert _got == sorted(_got), "return the pairs sorted"
assert len(_got) == 5, f"expected 5 findings, got {_got}"
```

:::hint
Compile three patterns with `re.compile`. For the first, something like
`r"(password|secret|api_key)\s*[=:]\s*\S"` with the flag `re.IGNORECASE`; the final `\S`
requires at least one non-space character of value. For the second, `r"AKIA[0-9A-Z]{16}"`,
and add `\b` at both ends so longer runs don't count. Loop over
`enumerate(text.splitlines(), start=1)`.
:::

:::solution
```python
import re

ASSIGN = re.compile(r"(password|secret|api_key)\s*[=:]\s*\S", re.IGNORECASE)
ACCESS_KEY = re.compile(r"\bAKIA[0-9A-Z]{16}\b")

def find_secrets(files):
    found = []
    for name, text in files.items():
        if name == ".env" or name.endswith("/.env"):
            found.append((name, 0))
        for number, line in enumerate(text.splitlines(), start=1):
            if (ASSIGN.search(line) or ACCESS_KEY.search(line)
                    or ("-----BEGIN" in line and "PRIVATE KEY-----" in line)):
                found.append((name, number))
    return sorted(found)
```
Each rule is a **regular expression**: `\s*` allows spaces, `[=:]` accepts either sign, and
the trailing `\S` demands a real value, so an empty `secret:` is not flagged. `{16}` means
exactly sixteen, and `\b` (a word boundary) stops a longer run of characters from matching.
Tools such as GitHub's secret scanning and the open-source `gitleaks` use the same idea with
hundreds of patterns; running one before every push (for example as a Git **pre-commit
hook**) catches leaks before they leave your computer. Note the false alarm in `report.py`:
the line reads the password safely from the environment, but a scanner cannot know that,
which is why scanners report rather than block.
:::
:::

:::summary
- **Git** runs on your computer; **GitHub** (like GitLab or Codeberg) hosts repositories and adds collaboration tools. A **remote** such as `origin` is another copy of your repository.
- Publish with `git remote add origin ADDRESS` and `git push -u origin main`; authenticate with an SSH key or `gh auth login`, never your password. Get a project with `git clone`.
- `git fetch` downloads; `git pull` downloads and merges; `git status` says how far you are **ahead** or **behind**. A push is accepted only as a **fast-forward**, so a rejected push is fixed by pulling first, never by forcing.
- Every repository needs a **README.md** (what, install, use, test) and a **licence**.
- Teams work on **branches** and merge through **pull requests**, where code is **reviewed** and checked automatically before reaching `main`. **Fork** projects you cannot push to.
:::
