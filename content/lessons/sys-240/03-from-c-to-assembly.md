---
title: "From C to assembly"
minutes: 100
objectives:
  - "Translate C expressions, conditionals and loops into RISC-V assembly by hand"
  - "Compute addresses for array elements, pointer arithmetic and struct fields, including alignment padding"
  - "Use the RISC-V calling convention: argument and return registers, caller-saved and callee-saved registers, and the return address"
  - "Build a stack frame with a prologue and epilogue, and use it for recursion"
  - "Read compiler output and recognise what optimisation changed"
---

Here is a small C function and the code a compiler such as GCC produces for it at `-O2`
on 32-bit RISC-V (the exact register numbers and label names vary a little between
compiler versions, but the shape is always this):

```c
int sum(int *a, int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        s += a[i];
    return s;
}
```

```text
sum:
        blez    a1, .L4          # n <= 0: nothing to add
        slli    a5, a1, 2        # a5 = 4*n
        add     a5, a0, a5       # a5 = &a[n], one past the end
        li      a4, 0            # s = 0
.L3:
        lw      a3, 0(a0)        # a3 = *a
        addi    a0, a0, 4        # a++
        add     a4, a4, a3       # s += a3
        bne     a0, a5, .L3      # until a reaches the end
        mv      a0, a4           # return s
        ret
.L4:
        li      a0, 0
        ret
```

Where did `i` go? Why is the test at the *bottom* of the loop? How does the function know
that `a` is in `a0`, and how does `ret` know where to go back to? This lesson answers those
questions. You will learn the rules every C compiler for RISC-V follows, compile functions
by hand, call functions from functions, and recurse, all on a simulator you can run on
this page.

## Expressions, variables and registers

A compiler's first job is to decide where each value lives. Local variables and
intermediate results live in **registers** whenever possible, because registers are
much faster than memory. Choosing which value goes in which register is called
**register allocation**. When there are more live values than registers, the compiler
**spills** some of them to memory on the stack.

An expression is compiled bottom-up, one operator at a time, with temporaries holding the
partial results. Take `f = (g + h) - (i + j)` with `g, h, i, j` in `a0`-`a3`:

```text
    add  t0, a0, a1      # t0 = g + h
    add  t1, a2, a3      # t1 = i + j
    sub  a0, t0, t1      # f = t0 - t1
```

The order matters only when one subexpression needs the other's result; here the two
additions are independent, so a compiler may emit them in either order.

Compilers also replace expensive operations by cheaper ones, a trick called **strength
reduction**. Multiplying by a power of two becomes a shift (`x * 8` is `slli t0, x, 3`),
and *unsigned* division by a power of two is a logical right shift. *Signed* division is
subtler: C rounds towards zero, but an arithmetic shift rounds towards minus infinity
($-7 \gg 1 = -4$, while $-7/2 = -3$), so the compiler adds a small correction for negative
numbers first. That is why `x / 2` on an `int` takes three instructions and on an
`unsigned` takes one.

| C | RISC-V (x in `a0`, result in `a0`) | Note |
|---|---|---|
| `x + 5` | `addi a0, a0, 5` | immediate fits in 12 bits |
| `x * 8` | `slli a0, a0, 3` | shift instead of multiply |
| `(unsigned)x / 16` | `srli a0, a0, 4` | logical shift |
| `x % 16` for unsigned `x` | `andi a0, a0, 15` | keep the low 4 bits |
| `x == 0` | `seqz a0, a0` (= `sltiu a0, a0, 1`) | comparison gives 0 or 1 |
| `-x` | `neg a0, a0` (= `sub a0, zero, a0`) | pseudo-instruction |

## Control flow: if, loops and short circuits

You met the basic pattern in the last lesson: an `if` becomes a branch on the **opposite**
condition that jumps *around* the body. An `if`-`else` needs one more jump so that the
then-part skips the else-part:

```text
// if (a < b) m = b; else m = a;
    bge  a0, a1, else    # not (a < b): go to else
    mv   t0, a1          # then: m = b
    j    endif
else:
    mv   t0, a0          # else: m = a
endif:
```

C's `&&` and `||` are **short-circuit** operators: in `if (p != 0 && *p > 0)` the second
test must not run when the first is false, because `*p` would read address 0. The compiler
therefore emits one branch per test, each jumping straight to the else-part:

```text
    beqz a0, skip        # p == 0: whole condition false, and *p is never read
    lw   t0, 0(a0)
    blez t0, skip        # *p <= 0: false
    ...                  # body
skip:
```

Loops have a test, a body and a jump back. The straightforward shape puts the test at the
top and an unconditional `j` at the bottom, which costs two branches per iteration. An
optimising compiler **rotates** the loop: it tests once before entering, then puts the
test at the bottom, so each iteration costs only one branch. That is what you saw in the
opening example: `blez a1, .L4` guards the entry, and `bne a0, a5, .L3` at the bottom
decides whether to go round again.

```text
// top-tested                     // rotated (do-while plus a guard)
loop:                                 blez a1, done
    bge  t0, a1, done             loop:
    ...body...                        ...body...
    addi t0, t0, 1                    addi t0, t0, 1
    j    loop                         blt  t0, a1, loop
done:                             done:
```

A `switch` with many consecutive cases is often compiled to a **jump table**: an array of
code addresses in memory, indexed by the case value, followed by an indirect jump `jr`.
One bounds check plus one load replaces a long chain of comparisons.

## Arrays, pointers and structs in memory

Memory is a big array of bytes, and every C object sits at some address. Three rules turn
C's data structures into address arithmetic:

1. **Arrays.** Element `i` of an array of `T` starting at `a` is at `a + i * sizeof(T)`.
   For `int` (4 bytes) that is `slli t1, t0, 2; add t1, a0, t1; lw t2, 0(t1)`.
2. **Pointers.** A pointer is just an address in a register. C's `p + 1` on an `int *`
   adds **4**, not 1, because C pointer arithmetic counts elements. `*p` is `lw t0, 0(p)`.
3. **Structs.** Fields sit at fixed **offsets** from the start of the struct, known at
   compile time, so `s->field` is a single load with that offset: `lw t0, 8(a0)`.

The opening example shows the compiler turning rule 1 into rule 2: instead of computing
`a + 4*i` every time, it walks a pointer forward by 4 and stops when it reaches `&a[n]`.
This saves the shift and the add in every iteration, and `i` disappears completely.

Struct offsets are not simply the running total of field sizes. Each type has an
**alignment**: a value of size 4 must start at an address that is a multiple of 4, an 8-byte
`double` at a multiple of 8. A misaligned access is slow or, on some processors, a fault.
The compiler therefore inserts unused **padding** bytes, and also pads the end so that in an
array of structs every element stays aligned. In the standard 32-bit RISC-V ABI (called
**ILP32**: `int`, `long` and pointers are 32 bits), the sizes and alignments are:

| Type | Size (bytes) | Alignment |
|---|---|---|
| `char` | 1 | 1 |
| `short` | 2 | 2 |
| `int`, `long`, `float`, any pointer | 4 | 4 |
| `long long`, `double` | 8 | 8 |

```c
struct item {      // offset
    char  tag;     //  0       then 3 bytes of padding
    int   count;   //  4
    char  flag;    //  8       then 7 bytes of padding
    double price;  // 16
};                 // size 24 (a multiple of 8, the largest alignment)
```

Reordering the fields from largest to smallest (`price, count, tag, flag`) gives offsets
0, 8, 12, 13 and a size of 16: a third less memory, for free. The C standard forbids the
compiler from reordering fields for you, so this is the programmer's job.

## Functions and the calling convention

A function call must answer four questions: where are the arguments, where does the result
go, how does the callee get back, and which registers may the callee destroy? Separately
compiled code (your program and a library compiled years ago) can only work together if
everyone answers the same way. The agreed answers are the **calling convention**, part of
the platform's **ABI** (application binary interface).

**Calling and returning.** `call f` (a pseudo-instruction for `jal ra, f` when `f` is near)
jumps to `f` and saves the address of the next instruction, the **return address**, in
`ra`. At the end, `ret` (which is `jalr zero, 0(ra)`) jumps to the address in `ra`.
Because there is only one `ra`, a function that makes a call of its own overwrites it, so
it must save its own return address first.

**Arguments and results.** The first eight integer arguments go in `a0`-`a7`; more go on
the stack. The result comes back in `a0` (and `a1` for a 64-bit result).

**Who saves what.** Registers are divided into two kinds:

| Kind | Registers | Rule |
|---|---|---|
| **Caller-saved** (temporary) | `t0`-`t6`, `a0`-`a7`, `ra` | The callee may destroy them. If the caller needs a value after a call, it must keep it elsewhere. |
| **Callee-saved** (saved) | `s0`-`s11`, `sp` | The callee must restore them before returning. If it wants to use `s3`, it saves the old value and puts it back. |

The split is a compromise. A leaf function (one that calls nothing) can work entirely in
`t` and `a` registers and save nothing at all. A function that needs values to survive its
own calls keeps them in `s` registers, and pays to save and restore each `s` register once,
at entry and exit, rather than around every call.

**The stack.** Saved registers, spilled variables and local arrays live in the function's
**stack frame**, a block of memory reserved by moving the **stack pointer** `sp` downwards
(the stack grows towards lower addresses). The RISC-V ABI keeps `sp` a multiple of 16. A
typical non-leaf function looks like this:

```text
f:
    addi sp, sp, -16      # prologue: reserve a 16-byte frame
    sw   ra, 12(sp)       #   save the return address
    sw   s0, 8(sp)        #   save s0, because we are about to use it
    ...                   # body: may call other functions
    lw   s0, 8(sp)        # epilogue: restore in reverse
    lw   ra, 12(sp)
    addi sp, sp, 16       #   release the frame
    ret
```

```text
higher addresses
   |  caller's frame       |
   +-----------------------+ <- sp on entry (multiple of 16)
   |  saved ra   (sp+12)   |
   |  saved s0   (sp+8)    |
   |  (unused)   (sp+4)    |
   |  (unused)   (sp+0)    |
   +-----------------------+ <- sp inside f
lower addresses: frames of functions that f calls go below
```

The simulator below extends the one from the last lesson with `call`, `ret`, `jal` and a
stack: `sp` starts at `0x10000`, and `ra` starts at the end of the program, so a final
`ret` from the first function stops the run. Here a `main` calls `sum` twice and keeps
the first result in `s0`, which `sum` promises not to touch.

```python run
# ---- RISC-V assembly simulator (RV32I subset + mul, with calls and a stack) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b,
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}

def parse(src):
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

def run(src, regs=None, mem=None, max_steps=1_000_000):
    """Run from the first line. ra starts at END, so a final `ret` stops the program."""
    labels, prog = parse(src)
    END = 4 * len(prog)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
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
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "neg": d, v = a[0], -r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez", "bltz", "bgez", "blez", "bgtz"):
            s = signed(r(0))
            if {"beqz": s == 0, "bnez": s != 0, "bltz": s < 0, "bgez": s >= 0,
                "blez": s <= 0, "bgtz": s > 0}[op]: nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):     # call f  /  jal f  /  jal rd, f
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "jr":  nxt = r(0)
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

program = """
main:
    addi sp, sp, -16
    sw   ra, 12(sp)
    sw   s0, 8(sp)
    li   a0, 0x2000       # first array
    li   a1, 4
    call sum
    mv   s0, a0           # keep the result in a callee-saved register
    li   a0, 0x3000       # second array
    li   a1, 3
    call sum
    sub  a0, s0, a0       # sum(first) - sum(second)
    lw   s0, 8(sp)
    lw   ra, 12(sp)
    addi sp, sp, 16
    ret

sum:                      # int sum(int *a, int n): the -O2 code from the start
    blez a1, empty
    slli a5, a1, 2
    add  a5, a0, a5
    li   a4, 0
loop:
    lw   a3, 0(a0)
    addi a0, a0, 4
    add  a4, a4, a3
    bne  a0, a5, loop
    mv   a0, a4
    ret
empty:
    li   a0, 0
    ret
"""
mem = {0x2000: 10, 0x2004: 20, 0x2008: 30, 0x200C: 40,   # 100 in total
       0x3000: 1, 0x3004: 2, 0x3008: 3}                  # 6 in total
x, mem, steps = run(program, mem=mem, regs={"s0": 777})
print("result      :", reg(x, "a0"))
print("s0 restored :", reg(x, "s0"), "  sp restored:", hex(x[REG["sp"]]))
print("instructions:", steps)
```

The result is $100 - 6 = 94$, and `s0` still holds the caller's 777 at the end, because
`main` saved and restored it. Try deleting the two lines that save and restore `s0`, and
watch the value the caller gets back change.

:::example Compiling a dot product by hand
**Problem.** Compile this leaf function by hand, as a careful compiler would, and test it.

```c
int dot(int *x, int *y, int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        s += x[i] * y[i];
    return s;
}
```

**Plan.** The arguments arrive in `a0`, `a1`, `a2`. The function calls nothing, so it is a
leaf: use only `t` registers and `a` registers, save nothing, and need no stack frame.
Walk both pointers forward instead of indexing, and rotate the loop.

**Solve.**

1. Guard: if `n <= 0`, return 0 (`blez a2, zero_result`).
2. Compute the end pointer for `x`: `t0 = x + 4*n`.
3. Loop body: load `*x` and `*y`, multiply, add to `s`, advance both pointers by 4.
4. Bottom test: go round again while `x != end`.
5. Move `s` into `a0` and `ret`.

```python run
# ---- RISC-V assembly simulator (RV32I subset + mul, with calls and a stack) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b,
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}

def parse(src):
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

def run(src, regs=None, mem=None, max_steps=1_000_000):
    """Run from the first line. ra starts at END, so a final `ret` stops the program."""
    labels, prog = parse(src)
    END = 4 * len(prog)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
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
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "neg": d, v = a[0], -r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez", "bltz", "bgez", "blez", "bgtz"):
            s = signed(r(0))
            if {"beqz": s == 0, "bnez": s != 0, "bltz": s < 0, "bgez": s >= 0,
                "blez": s <= 0, "bgtz": s > 0}[op]: nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):     # call f  /  jal f  /  jal rd, f
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "jr":  nxt = r(0)
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

program = """
dot:
    li   t3, 0            # s = 0
    blez a2, done         # guard: no iterations
    slli t0, a2, 2
    add  t0, a0, t0       # t0 = &x[n]
loop:
    lw   t1, 0(a0)        # *x
    lw   t2, 0(a1)        # *y
    mul  t1, t1, t2
    add  t3, t3, t1       # s += x[i]*y[i]
    addi a0, a0, 4        # x++
    addi a1, a1, 4        # y++
    bne  a0, t0, loop
done:
    mv   a0, t3
    ret
"""
def dot(xs, ys):
    mem = {0x1000 + 4 * i: v & M32 for i, v in enumerate(xs)}
    mem.update({0x2000 + 4 * i: v & M32 for i, v in enumerate(ys)})
    x, _, steps = run(program, regs={"a0": 0x1000, "a1": 0x2000, "a2": len(xs)}, mem=mem)
    return reg(x, "a0"), steps

print(dot([1, 2, 3], [4, 5, 6]))      # 4 + 10 + 18 = 32
print(dot([-2, 7], [3, -1]))          # -6 - 7 = -13
print(dot([], []))                    # 0
```

**Check.** $1\cdot4 + 2\cdot5 + 3\cdot6 = 32$, and $-6 - 7 = -13$. The empty case works only
because of the guard: without it the first `lw` would read `x[0]` of an empty array and
the loop would never stop, since `x` starts *equal* to the end pointer and is incremented
past it. The instruction count for 3 elements is $4 + 7 \times 3 + 2 = 27$, which is what
the simulator reports.
:::

## Recursion and the stack

Recursion needs no special support: each call simply gets its own stack frame, so each
activation has its own saved `ra` and its own saved registers. The stack holds exactly the
chain of calls that have started and not yet returned.

:::example Factorial, one frame per call
**Problem.** Compile `int fact(int n) { return n <= 1 ? 1 : n * fact(n - 1); }` and measure
how much stack `fact(10)` uses.

**Plan.** `fact` calls itself, so it must save `ra`. It also needs `n` *after* the call
returns (to multiply), but `a0` is caller-saved and will be destroyed, so keep `n` in `s0`,
which means saving the caller's `s0` too. Two registers to save: one 16-byte frame.

**Solve.**

1. Prologue: `addi sp, sp, -16`, save `ra` and `s0`.
2. `s0 = n`. If `n <= 1`, put 1 in `a0` and go to the epilogue.
3. Otherwise `a0 = n - 1`, `call fact`, then `a0 = a0 * s0`.
4. Epilogue: restore `s0` and `ra`, release the frame, `ret`.

```python run
# ---- RISC-V assembly simulator (RV32I subset + mul, with calls and a stack) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b,
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}

def parse(src):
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

def run(src, regs=None, mem=None, max_steps=1_000_000):
    """Run from the first line. ra starts at END, so a final `ret` stops the program."""
    labels, prog = parse(src)
    END = 4 * len(prog)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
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
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "neg": d, v = a[0], -r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez", "bltz", "bgez", "blez", "bgtz"):
            s = signed(r(0))
            if {"beqz": s == 0, "bnez": s != 0, "bltz": s < 0, "bgez": s >= 0,
                "blez": s <= 0, "bgtz": s > 0}[op]: nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):     # call f  /  jal f  /  jal rd, f
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "jr":  nxt = r(0)
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

program = """
fact:
    addi sp, sp, -16
    sw   ra, 12(sp)
    sw   s0, 8(sp)
    mv   s0, a0           # keep n across the call
    li   t0, 1
    bgt  a0, t0, recurse
    li   a0, 1            # base case
    j    out
recurse:
    addi a0, a0, -1
    call fact             # a0 = fact(n - 1)
    mul  a0, a0, s0       # n * fact(n - 1)
out:
    lw   s0, 8(sp)
    lw   ra, 12(sp)
    addi sp, sp, 16
    ret
"""
for n in (1, 5, 10, 12):
    x, mem, steps = run(program, regs={"a0": n, "s0": 4242})
    deepest = min(mem)                       # lowest address written = deepest frame
    print(f"fact({n:2}) = {reg(x, 'a0'):>10}   stack touched: {STACK_TOP - deepest:3} bytes"
          f"   s0 kept: {reg(x, 's0')}")
```

**Check.** $10! = 3{,}628{,}800$. `fact(10)` makes 10 nested calls, each with a 16-byte
frame, so the deepest frame starts $160$ bytes below the top; the lowest word written is
the saved `s0` at offset 8 of that frame, so the program reports $160 - 8 = 152$ bytes
touched. (Try `fact(13)`: the true answer, 6,227,020,800, does not fit in 32 bits, and the
result wraps just as C's `int` overflow does on real hardware.) Recursion depth is limited
by stack size: a typical thread stack of 8 MB allows half a million of these frames, and a
runaway recursion ends in a **stack overflow** when `sp` walks off the bottom.
:::

:::aside Frame pointers and debuggers
Some code also keeps a **frame pointer** in `s0` (also called `fp`): it is set to the value
of `sp` on entry and stays fixed while the function runs, even if `sp` moves for a variable
sized array. Saved frame pointers form a linked list through the stack, which is how a
debugger prints a backtrace. At `-O0` GCC always uses one, and stores every local variable
in the frame, at offsets from `s0`; at `-O2` the frame pointer is usually omitted and
`s0` becomes one more register for values.
:::

## What the optimiser changes

Compile the same C with `-O0` and you get very different assembly: every variable lives
in the stack frame, and every use of it is a load and every assignment a store. The
`sum` loop at `-O0` spends most of its time moving `i`, `s` and `a` between registers and
the frame, roughly like this:

```text
.L3:  lw   a5,-20(s0)   # load i
      slli a5,a5,2
      lw   a4,-36(s0)   # load a
      add  a5,a4,a5
      lw   a5,0(a5)     # a[i]
      lw   a4,-24(s0)   # load s
      add  a5,a4,a5
      sw   a5,-24(s0)   # store s
      lw   a5,-20(s0)   # load i
      addi a5,a5,1
      sw   a5,-20(s0)   # store i
.L2:  lw   a4,-20(s0)   # load i
      lw   a5,-40(s0)   # load n
      blt  a4,a5,.L3
```

That is 14 instructions per iteration, 9 of them memory accesses, against 4 at `-O2`. Why
would anyone want this? Because each C statement maps to its own block of instructions and
every variable is always in memory, the debugger can show and change any variable at any
line. Optimised code is faster but harder to debug: variables vanish into registers or
disappear altogether, as `i` did.

The main transformations you will recognise in optimised code:

| Optimisation | What you see |
|---|---|
| Register allocation | Locals live in registers; few loads and stores |
| Strength reduction | Index arithmetic replaced by pointer increments; multiplies by shifts |
| Loop rotation | One conditional branch at the bottom of the loop, plus a guard before it |
| Inlining | A small function's body pasted into the caller; no `call` at all |
| Tail call | A call in return position becomes a plain jump (`j f` or `tail f`), reusing the frame |
| Constant folding | `60 * 60 * 24` appears as `li a0, 86400` |

You can see all of this yourself with a cross-compiler such as `riscv64-unknown-elf-gcc`
(`-march=rv32im -mabi=ilp32 -O2 -S` writes the assembly to a `.s` file), or with
**Compiler Explorer**, a website that shows compiler output side by side with your source
as you type.

:::warning Common mistakes
1. **Forgetting to save `ra`.** A non-leaf function that calls another without saving `ra`
   returns to the wrong place: its `ret` jumps back to the instruction after its *own* call,
   making an infinite loop. Every function that contains `call` saves `ra`.
2. **Keeping a value in a `t` or `a` register across a call.** The callee is allowed to
   destroy them. Code that "works" with one callee breaks when the callee changes. Values
   needed after a call go in `s` registers (saved in your prologue) or in the stack frame.
3. **Using an `s` register without saving it.** Your caller relies on it. The bug shows up
   far from its cause, in the caller, after your function returns.
4. **Unbalanced stack.** The epilogue must add back exactly what the prologue subtracted,
   and restore from the same offsets. An off-by-4 offset restores `ra` from the wrong slot.
5. **Scaling twice or not at all.** In C, `p + i` already scales by the element size; in
   assembly *you* must scale (`slli` by 2 for `int`). Mixing the two views gives offsets
   four times too large or too small.
6. **Assuming struct offsets are the sums of sizes.** Padding makes `struct {char c; int x;}`
   8 bytes, not 5, with `x` at offset 4.
:::

:::quiz Quick check
- q: "A function calls another function and needs the value of its first argument afterwards. Where should it keep that value during the call?"
  options: ["In `a0`, because that is where it arrived", "In a `t` register such as `t0`", "In an `s` register such as `s0`, saved in its own prologue", "In `ra`"]
  answer: C
  solution: |
    1. Across a call, only callee-saved registers (`s0`-`s11`, `sp`) are guaranteed to keep their values.
    2. So the value goes in an `s` register, and because the function's own caller also relies on that `s` register, the function saves it in its prologue and restores it in its epilogue (or the value goes into the stack frame directly).
    3. A and B are caller-saved: the callee may overwrite them. D is overwritten by the `call` itself.
- q: "In the ILP32 ABI, what is `sizeof` of `struct { char a; double b; char c; }`?"
  options: ["10", "16", "24", "12"]
  answer: C
  solution: |
    1. `a` is at offset 0. `b` needs 8-byte alignment, so 7 bytes of padding follow and `b` is at offset 8, ending at 16.
    2. `c` is at offset 16, ending at 17.
    3. The size is rounded up to a multiple of the largest alignment, 8: 24.
    4. A ignores padding; D forgets that `double` aligns to 8; B forgets the tail padding.
- q: "Which of these does a leaf function (one that calls nothing) normally need to do? Select all that apply."
  type: multi
  options: ["Leave its result in `a0`", "Save `ra` on the stack", "Restore any `s` registers it changed", "Return with `ret`"]
  answer: [A, C, D]
  solution: |
    1. The result always goes back in `a0`: A is true.
    2. A leaf never executes `call`, so `ra` is never overwritten; it need not save it. B is false.
    3. The callee-saved rule applies to every function. A leaf usually avoids `s` registers altogether, but if it uses one it must restore it. C is true.
    4. `ret` jumps back to the address in `ra`: D is true.
- q: "In `int *p`, the C expression `*(p + 3)` reads which address, if `p` holds `0x1000`?"
  options: ["`0x1003`", "`0x100C`", "`0x1030`", "`0x1004`"]
  answer: B
  solution: |
    1. Pointer arithmetic counts elements, not bytes: `p + 3` is 3 `int`s further on.
    2. Each `int` is 4 bytes, so the address is $0x1000 + 3 \times 4 = 0x100C$.
    3. A adds bytes; C multiplies by 16; D adds one element.
:::

## Exercises

The assembly exercises run on this lesson's simulator, which sits inside each exercise's
tests, so the starter only needs your program. It understands the instructions of the last
lesson plus `call`, `jal`, `ret`, `jr`, `neg`, `bgt`, `ble`, `bltz`, `bgez`, `blez` and
`bgtz`. The tests also check the calling convention: they put marker values in every `s`
register before running your function and check that they, and `sp`, are unchanged when it
returns.

:::exercise [easy] Struct layout
Write `layout(fields)` that computes the ILP32 layout of a C struct. `fields` is a list of
`(name, type)` pairs, with types from the table in this lesson (`"char"`, `"short"`,
`"int"`, `"long"`, `"float"`, `"ptr"`, `"long long"`, `"double"`). Return a pair
`(offsets, size)`, where `offsets` maps each field name to its offset.

```python starter
SIZE = {"char": 1, "short": 2, "int": 4, "long": 4, "float": 4, "ptr": 4,
        "long long": 8, "double": 8}

def layout(fields):
    # your code here
    pass
```

```python tests
o, s = layout([("tag", "char"), ("count", "int"), ("flag", "char"), ("price", "double")])
assert o == {"tag": 0, "count": 4, "flag": 8, "price": 16}, o
assert s == 24, f"size should be 24, got {s}"
o, s = layout([("price", "double"), ("count", "int"), ("tag", "char"), ("flag", "char")])
assert o == {"price": 0, "count": 8, "tag": 12, "flag": 13} and s == 16, (o, s)
assert layout([("a", "char")]) == ({"a": 0}, 1)
assert layout([("a", "int"), ("b", "char")]) == ({"a": 0, "b": 4}, 8), "tail padding"
assert layout([("a", "char"), ("b", "short"), ("c", "char")]) == ({"a": 0, "b": 2, "c": 4}, 6)
assert layout([]) == ({}, 0)
```

:::solution
```python
SIZE = {"char": 1, "short": 2, "int": 4, "long": 4, "float": 4, "ptr": 4,
        "long long": 8, "double": 8}

def layout(fields):
    offsets, pos, biggest = {}, 0, 1
    for name, t in fields:
        align = SIZE[t]                      # in ILP32 alignment equals size
        pos = (pos + align - 1) // align * align   # round up to a multiple
        offsets[name] = pos
        pos += SIZE[t]
        biggest = max(biggest, align)
    size = (pos + biggest - 1) // biggest * biggest  # tail padding
    return offsets, size
```
The expression `(pos + a - 1) // a * a` rounds `pos` up to the next multiple of `a`. Each
field is placed at the first suitably aligned offset, and the total is rounded up to the
largest alignment so that the next element of an array of these structs is aligned too.
For every type in this table, alignment equals size; that is not true on every ABI (on
32-bit x86 Linux, `double` is 8 bytes but only 4-aligned inside structs).
:::
:::

:::exercise [easy] Absolute difference
Write a leaf function that returns $|a - b|$, with `a` in `a0` and `b` in `a1`.

```python starter
program = """
absdiff:
    # your code here
    ret
"""
```

```python tests
# ---- RISC-V assembly simulator (RV32I subset + mul, with calls and a stack) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b,
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}

def parse(src):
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

def run(src, regs=None, mem=None, max_steps=1_000_000):
    """Run from the first line. ra starts at END, so a final `ret` stops the program."""
    labels, prog = parse(src)
    END = 4 * len(prog)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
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
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "neg": d, v = a[0], -r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez", "bltz", "bgez", "blez", "bgtz"):
            s = signed(r(0))
            if {"beqz": s == 0, "bnez": s != 0, "bltz": s < 0, "bgez": s >= 0,
                "blez": s <= 0, "bgtz": s > 0}[op]: nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):     # call f  /  jal f  /  jal rd, f
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "jr":  nxt = r(0)
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

def check(a, b):
    marks = {f"s{i}": 1000 + i for i in range(12)}
    x, _, _ = run(program, regs={**marks, "a0": a, "a1": b})
    for r_, v in marks.items():
        assert reg(x, r_) == v, f"{r_} was not preserved"
    assert x[REG["sp"]] == STACK_TOP, "sp was not restored"
    return reg(x, "a0")

for a, b in ((7, 3), (3, 7), (-5, 4), (0, 0), (-10, -20), (100, -100)):
    got = check(a, b)
    assert got == abs(a - b), f"absdiff({a}, {b}): expected {abs(a - b)}, got {got}"
```

:::solution
```python
program = """
absdiff:
    sub  a0, a0, a1       # d = a - b
    bgez a0, done         # already non-negative
    neg  a0, a0           # d = -d
done:
    ret
"""
```
A leaf function needs no frame: it uses only `a0` and returns. A branch-free version is a
nice trick: `srai t0, a0, 31` gives 0 for a non-negative `d` and $-1$ (all ones) for a
negative one; then `xor a0, a0, t0` followed by `sub a0, a0, t0` computes $|d|$ (for
negative $d$, flipping all bits and adding one is two's complement negation).
:::
:::

:::exercise [medium] Calling a helper
Write `sumsq(n)`, which returns $1^2 + 2^2 + \dots + n^2$ (0 if $n \le 0$), and which must
compute each square by **calling** the helper `square` provided at the bottom. The helper
is deliberately nasty: like any function, it is allowed to destroy every `t` and `a`
register, and it does.

```python starter
program = """
sumsq:
    # your code here
    ret

square:                   # int square(int x); trashes all caller-saved registers
    mul  a0, a0, a0
    li   t0, -1
    li   t1, -1
    li   t2, -1
    li   t3, -1
    li   t4, -1
    li   t5, -1
    li   t6, -1
    li   a1, -1
    li   a2, -1
    ret
"""
```

```python tests
# ---- RISC-V assembly simulator (RV32I subset + mul, with calls and a stack) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b,
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}

def parse(src):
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

def run(src, regs=None, mem=None, max_steps=1_000_000):
    """Run from the first line. ra starts at END, so a final `ret` stops the program."""
    labels, prog = parse(src)
    END = 4 * len(prog)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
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
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "neg": d, v = a[0], -r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez", "bltz", "bgez", "blez", "bgtz"):
            s = signed(r(0))
            if {"beqz": s == 0, "bnez": s != 0, "bltz": s < 0, "bgez": s >= 0,
                "blez": s <= 0, "bgtz": s > 0}[op]: nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):     # call f  /  jal f  /  jal rd, f
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "jr":  nxt = r(0)
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

assert "call square" in program, "sumsq must call square"
def check(n):
    marks = {f"s{i}": 1000 + i for i in range(12)}
    x, _, _ = run(program, regs={**marks, "a0": n})
    for r_, v in marks.items():
        assert reg(x, r_) == v, f"{r_} was not preserved"
    assert x[REG["sp"]] == STACK_TOP, "sp was not restored"
    return reg(x, "a0")

for n in (0, 1, 2, 3, 10, -4):
    want = sum(i * i for i in range(1, n + 1))
    got = check(n)
    assert got == want, f"sumsq({n}): expected {want}, got {got}"
```

:::hint
Three values must survive each call: the loop counter `i`, the limit `n` and the running
total. Put them in `s0`, `s1`, `s2`, and save those three plus `ra` in a 16-byte frame.
:::

:::solution
```python
program = """
sumsq:
    addi sp, sp, -16
    sw   ra, 12(sp)
    sw   s0, 8(sp)
    sw   s1, 4(sp)
    sw   s2, 0(sp)
    mv   s1, a0           # n
    li   s0, 1            # i
    li   s2, 0            # total
loop:
    bgt  s0, s1, done
    mv   a0, s0
    call square           # a0 = i*i; t and a registers are now garbage
    add  s2, s2, a0
    addi s0, s0, 1
    j    loop
done:
    mv   a0, s2
    lw   s2, 0(sp)
    lw   s1, 4(sp)
    lw   s0, 8(sp)
    lw   ra, 12(sp)
    addi sp, sp, 16
    ret

square:
    mul  a0, a0, a0
    li   t0, -1
    li   t1, -1
    li   t2, -1
    li   t3, -1
    li   t4, -1
    li   t5, -1
    li   t6, -1
    li   a1, -1
    li   a2, -1
    ret
"""
```
Everything that must outlive a `call` is in an `s` register, and each `s` register used is
saved once in the prologue and restored in the epilogue. `ra` is saved because `call`
overwrites it. Four words fit exactly in one 16-byte frame. A version that keeps `i` in
`t0` would work with a polite `square` and fail with this one, which is exactly the kind
of bug that appears when a library is upgraded.
:::
:::

:::exercise [medium] Fix the convention bugs
This function should return the sum of the absolute values of an `int` array (address in
`a0`, length in `a1`), calling `abs1` for each element. It has three calling-convention
bugs. Find and fix them.

```python starter
program = """
sumabs:
    addi sp, sp, -16
    sw   s1, 4(sp)
    mv   s1, a0           # pointer
    slli t0, a1, 2
    add  t0, a0, t0       # end pointer
    li   s0, 0            # total
loop:
    beq  s1, t0, done
    lw   a0, 0(s1)
    call abs1
    add  s0, s0, a0
    addi s1, s1, 4
    j    loop
done:
    mv   a0, s0
    lw   s1, 4(sp)
    addi sp, sp, 16
    ret

abs1:                     # int abs1(int v); may trash caller-saved registers
    bgez a0, pos
    neg  a0, a0
pos:
    li   t0, 0
    li   t1, 0
    ret
"""
```

```python tests
# ---- RISC-V assembly simulator (RV32I subset + mul, with calls and a stack) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b,
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}

def parse(src):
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

def run(src, regs=None, mem=None, max_steps=1_000_000):
    """Run from the first line. ra starts at END, so a final `ret` stops the program."""
    labels, prog = parse(src)
    END = 4 * len(prog)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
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
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "neg": d, v = a[0], -r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez", "bltz", "bgez", "blez", "bgtz"):
            s = signed(r(0))
            if {"beqz": s == 0, "bnez": s != 0, "bltz": s < 0, "bgez": s >= 0,
                "blez": s <= 0, "bgtz": s > 0}[op]: nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):     # call f  /  jal f  /  jal rd, f
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "jr":  nxt = r(0)
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

def check(data):
    marks = {f"s{i}": 1000 + i for i in range(12)}
    mem = {0x4000 + 4 * i: v & M32 for i, v in enumerate(data)}
    x, _, _ = run(program, regs={**marks, "a0": 0x4000, "a1": len(data)}, mem=mem, max_steps=10_000)
    for r_, v in marks.items():
        assert reg(x, r_) == v, f"{r_} was not preserved"
    assert x[REG["sp"]] == STACK_TOP, "sp was not restored"
    return reg(x, "a0")

for data in ([], [3], [-3, 4, -5], [0, 0, -1, 2]):
    got = check(data)
    assert got == sum(abs(v) for v in data), f"{data}: expected {sum(abs(v) for v in data)}, got {got}"
```

:::hint
Look for: a register that `call` overwrites and is never saved; a value kept in a `t`
register across a call; an `s` register that is used but never saved.
:::

:::solution
```python
program = """
sumabs:
    addi sp, sp, -16
    sw   ra, 12(sp)       # bug 1: ra was never saved
    sw   s0, 8(sp)        # bug 3: s0 was used but not saved
    sw   s1, 4(sp)
    sw   s2, 0(sp)
    mv   s1, a0           # pointer
    slli s2, a1, 2
    add  s2, a0, s2       # bug 2: end pointer now in s2, not t0
    li   s0, 0            # total
loop:
    beq  s1, s2, done
    lw   a0, 0(s1)
    call abs1
    add  s0, s0, a0
    addi s1, s1, 4
    j    loop
done:
    mv   a0, s0
    lw   s2, 0(sp)
    lw   s1, 4(sp)
    lw   s0, 8(sp)
    lw   ra, 12(sp)
    addi sp, sp, 16
    ret

abs1:
    bgez a0, pos
    neg  a0, a0
pos:
    li   t0, 0
    li   t1, 0
    ret
"""
```
1. Without saving `ra`, the final `ret` jumps to the instruction after the last `call abs1`
   and the function loops forever (the test's step limit catches it).
2. `abs1` sets `t0` to 0, so after the first call the end pointer is gone. It must live in
   a callee-saved register.
3. `s0` belongs to the caller; using it without saving destroys the caller's value, which
   the marker check catches.
Notice that with an empty array the original code happens to work: none of the bugs is
reached. Tests must include inputs that make the call happen.
:::
:::

:::exercise [hard] Recursive Fibonacci
Write a **recursive** function `fib(n)` with `fib(0) = 0`, `fib(1) = 1` and
`fib(n) = fib(n-1) + fib(n-2)`. It must follow the calling convention.

```python starter
program = """
fib:
    # your code here
    ret
"""
```

```python tests
# ---- RISC-V assembly simulator (RV32I subset + mul, with calls and a stack) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b,
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}

def parse(src):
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

def run(src, regs=None, mem=None, max_steps=1_000_000):
    """Run from the first line. ra starts at END, so a final `ret` stops the program."""
    labels, prog = parse(src)
    END = 4 * len(prog)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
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
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "neg": d, v = a[0], -r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez", "bltz", "bgez", "blez", "bgtz"):
            s = signed(r(0))
            if {"beqz": s == 0, "bnez": s != 0, "bltz": s < 0, "bgez": s >= 0,
                "blez": s <= 0, "bgtz": s > 0}[op]: nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):     # call f  /  jal f  /  jal rd, f
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "jr":  nxt = r(0)
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

def check(n):
    marks = {f"s{i}": 1000 + i for i in range(12)}
    x, mem, steps = run(program, regs={**marks, "a0": n})
    for r_, v in marks.items():
        assert reg(x, r_) == v, f"{r_} was not preserved"
    assert x[REG["sp"]] == STACK_TOP, "sp was not restored"
    return reg(x, "a0"), mem

want = [0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144]
for n in range(13):
    got, mem = check(n)
    assert got == want[n], f"fib({n}): expected {want[n]}, got {got}"
assert any(a < STACK_TOP - 16 for a in mem), "fib should be recursive and use stack frames"
```

:::hint
Two values must survive the first recursive call: `n` (to compute `n - 2`) and, after the
second call, the result of the first. Use `s0` for `n` and `s1` for `fib(n-1)`; with `ra`
that is three registers to save in a 16-byte frame. Handle `n < 2` by returning `n`.
:::

:::solution
```python
program = """
fib:
    li   t0, 2
    blt  a0, t0, small    # fib(0) = 0, fib(1) = 1: return n, no frame needed
    addi sp, sp, -16
    sw   ra, 12(sp)
    sw   s0, 8(sp)
    sw   s1, 4(sp)
    mv   s0, a0           # n
    addi a0, s0, -1
    call fib
    mv   s1, a0           # fib(n-1)
    addi a0, s0, -2
    call fib              # a0 = fib(n-2)
    add  a0, a0, s1
    lw   s1, 4(sp)
    lw   s0, 8(sp)
    lw   ra, 12(sp)
    addi sp, sp, 16
    ret
small:
    ret
"""
```
The base case returns before building a frame, a common optimisation called
**shrink-wrapping**: only the path that makes calls pays for the prologue. `n` is needed
after the first call and `fib(n-1)` after the second, so both live in `s` registers. The
number of calls grows like $\phi^n$ ($\phi \approx 1.618$), so `fib(30)` would execute
tens of millions of simulated instructions; the stack depth, though, is only about $n$
frames, because at any moment only one chain of calls is active.
:::
:::

:::exercise [hard] A tiny expression compiler
Write `compile_expr(e)` that turns an expression tree into RISC-V assembly leaving the
value in `a0`. A tree is an `int` constant, a variable name `"a0"`...`"a7"` (the variable's
value is already in that register), or a tuple `(op, left, right)` with `op` one of
`"+"`, `"-"`, `"*"`. Use only `t0`-`t6` for intermediate values, and write `a0` only at the
very end (it may be an input). Trees in the tests have depth at most 5.

```python starter
def compile_expr(e):
    lines = []
    # your code here: append lines like "add t0, t0, t1"
    lines.append("mv a0, t0")
    return "\n".join(lines)
```

```python tests
# ---- RISC-V assembly simulator (RV32I subset + mul, with calls and a stack) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b,
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}

def parse(src):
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

def run(src, regs=None, mem=None, max_steps=1_000_000):
    """Run from the first line. ra starts at END, so a final `ret` stops the program."""
    labels, prog = parse(src)
    END = 4 * len(prog)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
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
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "neg": d, v = a[0], -r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez", "bltz", "bgez", "blez", "bgtz"):
            s = signed(r(0))
            if {"beqz": s == 0, "bnez": s != 0, "bltz": s < 0, "bgez": s >= 0,
                "blez": s <= 0, "bgtz": s > 0}[op]: nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):     # call f  /  jal f  /  jal rd, f
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "jr":  nxt = r(0)
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

import random
def ev(e, env):
    if isinstance(e, int): return e
    if isinstance(e, str): return env[e]
    op, l, r_ = e
    a, b = ev(l, env), ev(r_, env)
    return signed({"+": a + b, "-": a - b, "*": a * b}[op] & M32)

def rand_tree(d):
    if d == 0 or random.random() < 0.25:
        return random.choice([random.randint(-3000, 3000), f"a{random.randint(0, 7)}"])
    return (random.choice("+-*"), rand_tree(d - 1), rand_tree(d - 1))

random.seed(1)
cases = [5, "a3", ("+", "a0", 1), ("*", ("-", "a1", "a2"), ("+", "a0", -7)),
         ("-", 100000, ("*", "a0", "a0"))]
cases += [rand_tree(5) for _ in range(60)]
for e in cases:
    env = {f"a{i}": random.randint(-500, 500) for i in range(8)}
    code = compile_expr(e)
    for bad in ("s0", "s1", "sp", "ra"):
        assert bad not in code.replace("sltu", ""), f"use only t registers (found {bad})"
    x, _, _ = run(code, regs=env)
    assert reg(x, "a0") == ev(e, env), f"{e}: expected {ev(e, env)}, got {reg(x, 'a0')}"
```

:::hint
Write a recursive helper `gen(e, k)` that emits code leaving the value of `e` in register
`t{k}`, using only `t{k}` and higher. A binary node is `gen(left, k)`, then
`gen(right, k + 1)`, then one instruction combining `t{k}` and `t{k+1}` into `t{k}`.
`li` handles any constant.
:::

:::solution
```python
def compile_expr(e):
    lines = []
    ops = {"+": "add", "-": "sub", "*": "mul"}

    def gen(e, k):                     # leave the value of e in t{k}
        if isinstance(e, int):
            lines.append(f"li t{k}, {e}")
        elif isinstance(e, str):
            lines.append(f"mv t{k}, {e}")
        else:
            op, left, right = e
            gen(left, k)
            gen(right, k + 1)
            lines.append(f"{ops[op]} t{k}, t{k}, t{k + 1}")

    gen(e, 0)
    lines.append("mv a0, t0")
    return "\n".join(lines)
```
This is the classic **stack-like register allocation** for expression trees: each level of
the tree uses the next register, so a tree of depth $d$ needs $d + 1$ registers, here at
most six. A real compiler is smarter: it evaluates the *deeper* subtree first (the
Sethi-Ullman numbering), which can save registers, and when registers run out it spills
to the stack frame. Because `a0` is written only at the end, using it as an input is safe
everywhere in the tree.
:::
:::

:::summary
- A compiler keeps locals in registers (register allocation), evaluates expressions bottom-up through temporaries, and replaces costly operations with cheap ones (strength reduction).
- `if` becomes a branch on the opposite condition; `&&`/`||` become one branch per test; optimised loops are rotated to test at the bottom behind a single guard.
- Array element `i` is at `base + i*size`; C pointer arithmetic scales by the element size, assembly does not. Struct fields sit at fixed offsets that include alignment padding.
- The calling convention: arguments in `a0`-`a7`, result in `a0`, return address in `ra`; `t` and `a` registers are caller-saved, `s` registers and `sp` callee-saved.
- A non-leaf function saves `ra` and any `s` registers it uses in a stack frame (prologue), and restores them before `ret` (epilogue); `sp` stays a multiple of 16.
- Recursion is just calls with one frame per activation; stack depth, not the number of calls, decides how much stack is used.
- `-O0` code keeps every variable in memory for the debugger; `-O2` code is several times shorter in loops and harder to map back to the source.
:::
