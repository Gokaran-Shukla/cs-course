---
title: "Predicates and quantifiers"
minutes: 65
objectives:
  - "Turn a predicate into a proposition by substituting values or by quantifying it"
  - "Read and write statements with the quantifiers 'for all' and 'there exists', over a stated domain"
  - "Negate quantified statements correctly, including nested ones"
  - "Check quantified statements over finite ranges with Python's all() and any(), and explain what such checks can and cannot prove"
---

You have written a sorting function and want to test it. What exactly does "the list is sorted"
mean? You might say "each element is no bigger than the next one". And what does it mean for a
list to be *not* sorted? Here intuition often goes wrong: people say "each element is bigger
than the next", but the list `[1, 3, 2]` is unsorted and has only *one* bad pair. To state such
things precisely, and to negate them correctly, you need two new symbols: $\forall$ ("for all")
and $\exists$ ("there exists"). They let you write statements about *every* item in a list, or
every integer, in one line. Almost every definition in computer science, from "this algorithm is
correct" to "this function runs in $O(n^2)$ time", is written with them.

## Predicates: statements with holes

In lesson 1, "$x > 3$" was not a proposition, because its truth depends on $x$. Such a sentence
is a **predicate**: a statement containing one or more variables that becomes a proposition when
you give the variables values. We write $P(x)$ for a predicate with variable $x$.

If $P(x)$ is "$x > 3$", then $P(5)$ is the proposition "$5 > 3$", which is true, and $P(1)$ is
false. A predicate can have several variables: $L(x, y)$ = "$x < y$" gives $L(2, 7)$ true and
$L(7, 2)$ false.

The set of values a variable may take is its **domain** (or *universe of discourse*). Always
say what it is: "$x^2 = 2$ has a solution" is true if $x$ ranges over the real numbers
$\mathbb{R}$ and false over the integers $\mathbb{Z}$. Standard names for number domains:

| Symbol | Name | Elements |
|---|---|---|
| $\mathbb{N}$ | natural numbers | $0, 1, 2, 3, \dots$ (some books start at 1; this course includes 0) |
| $\mathbb{Z}$ | integers | $\dots, -2, -1, 0, 1, 2, \dots$ |
| $\mathbb{Q}$ | rational numbers | fractions $a/b$ with $a, b \in \mathbb{Z}$, $b \ne 0$ |
| $\mathbb{R}$ | real numbers | every point on the number line |

In Python, a predicate is simply a function that returns a `bool`:

```python run
def is_even(n):
    return n % 2 == 0

def less_than(x, y):
    return x < y

print(is_even(10), is_even(7))          # P(10), P(7)
print(less_than(2, 7), less_than(7, 2))  # L(2, 7), L(7, 2)
```

## The quantifiers $\forall$ and $\exists$

There is a second way to turn a predicate into a proposition: say *how many* values make it true.

:::definition Quantifiers
* The **universal quantifier**: $\forall x\, P(x)$ means "for every $x$ in the domain, $P(x)$ is
  true". It is true when $P(x)$ holds for every single $x$, and false if there is even one $x$
  for which $P(x)$ is false.
* The **existential quantifier**: $\exists x\, P(x)$ means "there exists (at least one) $x$ in the
  domain such that $P(x)$ is true". It is true when at least one $x$ works, and false only if
  $P(x)$ is false for every $x$.
:::

A variable attached to a quantifier is **bound**; one that is not is **free**. "$\forall x\,
(x^2 \ge 0)$" has no free variables, so it is a proposition (true over $\mathbb{R}$).

Over a *finite* domain, $\forall$ is a big "and" and $\exists$ is a big "or". If the domain is
$\{1, 2, 3\}$:

$$\forall x\, P(x) \equiv P(1) \land P(2) \land P(3), \qquad \exists x\, P(x) \equiv P(1) \lor P(2) \lor P(3).$$

Python's built-ins `all` and `any` are exactly these big "and" and "or". Combined with a
generator expression they read almost like the mathematics:

$$\forall n \in \{1, \dots, 20\}:\; n^2 + 1 > n \qquad\longleftrightarrow\qquad \texttt{all(n**2 + 1 > n for n in range(1, 21))}$$

```python run
D = range(1, 21)   # the domain {1, 2, ..., 20}

print("for all n, n^2 + 1 > n:     ", all(n**2 + 1 > n for n in D))
print("for all n, n is odd:        ", all(n % 2 == 1 for n in D))
print("there is n with n^2 == 144: ", any(n**2 == 144 for n in D))
print("there is n with n^2 == 2:   ", any(n**2 == 2 for n in D))

# all() stops at the first False; you can also find a witness explicitly:
witness = next((n for n in D if n**2 == 144), None)
print("witness for n^2 == 144:", witness)
```

An element that makes an $\exists$ statement true is called a **witness**; an element that makes a
$\forall$ statement false is a **counterexample**.

### The empty domain

What is $\forall x \in \varnothing\; P(x)$, a statement about *every element of an empty set*?
There is no element that could be a counterexample, so it is **true**, whatever $P$ is (this is
the vacuous truth of lesson 1 again). And $\exists x \in \varnothing\; P(x)$ is **false**, because
there is no witness. Python agrees:

```python run
print(all([]))   # True:  "every element of [] is ..." has no counterexample
print(any([]))   # False: "some element of [] is ..." has no witness
print(all(x > 1000 for x in []))   # still True
```

This is not a quirk. It is what makes "a list with 0 or 1 elements is sorted" come out true,
which is exactly what you want.

## Restricted quantifiers and translating English

Mathematical English often restricts a quantifier to part of the domain: "every prime greater
than 2 is odd", "some even number is prime". Over the domain $\mathbb{Z}$, these become

$$\forall n\, \big((\text{prime}(n) \land n > 2) \to \text{odd}(n)\big), \qquad \exists n\, \big(\text{even}(n) \land \text{prime}(n)\big).$$

Remember the pattern, because getting it wrong is the most common error in this whole topic:

| English | Logic | Python over a finite range `D` |
|---|---|---|
| every $A$ is $B$ | $\forall x\, (A(x) \to B(x))$ | `all(B(x) for x in D if A(x))` |
| some $A$ is $B$ | $\exists x\, (A(x) \land B(x))$ | `any(B(x) for x in D if A(x))` |
| no $A$ is $B$ | $\forall x\, (A(x) \to \neg B(x))$ | `not any(B(x) for x in D if A(x))` |

Why $\to$ with $\forall$ but $\land$ with $\exists$? Try the wrong versions. "$\forall n\,
(\text{prime}(n) \land \text{odd}(n))$" says *every integer* is an odd prime: false, and not
what we meant. "$\exists n\, (\text{even}(n) \to \text{prime}(n))$" is true because of $n = 3$:
$3$ is not even, so the implication is vacuously true. That says nothing about even primes.
Mathematicians also write the restriction under the quantifier:
$\forall n > 2\; P(n)$ or $\exists x \in \mathbb{Q}\; (x^2 = 4)$.

```python run
def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))

D = range(-50, 200)
print("every prime > 2 is odd:", all(n % 2 == 1 for n in D if is_prime(n) and n > 2))
print("some even number is prime:", any(is_prime(n) for n in D if n % 2 == 0))
# The WRONG translation of 'some even number is prime':
print("exists n with (even -> prime):", any((n % 2 != 0) or is_prime(n) for n in D),
      " <- true for silly reasons")
```

:::example Goldbach's conjecture, stated and tested
**Problem.** Goldbach's conjecture (1742) says: every even integer greater than 2 is the sum of
two primes. Write it in symbols and test it for every even number up to 1,000.

**Plan.** "Every even $n > 2$" is a restricted $\forall$; "is the sum of two primes" is an
$\exists$ over pairs of primes. Then translate each quantifier to `all` or `any`.

**Solution.**

1. In symbols, with all variables ranging over $\mathbb{N}$:
   $$\forall n\, \Big( (n > 2 \land \text{even}(n)) \to \exists p\, \exists q\, \big(\text{prime}(p) \land \text{prime}(q) \land n = p + q\big) \Big).$$
2. Since $q = n - p$ is determined by $p$, the inner part simplifies to
   $\exists p\, (\text{prime}(p) \land \text{prime}(n - p))$.
3. In Python, the outer $\forall$ becomes `all`, the inner $\exists$ becomes `any`:

```python run
def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))

def goldbach(n):
    """Does some prime p give n = p + (n - p) with both prime?"""
    return any(is_prime(p) and is_prime(n - p) for p in range(2, n // 2 + 1))

print("holds for every even n in 4..1000:", all(goldbach(n) for n in range(4, 1001, 2)))
print("ways to write 100:", [(p, 100 - p) for p in range(2, 51) if is_prime(p) and is_prime(100 - p)])
```

**Check.** The code reports `True`, and lists $100 = 3 + 97 = 11 + 89 = \dots$ The conjecture
has been checked by computer up to $4 \times 10^{18}$. But "true for every number we tried" is a
statement about finitely many numbers, and the conjecture is about infinitely many. It is still
**unproved**. Testing can *refute* a $\forall$ statement (one counterexample is enough) but can
never *prove* one over an infinite domain. That is what proofs, from lesson 4 onwards, are for.
:::

## Negating quantified statements

To say "not every student passed" is to say "some student did not pass". To say "no student
cheated", that is "it is not the case that some student cheated", is to say "every student did
not cheat". In symbols:

:::theorem De Morgan's laws for quantifiers
$$\neg \forall x\, P(x) \;\equiv\; \exists x\, \neg P(x) \qquad\qquad \neg \exists x\, P(x) \;\equiv\; \forall x\, \neg P(x)$$
:::

Over a finite domain these are just lesson 1's De Morgan laws for a long "and" or "or":
$\neg(P(1) \land P(2) \land P(3)) \equiv \neg P(1) \lor \neg P(2) \lor \neg P(3)$. The rule of
thumb: **to push a negation past a quantifier, flip the quantifier** ($\forall \leftrightarrow
\exists$) **and negate what follows**. Then keep pushing it inside using lesson 1's laws.

```python run
import random
D = range(-20, 21)
for trial in range(5):
    k = random.randint(-10, 10)
    P = lambda x: x * x != k          # a predicate that changes with k
    left = not all(P(x) for x in D)    # not (for all x, P(x))
    right = any(not P(x) for x in D)   # exists x, not P(x)
    print(f"k={k:3}: {left} {right}  equal: {left == right}")
```

Negating a restricted statement uses lesson 1's rule $\neg(p \to q) \equiv p \land \neg q$:

$$\neg \forall x\, (A(x) \to B(x)) \;\equiv\; \exists x\, \neg(A(x) \to B(x)) \;\equiv\; \exists x\, (A(x) \land \neg B(x)).$$

"Not every swan is white" means "some swan is not white": you need an actual swan, and it must be
non-white. A non-white non-swan does not count.

:::example What "not sorted" really means
**Problem.** Define "the list $a_0, a_1, \dots, a_{n-1}$ is sorted" in symbols, negate it, and
write Python that not only says whether a list is sorted but, if it is not, shows *why*.

**Plan.** Sorted means every adjacent pair is in order. Negate with the quantifier rule, and use
the negation to search for a witness.

**Solution.**

1. Sorted: $\forall i \in \{0, \dots, n-2\}:\; a_i \le a_{i+1}$.
2. Negate: $\neg \forall i\, (a_i \le a_{i+1}) \equiv \exists i\, \neg(a_i \le a_{i+1}) \equiv \exists i\, (a_i > a_{i+1})$.
3. In words: a list is unsorted when **some** adjacent pair is out of order. Not every pair, just
   one. The guess "each element is bigger than the next" is wrong: it describes a strictly
   decreasing list.
4. The negation is an $\exists$ statement, so it has a witness: an index $i$ with $a_i > a_{i+1}$.

```python run
def is_sorted(a):
    return all(a[i] <= a[i + 1] for i in range(len(a) - 1))

def unsorted_witness(a):
    """Return an index i with a[i] > a[i+1], or None if the list is sorted."""
    return next((i for i in range(len(a) - 1) if a[i] > a[i + 1]), None)

for a in [[1, 2, 2, 5], [1, 3, 2], [], [7], [5, 4, 3]]:
    print(a, "sorted:", is_sorted(a), " witness:", unsorted_witness(a))
```

**Check.** `[1, 3, 2]` is unsorted with witness $i = 1$ ($3 > 2$); the empty list and `[7]` are
sorted, because `range(-1)` and `range(0)` are empty, and $\forall$ over an empty domain is true.
:::

## Nested quantifiers

Statements often use several quantifiers. For predicates of two variables, **the order of
quantifiers matters** when they are different:

* $\forall x\, \exists y\; (y > x)$: "for every number there is a bigger one". True over $\mathbb{Z}$: given $x$, take $y = x + 1$. Notice that $y$ may **depend on** $x$.
* $\exists y\, \forall x\; (y > x)$: "there is a number bigger than every number". False over $\mathbb{Z}$: whatever $y$ you pick, $x = y$ fails. Here one single $y$ must work for all $x$.

Read nested quantifiers left to right as a game. $\forall$ is your opponent's move, $\exists$ is
yours. "$\forall x\, \exists y$" means: the opponent picks $x$, *then* you pick $y$ knowing $x$.
"$\exists y\, \forall x$" means: you must commit to $y$ first, then the opponent picks any $x$ to
try to beat you.

Quantifiers of the *same* kind can be swapped freely: $\forall x\, \forall y \equiv \forall y\,
\forall x$ and $\exists x\, \exists y \equiv \exists y\, \exists x$.

In Python, nested quantifiers become nested `all`/`any`, in the same order:

```python run
X = range(0, 10)
Y = range(0, 10)
L = lambda x, y: (x + y) % 10 == 0     # "y is x's partner": x + y ends in the digit 0

print("forall x exists y L(x,y):", all(any(L(x, y) for y in Y) for x in X))
print("exists y forall x L(x,y):", any(all(L(x, y) for x in X) for y in Y))
print("exists x exists y L(x,y):", any(any(L(x, y) for y in Y) for x in X))
print("forall x forall y L(x,y):", all(all(L(x, y) for y in Y) for x in X))
```

Every $x$ has a partner (namely $y = (10 - x) \bmod 10$), but no single $y$ is everyone's
partner, so the first line is `True` and the second `False`. Now change the predicate to
`(x + 2 * y) % 10 == 0` and run again: odd values of $x$ have no partner at all, so even the
$\forall\exists$ statement becomes false.

To negate nested quantifiers, apply the flip rule once per quantifier, from the outside in:

$$\neg\, \forall x\, \exists y\, P(x, y) \;\equiv\; \exists x\, \neg \exists y\, P(x, y) \;\equiv\; \exists x\, \forall y\, \neg P(x, y).$$

:::example Negating "bounded"
**Problem.** A function $f$ on $\mathbb{R}$ is **bounded** if $\exists M\, \forall x\; |f(x)| \le M$.
Write what it means for $f$ to be unbounded, and show that $f(x) = x^2$ is unbounded.

**Plan.** Negate by flipping each quantifier and negating the inner inequality. Then prove the
resulting $\forall M\, \exists x$ statement by showing how to choose $x$ from $M$.

**Solution.**

1. $\neg \exists M\, \forall x\; |f(x)| \le M \;\equiv\; \forall M\, \exists x\; |f(x)| > M$.
2. In words: "however large a bound $M$ you propose, some $x$ beats it".
3. For $f(x) = x^2$: given any $M$, choose $x = |M| + 1$. Then $x \ge 1$, so
   $x^2 \ge x = |M| + 1 > |M| \ge M$. So $|f(x)| > M$.
4. Since $M$ was arbitrary, $\forall M\, \exists x\; |f(x)| > M$ holds: $x^2$ is unbounded.

**Check.** The order "$\forall M\, \exists x$" let us choose $x$ *after* seeing $M$; the recipe
$x = |M| + 1$ is that choice. A quick numerical check of the recipe:

```python run
for M in [0, 5, 1000, -7, 12345.6]:
    x = abs(M) + 1
    print(f"M = {M:>9}: choose x = {x:>9}, f(x) = {x**2:>14.1f} > M? {x**2 > M}")
```
:::

:::warning Common mistakes
1. **Using $\land$ with $\forall$** for "every $A$ is $B$". $\forall x\, (A(x) \land B(x))$
   claims everything is both $A$ and $B$. Use $\to$.
2. **Using $\to$ with $\exists$** for "some $A$ is $B$". $\exists x\, (A(x) \to B(x))$ is true
   whenever anything is not $A$. Use $\land$.
3. **Negating the predicate but not the quantifier.** The negation of "all students passed" is
   not "all students failed"; it is "some student did not pass".
4. **Swapping different quantifiers.** "Everyone has someone they trust" ($\forall\exists$) is
   very different from "there is someone everyone trusts" ($\exists\forall$).
5. **Forgetting the domain.** "$\exists x\, (x^2 = 2)$" is true over $\mathbb{R}$, false over
   $\mathbb{Q}$. Always say where the variables live.
6. **Believing a finite check proves a $\forall$ statement.** `all(...)` over `range(1000)`
   proves the statement *for those 1,000 values*. Over an infinite domain it is evidence, not
   proof. (A single `False`, on the other hand, really does disprove it.)
:::

:::quiz Quick check
- q: |
    What is the negation of $\forall x\, \exists y\; (x + y = 0)$?
  options:
    - '$\forall x\, \exists y\; (x + y \ne 0)$'
    - '$\exists x\, \forall y\; (x + y \ne 0)$'
    - '$\exists x\, \exists y\; (x + y \ne 0)$'
    - '$\forall x\, \forall y\; (x + y \ne 0)$'
  answer: B
  solution: |
    1. Push the negation past $\forall x$: it becomes $\exists x\, \neg \exists y\, (x + y = 0)$.
    2. Push it past $\exists y$: $\exists x\, \forall y\, \neg(x + y = 0)$.
    3. Negate the equation: $\exists x\, \forall y\, (x + y \ne 0)$, option **B**.
    4. A flips no quantifiers; C and D each flip only one. Over $\mathbb{Z}$ the original is true (take $y = -x$), and A and C are also true there, so neither can be its negation.
- q: |
    Over the domain of all animals, which formula says "every cat is a mammal"?
  options:
    - '$\forall x\, (\text{cat}(x) \land \text{mammal}(x))$'
    - '$\forall x\, (\text{cat}(x) \to \text{mammal}(x))$'
    - '$\exists x\, (\text{cat}(x) \to \text{mammal}(x))$'
    - '$\forall x\, (\text{mammal}(x) \to \text{cat}(x))$'
  answer: B
  solution: |
    1. "Every A is B" restricts a universal quantifier, which uses an implication: $\forall x\, (A(x) \to B(x))$.
    2. So the answer is **B**.
    3. A says every animal is a cat and a mammal. C is true as soon as one animal is not a cat. D says every mammal is a cat (the converse).
- q: |
    Which of these Python expressions evaluate to `True`? Select all that apply.
  type: multi
  options:
    - '`all(x > 5 for x in [])`'
    - '`any(x > 5 for x in [])`'
    - '`all(x % 2 == 0 for x in [2, 4, 7])`'
    - '`any(x % 2 == 0 for x in [1, 3, 4])`'
  answer: [A, D]
  solution: |
    1. A: `all` over an empty sequence is `True` (no counterexample exists). True.
    2. B: `any` over an empty sequence is `False` (no witness exists).
    3. C: 7 is odd, so 7 is a counterexample: `False`.
    4. D: 4 is even, a witness: `True`.
    5. The correct set is **A and D**.
- q: |
    Over $\mathbb{Z}$, which statement is **false**?
  options:
    - '$\forall x\, \exists y\; (y > x)$'
    - '$\exists y\, \forall x\; (y > x)$'
    - '$\forall x\, \exists y\; (y = 2x)$'
    - '$\exists x\, \forall y\; (x \cdot y = 0)$'
  answer: B
  solution: |
    1. A is true: given $x$, take $y = x + 1$.
    2. B claims a single integer larger than every integer, including itself: if $x = y$ then $y > y$ fails. **False**, so the answer is **B**.
    3. C is true: given $x$, take $y = 2x$, an integer.
    4. D is true: take $x = 0$; then $0 \cdot y = 0$ for every $y$.
:::

## Exercises

:::exercise [easy] Into symbols
Using the domain $\mathbb{Z}$ and the predicates $E(n)$ = "$n$ is even" and $P(n)$ = "$n$ is
prime", write in symbols:

1. Some prime is even.
2. Every prime greater than 2 is odd.
3. No even number greater than 2 is prime.
4. For every integer there is a larger prime.

:::solution
1. $\exists n\, (P(n) \land E(n))$. (Witness: $n = 2$.)
2. $\forall n\, \big( (P(n) \land n > 2) \to \neg E(n) \big)$.
3. $\forall n\, \big( (E(n) \land n > 2) \to \neg P(n) \big)$, or equivalently
   $\neg \exists n\, (E(n) \land n > 2 \land P(n))$.
4. $\forall n\, \exists p\, (P(p) \land p > n)$. This says there are infinitely many primes; you
   will prove it in lesson 5. Note the order: $p$ is chosen after $n$, so it may depend on $n$.
:::
:::

:::exercise [easy] Sorted, with all()
Write `is_sorted(a)` that returns `True` exactly when the list `a` is in non-decreasing order,
using a single `all(...)` expression that mirrors $\forall i\; a_i \le a_{i+1}$.

```python starter
def is_sorted(a):
    pass
```
```python tests
assert is_sorted([1, 2, 2, 9]) is True, "[1, 2, 2, 9] is sorted (equal neighbours are fine)"
assert is_sorted([3, 1]) is False, "[3, 1] is not sorted"
assert is_sorted([]) is True, "the empty list is sorted (vacuous truth)"
assert is_sorted([42]) is True, "a one-element list is sorted"
assert is_sorted([1, 3, 2, 4]) is False, "one bad pair is enough to be unsorted"
print("All tests passed")
```

:::solution
```python
def is_sorted(a):
    return all(a[i] <= a[i + 1] for i in range(len(a) - 1))
```
The domain of $i$ is $\{0, 1, \dots, n - 2\}$, which is `range(len(a) - 1)`: the last index $i$
must still have a neighbour $i + 1$. For lists of length 0 or 1 that range is empty, and `all`
of an empty sequence is `True`, matching the vacuous truth of a universal statement over an empty
domain.
:::
:::

:::exercise [medium] Negate and translate
Write the negation of each statement in symbols, pushing $\neg$ all the way to the predicates,
then say the negation in natural English.

1. $\forall x\, (x^2 \ge x)$ over $\mathbb{R}$.
2. "Every student in the class submitted at least one assignment." (Use $S(s, a)$ = "student $s$ submitted assignment $a$".)
3. $\exists n\, (n > 0 \land n^2 = n + 1)$ over $\mathbb{Z}$.

Which of the original statements are true?

:::hint
Flip each quantifier as you pass it, then negate the inside using $\neg(p \land q) \equiv \neg p
\lor \neg q$ and $\neg(p \to q) \equiv p \land \neg q$.
:::

:::solution
1. $\neg\forall x\, (x^2 \ge x) \equiv \exists x\, (x^2 < x)$: "some real number is bigger than
   its square". The negation is true ($x = \tfrac12$ gives $\tfrac14 < \tfrac12$), so the original
   is **false**.
2. Original: $\forall s\, \exists a\; S(s, a)$. Negation: $\exists s\, \forall a\; \neg S(s, a)$:
   "some student submitted no assignments at all". (Not "every student missed an assignment".)
   Its truth depends on the class.
3. Negation: $\forall n\, \neg(n > 0 \land n^2 = n + 1) \equiv \forall n\, (n \le 0 \lor n^2 \ne n + 1)$,
   or more naturally $\forall n\, (n > 0 \to n^2 \ne n + 1)$: "no positive integer satisfies
   $n^2 = n + 1$". The original is **false**: the solutions of $n^2 = n + 1$ are
   $\tfrac{1 \pm \sqrt5}{2}$, not integers (for $n \ge 2$, $n^2 \ge 2n > n + 1$, and $n = 1$ gives
   $1 \ne 2$).
:::
:::

:::exercise [medium] Two orders of quantifiers
Write `forall_exists(X, Y, P)` returning the truth value of $\forall x \in X\, \exists y \in Y\;
P(x, y)$ and `exists_forall(X, Y, P)` returning that of $\exists y \in Y\, \forall x \in X\;
P(x, y)$.

```python starter
def forall_exists(X, Y, P):
    pass

def exists_forall(X, Y, P):
    pass
```
```python tests
X = range(1, 6)
Y = range(1, 11)
gt = lambda x, y: y > x
assert forall_exists(X, Y, gt) is True, "every x in 1..5 has a bigger y in 1..10"
assert exists_forall(X, Y, gt) is True, "y = 6 beats every x in 1..5"
Z = range(1, 6)
assert forall_exists(Z, Z, lambda x, y: y >= x) is True
assert exists_forall(Z, Z, lambda x, y: y > x) is False, "no y in 1..5 is bigger than every x in 1..5"
assert forall_exists(Z, Z, lambda x, y: x + y == 6) is True
assert exists_forall(Z, Z, lambda x, y: x + y == 6) is False
assert forall_exists([], Z, lambda x, y: False) is True, "forall over an empty X is true"
print("All tests passed")
```

:::hint
Nest them in the same order as the quantifiers: the outer quantifier is the outer function.
`all(any(P(x, y) for y in Y) for x in X)` is the first one.
:::

:::solution
```python
def forall_exists(X, Y, P):
    return all(any(P(x, y) for y in Y) for x in X)

def exists_forall(X, Y, P):
    return any(all(P(x, y) for x in X) for y in Y)
```
In `forall_exists` the inner `any` is evaluated afresh for each `x`, so the witness `y` may be
different for each `x`. In `exists_forall` the outer `any` fixes one `y` and the inner `all` must
succeed for every `x` with that same `y`. With `x + y == 6` over $\{1,\dots,5\}$, each $x$ has a
partner $6 - x$, but no single $y$ partners everyone.
:::
:::

:::exercise [medium] Euler's prime-generating polynomial
In 1772 Euler noticed that $n^2 + n + 41$ is prime for $n = 0, 1, 2, \dots$ for a long time.
Write `first_failure()` that returns the smallest $n \ge 0$ for which $n^2 + n + 41$ is **not**
prime. Then explain why the answer could have been predicted without a computer.

```python starter
def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))

def first_failure():
    pass
```
```python tests
assert first_failure() == 40, f"expected 40, got {first_failure()}"
assert all(is_prime(n*n + n + 41) for n in range(40)), "it really is prime for n = 0..39"
print("All tests passed")
```

:::hint
Loop over `n = 0, 1, 2, ...` with a `while True` loop and return the first `n` that fails.
For the prediction, try $n = 40$ and factor: $40^2 + 40 + 41 = 40 \cdot 41 + 41$.
:::

:::solution
```python
def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))

def first_failure():
    n = 0
    while True:
        if not is_prime(n * n + n + 41):
            return n
        n += 1
```
The function returns **40**: $40^2 + 40 + 41 = 1681 = 41^2$. You could predict it:
$40^2 + 40 + 41 = 40(40 + 1) + 41 = 41 \cdot 40 + 41 = 41 \cdot 41$. So the statement
"$\forall n \in \mathbb{N}$, $n^2 + n + 41$ is prime" is **false**, though it holds for the first
40 values. Forty successful checks proved nothing about the 41st, which is why "it worked every
time I tried" is never a proof.
:::
:::

:::exercise [hard] Sums of four squares
Lagrange's four-square theorem (1770) says $\forall n \in \mathbb{N}\; \exists a, b, c, d \in
\mathbb{N}:\; n = a^2 + b^2 + c^2 + d^2$. An $\exists$ claim is best supported by a **witness**.
Write `four_squares(n)` that returns a tuple `(a, b, c, d)` of non-negative integers with
$a^2 + b^2 + c^2 + d^2 = n$. It should be fast enough to handle every $n$ up to 500 in a second
or two.

```python starter
def four_squares(n):
    pass
```
```python tests
for n in range(0, 501):
    w = four_squares(n)
    assert w is not None and len(w) == 4, f"no witness returned for {n}"
    assert all(isinstance(t, int) and t >= 0 for t in w), f"witness for {n} must be non-negative ints"
    assert sum(t * t for t in w) == n, f"{w} does not give {n}"
print("four_squares(7) =", four_squares(7))
print("All tests passed")
```

:::hint
Search with nested loops, but keep them small: each of $a, b, c$ is at most $\sqrt n$, and once
you choose $a, b, c$, the last value is forced: $d^2 = n - a^2 - b^2 - c^2$. Use `math.isqrt` to
test whether that remainder is a perfect square.
:::

:::solution
```python
from math import isqrt

def four_squares(n):
    r = isqrt(n)
    for a in range(r + 1):
        for b in range(a, r + 1):
            for c in range(b, r + 1):
                rest = n - a*a - b*b - c*c
                if rest < 0:
                    break
                d = isqrt(rest)
                if d * d == rest:
                    return (a, b, c, d)
    return None
```
1. The three loops play the role of $\exists a\, \exists b\, \exists c$; $d$ is not searched but
   computed, which turns four nested loops into three.
2. Requiring $a \le b \le c$ is allowed because the order of the squares does not matter; it
   cuts the search by about a factor of 6.
3. `break` stops the innermost loop once the remainder goes negative, since larger $c$ only
   makes it smaller.

Your function plus the test is a computer check of $\forall n \le 500\; \exists a, b, c, d \dots$:
strong evidence, and a witness for each case. Lagrange's *proof* is what covers every $n$. Some
numbers truly need four squares: $7 = 4 + 1 + 1 + 1$ cannot be written with three.
:::
:::

:::exercise [hard] Swapping quantifiers: one way only
Let $P(x, y)$ be any predicate. Prove that
$$\exists y\, \forall x\; P(x, y) \;\to\; \forall x\, \exists y\; P(x, y)$$
is always true. Then show by a counterexample that the converse
$\forall x\, \exists y\; P(x, y) \to \exists y\, \forall x\; P(x, y)$ can be false.

:::hint
For the first part, assume the hypothesis: there is some particular $y_0$ that works for every
$x$. Now take an arbitrary $x$; can you find a $y$ for it? For the converse, use a small domain
and a predicate like "$x = y$".
:::

:::solution
**Proof of the implication.** Assume $\exists y\, \forall x\, P(x, y)$. Then there is a specific
value, call it $y_0$, such that $P(x, y_0)$ is true for every $x$. Now let $x$ be arbitrary. We
must show that some $y$ makes $P(x, y)$ true. Take $y = y_0$: by the choice of $y_0$, $P(x, y_0)$
is true. Since $x$ was arbitrary, $\forall x\, \exists y\, P(x, y)$ holds. $\blacksquare$

(In the game picture: if you can win by committing to $y_0$ before seeing $x$, you can certainly
win when you get to see $x$ first: just play $y_0$ anyway.)

**Counterexample to the converse.** Let the domain be $\{1, 2\}$ and $P(x, y)$ be "$x = y$".

* $\forall x\, \exists y\; (x = y)$ is true: for $x = 1$ take $y = 1$, for $x = 2$ take $y = 2$.
* $\exists y\, \forall x\; (x = y)$ is false: $y = 1$ fails for $x = 2$, and $y = 2$ fails for
  $x = 1$.

So the converse has a true hypothesis and a false conclusion: it is false. A quick check:

```python
D = [1, 2]
P = lambda x, y: x == y
print(all(any(P(x, y) for y in D) for x in D))   # True
print(any(all(P(x, y) for x in D) for y in D))   # False
```
:::
:::

:::exercise [hard] Negating a limit
A sequence $a_1, a_2, a_3, \dots$ of real numbers **tends to 0** if
$$\forall \varepsilon > 0\;\; \exists N \in \mathbb{N}\;\; \forall n \ge N:\;\; |a_n| < \varepsilon.$$
(i) Explain this definition in plain words. (ii) Write its negation with $\neg$ pushed all the way
in. (iii) Use the negation to prove that the sequence $a_n = (-1)^n$ does **not** tend to 0.

:::hint
For (ii), flip all three quantifiers. Keep the restrictions $\varepsilon > 0$ and $n \ge N$ as they
are: they say where each variable lives. For (iii), you get to choose one $\varepsilon$; try
$\varepsilon = \tfrac12$.
:::

:::solution
**(i)** However small a tolerance $\varepsilon$ someone names, from some point $N$ onwards every
term is within $\varepsilon$ of 0. The point $N$ may depend on $\varepsilon$ (smaller tolerance,
later point).

**(ii)** Flip each quantifier and negate the inequality:
$$\exists \varepsilon > 0\;\; \forall N \in \mathbb{N}\;\; \exists n \ge N:\;\; |a_n| \ge \varepsilon.$$
In words: there is some tolerance such that, however far along you go, some later term is still
at least that far from 0.

**(iii)** Take $\varepsilon = \tfrac12$. Let $N$ be any natural number. Choose $n = N$ (any
$n \ge N$ would do). Then $|a_n| = |(-1)^n| = 1 \ge \tfrac12 = \varepsilon$. So for this
$\varepsilon$, every $N$ has a bad $n \ge N$, which is exactly the negation from (ii). Therefore
$(-1)^n$ does not tend to 0. $\blacksquare$

This three-quantifier pattern ($\forall\exists\forall$) is the heart of calculus and also of
big-O notation, which you will meet in the algorithms track: "$f(n)$ is $O(g(n))$" means
$\exists c > 0\; \exists N\; \forall n \ge N:\; f(n) \le c\, g(n)$.
:::
:::

:::summary
- A **predicate** $P(x)$ becomes a proposition when you substitute values or **quantify** it. Always state the **domain**.
- $\forall x\, P(x)$: true when $P$ holds for every $x$ (a big "and"); $\exists x\, P(x)$: true when some **witness** exists (a big "or"). In Python: `all(...)` and `any(...)` over a finite range.
- Over an empty domain, $\forall$ is true and $\exists$ is false: `all([])` is `True`, `any([])` is `False`.
- "Every $A$ is $B$" is $\forall x\, (A(x) \to B(x))$; "some $A$ is $B$" is $\exists x\, (A(x) \land B(x))$.
- **Negation flips quantifiers**: $\neg \forall x\, P(x) \equiv \exists x\, \neg P(x)$ and $\neg \exists x\, P(x) \equiv \forall x\, \neg P(x)$; keep pushing $\neg$ inwards with lesson 1's laws.
- The order of different quantifiers matters: $\forall x\, \exists y$ lets $y$ depend on $x$; $\exists y\, \forall x$ needs one $y$ for all $x$. The second implies the first, not conversely.
- A finite check can **disprove** a universal claim (one counterexample) but cannot **prove** it over an infinite domain.
:::
