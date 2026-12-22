---
title: "Thinking like an attacker: threat models"
minutes: 75
objectives:
  - "State the security goals of a system precisely (confidentiality, integrity, availability and their relatives) and separate policy from mechanism"
  - "Describe an adversary by their goals, capabilities and resources, and identify a system's assets, trust boundaries and attack surface"
  - "Use STRIDE on a data-flow diagram and build attack trees, computing the cheapest attack in code"
  - "Rank threats by risk and choose mitigations using the classic principles of secure design"
---

A university builds a web portal where lecturers enter marks and students read them. The
project manager asks you one question: "Is it secure?" You cannot answer, and not because
you lack skill. The question is incomplete. Secure against *whom*? A curious student who
changes a number in the address bar? A lecturer who wants to quietly raise a friend's mark?
A criminal gang selling student records? A power cut during exam week? Each needs different
defences, and no system can afford all of them at maximum strength. Security engineers start
every job by turning "is it secure?" into a precise list of what must be protected, from
whom, and how much that protection is worth. That list is a **threat model**, and writing one
is the first outcome of this module. Everything else (memory safety, web bugs, passwords,
access control) is a mitigation for some line of it.

## Security goals: what exactly are we protecting?

A **security property** says what must stay true even when someone is trying to make it
false. Three properties are so common that they have a name, the **CIA triad**:

| Goal | Meaning | Violated when... |
|---|---|---|
| **Confidentiality** | information is disclosed only to those allowed to see it | a student reads another student's marks |
| **Integrity** | information and systems are changed only in allowed ways | a mark is altered without the lecturer's approval |
| **Availability** | the system works when legitimate users need it | the portal is down on results day |

Several relatives come up so often that you should know them too:

* **Authenticity**: a message or user really is who or what it claims to be.
* **Accountability** (or **auditability**): actions can be traced to whoever performed them.
* **Non-repudiation**: a person cannot later deny an action they performed, such as
  approving a payment.
* **Privacy**: individuals control how information about them is collected and used. It
  overlaps with confidentiality but is about people, not just data.

The goals often pull against each other. Encrypting a disk improves confidentiality but
hurts availability if the key is lost. Detailed logs improve accountability but are a new
store of personal data to keep confidential.

Two more words keep your thinking clean. A **security policy** states what is and is not
allowed ("only the lecturer of a course may change its marks"). A **security mechanism** is
a technical means of enforcing a policy (a login page, a permission check, an encrypted
column). Many failures happen because a mechanism exists but enforces the wrong policy, or
because nobody wrote the policy down, so nobody could check the mechanism against it.

:::definition Threat, vulnerability, attack, risk
* A **threat** is a potential cause of harm: someone or something that could violate a
  security goal.
* A **vulnerability** is a weakness that a threat could exploit, such as a missing check
  or a buffer overflow.
* An **attack** (or **exploit**) is an actual attempt to use a vulnerability.
* **Risk** combines how likely a harm is with how bad it would be.
:::

## Adversaries, assets and the trusted computing base

A threat model has three ingredients.

**Assets** are what you care about: data (marks, passwords, personal records), services
(the portal staying up), and less obvious things such as reputation, compute power (which
criminals steal to mine cryptocurrency) and the trust users place in you.

The **adversary** (or **attacker**) is described by three things:

1. **Goals**: what they want. Money, revenge, curiosity, espionage, disruption.
2. **Capabilities**: what they can do. Can they send network packets to the server? Read
   traffic on the campus Wi-Fi? Log in as an ordinary student? Touch the server physically?
   Run code on a lecturer's laptop?
3. **Resources**: how much time, money and skill they will spend. A bored student and a
   state intelligence agency differ by many orders of magnitude.

Writing capabilities down precisely is the heart of the exercise. In the networking module
(net-250) you met a network where anyone on the path can see and alter packets. Security
researchers formalise this as the **Dolev–Yao attacker**: someone who controls the network
completely (reads, drops, replays, injects messages) but cannot break the cryptography. It is
a deliberately strong assumption, and designing against it is why protocols like TLS work
even on hostile Wi-Fi.

Finally, every system trusts *something*. The **trusted computing base (TCB)** is the set of
hardware, software and people whose correct behaviour the security policy depends on. If any
part of the TCB is compromised, the guarantees are gone. For the marks portal, the TCB
includes the operating system, the database, the web framework, the code that checks
permissions, and the administrators. A central design goal is to keep the TCB **small**,
because small things can be reviewed and tested, and big things hide bugs.

:::note An assumption is a promise you cannot check later
"We assume the database administrators are honest" is a legitimate line in a threat model.
Writing it down is what makes it useful: everyone can see the assumption, argue about it,
and notice when it stops being true (for example, when the database moves to a contractor).
Unwritten assumptions are where breaches live.
:::

## Attack surface, trust boundaries and STRIDE

The **attack surface** is the set of all points where an adversary can try to enter data
into, or extract data from, the system: open network ports, web forms, file uploads, APIs,
configuration files, USB ports, the help-desk telephone line. Shrinking the attack surface
(closing ports, removing unused features, not parsing formats you do not need) is one of the
cheapest and most effective defences.

To find the attack surface systematically, draw a **data-flow diagram (DFD)**: the external
**entities** (people, other systems), **processes** (your code), **data stores** (databases,
files) and the **data flows** between them. Then draw **trust boundaries**: lines where the
level of trust changes, such as between the internet and your server, or between the web
application and the database. Every data flow that crosses a trust boundary is a place where
input must be checked and output must be protected.

```text
                 trust boundary: internet | server
                             :
 [Student browser] --login, view marks--> (Web app) --SQL--> [[Marks DB]]
                             :               ^   |
 [Lecturer browser] --enter marks--------->  |   +--events--> [[Audit log]]
                             :               |
                             :          (Email service) <-- notifications
```

To decide *what could go wrong* at each element, use **STRIDE**, a checklist devised at
Microsoft by Loren Kohnfelder and Praerit Garg in 1999. Each letter names a class of threat
and the goal it violates:

| Threat | Violates | Example in the marks portal |
|---|---|---|
| **S**poofing | authenticity | logging in as a lecturer with a guessed password |
| **T**ampering | integrity | changing a mark in transit or in the database |
| **R**epudiation | non-repudiation | a lecturer denies changing a mark, and there is no log |
| **I**nformation disclosure | confidentiality | marks visible by changing `?student=1001` to `1002` |
| **D**enial of service | availability | flooding the login page on results day |
| **E**levation of privilege | authorisation | a student reaching the lecturer's "edit marks" page |

Not every threat applies to every kind of element. The usual rule of thumb, called
**STRIDE-per-element**, is:

| Element | Relevant threats |
|---|---|
| External entity | S, R |
| Process | S, T, R, I, D, E |
| Data store | T, I, D, and R if the store is a log |
| Data flow | T, I, D |

You walk every element of the diagram, write down each relevant threat, and ask "is this
handled, and how?". Here is the walk in code, so you can see how mechanical (and therefore
how thorough) it is:

```python run
RULES = {"entity": "SR", "process": "STRIDE", "store": "TID", "flow": "TID"}
NAMES = {"S": "Spoofing", "T": "Tampering", "R": "Repudiation",
         "I": "Information disclosure", "D": "Denial of service",
         "E": "Elevation of privilege"}

elements = [
    ("Student browser", "entity"),
    ("Web app", "process"),
    ("Marks DB", "store"),
    ("Audit log", "store-log"),
    ("browser -> web app (marks request)", "flow"),
]

total = 0
for name, kind in elements:
    letters = RULES["store"] + "R" if kind == "store-log" else RULES[kind]
    print(f"{name}:")
    for letter in letters:
        print(f"    {letter}  {NAMES[letter]}")
        total += 1
print("Threats to consider:", total)
```

Five elements already give 17 questions. A real system has dozens of elements and produces
a long list. That is the point: a checklist finds threats that brainstorming forgets, and the
list becomes the backlog of security work.

:::example Threat-modelling the marks portal
**Problem.** Write a short threat model for the marks portal and choose the three threats
to fix first.

**Plan.** Follow the standard four questions used by threat modellers (from Adam Shostack's
book *Threat Modeling: Designing for Security*): What are we working on? What can go wrong?
What are we going to do about it? Did we do a good job?

**Solution.**

1. *What are we working on?* The DFD above. Assets: marks (integrity matters most: a forged
   degree is worse than a leaked mark), personal data (confidentiality), the portal on
   results day (availability). Adversaries: students (can log in as themselves, moderate
   skill, strong motive around exams), outsiders on the internet (can reach the login page),
   a dishonest lecturer (can log in with edit rights for their own courses).
2. *What can go wrong?* Walking STRIDE gives, among others:
   * S: a student phishes a lecturer's password and edits marks.
   * I: the marks page trusts the `student` parameter, so any student reads anyone's marks.
   * E: the "edit" page checks that you are logged in but not that you teach that course.
   * R: mark changes are not logged, so a dishonest edit cannot be traced.
   * D: the login page has no rate limit and falls over on results morning.
3. *What are we going to do?* Fix the two **authorisation** bugs (I and E) first: they need
   no skill to exploit and lead straight to the most valuable asset. Then add an
   append-only audit log of every mark change (R), which also deters the dishonest
   lecturer. Then require a second factor for lecturers (S). Rate limiting (D) comes next.
4. *Did we do a good job?* Write a test for each threat ("a student requesting another
   student's marks gets 403"), and repeat the model whenever the design changes.

**Check.** Every asset has at least one threat listed against it, every flow crossing the
internet boundary has been considered, and each chosen fix maps to a named threat.
:::

## Attack trees: the attacker's options, organised

STRIDE tells you *what kinds* of thing can go wrong. An **attack tree**, introduced by Bruce
Schneier in 1999, shows *how* an attacker could reach one specific goal. The root is the
attacker's goal; its children are ways to achieve it. A node is either:

* an **OR** node: achieving *any one* child achieves the node; or
* an **AND** node: the attacker must achieve *all* the children.

The leaves are concrete steps, which you can label with an estimated cost, required skill,
or probability of success. Then simple rules propagate the labels upward. For cost:

$$
\text{cost}(\text{OR}) = \min_i \text{cost}(c_i), \qquad
\text{cost}(\text{AND}) = \sum_i \text{cost}(c_i).
$$

A rational attacker takes the cheapest path, so the root's cost estimates how much a
determined attacker must spend. It also tells you where to invest: strengthening a branch
that is not on the cheapest path changes nothing.

```python run
def leaf(name, cost):
    return {"name": name, "cost": cost}

def OR(name, *kids):
    return {"name": name, "type": "OR", "kids": kids}

def AND(name, *kids):
    return {"name": name, "type": "AND", "kids": kids}

def cheapest(node):
    """Return (cost, list of leaf steps) for the cheapest way to reach node."""
    if "cost" in node:
        return node["cost"], [node["name"]]
    results = [cheapest(k) for k in node["kids"]]
    if node["type"] == "OR":
        return min(results, key=lambda r: r[0])
    total = sum(c for c, _ in results)
    steps = [s for _, path in results for s in path]
    return total, steps

open_safe = OR("Open the safe",
    leaf("Pick the lock", 30_000),
    leaf("Cut it open", 10_000),
    AND("Learn the combination",
        leaf("Find it written down", 75_000),
        leaf("Get into the office", 5_000)),
    AND("Eavesdrop on the combination",
        leaf("Listen to a conversation", 20_000),
        leaf("Get the owner to say it", 40_000)),
    leaf("Bribe the owner", 20_000))

cost, steps = cheapest(open_safe)
print("Cheapest attack costs", cost)
print("Steps:", steps)
```

This is adapted from Schneier's original example of a physical safe. Cutting the safe
open at 10,000 is the cheapest attack, so buying a better lock (30,000 to pick) would be
wasted money; a thicker safe is what helps.

:::example Mitigating the cheapest path
**Problem.** An attacker wants to read the head of department's email. Their options:
phish the password (cost 300); guess it online (blocked after 5 tries; cost 5,000); steal
the laptop (break into the office, 2,000, AND bypass the disk login, 0 because the disk is
not encrypted); or bribe an IT administrator (10,000). Find the cheapest attack. Then the
department turns on two-factor login (phishing now also needs a real-time relay of the
code, cost 1,500, and online guessing also needs the code, cost 20,000) and encrypts the
laptop disk (bypassing the login now costs 50,000). What does the attacker do now?

**Plan.** Build the tree before and after; let `cheapest` do the arithmetic; compare.

**Solution.**

```python run
def leaf(name, cost): return {"name": name, "cost": cost}
def OR(name, *kids): return {"name": name, "type": "OR", "kids": kids}
def AND(name, *kids): return {"name": name, "type": "AND", "kids": kids}

def cheapest(node):
    if "cost" in node:
        return node["cost"], [node["name"]]
    results = [cheapest(k) for k in node["kids"]]
    if node["type"] == "OR":
        return min(results, key=lambda r: r[0])
    return sum(c for c, _ in results), [s for _, p in results for s in p]

before = OR("Read the email",
    leaf("Phish password", 300),
    leaf("Guess password online", 5_000),
    AND("Steal laptop", leaf("Break into office", 2_000), leaf("Bypass disk login", 0)),
    leaf("Bribe IT admin", 10_000))

after = OR("Read the email",
    AND("Phish", leaf("Phish password", 300), leaf("Relay code in real time", 1_500)),
    AND("Guess", leaf("Guess password online", 5_000), leaf("Obtain code", 20_000)),
    AND("Steal laptop", leaf("Break into office", 2_000), leaf("Bypass disk login", 50_000)),
    leaf("Bribe IT admin", 10_000))

for label, tree in [("before", before), ("after", after)]:
    print(label, cheapest(tree))
```

1. Before: phishing costs 300 and is the cheapest path.
2. After: phishing with a relayed code costs 1,800; stealing the laptop costs 52,000;
   guessing costs 25,000; bribery costs 10,000. The cheapest is still phishing, at 1,800.
3. The mitigations raised the attacker's cost six-fold, but the weakest link remains the
   human being phished. The next useful step is phishing-resistant login (security keys or
   passkeys, lesson 5), which removes that branch, leaving bribery at 10,000.

**Check.** Each AND sum and OR minimum can be done by hand: $300 + 1500 = 1800 < 10000 <
25000 < 52000$. The code agrees.
:::

Costs are not the only label. You can label leaves with a probability of success and
combine them (AND multiplies probabilities of independent steps; OR, if the attacker tries
every option, succeeds unless all fail: $1 - \prod_i (1 - p_i)$), or with a Boolean "needs
insider access", to ask which attacks an outsider can carry out at all. You will do this
in the exercises.

## Risk, mitigations and defence in depth

A threat model of a real system lists far more threats than you can fix this month, so you
must rank them. The simplest useful scheme scores each threat's **likelihood** and **impact**
on a scale of 1 to 5 and multiplies:

$$\text{risk} = \text{likelihood} \times \text{impact}.$$

The numbers are rough judgements, not measurements, and that is fine: their job is to start
an argument about priorities among people who know the system. Once ranked, each threat gets
one of four responses:

| Response | Meaning | Example |
|---|---|---|
| **Mitigate** | reduce likelihood or impact with a control | add an authorisation check |
| **Avoid** | remove the feature that creates the risk | stop storing card numbers at all |
| **Transfer** | make someone else bear it | use a payment provider; buy insurance |
| **Accept** | live with it, consciously and in writing | a small internal tool with no sensitive data |

Controls themselves come in three kinds: **prevent** (stop the attack), **detect** (notice it
happening, such as alerts on unusual logins) and **respond** (limit the damage and recover:
backups, incident plans, revocable keys). Prevention always fails eventually, so mature
designs have all three.

This leads to **defence in depth**: several independent layers, so that one failure does not
mean total compromise. A web application might validate input, use parameterised queries,
run as a low-privilege database user, keep the database on a separate network, encrypt
backups, and alert on unusual queries. An attacker must now defeat several unrelated
mechanisms. The layers must really be *independent*: three checks that all trust the same
corrupted value are one layer, not three.

```python run
threats = [
    # (threat, likelihood 1-5, impact 1-5)
    ("Student reads others' marks via URL parameter", 5, 4),
    ("Lecturer password phished", 3, 5),
    ("No audit log of mark changes", 3, 3),
    ("Login page flooded on results day", 2, 3),
    ("Database server stolen from machine room", 1, 5),
]
ranked = sorted(threats, key=lambda t: t[1] * t[2], reverse=True)
for name, likelihood, impact in ranked:
    print(f"{likelihood * impact:>3}  {name}")
```

## Principles of secure design

In 1975 Jerome Saltzer and Michael Schroeder published *The Protection of Information in
Computer Systems*, which listed design principles that are still the best short guide to
building systems that are hard to attack. Here they are, with a modern reading of each:

1. **Economy of mechanism.** Keep security mechanisms small and simple so they can be
   checked. A 200-line permission checker can be reviewed; permission logic sprinkled
   across 300 files cannot.
2. **Fail-safe defaults.** Base access on permission, not exclusion: the default answer is
   "no". A new page with no rule attached should be inaccessible, not public.
3. **Complete mediation.** Check every access to every object, every time. Caching "this
   user was allowed" is how revoked users keep their access.
4. **Open design.** Security should not depend on the design being secret. This echoes
   **Kerckhoffs's principle** from 1883 cryptography: a system should stay secure even if
   everything about it except the key is public. Secret designs leak; keys can be changed.
5. **Separation of privilege.** Require more than one condition (or person) for sensitive
   actions: two keys for a bank vault, two people to approve a large payment.
6. **Least privilege.** Give every program and person only the rights they need, for only as
   long as they need them. A web server does not need to write its own code files.
7. **Least common mechanism.** Minimise mechanisms shared between users, because each shared
   thing is a channel between them (shared temporary directories and shared caches have
   leaked data many times).
8. **Psychological acceptability.** If security is hard to use, people work around it.
   Passwords that must change monthly end in `Spring2026!`, `Summer2026!`...

Two later additions are just as important. **Assume breach**: design as if an attacker is
already inside one component, which pushes you to isolate components (lesson 6). And **secure
by default**: the safe configuration is the one you get without doing anything.

:::example Applying the principles to one design decision
**Problem.** The portal's developers propose: "Each page checks a hidden form field
`role=student` or `role=lecturer` to decide what to show." Critique it using the principles.

**Plan.** Identify where the trust decision is made and who controls the data it uses.

**Solution.**

1. The role comes from the **client**, which sits across the trust boundary. A student can
   change the hidden field to `lecturer` with the browser's developer tools. This is a
   spoofing and elevation-of-privilege threat.
2. It violates *complete mediation*: the server never checks the real role.
3. It violates *economy of mechanism* if every page re-implements the check.
4. Fix: the role is stored on the server, looked up from the authenticated session, and a
   single function `require_role(session, "lecturer")` is called by every lecturer page,
   with *fail-safe default* (pages without a declared role deny access).

**Check.** Ask "what can the adversary control?" The student controls everything their
browser sends. After the fix, the only thing they control is which page they request, and
the decision depends on server-side data they cannot change.
:::

:::warning Common mistakes
1. **"Secure" without "against whom".** A threat model with no adversary is a wish list.
   Always state capabilities: what can they send, see, touch?
2. **Trusting the client.** Anything that arrives over the network (hidden fields, cookies,
   headers, JavaScript checks) can be forged. Client-side checks are for convenience only.
3. **Security through obscurity as the only layer.** Hiding the admin page at an odd URL is
   fine as an *extra* layer, but it is not access control.
4. **Fixing the wrong branch.** Strengthening an expensive attack path while a cheap one
   stays open changes nothing. Compute the cheapest path.
5. **Modelling once.** A threat model is a living document. Repeat it when the design,
   the data or the adversary changes.
6. **Forgetting availability and accountability.** Teams focus on confidentiality and forget
   that "nobody can use it" and "nobody can prove what happened" are also failures.
:::

:::quiz Quick check
- q: "A ransomware attack encrypts a hospital's patient records so staff cannot read them. Which goal is violated most directly?"
  options: ["Confidentiality", "Integrity", "Availability", "Non-repudiation"]
  answer: C
  solution: |
    1. The records still exist and nobody necessarily read them, so confidentiality is not the main loss.
    2. The staff can no longer use the data when they need it: that is **availability**.
    3. Integrity is arguably touched (the data was transformed), but the harm the hospital feels is that the records are unusable, so C is the best answer. Non-repudiation is about denying actions and is unrelated.
- q: "In STRIDE-per-element, which threats apply to a data flow?"
  options: ["Spoofing and repudiation", "Tampering, information disclosure and denial of service", "All six", "Elevation of privilege only"]
  answer: B
  solution: |
    1. A data flow is data in transit, such as a request crossing the network.
    2. It can be altered (**T**ampering), read (**I**nformation disclosure) or blocked (**D**enial of service).
    3. Spoofing and repudiation concern actors (A), only processes face all six (C), and a flow has no privileges to elevate (D).
- q: "An attack tree's root is an OR node with children costing 400, an AND of (100, 250), and 900. What is the cheapest attack?"
  options: ["100", "350", "400", "1650"]
  answer: B
  solution: |
    1. The AND node costs the sum of its children: 100 + 250 = 350.
    2. The OR root takes the minimum of 400, 350 and 900: **350**.
    3. A forgets that an AND needs both steps; C ignores the AND branch; D adds everything, as if the root were an AND.
- q: "Which of these follow the principle of fail-safe defaults? Select all that apply."
  type: multi
  options: ["A firewall that blocks all ports except those explicitly allowed", "A file upload page that rejects only file types on a list of known-dangerous extensions", "A new API endpoint that returns 403 until someone attaches a permission rule to it", "A door lock that stays unlocked when its battery runs out"]
  answer: [A, C]
  solution: |
    1. A is an allow-list: the default is deny. Fail-safe.
    2. B is a deny-list: anything not listed (a new dangerous type, a renamed file) is allowed by default. Not fail-safe.
    3. C denies until permission is granted. Fail-safe.
    4. D fails open: when the mechanism fails, access is granted. (For fire exits that is a deliberate safety trade-off, but it is not fail-safe in the security sense.)
:::

## Exercises

:::exercise [easy] Which goal was violated?
For each incident, decide which goal of the CIA triad is *most directly* violated and
fill in the dictionary with `"C"`, `"I"` or `"A"`.

1. `"leak"`: a misconfigured storage bucket lets anyone download customer addresses.
2. `"flood"`: a botnet sends so much traffic that an online shop cannot take orders.
3. `"forge"`: an attacker changes the bank account number on an unpaid invoice.
4. `"spy"`: a laptop's microphone is secretly switched on to record meetings.
5. `"wipe"`: a disgruntled employee deletes the only copy of the backups.

```python starter
answers = {
    "leak": "",
    "flood": "",
    "forge": "",
    "spy": "",
    "wipe": "",
}
```

```python tests
assert set(answers) == {"leak", "flood", "forge", "spy", "wipe"}, "keep all five keys"
assert answers["leak"] == "C", "leak: who can now read the data?"
assert answers["flood"] == "A", "flood: can customers use the shop?"
assert answers["forge"] == "I", "forge: data was changed without permission"
assert answers["spy"] == "C", "spy: private conversations are disclosed"
assert answers["wipe"] == "A", "wipe: the data can no longer be used"
```

:::solution
```python
answers = {"leak": "C", "flood": "A", "forge": "I", "spy": "C", "wipe": "A"}
```
Leaking and spying disclose information (confidentiality). Flooding and deleting stop
legitimate use (availability); deleting is also an integrity failure, but the harm felt is
that the data is gone. Changing an account number is an unauthorised modification, the
textbook integrity violation, and a very common fraud.
:::
:::

:::exercise [easy] Name the STRIDE category
Give the STRIDE letter for each threat to an online banking app.

1. `"replay"`: an attacker captures a "pay 50" request and sends it again to change the
   amount field to 5000.
2. `"deny"`: a customer claims they never made a transfer, and the bank cannot show otherwise.
3. `"admin"`: a bug lets ordinary customers call the "freeze account" function.
4. `"fake_site"`: a look-alike website collects customers' passwords so the attacker can log in as them.
5. `"error_page"`: an error page shows the full database connection string.

```python starter
answers = {"replay": "", "deny": "", "admin": "", "fake_site": "", "error_page": ""}
```

```python tests
assert answers["replay"] == "T", "replay: the request was modified in transit"
assert answers["deny"] == "R", "deny: that is repudiation"
assert answers["admin"] == "E", "admin: gaining rights you should not have"
assert answers["fake_site"] == "S", "fake_site: the goal is to pretend to be the customer"
assert answers["error_page"] == "I", "error_page: a secret is disclosed"
```

:::solution
```python
answers = {"replay": "T", "deny": "R", "admin": "E", "fake_site": "S", "error_page": "I"}
```
The replayed and altered request is tampering with a data flow (it also enables spoofing,
but the defining act is modifying the message; message authentication codes, which you will
meet in the cryptography module, prevent it). The missing audit trail is repudiation.
Calling a privileged function is elevation of privilege. Phishing passwords exists to
impersonate the customer: spoofing. Leaking the connection string is information
disclosure.
:::
:::

:::exercise [medium] The cheapest attack
Attack trees are given as nested tuples: a leaf is `("leaf", name, cost)`, an inner node is
`("OR", name, [children])` or `("AND", name, [children])`. Write `cheapest(node)` that returns
the minimum total cost of reaching the node. Then write `cheapest_steps(node)` that returns
the sorted list of leaf names on one cheapest path (if two options tie, any one is fine; the
tests avoid ties).

```python starter
def cheapest(node):
    pass

def cheapest_steps(node):
    pass
```

```python tests
t = ("OR", "root", [
        ("leaf", "a", 50),
        ("AND", "both", [("leaf", "b", 10), ("leaf", "c", 15)]),
        ("leaf", "d", 30)])
assert cheapest(t) == 25, f"expected 25, got {cheapest(t)}"
assert cheapest_steps(t) == ["b", "c"], cheapest_steps(t)
assert cheapest(("leaf", "x", 7)) == 7
deep = ("AND", "r", [("OR", "o", [("leaf", "p", 5), ("leaf", "q", 3)]),
                     ("AND", "a2", [("leaf", "s", 1), ("leaf", "u", 2)])])
assert cheapest(deep) == 6, cheapest(deep)
assert cheapest_steps(deep) == ["q", "s", "u"], cheapest_steps(deep)
```

:::hint
Use recursion with one case per node type. For the steps, return the steps of the cheapest
child for OR and the concatenation of all children's steps for AND; sort at the very end.
:::

:::solution
```python
def _best(node):
    kind = node[0]
    if kind == "leaf":
        return node[2], [node[1]]
    results = [_best(child) for child in node[2]]
    if kind == "OR":
        return min(results, key=lambda r: r[0])
    return sum(c for c, _ in results), [s for _, steps in results for s in steps]

def cheapest(node):
    return _best(node)[0]

def cheapest_steps(node):
    return sorted(_best(node)[1])
```
One helper computes both the cost and the path, so the two public functions cannot
disagree. OR picks the child with the smallest cost; AND pays for every child and needs all
their steps.
:::
:::

:::exercise [medium] A risk register
Write `top_risks(threats, k)` where each threat is a dictionary with keys `name`,
`likelihood`, `impact` (1 to 5) and `fix_cost` (days of work). Return the names of the `k`
threats with the highest risk score (likelihood × impact). Break ties by the *cheaper* fix
first, and if that ties too, by name alphabetically.

```python starter
def top_risks(threats, k):
    pass
```

```python tests
ts = [
    {"name": "sql injection", "likelihood": 4, "impact": 5, "fix_cost": 2},
    {"name": "weak hashing", "likelihood": 2, "impact": 5, "fix_cost": 3},
    {"name": "no rate limit", "likelihood": 5, "impact": 2, "fix_cost": 1},
    {"name": "idor", "likelihood": 5, "impact": 4, "fix_cost": 1},
    {"name": "old tls", "likelihood": 2, "impact": 3, "fix_cost": 1},
]
assert top_risks(ts, 2) == ["idor", "sql injection"], top_risks(ts, 2)
assert top_risks(ts, 4) == ["idor", "sql injection", "no rate limit", "weak hashing"], top_risks(ts, 4)
assert top_risks(ts, 0) == []
assert top_risks([], 3) == []
```

:::hint
`sorted` accepts a key that returns a tuple; tuples compare element by element. To sort the
score in *descending* order but the cost in *ascending* order, negate the score.
:::

:::solution
```python
def top_risks(threats, k):
    ranked = sorted(threats, key=lambda t: (-t["likelihood"] * t["impact"],
                                            t["fix_cost"], t["name"]))
    return [t["name"] for t in ranked[:k]]
```
`idor` and `sql injection` both score 20, and the cheaper fix (1 day) goes first: when risks
are equal, cheap fixes buy the most safety per day. `no rate limit` and `weak hashing` both
score 10; again the cheaper fix wins the tie.
:::
:::

:::exercise [hard] Probabilities and the best mitigation
Now leaves carry a probability of success: `("leaf", name, p)`. Assume independent steps and
an attacker who tries every option, so an AND node succeeds with the product of its
children's probabilities and an OR node with $1 - \prod_i (1 - p_i)$.

1. Write `success(node)` returning the probability of reaching the node.
2. Write `best_mitigation(node)`: for each leaf, imagine a mitigation that makes that leaf
   impossible ($p = 0$); return the name of the leaf whose mitigation lowers the root's
   probability the most (ties broken alphabetically).

```python starter
def success(node):
    pass

def best_mitigation(node):
    pass
```

```python tests
import math
t = ("OR", "root", [
        ("leaf", "phish", 0.3),
        ("AND", "steal", [("leaf", "break in", 0.5), ("leaf", "no disk crypto", 0.9)]),
        ("leaf", "bribe", 0.05)])
expected = 1 - (1 - 0.3) * (1 - 0.45) * (1 - 0.05)
assert math.isclose(success(t), expected), (success(t), expected)
assert best_mitigation(t) == "break in", best_mitigation(t)
t2 = ("AND", "r", [("leaf", "x", 0.9), ("OR", "o", [("leaf", "y", 0.5), ("leaf", "z", 0.5)])])
assert math.isclose(success(t2), 0.9 * 0.75)
assert best_mitigation(t2) == "x", best_mitigation(t2)
```

:::hint
Write a helper that computes `success` with one leaf's probability replaced by 0 (pass the
name to override). Collect all leaf names with a small recursive function, then take the
`min` over leaves of the resulting root probability, using `(probability, name)` as the key
so ties go alphabetically.
:::

:::solution
```python
import math

def _success(node, zero=None):
    kind = node[0]
    if kind == "leaf":
        return 0.0 if node[1] == zero else node[2]
    probs = [_success(c, zero) for c in node[2]]
    if kind == "AND":
        return math.prod(probs)
    return 1 - math.prod(1 - p for p in probs)

def success(node):
    return _success(node)

def _leaves(node):
    if node[0] == "leaf":
        return [node[1]]
    return [name for c in node[2] for name in _leaves(c)]

def best_mitigation(node):
    return min(_leaves(node), key=lambda name: (_success(node, zero=name), name))
```
In the first tree, removing "phish" leaves $1 - 0.55 \times 0.95 = 0.4775$, while removing
either step of the AND branch leaves $1 - 0.7 \times 0.95 = 0.335$. Both AND steps tie, and
the alphabetical tie-break picks "break in". In the second tree "x" is a step every attack
needs (a **single point of failure** for the attacker), so blocking it drops the root to 0.
Finding such choke points is the most valuable output of an attack tree.
:::
:::

:::exercise [hard] Threats at trust boundaries
A data-flow diagram is given as a dictionary `elements` mapping each name to `(kind, zone)`,
where kind is `"entity"`, `"process"`, `"store"` or `"log"` and zone is a trust zone such as
`"internet"` or `"server"`, plus a list of `flows`, each `(source, destination, label)`.

Write `stride_report(elements, flows)` that returns a dictionary mapping each element name,
and each flow **label** for flows whose endpoints are in *different* zones, to a string of
STRIDE letters in the order `STRIDE`. Use the STRIDE-per-element rules: entity `SR`, process
`STRIDE`, store `TID`, log `TRID`, crossing flow `TID`. Flows inside one zone are omitted.

```python starter
def stride_report(elements, flows):
    pass
```

```python tests
elements = {
    "Student": ("entity", "internet"),
    "Web app": ("process", "server"),
    "Marks DB": ("store", "server"),
    "Audit log": ("log", "server"),
}
flows = [
    ("Student", "Web app", "marks request"),
    ("Web app", "Student", "marks page"),
    ("Web app", "Marks DB", "SQL query"),
    ("Web app", "Audit log", "audit event"),
]
r = stride_report(elements, flows)
assert r["Student"] == "SR", r
assert r["Web app"] == "STRIDE", r
assert r["Marks DB"] == "TID", r
assert r["Audit log"] == "TRID", r
assert r["marks request"] == "TID" and r["marks page"] == "TID", r
assert "SQL query" not in r and "audit event" not in r, "flows inside one zone are omitted"
assert len(r) == 6, r
```

:::solution
```python
RULES = {"entity": "SR", "process": "STRIDE", "store": "TID", "log": "TRID"}

def stride_report(elements, flows):
    report = {name: RULES[kind] for name, (kind, zone) in elements.items()}
    for src, dst, label in flows:
        if elements[src][1] != elements[dst][1]:
            report[label] = "TID"
    return report
```
The rules table makes the policy data rather than code, which is economy of mechanism in
miniature: to change the rules you edit one dictionary. Only flows that cross a trust
boundary are reported, because that is where an attacker can reach the data. (A stricter
model would also consider flows inside the server zone, under the "assume breach" principle;
try adding a flag for that.)
:::
:::

:::summary
- Security is always relative to a **threat model**: the **assets** to protect, the **adversary**'s goals, capabilities and resources, and the **assumptions** (including the **trusted computing base**) you rely on.
- The core goals are **confidentiality**, **integrity** and **availability**, with authenticity, accountability, non-repudiation and privacy close behind. Keep **policy** (what is allowed) separate from **mechanism** (how it is enforced).
- Draw a **data-flow diagram** with **trust boundaries**; every flow crossing a boundary is attack surface. Walk it with **STRIDE**: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege.
- **Attack trees** organise the attacker's options: OR takes the minimum cost, AND the sum. Fix the cheapest path and the choke points; strengthening other branches is wasted effort.
- Rank threats by **likelihood × impact**, then mitigate, avoid, transfer or accept them. Combine prevention, detection and response in **defence in depth**.
- Saltzer and Schroeder's principles still guide design: economy of mechanism, **fail-safe defaults**, **complete mediation**, open design, separation of privilege, **least privilege**, least common mechanism and psychological acceptability. Never trust the client.
:::
