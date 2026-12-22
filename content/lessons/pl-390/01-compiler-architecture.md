---
title: "Compiler architecture"
minutes: 80
objectives:
  - "Name the phases of a compiler, say what each one consumes and produces, and say which errors each one reports"
  - "Explain front end, middle end and back end, and why a shared intermediate representation turns m×n compilers into m+n pieces"
  - "Run a complete, tiny compiler from source text to RISC-V and follow a program through every phase"
  - "Reason about compilers as programs with T-diagrams, including cross-compilation and bootstrapping"
---

Take the five-line C function `sum` from sys-240, which adds up an array. An optimising compiler
turns it into nine RISC-V instructions: it has picked registers for `s` and `i`, replaced `a[i]`
by a pointer that walks through memory, and moved the test `i < n` to the bottom of the loop. No
single clever trick does all that. A compiler is a **pipeline** of small, separate translations,
each simple enough to get right, and each handing a cleaner representation of your program to
the next. In this module you will build every stage of that pipeline yourself, for a small C-like
language called **MiniC**, and run the machine code it produces on the RISC-V simulator from
sys-240. This first lesson is the map: what the stages are, what flows between them, and why
compilers are built this way.

## What a compiler is (and is not)

A **compiler** is a program that translates a program in one language, the **source language**,
into an equivalent program in another, the **target language**. "Equivalent" is the whole job:
for every input, the target program must behave as the source program would. Everything else,
speed of the output, quality of error messages, speed of compilation, is secondary to that
promise, which is called **semantic preservation**.

You met the alternative in pl-290: an **interpreter** runs the source program directly, walking
its tree. The difference is *when* the work happens:

| | Compiler | Interpreter |
|---|---|---|
| Analyses the program | once, before it runs | every time a line runs (or once, then walks a tree) |
| Output | a target program, to run later | the program's results |
| Typical speed of the program | fast: no analysis left at run time | slower: decoding work at every step |
| Typical errors found before running | many (syntax, types, undefined names) | few, unless it also has a checker |

The line is blurry in practice. CPython compiles your source to **bytecode** and then interprets
the bytecode. The Java virtual machine and JavaScript engines use **just-in-time (JIT)
compilers**, which compile the parts of a program that run often while it runs. Compilers that
finish before the program starts, like GCC, Clang and the MiniC compiler you will write, are
called **ahead-of-time (AOT)** compilers.

Three machines can be involved: the one the compiler runs on (the **host**), the one the output
runs on (the **target**), and the language the compiler itself is written in (its
**implementation language**). When host and target differ, as when your laptop builds code for a
phone or a microcontroller, the compiler is a **cross-compiler**. Your MiniC compiler is one: it
runs in Python, and its target is RISC-V.

## The phases of a compiler

Here is the classic pipeline, with what flows between the stages for one line of MiniC,
`y = x * (x + 1);`:

```text
  source text      "y = x * (x + 1);"
      │ lexical analysis (lexer)
      ▼
  tokens           NAME(y) = NAME(x) * ( NAME(x) + NUM(1) ) ;
      │ syntax analysis (parser)
      ▼
  syntax tree      assign(y, x * (x + 1))
      │ semantic analysis (name resolution, type checking)
      ▼
  checked tree     assign(y:int, (x:int * (x:int + 1:int)):int)
      │ IR generation (lowering)
      ▼
  three-address    t1 = x + 1
  code (IR)        t2 = x * t1
      │            y  = t2
      │ optimisation (IR to better IR)
      ▼
  better IR        t1 = x + 1 ; y = x * t1
      │ instruction selection, register allocation, scheduling
      ▼
  RISC-V           addi t1, s1, 1
  assembly         mul  s2, s1, t1
```

| Phase | Input | Output | Lesson |
|---|---|---|---|
| **Lexical analysis** | characters | **tokens**: the words of the language | 2 |
| **Syntax analysis (parsing)** | tokens | **abstract syntax tree (AST)** | 3 |
| **Semantic analysis** | AST | checked AST + **symbol tables** | 4 |
| **IR generation** | checked AST | **intermediate representation**, here three-address code | 5 |
| **Optimisation** | IR | equivalent, cheaper IR | 8 |
| **Code generation** | IR | target instructions using unlimited "virtual" registers | 6 |
| **Register allocation** | target code | target code using the machine's real registers | 7 |
| Assembly and linking | assembly text | an executable file | (sys-240) |

(Optimisation is lesson 8 because it builds on the dataflow analysis you meet in lesson 7, but in
the pipeline it sits in the middle.)

The phases group into three parts. The **front end** (lexing, parsing, semantic analysis) depends
only on the source language: it understands the program and rejects bad ones. The **back end**
(code generation, register allocation) depends only on the target machine. The **middle end**
(optimisation on the IR) depends on neither. The **intermediate representation** (**IR**) is the
contract between them.

That contract is why the design matters so much. Suppose you want to support $m$ languages on $n$
machines. Writing a separate compiler for each pair means $m \times n$ compilers. With a shared IR
you write $m$ front ends and $n$ back ends, $m + n$ pieces in all, and every optimisation in the
middle helps every pair. This is exactly how LLVM works: Clang (C and C++), the Rust compiler and
the Swift compiler all produce LLVM IR, and LLVM has back ends for x86-64, ARM, RISC-V and many
more. GCC does the same with its own IRs, called GIMPLE and RTL.

## A whole compiler in one page

The fastest way to understand a pipeline is to run one. The program below is a complete compiler
for a tiny language of `let` definitions followed by an expression. Each phase is a separate
function, and the main program prints what each phase hands to the next. Read it once from top to
bottom, then run it.

```python run
import re

# 1. Lexical analysis: characters -> tokens
def lex(src):
    tokens = []
    for m in re.finditer(r"\s*(?:(\d+)|([A-Za-z_]\w*)|(\S))", src):
        num, name, sym = m.groups()
        if num: tokens.append(("num", int(num)))
        elif name: tokens.append(("let",) if name == "let" else ("name", name))
        elif sym: tokens.append(("sym", sym))
    return tokens + [("end",)]

# 2. Parsing: tokens -> abstract syntax tree
PREC = {"+": 1, "-": 1, "*": 2}
def parse(tokens):
    pos = 0
    def peek(): return tokens[pos]
    def take(kind, text=None):
        nonlocal pos
        tok = tokens[pos]
        if tok[0] != kind or (text and tok[1] != text):
            raise SyntaxError(f"expected {text or kind}, found {tok}")
        pos += 1
        return tok
    def expr(min_prec=1):                       # precedence climbing, as in pl-290
        left = atom()
        while peek()[0] == "sym" and PREC.get(peek()[1], 0) >= min_prec:
            op = take("sym")[1]
            left = (op, left, expr(PREC[op] + 1))
        return left
    def atom():
        tok = peek()
        if tok[0] == "num": take("num"); return tok[1]
        if tok[0] == "name": take("name"); return tok[1]
        take("sym", "("); e = expr(); take("sym", ")"); return e
    program = []
    while peek()[0] == "let":                   # let NAME = expr ;
        take("let"); name = take("name")[1]; take("sym", "="); e = expr(); take("sym", ";")
        program.append((name, e))
    program.append(("result", expr()))
    take("end")
    return program

# 3. Semantic analysis: every name must be defined before it is used
def check(program):
    defined = set()
    def uses(e):
        if isinstance(e, str):
            if e not in defined: raise NameError(f"'{e}' is used before it is defined")
        elif isinstance(e, tuple):
            uses(e[1]); uses(e[2])
    for name, e in program:
        uses(e); defined.add(name)

# 4. IR generation: tree -> three-address code (one operation per instruction)
def to_tac(program):
    code, n = [], 0
    def gen(e):
        nonlocal n
        if not isinstance(e, tuple): return e   # a number or a name is already an operand
        a, b = gen(e[1]), gen(e[2])
        n += 1; t = f"t{n}"
        code.append((t, e[0], a, b))
        return t
    for name, e in program:
        code.append((name, "=", gen(e), None))
    return code

# 5. Optimisation: an operation whose operands are both known is done now, not at run time
def fold_constants(code):
    known, out = {}, []
    for d, op, a, b in code:
        a, b = known.get(a, a), known.get(b, b)
        if op == "=" and isinstance(a, int):
            known[d] = a
        elif isinstance(a, int) and isinstance(b, int):
            known[d] = {"+": a + b, "-": a - b, "*": a * b}[op]
            op, a, b = "=", known[d], None
        out.append((d, op, a, b))
    return out

# 6. Code generation: every variable gets a 4-byte stack slot; t0 and t1 do the arithmetic
def to_riscv(code):
    slot = {}
    for d, *_ in code:
        slot.setdefault(d, 4 * len(slot))
    def load(reg, x):
        return f"li {reg}, {x}" if isinstance(x, int) else f"lw {reg}, {slot[x]}(sp)"
    asm = []
    for d, op, a, b in code:
        asm.append(load("t0", a))
        if op != "=":
            asm.append(load("t1", b))
            asm.append(f"{ {'+': 'add', '-': 'sub', '*': 'mul'}[op]} t0, t0, t1")
        asm.append(f"sw t0, {slot[d]}(sp)")
    asm.append(f"lw a0, {slot['result']}(sp)")
    return asm

# A tiny machine that runs just these instructions (the full simulator is in sys-240)
def simulate(asm):
    reg, mem = {"sp": 1000}, {}
    for line in asm:
        op, args = line.split(" ", 1)
        a = [x.strip() for x in args.split(",")]
        if op == "li": reg[a[0]] = int(a[1])
        elif op == "lw":
            off, base = a[1].rstrip(")").split("("); reg[a[0]] = mem[int(off) + reg[base]]
        elif op == "sw":
            off, base = a[1].rstrip(")").split("("); mem[int(off) + reg[base]] = reg[a[0]]
        else:
            x, y = reg[a[1]], reg[a[2]]
            reg[a[0]] = {"add": x + y, "sub": x - y, "mul": x * y}[op]
    return reg["a0"]

source = "let x = 3; let y = x * (x + 1); y - 2 * 2"
tokens = lex(source);        print("tokens:", tokens[:8], "...")
tree = parse(tokens);        print("AST:   ", tree)
check(tree);                 print("check:  ok")
tac = to_tac(tree);          print("TAC:   ", tac)
print("RISC-V without optimisation:", len(to_riscv(tac)), "instructions, result",
      simulate(to_riscv(tac)))
tac = fold_constants(tac);   print("folded:", tac)
asm = to_riscv(tac);         print("RISC-V:", " | ".join(asm))
print("result on the simulator:", simulate(asm))
```

Notice four things.

1. **Every phase works on the previous phase's output and never looks further back.** The code
   generator has no idea that the source contained brackets; the parser has no idea what a
   register is. That separation is what lets you test, replace and reason about each phase alone.
2. **Each representation is closer to the machine than the one before.** Tokens have no
   structure; the tree has nesting; three-address code has a fixed order and a name for every
   intermediate result; assembly has registers and memory addresses.
3. **Optimisation is a translation from IR to IR.** `fold_constants` takes three-address code and
   returns three-address code that computes the same result with less work at run time. The
   result is checked by running both versions: they must agree.
4. **The output is still poor.** Every value goes to memory and comes back. Only the final `sw`
   and `lw` matter; the rest is dead. Removing dead code (lesson 8) and keeping values in
   registers (lesson 7) would shrink this to a single `li a0, 8`.

Change the source to `let x = 3; y + 1` and run again: the semantic check rejects it before any
code is generated. Try `let x = 3 x + 1` (a missing `;`): the parser rejects it.

:::example Following a program through the pipeline
**Problem.** For the source `let a = 2; a * (a - 5)`, write down by hand what each phase of the
tiny compiler produces, then check with the code above.

**Plan.** Apply each phase's rule to the previous phase's output, exactly as the functions do.

**Solution.**

1. **Lexer.** Skip spaces and group characters: `let`, `name a`, `=`, `num 2`, `;`, `name a`,
   `*`, `(`, `name a`, `-`, `num 5`, `)`, `end`. Thirteen tokens.
2. **Parser.** One `let`, then the result expression. `*` binds tighter than `-`, but the
   brackets force the subtraction first, so the tree is `[("a", 2), ("result", ("*", "a",
   ("-", "a", 5)))]`.
3. **Semantic analysis.** `a` is defined before it is used in the result: accepted.
4. **IR generation.** Post-order: the inner `a - 5` first, then the multiplication:
   `a = 2`, `t1 = a - 5`, `t2 = a * t1`, `result = t2`.
5. **Folding.** `a` is known to be 2, so `t1 = 2 - 5 = -3`, then `t2 = 2 * -3 = -6`, then
   `result = -6`.
6. **Code generation.** Four copies, each `li t0, value` and `sw t0, slot`, then `lw a0`: nine
   instructions.

**Check.** Replace `source` in the program above and run it: it prints the same tokens, tree and
code, and the simulator answers `-6`, which is $2 \times (2 - 5)$.
:::

## Passes, invariants and errors

A **pass** is one traversal of the whole program that transforms it or computes facts about it.
Early compilers had to work in one pass, reading the source once and emitting code as they went,
because the whole program did not fit in memory; that is why C still requires you to declare a
function before you call it. Modern compilers run dozens of passes over an in-memory IR, and a
**pass manager** decides their order. LLVM and GCC at `-O2` run dozens, several of them more than once.

Each IR has rules that every pass may assume on input and must keep on output, called
**invariants**: "every name is defined before use", "every basic block ends in a jump",
"every variable is assigned exactly once" (SSA form, lesson 5). Production compilers have
**verifier** passes that check the invariants between other passes, because a broken invariant is
how a bug in one pass becomes a mysterious crash three passes later.

Errors also belong to phases. Knowing which phase reports an error tells you what kind of
mistake it is:

| Error | Phase | MiniC example |
|---|---|---|
| Lexical | lexer | `int x = 3 @ 4;` (no token starts with `@`) |
| Syntax | parser | `int x = (3 + 4;` (the grammar needs `)`) |
| Semantic | checker | `int x = true;` (types), `y = 1;` with no `y` declared (names) |
| Link-time | linker | calling a function that is declared but defined nowhere |
| Run-time | the running program | dividing by zero, running out of stack |

The further left an error is caught, the cheaper it is to fix, which is the main argument for
static checking (pl-290, lesson 5). A compiler cannot catch everything at compile time, though:
whether `a / b` divides by zero depends on input, and Rice's theorem (theory-280) says no compiler
can decide such questions for all programs.

:::example Counting the cost of a compiler family
**Problem.** A team supports 4 source languages (C, C++, Rust, Fortran) on 5 targets (x86-64,
ARM64, RISC-V, POWER, WebAssembly). Each direct compiler costs 1 unit of work; each front end or
back end costs 1 unit, and the shared optimiser costs 3 units once. How much work does each
design take, and how many optimisers must be written and maintained?

**Plan.** Count pieces for both designs.

**Solution.**

1. Direct translation needs one compiler per (language, target) pair: $4 \times 5 = 20$ units,
   and each of the 20 compilers needs its own optimiser, so 20 optimisers.
2. With a shared IR: 4 front ends + 5 back ends + 3 for the optimiser = 12 units, and one
   optimiser.
3. Adding a sixth target costs 4 more units (one per language) in the first design, but 1 unit in
   the second.

**Check.** The general formulas are $mn$ against $m + n + c$; with $m = 4$, $n = 5$, $c = 3$ that
is 20 against 12, and the gap widens as either number grows. The catch, which real IRs must
manage, is that the IR has to express everything every language needs (exceptions, generics,
vector instructions) while staying simple enough to optimise.
:::

## Compilers that compile compilers: T-diagrams and bootstrapping

A compiler is itself a program, written in some language and running on some machine. A
**T-diagram** draws a compiler from language S to language T, written in language W, as a T: the
source on the left arm, the target on the right arm, the implementation language at the foot.

```text
   ┌─────────────────┐
   │ MiniC ──► RISC-V│      a MiniC compiler that produces RISC-V
   └──────┐  ┌──────┘
          │Py│              written in Python
          └──┘
```

To *use* this compiler you need something that runs Python. To run its output you need something
that runs RISC-V. Diagrams snap together: feeding a compiler's source code (written in W) through
another compiler from W to X gives you the same compiler, now written in X.

That is how **bootstrapping** works, the trick by which a language's compiler is written in the
language itself. Suppose you want a C compiler written in C on a new machine M that has no
compiler at all.

1. Write a small compiler for a subset of C in M's assembly language (or cross-compile one from a
   machine that has a C compiler).
2. Write the real compiler in that subset of C, and compile it with the small one. You now have
   the real compiler, running on M.
3. Compile the real compiler's source *with itself*. If the result behaves identically to the
   compiler from step 2 (GCC's build does exactly this check, comparing a "stage 2" and a "stage 3"
   compiler byte for byte), the bootstrap is complete.

Bootstrapping has a famous dark side, described in Ken Thompson's lecture "Reflections on
Trusting Trust": a compiler can be made to insert a back door into the programs it compiles,
including into future versions of itself, so that the back door survives even after it is removed
from the source code. Checking the source of your compiler is not enough; you must trust the
binary that compiled it. Techniques such as "diverse double-compiling" (compiling with two
independent compilers and comparing) are the modern answer.

## MiniC: the language of this module

You will build a compiler for **MiniC**, a small subset of C with two types, `int` (32-bit,
wrapping like RISC-V arithmetic) and `bool`:

```c
int gcd(int a, int b) {
    while (b != 0) {        // // starts a comment
        int t = a % b;
        a = b;
        b = t;
    }
    return a;
}

int main() {
    int n = 0;
    int k = 1;
    while (k <= 10 && !(n > 20)) {
        if (k % 2 == 0 || k == 7) n = n + k;
        k = k + 1;
    }
    return gcd(84, 36) * 100 + n;
}
```

It has functions with parameters, local variables with block scope, `if`/`else`, `while`,
`return`, the arithmetic operators `+ - * / %`, comparisons, and the short-circuit operators
`&& || !`. Every function returns a value, and the program's result is what `main` returns, which
the simulator leaves in register `a0`. The module builds the compiler phase by phase:

| Lesson | You build | You can then |
|---|---|---|
| 2 Lexical analysis | a lexer generator: regular expressions to DFAs | turn MiniC text into tokens |
| 3 Parsing | LL(1) and SLR(1) table builders, the MiniC parser | turn tokens into trees, with good errors |
| 4 Semantic analysis | scopes, symbol tables, the type checker | reject bad programs with all their errors |
| 5 Intermediate representations | lowering to three-address code, CFGs, SSA | run the IR in an interpreter |
| 6 Code generation | a RISC-V back end | run MiniC programs on the simulator |
| 7 Register allocation | liveness, interference graphs, graph colouring | keep values in registers |
| 8 Optimisation | dataflow framework, constant propagation, CSE, LICM | make the code faster, and prove it still works |

The project at the end assembles these into one compiler and extends MiniC with arrays.

:::warning Common mistakes
1. **Thinking "compiled" and "interpreted" are properties of a language.** They are properties of
   an *implementation*. Python has compilers (Cython, the PyPy JIT); C has interpreters.
2. **Letting phases leak.** A parser that also checks types, or a code generator that re-reads
   the source text, is hard to test and hard to change. Keep each phase's input and output
   explicit, as the tiny compiler does.
3. **Optimising before the compiler is correct.** An optimiser that makes wrong code faster is
   worse than none. Build the simplest correct pipeline first (stack slots for every variable,
   no optimisation), test it thoroughly, then improve one phase at a time, re-running the tests
   after every change.
4. **Confusing the three languages of a T-diagram.** "Written in Python" and "produces RISC-V"
   are different arms: the MiniC compiler runs wherever Python runs, but its output needs a
   RISC-V machine (or our simulator).
5. **Assuming optimisation is optional decoration.** Without register allocation, the output of
   the tiny compiler does three memory operations per arithmetic operation. Real programs would
   be several times slower; every production compiler optimises by default in release builds.
:::

:::quiz Quick check
- q: "Which phase reports `int x = 3 @ 4;` in MiniC, where `@` is not a symbol of the language?"
  options: ["The lexer", "The parser", "The type checker", "The code generator"]
  answer: A
  solution: |
    1. The lexer groups characters into tokens. No token of MiniC starts with `@`, so the lexer cannot make a token and reports a lexical error.
    2. The parser never sees the program, because it receives tokens, and there is no token for `@`.
    3. The type checker and code generator come later still. So the answer is **A**.
- q: "A company supports 3 source languages on 6 targets using a shared IR. How many front ends and back ends must it maintain?"
  options: ["18", "9", "3", "6"]
  answer: B
  solution: |
    1. With a shared IR, each language needs one front end (3) and each target one back end (6).
    2. Total 3 + 6 = **9**. 18 is the number of direct compilers without a shared IR ($3 \times 6$); 3 and 6 count only one side.
- q: "Which statements about the phases of a compiler are true? Select all that apply."
  type: multi
  options: ["The middle end depends only on the IR, not on the source language or the target", "Register allocation is part of the front end", "An optimisation pass takes IR as input and produces IR as output", "Semantic analysis can detect every division by zero"]
  answer: [A, C]
  solution: |
    1. A is true: the middle end works on the IR, which is why every optimisation serves every language and target.
    2. B is false: register allocation depends on the machine's registers, so it is in the back end.
    3. C is true: an optimisation is an IR-to-IR translation that preserves meaning.
    4. D is false: whether a divisor is zero can depend on input, and Rice's theorem rules out deciding such properties for all programs. So the answer is **A and C**.
- q: "You have a MiniC-to-RISC-V compiler written in Python. What do you need to run a MiniC program with it?"
  options: ["Only a RISC-V machine", "Only a Python interpreter", "Something that runs Python, to run the compiler, and something that runs RISC-V, to run its output", "A MiniC interpreter"]
  answer: C
  solution: |
    1. The compiler is a Python program, so running it needs Python (the foot of its T-diagram).
    2. It produces RISC-V code, which needs a RISC-V machine or simulator (the right arm).
    3. So you need both: **C**. A and B each name only one of the two; D is unnecessary, since the compiler replaces the interpreter.
:::

## Exercises

The exercises use a tiny expression language: an expression is an `int`, a variable name (a
`str`), or a tuple `(op, left, right)` with `op` one of `"+"`, `"-"`, `"*"`.

:::exercise [easy] Code for a stack machine
Many virtual machines (the JVM, CPython's bytecode, WebAssembly) are **stack machines**:
instructions take their operands from a stack and push their result. Write `to_stack(e)` that
returns a list of instructions: `"push N"` for a number, `"load NAME"` for a variable, and
`"add"`, `"sub"` or `"mul"` for an operator, which pops two values (right on top) and pushes the
result. Operands must come before their operator (post-order).

```python starter
def to_stack(e):
    # your code here
    pass

print(to_stack(("*", "x", ("+", "x", 1))))
```

```python tests
assert to_stack(7) == ["push 7"]
assert to_stack("x") == ["load x"]
assert to_stack(("-", 5, "y")) == ["push 5", "load y", "sub"]
assert to_stack(("*", "x", ("+", "x", 1))) == ["load x", "load x", "push 1", "add", "mul"], to_stack(("*", "x", ("+", "x", 1)))
assert to_stack(("-", ("-", 10, 3), 2)) == ["push 10", "push 3", "sub", "push 2", "sub"]
```

:::hint
Recursion: generate the left operand's code, then the right operand's, then the operator.
:::

:::solution
```python
NAMES = {"+": "add", "-": "sub", "*": "mul"}

def to_stack(e):
    if isinstance(e, int):
        return [f"push {e}"]
    if isinstance(e, str):
        return [f"load {e}"]
    op, left, right = e
    return to_stack(left) + to_stack(right) + [NAMES[op]]

print(to_stack(("*", "x", ("+", "x", 1))))
```
A stack machine needs no temporary names at all: the position on the stack *is* the name. That is
why stack bytecode is so easy to generate, and why it makes a popular IR for portable virtual
machines. The order matters for `-`: the left operand is pushed first, so the right one is on top.
:::
:::

:::exercise [easy] Folding constants in a tree
Write `fold(e)` that returns an equivalent expression in which every operation whose two operands
are (after folding) numbers has been replaced by its value. Other parts are kept. Do not use
algebra such as `x * 0 = 0`; fold only operations on two numbers.

```python starter
def fold(e):
    # your code here
    pass

print(fold(("+", "x", ("*", 2, 3))))
```

```python tests
assert fold(5) == 5 and fold("x") == "x"
assert fold(("+", 2, 3)) == 5
assert fold(("+", "x", ("*", 2, 3))) == ("+", "x", 6)
assert fold(("-", ("*", 2, 3), ("+", 1, 1))) == 4
assert fold(("*", ("-", "y", ("+", 1, 2)), ("+", 4, 4))) == ("*", ("-", "y", 3), 8)
```

:::solution
```python
def fold(e):
    if not isinstance(e, tuple):
        return e
    op, left, right = e
    left, right = fold(left), fold(right)          # fold the children first
    if isinstance(left, int) and isinstance(right, int):
        return {"+": left + right, "-": left - right, "*": left * right}[op]
    return (op, left, right)

print(fold(("+", "x", ("*", 2, 3))))
```
Folding is bottom-up: the children must be folded before you can tell whether both are numbers.
This is the tree version of the `fold_constants` pass in the lesson, which did the same thing on
three-address code. Algebraic simplifications such as `x * 0 = 0` are a separate, riskier step:
in C, `f() * 0` must still call `f`.
:::
:::

:::exercise [medium] Run the stack code, and test it against the tree
Write `run_stack(code, env)` that executes the instructions from the first exercise, looking up
variables in the dictionary `env`, and returns the single value left on the stack. Then write
`evaluate(e, env)`, which computes an expression directly from the tree. The tests use your
`to_stack` from below to compare the two on hundreds of random expressions: this is
**differential testing**, the main way compilers are tested in practice.

```python starter
def to_stack(e):
    if isinstance(e, int): return [f"push {e}"]
    if isinstance(e, str): return [f"load {e}"]
    return to_stack(e[1]) + to_stack(e[2]) + [{"+": "add", "-": "sub", "*": "mul"}[e[0]]]

def run_stack(code, env):
    stack = []
    # your code here
    return stack.pop()

def evaluate(e, env):
    # your code here
    pass
```

```python tests
import random
env = {"x": 3, "y": -4}
assert run_stack(["push 2", "push 5", "sub"], env) == -3, "the right operand is on top"
assert run_stack(["load x", "load y", "mul"], env) == -12
assert evaluate(("-", 10, ("*", "x", 2)), env) == 4
random.seed(1)
def rand_expr(depth):
    if depth == 0 or random.random() < 0.3:
        return random.choice([random.randint(-9, 9), "x", "y"])
    return (random.choice("+-*"), rand_expr(depth - 1), rand_expr(depth - 1))
for _ in range(300):
    e = rand_expr(5)
    assert run_stack(to_stack(e), env) == evaluate(e, env), e
```

:::hint
For an operator, pop the **right** operand first (it is on top), then the left one, and push
`left op right`.
:::

:::solution
```python
def to_stack(e):
    if isinstance(e, int): return [f"push {e}"]
    if isinstance(e, str): return [f"load {e}"]
    return to_stack(e[1]) + to_stack(e[2]) + [{"+": "add", "-": "sub", "*": "mul"}[e[0]]]

def run_stack(code, env):
    stack = []
    for ins in code:
        op, *arg = ins.split()
        if op == "push":
            stack.append(int(arg[0]))
        elif op == "load":
            stack.append(env[arg[0]])
        else:
            right, left = stack.pop(), stack.pop()
            stack.append({"add": left + right, "sub": left - right, "mul": left * right}[op])
    return stack.pop()

def evaluate(e, env):
    if isinstance(e, int): return e
    if isinstance(e, str): return env[e]
    op, a, b = e
    a, b = evaluate(a, env), evaluate(b, env)
    return {"+": a + b, "-": a - b, "*": a * b}[op]
```
The tree evaluator is the **reference semantics**: simple enough to trust. The compiler plus the
stack machine is the system under test. Random programs exercise combinations nobody would think to
write by hand; tools such as Csmith (for C compilers) have found hundreds of bugs in GCC and LLVM
this way.
:::
:::

:::exercise [medium] How many registers does an expression need?
Suppose every operand must be in a register before an operator can use it. Then `a + b` needs 2
registers, and `(a + b) * (c + d)` needs 3: one holds `a + b` while two more compute `c + d`.
Evaluating `a + (b + (c + d))` naively left to right needs 4 (`a`, `b`, `c` and `d` all loaded
before the first addition), but evaluating the deeper side first needs only 2. The **Ershov number** of a tree is the fewest registers needed
without storing anything to memory: a leaf needs 1; an operator whose children need $l$ and $r$
needs $\max(l, r)$ if $l \ne r$, and $l + 1$ if $l = r$. Write `need(e)`.

```python starter
def need(e):
    # your code here
    pass
```

```python tests
assert need("a") == 1 and need(3) == 1
assert need(("+", "a", "b")) == 2
assert need(("*", ("+", "a", "b"), ("+", "c", "d"))) == 3
assert need(("+", "a", ("+", "b", ("+", "c", "d")))) == 2
assert need(("+", ("+", ("+", "a", "b"), ("+", "c", "d")), ("+", ("+", "e", "f"), ("+", "g", "h")))) == 4
```

:::hint
Why $l + 1$ when they are equal? Whichever side you evaluate first, its result occupies one
register while the other side, which needs all $l$ registers, is computed.
:::

:::solution
```python
def need(e):
    if not isinstance(e, tuple):
        return 1
    l, r = need(e[1]), need(e[2])
    return max(l, r) if l != r else l + 1
```
If the children need different numbers, evaluate the needier one first using its $\max(l, r)$
registers; its result then sits in one register while the other child uses at most
$\min(l,r) \le \max(l,r) - 1$ of the rest. If they need the same, one extra register is
unavoidable. (The formula counts a leaf as needing a register of its own; RISC-V's `addi` can
use a small constant without loading it, which real code generators exploit.) Sethi and Ullman
proved that evaluating the needier subtree first is optimal for trees, which makes this one of the
few code-generation problems with a simple exact answer.
:::
:::

:::exercise [hard] What can you run? T-diagrams as a closure
You have a machine that runs one language natively, and a collection of compilers, each a tuple
`(source, target, written_in)`. Write `runnable(native, compilers)` that returns the set of
languages whose programs you can run. A language $L$ is runnable if $L$ is native, or some
compiler `(L, T, W)` exists where you can run $W$ (to run the compiler) and $T$ (to run its
output). Also model bootstrapping: if you have compiler `(S, T, W)` and a compiler `(W, X, Y)`
that you can run (so $Y$ is runnable), you can compile the first compiler and gain
`(S, T, X)`. Keep adding compilers and runnable languages until nothing changes.

```python starter
def runnable(native, compilers):
    have = set(compilers)
    can = {native}
    # your code here: repeat until nothing changes
    return can

print(sorted(runnable("riscv", [("minic", "riscv", "python"), ("python", "riscv", "c"),
                                ("c", "riscv", "riscv")])))
```

```python tests
assert runnable("x86", []) == {"x86"}
assert runnable("x86", [("c", "x86", "x86")]) == {"x86", "c"}
# a compiler written in a language you cannot run is useless ...
assert runnable("x86", [("c", "x86", "ocaml")]) == {"x86"}
# ... until you can compile it: OCaml -> x86 written in x86 lets you build the C compiler
assert runnable("x86", [("c", "x86", "ocaml"), ("ocaml", "x86", "x86")]) == {"x86", "c", "ocaml"}
# bootstrapping: a C compiler written in C, plus a small one in assembly
assert runnable("riscv", [("c", "riscv", "c"), ("c", "riscv", "riscv")]) == {"riscv", "c"}
# a cross-compiler: running on x86, producing riscv code, which this machine cannot run
assert runnable("x86", [("minic", "riscv", "x86")]) == {"x86"}
assert sorted(runnable("riscv", [("minic", "riscv", "python"), ("python", "riscv", "c"),
                                 ("c", "riscv", "riscv")])) == ["c", "minic", "python", "riscv"]
```

:::hint
Use a `while changed:` loop. Inside it, first look for new runnable languages (a compiler whose
`written_in` and `target` are both runnable makes its `source` runnable), then look for new
compilers (pairs `(S, T, W)` and `(W, X, Y)` with `Y` runnable give `(S, T, X)`). This is a
**fixed-point** computation, the same shape as the dataflow analyses of lessons 7 and 8.
:::

:::solution
```python
def runnable(native, compilers):
    have = set(compilers)
    can = {native}
    changed = True
    while changed:
        changed = False
        for s, t, w in list(have):
            if w in can and t in can and s not in can:
                can.add(s); changed = True
        for s, t, w in list(have):
            for w2, x, y in list(have):
                if w2 == w and y in can and (s, t, x) not in have:
                    have.add((s, t, x)); changed = True
    return can

print(sorted(runnable("riscv", [("minic", "riscv", "python"), ("python", "riscv", "c"),
                                ("c", "riscv", "riscv")])))
```
In the last example, `("c", "riscv", "riscv")` makes C runnable. Then `("python", "riscv", "c")`
can run (it is written in C) and produces RISC-V, so Python becomes runnable, and finally so does
MiniC. The loop must terminate because both sets only grow and are bounded (by the finitely many
languages mentioned). The cross-compiler case shows why host and target matter: you can *build*
RISC-V programs on the x86 machine, but not run them there.
:::
:::

:::exercise [hard] Generate code with the fewest registers
Write `gen(e)` that returns a list of RISC-V instructions computing `e` into register `t0`, using
only registers `t0` to `t6`, and no more of them than `need(e)` from the earlier exercise. Variables
`"a0"` to `"a7"` are already in those registers (use them as operands directly, as in sys-240's
calling convention); numbers are loaded with `li`. Evaluate the needier operand first. The tests
run your code on a small simulator and check both the value and the registers used.

```python starter
def need(e):
    if not isinstance(e, tuple): return 1
    l, r = need(e[1]), need(e[2])
    return max(l, r) if l != r else l + 1

OPS = {"+": "add", "-": "sub", "*": "mul"}

def gen(e):
    code = []
    # your code here: perhaps a helper gen_into(e, k) that leaves e's value in register t{k}
    # and only uses registers t{k}, t{k+1}, ...
    return code
```

```python tests
def sim(code, args):
    reg = {f"a{i}": v for i, v in enumerate(args)}
    used = set()
    for line in code:
        op, rest = line.split(" ", 1)
        a = [x.strip() for x in rest.split(",")]
        used |= {r for r in a if r.startswith("t")}
        if op == "li": reg[a[0]] = int(a[1])
        elif op == "mv": reg[a[0]] = reg[a[1]]
        else:
            x, y = reg[a[1]], reg[a[2]]
            reg[a[0]] = {"add": x + y, "sub": x - y, "mul": x * y}[op]
    return reg["t0"], used

def value(e, args):
    if isinstance(e, int): return e
    if isinstance(e, str): return args[int(e[1])]
    a, b = value(e[1], args), value(e[2], args)
    return {"+": a + b, "-": a - b, "*": a * b}[e[0]]

tests = [("+", "a0", 1), ("-", 10, "a1"),
         ("*", ("+", "a0", "a1"), ("-", "a2", 3)),
         ("+", "a0", ("+", "a1", ("+", "a2", ("+", "a3", 5)))),
         ("-", ("+", ("*", "a0", "a1"), ("*", "a2", "a3")), ("+", ("*", 2, "a0"), ("-", "a1", 7)))]
args = [3, -5, 11, 4]
for e in tests:
    got, used = sim(gen(e), args)
    assert got == value(e, args), (e, got)
    assert len(used) <= need(e), f"{e} used {sorted(used)} but needs only {need(e)}"
```

:::hint
`gen_into(e, k)`: for a leaf, `li t{k}, N` or `mv t{k}, aI`. For an operator with children `L`
and `R`: if `need(R) > need(L)`, compute `R` into `t{k}` first, then `L` into `t{k+1}`;
otherwise the other way round. Then combine with the operands in the right order (subtraction is
not commutative!).
:::

:::solution
```python
def need(e):
    if not isinstance(e, tuple): return 1
    l, r = need(e[1]), need(e[2])
    return max(l, r) if l != r else l + 1

OPS = {"+": "add", "-": "sub", "*": "mul"}

def gen(e):
    code = []
    def gen_into(e, k):
        if isinstance(e, int):
            code.append(f"li t{k}, {e}")
        elif isinstance(e, str):
            code.append(f"mv t{k}, {e}")
        else:
            op, left, right = e
            if need(right) > need(left):
                gen_into(right, k); gen_into(left, k + 1)
                lreg, rreg = f"t{k+1}", f"t{k}"
            else:
                gen_into(left, k); gen_into(right, k + 1)
                lreg, rreg = f"t{k}", f"t{k+1}"
            code.append(f"{OPS[op]} t{k}, {lreg}, {rreg}")
    gen_into(e, 0)
    return code
```
Registers are used like a stack: `gen_into(e, k)` leaves its value in `t{k}` and only touches
registers numbered `k` and above, so the first operand's result in `t{k}` is safe while the second
operand is computed from `t{k+1}` upwards. Choosing the needier side first means the second side,
which needs fewer registers, fits above it. Remembering which register holds which operand keeps
`a - b` correct when `b` was computed first. This simple scheme is the heart of code generation for
expressions; lessons 6 and 7 extend it to whole functions, where values must also survive
across statements, branches and calls.
:::
:::

:::summary
- A compiler translates a source program into an equivalent target program; **semantic
  preservation** is the one property it must never break.
- The pipeline: **lexing** (characters to tokens), **parsing** (tokens to AST), **semantic
  analysis** (names and types), **IR generation**, **optimisation** (IR to IR), **code
  generation** and **register allocation** (IR to machine code).
- The **front end** depends on the language, the **back end** on the machine, the **middle end**
  on neither; a shared **IR** turns $m \times n$ compilers into $m + n$ pieces, as in LLVM and GCC.
- Each phase only consumes the previous phase's output; **invariants** of each IR are checked
  between passes, and each kind of error belongs to a phase.
- Compilers are programs too: **T-diagrams** track source, target and implementation languages,
  and **bootstrapping** builds a compiler written in its own language.
- **Differential testing**, comparing a compiler's output with a trusted reference on many
  programs, is the workhorse of compiler testing.
- MiniC, a small C subset, is the language you will compile to RISC-V in this module.
:::
