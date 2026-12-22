---
title: "Project: Verified sorting and a model-checked lock"
---

This module gave you two ways to be sure software is correct. **Deductive verification** proves a property for every
input once and for all, with a human choosing the invariants and lemmas and a machine checking every step. **Model
checking** explores every behaviour of a finite system automatically and hands you a counterexample when something is
wrong. In this project you use both, on the two kinds of software where bugs are most expensive: a core algorithm and a
concurrent protocol. Part A verifies insertion sort in Lean 4. Part B builds an explicit-state model checker in Python
and uses it to verify (and break) the **filter lock**, a mutual-exclusion algorithm for any number of threads that
generalises Peterson's algorithm from lesson 4. Build it yourself first; a reference design and solution are at the
end, folded away.

## What you'll build

**Part A, in Lean.** Definitions of `ins` (insert into a sorted list) and `isort` (insertion sort) on `List Nat`, a
specification, and machine-checked proofs that for every list `l`:

```text
theorem isort_sorted (l : List Nat) : Sorted (isort l)
theorem isort_perm (a : Nat) (l : List Nat) : occ a (isort l) = occ a l
```

where `Sorted` is an inductive predicate you define and `occ a l` counts the occurrences of `a` in `l`. Together the
two theorems say the output is the sorted rearrangement of the input: the full specification, not half of it.

**Part B, in Python.** A model checker that takes a protocol as a successor function and reports, for $N$ threads:
the number of reachable states; any violation of **mutual exclusion** with a shortest counterexample trace; any
**deadlock** with its trace; and any **starvation** of a thread under weak fairness, as a fair cycle. Applied to the
filter lock it should print something like this:

```text
filter lock, N = 3: 356 states, 810 transitions
  mutual exclusion: holds
  deadlock freedom: holds
  starvation freedom (weak fairness): holds for every thread
filter lock with victim written before level, N = 3: 1387 states
  mutual exclusion: VIOLATED, counterexample of 11 states
    ...
```

The filter lock for thread $i$ (Maurice Herlihy and Nir Shavit's presentation) is:

```text
for L in 1 .. N-1:
    level[i] := L
    victim[L] := i
    wait until (no other thread k has level[k] >= L) or victim[L] != i
critical section
level[i] := 0
```

A thread passes through $N - 1$ "waiting rooms". At each level at most one thread, the most recent arrival (the
**victim**), is held back while anyone else is at that level or above. At most $N - L$ threads can be at level $L$ or
higher, so only one reaches the critical section.

## Specification

Part A must:

1. Define `ins`, `isort`, the inductive predicate `Sorted : List Nat → Prop` (empty list, singleton, and "$x \le y$ and
   `y :: ys` sorted give `x :: y :: ys` sorted"), and `occ`.
2. Check the definitions with `#eval` on a few lists before proving anything.
3. Prove `isort_sorted` and `isort_perm` with no `sorry`, and show with `#print axioms` which axioms they use.

Part B must:

1. Model one atomic step per line of the pseudocode: writing `level[i]`, writing `victim[L]`, and one **test** of the
   wait condition (enabled only when it is true). Treat the wait test as atomic, and say so in your write-up, since
   real hardware reads the array one element at a time.
2. Explore the reachable state space by BFS for $N = 2, 3$ (and 4 if your machine allows), reporting state and
   transition counts.
3. Check mutual exclusion and deadlock freedom, printing a **shortest** counterexample trace on failure.
4. Check starvation freedom of each thread under **weak fairness** by searching for fair cycles in which the thread is
   trying throughout.
5. Demonstrate that the checker catches bugs: at least two deliberately broken variants (for example, writing
   `victim[L]` before `level[i]`, or dropping the `victim` test), each with the property it violates and the
   counterexample.

## Leads

**First step.** Do Part B's skeleton first, because it gives quick feedback: reuse lesson 4's BFS checker on Peterson's
algorithm and confirm you get 20 states. Then generalise the state to $N$ threads. For Part A, start Lean with the
definitions and `#eval`, and write each theorem with `sorry` so the file compiles, then replace the `sorry`s one by one,
bottom up.

### Lead 1: a state representation for the filter lock

A state must contain everything that determines the future: each thread's program counter (including which level it
is on), the `level` array and the `victim` array. Use tuples so states are hashable.

:::hint
Program counters like `"idle"`, `("victim", L)`, `("wait", L)` and `"cs"` work well; the step that writes
`level[i] := L` can be folded into the transition that leaves `idle` or the wait at the previous level. Keep the
`victim` array indexed $1..N-1$ (put a dummy at index 0). Write one function `step(state, i)` that returns the next
state for thread $i$, or `None` when thread $i$ is blocked, exactly as `peterson(s, p)` did in lesson 4.
:::

### Lead 2: safety and shortest counterexamples

Mutual exclusion is an invariant over single states; deadlock is a state with no enabled thread.

:::hint
BFS with a `parent` dictionary gives both the reachable set and shortest traces. Check every reachable state for "two
or more threads in `cs`" and for "every `step(s, i)` is `None`". Print a trace as one line per state showing the
program counters and both arrays, so that you can replay the interleaving by hand and see **why** it fails.
:::

### Lead 3: starvation under weak fairness

Starvation freedom for thread $i$ is $\mathbf{G}(\mathit{trying}_i \to \mathbf{F}\,\mathit{cs}_i)$. A violation is a
reachable cycle in which thread $i$ keeps trying and the scheduler is weakly fair.

:::hint
Restrict the state graph to states where thread $i$ is trying (not idle and not in `cs`), split it into strongly
connected components (networkx has `strongly_connected_components`, or write Tarjan's algorithm), and keep components
with at least one internal edge. A component is weakly fair if, for **every** thread $p$, either some edge inside it is a
step of $p$, or $p$ is blocked in some state of it. Any such component is a starvation counterexample. Test your
starvation checker on lesson 4's test-and-set lock first: it must find the starvation cycle there.
:::

### Lead 4: Lean, sortedness of insertion

The key lemma is that inserting into a sorted list keeps it sorted: `Sorted l → Sorted (ins x l)`. Prove it by
induction on the **derivation** of `Sorted l`, not on the list.

:::hint
Two tiny lemmas make the proof readable: `ins x (y :: ys) = x :: y :: ys` when `x ≤ y`, and `= y :: ins x ys` when
`¬ x ≤ y`, each proved by `simp [ins, h]`. In the `cons y z zs` case with `¬ x ≤ y`, split again on `x ≤ z` and rewrite
the induction hypothesis with the same lemma (`rw [...] at ih ⊢`). Inequalities like `y ≤ x` from `¬ x ≤ y` are
`by omega`.
:::

### Lead 5: Lean, the permutation half

Counting occurrences turns "is a permutation" into arithmetic: `occ a (ins x l) = occ a (x :: l)` for all `a`.

:::hint
Induct on `l`. In the step, split on `x ≤ y`; in the interesting branch, unfold `occ` with `simp only [occ] at ih ⊢`,
rewrite with `ih`, and finish with `omega` (it treats the `if a = y then 1 else 0` terms as unknown numbers, and the
goal is just a rearranged sum). Then `isort_perm` follows by induction on `l` using this lemma.
:::

## How to test

| Test | Expected |
|---|---|
| Peterson ($N = 2$) through your generic checker | 20 states, all properties hold |
| Test-and-set lock | mutual exclusion holds, starvation found |
| Filter lock, $N = 2$ | behaves like Peterson; all properties hold |
| Filter lock, $N = 3$ | all properties hold (356 states with the reference's modelling choices) |
| Victim written before level | mutual exclusion violated, with a trace you can explain |
| Victim test dropped (wait only on levels) | deadlock found |
| A counterexample trace | replaying `step` along it reproduces every state |
| Lean: `#eval isort [5, 3, 8, 1, 3]` | `[1, 3, 3, 5, 8]` |
| Lean: the file | compiles with no errors and no `sorry` warnings |
| Lean: `#print axioms isort_perm` | lists no axioms, or only standard ones; never `sorryAx` |

Two cross-checks are worth the effort. First, write a **random simulator** that runs random interleavings for a
million steps and asserts mutual exclusion; it should never fail on the correct lock and should usually (but not
always quickly) fail on the broken one. Seeing how much faster the model checker finds the bug is the point of the
exercise. Second, for Part A, write the same functions in Python and test the two theorems on all lists of length up to
6 over $\{0, 1, 2\}$: testing cannot replace the proof, but it catches a wrong **specification** before you spend an
hour proving it.

## Stretch goals

* **TLA+.** Write the filter lock in TLA+ in the style of lesson 4's Peterson spec, with `MutualExclusion` as an
  invariant and starvation freedom as a `~>` property under `WF`, and check it with TLC for $N = 3$. Compare TLC's
  distinct-state count with yours and explain any difference by the modelling choices (atomicity of the wait test,
  initial values of `victim`).
* **Non-atomic waiting.** Model the wait loop reading `level[k]` one thread at a time. Does the filter lock remain
  correct? How much does the state space grow?
* **Lamport's bakery algorithm.** Its tickets grow without bound. Bound them (say, at 4) and look for the spurious or
  real errors the bound introduces, or use symmetry and a ticket-difference abstraction.
* **Symmetry reduction.** The threads are interchangeable. Canonicalise each state by sorting threads (with a
  consistent renaming of the `victim` entries) and measure the reduction for $N = 4$.
* **Bounded model checking.** Encode two steps of the filter lock as CNF and use lesson 2's CDCL solver to find the
  swapped-write bug by unrolling, as in lesson 4's exercise 6.
* **Merge sort in Lean.** Verify merge sort with the same specification. You will need well-founded recursion
  (`termination_by` with the list length) because the recursive calls are on halves, not tails.
* **Stability.** Specify and prove that insertion sort is **stable** when sorting pairs by key.

:::challenge Build your own
Formal methods at graduate level is an active research area. Each idea below is a real project; each lead names where to
start.

1. **A verified SAT solver checker.** Write a DRUP proof checker (lesson 2) in Lean and prove it sound: if it accepts,
   the formula is unsatisfiable. *Lead:* model CNF as `List (List Int)`, define evaluation under an assignment, prove
   that unit propagation preserves models, and that RUP clauses are implied. Read about the verified checkers used for
   the Boolean Pythagorean triples proof (cake_lpr, built with CakeML). First milestone: prove that a clause containing
   a literal true under the assignment evaluates to true.
2. **A verified compiler for expressions.** Compile arithmetic expressions to a stack machine and prove, in Lean, that
   running the compiled code leaves the expression's value on the stack. *Lead:* this is the opening example of Xavier
   Leroy's CompCert lineage and of many Lean tutorials; generalise the theorem to "running `compile e ++ rest` on stack
   `s` equals running `rest` on `eval e :: s`", the strengthening that makes induction work. First milestone: the
   theorem for `+` and constants only.
3. **IC3 / property-directed reachability.** Implement Aaron Bradley's IC3 on top of your CDCL solver from lesson 2 and
   prove the filter lock safe **symbolically**, producing an inductive invariant. *Lead:* read Bradley's paper
   "SAT-Based Model Checking without Unrolling" (2011) and Niklas Eén, Alan Mishchenko and Robert Brayton's "Efficient
   Implementation of Property Directed Reachability"; benchmark on the Hardware Model Checking Competition's AIGER
   circuits. First milestone: a version for systems given as a small CNF transition relation, checked on the 3-bit
   counter from lesson 4.
4. **Invariant inference.** Implement Houdini-style inference: start from a large set of candidate invariants (all
   comparisons between program variables and small constants) and repeatedly drop those whose preservation VC fails,
   using lesson 5's VC generator. *Lead:* read Flanagan and Leino, "Houdini, an Annotation Assistant for ESC/Java"
   (2001); for data-driven approaches read about ICE learning (Garg, Löding, Madhusudan and Neider). First milestone:
   infer the division loop's invariant from candidates.
5. **Machine learning for theorem proving.** Use a language model to propose Lean tactics and let the kernel check them,
   searching over proof states. *Lead:* study LeanDojo (an open toolkit and dataset extracted from Mathlib) and the
   miniF2F benchmark of competition problems formalised in Lean; Lean's `exact?` and `aesop` are the symbolic baselines.
   First milestone: a best-first search that tries a fixed list of tactics (`simp`, `omega`, `intro`, `constructor`,
   `cases`) on goals extracted from your Part A file and reports which it closes.
:::

## Reference solution

Only open this after you have your own. Part A is written for Lean 4 core without Mathlib; lemma names in the standard
library and the exact behaviour of `simp` change between Lean versions, so if a step fails, read the goal Lean shows
you and adapt, which is the normal way of working anyway. Part B runs as it is.

:::solution Show a reference design for Part A (Lean)
```lean
def ins (x : Nat) : List Nat → List Nat
  | [] => [x]
  | y :: ys => if x ≤ y then x :: y :: ys else y :: ins x ys

def isort : List Nat → List Nat
  | [] => []
  | x :: xs => ins x (isort xs)

inductive Sorted : List Nat → Prop
  | nil : Sorted []
  | single (x : Nat) : Sorted [x]
  | cons (x y : Nat) (ys : List Nat) : x ≤ y → Sorted (y :: ys) → Sorted (x :: y :: ys)

def occ (a : Nat) : List Nat → Nat
  | [] => 0
  | y :: ys => (if a = y then 1 else 0) + occ a ys

#eval isort [5, 3, 8, 1, 3]

theorem ins_le {x y : Nat} {ys : List Nat} (h : x ≤ y) : ins x (y :: ys) = x :: y :: ys := by
  simp [ins, h]

theorem ins_gt {x y : Nat} {ys : List Nat} (h : ¬ x ≤ y) : ins x (y :: ys) = y :: ins x ys := by
  simp [ins, h]

theorem ins_sorted (x : Nat) {l : List Nat} (hl : Sorted l) : Sorted (ins x l) := by
  induction hl with
  | nil => exact Sorted.single x
  | single y =>
    by_cases h : x ≤ y
    · rw [ins_le h]; exact Sorted.cons x y [] h (Sorted.single y)
    · rw [ins_gt h]; exact Sorted.cons y x [] (by omega) (Sorted.single x)
  | cons y z zs hyz hs ih =>
    by_cases h : x ≤ y
    · rw [ins_le h]; exact Sorted.cons x y _ h (Sorted.cons y z zs hyz hs)
    · rw [ins_gt h]
      by_cases h2 : x ≤ z
      · rw [ins_le h2] at ih ⊢
        exact Sorted.cons y x _ (by omega) ih
      · rw [ins_gt h2] at ih ⊢
        exact Sorted.cons y z _ hyz ih

theorem isort_sorted (l : List Nat) : Sorted (isort l) := by
  induction l with
  | nil => exact Sorted.nil
  | cons x xs ih => exact ins_sorted x ih

theorem occ_ins (a x : Nat) (l : List Nat) : occ a (ins x l) = occ a (x :: l) := by
  induction l with
  | nil => rfl
  | cons y ys ih =>
    by_cases h : x ≤ y
    · rw [ins_le h]
    · rw [ins_gt h]
      simp only [occ] at ih ⊢
      rw [ih]
      omega

theorem isort_perm (a : Nat) (l : List Nat) : occ a (isort l) = occ a l := by
  induction l with
  | nil => rfl
  | cons x xs ih =>
    simp only [isort]
    rw [occ_ins]
    simp only [occ]
    rw [ih]

#print axioms isort_perm
```

How it fits together:

* `ins_le` and `ins_gt` turn the `if` inside `ins` into two rewrite rules, so each case of a proof can say exactly which
  branch it is in. This "one lemma per branch" style keeps proofs stable when `simp` changes.
* `ins_sorted` inducts on the **proof** `hl : Sorted l`. Its three cases match the three rules of `Sorted`. In the hard
  case, the new head is either `x` (when `x ≤ z`) or `z`, and in both the induction hypothesis says the tail is sorted.
* `occ_ins` is the permutation fact for one insertion; `omega` closes the rearranged sum because it treats each
  `if ... then 1 else 0` as an unknown number.
* `isort_sorted` and `isort_perm` are then short inductions over the input list, mirroring the recursion of `isort`.
:::

:::solution Show a reference solution for Part B (Python)
```python
from collections import deque
import networkx as nx

def filter_lock(N, buggy=None):
    """Successor function for thread i, or None if thread i is blocked.
    State: (pcs, level, victim); victim is indexed 1..N-1 (index 0 unused)."""
    def step(state, i):
        pcs, level, victim = state
        pc = pcs[i]
        def go(newpc, lev=None, vic=None):
            p = pcs[:i] + (newpc,) + pcs[i + 1:]
            l = level if lev is None else level[:i] + (lev,) + level[i + 1:]
            v = victim if vic is None else victim[:vic[0]] + (vic[1],) + victim[vic[0] + 1:]
            return (p, l, v)
        if buggy == "victim first":                   # writes victim[L] before level[i]
            if pc == "idle": return go(("level", 1), vic=(1, i))
            if pc[0] == "level": return go(("wait", pc[1]), lev=pc[1])
        else:
            if pc == "idle": return go(("victim", 1), lev=1)
            if pc[0] == "victim": return go(("wait", pc[1]), vic=(pc[1], i))
        if pc[0] == "wait":
            L = pc[1]
            others = any(level[k] >= L for k in range(N) if k != i)
            if others and (victim[L] == i or buggy == "no victim"):
                return None                           # blocked
            if L + 1 < N:
                if buggy == "victim first":
                    return go(("level", L + 1), vic=(L + 1, i))
                return go(("victim", L + 1), lev=L + 1)
            return go("cs")
        if pc == "cs":
            return go("idle", lev=0)
    init = (("idle",) * N, (0,) * N, (None,) * N)
    return init, step

def model_check(N, init, step):
    G, parent, queue = nx.DiGraph(), {init: None}, deque([init])
    G.add_node(init)
    while queue:
        s = queue.popleft()
        for i in range(N):
            t = step(s, i)
            if t is not None:
                G.add_edge(s, t, proc=i)
                if t not in parent:
                    parent[t] = s
                    queue.append(t)
    def trace(s):
        out = []
        while s is not None:
            out.append(s); s = parent[s]
        return out[::-1]
    result = {"states": G.number_of_nodes(), "edges": G.number_of_edges(), "mutex": None, "deadlock": None,
              "starvation": {}}
    for s in parent:                                  # BFS order, so the first hit has a shortest trace
        if result["mutex"] is None and sum(pc == "cs" for pc in s[0]) > 1:
            result["mutex"] = trace(s)
        if result["deadlock"] is None and G.out_degree(s) == 0:
            result["deadlock"] = trace(s)
    for i in range(N):
        W = G.subgraph([s for s in G if s[0][i] not in ("idle", "cs")])
        for comp in nx.strongly_connected_components(W):
            C = W.subgraph(comp)
            if C.number_of_edges() == 0:
                continue
            if all(any(d["proc"] == p for _, _, d in C.edges(data=True)) or
                   any(step(s, p) is None for s in comp) for p in range(N)):
                result["starvation"][i] = sorted(comp, key=str)
                break
    return result

def report(name, N, buggy=None):
    init, step = filter_lock(N, buggy)
    r = model_check(N, init, step)
    print(f"{name}, N = {N}: {r['states']} states, {r['edges']} transitions")
    for prop in ("mutex", "deadlock"):
        label = {"mutex": "mutual exclusion", "deadlock": "deadlock freedom"}[prop]
        if r[prop] is None:
            print(f"  {label}: holds")
        else:
            print(f"  {label}: VIOLATED, counterexample of {len(r[prop])} states")
            for pcs, level, victim in r[prop]:
                print(f"     pcs={pcs} level={level} victim={victim[1:]}")
    if r["starvation"]:
        for i, comp in r["starvation"].items():
            print(f"  thread {i} can starve: fair cycle through {len(comp)} states")
    elif r["deadlock"] is None:
        print("  starvation freedom (weak fairness): holds for every thread")

report("filter lock", 2)
report("filter lock", 3)
report("filter lock with victim written before level", 3, buggy="victim first")
report("filter lock without the victim test", 3, buggy="no victim")
```

How it fits together:

* `filter_lock` returns the initial state and a step function, so the checker knows nothing about the protocol: the same
  `model_check` verifies Peterson's algorithm or the test-and-set lock from lesson 4 once they are written in this form.
* The checker builds the whole reachable graph once, by BFS, then answers each question on it: invariants by scanning
  states in BFS order (shortest traces), deadlock by out-degree, starvation by fair strongly connected components.
* With `"victim first"`, the 11-state trace shows the race. Thread 1 writes itself as the victim at level 2 but has not
  yet raised its own level. Thread 0 then replaces it as victim, sees nobody at level 2 (thread 1's level still says 1)
  and enters `cs`. Thread 1 finally raises its level and passes too, because it is no longer the victim. Announcing
  yourself before you are visible is exactly the check-then-set bug of lesson 4 in a new costume.
* Without the victim test, two threads at the same level each wait for the other to leave: a deadlock, the same failure
  as set-then-check in lesson 4.
:::
