---
title: "Semantic analysis"
minutes: 85
objectives:
  - "Explain which rules of a language a grammar cannot express, and why they are checked in a separate phase"
  - "Implement nested scopes with a symbol table, resolve every use of a name to its declaration, and handle shadowing"
  - "Read and apply typing rules written as inference rules, and implement them as a type checker for MiniC"
  - "Report many errors in one run without cascades, using an error type"
  - "Implement control-flow checks such as missing returns and use before assignment"
---

This MiniC function parses perfectly:

```c
int average(int a, bool b) {
    int total = a + b;
    if (total) return total / count;
}
```

Every token is legal and the grammar accepts the shape. Yet it is nonsense in four ways: `a + b`
adds a number to a truth value, `if (total)` tests an integer, `count` was never declared, and when
`total` is zero the function falls off its end without returning anything. A parser cannot see any
of this, because none of it is about shape; it is about **meaning**. The phase that finds these
mistakes is **semantic analysis**, the last line of defence before the compiler commits to
generating code, and the phase responsible for most of the error messages you have ever read.
In this lesson you build it for MiniC: a symbol table for scopes, a type checker driven by
typing rules, and the control-flow checks that catch the missing return.

## What a grammar cannot say

Some rules are about relationships between distant parts of a program: a name used on line 90 must
be declared on some earlier line, in an enclosing block; a call must pass as many arguments as the
function has parameters; the type of a `return` must match the type at the top of the function.
These rules are **context-sensitive**: whether `count` is legal depends on what came before it. The
language "every used name was declared before" is not context-free (it contains, in effect, copies
of strings, like $\{ w\,w \}$ from theory-280), so no grammar for a parser can enforce it.

Compilers therefore split the work. The grammar describes a deliberately loose superset of the
language, and semantic analysis walks the AST checking the remaining rules. Its jobs are:

| Job | Question it answers | Example error |
|---|---|---|
| **Name resolution** | Which declaration does each use of a name refer to? | `count` is not declared |
| **Type checking** | Does every operation get operands of the right types? | `int + bool` |
| **Arity and signature checks** | Do calls match their functions? | `f` takes 2 arguments but is given 1 |
| **Control-flow checks** | Can a function end without returning? Is code unreachable? | missing `return` |
| **Other language rules** | Is the left of `=` assignable? Is `break` inside a loop? | assigning to a constant |

The output is the same AST, now **annotated**: every name is linked to its declaration and every
expression knows its type. In our compiler the annotation takes a simple form: the checker returns a
copy of the tree in which every variable has a **unique name**, so that later phases never need to
think about scopes again.

## Scopes and symbol tables

A **scope** is a region of the program in which a declaration is visible. MiniC, like C, Java and
Python, uses **lexical (static) scope** with nesting: a block `{ ... }` opens a new scope, a
declaration is visible from its point of declaration to the end of its block, and an inner
declaration may **shadow** an outer one with the same name. You met the idea in pl-290 (lesson 3)
as chains of environments at run time. The compiler does the same at compile time, storing
*facts about* names (their types) rather than values.

The data structure is a **symbol table**: a stack of dictionaries, one per open scope. Entering a
block pushes an empty dictionary; leaving it pops. A declaration goes into the top dictionary; a
lookup searches from the top down, so the innermost declaration wins.

```python run
class SymbolTable:
    """A stack of scopes. Each scope maps a name to what we know about it."""
    def __init__(self):
        self.scopes = [{}]                   # the outermost (global) scope
    def enter(self):
        self.scopes.append({})
    def exit(self):
        self.scopes.pop()
    def declare(self, name, info):
        if name in self.scopes[-1]:
            raise NameError(f"'{name}' is already declared in this scope")
        self.scopes[-1][name] = info
    def lookup(self, name):
        for scope in reversed(self.scopes):  # innermost scope first
            if name in scope:
                return scope[name]
        raise NameError(f"'{name}' is not declared")

st = SymbolTable()
st.declare("main", "function () -> int")
st.enter()                                   # body of main
st.declare("x", "int, declared on line 3")
st.enter()                                   # an inner block { ... }
st.declare("x", "bool, declared on line 5")  # shadows the outer x: allowed
print("inside the block, x is", st.lookup("x"))
print("inside the block, main is", st.lookup("main"))
st.exit()
print("after the block,  x is", st.lookup("x"))
try:
    st.declare("x", "int again")
except NameError as e:
    print("NameError:", e)
st.exit()
try:
    st.lookup("x")
except NameError as e:
    print("NameError:", e)
```

Lookups cost time proportional to the nesting depth, which is tiny in real code. Production
compilers often use one hash table mapping each name to a stack of its current declarations, plus a
list of names declared in each scope so they can be popped on exit; lookups are then $O(1)$.

**Functions** in MiniC are declared at the top level and may call each other in any order, even
before their definition in the file (unlike C, which needs a prototype first). The checker makes
**two passes**: the first collects every function's signature into the global scope, and the
second checks the bodies. Languages that allow mutual recursion without forward declarations all
do something like this.

To spare later phases the bother of scopes, our checker gives each variable a **unique name**: the
first `x` in a function stays `x`, a second declaration of `x` (shadowing the first) becomes
`x.2`, a third `x.3`, and so on. A dot cannot appear in a MiniC identifier, so these names can
never clash with the programmer's.

:::example Resolving names by hand
**Problem.** Rename every variable in this function uniquely, as the checker does, and say which
declaration each use refers to.

```c
int f(int x) {
    int y = x + 1;
    {
        int x = y * 2;
        y = x;
        { int y = x - 1; x = y; }
    }
    return x + y;
}
```

**Plan.** Walk through in order, keeping a stack of scopes; number each new declaration of a name.

**Solution.**

1. Scope 1 (function): parameter `x` → `x`; `int y` → `y`. The use `x + 1` finds the parameter.
2. Scope 2 (first block): `int x` is the second declaration of `x` → `x.2`. Its initialiser
   `y * 2` uses `y` from scope 1. Then `y = x` assigns the outer `y` from the inner `x.2`.
3. Scope 3 (inner block): `int y` is the second `y` → `y.2`, initialised from `x.2 - 1`. Then
   `x = y` assigns `x.2` from `y.2`.
4. After both blocks close, `return x + y` sees only scope 1: the parameter `x` and the outer `y`.

```c
int f(int x) {
    int y = x + 1;
    { int x.2 = y * 2;  y = x.2;
      { int y.2 = x.2 - 1;  x.2 = y.2; } }
    return x + y;
}
```

**Check.** For `x = 5`: `y = 6`, `x.2 = 12`, `y = 12`, `y.2 = 11`, `x.2 = 11`; the function returns
`5 + 12 = 17`. The parameter `x` was never changed, which is exactly what scoping promises and what
the renaming makes obvious.
:::

## Typing rules

A **type system** is a set of rules assigning a type to each expression. Language definitions
write them as **inference rules**: if the facts above the line hold, the fact below the line holds.
The **typing judgement** $\Gamma \vdash e : \tau$ reads "in the environment $\Gamma$, expression
$e$ has type $\tau$", where $\Gamma$ is the symbol table, mapping names to types. Here are some of
MiniC's rules:

$$
\frac{}{\Gamma \vdash n : \texttt{int}}\ \text{(number)}
\qquad
\frac{\Gamma(x) = \tau}{\Gamma \vdash x : \tau}\ \text{(variable)}
\qquad
\frac{\Gamma \vdash e_1 : \texttt{int} \quad \Gamma \vdash e_2 : \texttt{int}}
     {\Gamma \vdash e_1 + e_2 : \texttt{int}}\ \text{(add)}
$$

$$
\frac{\Gamma \vdash e_1 : \texttt{int} \quad \Gamma \vdash e_2 : \texttt{int}}
     {\Gamma \vdash e_1 < e_2 : \texttt{bool}}\ \text{(less)}
\qquad
\frac{\Gamma \vdash e_1 : \tau \quad \Gamma \vdash e_2 : \tau}
     {\Gamma \vdash e_1 == e_2 : \texttt{bool}}\ \text{(equal)}
$$

$$
\frac{\Gamma(f) = (\tau_1, \ldots, \tau_n) \to \tau \quad \Gamma \vdash e_i : \tau_i \text{ for each } i}
     {\Gamma \vdash f(e_1, \ldots, e_n) : \tau}\ \text{(call)}
$$

The whole table for MiniC's operators:

| Operators | Operand types | Result |
|---|---|---|
| `+ - * / %` | `int`, `int` | `int` |
| `< <= > >=` | `int`, `int` | `bool` |
| `== !=` | both the same type | `bool` |
| `&& \|\|` | `bool`, `bool` | `bool` |
| unary `-` | `int` | `int` |
| `!` | `bool` | `bool` |

Statements have rules too: a declaration's initialiser must have the declared type; an `if` or
`while` condition must be `bool` (MiniC, unlike C, does not treat integers as truth values); a
`return` must match the function's return type. A type checker is these rules turned into a
recursive function: to find the type of `e1 + e2`, find the types of `e1` and `e2`, check they are
both `int`, and answer `int`. The rules are **syntax-directed**: there is exactly one rule for each
kind of node, so the checker never has to search.

:::example A typing derivation
**Problem.** With $\Gamma = \{ b : \texttt{bool},\ x : \texttt{int},\ y : \texttt{int} \}$, find
the type of `b && x + 1 < y`, or the error.

**Plan.** Parse first (precedence decides the tree), then apply the rules bottom-up.

**Solution.**

1. **Tree.** `&&` binds loosest, then `<`, then `+`: the expression is `b && ((x + 1) < y)`.
2. `x : int` and `1 : int` by (variable) and (number), so `x + 1 : int` by (add).
3. `y : int`, so `(x + 1) < y : bool` by (less).
4. `b : bool`, and both operands of `&&` are `bool`, so the whole expression is `bool`.

**Check.** Now change `y` to `b` in the expression: step 3 needs `b : int`, but $\Gamma(b) =
\texttt{bool}$, so no rule applies and the checker reports "right operand of '<' should be int but
is bool". Every type error is exactly a node where no rule fits.
:::

## The MiniC checker

Here is the complete checker, built on the lexer and parser from lesson 3. Three design decisions
deserve attention before you read it.

* **Collect errors; do not stop.** Each error is appended to a list and checking continues, so one
  compile reports every problem.
* **The error type stops cascades.** If `count` is undeclared, what is the type of `total / count`?
  If the checker guesses `int`, it may be wrong and report a bogus second error; if it gives up, it
  stops checking the rest. Instead, an undeclared name gets the special type `"error"`, which every
  rule accepts silently. One mistake produces one message.
* **Return a renamed tree.** Every declaration gets its unique name, and every use is rewritten
  to the name its declaration chose.

```python run
import re

# ---------------- MiniC lexer ----------------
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

# ---------------- MiniC parser (recursive descent + precedence climbing) ----------------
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
        if kind in ("int", "bool"):
            t, n = self.type_(), self.name()
            init = None
            if self.at("="):
                self.next(); init = self.expr()
            self.expect(";")
            return ("decl", t, n, init)
        if kind == "name" and self.peek(1)[1] == "=":
            n = self.name(); self.next(); e = self.expr(); self.expect(";")
            return ("assign", n, e)
        if kind == "if":
            self.next(); self.expect("("); c = self.expr(); self.expect(")")
            then = self.statement(); other = None
            if self.at("else"):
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

    def expr(self, min_prec=1):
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

ARITH, COMPARE, EQUAL, LOGIC = {"+", "-", "*", "/", "%"}, {"<", "<=", ">", ">="}, {"==", "!="}, {"&&", "||"}

class Checker:
    """Type-check a MiniC program and return a copy with every local renamed uniquely."""
    def __init__(self):
        self.errors = []
    def error(self, msg):
        self.errors.append(f"in {self.func}: {msg}")

    def program(self, funcs):
        self.sigs = {}
        for _, rtype, name, params, _ in funcs:
            if name in self.sigs:
                self.func = name; self.error(f"function '{name}' defined twice")
            self.sigs[name] = (rtype, [t for t, _ in params])
        out = [self.function(f) for f in funcs]
        if "main" not in self.sigs:
            self.func = "program"; self.error("no function 'main'")
        return out

    def function(self, f):
        _, rtype, name, params, body = f
        self.func, self.rtype, self.scopes, self.count = name, rtype, [{}], {}
        new_params = [(t, self.declare(n, t)) for t, n in params]
        new_body = self.stmt(body)
        if not returns(body):
            self.error("control can reach the end without a return")
        return ("func", rtype, name, new_params, new_body)

    def declare(self, name, typ):
        if name in self.scopes[-1]:
            self.error(f"'{name}' declared twice in the same scope")
        self.count[name] = self.count.get(name, 0) + 1
        unique = name if self.count[name] == 1 else f"{name}.{self.count[name]}"
        self.scopes[-1][name] = (typ, unique)
        return unique
    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        self.error(f"'{name}' is not declared")
        return ("error", name)                  # the error type stops one mistake causing many

    def stmt(self, s):
        kind = s[0]
        if kind == "block":
            self.scopes.append({})
            out = ("block", [self.stmt(x) for x in s[1]])
            self.scopes.pop()
            return out
        if kind == "decl":
            _, typ, name, init = s
            new_init = None
            if init is not None:
                new_init, t = self.expr(init)
                self.want(t, typ, f"initialiser of '{name}'")
            return ("decl", typ, self.declare(name, typ), new_init)
        if kind == "assign":
            typ, unique = self.lookup(s[1])
            e, t = self.expr(s[2])
            self.want(t, typ, f"assignment to '{s[1]}'")
            return ("assign", unique, e)
        if kind == "if":
            c, t = self.expr(s[1]); self.want(t, "bool", "if condition")
            return ("if", c, self.stmt(s[2]), None if s[3] is None else self.stmt(s[3]))
        if kind == "while":
            c, t = self.expr(s[1]); self.want(t, "bool", "while condition")
            return ("while", c, self.stmt(s[2]))
        if kind == "return":
            e, t = self.expr(s[1]); self.want(t, self.rtype, "return value")
            return ("return", e)
        if kind == "expr":
            return ("expr", self.expr(s[1])[0])
        raise ValueError(kind)

    def want(self, got, expected, what):
        if got != expected and "error" not in (got, expected):
            self.error(f"{what} should be {expected} but is {got}")

    def expr(self, e):
        """Return (new expression, its type)."""
        kind = e[0]
        if kind == "num":  return e, "int"
        if kind == "bool": return e, "bool"
        if kind == "var":
            typ, unique = self.lookup(e[1])
            return ("var", unique), typ
        if kind == "un":
            x, t = self.expr(e[2])
            self.want(t, "int" if e[1] == "-" else "bool", f"operand of '{e[1]}'")
            return ("un", e[1], x), "int" if e[1] == "-" else "bool"
        if kind == "bin":
            op = e[1]
            (l, lt), (r, rt) = self.expr(e[2]), self.expr(e[3])
            if op in EQUAL:
                if lt != rt and "error" not in (lt, rt): self.error(f"cannot compare {lt} with {rt} using '{op}'")
                return ("bin", op, l, r), "bool"
            operand = "bool" if op in LOGIC else "int"
            self.want(lt, operand, f"left operand of '{op}'")
            self.want(rt, operand, f"right operand of '{op}'")
            return ("bin", op, l, r), "int" if op in ARITH else "bool"
        if kind == "call":
            name, args = e[1], e[2]
            checked = [self.expr(a) for a in args]
            if name not in self.sigs:
                self.error(f"call of undefined function '{name}'")
                return ("call", name, [a for a, _ in checked]), "int"
            rtype, ptypes = self.sigs[name]
            if len(args) != len(ptypes):
                self.error(f"'{name}' takes {len(ptypes)} argument(s) but is given {len(args)}")
            for k, ((_, t), p) in enumerate(zip(checked, ptypes), 1):
                self.want(t, p, f"argument {k} of '{name}'")
            return ("call", name, [a for a, _ in checked]), rtype
        raise ValueError(kind)

def returns(s):
    """Does every path through statement s end in a return?"""
    kind = s[0]
    if kind == "return": return True
    if kind == "block":  return any(returns(x) for x in s[1])
    if kind == "if":     return s[3] is not None and returns(s[2]) and returns(s[3])
    return False

def check(src):
    c = Checker()
    tree = c.program(parse(src))
    return tree, c.errors

good = """
int abs(int x) { if (x < 0) return -x; else return x; }
int main() {
    int x = 3;
    { int x = abs(-7); x = x + 1; }     // an inner x that shadows the outer one
    return x;
}"""
tree, errors = check(good)
print("errors:", errors)
for f in tree:
    print(f)

bad = """
int f(int a, bool b) { if (b) return a; }
int main() {
    int x = true;
    bool y = 1 + 2 < 3 && x;
    y = f(1);
    z = undefined + 4 * z;
    while (x) { int x; int x; }
    return y;
}"""
print()
for e in check(bad)[1]:
    print(e)
```

Count the errors in the bad program: eleven messages, and every one points at a real mistake. In
particular, `undefined + 4 * z` produces "not declared" messages but no complaint about the `+`,
because the error type absorbed them. The last line of the good program's output shows the renaming:
the inner `x` became `x.2`, and `return x` refers to the outer one.

## Control flow: does every path return?

Some rules are about paths through the program rather than about expressions. MiniC requires every
function to return a value, so `int f(int a, bool b) { if (b) return a; }` is an error: when `b` is
false, control reaches the closing brace. The `returns` function in the checker answers "does every
path through this statement end in `return`?" with three rules:

* a `return` statement: yes;
* a block: yes if *any* of its statements always returns (everything after it is unreachable);
* an `if`: yes only if it has an `else` and *both* branches always return;
* anything else, including `while` (its body might run zero times): no.

This is **conservative**: it may reject a function that in fact always returns, such as one ending
in `if (x > 0) return 1; if (x <= 0) return 2;`, because the checker does not reason about values.
That is unavoidable (Rice's theorem again), and every language with this rule (Java, C#, Rust,
Swift) accepts the same trade-off: a simple, predictable rule that programmers can satisfy, rather
than a clever one they cannot predict. In one of the exercises you will make it a little smarter,
by recognising `while (true)`.

Java goes further with **definite assignment**: a local variable must be assigned on every path
before it is read. C does not check this, which is why reading an uninitialised variable in C is
**undefined behaviour**, the source of countless bugs. MiniC sidesteps the issue by giving every
declaration without an initialiser the value 0, but you will implement Java's check as an exercise.

:::aside Attribute grammars, and what bigger languages check
The checker computes, for every node, a type that flows **up** the tree (from operands to the
operator) and uses an environment that flows **down** (from a block to the statements inside it).
**Attribute grammars**, introduced by Donald Knuth in 1968, formalise this: each grammar symbol has
**synthesised attributes** computed from its children (the type) and **inherited attributes**
passed from its parent (the environment). Tools such as JastAdd generate checkers from attribute
grammar specifications.

Real languages pile much more onto this phase. C must apply the "usual arithmetic conversions"
(an `int` plus a `double` converts the `int`), C++ and Java resolve **overloading** (which of
several functions named `f` is meant, chosen by argument types; see the last exercise), Rust's
**borrow checker** proves that references never outlive their data and that no data is mutated
while shared, and languages with generics or type inference (pl-290, lesson 6) solve constraint
systems. In large C++ code bases, semantic analysis (template instantiation in particular) can take a large
share of the compile time.
:::

:::warning Common mistakes
1. **Popping scopes on the wrong path.** If a block's checking can exit early (an exception, a
   `return` inside the checker), the scope may never be popped, and later names are resolved in the
   wrong scope. Pair every `enter` with an `exit`, even when errors occur.
2. **Declaring before checking the initialiser.** In `int x = x + 1;` inside a block where an outer
   `x` exists, C and MiniC say the initialiser's `x` is the *outer* one. Check the initialiser
   first, then declare. Doing it in the other order silently changes which variable is read.
3. **Stopping at the first error, or reporting cascades.** Both frustrate users. Keep going after
   an error, and use an error type so that one mistake produces one message.
4. **Treating `==` like the arithmetic operators.** `==` accepts two operands of *any* one type
   (`true == false` is fine); demanding `int` operands rejects valid programs.
5. **Forgetting statements in the return check.** A block returns if any statement in it returns,
   not just the last one; an `if` without `else` never guarantees a return.
:::

:::quiz Quick check
- q: "In MiniC, what does the checker report for `bool ok = 3 == 3 && 4;`?"
  options: ["Nothing: it is well typed", "The right operand of `&&` should be bool but is int", "`==` needs bool operands", "The initialiser should be int"]
  answer: B
  solution: |
    1. Precedence: `==` binds tighter than `&&`, so the tree is `(3 == 3) && 4`.
    2. `3 == 3` has two `int` operands of the same type, so it is `bool`: fine (C is wrong).
    3. `&&` needs `bool` on both sides; the right operand `4` is `int`. So the error is **B**. A is wrong because of that operand; D is wrong because the result of `&&` is `bool`, matching `bool ok`.
- q: "Which declaration does the `x` in `return x;` refer to?"
  code: |
    int f() {
        int x = 1;
        { int x = 2; }
        return x;
    }
  lang: c
  options: ["The `int x = 1` declaration", "The `int x = 2` declaration", "Neither: it is an error", "Both, so the result is 3"]
  answer: A
  solution: |
    1. The inner `int x = 2` is declared inside the block `{ ... }`; its scope ends at the closing brace.
    2. At `return x;` only the function body's scope is open, which holds `int x = 1`.
    3. So `x` refers to **A**, and the function returns 1. The inner declaration shadowed the outer one only inside its block.
- q: "Which of these functions does MiniC's return check reject? Select all that apply."
  type: multi
  options: ["`int f(int a) { if (a > 0) return 1; else return 2; }`", "`int f(int a) { if (a > 0) return 1; }`", "`int f(int a) { while (a > 0) return 1; }`", "`int f(int a) { return 1; a = 2; }`"]
  answer: [B, C]
  solution: |
    1. A: an `if` with an `else` where both branches return: accepted.
    2. B: no `else`, so when `a <= 0` control reaches the end: rejected.
    3. C: a `while` body may run zero times, so the check treats `while` as never guaranteeing a return: rejected.
    4. D: the block contains a `return`, so every path returns (the assignment after it is unreachable, which a compiler might warn about, but it is not this error). So the answer is **B and C**.
- q: "Why does the checker give an undeclared variable the type `\"error\"` rather than `int`?"
  options: ["Because undeclared variables are always booleans", "To stop one mistake from producing a cascade of further, misleading error messages", "To make the program run anyway", "Because the parser requires it"]
  answer: B
  solution: |
    1. After reporting that a name is undeclared, the checker must still give the expression some type to keep going.
    2. Any real type might be wrong and trigger bogus errors further up the tree (for example "operand of `&&` should be bool but is int").
    3. The error type is accepted by every rule silently, so only the real mistake is reported: **B**. The program is still rejected, so C is wrong.
:::

## Exercises

:::exercise [easy] A scoped symbol table
Complete the `Scopes` class: `push()` opens a scope, `pop()` closes the innermost one,
`declare(name, typ)` adds a name to the innermost scope (raising `NameError` if it is already
declared *in that scope*), and `lookup(name)` returns the type from the innermost scope that has it
(raising `NameError` if none does).

```python starter
class Scopes:
    def __init__(self):
        self.stack = [{}]
    def push(self):
        pass  # your code here
    def pop(self):
        pass  # your code here
    def declare(self, name, typ):
        pass  # your code here
    def lookup(self, name):
        pass  # your code here
```

```python tests
s = Scopes()
s.declare("x", "int")
s.push(); s.declare("x", "bool"); s.declare("y", "int")
assert s.lookup("x") == "bool" and s.lookup("y") == "int"
try:
    s.declare("y", "bool"); assert False, "redeclaration in the same scope must fail"
except NameError:
    pass
s.pop()
assert s.lookup("x") == "int"
try:
    s.lookup("y"); assert False, "y went out of scope"
except NameError:
    pass
```

:::solution
```python
class Scopes:
    def __init__(self):
        self.stack = [{}]
    def push(self):
        self.stack.append({})
    def pop(self):
        self.stack.pop()
    def declare(self, name, typ):
        if name in self.stack[-1]:
            raise NameError(f"{name} already declared in this scope")
        self.stack[-1][name] = typ
    def lookup(self, name):
        for scope in reversed(self.stack):
            if name in scope:
                return scope[name]
        raise NameError(f"{name} is not declared")
```
Only the innermost scope is checked for redeclaration, which is what allows shadowing; the lookup
searches outwards, which is what makes the innermost declaration win.
:::
:::

:::exercise [easy] The type of an operator
Write `binop_type(op, lt, rt)` returning the result type of MiniC's binary operator `op` applied to
operands of types `lt` and `rt` (`"int"` or `"bool"`), following the table in the lesson. If an
operand type is wrong, raise `TypeError`. If either operand has type `"error"`, raise nothing and
return the operator's normal result type (`"int"` for arithmetic, `"bool"` otherwise).

```python starter
def binop_type(op, lt, rt):
    # your code here
    pass
```

```python tests
assert binop_type("+", "int", "int") == "int"
assert binop_type("<=", "int", "int") == "bool"
assert binop_type("==", "bool", "bool") == "bool"
assert binop_type("&&", "bool", "bool") == "bool"
assert binop_type("%", "error", "int") == "int"
assert binop_type("&&", "int", "error") == "bool", "error absorbs: no exception"
for op, l, r in [("+", "int", "bool"), ("<", "bool", "bool"), ("==", "int", "bool"), ("||", "int", "int")]:
    try:
        binop_type(op, l, r); assert False, (op, l, r)
    except TypeError:
        pass
```

:::solution
```python
def binop_type(op, lt, rt):
    arith = op in ("+", "-", "*", "/", "%")
    result = "int" if arith else "bool"
    if "error" in (lt, rt):
        return result
    if op in ("==", "!="):
        if lt != rt:
            raise TypeError(f"cannot compare {lt} with {rt}")
        return result
    want = "bool" if op in ("&&", "||") else "int"
    if lt != want or rt != want:
        raise TypeError(f"'{op}' needs {want} operands, got {lt} and {rt}")
    return result
```
The result type depends only on the operator, which is what makes it possible to keep checking
after an error: even when an operand's type is unknown, the type of the whole expression is not.
:::
:::

:::exercise [medium] Does it always return?
Write `always_returns(s)` for a MiniC statement AST, with the rules from the lesson, plus one
improvement: `while (true) S` never finishes normally (MiniC has no `break`), so it counts as
"always returns" (control can never reach the code after it). The condition `true` is the AST
`("bool", True)`.

```python starter
def always_returns(s):
    # your code here
    pass
```

```python tests
R = ("return", ("num", 1))
X = ("assign", "x", ("num", 2))
assert always_returns(R)
assert not always_returns(X)
assert always_returns(("block", [X, R, X])), "code after a return is unreachable"
assert not always_returns(("if", ("var", "c"), R, None))
assert always_returns(("if", ("var", "c"), R, ("block", [X, R])))
assert not always_returns(("if", ("var", "c"), R, X))
assert not always_returns(("while", ("var", "c"), R))
assert always_returns(("while", ("bool", True), X)), "an infinite loop never falls through"
assert always_returns(("block", [("while", ("bool", True), ("block", [X]))]))
```

:::solution
```python
def always_returns(s):
    kind = s[0]
    if kind == "return":
        return True
    if kind == "block":
        return any(always_returns(x) for x in s[1])
    if kind == "if":
        return s[3] is not None and always_returns(s[2]) and always_returns(s[3])
    if kind == "while":
        return s[1] == ("bool", True)
    return False
```
Strictly, the property is "control cannot reach the end of this statement", and both a `return`
and an endless loop have it. Java's rules say exactly this ("cannot complete normally"), and treat
`while (true)` specially in the same way; with a `break` statement, the loop would complete normally
again, so a language with `break` must also check for one inside the loop.
:::
:::

:::exercise [medium] Unused variables
Compilers warn about variables that are declared but never read. Write `unused(func)` for a
checked MiniC function AST (every variable already has a unique name), returning the sorted list of
parameters and declared variables that are never **read**. A read is a `("var", name)` node
anywhere; being assigned to (`("assign", name, e)`) is not a read.

```python starter
def unused(func):
    _, _, _, params, body = func
    # your code here
    pass
```

```python tests
f = ("func", "int", "f", [("int", "a"), ("int", "b")], ("block", [
        ("decl", "int", "x", ("var", "a")),
        ("decl", "int", "y", ("num", 0)),
        ("assign", "y", ("bin", "+", ("var", "x"), ("num", 1))),
        ("decl", "int", "z", None),
        ("if", ("bin", "<", ("var", "x"), ("num", 3)),
               ("block", [("decl", "bool", "x.2", ("bool", True)), ("return", ("var", "x"))]),
               None),
        ("return", ("call", "g", [("var", "x")]))]))
assert unused(f) == ["b", "x.2", "y", "z"], unused(f)
g = ("func", "int", "g", [("int", "n")], ("block", [("return", ("var", "n"))]))
assert unused(g) == []
```

:::hint
Two passes over the tree: one collects declared names (params plus every `("decl", type, name,
init)`), the other collects every name in a `("var", name)` node. A small recursive function that
visits every tuple and list inside a node does the second pass in a few lines.
:::

:::solution
```python
def unused(func):
    _, _, _, params, body = func
    declared, read = {p for _, p in params}, set()
    def walk(node):
        if isinstance(node, tuple):
            if node and node[0] == "decl":
                declared.add(node[2])
            if node and node[0] == "var":
                read.add(node[1])
            for child in node[1:]:
                walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)
    walk(body)
    return sorted(declared - read)
```
The unique names from the checker make this easy: the inner `x.2` is a different variable from the
outer `x`, even though the programmer wrote `x` both times, so reading the outer one does not hide
the fact that the inner one is never read. `y` is assigned but its value is never used, which is
exactly the kind of variable this warning exists to catch. Lesson 8's dead-code elimination is the
optimiser's version of the same idea.
:::
:::

:::exercise [hard] Definite assignment
Suppose MiniC declarations without an initialiser left the variable **unassigned**, as in Java.
Write `use_before_assignment(params, body)` that returns the sorted list of names that may be read
on some path before being assigned. Names are unique (no shadowing). Track the set of *definitely
assigned* names through the statements: a declaration with an initialiser or an assignment adds the
name (after checking its expression); an `if` gives the **intersection** of the sets from its two
branches (a missing `else` contributes the set before the `if`); a `while` leaves the set as it was
before the loop (its body may not run, but check the body too); after a `return`, every name counts
as assigned (that path is over). Parameters start assigned.

```python starter
def use_before_assignment(params, body):
    bad = set()
    ALL = None                              # stands for "every name" after a return
    # your code here
    return sorted(bad)
```

```python tests
num, var = ("num", 1), lambda n: ("var", n)
b1 = ("block", [("decl", "int", "x", None),
                ("if", var("c"), ("assign", "x", num), None),
                ("return", var("x"))])
assert use_before_assignment(["c"], b1) == ["x"]
b2 = ("block", [("decl", "int", "x", None),
                ("if", var("c"), ("assign", "x", num), ("assign", "x", ("num", 2))),
                ("return", var("x"))])
assert use_before_assignment(["c"], b2) == []
b3 = ("block", [("decl", "int", "x", None),
                ("if", var("c"), ("return", num), ("assign", "x", num)),
                ("return", ("bin", "+", var("x"), var("y")))])
assert use_before_assignment(["c", "y"], b3) == [], "the then-branch returned"
b4 = ("block", [("decl", "int", "s", None), ("decl", "int", "i", ("num", 0)),
                ("while", ("bin", "<", var("i"), var("n")),
                          ("block", [("assign", "s", var("i")), ("assign", "i", var("s"))])),
                ("return", var("s"))])
assert use_before_assignment(["n"], b4) == ["s"], "the loop may not run"
b5 = ("block", [("decl", "int", "a", None), ("decl", "int", "b", ("var", "a")),
                ("assign", "a", ("var", "b")), ("return", ("var", "a"))])
assert use_before_assignment([], b5) == ["a"]
```

:::hint
Write `flow(stmt, assigned)` returning the new set, or `ALL` after a return. To intersect with
`ALL`, treat `ALL` as the identity: `meet(ALL, s) = s`. Check an expression by collecting its
`("var", n)` nodes and reporting any not in `assigned` (when `assigned` is `ALL`, nothing is
reported: that code is unreachable).
:::

:::solution
```python
def use_before_assignment(params, body):
    bad = set()
    ALL = None                              # stands for "every name" after a return

    def reads(e):
        if e[0] == "var": return {e[1]}
        if e[0] == "bin": return reads(e[2]) | reads(e[3])
        if e[0] == "un": return reads(e[2])
        if e[0] == "call": return set().union(*map(reads, e[2])) if e[2] else set()
        return set()

    def check(e, assigned):
        if assigned is not ALL:
            bad.update(reads(e) - assigned)

    def meet(a, b):
        if a is ALL: return b
        if b is ALL: return a
        return a & b

    def flow(s, assigned):
        if assigned is ALL:
            return ALL                       # unreachable code: nothing to report
        kind = s[0]
        if kind == "decl":
            if s[3] is None: return assigned
            check(s[3], assigned); return assigned | {s[2]}
        if kind == "assign":
            check(s[2], assigned); return assigned | {s[1]}
        if kind == "expr":
            check(s[1], assigned); return assigned
        if kind == "return":
            check(s[1], assigned); return ALL
        if kind == "block":
            for x in s[1]:
                assigned = flow(x, assigned)
            return assigned
        if kind == "if":
            check(s[1], assigned)
            a1 = flow(s[2], assigned)
            a2 = flow(s[3], assigned) if s[3] is not None else assigned
            return meet(a1, a2)
        if kind == "while":
            check(s[1], assigned)
            flow(s[2], assigned)             # check the body, but it may run zero times
            return assigned
        return assigned

    flow(body, set(params))
    return sorted(bad)
```
This is your first **dataflow analysis**: a fact (the set of assigned names) flows forward through
the program, and where paths join, the facts are combined with a **meet** operation, here
intersection, because "definitely" means "on every path". The `ALL` value is the top of the
lattice: the identity for intersection. Lessons 7 and 8 generalise this to arbitrary control-flow
graphs, where loops force you to iterate to a fixed point instead of following the syntax tree.
:::
:::

:::exercise [hard] Overload resolution
In Java and C++ several functions may share a name if their parameter types differ, and the
compiler picks one at each call by the argument types. Write `resolve(candidates, args)`:
`candidates` is a list of parameter-type tuples for one name, `args` a tuple of argument types,
drawn from `"int"`, `"long"` and `"double"`. An argument may be passed to a parameter of the same
type at cost 0, or by **widening** (`int` to `long`, `int` to `double`, `long` to `double`) at cost
1. A candidate is **viable** if it has the right number of parameters and every argument can be
passed. Return the viable candidate with the smallest total cost; raise `TypeError("no match")` if
none is viable and `TypeError("ambiguous")` if several share the smallest cost.

```python starter
WIDEN = {("int", "long"), ("int", "double"), ("long", "double")}

def resolve(candidates, args):
    # your code here
    pass
```

```python tests
C = [("int", "int"), ("long", "long"), ("double", "double")]
assert resolve(C, ("int", "int")) == ("int", "int")
assert resolve(C, ("int", "long")) == ("long", "long")
assert resolve(C, ("double", "int")) == ("double", "double")
try:
    resolve([("long",), ("double",)], ("int",)); assert False, "int->long and int->double tie"
except TypeError as e:
    assert "ambiguous" in str(e)
try:
    resolve([("int",)], ("double",)); assert False
except TypeError as e:
    assert "no match" in str(e), "narrowing is not allowed"
try:
    resolve([("int", "int")], ("int",)); assert False
except TypeError as e:
    assert "no match" in str(e)
assert resolve([("int", "double"), ("double", "int")], ("int", "double")) == ("int", "double")
```

:::hint
For each candidate, compute the cost as a sum over argument positions, or `None` if some argument
cannot be passed. Then find the minimum among the viable costs and count how many candidates reach
it.
:::

:::solution
```python
WIDEN = {("int", "long"), ("int", "double"), ("long", "double")}

def resolve(candidates, args):
    def cost(params):
        if len(params) != len(args):
            return None
        total = 0
        for a, p in zip(args, params):
            if a == p:
                continue
            if (a, p) not in WIDEN:
                return None
            total += 1
        return total
    viable = [(cost(c), c) for c in candidates if cost(c) is not None]
    if not viable:
        raise TypeError("no match")
    best = min(k for k, _ in viable)
    winners = [c for k, c in viable if k == best]
    if len(winners) > 1:
        raise TypeError("ambiguous")
    return winners[0]
```
Counting conversions is a simplified version of the real rules. C++ ranks each argument's conversion
separately (exact match, promotion, conversion) and a candidate wins only if it is at least as good
for *every* argument and strictly better for one; Java does something similar in phases. The
ambiguity error matters: silently picking one of two equally good functions would make a program's
meaning depend on the order of declarations.
:::
:::

:::summary
- **Semantic analysis** checks the context-sensitive rules a grammar cannot express: name
  resolution, types, call signatures and control-flow rules, and annotates the AST.
- A **symbol table** is a stack of scopes; declarations go into the innermost scope, lookups search
  outwards, and inner declarations **shadow** outer ones. Two passes let functions call each other
  in any order.
- Giving every variable a **unique name** (`x`, `x.2`, ...) removes scopes from all later phases.
- **Typing rules** written as inference rules ($\Gamma \vdash e : \tau$) are syntax-directed: one
  rule per node kind, which the checker implements as one recursive function.
- Good checkers **collect all errors** and use an **error type** to prevent cascades.
- Control-flow checks such as "every path returns" and **definite assignment** are conservative
  analyses: simple, predictable rules that may reject a few correct programs, and the first examples
  of dataflow analysis.
:::
