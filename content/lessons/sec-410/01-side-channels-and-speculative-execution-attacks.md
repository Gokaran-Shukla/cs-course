---
title: "Side channels and speculative execution attacks"
minutes: 120
objectives:
  - "Define a side channel with a leakage model and explain why a correct algorithm can still leak its secrets"
  - "Model timing, power and cache leakage in Python and recover a toy secret from simulated measurements with statistics"
  - "Explain transient execution (Spectre and Meltdown) with a simulated processor, and name the defences at each layer"
  - "Write constant-time code and measure leakage with a Welch t-test (TVLA)"
---

In 1996 Paul Kocher showed that you could recover an RSA private key without breaking RSA at all:
you only had to time how long the victim took to decrypt. In 2003 David Brumley and Dan Boneh did
the same across a network, against a real web server. In 2018 two families of attacks called
**Spectre** and **Meltdown** showed that almost every modern processor could be persuaded to read
memory it was forbidden to read and leak it through the cache, defeating the isolation between
processes, between a browser tab and its neighbours, and between a virtual machine and its host. In
every case the mathematics was fine and the program was "correct": it computed the right answer. What
leaked was *how* it computed it. This lesson teaches you to see computations the way a side-channel
analyst does: as physical processes that take time, draw power and leave traces in shared hardware.
You will model each channel in Python, recover toy secrets from simulated measurements, and learn
the defences that make code leak nothing.

:::note A defensive lesson
Every attack here runs against a **simulation** written on this page: a model clock, a model power
trace, a model cache and a model processor. That is how researchers first reason about a leak, and it
is enough to understand the defences. Nothing here targets a real system.
:::

## What a side channel is

Cryptography (sec-311) treats an algorithm as a mathematical function: the attacker sees inputs and
outputs and nothing else. Real code runs on a machine, and the machine is observable.

:::definition Side channel
A **side channel** is any observable effect of a computation, other than its intended output, that
depends on secret data. Formally, a computation on secret $k$ and public input $x$ produces an output
$y = f(k, x)$ and a **leakage** $\ell = L(k, x) + N$, where $L$ is the **leakage function** fixed by
the implementation and the hardware, and $N$ is **noise**. The implementation **leaks** if the
distribution of $\ell$ depends on $k$.
:::

The classic channels are:

| Channel | What is observed | Typical source of dependence on secrets |
|---|---|---|
| **Timing** | how long an operation takes | early exits, secret-dependent branches, variable-time arithmetic |
| **Power / electromagnetic** | current drawn or field emitted over time | number of bits switching (Hamming weight or distance) |
| **Cache** | which memory lines are fast to access | secret-dependent table lookups and branches |
| **Microarchitectural** | branch predictors, port contention, frequency | speculative execution, shared execution units |
| **Fault** | output after an induced glitch | errors that reveal internal values |

The key word is *depends*. Encryption is allowed to take 3 microseconds; it is not allowed to take
3 microseconds for some keys and 4 for others. So the defensive goal is simple to state: the
observable behaviour must be the same for all secrets. Code with this property for timing is called
**constant-time** (a misleading name: it means *secret-independent* time, not identical time for all
inputs; it may depend on public lengths).

The noise $N$ does not save you. Noise only means the attacker needs more measurements: if the signal
is $s$ and the noise has standard deviation $\sigma$, averaging $n$ measurements shrinks the noise to
$\sigma/\sqrt{n}$, the concentration you met in math-420. To see a difference of $s$ reliably, you need
roughly $n \approx c\,(\sigma/s)^2$ samples for a small constant $c$. A leak of one nanosecond under
microseconds of jitter is still a leak; it just costs a million samples.

## Timing: the early-exit comparison

Here is the most common timing leak in the world. A check compares a guess with a secret byte by byte
and returns as soon as a byte differs. The time taken reveals **how many leading bytes are right**.
We model time as a fixed overhead, 10 ns per byte compared, plus Gaussian noise from everything else
the machine is doing.

```python run
import numpy as np
rng = np.random.default_rng(1)

SECRET = "7302"

def leaky_time(guess):
    """Simulated time (ns) of an early-exit comparison of guess with SECRET."""
    t = 50.0
    for a, b in zip(guess, SECRET):
        t += 10.0               # cost of one comparison
        if a != b:
            break               # early exit: the leak
    return t + rng.normal(0, 20)   # system noise, larger than the signal

for g in ["0000", "7000", "7300", "7302"]:
    times = [leaky_time(g) for _ in range(2000)]
    print(g, "mean time %.1f ns" % np.mean(times))
```

A single measurement is useless (the noise, 20 ns, is twice the signal), but the means differ by
10 ns per correct leading digit. The attacker guesses one position at a time: for each candidate digit,
measure many times and keep the digit with the largest mean. Ten candidates per position means
$4 \times 10 = 40$ candidates instead of $10^4$ combinations: the side channel turns an exponential
search into a linear one.

:::example Recover a PIN from timing alone
**Problem.** Using only `leaky_time` and a final yes/no check, recover the 4-digit `SECRET`.

**Plan.** Fix the digits found so far, try each candidate for the next position (padding the rest
with `0`), and choose the candidate with the largest mean time over many samples.

**Solution.**

1. For position $i$, the guess `known + d + "0"*(rest)` takes $10(i+2)$ ns more than the base cost when
   `d` is right (the comparison passes position $i$ and stops at $i+1$), and $10(i+1)$ ns when it is wrong.
2. With 300 samples, the standard error of each mean is $20/\sqrt{300} \approx 1.2$ ns, far below the
   10 ns gap.
3. The **last** digit is different: a right or wrong last digit both compare all four bytes, so the
   time is the same. We find it with the final check instead, trying at most 10 values.

```python run
import numpy as np
rng = np.random.default_rng(2)
SECRET = "7302"

def leaky_time(guess):
    t = 50.0
    for a, b in zip(guess, SECRET):
        t += 10.0
        if a != b:
            break
    return t + rng.normal(0, 20)

def check(guess):
    return guess == SECRET

known = ""
for pos in range(len(SECRET) - 1):
    pad = "0" * (len(SECRET) - pos - 1)
    means = {d: np.mean([leaky_time(known + d + pad) for _ in range(300)]) for d in "0123456789"}
    best = max(means, key=means.get)
    known += best
    print("position", pos, "-> digit", best, " (gap %.1f ns)" % (means[best] - sorted(means.values())[-2]))
known = next(known + d for d in "0123456789" if check(known + d))
print("recovered:", known, " measurements used:", 3 * 10 * 300)
```

**Check.** The recovered PIN is `7302`, found with 9,000 timing measurements and at most 10 checks,
instead of up to 10,000 checks. A lock-out after 5 failed attempts would not stop this attack, because
the timing measurements need not be failed logins: they can be failed *requests* of any kind that
reach the comparison.
:::

The defence is to touch every byte whatever the data, accumulating differences with bitwise operations
and deciding only at the end:

```python run
def ct_equal(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):          # lengths are public, so this branch is fine
        return False
    diff = 0
    for x, y in zip(a, b):
        diff |= x ^ y             # no branch on secret data
    return diff == 0

print(ct_equal(b"7302", b"7302"), ct_equal(b"7302", b"0302"), ct_equal(b"7302", b"7300"))
```

In real code use your library's audited function (`hmac.compare_digest` in Python, `CRYPTO_memcmp`
in OpenSSL), because a compiler is entitled to turn the loop above back into an early exit, and
Python itself gives no timing guarantees. This is the same rule you met for MAC tags in sec-311.

## Arithmetic that leaks: square-and-multiply and power analysis

Modular exponentiation $g^e \bmod n$ with **square-and-multiply** scans the bits of the exponent: square
for every bit, multiply as well when the bit is 1. If the secret is the exponent (an RSA private key, a
Diffie–Hellman secret), the *sequence of operations* spells out the key. On a smart card the power
trace of a square looks slightly different from that of a multiply, so a single trace can be read by
eye: this is **simple power analysis (SPA)**.

```python run
def modexp_trace(g, e, n):
    r, trace = 1, []
    for bit in bin(e)[2:]:
        r = r * r % n; trace.append("S")
        if bit == "1":
            r = r * g % n; trace.append("M")
    return r, "".join(trace)

secret_e = 0b1011001
r, trace = modexp_trace(5, secret_e, 1009)
print("result ok:", r == pow(5, secret_e, 1009))
print("operation trace:", trace)
# Reading the trace: "SM" is a 1 bit, an "S" followed by "S" (or the end) is a 0 bit.
bits = trace.replace("SM", "1").replace("S", "0")
print("recovered exponent bits:", bits, "=", int(bits, 2), " true:", secret_e)
```

The fix is to make every bit cost the same operations in the same order. The **Montgomery ladder**
keeps two values $r_0, r_1$ with the invariant $r_1 = r_0 \cdot g$ and does one multiply and one square
for every bit; only *which* register is updated depends on the bit, and that choice is made with a
constant-time conditional swap in hardened implementations. You will write it in the exercises.

When every operation is the same, the *data* still leaks. CMOS logic draws current when bits switch,
so the power at a moment where the device handles a value $v$ is, to a first approximation, a linear
function of its **Hamming weight** $\mathrm{HW}(v)$, the number of 1 bits, plus noise. This tiny
dependence is invisible in one trace, but statistics expose it. **Differential power analysis (DPA)**
(Kocher, Jaffe and Jun, 1999) and its refinement **correlation power analysis (CPA)** (Brier, Clavier
and Olivier, 2004) work as follows. The device computes $v = S(p \oplus k)$ for known plaintexts $p$,
an S-box $S$ and a secret key $k$. For each guess $k'$, predict the leakage $h_i = \mathrm{HW}(S(p_i
\oplus k'))$ and measure the **Pearson correlation** with the traces $t_i$:

$$\rho(k') = \frac{\sum_i (h_i - \bar h)(t_i - \bar t)}{\sqrt{\sum_i (h_i - \bar h)^2}\sqrt{\sum_i (t_i - \bar t)^2}}.$$

Only the right guess predicts the real intermediate values, so it has the largest $|\rho|$. The attack
splits the key: it attacks each S-box's key byte separately, so 16 bytes of AES key cost
$16 \times 256$ guesses, not $2^{128}$.

:::example Correlation power analysis on a toy cipher
**Problem.** A device computes $S(p \oplus k)$ with the 4-bit S-box of the PRESENT block cipher and a
secret 4-bit $k$. You have 300 simulated traces, each the Hamming weight of the S-box output plus
Gaussian noise of standard deviation 1 (as large as a one-bit change). Recover $k$.

**Plan.** For each of the 16 guesses, compute the predicted Hamming weights and their correlation with
the traces; pick the largest absolute correlation.

**Solution.**

```python run
import numpy as np
SBOX = [0xC, 5, 6, 0xB, 9, 0, 0xA, 0xD, 3, 0xE, 0xF, 8, 4, 7, 1, 2]   # PRESENT S-box
HW = [bin(v).count("1") for v in range(16)]

rng = np.random.default_rng(7)
KEY = 11
p = rng.integers(0, 16, 300)                                       # known plaintexts
traces = np.array([HW[SBOX[x ^ KEY]] for x in p]) + rng.normal(0, 1.0, 300)

corr = []
for guess in range(16):
    h = np.array([HW[SBOX[x ^ guess]] for x in p])
    corr.append(abs(np.corrcoef(h, traces)[0, 1]))
for guess in np.argsort(corr)[::-1][:4]:
    print("guess %2d  |rho| = %.2f" % (guess, corr[guess]))
print("recovered key:", int(np.argmax(corr)))
```

1. The right guess, 11, reaches $|\rho| \approx 0.74$; the best wrong guess about $0.56$.
2. Wrong guesses are not zero: an S-box with poor "confusion" makes some wrong keys partly predict the
   leakage. These **ghost peaks** are why real attacks need more traces than a back-of-envelope estimate.

**Check.** The recovered key is 11. Try lowering the number of traces to 30: the attack starts to fail,
which is the signal-to-noise trade-off of the first section in action.
:::

The defence against DPA is **masking**: split every sensitive value into random shares, for example
$v = v_1 \oplus m$ with a fresh random mask $m$ per execution, and compute on the shares so that no
single intermediate value depends on the key. Then each leakage point is statistically independent of
$k$ and first-order CPA fails. Higher-order attacks combine several points (for instance, the product of
the leakages of $v_1$ and $m$), so masking with $d+1$ shares resists attacks of order $d$, at a cost that
grows roughly as $d^2$. This is secret sharing, which you will meet again in lesson 5.

## Cache side channels

A processor keeps recently used memory in a **cache** organised in **lines** (typically 64 bytes).
Reading a cached line takes a few nanoseconds; reading from main memory takes around a hundred. The cache
is shared between processes on the same core and, at its last level, across cores. So a process can
learn which lines *another* process touched:

* **Flush+Reload** (Yarom and Falkner, 2014): when attacker and victim share memory (for example a shared
  library), the attacker flushes a line, waits, and times a reload: fast means the victim used it.
* **Prime+Probe** (Osvik, Shamir and Tromer, 2006): with no shared memory, the attacker fills a cache set
  with its own data, waits, and times its own accesses: a slow one means the victim evicted it.

The resolution is the cache line, not the byte. Table-based AES implementations compute lookups like
$T[p \oplus k]$ with a 256-entry table of 4-byte words: 16 entries per 64-byte line. Seeing which line was
used reveals $(p \oplus k) \gg 4$, the top 4 bits; since $p$ is known, that gives the top 4 bits of each
key byte. Daniel Bernstein showed in 2005 that even the timing of whole AES encryptions over a network
reveals key bits this way.

```python run
import numpy as np
rng = np.random.default_rng(3)
KEY_BYTE = 0xB7

def victim_lines(p):
    """Cache lines touched by one lookup T[p ^ key] (16 entries per line),
    plus unrelated lines touched by other work: the noise."""
    lines = {(p ^ KEY_BYTE) >> 4}
    lines |= set(rng.integers(0, 16, 3).tolist())
    return lines

votes = np.zeros(16)
for _ in range(200):
    p = int(rng.integers(0, 256))
    seen = victim_lines(p)                     # what a Flush+Reload observer learns
    for h in range(16):                        # each guess for the key's top nibble
        if ((p >> 4) ^ h) in seen:
            votes[h] += 1
print("votes per guess:", votes.astype(int))
print("top nibble recovered: %X   true: %X" % (int(np.argmax(votes)), KEY_BYTE >> 4))
```

The right guess is consistent with every observation; a wrong guess only matches by accident
(about $3/16$ of the time). The low nibble is invisible at this resolution, which is why real attacks
combine lookups from several rounds.

The defence is the general **constant-time discipline**:

1. no branch whose condition depends on a secret;
2. no memory address that depends on a secret (so no secret-indexed tables);
3. no variable-time instructions on secrets (on many processors, division; on some, multiplication).

Modern AES uses hardware instructions (AES-NI and its equivalents) or **bitsliced** code that computes
the S-box with logic operations on all bits at once, so no table exists to leak. Elliptic-curve code
selects table entries by reading the whole table and combining with masks rather than indexing.

## Speculative execution: Spectre and Meltdown

A modern processor does not wait. When it reaches a branch whose condition is not ready (because it waits
on a slow memory load), a **branch predictor** guesses the outcome and the processor **speculatively
executes** ahead. If the guess was wrong, the results are discarded ("squashed") and the architectural
state (registers, memory) is rolled back. Instructions that run and are then squashed are called
**transient**. The problem, discovered by several teams in 2017 and published in January 2018 by Paul
Kocher, Jann Horn and colleagues (Spectre) and by Moritz Lipp and colleagues (Meltdown), is that the
rollback is incomplete: **microarchitectural state, especially the cache, is not rolled back**. A
transient load of secret data can leave a footprint in the cache that a later cache attack reads.

The textbook pattern for **Spectre variant 1 (bounds check bypass)** is a function that checks an index
before using it:

```c
// The pattern to recognise in a code review (from the Spectre paper):
if (x < array1_size) {                 // bounds check, slow to resolve if array1_size is not cached
    y = array2[array1[x] * 4096];      // a secret-dependent load: array1[x] chooses the cache line
}
```

Architecturally this is perfectly safe: for an out-of-bounds `x` the body never runs. But if the
predictor has been trained by many in-bounds calls, then for an out-of-bounds `x` the processor may
transiently read `array1[x]` (some byte beyond the array, possibly a secret) and then load the line of
`array2` that the secret value selects. When the bounds check resolves, the result `y` is discarded, but
that line of `array2` stays in the cache. Here is a model processor that shows exactly this, with a
2-bit saturating-counter predictor and a cache we can inspect:

```python run
MEMORY = list(range(1, 17)) + [ord(c) for c in "hunter2"]   # array1 is MEMORY[0:16]; a secret follows
ARRAY1_SIZE = 16

class ToyCPU:
    def __init__(self):
        self.cache = set()      # which lines of array2 (one per byte value) are cached
        self.counter = 0        # 2-bit predictor: 2 or 3 predicts "in bounds"

    def victim(self, x):
        predicted_in = self.counter >= 2
        actually_in = x < ARRAY1_SIZE
        if predicted_in and not actually_in:
            # transient execution before the check resolves: read beyond the array
            # and touch the array2 line chosen by the value read; then squash.
            self.cache.add(MEMORY[x])
        if actually_in:
            self.cache.add(MEMORY[x])           # the architectural, allowed path
        self.counter = min(3, self.counter + 1) if actually_in else max(0, self.counter - 1)
        return None                             # nothing secret is ever returned

def leak_byte(cpu, x_secret):
    for i in range(6):
        cpu.victim(i % ARRAY1_SIZE)             # train the predictor: "in bounds"
    cpu.cache.clear()                           # model of flushing array2 from the cache
    cpu.victim(x_secret)                        # out of bounds: architecturally does nothing
    hot = sorted(cpu.cache)                     # model of timing a reload of every line
    return hot

cpu = ToyCPU()
leaked = [leak_byte(cpu, ARRAY1_SIZE + i) for i in range(7)]
print("cached lines after each call:", leaked)
print("secret read through the cache:", "".join(chr(h[0]) for h in leaked))
```

The victim function never returns anything, yet the secret appears in the cache state. Variants differ
in how the transient window is opened:

| Attack | Transient window opened by | Main defences |
|---|---|---|
| Spectre v1 (bounds check bypass) | conditional branch predictor | `lfence` serialising barrier after checks, branch-free **index masking** (`x &= mask`), compiler **speculative load hardening** |
| Spectre v2 (branch target injection) | indirect branch predictor trained by attacker | **retpolines**, predictor flushing and partitioning on context switch (IBPB, IBRS, enhanced IBRS) |
| Meltdown (rogue data cache load) | a faulting load whose data forwards before the permission check | **kernel page-table isolation (KPTI)**: unmap kernel memory from user page tables; fixed in later hardware |
| Speculative store bypass, MDS, L1TF and others | other buffers and predictors | microcode updates, buffer clearing, disabling simultaneous multithreading where needed |

Browsers faced Spectre in its purest form, because JavaScript from any website runs in the same process
as other data. Their response is layered: lower-resolution timers (making the reload measurement harder),
gating high-resolution shared memory behind cross-origin isolation, and above all **site isolation**,
one operating-system process per site, so that nothing secret is in the address space a page can reach
transiently. The general lesson is about **isolation boundaries**: speculation can cross a software
boundary (a bounds check, a sandbox) but not a hardware-enforced one (a separate address space), which is
why the robust defences move secrets out of reach rather than trying to stop speculation everywhere.

## Measuring leakage: the t-test methodology

How does a vendor know whether an implementation leaks? Attacking it with every possible model is
impossible, so in 2011 Goodwill, Jun, Jaffe and Rohatgi proposed a model-free test now known as
**TVLA** (test vector leakage assessment). Collect traces in two classes, one with a **fixed** input and
one with **random** inputs, interleaved in random order so that drift affects both. If the device does not
leak, the two classes have the same distribution at every time sample. Compare the means at each sample with
**Welch's t-statistic**:

$$t = \frac{\bar x_F - \bar x_R}{\sqrt{s_F^2/n_F + s_R^2/n_R}},$$

where $\bar x$ and $s^2$ are the sample mean and variance of each class. Under no leakage, $t$ is
approximately standard normal, so the convention is to flag **leakage when $|t| > 4.5$** at any sample:
the false-positive probability per sample is about $7 \times 10^{-6}$. A pass is not a proof of security
(the test sees only first-order mean differences with the chosen number of traces), but a fail is strong
evidence of a problem, which makes TVLA a good regression test in continuous integration for crypto code.

```python run
import numpy as np
rng = np.random.default_rng(5)
SBOX = np.array([0xC, 5, 6, 0xB, 9, 0, 0xA, 0xD, 3, 0xE, 0xF, 8, 4, 7, 1, 2])
HW = np.array([bin(v).count("1") for v in range(16)])
KEY, N = 6, 5000

def welch_t(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))

def unprotected(p):                 # leaks HW of S(p ^ k)
    return HW[SBOX[p ^ KEY]] + rng.normal(0, 1, len(p))

def masked(p):                      # leaks HW of S(p ^ k) ^ m with a fresh random mask m
    m = rng.integers(0, 16, len(p))
    return HW[SBOX[p ^ KEY] ^ m] + rng.normal(0, 1, len(p))

fixed = np.full(N, 3)
random_in = rng.integers(0, 16, N)
for name, impl in [("unprotected", unprotected), ("masked", masked)]:
    t = welch_t(impl(fixed), impl(random_in))
    print("%-12s t = %6.2f   %s" % (name, t, "LEAKS" if abs(t) > 4.5 else "no first-order leak detected"))
```

The masked model passes because, for each fixed value $v$, the value $v \oplus m$ with uniform $m$ is
uniform: its Hamming weight has the same distribution whatever $v$ is. This is the one-time pad argument
of sec-311 applied to physics.

:::warning Common mistakes
1. **"The noise is too big to matter."** Noise only raises the number of measurements, as $(\sigma/s)^2$.
   Attackers average. Never argue security from noise.
2. **Constant-time in the source, not in the binary.** Compilers turn branch-free code back into branches
   or early exits. Use audited primitives, check the generated assembly, or use tools that test for
   secret-dependent behaviour (dudect, ctgrind-style checks with Valgrind, and formal checkers).
3. **Forgetting memory access patterns.** Code with no secret branches can still index a table with a
   secret. Both rules are needed.
4. **Treating Spectre as "a bug in one function".** Any secret in the same address space as attacker-
   influenced code is potentially reachable transiently. Fix by isolation where you can, and by
   barriers or index masking where you cannot.
5. **Reading a TVLA pass as a proof.** It detects first-order mean differences with the traces you
   collected; higher-order and model-specific leaks need further tests.
6. **Leaking through the error path.** Different error messages or timing for "bad padding" and "bad MAC"
   (the padding-oracle and Lucky Thirteen attacks) are side channels too.
:::

:::quiz Quick check
- q: "An early-exit comparison of a 16-byte secret token has a per-byte timing signal of 2 ns and noise with standard deviation 200 ns. Roughly how does the number of samples per guess needed to see the signal compare with a signal of 20 ns under the same noise?"
  options: ["About the same", "About 10 times more", "About 100 times more", "Infinitely more: the leak is hidden"]
  answer: C
  solution: |
    1. To resolve a difference $s$ under noise $\sigma$ you need $n \approx c(\sigma/s)^2$ samples.
    2. Dividing $s$ by 10 multiplies $(\sigma/s)^2$ by 100.
    3. So about **100 times more** samples. A is wrong because the signal shrank; B forgets the square; D is wrong because averaging always reveals a fixed mean difference given enough samples.
- q: "Which of these code properties are required for constant-time code in the usual sense? Select all that apply."
  type: multi
  options: ["No branch condition depends on a secret", "No memory address depends on a secret", "The running time is identical for inputs of different public lengths", "No variable-latency instruction (such as division on many processors) takes a secret operand"]
  answer: [A, B, D]
  solution: |
    1. Secret-dependent branches leak through timing and the branch predictor: A is required.
    2. Secret-dependent addresses leak through the cache: B is required.
    3. Time may depend on public values such as lengths; "constant-time" means independent of secrets, so C is not required.
    4. Variable-latency instructions on secrets leak timing: D is required.
- q: "In the Spectre v1 pattern `if (x < size) y = array2[array1[x] * 4096];`, what carries the secret to the attacker?"
  options: ["The value of `y` returned to the caller", "Which line of `array2` is left in the cache by a transient load", "An exception raised by the out-of-bounds read", "The branch predictor's stored target address"]
  answer: B
  solution: |
    1. For an out-of-bounds `x` the body runs only transiently, so `y` is discarded: A is wrong.
    2. The transient load of `array2[secret * 4096]` brings one cache line in, and squashing does not undo the cache change; the attacker times reloads to find it: **B**.
    3. No architectural exception happens on the squashed path: C is wrong.
    4. The predictor is the means of opening the window, not the carrier of the secret here: D is wrong.
- q: "A TVLA test with 10,000 traces per class finds max |t| = 2.1 over all samples. What can you conclude?"
  options: ["The implementation is secure against all side-channel attacks", "No first-order leakage was detected at this number of traces", "The implementation leaks, because t is not 0", "The test was done wrongly, because t must exceed 4.5"]
  answer: B
  solution: |
    1. Under no leakage, $t$ is roughly standard normal, so values like 2.1 are expected noise.
    2. The threshold 4.5 was not crossed, so **no first-order leak was detected** with these traces.
    3. A overclaims: higher-order or smaller leaks may need more traces or other tests. C confuses noise with signal; D reverses the meaning of the threshold.
:::

## Exercises

:::exercise [easy] A comparison that touches every byte
Write `ct_equal(a, b)` that returns `True` exactly when the byte strings are equal, and that reads
every byte of both inputs whatever their contents (when the lengths are equal). The tests wrap the
inputs in an object that counts reads, so an early exit will be caught.

```python starter
def ct_equal(a, b):
    """True iff a == b; reads every byte of a and b when len(a) == len(b)."""
    # your code here
    pass
```

```python tests
class Counted:
    def __init__(self, data): self.data, self.reads = data, 0
    def __len__(self): return len(self.data)
    def __getitem__(self, i):
        self.reads += 1
        return self.data[i]
    def __iter__(self):
        for i in range(len(self.data)):
            yield self[i]

def run(x, y):
    a, b = Counted(x), Counted(y)
    return ct_equal(a, b), a.reads + b.reads

assert run(b"secret!!", b"secret!!") == (True, 16), "equal inputs"
assert run(b"secret!!", b"Xecret!!") == (False, 16), "mismatch at the first byte must still read every byte"
assert run(b"secret!!", b"secret!X") == (False, 16), "mismatch at the last byte"
assert ct_equal(b"ab", b"abc") is False, "different lengths are unequal"
assert ct_equal(b"", b"") is True
```

:::solution
```python
def ct_equal(a, b):
    if len(a) != len(b):
        return False
    diff = 0
    for x, y in zip(a, b):
        diff |= x ^ y
    return diff == 0
```
`x ^ y` is zero exactly when the bytes agree, and OR-ing all the differences into `diff` keeps any
nonzero bit. The loop has no secret-dependent branch, so every byte is read. The length check is a
branch, but lengths are public. In production, still prefer `hmac.compare_digest`, because Python
and the compiler give no timing guarantee for this loop.
:::
:::

:::exercise [easy] Read a power trace
Simple power analysis gives you the operation sequence of square-and-multiply as a string of `S`
(square) and `M` (multiply). Write `exponent_from_trace(trace)` that returns the secret exponent.

```python starter
def exponent_from_trace(trace):
    # your code here
    pass
```

```python tests
def modexp_trace(g, e, n):
    r, t = 1, []
    for bit in bin(e)[2:]:
        r = r * r % n; t.append("S")
        if bit == "1":
            r = r * g % n; t.append("M")
    return "".join(t)

for e in [1, 2, 5, 0b1011001, 65537, 123456789, 2**64 - 59]:
    assert exponent_from_trace(modexp_trace(3, e, 10007)) == e, f"failed for e={e}"
```

:::hint
Each bit starts with an `S`. Walk through the string: an `S` followed by an `M` is a 1 bit;
an `S` followed by another `S` or by the end is a 0 bit.
:::

:::solution
```python
def exponent_from_trace(trace):
    e, i = 0, 0
    while i < len(trace):
        assert trace[i] == "S"
        if i + 1 < len(trace) and trace[i + 1] == "M":
            e = 2 * e + 1
            i += 2
        else:
            e = 2 * e
            i += 1
    return e
```
Each loop iteration of square-and-multiply emits `S` for every bit and an extra `M` for a 1 bit, so the
trace is a direct encoding of the binary exponent, most significant bit first. Building `e` with
`2*e + bit` reverses that encoding. This is why a single trace can break an unprotected smart card.
:::
:::

:::exercise [medium] A timing attack, end to end
You can call `timer(guess)`, which returns a noisy simulated time for an early-exit comparison of
`guess` with a secret string of digits of known `length`, and `check(guess)`, which returns whether
the guess is right. Write `recover(timer, check, length, samples)` that returns the secret, using
`samples` timing measurements per candidate.

```python starter
import numpy as np

def recover(timer, check, length, samples=300):
    # your code here
    pass
```

```python tests
import numpy as np
def make(secret, noise, seed):
    rng = np.random.default_rng(seed)
    def timer(g):
        t = 40.0
        for a, b in zip(g, secret):
            t += 8.0
            if a != b:
                break
        return t + rng.normal(0, noise)
    return timer, (lambda g: g == secret)

for secret, seed in [("4815", 1), ("162342", 2), ("90", 3)]:
    timer, check = make(secret, 15.0, seed)
    assert recover(timer, check, len(secret), 300) == secret, f"did not recover {secret}"
```

:::hint
Timing finds every digit except the last (a right or wrong last digit costs the same comparisons).
For each earlier position, pad the guess to full length and keep the digit with the largest mean time.
Then try the 10 possible last digits with `check`.
:::

:::solution
```python
import numpy as np

def recover(timer, check, length, samples=300):
    known = ""
    for pos in range(length - 1):
        pad = "0" * (length - pos - 1)
        means = {d: np.mean([timer(known + d + pad) for _ in range(samples)])
                 for d in "0123456789"}
        known += max(means, key=means.get)
    for d in "0123456789":
        if check(known + d):
            return known + d
    return None
```
The right digit at position `pos` lets the comparison continue one byte further, adding 8 ns to the mean.
With 300 samples and noise 15 ns the standard error is under 1 ns, so the maximum is reliable. The last
position is found with at most 10 calls to `check`. The whole attack is linear in the length instead of
exponential.
:::
:::

:::exercise [medium] The Montgomery ladder
Write `ladder(g, e, n)` returning `(g**e % n, trace)`, where `trace` records one `"M"` and then one `"S"`
for every bit of `e` (from the most significant), whatever the bit. Use the invariant $r_1 = r_0 g$.

```python starter
def ladder(g, e, n):
    r0, r1, trace = 1, g % n, []
    # your code here
    return r0, "".join(trace)
```

```python tests
for g, e, n in [(5, 89, 1009), (2, 65537, 999983), (7, 1, 13), (3, 2**40 + 12345, 2**61 - 1)]:
    r, t = ladder(g, e, n)
    assert r == pow(g, e, n), f"wrong result for {g}^{e} mod {n}"
    assert t == "MS" * e.bit_length(), "the trace must be MS for every bit"
assert ladder(5, 0b1000000, 1009)[1] == ladder(5, 0b1111111, 1009)[1], "traces must not depend on the bits"
```

:::hint
For a 0 bit: $r_1 \leftarrow r_0 r_1$, $r_0 \leftarrow r_0^2$. For a 1 bit: $r_0 \leftarrow r_0 r_1$,
$r_1 \leftarrow r_1^2$. Check that both keep $r_1 = r_0 g$.
:::

:::solution
```python
def ladder(g, e, n):
    r0, r1, trace = 1, g % n, []
    for bit in bin(e)[2:]:
        if bit == "0":
            r1 = r0 * r1 % n; trace.append("M")
            r0 = r0 * r0 % n; trace.append("S")
        else:
            r0 = r0 * r1 % n; trace.append("M")
            r1 = r1 * r1 % n; trace.append("S")
    return r0, "".join(trace)
```
If $r_0 = g^a$ and $r_1 = g^{a+1}$, a 0 bit gives $r_0 = g^{2a}$, $r_1 = g^{2a+1}$ and a 1 bit gives
$r_0 = g^{2a+1}$, $r_1 = g^{2a+2}$: the invariant holds and $r_0$ follows the binary expansion of $e$.
The operation sequence is identical for every exponent of a given bit length. In this Python model the
branch on `bit` is still there; hardened code replaces it with a constant-time conditional swap of
$r_0$ and $r_1$, so that neither the instruction stream nor the memory addresses depend on the bit.
:::
:::

:::exercise [hard] Correlation power analysis
Write `cpa(plaintexts, traces)` that returns the 4-bit key guess whose Hamming-weight prediction
$\mathrm{HW}(S(p \oplus k))$ (with the PRESENT S-box `SBOX`) has the largest absolute Pearson
correlation with the traces.

```python starter
import numpy as np
SBOX = [0xC, 5, 6, 0xB, 9, 0, 0xA, 0xD, 3, 0xE, 0xF, 8, 4, 7, 1, 2]

def cpa(plaintexts, traces):
    # your code here
    pass
```

```python tests
import numpy as np
HWt = [bin(v).count("1") for v in range(16)]
for key in range(16):
    rng = np.random.default_rng(100 + key)
    p = rng.integers(0, 16, 400)
    t = 0.3 * np.array([HWt[SBOX[x ^ key]] for x in p]) + 2.0 + rng.normal(0, 0.3, 400)
    assert cpa(p, t) == key, f"failed for key {key}"
```

:::hint
Compute the prediction vector for each of the 16 guesses and use `np.corrcoef(h, traces)[0, 1]`.
Correlation is unaffected by the scale (0.3) and offset (2.0) the tests use, which is why CPA works
without knowing the device's exact power model.
:::

:::solution
```python
import numpy as np
SBOX = [0xC, 5, 6, 0xB, 9, 0, 0xA, 0xD, 3, 0xE, 0xF, 8, 4, 7, 1, 2]
HW = [bin(v).count("1") for v in range(16)]

def cpa(plaintexts, traces):
    traces = np.asarray(traces, dtype=float)
    scores = []
    for k in range(16):
        h = np.array([HW[SBOX[int(x) ^ k]] for x in plaintexts], dtype=float)
        scores.append(abs(np.corrcoef(h, traces)[0, 1]))
    return int(np.argmax(scores))
```
The right key reproduces the true intermediate values, so its predictions are linearly related to the
traces (correlation near the signal-to-noise limit); a wrong key scrambles them through the non-linear
S-box. Pearson correlation ignores the gain and offset of the device, so the attacker needs only the shape
of the leakage model, here the Hamming weight.
:::
:::

:::exercise [hard] A leakage assessment tool
Write `welch_t(a, b)` (Welch's t-statistic for two samples) and `assess(trace_fixed, trace_random)`, which
takes two 2-D arrays (rows are traces, columns are time samples) and returns the list of column indices
where $|t| > 4.5$.

```python starter
import numpy as np

def welch_t(a, b):
    # your code here
    pass

def assess(trace_fixed, trace_random):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(11)
a = rng.normal(0, 1, 500); b = rng.normal(0, 2, 700)
ref = (a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / 500 + b.var(ddof=1) / 700)
assert abs(welch_t(a, b) - ref) < 1e-9, "Welch t formula"

n, T = 3000, 50
F = rng.normal(0, 1, (n, T)); R = rng.normal(0, 1, (n, T))
F[:, 17] += 0.3          # a leak at sample 17
F[:, 40] -= 0.25         # and at sample 40
assert assess(F, R) == [17, 40], "should flag exactly the leaking samples"
assert assess(R[:1500], R[1500:]) == [], "no false alarms on identical distributions"
```

:::solution
```python
import numpy as np

def welch_t(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return (a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))

def assess(trace_fixed, trace_random):
    F, R = np.asarray(trace_fixed, float), np.asarray(trace_random, float)
    flagged = []
    for j in range(F.shape[1]):
        if abs(welch_t(F[:, j], R[:, j])) > 4.5:
            flagged.append(j)
    return flagged
```
A mean shift of 0.3 with unit noise and 3,000 traces per class gives
$t \approx 0.3/\sqrt{2/3000} \approx 11.6$, far over the threshold, while the 50 non-leaking samples have
$|t|$ roughly standard normal, so the chance that any exceeds 4.5 is about $50 \times 7 \times 10^{-6}$.
The threshold is chosen high precisely because a real trace has thousands of samples and we test each one.
:::
:::

:::summary
- A **side channel** is any observable (time, power, cache state, predictor state) whose distribution depends on secrets; noise only raises the number of measurements needed, roughly as $(\sigma/s)^2$.
- Early-exit comparisons and square-and-multiply leak through timing and power; the fixes are branch-free comparison and uniform algorithms such as the **Montgomery ladder**.
- **DPA/CPA** correlate a leakage model (Hamming weight) with traces for each key guess, attacking a key piece by piece; **masking** with random shares removes first-order dependence.
- **Cache attacks** (Flush+Reload, Prime+Probe) observe secret-dependent memory lines; **constant-time code** has no secret-dependent branches, addresses or variable-time instructions.
- **Spectre and Meltdown** use transient execution to read data that the architecture forbids and leak it through the cache; defences combine barriers, index masking, predictor isolation, KPTI and process isolation.
- **TVLA** compares fixed and random input classes with Welch's t-test and flags $|t| > 4.5$: a good regression test, not a proof of security.
:::
