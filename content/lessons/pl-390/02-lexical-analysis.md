---
title: "Lexical analysis"
minutes: 85
objectives:
  - "Define tokens, lexemes and patterns, and apply the maximal-munch and rule-priority rules to split text into tokens"
  - "Build an NFA from a regular expression with Thompson's construction, and simulate it with epsilon-closures"
  - "Turn an NFA into a DFA with the subset construction, and explain when the DFA can blow up"
  - "Write a lexer generator that turns a list of token rules into a single DFA-driven scanner"
  - "Handle the parts of real lexers that are not regular: nested comments, indentation and positions for error messages"
---

What does a C compiler make of `x = a---b;`? Three minus signs could be `a - (--b)`, `(a--) - b`
or `a - (-(-b))`. The answer is `(a--) - b`, and it is decided before any parsing happens, by a
rule so simple that it sometimes gives answers that look wrong: `x = y/*p;`, meant as "y divided
by the value p points to", actually starts a comment that swallows the rest of the line. Before
2011, C++ programmers had to write `vector<vector<int> >` with a space, because `>>` was read as
a shift operator. All three come from the first phase of the compiler, the **lexer**, and its
rule of **maximal munch**. In this lesson you build the machinery behind lexers properly: regular
expressions become automata, automata become a table, and a table drives a scanner that runs in
time proportional to the length of the input.

## Tokens, lexemes and patterns

The lexer reads the source as a stream of characters and produces a stream of **tokens**, the
words of the language. Three terms keep the ideas apart:

| Term | Meaning | Example |
|---|---|---|
| **Token** (or token kind) | a category the parser cares about | `NAME`, `NUM`, `IF`, `OP` |
| **Lexeme** | the actual characters that formed one token | `count`, `42`, `if`, `<=` |
| **Pattern** | the rule saying which lexemes belong to a token kind | `[A-Za-z_][A-Za-z0-9_]*` |

Each token carries **attributes**: the lexeme or its value (the number 42, not the text `"42"`),
and its **position** (line and column), so that every later phase can point at the source in an
error message. Whitespace and comments match patterns too, but the lexer throws them away.

Why have a separate phase at all, when pl-290's parser could read characters? Three reasons.
**Simplicity:** the grammar of lesson 3 can talk about `NAME` instead of spelling out letters, and
spaces need not appear in every grammar rule. **Speed:** the lexer touches every character of the
input, often millions of them, and a table-driven automaton handles each in a few machine
instructions, whereas parsing works on far fewer tokens. **Portability:** character-set details,
such as which characters are letters, live in one place.

The patterns of almost every language are **regular**: they can be written as regular expressions
and recognised by finite automata (theory-280, lessons 2 to 4). This lesson is the practical side
of that theory.

## Maximal munch and rule priority

A list of patterns is not yet enough to split text into tokens, because the patterns overlap.
`iffy` could be the keyword `if` followed by the name `fy`, or the name `iffy`. Every lexer uses
two rules to decide:

1. **Maximal munch** (longest match): at each position, take the longest prefix that matches
   *any* pattern. `iffy` becomes one `NAME`; `>=` becomes one `OP`, not `>` then `=`; `a---b`
   becomes `a`, `--`, `-`, `b`, which is why C reads it as `(a--) - b`.
2. **Rule priority**: if several patterns match that same longest prefix, the one listed first
   wins. `if` matches both the keyword pattern and the name pattern with the same length, so the
   keyword must be listed first.

Maximal munch is **greedy** and never reconsiders. That is what makes `y/*p` a comment: the longest
token starting at `/` is `/*`, whatever the programmer meant. It is also what made `>>` a problem
in C++, fixed in 2011 by a special rule in the *parser*, which splits a `>>` token when it is
closing two template argument lists. Lexers stay simple and fast because they never look at the
grammar; the price is a few famous traps.

Many hand-written lexers avoid listing keywords as separate patterns at all. They match the
general name pattern, then look the lexeme up in a table of keywords:

```python
KEYWORDS = {"int", "bool", "if", "else", "while", "return", "true", "false"}
kind = lexeme if lexeme in KEYWORDS else "NAME"
```

This keeps the automaton small: one name pattern instead of one pattern per keyword.

:::example Splitting by hand
**Problem.** With the patterns `NAME = [a-z]+`, `OP = - | -- | -= | / | /=`, `COMMENT = /\*` up to
`\*/`, and spaces skipped, split `x -= a---b` and `y = q/*p*/2` into tokens.

**Plan.** At each position, find the longest prefix any pattern matches; on a tie, take the earlier
pattern; skip spaces.

**Solution.**

1. `x -= a---b`: `x` is a `NAME`. At `-=`: `-` matches, `-=` matches, nothing longer does, so
   `-=`. Then `a`. At `---b`: `-` and `--` match, `---` does not, so `--`. Then `-` (only `-`
   matches before `b`), then `b`. Tokens: `x`, `-=`, `a`, `--`, `-`, `b`.
2. `y = q/*p*/2`: `y`, `=`, `q`. At `/*p*/2`: `/` matches `OP`, but `/*p*/` matches `COMMENT`
   and is longer, so the comment wins and is skipped. Then `2`. Tokens: `y`, `=`, `q`, `2`. The
   parser will now see `y = q 2` and report a syntax error, a confusing message for a bug the
   lexer caused.

**Check.** The lexer generator later in this lesson gives the same answers when fed these rules.
In real C, `y = q/*p;` with no closing `*/` makes the comment run until the next `*/` anywhere in
the file, which is why careful programmers write `q / *p`.
:::

## From regular expressions to NFAs

To recognise a pattern, the lexer needs an automaton. The standard route is
**regular expression → NFA → DFA**, because each step is mechanical.

**Thompson's construction** builds a nondeterministic finite automaton (**NFA**) from a regular
expression, one piece of syntax at a time. Every piece becomes a fragment with one start state and
one accepting state, glued together with **epsilon (ε) edges**, which the automaton may follow
without reading a character:

```text
 a single symbol a:        s ──a──► f

 concatenation  R S:       s ──ε──► [ R ] ──ε──► [ S ] ──ε──► f

 alternation  R | S:            ┌─ε─► [ R ] ─ε─┐
                           s ───┤              ├───► f
                                └─ε─► [ S ] ─ε─┘

 repetition  R*:           s ──ε──► [ R ] ──ε──► f     plus  s ──ε──► f   (zero times)
                                   ▲        │               and  end of R ──ε──► start of R
                                   └───ε────┘                    (again)
```

`R+` is the same without the skip edge, and `R?` the same without the repeat edge. Each operator
adds at most two states, so a regular expression of length $n$ gives an NFA with at most $2n$
states.

An NFA can be in several states at once. To run one, keep the *set* of states it could be in.
Two operations do all the work: the **ε-closure** of a set (every state reachable by ε-edges
alone) and **move** (every state reachable by one edge labelled with the next character). Here is
Thompson's NFA for `(a|b)*abb`, the strings of `a`s and `b`s ending in `abb`, typed in by hand,
with states numbered as in the classic textbook by Aho, Lam, Sethi and Ullman:

```python run
# Thompson's NFA for (a|b)*abb: edges[state] = list of (symbol or None for epsilon, target)
edges = {0: [(None, 1), (None, 7)], 1: [(None, 2), (None, 4)], 2: [("a", 3)],
         3: [(None, 6)], 4: [("b", 5)], 5: [(None, 6)], 6: [(None, 1), (None, 7)],
         7: [("a", 8)], 8: [("b", 9)], 9: [("b", 10)], 10: []}
START, ACCEPT = 0, 10

def closure(states):
    """Every state reachable from `states` using epsilon edges only."""
    stack, seen = list(states), set(states)
    while stack:
        for sym, t in edges[stack.pop()]:
            if sym is None and t not in seen:
                seen.add(t); stack.append(t)
    return frozenset(seen)

def move(states, c):
    return {t for s in states for sym, t in edges[s] if sym == c}

def nfa_accepts(text):
    current = closure({START})
    for c in text:
        current = closure(move(current, c))     # all the places the NFA could be
    return ACCEPT in current

for w in ["abb", "aabb", "babb", "ab", "abba", ""]:
    print(f"{w!r:8} {nfa_accepts(w)}")
```

Simulating an NFA this way costs up to $O(m)$ work per character for an $m$-state NFA. That is
how some regular-expression libraries work, and it is never exponential, unlike the backtracking
matchers in most programming languages' standard libraries, which can take exponential time on
patterns such as `(a*)*b`. A lexer can do better still: do the set computations once, ahead of
time.

## From NFAs to DFAs: the subset construction

The **subset construction** turns an NFA into a deterministic automaton (**DFA**) whose states
are *sets* of NFA states: exactly the sets the simulation above passes through. Start with the
ε-closure of the start state; for each set and each character, compute the closure of the move;
each new set becomes a new DFA state. A DFA state accepts if its set contains an accepting NFA
state.

```python run
edges = {0: [(None, 1), (None, 7)], 1: [(None, 2), (None, 4)], 2: [("a", 3)],
         3: [(None, 6)], 4: [("b", 5)], 5: [(None, 6)], 6: [(None, 1), (None, 7)],
         7: [("a", 8)], 8: [("b", 9)], 9: [("b", 10)], 10: []}
START, ACCEPT = 0, 10
def closure(states):
    stack, seen = list(states), set(states)
    while stack:
        for sym, t in edges[stack.pop()]:
            if sym is None and t not in seen:
                seen.add(t); stack.append(t)
    return frozenset(seen)
def move(states, c):
    return {t for s in states for sym, t in edges[s] if sym == c}

# the subset construction: each DFA state is a set of NFA states
start = closure({START})
names, table, work = {start: "A"}, {}, [start]
while work:
    S = work.pop(0)
    for c in "ab":
        T = closure(move(S, c))
        if T not in names:
            names[T] = "ABCDEFGH"[len(names)]; work.append(T)
        table[names[S], c] = names[T]
for S, n in names.items():
    mark = " (accepting)" if ACCEPT in S else ""
    print(f"{n} = {sorted(S)}{mark}:  a -> {table[n, 'a']},  b -> {table[n, 'b']}")
```

The eleven-state NFA has become a five-state DFA, and running a DFA costs one table lookup per
character, whatever the patterns. That is the deal a lexer generator makes: spend time once,
when the compiler is built, to make every compilation fast.

:::example The subset construction by hand
**Problem.** Derive the DFA states `A`, `B` and `D` above by hand, and explain why `A` and `C`
behave identically.

**Plan.** Follow ε-edges for closures; follow labelled edges for moves.

**Solution.**

1. **A** = ε-closure({0}). From 0, ε-edges reach 1 and 7; from 1, they reach 2 and 4. States 2,
   4 and 7 have only labelled edges. So A = {0, 1, 2, 4, 7}.
2. **Move(A, a)**: state 2 goes to 3 on `a`, state 7 goes to 8. Closure of {3, 8}: 3 reaches 6,
   6 reaches 1 and 7, 1 reaches 2 and 4. So B = {1, 2, 3, 4, 6, 7, 8}.
3. **Move(B, b)**: 4 goes to 5, 8 goes to 9. Closure of {5, 9}: 5 reaches 6, then 1, 7, 2, 4.
   D = {1, 2, 4, 5, 6, 7, 9}.
4. **A and C.** Both go to B on `a` and to C on `b`, and neither accepts. No string can tell them
   apart, so they could be merged. Merging every such pair is **DFA minimisation**; the minimal
   DFA for `(a|b)*abb` has 4 states, one for each of "no progress", "seen `a`", "seen `ab`" and
   "seen `abb`".

**Check.** The program prints exactly these sets. Notice that D's `b` edge leads to E, the only
accepting state, because E's set contains NFA state 10.
:::

The subset construction has a dark side. A DFA state is a subset of NFA states, and an $m$-state
NFA has $2^m$ subsets. Usually only a few are reachable, but some patterns really need them: "the
$n$-th character from the end is `a`", written `(a|b)*a(a|b)(a|b)...(a|b)` with $n - 1$ copies of
`(a|b)`, needs a DFA with $2^n$ states, because the automaton must remember the last $n$
characters. Token patterns are almost never like this, which is why lexer generators build the DFA
eagerly, while general-purpose regex engines, which must handle anything, often build DFA states
lazily as the input needs them.

## A lexer generator

A **lexer generator** such as lex, flex or re2c takes a list of token rules and produces a scanner.
Yours will do the same in about 120 lines:

1. Parse each rule's regular expression into a tree.
2. Build one Thompson NFA per rule, and join them with ε-edges from a single new start state.
   Remember which rule each accepting state belongs to.
3. Run the subset construction over the whole alphabet. A DFA state that contains accepting
   states of several rules belongs to the **earliest** rule: that is rule priority.
4. Scan with maximal munch: run the DFA from the current position, remembering the **last**
   position where it was in an accepting state; when it gets stuck, emit the token for that
   position and restart after it.

```python run
import string
ALPHABET = string.printable                 # the characters our lexers understand

# ---- 1. parse a regular expression into a tree ----
def parse_regex(rx):
    pos = 0
    def peek(): return rx[pos] if pos < len(rx) else None
    def take():
        nonlocal pos; pos += 1; return rx[pos - 1]
    def alternation():                      # a|b|c
        node = sequence()
        while peek() == "|":
            take(); node = ("alt", node, sequence())
        return node
    def sequence():                         # abc
        node = ("eps",)
        while peek() not in (None, "|", ")"):
            node = repeat() if node == ("eps",) else ("cat", node, repeat())
        return node
    def repeat():                           # a*  a+  a?
        node = atom()
        while peek() in ("*", "+", "?"):
            node = ({"*": "star", "+": "plus", "?": "opt"}[take()], node)
        return node
    def atom():
        c = take()
        if c == "(":
            node = alternation(); take(); return node
        if c == "[":                        # a class such as [a-z0-9_] or [^\n]
            chars, negate = set(), peek() == "^"
            if negate: take()
            while peek() != "]":
                lo = take()
                if peek() == "-" and rx[pos + 1] != "]":
                    take(); hi = take()
                    chars |= {chr(k) for k in range(ord(lo), ord(hi) + 1)}
                else:
                    chars.add(lo)
            take()
            return ("set", frozenset(set(ALPHABET) - chars if negate else chars))
        if c == "\\":                       # \d, \s, or an escaped special character
            c = take()
            special = {"d": string.digits, "s": " \t\n", "n": "\n"}
            return ("set", frozenset(special.get(c, c)))
        if c == ".":
            return ("set", frozenset(ALPHABET) - {"\n"})
        return ("set", frozenset(c))
    tree = alternation()
    assert pos == len(rx), f"unexpected {rx[pos]!r} in {rx!r}"
    return tree

# ---- 2. Thompson's construction: tree -> NFA with epsilon moves ----
class NFA:
    def __init__(self):
        self.edges = []                     # edges[s] = list of (charset or None, target)
    def state(self):
        self.edges.append([]); return len(self.edges) - 1
    def build(self, node):
        """Return (start, accept) of a fragment recognising node."""
        kind = node[0]
        s, a = self.state(), self.state()
        if kind == "eps":
            self.edges[s].append((None, a))
        elif kind == "set":
            self.edges[s].append((node[1], a))
        elif kind == "cat":
            s1, a1 = self.build(node[1]); s2, a2 = self.build(node[2])
            self.edges[s] += [(None, s1)]; self.edges[a1] += [(None, s2)]; self.edges[a2] += [(None, a)]
        elif kind == "alt":
            for part in node[1:]:
                s1, a1 = self.build(part)
                self.edges[s].append((None, s1)); self.edges[a1].append((None, a))
        else:                               # star, plus, opt
            s1, a1 = self.build(node[1])
            self.edges[s].append((None, s1)); self.edges[a1].append((None, a))
            if kind in ("star", "opt"): self.edges[s].append((None, a))      # skip it
            if kind in ("star", "plus"): self.edges[a1].append((None, s1))   # repeat it
        return s, a

def closure(nfa, states):
    stack, seen = list(states), set(states)
    while stack:
        for label, t in nfa.edges[stack.pop()]:
            if label is None and t not in seen:
                seen.add(t); stack.append(t)
    return frozenset(seen)

# ---- 3. the generator: rules -> one DFA, by the subset construction ----
def make_lexer(rules):
    nfa = NFA()
    start = nfa.state()
    accepts = {}                            # NFA accepting state -> rule number
    for k, (name, rx) in enumerate(rules):
        s, a = nfa.build(parse_regex(rx))
        nfa.edges[start].append((None, s)); accepts[a] = k
    d0 = closure(nfa, {start})
    dstates, trans, work = {d0: 0}, [{}], [d0]
    while work:
        S = work.pop()
        for c in ALPHABET:
            T = closure(nfa, {t for s in S for label, t in nfa.edges[s] if label and c in label})
            if not T: continue
            if T not in dstates:
                dstates[T] = len(dstates); trans.append({}); work.append(T)
            trans[dstates[S]][c] = dstates[T]
    accept = {}
    for S, i in dstates.items():
        ks = [accepts[s] for s in S if s in accepts]
        if ks: accept[i] = rules[min(ks)][0]  # rule priority: the earliest rule wins
    return trans, accept

# ---- 4. the scanner: maximal munch over the DFA ----
def scan(lexer, src):
    trans, accept = lexer
    pos, tokens = 0, []
    while pos < len(src):
        state, i, last = 0, pos, None
        while i < len(src) and src[i] in trans[state]:
            state = trans[state][src[i]]; i += 1
            if state in accept: last = (i, accept[state])
        if last is None:
            raise SyntaxError(f"unexpected character {src[pos]!r} at position {pos}")
        end, kind = last
        if kind is not None: tokens.append((kind, src[pos:end]))   # kind None: skip it
        pos = end
    return tokens

def show(t):
    if t[0] == "set": return repr(next(iter(t[1]))) if len(t[1]) == 1 else f"<{len(t[1])} chars>"
    return f"{t[0]}(" + ", ".join(show(x) for x in t[1:]) + ")"
for rx in ["ab|c*", "[a-z_][a-z0-9_]*", "==|="]:
    print(f"{rx:18} -> {show(parse_regex(rx))}")

RULES = [("IF", "if"), ("WHILE", "while"), ("INT", "int"),
         ("NAME", "[a-zA-Z_][a-zA-Z0-9_]*"), ("NUM", "\\d+"),
         ("OP", "==|!=|<=|>=|&&|\\|\\||[-+*/%<>=!]"), ("PUNCT", "[(){},;]"),
         (None, "[ \t\n]+"), (None, "//[^\n]*")]
lexer = make_lexer(RULES)
print("DFA states:", len(lexer[0]))
print(scan(lexer, "int iffy = 10; // a comment\nif (iffy >= 10) iffy = iffy+1;"))
print(scan(make_lexer([("OP", "-|--|-="), ("NAME", "[a-z]+"), (None, " ")]), "x -= a---b"))
```

Look at the output: `iffy` is one `NAME` (maximal munch beats the keyword `if`), `if` alone is
`IF` (priority breaks the tie with `NAME`), `>=` is one operator, and the comment vanishes. The
last line is the first worked example's `a---b`, split as `--` then `-`.

Production generators add three things. They **minimise** the DFA (Hopcroft's algorithm, in
$O(n \log n)$). They **compress** the table, because most of the 100 columns in a row are "stuck";
flex stores rows as differences from similar rows. And they emit the DFA as code: re2c generates a
nest of `switch` statements and `goto`s, which a C compiler turns into very fast machine code.

## Real lexers: the parts that are not regular

Here is the lexer the MiniC compiler will use. It is written the way many production lexers are:
one combined regular expression (Python's `re` builds the automaton for us), a keyword table, and
careful position tracking, so that every token knows its line.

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

src = """int main() {
    int x = 10;   // the answer, nearly
    while (x >= 3) x = x - 3;
    return x;
}"""
for tok in lex(src)[:12]:
    print(tok)
try:
    lex("int x = 3;\nint y = x # 2;")
except SyntaxError as e:
    print("SyntaxError:", e)
```

Python's `re` tries alternatives in order and is not maximal munch in general; listing `==` before
`=` gives the same effect for operators, and `\w*` is greedy, so names are longest-match. A
keyword token's kind is the keyword itself (`("while", "while", 3)`), which makes the parser read
naturally. The `bad` alternative catches any character no other rule matches, so the error message
can name it and its line instead of silently skipping it.

Some things that look lexical are **not regular**, and real lexers handle them with a little extra
state:

* **Nested comments.** In OCaml and Rust, `/* a /* b */ c */` is one comment. Matching nested
  brackets is the classic non-regular language (theory-280), so the lexer keeps a depth counter.
* **Indentation.** Python's lexer keeps a stack of indentation levels and emits `INDENT` and
  `DEDENT` tokens when a line's indentation grows or shrinks, so that the grammar can treat a block
  just like `{ ... }`. You will write this as an exercise.
* **Context.** In C, `T * x;` declares a pointer if `T` names a type (via `typedef`), but multiplies
  if it is a variable. The lexer cannot know without asking the symbol table, so C compilers let the
  parser tell the lexer about each `typedef`: the famous "lexer hack".
* **String literals** need escape sequences decoded (`"\n"` is one character), and their values
  stored as token attributes.

:::warning Common mistakes
1. **Listing a general rule before a specific one.** With `NAME` before `IF`, the keyword `if`
   is a name forever, because priority breaks the tie in favour of the earlier rule. Put keywords
   first, or use a keyword table after matching names.
2. **Listing `=` before `==` in an ordered alternation.** Python's `re` (and most regex libraries)
   take the first alternative that matches, not the longest, so `a == b` becomes `a`, `=`, `=`,
   `b`. Put longer operators first, or use a true maximal-munch scanner.
3. **Forgetting the error case.** A lexer with no rule for unexpected characters either crashes
   with an unhelpful message or, worse, silently skips them. Add a catch-all rule and report the
   character and its line.
4. **Losing positions.** If tokens do not record their line (and ideally column), no later phase
   can produce a useful error message. Count newlines inside comments and strings too.
5. **Trying to do the parser's job.** Deciding whether `-` is unary or binary, or matching
   brackets, belongs in the parser, which sees structure. The lexer only groups characters.
:::

:::quiz Quick check
- q: "With maximal munch and the operators `+`, `++` and `+=`, how is `a+++=b` split?"
  options: ["`a` `+` `++` `=` `b`", "`a` `++` `+=` `b`", "`a` `+` `+` `+=` `b`", "An error"]
  answer: B
  solution: |
    1. After `a`, the longest operator starting at the first `+` is `++` (`+++` is not an operator).
    2. Next, at `+=b`, the longest match is `+=`.
    3. Then `b`. So the tokens are `a`, `++`, `+=`, `b`: **B**. Maximal munch never looks back to try `+` then `++`.
- q: "The rules are `NAME = [a-z]+` listed first and `IF = if` listed second. How is `if` tokenised?"
  options: ["As `IF`, because keywords always win", "As `NAME`, because it is listed first and both match two characters", "As `IF` then an empty `NAME`", "It is an error"]
  answer: B
  solution: |
    1. Both rules match exactly two characters, `if`, so maximal munch does not decide.
    2. Rule priority picks the earlier rule, `NAME`.
    3. So `if` becomes a `NAME`: **B**. That is why keyword rules must come before the name rule, or be handled with a keyword table.
- q: "The subset construction builds a DFA from an NFA with 6 states. What is the largest number of states the DFA can have?"
  options: ["6", "12", "36", "64"]
  answer: D
  solution: |
    1. Each DFA state is a set of NFA states.
    2. A 6-state NFA has $2^6 = 64$ subsets, so at most **64** DFA states (one of them, the empty set, is the stuck state). Usually far fewer are reachable.
- q: "Which of these can a lexer built from a DFA alone NOT recognise? Select all that apply."
  type: multi
  options: ["Identifiers such as `count_2`", "Nested comments such as `/* a /* b */ c */`", "Python's INDENT and DEDENT tokens", "The operator `>=`"]
  answer: [B, C]
  solution: |
    1. A and D are regular: `[A-Za-z_][A-Za-z0-9_]*` and a two-character string.
    2. B needs to count nesting depth without limit, like balanced brackets, which no finite automaton can do.
    3. C needs a stack of indentation levels.
    4. So **B and C** need extra state beyond a DFA.
:::

## Exercises

:::exercise [easy] Line and column
Error messages need a line and a column. Write `position(src, offset)` that returns the 1-based
`(line, column)` of the character at index `offset` in `src`. A newline character belongs to the
line it ends.

```python starter
def position(src, offset):
    # your code here
    pass
```

```python tests
src = "int x;\nint y = @;\n"
assert position(src, 0) == (1, 1)
assert position(src, 4) == (1, 5)
assert position(src, 6) == (1, 7), "the newline ends line 1"
assert position(src, 7) == (2, 1)
assert position(src, src.index("@")) == (2, 9)
```

:::solution
```python
def position(src, offset):
    line = src.count("\n", 0, offset) + 1
    start = src.rfind("\n", 0, offset) + 1      # index just after the previous newline
    return line, offset - start + 1
```
The line is one more than the number of newlines before the offset. The column counts from the
character after the last of those newlines; `rfind` returns -1 when there is none, so `start`
is then 0. Real compilers compute positions incrementally while lexing rather than rescanning,
but store the same information.
:::
:::

:::exercise [easy] Maximal munch for operators
Write `split_ops(s, ops)` that splits a string of operator characters (no spaces, no names) into
operators from the list `ops` by maximal munch. Raise `SyntaxError` if no operator matches at some
position.

```python starter
def split_ops(s, ops):
    out, pos = [], 0
    # your code here
    return out
```

```python tests
C_OPS = ["+", "++", "+=", "-", "--", "-=", "=", "==", "<", "<<", "<=", "<<=", ">", ">>"]
assert split_ops("+++=", C_OPS) == ["++", "+="]
assert split_ops("---", C_OPS) == ["--", "-"]
assert split_ops("<<==", C_OPS) == ["<<=", "="]
assert split_ops(">>>", C_OPS) == [">>", ">"]
try:
    split_ops("+@", C_OPS); assert False, "should raise"
except SyntaxError:
    pass
```

:::solution
```python
def split_ops(s, ops):
    out, pos = [], 0
    while pos < len(s):
        matches = [op for op in ops if s.startswith(op, pos)]
        if not matches:
            raise SyntaxError(f"no operator at position {pos}")
        best = max(matches, key=len)
        out.append(best)
        pos += len(best)
    return out
```
At each position we collect every operator that matches and keep the longest. `>>>` gives `>>`,
`>`: in C that is a shift followed by a comparison, which is exactly the C++ template problem from
the start of the lesson.
:::
:::

:::exercise [medium] Simulate any NFA
Write `nfa_accepts(edges, start, accepting, text)` for an NFA given as a dictionary
`edges[state] = [(symbol or None, target), ...]` (`None` is an ε-edge), a start state and a set of
accepting states. It returns whether the NFA accepts `text`.

```python starter
def nfa_accepts(edges, start, accepting, text):
    # your code here
    pass
```

```python tests
# (a|b)*abb, Thompson's NFA
E = {0: [(None, 1), (None, 7)], 1: [(None, 2), (None, 4)], 2: [("a", 3)],
     3: [(None, 6)], 4: [("b", 5)], 5: [(None, 6)], 6: [(None, 1), (None, 7)],
     7: [("a", 8)], 8: [("b", 9)], 9: [("b", 10)], 10: []}
for w, ok in [("abb", True), ("babb", True), ("ab", False), ("", False), ("abbabb", True)]:
    assert nfa_accepts(E, 0, {10}, w) == ok, w
# a* | b+ : epsilon cycles and two accepting states
F = {0: [(None, 1), (None, 3)], 1: [("a", 1), (None, 2)], 2: [],
     3: [("b", 4)], 4: [("b", 4)]}
for w, ok in [("", True), ("aaa", True), ("bb", True), ("ab", False), ("b", True)]:
    assert nfa_accepts(F, 0, {2, 4}, w) == ok, w
```

:::hint
Keep a set of current states. Start with the ε-closure of `{start}`. For each character, move along
matching edges, then take the ε-closure again. Accept if the final set meets `accepting`.
:::

:::solution
```python
def nfa_accepts(edges, start, accepting, text):
    def closure(states):
        stack, seen = list(states), set(states)
        while stack:
            for sym, t in edges.get(stack.pop(), []):
                if sym is None and t not in seen:
                    seen.add(t); stack.append(t)
        return seen
    current = closure({start})
    for c in text:
        current = closure({t for s in current for sym, t in edges.get(s, []) if sym == c})
    return bool(current & set(accepting))
```
The closure uses a `seen` set, which matters for ε-cycles such as state 1's loop in the second NFA:
without it, the search would go round forever. The cost per character is at most the number of
edges, so the whole run is $O(nm)$ for text of length $n$, never exponential.
:::
:::

:::exercise [medium] Nested comments
OCaml-style comments `(* ... *)` nest: `(* a (* b *) c *)` is one comment. Write
`strip_comments(src)` that returns `src` with all comments removed (replace each whole comment with
a single space), and raises `SyntaxError` if a comment is never closed. A `*)` outside any comment
is left alone.

```python starter
def strip_comments(src):
    out, depth, i = [], 0, 0
    # your code here
    return "".join(out)
```

```python tests
assert strip_comments("x (* c *) y") == "x   y"
assert strip_comments("a (* one (* two *) still one *) b") == "a   b"
assert strip_comments("(**)z") == " z"
assert strip_comments("p *) q") == "p *) q"
try:
    strip_comments("x (* (* *) y"); assert False, "should raise"
except SyntaxError:
    pass
```

:::hint
Walk through the text with an index. When you see `(*`, increase the depth by one and skip two
characters; when the depth is positive and you see `*)`, decrease it. Only copy characters when the
depth is zero, and append the single space at the moment the depth returns to zero.
:::

:::solution
```python
def strip_comments(src):
    out, depth, i = [], 0, 0
    while i < len(src):
        if src.startswith("(*", i):
            depth += 1; i += 2
        elif depth > 0 and src.startswith("*)", i):
            depth -= 1; i += 2
            if depth == 0:
                out.append(" ")
        else:
            if depth == 0:
                out.append(src[i])
            i += 1
    if depth > 0:
        raise SyntaxError("unterminated comment")
    return "".join(out)
```
The counter is exactly the extra memory a DFA lacks: a DFA with $k$ states can only tell apart
$k$ depths, so some deeper nesting would fool it. Replacing a comment with a space (as C does)
keeps `a(*c*)b` as two tokens, `a b`, rather than gluing them into `ab`.
:::
:::

:::exercise [hard] Minimise a DFA
Two DFA states are **equivalent** if, from them, exactly the same strings lead to acceptance.
Write `minimise(trans, accepting, alphabet)` that returns the number of states of the minimal DFA,
using **Moore's partition refinement**: start with two groups (accepting and non-accepting), then
repeatedly split any group whose members disagree about which group they move to on some
character, until no group splits. `trans[s][c]` is the next state; every state has a move on every
character. Assume all states are reachable.

```python starter
def minimise(trans, accepting, alphabet):
    states = list(trans)
    group = {s: (s in accepting) for s in states}     # the first partition
    # your code here
    return len(set(group.values()))
```

```python tests
# the 5-state DFA for (a|b)*abb from the lesson: A and C are equivalent
D = {"A": {"a": "B", "b": "C"}, "B": {"a": "B", "b": "D"}, "C": {"a": "B", "b": "C"},
     "D": {"a": "B", "b": "E"}, "E": {"a": "B", "b": "C"}}
assert minimise(D, {"E"}, "ab") == 4
# already minimal: strings with an even number of 1s
assert minimise({0: {"0": 0, "1": 1}, 1: {"0": 1, "1": 0}}, {0}, "01") == 2
# three states that all accept everything collapse into one
assert minimise({0: {"x": 1}, 1: {"x": 2}, 2: {"x": 0}}, {0, 1, 2}, "x") == 1
# counting modulo 6, accepting multiples of 3: only "mod 3" matters
M = {k: {"1": (k + 1) % 6} for k in range(6)}
assert minimise(M, {0, 3}, "1") == 3
```

:::hint
In each round, give every state a **signature**: its current group together with the tuple of
groups it moves to on each character. States with the same signature stay together. Renumber the
signatures to get the new groups. Stop when the number of groups does not change.
:::

:::solution
```python
def minimise(trans, accepting, alphabet):
    states = list(trans)
    group = {s: (s in accepting) for s in states}
    while True:
        sig = {s: (group[s],) + tuple(group[trans[s][c]] for c in alphabet) for s in states}
        ids = {}
        new = {s: ids.setdefault(sig[s], len(ids)) for s in states}
        if len(set(new.values())) == len(set(group.values())):
            return len(set(new.values()))
        group = new
```
Each round can only split groups, never merge them, so the number of groups grows until it stops
changing; there are at most $n$ rounds. Including the old group in the signature guarantees that
refinement never merges states that an earlier round separated. Moore's algorithm takes $O(n^2 k)$
time in the worst case; Hopcroft's refinement, which always splits using the smaller half, brings
this down to $O(nk \log n)$ and is what lexer generators use.
:::
:::

:::exercise [hard] INDENT and DEDENT
Write `indent_tokens(lines)`, which takes a list of source lines (no tabs) and returns tokens the
way Python's lexer does: for each non-blank line, compare its indentation (number of leading
spaces) with a stack of open levels, which starts as `[0]`. If it is deeper, push it and emit
`"INDENT"`; if it is shallower, pop levels, emitting `"DEDENT"` for each, until it equals the top
(if it never does, raise `IndentationError`). Then emit `("LINE", text)` with the stripped text.
Blank lines are ignored. At the end, emit a `"DEDENT"` for every level above 0 still open.

```python starter
def indent_tokens(lines):
    stack, out = [0], []
    # your code here
    return out
```

```python tests
src = ["if x:", "    y = 1", "    if z:", "        w = 2", "", "    v = 3", "u = 4"]
assert indent_tokens(src) == [("LINE", "if x:"), "INDENT", ("LINE", "y = 1"), ("LINE", "if z:"),
    "INDENT", ("LINE", "w = 2"), "DEDENT", ("LINE", "v = 3"), "DEDENT", ("LINE", "u = 4")]
assert indent_tokens(["def f():", "  return 1"]) == [("LINE", "def f():"), "INDENT",
                                                    ("LINE", "return 1"), "DEDENT"]
assert indent_tokens(["a", "  b", "      c"]) == [("LINE", "a"), "INDENT", ("LINE", "b"),
    "INDENT", ("LINE", "c"), "DEDENT", "DEDENT"]
try:
    indent_tokens(["a", "    b", "  c"]); assert False, "should raise"
except IndentationError:
    pass
```

:::hint
`len(line) - len(line.lstrip(" "))` is the indentation. Pop with `while level < stack[-1]:`; after
the loop, `level != stack[-1]` means the line dedented to a level that was never opened.
:::

:::solution
```python
def indent_tokens(lines):
    stack, out = [0], []
    for line in lines:
        if not line.strip():
            continue
        level = len(line) - len(line.lstrip(" "))
        if level > stack[-1]:
            stack.append(level); out.append("INDENT")
        while level < stack[-1]:
            stack.pop(); out.append("DEDENT")
        if level != stack[-1]:
            raise IndentationError(f"unindent does not match any outer level: {line!r}")
        out.append(("LINE", line.strip()))
    while len(stack) > 1:
        stack.pop(); out.append("DEDENT")
    return out
```
The stack is the non-regular part: it remembers every enclosing indentation level, however deep.
With `INDENT` and `DEDENT` in the token stream, Python's grammar treats a block exactly like
`{ ... }` in C, so the parser needs no knowledge of spaces. The third test shows that one line can
close several blocks at once, which is why `DEDENT` is emitted in a loop.
:::
:::

:::summary
- The lexer turns characters into **tokens** (kinds), each with a **lexeme** and attributes such as
  its value and **position**; whitespace and comments are discarded.
- Overlapping patterns are resolved by **maximal munch** (longest match) and then **rule
  priority** (earliest rule); greedy munching explains `a---b`, `y/*p` and the old C++ `>>` trap.
- **Thompson's construction** turns a regular expression into an NFA of at most $2n$ states;
  an NFA is simulated by tracking a set of states with **ε-closure** and **move**.
- The **subset construction** turns the NFA into a DFA whose states are sets of NFA states;
  scanning then costs one table lookup per character, though some patterns need $2^n$ states.
- A **lexer generator** joins all the rules into one NFA, converts it to a DFA that remembers which
  rule each accepting state belongs to, and scans with maximal munch, as flex and re2c do.
- Real lexers add a keyword table, line tracking, a catch-all error rule, and small amounts of
  non-regular state for nested comments, indentation and context.
:::
