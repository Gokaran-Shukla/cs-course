---
title: "The CPU, memory and storage"
minutes: 55
objectives:
  - "Describe what the CPU, main memory (RAM) and storage each do, using the kitchen analogy"
  - "Trace the fetch–decode–execute cycle on a simple toy processor"
  - "Explain memory addresses, and why RAM is fast but forgets when the power goes off"
  - "Use approximate real-world numbers for clock speed, cache size and latency to explain the memory hierarchy"
  - "Explain why a computer slows down when its memory is full"
---

Your laptop has hundreds of gigabytes of free disk space, yet with forty browser tabs open
it crawls. Buy more "memory" and it speeds up again. Why should *free space* and *memory* be
different things? Because a computer has three very different parts that work together: a
**processor** that does the work, **memory** that holds what is being worked on right now,
and **storage** that keeps everything for later. In this lesson you'll see what each one does,
run a working toy processor, and learn the real numbers that explain why computers feel fast
or slow.

## The kitchen: a map of the whole computer

Picture a restaurant kitchen.

* The **chef** does all the actual work: chopping, mixing, frying. The chef is very fast, but
  can only work on what is within reach. This is the **CPU**.
* The **countertop** is where the ingredients for the current dishes sit, within arm's reach.
  It's quick to grab from, but small, and it's wiped clean at closing time. This is
  **main memory**, or **RAM**.
* The **pantry and freezers** at the back hold everything the restaurant owns. They're huge and
  keep food for months, but fetching something takes a walk. This is **storage**: the SSD or
  hard disk.
* The **recipe** is a list of steps the chef follows. This is a **program**.

```text
            ┌──────────────────────────── computer ────────────────────────────┐
            │                                                                  │
            │   ┌─────────┐   very fast    ┌──────────┐    slower   ┌─────────┐│
            │   │   CPU   │◀──────────────▶│   RAM    │◀───────────▶│ storage ││
            │   │ (chef)  │  billionths of │(counter) │ millionths  │(pantry) ││
            │   └─────────┘   a second     └──────────┘ of a second └─────────┘│
            │        ▲                                                         │
            │        │  keyboard, screen, network, ...  (input and output)     │
            └────────┼─────────────────────────────────────────────────────────┘
                     ▼
```

When you open an app, its program and data are fetched from the pantry (storage) to the
countertop (RAM), and the chef (CPU) works on them there. When you save, results go back to
the pantry. With forty tabs open the countertop overflows, so the chef keeps having to walk to
the pantry to swap things in and out, and everything slows down. Hold on to this picture: the
rest of the lesson fills in the details.

## The CPU: a very fast, very simple worker

The **CPU** (**central processing unit**, or **processor**) carries out instructions. What
surprises most people is how *simple* each instruction is. A typical instruction says
something like:

* "add these two numbers",
* "copy the number from memory box 1,000 into the CPU",
* "if the last result was zero, jump to instruction 57".

That's it. Everything a computer does, from video calls to weather forecasts, is built from
billions of tiny steps like these. The CPU's skill isn't cleverness; it's speed and
tirelessness.

Inside the CPU are a handful of very fast storage slots called **registers**, each holding one
number (typically 64 bits) that the CPU is working with right now. One special register, the
**program counter**, holds the address of the *next* instruction to run. The part that does
arithmetic is the **ALU** (**arithmetic logic unit**), and the part that directs everything is
the **control unit**.

### The fetch–decode–execute cycle

The CPU runs the same loop, over and over, billions of times a second:

```text
        ┌──────────────────────────────────────────────┐
        ▼                                              │
  1. FETCH    read the instruction at the address      │
              in the program counter                   │
        │                                              │
        ▼                                              │
  2. DECODE   work out what it means ("ADD box 1")     │
        │                                              │
        ▼                                              │
  3. EXECUTE  do it, then move the program counter ────┘
              on to the next instruction (or jump)
```

### A toy CPU you can run

The program below is a tiny pretend processor. It has one register, called the
**accumulator** (`acc`), which holds the number being worked on; a **program counter** (`pc`);
and a memory of 8 numbered boxes. It understands seven instructions:

| Instruction | Meaning |
|---|---|
| `SET n` | put the number `n` into the accumulator |
| `LOAD a` | copy the number in memory box `a` into the accumulator |
| `STORE a` | copy the accumulator into memory box `a` |
| `ADD a` | add the number in memory box `a` to the accumulator |
| `SUB a` | subtract the number in memory box `a` from the accumulator |
| `JUMPNZ t` | if the accumulator is **n**ot **z**ero, jump to instruction `t` |
| `PRINT` | output the accumulator |
| `HALT` | stop |

Press **Run** and read the trace: each line shows one trip round the fetch–decode–execute
cycle. You don't need to understand the Python that builds the machine; read the program at the
bottom and the output.

```python run
def run(program, memory, trace=True, max_steps=200):
    acc, pc, output = 0, 0, []
    for step in range(max_steps):
        op, arg = program[pc]                      # FETCH the instruction at pc
        if trace:
            print(f"pc={pc:2}  {op:7}{'' if arg is None else arg!s:4} acc={acc:3}  memory={memory}")
        pc = pc + 1                                # by default, go on to the next one
        if op == "SET":     acc = arg              # DECODE and EXECUTE
        elif op == "LOAD":  acc = memory[arg]
        elif op == "STORE": memory[arg] = acc
        elif op == "ADD":   acc = acc + memory[arg]
        elif op == "SUB":   acc = acc - memory[arg]
        elif op == "JUMPNZ":
            if acc != 0:
                pc = arg
        elif op == "PRINT": output.append(acc)
        elif op == "HALT":  break
    return output

# The program: add the numbers in boxes 0 and 1, store the result in box 2, print it.
program = [
    ("LOAD", 0),
    ("ADD", 1),
    ("STORE", 2),
    ("PRINT", None),
    ("HALT", None),
]
memory = [7, 5, 0, 0, 0, 0, 0, 0]
print("Output:", run(program, memory))
```

Follow it line by line: `LOAD 0` copies 7 into the accumulator; `ADD 1` adds the 5 from box 1
to make 12; `STORE 2` writes 12 into box 2 (watch memory change on the next line); `PRINT`
outputs 12; `HALT` stops. A real CPU does exactly this, with a few hundred kinds of instruction
instead of eight, and with every instruction encoded as a binary number.

:::example A loop: counting down
**Problem.** Write a toy program that prints 3, 2, 1 and stops.

**Plan.** Keep the count in the accumulator. Repeat: print it, subtract 1, and if it isn't
zero yet, jump back to the print. We need the number 1 somewhere in memory to subtract.

**Solution.**

1. Put 3 in box 0 and 1 in box 1.
2. Instruction 0: `LOAD 0` (accumulator = 3).
3. Instruction 1: `PRINT`.
4. Instruction 2: `SUB 1` (take away 1).
5. Instruction 3: `JUMPNZ 1` (if not zero, go back to instruction 1).
6. Instruction 4: `HALT`.

```python run
def run(program, memory, trace=True, max_steps=200):
    acc, pc, output = 0, 0, []
    for step in range(max_steps):
        op, arg = program[pc]
        if trace:
            print(f"pc={pc:2}  {op:7}{'' if arg is None else arg!s:4} acc={acc:3}")
        pc = pc + 1
        if op == "SET":     acc = arg
        elif op == "LOAD":  acc = memory[arg]
        elif op == "STORE": memory[arg] = acc
        elif op == "ADD":   acc = acc + memory[arg]
        elif op == "SUB":   acc = acc - memory[arg]
        elif op == "JUMPNZ":
            if acc != 0:
                pc = arg
        elif op == "PRINT": output.append(acc)
        elif op == "HALT":  break
    return output

program = [("LOAD", 0), ("PRINT", None), ("SUB", 1), ("JUMPNZ", 1), ("HALT", None)]
print("Output:", run(program, [3, 1, 0, 0, 0, 0, 0, 0]))
```

**Check.** The trace shows `PRINT` running three times with accumulator 3, 2 and 1; after the
third `SUB` the accumulator is 0, so `JUMPNZ` doesn't jump and we reach `HALT`. The output is
`[3, 2, 1]`. This **jump** is how every loop in every language works underneath.
:::

### Clock speed and cores

A CPU's steps are timed by a **clock**, an electronic metronome. Each tick is a **clock cycle**.
Clock speed is measured in **hertz** (ticks per second). Typical laptop, desktop and phone
processors run at very roughly **2 to 5 GHz**, that is 2 to 5 *billion* ticks a second; the
fastest desktop chips briefly reach about 6 GHz. At 3 GHz one tick lasts a third of a
nanosecond, in which light travels only about 10 cm.

Modern CPUs also have several **cores**: independent processing units on one chip, like having
several chefs. Phones and laptops typically have about 4 to 16 cores; big servers have over a
hundred. A clever core can also work on several instructions at once, so real chips often
complete 3 or more simple instructions per cycle per core. These figures are approximate and
change every year; the *proportions* are what matter.

## Memory (RAM): numbered boxes

**Main memory**, usually called **RAM** (**random-access memory**), is a huge row of
numbered boxes, each holding one byte. The number of a box is its **address**. "Random access"
means the CPU can jump straight to any address, as quickly as to any other, the way you can
open any numbered locker in a row without opening the others first.

```text
  address:   0      1      2      3      4     ...   17,179,869,183
           ┌──────┬──────┬──────┬──────┬──────┬─────┬──────┐
  contents:│  72  │ 105  │  33  │  0   │ 255  │ ... │  12  │      16 GB of RAM =
           └──────┴──────┴──────┴──────┴──────┴─────┴──────┘      about 17 billion boxes
```

Both the **program** (its instructions, encoded as numbers) and the **data** it works on live
in the same memory. This idea, the **stored-program computer**, described by John von Neumann
and others in 1945, is why a computer can switch from being a word processor to a game just by
loading different numbers into memory.

Typical amounts today: phones have about 6 to 16 GB of RAM, laptops about 8 to 32 GB, and
large servers hundreds of GB or more.

RAM has one big weakness: it is **volatile**. Each bit is held by a tiny electrical charge that
leaks away within milliseconds unless constantly refreshed, so when the power goes off, RAM
forgets everything. That's why you lose unsaved work in a power cut.

## Storage: big, slow and permanent

**Storage** keeps data when the power is off: it is **non-volatile**. There are two main kinds:

* An **SSD** (**solid-state drive**) stores bits as electric charge trapped in "flash" memory
  cells, the same technology as in a USB stick or your phone. No moving parts.
* An **HDD** (**hard disk drive**) stores bits as tiny magnetised regions on spinning metal
  platters, read by a head that moves across them, like a very precise record player. Cheaper
  per gigabyte, but much slower to reach a given piece of data because the head must move and
  wait for the platter to spin round.

| | RAM | SSD | HDD |
|---|---|---|---|
| Keeps data without power? | no | yes | yes |
| Typical size (laptop) | 8 to 32 GB | 256 GB to 2 TB | 1 to 4 TB (desktops more) |
| Time to fetch one small piece of data | about 0.1 µs | about 20 to 100 µs | about 5 to 10 ms |
| Best-case reading speed | tens of GB/s | about 0.5 GB/s (SATA) to 7+ GB/s (NVMe) | about 0.1 to 0.25 GB/s |

(µs is a microsecond, a millionth of a second; ms is a millisecond, a thousandth. All figures
are approximate and vary by model.)

## The memory hierarchy: why speed comes in layers

Here is the central problem of computer design. A 3 GHz CPU can ask for data every third of a
nanosecond, but RAM takes around 100 nanoseconds to answer. If the CPU waited for RAM every
time, it would sit idle about 99% of the time, like a chef who has to wait five minutes for each
ingredient.

The solution is a **cache**: a small amount of very fast memory, built right on the CPU chip,
that keeps copies of recently used data. Programs tend to reuse the same data and to use data
that sits next to data they just used, so a small cache catches most requests. There are
usually three levels, each bigger and slower than the last, forming the **memory hierarchy**:

```text
              fastest, smallest, most expensive per byte
                         ▲
              ┌──────────┴──────────┐
              │      registers      │  a few hundred bytes        ~0.3 ns
              ├─────────────────────┤
              │      L1 cache       │  ~32–128 KB per core        ~1 ns
              ├─────────────────────┤
              │      L2 cache       │  ~0.25–2 MB per core        ~3–5 ns
              ├─────────────────────┤
              │      L3 cache       │  ~8–64 MB, shared           ~10–20 ns
              ├─────────────────────┤
              │   main memory (RAM) │  ~8–32 GB                   ~60–100 ns
              ├─────────────────────┤
              │      SSD storage    │  ~0.25–2 TB                 ~20–100 µs
              ├─────────────────────┤
              │      HDD storage    │  ~1–20 TB                   ~5–10 ms
              └──────────┬──────────┘
                         ▼
              slowest, biggest, cheapest per byte
```

(All numbers are typical, approximate values for current consumer machines.)

When the CPU finds what it wants in a cache, that's a **cache hit**; when it has to go further
down, that's a **cache miss**. Good programs are written so that most accesses are hits. You'll
study this properly in the Computer Systems track.

Nanoseconds are too small to feel, so let's stretch time. The program below pretends that one
CPU cycle (about 0.3 ns) lasts **one second**, and scales everything else up by the same factor:

```python run
cycle = 0.3e-9          # one clock cycle at roughly 3.3 GHz, in seconds
latencies = [
    ("One CPU cycle",                  0.3e-9),
    ("L1 cache",                       1e-9),
    ("L2 cache",                       4e-9),
    ("L3 cache",                       15e-9),
    ("Main memory (RAM)",              90e-9),
    ("SSD read",                       60e-6),
    ("Hard disk read",                 7e-3),
    ("Internet round trip, other continent", 150e-3),
]

def human(seconds):
    for unit, size in [("years", 3.15e7), ("days", 86400), ("hours", 3600), ("minutes", 60)]:
        if seconds >= size:
            return f"{seconds / size:6.1f} {unit}"
    return f"{seconds:6.1f} seconds"

print(f"{'If one cycle took 1 second...':40} it would take")
for name, t in latencies:
    print(f"{name:40} {human(t / cycle)}")
```

On this scale, the CPU waits a few seconds for its L1 cache, about five minutes for RAM, around
two days for an SSD, most of a year for a hard disk and over fifteen years for a reply from another
continent. That's why the hierarchy exists, and why moving data, not computing, is usually what
makes programs slow.

:::example Why forty tabs make the laptop crawl
**Problem.** A laptop has 8 GB of RAM. Each browser tab uses about 250 MB. The operating system
and other apps use about 3 GB. Explain what happens with 40 tabs open.

**Plan.** Add up what is needed and compare with RAM. Then think about where the extra goes.

**Solution.**

1. Tabs: 40 × 250 MB = 10,000 MB = 10 GB.
2. Total wanted: 10 GB + 3 GB = 13 GB, but RAM holds only 8 GB.
3. The operating system copies data that hasn't been used recently out of RAM onto the SSD
   (this is called **swapping** or **paging**) to make room, and copies it back when needed.
4. Each time you click on an old tab, its data must come back from the SSD: on our stretched
   scale, a wait of days rather than minutes, repeated thousands of times.

```python run
ram_gb = 8
needed_gb = 40 * 0.25 + 3
print("Needed:", needed_gb, "GB; available:", ram_gb, "GB")
print("Spilled out to the SSD:", needed_gb - ram_gb, "GB")
print("An SSD read is roughly", round(60e-6 / 90e-9), "times slower than a RAM read")
```

**Check.** The diagnosis matches the symptoms: free disk space doesn't help, because the problem
is the countertop (RAM), not the pantry (storage). Closing tabs or adding RAM fixes it.
:::

:::warning Common mistakes
1. **Calling storage "memory".** "My phone has 128 GB of memory" usually means storage. Memory
   (RAM) is the small, fast, volatile workspace; storage is the big, slow, permanent one.
2. **Thinking a faster clock always means a faster computer.** A 4 GHz chip that waits on RAM
   all the time can lose to a 3 GHz chip with bigger caches. Clock speed, cores, caches and
   memory all matter.
3. **Thinking the CPU "understands" programs.** It follows tiny, dumb instructions very fast.
   All the cleverness is in the order of the instructions, which programmers (and compilers)
   arrange.
4. **Thinking "saved" means "in memory".** Unsaved work lives in RAM and vanishes in a power cut;
   saving copies it to storage.
5. **Mixing up ms, µs and ns.** Each is 1,000 times smaller than the one before: 1 ms =
   1,000 µs = 1,000,000 ns.
:::

:::quiz Quick check
- q: "You are writing an essay and the power suddenly goes off. Your unsaved changes were held in which part?"
  options: ["The CPU's cache only", "RAM (main memory)", "The SSD", "The hard disk"]
  answer: B
  solution: |
    1. A program works on documents in main memory (RAM) while you edit them.
    2. RAM is volatile: it loses everything when the power goes, so **B** is why the changes are lost.
    3. C and D are storage, which keeps data without power: changes reach them only when you save. A is wrong because a whole document lives in RAM; the cache only holds small, recently used pieces of it.
- q: "Which of these does the CPU do in one fetch–decode–execute cycle? Select all that apply."
  type: multi
  options: ["Reads the next instruction from memory", "Works out what the instruction means", "Carries out the instruction", "Writes the whole program to the SSD"]
  answer: [A, B, C]
  solution: |
    1. Fetch: read the instruction at the address in the program counter (A).
    2. Decode: work out what it means (B).
    3. Execute: do it (C).
    4. D is not part of the cycle: the CPU doesn't save programs to storage on every instruction; saving is a separate, much rarer job.
- q: "Put these in order from fastest to slowest to read: RAM, L1 cache, hard disk, SSD."
  options: ["L1 cache, RAM, SSD, hard disk", "RAM, L1 cache, SSD, hard disk", "L1 cache, SSD, RAM, hard disk", "SSD, L1 cache, RAM, hard disk"]
  answer: A
  solution: |
    1. L1 cache is on the CPU: about 1 ns.
    2. RAM: about 100 ns.
    3. SSD: tens of microseconds (tens of thousands of ns).
    4. Hard disk: milliseconds (millions of ns), because parts must physically move.
    5. So **A**. B puts RAM before cache; C and D put storage before RAM.
- q: "A CPU runs at 2.5 GHz. How long is one clock cycle?"
  options: ["0.4 nanoseconds", "2.5 nanoseconds", "0.4 microseconds", "2.5 seconds"]
  answer: A
  solution: |
    1. 2.5 GHz = 2.5 × 10⁹ cycles per second.
    2. One cycle lasts 1 ÷ (2.5 × 10⁹) = 0.4 × 10⁻⁹ s = **0.4 ns**.
    3. B confuses cycles per second with time per cycle; C is 1,000 times too long; D is not even close.
:::

## Exercises

:::exercise [easy] Who does what?
Match each job to the part of the computer that does it. Set each variable to `"CPU"`,
`"RAM"` or `"storage"`.

1. Keeps your photos when the phone is switched off.
2. Adds two numbers.
3. Holds the web page you're reading right now so it can be worked on quickly.

```python starter
job1 = None
job2 = None
job3 = None
```
```python tests
assert None not in (job1, job2, job3), "Fill in all three."
norm = lambda s: str(s).strip().lower()
assert norm(job1) == "storage", "Job 1: which part keeps data without power?"
assert norm(job2) == "cpu", "Job 2: which part does arithmetic?"
assert norm(job3) == "ram", "Job 3: which part is the fast, temporary workspace?"
print("Correct!")
```

:::solution
```python
job1 = "storage"
job2 = "CPU"
job3 = "RAM"
```
Storage is non-volatile, so it keeps photos with the power off. The CPU's ALU does arithmetic.
RAM is the fast workspace holding whatever is in use right now.
:::
:::

:::exercise [easy] Ticks per second
A processor's clock runs at 3.2 GHz. How many clock cycles happen in one second? And in one
millisecond? (`3.2e9` is Python's way of writing 3.2 × 10⁹, if that helps.)

```python starter
per_second = None
per_millisecond = None
```
```python tests
assert None not in (per_second, per_millisecond), "Fill in both."
assert abs(per_second - 3.2e9) < 1, "Giga means a billion (10⁹)."
assert abs(per_millisecond - 3.2e6) < 1, "A millisecond is a thousandth of a second."
print("Correct!")
```

:::solution
```python
per_second = 3.2e9
per_millisecond = 3.2e6
```
Giga = 10⁹, so 3.2 GHz is 3,200,000,000 cycles per second. A millisecond is 1/1000 of a
second, so 3,200,000 cycles. In the time it takes you to blink (about 100 ms) the CPU ticks
320 million times.
:::
:::

:::exercise [medium] Program the toy CPU: add three numbers
Memory boxes 0, 1 and 2 hold 4, 9 and 7. Write a toy program that prints their sum (20) and
stops. Only change the `program` list; leave the machine alone.

```python starter
def run(program, memory, max_steps=200):
    acc, pc, output = 0, 0, []
    for step in range(max_steps):
        op, arg = program[pc]
        pc = pc + 1
        if op == "SET":     acc = arg
        elif op == "LOAD":  acc = memory[arg]
        elif op == "STORE": memory[arg] = acc
        elif op == "ADD":   acc = acc + memory[arg]
        elif op == "SUB":   acc = acc - memory[arg]
        elif op == "JUMPNZ":
            if acc != 0:
                pc = arg
        elif op == "PRINT": output.append(acc)
        elif op == "HALT":  break
    return output

# Change this list: each instruction is ("NAME", argument), or ("NAME", None).
program = [
    ("HALT", None),
]
print(run(program, [4, 9, 7, 0, 0, 0, 0, 0]))
```
```python tests
out = run(program, [4, 9, 7, 0, 0, 0, 0, 0])
assert out == [20], f"Your program printed {out}; it should print [20]."
out2 = run(program, [1, 2, 3, 0, 0, 0, 0, 0])
assert out2 == [6], "Use the numbers from memory (LOAD/ADD), not a fixed SET 20."
print("Correct!")
```

:::hint
`LOAD` the first box, then `ADD` each of the other two, then `PRINT`, then `HALT`.
:::

:::solution
```python
def run(program, memory, max_steps=200):
    acc, pc, output = 0, 0, []
    for step in range(max_steps):
        op, arg = program[pc]
        pc = pc + 1
        if op == "SET":     acc = arg
        elif op == "LOAD":  acc = memory[arg]
        elif op == "STORE": memory[arg] = acc
        elif op == "ADD":   acc = acc + memory[arg]
        elif op == "SUB":   acc = acc - memory[arg]
        elif op == "JUMPNZ":
            if acc != 0:
                pc = arg
        elif op == "PRINT": output.append(acc)
        elif op == "HALT":  break
    return output

program = [
    ("LOAD", 0),
    ("ADD", 1),
    ("ADD", 2),
    ("PRINT", None),
    ("HALT", None),
]
```
Trace: `LOAD 0` → acc = 4; `ADD 1` → 13; `ADD 2` → 20; `PRINT` outputs 20; `HALT`. The test
also runs your program on different numbers to make sure it really reads memory rather than
printing a fixed 20. Real programs work the same way: the instructions stay fixed while the
data changes.
:::
:::

:::exercise [medium] Average memory access time
A CPU finds what it needs in its cache 95% of the time, taking 1 ns. The other 5% of the time
it must go to RAM, taking 100 ns. Using the simple model
*average = (hit fraction × hit time) + (miss fraction × miss time)*, what is the average time per
access in nanoseconds? What would it be with **no** cache at all?

```python starter
with_cache = None
without_cache = None
```
```python tests
assert None not in (with_cache, without_cache), "Fill in both."
assert abs(with_cache - (0.95 * 1 + 0.05 * 100)) < 0.01, "0.95 × 1 + 0.05 × 100 = ?"
assert abs(without_cache - 100) < 0.01, "With no cache, every access goes to RAM."
print("Correct! Speed-up:", round(without_cache / with_cache, 1), "times")
```

:::solution
```python
with_cache = 5.95
without_cache = 100
```
1. Hits: 0.95 × 1 ns = 0.95 ns.
2. Misses: 0.05 × 100 ns = 5 ns.
3. Average: **5.95 ns**. Without a cache every access costs 100 ns.

So a cache that is tiny compared with RAM makes memory look about 17 times faster on average.
Notice also that the rare misses (5%) cost five times more in total than all the hits: that's
why programmers work hard to avoid cache misses.
:::
:::

:::exercise [hard] Program the toy CPU: multiply by repeated addition
The toy CPU has no multiply instruction. Write a program that computes 6 × 4 by adding 6 to a
running total four times, then prints the total (24). Memory starts as:
box 0 = 6 (the number to add), box 1 = 4 (how many times), box 2 = 0 (the total),
box 3 = 1 (the constant one).

```python starter
def run(program, memory, max_steps=500):
    acc, pc, output = 0, 0, []
    for step in range(max_steps):
        op, arg = program[pc]
        pc = pc + 1
        if op == "SET":     acc = arg
        elif op == "LOAD":  acc = memory[arg]
        elif op == "STORE": memory[arg] = acc
        elif op == "ADD":   acc = acc + memory[arg]
        elif op == "SUB":   acc = acc - memory[arg]
        elif op == "JUMPNZ":
            if acc != 0:
                pc = arg
        elif op == "PRINT": output.append(acc)
        elif op == "HALT":  break
    return output

program = [
    ("HALT", None),
]
print(run(program, [6, 4, 0, 1, 0, 0, 0, 0]))
```
```python tests
out = run(program, [6, 4, 0, 1, 0, 0, 0, 0])
assert out == [24], f"Your program printed {out}; it should print [24]."
out2 = run(program, [7, 3, 0, 1, 0, 0, 0, 0])
assert out2 == [21], f"With box 0 = 7 and box 1 = 3 it printed {out2}; it should print [21]. Read the numbers from memory."
print("Correct!")
```

:::hint
The loop body has two jobs. (1) total = total + 6: `LOAD 2`, `ADD 0`, `STORE 2`.
(2) count = count − 1: `LOAD 1`, `SUB 3`, `STORE 1`. Then `JUMPNZ 0` goes back to the start of
the loop while the count isn't zero. After the loop, load the total and print it.
:::

:::solution
```python
def run(program, memory, max_steps=500):
    acc, pc, output = 0, 0, []
    for step in range(max_steps):
        op, arg = program[pc]
        pc = pc + 1
        if op == "SET":     acc = arg
        elif op == "LOAD":  acc = memory[arg]
        elif op == "STORE": memory[arg] = acc
        elif op == "ADD":   acc = acc + memory[arg]
        elif op == "SUB":   acc = acc - memory[arg]
        elif op == "JUMPNZ":
            if acc != 0:
                pc = arg
        elif op == "PRINT": output.append(acc)
        elif op == "HALT":  break
    return output

program = [
    ("LOAD", 2),      # 0: acc = total
    ("ADD", 0),       # 1: acc = total + 6
    ("STORE", 2),     # 2: total = acc
    ("LOAD", 1),      # 3: acc = count
    ("SUB", 3),       # 4: acc = count - 1
    ("STORE", 1),     # 5: count = acc
    ("JUMPNZ", 0),    # 6: if count is not zero, loop again
    ("LOAD", 2),      # 7: acc = total
    ("PRINT", None),  # 8
    ("HALT", None),   # 9
]
```
Trace of the total and count after each pass: (6, 3), (12, 2), (18, 1), (24, 0). After the
fourth pass the accumulator holds the count, 0, so `JUMPNZ` falls through and we print 24.

The key insight is that the accumulator is the only place arithmetic happens, so every value
must be *loaded* into it, changed, and *stored* back. Real processors have more registers, but
they also spend much of their time moving data between registers and memory. Multiplying by
repeated addition takes about 7 × 4 = 28 instructions here; real CPUs have a multiply
instruction built in hardware.
:::
:::

:::exercise [hard] How long would it take?
A program must read 1 million small, scattered pieces of data. Using the approximate latencies
in the lesson (RAM 100 ns, SSD 60 µs, hard disk 7 ms) and assuming each read waits for the
previous one, how many **seconds** does it take if the data is in RAM? On an SSD? On a hard
disk?

```python starter
ram_seconds = None
ssd_seconds = None
hdd_seconds = None
```
```python tests
assert None not in (ram_seconds, ssd_seconds, hdd_seconds), "Fill in all three."
n = 1_000_000
assert abs(ram_seconds - n * 100e-9) < 0.01, "RAM: 1,000,000 × 100 nanoseconds."
assert abs(ssd_seconds - n * 60e-6) < 1, "SSD: 1,000,000 × 60 microseconds."
assert abs(hdd_seconds - n * 7e-3) < 10, "Hard disk: 1,000,000 × 7 milliseconds."
print("Correct!")
```

:::hint
Multiply 1,000,000 by each latency in seconds: 100 ns = 100 × 10⁻⁹ s, 60 µs = 60 × 10⁻⁶ s,
7 ms = 7 × 10⁻³ s.
:::

:::solution
```python
ram_seconds = 0.1
ssd_seconds = 60
hdd_seconds = 7000
```
1. RAM: 10⁶ × 10⁻⁷ s = **0.1 s**, a blink.
2. SSD: 10⁶ × 6 × 10⁻⁵ s = **60 s**, a minute.
3. Hard disk: 10⁶ × 7 × 10⁻³ s = **7,000 s**, nearly two hours.

The same work takes a tenth of a second or two hours depending purely on where the data lives.
This is why databases try hard to keep frequently used data in RAM, and why replacing a hard
disk with an SSD makes an old computer feel new. (Reading *large, consecutive* chunks is much
kinder to disks, because the head doesn't have to move between reads.)
:::
:::

:::summary
- The **CPU** does the work, **RAM** holds what is in use right now, **storage** keeps everything permanently: chef, countertop, pantry.
- The CPU repeats the **fetch–decode–execute** cycle billions of times a second, using simple instructions, **registers** and a **program counter**; jumps make loops possible.
- Clock speeds are roughly 2 to 5 GHz and chips have several **cores**; these numbers are approximate and change yearly.
- **RAM** is a long row of numbered boxes (**addresses**) holding both programs and data; it is fast but **volatile**.
- **Storage** (SSD, HDD) is non-volatile and much larger, but thousands to millions of times slower to reach.
- The **memory hierarchy** (registers, L1/L2/L3 **caches**, RAM, storage) trades size for speed; most slowness comes from waiting for data, and running out of RAM forces slow **swapping** to storage.
:::
