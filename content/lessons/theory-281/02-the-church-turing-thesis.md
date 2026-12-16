---
title: "The Church-Turing thesis"
minutes: 100
objectives:
  - "State the Church-Turing thesis, explain why it is a thesis rather than a theorem, and give the evidence for it"
  - "Encode graphs, automata and Turing machines as strings and describe Turing machines at a high level"
  - "Explain and implement a universal Turing machine"
  - "Show that register machines, two-stack machines and the lambda calculus compute the same things as Turing machines"
  - "Distinguish the Church-Turing thesis from its physical and complexity-theoretic extensions"
---

Your laptop runs Python, your phone runs Swift, a graphics card runs thousands of tiny programs in
parallel, and people have built working computers inside Minecraft, Conway's Game of Life and the card
game *Magic: The Gathering*. These systems look nothing alike, yet every one of them can compute exactly
the same functions, no more and no less, as the humble tape machine of the last lesson. Why should a
model invented in 1936 for a human clerk with a pencil capture *every* algorithm, including ones running on
hardware Turing never imagined? This lesson presents the claim that it does, the **Church-Turing thesis**,
the evidence for it, and its most important consequence: a single machine that can run every other machine.

## What is an algorithm?

In 1900 David Hilbert listed 23 problems for the new century. The **tenth** asked for "a process according
to which it can be determined by a finite number of operations" whether a polynomial equation with integer
coefficients, such as $x^2 + y^2 - 3z^2 = 0$, has a solution in integers. Hilbert assumed such a process
existed and only needed to be found. Nobody at the time could have proved that it does **not** exist,
because there was no precise definition of "process": you cannot prove that no recipe exists without saying
what counts as a recipe.

In 1936 two definitions appeared almost at once. Alonzo Church defined computable functions with his
**lambda calculus**, a notation built from nothing but function definition and application. Alan Turing
defined them with his machines. Turing showed the two definitions are equivalent, and so were Kurt Gödel's
**general recursive functions** and Emil Post's production systems. Every later attempt has landed on the
same class.

:::definition The Church-Turing thesis
Every function that can be computed by an **algorithm** (an effective, step-by-step mechanical procedure)
can be computed by a Turing machine. Equivalently: the intuitive notion of an algorithm is captured exactly
by Turing machines.
:::

It is a **thesis**, not a theorem, because one side of it ("algorithm" in the intuitive sense) is not a
mathematical object, so it cannot be proved. It could in principle be refuted, by exhibiting a procedure that
everyone agrees is mechanical but that no TM can carry out. Nobody ever has. The evidence is threefold:

1. **Turing's analysis.** A human computing by hand looks at a bounded amount of paper at a time, has
   finitely many states of mind, and changes a bounded amount at each step. Turing argued that any such
   procedure can be broken into TM steps.
2. **Convergence.** Every model anyone has proposed (lambda calculus, recursive functions, Post systems,
   register machines, cellular automata, every programming language) turns out to compute exactly the
   Turing-computable functions.
3. **Robustness.** As you saw in lesson 1, natural changes to the machine (more tapes, nondeterminism, a
   two-way tape) change nothing.

With the thesis in hand, Hilbert's tenth problem becomes a precise question: is the language
$D = \{\langle p \rangle : p \text{ is a polynomial with an integer root}\}$ decidable? In 1970, building
on work of Martin Davis, Hilary Putnam and Julia Robinson, Yuri Matiyasevich proved that it is **not**. No
algorithm can exist, on any computer, ever. (It is Turing-recognisable: try all integer tuples in order of
size and accept if one is a root.)

The thesis is also what licenses the **high-level descriptions** you will use from now on. When we write
"on input $\langle G \rangle$, run breadth-first search and accept if every vertex is reached", we are
claiming that some TM does this; the thesis (and lots of experience) says that whenever the steps are
clearly mechanical, the table can be written.

## Encoding objects as strings

A Turing machine reads strings, so to ask questions about graphs, numbers, automata or other machines we
must write those objects as strings. We write $\langle O \rangle$ for an **encoding** of an object $O$, and
$\langle O_1, O_2 \rangle$ for an encoding of a pair. Any reasonable encoding will do, because a TM can
convert between reasonable encodings; what matters is that it is precise and that a machine can check
whether a string is a valid encoding. By convention a TM that receives a string that is not a valid encoding
rejects it.

:::example Is a graph connected?
**Problem.** Give a high-level description of a decider for
$A = \{\langle G \rangle : G \text{ is a connected undirected graph}\}$, with the encoding
`1,2,3,4;1-2,2-3,3-4` (the vertices, a semicolon, then the edges), and implement it.

**Plan.** First check the encoding; then mark vertices reachable from the first one until nothing changes.

**Solution.** $M$ = "On input $\langle G \rangle$:

1. Check that the input is a list of distinct vertices, a `;`, and a list of edges between listed vertices.
   If not, reject.
2. Mark the first vertex.
3. Repeat until no new vertex is marked: for each edge, if exactly one end is marked, mark the other.
4. If every vertex is marked, accept; otherwise reject."

Each repetition of stage 3 marks at least one new vertex or ends the loop, so it repeats at most $n$ times,
and $M$ always halts. Every stage is a scan over the tape that a TM can clearly carry out.

```python run
def connected(s):
    try:
        vs_part, es_part = s.split(";")
        vs = vs_part.split(",")
        es = [tuple(e.split("-")) for e in es_part.split(",")] if es_part else []
    except ValueError:
        return False                                   # stage 1: wrong shape
    if not vs_part or len(set(vs)) != len(vs) or any(len(e) != 2 or set(e) - set(vs) for e in es):
        return False                                   # stage 1: not a valid encoding
    marked = {vs[0]}                                   # stage 2
    changed = True
    while changed:                                     # stage 3
        changed = False
        for a, b in es:
            if (a in marked) != (b in marked):
                marked |= {a, b}
                changed = True
    return marked == set(vs)                           # stage 4

for s in ["1,2,3,4;1-2,2-3,3-4", "1,2,3,4;1-2,3-4", "1;", "1,2;1-5", "nonsense"]:
    print(f"{s!r:24} {connected(s)}")
```

**Check.** The path 1-2-3-4 is connected; two separate edges are not; a single vertex with no edges is
connected; an edge to an unlisted vertex and a string without `;` are not valid encodings and are rejected.
:::

The most important objects to encode are Turing machines themselves. A TM is a finite table, so it is easy to
write as a string. We will use: the start state, then one rule per transition, as text.

```python run
def encode(tm):
    rules = ";".join(f"{q},{a},{r},{b},{d}" for (q, a), (r, b, d) in sorted(tm["delta"].items()))
    return f"{tm['start']}#{rules}"

def decode(s):
    """Inverse of encode; returns None for a string that is not a valid encoding."""
    try:
        start, rules = s.split("#")
        delta = {}
        for rule in rules.split(";") if rules else []:
            q, a, r, b, d = rule.split(",")
            if len(a) != 1 or len(b) != 1 or d not in "LRS" or (q, a) in delta:
                return None
            delta[(q, a)] = (r, b, d)
        return {"start": start, "delta": delta}
    except ValueError:
        return None

parity = {"start": "even", "delta": {
    ("even", "0"): ("even", "0", "R"), ("even", "1"): ("odd", "1", "R"),
    ("odd", "0"): ("odd", "0", "R"),   ("odd", "1"): ("even", "1", "R"),
    ("even", "_"): ("accept", "_", "R")}}
s = encode(parity)
print(s)
print(decode(s) == parity, decode("even#q,0,q"))
```

(This encoding uses `,`, `;` and `#` as separators, so the machines it describes must not use those as tape
symbols; a real encoding would escape them or write everything in binary. Exercise 3 asks you to handle it.)

## The universal Turing machine

Once machines are strings, a machine can take another machine as its input.

:::theorem The universal Turing machine
There is a Turing machine $U$ such that, for every TM $M$ and string $w$: $U$ accepts $\langle M, w \rangle$
if $M$ accepts $w$; $U$ rejects it if $M$ rejects $w$; and $U$ loops if $M$ loops on $w$.
:::

:::proof
Build $U$ with three tapes (enough, by lesson 1). Tape 1 holds the input $\langle M, w \rangle$. $U$ first
checks the encoding and rejects if it is malformed, then copies $w$ to tape 2 (which will play the role of
$M$'s tape, with the head at its start) and writes $M$'s start state on tape 3. Then $U$ repeats: read the
state on tape 3 and the symbol under head 2; scan tape 1 for the rule whose left side matches; write the new
symbol on tape 2, move head 2, and overwrite tape 3 with the new state. If the new state is $M$'s accept
(reject) state, $U$ accepts (rejects). Every step of $M$ is simulated by a finite number of scans, so $U$
halts exactly when $M$ does, with the same answer. The symbols of $M$'s tape alphabet, which can be anything,
are handled because $U$ compares them as encoded strings, not as its own symbols.
:::

$U$ is a single, fixed machine with a fixed number of states, yet it can do the work of any machine at all,
including machines with far more states and symbols than it has. This is the idea of the **stored-program
computer**: the program is just data in memory, and one piece of hardware runs them all. John von Neumann's
1945 design for the EDVAC, the ancestor of almost every computer since, is built on it. Here is $U$ in Python,
using the encoding above. Notice that it takes a single string.

```python run
def encode(tm):
    rules = ";".join(f"{q},{a},{r},{b},{d}" for (q, a), (r, b, d) in sorted(tm["delta"].items()))
    return f"{tm['start']}#{rules}"

def universal(s, max_steps=100_000):
    """U on input <M, w>, written encode(M) + '|' + w. Returns 'accept', 'reject' or 'timeout'."""
    if s.count("|") != 1:
        return "reject"                               # not of the form <M, w>
    desc, w = s.split("|")
    try:
        q, rules = desc.split("#")
        table = {}
        for rule in rules.split(";") if rules else []:
            a_q, a, r, b, d = rule.split(",")
            table[(a_q, a)] = (r, b, d)
    except ValueError:
        return "reject"                               # malformed description
    tape, head = dict(enumerate(w)), 0                # "tape 2"
    for _ in range(max_steps):                        # q plays the role of "tape 3"
        if q in ("accept", "reject"):
            return q
        rule = table.get((q, tape.get(head, "_")))    # scan "tape 1" for the rule
        if rule is None:
            return "reject"
        q, tape[head], d = rule
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[d])
    return "timeout"

flip_then_check = {"start": "a", "delta": {            # flips bits, then accepts if the input ended in 1
    ("a", "0"): ("a", "1", "R"), ("a", "1"): ("a", "0", "R"), ("a", "_"): ("b", "_", "L"),
    ("b", "0"): ("accept", "0", "R"), ("b", "1"): ("reject", "1", "R")}}
for w in ["0", "01", "110", ""]:
    print(repr(w), universal(encode(flip_then_check) + "|" + w))
print(universal("garbage"), universal("a#a,0,a,0,R;a,_,a,_,R|000"))   # malformed input; a machine that never halts
```

On input `000` the last machine walks right forever, so in theory $U$ loops too; the simulator reports
`timeout` after 100,000 steps. Your Python interpreter is itself a universal machine of this kind: it takes a
program as data and runs it.

## Other models of computation

To make the convergence of models concrete, here are three very different-looking ones, each able to compute
exactly what TMs compute.

### Register machines

A **register machine** (or **counter machine**, studied by Marvin Minsky) has finitely many registers
$r_0, r_1, \ldots$, each holding a natural number of any size, and a numbered program of three kinds of
instruction:

| Instruction | Meaning |
|---|---|
| `("inc", r, j)` | add 1 to register $r$, go to instruction $j$ |
| `("dec", r, j, k)` | if $r > 0$, subtract 1 and go to $j$; otherwise go to $k$ |
| `("halt",)` | stop |

That is the whole language: no multiplication, no comparison, no arrays.

:::example Multiplication with only increment and decrement
**Problem.** Write a register machine program that sets $r_2 = r_0 \cdot r_1$, starting with $r_2 = r_3 = 0$.

**Plan.** Repeat $r_0$ times: add $r_1$ to $r_2$. Adding destroys $r_1$ (we count it down), so while we count
it down we also copy it into $r_3$, then move $r_3$ back into $r_1$.

**Solution.**

1. Instruction 0: if $r_0 > 0$, decrement it and go to 1; otherwise halt (instruction 6).
2. Instructions 1 to 3: while $r_1 > 0$, decrement it, and increment both $r_2$ and $r_3$.
3. Instructions 4 and 5: when $r_1 = 0$, move $r_3$ back into $r_1$, then return to instruction 0.

```python run
def run_rm(program, regs, max_steps=1_000_000):
    regs, pc = dict(regs), 0
    for _ in range(max_steps):
        ins = program[pc]
        if ins[0] == "halt":
            return regs
        if ins[0] == "inc":
            regs[ins[1]] = regs.get(ins[1], 0) + 1
            pc = ins[2]
        elif regs.get(ins[1], 0) > 0:       # dec, non-zero
            regs[ins[1]] -= 1
            pc = ins[2]
        else:                               # dec, zero
            pc = ins[3]
    raise RuntimeError("no halt within max_steps")

mult = [
    ("dec", 0, 1, 6),     # 0: one more round of adding r1?
    ("dec", 1, 2, 4),     # 1: count r1 down...
    ("inc", 2, 3),        # 2: ...adding to r2
    ("inc", 3, 1),        # 3: ...and saving a copy in r3
    ("dec", 3, 5, 0),     # 4: move r3 back into r1
    ("inc", 1, 4),        # 5
    ("halt",),            # 6
]
print(run_rm(mult, {0: 6, 1: 7}))
assert all(run_rm(mult, {0: a, 1: b}).get(2, 0) == a * b for a in range(12) for b in range(12))
print("multiplication correct for all a, b < 12")
```

**Check.** $6 \cdot 7 = 42$ appears in register 2, register 1 is restored to 7, and the brute-force test
passes on 144 pairs.
:::

Why can register machines do everything a TM can? A TM's tape can be split at the head into two **stacks**:
the cells to the left of the head (top = the cell next to the head) and the cells from the head rightwards
(top = the cell under the head). Number the symbols $1, \ldots, b - 1$, and read a stack as a number in base
$b$ with the top as the least significant digit. Then every stack operation is arithmetic:

$$
\text{top} = s \bmod b, \qquad \text{pop: } s \leftarrow \lfloor s / b \rfloor, \qquad \text{push } c\text{: } s \leftarrow b\,s + c.
$$

An empty stack is the number 0, and the infinite run of blanks to the right costs nothing: reading digit 0
means "nothing stored here, a blank". Multiplication and division by a constant are short loops of
increments and decrements, so a register machine can simulate a TM with a handful of registers (exercise 5
asks you to build this simulation). Minsky went further and showed that **two** registers suffice, by packing
several numbers into one as $2^a 3^b 5^c$. Conversely, a TM can store each register in unary on its own tape.
So the two models compute the same functions.

```python run
b = 4                                   # symbols: 1 = '_', 2 = '0', 3 = '1'
code = {"_": 1, "0": 2, "1": 3}
s = 0
for c in "110":                         # push 1, 1, 0: the 0 ends up on top
    s = b * s + code[c]
print("stack as a number:", s, " top symbol code:", s % b)
s //= b
print("after a pop:", s, " new top code:", s % b)
```

### The lambda calculus

Church's model has no machine at all: only functions. A **lambda term** is a variable, a function
$\lambda x.\,M$, or an application $M\,N$, and computation is substitution. Numbers are represented by
**Church numerals**: $n$ is the function that applies $f$ to $x$ exactly $n$ times. Python's `lambda` is
enough to try it:

```python run
zero = lambda f: lambda x: x
succ = lambda n: lambda f: lambda x: f(n(f)(x))
add  = lambda m: lambda n: lambda f: lambda x: m(f)(n(f)(x))
mul  = lambda m: lambda n: lambda f: m(n(f))
to_int = lambda n: n(lambda k: k + 1)(0)          # count the applications of f

one = succ(zero); two = succ(one); three = add(one)(two)
print(to_int(three), to_int(mul(three)(add(two)(two))))
```

No numbers, loops or `if` were used to define `add` and `mul`: only functions. With a little more work
(Booleans as $\lambda a.\lambda b.\,a$, pairs, and the fixed-point combinator for recursion) the lambda
calculus expresses every algorithm, and it is the ancestor of functional languages such as Lisp, Haskell
and OCaml.

### Turing completeness

A system is **Turing-complete** if it can simulate any Turing machine (given unbounded memory). Many systems
are Turing-complete by accident: Conway's Game of Life; the one-dimensional cellular automaton **Rule 110**
(proved by Matthew Cook, published in 2004); C++ templates; and *Magic: The Gathering*, shown by Alex
Churchill, Stella Biderman and Austin Herrick in 2019. The lesson is that very little is needed for full
computational power: some way to store an unbounded amount of information, and some way to branch and loop.

## What the thesis does not say

Precision matters here, because the thesis is often stretched.

* **It is about what can be computed, not how fast.** A TM simulating your laptop is hopelessly slow, but it
  gets the same answers. The stronger **extended Church-Turing thesis** says that every reasonable model can
  be simulated by a TM with only a **polynomial** slowdown. Quantum computers are the main challenge to it:
  Shor's algorithm (1994) factors integers in polynomial time on a quantum computer, and no polynomial-time
  classical algorithm is known. Quantum computers do **not** challenge the ordinary thesis: a classical TM can
  simulate a quantum computer, just exponentially slowly.
* **Real computers are finite.** A laptop with 16 GB of memory is, strictly, a gigantic finite automaton. The
  idealisation of unbounded memory is what lets us talk about algorithms that work for inputs of every size;
  we add memory as needed.
* **The physical Church-Turing thesis** claims that no physical device can compute something a TM cannot. That
  is a claim about physics, not mathematics. Proposals for **hypercomputation** (machines that complete
  infinitely many steps in finite time, or store infinitely precise real numbers) all need physically
  unrealistic resources.
* **It does not say every problem has an algorithm.** Quite the opposite: because "algorithm" now has a precise
  meaning, we can prove that some problems have none. That is the next lesson.

:::warning Common mistakes
1. **Calling the thesis a theorem.** It cannot be proved, because "algorithm" is informal. The equivalences
   between models (TMs, lambda calculus, register machines) *are* theorems.
2. **Confusing the thesis with the extended thesis.** "Anything computable is TM-computable" is different from
   "anything efficiently computable is efficiently TM-computable". Quantum computing threatens only the
   second.
3. **Forgetting to handle malformed encodings.** A decider receives arbitrary strings. A high-level description
   should begin by checking the encoding and rejecting invalid ones.
4. **Thinking a universal machine needs to be big.** $U$ is a fixed, finite machine. Very small universal TMs
   are known, with only a handful of states and symbols.
5. **Assuming a "more powerful" computer can compute more functions.** Speed, memory size and parallelism change
   how fast, never what. A GPU computes exactly the Turing-computable functions.
:::

:::quiz Quick check
- q: "Why is the Church-Turing thesis not a theorem?"
  options: ["Because nobody has found the proof yet", "Because it relates a precise notion (Turing machines) to an informal one (algorithms), so it cannot be proved mathematically", "Because it is false for quantum computers", "Because Turing machines are equivalent only to the lambda calculus"]
  answer: B
  solution: |
    1. A theorem is a mathematical statement proved from definitions.
    2. "Algorithm" in the intuitive sense has no mathematical definition, so a statement equating it with TMs cannot be proved, only supported by evidence: **B**.
    3. A suggests a proof might exist; it cannot. C confuses it with the extended thesis: quantum computers compute nothing a TM cannot. D is false: TMs are equivalent to many models.
- q: "Which of these are theorems (provable statements)? Select all that apply."
  type: multi
  options: ["Register machines compute exactly the Turing-computable functions", "Every algorithm can be carried out by a Turing machine", "There is a single Turing machine that can simulate every Turing machine", "Every reasonable model of computation can be simulated by a TM with polynomial slowdown"]
  answer: [A, C]
  solution: |
    1. A is an equivalence between two precise models, proved by simulating each by the other: a theorem.
    2. B is the Church-Turing thesis itself: not provable.
    3. C is the universal Turing machine theorem: proved by constructing $U$.
    4. D is the extended Church-Turing thesis, also informal ("reasonable model"), and possibly false because of quantum computers.
    5. So the answer is **A and C**.
- q: "A register machine runs `[('dec', 0, 1, 2), ('inc', 1, 0), ('halt',)]` starting with $r_0 = 5$, $r_1 = 3$. What are the registers when it halts?"
  options: ["$r_0 = 0$, $r_1 = 8$", "$r_0 = 5$, $r_1 = 8$", "$r_0 = 0$, $r_1 = 3$", "$r_0 = 0$, $r_1 = 15$"]
  answer: A
  solution: |
    1. Instruction 0 decrements $r_0$ and goes to 1 while $r_0 > 0$; instruction 1 increments $r_1$ and returns to 0.
    2. So each round moves one unit from $r_0$ to $r_1$, five rounds in all.
    3. When $r_0 = 0$, instruction 0 jumps to 2 and halts with $r_0 = 0$, $r_1 = 3 + 5 = 8$: **A**.
    4. B forgets that $r_0$ is used up; C forgets the increments; D multiplies instead of adding.
- q: "In the two-stack view of a TM tape with symbols coded $1, \\ldots, b-1$, the right stack (head cell on top) is the number $s$. Which expression gives the stack after the head symbol is overwritten with code $c$?"
  options: ['$s - (s \bmod b) + c$', '$b\,s + c$', '$\lfloor s / b \rfloor$', '$s + c$']
  answer: A
  solution: |
    1. The head symbol is the top of the stack, which is the lowest base-$b$ digit, $s \bmod b$.
    2. Overwriting it replaces that digit by $c$: subtract the old digit and add the new one, $s - (s \bmod b) + c$: **A**.
    3. B is a push (it adds a new digit on top); C is a pop; D adds to the old digit instead of replacing it.
:::

## Exercises

:::exercise [easy] Church exponentiation
Using Church numerals, define `power` so that `power(m)(n)` is the Church numeral for $m^n$. Use no Python
numbers, loops or `if` in your definition. (Hint for the brave: applying $n$ to a function iterates it.)

```python starter
zero = lambda f: lambda x: x
succ = lambda n: lambda f: lambda x: f(n(f)(x))
mul  = lambda m: lambda n: lambda f: m(n(f))
to_int = lambda n: n(lambda k: k + 1)(0)

power = None   # your definition here
```

```python tests
nums = [zero]
for _ in range(5):
    nums.append(succ(nums[-1]))
for m in range(1, 5):
    for n in range(0, 5):
        assert to_int(power(nums[m])(nums[n])) == m ** n, f"power({m})({n}) should be {m ** n}"
```

:::hint
$m^n$ is "multiply by $m$, $n$ times, starting from 1". Either write that with `mul`, or notice that the Church
numeral `n` applied to the function `m` gives the $n$-fold composition of `m` with itself.
:::

:::solution
```python
zero = lambda f: lambda x: x
succ = lambda n: lambda f: lambda x: f(n(f)(x))
mul  = lambda m: lambda n: lambda f: m(n(f))
to_int = lambda n: n(lambda k: k + 1)(0)

power = lambda m: lambda n: n(m)
```
The numeral `n` means "apply a function $n$ times". Here the function is `m`, which maps any $f$ to $f^m$
($f$ applied $m$ times). Applying it $n$ times turns $f$ into $f^{m \cdot m \cdots m} = f^{m^n}$, which is
exactly the numeral $m^n$. When $n = 0$, `n(m)` is the identity, which maps $f$ to $f$ itself: the numeral 1,
and $m^0 = 1$. An equally good answer is `power = lambda m: lambda n: n(mul(m))(succ(zero))`.
:::
:::

:::exercise [easy] Subtraction on a register machine
Write a register machine program `monus` that sets $r_0 = \max(r_0 - r_1, 0)$ (subtraction that stops at 0,
called **monus**). Use only `inc`, `dec` and `halt`. The interpreter `run_rm` is provided.

```python starter
def run_rm(program, regs, max_steps=1_000_000):
    regs, pc = dict(regs), 0
    for _ in range(max_steps):
        ins = program[pc]
        if ins[0] == "halt": return regs
        if ins[0] == "inc": regs[ins[1]] = regs.get(ins[1], 0) + 1; pc = ins[2]
        elif regs.get(ins[1], 0) > 0: regs[ins[1]] -= 1; pc = ins[2]
        else: pc = ins[3]
    raise RuntimeError("no halt within max_steps")

monus = [
    # your instructions here
]
```

```python tests
for a in range(10):
    for b in range(10):
        assert run_rm(monus, {0: a, 1: b})[0] == max(a - b, 0), f"monus({a}, {b})"
```

:::solution
```python
def run_rm(program, regs, max_steps=1_000_000):
    regs, pc = dict(regs), 0
    for _ in range(max_steps):
        ins = program[pc]
        if ins[0] == "halt": return regs
        if ins[0] == "inc": regs[ins[1]] = regs.get(ins[1], 0) + 1; pc = ins[2]
        elif regs.get(ins[1], 0) > 0: regs[ins[1]] -= 1; pc = ins[2]
        else: pc = ins[3]
    raise RuntimeError("no halt within max_steps")

monus = [
    ("dec", 1, 1, 2),     # 0: if r1 > 0, take one from it...
    ("dec", 0, 0, 0),     # 1: ...and one from r0 (if r0 is already 0, just carry on)
    ("halt",),            # 2
]
```
Each round removes one from $r_1$ and, if possible, one from $r_0$. When $r_1$ reaches 0 we have subtracted
$b$ from $a$, except that $r_0$ stopped at 0, which is exactly monus. Note the trick in instruction 1: both
branches go back to 0, so it is a "decrement if you can".
:::
:::

:::exercise [medium] A safe encoding
The encoding of section 2 breaks if a machine uses `,`, `;`, `#` or `|` as tape symbols. Write
`encode_safe(tm)` and `decode_safe(s)` that work for **any** single-character symbols and any state names
(which may also contain those characters), with `decode_safe(encode_safe(tm)) == tm` for every machine.
`decode_safe` must return `None` for strings that are not valid encodings. The output must be a string.

```python starter
def encode_safe(tm):
    pass

def decode_safe(s):
    pass
```

```python tests
tms = [
    {"start": "q0", "delta": {("q0", ","): ("q;1", "#", "R"), ("q;1", "|"): ("accept", ";", "L")}},
    {"start": "a#b", "delta": {}},
    {"start": "s", "delta": {("s", "_"): ("reject", "_", "S"), ("s", "\\"): ("s", "x", "R")}},
]
for tm in tms:
    s = encode_safe(tm)
    assert isinstance(s, str)
    assert decode_safe(s) == tm, f"round trip failed for {tm}"
for junk in ["", "hello", "1:a2:bc", "9:ab"]:
    assert decode_safe(junk) is None, f"{junk!r} should be rejected"
```

:::hint
**Escape** the special characters: for example, write every piece with a backslash before each `\`, `,` and
`;`, and split only on unescaped separators. Another standard trick is **length-prefixing**: write each piece
as its length, a colon, then the piece itself, so no separator is ever needed.
:::

:::solution
```python
def _pack(pieces):
    return "".join(f"{len(p)}:{p}" for p in pieces)

def _unpack(s):
    pieces, i = [], 0
    while i < len(s):
        j = s.find(":", i)
        if j == -1 or not s[i:j].isdigit():
            return None
        n = int(s[i:j])
        if j + 1 + n > len(s):
            return None
        pieces.append(s[j + 1:j + 1 + n])
        i = j + 1 + n
    return pieces

def encode_safe(tm):
    pieces = [tm["start"]]
    for (q, a), (r, b, d) in sorted(tm["delta"].items()):
        pieces += [q, a, r, b, d]
    return _pack(pieces)

def decode_safe(s):
    pieces = _unpack(s)
    if not pieces or (len(pieces) - 1) % 5 != 0:
        return None
    delta = {}
    for k in range(1, len(pieces), 5):
        q, a, r, b, d = pieces[k:k + 5]
        if len(a) != 1 or len(b) != 1 or d not in ("L", "R", "S") or (q, a) in delta:
            return None
        delta[(q, a)] = (r, b, d)
    return {"start": pieces[0], "delta": delta}
```
Length-prefixing makes the encoding self-delimiting: the reader always knows how many characters belong to the
current piece, so the content can be anything, separators included. This is how many real formats (bencode,
network protocols, netstrings) avoid escaping. A valid encoding is one start state followed by groups of five
pieces with one-character symbols, a legal direction and no repeated left side. Anything else is rejected:
the empty string (no start state), `hello` (no length prefix), `1:a2:bc` (a start state and one stray piece)
and `9:ab` (the prefix promises more characters than there are).
:::
:::

:::exercise [medium] Halving on a register machine
Write a register machine program `half` that, starting from $r_0 = n$ (and other registers 0), halts with
$r_1 = \lfloor n/2 \rfloor$ and $r_2 = n \bmod 2$.

```python starter
def run_rm(program, regs, max_steps=1_000_000):
    regs, pc = dict(regs), 0
    for _ in range(max_steps):
        ins = program[pc]
        if ins[0] == "halt": return regs
        if ins[0] == "inc": regs[ins[1]] = regs.get(ins[1], 0) + 1; pc = ins[2]
        elif regs.get(ins[1], 0) > 0: regs[ins[1]] -= 1; pc = ins[2]
        else: pc = ins[3]
    raise RuntimeError("no halt within max_steps")

half = [
]
```

```python tests
for n in range(40):
    r = run_rm(half, {0: n})
    assert r.get(1, 0) == n // 2 and r.get(2, 0) == n % 2, f"half({n}) gave r1={r.get(1, 0)}, r2={r.get(2, 0)}"
```

:::hint
Take $r_0$ down two at a time, adding one to $r_1$ for each pair. If $r_0$ runs out after the first of a pair,
the remainder is 1.
:::

:::solution
```python
def run_rm(program, regs, max_steps=1_000_000):
    regs, pc = dict(regs), 0
    for _ in range(max_steps):
        ins = program[pc]
        if ins[0] == "halt": return regs
        if ins[0] == "inc": regs[ins[1]] = regs.get(ins[1], 0) + 1; pc = ins[2]
        elif regs.get(ins[1], 0) > 0: regs[ins[1]] -= 1; pc = ins[2]
        else: pc = ins[3]
    raise RuntimeError("no halt within max_steps")

half = [
    ("dec", 0, 1, 4),     # 0: first of a pair; none left: remainder 0, halt
    ("dec", 0, 2, 3),     # 1: second of the pair; none left: remainder 1
    ("inc", 1, 0),        # 2: a full pair: one more for the quotient
    ("inc", 2, 4),        # 3: odd: remainder 1
    ("halt",),            # 4
]
```
The program is a two-state loop, like a DFA that tracks parity, but with a counter. Division by any constant
$b$ works the same way with $b$ decrements per round, which is the building block of the two-stack simulation
of a TM: popping a stack is $\lfloor s/b \rfloor$ and the popped symbol is $s \bmod b$.
:::
:::

:::exercise [hard] A Turing machine run by arithmetic
Write `arith_run(tm, w, max_steps)` that simulates a TM (in the lesson's dictionary format, moves `L`/`R`,
missing move = reject, head stays at cell 0 on `L`) using **only two integers** `left` and `right` for the
whole tape, as described in section 4: number the symbols $1, \ldots, b-1$ (the blank included), so that the
digit 0 means "beyond the end". Return `(outcome, tape)` exactly like the reference `run_tm`, where `tape`
is the tape from cell 0 without trailing blanks. You may use dictionaries for the symbol codes, but the tape
itself must live in the two integers.

```python starter
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + (1 if move == "R" else -1)); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, cells.rstrip("_")

def arith_run(tm, w, max_steps=10_000):
    pass
```

```python tests
def rules(d, q, syms, r, write, move):
    for s in syms:
        d[(q, s)] = (r, s if write is None else write, move)
d = {}
rules(d, "start", "0", "right", "O", "R"); rules(d, "start", "1", "right", "I", "R")
rules(d, "right", "01", "right", None, "R"); rules(d, "right", "_", "carry", None, "L")
rules(d, "carry", "1", "carry", "0", "L"); rules(d, "carry", "0", "clean", "1", "L")
rules(d, "carry", "O", "accept", "1", "R"); rules(d, "carry", "I", "append", "1", "R")
rules(d, "clean", "01", "clean", None, "L")
rules(d, "clean", "O", "accept", "0", "R"); rules(d, "clean", "I", "accept", "1", "R")
rules(d, "append", "0", "append", None, "R"); rules(d, "append", "_", "accept", "0", "R")
inc = {"start": "start", "delta": d}
bump = {"start": "q", "delta": {("q", "a"): ("q", "b", "L"), ("q", "b"): ("p", "_", "R"),
                                 ("p", "_"): ("accept", "c", "R"), ("p", "a"): ("p", "a", "R")}}
for n in range(64):
    w = bin(n)[2:]
    assert arith_run(inc, w) == run_tm(inc, w), f"increment of {w}"
for w in ["", "a", "aa", "aab", "ba"]:
    assert arith_run(bump, w) == run_tm(bump, w), f"bump on {w!r}: {arith_run(bump, w)} vs {run_tm(bump, w)}"
```

:::hint
Collect every symbol that appears in `w` or in the rules, plus `_`, and give them codes $1, \ldots, b - 1$.
The symbol under the head is `right % b` (0 means a blank). Write by replacing that digit. Moving right pushes
the head symbol onto `left` and pops it from `right`; moving left does the opposite, unless `left == 0`, which
means the head is at cell 0. To read the final tape, unload `left` back onto `right`, then read off the digits
of `right`.
:::

:::solution
```python
def run_tm(tm, w, max_steps=10_000):
    tape = dict(enumerate(w)); head, q, steps = 0, tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps: return "timeout", ""
        sym = tape.get(head, "_")
        if (q, sym) not in tm["delta"]: q = "reject"; break
        q, write, move = tm["delta"][(q, sym)]
        tape[head] = write; head = max(0, head + (1 if move == "R" else -1)); steps += 1
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1))
    return q, cells.rstrip("_")

def arith_run(tm, w, max_steps=10_000):
    symbols = {"_"} | set(w)
    for (q, a), (r, c, d) in tm["delta"].items():
        symbols |= {a, c}
    syms = sorted(symbols)
    code = {s: k + 1 for k, s in enumerate(syms)}     # digits 1 .. b-1; 0 = beyond the end
    name = {k + 1: s for k, s in enumerate(syms)}
    b = len(syms) + 1
    left, right = 0, 0
    for c in reversed(w):                             # first input symbol ends up on top
        right = right * b + code[c]
    q, steps = tm["start"], 0
    while q not in ("accept", "reject"):
        if steps == max_steps:
            return "timeout", ""
        digit = right % b
        sym = name[digit] if digit else "_"
        if (q, sym) not in tm["delta"]:
            q = "reject"
            break
        q, write, move = tm["delta"][(q, sym)]
        right = right - digit + code[write]           # overwrite the top digit
        if move == "R":
            left = left * b + right % b               # push the head cell onto left...
            right //= b                               # ...and pop it from right
        elif left:                                    # move L, unless at cell 0
            right = right * b + left % b
            left //= b
        steps += 1
    while left:                                       # put the whole tape back on right
        right = right * b + left % b
        left //= b
    cells = []
    while right:
        cells.append(name[right % b])
        right //= b
    return q, "".join(cells).rstrip("_")
```
The two integers are two stacks of base-$b$ digits. Coding the blank as a non-zero digit is the key detail:
then `left == 0` means exactly "no cells to the left", so the left-end rule needs no extra register, and a
right stack that has run out (digit 0) reads as an infinite supply of blanks. Every operation is a
multiplication, division or remainder by the constant $b$, each of which a register machine performs with a
loop of increments and decrements. So a register machine with a few registers can run any TM, which is one
half of the equivalence of the two models.
:::
:::

:::exercise [hard] Universal, and checked
Write `U(s)`, a universal machine that takes the single string `encode(M) + "|" + w` (the encoding of
section 2) and returns `"accept"`, `"reject"` or `"timeout"` after at most `max_steps` simulated steps.
Malformed inputs (no `|`, more than one `|`, a description that does not decode, a rule with a direction other
than `L`/`R`/`S`, or two rules for the same state and symbol) must be rejected. The tests check `U` against a
direct simulation on thousands of random small machines.

```python starter
def encode(tm):
    rules = ";".join(f"{q},{a},{r},{b},{d}" for (q, a), (r, b, d) in sorted(tm["delta"].items()))
    return f"{tm['start']}#{rules}"

def U(s, max_steps=2_000):
    pass
```

```python tests
import random
def direct(tm, w, max_steps=2_000):
    tape = dict(enumerate(w)); head, q = 0, tm["start"]
    for _ in range(max_steps):
        if q in ("accept", "reject"): return q
        m = tm["delta"].get((q, tape.get(head, "_")))
        if m is None: return "reject"
        q, tape[head], d = m
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[d])
    return "accept" if q == "accept" else "reject" if q == "reject" else "timeout"
rng = random.Random(281)
for trial in range(3000):
    states = ["q0", "q1", "q2"]
    delta = {}
    for q in states:
        for a in "01_":
            if rng.random() < 0.85:
                delta[(q, a)] = (rng.choice(states + ["accept", "reject"]), rng.choice("01_"), rng.choice("LRS"))
    tm = {"start": "q0", "delta": delta}
    w = "".join(rng.choice("01") for _ in range(rng.randint(0, 5)))
    assert U(encode(tm) + "|" + w) == direct(tm, w), f"disagree on {tm} with {w!r}"
for bad in ["no bar here", "q0#q0,0,q0,0,R|0|1", "q0#q0,0,q0|1", "q0#q0,0,q0,0,X|1",
            "q0#q0,0,accept,0,R;q0,0,reject,0,R|0"]:
    assert U(bad) == "reject", f"{bad!r} should be rejected"
```

:::hint
Parse first, simulate second. Splitting on `|` must give exactly two parts; the description must split on `#`
into exactly two parts; each rule must split on `,` into five parts with one-character symbols, a legal
direction and a new left-hand side. Then simulate with a dictionary tape for at most `max_steps` steps; the
check for a halting state must happen before the step limit is tested, so a machine that halts on exactly the
last allowed step is not reported as a timeout.
:::

:::solution
```python
def encode(tm):
    rules = ";".join(f"{q},{a},{r},{b},{d}" for (q, a), (r, b, d) in sorted(tm["delta"].items()))
    return f"{tm['start']}#{rules}"

def U(s, max_steps=2_000):
    parts = s.split("|")
    if len(parts) != 2:
        return "reject"
    desc, w = parts
    pieces = desc.split("#")
    if len(pieces) != 2:
        return "reject"
    q, rules = pieces
    table = {}
    for rule in rules.split(";") if rules else []:
        f = rule.split(",")
        if len(f) != 5:
            return "reject"
        p, a, r, b, d = f
        if len(a) != 1 or len(b) != 1 or d not in ("L", "R", "S") or (p, a) in table:
            return "reject"
        table[(p, a)] = (r, b, d)
    tape, head = dict(enumerate(w)), 0
    for _ in range(max_steps):
        if q in ("accept", "reject"):
            return q
        m = table.get((q, tape.get(head, "_")))
        if m is None:
            return "reject"
        q, tape[head], d = m
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[d])
    return q if q in ("accept", "reject") else "timeout"
```
`U` is one fixed program that runs every machine you can encode: the machine arrives as data. Thousands of
random machines, including ones that loop, write blanks and bump into the left end, agree with the direct
simulation, which is good evidence that the encoding and the interpreter are right. This is the same
argument as the theorem's proof, and the same idea as a Python interpreter running a `.py` file.
:::
:::

:::summary
- The **Church-Turing thesis**: every algorithm can be carried out by a Turing machine. It is a thesis because "algorithm" is informal; the evidence is Turing's analysis, the **convergence** of all proposed models and the **robustness** of the TM.
- Objects (graphs, automata, machines) are given to TMs as **encodings** $\langle O \rangle$; deciders reject malformed encodings. From now on, machines are described at a **high level**.
- The **universal Turing machine** $U$ simulates any $M$ on any $w$ given $\langle M, w \rangle$: the stored-program idea behind every computer and interpreter.
- **Register machines** (increment, decrement-or-jump), **two-stack machines** (a tape is two stacks; a stack is a number in base $b$) and the **lambda calculus** (Church numerals) all compute exactly the Turing-computable functions. Systems that can simulate a TM are **Turing-complete**.
- The thesis concerns *what* is computable, not how fast; the **extended** thesis (polynomial slowdown) is challenged by quantum computing, the ordinary one is not. Hilbert's tenth problem has **no** algorithm (Matiyasevich, 1970).
:::
