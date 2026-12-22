---
title: "Parsing"
minutes: 95
objectives:
  - "Compute FIRST and FOLLOW sets, build an LL(1) parsing table, and run a table-driven predictive parser"
  - "Explain shift-reduce parsing, build LR(0) item sets and SLR(1) tables, and diagnose shift-reduce and reduce-reduce conflicts"
  - "Resolve ambiguity with precedence declarations and explain the dangling else"
  - "Write a recursive-descent parser for MiniC that produces an AST and precise error messages"
---

For thirty years, almost every major compiler parsed with tables produced by a parser generator
such as yacc or bison. Then the big ones walked away. GCC replaced its generated C++ parser with a
hand-written one in the mid-2000s; Clang was hand-written from the start; Python 3.9 replaced its
LL(1) parser with a new one based on parsing expression grammars. Yet every one of these teams
understands parser generators thoroughly, because the theory tells you what a grammar can and
cannot express, why a parser gets stuck, and how to make a hand-written parser predictable. In
pl-290 you wrote recursive-descent parsers by instinct. In this lesson you learn the theory under
them, build two parser generators of your own (one top-down, one bottom-up), and then write the
MiniC parser by hand with your eyes open.

## Two ways to build a tree

A **context-free grammar** (theory-280, lesson 6) is a set of rules such as $E \to E + T$. A
**derivation** starts from the start symbol and replaces one **nonterminal** at a time by the
right-hand side of one of its rules, until only **terminals** (tokens) remain. A parser does this
backwards: given the tokens, it finds a derivation, and builds the tree that records it.

There are two strategies, named after the derivation each one finds.

| | Top-down (LL) | Bottom-up (LR) |
|---|---|---|
| Builds the tree | from the root down, predicting each rule before reading its tokens | from the leaves up, recognising each rule after reading its tokens |
| Finds a | **L**eftmost derivation, reading **L**eft to right | **R**ightmost derivation in reverse, reading **L**eft to right |
| Written by hand as | recursive descent (one function per nonterminal) | rarely; generated as tables |
| Left recursion ($E \to E + T$) | forbidden: loops forever | fine, even preferred |
| Typical tools | ANTLR, hand-written parsers | yacc, bison, Menhir |

The number in **LL(1)** or **LR(1)** is the **lookahead**: how many upcoming tokens the parser may
look at to decide what to do. One token is enough for most programming-language constructs.

## Top-down parsing: FIRST, FOLLOW and the LL(1) table

A recursive-descent function for nonterminal $A$ must decide *which rule of $A$* to use by looking
at the next token. That decision needs two sets, both computed from the grammar alone.

* **FIRST($\alpha$)** is the set of terminals that can begin a string derived from the sequence
  $\alpha$, plus $\varepsilon$ if $\alpha$ can derive the empty string. For example, every
  expression begins with `(` or `id`.
* **FOLLOW($A$)** is the set of terminals that can come immediately after $A$ in some derivation,
  plus `$` (end of input) if $A$ can end the program. It matters when $A$ can be empty: if the
  next token cannot start $A$ but can follow it, choose the empty rule.

The **LL(1) table** says, for each nonterminal $A$ and lookahead token $a$, which rule to use:
put rule $A \to \alpha$ in entry $[A, a]$ for every $a$ in FIRST($\alpha$), and, if $\alpha$ can
be empty, for every $a$ in FOLLOW($A$). If any entry gets two rules, the grammar is **not
LL(1)**: one token of lookahead cannot decide.

Both sets are computed by **fixed-point iteration**: start with empty sets and keep applying the
rules until nothing grows, the same shape as the T-diagram exercise of lesson 1 and the dataflow
analyses of lessons 7 and 8. The program below computes them for the expression grammar with left
recursion removed (the loops of pl-290's parser, written as rules), builds the table, and parses
with an explicit stack instead of recursion.

```python run
# Grammar for expressions without left recursion
G = {
    "E":  [["T", "E'"]],
    "E'": [["+", "T", "E'"], []],              # [] is the empty production, epsilon
    "T":  [["F", "T'"]],
    "T'": [["*", "F", "T'"], []],
    "F":  [["(", "E", ")"], ["id"]],
}
START = "E"
EPS = "ε"

def first_of(seq, FIRST):
    """FIRST of a sequence of symbols: what its strings can start with (EPS if it can be empty)."""
    out = set()
    for sym in seq:
        f = FIRST[sym] if sym in FIRST else {sym}      # a terminal starts with itself
        out |= f - {EPS}
        if EPS not in f:
            return out
    return out | {EPS}

def first_sets(G):
    FIRST = {A: set() for A in G}
    changed = True
    while changed:                                     # grow the sets to a fixed point
        changed = False
        for A, prods in G.items():
            for p in prods:
                new = first_of(p, FIRST)
                if not new <= FIRST[A]:
                    FIRST[A] |= new; changed = True
    return FIRST

def follow_sets(G, FIRST, start):
    FOLLOW = {A: set() for A in G}
    FOLLOW[start].add("$")                             # $ marks the end of the input
    changed = True
    while changed:
        changed = False
        for A, prods in G.items():
            for p in prods:
                for i, B in enumerate(p):
                    if B not in G: continue
                    rest = first_of(p[i + 1:], FIRST)  # what can follow B inside this rule
                    new = (rest - {EPS}) | (FOLLOW[A] if EPS in rest else set())
                    if not new <= FOLLOW[B]:
                        FOLLOW[B] |= new; changed = True
    return FOLLOW

def ll1_table(G, start):
    FIRST = first_sets(G); FOLLOW = follow_sets(G, FIRST, start)
    table, conflicts = {}, []
    for A, prods in G.items():
        for p in prods:
            f = first_of(p, FIRST)
            for a in (f - {EPS}) | (FOLLOW[A] if EPS in f else set()):
                if (A, a) in table: conflicts.append((A, a))
                table[A, a] = p
    return table, conflicts, FIRST, FOLLOW

def ll1_parse(tokens, G, table, start):
    """Table-driven predictive parsing with an explicit stack. Returns the rules used."""
    tokens = tokens + ["$"]
    stack, pos, used = ["$", start], 0, []
    while stack:
        top, look = stack.pop(), tokens[pos]
        if top not in G:                               # a terminal (or $): must match
            if top != look:
                raise SyntaxError(f"expected {top!r} but found {look!r}")
            pos += 1
        else:
            if (top, look) not in table:
                expected = sorted(a for (A, a) in table if A == top)
                raise SyntaxError(f"unexpected {look!r}; expected one of {expected}")
            prod = table[top, look]
            used.append(f"{top} -> {' '.join(prod) or EPS}")
            stack.extend(reversed(prod))               # leftmost symbol on top
    return used

table, conflicts, FIRST, FOLLOW = ll1_table(G, START)
for A in G:
    print(f"FIRST({A}) = {sorted(FIRST[A])}   FOLLOW({A}) = {sorted(FOLLOW[A])}")
print("conflicts:", conflicts)
for step in ll1_parse(["id", "+", "id", "*", "id"], G, table, START):
    print("  ", step)
try:
    ll1_parse(["id", "+", "*"], G, table, START)
except SyntaxError as e:
    print("SyntaxError:", e)
```

The list of rules used is a leftmost derivation of `id + id * id`, in order. The error message
comes for free from the table: the expected tokens are exactly the columns with an entry in the
current row. That is the strength of LL(1): it is predictable, fast and easy to debug, and a
recursive-descent parser is just this table spread over one function per nonterminal.

Two grammar transformations make grammars LL(1) when they are not:

* **Removing left recursion.** $A \to A\alpha \mid \beta$ (an $A$ is a $\beta$ followed by any
  number of $\alpha$s) becomes $A \to \beta A'$, $A' \to \alpha A' \mid \varepsilon$. That is how
  `E` and `E'` above came from $E \to E + T \mid T$.
* **Left factoring.** $S \to \texttt{if } E \texttt{ then } S \mid \texttt{if } E \texttt{ then }
  S \texttt{ else } S$ shares a prefix, so one token cannot choose. Factor it out:
  $S \to \texttt{if } E \texttt{ then } S\ S'$, $S' \to \texttt{else } S \mid \varepsilon$.

:::example FIRST and FOLLOW by hand
**Problem.** For the grammar above, compute FIRST(T') and FOLLOW(T'), and explain the table entry
for `T'` on lookahead `+`.

**Plan.** Apply the definitions; the program's output is the check.

**Solution.**

1. **FIRST(T').** The rule `T' -> * F T'` starts with the terminal `*`. The rule `T' -> ε` can be
   empty. So FIRST(T') = { `*`, ε }.
2. **FOLLOW(T').** `T'` appears at the end of `T -> F T'`, so everything in FOLLOW(T) is in
   FOLLOW(T'). And `T` appears in `E -> T E'` followed by `E'`: FIRST(E') = { `+`, ε }, so `+` is
   in FOLLOW(T), and since `E'` can be empty, FOLLOW(E) is in FOLLOW(T) too. FOLLOW(E) = { `$`,
   `)` } (end of input, and the `)` in `F -> ( E )`). So FOLLOW(T') = { `+`, `)`, `$` }.
3. **Entry [T', +].** `+` is not in FIRST(`* F T'`), but `T' -> ε` can be empty and `+` is in
   FOLLOW(T'). So the parser chooses `T' -> ε`: on seeing `+`, the multiplications are finished.

**Check.** The program prints FIRST(T') = ['*', 'ε'] and FOLLOW(T') = ['$', ')', '+'], and the
derivation of `id + id * id` uses `T' -> ε` exactly when the next token is `+` or `$`.
:::

## Bottom-up parsing: shift, reduce and LR items

A bottom-up parser keeps a **stack** of grammar symbols and has two moves. **Shift** pushes the
next token. **Reduce** sees that the top of the stack matches the right-hand side of a rule, pops
it, and pushes the rule's left-hand side. The parse succeeds when the stack holds just the start
symbol and the input is used up. Here is `id + id * id` with the left-recursive grammar
$E \to E + T \mid T$, $T \to T * F \mid F$, $F \to (E) \mid \texttt{id}$:

| Stack | Input | Action |
|---|---|---|
| | `id + id * id $` | shift |
| `id` | `+ id * id $` | reduce F → id |
| `F` | `+ id * id $` | reduce T → F |
| `T` | `+ id * id $` | reduce E → T |
| `E` | `+ id * id $` | shift |
| `E +` | `id * id $` | shift, then reduce F → id, then T → F |
| `E + T` | `* id $` | **shift** (not reduce E → E + T!) |
| `E + T *` | `id $` | shift, then reduce F → id |
| `E + T * F` | `$` | reduce T → T * F |
| `E + T` | `$` | reduce E → E + T |
| `E` | `$` | accept |

The hard decision is in bold: with `E + T` on the stack and `*` next, reducing would compute the
addition first, which is wrong. How does the parser know? It tracks where it is inside the rules
using **LR(0) items**: a rule with a dot marking how much of it has been seen, such as
$T \to T \cdot * F$ ("I have seen a `T`; a `*` would continue this rule"). The parser's states
are *sets* of items, and they are built exactly as the subset construction of lesson 2 built DFA
states:

* **Closure.** If an item has the dot before a nonterminal $B$, the parser might be at the start
  of any $B$ rule, so add $B \to \cdot\,\gamma$ for each rule of $B$, repeatedly.
* **Goto.** From a set of items, on symbol $X$, move the dot over $X$ in every item where $X$
  comes next, then take the closure.

The states and goto moves form a DFA, the **LR(0) automaton**, which recognises the stacks that can
lead to a successful parse. The parser keeps the stack as a stack of *states* of this DFA.

The **SLR(1)** ("simple LR") table is then: in a state with an item $A \to \alpha \cdot a \beta$
(terminal $a$ next), **shift** on $a$; with a completed item $A \to \alpha\,\cdot$, **reduce** by
that rule on every lookahead in FOLLOW($A$). If one entry gets two actions, the grammar has a
**conflict**: **shift-reduce** (shift or reduce?) or **reduce-reduce** (which rule?).

```python run
# ---- an SLR(1) parser generator ----
EPS = "ε"
def first_of(seq, FIRST):
    out = set()
    for sym in seq:
        f = FIRST[sym] if sym in FIRST else {sym}
        out |= f - {EPS}
        if EPS not in f: return out
    return out | {EPS}
def first_follow(G, start):
    FIRST = {A: set() for A in G}; FOLLOW = {A: set() for A in G}; FOLLOW[start].add("$")
    changed = True
    while changed:
        changed = False
        for A, prods in G.items():
            for p in prods:
                new = first_of(p, FIRST)
                if not new <= FIRST[A]: FIRST[A] |= new; changed = True
                for i, B in enumerate(p):
                    if B in G:
                        rest = first_of(p[i + 1:], FIRST)
                        new = (rest - {EPS}) | (FOLLOW[A] if EPS in rest else set())
                        if not new <= FOLLOW[B]: FOLLOW[B] |= new; changed = True
    return FIRST, FOLLOW

def slr_tables(G, start, prec=None):
    """Build LR(0) item sets, then SLR(1) ACTION and GOTO tables.
    An item (A, k, i) means: in rule number k of A, the dot is before symbol i."""
    G = {"S'": [[start]], **G}                          # augmented grammar
    _, FOLLOW = first_follow(G, "S'")
    def closure(items):
        items, work = set(items), list(items)
        while work:
            A, k, i = work.pop()
            prod = G[A][k]
            if i < len(prod) and prod[i] in G:         # dot before a nonterminal B:
                B = prod[i]
                for k2 in range(len(G[B])):             #   we might be starting any B rule
                    if (B, k2, 0) not in items:
                        items.add((B, k2, 0)); work.append((B, k2, 0))
        return frozenset(items)
    def goto(items, X):
        return closure({(A, k, i + 1) for A, k, i in items
                        if i < len(G[A][k]) and G[A][k][i] == X})
    states = [closure({("S'", 0, 0)})]
    ACTION, GOTO, conflicts = {}, {}, []
    def rule_prec(A, k):                                # a rule's precedence: its last operator's
        ops = [x for x in G[A][k] if prec and x in prec]
        return prec[ops[-1]] if ops else None
    def set_action(s, a, act):
        old = ACTION.get((s, a))
        if old is None or old == act:
            ACTION[s, a] = act; return
        shift, red = (old, act) if old[0] == "shift" else (act, old)
        if shift[0] == "shift" and red[0] == "reduce" and prec and a in prec and rule_prec(*red[1:]):
            (pt, assoc), (pr, _) = prec[a], rule_prec(*red[1:])
            ACTION[s, a] = shift if pt > pr or (pt == pr and assoc == "right") else red
        else:
            conflicts.append((s, a, old, act))          # keep the old action, report the clash
    work = [0]
    while work:
        s = work.pop()
        symbols = {G[A][k][i] for A, k, i in states[s] if i < len(G[A][k])}
        for X in sorted(symbols):
            t = goto(states[s], X)
            if t not in states:
                states.append(t); work.append(len(states) - 1)
            j = states.index(t)
            if X in G: GOTO[s, X] = j
            else: set_action(s, X, ("shift", j))
        for A, k, i in states[s]:
            if i == len(G[A][k]):                       # dot at the end: reduce
                if A == "S'":
                    set_action(s, "$", ("accept",))
                else:
                    for a in FOLLOW[A]:
                        set_action(s, a, ("reduce", A, k))
    return G, states, ACTION, GOTO, conflicts

def lr_parse(tokens, tables):
    """The shift-reduce driver: a stack of states, and a stack of trees."""
    G, states, ACTION, GOTO, _ = tables
    tokens = tokens + ["$"]
    stack, trees, pos = [0], [], 0
    while True:
        s, a = stack[-1], tokens[pos]
        act = ACTION.get((s, a))
        if act is None:
            expected = sorted(b for (t, b) in ACTION if t == s)
            raise SyntaxError(f"unexpected {a!r}; expected one of {expected}")
        if act[0] == "shift":
            stack.append(act[1]); trees.append(a); pos += 1
        elif act[0] == "reduce":
            _, A, k = act
            n = len(G[A][k])
            kids = trees[len(trees) - n:] if n else []
            del stack[len(stack) - n:]; del trees[len(trees) - n:]
            trees.append((A, *kids))
            stack.append(GOTO[stack[-1], A])
        else:
            return trees[0]

G = {"E": [["E", "+", "T"], ["T"]],                     # left recursion is fine for LR
     "T": [["T", "*", "F"], ["F"]],
     "F": [["(", "E", ")"], ["id"]]}
tables = slr_tables(G, "E")
print("LR(0) states:", len(tables[1]), " conflicts:", tables[4])
print(lr_parse(["id", "+", "id", "*", "id"], tables))
try:
    lr_parse(["id", "+", ")"], tables)
except SyntaxError as e:
    print("SyntaxError:", e)

# an ambiguous grammar: conflicts, then resolved by precedence declarations as in yacc
AMB = {"E": [["E", "+", "E"], ["E", "*", "E"], ["id"]]}
print("ambiguous grammar conflicts:", len(slr_tables(AMB, "E")[4]))
PREC = {"+": (1, "left"), "*": (2, "left")}
amb = slr_tables(AMB, "E", PREC)
print("with precedence:", len(amb[4]), "conflicts;", lr_parse(["id", "+", "id", "*", "id", "+", "id"], amb))

# the dangling else: S -> if c then S | if c then S else S | x
IFS = {"S": [["if", "c", "then", "S"], ["if", "c", "then", "S", "else", "S"], ["x"]]}
for s_, a, old, new in slr_tables(IFS, "S")[4]:
    print(f"state {s_}, next token {a!r}: {old} or {new}?")
```

Three results are worth studying.

1. **The left-recursive grammar works directly**, with 12 states and no conflicts, and the tree
   groups `id + (id * id)` correctly. Bottom-up parsing does not mind left recursion; in fact it
   prefers it, because a left-recursive list reduces as it goes, while a right-recursive one piles
   up the whole list on the stack first.
2. **The ambiguous grammar** $E \to E + E \mid E * E \mid \texttt{id}$ has 4 conflicts: in
   $E + E\,\cdot$ with `*` next, should the parser reduce (addition first) or shift (multiplication
   first)? Instead of rewriting the grammar, yacc and bison let you declare **precedence** and
   **associativity**: compare the precedence of the rule (its last operator) with that of the
   lookahead token; shift if the token binds tighter, reduce if the rule does, and on a tie, reduce
   for left-associative operators and shift for right-associative ones. The result groups
   `((id + (id * id)) + id)`, exactly as precedence climbing did in pl-290.
3. **The dangling else.** In `if c then if c then x else x`, which `if` owns the `else`? With
   `if c then S` on the stack and `else` next, the parser can reduce (the inner `if` is finished,
   so the `else` belongs to the outer one) or shift (the `else` belongs to the inner one). Every
   C-like language chooses the inner one, which is what shifting does, so the usual "fix" is to let
   the generator's default, shift, win, and to silence the warning.

:::example Tracing the LR driver
**Problem.** Explain the error message for `id + )`: why does the parser expect exactly `(` and
`id`?

**Plan.** Follow the driver: which state is on top of the stack when `)` arrives?

**Solution.**

1. `id` is shifted and reduced to `F`, then `T`, then `E` (on lookahead `+`, which is in FOLLOW of
   each). Then `+` is shifted.
2. The state reached by shifting `+` after `E` contains the item $E \to E + \cdot\, T$. Its
   closure adds $T \to \cdot\, T * F$, $T \to \cdot\, F$, $F \to \cdot\,(E)$ and
   $F \to \cdot\,\texttt{id}$.
3. The only items with a terminal after the dot are $F \to \cdot\,(E)$ and $F \to \cdot\,\texttt{id}$,
   so ACTION has entries only for `(` and `id`. On `)` there is no entry: error, with exactly those
   two tokens as the expected set.

**Check.** The program prints `unexpected ')'; expected one of ['(', 'id']`. LR parsers detect an
error at the first token that cannot continue any valid program, the earliest point possible.
:::

The power of the different methods forms a hierarchy. Every LL(1) grammar is LR(1), but not
conversely. **SLR(1)** uses FOLLOW sets to decide reductions, which is sometimes too coarse.
**LR(1)** carries a precise lookahead in every item, and handles every deterministic context-free
language, at the cost of many more states. **LALR(1)**, used by yacc and bison, merges LR(1) states
with the same items, getting nearly LR(1)'s power with SLR's table size. For grammars that are
ambiguous or need unbounded lookahead, there are general methods (Earley, **GLR**) that follow all
possibilities at once, and **parsing expression grammars** (PEGs), used by Python 3.9 onwards, which
try alternatives in order and memoise results.

## The MiniC parser: recursive descent by hand

Why, then, do production compilers write their parsers by hand? Generators detect grammar problems
and guarantee linear time, but hand-written parsers win on three things that matter to users and
maintainers: **error messages** tailored to each situation ("expected ';' after return value"),
**error recovery** that finds several errors in one compile, and **flexibility** for the awkward
corners every real language has (C's `typedef` names, C++ templates, Python's soft keywords). The
theory above is what makes a hand-written parser predictable: a recursive-descent function is an
LL(1) table row, and you can check by hand that each `if` tests disjoint FIRST sets.

Here is the full parser for MiniC. Statements are parsed by recursive descent, choosing a rule by
the next token, one function per nonterminal; expressions use **precedence climbing** from
pl-290, which is equivalent to an operator-precedence grammar but needs no separate rule per level.
The grammar it implements is:

```text
program   → function*
function  → type NAME "(" [ type NAME ("," type NAME)* ] ")" block
block     → "{" statement* "}"
statement → type NAME [ "=" expr ] ";"            declaration
          | NAME "=" expr ";"                      assignment (needs 2 tokens of lookahead)
          | "if" "(" expr ")" statement [ "else" statement ]
          | "while" "(" expr ")" statement
          | "return" expr ";"
          | block
          | expr ";"
expr      → unary (binop unary)*                   binop precedence, loosest first:
unary     → ("-" | "!") unary | primary              ||   &&   == !=   < <= > >=   + -   * / %
primary   → NUM | "true" | "false" | NAME | NAME "(" [ expr ("," expr)* ] ")" | "(" expr ")"
type      → "int" | "bool"
```

```python run
import re

KEYWORDS = {"int", "bool", "if", "else", "while", "return", "true", "false"}
TOKEN_RE = re.compile(r"""
   (?P<ws>[ \t]+) | (?P<nl>\n) | (?P<comment>//[^\n]*)
 | (?P<num>\d+) | (?P<name>[A-Za-z_]\w*)
 | (?P<op>==|!=|<=|>=|&&|\|\||[-+*/%<>=!(){},;])
 | (?P<bad>.)""", re.VERBOSE)

def lex(src):
    toks, line = [], 1
    for m in TOKEN_RE.finditer(src):
        kind, text = m.lastgroup, m.group()
        if kind == "nl": line += 1
        elif kind in ("ws", "comment"): pass
        elif kind == "bad": raise SyntaxError(f"line {line}: unexpected character {text!r}")
        elif kind == "name" and text in KEYWORDS: toks.append((text, text, line))
        else: toks.append((kind, text, line))
    toks.append(("eof", "", line))
    return toks

BINARY = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
          "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}

class Parser:
    def __init__(self, src):
        self.toks, self.i = lex(src), 0
    def peek(self, k=0): return self.toks[self.i + k]
    def at(self, *texts): return self.peek()[1] in texts
    def next(self):
        tok = self.toks[self.i]; self.i += 1; return tok
    def expect(self, text):
        tok = self.next()
        if tok[1] != text:
            raise SyntaxError(f"line {tok[2]}: expected {text!r} but found {tok[1] or 'end of input'!r}")
        return tok
    def name(self):
        tok = self.next()
        if tok[0] != "name":
            raise SyntaxError(f"line {tok[2]}: expected a name but found {tok[1] or 'end of input'!r}")
        return tok[1]
    def type_(self):
        tok = self.next()
        if tok[0] not in ("int", "bool"):
            raise SyntaxError(f"line {tok[2]}: expected a type but found {tok[1]!r}")
        return tok[0]

    def program(self):
        funcs = []
        while self.peek()[0] != "eof":
            funcs.append(self.function())
        return funcs
    def function(self):
        rtype, name = self.type_(), self.name()
        self.expect("(")
        params = []
        if not self.at(")"):
            params.append((self.type_(), self.name()))
            while self.at(","):
                self.next(); params.append((self.type_(), self.name()))
        self.expect(")")
        return ("func", rtype, name, params, self.block())
    def block(self):
        self.expect("{")
        stmts = []
        while not self.at("}"):
            if self.peek()[0] == "eof": self.expect("}")
            stmts.append(self.statement())
        self.expect("}")
        return ("block", stmts)
    def statement(self):
        kind = self.peek()[0]
        if kind in ("int", "bool"):                      # FIRST(declaration) = {int, bool}
            t, n = self.type_(), self.name()
            init = None
            if self.at("="):
                self.next(); init = self.expr()
            self.expect(";")
            return ("decl", t, n, init)
        if kind == "name" and self.peek(1)[1] == "=":   # two tokens of lookahead
            n = self.name(); self.next(); e = self.expr(); self.expect(";")
            return ("assign", n, e)
        if kind == "if":
            self.next(); self.expect("("); c = self.expr(); self.expect(")")
            then = self.statement(); other = None
            if self.at("else"):                         # the dangling else: shift, i.e. take it
                self.next(); other = self.statement()
            return ("if", c, then, other)
        if kind == "while":
            self.next(); self.expect("("); c = self.expr(); self.expect(")")
            return ("while", c, self.statement())
        if kind == "return":
            self.next(); e = self.expr(); self.expect(";")
            return ("return", e)
        if self.at("{"):
            return self.block()
        e = self.expr(); self.expect(";")
        return ("expr", e)

    def expr(self, min_prec=1):                          # precedence climbing
        left = self.unary()
        while self.peek()[0] == "op" and BINARY.get(self.peek()[1], 0) >= min_prec:
            op = self.next()[1]
            left = ("bin", op, left, self.expr(BINARY[op] + 1))
        return left
    def unary(self):
        if self.at("-", "!"):
            return ("un", self.next()[1], self.unary())
        return self.primary()
    def primary(self):
        tok = self.next()
        if tok[0] == "num": return ("num", int(tok[1]))
        if tok[0] in ("true", "false"): return ("bool", tok[0] == "true")
        if tok[0] == "name":
            if self.at("("):
                self.next(); args = []
                if not self.at(")"):
                    args.append(self.expr())
                    while self.at(","):
                        self.next(); args.append(self.expr())
                self.expect(")")
                return ("call", tok[1], args)
            return ("var", tok[1])
        if tok[1] == "(":
            e = self.expr(); self.expect(")"); return e
        raise SyntaxError(f"line {tok[2]}: unexpected {tok[1] or 'end of input'!r}")

def parse(src):
    return Parser(src).program()

src = """int main() {
    int x = 2 + 3 * 4;
    if (x > 10 && !(x == 15)) x = x - 1; else { x = 0; }
    return x;
}"""
for stmt in parse(src)[0][4][1]:
    print(stmt)
for bad in ["int f() { return 1 }", "int f(int a,) { return a; }",
            "int f() {\n  if x > 1 return 2;\n}", "int f() { return (1 + 2; }"]:
    try:
        parse(bad)
    except SyntaxError as e:
        print(f"{bad!r:38} -> {e}")
```

The tree uses tuples whose first element names the node, the same style as pl-290's lists:
`("bin", "+", left, right)`, `("if", cond, then, else_or_None)`, `("func", return_type, name,
params, body)`. Every later lesson consumes exactly this shape.

Look at where the parser needs more than one token of lookahead: a statement starting with a name
is an assignment if the *second* token is `=` and an expression statement otherwise (such as a call
`f(x);`). Peeking two tokens ahead is LL(2) at that one point, which is trivial in recursive
descent and would need grammar surgery in an LL(1) generator. That flexibility is the whole case
for writing parsers by hand.

:::warning Common mistakes
1. **Left recursion in a recursive-descent parser.** `def expr(): left = expr(); ...` recurses
   forever without reading a token. Turn $E \to E + T$ into a loop (or remove the left recursion
   as above).
2. **Overlapping FIRST sets.** If two branches of a recursive-descent function can start with the
   same token, the first branch silently wins and the second is unreachable. Check FIRST sets
   when you write each `if`.
3. **Forgetting the empty case.** A nonterminal that can be empty must choose its empty rule on
   tokens in its FOLLOW set; testing only FIRST makes the parser reject valid programs such as an
   `if` without an `else` at the end of a block.
4. **Silencing conflicts without understanding them.** A generator's shift-reduce warning means
   the grammar is ambiguous or needs more lookahead. Shift is the right default for the dangling
   else and nowhere else by accident; give operators explicit precedence.
5. **Building a parse tree instead of an AST.** Keeping nodes for every grammar symbol (`E'`,
   `T'`, brackets) makes every later phase wade through noise. Build the AST directly in the
   parser's actions, as `Parser.expr` does.
:::

:::quiz Quick check
- q: "For the rules `A -> x A | ε`, with `A` always followed by `y` or the end of input, what is the LL(1) table entry for `A` on lookahead `y`?"
  options: ["`A -> x A`", "`A -> ε`", "Both: a conflict", "No entry: an error"]
  answer: B
  solution: |
    1. FIRST(`x A`) = {`x`}, so `A -> x A` goes only in the column for `x`.
    2. `A -> ε` can be empty, so it goes in every column of FOLLOW(A) = {`y`, `$`}.
    3. So the entry for `y` is **`A -> ε`**, and there is no conflict because the two sets do not overlap.
- q: "Which grammar features make a grammar fail to be LL(1)? Select all that apply."
  type: multi
  options: ["Left recursion, as in `E -> E + T | T`", "Two rules of one nonterminal starting with the same token", "Right recursion with left factoring, as in `L -> x L'` and `L' -> L | ε`", "Ambiguity"]
  answer: [A, B, D]
  solution: |
    1. A: with left recursion, FIRST(`E + T`) contains FIRST(`T`), so both rules land in the same table entries: a conflict.
    2. B: the shared first token puts both rules in one entry, which is why grammars are left-factored.
    3. C: this right-recursive, left-factored grammar is LL(1): `L'` chooses `L` on `x` and `ε` on its FOLLOW set.
    4. D: an ambiguous grammar is never LL(1) (or LR(1)), since a deterministic parser builds only one tree. So **A, B and D**.
- q: "In an LR parser for `E -> E + T | T`, `T -> T * F | F`, the stack holds `E + T` and the next token is `*`. What does the parser do?"
  options: ["Reduce by `E -> E + T`", "Shift `*`", "Reduce by `T -> F`", "Report an error"]
  answer: B
  solution: |
    1. The state contains the items $E \to E + T\,\cdot$ and $T \to T \cdot * F$.
    2. SLR reduces by `E -> E + T` only on FOLLOW(E) = {`+`, `)`, `$`}, which does not include `*`.
    3. The item $T \to T \cdot * F$ asks for a shift on `*`. So the parser **shifts**, and the multiplication is grouped first, as precedence requires.
- q: "Why do many production compilers use hand-written recursive-descent parsers rather than generated LR parsers?"
  options: ["Recursive descent can parse languages no LR parser can", "Hand-written parsers make tailored error messages, error recovery and awkward language corners easier", "LR parsers take exponential time", "Generated parsers cannot build syntax trees"]
  answer: B
  solution: |
    1. A is false in general: LR(1) is strictly more powerful than LL(1); hand-written parsers win through ad hoc lookahead and context, not raw power.
    2. C is false: LR parsing is linear time. D is false: generators run your code on each reduction to build any tree you like.
    3. The real reasons are diagnostics, recovery and flexibility: **B**.
:::

## Exercises

:::exercise [easy] FIRST of a sequence
Write `first_of(seq, FIRST)` that returns FIRST of a sequence of grammar symbols. `FIRST` maps each
nonterminal to its FIRST set (containing `"ε"` if it can be empty); any symbol not in `FIRST` is a
terminal. Include `"ε"` in the result only if every symbol of `seq` can be empty (so FIRST of the
empty sequence is `{"ε"}`).

```python starter
def first_of(seq, FIRST):
    # your code here
    pass
```

```python tests
F = {"A": {"a", "ε"}, "B": {"b"}, "C": {"ε", "c"}}
assert first_of([], F) == {"ε"}
assert first_of(["x", "A"], F) == {"x"}
assert first_of(["A", "B"], F) == {"a", "b"}
assert first_of(["A", "C"], F) == {"a", "c", "ε"}
assert first_of(["C", "A", "x", "B"], F) == {"c", "a", "x"}
```

:::solution
```python
def first_of(seq, FIRST):
    out = set()
    for sym in seq:
        f = FIRST.get(sym, {sym})          # a terminal begins with itself
        out |= f - {"ε"}
        if "ε" not in f:                   # this symbol cannot vanish: stop here
            return out
    return out | {"ε"}
```
Walk along the sequence collecting FIRST sets; stop at the first symbol that cannot be empty,
because nothing after it can come first. Only if we fall off the end can the whole sequence be
empty.
:::
:::

:::exercise [easy] Remove immediate left recursion
Write `remove_left_recursion(A, prods)` for the rules of one nonterminal `A`, each rule a list of
symbols. Split them into left-recursive rules `A -> A α` and the others `A -> β`, and return a
dictionary with `A: [β + [A'] for each β]` and `A': [α + [A'] for each α] + [[]]`, where `A'` is
the string `A + "'"`. If no rule is left-recursive, return `{A: prods}` unchanged.

```python starter
def remove_left_recursion(A, prods):
    # your code here
    pass
```

```python tests
r = remove_left_recursion("E", [["E", "+", "T"], ["E", "-", "T"], ["T"]])
assert r == {"E": [["T", "E'"]], "E'": [["+", "T", "E'"], ["-", "T", "E'"], []]}, r
r = remove_left_recursion("L", [["L", ",", "x"], ["x"], ["y"]])
assert r == {"L": [["x", "L'"], ["y", "L'"]], "L'": [[",", "x", "L'"], []]}
assert remove_left_recursion("F", [["(", "E", ")"], ["id"]]) == {"F": [["(", "E", ")"], ["id"]]}
```

:::solution
```python
def remove_left_recursion(A, prods):
    rec = [p[1:] for p in prods if p and p[0] == A]        # the alphas
    other = [p for p in prods if not p or p[0] != A]      # the betas
    if not rec:
        return {A: prods}
    A2 = A + "'"
    return {A: [beta + [A2] for beta in other],
            A2: [alpha + [A2] for alpha in rec] + [[]]}
```
`A -> A α | β` generates a `β` followed by any number of `α`s. The new rules say exactly that, but
from the left: first a `β`, then `A'`, which is zero or more `α`s. The tree's shape changes (the
`α`s now hang to the right), so a parser must rebuild left-associative operators in its actions,
which is what the `while` loop in recursive descent does.
:::
:::

:::exercise [medium] Which nonterminals can be empty?
A nonterminal is **nullable** if it can derive the empty string. Write `nullable(G)` returning the
set of nullable nonterminals of a grammar `G` (a dictionary from nonterminal to a list of rules).
A rule makes its left side nullable if every symbol on its right side is a nullable nonterminal
(so an empty rule does immediately). Iterate until nothing changes.

```python starter
def nullable(G):
    result = set()
    # your code here
    return result
```

```python tests
G1 = {"S": [["A", "B"]], "A": [["a"], []], "B": [["A", "A"]], "C": [["c", "A"]]}
assert nullable(G1) == {"S", "A", "B"}
G2 = {"E": [["T", "E'"]], "E'": [["+", "T", "E'"], []], "T": [["id"]]}
assert nullable(G2) == {"E'"}
G3 = {"X": [["Y"]], "Y": [["Z"]], "Z": [["X"], []]}
assert nullable(G3) == {"X", "Y", "Z"}
assert nullable({"P": [["P", "p"]]}) == set()
```

:::hint
`while changed:` loop over all rules; a rule's left side becomes nullable when
`all(sym in result for sym in rule)`. Terminals are never in `result`, so a rule containing one
never qualifies.
:::

:::solution
```python
def nullable(G):
    result = set()
    changed = True
    while changed:
        changed = False
        for A, prods in G.items():
            if A not in result and any(all(s in result for s in p) for p in prods):
                result.add(A); changed = True
    return result
```
`all` of an empty list is `True`, so empty rules count at once. The third grammar needs several
rounds: `Z` first (its empty rule), then `Y` (through `Z`), then `X` (through `Y`); how many rounds
depends on the order in which the loop visits them, but the final answer does not. This "repeat until stable" pattern computes the least fixed point:
we only add a nonterminal when a derivation of ε has been demonstrated.
:::
:::

:::exercise [medium] Is this grammar LL(1)?
Using the provided `first_follow`, write `is_ll1(G, start)` that returns `True` if the LL(1)
table of `G` has no conflicts. Build the table as in the lesson: rule `A -> α` goes in `[A, a]`
for every `a` in FIRST(α) minus ε, and also for every `a` in FOLLOW(A) if ε is in FIRST(α).

```python starter
EPS = "ε"
def first_of(seq, FIRST):
    out = set()
    for sym in seq:
        f = FIRST[sym] if sym in FIRST else {sym}
        out |= f - {EPS}
        if EPS not in f: return out
    return out | {EPS}
def first_follow(G, start):
    FIRST = {A: set() for A in G}; FOLLOW = {A: set() for A in G}; FOLLOW[start].add("$")
    changed = True
    while changed:
        changed = False
        for A, prods in G.items():
            for p in prods:
                new = first_of(p, FIRST)
                if not new <= FIRST[A]: FIRST[A] |= new; changed = True
                for i, B in enumerate(p):
                    if B in G:
                        rest = first_of(p[i + 1:], FIRST)
                        new = (rest - {EPS}) | (FOLLOW[A] if EPS in rest else set())
                        if not new <= FOLLOW[B]: FOLLOW[B] |= new; changed = True
    return FIRST, FOLLOW

def is_ll1(G, start):
    FIRST, FOLLOW = first_follow(G, start)
    # your code here
    pass
```

```python tests
EXPR = {"E": [["T", "E'"]], "E'": [["+", "T", "E'"], []], "T": [["F", "T'"]],
        "T'": [["*", "F", "T'"], []], "F": [["(", "E", ")"], ["id"]]}
assert is_ll1(EXPR, "E") is True
assert is_ll1({"E": [["E", "+", "id"], ["id"]]}, "E") is False, "left recursion"
assert is_ll1({"S": [["a", "S"], ["a"]]}, "S") is False, "needs left factoring"
assert is_ll1({"S": [["a", "S'"]], "S'": [["S"], []]}, "S") is True, "left factored"
# dangling else, factored: S' -> else S | ε conflicts on 'else'
IFS = {"S": [["if", "c", "S", "S'"], ["x"]], "S'": [["else", "S"], []]}
assert is_ll1(IFS, "S") is False
```

:::hint
Keep a dictionary `table` from `(A, a)` to a rule; if you are about to store a *different* rule
in an occupied entry, return `False`.
:::

:::solution
```python
EPS = "ε"
def first_of(seq, FIRST):
    out = set()
    for sym in seq:
        f = FIRST[sym] if sym in FIRST else {sym}
        out |= f - {EPS}
        if EPS not in f: return out
    return out | {EPS}
def first_follow(G, start):
    FIRST = {A: set() for A in G}; FOLLOW = {A: set() for A in G}; FOLLOW[start].add("$")
    changed = True
    while changed:
        changed = False
        for A, prods in G.items():
            for p in prods:
                new = first_of(p, FIRST)
                if not new <= FIRST[A]: FIRST[A] |= new; changed = True
                for i, B in enumerate(p):
                    if B in G:
                        rest = first_of(p[i + 1:], FIRST)
                        new = (rest - {EPS}) | (FOLLOW[A] if EPS in rest else set())
                        if not new <= FOLLOW[B]: FOLLOW[B] |= new; changed = True
    return FIRST, FOLLOW

def is_ll1(G, start):
    FIRST, FOLLOW = first_follow(G, start)
    table = {}
    for A, prods in G.items():
        for k, p in enumerate(prods):
            f = first_of(p, FIRST)
            for a in (f - {EPS}) | (FOLLOW[A] if EPS in f else set()):
                if table.get((A, a), k) != k:
                    return False
                table[A, a] = k
    return True
```
The dangling-else grammar fails because `else` is both in FIRST(`else S`) and in FOLLOW(S'), since
an `S` (and hence its `S'`) can be followed by the `else` of an enclosing `if`. A hand-written
parser resolves it by always taking the `else` when it sees one, exactly as the MiniC parser does;
an LL(1) generator would let you pick that rule explicitly.
:::
:::

:::exercise [hard] Build the LR(0) automaton
Write `closure(items, G)` and `goto(items, X, G)` for LR(0) items `(A, k, i)` (rule number `k` of
`A`, dot before symbol `i`), returning `frozenset`s. The provided `lr0_states` uses them to build
every state of the automaton from the augmented start item. The expression grammar must give 12
states, as in the lesson.

```python starter
def closure(items, G):
    # your code here
    pass

def goto(items, X, G):
    # your code here
    pass

def lr0_states(G, start):
    G = {"S'": [[start]], **G}
    states, work = [closure({("S'", 0, 0)}, G)], [0]
    while work:
        s = states[work.pop()]
        for X in {G[A][k][i] for A, k, i in s if i < len(G[A][k])}:
            t = goto(s, X, G)
            if t not in states:
                states.append(t); work.append(len(states) - 1)
    return states
```

```python tests
EXPR = {"E": [["E", "+", "T"], ["T"]], "T": [["T", "*", "F"], ["F"]],
        "F": [["(", "E", ")"], ["id"]]}
G = {"S'": [["E"]], **EXPR}
c = closure({("S'", 0, 0)}, G)
assert isinstance(c, frozenset)
assert c == {("S'", 0, 0), ("E", 0, 0), ("E", 1, 0), ("T", 0, 0), ("T", 1, 0),
             ("F", 0, 0), ("F", 1, 0)}, sorted(c)
assert goto(c, "id", G) == {("F", 1, 1)}
assert goto(c, "E", G) == {("S'", 0, 1), ("E", 0, 1)}
assert goto(c, "+", G) == frozenset()
assert len(lr0_states(EXPR, "E")) == 12
assert len(lr0_states({"S": [["(", "S", ")"], ["x"]]}, "S")) == 6
```

:::hint
`closure`: a worklist. For each item whose dot is before a nonterminal `B` (a key of `G`), add
`(B, k2, 0)` for every rule `k2` of `B`, if new. `goto`: advance the dot in every item where the
symbol after the dot is `X`, then return the closure of that set.
:::

:::solution
```python
def closure(items, G):
    items, work = set(items), list(items)
    while work:
        A, k, i = work.pop()
        rule = G[A][k]
        if i < len(rule) and rule[i] in G:
            B = rule[i]
            for k2 in range(len(G[B])):
                if (B, k2, 0) not in items:
                    items.add((B, k2, 0)); work.append((B, k2, 0))
    return frozenset(items)

def goto(items, X, G):
    moved = {(A, k, i + 1) for A, k, i in items if i < len(G[A][k]) and G[A][k][i] == X}
    return closure(moved, G)

def lr0_states(G, start):
    G = {"S'": [[start]], **G}
    states, work = [closure({("S'", 0, 0)}, G)], [0]
    while work:
        s = states[work.pop()]
        for X in {G[A][k][i] for A, k, i in s if i < len(G[A][k])}:
            t = goto(s, X, G)
            if t not in states:
                states.append(t); work.append(len(states) - 1)
    return states
```
Compare this with the subset construction of lesson 2: `closure` plays the part of the ε-closure
(entering a nonterminal is like an ε-move into its rules) and `goto` plays the part of `move`
followed by closure. The LR(0) automaton *is* a DFA, built by the same algorithm, over the
alphabet of grammar symbols. For `S -> ( S ) | x` the six states are: the start, after `(`, after
`x`, after `S` at the top, after `( S`, and after `( S )`.
:::
:::

:::exercise [hard] Panic-mode error recovery
A compiler that stops at the first syntax error makes you recompile once per mistake. In
**panic-mode recovery**, after an error the parser skips tokens until a **synchronising token**
(here `;`), then carries on. Write `parse_all(tokens)` for a list of statements of the form
`NAME = operand (+ operand)* ;`, where an operand is a name (letters) or a number (digits). Return
`(good, errors)`: `good` is the list of names assigned by correct statements, in order; `errors` is
a list of the token indices where errors were detected (one per bad statement). After an error,
skip up to and including the next `;`.

```python starter
def parse_all(tokens):
    good, errors, i = [], [], 0
    # your code here
    return good, errors
```

```python tests
def toks(s): return s.split()
assert parse_all(toks("x = 1 ; y = x + 2 ;")) == (["x", "y"], [])
assert parse_all(toks("x = 1 ; y = = 2 ; z = 3 ;")) == (["x", "z"], [6])
assert parse_all(toks("x = + 1 ; 5 = y ; z = a + b + 7 ; w = 2")) == (["z"], [2, 5, 20])
assert parse_all(toks("a = b c ; d = e ;")) == (["d"], [3])
assert parse_all([]) == ([], [])
```

:::hint
Write a helper that parses one statement starting at index `i` and either returns the index after
its `;` or raises an exception carrying the index of the offending token (use `len(tokens)` when
the input ends early). In the main loop, on an exception, record the index and skip forward to just
after the next `;` (or to the end).
:::

:::solution
```python
def parse_all(tokens):
    good, errors, i = [], [], 0
    class Fail(Exception):
        pass
    def tok(j):
        return tokens[j] if j < len(tokens) else None
    def operand(j):
        t = tok(j)
        if t is None or not (t.isalpha() or t.isdigit()):
            raise Fail(j)
        return j + 1
    def statement(j):
        if tok(j) is None or not tok(j).isalpha(): raise Fail(j)
        if tok(j + 1) != "=": raise Fail(j + 1)
        k = operand(j + 2)
        while tok(k) == "+":
            k = operand(k + 1)
        if tok(k) != ";": raise Fail(k)
        return k + 1
    while i < len(tokens):
        try:
            nxt = statement(i)
            good.append(tokens[i]); i = nxt
        except Fail as f:
            errors.append(f.args[0])
            j = f.args[0]
            while j < len(tokens) and tokens[j] != ";":
                j += 1
            i = j + 1                        # resume after the synchronising ';'
    return good, errors
```
The error index is where the parser *noticed* the problem, not necessarily where the mistake is:
in `a = b c ;` the missing `+` is detected at `c`. Synchronising on `;` works because statements
end there; real parsers also synchronise on `}` and on keywords that start statements, and
suppress errors until a few tokens have been accepted, so that one mistake does not cause a
cascade of bogus reports. In the third test, `5 = y` fails at its first token (index 5), and the last statement,
`w = 2` with no `;`, fails at index 20, the end of the input.
:::
:::

:::summary
- Parsers find a derivation of the token stream: **top-down (LL)** parsers predict rules from the
  root, **bottom-up (LR)** parsers recognise rules from the leaves by **shifting** and
  **reducing**.
- **FIRST** and **FOLLOW** sets, computed by fixed-point iteration, fill the **LL(1) table**; a
  grammar is LL(1) when no entry gets two rules. Remove left recursion and left-factor to get there.
- **LR(0) items** mark progress through a rule; closure and goto build the LR(0) automaton, a DFA
  built like the subset construction. **SLR(1)** reduces on FOLLOW sets; **LALR(1)** (yacc,
  bison) and **LR(1)** use finer lookaheads.
- Conflicts reveal ambiguity or too little lookahead; **precedence and associativity
  declarations** resolve operator conflicts, and the **dangling else** is resolved by shifting.
- Production compilers often hand-write **recursive descent** for better error messages, error
  recovery and flexibility; the theory makes such parsers predictable.
- The MiniC parser combines recursive descent for statements with **precedence climbing** for
  expressions and builds the AST used by every later lesson.
:::
