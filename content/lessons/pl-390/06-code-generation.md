---
title: "Code generation"
minutes: 95
objectives:
  - "Translate each three-address instruction into RISC-V, including comparisons, calls and returns"
  - "Lay out a stack frame and write prologues and epilogues that follow the RISC-V calling convention"
  - "Compile complete MiniC programs to RISC-V, run them on a simulator and test them against the IR interpreter"
  - "Explain instruction selection as tree tiling, and implement maximal munch"
---

Compile `int sum(int *a, int n)` with GCC at `-O0`, the "no optimisation" setting, and you get
several times as many instructions as at `-O2`: every variable lives in memory, and every
statement loads its operands, computes, and stores the result back. It looks wasteful, and it is,
but it is also *obviously correct*: each statement's code can be checked on its own, every
variable is always where the debugger expects it, and nothing one statement does can confuse the
next. That is exactly the right first goal for a back end. In this lesson you write that simple,
correct code generator for MiniC, connect it to the front end, and watch MiniC programs run on the
RISC-V simulator from sys-240. Then you meet **instruction selection**, the first step from
"correct" towards "good", which the last two lessons continue.

## The target and the contract

Our target is 32-bit RISC-V with the multiply-divide extension (RV32IM), the instruction set you
programmed in sys-240. The code generator must respect the **calling convention**, so that MiniC
functions can call each other (and, in principle, functions compiled by GCC):

| Register | Role | Saved by |
|---|---|---|
| `a0`-`a7` | the first eight arguments; `a0` also holds the return value | caller |
| `ra` | return address, set by `call` | caller |
| `sp` | stack pointer, a multiple of 16, grows downwards | callee |
| `t0`-`t6` | temporaries | caller |
| `s0`-`s11` | saved registers | callee |
| `zero` | always 0 | |

The simulator is sys-240's, with four small additions: `div` and `rem` (which round towards zero,
as C and MiniC require), the pseudo-instructions `seqz` and `snez` ("set if equal to zero" and
"set if not equal to zero"), and counters for the loads and stores executed, which will measure our
progress. Running starts at the first line, with `ra` set so that the final `ret` stops the
machine; so the code generator puts `main` first. Labels inside a function are written
`function.label` (for example `gcd.L1`): a dot cannot occur in a MiniC name, so two functions'
labels can never clash with each other or with function names.

## A simple, correct code generator

The plan is the `-O0` plan: every variable and every temporary of a function gets a 4-byte
**slot** in the function's **stack frame**, at a fixed offset from `sp`. Each TAC instruction
becomes a short, fixed sequence that loads its operands into scratch registers `t0` and `t1`,
computes, and stores the result into the destination's slot.

```text
 higher addresses
   │ caller's frame          │
   ├─────────────────────────┤ ← sp on entry
   │ saved ra    frame - 4   │
   │ (padding to 16 bytes)   │
   │ slot of last variable   │
   │ ...                     │
   │ slot of b         4     │
   │ slot of a         0     │
   └─────────────────────────┘ ← sp inside the function (moved down by `frame`)
```

The **prologue** reserves the frame (`addi sp, sp, -frame`), saves `ra` (it will be overwritten by
any call this function makes), and stores the incoming arguments from `a0`, `a1`, ... into the
parameters' slots. Every `return` loads the value into `a0` and runs the **epilogue**: restore
`ra`, release the frame, `ret`.

| TAC | RISC-V |
|---|---|
| `x = a` | load `a` into `t0`; `sw t0, slot(x)` |
| `x = a + b` | load `a` into `t0`, `b` into `t1`; `add t0, t0, t1`; store |
| `x = a / b`, `x = a % b` | the same with `div`, `rem` |
| `x = a < b` | `slt t0, t0, t1` |
| `x = a > b` | `slt t0, t1, t0` (swap the operands) |
| `x = a <= b` | `slt t0, t1, t0` then `xori t0, t0, 1` (not greater) |
| `x = a >= b` | `slt t0, t0, t1` then `xori t0, t0, 1` (not less) |
| `x = a == b`, `x = a != b` | `sub t0, t0, t1` then `seqz t0, t0` or `snez t0, t0` |
| `x = -a`, `x = !a` | `neg t0, t0` or `seqz t0, t0` |
| `x = call f(a, b)` | load the arguments into `a0`, `a1`; `call f`; `sw a0, slot(x)` |
| `if a goto L1 else L2` | load `a` into `t0`; `bnez t0, f.L1`; `j f.L2` |
| `goto L` | `j f.L` |
| `return a` | load `a` into `a0`; epilogue |

"Load `a`" means `li t0, a` for a constant and `lw t0, slot(a)(sp)` for a variable. RISC-V has
only `slt` among the comparisons, so the other five are built from it, which is the kind of
detail instruction selection is about.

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

# ---- RISC-V simulator from sys-240, extended: div/rem, seqz/snez, load/store counts ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
def tdiv(a, b):                         # RISC-V div: round towards zero
    a, b = signed(a), signed(b)
    return -1 if b == 0 else (abs(a) // abs(b)) * (1 if (a < 0) == (b < 0) else -1)
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "div": tdiv, "rem": lambda a, b: a if signed(b) == 0 else signed(a) - signed(b) * tdiv(a, b),
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}
UN = {"mv": lambda a: a, "neg": lambda a: -a, "seqz": lambda a: int(a == 0),
      "snez": lambda a: int(a != 0), "not": lambda a: ~a}

def parse_asm(src):
    labels, prog = {}, []
    for line in src.splitlines():
        line = line.split("#")[0].strip()
        while ":" in line:
            name, line = line.split(":", 1)
            labels[name.strip()], line = 4 * len(prog), line.strip()
        if line:
            op, *rest = line.split(None, 1)
            prog.append((op, [t.strip() for t in "".join(rest).split(",") if t.strip()]))
    return labels, prog

def run(src, regs=None, mem=None, max_steps=2_000_000):
    """Run from the first line until the final `ret`. Returns registers, memory, statistics."""
    labels, prog = parse_asm(src)
    END = 4 * len(prog)
    x, mem, pc = [0] * 32, dict(mem or {}), 0
    stats = {"steps": 0, "loads": 0, "stores": 0}
    x[REG["ra"]], x[REG["sp"]] = END, STACK_TOP
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a:#x}"
        return a
    while pc != END:
        assert 0 <= pc < END, f"jumped outside the program (pc={pc:#x})"
        assert stats["steps"] < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op in UN:   d, v = a[0], UN[op](r(1))
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0); stats["loads"] += 1
        elif op == "sw": mem[addr(a[1])] = r(0); stats["stores"] += 1
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, stats["steps"] = nxt, stats["steps"] + 1
    return x, mem, stats

def reg(x, name): return signed(x[REG[name]])

# ---------------- naive code generation: every variable lives in a stack slot ----------------
BIN = {"+": ["add"], "-": ["sub"], "*": ["mul"], "/": ["div"], "%": ["rem"],
       "<": ["slt"], ">": ["slt", "swap"], "<=": ["slt", "swap", "not1"],
       ">=": ["slt", "not1"], "==": ["sub", "seqz"], "!=": ["sub", "snez"]}

def variables(params, code):
    """Every name the function mentions, parameters first."""
    names = list(params)
    for ins in code:
        op = ins[0]
        mentioned = {"copy": ins[1:3], "bin": ins[1:2] + ins[3:5], "un": ins[1:2] + ins[3:4],
                     "call": ins[1:2] + tuple(ins[3]) if op == "call" else (),
                     "cjump": ins[1:2], "ret": ins[1:2]}.get(op, ())
        for v in mentioned:
            if isinstance(v, str) and v not in names: names.append(v)
    return names

def gen_function(name, params, code):
    names = variables(params, code)
    frame = (4 * len(names) + 4 + 15) // 16 * 16          # slots + saved ra, 16-byte aligned
    slot = {v: 4 * k for k, v in enumerate(names)}
    out = [f"{name}:", f"    addi sp, sp, -{frame}", f"    sw ra, {frame - 4}(sp)"]
    emit = lambda s: out.append("    " + s)
    for k, p in enumerate(params):
        emit(f"sw a{k}, {slot[p]}(sp)")
    def load(reg, a):
        emit(f"li {reg}, {a}" if isinstance(a, int) else f"lw {reg}, {slot[a]}(sp)")
    lab = lambda l: f"{name}.{l}"                          # labels are local to the function
    for ins in code:
        op = ins[0]
        if op == "label":
            out.append(f"{lab(ins[1])}:")
        elif op == "copy":
            load("t0", ins[2]); emit(f"sw t0, {slot[ins[1]]}(sp)")
        elif op == "bin":
            load("t0", ins[3]); load("t1", ins[4])
            a, b = "t0", "t1"
            steps = BIN[ins[2]]
            if "swap" in steps: a, b = b, a
            emit(f"{steps[0]} t0, {a}, {b}")
            if "not1" in steps: emit("xori t0, t0, 1")
            if "seqz" in steps: emit("seqz t0, t0")
            if "snez" in steps: emit("snez t0, t0")
            emit(f"sw t0, {slot[ins[1]]}(sp)")
        elif op == "un":
            load("t0", ins[3])
            emit("neg t0, t0" if ins[2] == "-" else "seqz t0, t0")
            emit(f"sw t0, {slot[ins[1]]}(sp)")
        elif op == "call":
            for k, a in enumerate(ins[3]):
                load(f"a{k}", a)
            emit(f"call {ins[2]}")
            emit(f"sw a0, {slot[ins[1]]}(sp)")
        elif op == "jump":
            emit(f"j {lab(ins[1])}")
        elif op == "cjump":
            load("t0", ins[1]); emit(f"bnez t0, {lab(ins[2])}"); emit(f"j {lab(ins[3])}")
        elif op == "ret":
            load("a0", ins[1])
            emit(f"lw ra, {frame - 4}(sp)"); emit(f"addi sp, sp, {frame}"); emit("ret")
    return out

def gen_program(funcs):
    funcs = sorted(funcs, key=lambda f: f[0] != "main")    # main first: the simulator starts there
    return "\n".join(line for f in funcs for line in gen_function(*f))

GCD = """
function main():
    t1 = call gcd(84, 36)
    return t1
function gcd(a, b):
    goto L1
L1:
    t1 = b != 0
    if t1 goto L2 else L3
L2:
    t2 = a % b
    t = t2
    a = b
    b = t
    goto L1
L3:
    return a
"""
asm = gen_program(read_tac(GCD))
print(asm)
x, mem, stats = run(asm)
print("\na0 =", reg(x, "a0"), "  ", stats)
```

The listing is long, but every line is explained by the table above, and the simulator returns
the right answer, $\gcd(84, 36) = 12$, in register `a0`.

:::example Reading the generated code
**Problem.** In the code for `gcd`, why is the frame 32 bytes, and what does the block `gcd.L2`
cost per loop iteration in instructions and memory accesses?

**Plan.** Count the variables; count the instructions of the block from the table.

**Solution.**

1. **Frame.** `gcd` mentions five names: `a`, `b`, `t1`, `t2`, `t`. That is 20 bytes of slots plus
   4 for `ra`: 24 bytes, rounded up to the next multiple of 16, which is **32**. The slots are at
   offsets 0, 4, 8, 12, 16 and `ra` at 28.
2. **gcd.L2**, which is `t2 = a % b; t = t2; a = b; b = t; goto L1`: the `%` costs 2 loads, `rem`
   and a store (4 instructions); each of the three copies costs a load and a store (6); the `goto`
   is a `j`. Total **11 instructions, 5 loads and 4 stores**.
3. The loop test `gcd.L1` adds 7 more executed instructions (with 2 loads and 1 store): `lw`, `li`,
   `sub`, `snez`, `sw`, `lw`, `bnez`.

**Check.** One iteration costs 18 instructions, 12 of them memory accesses. A person writing
assembly would keep `a` and `b` in registers and write

```text
L1: beqz a1, L3          # while (b != 0)
    rem  t0, a0, a1      #   t = a % b
    mv   a0, a1          #   a = b
    mv   a1, t0          #   b = t
    j    L1
```

which is 5 instructions and no memory accesses: more than three times faster. Closing most of that
gap is the job of lessons 7 and 8.
:::

## Whole programs: from MiniC source to a running machine

Now connect everything: lesson 3's parser, lesson 5's lowering, and the code generator. For
compactness this program skips lesson 4's checker (so it assumes programs are well typed and have
no shadowed names); the project puts it back.

The program also does what every compiler test suite does: **differential testing**. Each program
runs twice, once compiled on the simulator and once in the TAC interpreter of lesson 5, and both
answers are compared with the expected one. A mismatch between the simulator and the interpreter
points at the back end; a mismatch between the interpreter and the expected value points at the
front end. The five test programs cover recursion, loops, `bool` functions, C's rounding of
negative division, and short-circuit evaluation (if `&&` evaluated both sides, `boom(0)` would
divide by zero).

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

# ---- RISC-V simulator from sys-240, extended: div/rem, seqz/snez, load/store counts ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
def tdiv(a, b):                         # RISC-V div: round towards zero
    a, b = signed(a), signed(b)
    return -1 if b == 0 else (abs(a) // abs(b)) * (1 if (a < 0) == (b < 0) else -1)
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "div": tdiv, "rem": lambda a, b: a if signed(b) == 0 else signed(a) - signed(b) * tdiv(a, b),
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}
UN = {"mv": lambda a: a, "neg": lambda a: -a, "seqz": lambda a: int(a == 0),
      "snez": lambda a: int(a != 0), "not": lambda a: ~a}

def parse_asm(src):
    labels, prog = {}, []
    for line in src.splitlines():
        line = line.split("#")[0].strip()
        while ":" in line:
            name, line = line.split(":", 1)
            labels[name.strip()], line = 4 * len(prog), line.strip()
        if line:
            op, *rest = line.split(None, 1)
            prog.append((op, [t.strip() for t in "".join(rest).split(",") if t.strip()]))
    return labels, prog

def run(src, regs=None, mem=None, max_steps=2_000_000):
    """Run from the first line until the final `ret`. Returns registers, memory, statistics."""
    labels, prog = parse_asm(src)
    END = 4 * len(prog)
    x, mem, pc = [0] * 32, dict(mem or {}), 0
    stats = {"steps": 0, "loads": 0, "stores": 0}
    x[REG["ra"]], x[REG["sp"]] = END, STACK_TOP
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a:#x}"
        return a
    while pc != END:
        assert 0 <= pc < END, f"jumped outside the program (pc={pc:#x})"
        assert stats["steps"] < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op in UN:   d, v = a[0], UN[op](r(1))
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0); stats["loads"] += 1
        elif op == "sw": mem[addr(a[1])] = r(0); stats["stores"] += 1
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, stats["steps"] = nxt, stats["steps"] + 1
    return x, mem, stats

def reg(x, name): return signed(x[REG[name]])

# ---------------- naive code generation: every variable lives in a stack slot ----------------
BIN = {"+": ["add"], "-": ["sub"], "*": ["mul"], "/": ["div"], "%": ["rem"],
       "<": ["slt"], ">": ["slt", "swap"], "<=": ["slt", "swap", "not1"],
       ">=": ["slt", "not1"], "==": ["sub", "seqz"], "!=": ["sub", "snez"]}

def variables(params, code):
    """Every name the function mentions, parameters first."""
    names = list(params)
    for ins in code:
        op = ins[0]
        mentioned = {"copy": ins[1:3], "bin": ins[1:2] + ins[3:5], "un": ins[1:2] + ins[3:4],
                     "call": ins[1:2] + tuple(ins[3]) if op == "call" else (),
                     "cjump": ins[1:2], "ret": ins[1:2]}.get(op, ())
        for v in mentioned:
            if isinstance(v, str) and v not in names: names.append(v)
    return names

def gen_function(name, params, code):
    names = variables(params, code)
    frame = (4 * len(names) + 4 + 15) // 16 * 16          # slots + saved ra, 16-byte aligned
    slot = {v: 4 * k for k, v in enumerate(names)}
    out = [f"{name}:", f"    addi sp, sp, -{frame}", f"    sw ra, {frame - 4}(sp)"]
    emit = lambda s: out.append("    " + s)
    for k, p in enumerate(params):
        emit(f"sw a{k}, {slot[p]}(sp)")
    def load(reg, a):
        emit(f"li {reg}, {a}" if isinstance(a, int) else f"lw {reg}, {slot[a]}(sp)")
    lab = lambda l: f"{name}.{l}"                          # labels are local to the function
    for ins in code:
        op = ins[0]
        if op == "label":
            out.append(f"{lab(ins[1])}:")
        elif op == "copy":
            load("t0", ins[2]); emit(f"sw t0, {slot[ins[1]]}(sp)")
        elif op == "bin":
            load("t0", ins[3]); load("t1", ins[4])
            a, b = "t0", "t1"
            steps = BIN[ins[2]]
            if "swap" in steps: a, b = b, a
            emit(f"{steps[0]} t0, {a}, {b}")
            if "not1" in steps: emit("xori t0, t0, 1")
            if "seqz" in steps: emit("seqz t0, t0")
            if "snez" in steps: emit("snez t0, t0")
            emit(f"sw t0, {slot[ins[1]]}(sp)")
        elif op == "un":
            load("t0", ins[3])
            emit("neg t0, t0" if ins[2] == "-" else "seqz t0, t0")
            emit(f"sw t0, {slot[ins[1]]}(sp)")
        elif op == "call":
            for k, a in enumerate(ins[3]):
                load(f"a{k}", a)
            emit(f"call {ins[2]}")
            emit(f"sw a0, {slot[ins[1]]}(sp)")
        elif op == "jump":
            emit(f"j {lab(ins[1])}")
        elif op == "cjump":
            load("t0", ins[1]); emit(f"bnez t0, {lab(ins[2])}"); emit(f"j {lab(ins[3])}")
        elif op == "ret":
            load("a0", ins[1])
            emit(f"lw ra, {frame - 4}(sp)"); emit(f"addi sp, sp, {frame}"); emit("ret")
    return out

def gen_program(funcs):
    funcs = sorted(funcs, key=lambda f: f[0] != "main")    # main first: the simulator starts there
    return "\n".join(line for f in funcs for line in gen_function(*f))

def compile_minic(src):
    gen = IRGen()
    tac = [gen.function(f) for f in parse(src)]
    return tac, gen_program(tac)

PROGRAMS = {
    "factorial": ("int fact(int n) { if (n <= 1) return 1; return n * fact(n - 1); }"
                  "int main() { return fact(10); }", 3628800),
    "fibonacci": ("int fib(int n) { if (n < 2) return n; return fib(n - 1) + fib(n - 2); }"
                  "int main() { return fib(15); }", 610),
    "primes":    ("bool prime(int n) { int d = 2; if (n < 2) return false;"
                  "  while (d * d <= n) { if (n % d == 0) return false; d = d + 1; } return true; }"
                  "int main() { int c = 0; int k = 0;"
                  "  while (k < 100) { if (prime(k)) c = c + 1; k = k + 1; } return c; }", 25),
    "division":  ("int main() { return (-7 / 2) * 100 + (-7 % 2) * 10 + 7 % -2; }", -309),
    "shortcut":  ("int boom(int x) { return 1 / x; }"
                  "int main() { int z = 0; if (z != 0 && boom(z) > 0) return 1; return 2; }", 2),
}
for name, (src, expected) in PROGRAMS.items():
    tac, asm = compile_minic(src)
    x, mem, stats = run(asm)
    got, ref = reg(x, "a0"), run_tac(tac)
    status = "ok" if got == ref == expected else "MISMATCH"
    print(f"{name:10} simulator {got:8}  interpreter {ref:8}  expected {expected:8}  {status}"
          f"   {stats['steps']:6} instructions, {len(asm.splitlines())} lines of assembly")
```

`fib(15)` takes over 44,000 simulated instructions, because the naive code generator saves and
reloads everything, and computing `fib(15)` makes 1,973 calls to `fib` in all. Note also how little the back end needed
to know about MiniC: nothing at all. It translates TAC, so any language lowered to this TAC could
use it unchanged. That is the $m + n$ argument from lesson 1, working in your own compiler.

## Instruction selection as tree tiling

Our translation table maps each TAC instruction to a fixed sequence. Real targets offer several
ways to compute the same thing, and good code picks the cheapest. On RISC-V:

* `x + 5` can be `addi` with an immediate, rather than `li` then `add`;
* `x * 8` can be a shift, `slli x, 3`, rather than `li` then `mul` (multiplication is slower);
* the address `a + 12` feeding a load can be folded into `lw r, 12(a)`;
* a comparison feeding a branch can be a single compare-and-branch such as `blt a, b, L`.

**Instruction selection** is the problem of covering the IR with the target's instructions at
minimum cost. Think of an expression as a tree and each instruction as a **tile**: a small tree
pattern it can compute in one go. `lw r, c(base)` is the tile `load(+(base, const c))`; `addi` is
`+(e, const c)` with `c` fitting in 12 bits; `slli` is `*(e, const 2^k)`. Selection means covering
the whole tree with non-overlapping tiles.

**Maximal munch** is the greedy algorithm: at the root, use the *largest* tile that matches, then
recursively cover the subtrees left uncovered. Instructions are emitted bottom-up, each writing a
fresh **virtual register** (`v1`, `v2`, ...): at this stage the code may use as many registers as
it likes, and the register allocator of lesson 7 maps them onto real ones.

```python run
# Instruction selection by maximal munch over expression trees.
# Trees: ("reg", name) a value already in a register, ("const", n), ("load", addr),
#        ("+", a, b), ("*", a, b). Code uses unlimited virtual registers v1, v2, ...
def fits12(n): return -2048 <= n < 2048           # RISC-V immediates are 12-bit signed
def is_pow2(n): return n > 0 and n & (n - 1) == 0

def select(tree):
    code, count = [], [0]
    def new():
        count[0] += 1; return f"v{count[0]}"
    def munch(t):
        """Emit code for t; return the register holding its value. Biggest tile first."""
        op = t[0]
        if op == "reg":
            return t[1]
        if op == "const":
            r = new(); code.append(f"li {r}, {t[1]}"); return r
        if op == "load":
            a = t[1]
            if a[0] == "+" and a[2][0] == "const" and fits12(a[2][1]):   # lw off(base)
                base = munch(a[1]); r = new(); code.append(f"lw {r}, {a[2][1]}({base})"); return r
            base = munch(a); r = new(); code.append(f"lw {r}, 0({base})"); return r
        if op == "+":
            for x, y in ((t[1], t[2]), (t[2], t[1])):                     # + is commutative
                if y[0] == "const" and fits12(y[1]):                      # addi
                    a = munch(x); r = new(); code.append(f"addi {r}, {a}, {y[1]}"); return r
            a, b = munch(t[1]), munch(t[2]); r = new(); code.append(f"add {r}, {a}, {b}"); return r
        if op == "*":
            for x, y in ((t[1], t[2]), (t[2], t[1])):
                if y[0] == "const" and is_pow2(y[1]):                     # slli by log2
                    a = munch(x); r = new()
                    code.append(f"slli {r}, {a}, {y[1].bit_length() - 1}"); return r
            a, b = munch(t[1]), munch(t[2]); r = new(); code.append(f"mul {r}, {a}, {b}"); return r
        raise ValueError(op)
    result = munch(tree)
    return code, result

# x = a[i + 1] + 100, where a's address is in s1 and i is in s2 (4-byte ints)
addr = ("+", ("reg", "s1"), ("*", ("+", ("reg", "s2"), ("const", 1)), ("const", 4)))
tree = ("+", ("load", addr), ("const", 100))
code, r = select(tree)
print("\n".join(code)); print(f"# result in {r}: {len(code)} instructions")

# a[3] * 6: the load uses an offset; 6 is not a power of 2, so it needs li + mul
code, r = select(("*", ("load", ("+", ("reg", "s1"), ("const", 12))), ("const", 6)))
print(); print("\n".join(code)); print(f"# result in {r}: {len(code)} instructions")
```

For `a[i + 1] + 100`, maximal munch chose `addi` twice and `slli` for the multiplication by 4;
for `a[3] * 6` it folded the offset into the load. Maximal munch is not always optimal, because
a big tile at the root can force poor choices below it; **dynamic programming** over the tree
finds the cheapest covering exactly (one of the exercises), and tools such as BURG generate such
selectors from a table of tiles and costs. LLVM's instruction selectors work on a DAG with patterns
written in its TableGen language; they are the same idea at industrial scale.

:::example Tiling by hand
**Problem.** Select instructions for `p[2] * 16 + 3000`, where the address `p` is in register `s1`
and array elements are 4 bytes, so `p[2]` is `load(+(reg s1, const 8))`. How many instructions does
maximal munch produce, and why is the constant 3000 not folded into an `addi`?

**Plan.** Start at the root, take the largest matching tile, and recurse into the uncovered
subtrees; then emit bottom-up.

**Solution.**

1. **Root `+`.** The `addi` tile needs a constant operand that fits in 12 signed bits
   ($-2048 \le c < 2048$). 3000 does not, so only the general `add` tile matches; both operands
   remain to be covered.
2. **Left operand `*`** with constant 16, a power of two: the `slli` tile, shifting by 4. Its operand,
   the load, remains.
3. **The load** of `+(reg s1, const 8)`: the `lw` tile with an offset covers the load *and* the
   addition: `lw v1, 8(s1)`.
4. **Right operand**, the constant 3000: `li v3, 3000` (the assembler expands this into `lui` and
   `addi`, as in sys-240).
5. Emitted bottom-up: `lw v1, 8(s1)`, `slli v2, v1, 4`, `li v3, 3000`, `add v4, v2, v3`.

**Check.** Calling `select` on the tree
`("+", ("*", ("load", ("+", ("reg", "s1"), ("const", 8))), ("const", 16)), ("const", 3000))` in the
program above returns exactly these four instructions. With the constant 300 instead, the root
would match `addi` and the code would shrink to three instructions; that 12-bit limit is a property
of the RISC-V instruction encoding (sys-240, lesson 1), which is why instruction selection lives in
the target-specific back end.
:::

RISC-V makes selection relatively easy: few addressing modes, three-operand instructions, and all
instructions the same size. On x86-64, selection is much richer and harder: an instruction such as
`add rax, [rbx + 8*rcx + 16]` combines a scaled index, an offset and a memory operand in one tile,
most instructions overwrite one of their operands (two-address form), and some instructions demand
particular registers (division uses `rax` and `rdx`).

:::aside What a production back end adds
After selection, real back ends run **register allocation** (lesson 7) and **instruction
scheduling**, which reorders independent instructions to avoid pipeline stalls (sys-240, lesson 5):
for example, moving a load earlier so its value arrives before it is needed. Then a **peephole
optimiser** slides a small window over the code, replacing patterns such as a store immediately
followed by a load of the same slot. Finally an **assembler** turns the text into machine code, and
a **linker** joins the separately compiled pieces. Debuggers rely on extra **debug information**
mapping machine code back to source lines and variables to their slots, which is one more reason
`-O0` keeps every variable in memory.
:::

:::warning Common mistakes
1. **Forgetting to save `ra`.** A function that makes a call overwrites `ra`; without saving it in
   the prologue, its own `ret` jumps back into itself. The naive generator saves it in every
   function, which is simple and always right.
2. **A frame that is not a multiple of 16.** The RISC-V ABI requires `sp` to stay 16-byte aligned;
   the simulator does not check, but real hardware and libraries rely on it.
3. **Global labels.** If two functions both use `L1`, the assembler sees one label twice. Prefix
   labels with the function's name, as `gcd.L1` does.
4. **Swapping operands wrongly.** `a > b` is `slt t0, t1, t0` (is `b < a`?), and `a <= b` is the
   *negation* of `a > b`. Mixing these up gives code that works on half the inputs; test each
   comparison on equal, smaller and larger operands.
5. **Testing on one program.** Code generators have many paths (each operator, each argument count,
   recursion, constants that do not fit in 12 bits). Use differential testing on many programs, as
   the end-to-end program does.
:::

:::quiz Quick check
- q: "A function mentions 7 variables and temporaries, and the naive generator also saves `ra`. How big is its frame?"
  options: ["28 bytes", "32 bytes", "48 bytes", "16 bytes"]
  answer: B
  solution: |
    1. 7 slots of 4 bytes is 28 bytes, plus 4 for `ra` is 32 bytes.
    2. 32 is already a multiple of 16, so the frame is **32 bytes**.
    3. 28 forgets `ra`; 48 would be the size for 9 or more slots (40 or more bytes, rounded up); 16 is too small.
- q: "Which RISC-V sequence computes `t0 = (t0 >= t1)` for signed values?"
  options: ["`slt t0, t0, t1`", "`slt t0, t1, t0`", "`slt t0, t0, t1` then `xori t0, t0, 1`", "`sub t0, t0, t1` then `snez t0, t0`"]
  answer: C
  solution: |
    1. `a >= b` is the negation of `a < b`.
    2. `slt t0, t0, t1` computes `a < b` as 0 or 1, and `xori t0, t0, 1` flips it: **C**.
    3. A computes `a < b`; B computes `a > b`; D computes `a != b`.
- q: "In the naive code generator, where does the value of every variable live between instructions?"
  options: ["In a callee-saved register", "In its slot in the stack frame", "In register t0", "In a0"]
  answer: B
  solution: |
    1. Each TAC instruction loads its operands from their slots into scratch registers and stores its result back.
    2. So between instructions, every variable's value is in its **stack slot**. The scratch registers t0 and t1 hold values only within one instruction's sequence, and a0 only around calls and returns.
- q: "Which statements about maximal munch are true? Select all that apply."
  type: multi
  options: ["It chooses the largest tile that matches at the root, then covers the remaining subtrees", "It always finds the cheapest covering", "It emits code using virtual registers, which register allocation later maps to real ones", "It is used to turn `x * 8` into a shift when a shift tile exists"]
  answer: [A, C, D]
  solution: |
    1. A describes the algorithm.
    2. B is false: a greedy choice at the root can force poor tiles below; dynamic programming finds the optimum.
    3. C is true: selection uses unlimited virtual registers.
    4. D is true: with a tile for `*(e, const 2^k)`, the multiplication becomes `slli`. So **A, C and D**.
:::

## Exercises

:::exercise [easy] Lay out a frame
Write `frame_layout(names)` returning `(slots, size)`: `slots` maps each name to its offset (the
first name at 0, then 4, 8, ...), and `size` is the smallest multiple of 16 that holds all the slots
plus 4 bytes for `ra` at offset `size - 4`.

```python starter
def frame_layout(names):
    # your code here
    pass
```

```python tests
assert frame_layout([]) == ({}, 16)
assert frame_layout(["a", "b", "t"]) == ({"a": 0, "b": 4, "t": 8}, 16)
assert frame_layout(["a", "b", "c", "d"]) == ({"a": 0, "b": 4, "c": 8, "d": 12}, 32), "ra needs room"
slots, size = frame_layout([f"v{i}" for i in range(11)])
assert size == 48 and slots["v10"] == 40
```

:::solution
```python
def frame_layout(names):
    slots = {n: 4 * k for k, n in enumerate(names)}
    size = (4 * len(names) + 4 + 15) // 16 * 16
    return slots, size
```
`(n + 15) // 16 * 16` rounds `n` up to a multiple of 16. With four slots (16 bytes), `ra` no longer
fits in the first 16 bytes, so the frame grows to 32. The slots and the `ra` save never overlap
because `ra` sits at the very top of the frame and the slots grow up from the bottom.
:::
:::

:::exercise [easy] Comparisons from `slt`
Write `compare_code(op, rd, ra, rb)` returning a list of RISC-V instructions that set register
`rd` to 1 if `ra op rb` holds (signed) and 0 otherwise, for `op` in `<`, `>`, `<=`, `>=`, `==`,
`!=`. Use only `slt`, `xori`, `sub`, `seqz` and `snez`. `rd` may be the same register as `ra` or
`rb`.

```python starter
def compare_code(op, rd, ra, rb):
    # your code here
    pass
```

```python tests
def sim(code, regs):
    regs = dict(regs)
    for line in code:
        op, rest = line.split(" ", 1)
        a = [x.strip() for x in rest.split(",")]
        if op == "slt": regs[a[0]] = int(regs[a[1]] < regs[a[2]])
        elif op == "sub": regs[a[0]] = regs[a[1]] - regs[a[2]]
        elif op == "xori": regs[a[0]] = regs[a[1]] ^ int(a[2])
        elif op == "seqz": regs[a[0]] = int(regs[a[1]] == 0)
        elif op == "snez": regs[a[0]] = int(regs[a[1]] != 0)
        else: raise AssertionError(f"instruction {op} is not allowed")
    return regs
import operator
OPS = {"<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge,
       "==": operator.eq, "!=": operator.ne}
for op, f in OPS.items():
    for x, y in [(1, 2), (2, 1), (3, 3), (-5, 4), (4, -5)]:
        for rd in ("t2", "t0"):
            got = sim(compare_code(op, rd, "t0", "t1"), {"t0": x, "t1": y})[rd]
            assert got == int(f(x, y)), f"{x} {op} {y} into {rd} gave {got}"
```

:::solution
```python
def compare_code(op, rd, ra, rb):
    if op == "<":  return [f"slt {rd}, {ra}, {rb}"]
    if op == ">":  return [f"slt {rd}, {rb}, {ra}"]
    if op == "<=": return [f"slt {rd}, {rb}, {ra}", f"xori {rd}, {rd}, 1"]
    if op == ">=": return [f"slt {rd}, {ra}, {rb}", f"xori {rd}, {rd}, 1"]
    if op == "==": return [f"sub {rd}, {ra}, {rb}", f"seqz {rd}, {rd}"]
    if op == "!=": return [f"sub {rd}, {ra}, {rb}", f"snez {rd}, {rd}"]
    raise ValueError(op)
```
Each sequence reads both operands in its first instruction, so writing the result into `ra`
(the `t0` test) is safe. Equality uses subtraction: `a - b` is zero exactly when `a == b`. (With
32-bit wrapping, `a - b` can overflow, but it is still zero only when `a == b`, so the test remains
correct.)
:::
:::

:::exercise [medium] A peephole optimiser
Write `peephole(lines)` that improves a list of assembly lines with three rules, applied repeatedly
until nothing changes: (1) delete `j L` when the very next line is the label `L:`; (2) delete
`lw R, X` when the line just before it is `sw R, X` with the same register and address (the value
is already in `R`); (3) delete `mv R, R`. Lines are formatted exactly as the code generator writes
them (instructions indented by four spaces, labels not indented and ending in `:`).

```python starter
def peephole(lines):
    lines = list(lines)
    # your code here
    return lines
```

```python tests
code = ["f:", "    addi sp, sp, -16", "    sw t0, 8(sp)", "    lw t0, 8(sp)",
        "    j f.L1", "f.L1:", "    mv a0, a0", "    lw t1, 8(sp)", "    ret"]
assert peephole(code) == ["f:", "    addi sp, sp, -16", "    sw t0, 8(sp)", "f.L1:",
                          "    lw t1, 8(sp)", "    ret"]
assert peephole(["    sw t0, 4(sp)", "    lw t1, 4(sp)"]) == ["    sw t0, 4(sp)", "    lw t1, 4(sp)"], \
    "a different register must be loaded"
assert peephole(["    j a.L2", "a.L1:", "a.L2:"]) == ["    j a.L2", "a.L1:", "a.L2:"]
# a deletion can expose another pattern: after removing the mv, the jump precedes its label
assert peephole(["    j g.L3", "    mv t0, t0", "g.L3:"]) == ["g.L3:"]
```

:::hint
Use `while True:` with a flag; inside, scan with an index and delete at most one line per scan (then
start again), or build a new list in one pass and compare it with the old one. Compare stripped
strings: `"    lw t0, 8(sp)".strip()` is `"lw t0, 8(sp)"`, which you can turn into the matching
store by replacing the leading `lw` with `sw`.
:::

:::solution
```python
def peephole(lines):
    lines = list(lines)
    changed = True
    while changed:
        changed = False
        for i, line in enumerate(lines):
            s = line.strip()
            prev = lines[i - 1].strip() if i > 0 else ""
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
            parts = s.replace(",", " ").split()
            if s.startswith("j ") and nxt == s[2:].strip() + ":":
                del lines[i]; changed = True; break
            if s.startswith("lw ") and prev == "sw " + s[3:]:
                del lines[i]; changed = True; break
            if len(parts) == 3 and parts[0] == "mv" and parts[1] == parts[2]:
                del lines[i]; changed = True; break
    return lines
```
Peephole rules must be **safe in every context**. Deleting the load after a store is only correct
because nothing can run between two adjacent lines; if a label sat between them, another path could
jump to the load with a different value in `R`, and the rule must not fire. That is why the rule
looks at the immediately preceding line and not further. The last test shows why the loop repeats:
one deletion makes another rule applicable.
:::
:::

:::exercise [medium] Compare and branch
`t = a < b; if t goto L1 else L2` costs three instructions in the naive generator, but RISC-V can
compare and branch in one. Write `branch(op, ra, rb, yes, no)` returning exactly two instructions:
one conditional branch to `yes` when `ra op rb` holds, followed by `j no`. Use only `beq`, `bne`,
`blt` and `bge` (the real RISC-V instructions), swapping operands where needed.

```python starter
def branch(op, ra, rb, yes, no):
    # your code here
    pass
```

```python tests
def where(code, regs):
    """Return the label the two-instruction sequence ends up at."""
    op, rest = code[0].split(" ", 1)
    a, b, target = [x.strip() for x in rest.split(",")]
    x, y = regs[a], regs[b]
    taken = {"beq": x == y, "bne": x != y, "blt": x < y, "bge": x >= y}[op]
    assert code[1].startswith("j "), "second instruction must be j"
    return target if taken else code[1][2:].strip()
import operator
OPS = {"<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge,
       "==": operator.eq, "!=": operator.ne}
for op, f in OPS.items():
    code = branch(op, "s1", "s2", "L1", "L2")
    assert len(code) == 2
    for x, y in [(1, 2), (2, 1), (5, 5), (-3, 0)]:
        want = "L1" if f(x, y) else "L2"
        assert where(code, {"s1": x, "s2": y}) == want, (op, x, y, code)
```

:::solution
```python
def branch(op, ra, rb, yes, no):
    first = {"<": f"blt {ra}, {rb}, {yes}",
             ">": f"blt {rb}, {ra}, {yes}",      # a > b  is  b < a
             "<=": f"bge {rb}, {ra}, {yes}",     # a <= b  is  b >= a
             ">=": f"bge {ra}, {rb}, {yes}",
             "==": f"beq {ra}, {rb}, {yes}",
             "!=": f"bne {ra}, {rb}, {yes}"}[op]
    return [first, f"j {no}"]
```
RISC-V has only four signed branch conditions; the assembler's `bgt` and `ble` are
pseudo-instructions that swap the operands exactly like this. A code generator applies this
**fusion** when the temporary holding the comparison is used only by the branch, which is true of
every comparison our `cond` lowering produces. With the next lesson's register allocation, the
`gcd` loop test then shrinks to a single `beqz`.
:::
:::

:::exercise [hard] Optimal tiling by dynamic programming
Write `best(t)` returning the minimum number of instructions needed to compute expression tree `t`
with these tiles (the uncovered subtrees' costs are added):

| Tile | Covers | Cost |
|---|---|---|
| register | `("reg", r)` | 0 |
| `li` | `("const", c)` | 1 |
| `addi` | `("+", x, ("const", c))` or `("+", ("const", c), x)`, $-2048 \le c < 2048$ | 1 + cost of `x` |
| `add` | `("+", x, y)` | 1 + both |
| `slli` | `("*", x, ("const", 2^k))` or `("*", ("const", 2^k), x)` | 1 + cost of `x` |
| `mul` | `("*", x, y)` | 1 + both |
| `sh2add` | `("+", x, ("*", y, ("const", 4)))` or `("+", ("*", y, ("const", 4)), x)` | 1 + both of `x`, `y` |
| `lw` with offset | `("load", ("+", x, ("const", c)))`, $c$ fits in 12 bits | 1 + cost of `x` |
| `lw` | `("load", x)` | 1 + cost of `x` |

(`sh2add rd, y, x` computes `x + 4*y`; it is part of RISC-V's Zba extension, built for array
indexing.) For each tree, try every tile that matches at the root and take the cheapest.

```python starter
def fits(c): return -2048 <= c < 2048
def pow2(c): return c > 0 and c & (c - 1) == 0

def best(t):
    # your code here
    pass
```

```python tests
R = lambda r: ("reg", r)
C = lambda c: ("const", c)
assert best(R("s1")) == 0 and best(C(5)) == 1
assert best(("+", R("s1"), C(5))) == 1
assert best(("+", R("s1"), C(5000))) == 2, "li + add"
assert best(("*", C(8), R("s1"))) == 1
assert best(("+", R("s1"), ("*", R("s2"), C(4)))) == 1, "sh2add beats slli + add"
assert best(("load", ("+", ("+", R("s1"), ("*", R("s2"), C(4))), C(8)))) == 2
# a[i+1] + 100 from the lesson: maximal munch used 5 instructions; sh2add saves one
addr = ("+", R("s1"), ("*", ("+", R("s2"), C(1)), C(4)))
assert best(("+", ("load", addr), C(100))) == 4
assert best(("*", ("+", R("a"), R("b")), ("+", R("a"), C(-1)))) == 3
```

:::hint
Write it recursively and collect candidate costs in a list: for `+`, always `1 + best(l) +
best(r)`, plus `1 + best(other)` if one side is a fitting constant, plus the `sh2add` candidate if
one side is `("*", y, ("const", 4))`. Return `min(candidates)`. Memoising on the tree (tuples are
hashable) makes it linear in the tree's size, which matters for big expressions.
:::

:::solution
```python
from functools import lru_cache

def fits(c): return -2048 <= c < 2048
def pow2(c): return c > 0 and c & (c - 1) == 0

@lru_cache(maxsize=None)
def best(t):
    op = t[0]
    if op == "reg":
        return 0
    if op == "const":
        return 1
    if op == "load":
        a = t[1]
        cands = [1 + best(a)]
        if a[0] == "+" and a[2][0] == "const" and fits(a[2][1]):
            cands.append(1 + best(a[1]))
        return min(cands)
    l, r = t[1], t[2]
    cands = [1 + best(l) + best(r)]                     # add or mul with both in registers
    for x, y in ((l, r), (r, l)):
        if op == "+" and y[0] == "const" and fits(y[1]):
            cands.append(1 + best(x))                   # addi
        if op == "*" and y[0] == "const" and pow2(y[1]):
            cands.append(1 + best(x))                   # slli
        if op == "+" and y[0] == "*" and y[2] == ("const", 4):
            cands.append(1 + best(x) + best(y[1]))      # sh2add
    return min(cands)
```
This is the bottom-up dynamic programming at the heart of BURG-style selectors: the best cover of
a tree is the cheapest of "one tile at the root plus the best covers of what it leaves uncovered".
Because each subtree's best cost is computed once, the running time is linear in the tree size
times the number of tiles. Maximal munch would also find 4 here if its biggest tile at the `+` root
were `sh2add`, but greedy choice has no guarantee in general; the DP does.
:::
:::

:::exercise [hard] Multiplying by a constant without `mul`
Multiplication can take several cycles, while shifts and adds take one. Write
`mul_by_const(rd, rs, c)` returning instructions that set `rd = rs * c` for a constant `c >= 0`,
using only `slli`, `add`, `sub`, `mv` and `li`, and the scratch register `t6`. `rd`, `rs` and `t6`
are distinct, and `rs` must not be changed. Use at most `2 * popcount(c)` instructions (where
`popcount(c)` is the number of 1 bits in `c`), or 1 instruction when `c` is 0.

```python starter
def mul_by_const(rd, rs, c):
    code = []
    # your code here
    return code
```

```python tests
def sim(code, regs):
    regs = dict(regs)
    w = lambda v: (v + 2**31) % 2**32 - 2**31
    for line in code:
        op, rest = line.split(" ", 1)
        a = [x.strip() for x in rest.split(",")]
        if op == "slli": regs[a[0]] = w(regs[a[1]] << int(a[2]))
        elif op == "add": regs[a[0]] = w(regs[a[1]] + regs[a[2]])
        elif op == "sub": regs[a[0]] = w(regs[a[1]] - regs[a[2]])
        elif op == "mv": regs[a[0]] = regs[a[1]]
        elif op == "li": regs[a[0]] = int(a[1])
        else: raise AssertionError(f"{op} is not allowed")
    return regs
for c in list(range(0, 70)) + [100, 255, 1024, 4097]:
    code = mul_by_const("s2", "s1", c)
    assert len(code) <= max(1, 2 * bin(c).count("1")), (c, code)
    for x in (0, 1, 7, -13, 123456):
        r = sim(code, {"s1": x, "s2": 999, "t6": 999})
        assert r["s2"] == (x * c + 2**31) % 2**32 - 2**31, (c, x, code)
        assert r["s1"] == x, "rs must not change"
```

:::hint
Go through the 1 bits of `c` from the lowest. The first one at bit `k` gives `slli rd, rs, k` (or
`mv rd, rs` when `k` is 0); each later one gives `slli t6, rs, k` followed by `add rd, rd, t6`.
That is $2p - 1$ instructions for $p$ one bits.
:::

:::solution
```python
def mul_by_const(rd, rs, c):
    code = []
    if c == 0:
        return [f"li {rd}, 0"]
    first = True
    for k in range(c.bit_length()):
        if c >> k & 1:
            if first:
                code.append(f"slli {rd}, {rs}, {k}" if k else f"mv {rd}, {rs}")
                first = False
            else:
                code.append(f"slli t6, {rs}, {k}")
                code.append(f"add {rd}, {rd}, t6")
    return code
```
Multiplication distributes over the binary expansion: $x \cdot c = \sum_{k : c_k = 1} x \cdot 2^k$,
and each term is a shift. Wrapping arithmetic modulo $2^{32}$ keeps this exact even when the product
overflows. Compilers go further: $15x = 16x - x$ needs one shift and one subtraction instead of
seven instructions, so they search for the cheapest combination of shifts, adds and subtractions
(and on x86, the `lea` instruction computes $x + 4x$ in one go). Whether this beats `mul` depends on
the processor's multiply latency, which is why such choices live in the target-specific back end.
:::
:::

:::summary
- The back end must respect the target's **calling convention**: arguments in `a0`-`a7`, result in
  `a0`, `ra` saved by any function that calls, `sp` 16-byte aligned, `s` registers preserved.
- The simplest correct code generator gives every variable a **stack slot** and translates each TAC
  instruction by a fixed pattern into scratch registers; each function gets a **prologue** and an
  **epilogue**.
- RISC-V builds all six comparisons from `slt`, `xori`, `sub`, `seqz` and `snez`, or uses
  compare-and-branch instructions when a comparison feeds a branch.
- Connected to the front end, the generator compiles MiniC programs that run on the simulator;
  **differential testing** against the IR interpreter localises bugs to the front or back end.
- **Instruction selection** covers IR trees with **tiles**; **maximal munch** takes the largest tile
  first, and **dynamic programming** finds the optimal cover. Selection uses **virtual registers**.
- The naive code does three memory operations per operation; **register allocation** (lesson 7) and
  **optimisation** (lesson 8) close most of the gap to hand-written code.
:::
