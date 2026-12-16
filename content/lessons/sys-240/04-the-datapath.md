---
title: "The datapath"
minutes: 100
objectives:
  - "Name the components of a processor datapath and say which are combinational and which hold state"
  - "Trace an R-type, load, store and branch instruction through a single-cycle datapath"
  - "Derive the control signals for each instruction class, including ALU control"
  - "Compute the clock period of a single-cycle design from component delays and explain why it is wasteful"
---

You have written `add`, `lw`, `sw` and `beq`, and a Python simulator ran them with a
chain of `if` statements. A processor has no `if` statements. It is a fixed circuit of
adders, multiplexers and memories, and every clock tick the *same* wires carry the bits of
whatever instruction happens to be next. So how can one unchanging circuit add on one tick,
load from memory on the next and branch on the third? And what decides how fast the clock
can tick? In this lesson you will build that circuit, the **datapath**, piece by piece,
add the **control unit** that steers it, and run machine code on a Python model of it.

## Two kinds of building block

Every digital circuit is built from two kinds of element.

A **combinational** element computes its outputs purely from its current inputs, after a
short **propagation delay**. It has no memory: give it the same inputs and you get the same
outputs. The ones a datapath needs are:

| Element | Inputs | Output |
|---|---|---|
| **Adder** | two 32-bit numbers | their sum |
| **ALU** (arithmetic logic unit) | two 32-bit numbers and an operation code | the result, and a `zero` flag that is 1 when the result is 0 |
| **Multiplexer** (mux) | two or more inputs and a select signal | the selected input, unchanged |
| **Immediate generator** | a 32-bit instruction | its immediate, reassembled and sign-extended to 32 bits |

A **state element** (or sequential element) remembers a value. It changes only on a
**clock edge**, the instant the clock signal rises; between edges its output is stable.
The datapath has four:

| Element | What it holds |
|---|---|
| **PC** (program counter) | the address of the current instruction |
| **Instruction memory** | the program (read only, in this design) |
| **Register file** | the 32 registers, with two read ports and one write port |
| **Data memory** | the data that `lw` and `sw` access |

The clock gives the design its rhythm. At a rising edge, the state elements capture their
new inputs. During the following cycle, the new values flow out through the combinational
logic, and the results must arrive at the inputs of the state elements before the next
edge. This is the single most important idea about timing: **the clock period must be at
least as long as the slowest path from one state element, through combinational logic,
to the next**. That path is the **critical path**.

The register file deserves a closer look. Reading is combinational: put a register number
on a read port and, a little later, its value appears. Writing happens at the clock edge,
and only if the `RegWrite` control signal is 1. Because writes happen at the *end* of a
cycle, an instruction can read `x5` and write `x5` (as in `addi x5, x5, 1`) in the same
cycle without confusion: it reads the old value and the new value is stored at the edge.
Register `x0` is wired to 0; writes to it are ignored.

## Fetch, decode and the instruction formats

Every instruction starts the same way. The PC sends its address to the instruction
memory, which returns the 32-bit instruction; at the same time an adder computes `PC + 4`,
the address of the next instruction in sequence. That is **fetch**.

Next, the instruction's fields go straight to the rest of the datapath, a step called
**decode**. RISC-V was designed so that this is almost free: the source registers `rs1`
and `rs2` and the destination `rd` are at the *same bit positions* in every format that
has them (bits 19-15, 24-20 and 11-7). So the register file can start reading `rs1` and
`rs2` before anyone knows what the instruction is. If the instruction turns out not to use
`rs2` (an `addi`, say), the value read is simply ignored.

```text
 31        25 24    20 19    15 14  12 11       7 6       0
+------------+--------+--------+------+----------+---------+
|   funct7   |  rs2   |  rs1   |funct3|    rd    | opcode  |  R-type  add, sub, and ...
+------------+--------+--------+------+----------+---------+
|    imm[11:0]        |  rs1   |funct3|    rd    | opcode  |  I-type  addi, lw
+------------+--------+--------+------+----------+---------+
|  imm[11:5] |  rs2   |  rs1   |funct3| imm[4:0] | opcode  |  S-type  sw
+------------+--------+--------+------+----------+---------+
|imm[12|10:5]|  rs2   |  rs1   |funct3|imm[4:1|11]| opcode |  B-type  beq
+------------+--------+--------+------+----------+---------+
```

The **opcode** (bits 6-0) tells the control unit what kind of instruction this is; `funct3`
and `funct7` select the exact operation within a kind. The immediate generator looks at
the opcode to know which bits to collect: for I-type it takes bits 31-20; for S-type it
glues bits 31-25 to bits 11-7; for B-type it unscrambles the pieces and appends a 0 at the
bottom, since branch targets are always even. In every format the sign of the immediate is
bit 31, so sign extension can start before the format is known. These choices, which looked
odd when you encoded instructions in the first lesson, exist to make this hardware simple
and fast.

## Building the datapath, one instruction class at a time

**R-type** (`add x5, x6, x7`). Read `rs1` and `rs2`, send both to the ALU, write the
result into `rd`. The ALU operation comes from `funct3` and `funct7`.

**I-type arithmetic** (`addi x5, x6, 12`). The same, except that the ALU's second input
is the immediate instead of the `rs2` value. A mux in front of the ALU, controlled by
**`ALUSrc`**, chooses between the two.

**Load** (`lw x5, 8(x10)`). The ALU adds `rs1` and the immediate to form the address,
the data memory reads that address, and the value read is written into `rd`. A second mux,
controlled by **`MemtoReg`**, chooses whether the register file's write data comes from the
ALU or from memory.

**Store** (`sw x5, 8(x10)`). The address is formed exactly as for a load, but now the
`rs2` value goes to the data memory's write-data input and **`MemWrite`** is 1. Nothing is
written to a register: **`RegWrite`** is 0.

**Branch** (`beq x6, x7, L`). The ALU subtracts the two registers; if the result is zero,
they were equal. Meanwhile a separate adder computes the target `PC + imm`. A mux in front
of the PC chooses between `PC + 4` and the target; it selects the target when the
**`Branch`** control signal *and* the ALU's `zero` output are both 1.

Put together, you get the classic single-cycle datapath:

```text
                 +------------------------- PC + imm <--[ Add ]<-- imm, PC
                 |
                 v                      +-- PC + 4 <--[ Add 4 ]<-- PC
           +-----------+                |
           |  PC mux   |<---------------+
           +-----------+   select = Branch AND zero
                 |
                 v
              +----+  address  +-------------+  instruction
              | PC |---------->| Instruction |----+--------------+--------------+
              +----+           |   memory    |    |              |              |
                               +-------------+  rs1, rs2, rd   opcode       all bits
                                                  v              v              v
                                          +--------------+  +---------+   +---------+
            write data ------------------>|   Register   |  | Control |   | Imm gen |
            (from the MemtoReg mux below) |     file     |  +---------+   +---------+
                                          +--------------+                    |
                                             A |      | B                     | imm
                                               |      +--------+   +----------+
                                               |               v   v
                                               |           [ ALUSrc mux ]
                                               v                 v
                                          +-------------------------+
                                          |           ALU           |---> zero
                                          +-------------------------+
                                                 | result               B (store data)
                                                 v                          |
                                          +-------------+<------------------+
                                          | Data memory |
                                          +-------------+
                                                 | read data
                                                 v
                          [ MemtoReg mux: ALU result or read data ] ---> write data
```

ASCII diagrams of datapaths get crowded; the textbook by Patterson and Hennessy has the
standard drawing (its chapter 4). What matters is the list of paths and muxes, and the
model below captures exactly that. It has an assembler for a handful of instructions so
that you can write programs, then a `step` function that performs one clock cycle,
wire by wire.

```python run
# ---- a tiny assembler: text -> 32-bit RV32I machine words ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}}
R_OPS = {"add": (0, 0), "sub": (0, 0x20), "and": (7, 0), "or": (6, 0), "slt": (2, 0)}
I_OPS = {"addi": 0, "andi": 7, "ori": 6, "slti": 2}

def assemble(src):
    lines, labels = [], {}
    for ln in src.splitlines():
        ln = ln.split("#")[0].strip()
        if ln.endswith(":"):
            labels[ln[:-1]] = 4 * len(lines)
        elif ln:
            lines.append(ln)
    words = []
    for pc, ln in enumerate(lines):
        op, rest = ln.split(None, 1)
        a = [t.strip() for t in rest.split(",")]
        if op in R_OPS:
            f3, f7 = R_OPS[op]
            w = f7 << 25 | REG[a[2]] << 20 | REG[a[1]] << 15 | f3 << 12 | REG[a[0]] << 7 | 0x33
        elif op in I_OPS:
            w = (int(a[2], 0) & 0xFFF) << 20 | REG[a[1]] << 15 | I_OPS[op] << 12 | REG[a[0]] << 7 | 0x13
        elif op in ("lw", "sw"):
            off, base = a[1].rstrip(")").split("(")
            imm = int(off, 0) & 0xFFF
            if op == "lw":
                w = imm << 20 | REG[base] << 15 | 2 << 12 | REG[a[0]] << 7 | 0x03
            else:
                w = (imm >> 5) << 25 | REG[a[0]] << 20 | REG[base] << 15 | 2 << 12 | (imm & 31) << 7 | 0x23
        elif op == "beq":
            imm = (labels[a[2]] - 4 * pc) & 0x1FFF
            w = ((imm >> 12) << 31 | ((imm >> 5) & 0x3F) << 25 | REG[a[1]] << 20 | REG[a[0]] << 15
                 | ((imm >> 1) & 0xF) << 8 | ((imm >> 11) & 1) << 7 | 0x63)
        else:
            raise ValueError(f"unknown instruction {op}")
        words.append(w)
    return words

# ---- the single-cycle datapath ----
M32 = 0xFFFFFFFF
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
def sext(v, bits): return v - (1 << bits) if v >> (bits - 1) & 1 else v

def imm_gen(ins):
    op = ins & 0x7F
    if op in (0x13, 0x03):                                    # I-type
        return sext(ins >> 20, 12)
    if op == 0x23:                                            # S-type
        return sext((ins >> 25) << 5 | (ins >> 7) & 0x1F, 12)
    if op == 0x63:                                            # B-type
        return sext((ins >> 31) << 12 | (ins >> 7 & 1) << 11 |
                    (ins >> 25 & 0x3F) << 5 | (ins >> 8 & 0xF) << 1, 13)
    return 0

#            ALUSrc MemtoReg RegWrite MemRead MemWrite Branch ALUOp
CONTROL = {
    0x33: dict(ALUSrc=0, MemtoReg=0, RegWrite=1, MemRead=0, MemWrite=0, Branch=0, ALUOp=0b10),  # R-type
    0x13: dict(ALUSrc=1, MemtoReg=0, RegWrite=1, MemRead=0, MemWrite=0, Branch=0, ALUOp=0b11),  # I-type ALU
    0x03: dict(ALUSrc=1, MemtoReg=1, RegWrite=1, MemRead=1, MemWrite=0, Branch=0, ALUOp=0b00),  # lw
    0x23: dict(ALUSrc=1, MemtoReg=0, RegWrite=0, MemRead=0, MemWrite=1, Branch=0, ALUOp=0b00),  # sw
    0x63: dict(ALUSrc=0, MemtoReg=0, RegWrite=0, MemRead=0, MemWrite=0, Branch=1, ALUOp=0b01),  # beq
}

def alu_control(aluop, funct3, funct7):
    if aluop == 0b00: return "add"                 # address calculation
    if aluop == 0b01: return "sub"                 # beq compares by subtracting
    if aluop == 0b10 and funct3 == 0 and funct7 == 0x20: return "sub"
    return {0: "add", 7: "and", 6: "or", 2: "slt"}[funct3]   # R-type and I-type

ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "and": lambda a, b: a & b,
       "or": lambda a, b: a | b, "slt": lambda a, b: int(signed(a) < signed(b))}

def step(pc, regs, imem, dmem, trace=False):
    ins = imem[pc // 4]                                       # fetch
    opcode, rd = ins & 0x7F, ins >> 7 & 31                    # decode
    funct3, rs1, rs2, funct7 = ins >> 12 & 7, ins >> 15 & 31, ins >> 20 & 31, ins >> 25
    c = CONTROL[opcode]
    a, b = regs[rs1], regs[rs2]                               # register file read
    imm = imm_gen(ins)
    op = alu_control(c["ALUOp"], funct3, funct7)
    result = ALU[op](a, imm & M32 if c["ALUSrc"] else b) & M32   # execute
    zero = result == 0
    mem_out = dmem.get(result, 0) if c["MemRead"] else None      # memory
    if c["MemWrite"]:
        dmem[result] = b
    wb = mem_out if c["MemtoReg"] else result                    # write back
    if c["RegWrite"] and rd != 0:
        regs[rd] = wb
    next_pc = pc + imm if c["Branch"] and zero else pc + 4
    if trace:
        print(f"pc={pc:3} {ins:08x} op={op:3} A={signed(a):5} B={signed(b):5} imm={imm:4} "
              f"ALU={signed(result):6} " + " ".join(k for k, v in c.items() if v and k != "ALUOp"))
    return next_pc

def run(src, regs=None, dmem=None, trace=False, max_steps=10_000):
    imem = assemble(src)
    r = [0] * 32
    for name, v in (regs or {}).items():
        r[REG[name]] = v & M32
    dmem, pc, n = dict(dmem or {}), 0, 0
    while pc < 4 * len(imem):
        pc = step(pc, r, imem, dmem, trace)
        n += 1
        assert n < max_steps, "too many steps"
    return r, dmem, n

src = """
    addi x5, x0, 0        # sum = 0
    addi x6, x0, 0        # i = 0
loop:
    beq  x6, x11, done    # i == n: finished
    lw   x7, 0(x10)       # x7 = *p
    add  x5, x5, x7       # sum += x7
    addi x10, x10, 4      # p++
    addi x6, x6, 1        # i++
    beq  x0, x0, loop     # always taken: an unconditional jump
done:
    sw   x5, 0(x10)       # store the sum just after the array
"""
for w in assemble(src)[:4]:
    print(f"{w:032b}  = {w:08x}")
print()
regs, dmem, cycles = run(src, regs={"x10": 0x100, "x11": 3},
                         dmem={0x100: 5, 0x104: (-2) & M32, 0x108: 10}, trace=True)
print("\nsum =", signed(regs[5]), " stored at 0x10c:", dmem[0x10C], " cycles:", cycles)
```

Each trace line shows one clock cycle: the ALU operation the control chose, the two
register values read, the immediate, the ALU output and the control signals that were 1.
Look at an `addi` line: `B` shows the value of whatever register the immediate's low bits
happen to name, because the register file reads `rs2` for *every* instruction. The `ALUSrc`
mux simply ignores it. Hardware does work speculatively all the time and throws away what
it does not need.

:::example Tracing a load, wire by wire
**Problem.** With `x10 = 0x100` and memory word `0x108` holding 42, follow
`lw x5, 8(x10)` through the datapath: which value is on each important wire, and which
control signals are set?

**Plan.** Encode the instruction, then follow fetch, decode, execute, memory and write-back
in order, checking with `step(..., trace=True)`.

**Solve.**

1. **Fetch.** The instruction memory returns `0x00852283`; the PC adder produces `PC + 4`.
2. **Decode.** `opcode = 0000011` (load), `rd = 5`, `rs1 = 10`, `funct3 = 010` (word).
   The register file outputs `A = x10 = 0x100`. The immediate generator outputs 8.
3. **Control.** For a load: `ALUSrc = 1` (use the immediate), `ALUOp = 00` (add, for an
   address), `MemRead = 1`, `MemtoReg = 1`, `RegWrite = 1`, `MemWrite = 0`, `Branch = 0`.
4. **Execute.** The ALU adds `0x100 + 8 = 0x108`.
5. **Memory.** The data memory reads address `0x108`: 42.
6. **Write-back.** The `MemtoReg` mux selects memory, and at the clock edge `x5` becomes 42,
   and the PC becomes `PC + 4` (the PC mux picks `PC + 4`, since `Branch = 0`).

```python run
# ---- a tiny assembler: text -> 32-bit RV32I machine words ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}}
R_OPS = {"add": (0, 0), "sub": (0, 0x20), "and": (7, 0), "or": (6, 0), "slt": (2, 0)}
I_OPS = {"addi": 0, "andi": 7, "ori": 6, "slti": 2}

def assemble(src):
    lines, labels = [], {}
    for ln in src.splitlines():
        ln = ln.split("#")[0].strip()
        if ln.endswith(":"):
            labels[ln[:-1]] = 4 * len(lines)
        elif ln:
            lines.append(ln)
    words = []
    for pc, ln in enumerate(lines):
        op, rest = ln.split(None, 1)
        a = [t.strip() for t in rest.split(",")]
        if op in R_OPS:
            f3, f7 = R_OPS[op]
            w = f7 << 25 | REG[a[2]] << 20 | REG[a[1]] << 15 | f3 << 12 | REG[a[0]] << 7 | 0x33
        elif op in I_OPS:
            w = (int(a[2], 0) & 0xFFF) << 20 | REG[a[1]] << 15 | I_OPS[op] << 12 | REG[a[0]] << 7 | 0x13
        elif op in ("lw", "sw"):
            off, base = a[1].rstrip(")").split("(")
            imm = int(off, 0) & 0xFFF
            if op == "lw":
                w = imm << 20 | REG[base] << 15 | 2 << 12 | REG[a[0]] << 7 | 0x03
            else:
                w = (imm >> 5) << 25 | REG[a[0]] << 20 | REG[base] << 15 | 2 << 12 | (imm & 31) << 7 | 0x23
        elif op == "beq":
            imm = (labels[a[2]] - 4 * pc) & 0x1FFF
            w = ((imm >> 12) << 31 | ((imm >> 5) & 0x3F) << 25 | REG[a[1]] << 20 | REG[a[0]] << 15
                 | ((imm >> 1) & 0xF) << 8 | ((imm >> 11) & 1) << 7 | 0x63)
        else:
            raise ValueError(f"unknown instruction {op}")
        words.append(w)
    return words

# ---- the single-cycle datapath ----
M32 = 0xFFFFFFFF
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
def sext(v, bits): return v - (1 << bits) if v >> (bits - 1) & 1 else v

def imm_gen(ins):
    op = ins & 0x7F
    if op in (0x13, 0x03):                                    # I-type
        return sext(ins >> 20, 12)
    if op == 0x23:                                            # S-type
        return sext((ins >> 25) << 5 | (ins >> 7) & 0x1F, 12)
    if op == 0x63:                                            # B-type
        return sext((ins >> 31) << 12 | (ins >> 7 & 1) << 11 |
                    (ins >> 25 & 0x3F) << 5 | (ins >> 8 & 0xF) << 1, 13)
    return 0

#            ALUSrc MemtoReg RegWrite MemRead MemWrite Branch ALUOp
CONTROL = {
    0x33: dict(ALUSrc=0, MemtoReg=0, RegWrite=1, MemRead=0, MemWrite=0, Branch=0, ALUOp=0b10),  # R-type
    0x13: dict(ALUSrc=1, MemtoReg=0, RegWrite=1, MemRead=0, MemWrite=0, Branch=0, ALUOp=0b11),  # I-type ALU
    0x03: dict(ALUSrc=1, MemtoReg=1, RegWrite=1, MemRead=1, MemWrite=0, Branch=0, ALUOp=0b00),  # lw
    0x23: dict(ALUSrc=1, MemtoReg=0, RegWrite=0, MemRead=0, MemWrite=1, Branch=0, ALUOp=0b00),  # sw
    0x63: dict(ALUSrc=0, MemtoReg=0, RegWrite=0, MemRead=0, MemWrite=0, Branch=1, ALUOp=0b01),  # beq
}

def alu_control(aluop, funct3, funct7):
    if aluop == 0b00: return "add"                 # address calculation
    if aluop == 0b01: return "sub"                 # beq compares by subtracting
    if aluop == 0b10 and funct3 == 0 and funct7 == 0x20: return "sub"
    return {0: "add", 7: "and", 6: "or", 2: "slt"}[funct3]   # R-type and I-type

ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "and": lambda a, b: a & b,
       "or": lambda a, b: a | b, "slt": lambda a, b: int(signed(a) < signed(b))}

def step(pc, regs, imem, dmem, trace=False):
    ins = imem[pc // 4]                                       # fetch
    opcode, rd = ins & 0x7F, ins >> 7 & 31                    # decode
    funct3, rs1, rs2, funct7 = ins >> 12 & 7, ins >> 15 & 31, ins >> 20 & 31, ins >> 25
    c = CONTROL[opcode]
    a, b = regs[rs1], regs[rs2]                               # register file read
    imm = imm_gen(ins)
    op = alu_control(c["ALUOp"], funct3, funct7)
    result = ALU[op](a, imm & M32 if c["ALUSrc"] else b) & M32   # execute
    zero = result == 0
    mem_out = dmem.get(result, 0) if c["MemRead"] else None      # memory
    if c["MemWrite"]:
        dmem[result] = b
    wb = mem_out if c["MemtoReg"] else result                    # write back
    if c["RegWrite"] and rd != 0:
        regs[rd] = wb
    next_pc = pc + imm if c["Branch"] and zero else pc + 4
    if trace:
        print(f"pc={pc:3} {ins:08x} op={op:3} A={signed(a):5} B={signed(b):5} imm={imm:4} "
              f"ALU={signed(result):6} " + " ".join(k for k, v in c.items() if v and k != "ALUOp"))
    return next_pc

def run(src, regs=None, dmem=None, trace=False, max_steps=10_000):
    imem = assemble(src)
    r = [0] * 32
    for name, v in (regs or {}).items():
        r[REG[name]] = v & M32
    dmem, pc, n = dict(dmem or {}), 0, 0
    while pc < 4 * len(imem):
        pc = step(pc, r, imem, dmem, trace)
        n += 1
        assert n < max_steps, "too many steps"
    return r, dmem, n

word = assemble("lw x5, 8(x10)")[0]
print(f"instruction word: {word:#010x}")
regs = [0] * 32
regs[10] = 0x100
dmem = {0x108: 42}
next_pc = step(0, regs, [word], dmem, trace=True)
print("x5 =", regs[5], "  next pc =", next_pc)
```

**Check.** The trace shows `op=add`, `A=256` (0x100), `imm=8`, `ALU=264` (0x108), and the
signals `ALUSrc MemtoReg RegWrite MemRead`; afterwards `x5 = 42` and the next PC is 4.
A load uses every major part of the datapath: instruction memory, register read, ALU, data
memory and register write. Keep that in mind for the timing section.
:::

## The control unit

The **control unit** is a combinational circuit that reads the opcode and produces the
control signals. Because RISC-V has few instruction kinds, its truth table is short. This
is the table used by the model above (1 = asserted; `X` means "don't care": the value does
not matter, because whatever it selects is not used):

| Instruction | ALUSrc | MemtoReg | RegWrite | MemRead | MemWrite | Branch | ALUOp |
|---|---|---|---|---|---|---|---|
| R-type (`0110011`) | 0 | 0 | 1 | 0 | 0 | 0 | 10 |
| I-type ALU (`0010011`) | 1 | 0 | 1 | 0 | 0 | 0 | 11 |
| `lw` (`0000011`) | 1 | 1 | 1 | 1 | 0 | 0 | 00 |
| `sw` (`0100011`) | 1 | X | 0 | 0 | 1 | 0 | 00 |
| `beq` (`1100011`) | 0 | X | 0 | 0 | 0 | 1 | 01 |

Don't-cares are useful to a hardware designer: they leave the logic minimiser free to choose
whichever value makes the circuit smallest. (The model sets them to 0 for simplicity.)
But `RegWrite` and `MemWrite` are *never* don't-cares: a stray write corrupts state.

Control is split in two levels. The main control produces a 2-bit **`ALUOp`** that says
only what *kind* of operation is needed: `00` means "add" (an address for a load or store),
`01` means "subtract" (a comparison for a branch), and `10` or `11` mean "look at the
function fields". A small second unit, **ALU control**, combines `ALUOp` with `funct3` and
`funct7` to pick the exact ALU operation. Splitting control this way keeps both circuits
small, and is a pattern you will see again: decode the coarse information once, then refine.

:::note Why I-type gets its own ALUOp
`add` and `sub` share `funct3 = 000` and differ only in bit 30 (inside `funct7`). In an
`addi`, bits 31-20 are the immediate, so bit 30 is a bit of the *immediate*: `addi x5, x5, -1`
has it set. If ALU control looked at bit 30 for an `addi`, it would subtract. So the I-type
arithmetic instructions use their own `ALUOp` value telling ALU control to ignore bit 30
(except for the shifts, where `srai` really does use it to differ from `srli`). The
textbook's simplified datapath supports only R-type, `lw`, `sw` and `beq`, so it does not
meet this problem; real decoders must.
:::

## Timing: how fast can a single-cycle processor go?

In a **single-cycle** design, every instruction completes in one clock cycle, so the clock
period must fit the *slowest* instruction. Suppose the components have these delays (typical
textbook figures, chosen to make the arithmetic easy; muxes, the immediate generator and the
control unit are fast enough to ignore):

| Component | Delay |
|---|---|
| Instruction memory | 200 ps |
| Register file read | 100 ps |
| ALU | 200 ps |
| Data memory | 200 ps |
| Register file write (setup) | 100 ps |

Each instruction class uses a different chain of units:

| Class | Units on its path | Total |
|---|---|---|
| R-type / I-type | instr mem + reg read + ALU + reg write | 600 ps |
| `lw` | instr mem + reg read + ALU + data mem + reg write | 800 ps |
| `sw` | instr mem + reg read + ALU + data mem | 700 ps |
| `beq` | instr mem + reg read + ALU (the PC mux) | 500 ps |

The load is the critical path, so the clock period is 800 ps (1.25 GHz), and *every*
instruction takes 800 ps, even a branch that is finished after 500. That waste is the
fundamental problem with the single-cycle design. It gets worse as instructions get
richer: a floating-point divide might need 20 ns, and the clock would have to slow down
to match it for every instruction.

:::example Is a single-cycle design worth fixing?
**Problem.** A program's instruction mix is 25% loads, 10% stores, 50% ALU instructions
and 15% branches. Using the delays above, compare three designs: (a) single-cycle;
(b) an imaginary single-cycle design whose clock period could change for each instruction;
(c) a **multi-cycle** design that splits execution into steps of one unit each, with a
200 ps clock (the slowest single unit), where a load takes 5 cycles, a store and an ALU
instruction 4, and a branch 3.

**Plan.** Average time per instruction = sum over classes of (fraction × time for that
class).

**Solve.**

```python run
mix = {"lw": 0.25, "sw": 0.10, "alu": 0.50, "beq": 0.15}
latency = {"lw": 800, "sw": 700, "alu": 600, "beq": 500}   # ps, single-cycle paths
cycles = {"lw": 5, "sw": 4, "alu": 4, "beq": 3}            # multi-cycle steps

single = max(latency.values())
variable = sum(f * latency[k] for k, f in mix.items())
cpi = sum(f * cycles[k] for k, f in mix.items())
multi = cpi * 200
print(f"(a) single-cycle : {single:6.1f} ps per instruction")
print(f"(b) variable clock: {variable:6.1f} ps   ({single / variable:.2f}x faster than a)")
print(f"(c) multi-cycle   : CPI = {cpi:.2f}, {multi:6.1f} ps   ({single / multi:.2f}x of a)")
```

1. (a) Every instruction takes 800 ps.
2. (b) $0.25 \cdot 800 + 0.10 \cdot 700 + 0.50 \cdot 600 + 0.15 \cdot 500 = 645$ ps,
   about 1.24 times faster, but no real clock can change its period every cycle.
3. (c) The average **CPI** (cycles per instruction) is
   $0.25 \cdot 5 + 0.10 \cdot 4 + 0.50 \cdot 4 + 0.15 \cdot 3 = 4.1$, so 820 ps per
   instruction: slightly *slower* than (a).

**Check.** The multi-cycle design loses because an ALU instruction needs 4 steps of
200 ps = 800 ps although its real work takes 600 ps: the register-write step uses only half
its cycle. Real multi-cycle designs also pay a small overhead for the extra registers
between steps, which makes things worse still. Splitting an instruction into steps helps only
if the steps can *overlap*: while one instruction uses the ALU, the next could already be
fetched. That is **pipelining**, the subject of the next lesson, and it promises close to
one instruction per 200 ps cycle, four times faster than (a).
:::

:::warning Common mistakes
1. **Thinking the processor "decides" what to compute.** All units compute all the time;
   muxes and write-enable signals decide which results are kept. An `addi` still reads a
   register through the `rs2` port; it just ignores the value.
2. **Treating don't-cares as safe for writes.** `MemtoReg` can be X for a store because
   nothing is written to a register. `RegWrite` and `MemWrite` must always be exact.
3. **Forgetting the branch condition is two signals.** The PC takes the target only when
   `Branch` (this is a branch) *and* `zero` (the registers were equal) are both 1.
   Using `zero` alone would make every ALU instruction with a zero result jump.
4. **Reading bit 30 for `addi`.** Bit 30 of an I-type instruction belongs to the immediate;
   ALU control must ignore it except for shifts.
5. **Using the average path for the clock period.** A single-cycle clock must cover the
   *longest* path (the critical path), not the typical one.
6. **Confusing the branch adder with the ALU.** The ALU is busy comparing the registers, so
   the target `PC + imm` needs its own adder.
:::

:::quiz Quick check
- q: "Which control signals are 1 for `sw x5, 8(x10)` in the single-cycle datapath? Select all that apply."
  type: multi
  options: ["`ALUSrc`", "`MemWrite`", "`RegWrite`", "`MemRead`"]
  answer: [A, B]
  solution: |
    1. The address is `x10 + 8`, so the ALU's second input is the immediate: `ALUSrc = 1`. A is right.
    2. A store writes data memory: `MemWrite = 1`. B is right.
    3. A store writes no register, so `RegWrite = 0`: C is wrong, and setting it would corrupt `rd`'s bit positions, which here hold part of the immediate.
    4. A store does not read memory: `MemRead = 0`. D is wrong.
- q: "In the single-cycle design with the delays in this lesson, why is the clock period 800 ps?"
  options: ["Because the average instruction takes 800 ps", "Because the load instruction's path, the longest, takes 800 ps", "Because there are 5 steps of 160 ps", "Because the ALU takes 800 ps"]
  answer: B
  solution: |
    1. Every instruction must finish in one cycle, so the period must cover the slowest instruction.
    2. A load passes through instruction memory, register read, ALU, data memory and register write: 200 + 100 + 200 + 200 + 100 = 800 ps.
    3. A is wrong: the average for a typical mix is about 645 ps. C invents equal steps. D: the ALU takes 200 ps.
- q: "Why can the register file start reading before the control unit has decoded the opcode?"
  options: ["Because RISC-V keeps `rs1` and `rs2` at the same bit positions in every format that has them", "Because the register file is a state element", "Because the control unit is slower than the register file", "Because every instruction uses both source registers"]
  answer: A
  solution: |
    1. The register numbers sit at bits 19-15 and 24-20 whenever they exist, so they can be wired straight to the read ports.
    2. If an instruction does not need a register value, it is read anyway and ignored. That is why D is wrong: many instructions do not use `rs2`.
    3. B is true of the register file but does not explain the early read; C is not the reason either.
- q: "For `beq x6, x7, L`, the PC mux selects the branch target when:"
  options: ["`Branch = 1`", "the ALU's `zero` output is 1", "`Branch = 1` and `zero = 1`", "`Branch = 1` or `zero = 1`"]
  answer: C
  solution: |
    1. The ALU computes `x6 - x7`; `zero = 1` means the registers are equal.
    2. The target is taken only if this is a branch *and* the condition holds: `PCSrc = Branch AND zero`.
    3. A would always branch; B would make an ALU instruction with a zero result jump; D combines both errors.
:::

## Exercises

:::exercise [easy] Instruction latencies
Write `latency(kind, delays)` that returns the single-cycle path delay of an instruction
class `"alu"`, `"lw"`, `"sw"` or `"beq"`, given a dictionary of unit delays with keys
`"imem"`, `"regread"`, `"alu"`, `"dmem"`, `"regwrite"`. Use the units listed in this lesson
for each class.

```python starter
def latency(kind, delays):
    # your code here
    pass
```

```python tests
d = {"imem": 200, "regread": 100, "alu": 200, "dmem": 200, "regwrite": 100}
assert latency("alu", d) == 600, latency("alu", d)
assert latency("lw", d) == 800
assert latency("sw", d) == 700
assert latency("beq", d) == 500
d2 = {"imem": 250, "regread": 150, "alu": 180, "dmem": 300, "regwrite": 50}
assert latency("lw", d2) == 930
assert latency("beq", d2) == 580
assert max(latency(k, d2) for k in ("alu", "lw", "sw", "beq")) == 930, "clock period"
```

:::solution
```python
PATHS = {
    "alu": ["imem", "regread", "alu", "regwrite"],
    "lw":  ["imem", "regread", "alu", "dmem", "regwrite"],
    "sw":  ["imem", "regread", "alu", "dmem"],
    "beq": ["imem", "regread", "alu"],
}

def latency(kind, delays):
    return sum(delays[u] for u in PATHS[kind])
```
Storing each class's path as data, rather than writing four formulas, makes the next step
trivial: the single-cycle clock period is `max(latency(k, d) for k in PATHS)`. Notice that
the order of units in the path does not matter for the sum, but it does in real hardware:
each unit cannot start until its inputs arrive, which is what makes the delays add up.
:::
:::

:::exercise [easy] Fill in the control table
The dictionary below has the control rows for R-type and `lw`. Add the rows for `sw`
(opcode `0x23`) and `beq` (opcode `0x63`). Use `None` for a don't-care.

```python starter
CONTROL = {
    0x33: dict(ALUSrc=0, MemtoReg=0, RegWrite=1, MemRead=0, MemWrite=0, Branch=0, ALUOp=0b10),
    0x03: dict(ALUSrc=1, MemtoReg=1, RegWrite=1, MemRead=1, MemWrite=0, Branch=0, ALUOp=0b00),
    # add sw (0x23) and beq (0x63)
}
```

```python tests
want = {
    0x23: dict(ALUSrc=1, MemtoReg=None, RegWrite=0, MemRead=0, MemWrite=1, Branch=0, ALUOp=0b00),
    0x63: dict(ALUSrc=0, MemtoReg=None, RegWrite=0, MemRead=0, MemWrite=0, Branch=1, ALUOp=0b01),
}
for opc, row in want.items():
    assert opc in CONTROL, f"missing row for opcode {opc:#x}"
    for sig, v in row.items():
        got = CONTROL[opc].get(sig, "missing")
        if v is None:
            continue                     # don't-care: any value is acceptable
        assert got == v, f"opcode {opc:#x}: {sig} should be {v}, got {got}"
```

:::solution
```python
CONTROL = {
    0x33: dict(ALUSrc=0, MemtoReg=0, RegWrite=1, MemRead=0, MemWrite=0, Branch=0, ALUOp=0b10),
    0x03: dict(ALUSrc=1, MemtoReg=1, RegWrite=1, MemRead=1, MemWrite=0, Branch=0, ALUOp=0b00),
    0x23: dict(ALUSrc=1, MemtoReg=None, RegWrite=0, MemRead=0, MemWrite=1, Branch=0, ALUOp=0b00),
    0x63: dict(ALUSrc=0, MemtoReg=None, RegWrite=0, MemRead=0, MemWrite=0, Branch=1, ALUOp=0b01),
}
```
A store computes `rs1 + imm` (so `ALUSrc = 1` and `ALUOp = 00`, add), writes memory and
nothing else. A branch compares two registers (so `ALUSrc = 0` and `ALUOp = 01`, subtract)
and sets `Branch`. Neither writes a register, so `MemtoReg` does not matter for either.
:::
:::

:::exercise [medium] The immediate generator
Write `imm_gen(ins)` returning the sign-extended immediate of a 32-bit instruction word:
I-type (opcodes `0x13` and `0x03`), S-type (`0x23`) and B-type (`0x63`). Return 0 for any
other opcode. The field layouts are in the diagram in this lesson.

```python starter
def imm_gen(ins):
    op = ins & 0x7F
    # your code here
    return 0
```

```python tests
cases = {
    0xFFF10093: -1,       # addi x1, x2, -1
    0x7FF10093: 2047,     # addi x1, x2, 2047
    0x80032283: -2048,    # lw x5, -2048(x6)
    0x00512623: 12,       # sw x5, 12(x2)
    0xFE742E23: -4,       # sw x7, -4(x8)
    0x8010A023: -2048,    # sw x1, -2048(x1)
    0xFE208CE3: -8,       # beq x1, x2, -8
    0x7E208FE3: 4094,     # beq x1, x2, 4094
    0x80208063: -4096,    # beq x1, x2, -4096
    0x002080E3: 2048,     # beq x1, x2, 2048  (bit 11 lives in bit 7)
    0x00208863: 16,       # beq x1, x2, 16
    0x003100B3: 0,        # add x1, x2, x3: no immediate
}
for w, want in cases.items():
    got = imm_gen(w)
    assert got == want, f"{w:#010x}: expected {want}, got {got}"
```

:::hint
Write a helper `sext(v, bits)` that turns a `bits`-wide field into a signed number: if its
top bit is 1, subtract `1 << bits`. For B-type, build the 13-bit value from four pieces:
bit 31 gives bit 12, bit 7 gives bit 11, bits 30-25 give bits 10-5, bits 11-8 give bits
4-1, and bit 0 is always 0.
:::

:::solution
```python
def sext(v, bits):
    return v - (1 << bits) if v >> (bits - 1) & 1 else v

def imm_gen(ins):
    op = ins & 0x7F
    if op in (0x13, 0x03):                                   # I-type
        return sext(ins >> 20, 12)
    if op == 0x23:                                           # S-type
        return sext((ins >> 25) << 5 | (ins >> 7) & 0x1F, 12)
    if op == 0x63:                                           # B-type
        return sext((ins >> 31) << 12 | (ins >> 7 & 1) << 11 |
                    (ins >> 25 & 0x3F) << 5 | (ins >> 8 & 0xF) << 1, 13)
    return 0
```
In hardware each of these cases is just wiring: bits are routed to positions, and bit 31 is
copied into every higher position for sign extension. A 4-input mux controlled by the opcode
picks the right wiring. The test with offset 2048 catches the most common bug, forgetting
that B-type bit 11 comes from instruction bit 7.
:::
:::

:::exercise [medium] ALU control, shifts included
Extend ALU control to more operations. Write `alu_control(aluop, funct3, funct7)`
returning one of `"add"`, `"sub"`, `"sll"`, `"slt"`, `"sltu"`, `"xor"`, `"srl"`, `"sra"`,
`"or"`, `"and"`. `aluop` is `0b00` (add), `0b01` (sub), `0b10` (R-type) or `0b11` (I-type
arithmetic). The `funct3` codes are: 0 add/sub, 1 sll, 2 slt, 3 sltu, 4 xor, 5 srl/sra,
6 or, 7 and. In R-type, `funct7 = 0x20` selects `sub` (with funct3 0) or `sra` (with 5).
In I-type, `funct7` is part of the immediate, except that for shifts (`slli`, `srli`,
`srai`) the top 7 bits really are a `funct7`.

```python starter
def alu_control(aluop, funct3, funct7):
    # your code here
    pass
```

```python tests
assert alu_control(0b00, 2, 0) == "add", "lw/sw add"
assert alu_control(0b01, 0, 0) == "sub", "beq subtracts"
R = {(0, 0): "add", (0, 0x20): "sub", (1, 0): "sll", (2, 0): "slt", (3, 0): "sltu",
     (4, 0): "xor", (5, 0): "srl", (5, 0x20): "sra", (6, 0): "or", (7, 0): "and"}
for (f3, f7), want in R.items():
    got = alu_control(0b10, f3, f7)
    assert got == want, f"R-type funct3={f3} funct7={f7:#x}: expected {want}, got {got}"
assert alu_control(0b11, 0, 0x7F) == "add", "addi with a negative immediate must still add"
assert alu_control(0b11, 0, 0x20) == "add", "addi: bit 30 is part of the immediate"
assert alu_control(0b11, 5, 0x20) == "sra", "srai"
assert alu_control(0b11, 5, 0x00) == "srl", "srli"
assert alu_control(0b11, 7, 0x7F) == "and", "andi with a negative immediate"
assert alu_control(0b11, 4, 0x55) == "xor"
```

:::solution
```python
def alu_control(aluop, funct3, funct7):
    if aluop == 0b00:
        return "add"
    if aluop == 0b01:
        return "sub"
    base = {0: "add", 1: "sll", 2: "slt", 3: "sltu", 4: "xor",
            5: "srl", 6: "or", 7: "and"}[funct3]
    alt = funct7 == 0x20
    if funct3 == 5 and alt:
        return "sra"                       # R-type sra and I-type srai
    if funct3 == 0 and alt and aluop == 0b10:
        return "sub"                       # only R-type: in addi bit 30 is immediate
    return base
```
The asymmetry is the whole point: for `funct3 = 5` the top bits mean the same thing in
R-type and I-type (`srai` is encoded with `funct7 = 0x20`), but for `funct3 = 0` they are
`funct7` only in R-type. In real hardware the check is on a single bit (instruction bit 30),
gated by whether this is R-type or a shift.
:::
:::

:::exercise [hard] Add `jal` and `lui` to the datapath
The datapath below (the model from this lesson, without the assembler) supports R-type,
`addi`-style I-type, `lw`, `sw` and `beq`. Extend it to support:

* `lui rd, imm20` (opcode `0x37`, U-type): `rd = imm20 << 12`. The immediate is bits 31-12
  of the instruction, already in place.
* `jal rd, label` (opcode `0x6F`, J-type): `rd = PC + 4`, then `PC = PC + imm`. The
  J-type immediate is 21 bits with bit 0 always 0: instruction bit 31 is imm[20], bits
  30-21 are imm[10:1], bit 20 is imm[11], bits 19-12 are imm[19:12].

The tests assemble programs with these instructions and run them with your `step`.

```python starter
# ---- the single-cycle datapath ----
M32 = 0xFFFFFFFF
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
def sext(v, bits): return v - (1 << bits) if v >> (bits - 1) & 1 else v

def imm_gen(ins):
    op = ins & 0x7F
    if op in (0x13, 0x03):                                    # I-type
        return sext(ins >> 20, 12)
    if op == 0x23:                                            # S-type
        return sext((ins >> 25) << 5 | (ins >> 7) & 0x1F, 12)
    if op == 0x63:                                            # B-type
        return sext((ins >> 31) << 12 | (ins >> 7 & 1) << 11 |
                    (ins >> 25 & 0x3F) << 5 | (ins >> 8 & 0xF) << 1, 13)
    return 0

#            ALUSrc MemtoReg RegWrite MemRead MemWrite Branch ALUOp
CONTROL = {
    0x33: dict(ALUSrc=0, MemtoReg=0, RegWrite=1, MemRead=0, MemWrite=0, Branch=0, ALUOp=0b10),  # R-type
    0x13: dict(ALUSrc=1, MemtoReg=0, RegWrite=1, MemRead=0, MemWrite=0, Branch=0, ALUOp=0b11),  # I-type ALU
    0x03: dict(ALUSrc=1, MemtoReg=1, RegWrite=1, MemRead=1, MemWrite=0, Branch=0, ALUOp=0b00),  # lw
    0x23: dict(ALUSrc=1, MemtoReg=0, RegWrite=0, MemRead=0, MemWrite=1, Branch=0, ALUOp=0b00),  # sw
    0x63: dict(ALUSrc=0, MemtoReg=0, RegWrite=0, MemRead=0, MemWrite=0, Branch=1, ALUOp=0b01),  # beq
}

def alu_control(aluop, funct3, funct7):
    if aluop == 0b00: return "add"                 # address calculation
    if aluop == 0b01: return "sub"                 # beq compares by subtracting
    if aluop == 0b10 and funct3 == 0 and funct7 == 0x20: return "sub"
    return {0: "add", 7: "and", 6: "or", 2: "slt"}[funct3]   # R-type and I-type

ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "and": lambda a, b: a & b,
       "or": lambda a, b: a | b, "slt": lambda a, b: int(signed(a) < signed(b))}

def step(pc, regs, imem, dmem, trace=False):
    ins = imem[pc // 4]                                       # fetch
    opcode, rd = ins & 0x7F, ins >> 7 & 31                    # decode
    funct3, rs1, rs2, funct7 = ins >> 12 & 7, ins >> 15 & 31, ins >> 20 & 31, ins >> 25
    c = CONTROL[opcode]
    a, b = regs[rs1], regs[rs2]                               # register file read
    imm = imm_gen(ins)
    op = alu_control(c["ALUOp"], funct3, funct7)
    result = ALU[op](a, imm & M32 if c["ALUSrc"] else b) & M32   # execute
    zero = result == 0
    mem_out = dmem.get(result, 0) if c["MemRead"] else None      # memory
    if c["MemWrite"]:
        dmem[result] = b
    wb = mem_out if c["MemtoReg"] else result                    # write back
    if c["RegWrite"] and rd != 0:
        regs[rd] = wb
    next_pc = pc + imm if c["Branch"] and zero else pc + 4
    if trace:
        print(f"pc={pc:3} {ins:08x} op={op:3} A={signed(a):5} B={signed(b):5} imm={imm:4} "
              f"ALU={signed(result):6} " + " ".join(k for k, v in c.items() if v and k != "ALUOp"))
    return next_pc
```

```python tests
# ---- test harness: an assembler that also knows jal and lui ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REGN = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}}
def assemble2(src):
    lines, labels = [], {}
    for ln in src.splitlines():
        ln = ln.split("#")[0].strip()
        if ln.endswith(":"): labels[ln[:-1]] = 4 * len(lines)
        elif ln: lines.append(ln)
    out = []
    for i, ln in enumerate(lines):
        op, rest = ln.split(None, 1)
        a = [t.strip() for t in rest.split(",")]
        R = lambda k: REGN[a[k]]
        if op in ("add", "sub", "and", "or", "slt"):
            f3, f7 = {"add": (0, 0), "sub": (0, 32), "and": (7, 0), "or": (6, 0), "slt": (2, 0)}[op]
            w = f7 << 25 | R(2) << 20 | R(1) << 15 | f3 << 12 | R(0) << 7 | 0x33
        elif op == "addi":
            w = (int(a[2], 0) & 0xFFF) << 20 | R(1) << 15 | R(0) << 7 | 0x13
        elif op in ("lw", "sw"):
            off, base = a[1].rstrip(")").split("(")
            imm, b_ = int(off, 0) & 0xFFF, REGN[base]
            w = (imm << 20 | b_ << 15 | 2 << 12 | R(0) << 7 | 0x03 if op == "lw" else
                 (imm >> 5) << 25 | R(0) << 20 | b_ << 15 | 2 << 12 | (imm & 31) << 7 | 0x23)
        elif op == "beq":
            imm = (labels[a[2]] - 4 * i) & 0x1FFF
            w = ((imm >> 12) << 31 | (imm >> 5 & 63) << 25 | R(1) << 20 | R(0) << 15
                 | (imm >> 1 & 15) << 8 | (imm >> 11 & 1) << 7 | 0x63)
        elif op == "jal":
            imm = (labels[a[1]] - 4 * i) & 0x1FFFFF
            w = ((imm >> 20) << 31 | (imm >> 1 & 0x3FF) << 21 | (imm >> 11 & 1) << 20
                 | (imm >> 12 & 0xFF) << 12 | R(0) << 7 | 0x6F)
        elif op == "lui":
            w = (int(a[1], 0) & 0xFFFFF) << 12 | R(0) << 7 | 0x37
        out.append(w)
    return out

def run2(src, regs=None, dmem=None):
    imem, r, dmem, pc, n = assemble2(src), [0] * 32, dict(dmem or {}), 0, 0
    for k, v in (regs or {}).items(): r[REGN[k]] = v & 0xFFFFFFFF
    while pc < 4 * len(imem):
        pc = step(pc, r, imem, dmem)
        n += 1
        assert n < 10_000, "too many steps"
    return r, dmem

r, _ = run2("lui x5, 0x12345\naddi x5, x5, 0x678")
assert r[5] == 0x12345678, f"lui+addi: got {r[5]:#x}"
r, _ = run2("lui x6, 0xFFFFF")
assert r[6] == 0xFFFFF000, f"lui with top bit set: got {r[6]:#x}"
r, _ = run2("""
    jal  x1, f
    addi x6, x0, 1        # skipped by the jump
f:
    addi x7, x0, 2
""")
assert r[1] == 4, f"jal should put pc+4 = 4 in x1, got {r[1]}"
assert r[6] == 0 and r[7] == 2, "jal should skip one instruction"
r, _ = run2("""
    addi x5, x0, 0
    addi x6, x0, 5
loop:
    beq  x6, x0, done
    addi x5, x5, 3
    addi x6, x6, -1
    jal  x0, loop         # backward jump, link discarded
done:
""")
assert r[5] == 15 and r[0] == 0, f"loop with jal: x5 = {r[5]}"
r, m = run2("""
    lw   x5, 0(x10)
    sw   x5, 4(x10)
    sub  x6, x5, x10
""", regs={"x10": 0x100}, dmem={0x100: 77})
assert m[0x104] == 77 and r[6] == (77 - 0x100) & 0xFFFFFFFF, "old instructions must still work"
```

:::hint
Three changes. (1) `imm_gen` needs U and J cases. (2) The value written to the register
file now has four possible sources: the ALU result, memory, `PC + 4` (for `jal`) and the
immediate (for `lui`). Replace the two-way `MemtoReg` with a four-way choice. (3) The PC
mux must take `PC + imm` for `jal` unconditionally: add a `Jump` signal and make the
condition `Jump or (Branch and zero)`.
:::

:::solution
```python
M32 = 0xFFFFFFFF
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
def sext(v, bits): return v - (1 << bits) if v >> (bits - 1) & 1 else v

def imm_gen(ins):
    op = ins & 0x7F
    if op in (0x13, 0x03):
        return sext(ins >> 20, 12)
    if op == 0x23:
        return sext((ins >> 25) << 5 | (ins >> 7) & 0x1F, 12)
    if op == 0x63:
        return sext((ins >> 31) << 12 | (ins >> 7 & 1) << 11 |
                    (ins >> 25 & 0x3F) << 5 | (ins >> 8 & 0xF) << 1, 13)
    if op == 0x37:                                            # U-type: upper 20 bits
        return signed(ins & 0xFFFFF000)
    if op == 0x6F:                                            # J-type
        return sext((ins >> 31) << 20 | (ins >> 12 & 0xFF) << 12 |
                    (ins >> 20 & 1) << 11 | (ins >> 21 & 0x3FF) << 1, 21)
    return 0

# WB chooses what is written to rd: ALU result, memory, PC+4 or the immediate
CONTROL = {
    0x33: dict(ALUSrc=0, WB="alu", RegWrite=1, MemRead=0, MemWrite=0, Branch=0, Jump=0, ALUOp=0b10),
    0x13: dict(ALUSrc=1, WB="alu", RegWrite=1, MemRead=0, MemWrite=0, Branch=0, Jump=0, ALUOp=0b11),
    0x03: dict(ALUSrc=1, WB="mem", RegWrite=1, MemRead=1, MemWrite=0, Branch=0, Jump=0, ALUOp=0b00),
    0x23: dict(ALUSrc=1, WB="alu", RegWrite=0, MemRead=0, MemWrite=1, Branch=0, Jump=0, ALUOp=0b00),
    0x63: dict(ALUSrc=0, WB="alu", RegWrite=0, MemRead=0, MemWrite=0, Branch=1, Jump=0, ALUOp=0b01),
    0x6F: dict(ALUSrc=0, WB="pc4", RegWrite=1, MemRead=0, MemWrite=0, Branch=0, Jump=1, ALUOp=0b00),
    0x37: dict(ALUSrc=1, WB="imm", RegWrite=1, MemRead=0, MemWrite=0, Branch=0, Jump=0, ALUOp=0b00),
}

def alu_control(aluop, funct3, funct7):
    if aluop == 0b00: return "add"
    if aluop == 0b01: return "sub"
    if aluop == 0b10 and funct3 == 0 and funct7 == 0x20: return "sub"
    return {0: "add", 7: "and", 6: "or", 2: "slt"}[funct3]

ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "and": lambda a, b: a & b,
       "or": lambda a, b: a | b, "slt": lambda a, b: int(signed(a) < signed(b))}

def step(pc, regs, imem, dmem):
    ins = imem[pc // 4]
    opcode, rd = ins & 0x7F, ins >> 7 & 31
    funct3, rs1, rs2, funct7 = ins >> 12 & 7, ins >> 15 & 31, ins >> 20 & 31, ins >> 25
    c = CONTROL[opcode]
    a, b = regs[rs1], regs[rs2]
    imm = imm_gen(ins)
    op = alu_control(c["ALUOp"], funct3, funct7)
    result = ALU[op](a, imm & M32 if c["ALUSrc"] else b) & M32
    zero = result == 0
    mem_out = dmem.get(result, 0) if c["MemRead"] else None
    if c["MemWrite"]:
        dmem[result] = b
    wb = {"alu": result, "mem": mem_out, "pc4": pc + 4, "imm": imm & M32}[c["WB"]]
    if c["RegWrite"] and rd != 0:
        regs[rd] = wb
    taken = c["Jump"] or (c["Branch"] and zero)
    return pc + imm if taken else pc + 4
```
The changes mirror real hardware: the write-back mux grows from two inputs to four (the
`WB` field is its select signal), the immediate generator gains two wirings, and one OR
gate is added in front of the PC mux so that `jal` jumps unconditionally. The ALU is not
needed by either new instruction; its output is computed and ignored. Real RISC-V cores
also implement `auipc` (`rd = PC + imm`), which needs the ALU's first input to be selectable
between `rs1` and the PC: one more mux. And `jalr` needs the target to come from the ALU
(`rs1 + imm`), not from the branch adder.
:::
:::

:::exercise [hard] Find the critical path
A circuit is a directed acyclic graph whose nodes are units with delays. Write
`critical_path(delay, edges, start, end)` returning `(total, path)`: the largest total
delay of any path from `start` to `end` (summing the delays of all nodes on it, both ends
included) and that path as a list of node names. `edges` is a list of `(from, to)` pairs.
You may assume at least one path exists.

```python starter
def critical_path(delay, edges, start, end):
    # your code here
    pass
```

```python tests
delay = {"pc": 0, "imem": 200, "regs": 100, "immgen": 30, "mux": 20, "alu": 200,
         "dmem": 200, "wbmux": 20, "regw": 100, "add4": 70, "addbr": 70, "pcmux": 20,
         "ctrl": 50, "and": 10}
edges = [("pc", "imem"), ("pc", "add4"), ("pc", "addbr"), ("imem", "regs"),
         ("imem", "immgen"), ("imem", "ctrl"), ("immgen", "mux"), ("regs", "mux"),
         ("ctrl", "mux"), ("mux", "alu"), ("regs", "alu"), ("immgen", "addbr"),
         ("alu", "dmem"), ("alu", "wbmux"), ("dmem", "wbmux"), ("ctrl", "wbmux"),
         ("wbmux", "regw"), ("alu", "and"), ("ctrl", "and"), ("and", "pcmux"),
         ("add4", "pcmux"), ("addbr", "pcmux"), ("pcmux", "pc2")]
delay["pc2"] = 0
t, p = critical_path(delay, edges, "pc", "regw")
assert t == 840 and p == ["pc", "imem", "regs", "mux", "alu", "dmem", "wbmux", "regw"], (t, p)
t, p = critical_path(delay, edges, "pc", "pc2")
assert t == 550 and p == ["pc", "imem", "regs", "mux", "alu", "and", "pcmux", "pc2"], (t, p)
t, p = critical_path({"a": 1, "b": 5, "c": 2, "d": 1}, [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")], "a", "d")
assert (t, p) == (7, ["a", "b", "d"]), (t, p)
assert critical_path({"x": 3}, [], "x", "x") == (3, ["x"])
```

:::hint
Let `best(n)` be the longest delay from `n` to `end`, including both. Then
`best(end) = delay[end]`, and for any other node `best(n) = delay[n] + max(best(m))` over
the successors `m` of `n` that can reach `end`. Memoise it (a dictionary of answers) so
each node is computed once, and remember which successor gave the maximum to rebuild the
path.
:::

:::solution
```python
def critical_path(delay, edges, start, end):
    succ = {}
    for a, b in edges:
        succ.setdefault(a, []).append(b)
    memo = {}

    def best(n):                     # (delay from n to end, next node) or None
        if n in memo:
            return memo[n]
        if n == end:
            memo[n] = (delay[n], None)
            return memo[n]
        options = [(best(m)[0], m) for m in succ.get(n, []) if best(m) is not None]
        memo[n] = (delay[n] + max(options)[0], max(options)[1]) if options else None
        return memo[n]

    total = best(start)[0]
    path, n = [start], start
    while n != end:
        n = memo[n][1]
        path.append(n)
    return total, path
```
This is the **longest path in a DAG**, computed with memoised recursion in time linear in the
number of edges (longest paths are hard in general graphs, but easy without cycles). Static
timing analysis tools used by chip designers do this, on millions of gates, with each gate's
delay depending on its load. With these delays the load path through data memory is critical
at 840 ps; the next PC is ready after only 550 ps. Notice the control unit (50 ps) runs in
parallel with the register read (100 ps), so it is not on the critical path: another reward
for fixed register positions.
:::
:::

:::summary
- A datapath is combinational logic (ALU, adders, muxes, immediate generator) between state elements (PC, register file, memories) that update on the clock edge.
- The clock period must cover the critical path: the slowest route from one state element through logic to the next.
- Fixed positions of `rs1`, `rs2` and `rd` let the register file read before decoding finishes; unused values are ignored by muxes.
- The control unit maps the opcode to signals (`ALUSrc`, `MemtoReg`, `RegWrite`, `MemRead`, `MemWrite`, `Branch`, `ALUOp`); ALU control refines `ALUOp` with `funct3`/`funct7`.
- A branch is taken when `Branch AND zero`; its target comes from a separate adder.
- In a single-cycle design every instruction takes as long as the slowest (a load), which wastes time; a multi-cycle design with unbalanced steps does not fix this. Overlapping the steps, pipelining, does.
:::
