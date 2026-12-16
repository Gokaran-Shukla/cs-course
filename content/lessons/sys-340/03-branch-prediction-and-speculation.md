---
title: "Branch prediction and speculation"
minutes: 120
objectives:
  - "Compute the cost of branch mispredictions in a wide, deep pipeline"
  - "Implement and compare bimodal, local-history, gshare and tournament predictors on branch traces"
  - "Explain branch target buffers, return address stacks and modern predictors such as TAGE and perceptrons"
  - "Describe how speculative execution and recovery work with a reorder buffer"
  - "Explain how Spectre turns speculation into an information leak through the cache"
---

Sort an array of random bytes, then run a loop that adds up only the elements above 127. On a
typical desktop the loop runs several times faster on the *sorted* array than on the unsorted one,
although it executes exactly the same instructions on exactly the same values. The difference is a
single `if`. On sorted data its outcome is "no, no, no, ..., yes, yes, yes", which the processor
predicts almost perfectly; on random data it is a coin toss, and every wrong guess throws away
dozens of instructions of work. This is one of the most viewed programming questions ever asked
online, and the answer is the subject of this lesson: how processors guess the future, how good
those guesses are, and what happens, sometimes dangerously, when they are wrong.

## Why prediction matters more as cores get faster

In sys-240's five-stage pipeline, a mispredicted branch cost 2 cycles. In the out-of-order cores
of lesson 2, a branch is resolved only when it *executes*, which can be 15 or more stages after it was
fetched, and the front end has been fetching 4 to 8 instructions per cycle all that time. Every one of
them is on the wrong path and must be **flushed**. The **misprediction penalty** is therefore measured
in *issue slots*, not just cycles:

$$ \text{slots lost per misprediction} \approx W \times P, $$

where $W$ is the width and $P$ the penalty in cycles. A 6-wide core with a 17-cycle penalty loses
about 100 instruction slots each time.

The effect on performance is easy to estimate. If a fraction $b$ of instructions are branches and a
fraction $m$ of those are mispredicted,

$$ \text{CPI} = \text{CPI}_{\text{base}} + b \times m \times P. $$

```python run
def cpi(base_cpi, branch_frac, mispredict_rate, penalty):
    return base_cpi + branch_frac * mispredict_rate * penalty

# a 4-wide core that would otherwise reach IPC 3 (CPI 0.333), 20% branches, 17-cycle penalty
for acc in (0.90, 0.95, 0.98, 0.99, 0.995):
    c = cpi(1 / 3, 0.20, 1 - acc, 17)
    print(f"accuracy {acc:6.1%}: CPI {c:.3f}  IPC {1 / c:.2f}")
```

Going from 90% to 99% accuracy almost doubles the speed of this core, and even the step from
95% to 99% is worth more than a third. That is why predictor design
is one of the most intensely engineered parts of a modern processor, and why a few tenths of a
percent of accuracy are worth fighting for.

A branch needs two predictions, both made at **fetch** time, before the instruction has even been
decoded:

1. **Direction**: taken or not taken (for conditional branches).
2. **Target**: where to fetch next if taken. A **branch target buffer** (**BTB**) is a cache indexed
   by the fetch address that remembers the targets of recently taken branches. A hit in the BTB tells
   the front end both "this is a branch" and "go here".

Function returns are special: one `ret` instruction jumps to many different places. A **return
address stack** (**RAS**) pushes the return address at each `call` and pops it at each `ret`,
predicting returns almost perfectly until the stack overflows in deep recursion.

## Counters: the bimodal predictor

You met the **2-bit saturating counter** in sys-240: a counter from 0 to 3, predicting taken at 2 or
3, incremented on taken and decremented on not taken, so that one surprise does not flip it. A
**bimodal predictor** is a table of such counters indexed by low bits of the branch address (the PC).
It captures each branch's *bias*: a loop branch that is almost always taken, an error check that is
almost never taken.

What it cannot capture is a *pattern*. A branch that goes taken, taken, not taken, taken, taken, not
taken, ... is taken two-thirds of the time, and a counter predicts "taken" every time: 67% accuracy.
Yet the pattern is perfectly regular. To do better, a predictor must look at **history**.

## Two-level predictors: local and global history

A **two-level adaptive predictor**, invented by Tse-Yu Yeh and Yale Patt in 1991, keeps a **history**
of recent outcomes and uses it to choose which counter to consult. The counter for history
"taken, taken" learns what happens after two takens; the counter for "taken, not taken" learns what
happens after that.

* **Local history**: each branch keeps its own **branch history register** of its last $h$ outcomes.
  This captures per-branch patterns like loops with a fixed trip count.
* **Global history**: a single **global history register** (**GHR**) holds the last $h$ outcomes of
  *all* branches. This captures **correlation** between different branches:

```c
if (x > 0) { ... }          // branch A
if (y == 3) { ... }         // branch B
if (x > 0 && z) { ... }     // branch C: if A was not taken, C is certainly not taken
```

Scott McFarling's **gshare** (1993) is the classic global predictor: it indexes one table of 2-bit
counters with the PC **XOR**ed with the global history, which spreads the different (branch, history)
pairs across the table. A **tournament predictor** runs a local and a global predictor side by side
and uses a third table of counters, the **chooser**, to learn for each branch which of the two to
believe. The Alpha 21264 (1998) used exactly this design.

```python run
import random

def bump(c, taken):                       # 2-bit saturating counter update
    return min(3, c + 1) if taken else max(0, c - 1)

class Bimodal:
    def __init__(self, bits=10):
        self.mask, self.table = (1 << bits) - 1, [2] * (1 << bits)
    def predict(self, pc):
        return self.table[(pc >> 2) & self.mask] >= 2
    def update(self, pc, taken):
        i = (pc >> 2) & self.mask
        self.table[i] = bump(self.table[i], taken)

class Local:
    def __init__(self, bits=10, hist_bits=8):
        self.mask, self.hmask = (1 << bits) - 1, (1 << hist_bits) - 1
        self.hist = [0] * (1 << bits)            # one history register per branch
        self.table = [2] * (1 << hist_bits)      # counters indexed by that history
    def predict(self, pc):
        return self.table[self.hist[(pc >> 2) & self.mask]] >= 2
    def update(self, pc, taken):
        b = (pc >> 2) & self.mask
        h = self.hist[b]
        self.table[h] = bump(self.table[h], taken)
        self.hist[b] = ((h << 1) | taken) & self.hmask

class GShare:
    def __init__(self, bits=10, hist_bits=8):
        self.mask, self.hmask = (1 << bits) - 1, (1 << hist_bits) - 1
        self.table, self.ghr = [2] * (1 << bits), 0
    def index(self, pc):
        return ((pc >> 2) ^ self.ghr) & self.mask
    def predict(self, pc):
        return self.table[self.index(pc)] >= 2
    def update(self, pc, taken):
        i = self.index(pc)
        self.table[i] = bump(self.table[i], taken)
        self.ghr = ((self.ghr << 1) | taken) & self.hmask

class Tournament:
    def __init__(self):
        self.loc, self.glob, self.choice = Local(), GShare(), [2] * 1024   # >= 2: trust global
    def predict(self, pc):
        use_global = self.choice[(pc >> 2) & 1023] >= 2
        return self.glob.predict(pc) if use_global else self.loc.predict(pc)
    def update(self, pc, taken):
        pl, pg = self.loc.predict(pc), self.glob.predict(pc)
        if pl != pg:                                  # train the chooser only on disagreement
            i = (pc >> 2) & 1023
            self.choice[i] = bump(self.choice[i], pg == taken)
        self.loc.update(pc, taken)
        self.glob.update(pc, taken)

def accuracy(pred, trace):
    right = 0
    for pc, taken in trace:
        right += pred.predict(pc) == taken
        pred.update(pc, taken)
    return right / len(trace)

rng = random.Random(1)
traces = {}
traces["loop of 4"] = [(0x400, j < 3) for _ in range(500) for j in range(4)]
traces["pattern TTN"] = [(0x700, b) for _ in range(700) for b in (True, True, False)]
corr = []
for _ in range(3000):
    x = rng.random() < 0.5
    corr += [(0x500, x), (0x5C0, rng.random() < 0.5), (0x580, x)]   # A, B random, C = A
traces["correlated"] = corr
traces["random"] = [(0x600, rng.random() < 0.5) for _ in range(3000)]

print(f"{'trace':12}" + "".join(f"{P.__name__:>12}" for P in (Bimodal, Local, GShare, Tournament)))
for name, tr in traces.items():
    print(f"{name:12}" + "".join(f"{accuracy(P(), tr):12.1%}" for P in (Bimodal, Local, GShare, Tournament)))
```

What each row teaches:

* **Loop of 4** (taken three times, then not taken): the bimodal predictor gets 75%, missing every
  exit. Both history predictors learn that after "taken, taken, taken" comes "not taken": almost 100%.
* **Pattern TTN**: the counter is stuck at 67%; history predictors learn it.
* **Correlated**: branches A and B are random, but C always repeats A. The best possible accuracy is
  $(0.5 + 0.5 + 1)/3 \approx 66.7\%$. Bimodal and local get 50 to 57% because C on its own looks
  random; only global history, which contains A's outcome when C is predicted, gets close to the
  limit. The tournament predictor learns to trust the global component.
* **Random**: nobody can beat 50% on a fair coin. Data-dependent branches like the sorting example
  can only be fixed in software, by removing the branch (next worked example).

:::example Removing an unpredictable branch
**Problem.** The loop `for v in data: if v >= 128: total += v` runs on random bytes. How many
mispredictions does a bimodal predictor make on random data and on sorted data, and how can the code
avoid the branch altogether?

**Plan.** Simulate the predictor on the branch's outcomes in both cases. Then rewrite the body
without a conditional branch: compute a mask from the comparison and use arithmetic. Compilers do
this with a **conditional move** (`cmov` on x86, `csel` on Arm) or vector instructions; RISC-V's base
ISA has no conditional move, but `slt` (set if less than) and arithmetic do the same job.

**Solve.**

1. On random data the outcome is random: about half are mispredicted.
2. On sorted data the outcome is "not taken" for the first half and "taken" for the second: the
   counter is wrong only around the switch.
3. Branch-free version: `mask = -(v >= 128)` is all ones (−1) when true and 0 when false, so
   `total += v & mask` adds `v` or 0 without any branch.

```python run
import random

class Bimodal:
    def __init__(self, bits=10):
        self.mask, self.table = (1 << bits) - 1, [2] * (1 << bits)
    def predict(self, pc):
        return self.table[(pc >> 2) & self.mask] >= 2
    def update(self, pc, taken):
        i = (pc >> 2) & self.mask
        self.table[i] = min(3, self.table[i] + 1) if taken else max(0, self.table[i] - 1)

def mispredictions(data):
    p, wrong = Bimodal(), 0
    for v in data:
        taken = v >= 128
        wrong += p.predict(0x1000) != taken
        p.update(0x1000, taken)
    return wrong

rng = random.Random(42)
data = [rng.randrange(256) for _ in range(100_000)]
for name, d in (("random", data), ("sorted", sorted(data))):
    m = mispredictions(d)
    print(f"{name:7}: {m:6} mispredictions ({m / len(d):.1%}); "
          f"at 17 cycles each, about {m * 17:,} cycles lost")

total_branchy = sum(v for v in data if v >= 128)
total_free = 0
for v in data:
    mask = -(v >= 128)            # -1 (all ones) or 0
    total_free += v & mask
print("branch-free total equals branchy total:", total_free == total_branchy)
```

**Check.** About 50% mispredictions on random data against a few on sorted data: roughly 850,000
cycles lost for 100,000 elements, around 8.5 cycles per element just on mispredictions, which is why
the unsorted loop is several times slower. The branch-free version does a little more arithmetic per
element but never mispredicts. It is not always a win: when the branch *is* predictable, the branchy
version skips the work, so compilers use heuristics (and profile data) to decide.
:::

:::example How long should the history be?
**Problem.** A program's inner loop runs 7 iterations; after each run of the loop, a data-dependent branch
`x` is taken at random, and a second branch is always the opposite of `x`. Which global history length
should a gshare predictor (4,096 counters) use, and what is the best accuracy any predictor could reach?

**Plan.** Work out the limit first: per outer iteration there are 9 branches; the loop branch and the
correlated branch are predictable in principle, `x` is a coin toss. Then sweep the history length in
simulation.

**Solve.**

```python run
import random

class GShare:
    def __init__(self, bits=12, hist_bits=8):
        self.mask, self.hmask = (1 << bits) - 1, (1 << hist_bits) - 1
        self.table, self.ghr = [2] * (1 << bits), 0
    def index(self, pc):
        return ((pc >> 2) ^ self.ghr) & self.mask
    def predict(self, pc):
        return self.table[self.index(pc)] >= 2
    def update(self, pc, taken):
        i = self.index(pc)
        self.table[i] = min(3, self.table[i] + 1) if taken else max(0, self.table[i] - 1)
        self.ghr = ((self.ghr << 1) | taken) & self.hmask

def accuracy(pred, trace):
    right = 0
    for pc, taken in trace:
        right += pred.predict(pc) == taken
        pred.update(pc, taken)
    return right / len(trace)

rng = random.Random(4)
trace = []
for _ in range(1500):
    trace += [(0x200, j < 6) for j in range(7)]      # inner loop: 6 taken, then exit
    x = rng.random() < 0.5
    trace += [(0x240, x), (0x280, not x)]            # random, then its opposite

print(f"best possible: {1 - 0.5 / 9:.1%}")
for h in (0, 1, 2, 4, 6, 8, 10, 12):
    print(f"history {h:2} bits: {accuracy(GShare(12, h), trace):.1%}")
```

1. Limit: 8 of every 9 branches are predictable and `x` is right half the time:
   $1 - 0.5/9 \approx 94.4\%$.
2. With no history (a bimodal predictor) the loop exit, `x` and the correlated branch are all hard:
   about 78%.
3. One or two bits capture the correlated branch (its outcome is the opposite of the most recent one).
4. Around 8 bits, the history is long enough to "count" the loop iterations, telling the sixth taken
   outcome from the seventh, and the predictor reaches the limit.

**Check.** Longer histories gain nothing here, and in real programs they cost something: each history
pattern needs its own counter, so training is slower and unrelated branches alias in the table. No
single length suits every branch, which is exactly the motivation for TAGE's several tables with
different history lengths, described next.
:::

## Modern predictors: TAGE and perceptrons

Real programs need both short and very long histories: a loop branch is predictable from a few
outcomes, while a branch that depends on something decided 200 branches ago needs a long history.
A single gshare table with a long history is slow to learn, because each history value needs its own
counter, and suffers from **aliasing**: unrelated (branch, history) pairs collide in the same counter.

The **TAGE** predictor (TAgged GEometric history length, André Seznec and Pierre Michaud, 2006)
combines several tables indexed with histories of geometrically increasing length, for example 5,
15, 44 and 130 branches. Entries carry **tags** (part of the hashed PC and history) so that a hit is
known to be for this branch and this context. The prediction comes from the table with the longest
history that hits; new entries are allocated in longer tables only when a shorter one mispredicted.
Variants of TAGE won every championship branch prediction contest since 2006 and are reported to be
the basis of predictors in recent high-performance cores, which reach misprediction rates of a few
per thousand instructions on typical code.

The **perceptron predictor** (Daniel Jiménez and Calvin Lin, 2001) treats prediction as machine
learning: for each branch it keeps a vector of small integer weights, one per history bit, and
predicts taken if $w_0 + \sum_i w_i x_i \ge 0$, where $x_i = \pm 1$ is the $i$-th most recent outcome.
It learns correlations with *particular* distant branches with storage linear, not exponential, in the
history length. AMD has stated that its Zen cores use perceptron-based prediction. You will build one
in an exercise.

## Speculative execution and recovery

A predicted branch is not just a fetch decision. In an out-of-order core everything after it is
renamed, issued, executed and buffered: the core **speculates**, doing work that may turn out to be on
the wrong path. The reorder buffer of lesson 2 makes this safe:

1. Each branch records a **checkpoint** of the register alias table (or the position of its ROB entry).
2. When the branch executes and the prediction was right, nothing happens: the speculative work simply
   becomes real as it commits.
3. When it was wrong, the core **squashes** all younger instructions (ROB entries, reservation
   stations, load/store queue entries), restores the RAT from the checkpoint, returns their physical
   registers to the free list, and redirects fetch to the correct target.

No wrong-path instruction ever commits, so registers and memory are exactly as if the guess had never
been made. The same machinery handles exceptions, memory-ordering violations and the load replays of
lesson 2. Speculation is so effective that cores also speculate on other things: that a load does not
depend on an unknown store, that a value will be the same as last time (value prediction, rare in
products), or that a load will hit in the cache (so its dependents are woken early).

## When speculation leaks: Spectre

"Exactly as if the guess had never been made" is true for architectural state: registers and memory.
It is not true for **microarchitectural state**: the contents of caches, predictors and buffers. In
2018 researchers (Paul Kocher, Jann Horn and colleagues) showed that this gap lets one program read
memory it is not allowed to read. The best-known variant, **Spectre variant 1** (bounds check bypass),
uses code like this in a victim:

```c
if (x < array1_size)                 // the bounds check: a predictable branch
    y = array2[array1[x] * 64];       // reads one of 256 cache lines, chosen by a secret-dependent byte
```

1. The attacker calls the victim many times with valid `x`, training the predictor to "taken".
2. The attacker flushes `array2` from the cache, then calls with an out-of-bounds `x` that points at a
   secret byte elsewhere in the victim's memory.
3. While `array1_size` is fetched from memory (slowly), the core speculates past the check, loads the
   secret byte `s = array1[x]`, and then loads `array2[s * 64]`, bringing that one line into the cache.
4. The branch resolves, the core squashes everything: no register holds `s`.
5. But the cache now holds line `s` of `array2`. The attacker times a load of each of the 256 lines;
   the fast one reveals `s`.

The toy model below plays this out with a "cache" that is just a set of line numbers. Nothing here
touches real hardware; it shows why squashing registers is not enough.

```python run
memory = list(range(16)) + [ord(ch) for ch in "SECRET KEY"]   # array1 is the first 16 bytes
array1_size = 16
cache = set()                       # which lines of array2 are cached

class Predictor:                    # one 2-bit counter for the bounds check
    state = 0
    def predict(self):  return self.state >= 2
    def update(self, t): self.state = min(3, self.state + 1) if t else max(0, self.state - 1)

pred = Predictor()

def victim(x):
    """Speculative core: if the bounds check is predicted taken, the body runs before the check
    resolves. Squashing undoes the register y, but not the cache fill."""
    actual = x < array1_size
    if pred.predict():                          # speculate into the body
        s = memory[x]                           # speculative load (may be out of bounds)
        cache.add(s)                            # array2[s * 64] is now cached
    pred.update(actual)
    return memory[x] if actual else None        # architectural result is always correct

def leak_byte(x):
    for i in range(6):                          # 1. train with in-bounds values
        victim(i % array1_size)
    cache.clear()                               # 2. flush array2
    result = victim(x)                          # 3-4. speculate and squash
    assert result is None                       # architecturally nothing leaked
    fast = [line for line in range(256) if line in cache]   # 5. "time" every line
    return fast

secret = ""
for x in range(16, 16 + 10):
    lines = [l for l in leak_byte(x) if l >= 32]   # ignore lines touched by training
    secret += chr(lines[0])
print("recovered:", secret)
```

The defences are a mix of hardware and software: fences that stop speculation after bounds checks
(the `lfence` instruction on x86), masking indexes so that even speculative accesses stay in bounds
(the Linux kernel's `array_index_nospec`), separating address spaces more strictly, and newer cores
that partition or flush predictor state between security domains. Spectre is a reminder that the
microarchitecture is part of a system's security, and the subject of a whole research field on
**side channels**.

:::warning Common mistakes
1. **Counting the penalty in cycles only.** On a $W$-wide core, each cycle of penalty wastes up to $W$
   instruction slots, so accuracy matters more the wider the core.
2. **Confusing direction and target prediction.** A perfect taken/not-taken predictor still needs the
   BTB to know *where* a taken branch goes, before decode.
3. **Expecting history to help random branches.** No predictor beats 50% on a data-dependent coin
   toss; remove the branch (conditional moves, masks) or change the data layout.
4. **Updating the history before reading the table.** The prediction must use the history *as it
   was* when the branch was fetched; update afterwards. (Real cores update speculatively at fetch and
   repair the history on a misprediction.)
5. **Thinking squashing undoes everything.** It restores architectural state, not caches or predictor
   tables: that is the Spectre lesson.
6. **Ignoring aliasing.** Two branches that share a counter can destroy each other's predictions;
   bigger tables, better hashing and tags reduce it.
:::

:::quiz Quick check
- q: "A branch is taken 9 times then not taken once, repeating. What accuracy does a 2-bit bimodal counter reach once warmed up?"
  options: ["50%", "80%", "90%", "100%"]
  answer: C
  solution: |
    1. During the 9 taken outcomes the counter saturates at 3 and predicts taken: all correct.
    2. At the not-taken outcome it predicts taken: wrong, and drops to 2.
    3. At 2 it still predicts taken, so the next 9 are right again.
    4. One wrong in every 10: 90%. A 1-bit predictor would get 80% (wrong at the exit and the re-entry); 100% needs history.
- q: "Which situations does a global-history predictor such as gshare handle better than a bimodal predictor? Select all that apply."
  type: multi
  options: ["A branch whose outcome is always the same as that of an earlier, different branch", "A loop branch with a short, fixed trip count", "A branch whose outcome depends on a random input byte", "A branch that is taken 99% of the time"]
  answer: [A, B]
  solution: |
    1. A: the earlier branch's outcome is in the global history, so the predictor can learn the correlation.
    2. B: the loop branch's own recent outcomes are in the global history (especially in a tight loop), so the exit can be predicted.
    3. C: a random outcome cannot be predicted by anyone.
    4. D: a bimodal counter already gets about 99% on a strongly biased branch; history adds nothing.
- q: "A 6-wide core has a 15-cycle misprediction penalty. 20% of instructions are branches and 4% of them are mispredicted. By how much does this raise the CPI?"
  options: ["0.012", "0.12", "0.6", "0.8"]
  answer: B
  solution: |
    1. Mispredictions per instruction: $0.20 \times 0.04 = 0.008$.
    2. Each costs 15 cycles: $0.008 \times 15 = 0.12$ cycles per instruction.
    3. The width does not change the CPI added, but on a core whose base CPI is about 0.17 (IPC 6) this almost doubles the CPI. A forgets the penalty; C and D use wrong rates.
- q: "In the Spectre variant 1 attack, where does the secret byte end up after the misprediction is squashed?"
  options: ["In an architectural register", "In memory, written by a speculative store", "In which cache line of the probe array is present", "In the branch predictor's counters"]
  answer: C
  solution: |
    1. Squashing removes the speculative register values and speculative stores never reach memory, so A and B are wrong.
    2. The speculative load of `array2[s * 64]` filled one cache line, and the cache is not rolled back.
    3. Timing loads to each line reveals which one is cached, hence `s`. The predictor (D) is trained by the attacker but does not encode the secret here.
:::

## Exercises

:::exercise [easy] An n-bit saturating counter
Write a class `Counter(bits)` for an $n$-bit saturating counter that starts at the weakly-taken value
$2^{n-1}$, has `predict()` returning `True` when the value is at least $2^{n-1}$, and `update(taken)`
that adds 1 (up to $2^n - 1$) or subtracts 1 (down to 0). Also write `accuracy(bits, outcomes)` that
runs one counter over a list of outcomes and returns the fraction predicted correctly.

```python starter
class Counter:
    def __init__(self, bits=2):
        pass

    def predict(self):
        pass

    def update(self, taken):
        pass

def accuracy(bits, outcomes):
    pass
```

```python tests
c = Counter(2)
assert c.value == 2 and c.predict() is True
c.update(False); assert c.value == 1 and c.predict() is False
c.update(False); c.update(False); assert c.value == 0, "saturates at 0"
for _ in range(5): c.update(True)
assert c.value == 3, "saturates at 3"
loop10 = ([True] * 9 + [False]) * 100
assert abs(accuracy(2, loop10) - 0.9) < 1e-9
assert abs(accuracy(1, loop10) - 0.8) < 0.002
assert Counter(3).value == 4
assert accuracy(2, [True, False] * 50) == 0.5
```

:::solution
```python
class Counter:
    def __init__(self, bits=2):
        self.max = (1 << bits) - 1
        self.threshold = 1 << (bits - 1)
        self.value = self.threshold          # weakly taken

    def predict(self):
        return self.value >= self.threshold

    def update(self, taken):
        self.value = min(self.max, self.value + 1) if taken else max(0, self.value - 1)

def accuracy(bits, outcomes):
    c, right = Counter(bits), 0
    for t in outcomes:
        right += c.predict() == t
        c.update(t)
    return right / len(outcomes)
```
A 1-bit counter is just "same as last time": it misses both the loop exit and the next entry. Two bits
add **hysteresis**, so a single surprise does not flip the prediction. More bits rarely help: they
make the counter slower to adapt when a branch's behaviour genuinely changes, which is why 2 bits
became the standard. The alternating test shows the limit of any counter: on T, N, T, N it is right
exactly half the time.
:::
:::

:::exercise [easy] What mispredictions cost
Write `cpi(base_cpi, branch_frac, mispredict_rate, penalty)` and `slots_lost(width, penalty,
mispredicts)` returning the issue slots thrown away by `mispredicts` mispredictions on a core of that
width. Then write `accuracy_needed(base_cpi, branch_frac, penalty, max_slowdown)` returning the lowest
prediction accuracy (a fraction) for which the CPI is at most `base_cpi * (1 + max_slowdown)`.

```python starter
def cpi(base_cpi, branch_frac, mispredict_rate, penalty):
    pass

def slots_lost(width, penalty, mispredicts):
    pass

def accuracy_needed(base_cpi, branch_frac, penalty, max_slowdown):
    pass
```

```python tests
assert abs(cpi(1.0, 0.2, 0.05, 10) - 1.1) < 1e-12
assert slots_lost(6, 17, 1) == 102
assert slots_lost(4, 15, 1000) == 60000
a = accuracy_needed(0.25, 0.2, 20, 0.10)
assert abs(a - (1 - 0.025 / 4)) < 1e-12, a
assert abs(cpi(0.25, 0.2, 1 - a, 20) - 0.275) < 1e-12
```

:::solution
```python
def cpi(base_cpi, branch_frac, mispredict_rate, penalty):
    return base_cpi + branch_frac * mispredict_rate * penalty

def slots_lost(width, penalty, mispredicts):
    return width * penalty * mispredicts

def accuracy_needed(base_cpi, branch_frac, penalty, max_slowdown):
    # base + b * m * P <= base * (1 + s)  =>  m <= base * s / (b * P)
    max_rate = base_cpi * max_slowdown / (branch_frac * penalty)
    return 1 - max_rate
```
For a 4-wide core aiming at IPC 4 (CPI 0.25), with 20% branches and a 20-cycle penalty, losing no more
than 10% of performance needs a misprediction rate of at most $0.025 / 4 = 0.625\%$, that is 99.4%
accuracy. This is why predictor accuracy keeps improving while it is already above 95%: every
generation's wider, deeper core makes each remaining misprediction more expensive.
:::
:::

:::exercise [medium] Build gshare
Write a `GShare(bits, hist_bits)` predictor with a table of $2^{\text{bits}}$ two-bit counters, all
starting at 2, and a global history register starting at 0. `index(pc)` is
`((pc >> 2) ^ ghr) & (2**bits - 1)`. `predict(pc)` returns whether the indexed counter is at least 2.
`update(pc, taken)` updates the counter *at the index computed with the old history*, then shifts
`taken` into the history, keeping `hist_bits` bits. Also write `run(pred, trace)` returning the number
of mispredictions on a list of `(pc, taken)`.

```python starter
class GShare:
    def __init__(self, bits=10, hist_bits=8):
        pass

    def index(self, pc):
        pass

    def predict(self, pc):
        pass

    def update(self, pc, taken):
        pass

def run(pred, trace):
    pass
```

```python tests
g = GShare(4, 2)
assert g.index(0x10) == 4
g.update(0x10, True)
assert g.ghr == 1 and g.table[4] == 3
assert g.index(0x10) == 5
g.update(0x10, False); g.update(0x10, True)
assert g.ghr == 0b01, "only 2 history bits are kept"
loop = [(0x400, j < 3) for _ in range(300) for j in range(4)]
assert run(GShare(), loop) <= 10, "gshare learns a short loop"
import random
rng = random.Random(7)
corr = []
for _ in range(2000):
    x = rng.random() < 0.5
    corr += [(0x500, x), (0x580, x)]
assert run(GShare(10, 4), corr) < 2000 * 0.6, "the second branch becomes predictable"
```

:::hint
Store `self.table`, `self.ghr`, `self.mask` and `self.hmask`. In `update`, compute
`i = self.index(pc)` *before* you change `self.ghr`. `run` must call `predict` before `update` for each
branch.
:::

:::solution
```python
class GShare:
    def __init__(self, bits=10, hist_bits=8):
        self.mask = (1 << bits) - 1
        self.hmask = (1 << hist_bits) - 1
        self.table = [2] * (1 << bits)
        self.ghr = 0

    def index(self, pc):
        return ((pc >> 2) ^ self.ghr) & self.mask

    def predict(self, pc):
        return self.table[self.index(pc)] >= 2

    def update(self, pc, taken):
        i = self.index(pc)                       # the counter used for the prediction
        self.table[i] = min(3, self.table[i] + 1) if taken else max(0, self.table[i] - 1)
        self.ghr = ((self.ghr << 1) | int(taken)) & self.hmask

def run(pred, trace):
    wrong = 0
    for pc, taken in trace:
        wrong += pred.predict(pc) != taken
        pred.update(pc, taken)
    return wrong
```
On the correlated trace the first branch is random (about 1,000 mispredictions out of 2,000) but the
second always repeats it, and with the first branch's outcome in the history, gshare learns the second
almost perfectly, for about 1,000 mispredictions in all instead of 2,000. XOR rather than
concatenation lets a table of a given size use both more PC bits and more history bits, at the price
of some aliasing.
:::
:::

:::exercise [medium] A return address stack
Calls and returns are given as a list of events: `("call", return_address)` or `("ret", actual_target)`.
A return address stack of `depth` entries pushes on each call (if full, the *oldest* entry is
discarded) and pops on each return (an empty stack predicts `None`). Write `ras_hits(events, depth)`
returning how many returns were predicted correctly.

```python starter
def ras_hits(events, depth):
    pass
```

```python tests
ev = [("call", 1), ("call", 2), ("ret", 2), ("ret", 1)]
assert ras_hits(ev, 4) == 2
assert ras_hits(ev, 1) == 1, "the stack only remembers the newest return address"
def recurse(n):        # fib-like recursion n deep, then unwinding
    return [("call", 100 + k) for k in range(n)] + [("ret", 100 + k) for k in reversed(range(n))]
assert ras_hits(recurse(10), 16) == 10
assert ras_hits(recurse(20), 16) == 16, "overflow loses the 4 oldest return addresses"
assert ras_hits([("ret", 5)], 8) == 0
```

:::solution
```python
def ras_hits(events, depth):
    stack, hits = [], 0
    for kind, addr in events:
        if kind == "call":
            stack.append(addr)
            if len(stack) > depth:
                stack.pop(0)               # forget the oldest
        else:
            predicted = stack.pop() if stack else None
            hits += predicted == addr
    return hits
```
Returns are indirect jumps with many targets, so a BTB alone predicts them badly. The RAS mirrors the
program's own call stack and gets almost all of them right, except in deep recursion, where the
oldest entries fall off the bottom. Real RAS hardware also has to repair itself after a
misprediction, because wrong-path calls and returns have pushed and popped it speculatively;
designs save the top-of-stack pointer with each branch checkpoint.
:::
:::

:::exercise [hard] A perceptron predictor
Implement the perceptron predictor of Jiménez and Lin. `Perceptron(n_tables, hist_len)` has
`n_tables` weight vectors, each with `hist_len + 1` integer weights (all 0); the vector for a branch is
`(pc >> 2) % n_tables`. The global history is a list of `hist_len` values in $\{+1, -1\}$, most recent
first, initially all $-1$. The output is $y = w_0 + \sum_{i=1}^{h} w_i x_i$; `predict(pc)` returns
`y >= 0`. On `update(pc, taken)` with $t = +1$ for taken and $-1$ otherwise: if the prediction was
wrong *or* $|y| \le \theta$ with $\theta = \lfloor 1.93h + 14 \rfloor$, add $t$ to $w_0$ and
$t \cdot x_i$ to each $w_i$, clipping every weight to $[-128, 127]$. Then push $t$ onto the front of the
history (dropping the oldest). Compare it with gshare on a branch that copies the outcome of a branch
seen 24 branches earlier.

```python starter
class Perceptron:
    def __init__(self, n_tables=64, hist_len=32):
        pass

    def output(self, pc):
        pass

    def predict(self, pc):
        pass

    def update(self, pc, taken):
        pass
```

```python tests
p = Perceptron(4, 3)
assert p.theta == 19 and p.history == [-1, -1, -1]
assert p.output(0) == 0 and p.predict(0) is True
p.update(0, False)
assert p.weights[0] == [-1, 1, 1, 1], p.weights[0]
assert p.history == [-1, -1, -1]
p.update(0, True)
assert p.weights[0] == [0, 0, 0, 0] and p.history == [1, -1, -1]

import random
rng = random.Random(3)
outs = [rng.random() < 0.5 for _ in range(24)]
trace = []
for i in range(6000):
    if i % 25 == 24:
        trace.append((0x900, outs[-24]))          # copies a branch 24 back
    else:
        b = rng.random() < 0.5
        outs.append(b)
        trace.append((0x800 + 4 * (i % 25), b))
def mispredicts(pred, pc_filter=0x900):
    wrong = 0
    for pc, t in trace:
        w = pred.predict(pc) != t
        if pc == pc_filter:
            wrong += w
        pred.update(pc, t)
    return wrong
m = mispredicts(Perceptron(64, 32))
assert m < 0.15 * 240, f"perceptron should learn the 24-back correlation, got {m} of 240 wrong"
```

:::hint
Keep `self.weights` as a list of lists and `self.history` as a list. In `update`, compute `y` with the
current weights and history first, decide whether to train, then shift the history with
`self.history = [t] + self.history[:-1]`. Remember that $x_i$ for $w_i$ is `self.history[i - 1]`.
:::

:::solution
```python
class Perceptron:
    def __init__(self, n_tables=64, hist_len=32):
        self.n, self.h = n_tables, hist_len
        self.theta = int(1.93 * hist_len + 14)
        self.weights = [[0] * (hist_len + 1) for _ in range(n_tables)]
        self.history = [-1] * hist_len

    def output(self, pc):
        w = self.weights[(pc >> 2) % self.n]
        return w[0] + sum(wi * xi for wi, xi in zip(w[1:], self.history))

    def predict(self, pc):
        return self.output(pc) >= 0

    def update(self, pc, taken):
        t = 1 if taken else -1
        y = self.output(pc)
        if (y >= 0) != taken or abs(y) <= self.theta:
            w = self.weights[(pc >> 2) % self.n]
            w[0] = max(-128, min(127, w[0] + t))
            for i, x in enumerate(self.history, start=1):
                w[i] = max(-128, min(127, w[i] + t * x))
        self.history = [t] + self.history[:-1]
```
Each weight measures how strongly the branch agrees with one position in the history: after training,
the weight for "24 branches ago" grows large and the others stay near zero, so the prediction ignores
the 23 random branches in between. A gshare table with a 24-bit history would need a separate counter
for each of the $2^{24}$ histories that the random branches create and would essentially never see the
same one twice. That linear scaling with history length is the perceptron's advantage; its weakness is
that it can only learn **linearly separable** functions of the history (it cannot learn, say, the XOR
of two earlier branches).
:::
:::

:::exercise [hard] A branch target buffer
A direct-mapped BTB has `entries` entries indexed by `(pc >> 2) % entries`, each holding `(tag_pc,
target)` or `None`. For each branch `(pc, taken, target)` in a trace, the front end predicts the next
fetch address as the stored target if the entry's `tag_pc == pc` (a hit means "predict taken"), and
`pc + 4` otherwise. The actual next address is `target` if taken, else `pc + 4`. After the branch, if it
was taken, store `(pc, target)` in its entry; if it was not taken and the entry holds this branch,
clear the entry. Write `btb_mispredicts(trace, entries)` returning how many branches had a wrong
predicted next address.

```python starter
def btb_mispredicts(trace, entries):
    pass
```

```python tests
loop = [(0x100, True, 0x80)] * 9 + [(0x100, False, 0x80)]
assert btb_mispredicts(loop, 16) == 2, "first taken (cold) and the exit"
assert btb_mispredicts(loop * 3, 16) == 6
a = (0x100, True, 0x200)
b = (0x140, True, 0x300)         # 0x140 >> 2 = 80, 80 % 16 == 0x100 >> 2 % 16 == 0
assert btb_mispredicts([a, b] * 5, 16) == 10, "two branches thrash one entry"
assert btb_mispredicts([a, b] * 5, 32) == 2
ind = [(0x500, True, 0x600), (0x500, True, 0x700)] * 3
assert btb_mispredicts(ind, 8) == 6, "an indirect jump that alternates targets always misses"
assert btb_mispredicts([], 4) == 0
```

:::hint
Represent the BTB as a list of `None`. For each branch, compute the index, the predicted next address
from the entry, and the actual next address; count when they differ. Do the update after the check.
:::

:::solution
```python
def btb_mispredicts(trace, entries):
    btb = [None] * entries
    wrong = 0
    for pc, taken, target in trace:
        i = (pc >> 2) % entries
        e = btb[i]
        predicted = e[1] if e is not None and e[0] == pc else pc + 4
        actual = target if taken else pc + 4
        wrong += predicted != actual
        if taken:
            btb[i] = (pc, target)
        elif e is not None and e[0] == pc:
            btb[i] = None
    return wrong
```
The loop branch misses twice per run in this scheme: the exit (predicted taken, not taken), which then
clears the entry, and the first iteration of the next run (no entry, predicted not taken). Real cores
separate the two jobs, using the direction predictor to decide taken or not and the BTB only for the
target, so the entry survives the exit. Conflicts in a direct-mapped BTB behave exactly like conflict
misses in a cache, and indirect jumps that alternate targets (virtual function calls, interpreters'
dispatch loops) need a dedicated **indirect target predictor** that uses history, just as gshare does
for directions.
:::
:::

:::summary
- A misprediction costs roughly width × penalty issue slots; $\text{CPI} = \text{CPI}_{\text{base}} + b \cdot m \cdot P$, so wide, deep cores need accuracies well above 95%.
- The front end predicts **direction** (counters and histories) and **target** (the **BTB**, plus a **return address stack** for returns) at fetch time.
- **Bimodal** 2-bit counters capture bias; **local history** captures per-branch patterns; **global history** (gshare) captures correlation between branches; a **tournament** chooser picks the better one per branch.
- **TAGE** combines tagged tables with geometrically increasing history lengths; **perceptron** predictors learn weights over long histories with linear storage.
- **Speculative execution** runs past predicted branches; the ROB, RAT checkpoints and the free list let the core **squash** wrong-path work and restore architectural state.
- Squashing does not restore caches or predictors, so **Spectre** can leak secrets through a cache side channel; defences include speculation fences and index masking.
- Unpredictable, data-dependent branches are best removed in software (conditional moves, masks, sorting).
:::
