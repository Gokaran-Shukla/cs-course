---
title: "Proof assistants with Lean"
minutes: 130
objectives:
  - "Explain the Curry-Howard correspondence: propositions as types, proofs as programs"
  - "Implement a small proof checker and proof search for intuitionistic propositional logic"
  - "Write term-mode and tactic-mode proofs in Lean 4, including proofs by induction"
  - "Define functions and inductive predicates in Lean and prove properties of them"
  - "Explain the trusted kernel, the role of automation, and what machine-checked proofs have achieved"
---

In 1976 Kenneth Appel and Wolfgang Haken proved the **four colour theorem**: every map can be coloured with four colours
so that neighbouring countries differ. Their proof checked about 1,500 configurations by computer, and many
mathematicians refused to accept it: who checks the program? In 2005 Georges Gonthier and Benjamin Werner answered by
proving the theorem again **inside a proof assistant**, Coq, where every step, including every computation, is checked
by a small trusted kernel. Since then proof assistants have verified an optimising C compiler (CompCert), an operating
system kernel (seL4), the Kepler conjecture on sphere packing (the Flyspeck project), and, in Lean, a cutting-edge
result in condensed mathematics that its own author asked to have checked (the Liquid Tensor Experiment). SAT, SMT and
model checkers are **automatic** but limited to decidable fragments. Proof assistants handle **all** of mathematics
and arbitrary programs, at the price of a human guiding the proof. This lesson explains the idea that makes them work,
builds a tiny one in Python, and then teaches you to write real proofs in **Lean 4**.

## Propositions as types

Look at these two lists side by side.

| Logic | Programming |
|---|---|
| proposition $A \to B$ | function type `A -> B` |
| proposition $A \land B$ | pair type `(A, B)` |
| proposition $A \lor B$ | tagged union `Left A \| Right B` |
| $\bot$ (false) | the empty type, with no values |
| a proof of $A$ | a program (term) of type `A` |
| proof checking | type checking |
| simplifying a proof | running the program |

This is the **Curry-Howard correspondence**, observed by Haskell Curry in the 1930s and William Howard in 1969. A proof
of $A \to B$ is a **function** that turns any proof of $A$ into a proof of $B$. A proof of $A \land B$ is a **pair** of
proofs. A proof of $A \lor B$ is a proof of one side **with a tag** saying which. And a proof of $\lnot A$, defined as
$A \to \bot$, is a function that would turn any proof of $A$ into an element of the empty type, which cannot exist.

For example, $\lambda f.\ \lambda g.\ \lambda x.\ g\,(f\,x)$ has type $(A \to B) \to (B \to C) \to A \to C$. Read as a
program it is function composition; read as a proof it says "if $A$ implies $B$ and $B$ implies $C$, then $A$ implies
$C$". The type checker of the simply typed lambda calculus (the language of pl-290 lesson 5) **is** a proof checker for
this logic.

The logic you get is **intuitionistic** (constructive): to prove $A \lor B$ you must say **which** one holds. The law of
excluded middle $A \lor \lnot A$ has no proof term, because no program can decide an arbitrary proposition. Classical
reasoning is available as an extra **axiom**, and proof assistants record which theorems use it.

Here is a checker for proof terms. A term is valid exactly when `infer` returns its type without raising an error.

```python run
def show(T):
    if isinstance(T, str): return T
    return f"({show(T[1])} {dict(imp='→', conj='∧', disj='∨')[T[0]]} {show(T[2])})"

def infer(ctx, t):
    """Type of proof term t in context ctx (a dict from hypothesis names to propositions)."""
    op = t[0]
    if op == "var":
        if t[1] not in ctx: raise TypeError(f"unknown hypothesis {t[1]}")
        return ctx[t[1]]
    if op == "lam":                                    # implication introduction
        _, x, A, body = t
        return ("imp", A, infer({**ctx, x: A}, body))
    if op == "app":                                    # implication elimination (modus ponens)
        F, A = infer(ctx, t[1]), infer(ctx, t[2])
        if isinstance(F, str) or F[0] != "imp" or F[1] != A:
            raise TypeError(f"cannot apply a proof of {show(F)} to a proof of {show(A)}")
        return F[2]
    if op == "pair": return ("conj", infer(ctx, t[1]), infer(ctx, t[2]))
    if op in ("fst", "snd"):
        P = infer(ctx, t[1])
        if isinstance(P, str) or P[0] != "conj": raise TypeError(f"{op} needs a conjunction, got {show(P)}")
        return P[1] if op == "fst" else P[2]
    if op == "inl": return ("disj", infer(ctx, t[1]), t[2])          # ("inl", proof of A, B)
    if op == "inr": return ("disj", t[1], infer(ctx, t[2]))          # ("inr", A, proof of B)
    if op == "case":                                   # disjunction elimination: proof by cases
        _, s, x, left, y, right = t
        S = infer(ctx, s)
        if isinstance(S, str) or S[0] != "disj": raise TypeError(f"case needs a disjunction, got {show(S)}")
        L, R = infer({**ctx, x: S[1]}, left), infer({**ctx, y: S[2]}, right)
        if L != R: raise TypeError(f"the cases prove different things: {show(L)} and {show(R)}")
        return L
    if op == "absurd":                                 # from False, anything
        if infer(ctx, t[1]) != "False": raise TypeError("absurd needs a proof of False")
        return t[2]
    raise TypeError(f"unknown construct {op}")

A, B, C = "A", "B", "C"
v = lambda x: ("var", x)
neg = lambda P: ("imp", P, "False")
imp = lambda P, Q: ("imp", P, Q)
claims = {   # name: (the proposition claimed, the proof term offered)
    "K": (imp(A, imp(B, A)), ("lam", "a", A, ("lam", "b", B, v("a")))),
    "composition": (imp(imp(A, B), imp(imp(B, C), imp(A, C))),
                    ("lam", "f", imp(A, B), ("lam", "g", imp(B, C),
                     ("lam", "x", A, ("app", v("g"), ("app", v("f"), v("x"))))))),
    "or is commutative": (imp(("disj", A, B), ("disj", B, A)),
                          ("lam", "p", ("disj", A, B),
                           ("case", v("p"), "x", ("inr", B, v("x")), "y", ("inl", v("y"), A)))),
    "not not excluded middle": (neg(neg(("disj", A, neg(A)))),
        ("lam", "h", neg(("disj", A, neg(A))),
         ("app", v("h"), ("inr", A, ("lam", "a", A, ("app", v("h"), ("inl", v("a"), neg(A)))))))),
    "bogus A -> B": (imp(A, B), ("lam", "a", A, v("a"))),
    "self-application": (imp(A, B), ("lam", "a", A, ("app", v("a"), v("a")))),
}
for name, (claim, term) in claims.items():
    try:
        proved = infer({}, term)
        verdict = "OK" if proved == claim else f"REJECTED: it proves {show(proved)} instead"
    except TypeError as e:
        verdict = f"REJECTED: {e}"
    print(f"{name:24} claims {show(claim):32} {verdict}")
```

The last two entries are rejected. The first is a perfectly good proof of $A \to A$ offered as a proof of $A \to B$:
the checker computes what the term actually proves and compares. The second is not a proof of anything, since it applies
a proof of the atom $A$ as if it were an implication. The fourth shows something subtle: $\lnot\lnot(A \lor \lnot A)$ **is**
intuitionistically provable, even though $A \lor \lnot A$ is not. The proof is a clever program: given a refutation $h$
of excluded middle, it first tries $\lnot A$, and if $h$ ever "uses" that with a proof $a$ of $A$, it switches to
$\mathsf{inl}\ a$.

## Checking versus finding proofs

A proof assistant separates two jobs. **Finding** a proof can use any heuristic, search or external tool (even an SMT
solver or a language model); none of that needs to be trusted. **Checking** a proof is done by a small **kernel**, a few
thousand lines of code that everything else must pass through. This is the **de Bruijn criterion**: you only need to
trust the kernel, and it is small enough to audit. The same principle appeared in lesson 2, where a SAT solver's
unsatisfiability proof was checked by a tiny RUP checker.

Intuitionistic propositional logic is decidable (PSPACE-complete), so for small goals a program can search for proof
terms. The search below works backwards: to prove $A \to B$, assume $A$ and prove $B$; to prove an atom, find a
hypothesis $H_1 \to \cdots \to H_k \to \mathit{goal}$ and prove each $H_i$. A **loop check** on (hypotheses, goal)
guarantees termination, since only subformulas of the original goal can appear.

```python run
def show(T):
    return T if isinstance(T, str) else f"({show(T[1])} → {show(T[2])})"

def infer(ctx, t):                                     # the checker, implication fragment only
    if t[0] == "var": return ctx[t[1]]
    if t[0] == "lam": return ("imp", t[2], infer({**ctx, t[1]: t[2]}, t[3]))
    F, A = infer(ctx, t[1]), infer(ctx, t[2])
    if isinstance(F, str) or F[1] != A: raise TypeError("ill-typed application")
    return F[2]

def search(ctx, goal, seen=frozenset()):
    """Return a proof term for goal from hypotheses ctx (list of (name, prop)), or None."""
    if not isinstance(goal, str):                      # goal A -> B: introduce a hypothesis
        x = f"h{len(ctx)}"
        body = search(ctx + [(x, goal[1])], goal[2], seen)
        return None if body is None else ("lam", x, goal[1], body)
    key = (frozenset(T for _, T in ctx), goal)
    if key in seen: return None                        # loop check
    seen = seen | {key}
    for name, T in reversed(ctx):                      # try hypotheses H1 -> ... -> Hk -> goal
        premises, R = [], T
        while True:
            if R == goal:
                args = [search(ctx, P, seen) for P in premises]
                if all(a is not None for a in args):
                    term = ("var", name)
                    for a in args: term = ("app", term, a)
                    return term
            if isinstance(R, str): break
            premises.append(R[1]); R = R[2]
    return None

def imp(*ts):
    r = ts[-1]
    for a in reversed(ts[:-1]): r = ("imp", a, r)
    return r

A, B, C = "A", "B", "C"
goals = {"S combinator": imp(imp(A, B, C), imp(A, B), A, C),
         "composition": imp(imp(A, B), imp(B, C), A, C),
         "Peirce's law": imp(imp(imp(A, B), A), A),
         "A -> B": imp(A, B)}
for name, g in goals.items():
    p = search([], g)
    if p is None:
        print(f"{name:13} {show(g)}: no intuitionistic proof")
    else:
        assert infer({}, p) == g                       # never trust the search: check it
        print(f"{name:13} {show(g)}: {p}")
```

Peirce's law $((A \to B) \to A) \to A$ is a classical tautology (lesson 1 checked it with a truth table) but has no
intuitionistic proof: it is equivalent to excluded middle. The search fails on it, and on $A \to B$, which is not even
classically valid.

:::example Contraposition, by hand and by machine
**Problem.** Prove $(A \to B) \to (\lnot B \to \lnot A)$ intuitionistically, as a proof term, and check it. Then show
that the converse, $(\lnot B \to \lnot A) \to (A \to B)$, has no intuitionistic proof.

**Plan.** Unfold $\lnot X$ as $X \to \bot$, so the goal is $(A \to B) \to (B \to \bot) \to A \to \bot$. Build the term
by following the shape of the goal, then hand both directions to the checker and the proof search.

**Solution.**

1. Three arrows, so three $\lambda$s: assume $f : A \to B$, $k : B \to \bot$ and $a : A$; we must produce $\bot$.
2. The only way to get $\bot$ is from $k$, which needs a $B$; and $f\,a$ is a $B$. So the body is $k\,(f\,a)$.
3. The term $\lambda f.\ \lambda k.\ \lambda a.\ k\,(f\,a)$ is composition again: $\lnot A$ is $k \circ f$.
4. For the converse, the search must produce a $B$ from $\lnot B \to \lnot A$ and $A$, and nothing can conclude the atom
   $B$. It fails.

```python run
def show(T):
    return T if isinstance(T, str) else f"({show(T[1])} → {show(T[2])})"

def infer(ctx, t):
    if t[0] == "var": return ctx[t[1]]
    if t[0] == "lam": return ("imp", t[2], infer({**ctx, t[1]: t[2]}, t[3]))
    F, A = infer(ctx, t[1]), infer(ctx, t[2])
    if isinstance(F, str) or F[1] != A: raise TypeError("ill-typed application")
    return F[2]

def search(ctx, goal, seen=frozenset()):
    if not isinstance(goal, str):
        x = f"h{len(ctx)}"
        body = search(ctx + [(x, goal[1])], goal[2], seen)
        return None if body is None else ("lam", x, goal[1], body)
    key = (frozenset(T for _, T in ctx), goal)
    if key in seen: return None
    seen = seen | {key}
    for name, T in reversed(ctx):
        premises, R = [], T
        while True:
            if R == goal:
                args = [search(ctx, P, seen) for P in premises]
                if all(a is not None for a in args):
                    term = ("var", name)
                    for a in args: term = ("app", term, a)
                    return term
            if isinstance(R, str): break
            premises.append(R[1]); R = R[2]
    return None

imp = lambda P, Q: ("imp", P, Q)
neg = lambda P: imp(P, "False")
A, B = "A", "B"
contra = imp(imp(A, B), imp(neg(B), neg(A)))
by_hand = ("lam", "f", imp(A, B), ("lam", "k", neg(B), ("lam", "a", A,
           ("app", ("var", "k"), ("app", ("var", "f"), ("var", "a"))))))
print("hand-written term proves the goal:", infer({}, by_hand) == contra)
print("search finds:", search([], contra))
converse = imp(imp(neg(B), neg(A)), imp(A, B))
print("converse", show(converse), "->", search([], converse))
```

**Check.** The checker accepts the hand-written term, and the search independently finds the same term (up to the names
of the hypotheses). The converse is a classical tautology (check its truth table with lesson 1's code), but it needs
excluded middle: to get $B$ you would have to argue "if not $B$, then not $A$, contradicting $A$, so $B$", and that final
step from $\lnot\lnot B$ to $B$ is not constructive. In Lean the forward direction is one line,
`theorem contra (p q : Prop) : (p → q) → ¬q → ¬p := fun f nq hp => nq (f hp)`, while the converse needs
`Classical.byContradiction`.
:::

## Lean 4: terms and tactics

**Lean** is a proof assistant and a functional programming language in one, based on a rich type theory (the calculus
of inductive constructions, with universes). Its kernel checks proof terms exactly as our Python checker did, for a far
more expressive logic: types can depend on values (**dependent types**), so a type can say "a list of length $n$" or
"a proof that $n$ is even". Quantifiers become dependent function types: a proof of $\forall n : \mathbb{N},\ P\,n$ is a
function taking any $n$ to a proof of $P\,n$.

Here are the propositional examples in Lean, written as **terms**. `fun h => ...` is $\lambda h.\ \dots$, `⟨a, b⟩`
builds a pair (a proof of a conjunction), and `h.1`, `h.2` project.

```lean
theorem and_swap (p q : Prop) : p ∧ q → q ∧ p :=
  fun h => ⟨h.2, h.1⟩

theorem compose (p q r : Prop) : (p → q) → (q → r) → p → r :=
  fun f g x => g (f x)

theorem or_swap (p q : Prop) : p ∨ q → q ∨ p :=
  fun h => h.elim (fun hp => Or.inr hp) (fun hq => Or.inl hq)

theorem not_not_em (p : Prop) : ¬¬(p ∨ ¬p) :=
  fun h => h (Or.inr (fun hp => h (Or.inl hp)))

#check compose
#print axioms not_not_em
```

```text
compose (p q r : Prop) : (p → q) → (q → r) → p → r
'not_not_em' does not depend on any axioms
```

`#print axioms` is how you audit a proof: a theorem that used `Classical.em` (excluded middle) would list the classical
axioms it depends on.

Writing large proofs as terms is like writing large programs in one expression. Lean's **tactic mode**, entered with
`by`, lets you build the term interactively: you see the current **goal** (hypotheses above a turnstile `⊢`, the target
below) and issue commands that transform it, while Lean assembles the proof term behind the scenes. The same theorem in
tactic style, with the goal shown after each step as a comment:

```lean
theorem and_swap' (p q : Prop) : p ∧ q → q ∧ p := by
  intro h          -- p q : Prop, h : p ∧ q ⊢ q ∧ p
  constructor      -- two goals: ⊢ q   and   ⊢ p
  · exact h.2
  · exact h.1
```

The core tactics map onto the logical rules:

| Tactic | Logical step | Example |
|---|---|---|
| `intro h` | assume the premise of $\to$ or take an arbitrary $x$ for $\forall$ | goal $A \to B$ becomes $B$ with `h : A` |
| `exact t` | close the goal with a term | `exact h.1` |
| `apply f` | backward reasoning with $f : A \to B$ when the goal is $B$ | leaves goal $A$ |
| `constructor` | split $\land$, $\leftrightarrow$, or use an inductive constructor | goal $A \land B$ becomes $A$ and $B$ |
| `cases h` | case analysis on a hypothesis ($\lor$, $\exists$, inductive data) | one goal per constructor |
| `induction n` | structural induction | base case and step case with hypothesis |
| `rfl` | the two sides are equal by computation | `2 + 2 = 4` |
| `rw [h]` | rewrite with an equation `h : a = b` | replaces `a` by `b` in the goal |
| `simp` | simplify with a database of rewrite lemmas | closes many routine goals |
| `omega` | decide linear integer and natural-number arithmetic | `n > 3 → 2 * n > 6` |

`omega` is a decision procedure for linear arithmetic, the same theory as lesson 3, built into Lean and producing a
proof term the kernel checks. Automation and checking cooperate rather than compete.

## Induction, recursion and inductive predicates

Data types in Lean are **inductive**: `Nat` is generated by `zero` and `succ`, a `List α` by `[]` and `x :: xs`.
Functions on them are defined by structural recursion, which Lean checks terminates (a non-terminating "proof" would
prove anything). The matching proof principle is **induction**, and its proof term is literally a recursive function.

```lean
def rev {α : Type} : List α → List α
  | [] => []
  | x :: xs => rev xs ++ [x]

#eval rev [1, 2, 3]

theorem rev_append {α : Type} (xs ys : List α) :
    rev (xs ++ ys) = rev ys ++ rev xs := by
  induction xs with
  | nil => simp [rev]
  | cons x xs ih => simp [rev, ih, List.append_assoc]

theorem rev_rev {α : Type} (xs : List α) : rev (rev xs) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [rev, rev_append, ih]
```

```text
[3, 2, 1]
```

In the `cons` case of `rev_rev`, the goal is `rev (rev (x :: xs)) = x :: xs`. Unfolding `rev` turns the left side into
`rev (rev xs ++ [x])`; the lemma `rev_append` makes that `rev [x] ++ rev (rev xs)`; the induction hypothesis
`ih : rev (rev xs) = xs` and one more unfolding give `[x] ++ xs`, which `simp` knows is `x :: xs`. Notice the
pattern: the theorem you want (`rev_rev`) needs a **helper lemma** (`rev_append`) proved first by its own induction.
Finding the right lemmas is most of the work in real verification.

Properties can be defined inductively too. An **inductive predicate** lists the rules that build its proofs:

```lean
inductive Ev : Nat → Prop
  | zero : Ev 0
  | step (n : Nat) : Ev n → Ev (n + 2)

example : Ev 4 := Ev.step 2 (Ev.step 0 Ev.zero)

theorem not_ev_one : ¬ Ev 1 := by
  intro h
  cases h        -- no rule can produce Ev 1, so there are no cases left
```

A proof of `Ev 4` is a **derivation tree**, written as a term. To show `¬ Ev 1`, assume a proof `h` and look at how it
could have been built: neither `zero` (which concludes `Ev 0`) nor `step` (which concludes `Ev (n + 2)`) can conclude
`Ev 1`, so `cases` closes the goal. This is the same "inversion" reasoning you do on paper.

:::example A verified arithmetic identity
**Problem.** Define $\mathit{sumTo}(n) = 0 + 1 + \cdots + n$ recursively and prove $2 \cdot \mathit{sumTo}(n) = n(n+1)$
in Lean.

**Plan.** Induction on $n$. The base case computes. In the step, unfold the definition once, use the induction
hypothesis, and finish with algebra.

**Solution.**

1. Define the function by recursion on `Nat` and test it with `#eval`.
2. In the `succ` case, first prove the linear fact $2 \cdot \mathit{sumTo}(k+1) = 2 \cdot \mathit{sumTo}(k) + 2(k+1)$ by
   unfolding and `omega` (which treats `sumTo k` as an unknown).
3. Rewrite with it and with the induction hypothesis, and let the `ring` tactic from Mathlib (Lean's mathematics
   library) do the polynomial algebra.

```lean
import Mathlib.Tactic

def sumTo : Nat → Nat
  | 0 => 0
  | n + 1 => sumTo n + (n + 1)

#eval sumTo 100

theorem sumTo_formula (n : Nat) : 2 * sumTo n = n * (n + 1) := by
  induction n with
  | zero => rfl
  | succ k ih =>
    have h : 2 * sumTo (k + 1) = 2 * sumTo k + 2 * (k + 1) := by
      simp only [sumTo]
      omega
    rw [h, ih]
    ring
```

```text
5050
```

**Check.** After `rw [h, ih]` the goal is $k(k+1) + 2(k+1) = (k+1)(k+1+1)$, a polynomial identity, which `ring`
proves by normalising both sides. `#eval` confirms the definition computes what we meant: $2 \cdot 5050 = 100 \cdot 101$.
Testing a definition before proving things about it saves hours: a proof about the wrong function is still a valid proof.
:::

The Python block below mirrors the structure of an induction proof: the proof of the step case is a function from the
hypothesis for $k$ to the claim for $k + 1$, and "running" the induction principle chains these steps up to any $n$.
It is the Curry-Howard reading of induction, with equations checked numerically at each step.

```python run
def sum_to(n):
    return 0 if n == 0 else sum_to(n - 1) + n

# A "proof object" for P(n): 2 * sum_to(n) == n * (n + 1), represented by the checked equation itself.
def base():
    assert 2 * sum_to(0) == 0 * 1
    return ("P", 0)

def step(proof_k):
    _, k = proof_k
    # uses: sum_to(k + 1) = sum_to(k) + (k + 1), the hypothesis 2 * sum_to(k) = k(k+1), and algebra
    lhs = 2 * sum_to(k) + 2 * (k + 1)
    assert lhs == k * (k + 1) + 2 * (k + 1) == (k + 1) * (k + 2)
    return ("P", k + 1)

def induction(n):                          # Nat.rec: apply step n times to base
    p = base()
    for _ in range(n):
        p = step(p)
    return p

print(induction(100), "with 2 * sum_to(100) =", 2 * sum_to(100), "= 100 * 101 =", 100 * 101)
```

Of course the Python version only **runs** the steps up to a particular $n$; the Lean proof is a single object that
the kernel checks once, valid for every $n$.

## Proof assistants in practice

Lean is not alone. The main systems differ in logic and style but share the kernel architecture:

| System | Logic | Known for |
|---|---|---|
| Lean 4 | dependent type theory | Mathlib (a very large unified library of formalised mathematics); also a programming language |
| Coq (now Rocq) | dependent type theory | CompCert verified C compiler, four colour theorem, Feit-Thompson theorem |
| Isabelle/HOL | higher-order logic | seL4 microkernel; Sledgehammer, which calls external provers and replays their proofs |
| Agda | dependent type theory | programming with proofs, type theory research |
| HOL Light, HOL4 | higher-order logic | Flyspeck (Kepler conjecture), CakeML verified compiler |

The same theorem in Coq looks very similar to Lean's tactic version:

```text
Theorem and_swap : forall P Q : Prop, P /\ Q -> Q /\ P.
Proof.
  intros P Q [HP HQ].
  split.
  - exact HQ.
  - exact HP.
Qed.
```

Verifying **programs** in a proof assistant follows the pattern of this lesson: write the program as a function in the
assistant's language, state its specification as a theorem, and prove it, usually by induction mirroring the
program's recursion. For a sorting function the specification has two halves, both needed: the output is **sorted**,
and it is a **permutation** of the input (a function returning the empty list is sorted). That is this module's
project. Large verification efforts report a ratio of proof to code of around 10 to 1 or more, which is why the field
invests heavily in automation: SMT-backed "hammers", decision procedures like `omega`, and increasingly machine
learning models that propose tactics, all of whose output the kernel still checks.

:::warning Common mistakes
1. **Proving the wrong statement.** The kernel checks that the proof proves the statement, not that the statement says
   what you meant. "Sorted output" without "permutation of the input" is satisfied by `fun _ => []`. Test definitions
   with `#eval` and read specifications carefully.
2. **Fighting the goal instead of reading it.** In tactic mode, always look at the current goal and hypotheses. Most
   errors are "the goal is not what I thought" (for example `Nat.succ k` versus `k + 1`, or a hypothesis not yet
   introduced).
3. **Inducting on the wrong variable or too late.** Induct on the argument the function recurses on. If the statement
   needs a general induction hypothesis, do not `intro` the other variables first; keep them universally quantified.
4. **Expecting excluded middle for free.** Lean's logic is constructive at its core. Use `Classical.em` or `by_cases`
   (which may use classical reasoning) deliberately, and remember that `#print axioms` reports it.
5. **Using `sorry` and forgetting it.** `sorry` closes any goal and lets you work top-down, but it makes the theorem
   unproved. Lean warns about it, and `#print axioms` lists `sorryAx`.
6. **Treating automation as magic.** `simp` uses a lemma database; if it fails, ask which lemma is missing (often a
   helper you must prove yourself) rather than piling on more tactics.
:::

:::quiz Quick check
- q: 'Under Curry-Howard, what is a proof of $A \land B \to B$?'
  options: ['A function taking a pair and returning its second component', 'A pair of a proof of $A$ and a proof of $B$', 'A tagged value: either a proof of $A$ or of $B$', 'A function returning a pair']
  answer: A
  solution: |
    1. A proof of an implication is a function; its input is a proof of $A \land B$, which is a pair.
    2. Returning the pair's second component gives a proof of $B$: the term $\lambda p.\ \mathsf{snd}\ p$. So **A**.
    3. B is a proof of $A \land B$ itself; C is a proof of a disjunction; D would prove an implication whose conclusion is a conjunction.
- q: 'Which of these propositions have intuitionistic proofs (proof terms with no axioms)? Select all that apply.'
  type: multi
  options: ['$A \to \lnot\lnot A$', '$\lnot\lnot(A \lor \lnot A)$', '$A \lor \lnot A$', '$((A \to B) \to A) \to A$']
  answer: [A, B]
  solution: |
    1. A: $\lambda a.\ \lambda k.\ k\,a$: given $a$ and a refutation $k$ of $A$, apply $k$ to $a$. Provable.
    2. B: the lesson's term $\lambda h.\ h\,(\mathsf{inr}\ (\lambda a.\ h\,(\mathsf{inl}\ a)))$. Provable.
    3. C (excluded middle) and D (Peirce's law) are classically valid but not intuitionistically provable; each is equivalent to the other over intuitionistic logic.
    4. So **A and B**.
- q: 'In Lean tactic mode, the goal is `p ∧ q` and you have `hp : p` and `hq : q`. Which tactic sequences close it? Select all that apply.'
  type: multi
  options: ['`exact ⟨hp, hq⟩`', '`constructor` then `exact hp` then `exact hq`', '`exact hp`', '`intro h`']
  answer: [A, B]
  solution: |
    1. A builds the pair term directly.
    2. B splits the goal into `p` and `q` and closes each.
    3. C fails: `hp` proves `p`, not `p ∧ q`.
    4. D fails: the goal is not an implication or a universal statement, so there is nothing to introduce.
    5. So **A and B**.
- q: 'What does the de Bruijn criterion say about trusting a proof assistant?'
  options: ['Only the small kernel that checks proof terms needs to be trusted', 'Every tactic must be formally verified', 'Proofs must be found without automation', 'The proof assistant must be written in its own language']
  answer: A
  solution: |
    1. Tactics, automation and external tools only **produce** proof terms; the kernel checks every one.
    2. So a bug in a tactic can make a proof fail, but cannot make a false theorem pass: **A**.
    3. B, C and D are not required; this is exactly what lets proof assistants use untrusted automation freely.
:::

## Exercises

:::exercise [easy] Writing proof terms
Using the term language of the lesson (the checker `infer` is given), write proof terms `p1`, `p2` and `p3` for:
$p_1 : (A \land B) \to A$, $p_2 : A \to (B \to (A \land B))$, $p_3 : (A \to C) \to (B \to C) \to (A \lor B) \to C$.

```python starter
def infer(ctx, t):
    op = t[0]
    if op == "var": return ctx[t[1]]
    if op == "lam": return ("imp", t[2], infer({**ctx, t[1]: t[2]}, t[3]))
    if op == "app":
        F, A = infer(ctx, t[1]), infer(ctx, t[2])
        if isinstance(F, str) or F[0] != "imp" or F[1] != A: raise TypeError("bad application")
        return F[2]
    if op == "pair": return ("conj", infer(ctx, t[1]), infer(ctx, t[2]))
    if op in ("fst", "snd"):
        P = infer(ctx, t[1])
        if isinstance(P, str) or P[0] != "conj": raise TypeError("not a conjunction")
        return P[1] if op == "fst" else P[2]
    if op == "inl": return ("disj", infer(ctx, t[1]), t[2])
    if op == "inr": return ("disj", t[1], infer(ctx, t[2]))
    if op == "case":
        _, s, x, l, y, r = t
        S = infer(ctx, s)
        if isinstance(S, str) or S[0] != "disj": raise TypeError("not a disjunction")
        L, R = infer({**ctx, x: S[1]}, l), infer({**ctx, y: S[2]}, r)
        if L != R: raise TypeError("cases differ")
        return L
    raise TypeError(op)

A, B, C = "A", "B", "C"
p1 = None
p2 = None
p3 = None
```

```python tests
assert infer({}, p1) == ("imp", ("conj", A, B), A)
assert infer({}, p2) == ("imp", A, ("imp", B, ("conj", A, B)))
assert infer({}, p3) == ("imp", ("imp", A, C), ("imp", ("imp", B, C), ("imp", ("disj", A, B), C)))
```

:::solution
```python
def infer(ctx, t):
    op = t[0]
    if op == "var": return ctx[t[1]]
    if op == "lam": return ("imp", t[2], infer({**ctx, t[1]: t[2]}, t[3]))
    if op == "app":
        F, A = infer(ctx, t[1]), infer(ctx, t[2])
        if isinstance(F, str) or F[0] != "imp" or F[1] != A: raise TypeError("bad application")
        return F[2]
    if op == "pair": return ("conj", infer(ctx, t[1]), infer(ctx, t[2]))
    if op in ("fst", "snd"):
        P = infer(ctx, t[1])
        if isinstance(P, str) or P[0] != "conj": raise TypeError("not a conjunction")
        return P[1] if op == "fst" else P[2]
    if op == "inl": return ("disj", infer(ctx, t[1]), t[2])
    if op == "inr": return ("disj", t[1], infer(ctx, t[2]))
    if op == "case":
        _, s, x, l, y, r = t
        S = infer(ctx, s)
        if isinstance(S, str) or S[0] != "disj": raise TypeError("not a disjunction")
        L, R = infer({**ctx, x: S[1]}, l), infer({**ctx, y: S[2]}, r)
        if L != R: raise TypeError("cases differ")
        return L
    raise TypeError(op)

A, B, C = "A", "B", "C"
v = lambda x: ("var", x)
p1 = ("lam", "p", ("conj", A, B), ("fst", v("p")))
p2 = ("lam", "a", A, ("lam", "b", B, ("pair", v("a"), v("b"))))
p3 = ("lam", "f", ("imp", A, C), ("lam", "g", ("imp", B, C), ("lam", "s", ("disj", A, B),
      ("case", v("s"), "x", ("app", v("f"), v("x")), "y", ("app", v("g"), v("y"))))))
```
Each proof follows the shape of its proposition: an arrow becomes a `lam`, and the body uses the hypotheses. $p_1$ is
the first projection, $p_2$ is the "curried pair constructor", and $p_3$ is **proof by cases**, which as a program is
pattern matching on a tagged union: apply `f` in the left case and `g` in the right.
:::
:::

:::exercise [easy] Your first Lean proofs
Write Lean 4 proofs of these two theorems, the first as a term and the second with tactics.

```lean
theorem ex1 (p q r : Prop) : (p → q → r) → (p ∧ q → r) := sorry

theorem ex2 (p q r : Prop) : p ∧ (q ∨ r) → (p ∧ q) ∨ (p ∧ r) := by
  sorry
```

:::hint
For `ex1`, take `f` and a pair `h` and apply `f` to both components. For `ex2`, introduce the hypothesis, then do case
analysis on `h.2`, which is a disjunction; in each case choose `Or.inl` or `Or.inr`.
:::

:::solution
```lean
theorem ex1 (p q r : Prop) : (p → q → r) → (p ∧ q → r) :=
  fun f h => f h.1 h.2

theorem ex2 (p q r : Prop) : p ∧ (q ∨ r) → (p ∧ q) ∨ (p ∧ r) := by
  intro h
  cases h.2 with
  | inl hq => exact Or.inl ⟨h.1, hq⟩
  | inr hr => exact Or.inr ⟨h.1, hr⟩
```
`ex1` is **uncurrying**: as a program it turns a two-argument function into one taking a pair. `ex2` is distributivity;
the `cases` tactic produces one goal per constructor of `Or`, exactly like the `case` construct of the Python checker,
and each branch builds the corresponding side of the conclusion.
:::
:::

:::exercise [medium] A proof checker for implication and conjunction
Write `infer(ctx, t)` for the fragment with `("var", x)`, `("lam", x, A, body)`, `("app", f, a)`, `("pair", a, b)`,
`("fst", p)` and `("snd", p)`. Return the proposition proved, or raise `TypeError` if the term is not a valid proof.
Propositions are atoms (strings), `("imp", A, B)` or `("conj", A, B)`.

```python starter
def infer(ctx, t):
    pass
```

```python tests
A, B, C = "A", "B", "C"
v = lambda x: ("var", x)
assert infer({}, ("lam", "a", A, v("a"))) == ("imp", A, A)
swap = ("lam", "p", ("conj", A, B), ("pair", ("snd", v("p")), ("fst", v("p"))))
assert infer({}, swap) == ("imp", ("conj", A, B), ("conj", B, A))
assert infer({"f": ("imp", A, B), "x": A}, ("app", v("f"), v("x"))) == B
bad = [("app", v("x"), v("x")), ("fst", v("x")), ("app", ("lam", "y", B, v("y")), v("x")), v("nope")]
for t in bad:
    try:
        infer({"x": A}, t)
        assert False, f"accepted an invalid proof: {t}"
    except TypeError:
        pass
curry = ("lam", "f", ("imp", ("conj", A, B), C), ("lam", "a", A, ("lam", "b", B, ("app", v("f"), ("pair", v("a"), v("b"))))))
assert infer({}, curry) == ("imp", ("imp", ("conj", A, B), C), ("imp", A, ("imp", B, C)))
```

:::hint
Variables look up the context (raise `TypeError` if missing); `lam` extends the context; `app` checks that the function's
type is an implication whose premise equals the argument's type. Be careful: an atom is a string, so test
`isinstance(T, str)` before indexing into it.
:::

:::solution
```python
def infer(ctx, t):
    op = t[0]
    if op == "var":
        if t[1] not in ctx:
            raise TypeError(f"unknown hypothesis {t[1]}")
        return ctx[t[1]]
    if op == "lam":
        _, x, A, body = t
        return ("imp", A, infer({**ctx, x: A}, body))
    if op == "app":
        F, A = infer(ctx, t[1]), infer(ctx, t[2])
        if isinstance(F, str) or F[0] != "imp" or F[1] != A:
            raise TypeError("application does not match")
        return F[2]
    if op == "pair":
        return ("conj", infer(ctx, t[1]), infer(ctx, t[2]))
    if op in ("fst", "snd"):
        P = infer(ctx, t[1])
        if isinstance(P, str) or P[0] != "conj":
            raise TypeError("projection from a non-conjunction")
        return P[1] if op == "fst" else P[2]
    raise TypeError(f"unknown construct {op}")
```
Each case is one rule of natural deduction: `lam` is $\to$-introduction, `app` is $\to$-elimination (modus ponens),
`pair` is $\land$-introduction and the projections are $\land$-elimination. The checker never guesses: every
proposition it returns is computed from the term, which is why checking is easy and fast even when finding the term was
hard. The kernel of a real proof assistant is this function for a much richer language.
:::
:::

:::exercise [medium] Induction in Lean
Prove that the length of an appended list is the sum of the lengths, by induction on `xs`, without using the library
lemma `List.length_append`.

```lean
theorem len_append {α : Type} (xs ys : List α) :
    (xs ++ ys).length = xs.length + ys.length := by
  sorry
```

:::hint
`induction xs with | nil => ... | cons x xs ih => ...`. In the `cons` case, `simp only [List.cons_append,
List.length_cons, ih]` rewrites the goal into an arithmetic fact, which `omega` finishes.
:::

:::solution
```lean
theorem len_append {α : Type} (xs ys : List α) :
    (xs ++ ys).length = xs.length + ys.length := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.cons_append, List.length_cons, ih]
    omega
```
In the `nil` case the goal is `([] ++ ys).length = [].length + ys.length`, which `simp` reduces to
`ys.length = 0 + ys.length` and closes. In the `cons` case, `(x :: xs) ++ ys` is `x :: (xs ++ ys)`, whose length is
`(xs ++ ys).length + 1`; the induction hypothesis turns that into `xs.length + ys.length + 1`, and the right side is
`xs.length + 1 + ys.length`. The two differ only by rearranging a sum, which `omega` proves. Using `simp only` with
named lemmas, rather than a bare `simp`, keeps you in control of which facts are used.
:::
:::

:::exercise [hard] Proof search with a checker
Write `prove(goal)` for the implicational fragment (atoms are strings, implications are `("imp", A, B)`) that returns a
proof term in the lesson's format (`var`, `lam`, `app`) or `None` if there is no intuitionistic proof. The tests check
every returned term with an independent checker. Your search must terminate on every input.

```python starter
def prove(goal):
    pass
```

```python tests
def check(ctx, t):
    if t[0] == "var": return ctx[t[1]]
    if t[0] == "lam": return ("imp", t[2], check({**ctx, t[1]: t[2]}, t[3]))
    F, A = check(ctx, t[1]), check(ctx, t[2])
    assert not isinstance(F, str) and F[1] == A, "ill-typed application"
    return F[2]
def imp(*ts):
    r = ts[-1]
    for a in reversed(ts[:-1]): r = ("imp", a, r)
    return r
A, B, C, D = "A", "B", "C", "D"
provable = [imp(A, A), imp(A, B, A), imp(imp(A, B, C), imp(A, B), A, C), imp(imp(A, B), imp(B, C), A, C),
            imp(imp(imp(A, B), B), imp(imp(A, B), B)), imp(A, imp(A, B), B),
            imp(imp(imp(imp(A, B), A), A), B, B), imp(imp(imp(A, A), B), B),
            imp(imp(A, B), imp(imp(A, B), C), imp(C, D), A, D)]
for g in provable:
    p = prove(g)
    assert p is not None, f"should find a proof of {g}"
    assert check({}, p) == g, f"returned term does not prove {g}"
for g in [imp(A, B), imp(imp(imp(A, B), A), A), imp(imp(A, B), imp(B, A)), A, imp(imp(A, B), B)]:
    assert prove(g) is None, f"{g} has no intuitionistic proof"
```

:::hint
Two rules suffice. If the goal is an implication, introduce a fresh hypothesis. If the goal is an atom, try each
hypothesis of the form $H_1 \to \cdots \to H_k \to \mathit{goal}$ and recursively prove each $H_i$. For termination,
keep the set of (set of hypothesis propositions, goal) pairs on the current search path and fail when one repeats:
there are only finitely many such pairs, because every proposition involved is a subformula of the original goal.
:::

:::solution
```python
def prove(goal):
    def search(ctx, goal, path):
        if not isinstance(goal, str):
            x = f"h{len(ctx)}"
            body = search(ctx + [(x, goal[1])], goal[2], path)
            return None if body is None else ("lam", x, goal[1], body)
        key = (frozenset(T for _, T in ctx), goal)
        if key in path:
            return None
        path = path | {key}
        for name, T in reversed(ctx):
            premises, R = [], T
            while True:
                if R == goal:
                    args = []
                    for P in premises:
                        a = search(ctx, P, path)
                        if a is None:
                            break
                        args.append(a)
                    else:
                        term = ("var", name)
                        for a in args:
                            term = ("app", term, a)
                        return term
                if isinstance(R, str):
                    break
                premises.append(R[1])
                R = R[2]
        return None
    return search([], goal, frozenset())
```
The search is **goal-directed**: implications are always introduced (an invertible step, so no proof is lost), and
atoms are proved only by hypotheses that can conclude them. The loop check is sound for failure because a proof of a
sequent never needs that same sequent as a sub-goal: the innermost repetition could be cut out. Termination follows
from the finiteness of the subformula set. Dyckhoff's contraction-free sequent calculus (1992) achieves termination
without any loop check, and is how tactics like Lean's `tauto` family are designed.
:::
:::

:::exercise [hard] Proof normalisation is evaluation
Write `normalize(t)` that reduces a well-typed term of the implication-and-conjunction fragment to **normal form** by
repeatedly applying $(\lambda x{:}A.\ b)\ a \to b[a/x]$, $\mathsf{fst}\ (a, b) \to a$ and $\mathsf{snd}\ (a, b) \to b$
anywhere in the term (including under `lam`). Substitution must avoid **variable capture**: rename bound variables when
needed. Normal forms correspond to **detour-free** proofs, and the type must not change.

```python starter
import itertools

def normalize(t):
    pass
```

```python tests
def infer(ctx, t):
    op = t[0]
    if op == "var": return ctx[t[1]]
    if op == "lam": return ("imp", t[2], infer({**ctx, t[1]: t[2]}, t[3]))
    if op == "app":
        F, A = infer(ctx, t[1]), infer(ctx, t[2]); assert F[1] == A; return F[2]
    if op == "pair": return ("conj", infer(ctx, t[1]), infer(ctx, t[2]))
    P = infer(ctx, t[1]); return P[1] if op == "fst" else P[2]
def has_redex(t):
    if t[0] == "app" and t[1][0] == "lam": return True
    if t[0] in ("fst", "snd") and t[1][0] == "pair": return True
    return any(has_redex(s) for s in t[1:] if isinstance(s, tuple) and s and s[0] in ("var", "lam", "app", "pair", "fst", "snd"))
A, B = "A", "B"
v = lambda x: ("var", x)
I = ("lam", "x", A, v("x"))
t1 = ("app", I, v("a"))
assert normalize(t1) == v("a")
t2 = ("fst", ("pair", v("a"), v("b")))
assert normalize(t2) == v("a")
K = ("lam", "x", A, ("lam", "y", B, v("x")))
t3 = ("lam", "y", A, ("app", K, v("y")))                 # capture danger: inner y must not capture outer y
n3 = normalize(t3)
assert infer({}, n3) == infer({}, t3) == ("imp", A, ("imp", B, A))
assert n3[0] == "lam" and n3[3][0] == "lam" and n3[3][3] == v(n3[1]), f"wrong body: {n3}"
compose = ("lam", "f", ("imp", A, B), ("lam", "g", ("imp", B, A), ("lam", "z", A, ("app", v("g"), ("app", v("f"), v("z"))))))
t4 = ("app", ("app", compose, ("lam", "u", A, v("b0"))), ("lam", "w", B, ("fst", ("pair", v("a0"), v("w")))))
ctx = {"b0": B, "a0": A}
n4 = normalize(t4)
assert infer(ctx, n4) == infer(ctx, t4) and not has_redex(n4), n4
t5 = ("lam", "p", ("conj", A, B), ("pair", ("snd", v("p")), ("fst", ("pair", ("fst", v("p")), v("p")))))
n5 = normalize(t5)
assert infer({}, n5) == infer({}, t5) and not has_redex(n5)
```

:::hint
Write `free_vars(t)`, then `subst(t, x, s)`: at a `lam` binding `y`, stop if `y == x`; if `y` occurs free in `s`,
rename `y` to a fresh name in the body first. Normalise by a recursive function that normalises subterms, then, if the
result is a redex, contracts it and normalises again. The simply typed calculus is **strongly normalising**, so this
terminates on well-typed input.
:::

:::solution
```python
import itertools

fresh_names = (f"v{i}" for i in itertools.count())

def free_vars(t):
    op = t[0]
    if op == "var": return {t[1]}
    if op == "lam": return free_vars(t[3]) - {t[1]}
    return set().union(*(free_vars(s) for s in t[1:]))

def subst(t, x, s):
    op = t[0]
    if op == "var":
        return s if t[1] == x else t
    if op == "lam":
        _, y, A, body = t
        if y == x:
            return t                                   # x is shadowed: nothing to do
        if y in free_vars(s):                          # rename y to avoid capturing it
            z = next(fresh_names)
            body, y = subst(body, y, ("var", z)), z
        return ("lam", y, A, subst(body, x, s))
    return (op,) + tuple(subst(u, x, s) for u in t[1:])

def normalize(t):
    op = t[0]
    if op == "var":
        return t
    if op == "lam":
        return ("lam", t[1], t[2], normalize(t[3]))
    if op == "app":
        f, a = normalize(t[1]), normalize(t[2])
        if f[0] == "lam":
            return normalize(subst(f[3], f[1], a))
        return ("app", f, a)
    if op == "pair":
        return ("pair", normalize(t[1]), normalize(t[2]))
    p = normalize(t[1])                                # fst or snd
    if p[0] == "pair":
        return p[1] if op == "fst" else p[2]
    return (op, p)
```
Under Curry-Howard a redex is a **detour** in a proof: introducing an implication and immediately eliminating it, or
building a conjunction only to take it apart. Removing detours is running the program, and **subject reduction** (types
are preserved) says the simplified proof proves the same thing. Gentzen's cut-elimination theorem (1935) is the same
result for sequent calculus. The capture test matters: without renaming, normalising
$\lambda y.\ (\lambda x.\ \lambda y.\ x)\ y$ would give $\lambda y.\ \lambda y.\ y$, which proves $A \to B \to B$
instead of $A \to B \to A$, a "proof" of a different theorem.
:::
:::

:::summary
- **Curry-Howard**: propositions are types and proofs are programs. $\to$ is functions, $\land$ pairs, $\lor$ tagged
  unions, $\bot$ the empty type; proof checking is type checking and proof simplification is evaluation.
- The logic of plain proof terms is **intuitionistic**: $\lnot\lnot(A \lor \lnot A)$ is provable, $A \lor \lnot A$ and
  Peirce's law are not. Classical reasoning is an explicit axiom, which `#print axioms` reveals.
- Proof assistants separate untrusted **proof finding** (tactics, search, external solvers) from a small trusted
  **kernel** that checks proof terms: the **de Bruijn criterion**.
- In **Lean 4**, write proofs as terms or with **tactics** (`intro`, `exact`, `apply`, `constructor`, `cases`,
  `induction`, `rw`, `simp`, `omega`); data and predicates are **inductive**, and induction proofs mirror recursive
  definitions, often via helper lemmas.
- Program verification in a proof assistant means stating a full specification (for sorting: sorted **and** a
  permutation) and proving it; landmark results include CompCert, seL4, the four colour theorem and Flyspeck.
:::
