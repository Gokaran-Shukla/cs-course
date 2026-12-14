---
title: "Propositions and truth tables"
minutes: 60
objectives:
  - "Decide whether a sentence is a proposition and give its truth value"
  - "Build truth tables for formulas with not, and, or, implication and if-and-only-if, by hand and with Python"
  - "Write the converse, inverse and contrapositive of an implication and say which are equivalent"
  - "Prove two formulas equivalent with a truth table or with the laws of logic, including De Morgan's laws"
---

A programmer wants to block a page for anyone who is not a logged-in administrator. They write
`if not logged_in and not is_admin: block()`. Their colleague writes
`if not (logged_in and is_admin): block()`. Both look sensible. One of them lets a logged-in
ordinary user straight through to the admin page. Which one, and how could you have *known*
without waiting for the bug report? This lesson gives you the tool that answers questions like
this with certainty: **propositional logic**, the mathematics of true and false. It is the
first piece of the language in which every proof, every `if` statement and every
digital circuit is written.

## Propositions: sentences that are true or false

A **proposition** is a statement that is either true or false, but not both. Its
**truth value** is *true* (T) or *false* (F).

| Sentence | Proposition? | Truth value |
|---|---|---|
| "7 is a prime number." | yes | T |
| "$2 + 2 = 5$." | yes | F |
| "Riyadh is the capital of Saudi Arabia." | yes | T |
| "Every even number greater than 2 is the sum of two primes." | yes | unknown to anyone today, but it *is* one or the other |
| "Is it raining?" | no: a question | |
| "Close the door." | no: a command | |
| "$x > 3$." | no: its truth depends on $x$ | |
| "This sentence is false." | no: it cannot consistently be either | |

Two rows deserve a comment. Goldbach's statement (the fourth row) is a proposition even though
nobody knows its truth value: what matters is that it *has* one. The sentence "$x > 3$" is not
a proposition, because until you say what $x$ is, it has no truth value. Sentences like that,
with a variable in them, are called *predicates*, and they are the subject of the next lesson.

We name propositions with letters such as $p$, $q$ and $r$, called **propositional variables**.
In Python, truth values are the two values of type `bool`: `True` and `False`.

```python run
p = 7 > 5          # a proposition about numbers: True
q = 2 + 2 == 5     # False
r = "a" in "cat"   # True
print(p, q, r)
print(type(p))
```

Every comparison in Python produces a `bool`, which is why `if` statements work: an `if`
runs its block exactly when a proposition is true.

## Connectives and truth tables

Simple propositions combine into **compound propositions** using **logical connectives**.
The four you will use constantly:

| Name | Symbol | Read as | Python | True exactly when |
|---|---|---|---|---|
| **negation** | $\neg p$ | "not $p$" | `not p` | $p$ is false |
| **conjunction** | $p \land q$ | "$p$ and $q$" | `p and q` | both are true |
| **disjunction** | $p \lor q$ | "$p$ or $q$" | `p or q` | at least one is true |
| **exclusive or** | $p \oplus q$ | "$p$ xor $q$" | `p != q` | exactly one is true |

A **truth table** lists every possible combination of truth values for the variables and the
resulting value of the formula. With $n$ variables there are $2^n$ rows, because each variable
independently takes one of 2 values. Here are the tables for the connectives above:

| $p$ | $q$ | $\neg p$ | $p \land q$ | $p \lor q$ | $p \oplus q$ |
|---|---|---|---|---|---|
| T | T | F | T | T | F |
| T | F | F | F | T | T |
| F | T | T | F | T | T |
| F | F | T | F | F | F |

Notice that mathematical "or" is **inclusive**: $p \lor q$ is true when both are true. English
is ambiguous here ("tea or coffee?" usually means one, not both), which is exactly why
mathematics fixes one meaning.

Writing tables by hand is good practice, but a computer never makes a slip. The function
`product` from Python's `itertools` module produces every combination of values, which is
exactly the list of rows:

```python run
from itertools import product

def show_table(names, formula):
    """Print the truth table of formula, a function of len(names) booleans."""
    print(" ".join(names), "| result")
    for values in product([True, False], repeat=len(names)):
        row = " ".join("T" if v else "F" for v in values)
        print(row, "|", "T" if formula(*values) else "F")

print("p and (q or not r)")
show_table(["p", "q", "r"], lambda p, q, r: p and (q or not r))
```

The `lambda p, q, r: ...` is a small anonymous function: it takes three truth values and
returns the formula's value. Change the formula and run it again; try `p != q` or
`not (p and q)`.

:::note Order of operations
In both maths and Python, $\neg$ binds tightest, then $\land$, then $\lor$. So
$\neg p \land q \lor r$ means $((\neg p) \land q) \lor r$. When in doubt, use brackets:
they cost nothing and prevent misreading.
:::

## Implication: "if $p$ then $q$"

The most important connective in mathematics is the **implication** $p \to q$, read
"if $p$ then $q$" or "$p$ implies $q$". Here $p$ is the **hypothesis** (or premise) and $q$ the
**conclusion**. Its truth table surprises most people at first:

| $p$ | $q$ | $p \to q$ |
|---|---|---|
| T | T | T |
| T | F | **F** |
| F | T | T |
| F | F | T |

The only way to break an implication is to have the hypothesis true and the conclusion false.
Think of it as a promise. A teacher says: "If you score above 90, you get an A."

* You score above 90 and get an A: the promise was kept (T).
* You score above 90 and do *not* get an A: the promise was broken (F).
* You score below 90: the promise says nothing about you, whatever grade you get. The teacher
  did not lie, so the implication counts as true.

An implication with a false hypothesis is called **vacuously true**. This is not a trick:
it is what makes statements like "every element of the empty list is positive" true, and you
will lean on it in every proof you write.

Python has no `->` operator, but the table above is exactly the table of $\neg p \lor q$:

```python run
from itertools import product

def implies(p, q):
    return (not p) or q

for p, q in product([True, False], repeat=2):
    print(p, q, "->", implies(p, q))
```

### The many ways to say it

All of these mean $p \to q$:

* if $p$, then $q$; $\;q$ if $p$; $\;q$ whenever $p$
* $p$ only if $q$
* $p$ is **sufficient** for $q$; $\;q$ is **necessary** for $p$
* $q$ unless $\neg p$

"Only if" trips everyone up. "You may board only if you have a ticket" means
*board → ticket*: boarding without a ticket is what breaks the rule. Having a ticket does not
guarantee boarding.

The **biconditional** $p \leftrightarrow q$, "$p$ if and only if $q$" (often written "iff"), is
true when $p$ and $q$ have the same value. It means $(p \to q) \land (q \to p)$. In Python it is
`p == q` for booleans.

### Converse, inverse and contrapositive

From an implication $p \to q$ you can form three related statements:

| Name | Form | Example ("if it is raining, the ground is wet") |
|---|---|---|
| original | $p \to q$ | if it is raining, the ground is wet |
| **converse** | $q \to p$ | if the ground is wet, it is raining |
| **inverse** | $\neg p \to \neg q$ | if it is not raining, the ground is not wet |
| **contrapositive** | $\neg q \to \neg p$ | if the ground is not wet, it is not raining |

The original and the contrapositive always have the same truth value. The converse and the
inverse can fail when the original holds (the ground could be wet because someone watered the
garden). Let the computer confirm this on every row:

```python run
from itertools import product

def implies(p, q):
    return (not p) or q

print("p     q     | orig  conv  inv   contra")
for p, q in product([True, False], repeat=2):
    orig = implies(p, q)
    conv = implies(q, p)
    inv = implies(not p, not q)
    contra = implies(not q, not p)
    print(f"{p!s:5} {q!s:5} | {orig!s:5} {conv!s:5} {inv!s:5} {contra!s:5}")
```

The `orig` and `contra` columns agree on every row; so do `conv` and `inv` (the inverse is the
contrapositive of the converse). In lesson 5 you will turn this into a proof technique:
to prove $p \to q$ you may prove $\neg q \to \neg p$ instead.

## Equivalence, tautologies and the laws of logic

Two formulas are **logically equivalent**, written $A \equiv B$, if they have the same truth
value in every row of the truth table. A **tautology** is a formula that is true in every row;
a **contradiction** is false in every row. So $A \equiv B$ exactly when $A \leftrightarrow B$
is a tautology.

Because the number of rows is finite, a computer can *decide* equivalence by checking them
all. The built-in `all` returns `True` when every item it is given is true:

```python run
from itertools import product

def equivalent(f, g, n):
    """True if formulas f and g (functions of n booleans) agree on all 2**n rows."""
    return all(f(*v) == g(*v) for v in product([True, False], repeat=n))

def is_tautology(f, n):
    return all(f(*v) for v in product([True, False], repeat=n))

# De Morgan's laws
print(equivalent(lambda p, q: not (p and q), lambda p, q: (not p) or (not q), 2))
print(equivalent(lambda p, q: not (p or q),  lambda p, q: (not p) and (not q), 2))
# A tempting but wrong "law"
print(equivalent(lambda p, q: not (p and q), lambda p, q: (not p) and (not q), 2))
# Law of excluded middle: p or not p
print(is_tautology(lambda p: p or not p, 1))
```

Here are the laws you will use most. Each one can be checked by a truth table.

| Law | Equivalence |
|---|---|
| double negation | $\neg\neg p \equiv p$ |
| commutative | $p \land q \equiv q \land p$, $\quad p \lor q \equiv q \lor p$ |
| associative | $(p \land q) \land r \equiv p \land (q \land r)$, and the same for $\lor$ |
| distributive | $p \land (q \lor r) \equiv (p \land q) \lor (p \land r)$ |
| distributive | $p \lor (q \land r) \equiv (p \lor q) \land (p \lor r)$ |
| **De Morgan** | $\neg(p \land q) \equiv \neg p \lor \neg q$ |
| **De Morgan** | $\neg(p \lor q) \equiv \neg p \land \neg q$ |
| implication | $p \to q \equiv \neg p \lor q$ |
| contrapositive | $p \to q \equiv \neg q \to \neg p$ |
| negated implication | $\neg(p \to q) \equiv p \land \neg q$ |
| absorption | $p \lor (p \land q) \equiv p$, $\quad p \land (p \lor q) \equiv p$ |
| excluded middle / non-contradiction | $p \lor \neg p \equiv \text{T}$, $\quad p \land \neg p \equiv \text{F}$ |

**De Morgan's laws** say: to negate an "and", negate each part and switch to "or"; to negate an
"or", negate each part and switch to "and". "Not (tall and rich)" means "short or poor", not
"short and poor".

:::theorem Equivalence by algebra
Once some laws are known, you can prove new equivalences by rewriting, one law per step, like
simplifying an algebraic expression. Each step replaces a piece of the formula by an
equivalent piece, so the whole formula stays equivalent.
:::

:::example Proving the contrapositive law by algebra
**Problem.** Show that $p \to q \equiv \neg q \to \neg p$ without a truth table.

**Plan.** Rewrite both implications as "or" formulas and compare.

**Solution.**

1. By the implication law, $\neg q \to \neg p \equiv \neg(\neg q) \lor \neg p$.
2. By double negation, this is $q \lor \neg p$.
3. By commutativity, this is $\neg p \lor q$.
4. By the implication law again, $\neg p \lor q \equiv p \to q$.

So $p \to q \equiv \neg q \to \neg p$. $\blacksquare$

**Check.** The Python table in the previous section showed the `orig` and `contra` columns
agree in all four rows, the same conclusion reached a different way.
:::

:::example The biconditional as two implications
**Problem.** Show that $(p \to q) \land (q \to p) \equiv p \leftrightarrow q$ with a truth table,
built by hand and then confirmed by code.

**Plan.** Compute each implication, then their conjunction, and compare with the
biconditional column.

**Solution.**

| $p$ | $q$ | $p \to q$ | $q \to p$ | $(p \to q) \land (q \to p)$ | $p \leftrightarrow q$ |
|---|---|---|---|---|---|
| T | T | T | T | T | T |
| T | F | F | T | F | F |
| F | T | T | F | F | F |
| F | F | T | T | T | T |

1. Row 2: $p$ true, $q$ false, so $p \to q$ is broken: F. The conjunction is F.
2. Row 3: $q \to p$ is broken: F. The conjunction is F.
3. Rows 1 and 4: both implications hold, so the conjunction is T.
4. The last two columns agree in every row, so the formulas are equivalent.

```python run
from itertools import product
imp = lambda a, b: (not a) or b
ok = all((imp(p, q) and imp(q, p)) == (p == q)
         for p, q in product([True, False], repeat=2))
print("Equivalent:", ok)
```

**Check.** This is why mathematicians prove an "if and only if" theorem in two halves: one
proof for each direction.
:::

## Logic inside your programs

Now the opening puzzle. The page must be blocked unless the user is a logged-in administrator,
that is, blocked when $\neg(\text{logged\_in} \land \text{is\_admin})$. By De Morgan, that is
$\neg\text{logged\_in} \lor \neg\text{is\_admin}$. The first programmer wrote
$\neg\text{logged\_in} \land \neg\text{is\_admin}$, which only blocks people who are *neither*.

```python run
from itertools import product

print("logged_in is_admin | colleague (correct) | first version")
for logged_in, is_admin in product([True, False], repeat=2):
    correct = not (logged_in and is_admin)
    buggy = (not logged_in) and (not is_admin)
    flag = "   <-- disagree" if correct != buggy else ""
    print(f"{logged_in!s:9} {is_admin!s:8} | {correct!s:19} | {buggy!s:5}{flag}")
```

Two rows disagree. In the row (`True`, `False`), a logged-in ordinary user is *not* blocked by
the first version: that is the security hole. A four-row truth table found it in a millisecond.

:::example Simplifying a condition
**Problem.** A game shows a warning when `not (health > 0 and not paused)`. Rewrite the
condition without the outer `not`.

**Plan.** Let $h$ be `health > 0` and $s$ be `paused`. The condition is $\neg(h \land \neg s)$.
Apply De Morgan, then double negation.

**Solution.**

1. De Morgan: $\neg(h \land \neg s) \equiv \neg h \lor \neg\neg s$.
2. Double negation: $\equiv \neg h \lor s$.
3. Translate back: `health <= 0 or paused`. (Note that the negation of `health > 0` is
   `health <= 0`, not `health < 0`.)

**Check.**

```python run
ok = all((not (health > 0 and not paused)) == (health <= 0 or paused)
         for health in range(-3, 4) for paused in [True, False])
print("Same behaviour on all tested inputs:", ok)
```

The new condition reads like the rule it implements: "warn when you are dead or the game is
paused."
:::

:::aside Going deeper: satisfiability
A formula is **satisfiable** if *some* row of its truth table makes it true. Checking all $2^n$
rows works for 3 variables, but a formula with 300 variables has $2^{300}$ rows, more than the
number of atoms in the observable universe. Deciding satisfiability quickly in general is the
famous **SAT problem**, the first problem proved NP-complete (Cook, 1971). Whether it can always
be solved in polynomial time is the P versus NP question, one of the great open problems of
mathematics. Despite that, modern "SAT solvers" handle industrial formulas with millions of
variables and are used to verify computer chips. You will meet them again in the theory track.
:::

:::warning Common mistakes
1. **Distributing a negation without switching the connective.** $\neg(p \land q)$ is
   *not* $\neg p \land \neg q$. Switch $\land$ to $\lor$ (De Morgan). Spot it: test the row
   $p = \text{T}, q = \text{F}$.
2. **Treating "or" as exclusive.** In logic $p \lor q$ is true when both are true. If you mean
   "exactly one", write $p \oplus q$.
3. **Confusing an implication with its converse.** "If $n$ is divisible by 4, $n$ is even" is
   true; "if $n$ is even, $n$ is divisible by 4" is false ($n = 6$). Affirming the conclusion
   ("$q$ is true, so $p$ must be") is a classic fallacy.
4. **Thinking a false hypothesis makes $p \to q$ false.** It makes it (vacuously) *true*.
5. **Reading implication as causation.** "If $2+2=4$ then Paris is in France" is a true
   implication though one has nothing to do with the other. Logic only looks at truth values.
6. **Negating a comparison wrongly.** The negation of $x > 0$ is $x \le 0$, not $x < 0$.
7. **Python's `and`/`or` return an operand, not always a `bool`.** `0 or "hi"` gives `"hi"`.
   In conditions this behaves correctly, but print `bool(...)` if you need `True`/`False`.
:::

:::quiz Quick check
- q: |
    When is $p \to q$ false?
  options:
    - 'When $p$ is false and $q$ is true'
    - 'When $p$ is true and $q$ is false'
    - 'When both are false'
    - 'When $p$ and $q$ have different values'
  answer: B
  solution: |
    1. An implication is a promise "if $p$ then $q$"; it is broken only when $p$ happens and $q$ does not.
    2. So it is false exactly when $p$ is true and $q$ is false: **B**.
    3. A and C have a false hypothesis, so the implication is vacuously true. D describes $p \oplus q$, which includes the true row of A.
- q: |
    Which formula is equivalent to $\neg(p \lor q)$?
  options:
    - '$\neg p \lor \neg q$'
    - '$\neg p \land \neg q$'
    - '$p \land q$'
    - '$\neg p \lor q$'
  answer: B
  solution: |
    1. De Morgan: to negate an "or", negate each part and change $\lor$ to $\land$.
    2. So $\neg(p \lor q) \equiv \neg p \land \neg q$: **B**.
    3. A is the negation of $p \land q$ instead. C and D are unrelated: in the row $p = q = \text{F}$, $\neg(p \lor q)$ is T but C is F, and in the row $p=\text{F}, q=\text{T}$ it is F but D is T.
- q: |
    Which of these are logically equivalent to $p \to q$? Select all that apply.
  type: multi
  options:
    - '$\neg q \to \neg p$'
    - '$q \to p$'
    - '$\neg p \lor q$'
    - '$\neg p \to \neg q$'
  answer: [A, C]
  solution: |
    1. A is the contrapositive, which always has the same truth value as the original.
    2. C is the implication law: $p \to q \equiv \neg p \lor q$.
    3. B is the converse and D is the inverse. In the row $p = \text{F}, q = \text{T}$, $p \to q$ is T but $q \to p$ is F and $\neg p \to \neg q$ is F. So they are not equivalent.
    4. The correct set is **A and C**.
- q: |
    A truth table for a formula with 5 variables has how many rows?
  options: ["10", "25", "32", "120"]
  answer: C
  solution: |
    1. Each variable is T or F independently: 2 choices.
    2. Five independent choices give $2 \times 2 \times 2 \times 2 \times 2 = 2^5 = 32$ rows: **C**.
    3. 10 would be $2 \times 5$ (adding instead of multiplying), 25 is $5^2$ (exponent and base swapped) and 120 is $5!$ (counting orderings, which do not matter here).
:::

## Exercises

:::exercise [easy] Proposition or not?
For each sentence, say whether it is a proposition. If it is, give its truth value (or say why
it has one even if you do not know it).

1. "$17$ is divisible by $3$."
2. "Please submit your homework by Friday."
3. "$x^2 \ge 0$ for every real number $x$."
4. "$y + 1 = 4$."
5. "There are infinitely many pairs of primes that differ by 2."

:::solution
1. A proposition, **false**: $17 = 3 \times 5 + 2$.
2. Not a proposition: it is a request, neither true nor false.
3. A proposition, **true**. The variable $x$ is *bound* by "for every", so the sentence as a
   whole has a truth value. (Lesson 2 makes this precise.)
4. Not a proposition: $y$ is a free variable, so it is true for $y = 3$ and false otherwise.
5. A proposition: this is the twin prime conjecture. Nobody knows its truth value, but it is
   definitely either true or false, which is all a proposition needs.
:::
:::

:::exercise [easy] Implication and if-and-only-if in Python
Write `implies(p, q)` returning the truth value of $p \to q$, and `iff(p, q)` returning the
truth value of $p \leftrightarrow q$. Both must return a `bool`.

```python starter
def implies(p, q):
    # your code here
    pass

def iff(p, q):
    # your code here
    pass
```
```python tests
from itertools import product
expected_imp = {(True, True): True, (True, False): False, (False, True): True, (False, False): True}
for p, q in product([True, False], repeat=2):
    assert implies(p, q) is expected_imp[(p, q)], f"implies({p}, {q}) should be {expected_imp[(p, q)]}"
    assert iff(p, q) is (p == q), f"iff({p}, {q}) should be {p == q}"
print("All tests passed")
```

:::hint
Use the implication law $p \to q \equiv \neg p \lor q$. For "iff", the two sides must have the
same value.
:::

:::solution
```python
def implies(p, q):
    return (not p) or q

def iff(p, q):
    return p == q
```
`(not p) or q` matches the implication table row by row: it is false only when `not p` is
false (so $p$ is true) and $q$ is false. For booleans, `p == q` is true exactly when both have
the same value, which is the definition of the biconditional. Both expressions return a `bool`
because their inputs are bools.
:::
:::

:::exercise [medium] An equivalence checker
Write `are_equivalent(f, g, n)` that returns `True` if the formulas `f` and `g` (functions
taking `n` booleans) are logically equivalent, and `is_tautology(f, n)` that returns `True` if
`f` is true in every row.

```python starter
from itertools import product

def are_equivalent(f, g, n):
    pass

def is_tautology(f, n):
    pass
```
```python tests
assert are_equivalent(lambda p, q: not (p and q), lambda p, q: (not p) or (not q), 2), "De Morgan should hold"
assert not are_equivalent(lambda p, q: not (p and q), lambda p, q: (not p) and (not q), 2), "the false 'law' should fail"
assert are_equivalent(lambda p, q, r: p and (q or r), lambda p, q, r: (p and q) or (p and r), 3), "distributive law"
assert is_tautology(lambda p: p or not p, 1), "excluded middle is a tautology"
assert not is_tautology(lambda p, q: p or q, 2), "p or q is not a tautology"
assert is_tautology(lambda p, q: (not (p and ((not p) or q))) or q, 2), "modus ponens is a tautology"
print("All tests passed")
```

:::hint
Loop over `product([True, False], repeat=n)` and unpack each row with `f(*row)`. `all(...)`
does the "every row" part for you.
:::

:::solution
```python
from itertools import product

def are_equivalent(f, g, n):
    return all(f(*row) == g(*row) for row in product([True, False], repeat=n))

def is_tautology(f, n):
    return all(f(*row) for row in product([True, False], repeat=n))
```
`product([True, False], repeat=n)` yields all $2^n$ rows. Two formulas are equivalent when they
agree on every row, which is exactly what `all(... == ...)` tests. The last test is the formula
$(p \land (p \to q)) \to q$, the rule *modus ponens* ("if $p$, and $p$ implies $q$, then $q$")
that every direct proof in lesson 4 uses; your checker confirms it can never fail.
:::
:::

:::exercise [medium] Negating an implication
Prove that $\neg(p \to q) \equiv p \land \neg q$ in two ways: (a) with a truth table, and
(b) with the laws of logic. Then use the result to write the negation of "If it is Friday, the
shop is open" in plain English.

:::hint
For (b): start by replacing $p \to q$ with an "or" formula, then use De Morgan.
:::

:::solution
**(a) Truth table.**

| $p$ | $q$ | $p \to q$ | $\neg(p \to q)$ | $\neg q$ | $p \land \neg q$ |
|---|---|---|---|---|---|
| T | T | T | F | F | F |
| T | F | F | T | T | T |
| F | T | T | F | F | F |
| F | F | T | F | T | F |

The columns for $\neg(p \to q)$ and $p \land \neg q$ agree in every row, so the formulas are
equivalent.

**(b) Laws.**

1. $\neg(p \to q) \equiv \neg(\neg p \lor q)$ by the implication law.
2. $\equiv \neg\neg p \land \neg q$ by De Morgan.
3. $\equiv p \land \neg q$ by double negation. $\blacksquare$

**English.** The negation is "It is Friday **and** the shop is not open." Note that the negation
of an "if" statement is *not* another "if" statement: to show the promise is broken you need an
actual Friday with a closed shop. This is exactly what a counterexample is (lesson 4).
:::
:::

:::exercise [medium] Converse, inverse, contrapositive
For the statement "If a number is divisible by 6, then it is divisible by 3", write the converse,
the inverse and the contrapositive. Say which of the four statements are true for whole numbers,
giving a counterexample for each false one.

:::solution
Let $p$ = "$n$ is divisible by 6" and $q$ = "$n$ is divisible by 3".

* **Original** ($p \to q$): if $n$ is divisible by 6 then it is divisible by 3. **True**, since
  $n = 6k = 3(2k)$.
* **Converse** ($q \to p$): if $n$ is divisible by 3 then it is divisible by 6. **False**:
  $n = 3$ is divisible by 3 but not by 6.
* **Inverse** ($\neg p \to \neg q$): if $n$ is not divisible by 6 then it is not divisible by 3.
  **False**: $n = 3$ again (not divisible by 6, yet divisible by 3).
* **Contrapositive** ($\neg q \to \neg p$): if $n$ is not divisible by 3 then it is not divisible
  by 6. **True**, because it is equivalent to the original.

The same number, 3, refutes both the converse and the inverse. That is no accident: the inverse
is the contrapositive of the converse, so they are equivalent and are always true or false
together.
:::
:::

:::exercise [hard] Build everything from NAND
The connective **NAND** is $p \uparrow q \equiv \neg(p \land q)$. Remarkably, every connective
can be built from NAND alone; this is why chip designers can build a whole processor from one
kind of gate. Using only the given `nand` function (no `not`, `and`, `or`, `==` or `!=`),
write `NOT(p)`, `AND(p, q)`, `OR(p, q)` and `IMPLIES(p, q)`.

```python starter
def nand(p, q):
    return not (p and q)

def NOT(p):
    pass

def AND(p, q):
    pass

def OR(p, q):
    pass

def IMPLIES(p, q):
    pass
```
```python tests
from itertools import product
for p in [True, False]:
    assert NOT(p) == (not p), f"NOT({p}) is wrong"
for p, q in product([True, False], repeat=2):
    assert AND(p, q) == (p and q), f"AND({p}, {q}) is wrong"
    assert OR(p, q) == (p or q), f"OR({p}, {q}) is wrong"
    assert IMPLIES(p, q) == ((not p) or q), f"IMPLIES({p}, {q}) is wrong"
print("All tests passed")
```

:::hint
$\neg p \equiv \neg(p \land p)$. Then AND is "not NAND". For OR, use De Morgan:
$p \lor q \equiv \neg(\neg p \land \neg q)$. For implication, $p \to q \equiv \neg(p \land \neg q)$.
:::

:::solution
```python
def nand(p, q):
    return not (p and q)

def NOT(p):
    return nand(p, p)

def AND(p, q):
    return NOT(nand(p, q))

def OR(p, q):
    return nand(NOT(p), NOT(q))

def IMPLIES(p, q):
    return nand(p, NOT(q))
```
Why each works:

1. $p \land p \equiv p$, so $\neg(p \land p) \equiv \neg p$.
2. NAND is the negation of AND, so negating it again gives AND (double negation).
3. By De Morgan, $\neg(\neg p \land \neg q) \equiv \neg\neg p \lor \neg\neg q \equiv p \lor q$, and
   $\neg(\neg p \land \neg q)$ is exactly `nand(NOT(p), NOT(q))`.
4. $p \to q \equiv \neg(p \land \neg q)$ (the negated-implication law from the previous exercise,
   negated on both sides), which is `nand(p, NOT(q))`.

Because $\neg$, $\land$ and $\lor$ can express every truth table (read off the true rows and
join them with $\lor$), NAND alone can express every truth table. Logicians call such a set of
connectives **functionally complete**.
:::
:::

:::exercise [hard] Exporting a hypothesis
Prove, using the laws of logic (no truth table), that
$$p \to (q \to r) \;\equiv\; (p \land q) \to r.$$
Then explain in one sentence why this means "if $p$, then if $q$ then $r$" can be proved by
assuming both $p$ and $q$ at once. Finally, confirm the equivalence with your `are_equivalent`
idea in Python.

:::hint
Turn every $\to$ into $\lor$ with the implication law, use associativity, and then De Morgan
in reverse.
:::

:::solution
1. $p \to (q \to r) \equiv \neg p \lor (q \to r)$ (implication law on the outer arrow).
2. $\equiv \neg p \lor (\neg q \lor r)$ (implication law on the inner arrow).
3. $\equiv (\neg p \lor \neg q) \lor r$ (associativity of $\lor$).
4. $\equiv \neg(p \land q) \lor r$ (De Morgan, read right to left).
5. $\equiv (p \land q) \to r$ (implication law, read right to left). $\blacksquare$

So, to prove "if $p$, then (if $q$ then $r$)", it is enough to assume $p$ and $q$ together and
derive $r$; mathematicians do this without comment every time a theorem has two hypotheses.

```python
from itertools import product
imp = lambda a, b: (not a) or b
print(all(imp(p, imp(q, r)) == imp(p and q, r)
          for p, q, r in product([True, False], repeat=3)))   # True
```
:::
:::

:::exercise [hard] Knights and knaves
On an island, **knights** always tell the truth and **knaves** always lie. You meet A, B and C.

* A says: "B and C are both knaves."
* B says: "Exactly one of A and C is a knight."
* C says: "B is a knight."

Write `solve()` that tries all $2^3$ possibilities and returns a list of every consistent
assignment, as tuples `(a, b, c)` where `True` means knight. A person is consistent when they
are a knight exactly if their statement is true.

```python starter
from itertools import product

def solve():
    solutions = []
    # try every assignment of knight (True) / knave (False)
    return solutions

print(solve())
```
```python tests
sols = solve()
assert isinstance(sols, list), "solve() should return a list"
assert len(sols) == 1, f"the puzzle has exactly one solution, got {sols}"
assert tuple(sols[0]) == (False, True, True), f"wrong solution {sols[0]}"
print("All tests passed")
```

:::hint
For each `(a, b, c)`, compute what each person *said* as a boolean, for example
`said_a = (not b) and (not c)`. The assignment is consistent when `a == said_a` and
`b == said_b` and `c == said_c`. "Exactly one of A and C" is `a != c`.
:::

:::solution
```python
from itertools import product

def solve():
    solutions = []
    for a, b, c in product([True, False], repeat=3):
        said_a = (not b) and (not c)   # "B and C are both knaves"
        said_b = (a != c)              # "exactly one of A and C is a knight"
        said_c = b                     # "B is a knight"
        if a == said_a and b == said_b and c == said_c:
            solutions.append((a, b, c))
    return solutions

print(solve())   # [(False, True, True)]
```
The key step is the biconditional: a person is a knight **if and only if** their statement is
true, which is `a == said_a`. Checking all 8 rows finds one consistent world: **A is a knave,
B and C are knights**. Check by hand: A lies, and indeed B and C are not both knaves. B tells the
truth: of A (knave) and C (knight), exactly one is a knight. C tells the truth: B is a knight.
:::
:::

:::summary
- A **proposition** is a statement with a definite truth value, true or false. Sentences with free variables, questions and commands are not propositions.
- The connectives $\neg, \land, \lor, \oplus$ correspond to `not`, `and`, `or`, `!=` in Python. Mathematical "or" is inclusive.
- A **truth table** lists all $2^n$ rows for $n$ variables; `itertools.product([True, False], repeat=n)` generates them.
- $p \to q$ is false only when $p$ is true and $q$ is false; it is equivalent to $\neg p \lor q$. With a false hypothesis it is **vacuously true**.
- An implication is equivalent to its **contrapositive** $\neg q \to \neg p$, but not to its **converse** $q \to p$ or **inverse** $\neg p \to \neg q$.
- Two formulas are **equivalent** if they agree on every row; prove it with a truth table, with code using `all`, or by rewriting with laws.
- **De Morgan's laws**: $\neg(p \land q) \equiv \neg p \lor \neg q$ and $\neg(p \lor q) \equiv \neg p \land \neg q$. They fix real bugs in `if` conditions.
:::
