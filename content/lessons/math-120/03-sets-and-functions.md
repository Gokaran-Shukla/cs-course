---
title: "Sets and functions"
minutes: 70
objectives:
  - "Describe sets in roster and set-builder notation and translate both into Python"
  - "Compute unions, intersections, differences, complements, Cartesian products and power sets"
  - "Prove set identities by element-chasing and double inclusion"
  - "Decide and prove whether a function is injective, surjective or bijective"
  - "Count finite sets with the sum, product and inclusion-exclusion rules"
---

Two events at your university each kept a list of registered email addresses: 412 people
signed up for the coding workshop and 305 for the robotics talk. The organisers want to know
who came to *both*, who came to *exactly one*, and how many different people they reached
altogether. A database answers these questions in milliseconds, and the operations it uses
(union, intersection, difference) were invented by mathematicians long before computers. The
same language also describes **functions**: a password hash maps every file to a short code,
and whether two different files can get the same code is precisely the question "is this
function injective?". Sets and functions are the nouns and verbs of all of mathematics, and of
computer science too.

## Sets and how to describe them

A **set** is an unordered collection of distinct objects, called its **elements** (or members).
We write $x \in A$ for "$x$ is an element of $A$" and $x \notin A$ for "$x$ is not".

There are two standard ways to describe a set.

* **Roster notation** lists the elements between braces: $A = \{2, 3, 5, 7\}$.
* **Set-builder notation** describes the elements by a property:
  $$E = \{\, n \in \mathbb{Z} : n = 2k \text{ for some } k \in \mathbb{Z} \,\}$$
  read "the set of integers $n$ such that $n = 2k$ for some integer $k$", that is, the even
  integers. The colon (some books use a bar $\mid$) means "such that".

Two sets are **equal** when they have exactly the same elements. Order and repetition do not
matter: $\{1, 2, 3\} = \{3, 1, 2\} = \{1, 1, 2, 3\}$. The **empty set** $\varnothing = \{\}$ has no
elements at all.

$A$ is a **subset** of $B$, written $A \subseteq B$, if every element of $A$ is also an element of
$B$. In the language of lesson 2:
$$A \subseteq B \quad\text{means}\quad \forall x\, (x \in A \to x \in B).$$
If moreover $A \ne B$, then $A$ is a **proper subset**, $A \subsetneq B$. Two facts follow straight
from the definition: $\varnothing \subseteq A$ for every set $A$ (vacuously: $\varnothing$ has no
element that could fail), and $A = B$ exactly when $A \subseteq B$ and $B \subseteq A$.

Python has sets built in, and its **set comprehension** is set-builder notation in disguise:

$$\{\, n^2 : n \in \{0, \dots, 9\},\ n \text{ odd} \,\} \qquad\longleftrightarrow\qquad \texttt{\{n**2 for n in range(10) if n \% 2 == 1\}}$$

```python run
A = {2, 3, 5, 7}
B = {7, 5, 3, 2, 2, 2}            # repeats and order are ignored
print("A == B:", A == B)
print("3 in A:", 3 in A, "| 4 in A:", 4 in A)

odd_squares = {n**2 for n in range(10) if n % 2 == 1}   # set-builder notation
print("odd squares:", sorted(odd_squares))

print("{2, 3} subset of A:", {2, 3} <= A)     # <= is ⊆
print("A proper subset of A:", A < A)         # <  is ⊊
print("empty set subset of A:", set() <= A)   # note: {} is an empty *dict*; use set()
```

:::warning Two notational traps
* $\{\varnothing\}$ is **not** empty: it is a set with one element, which happens to be the empty
  set. Think of an empty box inside a box.
* $\in$ and $\subseteq$ are different. $2 \in \{1, 2\}$ but $2 \not\subseteq \{1, 2\}$; and
  $\{2\} \subseteq \{1, 2\}$ but $\{2\} \notin \{1, 2\}$.
:::

## Operations on sets

Fix a **universal set** $U$ containing everything under discussion. For sets $A, B \subseteq U$:

| Operation | Symbol | Set-builder definition | Python |
|---|---|---|---|
| **union** | $A \cup B$ | $\{x : x \in A \lor x \in B\}$ | `A | B` |
| **intersection** | $A \cap B$ | $\{x : x \in A \land x \in B\}$ | `A & B` |
| **difference** | $A \setminus B$ | $\{x : x \in A \land x \notin B\}$ | `A - B` |
| **symmetric difference** | $A \triangle B$ | $\{x : x \in A \oplus x \in B\}$ | `A ^ B` |
| **complement** | $\overline{A}$ | $\{x \in U : x \notin A\}$ | `U - A` |

Look at the middle column: each set operation is a logical connective applied to membership.
Union is "or", intersection is "and", complement is "not", symmetric difference is "xor". That
is why every law of logic from lesson 1 has a twin for sets, for example **De Morgan's laws for
sets**:
$$\overline{A \cup B} = \overline{A} \cap \overline{B}, \qquad \overline{A \cap B} = \overline{A} \cup \overline{B}.$$

Sets with no elements in common ($A \cap B = \varnothing$) are called **disjoint**. A Venn
diagram shows the regions:

```text
        U
   +--------------------------------+
   |      A               B         |
   |   +-------+------+-------+     |
   |   | A \ B | A ∩ B| B \ A |     |
   |   +-------+------+-------+     |
   |          outside both          |
   +--------------------------------+
```

```python run
U = set(range(1, 13))
A = {n for n in U if n % 2 == 0}     # evens
B = {n for n in U if n % 3 == 0}     # multiples of 3
print("A       =", sorted(A))
print("B       =", sorted(B))
print("A ∪ B   =", sorted(A | B))
print("A ∩ B   =", sorted(A & B))
print("A \\ B   =", sorted(A - B))
print("A △ B   =", sorted(A ^ B))
print("not A   =", sorted(U - A))
# De Morgan for sets
print("De Morgan holds:", U - (A | B) == (U - A) & (U - B))
```

## Proving facts about sets

Pictures suggest identities, and code can test them on examples, but neither proves them for
*all* sets. The standard proof method is **element-chasing**.

* To prove $X \subseteq Y$: let $x$ be an *arbitrary* element of $X$, and show $x \in Y$.
* To prove $X = Y$: prove $X \subseteq Y$ and $Y \subseteq X$. This is called **double inclusion**.

The word "arbitrary" matters: you may assume nothing about $x$ except that it is in $X$, so your
argument works for every element at once. That is how you prove a $\forall$ statement.

:::example A De Morgan law for differences
**Problem.** Prove that for all sets $A, B, C$:
$$A \setminus (B \cup C) = (A \setminus B) \cap (A \setminus C).$$

**Plan.** Test it on random sets first (cheap, and it would expose a false claim), then prove
both inclusions by chasing an element.

**Solution.**

```python run
import random
def rand_set():
    return {x for x in range(10) if random.random() < 0.5}

ok = True
for _ in range(10000):
    A, B, C = rand_set(), rand_set(), rand_set()
    if A - (B | C) != (A - B) & (A - C):
        ok = False
        print("counterexample:", A, B, C)
        break
print("held in 10,000 random trials:", ok)
```

Encouraging. Now the proof.

1. ($\subseteq$) Let $x \in A \setminus (B \cup C)$. Then $x \in A$ and $x \notin B \cup C$.
2. "$x \notin B \cup C$" means $\neg(x \in B \lor x \in C)$, which by De Morgan is
   $x \notin B \land x \notin C$.
3. From $x \in A$ and $x \notin B$ we get $x \in A \setminus B$; from $x \in A$ and $x \notin C$
   we get $x \in A \setminus C$. So $x \in (A \setminus B) \cap (A \setminus C)$.
4. ($\supseteq$) Let $x \in (A \setminus B) \cap (A \setminus C)$. Then $x \in A$, $x \notin B$
   and $x \notin C$.
5. Since $x \notin B$ and $x \notin C$, De Morgan gives $x \notin B \cup C$. With $x \in A$, this
   means $x \in A \setminus (B \cup C)$.
6. Both inclusions hold, so the sets are equal. $\blacksquare$

**Check.** Each step only unpacked a definition or used a law of logic. The random trials could
never have *proved* the identity, but if it were false they would almost certainly have found a
counterexample within a few tries.
:::

## Pairs, products and power sets

Sets ignore order, but often order matters: a point $(3, 5)$ is not the point $(5, 3)$. An
**ordered pair** $(a, b)$ has a first and a second component, and $(a, b) = (c, d)$ exactly when
$a = c$ and $b = d$. More generally an **$n$-tuple** $(a_1, \dots, a_n)$ has $n$ ordered components;
in Python, a tuple.

The **Cartesian product** of $A$ and $B$ is the set of all ordered pairs:
$$A \times B = \{\, (a, b) : a \in A,\ b \in B \,\}.$$
A chessboard's squares are $\{a, \dots, h\} \times \{1, \dots, 8\}$; a database table with columns
of types $T_1, T_2, T_3$ is a subset of $T_1 \times T_2 \times T_3$.

The **power set** $\mathcal{P}(A)$ is the set of *all subsets* of $A$:
$$\mathcal{P}(\{1, 2\}) = \{\, \varnothing, \{1\}, \{2\}, \{1, 2\} \,\}.$$

```python run
from itertools import product, combinations

A = {"x", "y"}
B = {1, 2, 3}
AxB = set(product(A, B))
print("A × B =", sorted(AxB))
print("|A × B| =", len(AxB), "= |A| * |B| =", len(A) * len(B))

S = [1, 2, 3]
power = [set(c) for r in range(len(S) + 1) for c in combinations(S, r)]
print("P({1,2,3}) =", power)
print("|P(S)| =", len(power), "= 2 **", len(S))
```

Why does $\mathcal{P}(A)$ have $2^{|A|}$ elements? Building a subset means making one yes/no
decision for each element ("is it in?"), and $n$ independent yes/no decisions can be made in
$2^n$ ways. This is the same count as the rows of a truth table, and for the same reason. Here
$|A|$ means the number of elements of $A$, defined properly below.

## Functions

:::definition Function
A **function** $f$ from a set $A$ to a set $B$, written $f : A \to B$, assigns to **every**
element $a \in A$ **exactly one** element $f(a) \in B$.

* $A$ is the **domain** and $B$ the **codomain**.
* $f(a)$ is the **image** of $a$; $a$ is a **preimage** of $f(a)$.
* The **range** (or image of $f$) is the set of values actually hit:
  $f(A) = \{\, f(a) : a \in A \,\}$, a subset of $B$.
:::

Both conditions in bold matter. A rule that leaves some element of $A$ without a value, or gives
some element two values, is not a function. Formally, a function is its **graph**, the set of
pairs $\{(a, f(a)) : a \in A\} \subseteq A \times B$, with exactly one pair for each $a$.

The codomain is part of the function. $f(x) = x^2$ as a function $\mathbb{R} \to \mathbb{R}$ and
as a function $\mathbb{R} \to [0, \infty)$ are different functions, with different properties, as
you are about to see.

For a finite domain, a Python **dictionary** is a function: each key (in the domain) has exactly
one value. A Python function `def f(x): ...` is also a function in this sense, as long as it
always returns and has no randomness.

```python run
grade = {"Ana": "A", "Bo": "B", "Cy": "A", "Di": "C"}   # f : Students -> {A, B, C, D, F}
codomain = {"A", "B", "C", "D", "F"}
print("domain:  ", set(grade))
print("range:   ", set(grade.values()))
print("range is a subset of codomain:", set(grade.values()) <= codomain)
print("preimages of 'A':", [s for s in grade if grade[s] == "A"])
```

If $f : A \to B$ and $g : B \to C$, their **composition** $g \circ f : A \to C$ is defined by
$(g \circ f)(a) = g(f(a))$: apply $f$ first, then $g$. Read $g \circ f$ right to left.

## Injective, surjective, bijective

:::definition Three properties of a function $f : A \to B$
* $f$ is **injective** (one-to-one) if different inputs give different outputs:
  $$\forall a_1, a_2 \in A:\; f(a_1) = f(a_2) \to a_1 = a_2.$$
* $f$ is **surjective** (onto) if every element of the codomain is hit:
  $$\forall b \in B\; \exists a \in A:\; f(a) = b.$$
* $f$ is **bijective** if it is both. Then every $b \in B$ has exactly one preimage, and the
  **inverse function** $f^{-1} : B \to A$ sends $b$ back to it.
:::

The injectivity condition is stated in contrapositive form ("equal outputs force equal inputs")
because that form is the easiest to prove: *assume* $f(a_1) = f(a_2)$ and *derive* $a_1 = a_2$.
To show $f$ is **not** injective, negate: find $a_1 \ne a_2$ with $f(a_1) = f(a_2)$. To show $f$
is not surjective, find a $b$ that nothing maps to.

```text
 injective, not surjective     surjective, not injective      bijective
   A        B                     A        B                  A        B
   1 -----> a                     1 -----> a                  1 -----> a
   2 -----> b                     2 ---/                      2 -----> b
   3 -----> c                     3 -----> b                  3 -----> c
            d  (missed)
```

For a finite function given as a dictionary, the definitions translate directly into code:

```python run
def is_injective(f):
    return len(set(f.values())) == len(f)          # no two keys share a value

def is_surjective(f, codomain):
    return set(f.values()) == set(codomain)        # every target is hit

f = {1: "a", 2: "b", 3: "c"}
g = {1: "a", 2: "a", 3: "b"}
for name, h in [("f", f), ("g", g)]:
    print(name, "injective:", is_injective(h), " surjective onto {a,b,c,d}:", is_surjective(h, "abcd"),
          " onto {a,b}:", is_surjective(h, "ab"))
```

:::example Proving injective and surjective
**Problem.** (a) Show $f : \mathbb{Z} \to \mathbb{Z}$, $f(n) = 2n + 1$ is injective but not
surjective. (b) Show $g : \mathbb{R} \to \mathbb{R}$, $g(x) = 2x + 1$ is bijective and find $g^{-1}$.

**Plan.** For injectivity, assume equal outputs and solve back to equal inputs. For
surjectivity, start from an arbitrary target $y$ and *solve* $g(x) = y$ for $x$; then check the
$x$ is in the domain.

**Solution.**

1. *(a) injective.* Suppose $f(n_1) = f(n_2)$, so $2n_1 + 1 = 2n_2 + 1$. Subtract 1 and divide
   by 2: $n_1 = n_2$. So $f$ is injective.
2. *(a) not surjective.* Every value $2n + 1$ is odd, so the even integer $0$ is never hit:
   if $2n + 1 = 0$ then $n = -\tfrac12 \notin \mathbb{Z}$. One missed target is enough.
3. *(b) injective.* The same algebra as step 1 works for real numbers.
4. *(b) surjective.* Let $y \in \mathbb{R}$ be arbitrary. Solve $2x + 1 = y$: $x = \frac{y - 1}{2}$.
   This $x$ is a real number, and $g(x) = 2 \cdot \frac{y-1}{2} + 1 = y$. So every $y$ is hit.
5. So $g$ is bijective, and step 4 found the inverse: $g^{-1}(y) = \dfrac{y - 1}{2}$.

**Check.** The same formula gave different answers because the domains and codomains differ:
over $\mathbb{Z}$ the preimage $\frac{y-1}{2}$ may not be an integer. And numerically:

```python run
g = lambda x: 2 * x + 1
g_inv = lambda y: (y - 1) / 2
print([g_inv(g(x)) for x in [-3, 0, 2.5, 10]])    # gives back the inputs
print([g(g_inv(y)) for y in [-3, 0, 2.5, 10]])    # gives back the targets
```
:::

## Counting finite sets

A set is **finite** if it has $n$ elements for some $n \in \mathbb{N}$; that $n$ is its
**cardinality**, written $|A|$. Precisely, $|A| = n$ means there is a bijection between $A$ and
$\{1, 2, \dots, n\}$: counting *is* building a bijection, pointing at each object while saying
"one, two, three". Hence the **bijection principle**: if there is a bijection $A \to B$, then
$|A| = |B|$.

The basic counting rules, for finite sets:

| Rule | Statement |
|---|---|
| sum rule | if $A \cap B = \varnothing$ then $\lvert A \cup B\rvert = \lvert A\rvert + \lvert B\rvert$ |
| **inclusion-exclusion** | $\lvert A \cup B\rvert = \lvert A\rvert + \lvert B\rvert - \lvert A \cap B\rvert$ |
| product rule | $\lvert A \times B\rvert = \lvert A\rvert \cdot \lvert B\rvert$ |
| power set | $\lvert \mathcal{P}(A)\rvert = 2^{\lvert A\rvert}$ |
| functions | there are $\lvert B\rvert^{\lvert A\rvert}$ functions $A \to B$ |
| injection | if $f : A \to B$ is injective then $\lvert A\rvert \le \lvert B\rvert$ |

Inclusion-exclusion corrects for double counting: $|A| + |B|$ counts the elements of $A \cap B$
twice, so subtract them once. The function count holds because each of the $|A|$ inputs
independently chooses one of $|B|$ outputs. The last rule, read as a contrapositive, is the
**pigeonhole principle**: if $|A| > |B|$, then no function $A \to B$ is injective, so two inputs
must share an output. Put 13 people in a room and two share a birth month. (It is also why no
hash function from long files to 256-bit codes can be injective: there are more files than
codes, so **collisions** must exist.)

:::example Who came to which event?
**Problem.** In a class of 40 students, 25 take Python, 18 take Statistics and 10 take both.
How many take at least one? Exactly one? Neither?

**Plan.** Let $P$ and $S$ be the two sets, inside $U$ with $|U| = 40$. Use inclusion-exclusion,
then split the union into disjoint pieces.

**Solution.**

1. At least one: $|P \cup S| = |P| + |S| - |P \cap S| = 25 + 18 - 10 = 33$.
2. Neither: $|U| - |P \cup S| = 40 - 33 = 7$.
3. Exactly one: $|P \triangle S| = |P \cup S| - |P \cap S| = 33 - 10 = 23$. (Check: only Python
   $= 25 - 10 = 15$, only Statistics $= 18 - 10 = 8$, and $15 + 8 = 23$.)

**Check.** Build sets that match the data and let Python count:

```python run
U = set(range(40))
P = set(range(0, 25))          # students 0..24 take Python
S = set(range(15, 33))         # students 15..32 take Statistics: 18 of them
print(len(P), len(S), len(P & S))          # 25 18 10, as in the problem
print("at least one:", len(P | S))
print("exactly one: ", len(P ^ S))
print("neither:     ", len(U - (P | S)))
```
:::

:::aside Going deeper: infinite sets
For infinite sets, define "same size" by the bijection principle. Then strange things happen.
The map $n \mapsto 2n$ is a bijection from $\mathbb{N}$ to the even numbers, so there are "as many"
even numbers as natural numbers, although the evens are a proper subset. Sets in bijection with
$\mathbb{N}$ are called **countable**; $\mathbb{Z}$ and even $\mathbb{Q}$ are countable. But Georg
Cantor proved in 1891 that $\mathbb{R}$ is not, and more generally that there is never a surjection
$A \to \mathcal{P}(A)$. His **diagonal argument** reappears in computer science as the proof that
some problems (like deciding whether a program halts) cannot be solved by any program. You will
meet it in the theory of computation module.
:::

:::warning Common mistakes
1. **Confusing $\in$ with $\subseteq$**, and $\varnothing$ with $\{\varnothing\}$. Check the types:
   $\in$ relates an element to a set; $\subseteq$ relates two sets.
2. **"Proving" a set identity with a Venn diagram or one example.** These suggest; only an
   element-chasing argument for an *arbitrary* element proves.
3. **Proving only one inclusion.** $X \subseteq Y$ alone does not give $X = Y$.
4. **Forgetting the codomain.** Surjectivity depends on it: $x \mapsto x^2$ is onto
   $[0, \infty)$ but not onto $\mathbb{R}$.
5. **Checking injectivity backwards.** "$a_1 = a_2 \to f(a_1) = f(a_2)$" is true of *every*
   function. Injectivity is the converse: $f(a_1) = f(a_2) \to a_1 = a_2$.
6. **Solving for a preimage that is not in the domain.** For surjectivity you must check that the
   $x$ you found lies in the domain (an integer, a positive number, not a forbidden value...).
7. **Adding instead of using inclusion-exclusion** when sets overlap.
8. **In Python, `{}` is an empty dictionary**, not an empty set. Write `set()`.
:::

:::quiz Quick check
- q: |
    Let $A = \{1, 2, 3, 4\}$ and $B = \{3, 4, 5\}$. What is $A \triangle B$?
  options:
    - '$\{3, 4\}$'
    - '$\{1, 2, 5\}$'
    - '$\{1, 2\}$'
    - '$\{1, 2, 3, 4, 5\}$'
  answer: B
  solution: |
    1. The symmetric difference contains the elements in exactly one of the two sets.
    2. In $A$ only: 1, 2. In $B$ only: 5. In both: 3, 4 (excluded).
    3. So $A \triangle B = \{1, 2, 5\}$: **B**.
    4. A is $A \cap B$, C is $A \setminus B$, D is $A \cup B$.
- q: |
    Which statements are true? Select all that apply.
  type: multi
  options:
    - '$\varnothing \subseteq \{1, 2\}$'
    - '$\varnothing \in \{1, 2\}$'
    - '$\{1\} \in \{\{1\}, \{2\}\}$'
    - '$|\mathcal{P}(\{1, 2, 3\})| = 6$'
  answer: [A, C]
  solution: |
    1. A: the empty set is a subset of every set (vacuously, it has no element outside). True.
    2. B: the elements of $\{1, 2\}$ are 1 and 2; $\varnothing$ is not one of them. False.
    3. C: the elements of $\{\{1\}, \{2\}\}$ are the sets $\{1\}$ and $\{2\}$, so $\{1\}$ is an element. True.
    4. D: a 3-element set has $2^3 = 8$ subsets, not 6 (6 would be $2 \times 3$). False.
    5. The correct set is **A and C**.
- q: |
    Which function is a bijection?
  options:
    - '$f : \mathbb{Z} \to \mathbb{Z}$, $f(n) = 3n$'
    - '$f : \mathbb{R} \to \mathbb{R}$, $f(x) = x^2$'
    - '$f : \mathbb{Z} \to \mathbb{Z}$, $f(n) = n + 7$'
    - '$f : \mathbb{R} \to \mathbb{R}$, $f(x) = |x|$'
  answer: C
  solution: |
    1. A is injective but misses 1 (no integer $n$ has $3n = 1$): not surjective.
    2. B is not injective ($f(-1) = f(1)$) and misses $-1$.
    3. C: $n_1 + 7 = n_2 + 7$ forces $n_1 = n_2$ (injective), and any $m$ is hit by $n = m - 7 \in \mathbb{Z}$ (surjective). Bijective: **C**, with inverse $m \mapsto m - 7$.
    4. D is not injective ($|-2| = |2|$) and never takes negative values.
- q: |
    How many functions are there from a 3-element set to a 2-element set?
  options: ["5", "6", "8", "9"]
  answer: C
  solution: |
    1. Each of the 3 inputs independently chooses one of 2 outputs.
    2. By the product rule there are $2 \times 2 \times 2 = 2^3 = 8$ functions: **C**.
    3. 9 is $3^2$, which counts functions from a 2-element set to a 3-element set (base and exponent swapped). 6 and 5 come from multiplying or adding the sizes.
:::

## Exercises

:::exercise [easy] Set operations by hand
Let $U = \{1, 2, 3, 4, 5, 6\}$, $A = \{1, 2, 3, 4\}$ and $B = \{3, 4, 5\}$. Write out
$A \cup B$, $A \cap B$, $A \setminus B$, $B \setminus A$, $\overline{A}$, $\overline{A \cup B}$,
$\{1, 2\} \times \{x, y\}$, and the number of elements of $\mathcal{P}(B)$.

:::solution
* $A \cup B = \{1, 2, 3, 4, 5\}$ (in either).
* $A \cap B = \{3, 4\}$ (in both).
* $A \setminus B = \{1, 2\}$ and $B \setminus A = \{5\}$: difference is not symmetric.
* $\overline{A} = U \setminus A = \{5, 6\}$.
* $\overline{A \cup B} = \{6\}$. Check with De Morgan: $\overline{A} \cap \overline{B} = \{5, 6\} \cap \{1, 2, 6\} = \{6\}$.
* $\{1, 2\} \times \{x, y\} = \{(1, x), (1, y), (2, x), (2, y)\}$: $2 \times 2 = 4$ pairs.
* $|\mathcal{P}(B)| = 2^3 = 8$.
:::
:::

:::exercise [easy] Cartesian product
Write `cartesian(A, B)` returning $A \times B$ as a Python **set of tuples**, without using
`itertools`. Use a set comprehension that mirrors the set-builder definition.

```python starter
def cartesian(A, B):
    pass
```
```python tests
assert cartesian({1, 2}, {"x", "y"}) == {(1, "x"), (1, "y"), (2, "x"), (2, "y")}
assert cartesian(set(), {1, 2, 3}) == set(), "anything times the empty set is empty"
assert len(cartesian(set(range(5)), set(range(7)))) == 35, "|A x B| = |A| * |B|"
assert (1, 2) in cartesian({1}, {2}) and (2, 1) not in cartesian({1}, {2}), "pairs are ordered"
print("All tests passed")
```

:::solution
```python
def cartesian(A, B):
    return {(a, b) for a in A for b in B}
```
This reads exactly like $\{(a, b) : a \in A,\ b \in B\}$. Two `for` clauses in one comprehension
run like nested loops, producing every pair once, which is why the size is $|A| \cdot |B|$. If
either set is empty, one loop never runs and the result is $\varnothing$.
:::
:::

:::exercise [medium] Power set
Write `power_set(S)` that returns a **list** of all subsets of the set `S`, each as a Python
`set`, without using `itertools`.

```python starter
def power_set(S):
    pass
```
```python tests
P = power_set({1, 2, 3})
assert len(P) == 8, f"a 3-element set has 8 subsets, got {len(P)}"
frozen = {frozenset(x) for x in P}
assert len(frozen) == 8, "subsets must be distinct"
assert frozenset() in frozen and frozenset({1, 2, 3}) in frozen, "include the empty set and S itself"
assert all(x <= {1, 2, 3} for x in P), "every element must be a subset"
assert power_set(set()) == [set()], "P(empty set) = {empty set}"
assert len(power_set(set(range(10)))) == 1024
print("All tests passed")
```

:::hint
Build it one element at a time. The subsets of $S$ are the subsets that do not contain some
element $x$, together with those same subsets with $x$ added. Start from `[set()]` and, for each
element, double the list.
:::

:::solution
```python
def power_set(S):
    subsets = [set()]
    for x in S:
        subsets = subsets + [s | {x} for s in subsets]
    return subsets
```
Each pass through the loop handles one element $x$: every existing subset is kept (the "$x$ not
in" choice) and copied with $x$ added (the "$x$ in" choice). So the list doubles each time, and
after $n$ elements it has $2^n$ subsets: an algorithmic proof that $|\mathcal{P}(S)| = 2^{|S|}$.
:::
:::

:::exercise [medium] Testing finite functions
A finite function is given as a dictionary `f` whose keys are the domain. Write
`is_injective(f)`, `is_surjective(f, B)` and `is_bijective(f, B)`, where `B` is the codomain.
Also write `inverse(f)`, which returns the inverse dictionary of a bijection.

```python starter
def is_injective(f):
    pass

def is_surjective(f, B):
    pass

def is_bijective(f, B):
    pass

def inverse(f):
    pass
```
```python tests
f = {1: "a", 2: "b", 3: "c"}
g = {1: "a", 2: "a", 3: "b"}
assert is_injective(f) and not is_injective(g)
assert is_surjective(f, {"a", "b", "c"}) and not is_surjective(f, {"a", "b", "c", "d"})
assert is_surjective(g, {"a", "b"}) and not is_surjective(g, {"a", "b", "c"})
assert is_bijective(f, {"a", "b", "c"}) and not is_bijective(g, {"a", "b"})
assert inverse(f) == {"a": 1, "b": 2, "c": 3}
sq = {x: x * x for x in range(-3, 4)}
assert not is_injective(sq), "x -> x^2 on -3..3 is not injective"
assert is_injective({}), "the empty function is (vacuously) injective"
print("All tests passed")
```

:::hint
Injective: no value appears twice, so the number of distinct values equals the number of keys.
Surjective: the set of values equals the codomain. For the inverse, swap each key and value.
:::

:::solution
```python
def is_injective(f):
    return len(set(f.values())) == len(f)

def is_surjective(f, B):
    return set(f.values()) == set(B)

def is_bijective(f, B):
    return is_injective(f) and is_surjective(f, B)

def inverse(f):
    return {v: k for k, v in f.items()}
```
`set(f.values())` is the range of $f$. If two keys shared a value, the set would have fewer
elements than there are keys, so comparing lengths tests injectivity. Surjectivity says the range
equals the codomain (it is always a subset). The inverse only makes sense for a bijection: if two
keys shared a value, the dictionary comprehension would silently keep only one of them.
:::
:::

:::exercise [medium] Subsets and intersections
Prove that for all sets $A$ and $B$: $A \subseteq B$ if and only if $A \cap B = A$.

:::hint
An "if and only if" needs two proofs. For "$\Rightarrow$", prove $A \cap B = A$ by double
inclusion; one of the two inclusions is true for any sets.
:::

:::solution
**($\Rightarrow$)** Assume $A \subseteq B$. We show $A \cap B = A$ by double inclusion.

1. $A \cap B \subseteq A$: if $x \in A \cap B$ then $x \in A$ and $x \in B$, so in particular
   $x \in A$. (This holds for any sets.)
2. $A \subseteq A \cap B$: let $x \in A$. Since $A \subseteq B$, also $x \in B$. So $x \in A$ and
   $x \in B$, that is, $x \in A \cap B$.

**($\Leftarrow$)** Assume $A \cap B = A$. Let $x \in A$. Then $x \in A \cap B$ (since the sets
are equal), so $x \in B$. Hence $A \subseteq B$. $\blacksquare$

A quick sanity check in Python on all pairs of subsets of a small set:

```python
from itertools import combinations
U = [1, 2, 3]
subs = [set(c) for r in range(4) for c in combinations(U, r)]
print(all((A <= B) == ((A & B) == A) for A in subs for B in subs))   # True
```
:::
:::

:::exercise [hard] Compositions keep their properties
Let $f : A \to B$ and $g : B \to C$. Prove:

1. If $f$ and $g$ are injective, then $g \circ f$ is injective.
2. If $f$ and $g$ are surjective, then $g \circ f$ is surjective.

Conclude that a composition of bijections is a bijection.

:::hint
For (1), start from $(g \circ f)(a_1) = (g \circ f)(a_2)$, i.e. $g(f(a_1)) = g(f(a_2))$, and use
injectivity of $g$ first, then of $f$. For (2), start from an arbitrary $c \in C$ and walk
backwards: first find a preimage in $B$, then in $A$.
:::

:::solution
**(1)** Let $a_1, a_2 \in A$ with $(g \circ f)(a_1) = (g \circ f)(a_2)$, that is,
$g(f(a_1)) = g(f(a_2))$.

1. $g$ is injective and $f(a_1), f(a_2) \in B$ have equal images under $g$, so $f(a_1) = f(a_2)$.
2. $f$ is injective, so $a_1 = a_2$.

Hence $g \circ f$ is injective.

**(2)** Let $c \in C$ be arbitrary.

1. $g$ is surjective, so there is $b \in B$ with $g(b) = c$.
2. $f$ is surjective, so there is $a \in A$ with $f(a) = b$.
3. Then $(g \circ f)(a) = g(f(a)) = g(b) = c$.

So every $c$ has a preimage under $g \circ f$: it is surjective.

**Conclusion.** If $f$ and $g$ are bijections, they are both injective and surjective, so by
(1) and (2) $g \circ f$ is injective and surjective, i.e. a bijection. $\blacksquare$

Notice how each proof is shaped by the quantifiers in the definition: injectivity is
"$\forall a_1, a_2$: equal images $\to$ equal inputs", so we took arbitrary $a_1, a_2$ and
assumed equal images; surjectivity is "$\forall c\, \exists a$", so we took arbitrary $c$ and
*constructed* $a$.
:::
:::

:::exercise [hard] Counting functions by brute force
Write `count_functions(m, n)` that enumerates **every** function from $\{0, \dots, m-1\}$ to
$\{0, \dots, n-1\}$ and returns a tuple `(total, injective, surjective)` with the number of all
functions, of injective ones and of surjective ones. Then compare with the formulas:
$n^m$ functions and $n(n-1)\cdots(n-m+1)$ injections.

```python starter
from itertools import product

def count_functions(m, n):
    pass
```
```python tests
assert count_functions(3, 4) == (64, 24, 0), count_functions(3, 4)
assert count_functions(4, 3) == (81, 0, 36), count_functions(4, 3)
assert count_functions(3, 3) == (27, 6, 6), count_functions(3, 3)
assert count_functions(2, 5) == (25, 20, 0)
assert count_functions(0, 4) == (1, 1, 0), "there is exactly one (empty) function from the empty set"
print("All tests passed")
```

:::hint
A function from $\{0, \dots, m-1\}$ is determined by its list of outputs
`(f(0), f(1), ..., f(m-1))`. So `product(range(n), repeat=m)` lists every function exactly once.
For each, injective means no repeated outputs; surjective means every value in `range(n)` occurs.
:::

:::solution
```python
from itertools import product

def count_functions(m, n):
    total = injective = surjective = 0
    for outputs in product(range(n), repeat=m):
        total += 1
        if len(set(outputs)) == m:
            injective += 1
        if set(outputs) == set(range(n)):
            surjective += 1
    return (total, injective, surjective)
```
1. Each tuple from `product(range(n), repeat=m)` is one function: position $i$ holds $f(i)$.
   There are $n^m$ such tuples, confirming the function count.
2. Injective: $m$ outputs with no repeats, so the set of outputs has size $m$. The count
   $n(n-1)\cdots(n-m+1)$ arises because $f(0)$ has $n$ choices, $f(1)$ has $n - 1$ (anything but
   $f(0)$), and so on: for $(3, 4)$ that is $4 \cdot 3 \cdot 2 = 24$.
3. When $m > n$, there are no injections (the pigeonhole principle); when $m < n$, no
   surjections (too few inputs to hit everything). Only when $m = n$ can both happen, and then
   they coincide: $(3,3)$ gives 6 of each, the $3! = 6$ permutations.
4. For $m = 0$, `product` yields one empty tuple: the empty function, which is vacuously
   injective. It is not surjective onto a non-empty set.
:::
:::

:::exercise [hard] A bijection with a hole
Let $f : \mathbb{R} \setminus \{2\} \to \mathbb{R} \setminus \{1\}$ be $f(x) = \dfrac{x}{x - 2}$.
(i) Check that $f$ really maps into $\mathbb{R} \setminus \{1\}$. (ii) Prove $f$ is injective.
(iii) Prove $f$ is surjective and find $f^{-1}$.

:::hint
For (i), ask whether $\frac{x}{x-2} = 1$ is possible. For (iii), solve $y = \frac{x}{x-2}$ for $x$;
you will need to divide by $y - 1$, which is allowed precisely because $y \ne 1$. Then check that
the $x$ you found is not 2.
:::

:::solution
**(i)** If $\frac{x}{x-2} = 1$ then $x = x - 2$, i.e. $0 = -2$, impossible. So $f(x) \ne 1$ for
every $x$ in the domain, and $f$ really is a function into $\mathbb{R} \setminus \{1\}$.

**(ii)** Suppose $\frac{x_1}{x_1 - 2} = \frac{x_2}{x_2 - 2}$ with $x_1, x_2 \ne 2$. Cross-multiply:
$x_1(x_2 - 2) = x_2(x_1 - 2)$, so $x_1x_2 - 2x_1 = x_1x_2 - 2x_2$, so $-2x_1 = -2x_2$, so
$x_1 = x_2$. Hence $f$ is injective.

**(iii)** Let $y \in \mathbb{R} \setminus \{1\}$. We look for $x \ne 2$ with $\frac{x}{x-2} = y$.

1. Multiply by $x - 2$: $x = y(x - 2) = yx - 2y$.
2. Rearrange: $x - yx = -2y$, so $x(1 - y) = -2y$.
3. Since $y \ne 1$ we may divide: $x = \dfrac{-2y}{1 - y} = \dfrac{2y}{y - 1}$.
4. This $x$ is not 2: if $\frac{2y}{y-1} = 2$ then $2y = 2y - 2$, impossible.
5. Substitute to confirm: $x - 2 = \frac{2y - 2(y-1)}{y - 1} = \frac{2}{y-1}$, so
   $\frac{x}{x-2} = \frac{2y/(y-1)}{2/(y-1)} = y$.

So $f$ is surjective, hence bijective, with $f^{-1}(y) = \dfrac{2y}{y - 1}$. $\blacksquare$

The removed points are exactly what make it work: $x = 2$ would divide by zero, and $y = 1$ is
the one value the formula can never reach. Drop either restriction and $f$ stops being a
bijection.

```python
f = lambda x: x / (x - 2)
f_inv = lambda y: 2 * y / (y - 1)
print([round(f_inv(f(x)), 10) for x in [-5, 0, 1, 3, 7.5]])   # inputs come back
```
:::
:::

:::summary
- A **set** is an unordered collection of distinct elements, given by a roster or by **set-builder notation** $\{x \in A : P(x)\}$, which is a Python set comprehension.
- $A \subseteq B$ means $\forall x\, (x \in A \to x \in B)$; $A = B$ is proved by **double inclusion**, each half by chasing an arbitrary element.
- Union, intersection, complement and symmetric difference are "or", "and", "not" and "xor" on membership, so the laws of logic (De Morgan included) carry over to sets.
- $A \times B$ is the set of ordered pairs; $\mathcal{P}(A)$ is the set of all subsets; $|A \times B| = |A||B|$ and $|\mathcal{P}(A)| = 2^{|A|}$.
- A **function** $f : A \to B$ gives each element of the domain exactly one value in the codomain. It is **injective** if $f(a_1) = f(a_2) \to a_1 = a_2$, **surjective** if every $b$ is hit, **bijective** if both; only bijections have inverses.
- Counting: $|A \cup B| = |A| + |B| - |A \cap B|$; there are $|B|^{|A|}$ functions $A \to B$; an injection $A \to B$ needs $|A| \le |B|$ (the **pigeonhole principle**).
:::
