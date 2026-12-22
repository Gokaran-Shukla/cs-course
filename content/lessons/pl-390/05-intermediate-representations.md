---
title: "Intermediate representations"
minutes: 100
objectives:
  - "Compare tree, linear and graph intermediate representations, and say what each is good for"
  - "Lower MiniC statements and expressions to three-address code, including short-circuit conditions as jumping code"
  - "Split code into basic blocks, build the control-flow graph, and compute dominators and dominance frontiers"
  - "Explain static single assignment form and construct it with phi functions and renaming"
---

Here is a question an optimiser must answer constantly: at this use of `x`, which assignment
produced its value? In the AST, answering it means walking up and down the tree, through loops and
both arms of every `if`, every time. In the representation used by LLVM, GCC and most modern
compilers, the answer is written into the program itself: every variable is assigned exactly once,
so each use names its one definition, and where control-flow paths merge, a special instruction
called a **phi** says "the value from whichever path we came along". Getting from MiniC's tree to
that form takes three steps, and they are the subject of this lesson: flatten the tree into
**three-address code**, cut the code into **basic blocks** joined in a **control-flow graph**,
and convert the graph to **static single assignment** form. Each step makes the program a little
less like what you wrote and a lot more like something a machine, and an optimiser, can reason about.

## Kinds of intermediate representation

An **intermediate representation (IR)** is the compiler's internal language. There is no single
best one; compilers use several, each suited to a stage.

| Kind | Shape | Good for | Examples |
|---|---|---|---|
| **Tree** | the AST, perhaps simplified | type checking, source-level transformations | Clang's AST, GCC's GENERIC |
| **Linear** | a list of simple instructions with jumps | code generation, simple interpretation | three-address code, JVM bytecode, WebAssembly |
| **Graph** | instructions in basic blocks, joined by control-flow edges; or a graph of values | analysis and optimisation | CFG + SSA (LLVM IR, GCC's GIMPLE), "sea of nodes" (the HotSpot and V8 JITs) |

IRs also differ in **level**. A high-level IR still knows about arrays, structures and method calls;
a low-level one knows about addresses, registers and calling conventions. GCC lowers through three
levels (GENERIC, GIMPLE, RTL) and LLVM through two (LLVM IR, then the machine-level MIR). Each
level makes some optimisations easy: removing a redundant bounds check is easy while "array access"
still exists, and choosing addressing modes is only possible once addresses do.

Our compiler uses one IR, **three-address code** (**TAC**), in two flavours: as a flat list, and
cut into a control-flow graph, optionally in SSA form.

## Three-address code for MiniC

Three-address code gets its name from its instructions, which name at most three things: usually a
destination and two operands, as in `t3 = a + t2`. An **operand** is a variable name or an integer
constant. Every intermediate result gets a fresh name, a **temporary** (`t1`, `t2`, ...), so there
are no nested expressions left: the order of evaluation is explicit.

| Instruction | Tuple | Meaning |
|---|---|---|
| `x = a` | `("copy", x, a)` | copy |
| `x = a op b` | `("bin", x, op, a, b)` | arithmetic or comparison (`+ - * / % < <= > >= == !=`) |
| `x = -a`, `x = !a` | `("un", x, op, a)` | negation, logical not |
| `x = call f(a, b)` | `("call", x, f, [a, b])` | call a function |
| `L:` | `("label", L)` | a jump target |
| `goto L` | `("jump", L)` | jump |
| `if a goto L1 else L2` | `("cjump", a, L1, L2)` | jump to L1 if `a` is non-zero, else to L2 |
| `return a` | `("ret", a)` | return from the function |

Booleans become the integers 1 and 0. The two-way `cjump` is a little unusual (most IRs use "jump
if true, otherwise fall through"), but it makes every block's successors explicit, which simplifies
everything later.

**Lowering** is the translation from the AST to TAC. Expressions are lowered **post-order**:
operands first, then an instruction that combines them into a fresh temporary, exactly like
`to_tac` in lesson 1's tiny compiler. Statements become patterns of labels and jumps:

```text
if (c) S1 else S2           while (c) S
     code for c → t              goto Ltop
     if t goto L1 else L2   Ltop:
L1:  code for S1                  code for c → t
     goto Ldone                   if t goto Lbody else Ldone
L2:  code for S2            Lbody:
     goto Ldone                   code for S
Ldone:                            goto Ltop
                            Ldone:
```

The interesting case is `&&` and `||`. C's rule is **short-circuit evaluation**: in `a && b`, `b`
is evaluated only if `a` is true. Lowering them like `+` would evaluate both sides, which is wrong
whenever `b` has an effect or can fail (`p != 0 && 10 / p > 1`). The right translation is
**jumping code**: a function `cond(e, yes, no)` that emits code jumping to label `yes` if `e` is
true and to `no` otherwise, without ever materialising a 0 or 1.

* `cond(a && b, yes, no)`: `cond(a, mid, no)`, then `mid:` and `cond(b, yes, no)`. If `a` is false,
  we jump straight to `no` and never touch `b`.
* `cond(a || b, yes, no)`: `cond(a, yes, mid)`, then `mid:` and `cond(b, yes, no)`.
* `cond(!a, yes, no)`: `cond(a, no, yes)`, swapping the targets; no instruction at all.
* anything else: compute it into a temporary `t`, then `if t goto yes else no`.

`if` and `while` call `cond` for their conditions directly. When `&&` appears where a value is
needed (`bool ok = a && b;`), the lowering wraps jumping code around two copies, `t = 1` and
`t = 0`.

Here is the whole lowering, on top of lesson 3's parser, with a printer and an **interpreter** for
TAC. The interpreter matters as much as the lowering: it lets you check that the IR means what the
source meant, and later it lets you check that every optimisation preserves that meaning.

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

# ---------------- AST -> three-address code ----------------
class IRGen:
    def __init__(self):
        self.ntemp = self.nlabel = 0
    def temp(self):
        self.ntemp += 1
        while f"t{self.ntemp}" in self.taken:     # never reuse a programmer's name
            self.ntemp += 1
        return f"t{self.ntemp}"
    def label(self):
        self.nlabel += 1; return f"L{self.nlabel}"
    def emit(self, *ins):
        self.code.append(ins)

    def function(self, f):
        _, _, name, params, body = f
        self.code, self.taken = [], {p for _, p in params} | declared(body)
        self.stmt(body)
        return (name, [p for _, p in params], self.code)

    def stmt(self, s):
        kind = s[0]
        if kind == "block":
            for x in s[1]: self.stmt(x)
        elif kind == "decl":
            self.emit("copy", s[2], 0 if s[3] is None else self.expr(s[3]))
        elif kind == "assign":
            self.emit("copy", s[1], self.expr(s[2]))
        elif kind == "expr":
            self.expr(s[1])
        elif kind == "return":
            self.emit("ret", self.expr(s[1]))
        elif kind == "if":
            then, done = self.label(), self.label()
            other = self.label() if s[3] else done
            self.cond(s[1], then, other)
            self.emit("label", then); self.stmt(s[2]); self.emit("jump", done)
            if s[3]:
                self.emit("label", other); self.stmt(s[3]); self.emit("jump", done)
            self.emit("label", done)
        elif kind == "while":
            top, body, done = self.label(), self.label(), self.label()
            self.emit("jump", top)
            self.emit("label", top); self.cond(s[1], body, done)
            self.emit("label", body); self.stmt(s[2]); self.emit("jump", top)
            self.emit("label", done)

    def cond(self, e, yes, no):
        """Jumping code: go to `yes` if e is true, else to `no`."""
        if e[0] == "bin" and e[1] == "&&":
            mid = self.label()
            self.cond(e[2], mid, no); self.emit("label", mid); self.cond(e[3], yes, no)
        elif e[0] == "bin" and e[1] == "||":
            mid = self.label()
            self.cond(e[2], yes, mid); self.emit("label", mid); self.cond(e[3], yes, no)
        elif e[0] == "un" and e[1] == "!":
            self.cond(e[2], no, yes)
        else:
            self.emit("cjump", self.expr(e), yes, no)

    def expr(self, e):
        """Emit code for e and return the operand (a name or an int) holding its value."""
        kind = e[0]
        if kind == "num":  return e[1]
        if kind == "bool": return int(e[1])
        if kind == "var":  return e[1]
        if kind == "bin" and e[1] in ("&&", "||") or kind == "un" and e[1] == "!":
            t, yes, no, done = self.temp(), self.label(), self.label(), self.label()
            self.cond(e, yes, no)
            self.emit("label", yes); self.emit("copy", t, 1); self.emit("jump", done)
            self.emit("label", no);  self.emit("copy", t, 0); self.emit("jump", done)
            self.emit("label", done)
            return t
        if kind == "un":
            a = self.expr(e[2]); t = self.temp(); self.emit("un", t, e[1], a); return t
        if kind == "bin":
            a = self.expr(e[2]); b = self.expr(e[3])
            t = self.temp(); self.emit("bin", t, e[1], a, b); return t
        if kind == "call":
            args = [self.expr(a) for a in e[2]]
            t = self.temp(); self.emit("call", t, e[1], args); return t
        raise ValueError(kind)

def declared(s):
    """Names declared anywhere inside statement s."""
    if s[0] == "decl":  return {s[2]}
    if s[0] == "block": return set().union(*map(declared, s[1]))
    if s[0] == "if":    return declared(s[2]) | (declared(s[3]) if s[3] else set())
    if s[0] == "while": return declared(s[2])
    return set()

# ---------------- printing and running TAC ----------------
def show(ins):
    op = ins[0]
    if op == "label": return f"{ins[1]}:"
    if op == "copy":  return f"    {ins[1]} = {ins[2]}"
    if op == "bin":   return f"    {ins[1]} = {ins[3]} {ins[2]} {ins[4]}"
    if op == "un":    return f"    {ins[1]} = {ins[2]}{ins[3]}"
    if op == "call":  return f"    {ins[1]} = call {ins[2]}({', '.join(map(str, ins[3]))})"
    if op == "jump":  return f"    goto {ins[1]}"
    if op == "cjump": return f"    if {ins[1]} goto {ins[2]} else {ins[3]}"
    if op == "ret":   return f"    return {ins[1]}"
    if op == "phi":   return f"    {ins[1]} = phi({', '.join(f'{k}: {v}' for k, v in ins[2].items())})"
    raise ValueError(op)

def listing(funcs):
    out = []
    for name, params, code in funcs:
        out.append(f"function {name}({', '.join(params)}):")
        out += [show(i) for i in code]
    return "\n".join(out)

# ---------------- running TAC ----------------
def c_div(a, b): q = abs(a) // abs(b); return q if (a < 0) == (b < 0) else -q
def wrap(v): v &= 0xFFFFFFFF; return v - (1 << 32) if v >= 1 << 31 else v
OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
       "/": c_div, "%": lambda a, b: a - b * c_div(a, b),
       "<": lambda a, b: int(a < b), "<=": lambda a, b: int(a <= b),
       ">": lambda a, b: int(a > b), ">=": lambda a, b: int(a >= b),
       "==": lambda a, b: int(a == b), "!=": lambda a, b: int(a != b)}

def run_tac(funcs, name="main", args=(), counter=None):
    """Interpret TAC. counter (a dict) collects the number of instructions executed."""
    table = {f[0]: f for f in funcs}
    _, params, code = table[name]
    labels = {ins[1]: k for k, ins in enumerate(code) if ins[0] == "label"}
    env = dict(zip(params, args))
    val = lambda a: a if isinstance(a, int) else env[a]
    pc, block, prev = 0, None, None
    counter = counter if counter is not None else {}
    while True:
        ins = code[pc]; pc += 1
        op = ins[0]
        if op == "label":
            prev, block = block, ins[1]
            phis = []                          # all phis at the top of a block read at once
            while pc < len(code) and code[pc][0] == "phi":
                phis.append(code[pc]); pc += 1
            values = [val(p[2][prev]) for p in phis]
            for p, v in zip(phis, values):
                env[p[1]] = v
            counter["steps"] = counter.get("steps", 0) + len(phis)
            continue
        counter["steps"] = counter.get("steps", 0) + 1
        assert counter["steps"] < 10**6, "too many steps"
        if op == "copy":    env[ins[1]] = val(ins[2])
        elif op == "bin":   env[ins[1]] = wrap(OPS[ins[2]](val(ins[3]), val(ins[4])))
        elif op == "un":    env[ins[1]] = wrap(-val(ins[3])) if ins[2] == "-" else int(not val(ins[3]))
        elif op == "call":  env[ins[1]] = run_tac(funcs, ins[2], [val(a) for a in ins[3]], counter)
        elif op == "jump":  pc = labels[ins[1]]
        elif op == "cjump": pc = labels[ins[2] if val(ins[1]) else ins[3]]
        elif op == "ret":   return val(ins[1])
        else: raise ValueError(op)

def compile_to_tac(src):
    gen = IRGen()
    return [gen.function(f) for f in parse(src)]

src = """
int gcd(int a, int b) { while (b != 0) { int t = a % b; a = b; b = t; } return a; }
int main() {
    int n = 0; int k = 1;
    while (k <= 10 && !(n > 20)) {
        if (k % 2 == 0 || k == 7) n = n + k;
        k = k + 1;
    }
    return gcd(84, 36) * 100 + n;
}"""
tac = compile_to_tac(src)
print(listing(tac))
counter = {}
print("\nmain returns", run_tac(tac, counter=counter), "after", counter["steps"], "instructions")
```

Read the listing of `main` against the source. The loop condition `k <= 10 && !(n > 20)` became
two tests: `t3 = k <= 10` jumps to the exit `L6` if false; otherwise `t4 = n > 20`, and the `!`
cost nothing, because it simply swapped the targets (`if t4 goto L6 else L5`). The interpreter's
answer, 1227, is $\gcd(84, 36) \times 100 + 27$, as the source intends.

:::example Lowering by hand
**Problem.** Lower `if (x > 0 || y == 1) z = x * y; else z = 0;`, using labels `L1`, `L2`, ... and
temporaries `t1`, `t2`, ... in the order the lowering creates them.

**Plan.** The `if` creates labels for the then-part, the end, and (since there is an `else`) the
else-part, then calls `cond` on the `||`, which creates its own `mid` label.

**Solution.**

1. The `if` takes `L1` (then), `L2` (done) and `L3` (else), and calls `cond(x > 0 || y == 1, L1, L3)`.
2. `||` takes `mid = L4` and calls `cond(x > 0, L1, L4)`: `t1 = x > 0`, `if t1 goto L1 else L4`.
3. Then `L4:` and `cond(y == 1, L1, L3)`: `t2 = y == 1`, `if t2 goto L1 else L3`.
4. Then-part: `L1:`, `t3 = x * y`, `z = t3`, `goto L2`. Else-part: `L3:`, `z = 0`, `goto L2`.
   Finally `L2:`.

```text
    t1 = x > 0
    if t1 goto L1 else L4
L4:
    t2 = y == 1
    if t2 goto L1 else L3
L1:
    t3 = x * y
    z = t3
    goto L2
L3:
    z = 0
    goto L2
L2:
```

**Check.** If `x > 0`, control goes straight to `L1` and `y == 1` is never computed: the
short-circuit is preserved. Put `int f(int x, int y) { int z; if (x > 0 || y == 1) z = x * y;
else z = 0; return z; }` into the program above: apart from `z = 0` for the declaration at the
start and `return z` at the end, the listing is exactly this.
:::

## Basic blocks and the control-flow graph

A **basic block** is a maximal sequence of instructions that is always executed from start to end:
control enters only at the first instruction and leaves only after the last. Inside a block there
are no jumps in or out, so the block can be reasoned about like straight-line code. The first
instruction of each block is a **leader**:

1. the first instruction of the function;
2. every label (something may jump there);
3. every instruction right after a jump, branch or return.

The **control-flow graph** (**CFG**) has the basic blocks as nodes and an edge from block A to
block B if control can pass directly from the end of A to the start of B. Our blocks are named by
their labels; code before the first label goes in a block called `entry`. Two clean-ups make the
CFG regular: if a block falls through into the next label without a jump, add an explicit
`goto`; and drop instructions after a jump that no label can reach.

From now on we write TAC directly in its printed form and read it back with `read_tac`, which is
convenient for small examples. This function, with a loop and an `if` inside it, is our running
example:

```python run
import re
def operand(tok):
    tok = tok.strip()
    return int(tok) if re.fullmatch(r"-?\d+", tok) else tok

def read_tac(text):
    """Parse the printed form back into instruction tuples."""
    funcs = []
    for line in text.strip().splitlines():
        line = line.split("#")[0].strip()
        if not line: continue
        if m := re.fullmatch(r"function (\w+)\((.*)\):", line):
            funcs.append((m[1], [p.strip() for p in m[2].split(",") if p.strip()], []))
            continue
        code = funcs[-1][2]
        if m := re.fullmatch(r"(\w+):", line):                  code.append(("label", m[1]))
        elif m := re.fullmatch(r"goto (\w+)", line):            code.append(("jump", m[1]))
        elif m := re.fullmatch(r"if (\S+) goto (\w+) else (\w+)", line):
            code.append(("cjump", operand(m[1]), m[2], m[3]))
        elif m := re.fullmatch(r"return (\S+)", line):          code.append(("ret", operand(m[1])))
        elif m := re.fullmatch(r"(\S+) = call (\w+)\((.*)\)", line):
            code.append(("call", m[1], m[2], [operand(a) for a in m[3].split(",") if a.strip()]))
        elif m := re.fullmatch(r"(\S+) = phi\((.*)\)", line):
            code.append(("phi", m[1], {k.strip(): operand(v) for k, v in
                                        (p.split(":") for p in m[2].split(","))}))
        elif m := re.fullmatch(r"(\S+) = (\S+) (\S+) (\S+)", line):
            code.append(("bin", m[1], m[3], operand(m[2]), operand(m[4])))
        elif m := re.fullmatch(r"(\S+) = ([-!])(\S+)", line):
            code.append(("un", m[1], m[2], operand(m[3])))
        elif m := re.fullmatch(r"(\S+) = (\S+)", line):         code.append(("copy", m[1], operand(m[2])))
        else: raise SyntaxError(f"cannot read TAC line {line!r}")
    return funcs

TERMINATORS = ("jump", "cjump", "ret")

def to_blocks(code):
    """Split a function's code into basic blocks: {label: [instructions]} in order."""
    blocks, current, label = {}, None, None
    for ins in code:
        if ins[0] == "label":
            if current is not None and (not current or current[-1][0] not in TERMINATORS):
                current.append(("jump", ins[1]))           # make fall-through explicit
            label, current = ins[1], []
            blocks[label] = current
        else:
            if current is None:
                label, current = "entry", []
                blocks[label] = current
            if current and current[-1][0] in TERMINATORS:
                continue                                      # unreachable: after a jump/return
            current.append(ins)
    for b in blocks.values():
        if not b or b[-1][0] not in TERMINATORS:
            b.append(("ret", 0))
    # keep only blocks reachable from the entry
    entry, seen, stack = next(iter(blocks)), set(), [next(iter(blocks))]
    while stack:
        b = stack.pop()
        if b not in seen:
            seen.add(b); stack += successors(blocks[b])
    return {l: b for l, b in blocks.items() if l in seen}

def successors(block):
    last = block[-1]
    if last[0] == "jump":  return [last[1]]
    if last[0] == "cjump": return [last[2], last[3]]
    return []

def predecessors(blocks):
    preds = {l: [] for l in blocks}
    for l, b in blocks.items():
        for s in successors(b):
            preds[s].append(l)
    return preds

def reverse_postorder(blocks):
    order, seen = [], set()
    def dfs(b):
        seen.add(b)
        for s in successors(blocks[b]):
            if s not in seen: dfs(s)
        order.append(b)
    dfs(next(iter(blocks)))
    return order[::-1]

PROG = """
function main(n):
    s = 0
    i = 0
    goto L1
L1:
    t1 = i < n
    if t1 goto L2 else L6
L2:
    t2 = i % 3
    t3 = t2 == 0
    if t3 goto L3 else L4
L3:
    s = s + i
    goto L5
L4:
    s = s - 1
    goto L5
L5:
    i = i + 1
    goto L1
L6:
    return s
"""

name, params, code = read_tac(PROG)[0]
blocks = to_blocks(code)
preds = predecessors(blocks)
for label, block in blocks.items():
    print(f"{label:6} {len(block)} instructions   -> {', '.join(successors(block)) or '(exit)'}"
          f"   preds: {', '.join(preds[label]) or '-'}")
```

```text
               ┌───────┐
               │ entry │  s = 0, i = 0
               └───┬───┘
                   ▼
               ┌───────┐ ◄─────────────────┐
               │  L1   │  i < n ?          │
               └─┬───┬─┘                   │
            true │   │ false               │
                 ▼   └──────► L6: return s │
               ┌───────┐                   │
               │  L2   │  i % 3 == 0 ?     │
               └─┬───┬─┘                   │
                 ▼   ▼                     │
             L3: s+=i  L4: s-=1            │
                 └─┬─┘                     │
                   ▼                       │
               ┌───────┐                   │
               │  L5   │  i = i + 1 ───────┘
               └───────┘
```

## Dominators

Block A **dominates** block B if every path from the entry to B passes through A. The entry
dominates everything, and every block dominates itself. The **immediate dominator** of B,
**idom(B)**, is its closest strict dominator, and the immediate dominators form a tree, the
**dominator tree**. In the running example, `L1` dominates every block except `entry`, because you
cannot get anywhere in the loop or past it without testing `i < n`; `L2` dominates `L3`, `L4` and
`L5`; but `L3` dominates nothing except itself, because `L5` can also be reached through `L4`.

Dominators answer structural questions. A **loop** is found by a **back edge**: an edge from B to
a block H that dominates B; H is the loop's **header**. A value computed in block A is available in
B if A dominates B. And they are the key to SSA construction.

A simple way to compute them is a fixed point: $\text{Dom}(\text{entry}) = \{\text{entry}\}$ and
$\text{Dom}(B) = \{B\} \cup \bigcap_{P \in \text{preds}(B)} \text{Dom}(P)$, iterated until nothing
changes (an exercise). The program below uses the faster algorithm of Cooper, Harvey and Kennedy,
which computes immediate dominators directly by walking up the partial tree from each predecessor
until the walks meet, visiting blocks in **reverse postorder** (an order in which every block comes
after its predecessors, back edges apart).

The **dominance frontier** of A, DF(A), is the set of blocks where A's dominance *ends*: blocks B
such that A dominates a predecessor of B but does not strictly dominate B itself. Informally, DF(A)
is where paths from A meet paths that avoided A. In the example, `L3` dominates itself but not
`L5`, where its path meets the path through `L4`: so DF(L3) = {L5}.

```python run
import re
def operand(tok):
    tok = tok.strip()
    return int(tok) if re.fullmatch(r"-?\d+", tok) else tok

def read_tac(text):
    """Parse the printed form back into instruction tuples."""
    funcs = []
    for line in text.strip().splitlines():
        line = line.split("#")[0].strip()
        if not line: continue
        if m := re.fullmatch(r"function (\w+)\((.*)\):", line):
            funcs.append((m[1], [p.strip() for p in m[2].split(",") if p.strip()], []))
            continue
        code = funcs[-1][2]
        if m := re.fullmatch(r"(\w+):", line):                  code.append(("label", m[1]))
        elif m := re.fullmatch(r"goto (\w+)", line):            code.append(("jump", m[1]))
        elif m := re.fullmatch(r"if (\S+) goto (\w+) else (\w+)", line):
            code.append(("cjump", operand(m[1]), m[2], m[3]))
        elif m := re.fullmatch(r"return (\S+)", line):          code.append(("ret", operand(m[1])))
        elif m := re.fullmatch(r"(\S+) = call (\w+)\((.*)\)", line):
            code.append(("call", m[1], m[2], [operand(a) for a in m[3].split(",") if a.strip()]))
        elif m := re.fullmatch(r"(\S+) = phi\((.*)\)", line):
            code.append(("phi", m[1], {k.strip(): operand(v) for k, v in
                                        (p.split(":") for p in m[2].split(","))}))
        elif m := re.fullmatch(r"(\S+) = (\S+) (\S+) (\S+)", line):
            code.append(("bin", m[1], m[3], operand(m[2]), operand(m[4])))
        elif m := re.fullmatch(r"(\S+) = ([-!])(\S+)", line):
            code.append(("un", m[1], m[2], operand(m[3])))
        elif m := re.fullmatch(r"(\S+) = (\S+)", line):         code.append(("copy", m[1], operand(m[2])))
        else: raise SyntaxError(f"cannot read TAC line {line!r}")
    return funcs

TERMINATORS = ("jump", "cjump", "ret")

def to_blocks(code):
    """Split a function's code into basic blocks: {label: [instructions]} in order."""
    blocks, current, label = {}, None, None
    for ins in code:
        if ins[0] == "label":
            if current is not None and (not current or current[-1][0] not in TERMINATORS):
                current.append(("jump", ins[1]))           # make fall-through explicit
            label, current = ins[1], []
            blocks[label] = current
        else:
            if current is None:
                label, current = "entry", []
                blocks[label] = current
            if current and current[-1][0] in TERMINATORS:
                continue                                      # unreachable: after a jump/return
            current.append(ins)
    for b in blocks.values():
        if not b or b[-1][0] not in TERMINATORS:
            b.append(("ret", 0))
    # keep only blocks reachable from the entry
    entry, seen, stack = next(iter(blocks)), set(), [next(iter(blocks))]
    while stack:
        b = stack.pop()
        if b not in seen:
            seen.add(b); stack += successors(blocks[b])
    return {l: b for l, b in blocks.items() if l in seen}

def successors(block):
    last = block[-1]
    if last[0] == "jump":  return [last[1]]
    if last[0] == "cjump": return [last[2], last[3]]
    return []

def predecessors(blocks):
    preds = {l: [] for l in blocks}
    for l, b in blocks.items():
        for s in successors(b):
            preds[s].append(l)
    return preds

def reverse_postorder(blocks):
    order, seen = [], set()
    def dfs(b):
        seen.add(b)
        for s in successors(blocks[b]):
            if s not in seen: dfs(s)
        order.append(b)
    dfs(next(iter(blocks)))
    return order[::-1]

def dominators(blocks):
    """Immediate dominators by the Cooper-Harvey-Kennedy iteration."""
    rpo = reverse_postorder(blocks); index = {b: i for i, b in enumerate(rpo)}
    preds, entry = predecessors(blocks), rpo[0]
    idom = {entry: entry}
    def intersect(a, b):
        while a != b:
            while index[a] > index[b]: a = idom[a]
            while index[b] > index[a]: b = idom[b]
        return a
    changed = True
    while changed:
        changed = False
        for b in rpo[1:]:
            done = [p for p in preds[b] if p in idom]
            new = done[0]
            for p in done[1:]: new = intersect(p, new)
            if idom.get(b) != new:
                idom[b], changed = new, True
    return idom

def dominance_frontiers(blocks, idom):
    df, preds = {b: set() for b in blocks}, predecessors(blocks)
    for b in blocks:
        if len(preds[b]) >= 2:
            for p in preds[b]:
                runner = p
                while runner != idom[b]:
                    df[runner].add(b); runner = idom[runner]
    return df

PROG = """
function main(n):
    s = 0
    i = 0
    goto L1
L1:
    t1 = i < n
    if t1 goto L2 else L6
L2:
    t2 = i % 3
    t3 = t2 == 0
    if t3 goto L3 else L4
L3:
    s = s + i
    goto L5
L4:
    s = s - 1
    goto L5
L5:
    i = i + 1
    goto L1
L6:
    return s
"""

name, params, code = read_tac(PROG)[0]
blocks = to_blocks(code)
idom = dominators(blocks)
df = dominance_frontiers(blocks, idom)
print("reverse postorder:", reverse_postorder(blocks))
for b in blocks:
    print(f"{b:6} idom = {idom[b]:6} DF = {sorted(df[b])}")
for l, block in blocks.items():                    # a back edge goes to a block that dominates it
    for s in successors(block):
        d = l
        while d != s and idom[d] != d: d = idom[d]
        if d == s: print(f"back edge {l} -> {s}: a loop with header {s}")
```

(By convention the entry's immediate dominator is itself, which marks the root of the tree.)

## Static single assignment form

A program is in **static single assignment** (**SSA**) form if every variable is assigned in exactly
one place in the program text. Straight-line code is easy to convert: give each assignment a new
version of the name and rename the uses that follow.

```text
x = 1          x_1 = 1
y = x + 2      y_1 = x_1 + 2
x = y * x      x_2 = y_1 * x_1
z = x + y      z_1 = x_2 + y_1
```

At a join point, though, which version reaches the use? In `x = 1; if (c) x = 2; y = x + 1;`, the
`x` in `y = x + 1` is `x_1` along one path and `x_2` along the other. SSA solves this with a
**phi function** at the start of the join block:

```text
x_3 = phi(B1: x_1, B2: x_2)     # x_1 if we arrived from block B1, x_2 if from B2
y_1 = x_3 + 1
```

A phi is not a real instruction; it records that the value depends on the incoming edge. All the phi
functions at the top of a block conceptually run at the same moment, on entry. When it is time to
generate machine code, they become copies on the incoming edges (lesson 8).

Why go to this trouble? Because in SSA, **every use has exactly one definition**, which is
explicit, so many analyses become simple lookups rather than fixed-point computations. Constant
propagation, dead-code elimination and common-subexpression elimination (lesson 8) are each a few
lines on SSA. That is why LLVM IR is always in SSA form.

**Where do phi functions go?** If block A assigns `x`, then a phi for `x` is needed exactly at the
blocks of DF(A): the places where A's version of `x` meets other versions. Each phi is itself a new
assignment of `x`, so its block's frontier may need phis too: the full answer is the **iterated
dominance frontier** of all the blocks that assign `x`. This is the algorithm of Cytron, Ferrante,
Rosen, Wegman and Zadeck (1991), which made SSA practical. Then a **renaming** pass walks the
dominator tree, keeping a stack of current versions for each variable: each definition pushes a new
version, each use reads the top of the stack, phi operands are filled in from each predecessor's
point of view, and the stacks are popped on the way back up.

One refinement: a variable used only inside the block where it is defined (such as `t2` and `t3`
above) never needs a phi. Our construction only places phis for variables that are used in some
block before being assigned there, the **semi-pruned** form; the fully **pruned** form uses liveness
(lesson 7) to avoid every dead phi. And names assigned only once (all the temporaries) keep their
names.

```python run
import re
def operand(tok):
    tok = tok.strip()
    return int(tok) if re.fullmatch(r"-?\d+", tok) else tok

def read_tac(text):
    """Parse the printed form back into instruction tuples."""
    funcs = []
    for line in text.strip().splitlines():
        line = line.split("#")[0].strip()
        if not line: continue
        if m := re.fullmatch(r"function (\w+)\((.*)\):", line):
            funcs.append((m[1], [p.strip() for p in m[2].split(",") if p.strip()], []))
            continue
        code = funcs[-1][2]
        if m := re.fullmatch(r"(\w+):", line):                  code.append(("label", m[1]))
        elif m := re.fullmatch(r"goto (\w+)", line):            code.append(("jump", m[1]))
        elif m := re.fullmatch(r"if (\S+) goto (\w+) else (\w+)", line):
            code.append(("cjump", operand(m[1]), m[2], m[3]))
        elif m := re.fullmatch(r"return (\S+)", line):          code.append(("ret", operand(m[1])))
        elif m := re.fullmatch(r"(\S+) = call (\w+)\((.*)\)", line):
            code.append(("call", m[1], m[2], [operand(a) for a in m[3].split(",") if a.strip()]))
        elif m := re.fullmatch(r"(\S+) = phi\((.*)\)", line):
            code.append(("phi", m[1], {k.strip(): operand(v) for k, v in
                                        (p.split(":") for p in m[2].split(","))}))
        elif m := re.fullmatch(r"(\S+) = (\S+) (\S+) (\S+)", line):
            code.append(("bin", m[1], m[3], operand(m[2]), operand(m[4])))
        elif m := re.fullmatch(r"(\S+) = ([-!])(\S+)", line):
            code.append(("un", m[1], m[2], operand(m[3])))
        elif m := re.fullmatch(r"(\S+) = (\S+)", line):         code.append(("copy", m[1], operand(m[2])))
        else: raise SyntaxError(f"cannot read TAC line {line!r}")
    return funcs

def show(ins):
    op = ins[0]
    if op == "label": return f"{ins[1]}:"
    if op == "copy":  return f"    {ins[1]} = {ins[2]}"
    if op == "bin":   return f"    {ins[1]} = {ins[3]} {ins[2]} {ins[4]}"
    if op == "un":    return f"    {ins[1]} = {ins[2]}{ins[3]}"
    if op == "call":  return f"    {ins[1]} = call {ins[2]}({', '.join(map(str, ins[3]))})"
    if op == "jump":  return f"    goto {ins[1]}"
    if op == "cjump": return f"    if {ins[1]} goto {ins[2]} else {ins[3]}"
    if op == "ret":   return f"    return {ins[1]}"
    if op == "phi":   return f"    {ins[1]} = phi({', '.join(f'{k}: {v}' for k, v in ins[2].items())})"
    raise ValueError(op)

def listing(funcs):
    out = []
    for name, params, code in funcs:
        out.append(f"function {name}({', '.join(params)}):")
        out += [show(i) for i in code]
    return "\n".join(out)

# ---------------- running TAC ----------------
def c_div(a, b): q = abs(a) // abs(b); return q if (a < 0) == (b < 0) else -q
def wrap(v): v &= 0xFFFFFFFF; return v - (1 << 32) if v >= 1 << 31 else v
OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
       "/": c_div, "%": lambda a, b: a - b * c_div(a, b),
       "<": lambda a, b: int(a < b), "<=": lambda a, b: int(a <= b),
       ">": lambda a, b: int(a > b), ">=": lambda a, b: int(a >= b),
       "==": lambda a, b: int(a == b), "!=": lambda a, b: int(a != b)}

def run_tac(funcs, name="main", args=(), counter=None):
    """Interpret TAC. counter (a dict) collects the number of instructions executed."""
    table = {f[0]: f for f in funcs}
    _, params, code = table[name]
    labels = {ins[1]: k for k, ins in enumerate(code) if ins[0] == "label"}
    env = dict(zip(params, args))
    val = lambda a: a if isinstance(a, int) else env[a]
    pc, block, prev = 0, None, None
    counter = counter if counter is not None else {}
    while True:
        ins = code[pc]; pc += 1
        op = ins[0]
        if op == "label":
            prev, block = block, ins[1]
            phis = []                          # all phis at the top of a block read at once
            while pc < len(code) and code[pc][0] == "phi":
                phis.append(code[pc]); pc += 1
            values = [val(p[2][prev]) for p in phis]
            for p, v in zip(phis, values):
                env[p[1]] = v
            counter["steps"] = counter.get("steps", 0) + len(phis)
            continue
        counter["steps"] = counter.get("steps", 0) + 1
        assert counter["steps"] < 10**6, "too many steps"
        if op == "copy":    env[ins[1]] = val(ins[2])
        elif op == "bin":   env[ins[1]] = wrap(OPS[ins[2]](val(ins[3]), val(ins[4])))
        elif op == "un":    env[ins[1]] = wrap(-val(ins[3])) if ins[2] == "-" else int(not val(ins[3]))
        elif op == "call":  env[ins[1]] = run_tac(funcs, ins[2], [val(a) for a in ins[3]], counter)
        elif op == "jump":  pc = labels[ins[1]]
        elif op == "cjump": pc = labels[ins[2] if val(ins[1]) else ins[3]]
        elif op == "ret":   return val(ins[1])
        else: raise ValueError(op)

TERMINATORS = ("jump", "cjump", "ret")

def to_blocks(code):
    """Split a function's code into basic blocks: {label: [instructions]} in order."""
    blocks, current, label = {}, None, None
    for ins in code:
        if ins[0] == "label":
            if current is not None and (not current or current[-1][0] not in TERMINATORS):
                current.append(("jump", ins[1]))           # make fall-through explicit
            label, current = ins[1], []
            blocks[label] = current
        else:
            if current is None:
                label, current = "entry", []
                blocks[label] = current
            if current and current[-1][0] in TERMINATORS:
                continue                                      # unreachable: after a jump/return
            current.append(ins)
    for b in blocks.values():
        if not b or b[-1][0] not in TERMINATORS:
            b.append(("ret", 0))
    # keep only blocks reachable from the entry
    entry, seen, stack = next(iter(blocks)), set(), [next(iter(blocks))]
    while stack:
        b = stack.pop()
        if b not in seen:
            seen.add(b); stack += successors(blocks[b])
    return {l: b for l, b in blocks.items() if l in seen}

def successors(block):
    last = block[-1]
    if last[0] == "jump":  return [last[1]]
    if last[0] == "cjump": return [last[2], last[3]]
    return []

def predecessors(blocks):
    preds = {l: [] for l in blocks}
    for l, b in blocks.items():
        for s in successors(b):
            preds[s].append(l)
    return preds

def reverse_postorder(blocks):
    order, seen = [], set()
    def dfs(b):
        seen.add(b)
        for s in successors(blocks[b]):
            if s not in seen: dfs(s)
        order.append(b)
    dfs(next(iter(blocks)))
    return order[::-1]

def dominators(blocks):
    """Immediate dominators by the Cooper-Harvey-Kennedy iteration."""
    rpo = reverse_postorder(blocks); index = {b: i for i, b in enumerate(rpo)}
    preds, entry = predecessors(blocks), rpo[0]
    idom = {entry: entry}
    def intersect(a, b):
        while a != b:
            while index[a] > index[b]: a = idom[a]
            while index[b] > index[a]: b = idom[b]
        return a
    changed = True
    while changed:
        changed = False
        for b in rpo[1:]:
            done = [p for p in preds[b] if p in idom]
            new = done[0]
            for p in done[1:]: new = intersect(p, new)
            if idom.get(b) != new:
                idom[b], changed = new, True
    return idom

def dominance_frontiers(blocks, idom):
    df, preds = {b: set() for b in blocks}, predecessors(blocks)
    for b in blocks:
        if len(preds[b]) >= 2:
            for p in preds[b]:
                runner = p
                while runner != idom[b]:
                    df[runner].add(b); runner = idom[runner]
    return df

def defs(ins):
    return [ins[1]] if ins[0] in ("copy", "bin", "un", "call", "phi") else []
def uses(ins):
    op = ins[0]
    if op == "copy":  xs = [ins[2]]
    elif op == "bin": xs = [ins[3], ins[4]]
    elif op == "un":  xs = [ins[3]]
    elif op == "call": xs = list(ins[3])
    elif op in ("cjump", "ret"): xs = [ins[1]]
    elif op == "phi": xs = list(ins[2].values())
    else: xs = []
    return [x for x in xs if isinstance(x, str)]

def to_ssa(params, blocks):
    """Semi-pruned SSA: phi functions at iterated dominance frontiers, then renaming."""
    idom = dominators(blocks); df = dominance_frontiers(blocks, idom)
    preds = predecessors(blocks); entry = next(iter(blocks))
    # 1. which names live across blocks ("global names"), and where each is defined
    global_names, defsites = set(), {}
    for l, b in blocks.items():
        killed = set()
        for ins in b:
            global_names |= {u for u in uses(ins) if u not in killed}
            for d in defs(ins):
                killed.add(d); defsites.setdefault(d, set()).add(l)
    for p in params: defsites.setdefault(p, set()).add(entry)
    # 2. place phi functions
    phis = {l: {} for l in blocks}              # block -> {variable: {pred: operand}}
    for v in sorted(global_names):
        work = list(defsites.get(v, ()))
        while work:
            d = work.pop()
            for y in df[d]:
                if v not in phis[y]:
                    phis[y][v] = {p: v for p in preds[y]}
                    work.append(y)
    # 3. rename, walking the dominator tree; names with one definition keep their name
    ndefs = {p: 1 for p in params}
    for l, b in blocks.items():
        for v in phis[l]: ndefs[v] = ndefs.get(v, 0) + 1
        for ins in b:
            for d in defs(ins): ndefs[d] = ndefs.get(d, 0) + 1
    children = {l: [] for l in blocks}
    for b in blocks:                                          # in program order
        if idom[b] != b: children[idom[b]].append(b)
    counter, stacks = {}, {}
    def fresh(v):
        counter[v] = counter.get(v, 0) + 1
        name = f"{v}_{counter[v]}" if ndefs[v] > 1 else v
        stacks.setdefault(v, []).append(name)
        return name
    def current(a):
        if not isinstance(a, str): return a
        return stacks[a][-1] if stacks.get(a) else 0     # undefined on this path: never used
    new_params = [fresh(p) for p in params]
    new_blocks = {l: [] for l in blocks}
    def rename(l):
        pushed = []
        for v, args in phis[l].items():
            new_blocks[l].append(("phi", fresh(v), args)); pushed.append(v)
        for ins in blocks[l]:
            op = ins[0]
            if op == "copy":    new = ("copy", ins[1], current(ins[2]))
            elif op == "bin":   new = ("bin", ins[1], ins[2], current(ins[3]), current(ins[4]))
            elif op == "un":    new = ("un", ins[1], ins[2], current(ins[3]))
            elif op == "call":  new = ("call", ins[1], ins[2], [current(a) for a in ins[3]])
            elif op == "cjump": new = ("cjump", current(ins[1]), ins[2], ins[3])
            elif op == "ret":   new = ("ret", current(ins[1]))
            else: new = ins
            if op in ("copy", "bin", "un", "call"):          # the definition gets a new name
                new = (op, fresh(ins[1])) + new[2:]; pushed.append(ins[1])
            new_blocks[l].append(new)
        for s in successors(blocks[l]):                       # fill in our column of their phis
            for v, args in phis[s].items():
                args[l] = current(v)
        for c in children[l]:
            rename(c)
        for v in pushed:
            stacks[v].pop()
    rename(entry)
    return new_params, new_blocks

def flatten(blocks):
    code = []
    for l, b in blocks.items():
        code.append(("label", l)); code += b
    return code

PROG = """
function main(n):
    s = 0
    i = 0
    goto L1
L1:
    t1 = i < n
    if t1 goto L2 else L6
L2:
    t2 = i % 3
    t3 = t2 == 0
    if t3 goto L3 else L4
L3:
    s = s + i
    goto L5
L4:
    s = s - 1
    goto L5
L5:
    i = i + 1
    goto L1
L6:
    return s
"""

funcs = read_tac(PROG)
name, params, code = funcs[0]
new_params, ssa_blocks = to_ssa(params, to_blocks(code))
ssa = [(name, new_params, flatten(ssa_blocks))]
print(listing(ssa))
for n in (0, 1, 10, 25):
    assert run_tac(funcs, args=[n]) == run_tac(ssa, args=[n])
    print(f"n = {n:2}: original and SSA both return {run_tac(ssa, args=[n])}")
```

The SSA program has exactly the phis you would hope for: `i_2` and `s_2` at the loop header `L1`
(where the value from before the loop meets the value from the previous iteration) and `s_5` at
`L5` (where the two arms of the `if` meet). `i` gets no phi at `L5`, because no block between `L2`
and `L5` assigns it. Running both versions on several inputs confirms that the meaning is unchanged.

:::example SSA by hand
**Problem.** Convert this code to SSA, placing phis by dominance frontiers.

```text
entry:  x = 0
        y = 1
        goto L1
L1:     if c goto L2 else L3
L2:     x = x + y
        goto L4
L3:     y = y + 1
        goto L4
L4:     z = x * y
        return z
```

**Plan.** Find the blocks assigning each variable, take their (iterated) dominance frontiers, then
rename along the dominator tree.

**Solution.**

1. CFG: entry → L1 → {L2, L3} → L4. Dominators: entry dominates all; L1 dominates L2, L3, L4;
   L2 and L3 dominate only themselves. DF(L2) = DF(L3) = {L4}; DF(entry) = DF(L1) = DF(L4) = {}.
2. `x` is assigned in entry and L2: DF = {L4}, so one phi for `x` at L4. `y` is assigned in entry and
   L3: one phi for `y` at L4. The phis are new assignments in L4, whose frontier is empty: done.
   `z` is assigned once and needs none.
3. Rename: entry defines `x_1 = 0`, `y_1 = 1`. In L2, `x_2 = x_1 + y_1`; in L3, `y_2 = y_1 + 1`.
   At L4: `x_3 = phi(L2: x_2, L3: x_1)`, `y_3 = phi(L2: y_1, L3: y_2)`, then `z = x_3 * y_3`.

**Check.** Along L2: `x_3 = 1`, `y_3 = 1`, `z = 1`, as in the original (`x = 0 + 1`, `y = 1`).
Along L3: `x_3 = 0`, `y_3 = 2`, `z = 0`, again matching. Notice the phi for `x` takes `x_1` from L3:
that path never assigned `x`, so the value from the entry flows through.
:::

:::warning Common mistakes
1. **Lowering `&&` and `||` like arithmetic.** Evaluating both sides breaks short-circuit
   semantics: `p != 0 && 10 / p > 1` would divide by zero. Use jumping code.
2. **Forgetting that labels start blocks.** A label is a leader even when the instruction before it
   is not a jump, because something else may jump to it; missing this merges blocks that must stay
   separate.
3. **Running phis one after another.** The phis at the top of a block read their operands *all
   before* any of them writes. Sequential execution goes wrong when one phi's operand is another's
   result (the "swap problem", which lesson 8 meets when leaving SSA).
4. **Placing phis wherever paths meet.** A phi is needed only where *different definitions* of a
   variable meet: the iterated dominance frontier of its definitions. Placing one at every join
   for every variable is correct but bloats the code enormously.
5. **Confusing static and dynamic single assignment.** In SSA, `i_3 = i_2 + 1` inside a loop runs
   many times. "Single assignment" is about the program *text*: one place assigns `i_3`.
:::

:::quiz Quick check
- q: "How many basic blocks does this code have?"
  code: |2
        a = 1
        if a goto L1 else L2
    L1:
        b = 2
        goto L3
    L2:
        b = 3
    L3:
        return b
  lang: text
  options: ["2", "3", "4", "5"]
  answer: C
  solution: |
    1. Leaders: the first instruction (`a = 1`), and every label: `L1`, `L2`, `L3`.
    2. The instructions after `if ... goto` and `goto L3` are labels already, so they add nothing new.
    3. So there are **4** blocks: entry, L1, L2 and L3. (`L2` falls through into `L3`, which gets an explicit `goto L3`.)
- q: "In the CFG entry → A, A → B, A → C, B → D, C → D, which blocks does A dominate?"
  options: ["Only A", "A, B and C", "A, B, C and D", "B and C only"]
  answer: C
  solution: |
    1. Every path from the entry to B, C or D passes through A, since A is the only successor of the entry.
    2. A dominates itself by definition.
    3. So A dominates **A, B, C and D**. (B does not dominate D, because D can be reached through C.)
- q: "Which statements about SSA are true? Select all that apply."
  type: multi
  options: ["Every variable is assigned in exactly one place in the program text", "A phi function chooses its operand according to the edge control came along", "Loops are impossible in SSA, because a loop body assigns its variables many times", "A phi for variable x is needed at the dominance frontier of the blocks that assign x"]
  answer: [A, B, D]
  solution: |
    1. A is the definition of SSA.
    2. B is what a phi does: one operand per incoming edge.
    3. C is false: single assignment is static (in the text); `i_3 = i_2 + 1` in a loop runs many times, and the loop header's phi merges the versions.
    4. D is the Cytron et al. placement rule (iterated, since phis are assignments too). So **A, B and D**.
- q: "Lowering `if (a && b) S` with jumping code, what happens at run time when `a` is false?"
  options: ["`b` is evaluated, then control skips S", "Control jumps past S without evaluating `b`", "Both are evaluated into 0 or 1 and combined with `*`", "It depends on the value of `b`"]
  answer: B
  solution: |
    1. `cond(a && b, then, done)` emits `cond(a, mid, done)` first.
    2. If `a` is false, that code jumps straight to `done`; the code for `b` (after label `mid`) never runs.
    3. So the answer is **B**: the short-circuit rule of C is preserved.
:::

## Exercises

:::exercise [easy] Lower an expression
Write `lower(e)` for expression trees made of `int`s, variable names (`str`) and tuples
`(op, left, right)`. Return a pair `(code, operand)`: `code` is a list of `("bin", t, op, a, b)`
instructions computing the expression, and `operand` names the result (a constant or a variable
needs no code). Number temporaries `t1`, `t2`, ... in the order you create them, lowering the left
operand before the right one.

```python starter
def lower(e):
    code, count = [], [0]
    # your code here
    return code, None
```

```python tests
assert lower(5) == ([], 5)
assert lower("x") == ([], "x")
assert lower(("+", "a", 1)) == ([("bin", "t1", "+", "a", 1)], "t1")
code, res = lower(("*", ("+", "a", "b"), ("-", "c", 2)))
assert code == [("bin", "t1", "+", "a", "b"), ("bin", "t2", "-", "c", 2),
                ("bin", "t3", "*", "t1", "t2")] and res == "t3", code
code, res = lower(("-", ("-", ("-", "x", 1), 2), 3))
assert res == "t3" and code[0] == ("bin", "t1", "-", "x", 1)
```

:::solution
```python
def lower(e):
    code, count = [], [0]
    def gen(e):
        if not isinstance(e, tuple):
            return e
        op, l, r = e
        a = gen(l)
        b = gen(r)
        count[0] += 1
        t = f"t{count[0]}"
        code.append(("bin", t, op, a, b))
        return t
    result = gen(e)
    return code, result
```
The temporary is created *after* both operands are lowered, so the numbering follows post-order:
in `(a + b) * (c - 2)` the two inner operations are `t1` and `t2` and the product is `t3`. A
constant or variable is already an operand, so no copy into a temporary is needed, which keeps the
code short.
:::
:::

:::exercise [easy] Find the leaders
Write `leaders(code)` returning the sorted list of indices of the leaders in a list of TAC tuples:
index 0, every `("label", ...)`, and every instruction right after a `jump`, `cjump` or `ret`.

```python starter
def leaders(code):
    # your code here
    pass
```

```python tests
code = [("copy", "a", 1), ("cjump", "a", "L1", "L2"), ("label", "L1"), ("copy", "b", 2),
        ("jump", "L3"), ("label", "L2"), ("copy", "b", 3), ("label", "L3"), ("ret", "b")]
assert leaders(code) == [0, 2, 5, 7]
code2 = [("copy", "x", 1), ("ret", "x"), ("copy", "y", 2), ("ret", "y")]
assert leaders(code2) == [0, 2], "an instruction after a return starts a (dead) block"
assert leaders([("label", "L0"), ("ret", 0)]) == [0]
```

:::solution
```python
def leaders(code):
    result = {0} if code else set()
    for i, ins in enumerate(code):
        if ins[0] == "label":
            result.add(i)
        if ins[0] in ("jump", "cjump", "ret") and i + 1 < len(code):
            result.add(i + 1)
    return sorted(result)
```
Using a set avoids counting an index twice when a label directly follows a jump, which is the usual
case. The second test shows code after a `return` that nothing jumps to: it is a leader, but its
block is unreachable, and `to_blocks` in the lesson drops such blocks.
:::
:::

:::exercise [medium] An interpreter for TAC
Write `run(code, env)` that executes a list of TAC tuples (`copy`, `bin` with `+ - * <`, `label`,
`jump`, `cjump`, `ret`) starting from index 0, with `env` giving the initial variable values, and
returns the value of the `ret` that ends the run.

```python starter
def run(code, env):
    env = dict(env)
    # your code here
    pass
```

```python tests
fact = [("copy", "r", 1), ("label", "L1"), ("bin", "t", "<", 1, "n"), ("cjump", "t", "L2", "L3"),
        ("label", "L2"), ("bin", "r", "*", "r", "n"), ("bin", "n", "-", "n", 1), ("jump", "L1"),
        ("label", "L3"), ("ret", "r")]
assert run(fact, {"n": 5}) == 120
assert run(fact, {"n": 0}) == 1
assert run([("bin", "a", "+", "x", 2), ("ret", "a")], {"x": 40}) == 42
assert run([("ret", 7)], {}) == 7
```

:::hint
First build a dictionary from each label to its index. Then loop with a program counter `pc`;
`jump` and `cjump` set `pc` to a label's index, and every other instruction moves to `pc + 1`.
A helper `val(a)` returns `a` if it is an `int` and `env[a]` otherwise.
:::

:::solution
```python
def run(code, env):
    env = dict(env)
    where = {ins[1]: i for i, ins in enumerate(code) if ins[0] == "label"}
    val = lambda a: a if isinstance(a, int) else env[a]
    ops = {"+": lambda a, b: a + b, "-": lambda a, b: a - b,
           "*": lambda a, b: a * b, "<": lambda a, b: int(a < b)}
    pc = 0
    while True:
        ins = code[pc]
        pc += 1
        op = ins[0]
        if op == "copy":
            env[ins[1]] = val(ins[2])
        elif op == "bin":
            env[ins[1]] = ops[ins[2]](val(ins[3]), val(ins[4]))
        elif op == "jump":
            pc = where[ins[1]]
        elif op == "cjump":
            pc = where[ins[2] if val(ins[1]) else ins[3]]
        elif op == "ret":
            return val(ins[1])
```
Labels are no-ops at run time; they only mark positions. Copying `env` at the start keeps the
caller's dictionary unchanged. This interpreter is the reference semantics against which every
later transformation of the IR can be tested.
:::
:::

:::exercise [medium] Jumping code for conditions
Write `lower_cond(e, yes, no)` returning a list of TAC instructions that jumps to label `yes` if
condition `e` is true and to `no` otherwise. A condition is `("and", a, b)`, `("or", a, b)`,
`("not", a)`, or a comparison `(op, x, y)` with `op` in `< <= > >= == !=` and operands that are
names or numbers. A comparison becomes `("bin", t, op, x, y)` followed by `("cjump", t, yes, no)`.
Make fresh temporaries `c1`, `c2`, ... and labels `M1`, `M2`, ... with counters. `not` must emit no
instruction of its own. The tests run your code and check that the right side of `and`/`or` is
skipped when it should be.

```python starter
def lower_cond(e, yes, no):
    code, n = [], {"t": 0, "l": 0}
    def fresh(kind, prefix):
        n[kind] += 1
        return f"{prefix}{n[kind]}"
    # your code here: a recursive helper that appends to code
    return code
```

```python tests
def execute(code, env):
    """Run the jumping code; return ('yes' or 'no', comparisons evaluated)."""
    labels = {ins[1]: i for i, ins in enumerate(code) if ins[0] == "label"}
    ops = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b,
           ">=": lambda a, b: a >= b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b}
    val = lambda a: a if isinstance(a, int) else env[a]
    pc, evaluated = 0, 0
    while pc < len(code):
        ins = code[pc]; pc += 1
        if ins[0] == "bin":
            env[ins[1]] = ops[ins[2]](val(ins[3]), val(ins[4])); evaluated += 1
        elif ins[0] == "cjump":
            target = ins[2] if env[ins[1]] else ins[3]
            if target in ("yes", "no"): return target, evaluated
            pc = labels[target]
        elif ins[0] == "jump":
            if ins[1] in ("yes", "no"): return ins[1], evaluated
            pc = labels[ins[1]]
    raise AssertionError("fell off the end of the code")

e = ("and", ("!=", "p", 0), (">", "q", 1))
assert execute(lower_cond(e, "yes", "no"), {"p": 0, "q": 5}) == ("no", 1), "q > 1 must be skipped"
assert execute(lower_cond(e, "yes", "no"), {"p": 2, "q": 5}) == ("yes", 2)
e = ("or", ("<", "x", 0), ("not", ("==", "y", 3)))
assert execute(lower_cond(e, "yes", "no"), {"x": -1, "y": 3}) == ("yes", 1)
assert execute(lower_cond(e, "yes", "no"), {"x": 1, "y": 3}) == ("no", 2)
assert execute(lower_cond(e, "yes", "no"), {"x": 1, "y": 4}) == ("yes", 2)
code = lower_cond(("not", ("not", ("<", "a", "b"))), "yes", "no")
assert len(code) == 2, "not must cost no instructions"
assert execute(code, {"a": 1, "b": 2}) == ("yes", 1)
```

:::hint
`and`: make a fresh label `mid`, then `gen(a, mid, no)`, append `("label", mid)`, then
`gen(b, yes, no)`. `or` is the mirror image. `not`: `gen(a, no, yes)`.
:::

:::solution
```python
def lower_cond(e, yes, no):
    code, n = [], {"t": 0, "l": 0}
    def fresh(kind, prefix):
        n[kind] += 1
        return f"{prefix}{n[kind]}"
    def gen(e, yes, no):
        kind = e[0]
        if kind == "and":
            mid = fresh("l", "M")
            gen(e[1], mid, no); code.append(("label", mid)); gen(e[2], yes, no)
        elif kind == "or":
            mid = fresh("l", "M")
            gen(e[1], yes, mid); code.append(("label", mid)); gen(e[2], yes, no)
        elif kind == "not":
            gen(e[1], no, yes)
        else:
            t = fresh("t", "c")
            code.append(("bin", t, kind, e[1], e[2]))
            code.append(("cjump", t, yes, no))
    gen(e, yes, no)
    return code
```
The recursion passes *where to go* down the tree instead of passing values up. That is why `not`
is free and why `and` can skip its right operand: the left operand's false exit goes straight to
`no`. The same idea in a code generator produces the compare-and-branch instructions of lesson 6.
:::
:::

:::exercise [hard] Dominators by fixed point
Write `dominators(succ, entry)` that returns a dictionary mapping each block to the **set** of
blocks that dominate it, using the iterative definition: start with Dom(entry) = {entry} and
Dom(B) = all blocks for every other B; then repeatedly set
$\text{Dom}(B) = \{B\} \cup \bigcap_{P \in \text{preds}(B)} \text{Dom}(P)$ until nothing changes.
`succ` maps every block to its list of successors; assume every block is reachable.

```python starter
def dominators(succ, entry):
    nodes = list(succ)
    preds = {n: [] for n in nodes}
    for n in nodes:
        for s in succ[n]:
            preds[s].append(n)
    dom = {n: set(nodes) for n in nodes}
    dom[entry] = {entry}
    # your code here
    return dom
```

```python tests
cfg = {"entry": ["L1"], "L1": ["L2", "L6"], "L2": ["L3", "L4"], "L3": ["L5"],
       "L4": ["L5"], "L5": ["L1"], "L6": []}
d = dominators(cfg, "entry")
assert d["L1"] == {"entry", "L1"}
assert d["L5"] == {"entry", "L1", "L2", "L5"}
assert d["L3"] == {"entry", "L1", "L2", "L3"}
assert d["L6"] == {"entry", "L1", "L6"}
diamond = {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}
assert dominators(diamond, "A")["D"] == {"A", "D"}
# a loop with two entries into its body: neither X nor Y dominates the other
two = {"S": ["X", "Y"], "X": ["Y"], "Y": ["X"]}
d2 = dominators(two, "S")
assert d2["X"] == {"S", "X"} and d2["Y"] == {"S", "Y"}
```

:::hint
Inside a `while changed:` loop, for every block other than the entry, compute
`new = {b} | set.intersection(*(dom[p] for p in preds[b]))` and compare it with `dom[b]`. Starting
from "everything" and shrinking is what makes the answer the largest solution, which is the right
one.
:::

:::solution
```python
def dominators(succ, entry):
    nodes = list(succ)
    preds = {n: [] for n in nodes}
    for n in nodes:
        for s in succ[n]:
            preds[s].append(n)
    dom = {n: set(nodes) for n in nodes}
    dom[entry] = {entry}
    changed = True
    while changed:
        changed = False
        for b in nodes:
            if b == entry:
                continue
            new = {b} | set.intersection(*(dom[p] for p in preds[b]))
            if new != dom[b]:
                dom[b], changed = new, True
    return dom
```
The sets only ever shrink, so the loop must stop. Why start from "all blocks"? In a loop, `L1`'s
predecessors include `L5`, whose set is not yet known; starting `L5` at "everything" makes it
neutral for the intersection, so the first pass gets the right answer for `L1` and later passes
only remove what is not a dominator. Starting from empty sets would wrongly conclude that nothing
dominates anything inside a loop. This is the same pattern as the definite-assignment exercise of
lesson 4, now on a graph, and it is a first example of the dataflow framework of lesson 8.
:::
:::

:::exercise [hard] Where do the phis go?
Write `place_phis(preds, idom, defsites)`. `preds` maps each block to its predecessors, `idom`
maps each block to its immediate dominator (the entry maps to itself), and `defsites` is the set
of blocks that assign some variable `x`. First compute dominance frontiers: for every block B with
two or more predecessors, walk from each predecessor up the dominator tree (`runner = p`, then
`runner = idom[runner]`) until reaching `idom[B]`, adding B to DF of every block visited. Then
return the **iterated** dominance frontier of `defsites`: the set of blocks that need a phi for
`x`, remembering that a phi is itself a definition.

```python starter
def place_phis(preds, idom, defsites):
    df = {b: set() for b in preds}
    # your code here: dominance frontiers, then a worklist
    return set()
```

```python tests
preds = {"entry": [], "L1": ["entry", "L5"], "L2": ["L1"], "L3": ["L2"], "L4": ["L2"],
         "L5": ["L3", "L4"], "L6": ["L1"]}
idom = {"entry": "entry", "L1": "entry", "L2": "L1", "L3": "L2", "L4": "L2", "L5": "L2", "L6": "L1"}
assert place_phis(preds, idom, {"entry", "L3", "L4"}) == {"L1", "L5"}, "like s in the lesson"
assert place_phis(preds, idom, {"entry", "L5"}) == {"L1"}, "like i in the lesson"
assert place_phis(preds, idom, {"L2"}) == {"L1"}
assert place_phis(preds, idom, {"entry"}) == set()
# iterated: a phi at J creates a definition whose frontier needs another phi at K
p2 = {"S": [], "A": ["S"], "B": ["S"], "J": ["A", "B"], "C": ["J"], "K": ["J", "C"]}
i2 = {"S": "S", "A": "S", "B": "S", "J": "S", "C": "J", "K": "J"}
assert place_phis(p2, i2, {"A"}) == {"J"}
p3 = {"S": [], "A": ["S"], "B": ["S"], "J": ["A", "B"], "C": ["S"], "K": ["J", "C"]}
i3 = {"S": "S", "A": "S", "B": "S", "J": "S", "C": "S", "K": "S"}
assert place_phis(p3, i3, {"A"}) == {"J", "K"}, "the phi at J is a new definition reaching K"
```

:::hint
After computing `df`, use a worklist starting with all of `defsites`. Pop a block `d`; for every
`y` in `df[d]` not yet in the result, add `y` to the result and push `y` (its phi is a definition).
:::

:::solution
```python
def place_phis(preds, idom, defsites):
    df = {b: set() for b in preds}
    for b, ps in preds.items():
        if len(ps) >= 2:
            for p in ps:
                runner = p
                while runner != idom[b]:
                    df[runner].add(b)
                    runner = idom[runner]
    result, work = set(), list(defsites)
    while work:
        d = work.pop()
        for y in df[d]:
            if y not in result:
                result.add(y)
                work.append(y)
    return result
```
The dominance-frontier loop is the Cooper-Harvey-Kennedy method used in the lesson: a join block B
belongs to the frontier of every block on the dominator-tree path from each predecessor up to (but
not including) B's immediate dominator. In the last test, `x` defined in A meets the other path at
J, so J needs a phi; that phi is a new version of `x`, which then meets the path through C at K, so K
needs one too. Without iteration, K's phi would be missed and the renaming would give K the wrong
version along one edge.
:::
:::

:::summary
- An **IR** is the compiler's internal language; trees suit checking, linear code suits code
  generation, and graphs (CFG, SSA) suit analysis. Compilers lower through several levels.
- **Three-address code** names every intermediate result and makes evaluation order explicit;
  lowering is post-order for expressions and label-and-jump patterns for statements.
- **Jumping code** (`cond(e, yes, no)`) implements short-circuit `&&`, `||` and `!` without
  computing 0 or 1, and makes `!` free.
- **Basic blocks** start at **leaders** (first instruction, labels, after jumps); the **CFG**
  connects them. A TAC **interpreter** gives a reference semantics for testing.
- A **dominates** B if every path to B passes through A; immediate dominators form a tree; a
  **back edge** to a dominator marks a loop. The **dominance frontier** is where dominance ends.
- **SSA** gives every variable one static definition; **phi functions** at the iterated dominance
  frontiers of a variable's definitions merge versions, and **renaming** along the dominator tree
  assigns versions. On SSA, many optimisations become simple.
:::
