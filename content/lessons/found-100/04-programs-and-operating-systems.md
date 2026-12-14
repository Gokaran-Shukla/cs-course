---
title: "Programs and operating systems"
minutes: 55
objectives:
  - "Explain how a program written by a person becomes instructions a CPU can run"
  - "Tell a program from a process"
  - "List the main jobs of an operating system and explain what the kernel and system calls are"
  - "Simulate how an operating system shares one CPU among several programs with time slices"
  - "Explain how memory protection stops one crashing app from bringing down the others"
---

Right now your computer is probably playing music, checking for email, keeping a clock up to
date, showing this page and listening for your next keystroke, all at once. Open its task
manager and you'll typically find two or three *hundred* programs running. Yet its processor
has perhaps 8 cores, and each core can do only one thing at a time. Who decides which program
runs when? Who stops a buggy game from scribbling over your unsaved essay? The answer to both
is the most important program on the computer, the one you never open on purpose: the
**operating system**.

## From your idea to the CPU's instructions

In the last lesson you saw that a CPU only understands very simple instructions, each encoded
as a binary number. That's the CPU's native tongue, called **machine code**. Nobody wants to
write a web browser as billions of numbers, so people write programs in **programming
languages** such as Python, C, Java or JavaScript. What they type is called **source code**.

There are two main ways to get from source code to something a CPU can run:

* A **compiler** translates the whole program into machine code *in advance*, producing an
  **executable** file (on Windows, often a `.exe`). Running it later needs no translator.
  C, C++, Rust and Go usually work this way. It's like translating a whole book before
  publishing it.
* An **interpreter** is itself a program that reads your source code and carries it out
  *as it goes*. Python usually works this way (with a twist below). It's like having a live
  interpreter at a meeting, translating sentence by sentence.

```text
                compiler                         run later
 source code ─────────────▶ machine code file ─────────────▶ CPU
   (C, Rust)                  (executable)

                      interpreter (itself machine code)
 source code ──────▶ ┌────────────────────────────┐ ──────▶ CPU
   (Python)          │ reads, translates, runs    │
                     └────────────────────────────┘
```

The twist: Python first translates your code into a simpler, numbered instruction list called
**bytecode**, then a loop very like the fetch–decode–execute cycle carries out the bytecode.
Python's built-in `dis` module ("disassembler") lets you peek at it. Press **Run**:

```python run
import dis
dis.dis("total = price * 3 + 2")
```

You'll see a short list of tiny steps, something like "load the name `price`", "load the
constant 3", "multiply", "load the constant 2", "add", "store the result in `total`". (The
exact names vary between Python versions.) Notice how similar this is to the toy CPU from the
last lesson: load, operate, store. One line of Python became about half a dozen simple
instructions, and each of those becomes many machine instructions underneath.

## Programs and processes

A **program** is a set of instructions sitting in a file on storage. It does nothing on its
own, like a recipe in a closed cookbook.

A **process** is a program *being run*: the instructions loaded into memory, plus everything
that changes as it runs: its current position (the program counter), the values in its
registers, its data in memory, the files it has open. It's the recipe being cooked, with
half-chopped onions on the counter.

You can have one program and many processes. Open two separate windows of a text editor, or
two copies of a calculator, and there are two processes of the same program, each with its
own data. Each process gets a number from the operating system, its **process ID**, which is
how the system keeps track of it. A task manager's list looks something like this:

```text
  PID   NAME               CPU    MEMORY
  1     init / launchd      0.0%     12 MB
  312   window manager      1.2%    180 MB
  1840  music player        0.8%    210 MB
  2201  web browser         4.1%    950 MB
  2202  web browser (tab)   2.3%    310 MB
  2209  web browser (tab)   0.0%    240 MB
  3077  calculator          0.0%     35 MB
  3078  calculator          0.0%     34 MB    ← same program, second process
```

(Modern browsers deliberately run each tab, or group of tabs, as a separate process, so that
one misbehaving page can't crash the whole browser. You'll see why that works in a moment.)

## The operating system: the computer's manager

An **operating system** (**OS**) is the software that manages the computer's hardware and
provides services to all the other programs. Windows, macOS, Linux, Android and iOS are
operating systems. (Android is built on the Linux kernel, and iOS and macOS share a common
core called Darwin.)

A good analogy is an **air traffic controller**. Planes (programs) all want to use the same
runways (CPU cores) and airspace (memory). Left alone, they'd collide. The controller decides
who goes when, keeps them apart, and handles the radio (devices) so that pilots don't have to.

| Job | What the OS does | Analogy |
|---|---|---|
| Share the CPU | decides which process runs on which core, and for how long | runway schedule |
| Share memory | gives each process its own region, keeps them apart, swaps to disk when full | separate parking stands |
| Manage storage | organises bytes on the disk into files and folders | the airport's lost-and-found register |
| Drive devices | talks to keyboard, screen, Wi-Fi, printer through **drivers** | the radio operator |
| Security | user accounts, passwords, permissions | passport control |
| User interface | windows, icons, the home screen, the command line | the departure board |

A **driver** is a small piece of software that knows how to talk to one specific kind of
device. Thanks to drivers, a program that wants to print doesn't need to know the make of your
printer: it asks the OS, and the OS uses the right driver.

### The kernel and system calls

The heart of the OS is the **kernel**: the part that runs with full control of the hardware.
The CPU itself enforces two levels of privilege. Code in **kernel mode** may do anything:
touch any memory, talk to any device. Code in **user mode**, which includes every app you
install, may not. When an app needs something only the kernel may do, such as reading a file,
sending data over the network, or showing something on screen, it must *ask*, by making a
**system call**.

```text
   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
   │   browser    │  │ music player │  │   your game  │      user mode
   └──────┬───────┘  └──────┬───────┘  └──────┬───────┘      (restricted)
          │ "open file"     │ "play sound"    │ "read key"
 ═════════▼═════════════════▼═════════════════▼══════════   system calls
   ┌────────────────────────────────────────────────────┐
   │                      KERNEL                        │    kernel mode
   │  scheduler · memory manager · file system · drivers│    (full control)
   └────────────────────────┬───────────────────────────┘
                            ▼
         CPU · RAM · disk · keyboard · screen · network        hardware
```

Even `print("Hello")` ends in a system call. Python's `print` hands the text to the operating
system with a "write" system call, and the OS decides how to get it onto your screen (or, on
this web page, into the output box). You can see a step closer to that call here:

```python run
import sys
sys.stdout.write("Hello from a lower level\n")   # roughly what print does for you
print("The OS actually puts both lines on the screen.")
```

:::example What happens when you double-click an app
**Problem.** Describe, step by step, what happens between double-clicking a game's icon and
the game appearing on screen.

**Plan.** Follow the request from the user interface down to the hardware and back, naming
which OS job is involved at each step.

**Solution.**

1. **Input.** The mouse sends a signal; its driver reports a double-click at a position; the
   window system sees it landed on the game's icon.
2. **Find the program.** The OS looks up the icon's file in the **file system** on storage.
3. **Create a process.** The kernel creates a new process with a fresh process ID and its own
   empty memory space.
4. **Load.** The kernel copies the program's machine code (and the libraries it needs) from
   storage into RAM. On our time scale from lesson 3, this is the slow part: storage is far
   slower than RAM.
5. **Schedule.** The kernel's **scheduler** adds the process to the list of things ready to
   run and, soon, sets a core's program counter to the game's first instruction.
6. **Run and ask.** The game runs in user mode. Whenever it needs a window, a picture file, a
   sound or keyboard input, it makes system calls, and the kernel uses the right drivers.
7. **Show.** The graphics driver puts the game's window on screen.

**Check.** Every OS job from the table appears at least once: input devices, file system,
memory, CPU scheduling, drivers and the user interface. All this typically takes from a fraction
of a second to a few seconds, most of it spent loading from storage.
:::

## Sharing the CPU: time slices

Two hundred processes, eight cores. The trick is that most processes are idle most of the time,
waiting for a key press, a network packet or a timer, and the ones that do want the CPU take
turns *so quickly* that they all seem to run at once. This is called **multitasking**.

The kernel's **scheduler** lets a process run for a short **time slice** (typically a few
milliseconds), then a hardware timer interrupts the CPU and hands control back to the kernel.
The kernel saves the process's registers and program counter, loads another process's saved
ones, and lets that one run. Swapping one process for another is called a **context switch**.
Since a few milliseconds is millions of instructions, each process gets real work done in its
turn, and with hundreds of turns a second, your music never stutters while you type.

The simplest fair scheme is **round robin**: queue the processes and give each one slice in
turn, sending unfinished ones to the back of the queue. The program below simulates it on one
core. Each process needs some total amount of CPU time; the slice is 2 ms. Run it and follow
the timeline:

```python run
from collections import deque

def round_robin(jobs, slice_ms):
    queue = deque(jobs.items())          # (name, time still needed)
    clock, finished = 0, {}
    while queue:
        name, left = queue.popleft()
        run_for = min(slice_ms, left)
        print(f"t={clock:2} to {clock + run_for:2} ms: {name} runs")
        clock += run_for
        if left - run_for > 0:
            queue.append((name, left - run_for))   # not done: back of the queue
        else:
            finished[name] = clock
            print(f"            {name} finishes at t={clock} ms")
    return finished

print(round_robin({"A": 5, "B": 2, "C": 3}, slice_ms=2))
```

The output is the whole story: A runs 0 to 2, B runs 2 to 4 and finishes, C runs 4 to 6, A
again 6 to 8, C finishes at 9, A finishes at 10. (Real schedulers, such as the one in Linux,
are cleverer: they give priority to interactive programs, track how much CPU each has had,
and spread work over many cores. But the basic idea is this.)

:::example Why round robin feels faster
**Problem.** One long job, A, needs 8 ms of CPU. Two short jobs, B and C, need 1 ms each.
Compare the average finishing time if the jobs run one after another in the order A, B, C
(called **first come, first served**) with round robin using a 1 ms slice.

**Plan.** Work out each job's finishing time under both schemes, then average.

**Solution.**

1. First come, first served: A runs 0 to 8, B 8 to 9, C 9 to 10. Finish times 8, 9, 10.
   Average (8 + 9 + 10) ÷ 3 = **9 ms**.
2. Round robin: A runs 0 to 1, B runs 1 to 2 (done at 2), C runs 2 to 3 (done at 3), then A
   runs alone 3 to 10. Finish times A = 10, B = 2, C = 3. Average (10 + 2 + 3) ÷ 3 = **5 ms**.

```python run
from collections import deque

def round_robin(jobs, slice_ms):
    queue = deque(jobs.items())
    clock, finished = 0, {}
    while queue:
        name, left = queue.popleft()
        run_for = min(slice_ms, left)
        clock += run_for
        if left - run_for > 0:
            queue.append((name, left - run_for))
        else:
            finished[name] = clock
    return finished

rr = round_robin({"A": 8, "B": 1, "C": 1}, slice_ms=1)
print("Round robin finish times:", rr, "average:", sum(rr.values()) / 3)
fcfs = round_robin({"A": 8, "B": 1, "C": 1}, slice_ms=100)   # a huge slice = no sharing
print("First come, first served:", fcfs, "average:", sum(fcfs.values()) / 3)
```

**Check.** The total work is 10 ms either way, so the last job finishes at 10 in both. But round
robin lets the short jobs finish almost immediately, at the cost of A finishing 2 ms later.
This is why your computer stays responsive: a quick task, like drawing the letter you just
typed, never waits behind a long one, like a video export. The price is a little overhead for
each context switch.
:::

## Sharing memory: every process in its own bubble

If every process could write anywhere in RAM, one buggy program could overwrite another's
data, or the kernel itself. So the OS and the CPU work together to give each process the
illusion that it has a huge memory **all to itself**, starting at address 0. This is
**virtual memory**.

Each process uses **virtual addresses**. A part of the CPU called the **memory management
unit** (**MMU**) translates every virtual address into a real **physical address** in RAM,
using a table that the kernel keeps for that process (the **page table**). Memory is handled in
chunks called **pages**, usually 4 KiB each.

```text
   Process A's view              Real RAM                Process B's view
   (virtual pages)            (physical pages)           (virtual pages)
   ┌──────────┐                 ┌─────────┐                ┌──────────┐
   │ page 0   │───────┐         │ frame 0 │  ┌─────────────│ page 0   │
   ├──────────┤       │         ├─────────┤  │             ├──────────┤
   │ page 1   │────┐  └────────▶│ frame 1 │  │      ┌──────│ page 1   │
   └──────────┘    │            ├─────────┤  │      │      └──────────┘
                   │            │ frame 2 │◀─┘      │
                   │            ├─────────┤         │
                   └───────────▶│ frame 3 │         │
                                ├─────────┤         │
                                │ frame 4 │◀────────┘
                                └─────────┘
   Both think they have "page 0", but they land in different places.
```

Because a process can only reach physical pages listed in *its own* table, it simply has no
way to name another process's memory. If a program tries to use an address that isn't in its
table, the MMU raises an alarm, the kernel steps in, and that program alone is stopped: a
**crash** (on Linux and macOS, a "segmentation fault"). Every other process carries on. This is
why a crashing app no longer takes down the whole computer, as it often did in the 1980s and
early 1990s, before home computers had this protection.

Virtual memory has a second benefit: the kernel can quietly move a rarely used page out to
storage and mark it "not in RAM". That's the **swapping** you met in the last lesson.

Here's a toy translation with pages of 1,000 bytes (real pages are 4,096, but round numbers make
it easy to follow):

```python run
PAGE = 1000
page_table = {0: 7, 1: 3, 2: 9}      # this process's virtual page -> physical frame

def translate(virtual):
    page, offset = virtual // PAGE, virtual % PAGE
    if page not in page_table:
        return f"virtual {virtual}: page {page} is not this process's -> CRASH (only this process)"
    physical = page_table[page] * PAGE + offset
    return f"virtual {virtual}: page {page}, offset {offset} -> physical {physical}"

for address in [42, 1234, 2999, 5000]:
    print(translate(address))
```

## Starting up: from power button to home screen

When you press the power button, RAM is empty and there is no OS running. How does it start?
Through a chain of ever-larger programs, each loading the next. This is called **booting**,
from the old phrase "pulling yourself up by your bootstraps".

```text
 power on
    │
    ▼
 1. FIRMWARE (UEFI or BIOS), stored in a chip on the motherboard: tests the hardware,
    finds a storage device to start from
    │
    ▼
 2. BOOTLOADER, read from storage: knows where the OS kernel lives and loads it into RAM
    │
    ▼
 3. KERNEL starts: detects hardware, loads drivers, sets up memory management
    │
    ▼
 4. FIRST PROCESS (systemd on most Linux, launchd on macOS): starts the background services
    │
    ▼
 5. LOGIN SCREEN, then your desktop or home screen
```

:::warning Common mistakes
1. **Thinking the OS is the desktop.** The windows and icons are only the visible tip; most of
   the OS is the kernel and background services you never see.
2. **Thinking a program and a process are the same thing.** The program is the file; a process
   is one running instance of it. One program can have many processes.
3. **Thinking that on one core, programs really run at the same time.** They take turns very
   quickly; it only *looks* simultaneous. Truly simultaneous running needs several cores.
4. **Thinking apps talk to hardware directly.** Ordinary apps run in user mode and must ask the
   kernel through system calls; that's what keeps the system safe.
5. **Thinking a crash in an app means the OS is broken.** Memory protection deliberately stops
   just the faulty process. A crash in the *kernel* (a "blue screen" on Windows, a "kernel
   panic" on Linux and macOS) is different and does stop everything.
:::

:::quiz Quick check
- q: "You open two separate windows of the same calculator app. How many programs and processes are there?"
  options: ["1 program, 1 process", "1 program, 2 processes", "2 programs, 2 processes", "2 programs, 1 process"]
  answer: B
  solution: |
    1. The calculator program is one file on storage, so there is **1 program**.
    2. Each window you open is a separate running instance with its own memory: **2 processes**.
    3. So **B**. C counts the windows as different programs; A and D ignore that each run is its own process.
- q: "Which of these are jobs of an operating system? Select all that apply."
  type: multi
  options: ["Deciding which process runs on the CPU next", "Keeping processes from reading each other's memory", "Checking the spelling in your essay", "Talking to the printer through a driver"]
  answer: [A, B, D]
  solution: |
    1. A is CPU scheduling: an OS job.
    2. B is memory protection: an OS job.
    3. C is done by an application (the word processor), not the OS.
    4. D is device management through drivers: an OS job.
    5. So **A, B and D**.
- q: "Why can an ordinary app NOT read a file directly from the disk hardware?"
  options: ["Files are encrypted", "Apps run in user mode and must ask the kernel with a system call", "The CPU has no instruction for reading", "Only the bootloader can read the disk"]
  answer: B
  solution: |
    1. The CPU enforces two privilege levels; apps run in restricted user mode.
    2. Touching devices directly is only allowed in kernel mode, so the app asks the kernel through a system call: **B**.
    3. A is not generally true; C is false (the kernel's code reads the disk using CPU instructions); D is false (the bootloader only starts the system).
- q: "Jobs A (3 ms) and B (1 ms) arrive in that order. With round robin and a 1 ms slice, when does B finish?"
  options: ["At 1 ms", "At 2 ms", "At 4 ms", "At 3 ms"]
  answer: B
  solution: |
    1. A runs from 0 to 1 ms (2 ms left), then goes to the back of the queue.
    2. B runs from 1 to 2 ms and is done: it finishes at **2 ms**.
    3. A would be B's time only if B went first; C is when A finishes; D mistakes when A's second turn ends.
:::

## Exercises

:::exercise [easy] Program or process?
Answer with numbers. You run the same video player program three times to watch three
different films. How many programs are involved, and how many processes?

```python starter
programs = None
processes = None
```
```python tests
assert None not in (programs, processes), "Fill in both."
assert programs == 1, "There is only one video player file on storage."
assert processes == 3, "Each time you run it, the OS creates a new process."
print("Correct!")
```

:::solution
```python
programs = 1
processes = 3
```
One program file, three running instances, each with its own process ID, its own memory and
its own position in its own film.
:::
:::

:::exercise [easy] Which part of the OS?
For each situation, name the OS job involved. Set each variable to one of `"scheduling"`,
`"memory"`, `"files"`, `"drivers"`, `"security"`.

1. You plug in a new printer and it works straight away.
2. A program asks to open `holiday.jpg` from the Pictures folder.
3. Your music keeps playing smoothly while you browse.
4. Your little brother can't open your files from his account.

```python starter
s1 = None
s2 = None
s3 = None
s4 = None
```
```python tests
assert None not in (s1, s2, s3, s4), "Fill in all four."
n = lambda s: str(s).strip().lower()
assert n(s1) == "drivers", "1: which part knows how to talk to a particular device?"
assert n(s2) == "files", "2: which part finds named data on storage?"
assert n(s3) == "scheduling", "3: which part shares the CPU among programs?"
assert n(s4) == "security", "4: which part checks who may read what?"
print("Correct!")
```

:::solution
```python
s1 = "drivers"
s2 = "files"
s3 = "scheduling"
s4 = "security"
```
1. The OS finds and loads a **driver** for the printer. 2. The **file system** turns the name
into the right bytes on storage. 3. The **scheduler** gives the music player regular time
slices. 4. **Permissions** attached to user accounts stop other users reading your files.
:::
:::

:::exercise [medium] Round robin by hand
Three jobs arrive in the order A, B, C. A needs 4 ms of CPU, B needs 3 ms, C needs 1 ms. Using
round robin with a **2 ms** slice on one core, at what time does each job finish? Work it out
by hand (draw a timeline), then check with the simulator earlier on this page.

```python starter
finish_A = None
finish_B = None
finish_C = None
```
```python tests
assert None not in (finish_A, finish_B, finish_C), "Fill in all three."
assert finish_C == 5, "C: it gets its first turn after A's and B's first slices (2 + 2 ms) and needs just 1 ms."
assert finish_A == 7, "A: after its first slice it needs 2 ms more; when does its second turn come?"
assert finish_B == 8, "B: it needs 1 ms more after its first slice, and it's last in the queue."
print("Correct!")
```

:::hint
Timeline: A 0–2, then B 2–4, then C 4–?, then back to A…
:::

:::solution
```python
finish_A = 7
finish_B = 8
finish_C = 5
```
1. 0–2: A runs (2 ms left), back of queue: B, C, A.
2. 2–4: B runs (1 ms left), back of queue: C, A, B.
3. 4–5: C runs its 1 ms and **finishes at 5**.
4. 5–7: A runs its last 2 ms and **finishes at 7**.
5. 7–8: B runs its last 1 ms and **finishes at 8**.

Total work is 4 + 3 + 1 = 8 ms, so the last job must finish at 8: a quick check on any schedule.
:::
:::

:::exercise [medium] Translating an address
A process has the page table below, with pages of 1,000 bytes (as in the toy translation
above). What physical address does virtual address **2,345** map to? And what happens if the
process uses virtual address **3,100**? Put the physical address in `physical` and either
`"crash"` or `"ok"` in `second`.

```text
 virtual page → physical frame
      0       →       4
      1       →       8
      2       →       6
```

```python starter
physical = None
second = None
```
```python tests
assert None not in (physical, second), "Fill in both."
assert physical == 6 * 1000 + 345, "Split 2,345 into page and offset, look up the page's frame, then add the offset."
assert str(second).strip().lower() == "crash", "Page 3 isn't in this process's table."
print("Correct!")
```

:::solution
```python
physical = 6345
second = "crash"
```
1. 2,345 ÷ 1,000 = page **2**, offset **345**.
2. The table maps page 2 to frame 6, which starts at physical address 6,000.
3. Physical address = 6,000 + 345 = **6,345**.
4. 3,100 is page 3, offset 100. Page 3 isn't in the table, so the MMU raises a fault and the
   kernel stops this process: a **crash**, but only of this process.

The offset never changes in translation; only the page number is swapped for a frame number.
That's what makes translation fast enough to do on every single memory access.
:::
:::

:::exercise [hard] Fairness versus finishing time
Four jobs arrive together, in the order A, B, C, D, needing 6, 2, 1 and 3 ms. Compute the
**average finishing time** under (1) first come, first served (run each to completion, in
order) and (2) round robin with a 1 ms slice. Use the simulator above to check, but work at
least the first one out by hand.

```python starter
fcfs_average = None
rr_average = None
```
```python tests
assert None not in (fcfs_average, rr_average), "Fill in both."
assert abs(fcfs_average - (6 + 8 + 9 + 12) / 4) < 0.01, "FCFS finish times: A at 6, then B, C, D one after another."
from collections import deque
def _rr(jobs, s):
    q = deque(jobs.items()); t = 0; f = {}
    while q:
        n_, l = q.popleft(); r = min(s, l); t += r
        if l - r > 0: q.append((n_, l - r))
        else: f[n_] = t
    return f
rr = _rr({"A": 6, "B": 2, "C": 1, "D": 3}, 1)
assert abs(rr_average - sum(rr.values()) / 4) < 0.01, "Round robin: draw the 1 ms turns A B C D A B D A D A A A and note when each job ends."
print("Correct!")
```

:::hint
Round robin with a 1 ms slice: the order of turns is A, B, C, D, A, B, D, A, D, A, A, A
(C drops out after its first turn, B after its second). Note the time at the end of each job's
last turn.
:::

:::solution
```python
fcfs_average = 8.75
rr_average = 7.5
```
**First come, first served:** A 0–6, B 6–8, C 8–9, D 9–12. Finish times 6, 8, 9, 12; average
35 ÷ 4 = **8.75 ms**.

**Round robin, 1 ms:**

| Time | 0–1 | 1–2 | 2–3 | 3–4 | 4–5 | 5–6 | 6–7 | 7–8 | 8–9 | 9–10 | 10–11 | 11–12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Runs | A | B | C ✓ | D | A | B ✓ | D | A | D ✓ | A | A | A ✓ |

Finish times: C = 3, B = 6, D = 9, A = 12. Average 30 ÷ 4 = **7.5 ms**.

Round robin wins on average here, and above all the *short* jobs finish far sooner (C at 3
instead of 9). But it's not always better: if all jobs were the same length, round robin would
make every job finish late, near the end. (Try `{"A": 3, "B": 3, "C": 3}` in the simulator.)
The scheduler that would minimise the average is "shortest job first", but the OS rarely knows
in advance how long a job will take. Real schedulers balance responsiveness, fairness and
overhead, and it's an active area of research.
:::
:::

:::exercise [hard] Why doesn't one crash take everything down?
A game has a bug: it tries to write to a memory address it was never given. Explain, step by
step, what the hardware and the operating system do, and why your unsaved document in a word
processor is safe. Then explain why a bug in a *driver* is more dangerous.

:::solution
1. The game runs in **user mode** and uses **virtual addresses**.
2. Every memory access goes through the **MMU**, which looks the address up in the game's own
   **page table**.
3. The bad address isn't in the game's table, so the MMU can't translate it and raises a
   **fault**: the CPU stops running the game and jumps into the **kernel**.
4. The kernel sees an illegal access by this process and terminates it (on Linux/macOS a
   "segmentation fault"; on Windows an "application has stopped working" message). It frees
   the game's memory.
5. The word processor is a different process with a different page table. The game never had
   any way to name the word processor's physical memory, so the document was never at risk.
   The scheduler simply carries on giving the remaining processes their time slices.

A **driver**, by contrast, usually runs **inside the kernel**, in kernel mode, where these
protections don't apply. A driver bug can overwrite the kernel's own data, and the only safe
thing the OS can do is stop everything: a Windows "blue screen" or a Linux/macOS "kernel panic".
That's why operating systems increasingly try to run drivers in user mode, and why a single
faulty driver update can crash huge numbers of computers at once, as a security-software update
did to millions of Windows machines in July 2024.
:::
:::

:::summary
- People write **source code**; a **compiler** translates it to **machine code** in advance, while an **interpreter** carries it out as it goes. Python compiles to **bytecode** and interprets that.
- A **program** is instructions in a file; a **process** is a program running, with its own memory, registers and **process ID**.
- The **operating system** manages hardware and serves programs: CPU scheduling, memory, files, **drivers**, security and the user interface. Its core, the **kernel**, runs in privileged **kernel mode**; apps run in **user mode** and ask for services with **system calls**.
- **Multitasking** shares the CPU by giving processes short **time slices** with fast **context switches**; **round robin** is the simplest fair scheduler.
- **Virtual memory** gives each process its own address space; the **MMU** translates addresses through a **page table**, so a bad access crashes only the faulty process.
- **Booting** is a chain: firmware → bootloader → kernel → first process → login.
:::
