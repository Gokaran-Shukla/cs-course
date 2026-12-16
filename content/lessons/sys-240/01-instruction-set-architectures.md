---
title: "Instruction set architectures"
minutes: 75
objectives:
  - "Explain what an instruction set architecture is and how it differs from a microarchitecture"
  - "Trace the fetch-decode-execute cycle of a stored-program machine"
  - "Compare stack, accumulator, register-memory and load-store machines, and RISC with CISC"
  - "Encode and decode RISC-V instructions in the R, I, S and B formats"
  - "Use the performance equation to compare two programs or two machines"
---

The same Python program runs on your laptop, on a phone and on a cloud server, yet these
machines contain completely different chips, made by different companies, running at
different speeds. A program compiled for an Intel laptop, on the other hand, will not run on
a phone at all, even though both chips can add two numbers. What exactly is the agreement
that lets a compiled program run on every Intel and AMD chip of the last twenty years, and
why does a phone need a different one? The answer is the **instruction set architecture**,
and it is the doorway into this whole module: everything later (assembly, compilers,
datapaths, pipelines, caches) is either built on top of it or hidden underneath it.

## The contract between software and hardware

A processor does not understand Python, C or even text. It understands **machine
instructions**: small fixed jobs such as "add these two numbers", "load a word from memory"
or "if these two values are equal, continue at another address". Each instruction is stored
as a pattern of bits.

An **instruction set architecture** (**ISA**) is the complete specification of what a
programmer (or a compiler) can see of a processor:

| The ISA specifies | Example in RISC-V |
|---|---|
| the instructions and exactly what each does | `add rd, rs1, rs2` sets `rd = rs1 + rs2` |
| the **registers**: small, fast named storage inside the processor | 32 integer registers, `x0` to `x31`, 32 bits each (in RV32) |
| how memory is addressed | byte addresses, 32-bit words stored little-endian |
| how each instruction is encoded as bits | every instruction is exactly 32 bits long |
| what happens on errors and special events | an illegal instruction causes an *exception* |

What the ISA does **not** say is how the chip achieves all this: how many adders it has,
how long a clock cycle is, whether it works on several instructions at once, how big its
caches are. Those choices form the **microarchitecture**. One ISA can have many
microarchitectures: x86-64 is implemented by tiny laptop cores and by huge server cores;
the ARM ISA by phone chips and by Apple's desktop chips. Because they share an ISA, they
run the same machine code.

:::definition ISA versus microarchitecture
The **ISA** is the interface: what each instruction does, as visible to software. The
**microarchitecture** is one implementation of that interface. Software written for an ISA
runs on any of its implementations; only its speed changes.
:::

Three ISAs dominate today:

* **x86-64** (Intel and AMD): laptops, desktops, most servers. It grew from the 16-bit 8086
  of 1978 and still runs its code.
* **ARM** (AArch64 in its 64-bit form): nearly every phone, many laptops and a growing share
  of servers.
* **RISC-V** (pronounced "risk five"): an **open** ISA, started at UC Berkeley in 2010 and now
  managed by the non-profit RISC-V International. Anyone may build a RISC-V chip without a
  licence fee. It is clean and small, which is why this course (and Patterson and
  Hennessy's textbook) uses it.

RISC-V is modular. The base integer ISA **RV32I** has about forty instructions on 32-bit
registers; **RV64I** widens the registers to 64 bits. Optional **extensions** add more:
`M` for multiply and divide, `F` and `D` for floating point, `C` for compressed 16-bit
instructions, `V` for vectors. A chip's name lists what it supports, such as `RV64IMAFDC`.
In this module we use RV32I plus `M`.

## The stored-program machine and its cycle

Almost every computer since the late 1940s follows the **stored-program** idea: instructions
are just numbers, kept in the same memory as data. A special register, the **program
counter** (**PC**), holds the address of the next instruction. The processor then repeats
one loop forever:

```text
          ┌──────────────────────────────────────────────┐
          ▼                                              │
 FETCH:   read the instruction at address PC             │
 DECODE:  work out which instruction it is, and its      │
          operands (registers, constants)                │
 EXECUTE: do it: compute, read or write memory,          │
          write a register                               │
 UPDATE:  PC = PC + size of instruction                  │
          (or a new address, if the instruction jumped) ─┘
```

This is the **fetch-decode-execute cycle**. It is worth seeing run. Here is a complete
simulator for a tiny **accumulator machine**: it has a single register, the
**accumulator** `acc`, and every arithmetic instruction uses it as one operand and as the
destination. Instructions and data share one memory, a Python list.

```python run
def run_acc(memory, trace=False):
    """Simulate a tiny accumulator machine. memory holds instructions (tuples) and data (ints)."""
    acc, pc, steps = 0, 0, 0
    while True:
        instr = memory[pc]                 # FETCH
        op = instr[0]                      # DECODE
        arg = instr[1] if len(instr) > 1 else None
        pc += 1                            # next instruction by default
        steps += 1
        if op == "LOAD":    acc = memory[arg]          # EXECUTE
        elif op == "ADD":   acc = acc + memory[arg]
        elif op == "SUB":   acc = acc - memory[arg]
        elif op == "STORE": memory[arg] = acc
        elif op == "JUMPZ":                            # jump if acc == 0
            if acc == 0:
                pc = arg
        elif op == "JUMP":  pc = arg
        elif op == "HALT":  return steps
        else: raise ValueError(f"illegal instruction {instr} at {pc - 1}")
        if trace:
            print(f"{op:6} {str(arg):>4}   acc={acc:4}  pc={pc}")

# Program: memory[12] = memory[10] + memory[11]
mem = [("LOAD", 10), ("ADD", 11), ("STORE", 12), ("HALT",),
       0, 0, 0, 0, 0, 0,                   # unused words 4..9
       30, 12, 0]                          # data at 10, 11, 12
steps = run_acc(mem, trace=True)
print("result in memory[12]:", mem[12], "after", steps, "instructions")
```

Notice that nothing in memory says "this is code" or "this is data": address 0 holds an
instruction only because the PC reaches it. That is the power and the danger of the
stored-program idea. Programs can load other programs (that is what an operating system
does), but a bug that writes over instructions, or jumps into data, makes the machine
execute nonsense.

:::example A loop on the accumulator machine
**Problem.** Multiply 7 by 5 using only `ADD` and `SUB`, by adding 7 five times.

**Plan.** Keep the running total at address 20 and a counter (starting at 5) at address 21.
Each time round: add 7 to the total, subtract 1 from the counter, stop when the counter
reaches 0. `JUMPZ` is our only decision instruction.

**Solution.**

1. Address 0: load the counter; if it is zero, jump to the end (address 9).
2. Addresses 2-4: total = total + 7.
3. Addresses 5-7: counter = counter - 1.
4. Address 8: jump back to the test at address 0.

```python run
def run_acc(memory):
    acc, pc, steps = 0, 0, 0
    while True:
        op, *rest = memory[pc]
        arg = rest[0] if rest else None
        pc += 1; steps += 1
        if op == "LOAD": acc = memory[arg]
        elif op == "ADD": acc += memory[arg]
        elif op == "SUB": acc -= memory[arg]
        elif op == "STORE": memory[arg] = acc
        elif op == "JUMPZ":
            if acc == 0: pc = arg
        elif op == "JUMP": pc = arg
        elif op == "HALT": return steps

mem = [("LOAD", 21), ("JUMPZ", 9),                  # 0-1: test counter
       ("LOAD", 20), ("ADD", 22), ("STORE", 20),     # 2-4: total += 7
       ("LOAD", 21), ("SUB", 23), ("STORE", 21),     # 5-7: counter -= 1
       ("JUMP", 0), ("HALT",)]                       # 8-9
mem += [0] * (20 - len(mem))
mem += [0, 5, 7, 1]                                  # 20 total, 21 counter, 22 seven, 23 one
steps = run_acc(mem)
print("7 * 5 =", mem[20], "in", steps, "instructions")
```

**Check.** $7 \times 5 = 35$, which is what it prints. The loop body is 9 instructions
(addresses 0 to 8) and runs 5 times, then the final test-and-jump (2 instructions) and
`HALT` run once: $5 \times 9 + 2 + 1 = 48$ instructions, exactly the count shown. Even a
multiplication costs dozens of instructions here, which is one reason real ISAs include
a multiply instruction.
:::

## Where do the operands live?

The biggest design decision in an ISA is where an instruction finds its operands. There
are four classic answers. Here is `C = A + B` on each, where `A`, `B` and `C` are
variables in memory:

| Style | Code for `C = A + B` | Used by |
|---|---|---|
| **Stack machine**: operands are on an implicit stack | `PUSH A`, `PUSH B`, `ADD`, `POP C` | Java bytecode, Python bytecode, WebAssembly |
| **Accumulator**: one implicit register | `LOAD A`, `ADD B`, `STORE C` | early computers (EDSAC), 6502 |
| **Register-memory**: an operand may be in memory | `mov eax, [A]`, `add eax, [B]`, `mov [C], eax` | x86-64 |
| **Load-store** (register-register): only loads and stores touch memory | `lw x5, A`, `lw x6, B`, `add x7, x5, x6`, `sw x7, C` | RISC-V, ARM, MIPS |

The load-store version uses the most instructions, so why does every modern ISA designed
since 1985 choose it? Because registers are far faster than memory (you will see in lesson 6
that a memory access can cost a hundred times as much as a register access), and a
compiler can keep values in registers across many instructions. In real programs, the
same variable is used again and again. Load-store machines also have simple, regular
instructions, which, as you will see in lessons 4 and 5, makes them much easier to build
fast.

You have already used a stack machine without knowing it. Python compiles your code to
**bytecode** for a stack machine, and the `dis` module shows it:

```python run
import dis

def f(a, b):
    c = a + b
    return c

dis.dis(f)
```

`LOAD_FAST` pushes a local variable on the stack (Python 3.13 fuses two of them into one
`LOAD_FAST_LOAD_FAST`), `BINARY_OP` (called `BINARY_ADD` in older Pythons) pops two values
and pushes their sum, and `STORE_FAST` pops into a variable. The exact names vary between
Python versions, but the shape is always the same: push, push, operate, pop.

## RISC and CISC

In the 1970s, memory was small and expensive, and many programs were written by hand in
assembly. ISAs such as the VAX and the Intel 8086 therefore offered powerful instructions
that did a lot of work each, with many ways of addressing memory and instructions of
different lengths. This style was later called **CISC** (complex instruction set computer).

Around 1980, researchers at Berkeley (David Patterson's RISC project), Stanford (John
Hennessy's MIPS) and IBM (the 801) measured what compilers actually produced and found
that most complex instructions were rarely used. They proposed **RISC** (reduced
instruction set computer):

| | RISC | CISC |
|---|---|---|
| instruction length | fixed (RISC-V: 32 bits) | variable (x86-64: 1 to 15 bytes) |
| memory access | only loads and stores | most instructions may access memory |
| addressing modes | few, simple | many |
| registers | many (32) | fewer (16 general-purpose in x86-64) |
| goal | simple instructions that a pipeline can run one per cycle | dense code, much work per instruction |

The debate has largely been settled by merging. Modern x86-64 chips translate each CISC
instruction internally into RISC-like **micro-operations** and execute those; the ISA is
CISC, but the microarchitecture underneath is RISC-like. Patterson and Hennessy received the
2017 Turing Award for the RISC approach.

## Encoding instructions as bits

Since every instruction is a number, the ISA must say exactly which bits mean what. RISC-V
uses six **formats**, all 32 bits wide, and keeps the register fields in the same place in
every format so the hardware can start reading registers before it even knows which
instruction it has. Here are the four you need now (bit 31 on the left):

```text
           31        25 24    20 19    15 14  12 11         7 6       0
R-type:   |  funct7    |  rs2   |  rs1   |funct3|     rd     | opcode  |   add, sub, and, or, ...
I-type:   |      imm[11:0]      |  rs1   |funct3|     rd     | opcode  |   addi, lw, jalr, ...
S-type:   |  imm[11:5] |  rs2   |  rs1   |funct3|  imm[4:0]  | opcode  |   sw, sb, ...
B-type:   |imm[12|10:5]|  rs2   |  rs1   |funct3|imm[4:1|11] | opcode  |   beq, bne, blt, ...
```

* **opcode** (7 bits) says which family the instruction belongs to; **funct3** and
  **funct7** pick the exact operation within it.
* **rd** is the destination register; **rs1** and **rs2** are the source registers. Five bits
  each, because $2^5 = 32$ registers.
* **imm** is an **immediate**: a constant stored inside the instruction itself. I-type has
  12 bits for it, so the constant is between $-2048$ and $2047$, stored in **two's
  complement**.

A few opcodes and function codes (all from the RISC-V specification):

| Instruction | Format | opcode | funct3 | funct7 |
|---|---|---|---|---|
| `add` | R | `0110011` | `000` | `0000000` |
| `sub` | R | `0110011` | `000` | `0100000` |
| `addi` | I | `0010011` | `000` | |
| `lw` | I | `0000011` | `010` | |
| `sw` | S | `0100011` | `010` | |
| `beq` | B | `1100011` | `000` | |
| `bne` | B | `1100011` | `001` | |

Encoding is just shifting each field into place and combining with OR. Here is
`add x5, x6, x7` (`x5 = x6 + x7`):

```python run
def encode_r(funct7, rs2, rs1, funct3, rd, opcode):
    return (funct7 << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | opcode

word = encode_r(0b0000000, 7, 6, 0b000, 5, 0b0110011)
print(f"add x5, x6, x7  ->  0x{word:08x}")
print(f"binary: {word:032b}")
```

The answer, `0x007302b3`, is exactly what a real RISC-V assembler produces. **Decoding**
runs the other way: shift right, then keep only the bits of the field with a **mask**
(AND with a number made of the right count of 1s).

```python run
def fields(word):
    return {
        "opcode": word & 0x7F,           # bits 6..0   (7 ones = 0x7F)
        "rd":     (word >> 7) & 0x1F,    # bits 11..7  (5 ones = 0x1F)
        "funct3": (word >> 12) & 0x7,    # bits 14..12
        "rs1":    (word >> 15) & 0x1F,   # bits 19..15
        "rs2":    (word >> 20) & 0x1F,   # bits 24..20
        "funct7": (word >> 25) & 0x7F,   # bits 31..25
    }

for name, w in [("add x5, x6, x7", 0x007302B3), ("addi x10, x10, -1", 0xFFF50513)]:
    print(name, {k: bin(v) if k == "opcode" else v for k, v in fields(w).items()})
```

For the `addi` word, the "rs2" and "funct7" fields are meaningless: in I-type those 12 bits
form the immediate. To read it, take bits 31 to 20 and **sign-extend**: if the top bit of
the 12-bit field is 1, the number is negative, so subtract $2^{12}$.

```python run
def sign_extend(value, bits):
    """Interpret the low `bits` bits of value as a two's-complement number."""
    if value & (1 << (bits - 1)):        # top bit set: negative
        return value - (1 << bits)
    return value

w = 0xFFF50513                           # addi x10, x10, -1
imm12 = (w >> 20) & 0xFFF
print("raw 12-bit field:", imm12, "=", bin(imm12))
print("sign-extended   :", sign_extend(imm12, 12))
```

:::example Encoding `sw x5, -4(x2)` by hand
**Problem.** `sw x5, -4(x2)` stores register `x5` to memory at address `x2 - 4`. Find its
32-bit encoding.

**Plan.** It is S-type: there is no destination register, so the 12-bit immediate is split
between the `rd` slot (low 5 bits) and the `funct7` slot (high 7 bits). Write $-4$ in 12-bit
two's complement, split it, and place every field.

**Solution.**

1. $-4$ in 12 bits: $2^{12} - 4 = 4092 = $ `1111 1111 1100`.
2. `imm[11:5]` = the top 7 bits = `1111111`; `imm[4:0]` = the low 5 bits = `11100`.
3. `rs2 = 5` (the value stored), `rs1 = 2` (the base address), `funct3 = 010`,
   `opcode = 0100011`.
4. Assemble: `1111111 00101 00010 010 11100 0100011`.

```python run
imm = -4 & 0xFFF                 # 12-bit two's complement
hi, lo = imm >> 5, imm & 0x1F
word = (hi << 25) | (5 << 20) | (2 << 15) | (0b010 << 12) | (lo << 7) | 0b0100011
print(f"imm bits {imm:012b}: hi={hi:07b} lo={lo:05b}")
print(f"sw x5, -4(x2) -> 0x{word:08x}")
```

**Check.** A real assembler (`llvm-mc` for RISC-V) gives `0xfe512e23` for this
instruction, and so do we. Why split the immediate so awkwardly? So that `rs1` and `rs2`
sit in the same bit positions as in an R-type `add`, and the register file can be read
straight from the instruction bits without first decoding the format.
:::

## Measuring performance: the iron law

How do you compare two processors, or two compilations of the same program? Not by clock
speed alone. The time a program takes is the product of three factors:

$$
\text{CPU time} = \underbrace{\text{instruction count}}_{\text{IC}} \times \underbrace{\frac{\text{cycles}}{\text{instruction}}}_{\text{CPI}} \times \underbrace{\frac{\text{seconds}}{\text{cycle}}}_{\text{clock period}}
$$

This is often called the **iron law of performance**. **CPI** (cycles per instruction) is an
average over the instructions the program actually runs. The **clock period** is
$1/\text{clock rate}$; a 2 GHz clock has a period of 0.5 ns.

Each factor is affected by different things:

| Factor | Mostly set by |
|---|---|
| instruction count | the algorithm, the compiler, the ISA |
| CPI | the microarchitecture (pipelining, caches), and the instruction mix |
| clock period | the microarchitecture and the chip technology |

The law explains why RISC was not obviously a mistake despite needing more instructions: if
each instruction has a much lower CPI or allows a faster clock, the product can still win.

:::example Which build is faster?
**Problem.** A program compiled with compiler A runs 10 billion instructions with an
average CPI of 1.2. Compiler B produces 8 billion instructions but uses slower ones, with a
CPI of 1.6. Both run on a 3 GHz processor. Which is faster, and by how much?

**Plan.** Apply the iron law to each and compare.

**Solution.**

1. A: $10 \times 10^9 \times 1.2 / (3 \times 10^9) = 4.0$ s.
2. B: $8 \times 10^9 \times 1.6 / (3 \times 10^9) \approx 4.27$ s.
3. A is faster by $4.27 / 4.0 \approx 1.07$, about 7 %, despite running 25 % more instructions.

```python run
def cpu_time(ic, cpi, clock_hz):
    return ic * cpi / clock_hz

a = cpu_time(10e9, 1.2, 3e9)
b = cpu_time(8e9, 1.6, 3e9)
print(f"A: {a:.2f} s   B: {b:.2f} s   A is {b / a:.3f}x faster")
```

**Check.** Total cycles are $12 \times 10^9$ for A and $12.8 \times 10^9$ for B, and both
run at the same clock, so the build with fewer cycles wins. "Fewer instructions" is not
the same as "faster".
:::

When a program mixes instruction classes with different costs, the CPI is a weighted
average: $\text{CPI} = \sum_i f_i \cdot \text{CPI}_i$, where $f_i$ is the fraction of
instructions in class $i$. If 50 % of instructions take 1 cycle, 30 % take 2 and 20 % take
5, the CPI is $0.5 + 0.6 + 1.0 = 2.1$.

:::warning Common mistakes
1. **Confusing the ISA with the chip.** "x86" is not a processor; it is the interface that
   many different processors implement. Two chips with the same ISA can differ tenfold in speed.
2. **Judging speed by clock rate or instruction count alone.** Only the product
   IC × CPI × period counts. A 4 GHz chip with CPI 2 is slower than a 3 GHz chip with CPI 1.
3. **Forgetting to sign-extend.** The 12 bits `111111111111` are $-1$, not 4095, when they
   are an `addi` immediate. If your decoder prints 4095, you forgot.
4. **Shifting without masking.** `word >> 15` gives bits 31 to 15, not just `rs1`. You need
   `(word >> 15) & 0x1F` to keep only five bits.
5. **Off-by-one in bit ranges.** Bits 11 to 7 are *five* bits (11, 10, 9, 8, 7). Count both ends.
:::

:::quiz Quick check
- q: "Which of these does an ISA specify? Select all that apply."
  type: multi
  options: ["The number and width of the integer registers", "The size of the level-1 cache", "The bit encoding of each instruction", "What `add` does to its operands"]
  answer: [A, C, D]
  solution: |
    1. Registers visible to software are part of the ISA: RV32I has 32 registers of 32 bits. A is in.
    2. The cache size is an implementation choice; two chips with the same ISA can have different caches. B is microarchitecture, so it is out.
    3. The encoding is part of the ISA, otherwise machine code would not be portable between implementations. C is in.
    4. The meaning of each instruction is the heart of the ISA. D is in.
- q: "In a load-store architecture, which instructions may read or write memory?"
  options: ["Every arithmetic instruction", "Only load and store instructions", "Only branch instructions", "None; memory is accessed by the operating system"]
  answer: B
  solution: |
    1. "Load-store" means exactly that: only loads (memory to register) and stores (register to memory) touch memory.
    2. Arithmetic works only on registers, so A describes register-memory or CISC machines like x86.
    3. Branches change the PC; they do not access data memory, so C is wrong. D is wrong because ordinary user programs load and store directly.
- q: "What is the 12-bit immediate `0xFFE` of an I-type instruction, as a signed number?"
  options: ["4094", "-2", "-4094", "2"]
  answer: B
  solution: |
    1. `0xFFE` in binary is `1111 1111 1110`. The top bit is 1, so the value is negative.
    2. Sign-extending: $4094 - 2^{12} = 4094 - 4096 = -2$.
    3. A forgets the sign; C and D apply the wrong rule.
- q: "Program X runs 2 billion instructions at CPI 2 on a 2 GHz machine. How long does it take?"
  options: ["1 s", "2 s", "4 s", "0.5 s"]
  answer: B
  solution: |
    1. Cycles = IC × CPI = $2 \times 10^9 \times 2 = 4 \times 10^9$.
    2. Time = cycles / clock rate = $4 \times 10^9 / 2 \times 10^9 = 2$ s.
    3. A forgets the CPI, C multiplies by the clock rate instead of dividing, D halves twice.
:::

## Exercises

:::exercise [easy] Pull out the fields
Write `fields(word)` that returns a tuple `(opcode, rd, funct3, rs1, rs2, funct7)` taken from
the bit positions of the R-type format.

```python starter
def fields(word):
    # return (opcode, rd, funct3, rs1, rs2, funct7)
    pass
```

```python tests
assert fields(0x007302B3) == (0b0110011, 5, 0, 6, 7, 0), "add x5, x6, x7"
assert fields(0x40B50533) == (0b0110011, 10, 0, 10, 11, 0b0100000), "sub x10, x10, x11"
assert fields(0) == (0, 0, 0, 0, 0, 0)
assert fields(0xFFFFFFFF) == (127, 31, 7, 31, 31, 127), "all ones: every field at its maximum"
```

:::solution
```python
def fields(word):
    opcode = word & 0x7F
    rd     = (word >> 7) & 0x1F
    funct3 = (word >> 12) & 0x7
    rs1    = (word >> 15) & 0x1F
    rs2    = (word >> 20) & 0x1F
    funct7 = (word >> 25) & 0x7F
    return (opcode, rd, funct3, rs1, rs2, funct7)
```
Each field is "shift right so the field's lowest bit is bit 0, then AND with a mask of as
many 1s as the field is wide". The all-ones test checks that every mask is the right width:
a 5-bit field can be at most 31, a 7-bit field 127.
:::
:::

:::exercise [easy] The iron law
Write `cpu_time(ic, cpi, clock_ghz)` that returns the run time in seconds, and
`weighted_cpi(mix)` where `mix` is a list of `(fraction, cpi)` pairs.

```python starter
def cpu_time(ic, cpi, clock_ghz):
    pass

def weighted_cpi(mix):
    pass
```

```python tests
assert abs(cpu_time(2e9, 2, 2) - 2.0) < 1e-9
assert abs(cpu_time(10e9, 1.2, 3) - 4.0) < 1e-9
assert abs(weighted_cpi([(0.5, 1), (0.3, 2), (0.2, 5)]) - 2.1) < 1e-9
assert abs(weighted_cpi([(1.0, 3)]) - 3) < 1e-9
```

:::solution
```python
def cpu_time(ic, cpi, clock_ghz):
    return ic * cpi / (clock_ghz * 1e9)

def weighted_cpi(mix):
    return sum(f * c for f, c in mix)
```
The clock rate is given in GHz, so multiply by $10^9$ to get cycles per second; dividing
total cycles by that gives seconds. The weighted CPI is the average number of cycles an
instruction takes, weighting each class by how often it occurs.
:::
:::

:::exercise [medium] Encode an I-type instruction
Write `encode_i(opcode, rd, funct3, rs1, imm)` that returns the 32-bit word. The immediate
may be negative; raise `ValueError` if it does not fit in 12 signed bits ($-2048$ to $2047$).

```python starter
def encode_i(opcode, rd, funct3, rs1, imm):
    pass
```

```python tests
assert encode_i(0b0010011, 10, 0, 10, -1) == 0xFFF50513, "addi x10, x10, -1"
assert encode_i(0b0000011, 5, 0b010, 2, 8) == 0x00812283, "lw x5, 8(x2)"
assert encode_i(0b0010011, 1, 0, 0, 2047) >> 20 == 2047
assert encode_i(0b0010011, 1, 0, 0, -2048) >> 20 == 0x800
for bad in (2048, -2049, 5000):
    try:
        encode_i(0b0010011, 1, 0, 0, bad)
        assert False, f"{bad} should not fit in 12 bits"
    except ValueError:
        pass
```

:::hint
`imm & 0xFFF` turns a negative Python integer into its 12-bit two's-complement pattern,
because Python's `&` treats negative numbers as having infinitely many leading 1s.
:::

:::solution
```python
def encode_i(opcode, rd, funct3, rs1, imm):
    if not -2048 <= imm <= 2047:
        raise ValueError(f"immediate {imm} does not fit in 12 bits")
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | opcode
```
The range check comes first: an out-of-range immediate would silently lose its top bits
and encode a different number, which is a nasty bug in an assembler. Masking with `0xFFF`
converts, for example, $-1$ to `0xFFF` and $-2048$ to `0x800`, the two's-complement patterns.
:::
:::

:::exercise [medium] A stack machine
Write `run_stack(program)` for a stack machine. `program` is a list of tuples:
`("PUSH", n)` pushes `n`; `("ADD",)`, `("SUB",)` and `("MUL",)` pop two values `b` (the top)
then `a`, and push `a + b`, `a - b` or `a * b`. Return the value left on top at the end.
Then, in a variable `prog`, write a program that computes $(2 + 3) \times (7 - 4)$.

```python starter
def run_stack(program):
    stack = []
    # your code here
    return stack[-1]

prog = [
    # your instructions here
]
```

```python tests
assert run_stack([("PUSH", 4)]) == 4
assert run_stack([("PUSH", 10), ("PUSH", 3), ("SUB",)]) == 7, "order matters: 10 - 3"
assert run_stack([("PUSH", 2), ("PUSH", 3), ("ADD",), ("PUSH", 4), ("MUL",)]) == 20
assert run_stack(prog) == 15, "(2 + 3) * (7 - 4) is 15"
assert len(prog) == 7, "it can be done in 7 instructions"
```

:::hint
Write the expression in **postfix** (reverse Polish) order: `2 3 + 7 4 - *`. Each number
is a `PUSH`, each operator an instruction with no argument.
:::

:::solution
```python
def run_stack(program):
    stack = []
    for instr in program:
        op = instr[0]
        if op == "PUSH":
            stack.append(instr[1])
        else:
            b = stack.pop()
            a = stack.pop()
            if op == "ADD":
                stack.append(a + b)
            elif op == "SUB":
                stack.append(a - b)
            elif op == "MUL":
                stack.append(a * b)
            else:
                raise ValueError(f"unknown instruction {instr}")
    return stack[-1]

prog = [("PUSH", 2), ("PUSH", 3), ("ADD",),
        ("PUSH", 7), ("PUSH", 4), ("SUB",),
        ("MUL",)]
```
The top of the stack is the *second* operand, so `b` is popped first. Swapping them would
make `10 - 3` come out as $-7$. Stack code needs no register names at all, which makes it
very compact: that is why bytecode formats (Java, Python, WebAssembly) use it.
:::
:::

:::exercise [hard] A small disassembler
Write `disasm(word)` that turns a 32-bit word into assembly text for these instructions:
`add`, `sub` (R-type), `addi`, `lw` (I-type) and `sw` (S-type), using the opcodes in the
lesson. Output format: `add x5, x6, x7`, `addi x10, x10, -1`, `lw x5, 8(x2)`,
`sw x5, -4(x2)`. Return `"unknown"` for anything else.

```python starter
def disasm(word):
    pass
```

```python tests
assert disasm(0x007302B3) == "add x5, x6, x7"
assert disasm(0x40B50533) == "sub x10, x10, x11"
assert disasm(0xFFF50513) == "addi x10, x10, -1"
assert disasm(0x00812283) == "lw x5, 8(x2)"
assert disasm(0xFE512E23) == "sw x5, -4(x2)"
assert disasm(0x00000013) == "addi x0, x0, 0", "this is the canonical nop"
assert disasm(0x0000006F) == "unknown", "jal is not in our subset"
```

:::hint
Decode every field first, as in the first exercise. The S-type immediate is
`(funct7 << 5) | rd`, read as 12 signed bits. Then branch on the opcode, and for opcode
`0110011` on `funct7`.
:::

:::solution
```python
def sign_extend(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v

def disasm(word):
    opcode = word & 0x7F
    rd = (word >> 7) & 0x1F
    funct3 = (word >> 12) & 0x7
    rs1 = (word >> 15) & 0x1F
    rs2 = (word >> 20) & 0x1F
    funct7 = (word >> 25) & 0x7F
    imm_i = sign_extend(word >> 20, 12)
    imm_s = sign_extend((funct7 << 5) | rd, 12)
    if opcode == 0b0110011 and funct3 == 0:
        if funct7 == 0:
            return f"add x{rd}, x{rs1}, x{rs2}"
        if funct7 == 0b0100000:
            return f"sub x{rd}, x{rs1}, x{rs2}"
    elif opcode == 0b0010011 and funct3 == 0:
        return f"addi x{rd}, x{rs1}, {imm_i}"
    elif opcode == 0b0000011 and funct3 == 0b010:
        return f"lw x{rd}, {imm_i}(x{rs1})"
    elif opcode == 0b0100011 and funct3 == 0b010:
        return f"sw x{rs2}, {imm_s}(x{rs1})"
    return "unknown"
```
`word >> 20` already leaves only 12 bits (the word is 32 bits wide), so no mask is needed
before sign-extending. For `sw`, the register written in the assembly text is `rs2` (the
value stored) and the base is `rs1`; there is no `rd`, and its slot holds `imm[4:0]`.
`addi x0, x0, 0` changes nothing, because writes to `x0` are discarded: RISC-V uses it as
its official no-operation instruction, `nop`.
:::
:::

:::exercise [hard] Branch offsets
B-type instructions store a 13-bit signed byte offset whose lowest bit is always 0 (branch
targets are at even addresses), so only bits 12 to 1 are stored, scrambled like this:
bit 31 = `imm[12]`, bits 30-25 = `imm[10:5]`, bits 11-8 = `imm[4:1]`, bit 7 = `imm[11]`.
Write `encode_b(funct3, rs1, rs2, offset)` (opcode `1100011`) and
`decode_b_offset(word)`, which recovers the signed offset.

```python starter
def encode_b(funct3, rs1, rs2, offset):
    pass

def decode_b_offset(word):
    pass
```

```python tests
assert encode_b(0b000, 5, 0, 0) == 0x00028063, "beq x5, x0, 0"
assert encode_b(0b001, 10, 11, -8) == 0xFEB51CE3, "bne x10, x11, -8"
for off in (-4096, -2048, -8, -2, 0, 2, 12, 2048, 4094):
    w = encode_b(0b000, 1, 2, off)
    assert decode_b_offset(w) == off, f"round trip failed for {off}"
```

:::hint
Start with `imm = offset & 0x1FFF` (13-bit two's complement). Pull out each piece with a
shift and a mask, e.g. `(imm >> 5) & 0x3F` for bits 10 to 5, then shift each piece to its
place in the word. Decoding does the same in reverse, then sign-extends 13 bits.
:::

:::solution
```python
def encode_b(funct3, rs1, rs2, offset):
    imm = offset & 0x1FFF
    b12 = (imm >> 12) & 1
    b11 = (imm >> 11) & 1
    b10_5 = (imm >> 5) & 0x3F
    b4_1 = (imm >> 1) & 0xF
    return ((b12 << 31) | (b10_5 << 25) | (rs2 << 20) | (rs1 << 15) |
            (funct3 << 12) | (b4_1 << 8) | (b11 << 7) | 0b1100011)

def decode_b_offset(word):
    imm = (((word >> 31) & 1) << 12) | (((word >> 7) & 1) << 11) \
        | (((word >> 25) & 0x3F) << 5) | (((word >> 8) & 0xF) << 1)
    return imm - (1 << 13) if imm & (1 << 12) else imm
```
The expected words come from a real RISC-V assembler, so a match means your bit
placement is right. The scrambling looks perverse, but it keeps most immediate bits in the
same positions as in the S-type format, and the sign bit always at bit 31, so the hardware
needs fewer wires and multiplexers to build the immediate. Since targets are even, a
13-bit offset reaches $\pm 4$ KiB from the branch.
:::
:::

:::summary
- An **ISA** is the contract between software and hardware: instructions, registers, memory addressing and encodings. A **microarchitecture** implements it; many implementations share one ISA.
- Stored-program machines keep instructions in memory as numbers and repeat **fetch, decode, execute**, guided by the **program counter**.
- Operands can live on a stack, in an accumulator, in memory or in registers. Modern ISAs (RISC-V, ARM) are **load-store**: only loads and stores touch memory.
- **RISC** favours simple, fixed-length instructions; **CISC** favours dense, powerful ones. Modern x86 chips translate CISC instructions into RISC-like micro-operations.
- RISC-V instructions are 32 bits in formats R, I, S, B, U and J, with register fields in fixed positions. Immediates are **two's complement** and must be **sign-extended**.
- **CPU time = instruction count × CPI × clock period**; improving one factor at the cost of another may or may not help.
:::
