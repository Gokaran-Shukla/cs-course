---
title: "Sequential logic and state machines"
minutes: 65
objectives:
  - "Explain how feedback creates memory, using the SR latch, and why its forbidden input is forbidden"
  - "Distinguish a level-sensitive latch from an edge-triggered flip-flop, and explain setup and hold times"
  - "Build registers, counters and register files from flip-flops, multiplexers and adders"
  - "Compute the maximum clock frequency of a synchronous circuit from its delays"
  - "Design a finite state machine from a description, encode its states and derive its next-state logic"
---

Every circuit in lessons 4 and 5 forgets. Change an adder's inputs and its old answer is gone
for ever. Yet your computer remembers billions of bits, counts the instructions it runs, and
knows, while you type a password, whether you are halfway through it. Memory cannot come from
the gates themselves: a NAND has no memory. It comes from a wiring trick, feeding a gate's
output back into its own input, and from one more ingredient, a **clock**, that tells every
memory cell in the chip *when* to change. With those two ideas you can build registers,
counters, memories, and finally **state machines**: circuits that follow a story, like the
controller of a traffic light, a vending machine, a network protocol, or the processor itself.

## Memory from feedback: the SR latch

Take two NOR gates and connect each one's output to one of the other's inputs. Call the
outputs $Q$ and $\overline{Q}$, and the two remaining inputs $S$ (set) and $R$ (reset):

```text
 R ───┐
      NOR ──┬──── Q              Q    = NOR(R, Q̄)
   ┌──┘     │                    Q̄    = NOR(S, Q)
   │   ┌────┘
   │   └────┐
   └──┐     │
      NOR ──┴──── Q̄
 S ───┘
```

This is an **SR latch**. A circuit whose outputs depend on its past as well as its present
inputs is called **sequential**, and the value it remembers is its **state**. Work through the
cases:

* $S = 1, R = 0$: the lower NOR has an input 1, so $\overline{Q} = 0$; the upper NOR then sees
  $0, 0$, so $Q = 1$. The latch is **set**.
* $S = 0, R = 1$: by symmetry $Q = 0$, $\overline{Q} = 1$. The latch is **reset**.
* $S = 0, R = 0$: each NOR just inverts the other's output. Both $Q = 1, \overline{Q} = 0$ and
  $Q = 0, \overline{Q} = 1$ are stable, so the latch **holds** whichever it was in. That is one
  bit of memory.
* $S = 1, R = 1$: both outputs are forced to 0, so $Q$ and $\overline{Q}$ are no longer
  opposites. Worse, if $S$ and $R$ then drop to 0 together, both gates see $0, 0$ and switch
  to 1, then both see a 1 and switch to 0, and so on. This input is **forbidden**.

We can simulate the feedback by updating both gates together, over and over, until nothing
changes:

```python run
def NOR(a, b):
    return 1 - (a | b)

def settle(s, r, q, qb, limit=8):
    """Update both gates at once until stable. None means it never settles."""
    for _ in range(limit):
        nq, nqb = NOR(r, qb), NOR(s, q)
        if (nq, nqb) == (q, qb):
            return q, qb
        q, qb = nq, nqb
    return None

q, qb = 0, 1
for s, r, what in [(1, 0, "set"), (0, 0, "hold"), (0, 1, "reset"), (0, 0, "hold"),
                   (1, 1, "both"), (0, 0, "release both together")]:
    result = settle(s, r, q, qb)
    if result is None:
        print(f"S={s} R={r} ({what}): never settles, it oscillates")
        break
    q, qb = result
    print(f"S={s} R={r} ({what}): Q={q}  Q-bar={qb}")
```

In a real circuit the two gates never have exactly equal delays, so one wins the race after a
while and the latch falls into a state you cannot predict. A memory cell stuck between 0 and 1
for an unpredictable time is called **metastable**, and avoiding it is a large part of
designing reliable hardware.

## Flip-flops and the clock

The SR latch needs two inputs to store one bit. The **D latch** fixes that. It has a data
input $D$ and an **enable** input $E$: while $E = 1$ the output follows $D$ (the latch is
**transparent**), and while $E = 0$ it holds the last value. (Inside, $D$ and $E$ drive the
$S$ and $R$ of an SR latch through two ANDs and a NOT, so that $S = R = 1$ can never happen.)

Transparency is a problem. Suppose a latch's output passes through an adder and comes back to
its own input, as in a counter. While the latch is open, the new value races round the loop
and changes the input again, and again, as fast as the gates allow. We want every memory cell
to change **once**, at a single instant, and then stay put.

That instant is set by the **clock**, a signal that ticks between 0 and 1 billions of times a
second. An **edge-triggered D flip-flop** copies $D$ to its output $Q$ only at the
**rising edge** of the clock, the moment it goes from 0 to 1, and holds $Q$ at all other times.
A classic way to build one is the **master–slave** design: two D latches in a row, the first
(master) open while the clock is 0 and the second (slave) open while the clock is 1. While the
clock is low the master follows $D$ and the slave holds; when the clock rises, the master
freezes and the slave passes on what the master froze. The output therefore changes only at
the rising edge, to the value $D$ had just before it.

```python run
class DLatch:
    def __init__(self):
        self.q = 0
    def update(self, d, enable):
        if enable:                         # transparent: follow D
            self.q = d
        return self.q                      # otherwise hold

class DFlipFlop:
    def __init__(self):
        self.master, self.slave = DLatch(), DLatch()
    def update(self, d, clk):
        m = self.master.update(d, 1 - clk) # master open while clock is low
        return self.slave.update(m, clk)   # slave open while clock is high

clk = [0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0]
d   = [0, 1, 1, 0, 0, 1, 1, 1, 1, 0, 0, 0, 1, 1]
latch, ff = DLatch(), DFlipFlop()
latch_q = [latch.update(x, c) for x, c in zip(d, clk)]
ff_q = [ff.update(x, c) for x, c in zip(d, clk)]

wave = lambda xs: "".join("‾" if x else "_" for x in xs)
print("clock       ", wave(clk))
print("D           ", wave(d))
print("D latch Q   ", wave(latch_q), " follows D whenever the clock is high")
print("flip-flop Q ", wave(ff_q), " changes only at rising edges")
```

Look at time step 3: $D$ dips to 0 while the clock is high. The latch passes the dip straight
through; the flip-flop ignores it, because it only looks at $D$ at the edge.

A flip-flop needs $D$ to be steady for a short **setup time** before the edge and a short
**hold time** after it. Its output appears a **clock-to-Q delay** after the edge. If $D$ changes
inside the setup-hold window, the flip-flop can go metastable. This is a real danger for
inputs that come from outside the clock's world, such as a button press or data from another
chip; designers pass them through two flip-flops in a row (a **synchroniser**), giving any
metastability a whole clock cycle to resolve.

In Verilog, a flip-flop is written as a block that runs "at every rising edge of the clock":

```verilog
module dff(input wire clk, input wire d, output reg q);
  always @(posedge clk)
    q <= d;          // non-blocking assignment: all flip-flops update together
endmodule
```

## Registers, counters and memory

Put $n$ flip-flops side by side on the same clock and you have an $n$-bit **register**. Most
registers also have a **load** (write-enable) input: when it is 0 the register should keep its
value. The standard way to build that is a multiplexer in front of each flip-flop, feeding back
the flip-flop's own output when load is 0:

$$Q_{\text{next}} = \text{mux}(Q, D, \text{load}).$$

This is exactly how *The Elements of Computing Systems* builds its "Bit" and "Register" chips
from one primitive flip-flop.

Feed a register's output through a combinational circuit and back into its input and you have
the general shape of **every** synchronous circuit:

```text
             ┌──────────────────────────────┐
 inputs ────►│  combinational next-state    │
        ┌───►│  logic (adders, muxes, ...)  ├──┐
        │    └──────────────────────────────┘  │ next state
        │         ┌────────────────────┐       │
        └─────────┤  register (state)  │◄──────┘
       state      └─────────▲──────────┘
                            │ clock
```

A **counter** is the simplest example: the next-state logic is an incrementer (an adder with
$b = 0$ and carry in 1), plus a reset and an enable. In Python we model a clocked circuit as a
function from (current state, inputs) to next state, called once per clock tick; the state only
ever changes at the tick.

```python run
def counter_next(q, enable, reset, bits=4):
    if reset:                            # synchronous reset: takes effect at the tick
        return 0
    if enable:
        return (q + 1) % (1 << bits)     # the incrementer wraps like any n-bit adder
    return q                             # load = 0: the mux feeds Q back

q = 0
trace = []
for tick in range(20):
    enable = int(tick % 5 != 4)          # pause on every fifth tick
    reset = int(tick == 17)
    q = counter_next(q, enable, reset)
    trace.append(q)
print("counter after each tick:", trace)

# A shift register moves every bit one place per tick: the basis of serial links.
reg = [0, 0, 0, 0]
for bit in [1, 0, 1, 1]:
    reg = [bit] + reg[:-1]
    print("shifted in", bit, "->", reg)
```

A **register file** is a small array of registers, such as the 32 registers of a RISC-V
processor. Writing uses a decoder (lesson 5) to turn on the load input of the one register
whose number is on the address wires; reading uses a multiplexer to pick the addressed
register's output. **RAM** is the same idea at a much larger scale, though real memory chips
store each bit far more compactly than a flip-flop: a static RAM cell uses six transistors,
and a dynamic RAM cell stores the bit as charge on a tiny capacitor that must be refreshed
thousands of times a second.

## Clocked design and its speed limit

The rule of **synchronous design** is: every flip-flop shares one clock, and between ticks the
combinational logic must finish computing the next state. That gives a speed limit. After a
rising edge, the new state appears at the flip-flop outputs after the clock-to-Q delay
$t_{cq}$; it then passes through the slowest combinational path, $t_{comb}$; and it must
arrive a setup time $t_{su}$ before the next edge. So the clock period $T$ must satisfy

$$T \ge t_{cq} + t_{comb} + t_{su}, \qquad f_{\max} = \frac{1}{t_{cq} + t_{comb} + t_{su}}.$$

This is why the fast adders of lesson 5 matter: the adder is often on the critical path, and
its delay directly limits the clock frequency. It is also why processors are **pipelined**
(you will meet this in the computer architecture module): cutting a long combinational path
into stages with registers between them lets the clock tick faster.

:::example How fast can the counter run?
**Problem.** A 64-bit counter uses flip-flops with $t_{cq} = 40$ ps and $t_{su} = 30$ ps. Its
incrementer is a ripple-carry adder, then is replaced by a Kogge–Stone adder. With 25 ps per
gate, and the gate-delay counts from lesson 5 (129 for ripple, 13 for Kogge–Stone), what is the
maximum clock frequency in each case?

**Plan.** Add up $t_{cq} + t_{comb} + t_{su}$ to get the minimum period, then invert it.

1. Ripple: $t_{comb} = 129 \times 25 = 3225$ ps. Period $\ge 40 + 3225 + 30 = 3295$ ps, so
   $f_{\max} = 1 / (3295 \times 10^{-12}\ \text{s}) \approx 303$ MHz.
2. Kogge–Stone: $t_{comb} = 13 \times 25 = 325$ ps. Period $\ge 40 + 325 + 30 = 395$ ps, so
   $f_{\max} \approx 2.53$ GHz.
3. **Answer.** About 0.3 GHz with ripple carry and 2.5 GHz with the prefix adder.

**Check.** With the prefix adder, the flip-flop overhead ($70$ ps) is now 18% of the period:
as the logic gets faster, the fixed cost of the flip-flops matters more, which is one reason
pipelines cannot be cut into arbitrarily many stages. (A counter incrementer only adds 1, so a
real designer could use a simpler circuit than a full adder; the principle is the same.)

```python run
for name, gates in [("ripple", 129), ("Kogge-Stone", 13)]:
    period_ps = 40 + gates * 25 + 30
    print(f"{name:12} period {period_ps:5} ps -> f_max = {1e12 / period_ps / 1e9:.2f} GHz")
```
:::

## Finite state machines

A **finite state machine** (FSM) is the abstract version of "register plus next-state logic".
It has

* a finite set of **states**, one of which is the **initial state**;
* an input alphabet (here usually the bits 0 and 1);
* a **transition function** that gives the next state from the current state and input;
* an **output** function.

There are two flavours. In a **Moore machine** the output depends only on the current state. In
a **Mealy machine** it depends on the state *and* the current input, so it can react within the
same clock cycle, often with fewer states; Moore outputs are steadier, because they change only
at clock edges. We draw an FSM as a **state diagram**, circles for states and arrows labelled
with inputs, or as a **state table**.

FSMs are everywhere: the controller in a lift or a washing machine, the parser that recognises
keywords in a compiler, every regular expression (which a regex engine compiles into a state
machine), the connection states of the TCP network protocol, and the control unit of a
processor, which steps through fetch, decode and execute.

:::example A sequence detector for 1011
**Problem.** A serial line delivers one bit per clock tick. Design a Moore machine whose output
is 1 exactly when the last four bits received were `1011`. Matches may overlap: in
`1011011` the detector should fire twice.

**Plan.** Let each state remember the **longest prefix of `1011` that the recent input ends
with**. That is all the machine needs to know about the past. Then work out each transition
by asking: after appending this bit, what is the longest prefix of the pattern that the input
now ends with?

1. **States.** S0: no progress. S1: seen `1`. S2: seen `10`. S3: seen `101`. S4: seen `1011`
   (output 1). All others output 0.
2. **Transitions.**

   | State | input 0 | input 1 | output |
   |---|---|---|---|
   | S0 (nothing) | S0 | S1 | 0 |
   | S1 (`1`) | S2 | S1 | 0 |
   | S2 (`10`) | S0 | S3 | 0 |
   | S3 (`101`) | S2 | S4 | 0 |
   | S4 (`1011`) | S2 | S1 | 1 |

   Two entries need thought. From S3, a 0 gives `1010`, which ends in `10`: go to S2, not S0.
   From S4, a 1 gives `10111`, which ends in `1` (S1), and a 0 gives `10110`, which ends in
   `10` (S2). Those are the overlaps.
3. **Encoding.** Five states need $\lceil \log_2 5 \rceil = 3$ flip-flops in binary, or 5 in
   **one-hot** encoding (one flip-flop per state, exactly one of them 1). One-hot uses more
   flip-flops but its next-state logic is simpler and faster, so it is popular on FPGAs.

**Check.** Run the table on random input and compare with the obvious test, "does the input so
far end with `1011`?":

```python run
import random

delta = {("S0", 0): "S0", ("S0", 1): "S1", ("S1", 0): "S2", ("S1", 1): "S1",
         ("S2", 0): "S0", ("S2", 1): "S3", ("S3", 0): "S2", ("S3", 1): "S4",
         ("S4", 0): "S2", ("S4", 1): "S1"}
out = {"S0": 0, "S1": 0, "S2": 0, "S3": 0, "S4": 1}

def run(bits):
    state, outputs = "S0", []
    for b in bits:
        state = delta[(state, b)]          # one clock tick
        outputs.append(out[state])
    return outputs

print("1011011 ->", run([1, 0, 1, 1, 0, 1, 1]))
random.seed(2)
stream = [random.randint(0, 1) for _ in range(10_000)]
text = "".join(map(str, stream))
expected = [int(text[:i + 1].endswith("1011")) for i in range(len(text))]
assert run(stream) == expected
print("matches the brute-force check on 10,000 random bits; fired", sum(expected), "times")
```
:::

## From state table to circuit

An FSM becomes hardware in four steps: (1) list the states and the transition table; (2)
**encode** each state as a pattern of flip-flop bits; (3) write the next-state bits and the
outputs as truth tables of (current state bits, inputs); (4) simplify each one with lesson 4's
tools. Unused state codes become don't cares, which often makes the logic smaller.

:::example A circuit that checks divisibility by 3
**Problem.** Bits of a binary number arrive one per tick, most significant first. Build a
circuit with two flip-flops whose output is 1 when the number received so far is divisible
by 3.

**Plan.** Track the remainder $r$ of the number so far modulo 3. Appending a bit $x$ turns a
number $N$ into $2N + x$, so the remainder becomes $(2r + x) \bmod 3$. That is a 3-state
machine; encode it, tabulate, and simplify.

1. **States and transitions.** $r = 0$: on 0 stay at 0, on 1 go to 1. $r = 1$: on 0 go to
   $2$, on 1 go to $(2 + 1) \bmod 3 = 0$. $r = 2$: on 0 go to $4 \bmod 3 = 1$, on 1 go to
   $5 \bmod 3 = 2$. The output is 1 in state 0 (a Moore machine).
2. **Encode** $r$ in binary as $q_1 q_0$: 00, 01, 10. The code 11 is never used, so it is a
   don't care.
3. **Tabulate** the next state $q_1' q_0'$:

   | $q_1 q_0$ | $x = 0$ | $x = 1$ |
   |---|---|---|
   | 00 | 00 | 01 |
   | 01 | 10 | 00 |
   | 10 | 01 | 10 |
   | 11 | XX | XX |

4. **Simplify** each bit with a K-map, using the don't cares. $q_1' = 1$ for $(q_1q_0x) = 010$
   and $101$; grouping 010 with the don't care 110 gives $q_0\overline{x}$, and 101 with 111
   gives $q_1 x$:
   $$q_1' = q_0\,\overline{x} + q_1\,x.$$
   $q_0' = 1$ for 001 and 100; 100 groups with the don't care 110 to give $q_1\overline{x}$,
   and 001 has no neighbours that are 1 or X, so it stays a full minterm:
   $$q_0' = q_1\,\overline{x} + \overline{q_1}\,\overline{q_0}\,x.$$
   The output is $\text{NOR}(q_1, q_0)$.

**Check.** Simulate the gate equations on every number up to 5,000:

```python run
def next_state(q1, q0, x):
    nx = 1 - x
    return (q0 & nx) | (q1 & x), (q1 & nx) | ((1 - q1) & (1 - q0) & x)

for n in range(5000):
    q1 = q0 = 0                                  # reset: remainder 0
    for ch in bin(n)[2:]:                        # most significant bit first
        q1, q0 = next_state(q1, q0, int(ch))     # one clock tick per bit
        assert (q1, q0) != (1, 1), "the unused code is never reached"
    assert 1 - (q1 | q0) == int(n % 3 == 0), n
print("two flip-flops and a few gates test divisibility by 3 for every n < 5000")
```
:::

Here is the same machine in Verilog, in the usual style: one block for the state register and
one combinational block for the next state.

```verilog
module div3(input wire clk, reset, x, output wire divisible);
  reg [1:0] r;                             // the remainder: the state register
  always @(posedge clk)
    if (reset) r <= 2'd0;
    else case (r)
      2'd0: r <= x ? 2'd1 : 2'd0;
      2'd1: r <= x ? 2'd0 : 2'd2;
      2'd2: r <= x ? 2'd2 : 2'd1;
      default: r <= 2'd0;                  // the unused code 3 recovers to 0
    endcase
  assign divisible = (r == 2'd0);
endmodule
```

Two machines can behave identically even though one has more states; for instance, a detector
designed carelessly might have two different states that both mean "seen `1`". Merging such
**equivalent states** is called **state minimisation**, and it is the last exercise of this
lesson. The minimal machine for a regular expression is unique, a fact that underlies the
theory of computation you will meet later in the course.

:::warning Common mistakes
1. **Using latches where flip-flops are meant.** A transparent latch inside a feedback loop
   lets the value race round many times in one clock phase. In synchronous design, state lives
   in edge-triggered flip-flops.
2. **Updating state variables one at a time in a simulation.** In hardware all flip-flops
   change together at the edge. In Python, compute *all* next-state values from the *old*
   state, then assign them together (`q1, q0 = next_state(q1, q0, x)`). Updating `q1` first
   and then using the new `q1` to compute `q0` simulates a different circuit. In Verilog,
   use the non-blocking `<=` in clocked blocks for the same reason.
3. **Forgetting the overlap in sequence detectors.** After a match, or after a mismatch, do
   not jump back to the start state automatically: ask what the longest prefix of the pattern
   is that the input now ends with.
4. **Ignoring unused state codes.** If noise or a missing reset puts a machine into an unused
   code, it may stay stuck there for ever. Make sure every unused code leads back to a valid
   state (the `default` in the Verilog above).
5. **Forgetting the flip-flop overheads in timing.** The clock period is
   $t_{cq} + t_{comb} + t_{su}$, not just the logic delay.
6. **Confusing Moore and Mealy timing.** A Moore output reflects the state, so it reacts to an
   input one tick later than a Mealy output computed from the same input.
:::

:::quiz Quick check
- q: "What is the key difference between a D latch and an edge-triggered D flip-flop?"
  options: ["The latch follows D for the whole time its enable is high; the flip-flop samples D only at the clock edge", "The latch stores a bit and the flip-flop does not", "The flip-flop is combinational and the latch is sequential", "The latch has two outputs and the flip-flop has none"]
  answer: A
  solution: |
    1. A D latch is **transparent**: while enabled, Q follows every change of D.
    2. A flip-flop copies D to Q only at the rising (or falling) clock edge and holds otherwise: **A**.
    3. B and C are wrong: both store a bit, and both are sequential. D is wrong: both have an output Q (and often Q-bar).
- q: "A synchronous circuit has flip-flops with clock-to-Q delay 50 ps and setup time 50 ps, and its slowest combinational path takes 400 ps. What is the highest clock frequency?"
  options: ["2 GHz", "2.5 GHz", "1 GHz", "4 GHz"]
  answer: A
  solution: |
    1. Minimum period $T = t_{cq} + t_{comb} + t_{su} = 50 + 400 + 50 = 500$ ps.
    2. $f_{\max} = 1 / (500 \times 10^{-12}\ \text{s}) = 2 \times 10^9$ Hz = **2 GHz**: **A**.
    3. B ignores the flip-flop overheads ($1 / 400$ ps). C doubles the period by mistake. D uses only the 250 ps half-period.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["A Moore machine's output depends only on its current state", "A Moore machine's output can change in the same cycle as the input, before the clock edge", "A detector for the pattern 1011 can be built as a Moore machine", "A machine with 5 states needs at least 3 flip-flops in binary encoding"]
  answer: [A, C, D]
  solution: |
    1. A is the definition of a Moore machine: true.
    2. B describes a **Mealy** machine, whose output is computed from the input as well. A Moore output only changes when the state changes, at a clock edge: false.
    3. C: the example in this lesson is exactly such a machine: true.
    4. D: 2 flip-flops give only 4 codes, 3 give 8, and $\lceil \log_2 5 \rceil = 3$: true. So **A, C and D**.
- q: "An SR latch built from NOR gates receives $S = 1$, $R = 1$. What are its outputs?"
  options: ["$Q = 0$, $\\overline{Q} = 0$", "$Q = 1$, $\\overline{Q} = 0$", "$Q = 0$, $\\overline{Q} = 1$", "$Q = 1$, $\\overline{Q} = 1$"]
  answer: A
  solution: |
    1. Each NOR gate has one input tied to $S$ or $R$, which is 1, and a NOR with any input 1 outputs 0.
    2. So both outputs are 0: **A**. They are no longer complements, which is why this input is forbidden; releasing both inputs together then leads to oscillation or an unpredictable final state.
    3. B and C are the set and reset states. D would need both NOR gates to see only 0s.
- q: "How many flip-flops does a one-hot encoding of a 12-state machine use, compared with a binary encoding?"
  options: ["12 one-hot, 4 binary", "4 one-hot, 12 binary", "12 one-hot, 3 binary", "6 one-hot, 4 binary"]
  answer: A
  solution: |
    1. One-hot uses one flip-flop per state, exactly one of them 1 at a time: 12.
    2. Binary needs enough bits to give each state its own code: $2^3 = 8 < 12 \le 16 = 2^4$, so 4. **A**.
    3. B swaps them. C's 3 bits give only 8 codes. D halves the one-hot count for no reason.
:::

## Exercises

:::exercise [easy] Simulate an SR latch
Write `sr_latch(s, r, q, qb)` that simulates the NOR latch from the lesson: starting from
outputs `q`, `qb`, update both gates at the same time with `q = NOR(r, qb)`, `qb = NOR(s, q)`
(both using the old values) until nothing changes, and return the stable `(q, qb)`. If it has
not settled after 10 updates, return `None`.

```python starter
def sr_latch(s, r, q, qb):
    # your code here
    pass
```

```python tests
assert sr_latch(1, 0, 0, 1) == (1, 0), "set"
assert sr_latch(0, 1, 1, 0) == (0, 1), "reset"
assert sr_latch(0, 0, 1, 0) == (1, 0), "hold 1"
assert sr_latch(0, 0, 0, 1) == (0, 1), "hold 0"
assert sr_latch(1, 0, 1, 0) == (1, 0), "set when already set"
assert sr_latch(1, 1, 1, 0) == (0, 0), "forbidden input forces both outputs to 0"
assert sr_latch(0, 0, 0, 0) is None, "releasing S and R together oscillates"
```

:::solution
```python
def sr_latch(s, r, q, qb):
    nor = lambda a, b: 1 - (a | b)
    for _ in range(10):
        nq, nqb = nor(r, qb), nor(s, q)
        if (nq, nqb) == (q, qb):
            return q, qb
        q, qb = nq, nqb
    return None
```
Both new values are computed from the old ones before either is stored, which models two
gates with equal delays responding at the same moment. A stable pair is a state the real latch
can sit in. From `(0, 0)` with `S = R = 0`, both gates switch to 1, then both back to 0, for
ever: the simulation shows the oscillation that, in a real circuit with unequal delays, ends in
an unpredictable (possibly metastable) state.
:::
:::

:::exercise [easy] A counter with enable and reset
A 4-bit counter starts at 0. On each clock tick it receives `(enable, reset)`: if `reset` is 1
the counter becomes 0 (reset wins over enable); otherwise if `enable` is 1 it adds 1, wrapping
from 15 to 0; otherwise it keeps its value. Write `run_counter(ticks)` that takes a list of
`(enable, reset)` pairs and returns the list of counter values after each tick.

```python starter
def run_counter(ticks):
    # your code here
    pass
```

```python tests
assert run_counter([]) == []
assert run_counter([(1, 0)] * 3) == [1, 2, 3]
assert run_counter([(1, 0), (0, 0), (1, 0)]) == [1, 1, 2], "enable 0 holds"
assert run_counter([(1, 0)] * 17)[-2:] == [0, 1], "wraps from 15 to 0"
assert run_counter([(1, 0), (1, 0), (1, 1), (1, 0)]) == [1, 2, 0, 1], "reset wins over enable"
assert run_counter([(0, 1)]) == [0]
```

:::solution
```python
def run_counter(ticks):
    q, values = 0, []
    for enable, reset in ticks:
        if reset:
            q = 0
        elif enable:
            q = (q + 1) % 16
        values.append(q)
    return values
```
The variable `q` is the state register and the body of the loop is the next-state logic,
evaluated once per tick. In hardware the `if`/`elif` becomes two multiplexers in front of the
flip-flops: one chooses between $q$ and $q + 1$ by `enable`, the next chooses between that and
0 by `reset`, which is why the mux closest to the flip-flops (reset) has priority.
:::
:::

:::exercise [medium] A linear-feedback shift register
A **linear-feedback shift register** (LFSR) is a shift register whose new input bit is the XOR
of some of its bits. It produces a long, random-looking sequence with almost no hardware, and
is used for test patterns, scramblers in communication links and error-detecting codes.
For a 4-bit state `s` (an integer), one tick computes `fb = bit 3 XOR bit 2` of `s`, then
shifts left by one, putting `fb` into bit 0 and dropping the old bit 3.
Write `lfsr_step(s)` and `lfsr_period(seed)`, the number of ticks until the state first returns
to `seed`.

```python starter
def lfsr_step(s):
    pass

def lfsr_period(seed):
    pass
```

```python tests
assert lfsr_step(0b0001) == 0b0010
assert lfsr_step(0b0100) == 0b1001, "bit 2 is 1, bit 3 is 0: feedback 1"
assert lfsr_step(0b1100) == 0b1000, "bits 3 and 2 both 1: feedback 0"
assert lfsr_step(0b1000) == 0b0001
assert all(0 <= lfsr_step(s) < 16 for s in range(16)), "the state must stay 4 bits"
assert lfsr_period(0) == 1, "the all-zero state is stuck"
for seed in range(1, 16):
    assert lfsr_period(seed) == 15, f"seed {seed}: these taps give the maximal period 15"
seen, s = set(), 1
for _ in range(15):
    seen.add(s); s = lfsr_step(s)
assert seen == set(range(1, 16)), "visits every non-zero state once"
```

:::hint
`(s >> 3) & 1` and `(s >> 2) & 1` give bits 3 and 2. Shift with `(s << 1)`, OR in the
feedback bit, and mask with `& 0xF` to drop the bit that falls off the top. For the period,
step once, then keep stepping and counting until you are back at `seed`.
:::

:::solution
```python
def lfsr_step(s):
    fb = ((s >> 3) ^ (s >> 2)) & 1
    return ((s << 1) | fb) & 0xF

def lfsr_period(seed):
    s, n = lfsr_step(seed), 1
    while s != seed:
        s, n = lfsr_step(s), n + 1
    return n
```
A 4-bit register has 16 states, and the zero state maps to itself (XOR of zeros is zero), so
the best possible period is 15. These taps achieve it because the feedback polynomial
$x^4 + x^3 + 1$ is **primitive** over the field of two elements. Badly chosen taps split the
15 non-zero states into several shorter cycles. The same circuits, with longer registers,
compute the CRC checksums that protect Ethernet frames and files in ZIP archives.
:::
:::

:::exercise [medium] Divisibility by any k
Generalise the divisible-by-3 machine. Write `mod_fsm(k)` that returns the transition table of
the remainder machine as a dict mapping `(r, bit)` to the next remainder, for `r` in
`range(k)` and `bit` in `(0, 1)`. Then write `divisible(bits, k)` that runs the machine from
state 0 over a string of `'0'`/`'1'` characters (most significant first) and returns `True`
if the number is divisible by `k`. Use only the table and the state, never `int(bits, 2)`.

```python starter
def mod_fsm(k):
    pass

def divisible(bits, k):
    pass
```

```python tests
t3 = mod_fsm(3)
assert t3 == {(0, 0): 0, (0, 1): 1, (1, 0): 2, (1, 1): 0, (2, 0): 1, (2, 1): 2}
assert len(mod_fsm(7)) == 14
assert divisible("110", 3) and not divisible("111", 3)
assert divisible("", 5), "the empty input is the number 0"
import random
random.seed(31)
for _ in range(500):
    n, k = random.getrandbits(40), random.randint(1, 30)
    assert divisible(bin(n)[2:], k) == (n % k == 0), f"{n} mod {k}"
```

:::solution
```python
def mod_fsm(k):
    return {(r, b): (2 * r + b) % k for r in range(k) for b in (0, 1)}

def divisible(bits, k):
    table = mod_fsm(k)
    r = 0
    for ch in bits:
        r = table[(r, int(ch))]
    return r == 0
```
Appending a bit $b$ to the number $N$ gives $2N + b$, and
$(2N + b) \bmod k = (2(N \bmod k) + b) \bmod k$, so the remainder is all the machine needs to
remember. The machine has $k$ states however long the input is, which is what "finite" means:
it can check a number with a million bits using $\lceil \log_2 k \rceil$ flip-flops. In the
language of the theory of computation, the binary numerals divisible by $k$ form a
**regular language**.
:::
:::

:::exercise [hard] A detector for any pattern
Generalise the `1011` detector. Write `build_detector(pattern)` for a non-empty string of
`'0'`/`'1'`, returning a transition table: a dict mapping `(state, ch)` to the next state, for
states `0` to `m` (where `m = len(pattern)`) and `ch` in `'01'`. State `i` means "the longest
prefix of the pattern that the input so far ends with has length `i`", so state `m` means a
match. Then write `detect(pattern, stream)` returning, for each character of `stream`, 1 if
the input up to and including it ends with `pattern` and 0 otherwise. Matches may overlap.
`detect` must run the table: one dictionary lookup per character.

```python starter
def build_detector(pattern):
    pass

def detect(pattern, stream):
    pass
```

```python tests
t = build_detector("1011")
assert t[(3, "0")] == 2 and t[(4, "1")] == 1 and t[(4, "0")] == 2, "the overlaps from the lesson's table"
assert set(s for s, _ in t) == set(range(5)) and len(t) == 10
assert detect("1011", "1011011") == [0, 0, 0, 1, 0, 0, 1]
assert detect("11", "1111") == [0, 1, 1, 1], "overlapping matches"
assert detect("0", "0100") == [1, 0, 1, 1]
import random
random.seed(140)
for _ in range(200):
    p = "".join(random.choice("01") for _ in range(random.randint(1, 7)))
    s = "".join(random.choice("01") for _ in range(60))
    want = [int(s[:i + 1].endswith(p)) for i in range(len(s))]
    assert detect(p, s) == want, f"pattern {p}"
    assert len(build_detector(p)) == 2 * (len(p) + 1)
```

:::hint
To fill the table directly: for state `i` and character `ch`, form the string
`w = pattern[:i] + ch` and find the largest `k <= m` such that `w` ends with `pattern[:k]`
(`k = 0` always works). That costs $O(m^2)$ per entry, which is fine for short patterns.
In `detect`, keep a state starting at 0, look up the next state per character, and output
`int(state == m)`.
:::

:::solution
```python
def build_detector(pattern):
    m = len(pattern)
    table = {}
    for i in range(m + 1):
        for ch in "01":
            w = pattern[:i] + ch
            k = min(m, len(w))
            while not w.endswith(pattern[:k]):
                k -= 1
            table[(i, ch)] = k
    return table

def detect(pattern, stream):
    table = build_detector(pattern)
    state, out = 0, []
    for ch in stream:
        state = table[(state, ch)]
        out.append(int(state == len(pattern)))
    return out
```
Why is "longest prefix the input ends with" enough to remember? Any future match must start
somewhere in the recent input, and the longest prefix that is also a suffix contains every
shorter candidate. So the state holds exactly the information that matters, and the machine
has only $m + 1$ states. This is the automaton behind the Knuth–Morris–Pratt string-matching
algorithm (1977), which computes the same transitions in linear time using a "failure
function", and it is what a hardware intrusion-detection system does at line rate, with
thousands of patterns at once.
:::
:::

:::exercise [hard] Minimise a state machine
Two states of a Moore machine are **equivalent** if, for every input string, the machine
produces the same outputs starting from either one. Write
`minimise(start, alphabet, delta, out)` that returns the number of states of the smallest
equivalent machine: count the states reachable from `start`, merging equivalent ones.
`delta` maps `(state, symbol)` to a state and `out` maps each state to its output.

Use **partition refinement** (Moore's algorithm): start by grouping the reachable states by
their output. Then repeatedly split each group: two states stay together only if, for every
symbol, their next states lie in the same group. Stop when no group splits.

```python starter
def minimise(start, alphabet, delta, out):
    pass
```

```python tests
# the 1011 detector is already minimal
d = {("S0", 0): "S0", ("S0", 1): "S1", ("S1", 0): "S2", ("S1", 1): "S1",
     ("S2", 0): "S0", ("S2", 1): "S3", ("S3", 0): "S2", ("S3", 1): "S4",
     ("S4", 0): "S2", ("S4", 1): "S1"}
o = {"S0": 0, "S1": 0, "S2": 0, "S3": 0, "S4": 1}
assert minimise("S0", [0, 1], d, o) == 5
# a parity machine with a duplicated state and an unreachable one
d2 = {("E", 0): "E2", ("E", 1): "O", ("E2", 0): "E", ("E2", 1): "O",
      ("O", 0): "O", ("O", 1): "E", ("X", 0): "X", ("X", 1): "X"}
o2 = {"E": 0, "E2": 0, "O": 1, "X": 1}
assert minimise("E", [0, 1], d2, o2) == 2, "E and E2 merge, X is unreachable"
# compare with a brute-force definition on random machines
import random
from itertools import product
def brute(start, alphabet, delta, out):
    reach, todo = {start}, [start]
    while todo:
        s = todo.pop()
        for a in alphabet:
            t = delta[(s, a)]
            if t not in reach:
                reach.add(t); todo.append(t)
    n = len(delta) // len(alphabet)
    def sig(s):
        res = []
        for L in range(n + 1):
            for w in product(alphabet, repeat=L):
                q = s
                for a in w:
                    q = delta[(q, a)]
                res.append(out[q])
        return tuple(res)
    return len({sig(s) for s in reach})
random.seed(7)
for _ in range(150):
    n = random.randint(1, 6)
    alphabet = [0, 1]
    delta = {(s, a): random.randrange(n) for s in range(n) for a in alphabet}
    out = {s: random.randint(0, 1) for s in range(n)}
    assert minimise(0, alphabet, delta, out) == brute(0, alphabet, delta, out), (delta, out)
```

:::hint
First find the reachable states with a search from `start`. Keep a dict `block` from state to
a group number, initially `out[s]`. In each round, give every state the signature
`(block[s], tuple(block[delta[(s, a)]] for a in alphabet))`, renumber the distinct signatures
as the new groups, and stop when the number of groups no longer grows.
:::

:::solution
```python
def minimise(start, alphabet, delta, out):
    reach, todo = {start}, [start]
    while todo:
        s = todo.pop()
        for a in alphabet:
            t = delta[(s, a)]
            if t not in reach:
                reach.add(t)
                todo.append(t)
    block = {s: out[s] for s in reach}
    count = len(set(block.values()))
    while True:
        sig = {s: (block[s], tuple(block[delta[(s, a)]] for a in alphabet)) for s in reach}
        ids = {}
        for s in sorted(reach, key=str):
            ids.setdefault(sig[s], len(ids))
        block = {s: ids[sig[s]] for s in reach}
        if len(ids) == count:
            return count
        count = len(ids)
```
After round $k$, two states share a group exactly when no input string of length at most $k$
tells them apart: the signature combines "same output now" with "same group after each
symbol". Groups only ever split, never merge, and there are at most as many groups as states,
so the process stops; when a round splits nothing, no longer string can split anything either,
so the groups are exactly the equivalence classes. Each class becomes one state of the minimal
machine. Including the old group number in the signature guarantees that a round can only
refine the previous partition. Hopcroft's algorithm (1971) does the same job in
$O(n \log n)$ time for large machines.
:::
:::

:::summary
- **Feedback** creates memory: two cross-coupled NOR gates form an **SR latch** that sets,
  resets and holds one bit; $S = R = 1$ is forbidden and can lead to oscillation or
  **metastability**.
- A **D latch** is transparent while enabled; an **edge-triggered D flip-flop** (for example,
  master–slave) samples $D$ only at the clock edge. It needs $D$ stable for a **setup time**
  before and a **hold time** after the edge, and its output appears after the
  **clock-to-Q delay**.
- **Registers** are flip-flops sharing a clock, with a mux for load enable; **counters**,
  **shift registers**, **register files** and RAM add incrementers, shifting, decoders and
  multiplexers.
- **Synchronous design**: state in flip-flops, next state computed by combinational logic,
  everything updated at the clock edge. The clock period must be at least
  $t_{cq} + t_{comb} + t_{su}$.
- A **finite state machine** has states, transitions and outputs; **Moore** outputs depend on
  the state only, **Mealy** outputs on the state and the input.
- To build an FSM: design the state table, **encode** the states (binary, one-hot), write the
  next-state truth tables (unused codes are don't cares) and simplify them. Equivalent states
  can be merged by **state minimisation**.
:::
