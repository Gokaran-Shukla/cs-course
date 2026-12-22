---
title: "Hoare logic and program verification"
minutes: 130
objectives:
  - "Read and write Hoare triples, and distinguish partial from total correctness"
  - "Apply the rules of Hoare logic, including the loop rule with an invariant and the rule of consequence"
  - "Compute weakest preconditions and generate verification conditions for programs with loops"
  - "Find loop invariants and variants, and use them to prove programs correct and terminating"
  - "Explain how verifiers such as Dafny turn annotated programs into SMT queries, and where separation logic fits"
---

In 2006 a software engineer found that the binary search in a widely used standard library, and in a classic textbook
on programming, had been wrong for about twenty years. The line `mid = (low + high) / 2` overflows when `low + high`
exceeds the largest `int`, which only happens on arrays of over a billion elements, so no test had ever caught it. The
code had been "proved" correct by its author, informally. A **formal** proof, in which every step is checked by
machine against the exact meaning of each statement, would have had to show that `low + high` fits in an `int`, and
would have failed on exactly that line. This lesson teaches the logic in which such proofs are written: **Hoare
logic**, introduced by Tony Hoare in 1969. You will turn programs with loops into formulas, the **verification
conditions**, whose validity implies the program is correct, and check them by machine. Lessons 1 to 3 gave you the
tools that discharge such formulas; this lesson connects them to code.

## Hoare triples

A **Hoare triple** $\{P\}\ C\ \{Q\}$ makes a claim about a command $C$, a **precondition** $P$ and a **postcondition**
$Q$, both formulas over the program variables (first-order logic from lesson 1, interpreted over the integers).

:::definition Partial and total correctness
$\{P\}\ C\ \{Q\}$ is **valid** (in the sense of **partial correctness**), written $\models \{P\}\ C\ \{Q\}$, if
whenever $C$ starts in a state satisfying $P$ **and terminates**, the final state satisfies $Q$. The **total
correctness** triple $[P]\ C\ [Q]$ also requires that $C$ terminates from every state satisfying $P$.
:::

Some examples, over integer variables:

| Triple | Valid? | Why |
|---|---|---|
| $\{x = 5\}\ x := x + 1\ \{x = 6\}$ | yes | |
| $\{\top\}\ \mathtt{if}\ x < 0\ \mathtt{then}\ x := -x\ \mathtt{else\ skip}\ \{x \ge 0\}$ | yes | mathematical integers do not overflow |
| $\{x > 0\}\ \mathtt{while}\ x \ne 0\ \mathtt{do}\ x := x - 2\ \{x = 0\}$ | yes (partially) | odd $x$ never terminates, which partial correctness allows |
| $[x > 0]\ \mathtt{while}\ x \ne 0\ \mathtt{do}\ x := x - 2\ [x = 0]$ | no | odd $x$ loops for ever |
| $\{\top\}\ \mathtt{while\ true\ do\ skip}\ \{\bot\}$ | yes | it never terminates, so the claim is vacuous |

The last row shows why partial correctness is called partial: it says nothing about termination. Separating the two
questions is deliberate. Correctness proofs use **invariants**, termination proofs use **variants**, and the techniques
are different.

We work with a small imperative language, **While**, with integer variables and these commands:

$$
C ::= \mathtt{skip} \mid x := e \mid C_1 ; C_2 \mid \mathtt{if}\ b\ \mathtt{then}\ C_1\ \mathtt{else}\ C_2 \mid \mathtt{while}\ b\ \mathtt{do}\ C
$$

Its meaning is the obvious **operational semantics** (pl-290 lesson 2's interpreter, for statements): a state is an
environment mapping variables to integers, and each command transforms it.

## The rules of Hoare logic

Hoare logic is a proof system (lesson 1) whose judgements are triples. A derivation of $\vdash \{P\}\ C\ \{Q\}$ is
built from these rules; $Q[e/x]$ means $Q$ with every free $x$ replaced by $e$.

$$
\frac{}{\{P\}\ \mathtt{skip}\ \{P\}}\ \textsf{Skip}
\qquad
\frac{}{\{Q[e/x]\}\ x := e\ \{Q\}}\ \textsf{Assign}
\qquad
\frac{\{P\}\ C_1\ \{R\} \quad \{R\}\ C_2\ \{Q\}}{\{P\}\ C_1; C_2\ \{Q\}}\ \textsf{Seq}
$$

$$
\frac{\{P \land b\}\ C_1\ \{Q\} \quad \{P \land \lnot b\}\ C_2\ \{Q\}}{\{P\}\ \mathtt{if}\ b\ \mathtt{then}\ C_1\ \mathtt{else}\ C_2\ \{Q\}}\ \textsf{If}
\qquad
\frac{\{I \land b\}\ C\ \{I\}}{\{I\}\ \mathtt{while}\ b\ \mathtt{do}\ C\ \{I \land \lnot b\}}\ \textsf{While}
$$

$$
\frac{P \to P' \quad \{P'\}\ C\ \{Q'\} \quad Q' \to Q}{\{P\}\ C\ \{Q\}}\ \textsf{Consequence}
$$

Two of these deserve a closer look.

**Assignment works backwards.** To know what holds after $x := e$, take the postcondition and substitute $e$ for $x$:
$\{y + 1 > 0\}\ x := y + 1\ \{x > 0\}$. The forward-looking guess $\{P\}\ x := e\ \{P \land x = e\}$ is wrong when $e$
mentions $x$: from $\{\top\}$, the "rule" would give $\{x = x + 1\}$ after $x := x + 1$, which is false.

**While needs an invariant.** A **loop invariant** $I$ is a formula that holds before the loop and is preserved by each
iteration of the body when the guard is true. When the loop exits, $I$ still holds and the guard is false. Nothing
else is known: the rule forgets how many times the loop ran. All the creativity in a correctness proof goes into
choosing $I$, and Consequence glues it to the actual pre- and postcondition.

:::theorem Soundness and relative completeness
1. (**Soundness**) If $\vdash \{P\}\ C\ \{Q\}$ then $\models \{P\}\ C\ \{Q\}$.
2. (**Relative completeness**, Cook 1978) If $\models \{P\}\ C\ \{Q\}$, then $\{P\}\ C\ \{Q\}$ is derivable, provided
   every valid first-order formula over the integers may be used as a premise of Consequence.
:::

:::proof
**Soundness**, by induction on the derivation, for each rule assuming its premises are valid. *Assign*: if the state
$\sigma$ satisfies $Q[e/x]$, then after the assignment the state is $\sigma[x \mapsto \sigma(e)]$, and evaluating $Q$
there is the same as evaluating $Q[e/x]$ in $\sigma$ (the **substitution lemma**, proved by induction on $Q$). *Seq*,
*If*, *Consequence*: immediate from the semantics. *While*: suppose $\{I \land b\}\ C\ \{I\}$ is valid and the loop
terminates from a state satisfying $I$. By induction on the number of iterations, $I$ holds at the start of every
iteration (each runs $C$ from a state satisfying $I \land b$), and at exit $b$ is false. So $I \land \lnot b$ holds.

**Relative completeness** (idea): the weakest precondition of the next section is expressible in first-order
arithmetic (using Gödel's coding of finite sequences to describe "after some number of iterations"), and with it every
valid triple has a derivation. The proviso is unavoidable: by Gödel's incompleteness theorem (lesson 1) no proof system
proves every valid arithmetic formula, and $\{\top\}\ \mathtt{skip}\ \{Q\}$ is valid exactly when $Q$ is.
:::

## Weakest preconditions and verification conditions

Building derivations by hand is tedious, and most of the steps are forced. Edsger Dijkstra (1975) made the process
mechanical with **predicate transformers**.

:::definition Weakest precondition
$\mathrm{wp}(C, Q)$ is the weakest formula $P$ such that $\{P\}\ C\ \{Q\}$ is valid: every other valid precondition
implies it. For loop-free commands it is computed by:

$$
\begin{aligned}
\mathrm{wp}(\mathtt{skip}, Q) &= Q \\
\mathrm{wp}(x := e, Q) &= Q[e/x] \\
\mathrm{wp}(C_1; C_2, Q) &= \mathrm{wp}(C_1, \mathrm{wp}(C_2, Q)) \\
\mathrm{wp}(\mathtt{if}\ b\ \mathtt{then}\ C_1\ \mathtt{else}\ C_2, Q) &= (b \to \mathrm{wp}(C_1, Q)) \land (\lnot b \to \mathrm{wp}(C_2, Q))
\end{aligned}
$$
:::

So $\{P\}\ C\ \{Q\}$ holds for loop-free $C$ exactly when the single formula $P \to \mathrm{wp}(C, Q)$ is valid: a
**verification condition** (VC). Program correctness has become logic, ready for an SMT solver.

Loops break this: the exact $\mathrm{wp}$ of a loop is a fixpoint that is generally not computable (it would solve the
halting problem). Practical verifiers therefore ask the programmer to **annotate** each loop with an invariant $I$, and
generate VCs using it. For $\mathtt{while}\ b\ \mathtt{invariant}\ I\ \mathtt{do}\ C$ with postcondition $Q$:

* the loop's "precondition" is $I$;
* side VC (**preservation**): $I \land b \to \mathrm{wp}(C, I)$;
* side VC (**exit**): $I \land \lnot b \to Q$.

Together with the top-level VC $P \to \mathrm{wp}(\text{program}, Q)$, these cover the rules of Hoare logic: if all VCs
are valid, a derivation exists (Consequence absorbs each implication), so the program is partially correct. If a VC is
**not** valid, either the program is wrong or the invariant is too weak; a counterexample to the VC is a concrete state
that shows which.

Below is a VC generator for While in about 30 lines. Expressions and formulas are Python expression strings, and
substitution is done on syntax trees with the `ast` module, so `x * (y + 1)` is substituted structurally, not by
textual search. To check VCs we **test** them exhaustively on a box of small integers. This is not a proof (a VC can
fail only on large values), and real tools send VCs to an SMT solver instead, but it catches most mistakes instantly.

```python run
import ast, copy, itertools

def subst(formula, var, e):
    """formula[e/var], computed on the syntax tree."""
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))

def wp(c, Q, vcs):
    op = c[0]
    if op == "skip": return Q
    if op == "assign": return subst(Q, c[1], c[2])
    if op == "seq":
        for s in reversed(c[1:]): Q = wp(s, Q, vcs)
        return Q
    if op == "if":
        b, w1, w2 = c[1], wp(c[2], Q, vcs), wp(c[3], Q, vcs)
        return f"((not ({b})) or ({w1})) and (({b}) or ({w2}))"
    if op == "while":
        b, inv, body = c[1], c[2], c[3]
        vcs.append(("invariant preserved", f"(not (({inv}) and ({b}))) or ({wp(body, inv, vcs)})"))
        vcs.append(("invariant and exit give the postcondition", f"(not (({inv}) and not ({b}))) or ({Q})"))
        return inv
    raise ValueError(op)

def vcg(pre, prog, post):
    vcs = []
    w = wp(prog, post, vcs)
    return [("precondition implies wp", f"(not ({pre})) or ({w})")] + vcs

def falsify(vc, R=6):
    """Search all small integer values for a state that violates vc."""
    names = sorted({n.id for n in ast.walk(ast.parse(vc, mode="eval")) if isinstance(n, ast.Name)})
    code = compile(vc, "<vc>", "eval")
    for vals in itertools.product(range(-R, R + 1), repeat=len(names)):
        env = dict(zip(names, vals))
        if not eval(code, {}, env):
            return env
    return None

print("wp(x := x + 1, x > 5) =", wp(("assign", "x", "x + 1"), "x > 5", []))
swap = ("seq", ("assign", "x", "x + y"), ("assign", "y", "x - y"), ("assign", "x", "x - y"))
print("wp(swap, x == b and y == a) =", wp(swap, "x == b and y == a", []))
for name, vc in vcg("x == a and y == b", swap, "x == b and y == a"):
    print(f"VC {name}: counterexample = {falsify(vc)}")
```

The weakest precondition of the swap is $x + y - (x + y - y) = b \land x + y - y = a$, which simplifies to
$y = b \land x = a$: precisely the precondition. The arithmetic swap is correct over mathematical integers (with
machine integers it still works, because wrap-around addition is invertible; a VC over bit-vectors would show it).

:::example Integer division by repeated subtraction
**Problem.** Prove that this program computes the quotient and remainder of $x$ divided by $y$:

```text
{ x >= 0 and y > 0 }
q := 0; r := x;
while r >= y  invariant ???  do  r := r - y; q := q + 1
{ x == q * y + r and 0 <= r < y }
```

**Plan.** Find an invariant that (a) holds after the initialisation, (b) is preserved by one iteration, and (c) with
the negated guard $r < y$ gives the postcondition. The postcondition has two parts: the **division equation**, which
the loop keeps true, and the **remainder bounds**, half from the invariant and half from the exit condition.

**Solution.**

1. Try $I_1 = (x = q y + r)$. It holds initially ($x = 0 \cdot y + x$) and is preserved ($q y + r = (q + 1) y + (r - y)$).
   But at exit it gives only $r < y$, not $r \ge 0$.
2. Strengthen: $I_2 = (x = q y + r \land r \ge 0)$. Preservation now needs $r - y \ge 0$, which follows from the guard
   $r \ge y$.
3. Generate the VCs for both candidates and test them.

```python run
import ast, copy, itertools

def subst(formula, var, e):
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))

def wp(c, Q, vcs):
    op = c[0]
    if op == "skip": return Q
    if op == "assign": return subst(Q, c[1], c[2])
    if op == "seq":
        for s in reversed(c[1:]): Q = wp(s, Q, vcs)
        return Q
    if op == "if":
        b, w1, w2 = c[1], wp(c[2], Q, vcs), wp(c[3], Q, vcs)
        return f"((not ({b})) or ({w1})) and (({b}) or ({w2}))"
    if op == "while":
        b, inv, body = c[1], c[2], c[3]
        vcs.append(("preserved", f"(not (({inv}) and ({b}))) or ({wp(body, inv, vcs)})"))
        vcs.append(("exit     ", f"(not (({inv}) and not ({b}))) or ({Q})"))
        return inv

def vcg(pre, prog, post):
    vcs = []
    return [("initial  ", f"(not ({pre})) or ({wp(prog, post, vcs)})")] + vcs

def falsify(vc, R=6):
    names = sorted({n.id for n in ast.walk(ast.parse(vc, mode="eval")) if isinstance(n, ast.Name)})
    code = compile(vc, "<vc>", "eval")
    for vals in itertools.product(range(-R, R + 1), repeat=len(names)):
        env = dict(zip(names, vals))
        if not eval(code, {}, env):
            return env
    return None

def divide(inv):
    return ("seq", ("assign", "q", "0"), ("assign", "r", "x"),
            ("while", "r >= y", inv, ("seq", ("assign", "r", "r - y"), ("assign", "q", "q + 1"))))

pre, post = "x >= 0 and y > 0", "x == q * y + r and 0 <= r < y"
for inv in ["x == q * y + r", "x == q * y + r and r >= 0"]:
    print("invariant:", inv)
    for name, vc in vcg(pre, divide(inv), post):
        cex = falsify(vc)
        print(f"   {name}  {'valid on all tested states' if cex is None else 'FAILS at ' + str(cex)}")
```

**Check.** With $I_1$ the exit VC fails, and the counterexample (a state satisfying $I_1$ with $r < 0$) shows exactly
which conjunct is missing. Note that this state is **unreachable**: the program is fine, the invariant was too weak.
With $I_2$ all three VCs hold. Partial correctness is proved; termination is next.
:::

## Termination with variants

To prove total correctness, give each loop a **variant** (also called a ranking function): an integer expression $V$
that is non-negative whenever the body runs and strictly decreases on every iteration. Since the non-negative integers
have no infinite descending chain, the loop must stop.

$$
\frac{\{I \land b \land V = v_0\}\ C\ \{I \land V < v_0\} \qquad I \land b \to V \ge 0}{[I]\ \mathtt{while}\ b\ \mathtt{do}\ C\ [I \land \lnot b]}\ \textsf{While-total}
$$

Here $v_0$ is a fresh **logical variable** that remembers the variant's value at the start of the iteration. For the
division loop, $V = r$ works: under $I_2 \land r \ge y$ with $y > 0$ we have $r \ge 0$, and the body lowers $r$ by $y$.
But notice that $y > 0$ is not in $I_2$, and without it the VC "$r$ decreases" fails ($y = 0$ makes the loop run for
ever). The invariant must carry every fact the proof needs, even ones that never change: $I_3 = (x = q y + r \land r
\ge 0 \land y > 0)$. Forgetting such **frame facts** is the most common reason a verifier rejects a correct program.

Termination can be arbitrarily hard. For the **Collatz** loop, `while n > 1: n = n // 2 if n % 2 == 0 else 3 * n + 1`,
nobody knows a variant, because nobody knows whether it terminates for every $n$. Termination is undecidable in general
(theory-281), so no tool can always find variants, but tools such as the Terminator project's successors and modern
verifiers synthesise them for most everyday loops (often lexicographic tuples, for nested loops).

:::example Verifying a summation loop, totally
**Problem.** Prove $[n \ge 0]\ i := 0; s := 0;\ \mathtt{while}\ i < n\ \mathtt{do}\ i := i + 1; s := s + i\ [2s = n(n+1)]$.

**Plan.** Invariant: the closed form holds for the current $i$, and $i$ has not passed $n$. Variant: the distance
$n - i$ still to go.

**Solution.**

1. Invariant $I = (2s = i(i + 1) \land 0 \le i \le n)$. Initially $i = s = 0$: $0 = 0$ and $0 \le 0 \le n$ by the
   precondition.
2. Preservation: after $i := i + 1; s := s + i$, we need $2(s + i + 1) = (i + 1)(i + 2)$, which is
   $2s + 2i + 2 = i^2 + 3i + 2$, true when $2s = i^2 + i$. And $0 \le i + 1 \le n$ follows from $i \ge 0$ and $i < n$.
3. Exit: $I \land i \ge n$ gives $i = n$, so $2s = n(n + 1)$.
4. Variant $V = n - i$: the guard $i < n$ gives $V > 0$, and the body increases $i$, so $V$ drops by 1.

```python run
import ast, copy, itertools

def subst(f, var, e):
    rep = ast.parse(e, mode="eval").body
    class R(ast.NodeTransformer):
        def visit_Name(self, node): return copy.deepcopy(rep) if node.id == var else node
    return ast.unparse(R().visit(ast.parse(f, mode="eval")))

def wp(c, Q, vcs):
    op = c[0]
    if op == "assign": return subst(Q, c[1], c[2])
    if op == "seq":
        for s in reversed(c[1:]): Q = wp(s, Q, vcs)
        return Q
    if op == "while":
        _, b, inv, var, body = c
        vcs.append(("preserved", f"(not (({inv}) and ({b}))) or ({wp(body, inv, vcs)})"))
        vcs.append(("exit", f"(not (({inv}) and not ({b}))) or ({Q})"))
        vcs.append(("variant >= 0", f"(not (({inv}) and ({b}))) or (({var}) >= 0)"))
        vcs.append(("variant decreases", f"(not (({inv}) and ({b}) and ({var}) == v0)) or ({wp(body, f'({var}) < v0', vcs)})"))
        return inv

def falsify(vc, R=7):
    names = sorted({n.id for n in ast.walk(ast.parse(vc, mode="eval")) if isinstance(n, ast.Name)})
    code = compile(vc, "<vc>", "eval")
    for vals in itertools.product(range(-R, R + 1), repeat=len(names)):
        if not eval(code, {}, dict(zip(names, vals))):
            return dict(zip(names, vals))
    return None

prog = ("seq", ("assign", "i", "0"), ("assign", "s", "0"),
        ("while", "i < n", "2 * s == i * (i + 1) and 0 <= i <= n", "n - i",
         ("seq", ("assign", "i", "i + 1"), ("assign", "s", "s + i"))))
vcs = []
top = wp(prog, "2 * s == n * (n + 1)", vcs)
for name, vc in [("initial", f"(not (n >= 0)) or ({top})")] + vcs:
    print(f"{name:18} {'ok' if falsify(vc) is None else 'FAILS ' + str(falsify(vc))}")
print("variant-decrease VC:", vcs[-1][1])
```

**Check.** All four VCs pass. The printed variant VC shows the mechanics: $v_0$ is a fresh variable, and the
weakest precondition of "$n - i < v_0$" through the body substitutes $i + 1$ for $i$.
:::

## From Hoare logic to real verifiers

Industrial verifiers are VC generators like ours with three additions: a richer language (arrays, heap objects,
functions with contracts), an SMT solver instead of testing, and good error messages. In **Dafny**, the division
example reads as follows. `requires` and `ensures` are the pre- and postcondition, and each loop carries its
`invariant` and `decreases` clauses.

```text
method Divide(x: int, y: int) returns (q: int, r: int)
  requires x >= 0 && y > 0
  ensures x == q * y + r && 0 <= r < y
{
  q, r := 0, x;
  while r >= y
    invariant x == q * y + r && r >= 0
    decreases r
  {
    r := r - y;
    q := q + 1;
  }
}
```

Dafny generates the same VCs we did (through the Boogie intermediate language) and sends them to the Z3 SMT solver; it
reports that the method verifies with no errors. Notice that `y > 0` does not have to be in the invariant here:
parameters cannot be assigned in Dafny, so the verifier knows they keep their values (a built-in frame fact). Delete
`r >= 0` from the invariant and the verifier rejects the postcondition, with a message along these lines (the wording
differs between versions):

```text
Divide.dfy(3,10): Error: a postcondition could not be proved on this return path
```

Two further ingredients make this scale.

**Modularity.** Each method is verified once against its own contract, and every call site uses only the callee's
`requires` and `ensures`, never its body. A change inside a method requires re-verifying only that method. The same idea
appears for loops: after the loop, only the invariant and the negated guard are known.

**Memory.** Programs with pointers break the assignment rule: after `*p = 5`, what happened to `*q`? If $p$ and $q$
might **alias**, every assertion about memory must account for it, and formulas explode. **Separation logic** (John
Reynolds, Peter O'Hearn and others, around 2000) adds a **separating conjunction** $P * Q$: "$P$ and $Q$ hold of
**disjoint** parts of the heap". Its **frame rule**
$$\frac{\{P\}\ C\ \{Q\}}{\{P * R\}\ C\ \{Q * R\}}$$
says a command that touches only the memory described by $P$ leaves any separate part $R$ untouched. Local reasoning
about the heap became possible, and separation logic now underlies industrial static analysers that check millions of
lines of code for memory errors, as well as verifiers for Rust and C.

:::aside Arrays in Hoare logic
Treat an array as a single variable holding a function, and an update `a[i] := e` as the assignment
$a := a\langle i \mapsto e\rangle$ (the function that agrees with $a$ except at $i$). The assignment rule then works
unchanged, and VCs mention the theory of arrays from lesson 3, with its axioms
$a\langle i \mapsto e\rangle[i] = e$ and $j \ne i \to a\langle i \mapsto e\rangle[j] = a[j]$. Loop invariants over
arrays usually need quantifiers, such as "$\forall k.\ 0 \le k < i \to a[k] \le m$" for a maximum-finding loop, which is
where SMT solvers' quantifier instantiation (and its triggers) earns its keep.
:::

:::warning Common mistakes
1. **Using the forward assignment rule.** $\{P\}\ x := e\ \{P \land x = e\}$ is unsound when $e$ or $P$ mentions $x$.
   Use the backward rule $\{Q[e/x]\}\ x := e\ \{Q\}$, or the forward rule with a fresh variable for the old value:
   $\{P\}\ x := e\ \{\exists x_0.\ P[x_0/x] \land x = e[x_0/x]\}$.
2. **An invariant that is true but not inductive.** "$x = q y + r$" is true throughout the division loop but cannot
   prove $r \ge 0$ at the end. An invariant must be strong enough for the exit VC **and** for its own preservation.
3. **Forgetting unchanging facts.** After a loop, only the invariant and the negated guard are known. Facts about
   variables the loop never touches (like $y > 0$) must be in the invariant unless the verifier knows they are constant.
4. **Confusing partial and total correctness.** A partial-correctness proof of a loop that never terminates is valid
   and useless. Prove a variant when termination matters.
5. **Taking a failed VC for a bug.** A VC can fail because the program is wrong **or** because the annotation is too
   weak. Check whether the counterexample state is reachable before changing the code.
6. **Substituting textually.** Replacing the letter `x` in `max_x` or in a bound variable $\forall x$ is wrong.
   Substitute on syntax trees, and only for free occurrences.
:::

:::quiz Quick check
- q: 'What is $\mathrm{wp}(x := 2 x + 1,\ x > 7)$?'
  options: ['$2x + 1 > 7$, that is $x > 3$', '$x > 7$', '$x > 15$', '$2x + 1 > 7 \land x = 2x + 1$']
  answer: A
  solution: |
    1. The assignment rule substitutes $2x + 1$ for $x$ in the postcondition: $2x + 1 > 7$.
    2. Over the integers this is $x > 3$: **A**.
    3. B ignores the assignment. C pushes the bound through the assignment the wrong way round (it applies $x \mapsto 2x + 1$ to the number 7 instead of substituting into the formula). D is the unsound forward rule, and $x = 2x + 1$ is only true for $x = -1$.
- q: 'For `i := 0; while i < 10 do i := i + 2`, which formulas are **inductive** invariants on their own (true initially and preserved by every iteration, assuming only the formula and the guard)? Select all that apply.'
  type: multi
  options: ['$i$ is even', '$0 \le i \le 10$', '$i < 10$', '$i \ge 0$']
  answer: [A, D]
  solution: |
    1. A: $i = 0$ is even, and adding 2 keeps it even. Inductive.
    2. B: true in every reachable state, but not inductive alone: from $i = 9$ (allowed by B and the guard) one iteration gives 11. Together with A it becomes inductive.
    3. C: fails after the last iteration ($8 \to 10$), so it is not preserved.
    4. D: initially true, and adding 2 keeps it non-negative. Inductive.
    5. So **A and D**. The gap between "true in all reachable states" and "inductive" is exactly why invariants often need strengthening.
- q: 'Which variant proves that `while x != 0 do x := x - 2` terminates, using the invariant "$x \ge 0$ and $x$ is even"?'
  options: ['$x$', '$-x$', '$10 - x$', 'No variant exists, since $x \ne 0$ could hold for ever']
  answer: A
  solution: |
    1. Under the invariant and the guard $x \ne 0$, $x \ge 2$, so the variant $x$ is non-negative.
    2. Each iteration lowers $x$ by 2, so it strictly decreases: **A**.
    3. B and C increase on every iteration. D is wrong: with the invariant, the loop always stops (only odd or negative starting values loop for ever, and the invariant excludes them).
- q: 'In separation logic, what does the frame rule let you conclude from $\{P\}\ C\ \{Q\}$?'
  options: ['$\{P * R\}\ C\ \{Q * R\}$ when $C$ does not modify variables free in $R$', '$\{P \land R\}\ C\ \{Q \land R\}$ for any $R$', '$\{P\}\ C\ \{Q * R\}$', '$\{P \lor R\}\ C\ \{Q \lor R\}$']
  answer: A
  solution: |
    1. The separating conjunction guarantees that $R$ describes heap cells disjoint from those $C$ uses, so $C$ cannot change them; with the usual side condition on program variables, $R$ survives: **A**.
    2. B is unsound with ordinary conjunction: $R$ could describe the same cells $C$ writes (aliasing).
    3. C invents a new heap region from nothing. D has no justification.
:::

## Exercises

:::exercise [easy] Substitution on syntax trees
Write `subst(formula, var, e)` returning the formula (a Python expression string) with every occurrence of the
variable named `var` replaced by the expression `e`, using the `ast` module. Do not replace other names that merely
contain `var` as a substring.

```python starter
import ast, copy

def subst(formula, var, e):
    pass
```

```python tests
import itertools
def same(f, g, names):
    for vals in itertools.product(range(-3, 4), repeat=len(names)):
        env = dict(zip(names, vals))
        if eval(f, {}, env) != eval(g, {}, env):
            return False
    return True
assert same(subst("x > 5", "x", "x + 1"), "x + 1 > 5", ["x"])
assert same(subst("x * y == 2", "y", "y + x"), "x * (y + x) == 2", ["x", "y"]), "precedence must be kept"
r = subst("xx + x", "x", "7")
assert "xx" in r and same(r, "xx + 7", ["xx"]), "only whole names are replaced"
assert same(subst("a - b", "b", "a - b"), "a - (a - b)", ["a", "b"])
assert subst("y > 0", "x", "1") .replace(" ", "") == "y>0"
```

:::solution
```python
import ast, copy

def subst(formula, var, e):
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))
```
Substituting into the **tree** rather than the text keeps the structure: `x * y` with `y := y + x` becomes the tree
for $x \cdot (y + x)$, and `ast.unparse` prints the parentheses that structure needs. A textual `replace` would give
`x * y + x`, a different formula, and would also corrupt `xx`. (Our formulas have no binders; with quantifiers you must
also skip bound occurrences and rename to avoid capture.)
:::
:::

:::exercise [easy] An invariant for powers of two
Find an invariant `INV` (a Python boolean expression string) that proves

```text
{ n >= 0 }  i := 0; p := 1;  while i < n  invariant INV  do  p := 2 * p; i := i + 1  { p == 2 ** n }
```

```python starter
INV = "True"   # replace with your invariant
```

```python tests
import ast, copy, itertools
def subst(f, var, e):
    rep = ast.parse(e, mode="eval").body
    class R(ast.NodeTransformer):
        def visit_Name(self, node): return copy.deepcopy(rep) if node.id == var else node
    return ast.unparse(R().visit(ast.parse(f, mode="eval")))
def falsify(vc, R=7):
    names = sorted({x.id for x in ast.walk(ast.parse(vc, mode="eval")) if isinstance(x, ast.Name)})
    code = compile(vc, "<vc>", "eval")
    for vals in itertools.product(range(-R, R + 1), repeat=len(names)):
        env = dict(zip(names, vals))
        try:
            ok = eval(code, {}, env)
        except (ZeroDivisionError, OverflowError):
            ok = False
        if not ok:
            return env
    return None
init = f"(not (n >= 0)) or ({subst(subst(INV, 'p', '1'), 'i', '0')})"
pres = f"(not (({INV}) and (i < n))) or ({subst(subst(INV, 'i', 'i + 1'), 'p', '2 * p')})"
exit_ = f"(not (({INV}) and not (i < n))) or (p == 2 ** n)"
for name, vc in [("initial", init), ("preserved", pres), ("exit", exit_)]:
    cex = falsify(vc)
    assert cex is None, f"{name} VC fails at {cex}"
```

:::hint
Say what $p$ is in terms of $i$, and bound $i$ so that leaving the loop forces $i = n$. Put the bounds **first** in the
conjunction so that `2 ** i` is never evaluated with a negative `i` (Python's `and` short-circuits).
:::

:::solution
```python
INV = "0 <= i <= n and p == 2 ** i"
```
Initially $i = 0, p = 1 = 2^0$, and $0 \le 0 \le n$ by the precondition. One iteration doubles $p$ and increments $i$,
keeping $p = 2^i$; the guard $i < n$ keeps $i + 1 \le n$. At exit, $i \le n$ and $i \ge n$ give $i = n$, so $p = 2^n$.
The bound $i \le n$ is the part people forget: without it the exit VC fails at states with $i > n$, which are
unreachable but not excluded by the invariant. The order of conjuncts only matters for our testing harness, not for the
logic.
:::
:::

:::exercise [medium] Weakest preconditions for loop-free programs
Write `wp(c, Q)` for commands `("skip",)`, `("assign", x, e)`, `("seq", c1, c2, ...)` and `("if", b, c1, c2)`,
returning a Python expression string. Use the given `subst`.

```python starter
import ast, copy

def subst(formula, var, e):
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))

def wp(c, Q):
    pass
```

```python tests
import itertools
def equivalent(f, g, names, R=5):
    return all(eval(f, {}, dict(zip(names, v))) == eval(g, {}, dict(zip(names, v)))
               for v in itertools.product(range(-R, R + 1), repeat=len(names)))
absprog = ("if", "x < 0", ("assign", "y", "-x"), ("assign", "y", "x"))
assert equivalent(wp(absprog, "y >= 0"), "True", ["x", "y"])
assert equivalent(wp(absprog, "y == 3"), "x == 3 or x == -3", ["x", "y"])
maxprog = ("if", "a >= b", ("assign", "m", "a"), ("assign", "m", "b"))
assert equivalent(wp(maxprog, "m >= a and m >= b and (m == a or m == b)"), "True", ["a", "b", "m"])
seq = ("seq", ("assign", "t", "x"), ("assign", "x", "y"), ("assign", "y", "t"))
assert equivalent(wp(seq, "x == 1 and y == 2"), "y == 1 and x == 2", ["x", "y", "t"])
assert equivalent(wp(("skip",), "z > 0"), "z > 0", ["z"])
nested = ("seq", ("assign", "x", "x + 1"), ("if", "x > 3", ("assign", "x", "0"), ("skip",)))
assert equivalent(wp(nested, "x <= 3"), "True", ["x"])
assert equivalent(wp(nested, "x == 0"), "x + 1 > 3 or x == -1", ["x"])
```

:::solution
```python
import ast, copy

def subst(formula, var, e):
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))

def wp(c, Q):
    op = c[0]
    if op == "skip":
        return Q
    if op == "assign":
        return subst(Q, c[1], c[2])
    if op == "seq":
        for s in reversed(c[1:]):
            Q = wp(s, Q)
        return Q
    if op == "if":
        b, w1, w2 = c[1], wp(c[2], Q), wp(c[3], Q)
        return f"((not ({b})) or ({w1})) and (({b}) or ({w2}))"
    raise ValueError(op)
```
Sequencing runs **backwards**: the last command transforms the postcondition first. For `if`, the weakest precondition
must cover both branches, each under its own guard; the form $(b \to w_1) \land (\lnot b \to w_2)$ is equivalent to
$(b \land w_1) \lor (\lnot b \land w_2)$. The last test is instructive: for the final value to be 0, either the
incremented $x$ exceeds 3 (and is reset) or it was $-1$ (so it became 0 and was kept).
:::
:::

:::exercise [medium] A verification-condition generator
Extend `wp` to loops `("while", b, inv, body)` and write `vcg(pre, prog, post)` returning the **list** of VC strings:
first $\mathit{pre} \to \mathrm{wp}(\mathit{prog}, \mathit{post})$, then the preservation and exit VCs of every loop
(including loops nested inside other loops or branches), in any order.

```python starter
import ast, copy

def subst(formula, var, e):
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))

def vcg(pre, prog, post):
    pass
```

```python tests
import itertools
def valid(vc, R=5):
    names = sorted({n.id for n in ast.walk(ast.parse(vc, mode="eval")) if isinstance(n, ast.Name)})
    code = compile(vc, "<vc>", "eval")
    return all(eval(code, {}, dict(zip(names, v))) for v in itertools.product(range(-R, R + 1), repeat=len(names)))
div = lambda inv: ("seq", ("assign", "q", "0"), ("assign", "r", "x"),
                   ("while", "r >= y", inv, ("seq", ("assign", "r", "r - y"), ("assign", "q", "q + 1"))))
pre, post = "x >= 0 and y > 0", "x == q * y + r and 0 <= r < y"
vcs = vcg(pre, div("x == q * y + r and r >= 0"), post)
assert len(vcs) == 3 and all(valid(v) for v in vcs)
vcs = vcg(pre, div("x == q * y + r"), post)
assert len(vcs) == 3 and not all(valid(v) for v in vcs), "the weak invariant must be rejected"
# nested loops: m := 0; i := 0; while i < a (inv) do (j := 0; while j < b (inv2) do (m := m + 1; j := j + 1); i := i + 1)
inner = ("while", "j < b", "0 <= j <= b and m == i * b + j and 0 <= i < a", ("seq", ("assign", "m", "m + 1"), ("assign", "j", "j + 1")))
outer = ("while", "i < a", "0 <= i <= a and m == i * b and b >= 0", ("seq", ("assign", "j", "0"), inner, ("assign", "i", "i + 1")))
prog = ("seq", ("assign", "m", "0"), ("assign", "i", "0"), outer)
vcs = vcg("a >= 0 and b >= 0", prog, "m == a * b")
assert len(vcs) == 5, f"expected 1 + 2 + 2 VCs, got {len(vcs)}"
assert all(valid(v) for v in vcs), [v for v in vcs if not valid(v)]
```

:::hint
Thread a list of side VCs through `wp`. At a loop, append the two VCs (computing the body's wp with the invariant as
postcondition, which may append the VCs of inner loops) and return the invariant. For an `if`, recurse into both
branches with the same list.
:::

:::solution
```python
import ast, copy

def subst(formula, var, e):
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))

def vcg(pre, prog, post):
    side = []
    def wp(c, Q):
        op = c[0]
        if op == "skip": return Q
        if op == "assign": return subst(Q, c[1], c[2])
        if op == "seq":
            for s in reversed(c[1:]): Q = wp(s, Q)
            return Q
        if op == "if":
            b, w1, w2 = c[1], wp(c[2], Q), wp(c[3], Q)
            return f"((not ({b})) or ({w1})) and (({b}) or ({w2}))"
        if op == "while":
            b, inv, body = c[1], c[2], c[3]
            side.append(f"(not (({inv}) and ({b}))) or ({wp(body, inv)})")
            side.append(f"(not (({inv}) and not ({b}))) or ({Q})")
            return inv
        raise ValueError(op)
    top = wp(prog, post)
    return [f"(not ({pre})) or ({top})"] + side
```
The nested example shows how invariants compose: the inner loop's invariant must carry the outer loop's facts
($0 \le i < a$), and the outer invariant must carry $b \ge 0$ so that the inner invariant holds when the inner loop
starts, because, by the loop rule, nothing else survives the inner loop. Each loop contributes two VCs no matter
how deeply it is nested, so the number of VCs is linear in the program, though each VC can grow (wp through a sequence
of $k$ branches can double $k$ times, which verifiers avoid with auxiliary variables, much like Tseitin in lesson 1).
:::
:::

:::exercise [hard] Total correctness with variants
Extend the VC generator to total correctness. Loops are now `("while", b, inv, variant, body)`. For each loop emit four
VCs: preservation, exit, **bounded** ($I \land b \to V \ge 0$) and **decrease**
($I \land b \land V = v_0 \to \mathrm{wp}(\mathit{body}, V < v_0)$). The fresh variable must not clash with program
variables: use `v0_1`, `v0_2`, ... for successive loops. Return the list of all VCs, top-level one first.

```python starter
import ast, copy

def subst(formula, var, e):
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))

def vcg_total(pre, prog, post):
    pass
```

```python tests
import itertools
def valid(vc, R=5):
    names = sorted({n.id for n in ast.walk(ast.parse(vc, mode="eval")) if isinstance(n, ast.Name)})
    code = compile(vc, "<vc>", "eval")
    return all(eval(code, {}, dict(zip(names, v))) for v in itertools.product(range(-R, R + 1), repeat=len(names)))
body = ("seq", ("assign", "r", "r - y"), ("assign", "q", "q + 1"))
def div(inv, var): return ("seq", ("assign", "q", "0"), ("assign", "r", "x"), ("while", "r >= y", inv, var, body))
pre, post = "x >= 0 and y > 0", "x == q * y + r and 0 <= r < y"
vcs = vcg_total(pre, div("x == q * y + r and r >= 0 and y > 0", "r"), post)
assert len(vcs) == 5 and all(valid(v) for v in vcs), [v for v in vcs if not valid(v)]
vcs = vcg_total(pre, div("x == q * y + r and r >= 0", "r"), post)
assert not all(valid(v) for v in vcs), "without y > 0 in the invariant, the decrease VC must fail"
vcs = vcg_total(pre, div("x == q * y + r and r >= 0 and y > 0", "q"), post)
assert not all(valid(v) for v in vcs), "q increases, so it is not a variant"
countdown = ("while", "x != 0", "x >= 0 and x % 2 == 0", "x", ("assign", "x", "x - 2"))
assert all(valid(v) for v in vcg_total("x >= 0 and x % 2 == 0", countdown, "x == 0"))
assert not all(valid(v) for v in vcg_total("x >= 0", ("while", "x != 0", "True", "x", ("assign", "x", "x - 2")), "x == 0"))
```

:::hint
Keep a counter for fresh names. For the decrease VC, compute `wp(body, f"({V}) < {v0}")`; this call may itself emit
VCs for inner loops, which is fine. The test with the variant `q` fails the decrease VC; the test without `y > 0` fails
because $y \le 0$ lets $r$ stay the same or grow.
:::

:::solution
```python
import ast, copy

def subst(formula, var, e):
    replacement = ast.parse(e, mode="eval").body
    class Replace(ast.NodeTransformer):
        def visit_Name(self, node):
            return copy.deepcopy(replacement) if node.id == var else node
    return ast.unparse(Replace().visit(ast.parse(formula, mode="eval")))

def vcg_total(pre, prog, post):
    side, counter = [], [0]
    def wp(c, Q):
        op = c[0]
        if op == "skip": return Q
        if op == "assign": return subst(Q, c[1], c[2])
        if op == "seq":
            for s in reversed(c[1:]): Q = wp(s, Q)
            return Q
        if op == "if":
            b, w1, w2 = c[1], wp(c[2], Q), wp(c[3], Q)
            return f"((not ({b})) or ({w1})) and (({b}) or ({w2}))"
        if op == "while":
            _, b, inv, V, body = c
            counter[0] += 1
            v0 = f"v0_{counter[0]}"
            side.append(f"(not (({inv}) and ({b}))) or ({wp(body, inv)})")
            side.append(f"(not (({inv}) and not ({b}))) or ({Q})")
            side.append(f"(not (({inv}) and ({b}))) or (({V}) >= 0)")
            side.append(f"(not (({inv}) and ({b}) and ({V}) == {v0})) or ({wp(body, f'({V}) < {v0}')})")
            return inv
        raise ValueError(op)
    top = wp(prog, post)
    return [f"(not ({pre})) or ({top})"] + side
```
The fresh $v_0$ is a **logical** (ghost) variable: no program statement assigns it, so substitution passes through it,
and it remembers the variant's value at the start of the iteration. The countdown loop shows why variants need an
invariant: $x$ is a variant only if $x$ stays non-negative and even, so that $x \ne 0$ implies $x \ge 2$; with the
invariant `True`, the bounded VC fails at negative $x$, matching the fact that the loop really does run for ever from
odd starting values.
:::
:::

:::exercise [hard] Fast exponentiation, verified
Find an invariant `INV` and a variant `VAR` (Python expression strings) proving total correctness of
square-and-multiply exponentiation:

```text
[ n >= 0 ]
r := 1; b := x; e := n;
while e > 0  invariant INV  decreases VAR  do
    if e % 2 == 1 then r := r * b else skip;
    b := b * b;
    e := e // 2
[ r == x ** n ]
```

The tests run a total-correctness VC generator and check every VC on all small integers. Put bounds such as
`n >= 0 and e >= 0` before any `**` so that Python never raises a negative power of zero.

```python starter
INV = "True"
VAR = "e"
```

```python tests
import ast, copy, itertools
def subst(f, var, e):
    rep = ast.parse(e, mode="eval").body
    class R(ast.NodeTransformer):
        def visit_Name(self, node): return copy.deepcopy(rep) if node.id == var else node
    return ast.unparse(R().visit(ast.parse(f, mode="eval")))
def wp(c, Q, side):
    op = c[0]
    if op == "skip": return Q
    if op == "assign": return subst(Q, c[1], c[2])
    if op == "seq":
        for s in reversed(c[1:]): Q = wp(s, Q, side)
        return Q
    if op == "if":
        return f"((not ({c[1]})) or ({wp(c[2], Q, side)})) and (({c[1]}) or ({wp(c[3], Q, side)}))"
    if op == "while":
        _, b, inv, V, body = c
        side.append(f"(not (({inv}) and ({b}))) or ({wp(body, inv, side)})")
        side.append(f"(not (({inv}) and not ({b}))) or ({Q})")
        side.append(f"(not (({inv}) and ({b}))) or (({V}) >= 0)")
        side.append(f"(not (({inv}) and ({b}) and ({V}) == v0_)) or ({wp(body, f'({V}) < v0_', side)})")
        return inv
body = ("seq", ("if", "e % 2 == 1", ("assign", "r", "r * b"), ("skip",)),
        ("assign", "b", "b * b"), ("assign", "e", "e // 2"))
prog = ("seq", ("assign", "r", "1"), ("assign", "b", "x"), ("assign", "e", "n"), ("while", "e > 0", INV, VAR, body))
side = []
vcs = [f"(not (n >= 0)) or ({wp(prog, 'r == x ** n', side)})"] + side
for vc in vcs:
    names = sorted({m.id for m in ast.walk(ast.parse(vc, mode="eval")) if isinstance(m, ast.Name)})
    code = compile(vc, "<vc>", "eval")
    for vals in itertools.product(range(-4, 5), repeat=len(names)):
        env = dict(zip(names, vals))
        try:
            ok = eval(code, {}, env)
        except ZeroDivisionError:
            ok = False
        assert ok, f"VC fails at {env}: {vc[:120]}..."
```

:::hint
The loop keeps the **product** $r \cdot b^e$ constant, equal to $x^n$. Check the two cases: if $e$ is odd,
$r b \cdot (b^2)^{\lfloor e/2 \rfloor} = r \cdot b^{e}$; if even, $r \cdot (b^2)^{e/2} = r b^e$. Add the bounds you need
to keep the powers well defined.
:::

:::solution
```python
INV = "n >= 0 and e >= 0 and r * b ** e == x ** n"
VAR = "e"
```
**Invariant.** Initially $r = 1, b = x, e = n$, so $r b^e = x^n$. In an iteration with $e$ odd, the new values are
$r' = rb$, $b' = b^2$, $e' = (e - 1)/2$, and $r' b'^{e'} = r b \cdot b^{e - 1} = r b^e$. With $e$ even, $r' = r$ and
$r b^{2 \cdot e/2} = r b^e$. At exit, $e \ge 0$ and $\lnot(e > 0)$ give $e = 0$, so $r = r \cdot b^0 = x^n$.

**Variant.** Under the guard $e > 0$, $e \ge 0$, and $\lfloor e/2 \rfloor < e$. The loop runs about $\log_2 n$ times,
which is the point of the algorithm. The conjunct $n \ge 0$ is a frame fact the exit VC needs: without it, a state with
negative $n$ satisfies the rest of the invariant vacuously in Python's evaluation order and breaks the harness. This
invariant has a typical shape: an expression combining the loop's variables stays equal to the final answer, and the
loop shrinks the part still to be done.
:::
:::

:::summary
- A **Hoare triple** $\{P\}\ C\ \{Q\}$ claims partial correctness; $[P]\ C\ [Q]$ adds termination. Hoare logic's rules
  (Skip, backwards **Assign**, Seq, If, **While** with an invariant, Consequence) are **sound** and **relatively
  complete**.
- The **weakest precondition** $\mathrm{wp}(C, Q)$ is computed backwards by substitution; for loop-free code,
  $\{P\}\ C\ \{Q\}$ holds iff $P \to \mathrm{wp}(C, Q)$ is valid.
- Loops need annotated **invariants**. A **VC generator** produces the top-level VC plus **preservation** and **exit**
  VCs for each loop; valid VCs imply correctness, and a failing VC means a bug or a too-weak invariant.
- **Total correctness** adds a **variant**: non-negative under the guard and strictly decreasing, with a ghost variable
  for its old value. Invariants must carry every fact the proof needs, including unchanged ones.
- Verifiers such as **Dafny** generate VCs and discharge them with SMT; contracts make verification **modular**;
  **separation logic** and its **frame rule** handle pointers and aliasing.
:::
