---
title: "Context-free grammars"
minutes: 100
objectives:
  - "Define context-free grammars, derivations and parse trees, and generate the strings of a grammar in Python"
  - "Design grammars for non-regular languages and prove them correct by induction"
  - "Recognise ambiguity and remove it from an expression grammar with precedence levels"
  - "Put a grammar into Chomsky normal form and decide membership with the CYK algorithm"
---

The previous lesson proved that no finite automaton can check balanced brackets, and yet every
compiler does exactly that, along with checking that `if` has a matching block, that `(3 + 4) * 5`
is an expression and `3 + * 5` is not. The syntax of almost every programming language, and of
JSON, XML and SQL, is written as a **context-free grammar**: a handful of rewriting rules such as
"an expression is a term, or an expression plus a term". Grammars were introduced by the linguist
Noam Chomsky in the 1950s to describe English sentences, and adopted within a few years by the
designers of ALGOL 60 to describe programs (as Backus-Naur form). In this lesson you will write
grammars, prove them correct, see how a grammar can be ambiguous, and build the CYK parser, a
dynamic-programming algorithm that decides membership for **any** context-free grammar.

## Grammars and derivations

:::definition Context-free grammar
A **context-free grammar** (**CFG**) is a 4-tuple $G = (V, \Sigma, R, S)$ where

* $V$ is a finite set of **variables** (also called nonterminals),
* $\Sigma$ is a finite set of **terminals**, disjoint from $V$,
* $R$ is a finite set of **rules** (productions) $A \to \alpha$ with $A \in V$ and
  $\alpha \in (V \cup \Sigma)^*$,
* $S \in V$ is the **start variable**.
:::

A string over $V \cup \Sigma$ is a **sentential form**. If $uAv$ is a sentential form and
$A \to \alpha$ is a rule, then $uAv$ **yields** $u\alpha v$, written $uAv \Rightarrow u\alpha v$.
A **derivation** is a sequence of such steps; $\alpha \Rightarrow^* \beta$ means $\beta$ can be
derived from $\alpha$ in zero or more steps. The **language** of $G$ is

$$
L(G) = \{\, w \in \Sigma^* : S \Rightarrow^* w \,\},
$$

and a language is **context-free** if some CFG generates it. "Context-free" means a variable
can be rewritten whatever surrounds it.

Rules with the same left side are grouped with $\mid$. The grammar

$$
S \to aSb \mid \varepsilon
$$

generates $\{a^nb^n : n \ge 0\}$, the language lesson 5 proved is not regular:
$S \Rightarrow aSb \Rightarrow aaSbb \Rightarrow aaaSbbb \Rightarrow aaabbb$. Each use of the
first rule adds one $a$ on the left and one $b$ on the right, so the two counts stay equal. A
grammar can do this because a rule can put symbols on **both sides** of a variable; a DFA only
ever moves forward.

In Python, a grammar is a dictionary from each variable to a list of right-hand sides, each a
tuple of symbols (the empty tuple is $\varepsilon$). Any symbol that is not a key is a terminal.
A breadth-first search over **leftmost** derivations (always rewrite the leftmost variable)
lists every short string of the language:

```python run
def generate(grammar, start, n):
    """All strings of length <= n derivable from start (leftmost derivations, pruned)."""
    results, seen, todo = set(), set(), [(start,)]
    while todo:
        form = todo.pop()
        if form in seen:
            continue
        seen.add(form)
        i = next((k for k, s in enumerate(form) if s in grammar), None)
        if i is None:                                   # no variables left
            results.add("".join(form))
            continue
        for rhs in grammar[form[i]]:
            new = form[:i] + rhs + form[i + 1:]
            terminals = sum(s not in grammar for s in new)
            if terminals <= n and len(new) <= 2 * n + 2:  # prune forms that are too long
                todo.append(new)
    return sorted(results, key=lambda w: (len(w), w))

anbn = {"S": [("a", "S", "b"), ()]}
print(generate(anbn, "S", 8))

balanced = {"S": [("(", "S", ")", "S"), ()]}
print(generate(balanced, "S", 6))
```

The pruning is safe for these grammars because a sentential form never loses terminals, so a
form with more than $n$ terminals can only lead to strings longer than $n$.

**Regular languages are context-free.** Given a DFA, make a variable for each state; for each
transition $\delta(A, c) = B$ add the rule $A \to cB$, and for each accepting state $A$ add
$A \to \varepsilon$. A derivation from the start variable then spells out a run of the DFA, one
symbol at a time, and can stop only in an accepting state. Grammars whose rules all have this
shape are called **right-linear**; they generate exactly the regular languages. So the
context-free languages include every regular language, and also non-regular ones like $a^nb^n$.

## Designing grammars and proving them correct

Design a grammar by asking how a string of the language **breaks into smaller strings of the
same kind**. Then prove it in two directions: **soundness** (every generated string is in the
language) and **completeness** (every string in the language is generated).

:::example Balanced brackets
**Problem.** A string over $\{(, )\}$ is **balanced** if it has as many `(` as `)` and every
prefix has at least as many `(` as `)`. Prove that $G: S \to (S)S \mid \varepsilon$ generates
exactly the balanced strings.

**Plan.** Every non-empty balanced string starts with `(`; find its matching `)`. What is inside
is balanced, and so is what follows. That decomposition is exactly the rule $S \to (S)S$.
Write $d(x)$ for $\#_($ in $x$ minus $\#_)$ in $x$ (the depth after reading $x$).

**Solution.**

1. **Soundness, by induction on the length of the derivation.** If the derivation uses only
   $S \to \varepsilon$, the string is $\varepsilon$, which is balanced. Otherwise the first step is
   $S \Rightarrow (S)S$, and the two copies of $S$ derive, by shorter derivations, strings $u$ and
   $v$ that are balanced by the induction hypothesis. Then $w = (u)v$ has $d(w) = 1 + 0 - 1 + 0 = 0$.
   A prefix of $w$ is either `(` followed by a prefix of $u$ (depth $1 + d(\cdot) \ge 1$), or
   $(u)$ followed by a prefix of $v$ (depth $0 + d(\cdot) \ge 0$). So $w$ is balanced.
2. **Completeness, by strong induction on $|w|$.** If $w = \varepsilon$, use $S \to \varepsilon$.
   Otherwise $w$ is balanced and non-empty; its first symbol has depth $\ge 0$ after it, so it is
   `(`. The depth starts at 1 and ends at 0, so let $k$ be the **first** position where a prefix
   has depth 0. Then $w = (u)v$ where the `)` at position $k$ is the matching bracket.
   * $u$ is balanced: every prefix of $(u$ has depth $\ge 1$ (we had not yet returned to 0), so
     every prefix of $u$ has depth $\ge 0$, and $d(u) = d((u)) = 0$.
   * $v$ is balanced: $d(v) = d(w) - d((u)) = 0$, and each prefix of $v$ has depth equal to the
     depth of the corresponding prefix of $w$, which is $\ge 0$.
   * Both are shorter than $w$, so by the induction hypothesis $S \Rightarrow^* u$ and
     $S \Rightarrow^* v$. Hence $S \Rightarrow (S)S \Rightarrow^* (u)v = w$.

**Check.** Compare the generated strings with a direct test on every bracket string up to length 10:

```python run
from itertools import product

def generate(grammar, start, n):
    results, seen, todo = set(), set(), [(start,)]
    while todo:
        form = todo.pop()
        if form in seen:
            continue
        seen.add(form)
        i = next((k for k, s in enumerate(form) if s in grammar), None)
        if i is None:
            results.add("".join(form)); continue
        for rhs in grammar[form[i]]:
            new = form[:i] + rhs + form[i + 1:]
            if sum(s not in grammar for s in new) <= n and len(new) <= 2 * n + 2:
                todo.append(new)
    return results

def is_balanced(w):
    depth = 0
    for c in w:
        depth += 1 if c == "(" else -1
        if depth < 0:
            return False
    return depth == 0

G = {"S": [("(", "S", ")", "S"), ()]}
gen = generate(G, "S", 10)
truth = {"".join(t) for n in range(11) for t in product("()", repeat=n) if is_balanced("".join(t))}
print("generated:", len(gen), " balanced strings up to length 10:", len(truth), " equal:", gen == truth)
print("counts by length:", [sum(len(w) == n for w in gen) for n in range(0, 11, 2)])
```

The counts $1, 1, 2, 5, 14, 42$ are the Catalan numbers, which you met in math-220.
:::

This "first return to zero" decomposition proves many grammars correct. You will use it again in
the exercises for the strings with equally many $a$s and $b$s.

## Parse trees and ambiguity

A derivation records the *order* of rewriting, which usually does not matter. What matters is
which rule produced which part of the string, and a tree records exactly that.

:::definition Parse tree
A **parse tree** for $G$ has the start variable at its root; each internal node is a variable
$A$ whose children, left to right, are the symbols of the right side of a rule $A \to \alpha$
(or a single $\varepsilon$ leaf for $A \to \varepsilon$); the leaves read left to right form the
derived string, its **yield**. Each parse tree corresponds to exactly one **leftmost derivation**.
:::

:::definition Ambiguous grammar
A grammar is **ambiguous** if some string in its language has two different parse trees
(equivalently, two different leftmost derivations).
:::

The natural grammar for arithmetic is ambiguous:

$$
E \to E + E \mid E * E \mid (E) \mid a .
$$

The string `a+a*a` has two parse trees:

```text
        E                         E
      / | \                     / | \
     E  +  E                   E  *  E
     |   / | \               / | \    \
     a  E  *  E             E  +  E    a
        |     |             |     |
        a     a             a     a
   a + (a * a)               (a + a) * a
```

For a compiler this is not a curiosity: the tree *is* the meaning. With $a = 2$, the left tree
computes $2 + 4 = 6$ and the right one $4 \cdot 2 = 8$. The standard fix is to give each
precedence level its own variable:

$$
E \to E + T \mid T, \qquad T \to T * F \mid F, \qquad F \to (E) \mid a .
$$

An expression $E$ is a sum of terms, a term $T$ is a product of factors, and a factor $F$ is an
atom or a bracketed expression. Now `*` can only appear inside a $T$, below any `+`, so it binds
tighter; and $E \to E + T$ (rather than $T + E$) makes `+` group to the left. The language is the
same; only the trees change. Counting parse trees (leftmost derivations) shows the difference:

```python run
def count_trees(grammar, start, target):
    """Number of leftmost derivations of target. Assumes no epsilon rules
    and single-character terminals, so forms longer than the target can be pruned."""
    memo = {}
    def count(form):
        if form in memo:
            return memo[form]
        i = next((k for k, s in enumerate(form) if s in grammar), None)
        if i is None:
            return int("".join(form) == target)
        if "".join(form[:i]) != target[:i] or len(form) > len(target):
            return 0                       # terminal prefix wrong, or too long already
        total = sum(count(form[:i] + rhs + form[i + 1:]) for rhs in grammar[form[i]])
        memo[form] = total
        return total
    return count((start,))

ambiguous = {"E": [("E", "+", "E"), ("E", "*", "E"), ("(", "E", ")"), ("a",)]}
layered = {"E": [("E", "+", "T"), ("T",)],
           "T": [("T", "*", "F"), ("F",)],
           "F": [("(", "E", ")"), ("a",)]}

for s in ["a+a*a", "a+a+a+a", "a*a+a*a", "(a+a)*a"]:
    print(f"{s:10} ambiguous grammar: {count_trees(ambiguous, 'E', s)} trees,"
          f"  layered grammar: {count_trees(layered, 'E', s)} tree")
```

Some context-free languages have **only** ambiguous grammars; they are called **inherently
ambiguous**. The standard example is $\{a^ib^jc^k : i = j \text{ or } j = k\}$: strings with
$i = j = k$ must, in any grammar, be generated in two essentially different ways. Deciding whether
a given grammar is ambiguous is undecidable in general (you will see what that means in
theory-281), so in practice parser generators accept restricted grammar classes, such as LL(1)
and LR(1), that are unambiguous by construction.

## Chomsky normal form

General grammars are awkward for algorithms: rules can be long, can erase ($A \to \varepsilon$),
or can rename ($A \to B$). A normal form removes all three.

:::definition Chomsky normal form
A grammar is in **Chomsky normal form** (**CNF**) if every rule has one of the forms

$$
A \to BC \qquad A \to a \qquad S \to \varepsilon,
$$

where $B$ and $C$ are variables other than the start variable, $a$ is a terminal, and only the
start variable may have an $\varepsilon$-rule.
:::

:::theorem
Every context-free grammar has an equivalent grammar in Chomsky normal form.
:::

:::proof
Transform the grammar in five steps, each of which preserves the language.

1. **START.** Add a new start variable $S_0 \to S$, so the start variable never appears on a
   right side.
2. **DEL.** Remove every rule $A \to \varepsilon$ with $A \ne S_0$. First compute the **nullable**
   variables (those with $A \Rightarrow^* \varepsilon$), then for every rule, add copies with every
   subset of its nullable occurrences deleted (but never add a new $\varepsilon$-rule, except
   $S_0 \to \varepsilon$ when $S$ is nullable). A derivation that used an erasing rule now uses the
   shorter copy instead.
3. **UNIT.** Remove every rule $A \to B$: for each pair with $A \Rightarrow^* B$ through unit rules
   only, and each non-unit rule $B \to \alpha$, add $A \to \alpha$.
4. **TERM.** In every right side of length $\ge 2$, replace each terminal $a$ by a new variable
   $X_a$ and add $X_a \to a$.
5. **BIN.** Replace each rule $A \to B_1 B_2 \cdots B_k$ with $k \ge 3$ by a chain
   $A \to B_1 Y_1$, $Y_1 \to B_2 Y_2$, ..., $Y_{k-2} \to B_{k-1}B_k$ with new variables $Y_i$.

Each step only replaces some derivations by equivalent ones that use the new rules, so the
language never changes, and at the end every rule has one of the CNF shapes. $\blacksquare$
:::

For example, $S \to aSb \mid \varepsilon$ becomes, after START, DEL, UNIT, TERM and BIN:

$$
S_0 \to AY \mid AB \mid \varepsilon, \quad S \to AY \mid AB, \quad Y \to SB, \quad A \to a, \quad B \to b .
$$

(DEL turned $S \to aSb$ into $S \to aSb \mid ab$; TERM introduced $A$ and $B$; BIN split $ASB$
into $AY$ with $Y \to SB$.) A useful consequence: in CNF, every derivation of a non-empty string
$w$ takes exactly $2|w| - 1$ steps ($|w| - 1$ binary splits and $|w|$ terminal rules), and its
parse tree is a binary tree.

## The CYK algorithm

How do you decide whether $w \in L(G)$? Trying derivations blindly may never stop. For a grammar
in CNF there is a clean dynamic programme, discovered independently by Cocke, Younger and Kasami
in the 1960s. The idea: a variable $A$ derives the substring $w_i \cdots w_j$ of length at least 2
exactly when some rule $A \to BC$ and some split point $k$ make $B$ derive $w_i \cdots w_k$ and
$C$ derive $w_{k+1} \cdots w_j$, both shorter. So fill in a table, for substrings of length 1,
then 2, and so on:

$$
T[i][j] = \{\, A : A \Rightarrow^* w_i \cdots w_j \,\}, \qquad
T[i][j] = \bigcup_{k=i}^{j-1} \{\, A : (A \to BC) \in R,\ B \in T[i][k],\ C \in T[k+1][j] \,\}.
$$

Finally $w \in L(G)$ iff $S \in T[1][n]$. There are $O(n^2)$ table entries, each combining $O(n)$
split points with every rule, so the running time is $O(n^3 \cdot |R|)$.

```python run
def cyk(cnf, start, w, show=False):
    n = len(w)
    if n == 0:
        return () in cnf.get(start, [])
    T = [[set() for _ in range(n)] for _ in range(n)]
    for i, c in enumerate(w):                                  # length-1 substrings
        T[i][i] = {A for A, rules in cnf.items() if (c,) in rules}
    for length in range(2, n + 1):
        for i in range(n - length + 1):
            j = i + length - 1
            for k in range(i, j):                              # split point
                for A, rules in cnf.items():
                    for rhs in rules:
                        if len(rhs) == 2 and rhs[0] in T[i][k] and rhs[1] in T[k + 1][j]:
                            T[i][j].add(A)
    if show:
        for length in range(n, 0, -1):                         # print as a triangle
            row = [",".join(sorted(T[i][i + length - 1])) or "-" for i in range(n - length + 1)]
            print(f"len {length}: " + "  ".join(f"{cell:8}" for cell in row))
    return start in T[0][n - 1]

anbn_cnf = {"S0": [("A", "Y"), ("A", "B"), ()],
            "S":  [("A", "Y"), ("A", "B")],
            "Y":  [("S", "B")],
            "A":  [("a",)], "B": [("b",)]}

print("aabb:", cyk(anbn_cnf, "S0", "aabb", show=True))
print()
for w in ["", "ab", "aaabbb", "aab", "abab", "ba"]:
    print(f"{w!r:9} {cyk(anbn_cnf, 'S0', w)}")
```

Read the triangle from the bottom: the bottom row says which variables produce each single
symbol; the top cell covers the whole string, and it contains the start variable.

:::example CYK by hand
**Problem.** Use CYK with the grammar above to decide whether `aabb` is in the language.

**Plan.** Fill $T[i][j]$ for lengths 1 to 4, positions numbered 1 to 4.

**Solution.**

1. Length 1: $T[1][1] = T[2][2] = \{A\}$, $T[3][3] = T[4][4] = \{B\}$.
2. Length 2: $T[1][2]$ needs $XY$ with $X \in \{A\}, Y \in \{A\}$: no rule $\to AA$, so empty.
   $T[2][3]$: $A$ then $B$, and $S \to AB$, $S_0 \to AB$, so $\{S, S_0\}$. $T[3][4]$: $BB$, empty.
3. Length 3: $T[1][3]$: splits $A \mid \{S,S_0\}$ (no rule $\to AS$) and $\emptyset \mid B$:
   empty. $T[2][4]$: splits $A \mid \emptyset$, and $\{S, S_0\} \mid B$, with $Y \to SB$: $\{Y\}$.
4. Length 4: $T[1][4]$: split after 1 gives $A \mid \{Y\}$, so $S \to AY$ and $S_0 \to AY$
   apply: $\{S, S_0\}$. The other splits involve empty cells.
5. $S_0 \in T[1][4]$, so `aabb` is in the language.

**Check.** The program prints the same triangle, with `S,S0` at the top. The table also contains
the parse tree: $S_0 \to AY$ split after position 1, $Y \to SB$ split after position 3,
$S \to AB$ on positions 2 to 3.
:::

CYK works for every context-free grammar (after conversion to CNF), which settles a big question:
**membership in a context-free language is decidable in polynomial time.** Compilers use faster,
linear-time parsers (LL and LR parsing, met in a later compilers module), but those only work for
restricted grammars; CYK and its relatives (Earley's algorithm) handle any grammar, ambiguous ones
included, which is why they are used for natural-language processing.

:::warning Common mistakes
1. **Forgetting the base case.** A grammar like $S \to aSb$ with no other rule generates nothing:
   no derivation ever ends. Every recursive variable needs a way out.
2. **Proving only one direction.** "Every generated string is balanced" shows soundness. You also
   need completeness: every balanced string is generated.
3. **Equating "ambiguous grammar" with "ambiguous language".** Many ambiguous grammars have an
   unambiguous equivalent (the expression grammar). Only inherently ambiguous languages do not.
4. **Using CYK on a grammar not in CNF.** The recurrence assumes every rule is $A \to BC$ or
   $A \to a$. Unit rules or $\varepsilon$-rules break it silently. Convert first.
5. **Off-by-one splits.** The split $k$ runs from $i$ to $j - 1$, so both parts are non-empty.
6. **Confusing derivation order with trees.** Different derivations (leftmost, rightmost, mixed)
   can share one parse tree. Ambiguity is about trees, equivalently about **leftmost** derivations.
:::

:::quiz Quick check
- q: "Which strings does the grammar $S \\to aSb \\mid ab$ generate? Select all that apply."
  type: multi
  options: ["`ab`", "`aabb`", "the empty string", "`abab`", "`aaabbb`"]
  answer: [A, B, E]
  solution: |
    1. $S \Rightarrow ab$ gives `ab`: A.
    2. $S \Rightarrow aSb \Rightarrow aabb$: B. Repeating gives $a^nb^n$ for $n \ge 1$, such as `aaabbb`: E.
    3. There is no $\varepsilon$-rule, so the empty string is not generated: C is out.
    4. Every derived string has all $a$s before all $b$s, so `abab` is out.
- q: "How many parse trees does `a*a*a` have in the grammar $E \\to E + E \\mid E * E \\mid (E) \\mid a$?"
  options: ["1", "2", "3", "5"]
  answer: B
  solution: |
    1. The root rule must be $E \to E * E$ (there is no `+`), splitting at the first or the second `*`.
    2. Split at the first: $a * (a * a)$; at the second: $(a * a) * a$. Each part has only one tree.
    3. So there are **2** trees, the number of ways to bracket a product of three factors (a Catalan number).
- q: "In Chomsky normal form, how many derivation steps does a string of length 5 need?"
  options: ["5", "9", "10", "It depends on the grammar"]
  answer: B
  solution: |
    1. Each rule $A \to BC$ adds one variable; each rule $A \to a$ turns one variable into a terminal.
    2. Going from 1 variable to 5 variables needs 4 binary steps, then 5 terminal steps.
    3. Total $2 \cdot 5 - 1 = 9$, for every CNF grammar.
- q: "What is the running time of CYK on a string of length $n$ for a fixed grammar?"
  options: ['$O(n)$', '$O(n^2)$', '$O(n^3)$', '$O(2^n)$']
  answer: C
  solution: |
    1. There are about $n^2/2$ cells, one for each substring.
    2. Each cell tries up to $n - 1$ split points, with a constant amount of work per rule.
    3. So $O(n^3)$ for a fixed grammar: C. Exponential time would be naive search over derivations, which CYK avoids by reusing the answers for substrings.
:::

## Exercises

These exercises use the grammar format of this lesson. The starters include the `generate` function
so you can test as you go.

:::exercise [easy] Palindromes
Write a grammar `pal` with start variable `"S"` that generates exactly the palindromes over
$\{a, b\}$, including the empty string.

```python starter
def generate(grammar, start, n):
    results, seen, todo = set(), set(), [(start,)]
    while todo:
        form = todo.pop()
        if form in seen: continue
        seen.add(form)
        i = next((k for k, s in enumerate(form) if s in grammar), None)
        if i is None:
            results.add("".join(form)); continue
        for rhs in grammar[form[i]]:
            new = form[:i] + rhs + form[i + 1:]
            if sum(s not in grammar for s in new) <= n and len(new) <= 2 * n + 2:
                todo.append(new)
    return results

pal = {"S": []}
```

```python tests
from itertools import product
truth = {"".join(t) for n in range(9) for t in product("ab", repeat=n) if "".join(t) == "".join(t)[::-1]}
assert generate(pal, "S", 8) == truth
```

:::solution
```python
def generate(grammar, start, n):
    results, seen, todo = set(), set(), [(start,)]
    while todo:
        form = todo.pop()
        if form in seen: continue
        seen.add(form)
        i = next((k for k, s in enumerate(form) if s in grammar), None)
        if i is None:
            results.add("".join(form)); continue
        for rhs in grammar[form[i]]:
            new = form[:i] + rhs + form[i + 1:]
            if sum(s not in grammar for s in new) <= n and len(new) <= 2 * n + 2:
                todo.append(new)
    return results

pal = {"S": [("a", "S", "a"), ("b", "S", "b"), ("a",), ("b",), ()]}
```
A palindrome of length at least 2 has equal first and last symbols wrapped around a shorter
palindrome; the base cases are the palindromes of length 0 and 1. Leaving out `("a",)` and
`("b",)` would generate only the even-length palindromes.
:::
:::

:::exercise [easy] More a's than b's
Write a grammar `more` with start `"S"` generating $\{a^ib^j : i \ge j \ge 0\}$.

```python starter
def generate(grammar, start, n):
    results, seen, todo = set(), set(), [(start,)]
    while todo:
        form = todo.pop()
        if form in seen: continue
        seen.add(form)
        i = next((k for k, s in enumerate(form) if s in grammar), None)
        if i is None:
            results.add("".join(form)); continue
        for rhs in grammar[form[i]]:
            new = form[:i] + rhs + form[i + 1:]
            if sum(s not in grammar for s in new) <= n and len(new) <= 2 * n + 2:
                todo.append(new)
    return results

more = {"S": []}
```

```python tests
truth = {"a" * i + "b" * j for i in range(9) for j in range(i + 1) if i + j <= 8}
assert generate(more, "S", 8) == truth
```

:::hint
Generate $a^jb^j$ in the middle, and some extra $a$s in front: $a^ib^j = a^{i-j}\,a^jb^j$.
:::

:::solution
```python
def generate(grammar, start, n):
    results, seen, todo = set(), set(), [(start,)]
    while todo:
        form = todo.pop()
        if form in seen: continue
        seen.add(form)
        i = next((k for k, s in enumerate(form) if s in grammar), None)
        if i is None:
            results.add("".join(form)); continue
        for rhs in grammar[form[i]]:
            new = form[:i] + rhs + form[i + 1:]
            if sum(s not in grammar for s in new) <= n and len(new) <= 2 * n + 2:
                todo.append(new)
    return results

more = {"S": [("a", "S"), ("T",)],
        "T": [("a", "T", "b"), ()]}
```
$S$ emits any number of extra $a$s and then hands over to $T$, which emits matched pairs. A
single variable also works: $S \to aS \mid aSb \mid \varepsilon$. That grammar is ambiguous
(`aab` can add its extra $a$ before or after the matched pair), while the two-variable version
is not: always the extra $a$s first.
:::
:::

:::exercise [medium] Your own CYK
Write `cyk(cnf, start, w)` returning whether `w` is generated by the CNF grammar `cnf` (format: a
dictionary from variables to lists of right sides, each either `(terminal,)`, `(B, C)` or `()`
for the start variable only).

```python starter
def cyk(cnf, start, w):
    pass
```

```python tests
anbn = {"S0": [("A", "Y"), ("A", "B"), ()], "S": [("A", "Y"), ("A", "B")],
        "Y": [("S", "B")], "A": [("a",)], "B": [("b",)]}
for n in range(6):
    assert cyk(anbn, "S0", "a" * n + "b" * n)
for w in ["a", "b", "ba", "aab", "abb", "abab", "aabbb"]:
    assert not cyk(anbn, "S0", w), w
# balanced brackets in CNF: S0 -> SS | LR | LX | eps, S -> SS | LR | LX, X -> SR, L -> (, R -> )
br = {"S0": [("S", "S"), ("L", "R"), ("L", "X"), ()], "S": [("S", "S"), ("L", "R"), ("L", "X")],
      "X": [("S", "R")], "L": [("(",)], "R": [(")",)]}
for w, ok in [("", True), ("()", True), ("(())()", True), ("(()", False), ("())(", False)]:
    assert cyk(br, "S0", w) == ok, w
```

:::hint
Index the table by start position and end position (0-based, inclusive). Handle the empty string
separately, then lengths 1, 2, ..., n.
:::

:::solution
```python
def cyk(cnf, start, w):
    n = len(w)
    if n == 0:
        return () in cnf.get(start, [])
    T = [[set() for _ in range(n)] for _ in range(n)]
    for i, c in enumerate(w):
        T[i][i] = {A for A, rules in cnf.items() if (c,) in rules}
    for length in range(2, n + 1):
        for i in range(n - length + 1):
            j = i + length - 1
            for k in range(i, j):
                for A, rules in cnf.items():
                    for rhs in rules:
                        if len(rhs) == 2 and rhs[0] in T[i][k] and rhs[1] in T[k + 1][j]:
                            T[i][j].add(A)
    return start in T[0][n - 1]
```
Cells are filled in order of increasing length, so when cell $(i, j)$ is computed every shorter
cell it depends on is already final. That ordering is the essence of dynamic programming. The
empty string is a special case because CNF allows $\varepsilon$ only through $S_0 \to \varepsilon$.
:::
:::

:::exercise [medium] From a DFA to a grammar
Write `dfa_to_grammar(dfa)` that returns a right-linear grammar (dictionary format, start variable
equal to the DFA's start state) generating the language of the DFA, following section 1. Use the
states themselves as variables; you may assume state names differ from the input symbols.

```python starter
def dfa_to_grammar(dfa):
    pass
```

```python tests
from itertools import product
def generate(grammar, start, n):
    results, seen, todo = set(), set(), [(start,)]
    while todo:
        form = todo.pop()
        if form in seen: continue
        seen.add(form)
        i = next((k for k, s in enumerate(form) if s in grammar), None)
        if i is None:
            results.add("".join(form)); continue
        for rhs in grammar[form[i]]:
            new = form[:i] + rhs + form[i + 1:]
            if sum(s not in grammar for s in new) <= n and len(new) <= 2 * n + 2:
                todo.append(new)
    return results
div3 = {"states": {"r0", "r1", "r2"}, "alphabet": {"0", "1"},
        "delta": {("r%d" % r, c): "r%d" % ((2 * r + int(c)) % 3) for r in range(3) for c in "01"},
        "start": "r0", "accept": {"r0"}}
G = dfa_to_grammar(div3)
truth = {"".join(t) for n in range(9) for t in product("01", repeat=n)
         if ((int("".join(t), 2) if t else 0) % 3 == 0)}
assert generate(G, "r0", 8) == truth
```

:::solution
```python
def dfa_to_grammar(dfa):
    grammar = {q: [] for q in dfa["states"]}
    for (q, c), r in dfa["delta"].items():
        grammar[q].append((c, r))          # q -> c r
    for q in dfa["accept"]:
        grammar[q].append(())              # q -> epsilon
    return grammar
```
By induction on $|w|$, $q \Rightarrow^* w\,r$ (with $r$ the only variable left) exactly when
$\hat\delta(q, w) = r$: each rule $q \to c\,r$ is one DFA step. The derivation can only finish by
$r \to \varepsilon$ with $r$ accepting, so $q_0 \Rightarrow^* w$ iff the DFA accepts $w$. This
proves that every regular language is context-free.
:::
:::

:::exercise [hard] Counting parse trees
Modify CYK so that instead of sets it stores **counts**: `C[i][j][A]` is the number of parse trees
with root $A$ and yield $w_i \cdots w_j$. Write `count_cyk(cnf, start, w)`. For the ambiguous
grammar $S \to SS \mid a$ (already in CNF), check that the number of trees for $a^n$ is the
Catalan number $C_{n-1} = \frac{1}{n}\binom{2n-2}{n-1}$.

```python starter
def count_cyk(cnf, start, w):
    pass
```

```python tests
from math import comb
G = {"S": [("S", "S"), ("a",)]}
for n in range(1, 13):
    assert count_cyk(G, "S", "a" * n) == comb(2 * n - 2, n - 1) // n, f"n={n}"
anbn = {"S0": [("A", "Y"), ("A", "B"), ()], "S": [("A", "Y"), ("A", "B")],
        "Y": [("S", "B")], "A": [("a",)], "B": [("b",)]}
assert count_cyk(anbn, "S0", "aaabbb") == 1, "an unambiguous grammar gives exactly one tree"
assert count_cyk(anbn, "S0", "aab") == 0
assert count_cyk(anbn, "S0", "") == 1
```

:::hint
A tree for $A$ over $w_i \cdots w_j$ chooses a rule $A \to BC$ and a split $k$, then any tree for
$B$ on the left part and any tree for $C$ on the right. Multiply, then add over rules and splits.
:::

:::solution
```python
from collections import defaultdict

def count_cyk(cnf, start, w):
    n = len(w)
    if n == 0:
        return 1 if () in cnf.get(start, []) else 0
    C = [[defaultdict(int) for _ in range(n)] for _ in range(n)]
    for i, c in enumerate(w):
        for A, rules in cnf.items():
            C[i][i][A] += rules.count((c,))
    for length in range(2, n + 1):
        for i in range(n - length + 1):
            j = i + length - 1
            for k in range(i, j):
                for A, rules in cnf.items():
                    for rhs in rules:
                        if len(rhs) == 2:
                            C[i][j][A] += C[i][k][rhs[0]] * C[k + 1][j][rhs[1]]
    return C[0][n - 1][start]
```
The set version asks "is there a tree?" (an OR over choices of an AND of sub-answers); the counting
version replaces OR by $+$ and AND by $\times$. Swapping the operations like this turns the same
dynamic programme into many algorithms (counting, most probable parse with probabilities, best
parse with weights). For $S \to SS \mid a$ the recurrence is $T(n) = \sum_{k=1}^{n-1} T(k)T(n-k)$
with $T(1) = 1$, the Catalan recurrence.
:::
:::

:::exercise [hard] Equal numbers of a's and b's
Prove that the grammar $S \to aSbS \mid bSaS \mid \varepsilon$ generates exactly
$E = \{w \in \{a,b\}^* : \#_a(w) = \#_b(w)\}$.

:::hint
Soundness: induction on the derivation. Completeness: strong induction on $|w|$, using
$h(x) = \#_a(x) - \#_b(x)$ for prefixes $x$ of $w$ and the **first** non-empty prefix with
$h = 0$, as in the balanced-brackets proof.
:::

:::solution
**Soundness.** By induction on the length of a derivation $S \Rightarrow^* w$. If the first step is
$S \to \varepsilon$, then $w = \varepsilon \in E$. If it is $S \to aSbS$, then $w = aubv$ where $u$
and $v$ are derived from $S$ by shorter derivations, so $u, v \in E$ by the induction hypothesis,
and $\#_a(w) = 1 + \#_a(u) + \#_a(v) = 1 + \#_b(u) + \#_b(v) = \#_b(w)$. The rule $S \to bSaS$ is
symmetric.

**Completeness.** By strong induction on $|w|$, for $w \in E$. If $w = \varepsilon$, use
$S \to \varepsilon$. Otherwise suppose $w$ starts with $a$ (the case $b$ is symmetric, using
$S \to bSaS$). Let $h(x) = \#_a(x) - \#_b(x)$. Along the prefixes of $w$, $h$ starts at $0$, becomes
$1$ after the first symbol, changes by $\pm 1$ at each step, and ends at $h(w) = 0$. Let $x$ be the
**shortest non-empty** prefix with $h(x) = 0$. The step that brought $h$ from $1$ to $0$ read a
$b$, so $x = aub$ for some $u$, and $h(u) = h(x) - 1 + 1 = 0$, that is $u \in E$. Write $w = aubv$;
then $h(v) = h(w) - h(x) = 0$, so $v \in E$. Both $u$ and $v$ are shorter than $w$, so by the
induction hypothesis $S \Rightarrow^* u$ and $S \Rightarrow^* v$, and therefore
$S \Rightarrow aSbS \Rightarrow^* aubv = w$. $\blacksquare$

Unlike the bracket proof, $u$ and $v$ need not satisfy any prefix condition, which is why both
rules $aSbS$ and $bSaS$ are needed. The grammar is ambiguous (try `abab`), but correctness does not
require unambiguity.
:::
:::

:::summary
- A **context-free grammar** has variables, terminals, rules $A \to \alpha$ and a start variable; $L(G)$ is the set of terminal strings derivable from the start. Rules can put symbols on both sides of a variable, which lets grammars match counts: $S \to aSb \mid \varepsilon$ gives $a^nb^n$.
- Every **regular** language is context-free (one variable per DFA state, **right-linear** rules), and some context-free languages are not regular.
- Prove a grammar correct in both directions: **soundness** by induction on derivations, **completeness** by strong induction on $|w|$, often with a "first return to zero" decomposition.
- A **parse tree** records the structure of a derivation; a grammar is **ambiguous** if some string has two. Precedence levels ($E$, $T$, $F$) remove the ambiguity of arithmetic.
- Every CFG can be put into **Chomsky normal form** ($A \to BC$, $A \to a$, $S_0 \to \varepsilon$) by the START, DEL, UNIT, TERM and BIN steps.
- The **CYK** algorithm decides membership for a CNF grammar in $O(n^3 |R|)$ time by dynamic programming over substrings; replacing OR/AND by $+/\times$ counts parse trees.
:::
