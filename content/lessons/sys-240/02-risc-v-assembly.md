---
title: "RISC-V assembly"
minutes: 90
objectives:
  - "Name the RISC-V integer registers and their roles in the standard ABI"
  - "Write arithmetic, logical and shift instructions, including pseudo-instructions such as li and mv"
  - "Load and store words, and compute the address of an array element"
  - "Turn if-statements and loops into branches and labels"
  - "Run and debug RISC-V programs on a Python simulator"
---

Here is a loop written in RISC-V assembly. Before this lesson it is a wall of
abbreviations; by the end you will read it at a glance (it adds up the numbers
$0, 1, \dots, n-1$) and be able to write ones like it yourself:

```text
    li   t0, 0            # i = 0
    li   a0, 0            # sum = 0
loop:
    bge  t0, a1, done     # if i >= n, leave the loop
    add  a0, a0, t0       # sum += i
    addi t0, t0, 1        # i += 1
    j    loop
done:
```

Why learn to read assembly when compilers write it for you? Because it is the one place
where you can see what your program *really* does: which values live in registers, what
every array access costs, why one loop is twice as fast as another. Debuggers show it when
a program crashes, performance tools annotate it, and security work is impossible without
it. In this lesson you will learn the core of RISC-V assembly and run every program on a
simulator written in Python.

## Registers: the processor's working storage

RV32I has 32 **registers**, each holding 32 bits. In machine code they are simply `x0` to
`x31`, but assembly programmers almost always use their **ABI names**. The **ABI**
(application binary interface) is a convention that all compilers follow, so that code
compiled separately can call each other; it gives each register a job:

| Register | ABI name | Role |
|---|---|---|
| `x0` | `zero` | always 0; writes to it are ignored |
| `x1` | `ra` | return address (lesson 3) |
| `x2` | `sp` | stack pointer (lesson 3) |
| `x5`-`x7`, `x28`-`x31` | `t0`-`t6` | **temporaries**: scratch values |
| `x8`, `x9`, `x18`-`x27` | `s0`-`s11` | **saved** registers: survive function calls |
| `x10`-`x17` | `a0`-`a7` | function **arguments**; `a0` (and `a1`) also return results |
| `x3`, `x4` | `gp`, `tp` | global and thread pointers (rarely touched by hand) |

In this lesson, a "program" receives its inputs in `a0`, `a1`, ... and leaves its result in
`a0`, exactly as a function does. Use `t` registers for everything else.

`x0` is special: it reads as 0 forever. That sounds wasteful, but it lets the ISA drop
many instructions. There is no "move" instruction (`mv t1, t0` is really `addi t1, t0, 0`),
no "negate" (`neg t1, t0` is `sub t1, zero, t0`), and comparing with zero needs no extra
register.

Registers hold bit patterns, not numbers with a sign. Arithmetic **wraps around** modulo
$2^{32}$, and whether `0xFFFFFFFF` means 4,294,967,295 or $-1$ depends only on which
instruction reads it. Python integers never overflow, so a simulator must mask every
result to 32 bits:

```python run
M32 = 0xFFFFFFFF

def signed(v):
    """Read a 32-bit pattern as a two's-complement number."""
    return v - (1 << 32) if v & 0x80000000 else v

big = 0x7FFFFFFF                      # the largest signed 32-bit number
s = (big + 1) & M32                   # add 1, keep 32 bits, as the hardware does
print(f"0x{s:08x}  unsigned = {s}  signed = {signed(s)}")
print("0 - 1 as a pattern:", hex((0 - 1) & M32), "  read as signed:", signed((0 - 1) & M32))
```

Adding 1 to the largest positive number gives the most negative one: **overflow**, and
RISC-V does not even flag it. Languages like C call signed overflow undefined behaviour
(prog-211, lesson 8) precisely because hardware just wraps.

## Arithmetic, logic and constants

Arithmetic instructions name the destination first, then the sources:

```text
    add  t0, t1, t2      # t0 = t1 + t2
    sub  t0, t1, t2      # t0 = t1 - t2
    addi t0, t1, -5      # t0 = t1 + (-5)        I-type: a 12-bit immediate
    and  t0, t1, t2      # bitwise AND;  also or, xor, andi, ori, xori
    sll  t0, t1, t2      # shift left logical by t2 (low 5 bits); also slli with a constant
    srl  t0, t1, t2      # shift right logical: fill with 0s
    sra  t0, t1, t2      # shift right arithmetic: fill with copies of the sign bit
    slt  t0, t1, t2      # set less than: t0 = 1 if t1 < t2 (signed) else 0;  sltu: unsigned
    mul  t0, t1, t2      # t0 = low 32 bits of t1 * t2   (the M extension)
```

There is no `subi`: `addi t0, t1, -5` does the job. The immediate is 12 bits, so it lies
between $-2048$ and $2047$.

**Shifts are cheap multiplications and divisions.** Shifting left by $k$ multiplies by
$2^k$. Shifting right divides by $2^k$, rounding down, but you must choose the right kind:
`srl` treats the value as unsigned, `sra` keeps the sign.

```python run
M32 = 0xFFFFFFFF
def signed(v): return v - (1 << 32) if v & 0x80000000 else v

x = (-20) & M32                        # the bit pattern of -20
print("slli by 2  :", signed((x << 2) & M32))           # -80
print("srai by 2  :", signed(x) >> 2)                   # -5   (sign kept)
print("srli by 2  :", x >> 2, "= garbage for a signed value")
print("7 * 9 with shifts and adds:", (7 << 3) + 7)      # 7*8 + 7
```

**Pseudo-instructions** are conveniences that the assembler turns into real instructions:

| Pseudo-instruction | Meaning | Real instruction(s) |
|---|---|---|
| `li rd, imm` | load immediate | `addi rd, zero, imm`, or `lui` + `addi` for big values |
| `mv rd, rs` | copy | `addi rd, rs, 0` |
| `nop` | do nothing | `addi zero, zero, 0` |
| `neg rd, rs` | negate | `sub rd, zero, rs` |
| `not rd, rs` | invert bits | `xori rd, rs, -1` |
| `j label` | jump | `jal zero, label` |

How does `li` load a constant like `0x12345678` that does not fit in 12 bits? With two
instructions. `lui rd, imm20` (**load upper immediate**) puts a 20-bit value in the top 20
bits of `rd` and zeros below; `addi` then adds the low 12 bits. One catch: `addi`
**sign-extends** its immediate, so if the low 12 bits are `0x800` or more they act as a
negative number, and the upper part must be one larger to compensate.

```python run
def lui_addi(value):
    lo = value & 0xFFF
    if lo >= 0x800:          # addi will treat this as negative ...
        lo -= 0x1000
    hi = ((value - lo) >> 12) & 0xFFFFF   # ... so round the upper part up
    return hi, lo

for v in (0x12345678, 0x12345FFF, 2047, 4096):
    hi, lo = lui_addi(v)
    print(f"li 0x{v:08x}:  lui 0x{hi:05x} ; addi {lo:5}   check: 0x{((hi << 12) + lo) & 0xFFFFFFFF:08x}")
```

## Memory: loads, stores and arrays

Memory is a huge array of **bytes**, numbered by **addresses**. A **word** is 4 bytes.
RV32I moves words with two instructions, both using **base + offset** addressing:

```text
    lw  t0, 8(a0)        # t0 = the word at address a0 + 8      (load word, I-type)
    sw  t0, -4(sp)       # the word at address sp - 4 = t0     (store word, S-type)
```

The offset is a 12-bit constant; the base is a register. There are byte and half-word
versions too: `lb`/`lbu` load one byte and sign-extend or zero-extend it, `lh`/`lhu` load
two bytes, `sb` and `sh` store them. RISC-V is **little-endian**: the lowest-addressed byte
of a word holds its least significant bits.

```python run
word = 0x12345678
print("bytes in memory, lowest address first:", [hex(b) for b in word.to_bytes(4, "little")])
```

An array of `int` (4 bytes each) starting at address `base` keeps element `i` at
`base + 4*i`. Because the offset in `lw` must be a constant, accessing `a[i]` for a
variable `i` takes three instructions:

```text
    slli t1, t0, 2       # t1 = i * 4          (scale the index to bytes)
    add  t1, a0, t1      # t1 = &a[i]          (a0 holds the base address)
    lw   t2, 0(t1)       # t2 = a[i]
```

This is exactly what C's pointer arithmetic does behind the scenes (prog-211, lesson 3):
`a + i` advances by `i * sizeof(int)` bytes. Forgetting the scaling is the most common bug
in hand-written assembly.

## Branches, jumps and labels

A **label** names an address: `loop:` marks the instruction that follows it.
**Conditional branches** compare two registers and, if the condition holds, continue at a
label; otherwise execution falls through to the next instruction.

| Instruction | Branches if | Pseudo-instructions built from it |
|---|---|---|
| `beq rs1, rs2, L` | `rs1 == rs2` | `beqz rs, L` |
| `bne rs1, rs2, L` | `rs1 != rs2` | `bnez rs, L` |
| `blt rs1, rs2, L` | `rs1 < rs2` (signed) | `bgt rs2, rs1, L` (operands swapped) |
| `bge rs1, rs2, L` | `rs1 >= rs2` (signed) | `ble rs2, rs1, L` |
| `bltu`, `bgeu` | the same, unsigned | |

In machine code the label becomes a PC-relative offset (lesson 1's B-type format), so the
code still works if it is loaded at a different address. `j label` jumps unconditionally.

There is no `if` or `while` in assembly; you build them from branches. The trick is to
branch on the **opposite** condition, to skip over code:

```text
 C                        RISC-V                          
 if (a < b) {                 bge  a0, a1, else     # NOT (a < b): skip the then-part
     x = 1;                   li   t0, 1
 } else {                     j    end
     x = 2;             else: li   t0, 2
 }                      end:

 while (i < n) {        loop: bge  t0, a1, done     # NOT (i < n): leave
     body;                    ...body...
     i++;                     addi t0, t0, 1
 }                            j    loop
                        done:
```

## A simulator to run your assembly

The best way to learn assembly is to run it and watch the registers. The code below is a
complete simulator for the instructions in this lesson, in about sixty lines of Python. It
reads assembly text, keeps 32 registers (masked to 32 bits) and a word-addressed memory
dictionary, and executes instructions until the PC runs off the end of the program. You do
not need to understand every line yet; you will write your own, from machine code, in the
project.

```python run
# ---- a small RISC-V assembly simulator (RV32I + mul) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32 = 0xFFFFFFFF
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
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b}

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

def run(src, regs=None, mem=None, max_steps=100_000):
    labels, prog = parse(src)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a}"
        return a
    while pc < 4 * len(prog):
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

program = """
    li   t0, 0            # i = 0
    li   a0, 0            # sum = 0
loop:
    bge  t0, a1, done     # if i >= n, leave the loop
    add  a0, a0, t0       # sum += i
    addi t0, t0, 1        # i += 1
    j    loop
done:
"""
x, mem, steps = run(program, regs={"a1": 10})
print("sum of 0..9 =", reg(x, "a0"), "  instructions executed:", steps)
```

Check the count by hand: before the loop, 2 instructions; each of the 10 iterations runs
4 (`bge`, `add`, `addi`, `j`); the final test runs `bge` once more. That is
$2 + 40 + 1 = 43$. Change `a1` and predict the count before you run it.

:::note Every code box runs on its own
Code boxes on this page do not share variables, so the worked examples below repeat the
simulator at the top. Skip over it and read the program at the bottom.
:::

:::example Sum of an array
**Problem.** `a0` holds the address of an array of `int`s and `a1` its length. Leave the
sum of the elements in `a0`.

**Plan.** In C: `s = 0; for (i = 0; i < n; i++) s += a[i];`. We need `a0` for the base
address during the loop, so keep the sum in `t3` and move it to `a0` at the end.
Registers: `t0` = i, `t3` = s, `t1` = address of `a[i]`, `t2` = `a[i]`.

**Solution.**

1. Initialise `i` and `s` to 0.
2. Loop test: leave when `i >= n` (the opposite of `i < n`).
3. Compute `&a[i] = a0 + 4*i`, load the element, add it.
4. Increment `i`, jump back.
5. After the loop, copy `s` into `a0`.

```python run
# ---- a small RISC-V assembly simulator (RV32I + mul) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32 = 0xFFFFFFFF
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
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b}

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

def run(src, regs=None, mem=None, max_steps=100_000):
    labels, prog = parse(src)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a}"
        return a
    while pc < 4 * len(prog):
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

program = """
    li   t0, 0            # i = 0
    li   t3, 0            # s = 0
loop:
    bge  t0, a1, done
    slli t1, t0, 2        # t1 = 4*i
    add  t1, a0, t1       # t1 = &a[i]
    lw   t2, 0(t1)        # t2 = a[i]
    add  t3, t3, t2       # s += a[i]
    addi t0, t0, 1
    j    loop
done:
    mv   a0, t3
"""
data = [5, -3, 12, 7, -8, 10]
base = 0x1000
mem = {base + 4 * i: v & M32 for i, v in enumerate(data)}
x, _, steps = run(program, regs={"a0": base, "a1": len(data)}, mem=mem)
print("assembly:", reg(x, "a0"), "  python:", sum(data), "  steps:", steps)
```

**Check.** Both give 23. The loop body is 7 instructions; there are 6 iterations, plus 2
before, 1 final test and 1 `mv`: $42 + 4 = 46$ steps. A cleverer version walks a pointer
through the array instead of recomputing `a0 + 4*i` each time, saving two instructions per
element; in lesson 3 you will see that an optimising compiler does exactly that.
:::

:::example The largest element
**Problem.** With the same inputs, leave the **largest** element in `a0`. The array has at
least one element.

**Plan.** `best = a[0]; for (i = 1; i < n; i++) if (a[i] > best) best = a[i];`. The `if`
inside the loop becomes a branch that skips the update when `best >= a[i]`.

**Solution.**

1. Load `a[0]` into `t1` (best) with `lw t1, 0(a0)`; start `i` at 1.
2. In the loop, load `a[i]` into `t3` as before.
3. `bge t1, t3, skip` jumps over the update when no change is needed.
4. Otherwise `mv t1, t3`.
5. At `skip`, increment `i` and loop.

```python run
# ---- a small RISC-V assembly simulator (RV32I + mul) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32 = 0xFFFFFFFF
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
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b}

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

def run(src, regs=None, mem=None, max_steps=100_000):
    labels, prog = parse(src)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a}"
        return a
    while pc < 4 * len(prog):
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

program = """
    lw   t1, 0(a0)        # best = a[0]
    li   t0, 1            # i = 1
loop:
    bge  t0, a1, done
    slli t2, t0, 2
    add  t2, a0, t2       # t2 = &a[i]
    lw   t3, 0(t2)        # t3 = a[i]
    bge  t1, t3, skip     # if best >= a[i], no change
    mv   t1, t3           # best = a[i]
skip:
    addi t0, t0, 1
    j    loop
done:
    mv   a0, t1
"""
for data in ([5, -3, 12, 7, -8, 0], [-9, -4, -7], [42]):
    base = 0x2000
    mem = {base + 4 * i: v & M32 for i, v in enumerate(data)}
    x, _, _ = run(program, regs={"a0": base, "a1": len(data)}, mem=mem)
    print(data, "-> max", reg(x, "a0"), "  python:", max(data))
```

**Check.** The answers agree with Python's `max`, including the all-negative array (which
would break a version that started `best` at 0) and the one-element array (where the loop
body never runs). `bge` compares as **signed** numbers; with `bgeu`, $-9$ would look like
4,294,967,287 and win.
:::

:::warning Common mistakes
1. **Forgetting to scale the index.** `add t1, a0, t0` then `lw` reads from `a + i` bytes,
   which is the middle of some word. Multiply by 4 first (`slli t1, t0, 2`).
2. **Branching on the wrong condition.** To run a body *while* `i < n`, you branch *out*
   when `i >= n`. Writing `blt` where you meant `bge` gives a loop that runs zero times or
   forever.
3. **Signed versus unsigned.** `blt`/`slt`/`sra` treat values as signed; `bltu`/`sltu`/`srl`
   as unsigned. Using the wrong one works on small positive tests and fails on negatives.
4. **Overwriting a register you still need.** Putting the sum in `a0` while `a0` is also
   the array's address destroys the address after the first iteration.
5. **Writing to `zero`.** `addi zero, t0, 1` assembles without complaint and does nothing.
6. **Immediates out of range.** `addi t0, t0, 5000` is illegal: immediates are 12 bits. Use
   `li t1, 5000` then `add`.
:::

:::quiz Quick check
- q: "After `li t0, 6`, `slli t1, t0, 3`, `sub t2, t1, t0`, what is in `t2`?"
  options: ["`42`", "`48`", "`18`", "`3`"]
  answer: A
  solution: |
    1. `t0 = 6`.
    2. `slli t1, t0, 3` shifts left by 3, multiplying by $2^3 = 8$: `t1 = 48`.
    3. `sub t2, t1, t0` gives $48 - 6 = 42$. So `t2 = 42`, which is $6 \times 7$.
    4. B is `t1`; C would be a shift by 1 then add; D treats the shift as a division.
- q: "Register `a0` holds the address of an `int` array. Which instruction loads `a[3]`?"
  options: ["`lw t0, 3(a0)`", "`lw t0, 12(a0)`", "`lw t0, 4(a0)`", "`lw t0, 0(a0)` followed by `addi t0, t0, 3`"]
  answer: B
  solution: |
    1. Each `int` is 4 bytes, so `a[3]` is at byte offset $3 \times 4 = 12$.
    2. `lw t0, 12(a0)` loads the word at `a0 + 12`.
    3. A forgets to scale (and is misaligned); C loads `a[1]`; D loads `a[0]` and adds 3 to its value.
- q: "`t0` holds `0xFFFFFFF0`. Which statements are true? Select all that apply."
  type: multi
  options: ["`srai t1, t0, 4` gives `0xFFFFFFFF`", "`srli t1, t0, 4` gives `0x0FFFFFFF`", "`slt t1, t0, zero` gives 1", "`sltu t1, t0, zero` gives 1"]
  answer: [A, B, C]
  solution: |
    1. `0xFFFFFFF0` is $-16$ as a signed number and 4,294,967,280 unsigned.
    2. `srai` copies the sign bit into the vacated bits: $-16 / 16 = -1$ = `0xFFFFFFFF`. A is true.
    3. `srli` shifts in zeros: `0x0FFFFFFF`. B is true.
    4. `slt` compares signed: $-16 < 0$, so the result is 1. C is true.
    5. `sltu` compares unsigned: nothing is less than 0 unsigned, so the result is 0. D is false.
- q: "Which C condition does `bge t0, a1, done` placed at the top of a loop body implement?"
  options: ["`while (i >= n)`", "`while (i < n)`", "`while (i > n)`", "`while (i <= n)`"]
  answer: B
  solution: |
    1. The branch leaves the loop when `i >= n`.
    2. So the body runs exactly while `i >= n` is false, i.e. while `i < n`.
    3. The branch condition is the *negation* of the loop condition, which is why A is the classic wrong answer.
:::

## Exercises

The programs you write in these exercises are run by the same simulator; it sits inside
each exercise's tests, so the starter only needs your program. The simulator understands
the instructions and pseudo-instructions of this lesson (`add sub mul and or xor sll srl
sra slt sltu`, their `i` forms, `li mv lui lw sw`, the six branches, `beqz bnez j nop`).

:::exercise [easy] Predict the registers
Without running anything, work out the final values (as signed numbers) of `t0` to `t3`,
and write them into the dictionary.

```text
    li   t0, -7
    srai t1, t0, 1
    andi t2, t0, 0xF
    slt  t3, t0, t2
```

```python starter
answer = {"t0": None, "t1": None, "t2": None, "t3": None}
```

```python tests
assert answer["t0"] == -7, "li loads the constant as given"
assert answer["t1"] == -4, "srai rounds towards minus infinity: -7 >> 1 is -4, not -3"
assert answer["t2"] == 9, "-7 is ...11111001 in binary; the low 4 bits are 1001"
assert answer["t3"] == 1, "-7 < 9 as signed numbers"
```

:::solution
```python
answer = {"t0": -7, "t1": -4, "t2": 9, "t3": 1}
```
`-7` in 32-bit two's complement is `0xFFFFFFF9`. An arithmetic right shift by 1 gives
`0xFFFFFFFC`, which is $-4$: shifting divides by 2 but rounds *down*, unlike C's `/`, which
rounds towards zero and gives $-3$. `andi` with `0xF` keeps the low four bits, `1001` = 9.
Finally $-7 < 9$ in a signed comparison, so `slt` writes 1.
:::
:::

:::exercise [easy] Multiply by ten without mul
Write a program that replaces `a0` by `10 * a0` using only shifts and additions (no `mul`).
It must also work for negative numbers.

```python starter
program = """
    # a0 = 10 * a0
"""
```

```python tests
# ---- a small RISC-V assembly simulator (RV32I + mul) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32 = 0xFFFFFFFF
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
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b}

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

def run(src, regs=None, mem=None, max_steps=100_000):
    labels, prog = parse(src)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a}"
        return a
    while pc < 4 * len(prog):
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

for v in (0, 1, 7, -3, 123456):
    x, _, _ = run(program, regs={"a0": v})
    assert reg(x, "a0") == 10 * v, f"a0 = {v}: expected {10 * v}, got {reg(x, 'a0')}"
assert "mul" not in program, "do it without mul"
```

:::solution
```python
program = """
    slli t0, a0, 3        # t0 = 8a
    slli t1, a0, 1        # t1 = 2a
    add  a0, t0, t1       # a0 = 8a + 2a = 10a
"""
```
$10 = 8 + 2$, so $10a = (a \ll 3) + (a \ll 1)$. Left shifts work for negative numbers in two's
complement as well, because multiplying by $2^k$ modulo $2^{32}$ is the same operation on the
bits whatever their sign. Compilers do this rewrite themselves when multiplication is slow.
:::
:::

:::exercise [medium] Splitting a constant
Write `lui_addi(value)` that returns `(hi, lo)` with `hi` a 20-bit unsigned number and `lo`
between $-2048$ and $2047$, such that `lui t0, hi` followed by `addi t0, t0, lo` leaves
`value` (taken modulo $2^{32}$) in `t0`.

```python starter
def lui_addi(value):
    pass
```

```python tests
def check(v):
    hi, lo = lui_addi(v)
    assert 0 <= hi < (1 << 20), f"hi out of range for {v:#x}"
    assert -2048 <= lo <= 2047, f"lo out of range for {v:#x}"
    assert ((hi << 12) + lo) & 0xFFFFFFFF == v & 0xFFFFFFFF, f"wrong result for {v:#x}"
for v in (0, 1, 2047, 2048, 4095, 0x12345678, 0x12345800, 0xFFFFF800, 0xFFFFFFFF, -1, -2048):
    check(v)
assert lui_addi(0x12345800) == (0x12346, -2048)
```

:::hint
Take the low 12 bits. If they are `0x800` or more, `addi` will sign-extend them to a
negative number, so subtract `0x1000` from `lo` and make up for it by rounding the upper
part up. Mask `hi` to 20 bits at the end, for values near $2^{32}$.
:::

:::solution
```python
def lui_addi(value):
    value &= 0xFFFFFFFF
    lo = value & 0xFFF
    if lo >= 0x800:
        lo -= 0x1000
    hi = ((value - lo) >> 12) & 0xFFFFF
    return hi, lo
```
Masking the input first makes negative Python integers behave like their 32-bit patterns.
When `lo` becomes negative, `value - lo` is larger than `value` by up to `0x800`, which
carries into bit 12, raising `hi` by one. For `0xFFFFF800`, `hi` would be `0x100000`, 21
bits; masking to 20 bits gives 0, and `0 + (-2048)` wraps to `0xFFFFF800` as required. This
is exactly what the assembler does when it expands `li`.
:::
:::

:::exercise [medium] Count the negatives
`a0` holds the address of an `int` array and `a1` its length (possibly 0). Write a program
that leaves in `a0` how many elements are negative.

```python starter
program = """
    # your code here
"""
```

```python tests
# ---- a small RISC-V assembly simulator (RV32I + mul) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32 = 0xFFFFFFFF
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
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b}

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

def run(src, regs=None, mem=None, max_steps=100_000):
    labels, prog = parse(src)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a}"
        return a
    while pc < 4 * len(prog):
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

def go(data):
    base = 0x4000
    mem = {base + 4 * i: v & M32 for i, v in enumerate(data)}
    x, _, _ = run(program, regs={"a0": base, "a1": len(data)}, mem=mem)
    return reg(x, "a0")

for data in ([], [1, 2, 3], [-1, 5, -7, 0, -2], [-5], [0, -2147483648, 2147483647]):
    got = go(data)
    want = sum(1 for v in data if v < 0)
    assert got == want, f"{data}: expected {want}, got {got}"
```

:::hint
Use the array-sum loop from the worked example, but instead of adding `a[i]`, add 1 when
it is negative. `slt t4, t2, zero` sets `t4` to 1 exactly when `t2 < 0`, so you can add `t4`
with no branch at all. Keep the count out of `a0` until the end.
:::

:::solution
```python
program = """
    li   t0, 0            # i
    li   t3, 0            # count
loop:
    bge  t0, a1, done
    slli t1, t0, 2
    add  t1, a0, t1
    lw   t2, 0(t1)        # a[i]
    slt  t4, t2, zero     # 1 if a[i] < 0
    add  t3, t3, t4
    addi t0, t0, 1
    j    loop
done:
    mv   a0, t3
"""
```
`slt` turns a comparison into a number, which avoids a branch inside the loop (in lesson 5
you will see why fewer branches can mean faster code). The test with an empty array checks
that the loop test comes *before* the body: a `do ... while` shape would read past the end
of the array.
:::
:::

:::exercise [hard] Reverse in place
`a0` holds the address of an `int` array and `a1` its length. Reverse the array in memory
(swap the first and last, the second and second-to-last, and so on). `a0` need not be
preserved.

```python starter
program = """
    # your code here
"""
```

```python tests
# ---- a small RISC-V assembly simulator (RV32I + mul) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32 = 0xFFFFFFFF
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
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b}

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

def run(src, regs=None, mem=None, max_steps=100_000):
    labels, prog = parse(src)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a}"
        return a
    while pc < 4 * len(prog):
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

def go(data):
    base = 0x8000
    mem = {base + 4 * i: v & M32 for i, v in enumerate(data)}
    _, mem, _ = run(program, regs={"a0": base, "a1": len(data)}, mem=mem)
    return [signed(mem.get(base + 4 * i, 0)) for i in range(len(data))]

for data in ([], [7], [1, 2], [1, 2, 3], [5, -1, 9, 0, 4, 8], list(range(11))):
    got = go(data)
    assert got == data[::-1], f"{data}: got {got}"
```

:::hint
Use two pointers: `t0` starts at the first element's address (`a0`), `t1` at the last
(`a0 + 4*(n-1)`). While `t0 < t1`: load both, store them crossed, move `t0` up by 4 and `t1`
down by 4. Comparing addresses with `bgeu` avoids a separate counter. Be careful with
`n = 0`, where the "last" address is before the array.
:::

:::solution
```python
program = """
    beqz a1, done         # empty array: nothing to do
    mv   t0, a0           # left pointer
    addi t1, a1, -1
    slli t1, t1, 2
    add  t1, a0, t1       # right pointer = &a[n-1]
loop:
    bgeu t0, t1, done     # stop when the pointers meet or cross
    lw   t2, 0(t0)
    lw   t3, 0(t1)
    sw   t3, 0(t0)
    sw   t2, 0(t1)
    addi t0, t0, 4
    addi t1, t1, -4
    j    loop
done:
"""
```
Walking pointers is what an optimising compiler would do: no index multiplication in the
loop. The comparison is unsigned (`bgeu`) because addresses are unsigned; a signed
comparison would fail for arrays in the upper half of the address space. The early
`beqz` matters: for `n = 0` the right pointer would be `a0 - 4`, and although `bgeu` would
then stop the loop here, relying on that is fragile.
:::
:::

:::exercise [hard] Count the one bits
Write a program that leaves in `a0` the number of 1 bits in the 32-bit pattern in `a0`
(the **population count**). It must work when `a0` is negative.

```python starter
program = """
    # your code here
"""
```

```python tests
# ---- a small RISC-V assembly simulator (RV32I + mul) ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32 = 0xFFFFFFFF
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
      "bltu": lambda a, b: a < b, "bgeu": lambda a, b: a >= b}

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

def run(src, regs=None, mem=None, max_steps=100_000):
    labels, prog = parse(src)
    x, mem, pc, steps = [0] * 32, dict(mem or {}), 0, 0
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a}"
        return a
    while pc < 4 * len(prog):
        assert steps < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "mv": d, v = a[0], r(1)
        elif op == "lui": d, v = a[0], num(a[1]) << 12
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0)
        elif op == "sw": mem[addr(a[1])] = r(0)
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, steps = nxt, steps + 1
    return x, mem, steps

def reg(x, name): return signed(x[REG[name]])

for v in (0, 1, 7, 0x80000000, -1, 0x12345678, -2, 255):
    x, _, steps = run(program, regs={"a0": v})
    want = bin(v & M32).count("1")
    assert reg(x, "a0") == want, f"{v:#x}: expected {want}, got {reg(x, 'a0')}"
```

:::hint
Loop while the value is not zero: add its lowest bit (`andi t1, a0, 1`) to a counter, then
shift right by one. Which right shift? A negative value shifted with `srai` never becomes
zero.
:::

:::solution
```python
program = """
    li   t0, 0            # count
loop:
    beqz a0, done
    andi t1, a0, 1        # lowest bit
    add  t0, t0, t1
    srli a0, a0, 1        # logical shift: zeros come in at the top
    j    loop
done:
    mv   a0, t0
"""
```
With `srai`, a negative number keeps copying its sign bit into the top, so it ends up as
`0xFFFFFFFF` forever and the loop never finishes (the simulator stops it after 100,000
steps). `srli` brings in zeros, so after at most 32 shifts the value is 0. A faster trick,
`a0 = a0 & (a0 - 1)`, clears the lowest 1 bit each time, so the loop runs once per 1 bit
rather than once per bit position. Many ISAs, including RISC-V's `Zbb` extension (`cpop`),
offer popcount as a single instruction.
:::
:::

:::summary
- RV32I has 32 registers; use ABI names: `a0`-`a7` for arguments and results, `t0`-`t6` for temporaries, `s0`-`s11` for values that must survive calls, `zero` for a constant 0.
- Registers hold 32-bit patterns; arithmetic wraps modulo $2^{32}$. Signedness is chosen by the instruction: `slt`/`blt`/`sra` are signed, `sltu`/`bltu`/`srl` unsigned.
- Immediates are 12 bits; larger constants need `lui` + `addi` (watch the sign-extension carry). Pseudo-instructions such as `li`, `mv`, `j` and `nop` expand to real ones.
- Only `lw`/`sw` (and their byte and half-word forms) touch memory, with **base + offset** addressing. Element `i` of an `int` array is at `base + 4*i`.
- `if` and `while` become branches on the **opposite** condition plus jumps to labels.
- A simulator lets you run and test assembly; you will build one from machine code in the project.
:::
