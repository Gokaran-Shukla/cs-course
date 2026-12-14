---
title: "Files, folders and the command line"
minutes: 55
objectives:
  - "Explain what a file is: a name, some bytes and some information about them"
  - "Read and write absolute and relative paths, including `.`, `..` and `~`"
  - "Use the basic command-line commands to look around, make, copy, move and delete files"
  - "Explain why file extensions are only labels, and how programs really recognise file types"
  - "Predict the effect of a sequence of commands before running it"
---

Somewhere on your computer is a file you saved last month, perhaps called
`report_final_FINAL_v2.docx`. Where is it, *exactly*? What is it, physically? And how do
professional programmers, who rarely touch a mouse, find, copy and organise thousands of files
in seconds? This lesson takes you from what a file really is, through how folders form a tree
with an "address" for every file, to the **command line**: typing short commands to the
operating system. It's the most useful practical skill in this module, and you'll use it in
every module after this one.

## What is a file?

From the operating system lesson you know that storage is just an enormous row of bytes. A
**file** is the OS's way of making that usable: a **named sequence of bytes**, plus some
information *about* those bytes.

:::definition File
A **file** is a named sequence of bytes kept in storage, together with **metadata**: data about
the data, such as its size, when it was created and last changed, and who may read or change it.
:::

The **file system** (part of the OS) keeps track of which blocks of the disk belong to which
file, the way a library catalogue records which shelf each book is on. When you open
`holiday.jpg`, the file system finds its blocks and hands the bytes to the program.

### Extensions are labels, not magic

A file's name often ends with a dot and a few letters: `.txt`, `.jpg`, `.mp3`, `.pdf`. This
**extension** is just part of the name, a hint to the OS about which program should open it.
Renaming `cat.jpg` to `cat.txt` doesn't change a single byte inside: it's still a photo, and a
text editor will show nonsense.

How do programs know what a file really is, then? Most file formats begin with a few fixed
bytes called a **magic number** (or **signature**). Every PNG image starts with the same 8
bytes; every ZIP file starts with the letters `PK` (after Phil Katz, who invented the format);
every PDF starts with `%PDF`. The program below makes a real PNG, ZIP and PDF in memory and
prints the first few bytes of each. Press **Run**:

```python run
import io, zipfile
import matplotlib.pyplot as plt

png = io.BytesIO()
plt.figure(figsize=(1, 1)); plt.savefig(png, format="png")
pdf = io.BytesIO()
plt.savefig(pdf, format="pdf"); plt.close("all")
zipped = io.BytesIO()
with zipfile.ZipFile(zipped, "w") as z:
    z.writestr("note.txt", "hello")
text = "Hello, files!".encode("utf-8")

for name, data in [("PNG", png.getvalue()), ("PDF", pdf.getvalue()),
                   ("ZIP", zipped.getvalue()), ("plain text", text)]:
    print(f"{name:10} starts with {list(data[:6])}  ->  {data[:6]}")
```

The bytes list shows the numbers; the `b'...'` form shows them as characters where possible.
A PNG really does begin with the byte 137 followed by the letters `PNG`, and a PDF with the
characters `%PDF`. Programs such as the Unix tool `file` identify files by reading these first
bytes, not by trusting the name.

## Folders and the file tree

A **folder** (also called a **directory**) is a container for files and other folders. Because
folders can contain folders, the whole file system forms an upside-down **tree**. At the top is
the **root** folder, which contains everything.

```text
/                                  ← the root
├── home/
│   ├── sam/                       ← Sam's home folder
│   │   ├── notes/
│   │   │   ├── todo.txt
│   │   │   └── ideas.txt
│   │   └── photos/
│   │       ├── cat.jpg
│   │       └── beach.jpg
│   └── amina/
│       └── thesis.pdf
└── usr/
    └── bin/                       ← programs live here
        └── python3
```

### Paths: the address of a file

A **path** is the address of a file or folder: the list of folders you pass through to reach it,
separated by slashes.

* An **absolute path** starts from the root, so it means the same thing wherever you are:
  `/home/sam/photos/cat.jpg`. On Linux and macOS it starts with `/`.
  On Windows it starts with a drive letter and uses backslashes: `C:\Users\Sam\Pictures\cat.jpg`.
* A **relative path** starts from wherever you are now, your **current working directory**.
  If you are in `/home/sam`, the relative path `photos/cat.jpg` means
  `/home/sam/photos/cat.jpg`.

Three special names make relative paths powerful:

| Name | Means | Example (current folder `/home/sam/notes`) |
|---|---|---|
| `.` | this folder | `./todo.txt` = `/home/sam/notes/todo.txt` |
| `..` | the folder above (the **parent**) | `../photos` = `/home/sam/photos` |
| `~` | your **home folder** | `~/photos/cat.jpg` = `/home/sam/photos/cat.jpg` |

You can chain them: from `/home/sam/notes`, the path `../../amina/thesis.pdf` goes up to
`/home/sam`, up again to `/home`, then down into `amina`. Python's `posixpath.normpath`
does this tidying-up for us:

```python run
import posixpath
here = "/home/sam/notes"
for rel in ["todo.txt", "./todo.txt", "../photos/cat.jpg", "../../amina/thesis.pdf", "../.."]:
    print(f"{rel:24} -> {posixpath.normpath(posixpath.join(here, rel))}")
```

:::example Following a path step by step
**Problem.** You are in `/home/sam/photos`. Where does `../notes/../../amina/./thesis.pdf` lead?

**Plan.** Start from the current folder and process the path one piece at a time: a name goes
down into that folder, `..` goes up one level, `.` stays put.

**Solution.**

1. Start: `/home/sam/photos`
2. `..` → up to `/home/sam`
3. `notes` → down to `/home/sam/notes`
4. `..` → up to `/home/sam`
5. `..` → up to `/home`
6. `amina` → down to `/home/amina`
7. `.` → stay in `/home/amina`
8. `thesis.pdf` → the file `/home/amina/thesis.pdf`

**Check.** Run the line below; it prints the same answer.

```python run
import posixpath
print(posixpath.normpath(posixpath.join("/home/sam/photos", "../notes/../../amina/./thesis.pdf")))
```
:::

## Meet the command line

Clicking on folders works well for a handful of files. But to rename 2,000 photos, search a
million lines of log files, or control a computer in a data centre thousands of kilometres away,
professionals type commands. The window you type into is a **terminal**; the program that reads
your commands and runs them is the **shell** (common ones are `bash` and `zsh` on Linux and
macOS, and PowerShell on Windows). Together they're called the **command line**.

The shell shows a **prompt** (often ending in `$`) and waits. You type a command and press
<kbd>Enter</kbd>; the shell runs it, shows any output, and prompts again. Here's a short real
session on Linux or macOS. Lines starting with `$` are what the user typed (you don't type the
`$` itself); the other lines are the computer's replies.

```text
$ pwd
/home/sam
$ ls
notes  photos
$ cd notes
$ ls
ideas.txt  todo.txt
$ cat todo.txt
buy milk
learn the command line
$ cd ..
$ pwd
/home/sam
```

Each command is a short word, often followed by **arguments** that tell it what to work on,
exactly like the arguments of a function. The essential commands are:

| Command (Linux, macOS) | Windows equivalent | What it does |
|---|---|---|
| `pwd` | `cd` (no arguments) | **p**rint **w**orking **d**irectory: where am I? |
| `ls` | `dir` | **l**i**s**t the contents of a folder |
| `cd path` | `cd path` | **c**hange **d**irectory: move somewhere |
| `mkdir name` | `mkdir name` | **m**a**k**e a new **dir**ectory |
| `touch name` | `type nul > name` | create an empty file |
| `cat file` | `type file` | show a (text) file's contents |
| `cp from to` | `copy from to` | **c**o**p**y a file |
| `mv from to` | `move from to` | **m**o**v**e or rename a file |
| `rm file` | `del file` | **r**e**m**ove (delete) a file |

(PowerShell, the modern Windows shell, also accepts `ls`, `pwd`, `cp`, `mv` and `rm` as
shortcuts, so the left-hand column works there too.)

`mv` does double duty: `mv old.txt new.txt` **renames** a file, and `mv todo.txt ../photos`
**moves** it into another folder. Both are the same operation: change a file's path.

**Wildcards** let one command act on many files: `*` matches any run of characters, so
`*.jpg` means "every name ending in `.jpg`". `cp notes/*.txt backup` copies every text file
from `notes` into `backup` in one go.

:::warning `rm` means gone
On the command line, `rm` does **not** move files to the Recycle Bin or Trash. They are deleted
at once, and there is no undo. Before pressing <kbd>Enter</kbd> on any `rm`, especially one with
a `*`, read it again and check which folder you are in with `pwd`. Professionals keep backups
for exactly this reason.
:::

### Try it: a practice shell

The command line on your own computer is the real thing, and you should open it soon (search
your computer for "Terminal" on macOS or Linux, or "PowerShell" on Windows). To practise safely
first, here is a small **simulated** shell written in Python. It knows `pwd`, `ls`, `cd`,
`mkdir`, `touch`, `cp`, `mv` and `rm`, and starts in Sam's home folder from the tree above.
Nothing on your computer is touched. Edit the list of commands at the bottom and press **Run**
as often as you like; **Reset** restores the original.

```python run
import posixpath, fnmatch

HOME = "/home/sam"
dirs = {"/", "/home", HOME, HOME + "/notes", HOME + "/photos"}
files = {HOME + "/notes/todo.txt", HOME + "/notes/ideas.txt",
         HOME + "/photos/cat.jpg", HOME + "/photos/beach.jpg"}
cwd = HOME

def full(p):
    if p.startswith("~"):
        p = HOME + p[1:]
    return posixpath.normpath(posixpath.join(cwd, p))

def expand(arg):
    p = full(arg)
    if "*" not in p:
        return [p]
    folder, pattern = posixpath.split(p)
    return sorted(f for f in files if posixpath.dirname(f) == folder
                  and fnmatch.fnmatch(posixpath.basename(f), pattern))

def shell(line):
    global cwd
    cmd, *args = line.split()
    if cmd == "pwd":
        return cwd
    if cmd == "ls":
        d = full(args[0]) if args else cwd
        if d not in dirs:
            return f"ls: {args[0]}: No such file or directory"
        kids = [posixpath.basename(x) + "/" for x in dirs if x != d and posixpath.dirname(x) == d]
        kids += [posixpath.basename(x) for x in files if posixpath.dirname(x) == d]
        return "  ".join(sorted(kids))
    if cmd == "cd":
        d = full(args[0]) if args else HOME
        if d not in dirs:
            return f"cd: {args[0]}: No such directory"
        cwd = d
        return ""
    if cmd == "mkdir":
        d = full(args[0])
        if posixpath.dirname(d) not in dirs:
            return f"mkdir: {args[0]}: parent folder does not exist"
        dirs.add(d)
        return ""
    if cmd == "touch":
        files.add(full(args[0]))
        return ""
    if cmd in ("cp", "mv"):
        *sources, target = args
        t = full(target)
        moved = []
        for s in [x for a in sources for x in expand(a)]:
            if s not in files:
                return f"{cmd}: {s}: No such file"
            dest = posixpath.join(t, posixpath.basename(s)) if t in dirs else t
            if posixpath.dirname(dest) not in dirs:
                return f"{cmd}: {target}: No such directory"
            files.add(dest)
            if cmd == "mv":
                files.discard(s)
        return ""
    if cmd == "rm":
        for s in [x for a in args for x in expand(a)]:
            if s not in files:
                return f"rm: {s}: No such file"
            files.discard(s)
        return ""
    return f"{cmd}: command not found"

def run_all(commands):
    for line in commands:
        print(f"{cwd}$ {line}")
        out = shell(line)
        if out:
            print(out)

# ---- Edit the commands below and press Run ----
run_all([
    "pwd",
    "ls",
    "cd notes",
    "ls",
    "cd ..",
    "mkdir backup",
    "cp notes/*.txt backup",
    "ls backup",
    "mv photos/beach.jpg photos/sea.jpg",
    "ls photos",
])
```

:::example Tidying a photo folder
**Problem.** In Sam's home folder, you want a new folder `photos/2024`, with both photos moved
into it, and then you want to check the result. Which commands do it?

**Plan.** Make the folder first (you can't move things into a folder that doesn't exist), then
move the files with a wildcard, then list both folders.

**Solution.**

1. `mkdir photos/2024`: create the folder inside `photos`.
2. `mv photos/*.jpg photos/2024`: move every `.jpg` from `photos` into the new folder.
3. `ls photos`: should now show only the folder `2024/`.
4. `ls photos/2024`: should show `beach.jpg` and `cat.jpg`.

```python run
import posixpath, fnmatch

HOME = "/home/sam"
dirs = {"/", "/home", HOME, HOME + "/notes", HOME + "/photos"}
files = {HOME + "/notes/todo.txt", HOME + "/notes/ideas.txt",
         HOME + "/photos/cat.jpg", HOME + "/photos/beach.jpg"}
cwd = HOME

def full(p):
    if p.startswith("~"):
        p = HOME + p[1:]
    return posixpath.normpath(posixpath.join(cwd, p))

def expand(arg):
    p = full(arg)
    if "*" not in p:
        return [p]
    folder, pattern = posixpath.split(p)
    return sorted(f for f in files if posixpath.dirname(f) == folder
                  and fnmatch.fnmatch(posixpath.basename(f), pattern))

def shell(line):
    global cwd
    cmd, *args = line.split()
    if cmd == "pwd":
        return cwd
    if cmd == "ls":
        d = full(args[0]) if args else cwd
        if d not in dirs:
            return f"ls: {args[0]}: No such file or directory"
        kids = [posixpath.basename(x) + "/" for x in dirs if x != d and posixpath.dirname(x) == d]
        kids += [posixpath.basename(x) for x in files if posixpath.dirname(x) == d]
        return "  ".join(sorted(kids))
    if cmd == "cd":
        d = full(args[0]) if args else HOME
        if d not in dirs:
            return f"cd: {args[0]}: No such directory"
        cwd = d
        return ""
    if cmd == "mkdir":
        d = full(args[0])
        if posixpath.dirname(d) not in dirs:
            return f"mkdir: {args[0]}: parent folder does not exist"
        dirs.add(d)
        return ""
    if cmd == "touch":
        files.add(full(args[0]))
        return ""
    if cmd in ("cp", "mv"):
        *sources, target = args
        t = full(target)
        moved = []
        for s in [x for a in sources for x in expand(a)]:
            if s not in files:
                return f"{cmd}: {s}: No such file"
            dest = posixpath.join(t, posixpath.basename(s)) if t in dirs else t
            if posixpath.dirname(dest) not in dirs:
                return f"{cmd}: {target}: No such directory"
            files.add(dest)
            if cmd == "mv":
                files.discard(s)
        return ""
    if cmd == "rm":
        for s in [x for a in args for x in expand(a)]:
            if s not in files:
                return f"rm: {s}: No such file"
            files.discard(s)
        return ""
    return f"{cmd}: command not found"

def run_all(commands):
    for line in commands:
        print(f"{cwd}$ {line}")
        out = shell(line)
        if out:
            print(out)

run_all(["mkdir photos/2024", "mv photos/*.jpg photos/2024", "ls photos", "ls photos/2024"])
```

**Check.** The output shows `2024/` alone in `photos`, and both pictures inside `2024`. If you
swap the first two commands in a real terminal, `mv` complains that there's no such folder
(this tiny practice shell is simpler and would quietly do the wrong thing instead). Either way,
order matters, just as in any program.
:::

## Real files from Python

Programs create and read files with the same operations the shell uses, through system calls.
The code below works with real files, in a fresh, empty practice folder that Python creates for
it, so it can't touch anything of yours. It makes folders, writes two text files, reads one
back, and draws the tree:

```python run
import os, tempfile

os.chdir(tempfile.mkdtemp())          # move into a brand-new, empty practice folder
print("Working in:", os.getcwd())

os.makedirs("project/data")           # like: mkdir -p project/data
with open("project/readme.txt", "w") as f:
    f.write("My first project\n")
with open("project/data/scores.csv", "w") as f:
    f.write("name,score\nAmina,91\nSam,78\n")

with open("project/data/scores.csv") as f:   # read it back, like: cat
    print(f.read())

for folder, subfolders, filenames in os.walk("project"):   # draw the tree
    depth = folder.count(os.sep)
    print("    " * depth + os.path.basename(folder) + "/")
    for name in sorted(filenames):
        size = os.path.getsize(os.path.join(folder, name))
        print("    " * (depth + 1) + f"{name}  ({size} bytes)")
```

The sizes are exact byte counts: `readme.txt` holds 17 bytes, 16 characters plus one invisible
"new line" character at the end, which is itself a byte (code 10 in ASCII).

## Permissions and pipes: two glimpses of power

**Permissions.** On Linux and macOS, `ls -l` shows a code like `-rw-r--r--` beside each file.
It says who may **r**ead, **w**rite (change) and e**x**ecute (run) it, for three groups: the
file's owner, the owner's group, and everyone else.

```text
 -  rw-   r--   r--     sam  staff  1532  Dec 14 09:30  todo.txt
 │  └┬┘   └┬┘   └┬┘
 │ owner group others        → Sam can read and change it; everyone else can only read it
 └ "-" means an ordinary file, "d" a directory
```

This is the security job of the OS at work: the kernel checks these bits on every attempt to
open a file.

**Pipes.** The real superpower of the shell is combining small commands. The `|` symbol, a
**pipe**, sends the output of one command into the input of the next. For example, on a real
system,

```text
$ cat server.log | grep "ERROR" | wc -l
42
```

shows the server log, keeps only the lines containing `ERROR` (`grep` searches), and counts
them (`wc -l` counts lines): 42 errors, found in a log of perhaps a million lines, in a fraction
of a second. Each tool does one small job well, and pipes join them into something powerful.
You'll use this idea of composing small pieces throughout computer science.

:::warning Common mistakes
1. **Forgetting where you are.** Relative paths depend on the current folder. When a command
   says "No such file or directory", run `pwd` and `ls` first.
2. **Mixing up `/` and `\`.** Linux, macOS and web addresses use `/`; Windows paths use `\`.
   Most modern Windows programs accept `/` too, but not every one.
3. **Spaces in names.** The shell splits commands at spaces, so `cd My Documents` is read as
   `cd` with two arguments. Use quotes: `cd "My Documents"`. Many programmers avoid spaces in
   file names altogether, preferring `my_documents` or `my-documents`.
4. **Trusting the extension.** A file called `invoice.pdf.exe` is a program, not a PDF: a classic
   trick in harmful email attachments, because some systems hide the last extension.
5. **Using `rm` casually**, especially with `*`. There is no Recycle Bin on the command line.
6. **Upper and lower case.** On Linux, `Notes` and `notes` are different folders. On Windows and
   (by default) macOS they're treated as the same, which causes surprises when files move between systems.
:::

:::quiz Quick check
- q: "You are in `/home/sam/notes`. Which absolute path does `../photos/cat.jpg` refer to?"
  options: ["`/home/sam/photos/cat.jpg`", "`/home/sam/notes/photos/cat.jpg`", "`/home/photos/cat.jpg`", "`/photos/cat.jpg`"]
  answer: A
  solution: |
    1. Start in `/home/sam/notes`.
    2. `..` goes up one level to `/home/sam`.
    3. `photos/cat.jpg` goes down into `photos` and names `cat.jpg`: **`/home/sam/photos/cat.jpg`**.
    4. B ignores the `..`; C goes up two levels instead of one; D treats the path as if it started at the root.
- q: "Which commands change what is stored on disk? Select all that apply."
  type: multi
  options: ["`ls`", "`mkdir drafts`", "`pwd`", "`mv a.txt b.txt`"]
  answer: [B, D]
  solution: |
    1. `ls` only lists what is there: no change.
    2. `mkdir drafts` creates a new folder: a change.
    3. `pwd` only prints where you are: no change.
    4. `mv a.txt b.txt` renames a file: a change.
    5. So **B and D**.
- q: "You rename `song.mp3` to `song.txt`. What happens to the bytes inside the file?"
  options: ["They are converted to text", "Nothing: only the name changes", "They are deleted", "They are compressed"]
  answer: B
  solution: |
    1. The extension is part of the file's name, which is metadata kept by the file system.
    2. Renaming changes only that name; the bytes are untouched, so the answer is **B**.
    3. A, C and D would all need a program to rewrite the content; renaming never does.
- q: "What does `*.txt` match in `rm *.txt`?"
  options: ["Only a file literally named `*.txt`", "Every file in the current folder whose name ends in `.txt`", "Every `.txt` file on the whole computer", "Every file in the current folder"]
  answer: B
  solution: |
    1. `*` is a wildcard meaning "any run of characters".
    2. Followed by `.txt`, it matches any name in the **current folder** ending in `.txt`: **B**.
    3. It doesn't search other folders (C), it still requires the `.txt` ending (D), and the shell expands it rather than looking for a literal star (A).
:::

## Exercises

:::exercise [easy] Write the absolute path
Using the file tree at the top of the lesson, write the **absolute path** of Amina's thesis, as
text in quotes.

```python starter
answer = None
```
```python tests
assert answer is not None, "Replace None with your answer in quotes."
assert answer.strip() == "/home/amina/thesis.pdf", "Start at the root /, then list each folder down to the file, separated by /."
print("Correct!")
```

:::solution
```python
answer = "/home/amina/thesis.pdf"
```
From the root `/`, go into `home`, then `amina`, and name the file `thesis.pdf`, joining each
step with `/`. Because it starts with `/`, it works from any current folder.
:::
:::

:::exercise [easy] Which command?
Give the command name (just the word, in quotes) that does each job on Linux or macOS.

1. Show which folder I'm in.
2. Rename `draft.txt` to `final.txt`.
3. Show the list of files in this folder.
4. Create a new folder.

```python starter
job1 = None
job2 = None
job3 = None
job4 = None
```
```python tests
assert None not in (job1, job2, job3, job4), "Fill in all four."
n = lambda s: str(s).strip().lower()
assert n(job1) == "pwd", "1: print working directory."
assert n(job2) == "mv", "2: renaming is moving a file to a new name."
assert n(job3) == "ls", "3: list."
assert n(job4) == "mkdir", "4: make directory."
print("Correct!")
```

:::solution
```python
job1 = "pwd"
job2 = "mv"
job3 = "ls"
job4 = "mkdir"
```
`pwd` prints the working directory; `mv draft.txt final.txt` renames (moving a file to a new
name in the same folder); `ls` lists; `mkdir` makes a directory.
:::
:::

:::exercise [medium] Resolve a tricky path
You are in `/home/amina/docs`. Where does `../photos/./2024/../cat.jpg` point? Give the
absolute path as text.

```python starter
answer = None
```
```python tests
import posixpath
assert answer is not None, "Replace None with your answer in quotes."
right = posixpath.normpath(posixpath.join("/home/amina/docs", "../photos/./2024/../cat.jpg"))
assert answer.strip() == right, "Not quite. Go one piece at a time: .. goes up, . stays, a name goes down."
print("Correct!")
```

:::hint
Start in `/home/amina/docs`. `..` → `/home/amina`. Then `photos`, then `.`, then `2024`, then `..`…
:::

:::solution
```python
answer = "/home/amina/photos/cat.jpg"
```
1. `/home/amina/docs` → `..` → `/home/amina`
2. → `photos` → `/home/amina/photos`
3. → `.` → still `/home/amina/photos`
4. → `2024` → `/home/amina/photos/2024`
5. → `..` → back to `/home/amina/photos`
6. → `cat.jpg` → `/home/amina/photos/cat.jpg`

The detour into `2024` and back cancels out. (Strictly, a real shell checks that `2024` exists
on the way; the tidied-up path is the same either way.)
:::
:::

:::exercise [medium] Predict the result
Starting in Sam's home folder `/home/sam` (tree at the top of the lesson), these commands run:

```text
cd notes
touch shopping.txt
mv todo.txt ../photos
rm ideas.txt
cp shopping.txt list.txt
```

Afterwards, which files are in `notes`? (A list of names in quotes, in alphabetical order.) How
many files are in `photos`?

```python starter
notes_files = None      # for example ["a.txt", "b.txt"]
photos_count = None
```
```python tests
assert None not in (notes_files, photos_count), "Fill in both."
assert sorted(notes_files) == ["list.txt", "shopping.txt"], "Trace each command: what does touch add, what does mv take away, what does rm remove, what does cp add?"
assert photos_count == 3, "photos started with two files, and one command moved another file in."
print("Correct!")
```

:::solution
```python
notes_files = ["list.txt", "shopping.txt"]
photos_count = 3
```
Trace, with the contents of `notes` after each step:

1. `cd notes`: now in `/home/sam/notes`, which holds `ideas.txt`, `todo.txt`.
2. `touch shopping.txt`: `ideas.txt`, `shopping.txt`, `todo.txt`.
3. `mv todo.txt ../photos`: `todo.txt` leaves; `photos` gains it.
4. `rm ideas.txt`: only `shopping.txt` remains.
5. `cp shopping.txt list.txt`: `list.txt`, `shopping.txt`.

`photos` now holds `beach.jpg`, `cat.jpg` and `todo.txt`: **3** files. You can check by pasting
the commands into the practice shell above.
:::
:::

:::exercise [hard] Organise with commands
Write the shell commands, as a list of strings, that start in `/home/sam` and:

1. create a folder `backup` inside Sam's home folder,
2. copy **both** `.txt` files from `notes` into `backup` (the originals must stay in `notes`),
3. create a folder `pets` inside `photos` and move `cat.jpg` into it,
4. delete `beach.jpg`.

Press **Run tests**: your commands run in the practice shell and the tests check the final state.

```python starter
commands = [
    "pwd",
]
```
```python tests
import posixpath, fnmatch

HOME = "/home/sam"
dirs = {"/", "/home", HOME, HOME + "/notes", HOME + "/photos"}
files = {HOME + "/notes/todo.txt", HOME + "/notes/ideas.txt",
         HOME + "/photos/cat.jpg", HOME + "/photos/beach.jpg"}
cwd = HOME

def full(p):
    if p.startswith("~"):
        p = HOME + p[1:]
    return posixpath.normpath(posixpath.join(cwd, p))

def expand(arg):
    p = full(arg)
    if "*" not in p:
        return [p]
    folder, pattern = posixpath.split(p)
    return sorted(f for f in files if posixpath.dirname(f) == folder
                  and fnmatch.fnmatch(posixpath.basename(f), pattern))

def shell(line):
    global cwd
    cmd, *args = line.split()
    if cmd == "pwd":
        return cwd
    if cmd == "ls":
        d = full(args[0]) if args else cwd
        if d not in dirs:
            return f"ls: {args[0]}: No such file or directory"
        kids = [posixpath.basename(x) + "/" for x in dirs if x != d and posixpath.dirname(x) == d]
        kids += [posixpath.basename(x) for x in files if posixpath.dirname(x) == d]
        return "  ".join(sorted(kids))
    if cmd == "cd":
        d = full(args[0]) if args else HOME
        if d not in dirs:
            return f"cd: {args[0]}: No such directory"
        cwd = d
        return ""
    if cmd == "mkdir":
        d = full(args[0])
        if posixpath.dirname(d) not in dirs:
            return f"mkdir: {args[0]}: parent folder does not exist"
        dirs.add(d)
        return ""
    if cmd == "touch":
        files.add(full(args[0]))
        return ""
    if cmd in ("cp", "mv"):
        *sources, target = args
        t = full(target)
        moved = []
        for s in [x for a in sources for x in expand(a)]:
            if s not in files:
                return f"{cmd}: {s}: No such file"
            dest = posixpath.join(t, posixpath.basename(s)) if t in dirs else t
            if posixpath.dirname(dest) not in dirs:
                return f"{cmd}: {target}: No such directory"
            files.add(dest)
            if cmd == "mv":
                files.discard(s)
        return ""
    if cmd == "rm":
        for s in [x for a in args for x in expand(a)]:
            if s not in files:
                return f"rm: {s}: No such file"
            files.discard(s)
        return ""
    return f"{cmd}: command not found"

def run_all(commands):
    for line in commands:
        print(f"{cwd}$ {line}")
        out = shell(line)
        if out:
            print(out)

run_all(commands)
assert HOME + "/backup" in dirs, "There's no folder /home/sam/backup."
for f in ["todo.txt", "ideas.txt"]:
    assert HOME + "/backup/" + f in files, f"backup should contain {f}."
    assert HOME + "/notes/" + f in files, f"notes should still contain {f}: copy, don't move."
assert HOME + "/photos/pets/cat.jpg" in files, "cat.jpg should be in /home/sam/photos/pets."
assert HOME + "/photos/cat.jpg" not in files, "cat.jpg should no longer be directly in photos: move it, don't copy."
assert not any(f.endswith("beach.jpg") for f in files), "beach.jpg should be deleted."
print("Correct! All four jobs done.")
```

:::hint
You need `mkdir`, `cp` with a wildcard, another `mkdir`, `mv` and `rm`. Remember that a folder
must exist before you copy or move anything into it.
:::

:::solution
```python
commands = [
    "mkdir backup",
    "cp notes/*.txt backup",
    "mkdir photos/pets",
    "mv photos/cat.jpg photos/pets",
    "rm photos/beach.jpg",
    "ls backup",
    "ls photos/pets",
]
```
1. `mkdir backup` creates `/home/sam/backup` (we start in `/home/sam`, so a relative name works).
2. `cp notes/*.txt backup` copies `ideas.txt` and `todo.txt`; `cp` leaves the originals in place.
3. `mkdir photos/pets` then `mv photos/cat.jpg photos/pets` moves the cat photo; `mv` removes it
   from its old place.
4. `rm photos/beach.jpg` deletes the beach photo.
5. The two `ls` commands aren't required, but checking your work after changing things is a
   habit worth having.

Many orders work, as long as each folder exists before anything is put into it. Using absolute
paths such as `mkdir /home/sam/backup`, or `~`, as in `mkdir ~/backup`, is equally correct.
:::
:::

:::exercise [hard] Detective work with magic numbers
Four files arrived with their names lost. Their first bytes are shown below. Using what you
learned about magic numbers, identify each as `"png"`, `"pdf"`, `"zip"` or `"text"`.

```text
file1:  37  80  68  70  45  49  46  55   (%PDF-1.7)
file2:  80  75   3   4  20   0   0   0
file3:  72 101 108 108 111  44  32 119   (all within 32 to 126)
file4: 137  80  78  71  13  10  26  10
```

```python starter
file1 = None
file2 = None
file3 = None
file4 = None
```
```python tests
assert None not in (file1, file2, file3, file4), "Fill in all four."
n = lambda s: str(s).strip().lower()
assert n(file1) == "pdf", "file1: decode 37 80 68 70 as ASCII."
assert n(file2) == "zip", "file2: 80 and 75 are the ASCII codes of two capital letters..."
assert n(file3) == "text", "file3: every byte is a printable ASCII code; decode them."
assert n(file4) == "png", "file4: 80 78 71 are the ASCII codes of P, N, G."
print("Correct!")
```

:::hint
Decode each byte as ASCII where you can: 65 is `A`, 80 is `P`, 97 is `a`. Then compare with the
signatures earlier in the lesson.
:::

:::solution
```python
file1 = "pdf"
file2 = "zip"
file3 = "text"
file4 = "png"
```
1. **file1**: 37 = `%`, 80 = `P`, 68 = `D`, 70 = `F`: `%PDF`, a PDF.
2. **file2**: 80 = `P`, 75 = `K`, then 3, 4: the ZIP signature `PK\x03\x04`. (Word `.docx`,
   Excel `.xlsx` and Android `.apk` files start the same way, because they are ZIP archives
   inside.)
3. **file3**: 72 101 108 108 111 44 32 119 = `Hello, w`: ordinary text, all printable ASCII.
4. **file4**: 137 then 80 78 71 = `PNG`, then 13 10 26 10: the PNG signature.

The PNG designers chose their signature cleverly: the byte 137 is not valid in plain ASCII and
the 13 10 ("carriage return, line feed") pair would be damaged by old programs that wrongly
treated the file as text, so a broken transfer is detected at once.
:::
:::

:::summary
- A **file** is a named sequence of bytes plus **metadata** (size, dates, permissions); the **file system** maps names to blocks on storage.
- An **extension** is just part of the name; real file types are recognised by **magic numbers** at the start of the bytes.
- Folders (**directories**) form a **tree** under the **root**. An **absolute path** starts at the root; a **relative path** starts at the **current working directory**. `.` is here, `..` is the parent, `~` is home.
- The **shell** reads commands typed in a **terminal**: `pwd`, `ls`, `cd`, `mkdir`, `touch`, `cat`, `cp`, `mv`, `rm`. Wildcards like `*.jpg` act on many files at once.
- `rm` deletes immediately, with no undo: check `pwd` first.
- **Permissions** say who may read, write and execute a file; **pipes** (`|`) join small commands into powerful ones.
:::
