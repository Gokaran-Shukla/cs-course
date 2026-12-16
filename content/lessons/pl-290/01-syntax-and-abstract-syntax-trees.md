---
title: "Syntax and abstract syntax trees"
minutes: 75
objectives:
  - "Distinguish concrete syntax from abstract syntax, and represent programs as abstract syntax trees"
  - "Write a tokeniser with regular expressions and explain why tokens form a regular language"
  - "Turn an expression grammar into a recursive-descent parser, and handle precedence and associativity with precedence climbing"
  - "Read S-expressions into trees, and print trees back as text with the fewest brackets"
---

Type `2 + 3 * 4` into Python and you get `14`, not `20`. Type `2 ** 3 ** 2` and you get `512`,
not `64`. Type `-2 ** 2` and you get `-4`, while JavaScript refuses to run the same line at all.
Nothing in the characters themselves says which operation comes first: a program is just a
string. Before a language can do anything with your code it must decide what **shape** the code
has, and the answer to "what does this program mean?" starts with that shape. This module is
about how languages work, and you will learn it the way language designers do: by building one.
In this first lesson you turn text into trees.

## Concrete syntax, abstract syntax

The **concrete syntax** of a language is the text you type: keywords, brackets, spaces, operator
symbols. The **abstract syntax** is the structure that text describes, with all the punctuation
stripped away. The same abstract program can have many concrete forms:

| Language | Concrete syntax |
|---|---|
| Python, C, Java, JavaScript | `(price + tax) * qty` |
| Lisp, Scheme, Racket | `(* (+ price tax) qty)` |
| Forth, a calculator in RPN | `price tax + qty *` |
| Spoken English | "price plus tax, all times quantity" |

All four describe one tree:

```text
          *
        /   \
       +     qty
     /   \
  price   tax
```

This tree is an **abstract syntax tree** (**AST**): each internal node is an operation, its
children are the operands, and the leaves are numbers and names. Brackets have vanished, because
the tree's shape already says that the addition happens first. Compare this with a **parse
tree** from theory-280, which has a node for every grammar variable and every bracket: the AST
keeps only what matters for meaning.

Every language implementation starts with the same front end:

```text
 source text ──► tokeniser ──► tokens ──► parser ──► AST ──► interpreter, type checker, compiler...
 "(a+1)*b"                    ( a + 1 ) * b         ["*", ["+", "a", 1], "b"]
```

The **tokeniser** (also called a **lexer** or **scanner**) groups characters into **tokens**,
the words of the language. The **parser** groups tokens into a tree, following a grammar. Every
later stage, which is everything else in this module, works on the tree and never looks at the
text again.

We need a way to write ASTs in Python. Prog-212 used frozen dataclasses, which are excellent in
large programs. In this module we use something lighter that you can type and print easily:

* a number is a Python `int`, and `True` and `False` are the booleans;
* a variable name is a Python `str`, such as `"price"`;
* an operation is a Python **list** whose first element names the operation, followed by the
  children: `["*", ["+", "price", "tax"], "qty"]`.

This is exactly how Lisp represents programs, and it means that Python's `match` statement can
take a tree apart in one line: `case ["+", left, right]:`.

## Tokenising with regular expressions

The tokens of nearly every language form a **regular language**: numbers are `[0-9]+`, names are
`[A-Za-z_][A-Za-z0-9_]*`, and so on. That is why tokenisers are built from regular expressions
(theory-280, lesson 4), and why a tokeniser can run as a single DFA. Python's `re` module lets
you combine one pattern per kind of token, each in a **named group**, and ask which group
matched:

```python run
import re

TOKEN_SPEC = [
    ("NUM",   r"\d+"),
    ("NAME",  r"[A-Za-z_]\w*"),
    ("OP",    r"==|<=|[-+*/^()<=]"),
    ("SKIP",  r"\s+"),
    ("ERROR", r"."),            # anything else is a mistake
]
MASTER = re.compile("|".join(f"(?P<{kind}>{rx})" for kind, rx in TOKEN_SPEC))

def tokenize(src):
    tokens = []
    for m in MASTER.finditer(src):
        kind, text = m.lastgroup, m.group()
        if kind == "SKIP":
            continue
        if kind == "ERROR":
            raise SyntaxError(f"unexpected character {text!r} at position {m.start()}")
        tokens.append((kind, text))
    return tokens

print(tokenize("price*(1 + rate) - 42"))
print(tokenize("x<=10 == y"))
try:
    tokenize("cost = 3 $ 4")
except SyntaxError as err:
    print("SyntaxError:", err)
```

Two details matter. First, `re` tries the alternatives **in order** and takes the first one that
matches, so `==` must come before `=`; otherwise `x == y` would tokenise as `x`, `=`, `=`, `y`.
Real tokenisers follow the **maximal munch** rule (take the longest possible token), and putting
longer operators first is how you get it with ordered alternation. Second, whitespace is matched
and thrown away, which is why `2+3` and `2 + 3` mean the same in most languages. (Python is an
exception for spaces at the start of a line: its tokeniser turns indentation into `INDENT` and
`DEDENT` tokens.)

## From grammar to recursive-descent parser

Theory-280 (lesson 6) removed the ambiguity of arithmetic by giving each precedence level its own
variable:

$$
E \to E + T \mid E - T \mid T, \qquad T \to T * F \mid T / F \mid F, \qquad F \to \texttt{num} \mid \texttt{name} \mid (E) \mid -F .
$$

A **recursive-descent parser** turns each variable into a function that reads the tokens for
that variable and returns its tree. There is one snag. The rule $E \to E + T$ is
**left-recursive**: a function `expr()` that starts by calling `expr()` recurses forever without
reading a token. The cure is to notice what the rule generates, a $T$ followed by any number of
$+T$ or $-T$, and write it as a loop:

```text
expr   → term   (("+" | "-") term)*
term   → factor (("*" | "/") factor)*
factor → NUM | NAME | "(" expr ")" | "-" factor
```

Building the tree inside the loop, with the tree so far as the left child, makes the operators
group to the left, as the grammar demands.

```python run
import re

def tokenize(src):
    tokens = re.findall(r"\d+|[A-Za-z_]\w*|\S", src)
    return tokens + ["<end>"]

class Parser:
    def __init__(self, src):
        self.tokens = tokenize(src)
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def expect(self, tok):
        got = self.advance()
        if got != tok:
            raise SyntaxError(f"expected {tok!r} but found {got!r}")

    def parse(self):
        tree = self.expr()
        if self.peek() != "<end>":
            raise SyntaxError(f"unexpected {self.peek()!r} after expression")
        return tree

    def expr(self):                     # expr -> term (("+" | "-") term)*
        left = self.term()
        while self.peek() in ("+", "-"):
            op = self.advance()
            left = [op, left, self.term()]
        return left

    def term(self):                     # term -> factor (("*" | "/") factor)*
        left = self.factor()
        while self.peek() in ("*", "/"):
            op = self.advance()
            left = [op, left, self.factor()]
        return left

    def factor(self):                   # factor -> NUM | NAME | "(" expr ")" | "-" factor
        tok = self.advance()
        if tok.isdigit():
            return int(tok)
        if tok[0].isalpha() or tok[0] == "_":
            return tok
        if tok == "(":
            inner = self.expr()
            self.expect(")")
            return inner
        if tok == "-":
            return ["neg", self.factor()]
        raise SyntaxError(f"unexpected {tok!r}")

for src in ["2 + 3 * 4", "(2 + 3) * 4", "a - b - c", "-x * (y + 1)"]:
    print(f"{src:14} => {Parser(src).parse()}")

for bad in ["2 + * 3", "(1 + 2", "1 2"]:
    try:
        Parser(bad).parse()
    except SyntaxError as err:
        print(f"{bad:14} => SyntaxError: {err}")
```

Look at `2 + 3 * 4`: `expr` asks `term` for its left operand, `term` reads `2` and sees `+`,
which is not its business, so it returns. `expr` consumes `+` and asks `term` again; this time
`term` reads `3`, sees `*`, and builds `["*", 3, 4]` before returning. The multiplication ends up
**deeper** in the tree, so it happens first. Precedence comes for free from which function
handles which operator.

:::example Tracing left associativity
**Problem.** Show that the parser reads `10 - 4 - 3` as $(10 - 4) - 3 = 3$ and not as
$10 - (4 - 3) = 9$.

**Plan.** Follow the loop in `expr` one iteration at a time, writing down `left` after each.

**Solution.**

1. `expr` calls `term`, which returns `10`. Now `left = 10`.
2. The next token is `-`, so the loop runs: it consumes `-`, calls `term` (which returns `4`) and
   sets `left = ["-", 10, 4]`.
3. The next token is `-` again: it consumes it, `term` returns `3`, and
   `left = ["-", ["-", 10, 4], 3]`.
4. The next token is `<end>`, so the loop stops and returns `left`.

**Check.** The first subtraction is the inner, left child, so it is done first:
$(10 - 4) - 3 = 3$. If you had written the loop as recursion, `left = [op, left, self.expr()]`,
you would get `["-", 10, ["-", 4, 3]]`, which is 9: a **right-associative** parse and a classic
bug.
:::

## Precedence climbing

Recursive descent needs one function per precedence level. C has fifteen levels, which means
fifteen nearly identical functions. **Precedence climbing** (a close cousin of the **Pratt
parser**, used in many production compilers) handles every binary operator with one function and
a table. Each operator has a **binding power**, and `parse_expr(min_prec)` only accepts operators
that bind at least that tightly:

* after reading an operator of precedence $p$, a **left-associative** operator parses its right
  operand with minimum $p + 1$, so another operator of the same level cannot sneak into the right
  operand and must wait for the loop;
* a **right-associative** operator parses its right operand with minimum $p$, so the same
  operator *can* continue on the right.

```python run
import re

BINARY = {                     # operator: (precedence, associativity)
    "+": (10, "left"), "-": (10, "left"),
    "*": (20, "left"), "/": (20, "left"),
    "^": (30, "right"),
}
UNARY_MINUS = 25               # tighter than *, looser than ^

def parse(src):
    tokens = re.findall(r"\d+|[A-Za-z_]\w*|\S", src) + ["<end>"]
    pos = 0

    def atom():
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        if tok.isdigit():
            return int(tok)
        if tok[0].isalpha() or tok[0] == "_":
            return tok
        if tok == "(":
            inner = expr(0)
            if tokens[pos] != ")":
                raise SyntaxError(f"expected ')' but found {tokens[pos]!r}")
            pos += 1
            return inner
        if tok == "-":
            return ["neg", expr(UNARY_MINUS)]
        raise SyntaxError(f"unexpected {tok!r}")

    def expr(min_prec):
        nonlocal pos
        left = atom()
        while tokens[pos] in BINARY and BINARY[tokens[pos]][0] >= min_prec:
            op = tokens[pos]
            prec, assoc = BINARY[op]
            pos += 1
            right = expr(prec + 1 if assoc == "left" else prec)
            left = [op, left, right]
        return left

    tree = expr(0)
    if tokens[pos] != "<end>":
        raise SyntaxError(f"unexpected {tokens[pos]!r}")
    return tree

for src in ["1 + 2 * 3", "8 - 4 - 2", "2 ^ 3 ^ 2", "-2 ^ 2", "-a * b"]:
    print(f"{src:10} => {parse(src)}")
```

`2 ^ 3 ^ 2` parses as `2 ^ (3 ^ 2)`, the mathematical convention for powers, and `-2 ^ 2` as
`-(2 ^ 2)`, matching Python's `-2 ** 2 == -4`. Adding a new operator now means adding one row to
the table. Languages disagree on these choices, and some refuse to choose:

```javascript run
console.log(2 ** 3 ** 2);      // right-associative, like maths: 512
console.log((-2) ** 2);        // brackets make the intent clear: 4
try {
  eval("-2 ** 2");             // JavaScript rejects this as ambiguous
} catch (e) {
  console.log(e.name + ": " + e.message);
}
```

JavaScript's designers decided that readers could not be trusted to know whether `-2 ** 2` meant
$-4$ or $4$, so they made it a syntax error. That is a language-design decision, not a law of
nature, and it is the kind of decision this module teaches you to see.

## Growing the language: keywords, `let` and `if`

Real languages have more than arithmetic. Here is a small expression language, which this
module calls **Fun**, with local definitions and conditionals:

```text
expr    → "let" NAME "=" expr "in" expr
        | "if" expr "then" expr "else" expr
        | compare
compare → sum ("<" sum | "==" sum)?
sum     → arithmetic as before
```

Three new ideas appear. **Keywords** such as `let` and `in` look like names, so the parser must
check for them before treating a token as a variable; a name that is reserved this way is a
**reserved word**, which is why you cannot call a Python variable `if`. A **prefix keyword** tells
the parser immediately which rule applies, so no backtracking is needed; grammars with this
property are called **LL(1)**: one token of lookahead decides every choice. And `let` and `if`
sit at the *lowest* precedence, so `let x = 1 in x + 2` means `let x = 1 in (x + 2)`: the body of
a `let` extends as far to the right as possible.

The trees use the same list form: `let x = e1 in e2` becomes `["let", ["x", e1], e2]` and
`if c then a else b` becomes `["if", c, a, b]`.

```python run
import re

KEYWORDS = {"let", "in", "if", "then", "else", "true", "false"}

def parse(src):
    tokens = re.findall(r"\d+|[A-Za-z_]\w*|==|\S", src) + ["<end>"]
    pos = 0

    def peek():
        return tokens[pos]

    def advance():
        nonlocal pos
        pos += 1
        return tokens[pos - 1]

    def expect(tok):
        got = advance()
        if got != tok:
            raise SyntaxError(f"expected {tok!r} but found {got!r}")

    def expr():
        if peek() == "let":
            advance()
            name = advance()
            if not name.isidentifier() or name in KEYWORDS:
                raise SyntaxError(f"bad variable name {name!r}")
            expect("=")
            rhs = expr()
            expect("in")
            return ["let", [name, rhs], expr()]
        if peek() == "if":
            advance()
            cond = expr()
            expect("then")
            yes = expr()
            expect("else")
            return ["if", cond, yes, expr()]
        return compare()

    def compare():
        left = arith()
        if peek() in ("<", "=="):
            op = advance()
            return [op, left, arith()]
        return left

    def arith():
        left = term()
        while peek() in ("+", "-"):
            op = advance()
            left = [op, left, term()]
        return left

    def term():
        left = factor()
        while peek() in ("*", "/"):
            op = advance()
            left = [op, left, factor()]
        return left

    def factor():
        tok = advance()
        if tok.isdigit():
            return int(tok)
        if tok in ("true", "false"):
            return tok == "true"
        if tok.isidentifier() and tok not in KEYWORDS:
            return tok
        if tok == "(":
            inner = expr()
            expect(")")
            return inner
        raise SyntaxError(f"unexpected {tok!r}")

    tree = expr()
    if peek() != "<end>":
        raise SyntaxError(f"unexpected {peek()!r}")
    return tree

print(parse("let x = 5 in x * x + 1"))
print(parse("if n < 2 then 1 else n * 2"))
print(parse("let a = 1 in let b = a + 1 in if a == b then true else false"))
try:
    parse("let in = 3 in in")
except SyntaxError as err:
    print("SyntaxError:", err)
```

## S-expressions: syntax you can see through

Writing a parser for every experiment is slow. Lisp's inventors found a way out in 1958: write
the AST itself, fully bracketed, with the operator first. These **S-expressions** (symbolic
expressions) need no precedence rules at all:

| Fun (infix) | S-expression | Python AST |
|---|---|---|
| `2 + 3 * 4` | `(+ 2 (* 3 4))` | `["+", 2, ["*", 3, 4]]` |
| `let x = 5 in x * x` | `(let (x 5) (* x x))` | `["let", ["x", 5], ["*", "x", "x"]]` |
| `if a < b then a else b` | `(if (< a b) a b)` | `["if", ["<", "a", "b"], "a", "b"]` |

The reader for S-expressions fits in fifteen lines, and the rest of this module uses it so that
you can concentrate on what programs **mean**. (The module project asks you to put the infix
parser back on the front.)

```python run
def read(src):
    """Turn S-expression text into nested Python lists."""
    tokens = src.replace("(", " ( ").replace(")", " ) ").split()
    def parse(i):
        if i >= len(tokens):
            raise SyntaxError("unexpected end of input: missing ')'?")
        tok = tokens[i]
        if tok == "(":
            items, i = [], i + 1
            while i < len(tokens) and tokens[i] != ")":
                item, i = parse(i)
                items.append(item)
            if i >= len(tokens):
                raise SyntaxError("missing ')'")
            return items, i + 1
        if tok == ")":
            raise SyntaxError("unexpected ')'")
        return atom(tok), i + 1
    tree, end = parse(0)
    if end != len(tokens):
        raise SyntaxError(f"extra input after expression: {tokens[end]!r}")
    return tree

def atom(tok):
    if tok == "true":
        return True
    if tok == "false":
        return False
    try:
        return int(tok)
    except ValueError:
        return tok          # a name

print(read("(+ 2 (* 3 4))"))
print(read("(let (x 5) (* x x))"))
print(read("(if (< a b) true false)"))
```

Notice that the infix parser and the S-expression reader produce **the same trees**. That is the
point of abstract syntax: everything downstream is shared, and the surface syntax is a
replaceable skin.

Going the other way, from tree to text, is called **unparsing** or **pretty-printing**. Every
error message that quotes your code, every code formatter and every refactoring tool needs it.

:::example Printing with the fewest brackets
**Problem.** Write `show(tree)` that turns an arithmetic AST back into infix text with only the
brackets that are needed, so that parsing the output gives back the same tree.

**Plan.** A child needs brackets when its operator binds **more loosely** than its parent's,
like the `+` in `(1 + 2) * 3`. For left-associative operators there is one more case: a
**right** child with the **same** precedence, as in `1 - (2 - 3)`, needs brackets, because without
them the parser would group to the left. So `show` must know the parent's precedence and which
side the child is on.

**Solution.**

1. Leaves print as themselves.
2. For a node `[op, a, b]`, show `a` as a left child and `b` as a right child of precedence `p`.
3. Wrap the result in brackets if `p` is lower than the parent's precedence, or equal to it on the
   right.

```python run
import re

PREC = {"+": 1, "-": 1, "*": 2, "/": 2}

def show(e, parent=0, right_child=False):
    if not isinstance(e, list):
        return str(e)
    op, a, b = e
    p = PREC[op]
    text = f"{show(a, p)} {op} {show(b, p, True)}"
    needs = p < parent or (p == parent and right_child)
    return f"({text})" if needs else text

def parse(src):                      # the recursive-descent parser, compactly
    toks = re.findall(r"\d+|\w+|\S", src) + ["<end>"]
    pos = 0
    def level(ops, sub):
        nonlocal pos
        left = sub()
        while toks[pos] in ops:
            op = toks[pos]; pos += 1
            left = [op, left, sub()]
        return left
    def factor():
        nonlocal pos
        tok = toks[pos]; pos += 1
        if tok == "(":
            e = expr(); pos += 1     # skip ")"
            return e
        return int(tok) if tok.isdigit() else tok
    term = lambda: level(("*", "/"), factor)
    expr = lambda: level(("+", "-"), term)
    return expr()

trees = [["*", ["+", 1, 2], 3],
         ["-", 1, ["-", 2, 3]],
         ["-", ["-", 1, 2], 3],
         ["+", "a", ["*", "b", ["-", "c", "d"]]]]
for t in trees:
    text = show(t)
    print(f"{text:20} round trip ok: {parse(text) == t}")
```

**Check.** `["-", ["-", 1, 2], 3]` prints as `1 - 2 - 3` with no brackets, because the left child
of a left-associative operator needs none, while `["-", 1, ["-", 2, 3]]` keeps them. Every tree
survives the round trip text → tree, which is the property that matters.
:::

:::warning Common mistakes
1. **Left recursion in a recursive-descent parser.** Translating $E \to E + T$ literally into
   `def expr(): left = expr(); ...` recurses forever. Turn left recursion into a loop.
2. **Getting associativity backwards.** Recursing on the right (`[op, left, self.expr()]`) makes
   `10 - 4 - 3` equal 9. Check every operator with a three-operand example.
3. **Wrong order of token patterns.** With ordered alternation, `=` before `==` splits `==` into two
   tokens, and `\w+` before a keyword check turns `if` into a variable. Put longer patterns first
   and check names against the keyword set.
4. **Forgetting the end of input.** A parser that stops after one expression accepts `1 2` as `1`.
   Always check that every token was consumed.
5. **`True` is an `int` in Python.** `isinstance(True, int)` is `True`, so code that tests
   `isinstance(e, int)` before checking for booleans treats `true` as the number 1. Test for
   `bool` first. You will meet this again in the interpreter.
6. **Confusing parse trees with ASTs.** An AST has no nodes for brackets or for grammar variables
   such as $T$ and $F$. If your tree contains `"("`, it is not abstract yet.
:::

:::quiz Quick check
- q: "Using the precedence-climbing table in this lesson, what tree does `8 / 4 / 2` produce?"
  options: ["`[\"/\", 8, [\"/\", 4, 2]]`", "`[\"/\", [\"/\", 8, 4], 2]`", "`[\"/\", 8, 4, 2]`", "A syntax error, because `/` is ambiguous"]
  answer: B
  solution: |
    1. `/` is left-associative with precedence 20.
    2. After reading `8 /`, the right operand is parsed with minimum precedence 21, so it stops at `4`: the second `/` (precedence 20) is too weak to join.
    3. Back in the loop, `left = ["/", 8, 4]`, then the second `/` gives **`["/", ["/", 8, 4], 2]`** (B), which is $(8/4)/2 = 1$.
    4. A is the right-associative parse ($8/(4/2) = 4$); C is not a binary tree; D is wrong because the table resolves the choice.
- q: "Why does a recursive-descent parser turn the rule $E \\to E + T$ into a loop?"
  options: ["Loops are faster than recursion", "Calling `expr()` first would recurse forever without consuming a token", "The rule is ambiguous", "Python has no recursion limit for loops"]
  answer: B
  solution: |
    1. A function for $E$ that begins by calling itself makes no progress: it never reads a token before the next call.
    2. That is **left recursion**, and it causes infinite recursion (B).
    3. Speed (A) is not the reason; the layered grammar is not ambiguous (C); D is not a reason at all.
- q: "Which of these become different ASTs? Select all that apply."
  type: multi
  options: ["`(a + b) * c` and `a + b * c`", "`a + b` and `(a + b)`", "`(+ a (* b c))` read as an S-expression and `a + b * c` parsed as infix", "`a - b - c` and `a - (b - c)`"]
  answer: [A, D]
  solution: |
    1. A: the first multiplies the sum by `c`, the second adds `a` to a product: different trees.
    2. B: brackets around a whole expression change nothing; both are `["+", "a", "b"]`.
    3. C: both give `["+", "a", ["*", "b", "c"]]`, the same tree from two concrete syntaxes.
    4. D: left associativity makes the first `["-", ["-", "a", "b"], "c"]`, different from the second. So **A and D**.
- q: "Why do tokenisers use regular expressions while parsers need grammars?"
  options: ["Tokens such as numbers and names form regular languages, but nested brackets do not", "Regular expressions are faster to type", "Grammars cannot describe numbers", "Parsers never need lookahead"]
  answer: A
  solution: |
    1. Each kind of token (digits, identifiers, operators) is a regular language, recognisable by a DFA.
    2. Balanced, nested brackets are not regular (theory-280, lesson 5), so the parser needs a context-free grammar. That is **A**.
    3. B is not a reason; C is false (a grammar can describe numbers, it is just overkill); D is false, since a parser looks at the next token to choose a rule.
:::

## Exercises

:::exercise [easy] Count the nodes
Write `size(tree)` that returns the number of nodes in an AST: every number, boolean and name
counts as 1, and every list counts as 1 plus the sizes of its children (all elements except the
first, which is the operator's name).

```python starter
def size(tree):
    # your code here
    pass
```

```python tests
assert size(5) == 1
assert size("x") == 1
assert size(["+", 1, 2]) == 3, "a node with two leaf children has size 3"
assert size(["+", 1, ["*", 2, "x"]]) == 5
assert size(["neg", ["neg", "y"]]) == 3
assert size(["if", True, 1, 2]) == 4
```

:::solution
```python
def size(tree):
    if not isinstance(tree, list):
        return 1
    return 1 + sum(size(child) for child in tree[1:])
```
This is structural recursion over the tree (prog-212, lesson 3): one case for leaves, one for
nodes. Skipping `tree[0]` matters, because the operator name is a label on the node, not a child.
:::
:::

:::exercise [easy] Longest match first
Write `tokenize(src)` returning a list of token strings. Tokens are: whole numbers, names
(letters, digits and `_`, not starting with a digit), the two-character operators `**`, `==`,
`<=`, `>=` and `!=`, and any other single non-space character. Spaces separate tokens and are
dropped.

```python starter
import re

def tokenize(src):
    # your code here
    pass
```

```python tests
assert tokenize("a**2 <= b") == ["a", "**", "2", "<=", "b"]
assert tokenize("x==y!=z") == ["x", "==", "y", "!=", "z"]
assert tokenize("f(x1, _y)") == ["f", "(", "x1", ",", "_y", ")"]
assert tokenize("3*4") == ["3", "*", "4"]
assert tokenize("a >= b > c") == ["a", ">=", "b", ">", "c"]
assert tokenize("") == []
```

:::hint
Use `re.findall` with one alternation. The two-character operators must appear **before** the
catch-all single character `\S`.
:::

:::solution
```python
import re

def tokenize(src):
    return re.findall(r"\d+|[A-Za-z_]\w*|\*\*|==|<=|>=|!=|\S", src)
```
`re.findall` scans left to right and, at each position, tries the alternatives in order. Putting
`\*\*` before `\S` means `**` is taken as one token (maximal munch); with the order reversed, `\S`
would match the first `*` alone. `*` must be escaped because it is a regex operator.
:::
:::

:::exercise [medium] More operators for the table
Below is the precedence-climbing parser from this lesson. Extend it so that `%` (remainder) has
the same precedence and associativity as `*`, and `<` binds more loosely than `+` and is
**non-associative**: `a < b < c` must raise `SyntaxError`.

```python starter
import re

BINARY = {"+": (10, "left"), "-": (10, "left"),
          "*": (20, "left"), "/": (20, "left"),
          "^": (30, "right")}

def parse(src):
    tokens = re.findall(r"\d+|[A-Za-z_]\w*|\S", src) + ["<end>"]
    pos = 0
    def atom():
        nonlocal pos
        tok = tokens[pos]; pos += 1
        if tok.isdigit():
            return int(tok)
        if tok == "(":
            inner = expr(0); pos += 1
            return inner
        if tok == "-":
            return ["neg", expr(25)]
        return tok
    def expr(min_prec):
        nonlocal pos
        left = atom()
        while tokens[pos] in BINARY and BINARY[tokens[pos]][0] >= min_prec:
            op = tokens[pos]; prec, assoc = BINARY[op]; pos += 1
            right = expr(prec + 1 if assoc == "left" else prec)
            left = [op, left, right]
        return left
    tree = expr(0)
    if tokens[pos] != "<end>":
        raise SyntaxError(f"unexpected {tokens[pos]!r}")
    return tree
```

```python tests
assert parse("7 % 3 * 2") == ["*", ["%", 7, 3], 2]
assert parse("1 + 2 < 3 * 4") == ["<", ["+", 1, 2], ["*", 3, 4]]
assert parse("2 ^ 3 ^ 2") == ["^", 2, ["^", 3, 2]]
assert parse("a < b") == ["<", "a", "b"]
try:
    parse("a < b < c")
    assert False, "a < b < c should be a SyntaxError"
except SyntaxError:
    pass
```

:::hint
`%` is one new table row. For `<`, give it precedence 5 and a third kind of associativity,
`"none"`. Parse its right operand with minimum `prec + 1`; then, after building the node, check
whether the next token is another operator of the **same** precedence.
:::

:::solution
```python
import re

BINARY = {"<": (5, "none"),
          "+": (10, "left"), "-": (10, "left"),
          "*": (20, "left"), "/": (20, "left"), "%": (20, "left"),
          "^": (30, "right")}

def parse(src):
    tokens = re.findall(r"\d+|[A-Za-z_]\w*|\S", src) + ["<end>"]
    pos = 0
    def atom():
        nonlocal pos
        tok = tokens[pos]; pos += 1
        if tok.isdigit():
            return int(tok)
        if tok == "(":
            inner = expr(0); pos += 1
            return inner
        if tok == "-":
            return ["neg", expr(25)]
        return tok
    def expr(min_prec):
        nonlocal pos
        left = atom()
        while tokens[pos] in BINARY and BINARY[tokens[pos]][0] >= min_prec:
            op = tokens[pos]; prec, assoc = BINARY[op]; pos += 1
            right = expr(prec if assoc == "right" else prec + 1)
            left = [op, left, right]
            if assoc == "none" and tokens[pos] in BINARY and BINARY[tokens[pos]][0] == prec:
                raise SyntaxError(f"{op!r} cannot be chained")
        return left
    tree = expr(0)
    if tokens[pos] != "<end>":
        raise SyntaxError(f"unexpected {tokens[pos]!r}")
    return tree
```
A non-associative operator parses its right side like a left-associative one (so the right
operand cannot contain another `<`), and then refuses a second operator of its level on the left.
This is the choice OCaml and Haskell make for comparisons. Python instead gives `a < b < c` the
special meaning `a < b and b < c`, which is a fourth option: a **chained** comparison.
:::
:::

:::exercise [medium] Back to S-expressions
Write `to_sexpr(tree)` that turns an AST into S-expression text with single spaces, the
inverse of `read`. Booleans print as `true` and `false`.

```python starter
def to_sexpr(tree):
    # your code here
    pass
```

```python tests
assert to_sexpr(42) == "42"
assert to_sexpr("x") == "x"
assert to_sexpr(True) == "true"
assert to_sexpr(["+", 1, ["*", 2, "x"]]) == "(+ 1 (* 2 x))"
assert to_sexpr(["let", ["x", 5], ["*", "x", "x"]]) == "(let (x 5) (* x x))"
assert to_sexpr(["if", False, 1, ["neg", 2]]) == "(if false 1 (neg 2))"
assert to_sexpr([]) == "()"
```

:::hint
Check for `bool` before anything else (remember that `True` is also an `int`). A list becomes
`"(" + " ".join(...) + ")"` over the S-expressions of **all** its elements, including the first.
:::

:::solution
```python
def to_sexpr(tree):
    if isinstance(tree, bool):
        return "true" if tree else "false"
    if isinstance(tree, list):
        return "(" + " ".join(to_sexpr(t) for t in tree) + ")"
    return str(tree)
```
Unlike `size`, this visits the operator name too, because `["let", ["x", 5], ...]` shows that
not every list starts with an operator: the binding `["x", 5]` is just a pair. S-expressions do
not care; they print every list the same way, which is their whole charm.
:::
:::

:::exercise [hard] Constant folding
A compiler simplifies an AST before running it. Write `fold(tree)` that returns a new tree in
which every `+`, `-` or `*` node whose two children are (after folding) both numbers is replaced
by its value, and also applies `x * 1 → x`, `1 * x → x`, `x + 0 → x`, `0 + x → x` and
`x * 0 → 0`, `0 * x → 0` when `x` is any tree. Other nodes keep their shape with folded children.
Do not change the input.

```python starter
def fold(tree):
    # your code here
    pass
```

```python tests
assert fold(["+", 1, 2]) == 3
assert fold(["*", ["+", 1, 2], "x"]) == ["*", 3, "x"]
assert fold(["*", "x", ["-", 3, 2]]) == "x", "x * (3 - 2) folds to x"
assert fold(["+", ["*", 0, "y"], "z"]) == "z"
assert fold(["-", "a", ["+", 0, 0]]) == ["-", "a", 0]
assert fold(["neg", ["+", 2, 2]]) == ["neg", 4]
t = ["+", ["+", 1, 1], "q"]
fold(t)
assert t == ["+", ["+", 1, 1], "q"], "fold must not change its argument"
```

:::hint
Fold the children first (bottom-up), then look at the node. A `match` statement with cases such
as `case ["*", 1, x]` expresses the identities neatly. Be careful that `True` is an `int`: test
numbers with `type(x) is int`.
:::

:::solution
```python
def is_num(x):
    return type(x) is int

def fold(tree):
    if not isinstance(tree, list):
        return tree
    node = [tree[0]] + [fold(child) for child in tree[1:]]
    match node:
        case ["+", a, b] if is_num(a) and is_num(b):
            return a + b
        case ["-", a, b] if is_num(a) and is_num(b):
            return a - b
        case ["*", a, b] if is_num(a) and is_num(b):
            return a * b
        case ["*", 0, _] | ["*", _, 0]:
            return 0
        case ["*", 1, x] | ["*", x, 1] | ["+", 0, x] | ["+", x, 0]:
            return x
    return node
```
Folding bottom-up means that by the time we inspect a node, its children are already as simple
as they can be, so `x * (3 - 2)` first becomes `x * 1` and then `x`. Building `node` as a new list
leaves the input untouched. One caution a real compiler must respect: `x * 0 → 0` is only safe if
evaluating `x` has no side effects and cannot fail, which is true in this little language but not
in one where `x` could be a call to `print`.
:::
:::

:::exercise [hard] Function calls
Extend the recursive-descent parser so that a name followed immediately by `(` is a **function
call** with zero or more comma-separated arguments, each a full expression. `f(x, y + 1)` becomes
`["call", "f", "x", ["+", "y", 1]]` and `g()` becomes `["call", "g"]`. Calls bind tighter than
any operator, and the result of a call can itself be called: `f(1)(2)` is
`["call", ["call", "f", 1], 2]`, so the callee in a call node may be any tree.

```python starter
import re

def parse(src):
    toks = re.findall(r"\d+|[A-Za-z_]\w*|\S", src) + ["<end>"]
    pos = 0
    def peek():
        return toks[pos]
    def advance():
        nonlocal pos
        pos += 1
        return toks[pos - 1]
    def expect(t):
        if advance() != t:
            raise SyntaxError(f"expected {t!r}")
    def expr():
        left = term()
        while peek() in ("+", "-"):
            op = advance()
            left = [op, left, term()]
        return left
    def term():
        left = factor()
        while peek() in ("*", "/"):
            op = advance()
            left = [op, left, factor()]
        return left
    def factor():
        tok = advance()
        if tok.isdigit():
            return int(tok)
        if tok == "(":
            e = expr()
            expect(")")
            return e
        return tok
    tree = expr()
    if peek() != "<end>":
        raise SyntaxError(f"unexpected {peek()!r}")
    return tree
```

```python tests
assert parse("f(x, y + 1)") == ["call", "f", "x", ["+", "y", 1]]
assert parse("g()") == ["call", "g"]
assert parse("2 * f(3) + 1") == ["+", ["*", 2, ["call", "f", 3]], 1]
assert parse("f(1)(2)") == ["call", ["call", "f", 1], 2]
assert parse("max(a, max(b, c))") == ["call", "max", "a", ["call", "max", "b", "c"]]
assert parse("(h)(4)") == ["call", "h", 4]
try:
    parse("f(1, 2")
    assert False, "missing ) should be a SyntaxError"
except SyntaxError:
    pass
```

:::hint
Add a **postfix** step: after `factor` has read an atom, loop while the next token is `(`. Each
time round, read the arguments (an empty list if the next token is `)`, otherwise `expr()`
followed by more `expr()`s after each `,`) and wrap: `left = ["call", left, *args]`.
:::

:::solution
```python
import re

def parse(src):
    toks = re.findall(r"\d+|[A-Za-z_]\w*|\S", src) + ["<end>"]
    pos = 0
    def peek():
        return toks[pos]
    def advance():
        nonlocal pos
        pos += 1
        return toks[pos - 1]
    def expect(t):
        if advance() != t:
            raise SyntaxError(f"expected {t!r}")
    def expr():
        left = term()
        while peek() in ("+", "-"):
            op = advance()
            left = [op, left, term()]
        return left
    def term():
        left = postfix()
        while peek() in ("*", "/"):
            op = advance()
            left = [op, left, postfix()]
        return left
    def postfix():
        left = factor()
        while peek() == "(":
            advance()
            args = []
            if peek() != ")":
                args.append(expr())
                while peek() == ",":
                    advance()
                    args.append(expr())
            expect(")")
            left = ["call", left, *args]
        return left
    def factor():
        tok = advance()
        if tok.isdigit():
            return int(tok)
        if tok == "(":
            e = expr()
            expect(")")
            return e
        return tok
    tree = expr()
    if peek() != "<end>":
        raise SyntaxError(f"unexpected {peek()!r}")
    return tree
```
Calls form a new, tightest precedence level between `term` and `factor`. Because it is a loop,
`f(1)(2)` keeps wrapping the tree so far, which is left associativity again: the first call
happens first. Array indexing `a[i]` and field access `p.x` are parsed the same way in C, Java,
JavaScript and Python, which is why `obj.method(x)[0].name` works.
:::
:::

:::summary
- **Concrete syntax** is the text; **abstract syntax** is the tree it describes. Every later stage of a language implementation works on the **AST**.
- A **tokeniser** groups characters into tokens with regular expressions; order alternatives so the longest token wins (**maximal munch**), and drop whitespace.
- A **recursive-descent parser** has one function per grammar variable; left recursion becomes a loop, which also gives left associativity. Operators handled deeper in the call chain bind tighter.
- **Precedence climbing** handles all binary operators with one function and a table of precedence and associativity: right operand at `prec + 1` for left-associative, `prec` for right-associative.
- Keywords must be recognised before names; `let` and `if` sit at the lowest precedence, so their bodies extend as far right as possible.
- **S-expressions** write the AST directly; their reader is tiny, and in this module they let us focus on meaning. An **unparser** prints a tree back with only the brackets precedence and associativity demand.
:::
