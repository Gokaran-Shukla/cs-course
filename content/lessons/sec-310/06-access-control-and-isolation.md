---
title: "Access control and isolation"
minutes: 85
objectives:
  - "Describe access control with the reference monitor and the access-control matrix, and compare access-control lists with capabilities"
  - "Decide Unix permission checks exactly, including owner, group, other, root and setuid"
  - "Apply mandatory policies (Bell–LaPadula and Biba), role-based access control and object-level checks that prevent insecure direct object references"
  - "Explain the confused deputy problem and how capabilities avoid it"
  - "Compare isolation mechanisms (processes, privilege separation, system-call filters, containers, virtual machines) and apply least privilege"
---

You log in to an online shop and open your latest invoice. The address bar ends in
`/invoices?id=48213`. Out of curiosity you change it to `48212`, and the page shows a
stranger's name, address and order. You did not hack anything: you asked for a document and
the server handed it over, because it checked that you were *logged in* but never checked
that the invoice was *yours*. This bug, an **insecure direct object reference (IDOR)**, is
the commonest form of **broken access control**, which the OWASP Top Ten ranks as the number
one web application risk. Authentication (lesson 5) answers "who are you?". This lesson is
about the next question, "what may you do?", and about the walls that keep one program's
mistakes from becoming every program's problem.

## The reference monitor and the access-control matrix

Every access-control system, from file permissions to a cloud provider's policy language, can
be described with three kinds of thing:

* **Subjects**: the active parties (users, processes, services) that request access;
* **Objects**: the things being protected (files, database rows, invoices, devices);
* **Rights** (or **permissions**): the operations a subject may perform on an object (read,
  write, execute, delete, approve...).

The decision is made by a **reference monitor**: the component that intercepts every access
and allows or denies it. A 1972 study for the US Air Force by James Anderson set out three
requirements that still define a trustworthy one:

1. **Complete mediation**: it is invoked on *every* access (no path around it).
2. **Tamper-proof**: the subjects it controls cannot modify it.
3. **Verifiable**: it is small and simple enough to be analysed and tested.

In an operating system the kernel is the reference monitor for files and memory. In a web
application it should be one clearly identified piece of code; the IDOR above happens when the
"monitor" is scattered across handlers and one of them forgets to call it.

The policy itself can be pictured as an **access-control matrix**: one row per subject, one
column per object, and in each cell the set of rights.

|  | `marks.db` | `exam.pdf` | `grade_tool` |
|---|---|---|---|
| **alice** (lecturer) | read, write | read, write | execute |
| **bob** (student) | | read | |
| **backup service** | read | read | |

Real matrices are enormous and mostly empty, so systems store them in one of two ways:

* by **column**: each object keeps an **access-control list (ACL)** of who may do what to it
  (Unix permissions, Windows ACLs, cloud bucket policies);
* by **row**: each subject holds a list of **capabilities**, unforgeable tokens each naming an
  object and the rights over it (Unix file descriptors, object references in memory-safe
  languages, signed URLs, OAuth access tokens).

```python run
matrix = {
    ("alice", "marks.db"): {"read", "write"},
    ("alice", "exam.pdf"): {"read", "write"},
    ("alice", "grade_tool"): {"execute"},
    ("bob", "exam.pdf"): {"read"},
    ("backup", "marks.db"): {"read"},
    ("backup", "exam.pdf"): {"read"},
}

def acl(obj):                     # the column for one object
    return {s: r for (s, o), r in matrix.items() if o == obj}

def capabilities(subject):        # the row for one subject
    return {o: r for (s, o), r in matrix.items() if s == subject}

def check(subject, obj, right):   # the reference monitor's decision: default deny
    return right in matrix.get((subject, obj), set())

print("ACL of exam.pdf:      ", acl("exam.pdf"))
print("capabilities of alice:", capabilities("alice"))
print("bob writes exam.pdf?  ", check("bob", "exam.pdf", "write"))
print("eve reads marks.db?   ", check("eve", "marks.db", "read"))
```

ACLs make it easy to answer "who can access this object?" and to revoke one person's access
to it. Capabilities make it easy to answer "what can this subject access?" and to **delegate**
(hand a capability to someone else). Which is better depends on the question you most need to
answer, and the confused deputy, later in this lesson, shows a case where capabilities are much
safer.

## Discretionary access control: Unix permissions

In **discretionary access control (DAC)** the owner of an object decides who else may access
it. Unix file permissions are the most widely used DAC system in the world. Each file has an
owner (a user id), a group, and nine permission bits: read, write and execute (`r`, `w`, `x`)
for each of three classes, the **owner**, the **group** and **others**. `ls -l` shows them, and
they are often written in octal, one digit per class ($r = 4$, $w = 2$, $x = 1$):

```text
$ ls -l
-rw-r-----  1 alice  staff   5120 Dec 20 10:31 marks.db       # 640
-rwxr-xr-x  1 root   root   27432 Dec 01 09:00 grade_tool     # 755
drwx--x---  2 alice  staff   4096 Dec 20 10:30 private        # 710
```

The kernel's check is short but has a subtlety that surprises many people: it picks **exactly
one** class and uses only that class's bits.

1. If the process's user id is 0 (**root**), allow read and write; allow execute only if at
   least one `x` bit is set.
2. Otherwise, if the process's user id equals the file's owner, use the **owner** bits, and
   only those.
3. Otherwise, if the file's group is among the process's groups, use the **group** bits.
4. Otherwise use the **other** bits.

For directories, `r` lets you list the names, `w` lets you create, delete and rename entries,
and `x` (often called "search") lets you pass through the directory to reach things inside it.

Two special cases matter for security. The **setuid** bit on an executable makes it run with
the *file owner's* user id rather than the caller's. That is how `passwd`, owned by root, can
update the password database that ordinary users cannot write; it is also why every setuid-root
program is a prime target, because a bug in it hands out root. And root's bypass of the
permission bits means root is a single point of total failure: one reason modern systems split
root's power into fine-grained **capabilities** (in the Linux sense, such as
`CAP_NET_BIND_SERVICE`, the right to use ports below 1024) and give each program only the ones
it needs.

:::example Can the owner read their own file?
**Problem.** A file is owned by `alice`, group `staff`, mode `0o074` (`---rwxr--`). Alice is in
group `staff`. Can Alice read it? Can Bob (also in `staff`) read it? Can Carol (not in `staff`)?

**Plan.** Apply the four steps in order, choosing one class per user.

**Solution.**

```python run
def allowed(uid, gids, op, owner, group, mode):
    bit = {"r": 4, "w": 2, "x": 1}[op]
    if uid == 0:
        return op != "x" or mode & 0o111 != 0
    if uid == owner:
        cls = (mode >> 6) & 7
    elif group in gids:
        cls = (mode >> 3) & 7
    else:
        cls = mode & 7
    return cls & bit != 0

ALICE, BOB, CAROL, STAFF, OTHERS = 1001, 1002, 1003, 50, 60
mode = 0o074
for name, uid, gids in [("alice", ALICE, {STAFF}), ("bob", BOB, {STAFF}),
                        ("carol", CAROL, {OTHERS}), ("root", 0, {0})]:
    print(f"{name:<6} read? {allowed(uid, gids, 'r', ALICE, STAFF, mode)}")
```

1. Alice is the owner, so only the owner digit `0` counts: **no**, even though Alice's group has
   `rwx`.
2. Bob is not the owner but is in `staff`: group digit `7`, **yes**.
3. Carol falls through to others: digit `4`, **yes**.
4. Root bypasses the bits for reading: **yes**.

**Check.** It looks absurd that the owner is the one person (apart from no one) who cannot read,
but it follows directly from "exactly one class". Alice can of course `chmod` the file, because
owners may always change a file's mode: that is what makes the control *discretionary*.
:::

## Mandatory access control: Bell–LaPadula and Biba

DAC has a structural weakness: any program you run acts with your authority, so a malicious or
buggy program can copy your secret file into a world-readable one. Owners are trusted to make
good decisions, and programs abuse that trust. **Mandatory access control (MAC)** instead
enforces a system-wide policy that users cannot override, even for their own files.

The classic confidentiality model is **Bell–LaPadula** (BLP, 1973), designed for military
classifications. Every subject has a **clearance** and every object a **classification** from
an ordered set such as Unclassified < Confidential < Secret < Top Secret. Two rules:

* **No read up** (the *simple security property*): a subject may read an object only if its
  clearance is at least the object's classification.
* **No write down** (the *-property, "star property"): a subject may write an object only if
  the object's classification is at least the subject's level.

The second rule is the clever one. It stops a Trojan horse running at Secret from leaking data
by writing it into an Unclassified file, even though the user who started it may have
intended no harm. Information can only flow *upward*.

Real labels also carry **compartments** (also called categories), such as `{crypto, nuclear}`:
a label $(\ell_1, C_1)$ **dominates** $(\ell_2, C_2)$ when $\ell_1 \ge \ell_2$ and
$C_1 \supseteq C_2$. Dominance is a partial order, and the labels form a **lattice**: any two
labels have a least upper bound (the higher level and the union of compartments). BLP's rules
become "read only what you dominate, write only what dominates you".

**Biba** (1977) is BLP turned upside down, for **integrity** instead of confidentiality: **no
read down** (do not let low-integrity data, such as a downloaded file, influence a
high-integrity subject) and **no write up** (a low-integrity subject must not modify
high-integrity objects). Windows' **Mandatory Integrity Control**, which runs web browsers at
"low" integrity so they cannot modify user files, is a descendant. On Linux, **SELinux** and
**AppArmor** provide MAC policies enforced by the kernel alongside the ordinary permission bits.

```python run
LEVELS = {"U": 0, "C": 1, "S": 2, "TS": 3}

def blp_read(subject, obj):   return LEVELS[subject] >= LEVELS[obj]   # no read up
def blp_write(subject, obj):  return LEVELS[obj] >= LEVELS[subject]   # no write down
def biba_read(subject, obj):  return LEVELS[obj] >= LEVELS[subject]   # no read down
def biba_write(subject, obj): return LEVELS[subject] >= LEVELS[obj]   # no write up

print("A Secret process...")
for obj in ["U", "S", "TS"]:
    print(f"  object {obj:>2}: BLP read {blp_read('S', obj)!s:<5} BLP write {blp_write('S', obj)!s:<5}"
          f"  Biba read {biba_read('S', obj)!s:<5} Biba write {biba_write('S', obj)}")
```

Strict BLP is famously awkward in practice: a Secret user cannot even send an email to an
Unclassified colleague. Real systems add **trusted subjects** allowed to declassify, and
judging what is safe to declassify remains a human job.

## Roles, attributes and object-level checks

Most business software uses **role-based access control (RBAC)**: permissions are granted to
**roles** (lecturer, student, auditor), and users are assigned roles. Adding a new lecturer
means assigning one role, not editing a hundred ACLs. Roles may form a hierarchy (a head of
department inherits everything a lecturer can do), and RBAC can enforce **separation of
duty**: no single user may hold both "create payment" and "approve payment".

When decisions depend on properties of the request, such as "a lecturer may edit marks *for
courses they teach*, *before the deadline*", you need **attribute-based access control
(ABAC)**: a policy evaluated over attributes of the subject, the object, the action and the
environment. Most web authorisation is in practice a mixture: a role check ("is this user a
lecturer?") followed by an object-level check ("is this course theirs?"). IDOR is what happens
when the second check is missing.

:::example Fixing an insecure direct object reference
**Problem.** The invoice handler below checks that the user is logged in. Show the IDOR, then
fix it so that customers see only their own invoices and support staff may view any invoice,
with every denial looking the same.

**Plan.** Centralise the decision in one `can(user, action, resource)` function with a
default of deny, and call it in the handler with the *actual object* loaded from the database.

**Solution.**

```python run
INVOICES = {48212: {"owner": "dana", "total": 310.00},
            48213: {"owner": "eve",  "total": 42.50}}
USERS = {"eve": {"roles": {"customer"}}, "dana": {"roles": {"customer"}},
         "sam": {"roles": {"support"}}}

def get_invoice_vulnerable(user, invoice_id):
    if user not in USERS:
        return "401 log in"
    return INVOICES.get(invoice_id, "404")            # BUG: whose invoice is it?

def can(user, action, resource):
    roles = USERS.get(user, {}).get("roles", set())
    if action == "view_invoice":
        return resource["owner"] == user or "support" in roles
    return False                                       # fail-safe default

def get_invoice(user, invoice_id):
    if user not in USERS:
        return "401 log in"
    invoice = INVOICES.get(invoice_id)
    if invoice is None or not can(user, "view_invoice", invoice):
        return "404 not found"                         # same answer: no existence leak
    return invoice

print("vulnerable:", get_invoice_vulnerable("eve", 48212))
print("fixed, eve, own one:  ", get_invoice("eve", 48213))
print("fixed, eve, dana's:   ", get_invoice("eve", 48212))
print("fixed, eve, missing:  ", get_invoice("eve", 99999))
print("fixed, sam (support): ", get_invoice("sam", 48212))
```

1. The vulnerable handler authenticates but does not authorise against the object.
2. The fix loads the invoice first, then asks `can` about *that* invoice.
3. "Not yours" and "does not exist" give the same `404`, so an attacker cannot use the error to
   discover which invoice numbers exist.
4. `can` denies any action it does not know about, so a new endpoint that forgets to add a rule
   fails closed.

**Check.** Eve sees Eve's own invoice and not Dana's; support staff see both. Using random,
unguessable identifiers instead of sequential numbers is a sensible extra layer, but never a
substitute for the check: identifiers leak through logs, links and browser history.
:::

## Capabilities and the confused deputy

In 1988 Norm Hardy described a real incident. A compiler service ran with permission to write
to a billing file, so that it could record each use. Users ran the compiler and named an output
file for the compiled program. One user named the *billing file* as the output, and the
compiler, which had permission to write there, obediently overwrote it. The compiler was a
**confused deputy**: a program holding authority from one source (its own right to write
billing records) that is tricked into using it on behalf of another (the user, who had no such
right).

The root cause is **ambient authority**: the compiler's file accesses are checked against *its
own* identity, whoever asked for them. With ACLs and identity-based checks, the deputy cannot
tell "authority I have for my own purposes" from "authority I am exercising for this caller".
**Capabilities** fix this by making the caller pass the authority along with the request:
instead of a file *name*, the user hands over an open file (a capability), which they could only
have obtained if they had the right to write it.

```python run
class FileSystem:
    def __init__(self):
        self.files = {"billing.log": "alice:1\nbob:3\n", "bob_out.bin": ""}
        self.acl = {"billing.log": {"compiler"}, "bob_out.bin": {"bob", "compiler"}}

    def open_for_write(self, who, name):
        if who not in self.acl.get(name, set()):
            raise PermissionError(f"{who} may not write {name}")
        fs = self
        class Handle:                                    # a capability: holding it IS the right
            def write(self, text):
                fs.files[name] = text
        return Handle()

fs = FileSystem()

def compiler_ambient(caller, source, output_name):
    out = fs.open_for_write("compiler", output_name)     # checked against the COMPILER's rights
    out.write(f"<machine code for {source}>")
    fs.files["billing.log"] += f"{caller}:1\n"

def compiler_capability(caller, source, output_handle):
    output_handle.write(f"<machine code for {source}>")  # uses only what the caller handed over

compiler_ambient("bob", "prog.c", "billing.log")
print("ambient authority -> billing.log is now:", repr(fs.files["billing.log"]))

fs = FileSystem()
try:
    bobs_handle = fs.open_for_write("bob", "billing.log")   # bob must open it with bob's own rights...
except PermissionError as e:
    print("capability style ->", e)
compiler_capability("bob", "prog.c", fs.open_for_write("bob", "bob_out.bin"))
print("bob's own output:", repr(fs.files["bob_out.bin"]))
```

You meet confused deputies constantly in security work: a web server fetching a user-supplied
URL with access to the internal network (lesson 4's SSRF), a setuid program opening a path the
caller chose, a cloud function using its own broad role to act on a resource named in a request.
The defence is the same each time: make the deputy act with the **caller's** authority for the
caller's requests, either by passing capabilities or by explicitly checking the caller's rights
before using its own.

## Isolation: building walls between components

Access control decides what a subject may do. **Isolation** limits the damage when a subject
is compromised anyway, which lesson 1's "assume breach" says you must plan for. The principle
of **least privilege** becomes a design technique: split a program into parts, and give each
part only the rights it needs.

| Mechanism | What it isolates | Strength and cost |
|---|---|---|
| **Process + virtual memory** | address spaces: one process cannot read another's memory | strong, enforced by the MMU and kernel; the basis of everything below |
| **Separate user accounts** | files and processes, via ordinary permissions | cheap; the kernel is still shared |
| **Privilege separation** | a small privileged part and a large unprivileged part of one service | e.g. OpenSSH's network-facing code runs unprivileged; bugs there do not give root |
| **System-call filtering** | which kernel services a process may request (Linux **seccomp**) | shrinks the kernel attack surface a process can reach |
| **Containers** | namespaces (own view of processes, files, network) plus cgroups (resource limits) | lightweight; all containers share one kernel, so a kernel bug can escape |
| **Virtual machines** | whole operating systems, via a hypervisor | stronger boundary, more overhead; the hypervisor is the TCB |
| **Language and browser sandboxes** | WebAssembly modules, browser renderer processes, **site isolation** | each website's pages run in their own sandboxed process |

The modern web browser is the best everyday example of layered isolation: each site's content
runs in a separate **renderer process** with almost no rights (it cannot open files or make
most system calls), talking to a privileged **browser process** through a narrow, checked
message interface. A memory-safety bug in the HTML parser (lessons 2 and 3) then compromises
only one sandboxed renderer; the attacker needs a *second* bug, a "sandbox escape", to go
further.

System-call filtering is easy to model: the sandbox holds an **allow-list** of calls and, for
some, conditions on their arguments.

```python run
POLICY = {
    "read": lambda args: True,
    "write": lambda args: args["fd"] in (1, 2),                       # stdout and stderr only
    "openat": lambda args: args["flags"] == "O_RDONLY" and args["path"].startswith("/app/data/"),
    "exit": lambda args: True,
}

def syscall(name, **args):
    rule = POLICY.get(name)
    if rule is None or not rule(args):
        return f"KILLED: {name}({args}) not allowed"
    return f"ok: {name}"

print(syscall("openat", path="/app/data/in.csv", flags="O_RDONLY"))
print(syscall("write", fd=1, data="result"))
print(syscall("openat", path="/etc/shadow", flags="O_RDONLY"))
print(syscall("execve", path="/bin/sh"))
print(syscall("connect", host="10.0.0.5", port=22))
```

A parser compromised inside this sandbox can read its input and print results, and nothing
else: no new programs, no network, no other files. (Real seccomp filters inspect raw argument
values rather than path strings, which is why path checks are usually combined with a
restricted view of the file system; but the principle is the same.)

:::warning Common mistakes
1. **Authenticating but not authorising.** "Logged in" is not "allowed". Check every object
   against the requester (IDOR).
2. **Checks only in the user interface.** Hiding a button is not access control; the server
   must check the request itself.
3. **Scattered checks.** Authorisation copied into every handler is eventually forgotten in
   one. Centralise it, deny by default, and test it.
4. **Forgetting the Unix "one class" rule**, or that directory `x` is needed to reach files
   inside, or that `w` on a directory lets someone delete files they do not own (unless the
   sticky bit is set, as on `/tmp`).
5. **Running everything as root or admin.** Least privilege applies to services, containers
   and cloud roles too; one compromised component should not own the system.
6. **Treating containers as virtual machines.** Containers share the host kernel. Untrusted
   code needs stronger isolation (a VM or a hardened sandbox), not just a container.
7. **Deputies with ambient authority.** When a privileged service acts on a caller's request,
   check the *caller's* rights to the object, not just its own.
:::

:::quiz Quick check
- q: "A file has mode `0o640`, owner `alice`, group `staff`. User `bob` is in `staff`. What may bob do?"
  options: ["Read and write", "Read only", "Nothing", "Read, write and execute"]
  answer: B
  solution: |
    1. Bob is not the owner, so the owner digit (6) does not apply to Bob.
    2. Bob is in the file's group, so the group digit applies: 4 = read only.
    3. The other digit (0) is never consulted for Bob. So **read only**.
- q: "Under Bell–LaPadula, a process at Secret wants to write a report. Which files may it write?"
  options: ["Unclassified only", "Secret and Top Secret", "Any file", "Unclassified and Confidential"]
  answer: B
  solution: |
    1. The *-property is "no write down": the object's level must be at least the subject's.
    2. Secret and Top Secret satisfy this; Unclassified and Confidential are below Secret.
    3. A and D are the levels it may *read* (plus Secret), which is the opposite rule.
- q: "What is the root cause of a confused deputy?"
  options: ["The deputy's password is weak", "The deputy uses its own (ambient) authority to act on a resource chosen by a less-privileged caller", "The deputy runs in a container", "The caller is not authenticated"]
  answer: B
  solution: |
    1. The deputy has rights for its own purposes, and the caller chooses the target.
    2. Because the deputy's accesses are checked against the deputy's identity, the caller borrows authority it does not have.
    3. Passwords (A), containers (C) and authentication (D) are unrelated: in Hardy's example the user was properly authenticated.
- q: "Which of these limit the damage after a component is compromised, rather than preventing the compromise? Select all that apply."
  type: multi
  options: ["Running a parser in a seccomp sandbox", "Privilege separation in an SSH server", "Parameterised SQL queries", "Running each website's pages in a separate low-privilege renderer process"]
  answer: [A, B, D]
  solution: |
    1. A, B and D are isolation: they assume a bug may be exploited and confine what the attacker can then do.
    2. C prevents a vulnerability (SQL injection) from existing in the first place; it is prevention, not containment.
:::

## Exercises

:::exercise [easy] Octal to `rwx`
Write `mode_string(mode)` that turns a 9-bit permission mode such as `0o754` into the string
`ls` shows, `"rwxr-xr--"`.

```python starter
def mode_string(mode):
    pass
```

```python tests
assert mode_string(0o754) == "rwxr-xr--"
assert mode_string(0o640) == "rw-r-----"
assert mode_string(0o000) == "---------"
assert mode_string(0o777) == "rwxrwxrwx"
assert mode_string(0o074) == "---rwxr--"
```

:::solution
```python
def mode_string(mode):
    out = []
    for shift in (6, 3, 0):
        digit = (mode >> shift) & 7
        out.append(("r" if digit & 4 else "-") + ("w" if digit & 2 else "-") +
                   ("x" if digit & 1 else "-"))
    return "".join(out)
```
Each octal digit is exactly three bits, which is why permissions are written in octal: shift
the class's digit into the lowest three bits, mask with 7, and test 4, 2 and 1.
:::
:::

:::exercise [easy] No read up, no write down
With levels `["U", "C", "S", "TS"]` (lowest first), write `blp(subject, obj, op)` returning
whether Bell–LaPadula allows `op` (`"read"` or `"write"`).

```python starter
ORDER = ["U", "C", "S", "TS"]

def blp(subject, obj, op):
    pass
```

```python tests
assert blp("S", "C", "read") and not blp("C", "S", "read")
assert blp("C", "S", "write") and not blp("S", "C", "write")
assert blp("S", "S", "read") and blp("S", "S", "write")
assert blp("U", "TS", "write"), "writing up is allowed (blind write)"
```

:::solution
```python
ORDER = ["U", "C", "S", "TS"]

def blp(subject, obj, op):
    s, o = ORDER.index(subject), ORDER.index(obj)
    if op == "read":
        return s >= o            # no read up
    if op == "write":
        return o >= s            # no write down
    raise ValueError(op)
```
An Unclassified subject writing into a Top Secret file is allowed: information flows upward,
which cannot leak anything. (Integrity is another matter: that is what Biba is for, and real
systems often combine both.)
:::
:::

:::exercise [medium] The Unix permission check
Write `unix_allowed(uid, gids, op, owner, group, mode)` implementing the four-step rule from
this lesson, for `op` in `"r"`, `"w"`, `"x"`. Root (`uid == 0`) may read and write anything and
may execute only if at least one `x` bit is set.

```python starter
def unix_allowed(uid, gids, op, owner, group, mode):
    pass
```

```python tests
A, B, C, G = 1001, 1002, 1003, 50
assert unix_allowed(A, {G}, "r", A, G, 0o640)
assert unix_allowed(A, {G}, "w", A, G, 0o640)
assert unix_allowed(B, {G}, "r", A, G, 0o640) and not unix_allowed(B, {G}, "w", A, G, 0o640)
assert not unix_allowed(C, {99}, "r", A, G, 0o640)
assert not unix_allowed(A, {G}, "r", A, G, 0o074), "owner class only, even if group allows"
assert unix_allowed(0, {0}, "w", A, G, 0o000)
assert not unix_allowed(0, {0}, "x", A, G, 0o644), "root needs some x bit to execute"
assert unix_allowed(0, {0}, "x", A, G, 0o744)
assert not unix_allowed(B, {G}, "r", A, G, 0o604), "group class chosen: no fall-through to other"
```

:::hint
Map the operation to a bit (4, 2, 1). Choose the class with `if`/`elif`/`else` and extract its
digit with a shift and `& 7`. Handle root first.
:::

:::solution
```python
def unix_allowed(uid, gids, op, owner, group, mode):
    bit = {"r": 4, "w": 2, "x": 1}[op]
    if uid == 0:
        return op != "x" or (mode & 0o111) != 0
    if uid == owner:
        digit = (mode >> 6) & 7
    elif group in gids:
        digit = (mode >> 3) & 7
    else:
        digit = mode & 7
    return (digit & bit) != 0
```
The last test is the mirror image of the worked example: `0o604` gives others read access, but
Bob is in the group, so the group digit (0) decides and Bob is denied. Administrators use this
deliberately to exclude a group from a file everyone else can read.
:::
:::

:::exercise [medium] Roles with inheritance and separation of duty
Write `effective_permissions(role, grants, parents)` returning the set of permissions of a role
including everything inherited from its ancestors (`parents` maps a role to a list of parent
roles; a hierarchy may have several parents but no cycles), and `assign(user_roles, new_role,
conflicts)` that returns the new set of roles, or raises `ValueError` if the user would hold
both roles of any pair in `conflicts` (a list of 2-tuples).

```python starter
def effective_permissions(role, grants, parents):
    pass

def assign(user_roles, new_role, conflicts):
    pass
```

```python tests
grants = {"student": {"view_own_marks"}, "lecturer": {"edit_marks", "view_course"},
          "head": {"approve_marks"}, "auditor": {"view_logs"}}
parents = {"head": ["lecturer", "auditor"], "lecturer": [], "auditor": [], "student": []}
assert effective_permissions("head", grants, parents) == {"approve_marks", "edit_marks", "view_course", "view_logs"}
assert effective_permissions("student", grants, parents) == {"view_own_marks"}
conflicts = [("lecturer", "student"), ("create_payment", "approve_payment")]
assert assign({"lecturer"}, "auditor", conflicts) == {"lecturer", "auditor"}
try:
    assign({"student"}, "lecturer", conflicts)
except ValueError:
    pass
else:
    raise AssertionError("separation of duty violated")
assert assign(set(), "student", conflicts) == {"student"}
```

:::hint
Recursion over `parents` collects inherited permissions. For conflicts, build the proposed set
first, then check whether any pair is a subset of it.
:::

:::solution
```python
def effective_permissions(role, grants, parents):
    perms = set(grants.get(role, set()))
    for parent in parents.get(role, []):
        perms |= effective_permissions(parent, grants, parents)
    return perms

def assign(user_roles, new_role, conflicts):
    proposed = set(user_roles) | {new_role}
    for a, b in conflicts:
        if a in proposed and b in proposed:
            raise ValueError(f"separation of duty: cannot hold both {a} and {b}")
    return proposed
```
The function returns a new set rather than modifying the caller's, so a rejected assignment
leaves no half-applied change. Real RBAC systems also check conflicts *dynamically* (a user may
hold both roles but not activate them in the same session), and treat "who may assign roles" as
access control in its own right, since whoever can assign roles can grant anything.
:::
:::

:::exercise [hard] A security lattice
A label is `(level, compartments)` with a level from `ORDER` and a `frozenset` of compartment
names. Write `dominates(a, b)`, `join(a, b)` (the least upper bound: the higher level and the
union of compartments) and `can_read(subject, obj)` / `can_write(subject, obj)` for
Bell–LaPadula with compartments.

```python starter
ORDER = ["U", "C", "S", "TS"]

def dominates(a, b):
    pass

def join(a, b):
    pass

def can_read(subject, obj):
    pass

def can_write(subject, obj):
    pass
```

```python tests
F = frozenset
s_crypto = ("S", F({"crypto"}))
ts_nuke = ("TS", F({"nuclear"}))
c_none = ("C", F())
assert dominates(s_crypto, c_none) and not dominates(c_none, s_crypto)
assert not dominates(ts_nuke, s_crypto) and not dominates(s_crypto, ts_nuke), "incomparable labels"
assert join(s_crypto, ts_nuke) == ("TS", F({"crypto", "nuclear"}))
assert join(c_none, c_none) == c_none
assert can_read(("TS", F({"crypto", "nuclear"})), s_crypto)
assert not can_read(ts_nuke, s_crypto), "a higher level is not enough without the compartment"
assert can_write(c_none, s_crypto) and not can_write(s_crypto, c_none)
```

:::hint
`dominates` needs both the level comparison and `a[1] >= b[1]` (superset). Reading needs the
subject to dominate the object; writing needs the object to dominate the subject.
:::

:::solution
```python
ORDER = ["U", "C", "S", "TS"]

def dominates(a, b):
    return ORDER.index(a[0]) >= ORDER.index(b[0]) and a[1] >= b[1]

def join(a, b):
    level = max(a[0], b[0], key=ORDER.index)
    return (level, a[1] | b[1])

def can_read(subject, obj):
    return dominates(subject, obj)

def can_write(subject, obj):
    return dominates(obj, subject)
```
A Top Secret `{nuclear}` analyst cannot read a Secret `{crypto}` document: compartments
enforce **need to know** independently of rank. The two labels are *incomparable*, which is why
the structure is a lattice rather than a line. `join` gives the label a document must carry when
it combines information from both sources.
:::
:::

:::exercise [hard] Capabilities with attenuation and revocation
Build a tiny capability system for a key-value store.

* `Store()` holds data. `store.root_cap()` returns a `Cap` with rights `{"read", "write"}`.
* `cap.get(key)` needs `read`; `cap.put(key, value)` needs `write`; otherwise raise
  `PermissionError`.
* `cap.attenuate(rights)` returns a *new* `Cap` with the given rights, which must be a subset
  of the original's (else `ValueError`).
* `cap.revoke()` disables this capability **and every capability derived from it**; using a
  revoked capability raises `PermissionError`.

```python starter
class Store:
    pass

class Cap:
    pass
```

```python tests
s = Store()
admin = s.root_cap()
admin.put("motd", "hello")
reader = admin.attenuate({"read"})
assert reader.get("motd") == "hello"
try:
    reader.put("motd", "pwned")
except PermissionError:
    pass
else:
    raise AssertionError("read-only capability must not write")
try:
    reader.attenuate({"read", "write"})
except ValueError:
    pass
else:
    raise AssertionError("cannot amplify rights")
guest = reader.attenuate({"read"})
reader.revoke()
for c in (reader, guest):
    try:
        c.get("motd")
    except PermissionError:
        pass
    else:
        raise AssertionError("revocation must cover derived capabilities")
assert admin.get("motd") == "hello", "revoking a child leaves the parent working"
```

:::hint
Give each `Cap` a reference to the store, its rights, a `revoked` flag and a reference to its
parent. A capability is usable only if neither it nor any ancestor is revoked: walk up the
parent chain in a helper `_check(right)`.
:::

:::solution
```python
class Store:
    def __init__(self):
        self._data = {}

    def root_cap(self):
        return Cap(self, {"read", "write"}, parent=None)

class Cap:
    def __init__(self, store, rights, parent):
        self._store = store
        self._rights = frozenset(rights)
        self._parent = parent
        self._revoked = False

    def _alive(self):
        cap = self
        while cap is not None:
            if cap._revoked:
                return False
            cap = cap._parent
        return True

    def _check(self, right):
        if not self._alive():
            raise PermissionError("capability revoked")
        if right not in self._rights:
            raise PermissionError(f"capability lacks {right!r}")

    def get(self, key):
        self._check("read")
        return self._store._data[key]

    def put(self, key, value):
        self._check("write")
        self._store._data[key] = value

    def attenuate(self, rights):
        rights = frozenset(rights)
        if not rights <= self._rights:
            raise ValueError("cannot add rights by attenuation")
        return Cap(self._store, rights, parent=self)

    def revoke(self):
        self._revoked = True
```
**Attenuation** lets you delegate *less* than you hold: hand a read-only capability to a
reporting component, which then cannot corrupt the data even if it is compromised (least
privilege by construction). The parent chain implements revocation, the classic difficulty with
capabilities: copies are easy to hand out and hard to take back. Here, every capability derived
from `reader` dies with it. (Python cannot make the underscored attributes truly unforgeable;
languages and systems built around capabilities enforce that, which is what makes them
capabilities rather than conventions.)
:::
:::

:::summary
- Access control is enforced by a **reference monitor** that must mediate every access, resist tampering and be small enough to verify. The policy is an **access-control matrix**, stored by column (**ACLs**) or by row (**capabilities**).
- **Unix permissions** (DAC): owner, group and other, `rwx` each; the kernel uses **exactly one** class; root bypasses read and write; **setuid** programs run as their owner and must be minimal.
- **MAC** enforces system-wide rules: **Bell–LaPadula** (no read up, no write down) for confidentiality, **Biba** (no read down, no write up) for integrity; labels with compartments form a **lattice**.
- **RBAC** grants permissions to roles, with hierarchies and **separation of duty**; **ABAC** decides on attributes. Always check the actual **object** against the user: missing object-level checks cause **IDOR**, the commonest web access-control bug. Centralise checks and deny by default.
- A **confused deputy** misuses its own **ambient authority** for a caller; capabilities, or checking the caller's rights, prevent it.
- **Isolation** limits the damage of a compromise: processes and virtual memory, **privilege separation**, **system-call filters**, containers (shared kernel), virtual machines and browser sandboxes. Design with **least privilege** and assume each component may be breached.
:::
